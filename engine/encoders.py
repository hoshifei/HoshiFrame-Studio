"""Verify software and hardware encoders in short-lived processes."""
import sys,subprocess,os
from pathlib import Path

from .formats import ENCODERS,FORMATS,HARDWARE,LABELS,SOUND_ONLY,split,built
CANDIDATES=tuple(ENCODERS)

def builtin():
    """Encoders that need no graphics card. Hardware needs a real test."""
    return [c for c in ENCODERS if c in built() and c not in HARDWARE]

def order_of(codec):
    """Encoders to try, always of one format. A format starts with the graphics card. A failed start moves on, so nothing is assumed."""
    from .resources import limits
    kind,one=split(codec);every=[c for c in FORMATS[kind][2] if c in built()];slow=[c for c in every if c not in HARDWARE]
    if one:return [one]+[c for c in slow if c!=one]
    return every if limits.encode else slow or every
def deliver(p,dest,cancel,progress,codec='mp4',*args,used=None,report=None,**kw):
    """Export, moving to the next encoder only when one cannot start."""
    from .exporting import Progress
    report=report or Progress()
    from .media import export,EncoderUnavailable
    from .resources import heavy,low_priority,Cancelled
    from .log import LOG
    if codec=='copy':
        from . import passthrough
        try:
            with heavy('Export',cancel):result=passthrough.write(p,dest,cancel,progress,*args[:2],audio_rate=args[3] if len(args)>3 else 192000,report=report,**{k:v for k,v in kw.items() if k in ('first','stop','audio_rate','size','fps')})
        except Cancelled:result=False
        report.stage='Finished' if result else 'Cancelled';return result
    if split(codec)[0] in SOUND_ONLY:
        from .exporting import sound
        try:
            with heavy('Export',cancel):low_priority();result=sound(p,dest,cancel,progress,split(codec)[0],*args[:2],report=report,**{k:v for k,v in kw.items() if k in ('first','stop')})
        except Cancelled:result=False
        if used is not None:used.append(report.encoder)
        report.stage='Finished' if result else 'Cancelled';return result
    order=list(dict.fromkeys(order_of(codec)))
    for i,name in enumerate(order):
        try:
            with heavy('Export',cancel):
                low_priority();result=export(p,dest,cancel,progress,name,*args,report=report,**kw)
            if used is not None:used.append(name)
            report.stage='Finished' if result else 'Cancelled';return result
        except Cancelled:report.stage='Cancelled';return False
        except EncoderUnavailable as exc:
            LOG.warning('Encoder fallback: %s',exc);report.notes.append(str(exc))
            if i==len(order)-1:
                from .formats import missing
                kind=split(codec)[0];others=' or '.join(FORMATS[k][0].split(' — ')[0] for k in ('mp4','av1','webm') if k!=kind and not missing(k))
                raise ValueError(f"{FORMATS[kind][0].split(' — ')[0]} could not be encoded on this computer. {missing(kind) or exc} Try {others or 'another format'} instead.") from exc
    raise ValueError('This build has no encoder for that format.')

def probe_encoders():
    from concurrent.futures import ThreadPoolExecutor
    def one(codec):
        if codec not in built():return False
        try:
            r=subprocess.run([sys.executable,'-m','engine.encoders',codec],cwd=Path(__file__).resolve().parents[1],
                capture_output=True,timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            return r.returncode==0
        except (OSError,subprocess.TimeoutExpired):return False
    with ThreadPoolExecutor(2) as pool:return dict(zip(CANDIDATES,pool.map(one,CANDIDATES)))

if __name__=='__main__':
    import tempfile,threading,av
    from engine.project import new,clip
    from engine.media import export
    from PIL import Image
    codec=sys.argv[1]
    assert codec in CANDIDATES
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'sample.png'
        Image.new('RGB',(1280,720),'red').save(path)
        p=new(1280,720,30)
        p['media']['m']=dict(path=str(path),kind='image',frames=6,audio=False)
        p['clips'].append(clip(p,'m','V1',0))
        dest=path.with_suffix(FORMATS[split(codec)[0]][1][0])
        assert export(p,dest,threading.Event(),lambda n:None,codec)
        with av.open(str(dest)) as src:
            frames=list(src.decode(video=0))
            assert len(frames)==6 and frames[-1].to_image().getpixel((120,120))[0]>220
