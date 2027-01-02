"""A closed project gives its memory back, and the garbage collector stays on the interface thread."""
import gc,os,sys,tempfile,threading,time
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';os.environ['HOSHI_TEST']='1'
scratch=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);root=Path(scratch.name).resolve();os.environ['LOCALAPPDATA']=str(root/'local');(root/'local').mkdir()
from tests.desk import studio,app,QSettings,Home,new,save,film
import tidy
def spin(s):
    a=time.monotonic()
    while time.monotonic()-a<s:app.processEvents();time.sleep(.003)
def main():
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);h=Home();film(root/'Clip.mp4',3);errors=[];sys.excepthook=lambda *a:errors.append(a)
    for i in range(3):save(root/f'P{i}.hoshiproject',new(320,180,30))
    alive=[]
    for r in range(6):
        h.open(root/f'P{r%3}.hoshiproject');e=h.editor;e.load([str(root/'Clip.mp4')]);e.append(list(e.p['media']));e.seek(20);spin(.1);e.dirty=False;e.handover=bool(r%2);e.close();e=None;app.sendPostedEvents(None,52);spin(.3)
        gc.collect();alive.append(sum(type(o).__name__=='Editor' and len(o.__dict__)>12 for o in gc.get_objects()))
    assert max(alive)==0 and not tidy.LEFT,alive;assert not errors,errors
    # A cycle with an interface object, left behind while a worker creates many objects, is destroyed on the interface thread only.
    from PySide6.QtCore import QObject
    c=tidy.Collector(h);where=[]
    class Part(QObject):
        def __del__(self):where.append(threading.current_thread() is threading.main_thread())
    for _ in range(300):p=Part();p.me=p
    del p;t=threading.Thread(target=lambda:[[{} for _ in range(50)] for _ in range(4000)]);t.start();t.join();assert not where
    c.full=99;gc_=[[] for _ in range(5000)];spin(1.2);assert len(where)==300 and all(where),len(where);c.stop();h.close();print('PASS six projects opened and closed, none stays in memory; collection only on the interface thread')
if __name__=='__main__':main()
