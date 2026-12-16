"""MVP desktop: explicit commands, one process at a time, read-only preview."""
import json,sys
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QAction,QColor,QTextCharFormat,QTextCursor
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QSplitter,QPlainTextEdit,QPushButton,QLabel,QToolBar,QFileDialog,QMessageBox,QDialog,QDialogButtonBox,QFormLayout,QSpinBox,QLineEdit,QInputDialog,QTabWidget,QComboBox)
from core.config import DEFAULT,STUDIO,load,save,context,command
from core.process_runner import ProcessRunner
from core.release import guard_release
from ui.atlas_view import AtlasView
from ui.scene_view import SceneView
from ui.game_preview import GamePreview
from ui.project_tree import ProjectTree
class MainWindow(QMainWindow):
    def __init__(self,project=None):
        super().__init__();self.config=load();self.project=None;self.job=None;self.values=None;self.closing=False;self.validation=None;self.setWindowTitle('POLIGLOTA STUDIO • CHRONOS II');self.resize(1440,900);self.runner=ProcessRunner(self);self.runner.line.connect(self.log);self.runner.status.connect(self.set_status);self.runner.done.connect(self.finished);self.runner.started.connect(self.process_started)
        self.actions={};self.make_menus();self.preview=AtlasView();self.scene=SceneView();self.scene.log.connect(self.log);self.game=GamePreview();self.workspace=QTabWidget();self.workspace.addTab(self.scene,"Scene / GLB");self.workspace.addTab(self.game,"Game / Native");self.workspace.addTab(self.preview,"Atlas / QA");self.workspace.setCurrentWidget(self.preview);self.tree=ProjectTree();self.tree.path_activated.connect(self.open_item)
        middle=QSplitter(Qt.Orientation.Horizontal);middle.addWidget(self.tree);middle.addWidget(self.workspace);middle.setSizes([270,1100]);middle.setStretchFactor(1,1)
        console=QWidget();cl=QVBoxLayout(console);cl.setContentsMargins(6,5,6,5);bar=QHBoxLayout();bar.addWidget(QLabel('CONSOLE • stdout / stderr (últimas 20.000 linhas)'));bar.addStretch(1);self.search=QLineEdit();self.search.setPlaceholderText('Buscar no console');self.search.setMaximumWidth(200);self.search.returnPressed.connect(self.find_log);bar.addWidget(self.search)
        for label,fn in [('Limpar',lambda:self.console.clear()),('Copiar tudo',lambda:QApplication.clipboard().setText(self.console.toPlainText())),('Salvar log',self.save_log)]:b=QPushButton(label);b.clicked.connect(fn);bar.addWidget(b)
        cl.addLayout(bar);self.console=QPlainTextEdit();self.console.setReadOnly(True);self.console.setMaximumBlockCount(20000);self.console.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap);cl.addWidget(self.console);root=QSplitter(Qt.Orientation.Vertical);root.addWidget(middle);root.addWidget(console);root.setSizes([650,240]);self.setCentralWidget(root);self.set_status('Idle');self.log('system','Studio externo. Nenhum comando é executado automaticamente.');
        if project:self.set_project(project)
    def act(self,key,label,fn):
        a=QAction(label,self);a.triggered.connect(fn);self.actions[key]=a;return a
    def make_menus(self):
        p=self.menuBar().addMenu('Projeto');p.addAction(self.act('open','Abrir pasta',self.choose_project));p.addAction(self.act('manifest','Abrir manifesto',self.choose_manifest));p.addAction(self.act('config','Configurar comandos',self.edit_config));p.addAction(self.act('backup','Snapshot / Backup',lambda:self.start('backup')));p.addSeparator();p.addAction('Sair',self.close)
        q=self.menuBar().addMenu('Pipeline');q.addAction(self.act('play','Play',lambda:self.start('play')));q.addAction(self.act('stop','Stop',self.runner.stop));q.addAction(self.act('bake','Cook / Bake GLB',self.bake));q.addAction(self.act('validate','Validar atlas',self.validate));q.addAction(self.act('promote','Promover atlas aprovado',self.promote));q.addAction(self.act('export','Build / Exportar',self.export));h=self.menuBar().addMenu('Ajuda');h.addAction('Sobre / Segurança',lambda:QMessageBox.information(self,'Studio','Wrapper externo Linux. Comandos configuráveis e executados como usuário atual. Bake gera candidato; promoção é explícita. A validação estrutural não substitui aprovação visual.'))
        t=QToolBar('Pipeline');t.setMovable(False);self.addToolBar(t)
        for k in ('open','play','stop','bake','validate','backup','export'):t.addAction(self.actions[k])
        self.badge=QLabel('  Idle  ');t.addSeparator();t.addWidget(self.badge)
    def set_status(self,s):
        self.badge.setText('  '+s+'  ');self.badge.setStyleSheet('color:'+{'Idle':'#8dd3bc','Rodando':'#e8c175','Erro':'#ff9999'}.get(s,'white'));busy=self.runner.busy
        for k,a in self.actions.items():a.setEnabled(busy if k=='stop' else (not busy and (self.project is not None or k in ('open','config'))))
        self.statusBar().showMessage((str(self.project) if self.project else 'Nenhum projeto')+'  •  '+s)
    def log(self,channel,s):
        if not hasattr(self,'console'):return
        if channel=='stdout' and self.job=='bake' and s.startswith('CHRONOS_URL '):
            try:self.scene.load(s.split(None,1)[1]);self.workspace.setCurrentWidget(self.scene)
            except Exception as e:self.err(str(e))
        cur=self.console.textCursor();cur.movePosition(QTextCursor.MoveOperation.End);f=QTextCharFormat();upper=s.upper();color='#c4d5d2'
        if any(k in upper for k in ('ERROR','PANIC','FAIL')):color='#ff9797'
        elif any(k in upper for k in ('WARN','WARNING')) or 'WGPU' in upper:color='#e5bf7c'
        elif any(k in upper for k in ('_OK','VALIDATED')):color='#91d9af'
        elif channel=='stderr':color='#e3b0aa'
        elif channel=='system':color='#84c7dc'
        f.setForeground(QColor(color));cur.insertText(f'[{datetime.now():%H:%M:%S}] [{channel}] {s}\n',f);self.console.setTextCursor(cur);self.console.ensureCursorVisible()
    def process_started(self,pid):
        if self.job=='play':self.workspace.setCurrentWidget(self.game);self.game.attach(pid)
    def choose_project(self):
        p=QFileDialog.getExistingDirectory(self,'Abrir matriz POLIGLOTA',str(self.project or Path.home()));
        if p:self.set_project(p)
    def set_project(self,p):
        root=Path(p).expanduser().resolve()
        if not root.is_dir():self.err('Pasta inválida');return
        self.project=root;self.validation=None;self.preview.reset();self.rebuild_tree();self.set_status('Idle');m=root/self.config.get('default_manifest','assets/avis/manifest.json')
        if m.is_file():self.load_atlas(m)
        self.log('system','Projeto: '+str(root))
    def rebuild_tree(self):
        self.tree.populate(self.project)
    def open_item(self,path):
        p=Path(path)
        if p.name=='manifest.json':self.load_atlas(p)
        elif p.suffix.lower()=='.glb':self.bake(p)
    def choose_manifest(self):
        p,_=QFileDialog.getOpenFileName(self,"Abrir manifesto",str(self.project or Path.home()),"JSON (*.json)")
        if p:self.load_atlas(p)
    def load_atlas(self,p):
        try:self.preview.load(p);self.workspace.setCurrentWidget(self.preview);self.validation=None
        except Exception as e:self.err(str(e))
    def err(self,s):self.log('stderr','ERROR '+s);QMessageBox.warning(self,'Studio',s)
    def edit_config(self):
        d=QDialog(self);d.setWindowTitle('studio_config.json • comandos confiáveis');d.resize(850,640);v=QVBoxLayout(d);v.addWidget(QLabel('program + args (argv, sem shell implícito). Só execute comandos que você conhece.'));editor=QPlainTextEdit(DEFAULT.read_text(encoding='utf-8'));v.addWidget(editor);b=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);v.addWidget(b);b.rejected.connect(d.reject);b.accepted.connect(d.accept)
        if d.exec():
            try:data=json.loads(editor.toPlainText());save(data);self.config=load();self.log('system','Configuração atualizada.')
            except Exception as e:self.err(str(e))
    def find_log(self):
        term=self.search.text().strip()
        if term and not self.console.find(term):
            cursor=self.console.textCursor();cursor.movePosition(QTextCursor.MoveOperation.Start);self.console.setTextCursor(cursor);self.console.find(term)
    def save_log(self):
        p,_=QFileDialog.getSaveFileName(self,'Salvar console',str(Path.home()/('studio_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.txt')),'Texto (*.txt)');
        if p:
            try:Path(p).write_text(self.console.toPlainText(),encoding='utf-8')
            except OSError as e:self.err(str(e))
    def start(self,key,values=None):
        if not self.project or self.runner.busy:return
        try:
            self.values=values if values is not None else context(self.project,self.config);p,args,cwd=command(self.config,key,self.values);self.job=key
            if key=='bake' and str(STUDIO/'baker/server.py') in args and '--no-browser' not in args:args.append('--no-browser')
            self.runner.start(p,args,cwd)
        except Exception as e:self.job=None;self.err(str(e));self.set_status('Erro')
    def bake(self,glb=None):
        if not self.project or self.runner.busy:return
        if not isinstance(glb,Path):
            p,_=QFileDialog.getOpenFileName(self,'Selecionar GLB',str(self.project),'glTF binário (*.glb)');
            if not p:return
            glb=Path(p)
        d=QDialog(self);d.setWindowTitle('CHRONOS • Cook candidato');f=QFormLayout(d);f.addRow('GLB',QLabel(glb.name));widgets={}
        for key,default,lo,hi in [('cell',512,64,1024),('cols',6,1,16),('rows',6,1,16),('frames',32,1,256)]:w=QSpinBox();w.setRange(lo,hi);w.setValue(default);widgets[key]=w;f.addRow(key,w)
        clip=QLineEdit('Bird|air_fly_A0');f.addRow('Clipe exato',clip);f.addRow(QLabel('AVIS atual exige 512 / 6×6 / 32 / 1s. Outras grades são candidatos genéricos.'));b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);f.addRow(b)
        if not d.exec():return
        import uuid
        out=self.project/'.studio/candidates'/('cook_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]);v=context(self.project,self.config,glb=glb.resolve(),output=out,manifest=out/'manifest.json',clip=clip.text().strip(),**{k:w.value() for k,w in widgets.items()});self.start('bake',v)
    def validate(self):
        if not self.project:return
        m=self.preview.path
        if m is None:
            p,_=QFileDialog.getOpenFileName(self,'Manifesto',str(self.project),'JSON (*.json)');
            if not p:return
            m=Path(p);self.load_atlas(m)
        self.validation=None;self.start('validate',context(self.project,self.config,manifest=m))
    def promote(self):
        p=self.preview.path
        if not p or self.validation!=p:self.err('Valide o candidato nesta sessão antes de promover.');return
        if QMessageBox.question(self,'Promover','Você aprovou visualmente o atlas? Encerrou todas as instâncias do motor? A promoção altera apenas assets/avis, guardando o par anterior.')!=QMessageBox.StandardButton.Yes:return
        self.start('promote',context(self.project,self.config,manifest=p))
    def export(self):
        parent=QFileDialog.getExistingDirectory(self,'Pasta pai do release (novo diretório será criado)',str(Path.home()))
        if not parent:return
        name='POLIGLOTA_'+datetime.now().strftime('%Y%m%d_%H%M%S');name,ok=QInputDialog.getText(self,'Release','Nome do novo diretório:',text=name)
        if not ok:return
        if not name or Path(name).name!=name or name in ('.','..'):self.err('Nome inválido');return
        out=Path(parent).resolve()/name
        if out.exists():self.err('Saída existente: use novo nome');return
        self.start('build',context(self.project,self.config,release_dir=out))
    def finished(self,code,cancelled):
        key=self.job;v=self.values;self.job=None
        if key=='play':self.game.detach()
        elif key=='bake':self.scene.clear()
        self.log('system',f'{key}: exit={code}'+(' (cancelado)' if cancelled else ''))
        if self.closing:QTimer.singleShot(0,self.close);return
        if cancelled or code!=0:
            if key=='validate' and v:self.preview.validation(v['manifest'],'FAIL / CANCELADO');self.validation=None
            return
        if key=='bake':
            m=Path(v['manifest']);self.load_atlas(m);self.start('validate',v)
        elif key=='validate':self.validation=Path(v['manifest']).resolve();self.preview.validation(v['manifest'],'VALIDATED — estrutura; confira visualmente')
        elif key=='build':self.start('export',v)
        elif key=='export':
            try:guard_release(v['release_dir']);self.log('system','RELEASE_OK — sem masters: '+v['release_dir'])
            except Exception as e:self.err(str(e));self.set_status('Erro')
        elif key=='promote':self.load_atlas(self.project/'assets/avis/manifest.json');self.rebuild_tree()
    def closeEvent(self,e):
        if self.runner.busy:
            if not self.closing and QMessageBox.question(self,'Sair','Encerrar o processo atual e sair?')==QMessageBox.StandardButton.Yes:self.closing=True;self.runner.stop()
            e.ignore();return
        e.accept()
