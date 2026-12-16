"""Preview only: no engine embedding, no mutation of assets."""
import json,math
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap,QImage
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,QSlider,QSplitter,QPlainTextEdit,QTabWidget,QSizePolicy
class FitImage(QLabel):
    def __init__(self,text=''):
        super().__init__(text);self.img=QImage();self.setAlignment(Qt.AlignmentFlag.AlignCenter);self.setMinimumSize(80,80);self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored);self.setStyleSheet('background:#0b1418;border:1px solid #34454a;border-radius:6px;');self.setScaledContents(False)
    def show_image(self,img):self.img=img;self.refresh()
    def clear_image(self):
        self.img=QImage();self.clear()
    def refresh(self):
        if not self.img.isNull():self.setPixmap(QPixmap.fromImage(self.img.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)))
    def resizeEvent(self,e):super().resizeEvent(e);self.refresh()
class AtlasView(QTabWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.path=None;self.frames=0;self.images={};self.meta={};self.frame=0
        preview=QWidget();v=QVBoxLayout(preview);self.title=QLabel('Selecione um manifest.json');v.addWidget(self.title)
        split=QSplitter(Qt.Orientation.Horizontal);self.albedo=FitImage('Albedo');self.normal=FitImage('Normal');self.player=FitImage('Player');
        for title,img in [('ALBEDO • sRGB',self.albedo),('NORMAL • view XYZ',self.normal),('PLAYER • frame',self.player)]:
            w=QWidget();layout=QVBoxLayout(w);layout.setContentsMargins(3,3,3,3);layout.addWidget(QLabel(title));layout.addWidget(img,1);split.addWidget(w)
        v.addWidget(split,1);controls=QHBoxLayout();self.play=QPushButton('Pausar');self.play.setCheckable(True);self.play.toggled.connect(self.toggle);controls.addWidget(self.play);self.mode=QComboBox();self.mode.addItems(['albedo','normal']);self.mode.currentTextChanged.connect(lambda _:self.render());controls.addWidget(self.mode);self.slider=QSlider(Qt.Orientation.Horizontal);self.slider.setRange(0,0);self.slider.valueChanged.connect(self.seek);controls.addWidget(self.slider,1);self.index=QLabel('—');controls.addWidget(self.index);v.addLayout(controls)
        info=QWidget();iv=QVBoxLayout(info);self.result=QLabel('Sem validação nesta sessão');self.result.setWordWrap(True);iv.addWidget(self.result);self.json=QPlainTextEdit();self.json.setReadOnly(True);iv.addWidget(self.json);self.addTab(preview,'Preview de atlas');self.addTab(info,'Manifesto / Metadados');self.timer=QTimer(self);self.timer.timeout.connect(self.advance)
    def reset(self):
        self.timer.stop();self.path=None;self.frames=0;self.images={};self.meta={};self.slider.setRange(0,0);self.title.setText("Selecione um manifest.json");self.result.setText("Sem validação nesta sessão");self.json.clear();self.index.setText("—");self.albedo.clear_image();self.normal.clear_image();self.player.clear_image()
    def load(self,path):
        path=Path(path).resolve();raw=json.loads(path.read_text(encoding='utf-8'));records={r['mode']:r for r in raw} if isinstance(raw,list) else {k:raw[k] for k in ('albedo','normal')};a=records['albedo'];frames,cols,rows,cell=(a[k] for k in ('frames','cols','rows','cell'));duration=a['duration'];
        if not all(type(x)is int and x>0 for x in (frames,cols,rows,cell)) or frames>cols*rows or cols*rows*cell*cell>64_000_000 or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0:raise ValueError('Manifesto inválido')
        images={}
        for k,name in [('albedo','atlas.png'),('normal','normal.png')]:
            p=(path.parent/records[k].get('file',name)).resolve()
            if p.parent!=path.parent:raise ValueError('Caminho do atlas fora da pasta')
            im=QImage(str(p))
            if im.isNull() or (im.width(),im.height())!=(cols*cell,rows*cell):raise ValueError('PNG inválido: '+str(p))
            images[k]=im
        self.timer.stop();self.path=path;self.meta=a;self.images=images;self.frames=frames;self.frame=0;self.albedo.show_image(images['albedo']);self.normal.show_image(images['normal']);self.slider.setRange(0,frames-1);self.slider.setValue(0);self.title.setText(f'{a.get("clip","—")}  |  {frames} frames  •  {cols}×{rows}  •  {cell}px');self.json.setPlainText(json.dumps(raw,indent=2,ensure_ascii=False));self.result.setText('Sem validação nesta sessão: '+str(path));self.render();self.timer.setInterval(max(1,round(1000*duration/frames)));self.play.setChecked(False);self.timer.start()
    def toggle(self,paused):
        self.play.setText('Animar' if paused else 'Pausar')
        if paused:self.timer.stop()
        elif self.frames:self.timer.start()
    def seek(self,i):self.frame=i;self.render()
    def advance(self):
        if self.frames:self.slider.setValue((self.frame+1)%self.frames)
    def render(self):
        if not self.frames:return
        c=self.meta['cell'];cols=self.meta['cols'];self.player.show_image(self.images[self.mode.currentText()].copy((self.frame%cols)*c,(self.frame//cols)*c,c,c));self.index.setText(f'{self.frame+1}/{self.frames}')
    def validation(self,path,status):
        if self.path==Path(path).resolve():self.result.setText(status+' — '+str(path))
