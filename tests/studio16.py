"""Synced typing, following cameras, code looks and adjustment layers. 'gpu' compares both renderers."""
import os,sys,time
if 'gpu' not in sys.argv:os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
from engine.project import new,edit,validate
from engine import mockup,typing,aim,review,batch,art,motion
from engine.media import Render

def scene(w=1080,h=1920,lines=6):
    p=new(w,h,30);p=edit(p,[dict(action='layer',mode='add',kind='Gradient',at=0,length=300),dict(action='layer',mode='add',kind='Code',at=0,length=300,properties=dict(x=500,y=500,width=900,height=800))])
    p['beats']=list(range(0,300,15));code=p['layers'][1]
    rows=[dict(text=f'line_{i} = play("note {i}", volume=0.{i+1})',at=10+i*45,stop=48+i*45) for i in range(lines)];return edit(p,[dict(action='layer',mode='sync',id=code['id'],lines=rows)]),code['id'],rows
def code_of(p):return next(v for v in p['layers'] if v['kind']=='Code')
def typing_times():
    p,k,rows=scene();v=code_of(p);c=v['code'];text=lambda f:mockup.state(c,typing.seconds(v,f,30))[0]
    for i,r in enumerate(rows):
        assert len(text(r['at']-1).split('\n'))<=i+1 and not (i and r['text'] in text(r['at']));now=text(r['stop']+1).split('\n');assert now[i]==r['text'],(i,now)
        assert text(r['stop']-6).split('\n')[-1]!=r['text'] # Typing really lasts until the given end.
    # Uneven, not mechanical: the gaps between letters differ. Same seed, same result.
    gaps=np.diff(mockup.compile(mockup.text_of(c))[0][0]['times']);assert gaps.std()/gaps.mean()>.1 and mockup.compile(mockup.text_of(c))==mockup.compile(mockup.text_of(mockup.opened(mockup.text_of(c))))
    # Lines never drift: the 200th line still starts on its frame.
    q=new(1920,1080,30);q=edit(q,[dict(action='layer',mode='add',kind='Code',at=0,length=9000)]);many=[dict(text=f'step({i})',at=i*40,stop=i*40+30) for i in range(200)];q=edit(q,[dict(action='layer',mode='sync',id=q['layers'][0]['id'],lines=many)]);lane=typing.lane(q['layers'][0],30);assert len(lane)==200 and all(abs(a[0]-b['at'])<=1 and abs(a[1]-b['stop'])<=1 for a,b in zip(lane,many)),lane[-1]
    # A mistake is typed, deleted and corrected inside the same time. Emphasis marks the line for a while.
    p2=edit(p,[dict(action='layer',mode='sync',id=k,lines=[dict(text='let the music play',at=30,stop=90,typo='nosie',emphasis=1)])]);c=code_of(p2)['code'];seen={mockup.state(c,t/30)[0] for t in range(30,92)};assert any('nosie' in s for s in seen) and mockup.state(c,3.05)[0]=='let the music play'
    assert mockup.state(c,3.5)[4]==[1] and mockup.state(c,4.5)[4]==[]
    # Beats and markers place existing lines. Too little time gives a warning that names the line.
    q=edit(p,[dict(action='layer',mode='set',id=k,properties=dict(code=mockup.default(text='a = 1\nb = 2\nc = 3')))]);q=edit(q,[dict(action='layer',mode='sync',id=k,source='beats',every=2)]);assert [a for a,*_ in typing.lane(code_of(q),30)]==[0,30,60]
    q,info=batch.run(p,[dict(action='layer',mode='sync',id=k,lines=[dict(text='x'*90,at=10,stop=20),dict(text='ok',at=20,stop=40)])]);assert info['warnings'][0]['code']=='typing_too_fast',info
    q=edit(p,[dict(action='layer',mode='sync',id=k,lines=[dict(text='on the beat',at=17,stop=28)],snap=4)]);assert typing.lane(code_of(q),30)[0][0]==15
    for bad in ([dict(text='a',at=400)],[dict(text='a',at=5),dict(text='b',at=5)],[dict(text='a')],[]):
        try:edit(p,[dict(action='layer',mode='sync',id=k,lines=bad)]);raise AssertionError(bad)
        except ValueError:pass
    print('PASS typing follows exact times, corrects mistakes, warns and never drifts')
def camera():
    p,k,rows=scene();p=edit(p,[dict(action='layer',mode='add',kind='Camera',at=0,length=300,properties=dict(target=dict(layer=k,follow='line',zoom=150,smooth=.5,speed=60)))]);cam=p['layers'][-1];W,H=1080,1920;last=None;t0=time.perf_counter()
    for f in range(0,300,3):
        d=aim.follow(p,cam,art.at(cam,f,30),f,30,W,H);q=review.move(review.camera_map(d,W,H),[(0,0),(W,0),(W,H),(0,H)]);assert review.covers(q,W,H),(f,d['x'],d['y'],d['scale'])
        if last is not None:assert np.hypot(d['x']-last[0],d['y']-last[1])<=1000*.6*.1*1.15+1,f # Speed limit over 0.1 s.
        last=(d['x'],d['y'])
        if f>60:
            x0,y0,x1,y1,cx,_=aim.box(p,code_of(p),f,30,{v['id']:v for v in p['layers']},W,H,'line');spot=review.move(review.camera_map(d,W,H),[(cx,(y0+y1)/2)])[0];assert 0<spot[0]<W and 0<spot[1]<H,(f,spot) # The cursor stays in sight.
    # The same at any preview size, and any frame alone equals the frame in order.
    aim._paths.clear();a=aim.follow(p,cam,art.at(cam,200,30),200,30,1080,1920);b=aim.follow(p,cam,art.at(cam,200,30),200,30,540,960);assert abs(a['x']-b['x'])<1e-6 and abs(a['x']-aim.follow(p,cam,art.at(cam,200,30),200,30,1080,1920)['x'])<1e-9
    turned=edit(p,[dict(action='layer',mode='set',id=cam['id'],properties=dict(rotation=9))]);d=aim.follow(turned,turned['layers'][-1],art.at(turned['layers'][-1],150,30),150,30,W,H);assert review.covers(review.move(review.camera_map(d,W,H),[(0,0),(W,0),(W,H),(0,H)]),W,H)
    assert not review.check(p,0,120)['errors'];gone=edit(p,[dict(action='layer',mode='remove',id=k)]);assert 'target' not in gone['layers'][-1]
    packed=motion.pack(p,[v['id'] for v in p['layers']],'All');back=motion.place(packed,0,30);c2=next(v for v in back if v['kind']=='Camera');assert c2['target']['layer']==next(v['id'] for v in back if v['kind']=='Code')
    try:edit(p,[dict(action='layer',mode='set',id=cam['id'],properties=dict(target=dict(layer=k,follow='word')))]);raise AssertionError
    except ValueError:pass
    print('PASS camera follows the active line without borders, at any size and within its speed')
def looks():
    base=mockup.default(text='def go(a, b):\n    if a[0]:\n        return {"x": (a, b)}',typing=dict(by='none'));plain=np.asarray(mockup.paint(base,1,600,400,1));same=np.asarray(mockup.paint(base|{'line_height':1.5,'spacing':0,'pad_x':0,'pad_y':0,'gutter':0,'ui_size':19,'guides':False,'brackets':False,'status':False,'glide':False},1,600,400,1));assert (plain==same).all()
    for change in (dict(line_height=2),dict(spacing=4),dict(pad_y=30),dict(gutter=40),dict(ui_size=28),dict(guides=True),dict(brackets=True),dict(status=True)):
        c=base|change;mockup.check(c);assert (np.asarray(mockup.paint(c,1,600,400,1))!=plain).any(),change
    g=base|dict(glide=True,text='slow typing here',typing=dict(base['typing'],by='character',speed=6));cols=[mockup.caret(g,mockup.text_of(g),t/30)[1] for t in range(60)];assert max(np.diff(cols))<.7 and any(c%1 for c in cols)
    print('PASS code looks, and older layers keep their exact picture')
def adjustment():
    p,_,_=scene(640,360,2);q=edit(p,[dict(action='layer',mode='add',kind='Adjustment',at=0,length=300,properties=dict(stack=[dict(name='Vignette',amount=100,enabled=True,params=dict(strength=90)),dict(name='Bloom',amount=100,enabled=True,params={})]))]);r=Render();r.eager=True
    a=np.asarray(r.picture(p,100,640).convert('RGB'),'f');b=np.asarray(r.picture(q,100,640).convert('RGB'),'f');assert b[:20,:20].mean()<a[:20,:20].mean()*.7;half=edit(q,[dict(action='layer',mode='set',id=q['layers'][-1]['id'],properties=dict(opacity=0))]);assert (np.asarray(r.picture(half,100,640).convert('RGB'),'f')==a).all()
    r.close();print('PASS adjustment layer');return q
def parity():
    """The graphics card and the processor agree on all of it."""
    from PySide6.QtGui import QGuiApplication
    from engine import gpu
    app=QGuiApplication([])
    if not gpu.prepare():return print('SKIP no graphics platform')
    q=adjustment();k=code_of(q)['id'];q=edit(q,[dict(action='layer',mode='add',kind='Camera',at=0,length=300,properties=dict(target=dict(layer=k)))])
    for f in (40,100,180):
        out=[]
        for on in (True,False):
            r=Render();r.eager=True;r.gpu=on;out.append(np.asarray(r.picture(q,f,640).convert('RGB'),'f'));assert (r.compositor!='CPU')==on;print(r.compositor,end=' ');r.close()
        d=np.abs(out[0]-out[1]);assert d.mean()<2.5,(f,d.mean())
        print(f,round(float(d.mean()),2))
    print('PASS both renderers')
def window():
    """The same features through the panel."""
    import tempfile
    from pathlib import Path
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint
    import studio
    from studio import start,Home,Editor,QSettings,save
    from tests.desk import song
    app=start();out=[a for a in sys.argv[1:] if a not in ('gpu','ui')]
    for n in ('segoeui','segoeuib','seguisym'):studio.QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+n+'.ttf')
    studio.apply_style()
    def spin(done=lambda:False,seconds=15):
        stop=time.monotonic()+seconds
        while not done() and time.monotonic()<stop:app.processEvents();time.sleep(.005)
        return done()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root=Path(tmp).resolve();studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);song(root/'Song.wav');p,k,_=scene();path=root/'A.hoshiproject';save(path,p);h=Home();e=Editor(h,path,p);e.resize(1500,900);e.show();e.load([str(root/'Song.wav')]);e.place(list(e.p['media']),'A1',0)
        e.canvas.selected=k;e.canvas.refresh();e.pick_layer();m=e.motion_studio if hasattr(e,'motion_studio') else e.studio_dock.widget();m=m if hasattr(m,'lane') else e.findChild(__import__('motion_ui').MotionStudio);e.studio_dock.show();e.studio_dock.raise_();m.tabs.setCurrentIndex(2);m.refresh();spin(seconds=.3)
        lane=m.lane;v=code_of(e.p);a,b,*_=lane.rows()[1];x=int((lane.x(v,a)+lane.x(v,b))/2);y=14+22+8;to=x+int(lane.width()*30/300);QTest.mousePress(lane,Qt.LeftButton,Qt.NoModifier,QPoint(x,y));QTest.mouseMove(lane,QPoint(to,y));QTest.mouseRelease(lane,Qt.LeftButton,Qt.NoModifier,QPoint(to,y));moved=lane.rows()[1];assert 20<moved[0]-a<42,(a,moved);e.undo();assert lane.rows()[1][0]==a
        from motion_extra import sync_dialog
        d=sync_dialog(m);d.source.setCurrentIndex(1);d.every.setValue(2);d.go();assert [r[0] for r in lane.rows()[:3]]==[0,30,60]
        for key,value in (('line_height',2),('brackets',True)):m.set_code(key,value)
        assert code_of(e.p)['code']['line_height']==2;m.set_code('brackets',False);assert 'brackets' not in code_of(e.p)['code']
        if out:w=m.tabs.currentWidget().widget();w.resize(330,w.sizeHint().height());w.grab().save(out[0]+'/typing.png');e.grab().save(out[0]+'/studio.png')
        e.canvas.add('Camera');m.tabs.setCurrentIndex(1);m.refresh();f=m.follow;assert not f.isHidden();f.layer.setCurrentIndex(f.layer.findData(k));f.save();cam=next(v for v in e.p['layers'] if v['kind']=='Camera');assert cam['target']['layer']==k;m.refresh()
        if out:spin(seconds=.2);w=m.tabs.currentWidget().widget();print('panel needs',w.minimumSizeHint().width());w.resize(330,w.sizeHint().height());w.grab().save(out[0]+'/camera.png')
        e.canvas.add('Adjustment');m.refresh();m.stack.pick.setCurrentText('Vignette');m.stack.add();assert e.p['layers'][-1]['stack'][0]['name']=='Vignette';m.stack.form();assert m.stack.f.rowCount()==5
        import services
        job=services.start_react(e,k,'scale',20);assert spin(lambda:job.over);keys=code_of(e.p)['keys']['scale'];assert job.state=='finished' and max(keys.values())>112 and min(keys.values())<104,(job.error,len(keys));e.undo();assert 'scale' not in code_of(e.p)['keys'] or not code_of(e.p)['keys']['scale']
        e.save();e.close();h.close()
    print('PASS typing lane, sync, camera, adjustment and sound animation in the panel')
if __name__=='__main__':
    if 'ui' in sys.argv:window()
    elif 'gpu' in sys.argv:parity()
    else:
        typing_times();camera();looks();adjustment()
    print('PASS studio16')
