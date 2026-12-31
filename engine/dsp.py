"""Bounded PCM processing. Each two-second window uses source preroll and lookahead."""
from functools import lru_cache
from fractions import Fraction
from pathlib import Path
import numpy as np
import av

RATE=48000
AUDIO=('Parametric EQ','Compressor','Limiter','Noise gate','Expander','De-esser','Noise reduction','High-pass','Low-pass',
       'Voice level','Room reverb','Delay','Chorus','Distortion','Pitch shift','Flanger','Stereo width','Tremolo')

# Exact controls. An item with 'settings' uses them, one without keeps the single amount of earlier versions.
SETTINGS={
 'Parametric EQ':dict(low=(-18,18,0),low_freq=(40,500,140),mid=(-18,18,0),mid_freq=(300,6000,2500),mid_width=(.3,4,1),high=(-18,18,0),high_freq=(3000,14000,8000)),
 'Compressor':dict(threshold=(-60,0,-24),ratio=(1,20,3),attack=(.1,200,8),release=(10,2000,150),makeup=(0,24,4)),
 'Limiter':dict(ceiling=(-20,0,-1),release=(5,500,60)),
 'Noise gate':dict(threshold=(-80,-10,-48),reduction=(0,80,18),attack=(.1,200,4),release=(10,2000,220)),
 'De-esser':dict(strength=(0,100,45)),
 'Noise reduction':dict(reduction=(1,40,12),floor=(-80,-20,-50),follow=(0,1,0)),
 'High-pass':dict(frequency=(20,1000,80)),'Low-pass':dict(frequency=(1000,20000,14000)),
 'Voice level':dict(gain=(-24,36,0))}
def exact(name,s):
    v={k:d[2] for k,d in SETTINGS[name].items()}|s;lin=lambda db:10**(db/20)
    if name=='Parametric EQ':return [('bass',f"g={v['low']}:f={v['low_freq']}"),('equalizer',f"f={v['mid_freq']}:t=o:w={v['mid_width']}:g={v['mid']}"),('treble',f"g={v['high']}:f={v['high_freq']}")]
    return [{'Compressor':lambda:('acompressor',f"threshold={max(.000977,lin(v['threshold']))}:ratio={v['ratio']}:attack={v['attack']}:release={v['release']}:makeup={lin(v['makeup'])}"),
        'Limiter':lambda:('alimiter',f"limit={lin(v['ceiling'])}:release={v['release']}:level=false:latency=true"),
        'Noise gate':lambda:('agate',f"threshold={lin(v['threshold'])}:ratio=9000:range={lin(-v['reduction'])}:attack={v['attack']}:release={v['release']}"),
        'De-esser':lambda:('deesser',f"i={v['strength']/100}:m=.9:f=.45"),
        'Noise reduction':lambda:('afftdn',f"nr={v['reduction']}:nf={v['floor']}:tn={int(v['follow'])}"),
        'High-pass':lambda:('highpass',f"f={v['frequency']}"),'Low-pass':lambda:('lowpass',f"f={v['frequency']}"),
        'Voice level':lambda:('volume',f"{v['gain']}dB")}[name]()]

def options(name,n):
    a=n/100
    return {
        'Parametric EQ':('equalizer',f'f=1000:t=q:w=1:g={12*a}'),
        'Compressor':('acompressor',f'threshold={.65-.59*a}:ratio={2+10*a}:attack=8:release=120:makeup=1.3'),
        'Limiter':('alimiter',f'limit={.95-.7*a}:level=false:latency=true'),
        'Noise gate':('agate',f'threshold={.003+.09*a}:ratio=20:range=0:attack=3:release=65'),
        'Expander':('agate',f'threshold={.1+.3*a}:ratio={1.1+2*a}:range=.1:knee=4'),
        'De-esser':('deesser',f'i={a}:m=.9:f=.45'),
        'Noise reduction':('afftdn',f'nr={1+a*24}:nf=-36'),
        'Voice level':('volume',f'{a*12}dB'),
        'High-pass':('highpass',f'f={60+a*2500}'),
        'Low-pass':('lowpass',f'f={12000-11500*a}'),
        'Delay':('aecho',f'1:.85:280:{a*.65}'),
        'Chorus':('chorus',f'0.75:0.9:34|49:0.32|0.25:0.33|0.49:{1+3*a}|{1+4*a}'),
        'Flanger':('flanger',f'delay=2:depth={8*a}:speed=.45'),
        'Stereo width':('extrastereo',f'm={1+2*a}'),
        'Tremolo':('tremolo',f'f=6:d={a}'),
        'Distortion':('asoftclip',f'type=tanh:threshold={.95-.84*a}:output=1.4'),
    }.get(name)

def validate(items):
    if not isinstance(items,list) or len(items)>8:raise ValueError('Maximum eight audio filters')
    for i in items:
        s=i.get('settings',{});known=SETTINGS.get(i.get('name'),{}) if isinstance(i.get('name'),str) else {}
        if not isinstance(s,dict) or set(s)-set(known):raise ValueError('These sound settings are not known. Known: '+', '.join(known))
        for k,v in s.items():
            if type(v) not in (int,float) or not known[k][0]<=v<=known[k][1]:raise ValueError(f"{i['name']} {k} must be a number from {known[k][0]} to {known[k][1]}.")
        if set(i)-{'settings'}!={'name','amount','enabled'} or i['name'] not in AUDIO or type(i['amount'])!=int or not 0<=i['amount']<=100 or type(i['enabled'])!=bool:
            raise ValueError('Invalid audio effect')

def graph(data,filters):
    g=av.filter.Graph()
    source=g.add_abuffer(sample_rate=RATE,format='fltp',layout='stereo',time_base=Fraction(1,RATE))
    current=source
    for name,args in filters+[('aformat','sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo')]:
        nxt=g.add(name,args);current.link_to(nxt);current=nxt
    sink=g.add('abuffersink');current.link_to(sink);g.configure()
    pieces=[]
    def drain():
        while True:
            try:frame=sink.pull()
            except (av.error.BlockingIOError,av.error.EOFError):break
            pieces.append(frame.to_ndarray().T)
    for pos in range(0,len(data),2048):
        f=av.AudioFrame.from_ndarray(np.ascontiguousarray(data[pos:pos+2048].T),format='fltp',layout='stereo')
        f.sample_rate=RATE;f.time_base=Fraction(1,RATE);f.pts=pos
        source.push(f);drain()
    source.push(None);drain()
    result=np.concatenate(pieces)
    if len(result)<len(data):result=np.pad(result,((0,len(data)-len(result)),(0,0)))
    return result[:len(data)].copy()

@lru_cache(6)
def impulse(n):
    t=np.arange(RATE//2)/RATE
    ir=np.random.default_rng(831).normal(size=len(t))*np.exp(-t*(15-n/10))
    ir[:720]=0
    return ir/np.linalg.norm(ir)*n*.005

def run(data,stack):
    for name,n,*more in stack:
        if not n:continue
        if name=='Noise reduction': # This filter answers 1200 samples late. Without the correction a voice would leave the lips by 25 ms.
            late=np.concatenate([data,np.zeros((1200,2),'f')]);data=graph(late,exact(name,dict(more[0])) if more and more[0] else [options(name,n)])[1200:];continue
        if more and more[0]:data=graph(data,exact(name,dict(more[0])));continue
        if name=='Room reverb':
            ir=impulse(n)
            length=1<<(len(data)+len(ir)-1).bit_length()
            tail=np.fft.irfft(np.fft.rfft(data,n=length,axis=0)*np.fft.rfft(ir,n=length)[:,None],n=length,axis=0)
            data=(data+tail[:len(data)]).astype('f')
        elif name=='Pitch shift':
            factor=2**(n*.06/12)
            data=graph(data,[('asetrate',str(round(RATE*factor))),('aresample',str(RATE)),('atempo',str(1/factor))])
        else:data=graph(data,[options(name,n)])
    if not np.isfinite(data).all():raise ValueError('Invalid audio filter output')
    return data

@lru_cache(16)
def processed(path,block,stack,first,last,mtime):
    from .media import audio_block
    count=RATE*2
    start=block*count
    pad=RATE//2
    raw=np.zeros((count+2*pad,2),dtype='f')
    for i in range(max(0,block-1),block+2):
        a=max(i*count,start-pad,first)
        b=min((i+1)*count,start+count+pad,last)
        if b>a:raw[a-start+pad:b-start+pad]=audio_block(path,i)[a-i*count:b-i*count]
    return run(raw,stack)[pad:pad+count].copy()

def block_for(path,index,c,p):
    from .media import audio_block,samples
    stack=tuple((i['name'],i['amount'],tuple(sorted(i.get('settings',{}).items()))) for i in c.get('audio_fx',[]) if i['enabled'] and i['amount'])
    if not stack:return audio_block(path,index)
    return processed(path,index,stack,samples(p,c['start']),samples(p,c['start']+c['length']),Path(path).stat().st_mtime_ns)
