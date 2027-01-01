import unittest, threading, ipaddress, tempfile, pathlib, csv, socket
from unittest.mock import patch
from core import *
class CoreTests(unittest.TestCase):
    def test_local_prefix(self):
        n,r=infer_target('192.168.100.55',[Route('192.168.100.0/24','Interfață locală','LAN')]);self.assertEqual(str(n),'192.168.100.0/24')
    def test_other_prefix(self):
        n,r=infer_target('10.20.2.3',[Route('10.0.0.0/8','Rută Windows','VPN'),Route('10.20.2.0/26','Rută Windows','VPN')]);self.assertEqual(str(n),'10.20.2.0/26')
    def test_unknown(self):self.assertEqual(str(infer_target('10.20.30.40',[])[0]),'10.20.30.40/32')
    def test_explicit(self):self.assertEqual(str(infer_target('10.20.30.40/24',[])[0]),'10.20.30.0/24')
    def test_host_count(self):
        self.assertEqual(len(hosts_for(ipaddress.IPv4Network('10.0.0.0/24'))),254)
        self.assertEqual(len(hosts_for(ipaddress.IPv4Network('10.0.0.0/31'))),2)
        self.assertEqual(len(hosts_for(ipaddress.IPv4Network('10.0.0.1/32'))),1)
    def test_large(self):
        with self.assertRaises(ValueError):hosts_for(ipaddress.IPv4Network('10.0.0.0/8'))
    def test_ports(self):
        self.assertEqual(parse_ports('22,80,81-83,22'),[22,80,81,82,83])
        for s in ['0','65536','80-1','abc','4-5-7']:
            with self.assertRaises(ValueError):parse_ports(s)
    def test_links(self):
        self.assertEqual(url_for('192.168.1.1',8006),'https://192.168.1.1:8006')
        self.assertEqual(url_for('192.168.1.1',9443),'https://192.168.1.1:9443')
        self.assertEqual(url_for('192.168.1.1',2375),'')
        self.assertEqual(url_for('192.168.1.1',8186),'https://192.168.1.1:8186')
    @patch('core.neighbors',return_value={'10.0.0.1':'AA:BB:CC:DD:EE:FF'})
    @patch('core.tcp',side_effect=lambda a,p,t:p==8006)
    @patch('core.ping',return_value=None)
    def test_icmp_blocked(self,*_):
        found=[];progress=[];d=scan(ipaddress.IPv4Network('10.0.0.1/32'),[22,8006],.1,threading.Event(),lambda a,b:progress.append((a,b)),found.append)
        self.assertEqual(d[0].ports,[8006]);self.assertEqual(d[0].mac,'AA:BB:CC:DD:EE:FF');self.assertEqual(progress[-1],(3,3));self.assertEqual(d[0].role,'Proxmox posibil')
    def test_cancel(self):
        e=threading.Event();e.set()
        with patch('core.tcp') as f:
            self.assertEqual(scan(ipaddress.IPv4Network('10.0.0.1/32'),[80],.1,e,lambda *_:None,lambda *_:None),[]);f.assert_not_called()
    def test_export(self):
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'a.csv';export_csv(p,[Device('10.0.0.1',ports=[80,443])])
            with p.open(encoding='utf-8-sig') as f:self.assertEqual(list(csv.reader(f))[1][4],'80,443')
    def test_tcp_local(self):
        try:s=socket.socket();s.bind(('127.0.0.1',0));s.listen()
        except OSError:self.skipTest('Sandbox-ul nu permite socket local')
        with s:self.assertTrue(tcp('127.0.0.1',s.getsockname()[1],.2))
if __name__=='__main__':unittest.main()
