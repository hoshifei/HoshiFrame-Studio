"""Sequence clock and non-destructive affine source mapping."""
from fractions import Fraction
from functools import lru_cache
import numpy as np

def cadence(p):
    return Fraction(p['fps']*1000,1001) if p.get('ntsc') else Fraction(p['fps'],1)

def rate(p):return float(cadence(p))

def validate(p,c):
    timing=c.get('timing')
    if not timing:
        m=p['media'][c['media']]
        if m['kind']!='image' and c['start']+c['length']>m['frames']:raise ValueError('Outside source handles')
        return
    a,b,n,reverse,freeze,pitch=timing
    if any(type(v)!=int or not 0<v<=10000000 for v in (b,n)) or type(a)!=int or a<0:raise ValueError('Invalid source span')
    if any(type(v)!=bool for v in (reverse,freeze,pitch)):raise ValueError('Invalid timing flags')
    if a+b>p['media'][c['media']]['frames'] or c['start']<a or c['start']-a+c['length']>n:
        raise ValueError('Outside retimed span')
    if not freeze and not .1<=b/n<=8:raise ValueError('Use rates from 10% to 800%')
    if pitch and (not .5<=b/n<=2 or max(n,b)>90*rate(p)):raise ValueError('Pitch lock supports 0.5–2× up to 90 seconds')
    if p['media'][c['media']]['kind']=='image':raise ValueError('Use source duration for stills')

def source(c,x):
    if not c.get('timing'):return c['start']+x
    a,b,n,reverse,freeze,_=c['timing']
    if freeze:return a
    offset=min(b-1,max(0,int((c['start']-a+x)*b/n)))
    return a+(b-1-offset if reverse else offset)

def retime(c,op):
    first,last=source(c,0),source(c,c['length']-1)
    if c.get('timing') and c['timing'][2]==c['length'] and not c['timing'][4]:
        first=c['timing'][0];last=first+c['timing'][1]-1
    a,b=min(first,last),abs(last-first)+1
    length=op['length']
    freeze=op.get('freeze',False)
    if freeze:
        if not 0<=op['at']-c['at']<c['length']:raise ValueError('Place playhead on clip')
        a=source(c,op['at']-c['at']);b=1
    c.update(start=a,length=length,timing=[a,b,length,op.get('reverse',False),freeze,op.get('pitch',False)])
    if length==b and not any(c['timing'][3:]):c.pop('timing')

def gather(path,c,p,positions):
    from .dsp import block_for
    from .media import RATE
    out=np.zeros((len(positions),2),dtype='f')
    valid=positions>=0
    indices=positions//(2*RATE)
    for block in np.unique(indices[valid]):
        mask=valid&(indices==block)
        out[mask]=block_for(path,int(block),c,p)[positions[mask]%(RATE*2)]
    return out

@lru_cache(2)
def stretch(path,mtime,a,b,n,clock,fx):
    from .dsp import graph
    from .media import RATE
    import json
    p=dict(fps=clock[0],ntsc=clock[1])
    c=dict(start=a,length=b,audio_fx=json.loads(fx))
    start=round(a*RATE/rate(p));size=round(b*RATE/rate(p))
    audio=gather(path,c,p,np.arange(start,start+size))
    output=round(n*RATE/rate(p))
    pad=max(0,output-len(audio))+RATE//8
    data=graph(np.pad(audio,((0,pad),(0,0))),[('atempo',str(b/n))])
    return data[:output].copy()

def pcm(path,c,p,local,count):
    from .media import samples,RATE
    from pathlib import Path
    import json
    a,b,n,reverse,hold,pitch=c['timing']
    if hold:return np.zeros((count,2),dtype='f')
    idx=np.arange(count)+local+samples(p,c['start']-a)
    if pitch:
        audio=stretch(path,Path(path).stat().st_mtime_ns,a,b,n,(p['fps'],p.get('ntsc',False)),json.dumps(c.get('audio_fx',[])))
        return (audio[::-1] if reverse else audio)[np.clip(idx,0,len(audio)-1)]
    positions=idx*(b/n)
    if reverse:positions=samples(p,b)-1-positions
    positions=np.clip(positions,0,max(0,samples(p,b)-1))+samples(p,a)
    j=positions.astype(np.int64);frac=(positions-j)[:,None]
    mapped=dict(c,start=a,length=b)
    return gather(path,mapped,p,j)*(1-frac)+gather(path,mapped,p,j+1)*frac
