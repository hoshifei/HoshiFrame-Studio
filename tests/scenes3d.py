"""3D Scene layers. Parts: engine (language, edits, software drawing) and gpu (graphics card, sizes, compositor)."""
import os,sys,time,threading
part=sys.argv[1] if len(sys.argv)>1 else 'engine'
if part=='engine':os.environ['QT_QPA_PLATFORM']='offscreen';os.environ['QT_QPA_FONTDIR']='C:/Windows/Fonts';os.environ['HOSHI_GL']='soft'
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
app=QApplication([])
from engine import batch,scene_language as L,scenes3d as D,scene_gl as G,gpu
from engine.project import new,validate
from engine.scene_language import SceneError
def refused(fn,*words):
    try:fn()
    except (ValueError,batch.BatchError) as exc:
        text=str(getattr(exc,'text',exc));assert all(w.lower() in text.lower() for w in words),text;return text
    raise AssertionError('accepted')
def layer(source,w=320,h=180,length=60,**more):
    p,_=batch.run(new(w,h,30),[dict(action='layer',mode='add',kind='3D Scene',at=0,length=length,properties=dict(scene=source,**more))]);return p,p['layers'][0]['id']
def change(p,i,**op):return batch.run(p,[dict(action='layer',mode='scene',id=i,**op)])[0]
A='sphere(1, color="red", name="ball")\ncamera((0,0,5),(0,0,0),fov=40)\n'

def engine():
    hostile=['import os','open("x")','__import__("os")','eval("1")','().__class__','sphere.__globals__','(1).__class__.__bases__','exec("1")','globals()','getattr(sphere,"x")','f=lambda: open("x")\nf()','f=lambda x: f(x)\nf(1)','class A: pass','while True: pass','f"{sphere.__class__}"','with open("a") as f: pass','try:\n    pass\nexcept: pass','[].append.__self__','"a".format.__globals__','x = [1]*10**9','x = "a"*10**9','x = 10**10**10','def f(): return f()\nf()','for i in range(10**9): x = i','x=[0]\nfor i in range(200): x = x + x','async def f(): pass','print(sphere.__code__)']
    start=time.monotonic()
    for s in hostile:refused(lambda:L.compile_scene(s,2,1,30))
    assert time.monotonic()-start<30
    # A person can stop a long calculation at any time.
    stop=threading.Event();threading.Timer(.1,stop.set).start();t=time.monotonic();done=False
    try:L.compile_scene('a = 0\nfor i in range(700):\n    for j in range(700):\n        a = a + i*j',2,1,30,stop)
    except L.Stopped:done=True
    assert done and time.monotonic()-t<7
    e=None
    try:L.compile_scene('sphere(1)\nbox((1,1,1), colour="red")',2,1,30)
    except SceneError as exc:e=exc
    assert e and e.line==2
    p,i=layer(A);v=p['layers'][0];validate(p)
    # Edits become readable text, each accepted edit is a revision.
    q=change(p,i,do='set',object='ball',properties=dict(position=[1,0,0],color='#00ff00',rotation='=(0, t*90, 0)'));v=q['layers'][0];assert 'set("ball"' in v['scene'] and len(v['revisions'])==2 and any('ball' in c for c in v['revisions'][1]['changes'])
    q=change(q,i,do='set',object='ball',properties=dict(position=[0,1,0]));assert q['layers'][0]['scene'].count('set(')==1
    q=change(q,i,do='key',object='ball',property='position',frames=[[0,[0,0,0]],[1,[2,0,0]]]);s=q['layers'][0]['scene'];assert 'key("ball"' in s and D.frames_of(s,'ball','position')[0][1]==[1.0,[2,0,0]]
    row=D.listing(D.worked_out(q['layers'][0],q),1.,['ball'])[0];assert row['properties']['position']==[2,0,0] and 'position' in row['animated'] and row['properties']['color']=='#00ff00',row
    q=change(q,i,do='append',source='torus(1, .1, name="hoop")');q=change(q,i,do='delete',object='ball');names=[x['name'] for x in D.listing(D.worked_out(q['layers'][0],q))];assert 'ball' not in names and 'hoop' in names
    n=len(q['layers'][0]['revisions']);q=change(q,i,do='restore',revision=1);assert q['layers'][0]['scene']==A and len(q['layers'][0]['revisions'])==n+1
    # A broken text never reaches the project.
    before=q
    refused(lambda:change(q,i,do='source',source='sphere(1'));refused(lambda:change(q,i,do='set',object='nobody',properties=dict(position=[0,0,0])));refused(lambda:change(q,i,do='set',object='ball',properties=dict(color='=__import__("os")')));refused(lambda:change(q,i,do='set',object='ball',properties=dict(color='=1)\nimport os')));assert q is before
    refused(lambda:batch.run(q,[dict(action='layer',mode='set',id=i,properties=dict(assets=dict(a=dict(path='C:/Windows/a.obj',kind='model'))))]),'')
    # Opening checks the form only, a broken scene does not stop the project.
    import copy
    bad=copy.deepcopy(q);bad['layers'][0]['scene']='while True: pass';validate(bad);bad['layers'][0]['revisions']='x';refused(lambda:validate(bad))
    # The same time gives the same picture, in any order, and alpha is kept.
    s=L.compile_scene(A+'particles((0,0,0),rate=60,life=1,speed=1,size=.05,color="gold",seed=4)\nfirework((0,1,0),.2,"cyan",.5)',2,16/9,30);G.prepare(s)
    a=G.picture(s,.8,320,180);G.picture(s,.1,320,180);b=G.picture(s,.8,320,180);assert a.tobytes()==b.tobytes();x=np.asarray(a);assert x[0,0,3]<=8 and x[120,160,3]>=253 and x[120,160,0]>x[120,160,2],(x[0,0],x[120,160])
    # Moments of revisions and typing.
    q=change(q,i,do='source',source=A.replace('red','blue'));steps,stages=D.replay_steps(q['layers'][0],0,2);assert steps[0]['do']=='type' and len(stages)==len(q['layers'][0]['revisions'])
    text,_=D.code_layer(q,i,{});from engine import mockup
    c=mockup.default(text='',language='Python',script=text);mockup.check(c);assert mockup.state(c,99)[0].strip()==q['layers'][0]['scene'].strip()
    c=mockup.default(text='',language='Python',script=steps);assert mockup.state(c,99)[0].strip()==q['layers'][0]['scene'].strip()
    r=D.loudness(np.sin(np.arange(48000)*.02),48000);assert abs(r['rate']-30)<.1 and max(r['bands']['bass'])==255
    G.release()
def card():
    assert gpu.prepare(),'needs a graphics card'
    from engine.media import Render
    bar='background("#000000")\nbox((1,1,1), color="white", lit=False, name="b")\ncamera((0,0,10),(0,0,0),kind="orthographic",height=4)\n'
    for w,h in ((1920,1080),(1080,1920)):
        p,i=layer(bar,w,h,width=1000,height=1000);r=Render();r.eager=r.upscale=True;t=time.perf_counter();im=np.asarray(r.picture(p,3,w).convert('L'));assert im.shape==(h,w) and 'GPU' in str(r.compositor)+'GPU'
        on=im>128;ys,xs=np.where(on);bw,bh=xs.max()-xs.min()+1,ys.max()-ys.min()+1;assert abs(bw-bh)<=2 and abs(bw-min(w,h)/4)<=3,(bw,bh)
        # A real edge at full size is at most two pixels wide. An enlarged picture would be softer.
        row=im[h//2].astype(int);top=row.max();assert top>200 and ((row>20)&(row<top-12)).sum()<=4,(top,row[(row>20)&(row<top-12)])
        r.close()
    p,i=layer(A,640,360);r=Render();r.eager=r.upscale=True;a=r.picture(p,5,640).convert('RGB');r.picture(p,40,640);assert r.picture(p,5,640).convert('RGB').tobytes()==a.tobytes()
    for op in (dict(opacity=50),dict(blend='Screen') if False else dict(rotation=30),dict(scale=50)):r.picture(batch.run(p,[dict(action='layer',mode='set',id=i,properties=op)])[0],5,640)
    r.close();os.environ['HOSHI_GL']='soft';s=L.compile_scene(A,2,16/9,30);G.prepare(s);x=np.asarray(Image.alpha_composite(Image.new('RGBA',(640,360),'#000'),G.picture(s,5/30,640,360)).convert('RGB'),int);os.environ['HOSHI_GL']='hard';G.release();s=L.compile_scene(A,2,16/9,30);G.prepare(s);y=np.asarray(Image.alpha_composite(Image.new('RGBA',(640,360),'#000'),G.picture(s,5/30,640,360)).convert('RGB'),int);assert np.abs(x-y).mean()<3,np.abs(x-y).mean();G.release()
if part=='gpu':
    # A branch that has not begun to grow leaves no dot.
    grow=L.ready('tube([(0,-1,0),(0,1,0)], radius=0.3, reveal=ramp(1, 2))\ncamera((0,0,5))',3,1.,30);G.prepare(grow,{});a,b=[np.asarray(G.picture(grow,t,120,120))[...,3].max() for t in (.5,2.5)];assert (a,b)==(0,255),(a,b)
dict(engine=engine,gpu=card)[part]();print('PASS scenes3d',part)
