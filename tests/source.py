"""Source monitor: marks, parts, insert, overwrite and dragging a range. Real editor, invisible."""
import os,sys,tempfile,time,json
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(50,exit=True)
from PySide6.QtCore import QSettings,QPointF,Qt
from PySide6.QtGui import QDropEvent,QDragMoveEvent
import studio,editing
from studio import start,Home,save,new
from engine.media import probe
from tests.desk import film
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.002)
def main(root,shots=None):
    film(root/'a.mp4',4);film(root/'b.mp4',3);p=new()
    for k in 'ab':p['media'][k]=probe(root/(k+'.mp4'),30)
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'p.hoshiproject',p);h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.resize(1500,850);e.show();spin(.3);tl=e.timeline
    row=lambda k:next(i for i in range(e.media.count()) if e.media.item(i).data(Qt.UserRole)==k);clips=lambda:sorted(((c['track'],c['at'],c['length'],c['start']) for c in e.p['clips']))
    e.panels.open(e.sourceDock);e.media.setCurrentRow(row('a'));spin();assert e.source_id=='a' and (e.source_in,e.source_out)==(0,120)
    e.sseek(30);editing.srcmark(e,True);e.sseek(59);editing.srcmark(e,False);assert (e.source_in,e.source_out)==(30,60) and e.source_range.text()=='00:00:01:00',e.source_range.text()
    if shots:spin(.5);e.src.grab().save(shots+'/source.png')
    # Marks stay with their file.
    e.media.setCurrentRow(row('b'));assert (e.source_in,e.source_out)==(0,90);e.media.setCurrentRow(row('a'));assert (e.source_in,e.source_out,e.sf)==(30,60,30)
    # Marking an In behind the Out keeps the new mark.
    e.sseek(80);editing.srcmark(e,True);assert (e.source_in,e.source_out)==(80,120);e.sseek(30);editing.srcmark(e,True);e.sseek(59);editing.srcmark(e,False);assert (e.source_in,e.source_out)==(30,60)
    e.seek(0);e.source_part.setCurrentIndex(0);editing.change(e,'insert',e.source_part.currentData());assert clips()==[('A1',0,30,30),('V1',0,30,30)],clips()
    e.seek(0);editing.change(e,'insert','video');assert ('V1',0,30,30) in clips() and ('V1',30,30,30) in clips() and sum(c[0]=='A1' for c in clips())==1,clips();e.undo()
    e.seek(10);editing.change(e,'overwrite','audio');assert [c for c in clips() if c[0]=='V1']==[('V1',0,30,30)] and ('A1',10,30,30) in clips() and ('A1',0,10,30) in clips(),clips();e.undo()
    # Dragging uses the marked range, shows where it lands and never covers a clip.
    from editing import Grip
    def drop(part,track,frame):
        e.source_part.setCurrentIndex([v for _,v in editing.PARTS].index(part));m=e.src.findChild(Grip).data();tl.fit();tl.grab();y=tl.rows()[track][0]+8;x=tl.x(frame)
        tl.dragMoveEvent(QDragMoveEvent(QPointF(x,y).toPoint(),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));ghost=list(tl.incoming);tl.dropEvent(QDropEvent(QPointF(x,y),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));return ghost
    n=len(clips());ghost=drop(None,'V1',5);assert len(clips())==n+2 and len(ghost)==2 and all(v[2]==30 for v in ghost);spans=[c for c in clips() if c[0]=='V1'];assert all(a[1]+a[2]<=b[1] for a,b in zip(spans,spans[1:])),spans;e.undo();assert len(clips())==n
    drop('audio','V1',40);assert len(clips())==n+1 and sum(c[0]=='V1' for c in clips())==1;e.undo();drop('video','V1',40);assert sum(c[0]=='V1' for c in clips())==2 and sum(c[0]=='A1' for c in clips())==1;e.undo()
    editing.srcclear(e);assert (e.source_in,e.source_out)==(0,120) and 'a' not in e.source_marks
    e.save();e.close();h.close();print('PASS source marks, parts, insert, overwrite and dragging a range')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),*sys.argv[1:])
