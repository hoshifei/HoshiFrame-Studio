"""GPU layers against the CPU renderer, and the overlapping export pipeline.
Run: python -m tests.rendering          CPU pipeline checks
     python -m tests.rendering gpu      needs a normal Qt platform"""
from tests.clips import aac,h264,missing
import os,sys,tempfile,threading,time
from pathlib import Path
import numpy as np,av
from PIL import Image
from engine.project import new,clip,edit,validate
from engine.media import Render,probe,to_video,samples
from engine import exporting,encoders,gpu,art,media
from engine.resources import limits

def layers(p,kinds):
    items=[]
    for kind,at,length,extra in kinds:items.append(art.make(kind,at,length,**extra))
    p['layers']=items;validate(p);return p
def rich():
    p=new(640,1136,30);code=dict(art.mockup.default(text='def home(me):\n    return "you"\n# done',size=30,theme='Ocean',tabs=['main.py','b.py']))
    return layers(p,[('Gradient',0,60,dict(color='#201a3c',accent='#805070')),('Particles',0,60,dict(width=1160,height=1170,opacity=60)),
        ('Rectangle',0,60,dict(x=300,y=200,width=300,height=100,radius=40,shadow=60,rotation=12)),
        ('Code',0,60,dict(width=800,height=500,code=code,shadow=60,glow=30,keys=dict(ry={'0':-8,'59':8},scale={'0':100,'59':80}))),
        ('Text',0,60,dict(y=880,text='ARCADE',preset='Fade')),('Camera',0,60,dict(scale=108,keys=dict(rotation={'0':0,'59':3})))])
def close(a,b,mean,label):
    d=np.abs(np.asarray(a,int)-np.asarray(b,int)).mean();assert d<mean,(label,d);return round(float(d),2)

def cpu(d):
    # A counter picture in every frame proves order, count and timing after encoding.
    src=d/'count.mp4'
    with av.open(str(src),'w') as out:
        v=h264(out,30);c=v.codec_context;c.width,c.height,c.pix_fmt=320,180,'yuv420p';media.tag(v.codec_context,320,180)
        a=aac(out)
        for i in range(90):
            f=to_video(Image.new('RGB',(320,180),(i*2+30,)*3));f.pts=i
            for pkt in v.encode(f):out.mux(pkt)
        t=np.arange(48000*3)/48000;af=av.AudioFrame.from_ndarray((.3*np.sin(2*np.pi*440*t)).astype('f')[None],format='fltp',layout='mono');af.sample_rate=48000;af.pts=0
        for pkt in a.encode(af):out.mux(pkt)
        for s in (v,a):
            for pkt in s.encode():out.mux(pkt)
    p=new(320,180,30);p['media']['m']=probe(src,30);p['clips']=[clip(p,'m','V1',0)];validate(p)
    r=Render();fast=r.direct(p,40,(320,180));assert fast is not None
    close(fast.to_ndarray(),to_video(r.picture(p,40)).to_ndarray(),1,'direct')
    for change in (dict(opacity=50),dict(rotation=10),dict(blur=3),dict(brightness=120)):
        q=dict(p,clips=[dict(p['clips'][0],**change)]);assert r.direct(q,40,(320,180)) is None,change
    assert r.direct(dict(p,captions=[dict(at=30,stop=50,text='x')]),40,(320,180)) is None;r.close()
    def levels(path):
        with av.open(str(path)) as f:
            s=f.streams.video[0];out=[(round(float(x.pts*x.time_base),4),x.to_ndarray(format='gray')[60:120,100:200].mean()) for x in f.decode(s)]
            return out,float(s.average_rate),f.streams.audio[0].duration*f.streams.audio[0].time_base
    report=exporting.Progress();seen=[]
    assert encoders.deliver(p,d/'a.mp4',threading.Event(),seen.append,'h264_mf',10,70,report=report)
    v,rate,length=levels(d/'a.mp4');assert len(v)==60 and rate==30 and abs(float(length)-2)<.05
    steps=np.diff([x[1] for x in v]);assert (steps>-.5).all() and (steps<4.6).all() and 1.4<steps.mean()<2.3,steps # The encoder of Windows rounds flat pictures.
    text=report.text();assert text['stage']=='Finished' and text['frame']==text['total']==60 and text['bytes']==(d/'a.mp4').stat().st_size and text['compositor']=='Direct video' and seen[-1]==100
    # Another rate keeps the duration. Another size keeps the shape.
    assert encoders.deliver(p,d/'b.mp4',threading.Event(),seen.append,'h264_mf',size=(640,360),fps=60)
    v,rate,length=levels(d/'b.mp4');assert len(v)==180 and rate==60 and abs(v[-1][0]-179/60)<1e-3 and abs(float(length)-3)<.05
    for bad in (dict(size=(641,360)),dict(size=(640,640)),dict(fps=500)):
        try:exporting.export(p,d/'bad.mp4',threading.Event(),seen.append,**bad);raise SystemExit('accepted '+str(bad))
        except ValueError:pass
    # A missing encoder moves on and says so.
    real=exporting.export;assert encoders.deliver(p,d/'c.mp4',threading.Event(),seen.append,missing('no_such_encoder'),0,20,report=report)
    assert report.encoder=='h264_mf' and 'no_such_encoder' in report.notes[0]
    # Pause holds, cancel leaves nothing behind.
    q=rich();stop=threading.Event();report=exporting.Progress();report.paused.set();done=[]
    t=threading.Thread(target=lambda:done.append(encoders.deliver(q,d/'x.mp4',stop,seen.append,'h264_mf',report=report)));t.start();time.sleep(.6)
    held=report.frame;assert held==0 and report.text()['stage']=='Paused';report.paused.clear()
    until=time.time()+20
    while report.frame<3 and time.time()<until:time.sleep(.02)
    assert report.frame>=3 and 'threads' in report.compositor;stop.set();t.join(20);assert done==[False] and report.stage=='Cancelled' and not (d/'x.mp4').exists()
    assert sorted(f.name for f in d.glob('*.mp4'))==['a.mp4','b.mp4','c.mp4','count.mp4']
    # Threads give the same pictures as one renderer.
    r=Render();r.gpu=False;got=[f.to_ndarray() for f in exporting.frames(q,range(6),r,(320,568),exporting.Progress(),threading.Event())]
    want=[to_video(r.picture(q,f,320)).to_ndarray() for f in range(6)];assert all((a==b).all() for a,b in zip(got,want,strict=True));r.close()
    # The editor picture is reused while nothing moves in it.
    c=q['layers'][3]['code'];s=art.mockup.text_of(c);assert art.mockup.moment(s,.61,500,1)==art.mockup.moment(s,.612,500,1)!=art.mockup.moment(s,1.2,500,1)
    print('PASS rendering')

def save_pair(shots,name,f):
    """Both pictures beside each other, to see what differs."""
    import os
    from PIL import Image
    if os.environ.get('SHOTS'):Image.fromarray(np.concatenate(shots,1).astype('uint8')).save(os.path.join(os.environ['SHOTS'],f'pair_{name}_{f}.png'))
    return ''
def graphics(d):
    from PySide6.QtWidgets import QApplication
    app=QApplication([])
    if not gpu.prepare():print('SKIP no graphics platform',gpu.state['reason']);return
    p=rich();a=Render();b=Render();b.gpu=False;out=[]
    for f in (0,20,45,59):
        x,y=a.picture(p,f),b.picture(p,f);assert a.compositor!='CPU',gpu.state;out.append(close(x,y,4,f'frame {f}'))
        s=a.picture(p,f,video=True);assert isinstance(s,media.Started);out.append(close(s.frame((640,1136)).to_ndarray(format='yuv420p'),to_video(x).to_ndarray(),1,'video samples'))
    # One layer kind at a time, so a difference has an address.
    for kind,extra in (('Text',dict(font='Georgia',size=60,border=20,glow=50)),('Ellipse',dict(shadow=80,fill='gradient')),('Waves',{}),('Cube',dict(width=300,height=300)),('Bubble',{}),('Glass panel',dict(rotation=8)),('Pen',dict(points=[[0,0],[500,900],[1000,100]]))):
        q=layers(new(640,360,30),[('Gradient',0,9,{}),(kind,0,9,extra)]);out.append((kind,close(a.picture(q,4),b.picture(q,4),2.5,kind)))
    # Changed data must never show an old picture.
    q=layers(new(640,360,30),[('Gradient',0,9,{}),('Text',0,9,dict(text='ONE',id='t'*32))]);one=a.picture(q,2)
    q2=edit(q,[dict(action='layer',mode='set',id='t'*32,properties=dict(text='TWO'))]);assert (np.asarray(one)!=np.asarray(a.picture(q2,2))).any();close(a.picture(q,2),one,.01,'back again')
    q3=dict(q,captions=[dict(at=0,stop=9,text='Caption words')]);assert close(a.picture(q3,2),b.picture(q3,2),2.5,'captions') and (np.asarray(a.picture(q3,2))!=np.asarray(one)).any()
    # A larger export draws again at that size.
    a.upscale=True;assert a.picture(q,2,1280).size==(1280,720)
    held=sum(w*h*(8 if k==gpu.RGBA16F else 4)*len(v) for (w,h,k),v in a.art and gpu.local.gpu.free.items());assert held<=limits.vram<<20,held
    a.close();b.close();report=exporting.Progress();used=[]
    assert encoders.deliver(p,d/'auto.mp4',threading.Event(),lambda n:None,'auto',report=report,used=used)
    with av.open(str(d/'auto.mp4')) as f:
        frames=[x.to_image() for x in f.decode(video=0)];assert len(frames)==60;r=Render();out.append(close(frames[30],r.picture(p,30),4,'export'));r.close()
    # Every transition that runs on the card looks like the processor version.
    from engine.transitions import on_card,NAMES
    from engine.shader_library import EXAMPLES
    folder=d
    wide=d/'wide.mp4'
    import tests.desk as desk
    desk.film(wide,3);q=new(320,180,30);q['media']={'m':probe(wide,30)};l=dict(clip(q,'m','V1',0),length=40);r=dict(clip(q,'m','V1',40),length=40,start=35);worst=0
    for name in [n for n in NAMES if on_card(dict(name=n))]:
        r['transition']=dict(name=name,frames=20,align='center',ease=True,soft=10,reverse=len(name)%2==0)|({'vertical':True} if len(name)%3==0 else {})|({'blur':80} if len(name)%4==1 else {});q['clips']=[l,r]
        if name=='Shader transition':r['transition']=dict(name=name,frames=20,align='center',code=EXAMPLES['Light sweep'],params={})
        for f in (31,40,48):
            shots=[]
            for on in (True,False):z=Render();z.eager=True;z.gpu=on;shots.append(np.asarray(z.picture(q,f).convert('RGB'),'f'));assert (z.compositor!='CPU')==on,(name,z.compositor);z.close()
            gap=float(np.abs(shots[0]-shots[1]).mean());worst=max(worst,gap);assert gap<3.5,(name,f,gap,save_pair(shots,name,f)) # Decoding alone differs by up to 1.7, for each of the two pictures.
    print('PASS transitions on both renderers, worst mean difference',round(worst,2))
    print('PASS rendering gpu',report.compositor,used,round(report.fps(),1),'fps',out)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:(graphics if 'gpu' in sys.argv else cpu)(Path(tmp))
