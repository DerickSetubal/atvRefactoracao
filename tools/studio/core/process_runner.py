"""Qt async process lifecycle, UTF-8 streaming, and platform-specific cancellation."""
import codecs, os, signal, sys
from pathlib import Path
from PySide6.QtCore import QObject,QProcess,QTimer,Signal
class ProcessRunner(QObject):
    line=Signal(str,str); status=Signal(str); done=Signal(int,bool); started=Signal(int)
    def __init__(self,parent=None):
        super().__init__(parent);self.proc=QProcess(self);self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(lambda:self._read('stdout'));self.proc.readyReadStandardError.connect(lambda:self._read('stderr'))
        self.proc.finished.connect(self._finished);self.proc.errorOccurred.connect(self._error);self.proc.started.connect(self._started)
        self._active=False;self._cancel=False;self._pid=0;self._buffers={};self._dec={};self._generation=0
    @property
    def busy(self):return self._active
    def start(self,program,args,cwd):
        if self.busy:raise RuntimeError('Processo já ativo')
        self._active=True;self._cancel=False;self._pid=0;self._generation+=1
        self._buffers={k:'' for k in ('stdout','stderr')};self._dec={k:codecs.getincrementaldecoder('utf-8')('replace') for k in self._buffers}
        self.proc.setWorkingDirectory(cwd);self.line.emit('system',f'$ {program} {args!r}\n  cwd: {cwd}');self.status.emit('Rodando')
        if os.name=='nt':
            self.proc.start(program,args)
        else:
            self.proc.start(sys.executable,['-u',str(Path(__file__).with_name('exec_group.py')),program,*args])
    def _started(self):
        self._pid=int(self.proc.processId())
        if self._cancel:self._signal(signal.SIGTERM)
        else:self.started.emit(self._pid)
    def _read(self,key,final=False):
        if key not in self._dec:return
        arr=self.proc.readAllStandardOutput() if key=='stdout' else self.proc.readAllStandardError()
        s=self._buffers[key]+self._dec[key].decode(bytes(arr),final=final);lines=s.split('\n');self._buffers[key]=lines.pop()
        for line in lines:self.line.emit(key,line.rstrip('\r'))
        if final and self._buffers[key]:self.line.emit(key,self._buffers[key]);self._buffers[key]=''
        elif len(self._buffers[key])>8192:self.line.emit(key,self._buffers[key]);self._buffers[key]=''
    def _signal(self,sig):
        pid=self._pid
        try:
            if os.name=='posix' and pid>0 and hasattr(os,'getpgid') and hasattr(os,'killpg') and os.getpgid(pid)==pid:os.killpg(pid,sig)
            elif self.proc.state()!=QProcess.ProcessState.NotRunning:
                self.proc.terminate() if sig==signal.SIGTERM else self.proc.kill()
        except ProcessLookupError:pass
    def stop(self):
        if not self.busy:return
        self._cancel=True;self.line.emit('system','Cancelando processo e grupo…');self._signal(signal.SIGTERM);generation=self._generation
        QTimer.singleShot(2500,lambda:self._force(generation))
    def _force(self,generation):
        if self.busy and generation==self._generation:
            if os.name=='posix' and hasattr(signal,'SIGKILL'):self._signal(signal.SIGKILL)
            elif self.proc.state()!=QProcess.ProcessState.NotRunning:self.proc.kill()
    def _finished(self,code,exitstatus):
        if not self.busy:return
        for key in ('stdout','stderr'):self._read(key,True)
        # On cancellation, remove remaining descendants of this private group.
        if self._cancel and self._pid>0 and os.name=='posix' and hasattr(os,'killpg'):
            try:os.killpg(self._pid,signal.SIGKILL)
            except ProcessLookupError:pass
        if exitstatus==QProcess.ExitStatus.CrashExit and code==0:code=1
        self._complete(code)
    def _error(self,error):
        self.line.emit('stderr','ERROR QProcess: '+self.proc.errorString())
        if error==QProcess.ProcessError.FailedToStart and self.busy:self._complete(127)
    def _complete(self,code):
        cancelled=self._cancel;self._active=False;self._pid=0;self.status.emit('Idle' if code==0 or cancelled else 'Erro');self.done.emit(code,cancelled)
