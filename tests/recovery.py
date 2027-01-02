"""Simulate a sudden exit of an isolated synthetic editor, never the user session."""
import os,sys,subprocess,tempfile
os.environ['QT_QPA_PLATFORM']='offscreen'
import studio
from studio import *
from unittest.mock import patch
app=start();QStandardPaths.setTestModeEnabled(True)

def configure(path):
    studio.SET=QSettings(str(path.parent/'settings.ini'),QSettings.IniFormat)
    return Home()

if len(sys.argv)==2:
    path=Path(sys.argv[1])
    h=configure(path);h.open(path)
    e=h.editor
    e.op('layer',mode='add',kind='Text',at=0,length=48,properties=dict(text='Recover this layer'))
    e.autotimer.start(100)
    QTimer.singleShot(700,lambda:os._exit(73))
    app.exec()
else:
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'Crash.hoshiproject';save(path,new())
        child=subprocess.run([sys.executable,'-m','tests.recovery',str(path)],timeout=20)
        assert child.returncode==73
        assert 'layers' not in read(path)
        h=configure(path)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes) as question:
            h.open(path);assert question.called
        e=h.editor
        assert e.dirty and e.p['layers'][0]['text']=='Recover this layer'
        e.save();assert not Path(str(path)+'.recovery').exists()
        assert 'layers' not in read(str(path)+'.bak')
        assert read(path)['layers'][0]['text']=='Recover this layer'
        pools=(e.timeline.strips.pool,e.play.pool,e.sp.pool,e.jobs);e.dirty=False;e.close();app.processEvents()
        for pool in pools:pool.shutdown()
        thumbnail(path).unlink(missing_ok=True)
        print('PASS timer snapshot, isolated abrupt exit, recovery prompt and backup preservation')
