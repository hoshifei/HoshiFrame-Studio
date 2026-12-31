"""Measurements of sound: level, beats, bars, voice-like parts, silence and strong moments. NumPy only, no model.
Tempo, bars and voice are estimates and carry a confidence. Results are kept on disk for the same file and range."""
import hashlib,json,os
from pathlib import Path
import numpy as np
from .timing import rate

FEATURES=('level','beats','voice','silence','highlights')
HZ=24000;HOP=240 # 100 values per second
def solo(p,target,start=None,stop=None):
    """(project, first frame, frames, offset) with only the asked sound. target is a clip ID, a media ID or 'timeline'."""
    from .project import clip,end
    whole=lambda a,b,limit:(0 if a is None else a,limit if b is None else b)
    def check(a,b,low,high):
        if type(a)!=int or type(b)!=int or not low<=a<b<=high:raise ValueError(f'The range must be inside {low} to {high}.')
    if target=='timeline':
        a,b=whole(start,stop,end(p));check(a,b,0,end(p));return p,a,b-a,a
    c=next((c for c in p['clips'] if c['id']==target),None)
    if c:
        if not p['media'][c['media']]['audio']:raise ValueError('This clip has no sound.')
        a=c['at'] if start is None else start;b=c['at']+c['length'] if stop is None else stop;check(a,b,c['at'],c['at']+c['length'])
        one=dict(c,at=0,gain=100,pan=0,fadeIn=0,fadeOut=0,track='A1',part='audio');[one.pop(k,None) for k in ('keys','transition','audio_fx','effects','grade','mask','link')];first=a-c['at'];offset=a;n=b-a
    elif target in p['media']:
        m=p['media'][target]
        if not m['audio']:raise ValueError('This media has no sound.')
        a,b=whole(start,stop,m['frames']);check(a,b,0,m['frames']);one=dict(clip(p,target,'A1',0),part='audio');first=a;offset=a;n=b-a
    else:raise ValueError('Unknown target. Use a clip ID, a media ID or timeline.')
    return dict(p,clips=[one],layers=[],tones=[],mute=[],solo=[],master=100,volumes=p['volumes']|{'A1':100}),first,n,offset
def pcm_of(q,first,n,cancel=None,hz=HZ):
    """Mono samples of a frame range."""
    from .media import mix,samples,RATE
    a=samples(q,first);total=samples(q,first+n)-a;k=RATE//hz;out=[]
    for i in range(0,total,RATE*10):
        if cancel is not None and cancel.is_set():
            from .resources import Cancelled
            raise Cancelled('Listening')
        x=mix(q,a+i,min(RATE*10,total-i)).mean(axis=1);out.append(x[:len(x)//k*k].reshape(-1,k).mean(axis=1))
    return np.concatenate(out) if out else np.zeros(0)
def key_of(p,target,start,stop,extra):
    """Same files, edits and settings give the same key."""
    from .project import end
    c=next((c for c in p['clips'] if c['id']==target),None);used={c['media']} if c else {target} if target in p['media'] else {c['media'] for c in p['clips']};files=[]
    for k in sorted(used):
        f=p['media'][k]['path'];s=os.stat(f);files.append((f,s.st_size,s.st_mtime_ns))
    body=[p['clips'],p['volumes'],p['master'],p['mute'],p.get('solo'),p.get('tones')] if target=='timeline' else c and {k:c.get(k) for k in ('start','length','at','timing')}
    return hashlib.sha256(json.dumps(['v1',files,body,rate(p),end(p) if target=='timeline' else 0,start,stop,extra],sort_keys=True).encode()).hexdigest()
class Store:
    """Small JSON results in the cache folder. The oldest go first."""
    def __init__(self,folder,limit=200):self.folder=Path(folder);self.limit=limit
    def get(self,key):
        try:return json.loads((self.folder/(key+'.json')).read_text(encoding='utf8'))
        except (OSError,ValueError):return None
    def put(self,key,value):
        from .project import atomic
        self.folder.mkdir(parents=True,exist_ok=True);atomic(self.folder/(key+'.json'),json.dumps(value).encode());files=sorted(self.folder.glob('*.json'),key=lambda f:f.stat().st_mtime)
        for f in files[:-self.limit]:f.unlink(missing_ok=True)

def spectra(x):
    """Per 10 ms: level, share and change of the voice band, and low-band attack."""
    size=1024;n=max(0,(len(x)-size)//HOP);window=np.hanning(size).astype('f');f=np.fft.rfftfreq(size,1/HZ);voice=(f>=250)&(f<=3800);low=f<150;out=np.zeros((n,4),'f');old=None
    for a in range(0,n,2000):
        b=min(n,a+2000);mag=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x[a*HOP:(b-1)*HOP+size],size)[::HOP]*window,axis=1))**2+1e-12
        band=mag[:,voice];bass=np.log1p(1e3*mag[:,low].sum(axis=1));out[a:b,0]=np.sqrt(mag.sum(axis=1)/size**2*2);out[a:b,1]=band.sum(axis=1)/mag.sum(axis=1);out[a:b,2]=np.exp(np.log(band).mean(axis=1))/band.mean(axis=1);out[a:b,3]=np.maximum(0,np.diff(bass,prepend=bass[:1] if old is None else old));old=bass[-1:]
    return out
def ranges(flag,shortest,gap):
    """Joined true parts of a per-10-ms flag, as index pairs."""
    edges=np.flatnonzero(np.diff(np.concatenate([[0],flag.astype(int),[0]])));out=[]
    for a,b in edges.reshape(-1,2).tolist():
        if out and a-out[-1][1]<gap:out[-1][1]=b
        else:out.append([a,b])
    return [r for r in out if r[1]-r[0]>=shortest]
def known(features,points,highlight):
    """Reject wrong settings before any work starts."""
    unknown=set(features)-set(FEATURES)
    if unknown or not features:raise ValueError('Features are '+', '.join(FEATURES)+'.')
    if type(points)!=int or not 4<=points<=400 or not 1<=highlight<=180:raise ValueError('Use 4–400 points and highlights of 1–180 seconds.')
def analyze(p,target,start=None,stop=None,features=FEATURES,points=48,highlight=15.,floor=-42,cancel=None,progress=lambda n:None):
    """All times are frames: of the sequence for clips and the timeline, of the source for media."""
    from .beats import track
    known(features,points,highlight)
    fps=rate(p);q,first,n,offset=solo(p,target,start,stop)
    if n/fps>1800:raise ValueError('Analyze up to 30 minutes at a time.')
    x=pcm_of(q,first,n,cancel);progress(40);frame=lambda t:offset+min(n-1,max(0,round(t*fps)));out=dict(target=target,range=[offset,offset+n],seconds=round(n/fps,3),fps=round(fps,3),frames='source' if target in p['media'] else 'sequence')
    s=spectra(x);rms=s[:,0] if len(s) else np.zeros(1);db=20*np.log10(np.maximum(rms,1e-6));beats=[];bars=[];progress(65)
    if {'beats','highlights'}&set(features):
        bpm,beats,sure=track(x,HZ);low=s[:,3] if len(s) else np.zeros(1);hit=lambda t:float(low[max(0,int(t*100)-4):int(t*100)+5].max(initial=0));bar_sure=0.
        if len(beats)>=12:
            score=np.array([np.mean([hit(t) for t in beats[k::4]]) for k in range(4)]);k=int(score.argmax());bars=beats[k::4];rest=np.delete(score,k);bar_sure=float(np.clip((score[k]-rest.mean())/(score[k]+1e-6),0,1))
        if 'beats' in features:out|=dict(bpm=round(bpm,2),beat_confidence=round(sure,2),beats=sorted({frame(t) for t in beats}),downbeats=sorted({frame(t) for t in bars}),downbeat_confidence=round(bar_sure,2),downbeat_method='estimate, assumes four beats per bar')
    if 'level' in features:
        cut=np.array_split(db,min(points,len(db)));out|=dict(peak_db=round(float(20*np.log10(max(1e-6,float(np.abs(x).max(initial=0))))),1),mean_db=round(float(20*np.log10(max(1e-6,float(np.sqrt(np.mean(x**2))) if len(x) else 0))),1),envelope=dict(step_frames=round(n/len(cut),2),db=[round(float(20*np.log10(max(1e-6,np.sqrt(np.mean(10**(c/10)))))),1) for c in cut]))
    pair=lambda rs:[[frame(a/100),max(frame(a/100)+1,offset+min(n,round(b/100*fps)))] for a,b in rs]
    if 'silence' in features:out['silence']=pair(ranges(db<floor,30,5))[:200]
    if 'voice' in features and len(s):
        # Voices put most energy into the middle band, in tonal bursts at the pace of syllables.
        smooth=lambda v,k:np.convolve(v,np.ones(k)/k,'same');tonal=1-smooth(s[:,2],15);lively=np.sqrt(np.maximum(0,smooth((db-smooth(db,60))**2,60)));likely=np.clip((smooth(s[:,1],25)-.35)/.4,0,1)*np.clip((tonal-.55)/.3,0,1)*np.clip(lively/5,0,1)*(db>max(-50,np.percentile(db,95)-32));flag=smooth(likely,40)>.3;found=ranges(flag,40,45)
        out['voice']=dict(ranges=pair(found)[:200],share=round(float(flag.mean()),2),confidence=round(float(likely[flag].mean()) if flag.any() else 0,2),method='estimate from the spectrum. Music with lead instruments can look like a voice. Use transcribe_audio for words.')
    progress(85)
    if 'highlights' in features and len(s)>200:
        size=min(len(rms),int(highlight*100));total=np.concatenate([[0],np.cumsum(rms**2)]);starts=[t for t in (bars or beats) if t*100+size<=len(rms)] or [i/100 for i in range(0,max(1,len(rms)-size+1),50)]
        level=np.array([np.sqrt((total[int(t*100)+size]-total[int(t*100)])/size) for t in starts]);before=np.array([np.sqrt((total[int(t*100)]-total[max(0,int(t*100)-300)])/max(1,min(300,int(t*100)))) if t>.5 else level[i] for i,t in enumerate(starts)]);drive=np.array([low_[0] for low_ in [(float(s[int(t*100):int(t*100)+size,3].mean()),) for t in starts]])
        norm=lambda v:(v-v.min())/(np.ptp(v)+1e-9);score=.55*norm(level)+.25*norm(drive)+.2*norm(np.clip(level-before,0,None));picks=[]
        for i in np.argsort(-score):
            if all(abs(starts[i]-starts[j])*100>=size*.6 for j in picks):picks.append(int(i))
            if len(picks)==5:break
        out['highlights']=[dict(start=frame(starts[i]),stop=min(offset+n,frame(starts[i])+round(size/100*fps)),score=round(float(score[i]),2),on='bar' if bars else 'beat' if beats else 'time') for i in picks];out['highlight_method']='louder, busier parts that follow a rise. This does not know the lyrics or the meaning.'
    progress(100);return out

def loudness(p,a,b,step,low=False,cancel=None):
    """0–1 level every few frames, scaled to the loudest part. low keeps only bass and drums."""
    fps=rate(p);x=pcm_of(solo(p,'timeline')[0],a,b-a,cancel)
    if low:
        size=len(x);f=np.fft.rfft(x);f[int(160*size/HZ):]=0;x=np.fft.irfft(f,size)
    n=-(-(b-a)//step);edges=[int(i*step/fps*HZ) for i in range(n+1)];out=np.array([np.sqrt(np.mean(x[lo:max(lo+1,hi)]**2)) if lo<len(x) else 0. for lo,hi in zip(edges,edges[1:])]);top=np.percentile(out,98) if len(out) else 0
    if top<1e-4:raise ValueError('There is no audible sound under this layer.')
    return np.clip(out/top,0,1).tolist()
# Speech ----------------------------------------------------------------------
def steady(words,sure):
    """Remove what a stuck model leaves behind: words without duration, and a group that repeats more than three times."""
    kept=[(w,c) for w,c in zip(words,sure) if w[1]-w[0]>=.03];removed=len(words)-len(kept);out=[]
    same=lambda a,b:[x[0][2].casefold().strip('.,!?') for x in a]==[x[0][2].casefold().strip('.,!?') for x in b]
    for item in kept:
        out.append(item)
        for n in range(1,9):
            if len(out)>=4*n and all(same(out[-n:],out[-n*(i+1):-n*i or None]) for i in range(1,4)):del out[-n:];removed+=n;break
    return [w for w,_ in out],[c for _,c in out],removed
def phrases(words,gap=.55,longest=42):
    """Group words into short readable lines."""
    out=[]
    for a,b,w in words:
        w=w.strip()
        if not w:continue
        last=out[-1] if out else None
        if last and a-last[1]<gap and len(last[2])+1+len(w)<=longest and last[2][-1] not in '.?!':last[1]=b;last[2]+=' '+w
        else:out.append([a,b,w])
    return out
def python():
    f=Path(__file__).resolve().parents[1]/'.ai/Scripts/python.exe'
    if not f.exists():raise ValueError('Speech recognition is not installed. See INSTALLATION.md. Nothing is downloaded automatically.')
    return f
def transcribe(p,target,start=None,stop=None,language='',cancel=None,progress=lambda n:None):
    """Words with times from the installed Whisper Base model, on this computer. Frames as in analyze()."""
    import re,subprocess,tempfile,wave
    from .resources import heavy
    if language and not re.fullmatch('[a-z]{2,3}',language):raise ValueError('Language is a code such as en or ja, or empty for automatic.')
    fps=rate(p);q,first,n,offset=solo(p,target,start,stop);exe=python()
    if n/fps>1800:raise ValueError('Transcribe up to 30 minutes at a time.')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,heavy('Speech',cancel):
        folder=Path(tmp);x=pcm_of(q,first,n,cancel,16000)
        with wave.open(str(folder/'input.wav'),'wb') as w:w.setparams((1,2,16000,0,'NONE',''));w.writeframes((x.clip(-1,1)*32767).astype('<i2').tobytes())
        (folder/'job.json').write_text(json.dumps(dict(task='words',language=language)),encoding='utf8');progress(5)
        run=subprocess.Popen([str(exe),'-I',str(Path(__file__).resolve().parents[1]/'speech_worker.py'),str(folder/'job.json')],stdout=subprocess.PIPE,stderr=open(folder/'err.txt','wb'),stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
        import threading
        done=threading.Event()
        def watch():
            while not done.wait(.2):
                if cancel is not None and cancel.is_set():run.kill();return
        threading.Thread(target=watch,daemon=True).start()
        try:
            for line in run.stdout:
                m=re.search(rb'(\d+) %',line)
                if m:progress(5+int(int(m[1])*.9))
            run.wait()
        finally:
            done.set()
            if run.poll() is None:run.kill()
        if cancel is not None and cancel.is_set():
            from .resources import Cancelled
            raise Cancelled('Speech')
        if run.returncode:
            why=(folder/'err.txt').read_text(encoding='utf8',errors='replace').strip().split('\n')[-1];raise ValueError('Speech recognition stopped: '+why[-200:])
        r=json.loads((folder/'words.json').read_text(encoding='utf8'))
    frame=lambda t:offset+min(n,max(0,round(t*fps)));line=lambda a,b,w:dict(at=min(frame(a),offset+n-1),stop=max(frame(a)+1,frame(b)),text=w);words,sure,removed=steady(r['words'],r['confidence'])
    return dict(target=target,range=[offset,offset+n],frames='source' if target in p['media'] else 'sequence',words=[line(*w)|({'confidence':round(c,2)} if c is not None else {}) for w,c in zip(words,sure)],phrases=[line(*w) for w in phrases(words)],text=' '.join(w[2].strip() for w in words),model='Whisper Base, local',notes='Sung or loud passages are less reliable. Check names and numbers.'+(f' {removed} repeated or empty words were removed, which is a sign of low reliability here.' if removed else ''))
def to_clip(cues,c):
    """Move source-frame cues of a media item to where a clip shows them. Speed changes are followed."""
    from .timing import source
    out=[]
    if not c.get('timing'):
        for v in cues:
            a,b=max(v['at'],c['start']),min(v['stop'],c['start']+c['length'])
            if b>a:out.append(dict(at=a-c['start']+c['at'],stop=b-c['start']+c['at'],text=v['text']))
        return out
    where=[source(c,i) for i in range(c['length'])]
    for v in cues:
        inside=[i for i,f in enumerate(where) if v['at']<=f<v['stop']]
        if inside:out.append(dict(at=c['at']+inside[0],stop=c['at']+inside[-1]+1,text=v['text']))
    return out
