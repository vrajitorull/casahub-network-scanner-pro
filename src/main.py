from __future__ import annotations
import ipaddress, json, os, socket, subprocess, sys, threading
from pathlib import Path
from PySide6.QtCore import Qt,QThread,Signal,QUrl
from PySide6.QtGui import QIcon,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QLineEdit,QComboBox,QPushButton,QProgressBar,QHBoxLayout,QVBoxLayout,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox,QFileDialog,QSplitter,QCheckBox,QSpinBox,QFrame,QDialog,QDialogButtonBox,QFormLayout,QMenu)
from core import *

STYLE="""
QMainWindow,QWidget { background:#edf2f7; color:#1e3045; font-family:'Segoe UI'; font-size:13px; }
QFrame#head {background:#13263d;border-radius:12px;}
QFrame#head QLabel {background:transparent;color:#ffffff;}
QLabel#brand {font-size:23px;font-weight:700;}
QLabel#headline {font-size:22px;font-weight:700;}
QLabel#muted {color:#576c81;}
QFrame#panel {background:#ffffff;border:1px solid #dfe7ef;border-radius:10px;}
QFrame#panel QLabel {background:transparent;}
QPushButton {background:#fff;border:1px solid #ccd8e4;border-radius:7px;padding:8px 13px;font-weight:600;}
QPushButton:hover {background:#e5effb;}
QPushButton[primary="true"] {background:#1463b3;color:#fff;border:1px solid #1463b3;}
QPushButton[primary="true"]:hover {background:#12569c;}
QPushButton:disabled {background:#e4e9ef;color:#8292a3;}
QLineEdit,QComboBox,QSpinBox {background:#fff;border:1px solid #cbd9e6;border-radius:6px;padding:8px;}
QTableWidget {background:#fff;alternate-background-color:#f5f8fb;gridline-color:#e4ebf3;border:1px solid #dfe7ef;border-radius:7px;selection-background-color:#daebff;selection-color:#102d4e;}
QHeaderView::section {background:#e6edf5;color:#314862;border:0;border-bottom:1px solid #d1dce8;padding:9px;font-weight:600;}
QProgressBar {background:#dce7f1;border:0;border-radius:5px;height:12px;text-align:center;}
QProgressBar::chunk {background:#1463b3;border-radius:5px;}
QCheckBox {spacing:7px;}
"""
def label(s,name=''):
    l=QLabel(s);l.setObjectName(name);return l
def button(s,fn,primary=False):
    b=QPushButton(s);b.setProperty('primary',primary);b.clicked.connect(fn);return b
def panel():
    f=QFrame();f.setObjectName('panel');l=QVBoxLayout(f);l.setContentsMargins(15,13,15,13);l.setSpacing(9);return f,l
def table(headers):
    t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers);t.setAlternatingRowColors(True);t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);t.setSelectionMode(QTableWidget.SelectionMode.SingleSelection);t.verticalHeader().hide();t.verticalHeader().setDefaultSectionSize(35);t.horizontalHeader().setStretchLastSection(True);return t
class RoutesWorker(QThread):
    result=Signal(object)
    def run(self):self.result.emit(local_routes()+windows_routes())
class Scanner(QThread):
    result=Signal(object);device=Signal(object);progress=Signal(int,int);failed=Signal(str)
    def __init__(self,n,ports,timeout,icmp,parent):
        super().__init__(parent);self.network=n;self.ports=ports;self.timeout=timeout;self.icmp=icmp;self.cancel=threading.Event()
    def run(self):
        try:
            ds=scan(self.network,self.ports,self.timeout,self.cancel,self.progress.emit,self.device.emit,self.icmp)
            self.result.emit(ds)
        except Exception as e:self.failed.emit(str(e))
class DNSWorker(QThread):
    result=Signal(str,str)
    def __init__(self,a,parent):super().__init__(parent);self.a=a
    def run(self):
        try:name=socket.gethostbyaddr(self.a)[0]
        except OSError:name=''
        self.result.emit(self.a,name)

class Window(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('CasaHub Network Scanner Pro 1.0.0');self.setWindowIcon(QIcon(str(Path(__file__).with_name('casahub.ico'))));self.resize(1360,820);self.setMinimumSize(1080,680)
        self.routes=local_routes();self.devices={};self.worker=None;self.route_worker=None;self.dns_worker=None;self.selected='';self.setStyleSheet(STYLE)
        root=QWidget();self.setCentralWidget(root);v=QVBoxLayout(root);v.setContentsMargins(18,16,18,16);v.setSpacing(12)
        head=QFrame();head.setObjectName('head');h=QHBoxLayout(head);h.setContentsMargins(20,14,20,14)
        h.addWidget(label('CasaHub  /  Network Scanner Pro','brand'));h.addStretch();h.addWidget(label('IPv4 • Inventar și acces la servicii'));v.addWidget(head)
        cfg,c=panel();v.addWidget(cfg)
        r=QHBoxLayout();r.addWidget(label('Rețele detectate'));self.networks=QComboBox();self.networks.setMinimumWidth(270);r.addWidget(self.networks,1);self.refresh=button('Actualizează rețelele',self.refresh_routes);r.addWidget(self.refresh);r.addWidget(label('Țintă IP / CIDR'));self.target=QLineEdit();self.target.setPlaceholderText('192.168.100.1 sau 192.168.100.0/24');r.addWidget(self.target,2);c.addLayout(r)
        self.preview=label('','muted');self.preview.setWordWrap(True);c.addWidget(self.preview)
        r=QHBoxLayout();r.addWidget(label('Profil'));self.profile=QComboBox();self.profile.addItems(['Servicii uzuale + servere','Rapid: porturi principale','Porturi personalizate','Toate porturile TCP (un IP)']);r.addWidget(self.profile)
        self.port_input=QLineEdit(','.join(map(str,DEFAULT_PORTS)));self.port_input.textEdited.connect(lambda _:self.profile.setCurrentIndex(2));self.port_input.setCursorPosition(0);self.port_input.setToolTip('Exemplu: 22,80,443,8000-8100');r.addWidget(self.port_input,1);self.icmp=QCheckBox('Ping');self.icmp.setChecked(True);r.addWidget(self.icmp);r.addWidget(label('Timeout (ms)'));self.timeout=QSpinBox();self.timeout.setRange(150,3000);self.timeout.setSingleStep(100);self.timeout.setValue(500);r.addWidget(self.timeout)
        self.start=button('Scanează rețeaua',self.start_scan,True);r.addWidget(self.start);self.stop=button('Oprește',self.stop_scan);self.stop.setEnabled(False);r.addWidget(self.stop);c.addLayout(r)
        self.bar=QProgressBar();self.bar.setRange(0,100);self.bar.setValue(0);c.addWidget(self.bar);self.status=label('Pregătit. Nu se scanează nimic până la confirmare.','muted');c.addWidget(self.status)
        split=QSplitter(Qt.Orientation.Horizontal);v.addWidget(split,1)
        left,ll=panel();split.addWidget(left);r=QHBoxLayout();self.count=label('Dispozitive găsite: 0','headline');r.addWidget(self.count);r.addStretch();self.search=QLineEdit();self.search.setPlaceholderText('Filtrează IP, MAC, nume, port…');r.addWidget(self.search);ll.addLayout(r)
        self.devices_table=table(['IP','Tip estimat','MAC','Ping','Porturi TCP']);self.devices_table.setColumnWidth(0,125);self.devices_table.setColumnWidth(1,180);self.devices_table.setColumnWidth(2,155);self.devices_table.setColumnWidth(3,80);ll.addWidget(self.devices_table,1)
        r=QHBoxLayout();r.addWidget(button('Exportă CSV',self.export));r.addWidget(button('Istoric scanări',self.history));r.addStretch();ll.addLayout(r)
        right,rr=panel();split.addWidget(right);self.detail=label('Selectează un dispozitiv','headline');rr.addWidget(self.detail);self.detail_desc=label('Serviciile TCP identificate apar aici.','muted');self.detail_desc.setWordWrap(True);rr.addWidget(self.detail_desc)
        self.services=table(['Port','Serviciu posibil','Acces']);self.services.setColumnWidth(0,60);self.services.setColumnWidth(1,200);rr.addWidget(self.services,1)
        self.services.doubleClicked.connect(lambda _:self.open_service())
        r=QHBoxLayout();r.addWidget(button('Deschide serviciul',self.open_service,True));r.addWidget(button('Copiază IP',self.copy_ip));rr.addLayout(r)
        r=QHBoxLayout();r.addWidget(button('Acces manual…',self.manual));r.addWidget(button('Identifică numele',self.lookup));rr.addLayout(r)
        note=label('Numele serviciilor sunt estimări bazate pe port. Accesul folosește clientul sau browserul local; nu se încearcă autentificarea.','muted');note.setWordWrap(True);rr.addWidget(note);split.setSizes([850,490])
        self.networks.activated.connect(self.select_route);self.target.textChanged.connect(self.update_preview);self.profile.currentIndexChanged.connect(self.change_profile);self.search.textChanged.connect(self.render);self.devices_table.itemSelectionChanged.connect(self.select_device)
        self.populate_routes();self.update_preview();self.refresh_routes()
    def populate_routes(self):
        old=self.target.text();self.networks.clear();self.networks.addItem('Alege o rețea…','')
        for r in self.routes:self.networks.addItem(f'{r.network}  ·  {r.label}',r.network)
        if not old and self.routes:
            self.networks.setCurrentIndex(1);self.target.setText(self.routes[0].network)
    def refresh_routes(self):
        if self.route_worker and self.route_worker.isRunning():return
        self.refresh.setEnabled(False);self.route_worker=RoutesWorker(self);self.route_worker.result.connect(self.routes_ready);self.route_worker.start()
    def routes_ready(self,r):
        self.routes=r;self.populate_routes();self.update_preview();self.refresh.setEnabled(True)
    def select_route(self,_):
        if self.networks.currentData():self.target.setText(self.networks.currentData())
    def change_profile(self,i):
        if i==0:self.port_input.setText(','.join(map(str,DEFAULT_PORTS)))
        elif i==1:self.port_input.setText('22,80,443,445,3389,8006,8080,8123,9000,9443')
        elif i==3:self.port_input.setText('1-65535')
        self.port_input.setCursorPosition(0)
    def target_info(self):return infer_target(self.target.text(),self.routes)
    def update_preview(self):
        if not self.target.text().strip():self.preview.setText('Alege o rețea sau introdu o adresă IPv4.');return
        try:n,why=self.target_info();self.preview.setText(f'Țintă: {n} • {len(hosts_for(n))} adrese • {why}')
        except ValueError as e:self.preview.setText('Introdu o adresă IPv4 sau un CIDR valid. '+str(e))
    def start_scan(self):
        if self.worker and self.worker.isRunning():return
        try:
            n,why=self.target_info();hosts=hosts_for(n);ports=parse_ports(self.port_input.text());total=len(hosts)*(len(ports)+self.icmp.isChecked())
            if self.profile.currentIndex()==3 and n.prefixlen!=32:raise ValueError('Pentru toate porturile, specifică un singur IP cu /32.')
            if not 0<total<=100000:raise ValueError('Alege între 1 și 100.000 de verificări. Redu prefixul sau lista de porturi.')
        except ValueError as e:QMessageBox.warning(self,'Țintă invalidă',str(e));return
        msg=f'Scanezi {n}: {len(hosts)} adrese, {len(ports)} porturi TCP per adresă.\n\nContinuă doar dacă deții rețeaua sau ai permisiunea de scanare.'
        if QMessageBox.question(self,'Confirmă scanarea',msg,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.devices={};self.selected='';self.render();self.show_detail(None);self.bar.setValue(0);self.status.setText('Scanare în curs…');self.start.setEnabled(False);self.stop.setEnabled(True)
        self.worker=Scanner(n,ports,self.timeout.value()/1000,self.icmp.isChecked(),self);self.worker.device.connect(self.on_device);self.worker.progress.connect(self.on_progress);self.worker.result.connect(self.on_finished);self.worker.failed.connect(self.on_failed);self.worker.start()
    def stop_scan(self):
        if self.worker:self.worker.cancel.set();self.status.setText('Se oprește scanarea…');self.stop.setEnabled(False)
    def on_progress(self,n,total):self.bar.setValue(int(n*100/total));self.status.setText(f'Verificări: {n:,} / {total:,} • {len(self.devices)} dispozitive')
    def on_device(self,d):
        self.devices[d.address]=d
        # Coalesce table rendering with Qt timer to keep progress smooth.
        if not getattr(self,'render_pending',False):
            from PySide6.QtCore import QTimer
            self.render_pending=True;QTimer.singleShot(100,self.render)
    def on_finished(self,ds):
        cancelled=self.worker.cancel.is_set();self.devices={d.address:d for d in ds};self.render();self.start.setEnabled(True);self.stop.setEnabled(False)
        self.status.setText(('Scanare oprită • rezultate parțiale' if cancelled else 'Scanare finalizată')+f' • {len(ds)} dispozitive detectate')
        if not cancelled:
            self.bar.setValue(100)
            try:save_history(self.worker.network,ds)
            except OSError as e:self.status.setText(self.status.text()+' • Istoricul nu a fost salvat: '+str(e))
    def on_failed(self,s):self.start.setEnabled(True);self.stop.setEnabled(False);self.status.setText('Scanare eșuată');QMessageBox.warning(self,'Scanare',s)
    def render(self,*_):
        self.render_pending=False;t=self.devices_table;t.blockSignals(True);t.setRowCount(0);q=self.search.text().lower().strip();chosen=-1
        for d in sorted(self.devices.values(),key=lambda d:ipaddress.IPv4Address(d.address)):
            vals=[d.address,d.role,d.mac or '—',('Da' if d.ping_ms<0 else str(d.ping_ms)+' ms') if d.ping_ms is not None else '—',', '.join(map(str,d.ports)) or '—']
            if q and q not in (' '.join(vals)+' '+d.hostname).lower():continue
            i=t.rowCount();t.insertRow(i)
            for j,val in enumerate(vals):
                x=QTableWidgetItem(val);x.setToolTip(val if j!=0 else d.hostname or val);t.setItem(i,j,x)
            if self.selected==d.address:chosen=i
        if chosen>=0:t.selectRow(chosen)
        t.blockSignals(False);self.count.setText(f'Dispozitive găsite: {len(self.devices)}')
        if self.selected in self.devices:self.show_detail(self.devices[self.selected])
    def select_device(self):
        row=self.devices_table.currentRow();item=self.devices_table.item(row,0)
        if item:self.selected=item.text();self.show_detail(self.devices.get(self.selected))
    def show_detail(self,d):
        current=self.services.currentRow();prior=self.services.item(current,0);prior=prior.text() if prior else ''
        self.services.setRowCount(0)
        if not d:self.detail.setText('Selectează un dispozitiv');self.detail_desc.setText('Serviciile TCP identificate apar aici.');return
        self.detail.setText(d.address);self.detail_desc.setText(f'{d.hostname or d.role}  •  MAC: {d.mac or "necunoscut"}')
        for p in d.ports:
            name,scheme=service(p);i=self.services.rowCount();self.services.insertRow(i)
            for j,val in enumerate([str(p),name,scheme.upper() if scheme else 'Manual']):self.services.setItem(i,j,QTableWidgetItem(val))
            if str(p)==prior:self.services.selectRow(i)
    def copy_ip(self):
        if self.selected:QApplication.clipboard().setText(self.selected)
    def launch(self,p,scheme):
        if self.selected not in self.devices:return
        addr=self.selected
        try:
            if scheme=='rdp' and os.name=='nt':subprocess.Popen(['mstsc.exe',f'/v:{addr}:{p}'])
            elif scheme=='ssh' and os.name=='nt':subprocess.Popen(['ssh.exe','-p',str(p),addr],creationflags=0x10)
            elif scheme=='smb' and os.name=='nt':subprocess.Popen(['explorer.exe',f'\\\\{addr}'])
            else:
                u=url_for(addr,p,scheme)
                if not u:QMessageBox.information(self,'Acces','Portul nu are un protocol de acces implicit. Folosește Acces manual.');return
                if not QDesktopServices.openUrl(QUrl(u)):QMessageBox.warning(self,'Acces','Nu există client configurat pentru acest protocol.')
        except OSError as e:QMessageBox.warning(self,'Acces',str(e))
    def open_service(self):
        item=self.services.item(self.services.currentRow(),0)
        if not item:return
        p=int(item.text());scheme=service(p)[1]
        if scheme:self.launch(p,scheme)
        else:self.manual(p)
    def manual(self,p=None):
        if self.selected not in self.devices:return
        d=QDialog(self);d.setWindowTitle('Acces la '+self.selected);f=QFormLayout(d);port=QSpinBox();port.setRange(1,65535);port.setValue(p if isinstance(p,int) and not isinstance(p,bool) else 80);proto=QComboBox();proto.addItems(['http','https','ssh','rdp','smb','ftp']);f.addRow('Protocol',proto);f.addRow('Port',port);b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);f.addRow(b)
        if d.exec()==QDialog.DialogCode.Accepted:self.launch(port.value(),proto.currentText())
    def lookup(self):
        if self.selected not in self.devices or self.dns_worker and self.dns_worker.isRunning():return
        self.dns_worker=DNSWorker(self.selected,self);self.dns_worker.result.connect(self.name_ready);self.dns_worker.start()
    def name_ready(self,a,n):
        if a in self.devices:self.devices[a].hostname=n;self.render()
        if not n:QMessageBox.information(self,'DNS','Nu a fost găsit un nume DNS invers pentru '+a)
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Exportă inventarul','CasaHub-network.csv','CSV (*.csv)')
        if path:
            try:export_csv(path,self.devices.values())
            except OSError as e:QMessageBox.warning(self,'Export',str(e))
    def history(self):
        try:rows=json.loads((DATA/'history.json').read_text(encoding='utf-8'))
        except (OSError,ValueError):rows=[]
        dlg=QDialog(self);dlg.setWindowTitle('Istoric scanări');dlg.resize(690,400);l=QVBoxLayout(dlg);t=table(['Data','Rețea','Dispozitive']);l.addWidget(t)
        for i,r in enumerate(rows):
            t.insertRow(i)
            for j,val in enumerate([r['date'],r['network'],str(len(r['devices']))]):t.setItem(i,j,QTableWidgetItem(val))
        def load_selected():
            if self.worker and self.worker.isRunning():return
            i=t.currentRow()
            if i>=0:
                self.devices={d['address']:Device(**d) for d in rows[i]['devices']};self.selected='';self.render();self.show_detail(None);self.status.setText('Rezultate din istoric, nu stare în timp real.');dlg.accept()
        l.addWidget(button('Deschide rezultatele selectate',load_selected,True));dlg.exec()
    def closeEvent(self,e):
        if any(w and w.isRunning() for w in (self.worker,self.route_worker,self.dns_worker)):
            if self.worker and self.worker.isRunning():self.stop_scan()
            self.status.setText('Așteaptă finalizarea verificărilor înainte de închidere.');e.ignore()
        else:e.accept()

def main():
    app=QApplication.instance() or QApplication(sys.argv);app.setStyle('Fusion');w=Window();w.show()
    print('Main window displayed',flush=True)
    return app.exec()
if __name__=='__main__':sys.exit(main())
