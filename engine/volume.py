"""Clip volume in decibels. Project files keep percent, where 100 is 0 dB, so older projects sound the same."""
import math
import numpy as np
from .project import LIMITS
from .timing import source,rate
from .peaks import HZ
LOW=-60.;HIGH=24.;MOST=LIMITS['gain'][1]

def decibels(v):return 20*math.log10(v/100) if v>0 else -math.inf
def percent(db):
    """Below −60 dB is silence."""
    if db<LOW-.05:return 0
    v=round(min(MOST,100*10**(min(HIGH,db)/20)),4);return int(v) if v==int(v) else v
def text(v):
    if v<=0:return 'Mute'
    db=round(decibels(v),1);return f'{db:+.1f} dB' if db else '0.0 dB'
def shifted(v,db):
    """A muted clip stays muted. Others stop at −60 and +24 dB."""
    return 0 if v<=0 else percent(max(LOW,min(HIGH,decibels(v)+db)))
def value(c,local):
    """Volume at a frame of the clip, exactly as the mixer reads it: straight between two keys."""
    points=c.get('keys',{}).get('gain')
    if not points:return np.full(np.shape(local),float(c['gain'])) if np.ndim(local) else c['gain']
    times=sorted(map(int,points));out=np.interp(np.asarray(local)+c['start'],times,[points[str(t)] for t in times]);return out if np.ndim(local) else float(out)
def usable(p,ids):
    """Sound clips that may be changed."""
    return [c for c in p['clips'] if c['id'] in ids and c['track'][0]=='A' and c['track'] not in p.get('locked',[])]
def change(p,ids,db):
    """Louder or quieter by the same number of decibels. Keyframes move together, so fades keep their shape."""
    out=[]
    for c in usable(p,ids):
        points=c.get('keys',{}).get('gain')
        if points:out.append(dict(action='automation',id=c['id'],property='gain',keys={k:shifted(v,db) for k,v in points.items()}))
        else:out.append(dict(action='set',id=c['id'],key='gain',value=shifted(c['gain'],db)))
    return out
def fixed(p,ids,v):
    """One value for the whole clip. Keyframes of the volume go away."""
    out=[]
    for c in usable(p,ids):
        if c.get('keys',{}).get('gain'):out.append(dict(action='automation',id=c['id'],property='gain',keys={}))
        out.append(dict(action='set',id=c['id'],key='gain',value=v))
    return out
def loudest(p,c,waves):
    """Highest measured sample of the clip at the output, with clip, track and master volume. Above 1 it distorts.
    None while the file is not read completely. Sound effects and other tracks are not part of it."""
    if not waves or not waves.done:return None
    n=max(1,min(1500,c['length']));local=np.linspace(0,c['length'],n+1);at=np.array([source(c,float(v)) for v in local])/rate(p);g=value(c,local);top=0.
    for x,y,k in zip(np.minimum(at[:-1],at[1:]),np.maximum(at[:-1],at[1:]),np.maximum(g[:-1],g[1:])):
        i=max(0,int(x*HZ+1e-6));j=min(waves.count,max(i+1,math.ceil(y*HZ-1e-6)))
        if j>i:top=max(top,max(int(waves.high[i:j].max()),-int(waves.low[i:j].min()))*float(k))
    return top/32767/100*output(p,c['track'],waves)
def output(p,track,waves):
    """What the mixer does after the clip. One-channel files play 3 dB lower on two loudspeakers."""
    return p['master']*p['volumes'].get(track,100)/1e4*(2**-.5 if waves.channels==1 else 1)
def warning(top):
    """Plain words, or nothing when it is safe."""
    return '' if not top or top<=1.0005 else f'Too loud: {20*math.log10(top):.1f} dB over the limit'
