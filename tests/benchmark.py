"""Frame cost of representative scenes. Usage: python -m tests.benchmark [folder with Orbital] [--profile scene] [--cpu]"""
from tests.clips import h264
import sys,time,tempfile,statistics,cProfile,pstats
from pathlib import Path
import numpy as np,av
from PIL import Image
from engine.project import new,clip,read,end
from engine.fx import item
from engine.media import Render,probe,to_video

def footage(path,w=1920,h=1080,n=60):
    y,x=np.mgrid[0:h,0:w].astype('f')
    with av.open(str(path),'w') as out:
        v=h264(out,30);v.cctx.width,v.cctx.height=w,h;v.cctx.pix_fmt='yuv420p'
        for i in range(n):
            a=np.stack([120+100*np.sin(x/90+i/9),120+100*np.sin(y/70-i/7),120+100*np.sin((x+y)/130+i/5)],2).clip(0,255).astype('u1')
            for pkt in v.encode(to_video(Image.fromarray(a))):out.mux(pkt)
        for pkt in v.encode():out.mux(pkt)

def scenes(folder):
    src=Path(folder)/'bench.mp4'
    if not src.exists():footage(src)
    def make(*items):
        p=new(1920,1080,30);p['media']['a']=probe(src,30)
        for i,item in enumerate(items):
            track='V'+str(i+1)
            if track not in [t['name'] if isinstance(t,dict) else t for t in p.get('tracks',['V1','V2'])] and i>1:break
            c=clip(p,'a',track,0);c.update(item);p['clips'].append(c)
        return p
    fx=lambda *n:dict(effects=[dict(name=k,amount=50,enabled=True) for k in n])
    return {'plain':make({}),'rotated':make(dict(rotation=12,scale=80)),
        'animated zoom':make(dict(keys={'scale':{'0':100,'59':160}})),
        'two layers':make({},dict(scale=55,x=300,opacity=70,rotation=8)),
        'blur':make(dict(blur=8)),'color':make(dict(brightness=110,contrast=120,saturation=130)),
        'glow vignette grain':make(fx('Glow','Vignette','Grain')),'chromatic':make(fx('Chromatic aberration')),
        'parameter effects':make(dict(effects=[item('Color adjust',contrast=20),item('Glow'),item('Vignette'),item('Grain')])),
        'motion blur':make(dict(xform=1,keys={'x':{'0':-300,'59':300}},effects=[item('Motion blur')]))}

def measure(p,width,render,frames=20):
    n=min(end(p),frames+4);times=[]
    for f in range(n):
        t=time.perf_counter();render.picture(p,f,width);times.append((time.perf_counter()-t)*1000)
    return statistics.median(times[4:])

if __name__=='__main__':
    args=sys.argv[1:];profile=args[args.index('--profile')+1] if '--profile' in args else None
    demo=next((Path(a)/'Orbital.hoshiproject' for a in args if Path(a).is_dir()),None)
    from engine import gpu
    if '--cpu' not in args:
        from PySide6.QtGui import QGuiApplication
        app=QGuiApplication([]);gpu.prepare()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        all_=scenes(d)
        if demo and demo.exists():all_['orbital']=read(demo)
        for name,p in all_.items():
            if profile and name!=profile:continue
            row=[]
            for width in (640,960,1920):
                r=Render()
                if profile:
                    pr=cProfile.Profile();pr.enable()
                row.append(measure(p,width,r))
                if profile:pr.disable();pstats.Stats(pr).sort_stats('tottime').print_stats(14);break
            print(f'{name:22}',*(f'{v:7.1f} ms' for v in row),r.compositor,flush=True)
