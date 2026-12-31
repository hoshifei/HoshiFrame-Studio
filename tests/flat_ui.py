"""The 2D workspace through its real widgets: canvas, handles, guides, properties, keys and SVG import. A folder argument keeps screenshots."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');home=tempfile.mkdtemp();os.environ['LOCALAPPDATA']=home
from PySide6.QtCore import QSettings,Qt,QPointF,QPoint
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
import studio
from studio import start,Home,save,new
from engine import worker,scenes3d
from engine.flat_templates import FLAT_TEMPLATES
from tests.flat import SVG
import faulthandler;faulthandler.cancel_dump_traceback_later();faulthandler.dump_traceback_later(85,exit=True)
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.004)
def until(fn,seconds=12,what=''):
    stop=time.monotonic()+seconds
    while not fn():
        assert time.monotonic()<stop,('timeout',what);app.processEvents();time.sleep(.004)
def main(root,shots):
    studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';save(path,new(1920,1080));h=Home();h.open(path);e=h.live.editor;e.show();spin();e.resize(1600,900);spin(.3)
    grab=lambda n:shots and (spin(.3),e.grab().save(str(Path(shots)/f'{n}.png')));s=e.flat;c=s.view;e.switch_page('Creative Coding');e.coding_hub.mode('flat');spin(.2);assert s.text.isVisible() and c.isVisible() and not e.coding.text.isVisible();grab('flat_empty')
    text=lambda:s.layer()['scene'];settled=lambda:s.ahead is None and not s.painter.busy and not s.painter.waiting
    def rest(what=''):spin(.05);until(settled,what=what);spin(.3);until(settled,what=what)
    for name in FLAT_TEMPLATES:s.create(name);rest(name);assert s.layer()['name']==name and s.scene and c.shot and 'Ready' in s.console.item(0).text(),(name,s.console.item(0).text())
    s.create('Lower third');rest();e.seek(s.layer()['at']+75);rest();s.select('name');rest();grab('flat_plate')
    s.create('Empty');rest();v=s.layer();e.seek(v['at']);rest();at=lambda x,y:c.to((x,y)).toPoint()
    def drag(a,b,mod=Qt.NoModifier):
        QTest.mousePress(c,Qt.LeftButton,mod,a);n=6
        for i in range(1,n+1):
            q=QPoint(a.x()+(b.x()-a.x())*i//n,a.y()+(b.y()-a.y())*i//n);app.sendEvent(c,studio.QMouseEvent(studio.QEvent.MouseMove,QPointF(q),c.mapToGlobal(QPointF(q)),Qt.NoButton,Qt.LeftButton,mod)) if hasattr(studio,'QMouseEvent') else QTest.mouseMove(c,q);app.processEvents()
        QTest.mouseRelease(c,Qt.LeftButton,mod,b);rest('drag')
    # Click chooses, drag moves, and both are one undo step and one revision each.
    n=len(e.history);r=len(s.layer().get('revisions',[]));QTest.mouseClick(c,Qt.LeftButton,Qt.NoModifier,at(960,540));rest();assert s.chosen=='disc',s.chosen
    drag(at(960,540),at(960+233,540+97),Qt.AltModifier);q=s.now('position');assert abs(q[0]-1193)<4 and abs(q[1]-637)<4,q;assert len(e.history)==n+1 and len(s.layer()['revisions'])==(r+1 if r else 2),(n,len(e.history))
    # Without Alt it holds on to the middle of the canvas.
    drag(at(*q),at(960+5,540-4));assert s.now('position')==[960,540],s.now('position');assert not c.guides
    hand=c.handles();drag(hand['se'].toPoint(),(hand['se']+(hand['se']-c.to((960,540)))).toPoint());k=s.now('scale');assert abs(k[0]-2)<.05 and k[0]==k[1],k
    hand=c.handles();drag(hand['turn'].toPoint(),(c.to((960,540))+QPointF(200,3)).toPoint(),Qt.ShiftModifier);assert s.now('rotation')==90,s.now('rotation')
    c.setFocus();[QTest.keyClick(c,Qt.Key_Right) for _ in range(3)];QTest.keyClick(c,Qt.Key_Down,Qt.ShiftModifier);rest();assert s.now('position')==[963,550],s.now('position');f=e.f;assert f==e.f
    s.align(0,None);rest();assert abs(min(x for x,_ in c.box()[0]))<1,c.box()[0];s.align(.5,.5);rest();assert all(abs(a-b)<.6 for a,b in zip(s.now('position'),(960,540)))
    # A key at one time and another value later: the property moves, and the canvas writes keys.
    s.key_here('position');rest();e.seek(v['at']+60);rest();drag(at(960,540),at(1300,700),Qt.AltModifier);assert len(s.animated('position')[0])==2,text();e.seek(v['at']+30);rest();q=s.now('position');assert 1000<q[0]<1290,q
    # Properties and objects that belong to each other.
    s.append('rect((300, 300), position=(500, 300), fill="red", name="red")\ncircle(150, position=(500, 300), name="hole")','Added');rest();s.select('red');rest();s.fields['mask'].done.emit('hole');rest();assert 'mask="hole"' in text() and s.scene.names['red'].props['mask'].name=='hole',text();s.fields['fill'].done.emit('#00ff00');rest();s.fields['shadow_offset'];assert '#00ff00' in text();s.fields['mask'].done.emit('');rest();assert s.scene.names['red'].props.get('mask') is None,text()
    # A second click at the same place goes to what lies below.
    p=at(500,300);s.select(None);rest();QTest.mouseClick(c,Qt.LeftButton,Qt.NoModifier,p);rest();a=s.chosen;QTest.mouseClick(c,Qt.LeftButton,Qt.NoModifier,p);rest();assert {a,s.chosen}=={'red','hole'},(a,s.chosen)
    # A place made by a formula is never overwritten by a drag.
    s.append('star(5, 60, position=(200 + 20 * t, 200), name="mover")','Added');rest();s.select('mover');rest();t=text();b=c.box()[1];drag(at(*b),at(b[0]+90,b[1]));assert text()==t
    # Zoom keeps the point under the pointer, Home shows everything.
    p=QPointF(at(700,400));x=c.back(p);ev=QWheelEvent(p,c.mapToGlobal(p),QPoint(),QPoint(0,360),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False);app.sendEvent(c,ev);y=c.back(p);assert c.zoom>1.4 and abs(x[0]-y[0])<.5 and abs(x[1]-y[1])<.5;rest();c.safe=c.lines=True;grab('flat_zoom');QTest.keyClick(c,Qt.Key_Home);assert c.zoom==1
    # SVG, as lines and as one picture. Warnings are shown.
    f=root/'logo.svg';f.write_text(SVG,'utf8');s.use_svg(str(f),True);rest();assert 'logo' in s.scene.names and 'left' in s.scene.names,text();until(lambda:any('Scripts' in s.console.item(i).text() for i in range(s.console.count())),what='warnings');s.use_svg(str(f),False);rest();assert 'svg("logo 2"' in text() and s.layer()['assets']['logo 2']['kind']=='drawing';grab('flat_svg')
    # A wrong text stays in the editor, names its line and changes nothing.
    n=len(e.history);s.text.replace(text()+'circle(oops)\n');until(lambda:'oops' in s.console.item(0).text(),what='error');assert len(e.history)==n;s.reset();rest()
    # Undo comes back through the same workspace, and the layer is one like all others.
    t=text();s.delete() if s.chosen else None;rest();e.undo();rest();assert text()==t;s.film('scene');spin(.3);assert e.p['layers'][-1]['kind']=='Code'
    e.canvas.selected=v['id'];e.coding_hub.mode('scene');s.leave();e.save();e.really=True;e.close();spin(.2);worker.close();print('PASS flat_ui');sys.stdout.flush();os._exit(0)
if __name__=='__main__':main(Path(tempfile.mkdtemp()),sys.argv[1] if len(sys.argv)>1 else None)
