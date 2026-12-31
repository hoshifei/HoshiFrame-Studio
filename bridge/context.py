"""Small, bounded, session-owned results only. Never writes user media."""
from collections import OrderedDict
import threading,json,hashlib,time,io,base64
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from engine.project import end
from engine.media import Render,mix,samples,RATE

class Cache:
    def __init__(self,limit=16*1024**2,ttl=600):
        self.limit,self.ttl=limit,ttl
        self.entries=OrderedDict()
        self.lock=threading.RLock()
        self.epoch=0
    def clear(self):
        with self.lock:
            self.entries.clear()
            self.epoch+=1
    def expire(self):
        with self.lock:
            for k,(_,stamp,_) in list(self.entries.items()):
                if time.monotonic()-stamp>self.ttl:del self.entries[k]
    def run(self,p,options):
        started=time.perf_counter()
        paths=set(p['media'][c['media']]['path'] for c in p['clips'])
        signature=[(s,Path(s).stat().st_mtime_ns,Path(s).stat().st_size) for s in sorted(paths)]
        key=hashlib.sha256(json.dumps([p,options,signature],sort_keys=True).encode()).digest()
        with self.lock:
            self.expire()
            epoch=self.epoch
            hit=key in self.entries
            if hit:
                value=self.entries[key][0]
                self.entries.move_to_end(key)
        if not hit:
            value=analyze(p,**options)
            size=len(json.dumps(value).encode())
            with self.lock:
                if self.epoch==epoch and size<=self.limit:
                    self.entries[key]=(value,time.monotonic(),size)
                    while sum(i[2] for i in self.entries.values())>self.limit:self.entries.popitem(last=False)
        return dict(value,cache_hit=hit,elapsed_ms=round((time.perf_counter()-started)*1000,2))

def analyze(p,start=0,stop=None,mode='balanced',count=6,images=False):
    stop=end(p) if stop is None else stop
    if not all(type(i)==int for i in (start,stop,count)) or not 0<=start<stop<=end(p) or not 1<=count<=12:
        raise ValueError('Use 1–12 frames inside the timeline')
    factor={'fast':1,'balanced':3,'detailed':6,'motion':8}[mode]
    count=min(stop-start,count)
    steps=min(stop-start,count*factor)
    render=Render()
    rows=[]
    previous=None
    from engine.timing import rate
    fps=rate(p)
    for i in range(steps):
        f=start+(stop-start)*i//steps
        frame=render.picture(p,f,min(192,max(32,192*p['w']//p['h'])))
        tiny=np.asarray(frame.resize((32,18)),dtype=np.float32)
        delta=0 if previous is None else round(float(np.abs(tiny-previous).mean()),1)
        previous=tiny
        pcm=mix(p,samples(p,f),min(RATE//10,samples(p,stop)-samples(p,f)))
        peak=float(abs(pcm).max())
        rms=float(np.sqrt(np.mean(pcm**2)))
        rows.append(dict(frame=f,seconds=round(f/fps,3),change=delta,peak=round(peak,3),
                         dark=bool(tiny.mean()<7),quiet=rms<.003))
    indices=[0]
    if mode=='motion':
        indices+=sorted(sorted(range(1,steps),key=lambda j:-rows[j]['change'])[:count-1])
    else:
        for i in range(1,count):
            indices.append(max(range(i*steps//count,(i+1)*steps//count),key=lambda j:rows[j]['change']))
    result=dict(sampled=steps,range=[start,stop],representatives=[rows[i] for i in indices],
                possible_cuts=[r['frame'] for r in rows if r['change']>35][:24],
                near_duplicates=sum(r['change']<1.5 for r in rows[1:]),
                sampled_clips=[r['frame'] for r in rows if r['peak']>=1][:16],
                sampled_quiet=sum(r['quiet'] for r in rows),sampled_dark=sum(r['dark'] for r in rows))
    if images:
        cols=min(3,count)
        canvas=Image.new('RGB',(cols*240,160*((count+cols-1)//cols)),'#12131e')
        draw=ImageDraw.Draw(canvas)
        for i,row in enumerate(result['representatives']):
            f=row['frame']
            im=render.picture(p,f,240)
            im.thumbnail((240,135))
            x,y=i%cols*240,i//cols*160
            canvas.paste(im,(x+(240-im.width)//2,y))
            draw.text((x+6,y+138),f'{i+1:02}   frame {f}    {f/fps:.3f}s')
        buf=io.BytesIO()
        canvas.save(buf,'JPEG',quality=82)
        result['data']=base64.b64encode(buf.getvalue()).decode()
    return result

def summary(p,revision,history,since):
    intervals=[]
    missing=[]
    for c in p['clips']:
        if c['track'].startswith('V') and c['track'] not in p['mute']:
            intervals.append((c['at'],c['at']+c['length']))
    for k,m in p['media'].items():
        if not Path(m['path']).is_file():missing.append(k)
    gaps=[]
    edge=0
    for a,b in sorted(intervals+[(end(p),end(p))]):
        if a>edge:gaps.append([edge,a])
        edge=max(b,edge)
    delta=[r for r in history if r['revision']>since]
    return dict(revision=revision,frames=end(p),fps=p['fps'],resolution=[p['w'],p['h']],
                media=len(p['media']),clips=len(p['clips']),locked=p.get('locked',[]),
                missing=missing[:20],video_gaps=gaps[:20],changes=delta[-12:],
                truncated=revision-since>len(delta[-12:]))
