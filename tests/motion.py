"""Motion Studio: engine (part engine) and panel (part panel). An extra folder argument saves pictures."""
import os,sys,tempfile,time,json,wave
os.environ['QT_QPA_PLATFORM']='offscreen'
from copy import deepcopy
from pathlib import Path
import numpy as np
from engine.project import *
from engine.media import Render,mix,samples,RATE,probe
from engine import art,motion,mockup,templates
from engine.beats import track,clip_beats
PARTS=[a for a in sys.argv[1:] if a in ('engine','panel')];SHOTS=next((Path(a) for a in sys.argv[1:] if a not in PARTS),None)
def part(n):return not PARTS or n in PARTS
L=lambda mode,**k:dict(action='layer',mode=mode,id=k.pop('id',None),**k)
pic=lambda p,f,w=480:np.asarray(Render().picture(p,f,w),float)
def refused(fn,*a):
    try:fn(*a)
    except (ValueError,KeyError,TypeError):return True
    raise AssertionError('Accepted invalid data')
def beat_song(path,bpm=120,seconds=12,offset=.25):
    x=np.zeros(RATE*seconds,'f');n=int(RATE*.09);kick=np.sin(2*np.pi*70*np.arange(n)/RATE)*np.exp(-np.arange(n)/RATE*30)
    for t in np.arange(offset,seconds-.2,60/bpm):i=int(t*RATE);x[i:i+n]+=.7*kick;x[i:i+400]+=np.random.default_rng(1).normal(size=400)*.15
    x+=.04*np.sin(np.arange(len(x))*.03)
    with wave.open(str(path),'wb') as w:w.setparams((1,2,RATE,0,'NONE',''));w.writeframes((x.clip(-1,1)*32000).astype('<i2').tobytes())

if part('engine'):
    base=new(1280,720,30)
    # Easing: endpoints stay exact, curves differ and Hold waits.
    keys={'0':0,'30':300}
    assert motion.curve(keys,15)==150 and motion.curve(keys,-3)==0 and motion.curve(keys,99)==300
    e=lambda n:motion.curve(keys,10,{'0':n});assert e('Ease in')<e('Linear')<e('Ease out') and e('Hold')==0 and abs(motion.curve(keys,15,{'0':'Ease in out'})-150)<.1 and abs(e([0,0,1,1])-100)<.1
    p=edit(base,[L('add',kind='Rectangle',at=0,length=90,properties=dict(x=200,width=100,height=100))]);k=p['layers'][0]['id']
    q=edit(p,[L('key',id=k,property='x',frame=0,value=200,ease='Smooth zoom'),L('key',id=k,property='x',frame=60,value=800)]);assert art.at(q['layers'][0],15,30)['x']<300 and abs(art.at(q['layers'][0],30,30)['x']-500)<1
    s=edit(q,[L('split',id=k,frame=60)]);assert len(s['layers'])==2
    for bad in (dict(scale=5000),dict(shadow_color='red'),dict(font='Wingdings'),dict(ease={'x':{'0':'Bounce'}}),dict(ease={'x':{'0':[2,0,1,1]}}),dict(parent='nobody'),dict(code={}),dict(reveal=dict(by='word'))):refused(edit,p,[L('set',id=k,properties=bad)])
    # Every style changes pixels. A layer without the new fields keeps the older drawing.
    plain=pic(p,0)
    for name,props in dict(gradient=dict(fill='gradient'),border=dict(border=12,border_color='#ffffff'),shadow=dict(shadow=90,shadow_color='#ff0000'),glow=dict(glow=90,glow_color='#00ff00'),turn=dict(ry=50),tilt=dict(rx=50),scale=dict(scale=150),mask=dict(mask=dict(shape='Ellipse',x=500,y=500,width=500,height=500,feather=0,invert=False))).items():
        assert np.abs(pic(edit(p,[L('set',id=k,properties=props)]),0)-plain).max()>40,name
    # Groups move, scale and fade their children, travel in time and are removed as one.
    p=edit(p,[L('add',kind='Text',at=10,length=60,properties=dict(text='In group',x=200,y=500,font='Impact'))]);ids=[v['id'] for v in p['layers']]
    g=edit(p,[L('group',ids=ids,name='Card')]);gid=g['layers'][0]['id'];assert np.array_equal(pic(g,20),pic(edit(p,[L('set',id=ids[0],properties=dict(scale=100))]),20)),'Grouping changed the picture'
    moved=edit(g,[L('set',id=gid,properties=dict(x=700,scale=50))]);im=pic(moved,20).sum(axis=2);cols=np.where(im.max(axis=0)>60)[0];assert cols.min()>230 and cols.max()<290,(cols.min(),cols.max())
    late=edit(g,[L('set',id=gid,properties=dict(at=50))]);assert [v['at'] for v in late['layers']]==[50,50,60] and pic(late,20).max()==0
    assert not edit(g,[L('remove',id=gid)])['layers'] and all('parent' not in v for v in edit(g,[L('ungroup',id=gid)])['layers']);refused(edit,g,[L('set',id=gid,properties=dict(parent=gid))])
    # The camera moves only what is below it.
    cam=edit(p,[L('add',kind='Camera',at=0,length=90,properties=dict(x=200,scale=200)),L('add',kind='Ellipse',at=0,length=90,properties=dict(x=900,y=100,width=50,height=80,color='#00ff00'))])
    a=pic(cam,5);assert a[135,240].sum()>200 and a[27,432,1]>200;assert abs((a[:,:,0]>60).sum()/(plain[:,:,0]>60).sum()-4)<.6
    print('PASS easing, styles, groups and camera')
    # Typing is deterministic and follows its script.
    c=mockup.default(text='if a:\n    b = 1\n',typing=dict(speed=10,pauses=0));mockup.check(c);d=mockup.duration(c)
    assert mockup.state(c,0)[0]=='' and mockup.state(c,.45)[0]=='if a' and mockup.state(c,d)[0]==c['text'] and mockup.state(c,.65)[0]=='if a:\n    ','Indentation is not automatic'
    word=mockup.default(text='one two three',typing=dict(by='word',speed=2,pauses=0));assert mockup.state(word,1.1)[0]=='one two'
    c=mockup.default(text='',script=[dict(do='type',text='hello wrld'),dict(do='pause',seconds=1),dict(do='delete',count=4),dict(do='type',text='world'),dict(do='select',count=5),dict(do='type',text='Hoshi'),dict(do='theme',name='Ocean'),dict(do='highlight',lines=[1]),dict(do='type',text='!',at=20)],typing=dict(pauses=60));mockup.check(c)
    end_=mockup.state(c,19.9);assert end_[0]=='hello Hoshi' and end_[3]=='Ocean' and end_[4]==[1] and mockup.state(c,21)[0]=='hello Hoshi!';assert any(mockup.state(c,t/20)[2] for t in range(400)) and mockup.state(c,2)==mockup.state(c,2)
    for bad in (dict(theme='x'),dict(size=1),dict(script=[dict(do='run',text='rm')]),dict(typing=1),dict(extra=1)):refused(mockup.check,mockup.default()|bad)
    assert {r for r,_ in mockup.tokens('def f(x): return "a" # c\n5','Python')}=={'keyword','name','text','string','comment','number'} and ''.join(t for _,t in mockup.tokens('<a href="b">c</a>','HTML'))=='<a href="b">c</a>'
    long=mockup.default(text='\n'.join(f'line {i}' for i in range(80)),typing=dict(speed=400));a=mockup.paint(long,mockup.duration(long),600,400,.6);b=mockup.paint(long|dict(typing=long['typing']|dict(scroll=False)),mockup.duration(long),600,400,.6);assert np.abs(np.asarray(a,float)-np.asarray(b)).max()>50,'No scrolling'
    # Key sounds land on the typed characters and are off by default.
    q=edit(base,[L('insert',at=30,template='Code editor',options=dict(background=False))]);assert not mix(q,0,RATE*4).any();v=next(v for v in q['layers'] if v['kind']=='Code');c=deepcopy(v['code']);c['typing']['sound']=80
    q=edit(q,[L('set',id=v['id'],properties=dict(code=c))]);pcm=np.abs(mix(q,0,RATE*4)).max(axis=1);first=np.argmax(pcm>0);assert abs(first/RATE-(1+mockup.clicks(c)[0]))<.002 and np.array_equal(mix(q,RATE,999),mix(q,0,RATE+999)[RATE:])
    print('PASS typing, scripts, highlighting, scrolling and key sounds')
    # Templates are ordinary layers, rescale with the frame rate and survive packing.
    for name in templates.TEMPLATES:
        q=edit(base,[L('insert',at=12,template=name)]);assert pic(q,130).std()>5,name;json.dumps(q);validate(q)
        roots=[v for v in q['layers'] if not v.get('parent')];assert len(roots)==1
        data=motion.pack(q,[roots[0]['id']],name);r=edit(base,[L('insert',at=12,composition=json.loads(json.dumps(data)))]);assert np.array_equal(pic(q,60,320),pic(r,60,320)) and not {v['id'] for v in q['layers']}&{v['id'] for v in r['layers']},name
    slow=edit(new(1280,720,60),[L('insert',at=0,composition=data)]);assert slow['layers'][0]['length']==2*r['layers'][0]['length']
    refused(edit,base,[L('insert',at=0,template='Chat',options=dict(nope=1))]);refused(edit,base,[L('insert',at=0,composition=data|dict(layers=[dict(kind='Image')]))]);refused(edit,base,[L('insert',at=0,composition=data|dict(layers=[dict(id='1',kind='Text',script='x')]))])
    # Kinetic text enters unit by unit and leaves again.
    q=edit(base,[L('insert',at=0,template='Kinetic title')]);ink=[(pic(q,f)>120).sum() for f in (0,8,20,60,179)];assert ink[0]==0<ink[1]<ink[2]<ink[3]>ink[4],ink
    if SHOTS:
        from PIL import Image
        for i,name in enumerate(templates.TEMPLATES):Render().picture(edit(base,[L('insert',at=0,template=name)]),150,1280).save(SHOTS/f'{i}_{name}.png')
    print('PASS templates, compositions and kinetic text')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for bpm in (92,128):
            f=Path(tmp)/f'{bpm}.wav';beat_song(f,bpm);p=new(640,360,30);p['media']['m']=probe(f,30);c=clip(p,'m','A1',45);p['clips']=[c];r=clip_beats(p,c)
            true=45+np.arange(.25,11.8,60/bpm)*30;miss=[min(abs(true-b)) for b in r['frames']];assert abs(r['bpm']-bpm)<3 and max(miss)<=1.6 and len(r['frames'])>=len(true)-2,(r['bpm'],max(miss),len(miss),len(true))
        silent=track(np.zeros(RATE*4),RATE);assert silent[1]==[]
        p=edit(p,[dict(action='beats',frames=r['frames']),L('add',kind='Text',at=45,length=300,properties={})]);v=p['layers'][0];q=edit(p,[L('pulse',id=v['id'],frames=p['beats'],amount=20,decay=6)]);v=q['layers'][0]
        assert art.at(v,p['beats'][3],30)['scale']==120 and art.at(v,p['beats'][3]+7,30)['scale']==100 and not edit(q,[dict(action='beats',frames=[])]).get('beats')
        # Clip keyframes take the same curves.
        from PIL import Image;from engine.media import animated
        Image.new('RGB',(64,64),'white').save(Path(tmp)/'a.png');p['media']['i']=probe(Path(tmp)/'a.png',30);p['clips']=[clip(p,'i','V1',0)];cid=p['clips'][0]['id']
        q=edit(p,[dict(action='automation',id=cid,property='scale',keys={'0':100,'60':200}),dict(action='ease',id=cid,property='scale',frame=0,ease='Smooth zoom')]);c=q['clips'][0];assert animated(c,15)['scale']<115 and abs(animated(c,30)['scale']-150)<.5;refused(edit,q,[dict(action='ease',id=cid,property='scale',frame=9,ease='Hold')])
    print('PASS beat detection, pulses and eased clip keys')

if part('panel'):
    from studio import *
    import studio,motion_ui
    from unittest.mock import patch
    app=start();QStandardPaths.setTestModeEnabled(True);problems=[];sys.excepthook=lambda t,v,b:(problems.append(repr(v)),sys.__excepthook__(t,v,b))
    for f in ('segoeui','segoeuib','seguisym','consola'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f+'.ttf')
    apply_style()
    def spin(s=.2,until=None):
        stop=time.monotonic()+s
        while time.monotonic()<stop:
            app.processEvents();time.sleep(.005)
            if until and until():return True
        return not until
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'M.hoshiproject';save(path,new(1280,720,30));home=Home();home.open(path);e=home.editor;e.showNormal();e.resize(1366,768);e.switch_page('Motion');spin(.3)
        m=e.motion_studio;assert m.isVisible() and e.seq.isVisible()
        pick=lambda name:m.templates.setCurrentRow(list(templates.TEMPLATES).index(name))
        pick('Code editor');m.values['title'].set('night.py');depth=len(e.history);m.add();assert len(e.history)==depth+1 and e.canvas.current()['code']['title']=='night.py';spin(.3)
        m.tabs.setCurrentIndex(2);spin(.1);code=lambda:e.canvas.current()['code']
        m.code['text'].setPlainText('print("Hi")\nprint("again")');m.code['text'].flush();m.code['theme'].set('Ocean');m.code['theme'].done.emit('Ocean');m.code['highlight'].setText('1-2');m.code['highlight'].editingFinished.emit();m.code['typing.speed'].box.setValue(40)
        assert code()['text'].startswith('print("Hi")') and code()['theme']=='Ocean' and code()['highlight']==[1,2] and code()['typing']['speed']==40
        with patch.object(QInputDialog,'getItem',return_value=('pause',True)):m.step()
        assert code()['script']==[dict(do='pause',seconds=1)];m.code['script'].setPlainText('{broken');m.code['script'].flush();assert len(code()['script'])==1 and 'JSON' in e.toast.text()
        m.fit();assert not problems
        if SHOTS:e.grab().save(str(SHOTS/'panel_code.png'))
        pick('Kinetic title');m.add();m.tabs.setCurrentIndex(1);v=e.canvas.current();assert v['kind']=='Text';m.widgets['shadow'].box.setValue(70);m.widgets['font'].set('Impact');m.widgets['font'].done.emit('Impact');m.reveal.set('Pop');m.reveal.done.emit('Pop')
        v=e.canvas.current();assert v['shadow']==70 and v['font']=='Impact' and v['reveal']['style']=='Pop'
        m.key('scale');e.seek(e.f+20);m.widgets['scale'].box.setValue(140);v=e.canvas.current();assert sorted(v['keys']['scale'].values())==[100,140],v['keys'];e.seek(e.f-5);m.ease.set('Ease in out');m.set_ease(False);assert list(e.canvas.current()['ease']['scale'].values())==['Ease in out']
        spin(.2);e.handles.target()
        if SHOTS:e.grab().save(str(SHOTS/'panel_style.png'))
        m.members.item(0).setSelected(True);n=len(e.p['layers']);m.group();assert len(e.p['layers'])==n+1 and e.canvas.current()['kind']=='Group' and e.handles.target()[0]=='layer';m.keep('Title pack');assert m.saved.count()==1
        m.saved.setCurrentRow(0);n=len(e.p['layers']);m.insert();assert len(e.p['layers'])>n;m.ungroup();e.canvas.add('Camera');assert e.canvas.current()['kind']=='Camera' and e.handles.target() is None
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):m.drop()
        assert m.saved.count()==0
        beat_song(root/'song.wav',120);e.load([str(root/'song.wav')]);e.append(list(e.p['media']));e.detect_beats();assert spin(20,lambda:e.p.get('beats')),e.toast.text();e.timeline.grab()
        t=next(v for v in e.p['layers'] if v['kind']=='Text');e.canvas.selected=t['id'];m.pulse();assert len(e.canvas.current()['keys']['scale'])>3
        while e.history:e.undo()
        assert not e.p.get('layers') and not problems,problems;e.dirty=False;e.close();spin(.1)
    print('PASS Motion Studio panel, saved compositions, grouping, easing and beats')
    sys.stdout.flush();os._exit(0)
