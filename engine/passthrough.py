"""Export without encoding the picture again. Only for one untouched clip whose cuts lie on independent pictures.
Everything else is refused with the reason, because a copied stream cannot show an edit."""
import os,tempfile,time
from fractions import Fraction
from pathlib import Path
import av
import numpy as np
from .timing import cadence,rate
from . import streams as S

class Impossible(ValueError):pass
def plan(p,first=0,stop=None,size=None,fps=None):
    """Where to copy from, or Impossible with the reason."""
    from .media import Render,end
    stop=end(p) if stop is None else stop;no=lambda why:Impossible('The original video cannot be kept: '+why+' Choose another encoder.')
    if size and tuple(size)!=(p['w'],p['h']) or fps and abs(Fraction(fps).limit_denominator(1001)-Fraction(cadence(p)))>Fraction(1,1000):raise no('size and frame rate must be those of the project.')
    if any(v['enabled'] and v['at']<stop and v['at']+v['length']>first for v in p.get('layers',[])) or p.get('burn',True) and any(c['at']<stop and c['stop']>first for c in p.get('captions',[])):raise no('titles, layers or captions are drawn over it.')
    here=[c for c in p['clips'] if c['track'][0]=='V' and c['track'] not in p['mute'] and c['at']<stop and c['at']+c['length']>first]
    if len(here)!=1 or here[0]['at']>first or here[0]['at']+here[0]['length']<stop:raise no('the range must be exactly one video clip.')
    c=here[0];m=p['media'][c['media']]
    if m['kind']!='video' or c.get('timing') or c.get('fadeIn') or c.get('fadeOut') or c.get('transition'):raise no('the clip has a speed change, fade or transition.')
    r=Render()
    try:
        for f in (first,(first+stop)//2,stop-1):
            if r.direct(p,f,(p['w'],p['h'])) is None:raise no('the clip has an effect, a crop or another size.')
    finally:r.close()
    a=c['start']+first-c['at'];n=stop-first
    with av.open(m['path']) as f:
        from .formats import codec_of
        s=S.video(f);k=s.codec_context
        if codec_of(s)!='h264' or k.pix_fmt not in ('yuv420p','nv12'):raise no('only 8-bit H.264 files can be copied.')
        if (k.width,k.height)!=(p['w'],p['h']):raise no('the file has another size than the project.')
        own=Fraction(cadence(p));zero=s.start_time or 0;index=lambda pts:(pts-zero)*s.time_base*own;got=[];keys=[]
        f.seek(int(zero+Fraction(a)/own/s.time_base),stream=s,backward=True)
        for packet in f.demux(s):
            if packet.pts is None:continue
            i=index(packet.pts);j=round(i)
            if abs(i-j)>Fraction(1,20):raise no('the file has another or an uneven frame rate.')
            if packet.is_keyframe:keys.append(j)
            if packet.is_keyframe and j>=a+n:break
            if j>=a:got.append(j)
        if a not in keys:
            raise no(f'the clip must start on an independent picture. The one before is {a-max(keys)} frames earlier.' if keys and min(keys)<a else 'the clip must start on an independent picture.')
        if sorted(got)!=list(range(a,a+n)):raise no('the clip must end right before an independent picture or at the end of the file.')
    return dict(path=m['path'],start=a,frames=n)
def write(p,dest,cancel,progress,first=0,stop=None,audio_rate=192000,size=None,fps=None,report=None):
    from .media import mix,samples,RATE,end,validate
    from .exporting import Progress,sound_stream
    validate(p);stop=end(p) if stop is None else stop;dest=Path(dest);report=report or Progress()
    if dest.exists():raise ValueError('A file with that name already exists. Choose another name.')
    q=plan(p,first,stop,size,fps);n=q['frames'];report.total=n;report.frame=0;report.path=str(dest);report.encoder='copy';report.compositor='None, the original video is kept';report.start=time.perf_counter();report.stage='Copying'
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix='.mp4',delete=False) as tmp:pass
    try:
        with av.open(q['path']) as src,av.open(tmp.name,'w',options={'movflags':'+faststart'}) as out:
            s=S.video(src);v=out.add_stream_from_template(s);a=sound_stream(out,'aac_mf',RATE,audio_rate);own=Fraction(cadence(p));zero=s.start_time or 0
            base=zero+round(Fraction(q['start'])/own/s.time_base);src.seek(int(base),stream=s,backward=True);origin=samples(p,first);heard=done=0;begun=False
            for packet in src.demux(s):
                if cancel.is_set():return False
                if packet.pts is None or done>=n:continue
                j=round((packet.pts-zero)*s.time_base*own)-q['start'];begun=begun or packet.is_keyframe and j==0
                if not begun or not 0<=j<n:continue
                packet.pts-=base;packet.dts=None if packet.dts is None else packet.dts-base;packet.stream=v;out.mux(packet);done+=1
                if done>heard or done==n:
                    upto=min(n,done+max(1,round(own/2))) if done<n else n;pos=samples(p,first+heard);count=samples(p,first+upto)-pos
                    if count>0:
                        af=av.AudioFrame.from_ndarray(np.ascontiguousarray(mix(p,pos,count).clip(-1,1).T),format='fltp',layout='stereo');af.sample_rate=RATE;af.pts=pos-origin;af.time_base=Fraction(1,RATE)
                        for x in a.encode(af):out.mux(x)
                    heard=upto
                report.step(done);progress(min(99,100*done//n))
            for x in a.encode():out.mux(x)
        report.stage='Checking the file'
        with av.open(tmp.name) as check:
            if check.streams.video[0].frames!=n or not check.streams.audio:raise ValueError('Output validation failed')
        (os.rename if os.name=='nt' else os.link)(tmp.name,dest);report.size=dest.stat().st_size;progress(100);return True
    finally:report.end=time.perf_counter();Path(tmp.name).unlink(missing_ok=True)
