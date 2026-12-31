"""Silence in narration. quiet_ranges is one threshold for an agent. detect and plan are Strip Silence.

Both measure the recorded file, independent of volume, effects and mixer. No model and no network."""
from .media import mix,samples,RATE
from .project import clip
import numpy as np

def quiet_ranges(p,clip_id,db=-42,minimum=0.5,most=50,longest=120,cancel=None):
    c=next(i for i in p['clips'] if i['id']==clip_id)
    if not -80<=db<=-15 or not .15<=minimum<=10 or c['length']>longest*p['fps']:
        raise ValueError('Choose a clip up to {longest} seconds and valid thresholds'.format(longest=longest))
    if c.get('timing'):raise ValueError('Analyze silence on an original-speed clip')
    m=p['media'][c['media']]
    if not m['audio']:raise ValueError('No audio')
    raw=dict(clip(p,c['media'],c['track'],0),start=c['start'],length=c['length'])
    solo=dict(p,clips=[raw],tones=[],layers=[],solo=[],mute=[],master=100,volumes={t:100 for t in p['volumes']}|{raw['track']:100})
    start=None
    ranges=[]
    fps=p['fps']
    for f in range(0,c['length'],fps):
        if cancel and cancel.is_set():raise ValueError('Cancelled')
        chunk=mix(solo,samples(p,f),samples(p,min(f+fps,c['length']))-samples(p,f))
        for i in range(f,min(f+fps,c['length'])):
            pcm=chunk[samples(p,i)-samples(p,f):samples(p,i+1)-samples(p,f)]
            quiet=np.sqrt(np.mean(pcm*pcm))<10**(db/20)
            if quiet and start is None:start=i
            if start is not None and (not quiet or i+1==c['length']):
                stop=i+int(quiet)
                if stop-start>=fps*minimum:ranges.append([start,stop])
                start=None
    return dict(id=clip_id,relative_frame_ranges=ranges[:most],truncated=len(ranges)>most,threshold_dbfs=db)

# Strip Silence ---------------------------------------------------------------------
# Seconds. db None: chosen for every clip from its own background and speech.
PRESETS={'Movie Review':dict(db=None,silence=.6,speech=.15,before=.12,after=.22),
    'Gentle':dict(db=None,silence=1.2,speech=.1,before=.2,after=.35),
    'Fast pace':dict(db=None,silence=.35,speech=.15,before=.07,after=.12)}
RANGES=dict(db=(-80,-15),silence=(.1,10),speech=(0,2),before=(0,1),after=(0,1))

def smooth(level):
    """Average power over 25 ms, so a single wave of a deep voice is not a pause."""
    power=10**(np.asarray(level)/10);return 10*np.log10(np.maximum(np.convolve(power,np.ones(5)/5,'same'),1e-14))
def background(level):
    """Background and speech level in dB. Digital silence says nothing about the room."""
    v=level[level>-110]
    return (float(np.percentile(v,5)),float(np.percentile(v,92))) if len(v)>=20 else (-110.,-110.)
def threshold(level):
    """Above the background, and far enough below the voice to keep quiet words."""
    noise,voice=background(smooth(level))
    if voice<-75:return -60 # Nothing but silence.
    return int(np.clip(round(min(max(noise+6,voice-30),max(voice-10,noise+2))),*RANGES['db']))
def runs(flag):
    """Start and end of every true part."""
    d=np.flatnonzero(np.diff(np.concatenate([[0],np.asarray(flag,np.int8),[0]])));return d.reshape(-1,2)
def detect(level,fps,length,hz,db=None,silence=.6,speech=.15,before=.12,after=.22):
    """Frame ranges without speech in a clip. level: dB for every step from the first frame of the clip on."""
    for k,v in dict(db=db,silence=silence,speech=speech,before=before,after=after).items():
        if v is not None and not RANGES[k][0]<=v<=RANGES[k][1]:raise ValueError(f'{k} must be between {RANGES[k][0]} and {RANGES[k][1]}')
    auto=threshold(level);db=auto if db is None else db;x=smooth(level);noise,_=background(x)
    # A word begins and ends below the threshold. Follow it down until the background is near.
    soft=min(db,max(db-6,noise+3));parts=[[a,b] for a,b in runs(x>soft) if x[a:b].max()>db];joined=[]
    for a,b in parts:
        if joined and a-joined[-1][1]<silence*hz:joined[-1][1]=b
        else:joined.append([a,b])
    kept=[]
    for a,b in joined:
        if b-a<speech*hz:continue # A click or a knock on the table.
        a,b=max(0,int(np.floor((a/hz-before)*fps+1e-6))),min(length,int(np.ceil((b/hz+after)*fps-1e-6)))
        if kept and a<=kept[-1][1]+1:kept[-1][1]=max(b,kept[-1][1])
        elif b>a:kept.append([a,b])
    out=[];at=0
    for a,b in [*kept,[length,length]]:
        if a-at>1:out.append([at,a])
        at=b
    return dict(ranges=out if kept else [],speech=len(kept),db=db,silent=not kept)
def plan(p,found,close=True,ripple=False,fade=0):
    """Edits for several clips, together one undo step. found: clip ID to ranges.

    close moves the parts of one clip together. Selected clips that follow on the same track come along, all others stay
    where they are. With ripple everything that follows on the track moves."""
    from .project import paired,end
    ops=[];gone={};clips=sorted((c for c in p['clips'] if c['id'] in found),key=lambda c:c['at']);mates={c['id']:m for c in clips for m in [paired(p,c) if c.get('link') else None] if m};ours={*found,*(m['id'] for m in mates.values())}
    for c in clips:
        shift=gone.get(c['track'],0) if close and not ripple else 0
        for v in (c,mates.get(c['id'])):
            # Something that is not selected may lie between two selected clips.
            if v and shift:shift=min(shift,v['at']-max((o['at']+o['length'] for o in p['clips'] if o['track']==v['track'] and o['id'] not in ours and o['at']<v['at']),default=0))
        if shift>0:ops.append(dict(action='move',id=c['id'],track=c['track'],at=c['at']-shift))
        cut=found[c['id']]
        if cut:ops.append(dict(action='remove_ranges',id=c['id'],ranges=[list(v) for v in cut],gaps=not close,ripple=bool(ripple),fade=fade))
        gone[c['track']]=max(0,shift)+sum(b-a for a,b in cut)
    return ops
