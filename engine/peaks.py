"""Measured sound of a source file: lowest and highest sample and the average level of every 5 ms.

The file is decoded once, one packet after the other, and never held in memory. The result is kept on the drive, about
2 MB for an hour of mono sound. The timeline draws from it at every zoom, and Strip Silence listens to the same numbers.
Nothing is estimated: a part that was not read yet has no numbers.
"""
import hashlib,os,threading,time,uuid
from collections import OrderedDict
from pathlib import Path
import av
import numpy as np
from .resources import limits
from . import streams as S

RATE=48000;STEP=240;HZ=RATE//STEP
KEEP=300_000_000 # Bytes on the drive. The files that were used longest ago go first.
LOADED=OrderedDict();LOCK=threading.Lock();BUSY={}

def folder():
    own=os.environ.get('HOSHI_WAVES');return Path(own) if own else Path(os.environ.get('LOCALAPPDATA') or Path.home())/'HoshiFrame'/'Waves'
def key_of(path):
    s=os.stat(path);return hashlib.sha256(f'2|{path}|{s.st_size}|{s.st_mtime_ns}'.encode()).hexdigest()[:32]

class Peaks:
    def __init__(self,channels,size=4096):
        self.channels=channels;self.count=0;self.done=False
        self.low=np.zeros((size,channels),'<i2');self.high=np.zeros((size,channels),'<i2');self.level=np.zeros(size,'<f4')
    def add(self,x):
        """Whole steps of samples, one column for each channel."""
        n=len(x)//STEP
        if self.count+n>len(self.level):
            more=max(len(self.level),n);self.low,self.high,self.level=(np.concatenate([v,np.zeros((more,*v.shape[1:]),v.dtype)]) for v in (self.low,self.high,self.level))
        v=x[:n*STEP].reshape(n,STEP,-1);a=self.count;b=a+n
        self.low[a:b]=np.round(np.clip(v.min(1),-1,1)*32767);self.high[a:b]=np.round(np.clip(v.max(1),-1,1)*32767);self.level[a:b]=np.sqrt((v.astype('f8')**2).mean((1,2)));self.count=b
    def columns(self,edges):
        """Lowest and highest value between neighbouring times in seconds, and which columns were read already."""
        edges=np.asarray(edges)*HZ;a=np.floor(edges[:-1]+1e-6).astype(int).clip(0);b=np.maximum(a+1,np.ceil(edges[1:]-1e-6).astype(int));count=self.count;known=a<count
        low=np.zeros((len(a),self.channels),'f');high=low.copy()
        if known.any():
            # reduceat takes pairs. The odd results between them are not used.
            pairs=np.stack([a[known],np.minimum(b[known],count)],1).ravel();last=pairs[-1]==count;stop=count+1 if last else count
            for out,v,f in ((low,self.low,np.minimum),(high,self.high,np.maximum)):
                v=v[:stop] if len(v)>=stop else np.concatenate([v[:count],v[:1]*0]);out[known]=f.reduceat(v,pairs)[::2]/32767
        return low,high,known
    def decibels(self,first,last):
        """Average level of every step between two times in seconds. Beyond the end of the file it is silent."""
        a,b=round(first*HZ),round(last*HZ);out=np.zeros(max(0,b-a),'f8');v=self.level[max(0,a):min(b,self.count)];out[max(0,-a):max(0,-a)+len(v)]=v
        return 20*np.log10(np.maximum(out,1e-7))

def measure(path,peaks=None,cancel=None,tick=None):
    """Read all sound of a file. tick gets the unfinished numbers about twice a second."""
    with S.opened(path) as src:
        stream=S.sound(src);origin=S.zero(src,stream)
        for s in src.streams:
            if s is not stream:s.discard=av.stream.Discard.all
        channels=1 if stream.codec_context.channels==1 else 2;out=Peaks(channels,max(4096,int(float(stream.duration*stream.time_base)*HZ)+400) if stream.duration else 4096)
        conv=av.AudioResampler(format='fltp',layout='mono' if channels==1 else 'stereo',rate=RATE);rest=[];size=0;at=None;shown=time.monotonic()
        def take(x):
            nonlocal rest,size
            rest.append(x);size+=len(x)
            if size>=RATE:
                x=np.concatenate(rest);n=len(x)//STEP*STEP;out.add(x[:n]);rest=[x[n:]];size=len(x)-n
        def put(frame):
            nonlocal at
            x=frame.to_ndarray().T;pos=round((float(frame.time)-origin)*RATE) if frame.time is not None else at or 0
            if at is None:
                # The sound may begin before or after the first picture.
                at=0
                if pos<0:x=x[-pos:];pos=0
                elif pos:take(np.zeros((min(pos,RATE*600),channels),'f'));at=pos
            # Small steps are rounding of the time stamps. Larger ones are holes or repeated parts in the file.
            if pos>at+480:
                for _ in range((pos-at)//RATE):take(np.zeros((RATE,channels),'f'))
                take(np.zeros(((pos-at)%RATE,channels),'f'));at=pos
            elif pos<at-480:x=x[at-pos:]
            take(x);at+=len(x)
        for i,frame in enumerate(src.decode(stream)):
            for v in conv.resample(frame):put(v)
            if i%64:continue
            if cancel is not None and cancel.is_set():raise InterruptedError('Reading the sound was stopped.')
            if limits.pause and limits.playing.is_set():time.sleep(.01)
            if tick and time.monotonic()-shown>.5:shown=time.monotonic();tick(out)
        for v in conv.resample(None):put(v)
        x=np.concatenate(rest) if rest else np.zeros((0,channels),'f')
        if len(x):out.add(np.concatenate([x,np.zeros((-len(x)%STEP,channels),'f')]))
    out.low,out.high,out.level=out.low[:out.count].copy(),out.high[:out.count].copy(),out.level[:out.count].copy();out.done=True;return out

def load(file):
    try:
        with np.load(file,allow_pickle=False) as f:low,high,level=f['low'],f['high'],f['level']
        if low.dtype!=np.int16 or low.shape!=high.shape or low.ndim!=2 or low.shape[1] not in (1,2) or level.shape!=(len(low),) or level.dtype!=np.float32:return None
        out=Peaks(low.shape[1],0);out.low,out.high,out.level,out.count,out.done=low,high,level,len(low),True;os.utime(file);return out
    except Exception:return None # Missing or damaged. It is measured again.
def store(file,v):
    part=file.with_name(uuid.uuid4().hex+'.part')
    try:
        file.parent.mkdir(parents=True,exist_ok=True)
        with open(part,'wb') as f:np.savez(f,low=v.low,high=v.high,level=v.level)
        os.replace(part,file);files=sorted(((s.st_mtime,s.st_size,f) for f in file.parent.glob('*.npz') for s in [f.stat()]),reverse=True);total=0
        for _,size,f in files:
            total+=size
            if total>KEEP and f!=file:f.unlink(missing_ok=True)
    except OSError:part.unlink(missing_ok=True) # A full drive costs only the time to measure again.
def ready(path):
    """What is in memory, without waiting."""
    with LOCK:
        v=LOADED.get(str(path))
        if v:LOADED.move_to_end(str(path))
        return v[1] if v else None
def get(path,cancel=None,tick=None):
    """Numbers of a file, from memory, from the drive, or measured now. Slow: only for worker threads."""
    path=str(path);key=key_of(path)
    with LOCK:
        v=LOADED.get(path)
        if v and v[0]==key:return v[1]
        busy=BUSY.setdefault(path,threading.Lock())
    while not busy.acquire(timeout=.1):
        if cancel is not None and cancel.is_set():raise InterruptedError('Reading the sound was stopped.')
    try:
        with LOCK:
            v=LOADED.get(path)
            if v and v[0]==key:return v[1]
        file=folder()/(key+'.npz');out=load(file)
        if out is None:out=measure(path,cancel=cancel,tick=tick);store(file,out)
        with LOCK:
            LOADED[path]=(key,out)
            while len(LOADED)>1 and sum(v.low.nbytes*2+v.level.nbytes for _,v in LOADED.values())>120_000_000:LOADED.popitem(last=False)
        return out
    finally:busy.release()
def forget():
    with LOCK:LOADED.clear()
