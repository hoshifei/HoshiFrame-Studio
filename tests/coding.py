"""The Creative Coding workspace through its real widgets. A folder argument keeps screenshots."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
from PySide6.QtCore import QSettings,Qt,QPoint,QPointF
from PySide6.QtTest import QTest
import studio
from studio import start,Home,save,new
import faulthandler;faulthandler.dump_traceback_later(100,exit=True)
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.004)
def until(fn,seconds=12,what=''):
    stop=time.monotonic()+seconds
    while not fn():
        assert time.monotonic()<stop,('timeout',what);app.processEvents();time.sleep(.004)
def main(root,shots):
    studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';save(path,new());h=Home();h.open(path);e=h.live.editor;e.show();spin();e.resize(1600,900);spin(.3);c=e.coding;e.switch_page('Creative Coding');spin(.3)
    grab=lambda n:shots and e.grab().save(str(Path(shots)/f'{n}.png'))
    assert c.text.isVisible() and c.view.isVisible() and c.tree.isVisible();c.create('Glowing gem');until(lambda:c.scene and c.view.shot,what='first picture');spin(.4);v=c.layer();assert v['kind']=='3D Scene' and 'gem' in c.scene.names;grab('coding')
    idle=lambda:not c.painter.busy and not c.painter.waiting
    # Typing gives a draft. Errors show their line, and nothing reaches the project before Run.
    n=len(e.history);c.text.moveCursor(c.text.textCursor().MoveOperation.End);QTest.keyClicks(c.text,'sphere(0.3, colr="red")');until(lambda:c.text.error,what='error');assert c.text.error==c.text.blockCount() or c.text.error>5;assert 'color' in c.console.item(0).text() and len(e.history)==n and c.dirty
    c.reset();until(lambda:c.text.error is None);assert not c.dirty
    c.text.moveCursor(c.text.textCursor().MoveOperation.End);QTest.keyClicks(c.text,'for i in range(3):');QTest.keyClick(c.text,Qt.Key_Return);assert c.text.textCursor().block().text()=='    ' ;QTest.keyClicks(c.text,'sphere(0.2, position=(i - 1, -1, 1), name="ball")');c.text.done.popup().hide();QTest.keyClick(c.text,Qt.Key_Return,Qt.ControlModifier);until(lambda:not c.dirty,what='run');assert len(e.history)==n+1 and 'ball 3' in c.scene.names and len(c.layer()['revisions'])==2
    # Objects: choose in the list, by a click in the view, change values and add keys.
    until(lambda:idle() and c.view.shot['layer']['scene']==c.saved,what='picture of the new text');spin(.4)
    QTest.mouseClick(c.view,Qt.LeftButton,pos=c.view.area().center().toPoint()+QPoint(16,14));assert c.chosen=='gem',c.chosen
    c.fields['roughness'].box.setValue(.6);until(lambda:'roughness=0.6' in c.layer()['scene'],what='property');c.select('ball');e.seek(c.layer()['at']);c.key_here('position');until(lambda:'key("ball"' in c.layer()['scene'],what='key');e.seek(c.layer()['at']+60);spin(.1);c.fields['position'].boxes[1].setValue(1.5);until(lambda:len((c.animated('position') or [[]])[0])==2,what='second key');assert abs(c.now('position')[1]-1.5)<1e-6 and len(c.keys.rows)==1
    c.tabs.setCurrentIndex(1);spin();grab('keys');c.keys.resize(400,80);p=QPointF(c.keys.x(c.keys.rows[0][1][1][0]),31).toPoint();QTest.mousePress(c.keys,Qt.LeftButton,pos=p);QTest.mouseMove(c.keys,p+QPoint(-40,0));spin();QTest.mouseRelease(c.keys,Qt.LeftButton,pos=p+QPoint(-40,0));until(lambda:c.animated('position')[0][1][0]<1.9,what='dragged key')
    # Two edits at once are both kept.
    c.change('scale',[1.2,1.2,1.2]);c.change('color','#22ff88');until(lambda:'#22ff88' in c.layer()['scene'],what='two edits');assert 'scale=(1.2' in c.layer()['scene']
    # Handles move an object, the wheel starts a free view, which can become the camera.
    c.tabs.setCurrentIndex(0);c.select('gem');until(lambda:idle() and c.view.shot['chosen']=='gem' and c.view.handles());spin(.4);a,b=c.view.handles()[0];before=c.now('position')[0];QTest.mousePress(c.view,Qt.LeftButton,pos=b.toPoint());m=(b+(b-a)*.5).toPoint();QTest.mouseMove(c.view,m);spin();QTest.mouseMove(c.view,m+QPoint(3,0));spin();QTest.mouseRelease(c.view,Qt.LeftButton,pos=m);until(lambda:c.dirty is False and idle() and c.now('position') and c.now('position')[0]>before+.05,what='handle')
    c.toggle_view();c.view.free['r']*=.6;c.draw();until(lambda:idle() and c.view.shot['free']);c.use_view();until(lambda:'fov=' in c.layer()['scene'].split('# Changes')[-1],what='camera')
    # Undo brings the text back, revisions can be restored and become a coding video.
    text=c.saved;e.undo();spin();assert c.text.toPlainText()!=text and not c.dirty;e.undo(True);spin();assert c.text.toPlainText()==text;c.tabs.setCurrentIndex(2);spin();grab('revisions');c.history.setCurrentRow(c.history.count()-1);c.restore();spin(.3);assert c.layer()['scene']==c.layer()['revisions'][0]['source'];n=len(e.p['layers']);key=c.key;c.film('scene');assert len(e.p['layers'])==n+1 and e.p['layers'][-1]['kind']=='Code',c.console.item(0).text();e.canvas.selected=key;e.canvas.refresh();c.film('revisions');assert e.p['layers'][-1]['kind']=='Code' and c.layer()['id']==key and c.layer().get('stages'),c.console.item(0).text();e.seek(30);spin(.4);e.switch_page('Creative Coding');grab('video')
    # A text that was not used survives closing.
    c.text.moveCursor(c.text.textCursor().MoveOperation.End);QTest.keyClicks(c.text,'# later');assert c.dirty
    for w,hh in ((1280,720),(1366,768)):e.resize(w,hh);spin(.25);assert e.width()==w and c.text.height()>70 and c.view.width()>200,(w,c.text.size(),c.view.size());grab(f'coding{w}')
    c.fullscreen();spin(.3);assert e.view3d_dock.isFloating();c.fullscreen();spin(.3);assert not e.view3d_dock.isFloating()
    e.save();e.close();spin(.2);h.open(path);e=h.live.editor;e.show();spin(.5);assert e.coding.text.toPlainText().endswith('# later') and e.coding.dirty;e.coding.reset();c=e.coding
    # New scene parts have controls, material shaders are tried before they are used, and guides stay out of the picture.
    e.resize(1600,900);c.create('Perfume bottle');until(lambda:c.scene and c.view.shot and idle() and c.layer()['name']=='Perfume bottle',what='bottle');c.tabs.setCurrentIndex(0);c.select('bottle');spin(.3);assert {'glass','ior','coat','shader'}<=set(c.fields);c.select('cap');c.guides.setChecked(True);from coding_ui import Materials
    d=Materials(c);d.store('Lava',d.text.toPlainText());until(lambda:'Works' in d.say.text(),25,'material trial');d.show();spin(.1);shots and d.grab().save(str(Path(shots)/'materials.png'));d.use();until(lambda:'shader="Lava"' in c.layer()['scene'],what='use of the material');d.form.itemAt(0,d.form.ItemRole.FieldRole).widget().done.emit(7.);assert c.layer()['shaders']['Lava']['params']['heat']==7
    d.store('Lava','vec4 surface(vec3 p, vec3 n, vec2 uv) { return oops; }');until(lambda:d.isEnabled(),25,'refusal');assert 'oops' in d.say.text(),d.say.text();d.close();until(lambda:idle() and c.view.shot['layer']['scene']==c.saved,what='lava picture');spin(.5);grab('rich');c.create('Mountain valley');until(lambda:c.view.shot and idle() and c.view.shot['layer']['name']=='Mountain valley',25,'land');c.select('mountains');assert 'form' in c.fields and 'snow_color' in c.fields;spin(.3);grab('land')
    e.dirty=False;e.close();h.close()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d),sys.argv[1] if len(sys.argv)>1 else None)
print('PASS coding')
