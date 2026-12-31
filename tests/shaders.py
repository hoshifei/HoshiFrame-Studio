"""Custom shaders: the checked language, hostile texts, parameters, effects, layers, transitions, trials in a process, both renderers."""
import os,sys,tempfile,time
from pathlib import Path
if 'gpu' not in sys.argv:os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(90,exit=True)
home=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);os.environ['LOCALAPPDATA']=home.name
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
app=QApplication(sys.argv[:1])
from engine import gpu,shaders,worker,fx
from engine.shader_library import EXAMPLES,START
from engine.project import new,edit,clip,validate,clone
from engine.media import Render
def bad(fn,*words):
    try:fn()
    except ValueError as exc:
        assert all(w in str(exc) for w in words),(words,str(exc));return str(exc)
    raise SystemExit('accepted: '+' '.join(words))
F=lambda body,head='':head+'\nvec4 shade(vec2 uv) {\n'+body+'\n}'
def language():
    s=shaders.read(F('return vec4(a*b.x,c.r,n>2?1.0:0.0,on?1.0:0.5);','uniform float a = 0.5; // 0 .. 2, Amount, %\nuniform vec2 b = vec2(0.1, 0.2); // Place\nuniform vec3 c = vec3(1, 0.5, 0); // Ink\nuniform int n = 3; // 1 .. 9\nuniform bool on = true;'))
    assert s.kind=='generator' and s.params['a']==dict(label='Amount',min=0.,max=2.,default=.5,unit='%',about='',whole=False,digits=3) and s.params['c']['default']=='#ff8000' and set(s.params)=={'a','b.x','b.y','c','n','on'},s.params
    assert shaders.read(F('return source(uv);')).kind=='effect' and shaders.read(F('return mix(start(uv),target(uv),progress);')).kind=='transition'
    ok='return vec4(1.0);'
    for text,line,*words in ((F(ok,'#extension GL_ARB_x : enable'),1,'#'),(F('while(true){}'+ok),3,'while'),(F('gl_FragDepth=0.;'+ok),3,'gl_FragDepth'),(F('for(int i=0;i<2000;i++){}'+ok),3,'1024'),(F('int n=9;for(int i=0;i<n;i++){}'+ok),3,'plain whole numbers'),
        (F('for(int i=0;i<9;i++){i-=1;}'+ok),3,'counter'),(F('for(int i=0;i<900;i++)for(int j=0;j<900;j++){}'+ok),None,'4,096'),(F(ok,'float f(float x){return f(x);}').replace(ok,'return vec4(f(1.));'),1,'call itself'),(F(ok,'uniform float x = 5.0; // 0 .. 1'),1,'range'),(F(ok,'uniform samplerBuffer x;'),1,'Parameters are'),
        (F(ok,'float g=1.0;'),1,'Outside'),(F(ok,'layout(location=0) out vec4 k;'),1,'layout'),('void main(){}',1,'main'),('float x(){return 1.;}',None,'shade'),(F(ok)[:-2],2,'closing'),('/'*30000,None,'characters'),(F('for(int k=0;k<60;k++){for(int j=0;j<60;j++){vec4 c=vec4(fbm(uv));}}'+ok),None,'heavy'),(F('imageStore(x);'+ok),3,'imageStore')):
        try:shaders.read(text);raise SystemExit('accepted '+text[:60])
        except shaders.ShaderError as exc:assert exc.line==line and all(w in exc.text for w in words),(text[:70],exc.line,exc.text)
    for n,t in EXAMPLES.items():s=shaders.read(t);assert s.name==n and s.about,n;print(f'{n:16} {s.kind:10} cost {s.cost}')
def base(root,g):
    path=root/'a.png'
    a=np.zeros((180,320,3),'u1');a[:,:,0]=np.linspace(0,255,320);a[:,:,1]=np.linspace(0,255,180)[:,None];a[60:120,100:200]=255;Image.fromarray(a).save(path);p=new(320,180,30);p['media']['m']=dict(path=str(path),kind='image',frames=60,audio=False)
    p['clips']=[clip(p,'m','V1',0)|{'length':30},clip(p,'m','V1',30)|{'length':30,'brightness':50}];return p
def show(p,f,w=320):
    r=Render();r.eager=True;r.gpu=bool(gpu.current());out=np.asarray(r.picture(p,f,w).convert('RGB')).astype(int);r.close();return out
def use(root):
    g=gpu.prepare();p=base(root,g);plain=show(p,10)
    half=dict(name='Custom shader',amount=100,enabled=True,code=F('vec4 c=source(uv);return vec4(c.rgb*k,c.a);','uniform float k = 0.5; // 0 .. 1, Light'),params={})
    q=edit(p,[dict(action='effects',id=p['clips'][0]['id'],items=[half])]);d=np.abs(show(q,10)-plain/2);assert d.max()<=2,d.max()
    # Parameters, keyframes and strength.
    q=edit(p,[dict(action='effects',id=p['clips'][0]['id'],items=[dict(half,pkeys={'k':{'0':0.,'20':1.}})])]);assert np.abs(show(q,10)-plain/2).max()<=2 and show(q,0).max()<=1 and np.abs(show(q,20)-plain).max()<=2
    q=edit(p,[dict(action='effects',id=p['clips'][0]['id'],items=[dict(half,params={'k':0.},amount=50)])]);assert np.abs(show(q,10)-plain/2).max()<=2
    # Coordinates: uv starts at the upper left, x goes right and y goes down.
    q=edit(p,[dict(action='layer',mode='add',kind='Shader',at=0,length=60)]);v=q['layers'][0];q=edit(q,[dict(action='layer',mode='set',id=v['id'],properties=dict(shader=dict(code=F('return vec4(uv,time,1.0);'),params={})))]);a=show(q,15);assert a[2,2,:2].max()<6 and a[2,-3,0]>245 and a[-3,2,1]>245 and abs(a[0,0,2]-128)<=2,(a[2,2],a[2,-3],a[-3,2])
    # Transparent parts show what is below.
    q=edit(q,[dict(action='layer',mode='set',id=v['id'],properties=dict(shader=dict(code=F('return vec4(1.0,0.0,0.0,step(0.5,uv.x));'),params={})))]);a=show(q,10);assert np.abs(a[:,:150]-plain[:,:150]).max()<=2 and (a[:,170:]==[255,0,0]).all()
    # A transition between two clips, and one that is not finished yet.
    t=dict(name='Shader transition',frames=10,code=F('return uv.x<progress?target(uv):start(uv);'),params={});q=edit(p,[dict(action='transition',id=p['clips'][1]['id'],config=t)]);a=show(q,30);after=show(p,40);assert np.abs(a[:,:150]-after[:,:150]).max()<=2 and np.abs(a[:,190:]-plain[:,190:]).max()<=2
    # Pictures as input, and an adjustment layer over everything.
    code=F('vec4 c=source(uv);return vec4(c.rgb*paper(uv).rgb,c.a);','uniform sampler2D paper;');red=root/'red.png';Image.new('RGB',(8,8),'red').save(red);adjust=dict(name='Custom shader',amount=100,enabled=True,code=code,params={},files={'paper':str(red)})
    q=edit(p,[dict(action='layer',mode='add',kind='Adjustment',at=0,length=60,properties=dict(stack=[adjust]))]);a=show(q,10);assert a[:,:,1:].max()<=1 and np.abs(a[:,:,0]-plain[:,:,0]).max()<=2
    # What must not be stored.
    ids=p['clips'][0]['id'];eff=lambda **k:lambda:edit(p,[dict(action='effects',id=ids,items=[dict(half,**k)])])
    bad(eff(params={'k':3}),'between 0 and 1');bad(eff(params={'zz':1}),'Parameters');bad(eff(code='void main(){}'),'main');bad(eff(files={'x':'C:/a.png'}),'Pictures');bad(eff(code=EXAMPLES['Ink wipe']),'transition');bad(lambda:edit(p,[dict(action='transition',id=p['clips'][1]['id'],config=dict(t,code=START))]),'start()')
    bad(lambda:edit(q,[dict(action='layer',mode='set',id=q['layers'][0]['id'],properties=dict(stack=[dict(adjust,files={'paper':r'\\server\a.png'})]))]),'this computer')
    # Carry values over to a new text.
    n=shaders.carry(dict(half,params={'k':.2},pkeys={'k':{'0':.1}}),half['code'].replace('0 .. 1','0 .. 0.15').replace('= 0.5','= 0.1'));assert n['params']=={} and n['pkeys']=={'k':{'0':.1}},n
    # Split a layer with keyed parameters.
    q=edit(p,[dict(action='layer',mode='add',kind='Shader',at=0,length=60,properties=dict(shader=dict(code=START,params={},pkeys={'speed':{'0':0.,'40':2.}})))]);r=edit(q,[dict(action='layer',mode='split',id=q['layers'][0]['id'],frame=20)]);assert [v['shader']['pkeys']['speed'] for v in r['layers']]==[{'0':0.,'20':1.},{'0':1.,'20':2.}]
    if g:
        for n in EXAMPLES:
            k=shaders.read(EXAMPLES[n]).kind;it=dict(name='Custom shader',code=EXAMPLES[n],params={})
            q=edit(p,[dict(action='effects',id=ids,items=[dict(it,amount=100,enabled=True)])] if k=='effect' else [dict(action='transition',id=p['clips'][1]['id'],config=dict(it,name='Shader transition',frames=20))] if k=='transition' else [dict(action='layer',mode='add',kind='Shader',at=0,length=60,properties=dict(shader=dict(code=EXAMPLES[n],params={})))])
            a=show(q,30 if k=='transition' else 12);assert a.std()>8 and np.abs(a-show(p,30 if k=='transition' else 12)).mean()>.2,n;print(f"{n:16} {shaders.state(EXAMPLES[n])['ms']:7.2f} ms for a Full HD picture")
        # The compositor and the hidden context draw the same picture.
        s=shaders.read(EXAMPLES['Liquid glass']);im=Image.open(root/'a.png').convert('RGBA');one=np.asarray(shaders.picture(s,{},320,180,im,time_=1.,frame=30)).astype(int);real=gpu.current;gpu.current=lambda:None
        try:two=np.asarray(shaders.picture(s,{},320,180,im,time_=1.,frame=30)).astype(int)
        finally:gpu.current=real
        assert np.abs(one-two).max()<=2,np.abs(one-two).max()
def trials():
    # The driver's own message comes back with the right line, and the picture stays as it was.
    wrong=F('vec4 c = source(uv);\nreturn vec4(c.rgb * missing, 1.0);');r=shaders.trial(wrong);assert not r['ok'] and r['line']==4 and 'missing' in r['error'],r;print(r)
    root=Path(home.name);p=base(root,None);plain=show(p,5);q=edit(p,[dict(action='effects',id=p['clips'][0]['id'],items=[dict(name='Custom shader',amount=100,enabled=True,code=wrong,params={})])]);assert (show(q,5)==plain).all()
    # A process that dies during the trial: the shader stays off, the editor goes on.
    real=worker.run;worker.run=lambda *a,**k:real('shader','test',retry=False,how='end');code=F('return vec4(0.25);')
    try:r=shaders.trial(code);assert not r['ok'] and 'stays off' in r['error'],r
    finally:worker.run=real
    assert not shaders.allowed(code) and shaders.trial(F('return vec4(0.26);'))['ok']
    # Playback does not wait, and is told when the trial ended.
    told=[];shaders.listeners.append(lambda:told.append(1));shaders.quick.on=True;code=F('return vec4(0.27);');t=time.perf_counter();assert not shaders.allowed(code) and time.perf_counter()-t<.05;stop=time.time()+15
    while not told and time.time()<stop:time.sleep(.02)
    assert told and shaders.allowed(code);shaders.quick.on=False
    # Accepted shaders are remembered for the next start.
    shaders._known.clear();assert shaders.state(code)['ok'] and shaders.state(wrong) is None
if __name__=='__main__':
    gpu.prepare() if 'gpu' in sys.argv else None
    if 'gpu' not in sys.argv:language()
    trials();use(Path(home.name));worker.close();print('PASS shaders');sys.stdout.flush();os._exit(0)
