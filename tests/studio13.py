import os,sys,tempfile,json,struct,base64,time
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
import studio,workspace
from PySide6.QtTest import QTest
from engine.media import Render,mix
from engine import geometry,art,synth
import numpy as np

def spin(seconds=.3):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        app.processEvents();time.sleep(.01)
app=start()
QStandardPaths.setTestModeEnabled(True)
for face in ('segoeui','segoeuib','seguisym'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+face+'.ttf')
apply_style()
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    studio.SET=QSettings(str(root/'settings.ini'),QSettings.IniFormat)
    sample=Path(sys.argv[1])/'Orbital.hoshiproject'
    path=root/'Cut.hoshiproject'
    p=read(sample);save(path,p)
    h=Home();e=Editor(h,path,p);e.resize(1366,768);e.show()
    spin();e.resize(1366,768);spin(.1)
    e.op('sequence',mode='duplicate',title='Second')
    assert e.tabs.count()==2
    e.tabs.setCurrentIndex(0)
    assert sequences.identity(e.p)=='main'
    e.undo();e.undo()
    assert e.p==p
    assert all(not b.icon().isNull() and not b.text() for b in e.buttons.values())
    for key in ('razor','forward','backward','select'):
        QTest.mouseClick(e.buttons[key],Qt.LeftButton)
        assert e.buttons[key].isChecked(),key
    e.seek(72)
    def page(name):
        e.workspace.setCurrentText(name);workspace.preset(e,name);spin(.15);e.seek(72);spin(.45)
        print(name,e.width(),e.height(),e.screen.width(),e.screen.height(),e.minimumSize())
        assert e.screen.width()>150 and e.height()<=768,(name,e.size())
    page('Canvas')
    assert e.canvas.isVisible()
    e.canvas.add('Ellipse',x=400,y=310)
    assert len(e.p['layers'])==12
    e.canvas.key('x');e.seek(78);e.canvas.set(x=500);e.canvas.key('x')
    assert art.at(e.canvas.current(),75,24)['x']==450
    added=e.canvas.selected
    e.canvas.remove();e.undo();assert len(e.p['layers'])==12
    e.canvas.selected=added;e.canvas.refresh();e.canvas.remove();assert e.p==p
    for wave in synth.OSC:
        q=edit(new(),[dict(action='tone',mode='add',properties={'wave':wave})])
        assert abs(mix(q,2200,2000)).max()>.001,wave
    # One triangle encoded as ASCII OBJ, data URI glTF and binary GLB.
    obj=root/'mesh.obj';obj.write_text('v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3')
    binary=struct.pack('<9f',0,0,0,1,0,0,0,1,0)
    doc=dict(asset=dict(version='2.0'),buffers=[dict(byteLength=len(binary))],bufferViews=[dict(buffer=0,byteLength=len(binary))],accessors=[dict(bufferView=0,componentType=5126,count=3,type='VEC3')],meshes=[dict(primitives=[dict(attributes={'POSITION':0})])])
    text=json.dumps(doc).encode();text+=b' '*(-len(text)%4)
    glb=root/'mesh.glb';glb.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(binary)+len(text),len(text),0x4e4f534a)+text+struct.pack('<II',len(binary),0x004e4942)+binary)
    doc['buffers'][0]['uri']='data:application/octet-stream;base64,'+base64.b64encode(binary).decode()
    gltf=root/'mesh.gltf';gltf.write_text(json.dumps(doc))
    assert geometry.load(obj)==geometry.load(glb)==geometry.load(gltf)
    layer=art.make('Model',0,120,mesh=geometry.load(glb))
    assert geometry.draw_mesh(layer,200,200).getbbox()
    print('PASS OBJ GLB embedded glTF triangle import, keyframes and oscillators')
    e.select(p['clips'][0]['id'])
    e.timeline.fit()
    for name in ('Editing','Canvas','Motion','Color','Sound','VFX','Lab'):
        page(name)
        if name in ('Canvas','Motion'):
            e.canvas.items.setCurrentRow(2);e.motion.update();spin()
        if name=='VFX':e.effects_browser.search.setText('blur');e.effects_browser.add('Box blur');e.undo();spin()
        if name=='Sound':
            e.mixer.scan()
            for _ in range(80):
                spin(.1)
                if not e.mixer.future:break
            print('Mix',e.mixer.report.text())
        if len(sys.argv)>2:e.grab().save(str(Path(sys.argv[2])/(name+'-013.png')))
    page('Lab');e.lab.add();e.undo()
    assert e.p==p
    e.auto();assert read(str(path)+'.recovery')==e.p
    e.save();assert read(path)==p
    e.dirty=False;e.close();app.processEvents()
    for pool in (e.timeline.strips.pool,e.play.pool,e.sp.pool,e.jobs):pool.shutdown()
    try:thumbnail(path).unlink(missing_ok=True)
    except PermissionError:pass # Another test uses the same cover right now.
    print('PASS seven layouts and scene roundtrip at',app.devicePixelRatio())
