"""Cuts inside a recorded video, found by comparing small pictures. No model. It finds hard cuts.
Slow dissolves and fades are not found, and a short flash does not count as a cut."""
import math
import numpy as np
from .timing import rate,source
from . import streams as S

WIDE,HIGH=48,27
def target_of(p,target):
    """(media entry, first source frame, stop, clip or None)"""
    c=next((c for c in p['clips'] if c['id']==target),None);m=p['media'].get(c['media'] if c else target)
    if not m or m['kind']!='video':raise ValueError('Choose a video clip or a video file.')
    if c:
        if c.get('timing'):raise ValueError('Find scenes before changing the speed of the clip.')
        return m,c['start'],c['start']+c['length'],c
    return m,0,m['frames'],None
def measure(p,target,cancel=None,progress=lambda n:None):
    """How different each frame is from the one before, 0 to 100. One pass over the file, slow part."""
    import av
    from .resources import heavy,Cancelled
    m,a,b,_=target_of(p,target);fps=rate(p);small=[];times=[]
    if (b-a)/fps>7200:raise ValueError('Find scenes in up to two hours at a time.')
    with heavy('Scenes',cancel),av.open(m['path']) as f:
        s=S.video(f);s.thread_type='AUTO';zero=float((s.start_time or 0)*s.time_base);f.seek(max(0,int((a/fps-1+zero)*1e6)),backward=True) if a else None
        for n,frame in enumerate(f.decode(s)):
            t=frame.time-zero
            if t<a/fps-1.5/fps:continue
            if t>=b/fps-1e-4:break
            small.append(frame.reformat(width=WIDE,height=HIGH,format='rgb24',interpolation='AREA').to_ndarray().astype(np.int16));times.append(t)
            if n%50==0:
                if cancel is not None and cancel.is_set():raise Cancelled('Scenes')
                progress(min(99,int(100*(t-a/fps)*fps/(b-a))))
    change=[0.]
    for i in range(1,len(small)):
        d=float(np.abs(small[i]-small[i-1]).mean())
        # A flash returns to the picture it interrupted. Then this is no new scene.
        for back in (1,2,3):
            for ahead in (1,2,3):
                if i-back>=0 and i+ahead<len(small) and back+ahead<5:d=min(d,float(np.abs(small[min(len(small)-1,i+ahead)]-small[i-back]).mean())+0.)
        change.append(round(d/2.55,2))
    return dict(times=[round(t,4) for t in times],change=change)
def cuts(p,target,data,sensitivity=50,minimum=.5):
    """Source frames where a new scene begins. sensitivity 1 to 100, minimum seconds of one scene."""
    if type(sensitivity)!=int or not 1<=sensitivity<=100:raise ValueError('sensitivity is 1 to 100.')
    if type(minimum) not in (int,float) or not 0<=minimum<=60:raise ValueError('minimum is 0 to 60 seconds.')
    m,a,b,c=target_of(p,target);fps=rate(p);v=np.array(data['change']);t=data['times'];least=2+22*((100-sensitivity)/100)**1.5;ratio=1.6+3.4*(100-sensitivity)/100;out=[];last=a
    for i in range(1,len(v)):
        near=np.concatenate([v[max(1,i-8):i],v[i+1:i+9]]);usual=float(np.median(near)) if len(near) else 0.
        if v[i]<least or v[i]<ratio*usual+1:continue
        f=math.ceil(t[i]*fps-1e-3)
        if not a<f<b or f-last<max(1,minimum*fps):continue
        out.append(dict(frame=f,change=float(v[i])));last=f
    if out and b-out[-1]['frame']<minimum*fps:out.pop()
    return [dict(v,at=c['at']+v['frame']-c['start']) if c else v for v in out]
def splits(clip,found):
    """Edits from the last cut to the first, so the first part keeps its name for the next one."""
    return [dict(action='split',id=clip['id'],at=v['at']) for v in sorted(found,key=lambda v:-v['at'])]
