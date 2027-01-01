"""Bounded IPv4 network discovery. TCP connect only, no authentication or exploitation."""
from __future__ import annotations
import csv, ipaddress as ip, json, os, re, socket, stat, subprocess, threading, time
from pathlib import Path
from dataclasses import dataclass, field, asdict
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import psutil

DATA=Path(os.environ.get('CASAHUB_PORTABLE_DATA') or Path(os.environ.get('LOCALAPPDATA',Path.home()))/'CasaHub-Network-Scanner-Pro-Data')
SERVICES={21:('FTP','ftp'),22:('SSH','ssh'),23:('Telnet',''),53:('DNS TCP',''),80:('HTTP','http'),81:('Nginx Proxy Manager posibil','http'),135:('RPC',''),139:('NetBIOS',''),443:('HTTPS','https'),445:('SMB','smb'),1883:('MQTT',''),2375:('Docker API posibil (necriptat)',''),2376:('Docker API TLS posibil',''),3000:('Grafana / Web posibil','http'),3090:('CasaHub Dashboard posibil','http'),3306:('MySQL',''),3389:('Remote Desktop','rdp'),5000:('Web / registry posibil','http'),5432:('PostgreSQL',''),5900:('VNC',''),6080:('Web VNC posibil','http'),6379:('Redis',''),8000:('Web / Portainer edge posibil','http'),8006:('Proxmox VE posibil','https'),8080:('Web / proxy posibil','http'),8081:('Web posibil','http'),8096:('Jellyfin posibil','http'),8123:('Home Assistant posibil','http'),8181:('Web posibil','http'),8186:('CasaHub Cloud posibil','https'),8443:('HTTPS alternativ','https'),8883:('MQTT TLS',''),9000:('Portainer / Web posibil','http'),9090:('Cockpit / Web posibil','http'),9443:('Portainer posibil','https'),10000:('Webmin posibil','https'),11434:('Ollama posibil','http'),32400:('Plex posibil','http'),25565:('Minecraft posibil','')}
DEFAULT_PORTS=tuple(SERVICES)
WEB_PORTS={p for p,(_,scheme) in SERVICES.items() if scheme in ('http','https')}

def norm(p):return os.path.normcase(os.path.abspath(p))
def inside(p,root):
    try:return os.path.commonpath([norm(p),norm(root)])==norm(root)
    except ValueError:return False
def safe_chain(p):
    for x in [Path(p).absolute(),*Path(p).absolute().parents]:
        try:
            s=x.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:return False
        except FileNotFoundError:pass
        except OSError:return False
    return True

@dataclass(frozen=True)
class Route:
    network:str; source:str; label:str

def local_routes():
    result=[]
    try:stats=psutil.net_if_stats();interfaces=psutil.net_if_addrs()
    except OSError:return []
    for name,addrs in interfaces.items():
        if name in stats and not stats[name].isup:continue
        for a in addrs:
            if a.family!=socket.AF_INET or not a.netmask:continue
            try:
                addr=ip.IPv4Address(a.address); network=ip.IPv4Network(f'{addr}/{a.netmask}',strict=False)
                if addr.is_loopback or addr.is_unspecified:continue
                result.append(Route(str(network),'Interfață locală',name))
            except ValueError:pass
    return result

def windows_routes():
    if os.name!='nt':return []
    try:
        p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,InterfaceAlias,NextHop | ConvertTo-Json -Compress"],capture_output=True,timeout=8,creationflags=0x08000000,encoding='utf-8',errors='replace',check=True)
        rows=json.loads(p.stdout or '[]');rows=[rows] if isinstance(rows,dict) else rows
        out=[]
        for r in rows or []:
            n=ip.IPv4Network(r['DestinationPrefix'],strict=False)
            if n.prefixlen==0 or n.is_loopback or n.is_multicast or n.is_unspecified or n.prefixlen==32:continue
            # Host routes do not establish the remote LAN's actual mask.
            out.append(Route(str(n),'Rută Windows (nu garantează masca LAN)',str(r.get('InterfaceAlias',''))))
        return out
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):return []

def infer_target(text,routes):
    text=text.strip()
    if '/' in text:
        n=ip.IPv4Network(text,strict=False);return n,'Prefix introdus explicit'
    addr=ip.IPv4Address(text)
    candidates=[]
    for r in routes:
        try:
            n=ip.IPv4Network(r.network)
            if addr in n and n.prefixlen>0:candidates.append((n,r))
        except ValueError:pass
    if candidates:
        n,r=max(candidates,key=lambda x:(x[0].prefixlen,x[1].source=='Interfață locală'))
        return n,r.source+' • '+r.label
    return ip.IPv4Network(f'{addr}/32'),'Mască necunoscută — se scanează doar acest IP (/32). Poți specifica /24 sau alt prefix.'

def hosts_for(n):
    if n.num_addresses>4096:raise ValueError('Interval prea mare. Alege /20 sau un interval mai mic.')
    if n.is_multicast or n.is_unspecified:raise ValueError('Interval IPv4 nevalid pentru scanare.')
    return [str(a) for a in n.hosts()]

def parse_ports(s):
    out=set()
    for part in s.split(','):
        part=part.strip()
        if not part:continue
        chunks=part.split('-')
        if len(chunks)>2:raise ValueError('Porturi invalide.')
        a=int(chunks[0]);b=int(chunks[-1])
        if not 1<=a<=b<=65535:raise ValueError('Porturile trebuie să fie între 1 și 65535.')
        out.update(range(a,b+1))
    return sorted(out)

def service(p):return SERVICES.get(p,('Serviciu necunoscut',''))
def url_for(addr,p,scheme=None):
    addr=str(ip.IPv4Address(addr));p=int(p)
    if not 1<=p<=65535:raise ValueError('Port invalid.')
    scheme=scheme or service(p)[1]
    if scheme in ('http','https','ftp','ssh'):return f'{scheme}://{addr}:{p}'
    if scheme=='smb':return f'file://{addr}/'
    return ''

def ping(addr,timeout):
    try:
        args=['ping','-n','1','-w',str(int(timeout*1000)),addr] if os.name=='nt' else ['ping','-c','1','-W',str(max(1,int(timeout))),addr]
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout+1,creationflags=0x08000000 if os.name=='nt' else 0)
        if p.returncode!=0 or not re.search(rb'ttl[= ]',p.stdout,re.I):return None
        m=re.search(rb'([=<])\s*(\d+(?:[.,]\d+)?)\s*ms',p.stdout,re.I)
        return round(float(m.group(2).replace(b',',b'.'))) if m else -1
    except (OSError,subprocess.SubprocessError):return None

def tcp(addr,port,timeout):
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
            s.settimeout(timeout);return s.connect_ex((addr,port))==0
    except OSError:return False

def neighbors():
    if os.name!='nt':return {}
    try:
        p=subprocess.run(['arp','-a'],capture_output=True,timeout=5,encoding='utf-8',errors='replace',creationflags=0x08000000)
        return {a:m.upper().replace('-',':') for a,m in re.findall(r'(?m)^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{17})\s+',p.stdout) if m.lower() not in ('ff-ff-ff-ff-ff-ff','00-00-00-00-00-00')}
    except (OSError,subprocess.SubprocessError):return {}

@dataclass
class Device:
    address:str; ping_ms:int|None=None; ports:list[int]=field(default_factory=list); mac:str=''; hostname:str=''
    @property
    def role(self):
        if 8006 in self.ports:return 'Proxmox posibil'
        if 9443 in self.ports or 9000 in self.ports:return 'Portainer / Web posibil'
        if 8123 in self.ports:return 'Home Assistant posibil'
        if 3389 in self.ports or 445 in self.ports:return 'Windows / SMB posibil'
        if 22 in self.ports:return 'SSH / server posibil'
        return 'Dispozitiv de rețea'

def scan(network,ports,timeout,cancel,progress,found,do_ping=True,workers=96):
    hosts=hosts_for(network);ports=sorted(set(ports))
    if any(not 1<=p<=65535 for p in ports):raise ValueError('Port invalid.')
    total=len(hosts)*(len(ports)+bool(do_ping))
    if not total:raise ValueError('Alege cel puțin o metodă de scanare.')
    if total>100000:raise ValueError('Prea multe verificări. Redu intervalul sau porturile (maxim 100.000).')
    results={a:Device(a) for a in hosts};done=0
    # Finite queue: only a few batches in flight, responsive cancellation.
    jobs=((a,p) for a in hosts for p in ([None] if do_ping else [])+ports)
    with ThreadPoolExecutor(max_workers=min(128,max(1,workers))) as pool:
        pending={}
        def fill():
            while len(pending)<workers*2 and not cancel.is_set():
                try:a,p=next(jobs)
                except StopIteration:break
                f=pool.submit(ping,a,timeout) if p is None else pool.submit(tcp,a,p,timeout)
                pending[f]=(a,p)
        fill()
        while pending:
            ready,_=wait(pending,timeout=.1,return_when=FIRST_COMPLETED)
            for f in ready:
                a,p=pending.pop(f);done+=1
                try:value=f.result()
                except Exception:value=None
                d=results[a]
                if p is None and value is not None:d.ping_ms=value
                if p is not None and value is True:d.ports.append(p)
                if (p is None and value is not None) or (p is not None and value is True):
                    found(Device(a,d.ping_ms,sorted(d.ports)))
            progress(done,total)
            if cancel.is_set():
                for f in pending:f.cancel()
                break
            fill()
    macs=neighbors() if not cancel.is_set() else {}
    alive=[]
    for d in results.values():
        if d.ping_ms is not None or d.ports:
            d.ports.sort();d.mac=macs.get(d.address,'');alive.append(d)
    return alive

def export_csv(path,devices):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['IP','MAC','Nume','Ping (ms)','Porturi TCP deschise','Tip estimat'])
        for d in devices:w.writerow([d.address,d.mac,d.hostname,d.ping_ms if d.ping_ms is not None else '',','.join(map(str,d.ports)),d.role])

def save_history(network,devices):
    DATA.mkdir(parents=True,exist_ok=True)
    file=DATA/'history.json'
    try:old=json.loads(file.read_text(encoding='utf-8'))
    except (OSError,ValueError):old=[]
    old.insert(0,{'date':time.strftime('%Y-%m-%d %H:%M:%S'),'network':str(network),'devices':[asdict(d) for d in devices]})
    tmp=file.with_suffix('.tmp');tmp.write_text(json.dumps(old[:30],ensure_ascii=False),encoding='utf-8');tmp.replace(file)
