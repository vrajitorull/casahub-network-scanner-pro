import os,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from main import Window,Device,Route
class UITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_device_panel_and_routes(self):
        w=Window();w.route_worker.wait();self.app.processEvents()
        w.routes=[Route('192.168.100.0/24','Interfață locală','LAN')];w.target.setText('192.168.100.1')
        self.assertIn('192.168.100.0/24',w.preview.text());w.devices={'192.168.100.4':Device('192.168.100.4',8,[8006,9443])}
        w.render();w.devices_table.selectRow(0);self.app.processEvents()
        self.assertEqual(w.services.rowCount(),2);self.assertEqual(w.selected,'192.168.100.4')
        w.search.setText('8006');self.assertEqual(w.devices_table.rowCount(),1)
        w.search.setText('nonexistent');self.assertEqual(w.devices_table.rowCount(),0)
        w.close()
if __name__=='__main__':unittest.main()
