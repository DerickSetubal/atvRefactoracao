"""Run on host with PySide6 installed: offscreen QProcess + cancellation smoke."""
import sys, tempfile, unittest
try:
    from PySide6.QtCore import QCoreApplication,QEventLoop,QTimer
    from core.process_runner import ProcessRunner
except ImportError:
    QCoreApplication=None
@unittest.skipUnless(QCoreApplication,'PySide6 indisponível')
class QtProcess(unittest.TestCase):
    def test_async_and_cancel(self):
        app=QCoreApplication.instance() or QCoreApplication([]);runner=ProcessRunner();lines=[];runner.line.connect(lambda c,s:lines.append((c,s)))
        for args,cancel in [(['-u','-c','import sys; print("HELLO_OK"); print("WARN",file=sys.stderr)'],False),(['-u','-c','import time; print("START"); time.sleep(60)'],True)]:
            loop=QEventLoop();res=[]
            def done(code,stopped):res.append((code,stopped));loop.quit()
            runner.done.connect(done);runner.start(sys.executable,args,tempfile.gettempdir());
            if cancel:QTimer.singleShot(500,runner.stop)
            watchdog=QTimer();watchdog.setSingleShot(True);watchdog.timeout.connect(loop.quit);watchdog.start(8000);loop.exec();watchdog.stop();runner.done.disconnect(done);self.assertTrue(res);self.assertEqual(res[0][1],cancel)
            if not cancel:self.assertEqual(res[0][0],0)
        self.assertTrue(any('HELLO_OK' in s for c,s in lines));self.assertTrue(any(c=='stderr' and 'WARN' in s for c,s in lines))
