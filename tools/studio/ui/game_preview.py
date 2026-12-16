"""Passive X11 game monitor, not embedding and not input forwarding."""
import os,shutil
from PySide6.QtCore import QProcess,QTimer,Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QCheckBox
from ui.atlas_view import FitImage
from core.window_discovery import owned_windows
class GamePreview(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.group=0;self.proc=QProcess(self);self.proc.finished.connect(self.discovered);self.proc.errorOccurred.connect(lambda _:self.status.setText('Falha na descoberta X11.'));self.layout=QVBoxLayout(self);self.status=QLabel('Execute Play. O jogo permanece em janela própria.');self.status.setWordWrap(True);self.layout.addWidget(self.status);bar=QHBoxLayout();self.combo=QComboBox();bar.addWidget(self.combo,1);self.refresh=QPushButton('Encontrar janela');self.refresh.clicked.connect(self.discover);bar.addWidget(self.refresh);self.live=QCheckBox('Monitor 8 FPS');self.live.toggled.connect(self.toggle);bar.addWidget(self.live);self.layout.addLayout(bar);self.image=FitImage('Preview nativo passivo');self.layout.addWidget(self.image,1);self.timer=QTimer(self);self.timer.setInterval(125);self.timer.timeout.connect(self.capture);self.finder=QTimer(self);self.finder.setInterval(1500);self.finder.timeout.connect(self.discover);self.combo.currentIndexChanged.connect(self.capture)
    def attach(self,group):
        self.group=group;self.combo.clear();self.image.clear_image()
        if QGuiApplication.platformName()!='xcb' or not shutil.which('wmctrl'):
            self.status.setText('Preview passivo requer sessão X11 (Qt xcb) e wmctrl. Jogo funciona em janela externa.');return
        self.status.setText('Procurando janela do processo de jogo…');self.finder.start();self.discover()
    def discover(self):
        if not self.group or self.proc.state()!=QProcess.ProcessState.NotRunning or QGuiApplication.platformName()!='xcb' or not shutil.which('wmctrl'):return
        self.proc.start('wmctrl',['-lp'])
    def discovered(self,code,_):
        if code or not self.group:return
        rows=owned_windows(bytes(self.proc.readAllStandardOutput()).decode(errors='replace'),self.group);previous=self.combo.currentData();self.combo.blockSignals(True);self.combo.clear()
        for wid,title,pid in rows:self.combo.addItem(f'{title} • PID {pid}',(wid,pid))
        for i in range(self.combo.count()):
            if self.combo.itemData(i)==previous:self.combo.setCurrentIndex(i);break
        self.combo.blockSignals(False)
        if rows:self.finder.stop();self.status.setText('Janela nativa • captura passiva; controles no jogo externo.');self.capture()
    def toggle(self,on):
        if on and self.group:self.timer.start()
        else:self.timer.stop()
    def capture(self,*_):
        item=self.combo.currentData();screen=QGuiApplication.primaryScreen()
        if not self.group or not item or not screen or not hasattr(os,'getpgid'):return
        wid,pid=item
        try:
            if os.getpgid(pid)!=self.group:return
        except OSError:return
        pix=screen.grabWindow(wid)
        if not pix.isNull():self.image.show_image(pix.toImage())
        else:self.status.setText('Captura indisponível. Verifique se a janela está visível e não minimizada.')
    def detach(self):
        self.group=0;self.timer.stop();self.finder.stop();self.live.setChecked(False);self.combo.clear();self.status.setText('Jogo encerrado. Último quadro preservado.')
        if self.proc.state()!=QProcess.ProcessState.NotRunning:self.proc.kill()
