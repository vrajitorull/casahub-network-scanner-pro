"""Offline Windows setup UI and uninstall confirmation."""
import os,sys,shutil,json,subprocess
from pathlib import Path
try:import winreg
except ImportError:winreg=None
from PySide6.QtWidgets import (QApplication,QMessageBox,QFileDialog,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QPushButton,QProgressBar,QStackedWidget,QWidget,QCheckBox)
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtGui import QIcon
from core import DATA,safe_chain
NAME='CasaHub Network Scanner Pro'
KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\CasaHub-Network-Scanner-Pro'
MARKER='.casahub-install.json'
def shortcut(path,target):
    env=os.environ.copy();env['CH_SHORTCUT']=str(path);env['CH_TARGET']=str(target)
    path.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:CH_SHORTCUT);$s.TargetPath=$env:CH_TARGET;$s.WorkingDirectory=Split-Path $env:CH_TARGET;$s.IconLocation=(Join-Path $s.WorkingDirectory 'casahub.ico')+',0';$s.Save()"],env=env,check=True,creationflags=0x08000000)
def shortcut_paths():
    # Windows resolves redirected desktops correctly.
    k=r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,k) as h:
        desktop=Path(os.path.expandvars(winreg.QueryValueEx(h,'Desktop')[0]))
    return [desktop/(NAME+'.lnk'),Path(os.environ['APPDATA'])/'Microsoft'/'Windows'/'Start Menu'/'Programs'/(NAME+'.lnk')]
def manifest(root):
    return [str(p.relative_to(root)).replace('\\','/') for p in root.rglob('*') if p.is_file() and p.name not in (MARKER,'launch-request.json')]
VERSION='1.0.0'
INSTALL_STYLE="""
QDialog {background:#f2f5f8;color:#172d3a;font-family:Segoe UI;font-size:13px;}
QLabel {color:#172d3a;font-family:Segoe UI;font-size:13px;}
QLabel#heading {font-weight:700;font-size:25px;}
QLabel#muted {color:#526777;}
QPushButton {background:white;color:#172d3a;border:1px solid #dce4ec;border-radius:7px;padding:10px 18px;font-weight:600;}
QPushButton:hover {background:#e8f0f3;}
QPushButton[primary="true"] {background:#087d6c;color:white;border:1px solid #087d6c;}
QPushButton[primary="true"]:hover {background:#086557;}
QLineEdit {background:white;border:1px solid #dce4ec;border-radius:7px;padding:10px;color:#172d3a;}
QProgressBar {background:#dce4ec;border:0;border-radius:8px;min-height:18px;text-align:center;}
QProgressBar::chunk {background:#087d6c;border-radius:8px;}
QCheckBox {color:#172d3a;}
"""
def prepare_install(parent):
    parent=Path(parent)
    if not parent.is_absolute() or not safe_chain(parent):raise RuntimeError('Alege o locație absolută și sigură.')
    dest=parent/NAME
    if not safe_chain(dest) or dest.is_symlink():raise RuntimeError('Locație nesigură.')
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            prev=Path(winreg.QueryValueEx(k,'InstallLocation')[0])
        if prev!=dest and prev.exists():raise RuntimeError('Există deja o instalare în altă locație. Alege locația ei pentru actualizare.')
    except FileNotFoundError:pass
    if dest.exists():
        m=dest/MARKER
        if not m.is_file() or json.loads(m.read_text()).get('product')!=NAME:raise RuntimeError('Folder existent fără marker CasaHub. Alege altă locație.')
        import psutil
        from core import inside
        for proc in psutil.process_iter(['exe']):
            try:
                if proc.pid!=os.getpid() and proc.info['exe'] and inside(proc.info['exe'],dest):
                    raise RuntimeError('Închide aplicația CasaHub înainte de actualizare.')
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    return dest

def copy_payload(payload,dest,files,progress):
    import time
    total=sum((payload/x).stat().st_size for x in files)
    done=0;last=0
    progress(0,'Se pregătesc fișierele…')
    for rel in files:
        out=dest/rel;out.parent.mkdir(parents=True,exist_ok=True)
        if not safe_chain(out):raise RuntimeError('Cale redirecționată: '+rel)
        with (payload/rel).open('rb') as src,out.open('wb') as dst:
            while chunk:=src.read(1024*1024):
                dst.write(chunk);done+=len(chunk)
                if time.monotonic()-last>.05:
                    progress(min(95,int(done*95/max(1,total))),rel);last=time.monotonic()
        shutil.copystat(payload/rel,out)
    progress(95,'Fișiere copiate.')

def perform_install(payload,dest,progress):
    if not safe_chain(dest):raise RuntimeError('Locație nesigură.')
    dest.mkdir(parents=True,exist_ok=True)
    files=manifest(payload)
    existing=[]
    if (dest/MARKER).exists():
        m=json.loads((dest/MARKER).read_text())
        if m.get('product')!=NAME:raise RuntimeError('Marker de instalare invalid.')
        existing=m.get('files',[])
    for rel in files:
        p=dest/rel
        if p.exists() and rel not in existing:raise RuntimeError('Fișier existent neadministrat: '+rel)
        if not safe_chain(p):raise RuntimeError('Cale redirecționată: '+rel)
    (dest/MARKER).write_text(json.dumps({'product':NAME,'files':sorted(set(existing+files))}),encoding='utf-8')
    copy_payload(payload,dest,files,progress)
    progress(96,'Se înregistrează aplicația în Windows…')
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,KEY,0,winreg.KEY_WRITE) as k:
        vals={'DisplayName':NAME,'DisplayVersion':VERSION,'Publisher':'CasaHub','InstallLocation':str(dest),'DisplayIcon':str(dest/'CasaHub.exe'),'UninstallString':'"'+str(dest/'Uninstall.exe')+'"','InstallDate':__import__('datetime').date.today().strftime('%Y%m%d')}
        for n,v in vals.items():winreg.SetValueEx(k,n,0,winreg.REG_SZ,v)
        winreg.SetValueEx(k,'NoModify',0,winreg.REG_DWORD,1)
        winreg.SetValueEx(k,'EstimatedSize',0,winreg.REG_DWORD,sum((dest/x).stat().st_size for x in files)//1024)
    progress(98,'Se creează pictogramele și scurtăturile…')
    for p in shortcut_paths():shortcut(p,dest/'CasaHub.exe')
    progress(100,'Instalare finalizată.')

class InstallWorker(QThread):
    progress=Signal(int,str);completed=Signal();failed=Signal(str)
    def __init__(self,payload,dest,parent=None):
        super().__init__(parent);self.payload=payload;self.dest=dest
    def run(self):
        try:perform_install(self.payload,self.dest,self.progress.emit)
        except Exception as e:self.failed.emit(str(e))
        else:self.completed.emit()

class SetupWindow(QDialog):
    def __init__(self,payload,default):
        super().__init__();self.payload=payload;self.dest=None;self.worker=None;self.busy=False
        self.setWindowTitle(f'{NAME} – Instalare {VERSION}');self.setWindowIcon(QIcon(str(payload/'casahub.ico')))
        self.setMinimumSize(660,395);self.setStyleSheet(INSTALL_STYLE)
        v=QVBoxLayout(self);v.setContentsMargins(26,22,26,22);v.setSpacing(16)
        top=QHBoxLayout();ico=QLabel();ico.setPixmap(QIcon(str(payload/'casahub.ico')).pixmap(45,45));top.addWidget(ico)
        brand=QLabel(f'CasaHub Network Scanner Pro {VERSION}');brand.setStyleSheet('font-size:20px;font-weight:700;');top.addWidget(brand);top.addStretch();v.addLayout(top)
        self.stack=QStackedWidget();v.addWidget(self.stack,1)
        self.location=QWidget();l=QVBoxLayout(self.location);l.setContentsMargins(0,0,0,0)
        self.heading(l,'Alege locația de instalare')
        desc=QLabel('Alege folderul părinte. Programul va avea propriul folder, iar dezinstalatorul va fi inclus.');desc.setWordWrap(True);l.addWidget(desc)
        self.path=QLineEdit(str(default));self.path.textChanged.connect(self.update_path);r=QHBoxLayout();r.addWidget(self.path,1);browse=QPushButton('Alege folderul…');browse.clicked.connect(self.browse);r.addWidget(browse);l.addLayout(r)
        self.destination=QLabel();self.destination.setObjectName('muted');self.destination.setWordWrap(True);l.addWidget(self.destination);self.update_path();l.addStretch()
        row=QHBoxLayout();row.addStretch();cancel=QPushButton('Anulează');cancel.clicked.connect(self.reject);row.addWidget(cancel);self.install_button=QPushButton('Instalează');self.install_button.setProperty('primary',True);self.install_button.clicked.connect(self.begin);row.addWidget(self.install_button);l.addLayout(row)
        self.stack.addWidget(self.location)
        self.copy=QWidget();l=QVBoxLayout(self.copy);l.setContentsMargins(0,0,0,0);self.heading(l,'Se instalează aplicația')
        l.addWidget(QLabel('Te rugăm să aștepți. Fișierele sunt copiate în locația aleasă.'))
        l.addStretch();self.percent=QLabel('0%');self.percent.setStyleSheet('font-size:31px;font-weight:700;color:#087d6c;');l.addWidget(self.percent)
        self.bar=QProgressBar();self.bar.setRange(0,100);self.bar.setTextVisible(False);l.addWidget(self.bar)
        self.detail=QLabel('Se pregătește instalarea…');self.detail.setObjectName('muted');self.detail.setWordWrap(True);l.addWidget(self.detail);l.addStretch();self.stack.addWidget(self.copy)
        self.finish=QWidget();l=QVBoxLayout(self.finish);l.setContentsMargins(0,0,0,0);self.heading(l,'Instalare finalizată!')
        self.success=QLabel();self.success.setWordWrap(True);l.addWidget(self.success)
        self.launch=QCheckBox('Pornește CasaHub Network Scanner Pro acum');self.launch.setChecked(True);l.addWidget(self.launch);l.addStretch()
        r=QHBoxLayout();r.addStretch();end=QPushButton('Finalizare');end.setProperty('primary',True);end.clicked.connect(self.complete);r.addWidget(end);l.addLayout(r);self.stack.addWidget(self.finish)
    def heading(self,layout,text):
        h=QLabel(text);h.setObjectName('heading');layout.addWidget(h)
    def update_path(self,*_):
        self.destination.setText('Se va instala în: '+str(Path(self.path.text())/NAME))
    def browse(self):
        path=QFileDialog.getExistingDirectory(self,'Alege folderul părinte',self.path.text())
        if path:self.path.setText(path)
    def begin(self):
        try:
            if not self.path.text().strip():raise RuntimeError('Alege o locație.')
            self.dest=prepare_install(self.path.text().strip())
            if self.dest.exists() and QMessageBox.question(self,NAME,'Actualizezi instalarea existentă? Configurația și istoricul se păstrează.')!=QMessageBox.StandardButton.Yes:return
        except Exception as e:QMessageBox.warning(self,NAME,str(e));return
        self.busy=True;self.stack.setCurrentWidget(self.copy);self.progress(0,'Se pregătesc fișierele…')
        self.worker=InstallWorker(self.payload,self.dest,self);self.worker.progress.connect(self.progress);self.worker.completed.connect(self.installed);self.worker.failed.connect(self.failure);self.worker.start()
    def progress(self,n,detail):
        self.bar.setValue(n);self.percent.setText(f'{n}%');self.detail.setText(detail)
    def installed(self):
        self.worker.wait();self.busy=False;self.progress(100,'Instalare finalizată.')
        self.success.setText(f'Aplicația a fost instalată în:\n{self.dest}\n\nAu fost create scurtăturile și dezinstalatorul.')
        self.stack.setCurrentWidget(self.finish)
    def failure(self,msg):
        self.worker.wait();self.busy=False;QMessageBox.critical(self,NAME,msg);self.stack.setCurrentWidget(self.location)
    def complete(self):
        if self.launch.isChecked():
            (self.payload/'launch-request.json').write_text(json.dumps({'root':str(self.dest)}),encoding='utf-8')
        self.accept()
    def reject(self):
        if not self.busy:super().reject()
    def closeEvent(self,event):
        if self.busy:event.ignore()
        else:super().closeEvent(event)

def setup():
    payload=Path(__file__).resolve().parent
    default=Path(os.environ['LOCALAPPDATA'])/'Programs'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            old=Path(winreg.QueryValueEx(k,'InstallLocation')[0])
        if old.exists() and old.name==NAME:default=old.parent
    except FileNotFoundError:pass
    window=SetupWindow(payload,default)
    return 0 if window.exec()==QDialog.DialogCode.Accepted else 1
def uninstall():
    dest=Path(__file__).resolve().parent
    import psutil
    from core import inside
    for proc in psutil.process_iter(['pid','exe']):
        try:
            if proc.pid!=os.getpid() and proc.info['exe'] and inside(proc.info['exe'],dest):
                raise RuntimeError('Închide toate ferestrele CasaHub înainte de dezinstalare.')
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    if not (dest/MARKER).is_file() or json.loads((dest/MARKER).read_text()).get('product')!=NAME:raise RuntimeError('Instalare nevalidată.')
    box=QMessageBox();box.setWindowTitle(NAME);box.setText('Dezinstalează CasaHub Network Scanner Pro');box.setInformativeText('Poți păstra sau elimina istoricul și configurația locală.')
    keep=box.addButton('Păstrează datele',QMessageBox.ButtonRole.AcceptRole);wipe=box.addButton('Șterge total',QMessageBox.ButtonRole.DestructiveRole);box.addButton('Anulează',QMessageBox.ButtonRole.RejectRole);box.exec()
    if box.clickedButton() not in (keep,wipe):return 1
    if box.clickedButton()==wipe:
        if QMessageBox.question(None,NAME,'Confirmi ștergerea definitivă a istoricului și configurației?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return 1
        if DATA.exists():
            if not safe_chain(DATA):raise RuntimeError('Folder de date nevalidat.')
            for f in ('startup.log','history.json','favorites.json'):
                p=DATA/f
                if p.is_file() and safe_chain(p):p.unlink()
            if not any(DATA.iterdir()):DATA.rmdir()
    for p in shortcut_paths():
        if p.is_file():
            env=os.environ.copy();env['CH_SHORTCUT']=str(p);env['CH_TARGET']=str(dest/'CasaHub.exe')
            subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:CH_SHORTCUT);if($s.TargetPath -eq $env:CH_TARGET){Remove-Item -LiteralPath $env:CH_SHORTCUT -Force}"],env=env,check=True,creationflags=0x08000000)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            loc=winreg.QueryValueEx(k,'InstallLocation')[0]
        if Path(loc)!=dest:raise RuntimeError('Înregistrarea Windows indică o altă instalare.')
    except FileNotFoundError:pass
    return 0
if __name__=='__main__':
    from startup import configure_runtime
    dll_handles=configure_runtime(Path(__file__).resolve().parent)
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setWindowIcon(__import__('PySide6.QtGui',fromlist=['QIcon']).QIcon(str(Path(__file__).with_name('casahub.ico'))))
    try:sys.exit(uninstall() if '--uninstall' in sys.argv else setup())
    except Exception as e:QMessageBox.critical(None,NAME,str(e));sys.exit(2)
