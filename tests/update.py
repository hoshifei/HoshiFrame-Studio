"""An update replaces the program files while HoshiFrame is open. The connection window must keep working.
This is the failure 'cannot import name STUDIO from bridge.session'. It runs the real start-up code and clicks the real buttons."""
import os,sys,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
CHILD='''
import os,sys,time,faulthandler,functools
print=functools.partial(print,flush=True)
from pathlib import Path
faulthandler.dump_traceback_later(25,exit=True)
sys.path.insert(0,os.getcwd())
import studio,build
from PySide6.QtCore import QSettings,QTimer
from PySide6.QtWidgets import QApplication,QPushButton,QMessageBox
from engine.project import new,save
root=Path(sys.argv[1]);old=sys.argv[2]=='old'
studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root))
if old:build.load=lambda:None # v0.1.6 and earlier loaded parts on first use.
seen=[];real=studio.unhandled
def unhandled(kind,exc,tb):
    seen.append(repr(exc))
    QTimer.singleShot(100,lambda:app.activeModalWidget() and app.activeModalWidget().reject());real(kind,exc,tb)
studio.unhandled=unhandled
sys.excepthook=lambda *a:(__import__('traceback').print_exception(*a),os._exit(1))
app,home=studio.launch(show=False);hook=sys.excepthook;path=root/'A.hoshiproject';save(path,new());home.open(path);e=home.live.editor
# The update: a symbol gets a new name in every file that uses it, as in v0.1.5 to v0.1.6.
for name in ('bridge/session.py','bridge/settings.py','bridge/live.py'):f=Path(name);f.write_text(f.read_text(encoding='utf8').replace('STUDIO','EVERYWHERE'),encoding='utf8')
from bridge import session
def click(button,inside):
    got=[]
    def look():
        w=app.activeModalWidget()
        if w:
            try:got.append(inside(w))
            finally:w.reject()
    timers=[QTimer.singleShot(ms,look) for ms in (300,)];button.click();return got
def window(w):
    from PySide6.QtWidgets import QCheckBox,QComboBox
    w.toggle.setChecked(True)
    for level in ('Read Only','Edit with Review','Full Editing Access'):w.mode.setCurrentText(level);w.update_access();assert home.live.level==level
    w.keep.setCurrentIndex(2);w.update_access();assert session.STUDIO in w.values[1] or session.STUDIO in w.values[0],w.values
    for name in [w.client.itemText(i) for i in range(w.client.count())]:w.client.setCurrentText(name);assert w.values[0] and w.values[1]
    old=home.live.token;w.renew();assert home.live.token!=old
    w.toggle.setChecked(False);return type(w).__name__
names=('Connection and access…','Access…');buttons=[b for b in e.findChildren(QPushButton) if b.text() in names];assert len(buttons)==2,[b.text() for b in buttons]
for b in buttons:
    got=click(b,window)
    if old:assert not got and seen,(got,seen);print('REPRODUCED',seen[0]);break
    assert got==['Settings'] and not seen,(b.text(),got,seen)
if not old:
    home.look_update();assert build.changed() and e.update_note.isVisibleTo(e) and home.update_note;assert click(e.update_note,lambda w:type(w).__name__)==['QMessageBox']
    assert sys.modules['studio'] is studio;print('WORKS')
e.dirty=False;e.close();home.close();app.processEvents();os._exit(0)
'''
def run(folder,mode):
    app=folder/mode;app.mkdir()
    for part in ('*.py','*.ico','*.md'):
        for f in ROOT.glob(part):shutil.copy(f,app)
    for d in ('engine','bridge'):shutil.copytree(ROOT/d,app/d,ignore=shutil.ignore_patterns('__pycache__'))
    (folder/'data'/mode).mkdir(parents=True);env=dict(os.environ,QT_QPA_PLATFORM='offscreen',HOSHI_TEST='1',HOSHI_LOGS=str(folder/'logs'),LOCALAPPDATA=str(folder/'data'),PYTHONDONTWRITEBYTECODE='1')
    r=subprocess.run([sys.executable,'-W','ignore','-c',CHILD,str(folder/'data'/mode),mode],cwd=app,env=env,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=40);return r.stdout,r.stderr
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        out,err=run(Path(d),'old');assert 'REPRODUCED ImportError' in out and "cannot import name" in out,(out,err[-1500:]);print(out.strip().splitlines()[-1])
        out,err=run(Path(d),'now');assert 'WORKS' in out,(out,err[-3000:]);print('PASS connection window after an update under a running application')
