"""Timeline navigation: zoom, track heights, targets, keyframe lanes and keys, used through real mouse and key events."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
from PySide6.QtTest import QTest
from PySide6.QtCore import QSettings,QPoint,QPointF,Qt
from PySide6.QtGui import QWheelEvent
import studio,workspace
from studio import start,Home,save,new
from engine.project import edit
from timeline import HEAD,RULER,KEYS
import faulthandler;faulthandler.dump_traceback_later(40,exit=True) # A dialog that waits for an answer must not hang the test.
app=start()
def spin(s=.12):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.002)
def main(root,shots):
    from PIL import Image
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';p=new();Image.new('RGB',(640,360),'#336699').save(root/'a.png')
    p['media']['m']=dict(path=str(root/'a.png'),kind='image',width=640,height=360,frames=300,audio=False)
    p=edit(p,[dict(action='append',media='m',track='V1',at=0)]);save(path,p);h=Home();h.open(path);e=h.live.editor;e.resize(1366,768);e.show();spin(.4);t=e.timeline;c=e.p['clips'][0]['id'];n=e.p['clips'][0]['length']
    def wheel(x,y,delta,mods=Qt.NoModifier):t.wheelEvent(QWheelEvent(QPointF(x,y),t.mapToGlobal(QPointF(x,y)),QPoint(),QPoint(0,delta),Qt.NoButton,mods,Qt.NoScrollPhase,False));spin(.02)
    # The frame below the mouse stays in place while zooming.
    x=HEAD+400;f=t.frame(x);wheel(x,80,120,Qt.ControlModifier);wheel(x,80,120,Qt.ControlModifier);assert abs(t.frame(x)-f)<=1,(f,t.frame(x))
    # The buttons zoom around the visible playhead.
    e.seek(t.frame(x));spin();a=t.x(e.f);e.zoom(1.4);assert abs(t.x(e.f)-a)<=2
    row=t.row;wheel(300,80,120,Qt.AltModifier);assert t.row>row;t.tall.setValue(100);assert t.row==100;QTest.keyClick(e,Qt.Key_Down,Qt.AltModifier);assert t.row==92,t.row;t.set_height(60)
    # One track by its edge, all tracks with Shift.
    y,hh=t.rows()['V1']
    def drag(a,b,mods=Qt.NoModifier):
        QTest.mousePress(t,Qt.LeftButton,mods,QPoint(*a))
        for i in range(1,5):
            from PySide6.QtGui import QMouseEvent
            from PySide6.QtCore import QEvent
            q=QPointF(a[0]+(b[0]-a[0])*i/4,a[1]+(b[1]-a[1])*i/4);t.mouseMoveEvent(QMouseEvent(QEvent.MouseMove,q,t.mapToGlobal(q),Qt.NoButton,Qt.LeftButton,mods))
        QTest.mouseRelease(t,Qt.LeftButton,mods,QPoint(*b));spin(.05)
    drag((60,y+hh-1),(60,y+hh+39));assert abs(t.height_of('V1')-100)<=2 and t.height_of('V2')==60,t.heights
    y,hh=t.rows()['V1'];drag((60,y+hh-1),(60,y+hh-21),Qt.ShiftModifier);assert t.height_of('V2')==t.height_of('V1'),(t.heights,t.row);t.set_height(46)
    # A click on a track name makes it the target.
    y,_=t.rows()['V2'];QTest.mouseClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(18,y+10));assert e.video_target.currentText()=='V2'
    # Zoom to selection and back.
    e.select(c);QTest.keyClick(e,Qt.Key_F,Qt.ShiftModifier);spin(.05);assert t.x(0)>=HEAD and t.x(n)<=t.width() and t.x(n)-t.x(0)>t.view()*.85;t.show_range(50,80);assert abs(t.frame(HEAD)-49)<=1 and abs(t.frame(t.width())-81)<=2,(t.frame(HEAD),t.frame(t.width()));t.fit()
    # Keyframe lanes.
    assert e.apply([dict(action='keyframe',id=c,key='scale',at=30,value=100),dict(action='keyframe',id=c,key='scale',at=90,value=180),dict(action='ease',id=c,property='scale',frame=30,ease='Ease in'),dict(action='keyframe',id=c,key='x',at=60,value=10)])
    e.select(c);before=t.content();y,_=t.rows()['V1'];QTest.mouseClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(40,y+10));spin();assert t.open=={'V1'} and set(t.keyed('V1'))=={'scale','x'} and t.content()==before+2*KEYS;t.repaint();e.grab();assert len(t.points)==3,t.points
    if shots:e.grab().save(str(shots/'lanes.png'))
    r,_,name,f=next(v for v in t.points if v[2:]==('scale',30));e.snap=False;q=r.center();to=t.x(45);drag((q.x(),q.y()),(to,q.y()));keys=e.p['clips'][0]['keys']['scale'];moved=next(int(k) for k in keys if k!='90');assert abs(moved-45)<=1 and keys[str(moved)]==100 and e.p['clips'][0]['ease']['scale']=={str(moved):'Ease in'},(keys,e.p['clips'][0].get('ease'))
    e.undo();assert '30' in e.p['clips'][0]['keys']['scale'],'one undo step';e.grab()
    # A key cannot fall on another one. The project stays as it was.
    now=e.p;r=next(v[0] for v in t.points if v[2:]==('scale',30));q=r.center();drag((t.x(30),q.y()),(t.x(90),q.y()));assert e.p==now,(e.p['clips'][0]['keys'],now['clips'][0]['keys'],t.hint,q)
    # Double-click adds a key with the value that is shown there.
    y=q.y();QTest.mouseDClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(t.x(60),y));spin(.1);keys=e.p['clips'][0]['keys']['scale'];k=next(int(v) for v in keys if v not in ('30','90'));assert abs(k-60)<=1 and 100<keys[str(k)]<180,keys
    e.seek(0);QTest.keyClick(e,Qt.Key_Right,Qt.AltModifier);assert e.f==30,e.f;QTest.keyClick(e,Qt.Key_Right,Qt.AltModifier);assert e.f in (k,60),e.f;QTest.keyClick(e,Qt.Key_Left,Qt.AltModifier);assert e.f==30
    m=t.key_menu(c,'scale',30);next(a for a in m.actions() if a.text()=='Delete keyframe').trigger();assert '30' not in e.p['clips'][0]['keys']['scale']
    # Clips and drops still find their track below opened lanes.
    y,hh=t.rows()['A1'];assert t.track_at(y+5)=='A1' and t.track_at(y-3)=='V1'
    for page in workspace.LAYOUTS:
        e.switch_page(page);spin(.05);assert t.isVisible() and t.slider.isVisible() and t.tall.isVisible() and t.bar.isVisible(),page
    e.save();e.close();h.close();print('PASS timeline navigation, track heights and keyframe lanes')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),Path(sys.argv[1]) if len(sys.argv)>1 else None)
