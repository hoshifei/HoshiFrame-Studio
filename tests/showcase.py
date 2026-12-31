"""Build an original editable short using only generated sources and project layers."""
from tests.clips import h264
from pathlib import Path
import sys,math,threading,time
import numpy as np
from PIL import Image,ImageDraw
import av
from engine.project import new,clip,save,edit,read,end
from engine.media import probe,Render,export,mix
from engine.grading import node
from engine.art import make
from engine.geometry import normalize

W,H,FPS=960,540,24
def landscape(path,scene):
    # Atmospheric depth from independent ridge layers and camera parallax.
    rng=np.random.default_rng(119+scene)
    y,x=np.mgrid[0:H,0:W].astype('f')
    u=x/W;v=y/H
    top,horizon,sun,ground=(([8,11,43],[92,68,153],[85,214,246],[6,12,36]) if not scene else ([20,16,64],[201,83,124],[255,176,86],[25,12,47]))
    sky=np.array(top)+(np.array(horizon)-top)*np.clip(v[:,:,None]*1.24,0,1)
    disk=np.hypot(u-.76,(v-.47)*H/W)
    sky+=np.exp(-disk[:,:,None]*5)*np.array(sun)*.75
    sky+=np.clip((.122-disk[:,:,None])*320,0,1)*np.array(sun)*.48
    sky+=rng.normal(0,1.1,(H,W,1))
    base=Image.fromarray(np.uint8(np.clip(sky,0,255)))
    pen=ImageDraw.Draw(base,'RGBA')
    for _ in range(280):
        sx,sy=rng.random(2)
        r=rng.choice([.25,.55,.75,1])
        pen.ellipse((sx*W-r,sy*H*.52-r,sx*W+r,sy*H*.52+r),fill=(222,227,255,int(200*(1-sy))))
    for radius in (153,190,228):
        pen.arc((730-radius,250-radius,730+radius,250+radius),180,344,fill=(219,237,255,74),width=1)
    ridges=[]
    for i in range(8):
        px=np.arange(-100,W+250)
        height=H*(.51+i*.068)+32*np.sin(px/106+i*1.6)+20*np.cos(px/48+1.5*i)
        for step in (112,52,29,12,5):
            controls=np.arange(0,len(px)+step,step)
            height+=np.interp(np.arange(len(px)),controls,rng.normal(0,step*.19,len(controls)))
        tint=.55*(1-i/8)**1.6
        color=tuple(np.uint8(np.array(ground)*(1-tint)+np.array(horizon)*tint))
        ridges.append((height,color))
    with av.open(str(path),'w') as out:
        stream=h264(out,FPS)
        stream.cctx.width,stream.cctx.height=W,H
        for f in range(120):
            im=base.copy();pen=ImageDraw.Draw(im)
            for i,(heights,color) in enumerate(ridges):
                pos=100+int(f*(.09+.09*i))
                pts=[(j,int(heights[j+pos])) for j in range(0,W+1,2)]
                pen.polygon(pts+[(W,H),(0,H)],color)
            for packet in stream.encode(av.VideoFrame.from_image(im)):out.mux(packet)
        for packet in stream.encode():out.mux(packet)
def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    p=new(W,H,FPS)
    for i in range(2):
        path=folder/('Twilight.mp4' if i==0 else 'Dawn.mp4')
        if not path.exists():landscape(path,i)
        p['media'][str(i)]=probe(path,FPS)
        c=clip(p,str(i),'V1',96*i)
        c.update(at=i*96,start=12,length=96,grade=[dict(node(),saturation=12,curve=20)])
        if i:c['transition']=dict(name='Cross Dissolve',frames=24,align='center',ease=True)
        p['clips'].append(c)
    p['markers']=[24,96,168]
    layers=p['layers']=[]
    def add(kind,**kw):
        item=make(kind,0,192,**kw);layers.append(item);return item
    add('Particles',opacity=68,color='#e2eaff')
    add('Waves',width=1180,height=620,y=715,opacity=44,color='#96d9ff',speed=130)
    add('Glass panel',x=335,y=494,width=544,height=464,color='#241949',tint=61,rim=45,radius=19,blur=60,bend=32,preset='Slide')
    add('Text',text='H O S H I F R A M E     /     0 1 3',color='#cbdfff',x=232,y=354,width=251,height=35,preset='Typewriter')
    add('Text',text='ORBITAL',x=312,y=486,width=421,height=174,color='#fffaff',preset='Fade')
    add('Rectangle',x=139,y=626,width=65,height=7,color='#95f6eb',radius=100,preset='Scale')
    add('Text',text='A STUDY IN LIGHT',x=316,y=626,width=229,height=45,color='#ebeaff',preset='Fade')
    add('Bubble',x=756,y=475,width=287,tint=20,bend=87,rim=72,blur=12,preset='Float',keys={'x':{'0':832,'53':755,'191':770}})
    add('Crystal',x=765,y=465,width=218,height=451,color='#9dfbff',tilt=16,yaw=-35,rotation=14,light=-33,preset='Orbit',
        keys={'y':{'0':501,'55':444,'114':487,'191':448},'rotation':{'0':-18,'96':15,'191':-12}})
    add('Bubble',x=889,y=697,width=87,rim=90,tint=8,speed=144,preset='Float')
    add('Bubble',x=656,y=236,width=51,rim=92,tint=20,preset='Liquid')
    for bar,notes in enumerate(((147,220,294,370),(123,185,247,294),(98,147,196,247),(110,165,220,330))):
        for j,freq in enumerate(notes):
            p=edit(p,[dict(action='tone',mode='add',properties=dict(wave='Sine',volume=6,frequency=freq,at=bar*48,length=48,attack=350,release=650,pan=(j-2)*24))])
        for j in range(4):
            p=edit(p,[dict(action='tone',mode='add',properties=dict(wave='Chime',volume=8,frequency=notes[(j+bar)%4]*2,at=bar*48+j*12,length=min(30,192-bar*48-j*12),pan=-36 if j%2 else 36))])
    save(folder/'Orbital.hoshiproject',p)
    return read(folder/'Orbital.hoshiproject')
if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    p=build(folder)
    render=Render()
    ref=render.picture(p,72)
    ref.save(folder/'Preview.png')
    assert end(p)==192 and abs(mix(p,12000,2048)).max()>.02
    if 'render' in sys.argv:
        start=time.monotonic()
        dest=folder/'Orbital.mp4'
        assert export(p,dest,threading.Event(),lambda n:None,'h264_mf',bitrate=4800000)
        with av.open(str(dest)) as src:
            assert src.streams.video[0].frames==192 and src.streams.audio
            src.seek(0)
            actual=next(v for i,v in enumerate(src.decode(video=0)) if i==72)
            err=abs(np.asarray(ref,dtype='f')-actual.to_ndarray(format='rgb24')).mean()
            print('192 frames, 8s, MAE',float(err),'time',time.monotonic()-start)
            assert err<6
