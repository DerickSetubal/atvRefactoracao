"""Trusted localhost CHRONOS preview. No renderer/runtime dependency."""
from urllib.parse import urlsplit
from PySide6.QtCore import QUrl, Signal
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QPushButton
try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
except ImportError:
    QWebEngineView=None

if QWebEngineView:
    class LocalPage(QWebEnginePage):
        message=Signal(str,str)
        def __init__(self,parent=None):super().__init__(parent);self.allowed=None
        def acceptNavigationRequest(self,url,kind,isMainFrame):
            return (url.toString()=='about:blank' or (url.scheme(),url.host(),url.port())==self.allowed)
        def javaScriptConsoleMessage(self,level,message,line,source):
            self.message.emit('webgl',f'{level.name}: {message} (linha {line})')

class SceneView(QWidget):
    log=Signal(str,str)
    def __init__(self,parent=None):
        super().__init__(parent);self.url=None;self.view=None;self.layout=QVBoxLayout(self);self.info=QLabel('Selecione Cook / Bake GLB para abrir a cena. A orientação não altera o master.');self.info.setWordWrap(True);self.layout.addWidget(self.info);self.external=QPushButton('Abrir no navegador externo');self.external.setEnabled(False);self.external.clicked.connect(self.open_external);self.layout.addWidget(self.external)
        self.layout.addStretch(1)
    @property
    def available(self):return QWebEngineView is not None
    def load(self,url):
        u=urlsplit(url)
        if u.scheme!='http' or u.hostname!='127.0.0.1' or not u.port or u.username or u.password:raise ValueError('URL CHRONOS inválida')
        self.url=url;self.external.setEnabled(True)
        if not self.available:self.info.setText('Qt WebEngine ausente. Use navegador externo.');self.open_external();return
        if self.view is None:
            self.view=QWebEngineView(self);self.page=LocalPage(self.view);self.page.message.connect(self.log);self.view.setPage(self.page);self.layout.insertWidget(1,self.view,1)
        self.page.allowed=('http','127.0.0.1',u.port);self.view.load(QUrl(url));self.info.setText('CHRONOS • arraste para orbitar ou rotacionar; ajuste Y/X/Z; gere candidato.')
    def open_external(self):
        from PySide6.QtGui import QDesktopServices
        if self.url:QDesktopServices.openUrl(QUrl(self.url))
    def clear(self):
        if self.view:self.view.setUrl(QUrl('about:blank'))
        self.url=None;self.external.setEnabled(False);self.info.setText('Job CHRONOS encerrado. Consulte o atlas e os logs.')
