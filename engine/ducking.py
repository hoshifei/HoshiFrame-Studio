"""Other sound gets quieter while a voice speaks. This is a rule of the sequence, not a set of keys.

The mix looks at the voice around every moment. So the rule follows clips that are moved, cut or recorded again, and the
result does not depend on where a preview or an export begins."""
from functools import lru_cache
from pathlib import Path
import re
import numpy as np

STEP=2400;FINE=240;RATE=48000;BLOCK=RATE*2 # The voice is judged every 50 ms.
FIELDS=dict(reduction=(1,60,14),threshold=(-70,-15,-48),attack=(.05,2,.25),hold=(0,5,.6),release=(.05,5,.7))
def rule(sources,targets=None,**kw):return dict(enabled=True,sources=list(sources),targets=targets)|{k:v[2] for k,v in FIELDS.items()}|kw
def validate(r):
    names=lambda v,least:isinstance(v,list) and least<=len(v)<=64 and all(isinstance(t,str) and re.fullmatch(r'A\d{1,2}',t) for t in v)
    if not isinstance(r,dict) or set(r)-{'enabled','sources','targets',*FIELDS} or type(r.get('enabled'))!=bool or not names(r.get('sources'),1) or r.get('targets') is not None and not names(r['targets'],0):
        raise ValueError('Lowering needs enabled, sources (audio tracks with the voice) and targets (audio tracks, or null for all others).')
    for k,(a,b,_) in FIELDS.items():
        if type(r.get(k)) not in (int,float) or not a<=r[k]<=b:raise ValueError(f'{k} must be a number from {a} to {b}.')

@lru_cache(4096)
def power(path,mtime,block):
    """Mean square of every 5 ms of one two-second block."""
    from .media import audio_block
    return (audio_block(path,block)**2).reshape(BLOCK//FINE,-1).mean(1)
def speaking(p,r,first,count):
    """One yes or no for each 50 ms of the sequence."""
    from .media import samples
    out=np.zeros(count,bool);need=10**(r['threshold']/10)
    for c in p['clips']:
        if c['track'] not in r['sources'] or c['track'] in p['mute'] or p.get('solo') and c['track'] not in p['solo'] or c.get('part')=='video':continue
        m=p['media'][c['media']];base=samples(p,c['at']);stop=samples(p,c['at']+c['length'])
        a=max(first,base//STEP);b=min(first+count,-(-stop//STEP))
        if b<=a or not m['audio']:continue
        if c.get('timing'):out[a-first:b-first]=True;continue # Changed speed: the whole clip counts as voice.
        at=(np.arange(a,b)[:,None]*STEP+np.arange(0,STEP,FINE)[None]);inside=(at>=base)&(at<stop);index=np.maximum(0,at-base+samples(p,c['start']))//FINE
        level=np.zeros(index.shape);mtime=Path(m['path']).stat().st_mtime_ns;n=BLOCK//FINE
        for k in range(index.min()//n,index.max()//n+1):
            here=index//n==k
            if here.any():level[here]=power(m['path'],mtime,int(k))[index[here]%n]
        out[a-first:b-first]|=(level*inside).mean(1)>=need
    return out
def gain(p,start,n):
    """Factor for every sample from start, or None when nothing is lowered here."""
    r=p.get('ducking')
    if not r or not r['enabled']:return None
    A,H,R=(max(1,round(r['attack']*RATE/STEP)),round(r['hold']*RATE/STEP),max(1,round(r['release']*RATE/STEP)))
    first=start//STEP-1;last=(start+n)//STEP+2;lo=first-H-R;on=speaking(p,r,lo,last+A-lo)
    if not on.any():return None
    i=np.arange(len(on));past=np.maximum.accumulate(np.where(on,i,-10**9));coming=np.minimum.accumulate(np.where(on,i,10**9)[::-1])[::-1]
    s=np.maximum(np.clip(1-(coming-i)/A,0,1),np.clip(1-np.maximum(0,i-past-H)/R,0,1))[first-lo:last-lo]
    return (10**(-r['reduction']/20*np.interp(np.arange(start,start+n),np.arange(first,last)*STEP+STEP//2,s)))[:,None]
def lowers(p,track):
    r=p.get('ducking');return bool(r) and track not in r['sources'] and (r['targets'] is None or track in r['targets'])
