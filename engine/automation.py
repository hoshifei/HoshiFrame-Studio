"""Reversible audio automation. Edits are stored as ordinary keyframes and fades."""
import numpy as np

def crossfade(p,op):
    right=next((c for c in p['clips'] if c['id']==op['id']),None)
    if not right or not right['track'].startswith('A'):raise ValueError('Select the incoming audio clip')
    others=[c for c in p['clips'] if c['track']==right['track'] and c['at']<right['at']<c['at']+c['length']]
    if len(others)!=1:raise ValueError('Overlap two audio clips first. Hold Alt while dragging one over the other, then add the crossfade.')
    left=others[0]
    length=left['at']+left['length']-right['at']
    if length>min(600,right['length']):raise ValueError('Use a shorter overlap')
    curve=op.get('curve','power')
    if curve not in ('linear','power'):raise ValueError('Choose linear or power')
    left.update(fadeOut=length,audio_out=curve)
    right.update(fadeIn=length,audio_in=curve)

def duck(p,source,target,depth=60):
    from .media import mix,samples,RATE
    from .project import end
    if source==target or not source.startswith('A') or not target.startswith('A') or not 1<=depth<=90:raise ValueError('Choose two different audio tracks')
    speech=dict(p,clips=[c for c in p['clips'] if c['track']==source],tones=[],layers=[],solo=[],mute=[],master=100)
    total=end(speech)
    if not total or total>20*60*p['fps']:raise ValueError('Select a dialogue track up to 20 minutes long')
    step=max(1,p['fps']//10)
    flags=[]
    for f in range(0,total,step):
        start=samples(p,f)
        pcm=mix(speech,start,samples(p,f+step)-start)
        flags.append(float(np.sqrt(np.mean(pcm**2)))>.016)
    levels=np.convolve(np.pad(np.array(flags,dtype=float),(2,2)),[.15,.2,.3,.2,.15],mode='valid')
    times=np.arange(len(flags))*step
    ops=[]
    for c in p['clips']:
        if c['track']!=target:continue
        if c.get('keys',{}).get('gain'):raise ValueError('Clear existing music gain keys before auto ducking')
        sequence=[]
        for f in range(0,c['length'],step):
            level=np.interp(f+c['at'],times,levels,right=0)
            sequence.append((f,round(c['gain']*(1-level*depth/100))))
        points={str(c['start']+f):gain for i,(f,gain) in enumerate(sequence) if i in (0,len(sequence)-1) or gain!=sequence[i-1][1] or gain!=sequence[i+1][1]}
        if len(set(points.values()))>1 or len(points) and next(iter(points.values()))!=c['gain']:
            ops.append(dict(action='automation',id=c['id'],property='gain',keys=points))
    if not ops:raise ValueError('No usable overlaps above the dialogue threshold')
    return ops
