"""Local beat detection from a clip's own sound. Uses NumPy only."""
import numpy as np

def check(frames):
    if not isinstance(frames,list) or len(frames)>20000 or any(type(f)!=int or not 0<=f<=10000000 for f in frames):raise ValueError('Beats are a list of frame numbers')

def onsets(pcm,rate):
    """Spectral flux, 100 values per second."""
    hop=rate//100;size=2048;mono=pcm if pcm.ndim==1 else pcm.mean(axis=1)
    if len(mono)<size*2:return np.zeros(0)
    n=(len(mono)-size)//hop;window=np.hanning(size).astype('f');old=None;out=np.zeros(n)
    for a in range(0,n,400):
        b=min(n,a+400);frames=np.lib.stride_tricks.sliding_window_view(mono[a*hop:(b-1)*hop+size],size)[::hop]*window
        mag=np.log1p(30*np.abs(np.fft.rfft(frames,axis=1))[:,:700]);before=np.vstack([mag[:1] if old is None else old,mag[:-1]])
        out[a:b]=np.maximum(0,mag-before).sum(axis=1);old=mag[-1:]
    smooth=np.convolve(out,np.ones(41)/41,'same');return np.maximum(0,out-smooth)/(out.std()+1e-9)

def track(pcm,rate):
    """Tempo in BPM, beat times in seconds and a confidence from 0 to 1."""
    e=onsets(pcm,rate)
    if len(e)<200 or e.max()<=0:return 0.,[],0.
    size=1<<int(np.ceil(np.log2(2*len(e))));auto=np.fft.irfft(abs(np.fft.rfft(e-e.mean(),size))**2)[:240]
    lags=np.arange(30,150);bpm=6000/lags;prior=np.exp(-.5*(np.log2(bpm/120)/.9)**2)
    score=(auto[lags]+.5*np.interp(lags*2,np.arange(240),auto,right=0))*prior;lag=int(lags[score.argmax()]);confidence=float(np.clip(auto[lag]/(auto[0]+1e-9),0,1))
    # Dynamic programming keeps a steady pulse while following strong onsets.
    total=e.copy();back=np.full(len(e),-1);gaps=np.arange(round(lag*.6),round(lag*1.7));cost=-6*np.log(gaps/lag)**2
    for i in range(gaps[0],len(e)):
        g=gaps[:max(0,np.searchsorted(gaps,i,'right'))]
        if len(g):
            v=total[i-g]+cost[:len(g)];j=v.argmax()
            if v[j]>0:total[i]=e[i]+v[j];back[i]=i-g[j]
    i=int(total[-lag:].argmax()+len(e)-lag);beats=[]
    while i>=0:beats.append(i);i=back[i]
    beats=np.array(beats[::-1]);strong=e.std()*.4
    while len(beats)>1 and e[max(0,beats[0]-3):beats[0]+4].max()<strong:beats=beats[1:]
    while len(beats)>1 and e[max(0,beats[-1]-3):beats[-1]+4].max()<strong:beats=beats[:-1]
    # A flux frame describes the end of its window.
    times=beats/100+1024/rate
    return 6000/lag if len(beats)<3 else 60/float(np.median(np.diff(times))) ,[float(t) for t in times],confidence

def clip_beats(p,c,cancel=None):
    """Beat frames of one timeline clip in sequence time. Volume, fades and other tracks are ignored."""
    from .media import mix,samples,RATE
    from .timing import rate
    solo=dict(c,at=0,gain=100,pan=0,fadeIn=0,fadeOut=0,track='A1',part='audio');solo.pop('keys',None);solo.pop('transition',None)
    q=dict(p,clips=[solo],layers=[],tones=[],mute=[],solo=[],master=100,volumes=p['volumes']|{'A1':100})
    if not p['media'][c['media']]['audio']:raise ValueError('This clip has no sound')
    if c['length']/rate(p)>1200:raise ValueError('Analyze up to 20 minutes at a time')
    total=samples(p,c['length']);parts=[]
    for i in range(0,total,RATE*10):
        if cancel is not None and cancel.is_set():return dict(bpm=0,frames=[],confidence=0)
        raw=mix(q,i,min(RATE*10,total-i)).mean(axis=1);parts.append(raw[:len(raw)//2*2].reshape(-1,2).mean(axis=1))
    bpm,times,sure=track(np.concatenate(parts),RATE//2)
    return dict(bpm=round(bpm,1),confidence=round(sure,2),frames=sorted({c['at']+round(t*rate(p)) for t in times if 0<=round(t*rate(p))<c['length']}))

def pulse(v,frames,prop,amount,decay,limits):
    """Key a property so it jumps on each frame and settles before the next."""
    check(frames)
    if prop not in limits or type(amount)!=int or type(decay)!=int or not 1<=decay<=240:raise ValueError('Choose a layer property, a whole amount and a decay of 1–240 frames')
    low,high,default=limits[prop];base=round(v.get(prop,default));keys={};inside=sorted(f-v['at'] for f in frames if 0<=f-v['at']<v['length'])
    if not inside or len(inside)>330:raise ValueError('Use 1–330 beats inside the layer')
    if inside[0]>1:keys['0']=base
    for i,f in enumerate(inside):
        if f and str(f-1) not in keys:keys[str(f-1)]=base
        keys[str(f)]=max(low,min(high,base+amount));rest=f+decay
        if i+1==len(inside) or rest<inside[i+1]-1:keys[str(rest)]=base
    v['keys'][prop]=keys;v.setdefault('ease',{})[prop]={str(f):'Ease out' for f in inside}
