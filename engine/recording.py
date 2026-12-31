"""Microphone recording to disk. Nothing in this module opens a microphone by itself: a person presses Record first.

The sound card calls back on its own thread, that thread only copies. A second thread writes the file, so neither the
interface nor a slow drive can interrupt the sound. The first sample of a file belongs to one exact moment of the timeline."""
import json,logging,os,queue,shutil,struct,threading,time,uuid
from pathlib import Path
import numpy as np

LOG=logging.getLogger('hoshiframe')
RATES=(44100,48000,96000);BITS=(16,24)
LONGEST=3*3600            # Seconds in one file. A WAV file ends at 4 GB.
START_FREE=300_000_000    # Bytes that must be free before a recording starts
STOP_FREE=100_000_000     # Bytes that stay free. Recording ends in time and keeps everything.
WAVES=50                  # Peak values per second for the live waveform
MARK='.recording.json'

# Files -------------------------------------------------------------------
def header(size,rate,channels,bits):
    block=channels*bits//8
    return b'RIFF'+struct.pack('<I',36+size)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,channels,rate,rate*block,block,bits)+b'data'+struct.pack('<I',size)
def pack(x,bits):
    """Float samples to little-endian whole numbers."""
    x=np.clip(x,-1,1)
    if bits==16:return np.round(x*32767).astype('<i2').tobytes()
    return np.round(x*8388607).astype('<i4').reshape(-1,1).view('u1')[:,:3].tobytes()
def repair(path):
    """Correct the lengths in the header of a file that was never closed. Returns its seconds."""
    size=os.path.getsize(path)
    if size<44:return 0.
    with open(path,'r+b') as f:
        h=f.read(44)
        if h[:4]!=b'RIFF' or h[8:16]!=b'WAVEfmt ' or h[36:40]!=b'data':raise ValueError('This is not a HoshiFrame recording.')
        channels,rate,_,block,bits=struct.unpack('<HIIHH',h[22:36]);n=(size-44)//block*block
        f.truncate(44+n);f.seek(0);f.write(header(n,rate,channels,bits))
    return n/block/rate
def file_name(folder):return Path(folder)/time.strftime(f'Narration %Y-%m-%d %H-%M-%S {uuid.uuid4().hex[:4]}.wav')
def space(folder):
    p=Path(folder)
    while not p.exists() and p!=p.parent:p=p.parent
    return shutil.disk_usage(p).free

def interrupted(folder,project):
    """Recordings of this project that were cut off by a crash or a power failure. A running recording is left alone."""
    out=[]
    for mark in Path(folder).glob('*'+MARK) if Path(folder).is_dir() else ():
        try:
            info=json.loads(mark.read_text('utf8'))
            if info.get('project')!=str(project):continue
            os.replace(mark,mark) # Windows refuses this while another HoshiFrame window still records.
            wav=mark.with_name(mark.name[:-len(MARK)]+'.wav')
            if not wav.is_file():mark.unlink();continue
            seconds=repair(wav)
            if seconds<.1:mark.unlink();continue
            out.append(dict(path=wav,mark=mark,seconds=seconds,at=int(info['at']),track=str(info['track'])))
        except PermissionError:pass
        except (OSError,ValueError,KeyError,TypeError) as exc:LOG.warning('Interrupted recording: %s',type(exc).__name__)
    return out

class Take:
    """One recording. Several parts, made by pause and resume, follow each other without a gap.

    sync() returns the time.monotonic() at which the first sample of the file was heard on the timeline, or None while
    the playback is still starting. locked=True keeps following it, so different clocks of microphone and output cannot drift apart."""
    def __init__(self,path,rate=48000,channels=1,bits=24,gain=0.,delay=0.,info=None,free=space):
        self.path=Path(path) if path else None;self.rate=rate;self.channels=channels;self.bits=bits;self.gain=10**(gain/20);self.delay=delay;self.free=free
        self.queue=queue.Queue(4000);self.written=0;self.live=False;self.aligned=False;self.waiting=[];self.sync=None;self.locked=False;self.errors=[]
        self.level=0.;self.clips=0;self.near=0;self.lost=0;self.moved=0;self.problem='';self.last=time.monotonic();self.loud=0.;self.full=False
        self.peaks=np.zeros(4096,'f');self.count=0;self.rest=np.zeros(0,'f');self.checked=self.saved=self.synced=0.;self.file=self.mark=None;self.where=0
        if path is not None:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            if free(self.path.parent)<START_FREE:raise ValueError('There is less than 300 MB of free space for recordings. Free some space or choose another folder.')
            self.file=open(self.path,'xb');self.file.write(header(0,rate,channels,bits))
            self.markpath=self.path.with_name(self.path.stem+MARK);self.mark=open(self.markpath,'w',encoding='utf8');json.dump(info or {},self.mark);self.mark.flush()
        self.thread=threading.Thread(target=self.run,name='hoshi-recording',daemon=True);self.thread.start()
    @property
    def seconds(self):return self.written/self.rate
    # Sound card thread. Copy and go.
    def feed(self,data,when,lost=False):
        try:self.queue.put_nowait((np.array(data,'f',copy=True).reshape(len(data),-1),when,lost))
        except queue.Full:self.full=True
    def run(self):
        while True:
            item=self.queue.get()
            if item is None:return
            if callable(item):item();continue
            try:self.take(*item)
            except Exception as exc:
                self.live=False;self.problem='The recording could not be written: '+(exc.strerror or str(exc) if isinstance(exc,OSError) else str(exc));LOG.warning('Recording stopped: %r',exc)
    def call(self,fn,wait=5):
        """Run fn between two blocks, after everything that arrived before."""
        done=threading.Event();self.queue.put(lambda:(fn(),done.set()));return done.wait(wait)
    def take(self,data,when,lost):
        self.last=time.monotonic()
        have=data.shape[1]
        if have!=self.channels:data=data.mean(1,keepdims=True) if self.channels==1 else np.repeat(data[:,:1],self.channels,1)
        raw=float(np.abs(data).max(initial=0));data=data*self.gain;top=float(np.abs(data).max(initial=0));self.level=max(top,self.level*.7);self.loud=max(self.loud,raw)
        if not self.live or self.problem:return
        lost=lost or self.full;self.full=False
        if raw>=.998 or top>=.998:self.clips+=1
        elif top>=.89:self.near+=1
        if self.aligned:return self.steady(data,when,lost)
        self.waiting.append((data,when))
        zero=self.sync()
        if zero is None:
            if sum(len(d) for d,_ in self.waiting)<self.rate*8:return
            zero=self.waiting[0][1]-self.seconds;self.sync=lambda:zero;self.locked=False # The playback never started. Nothing that was said is lost.
        first,self.waiting=self.waiting,[]
        for d,t in first:
            if self.aligned:self.write(d);continue
            i=round((t-zero-self.delay)*self.rate)-self.written
            if i+len(d)<=0:continue
            if i>0:self.write(np.zeros((min(i,self.rate*10),self.channels),'f'))
            self.aligned=True;self.write(d[max(0,-i):])
    def steady(self,data,when,lost):
        zero=self.sync() if self.sync else None
        if zero is not None:
            off=round((when-zero-self.delay)*self.rate)-self.written
            if lost:
                self.lost+=1;self.errors=[]
                if 0<off<self.rate*30:self.write(np.zeros((off,self.channels),'f')) # Keep what follows in time.
            elif self.locked:
                self.errors.append(off)
                if len(self.errors)>=60:
                    drift=int(np.median(self.errors))
                    if abs(drift)<self.rate*.006:self.errors=[]
                    elif float(np.abs(data).max(initial=0))<.02 or len(self.errors)>1500: # Corrected in a pause between words.
                        n=min(abs(drift),len(data)//2);self.errors=[];self.moved+=1
                        if drift>0:self.write(np.zeros((n,self.channels),'f'))
                        else:data=data[n:]
        self.write(data)
    def write(self,data):
        if not len(data):return
        self.file.write(pack(data,self.bits));self.written+=len(data)
        x=np.concatenate([self.rest,np.abs(data).max(1)]);step=self.rate//WAVES;n=len(x)//step;self.rest=x[n*step:]
        if n:
            if self.count+n>len(self.peaks):self.peaks=np.concatenate([self.peaks,np.zeros(max(len(self.peaks),n),'f')])
            self.peaks[self.count:self.count+n]=x[:n*step].reshape(n,step).max(1);self.count+=n
        now=time.monotonic()
        if now-self.saved>1:self.saved=now;self.sizes()
        if now-self.synced>10:self.synced=now;os.fsync(self.file.fileno())
        if now-self.checked>2:
            self.checked=now
            if self.free(self.path.parent)<STOP_FREE:self.live=False;self.problem='The drive is almost full.'
        if self.seconds>=LONGEST:self.live=False;self.problem='A recording can last up to three hours.'
    def sizes(self):
        self.file.seek(0);self.file.write(header(self.written*self.channels*self.bits//8,self.rate,self.channels,self.bits));self.file.seek(0,2);self.file.flush()
    # Interface thread
    def go(self,sync,locked=False):
        """Start a part. Sound that arrived earlier is not used."""
        def fn():self.sync=sync;self.locked=locked;self.aligned=False;self.waiting=[];self.errors=[];self.live=True
        self.last=time.monotonic();self.call(fn)
    def hold(self):
        """End a part. Everything that was already captured is written."""
        def fn():
            if self.waiting and not self.aligned and not self.problem: # Stopped before the playback began.
                for d,_ in self.waiting:self.write(d)
            self.waiting=[];self.live=False
        self.call(fn)
    def close(self):
        """End the file. It is complete afterwards, also after a problem."""
        self.hold();self.queue.put(None);self.thread.join(8)
        if not self.file:return
        try:self.sizes();os.fsync(self.file.fileno())
        except OSError as exc:self.problem=self.problem or 'The recording could not be finished: '+(exc.strerror or 'drive error')
        for f in (self.file,self.mark):
            try:f.close()
            except OSError:pass
        self.file=None
        try:repair(self.path)
        except (OSError,ValueError):pass
    def done(self):
        """The recording has a place now, so it no longer counts as interrupted."""
        if self.path and self.file is None:self.markpath.unlink(missing_ok=True)

# Devices -----------------------------------------------------------------
def denied():
    """Reads the privacy switches of Windows. They are never changed."""
    try:import winreg
    except ImportError:return False
    base=r'Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone'
    for root,key in ((winreg.HKEY_LOCAL_MACHINE,base),(winreg.HKEY_CURRENT_USER,base),(winreg.HKEY_CURRENT_USER,base+r'\NonPackaged')):
        try:
            with winreg.OpenKey(root,key) as k:
                if winreg.QueryValueEx(k,'Value')[0]=='Deny':return True
        except OSError:pass
    return False
DENIED='Windows does not allow the microphone. Open Settings, Privacy and security, Microphone. Turn on microphone access and access for desktop apps.'

def inputs(fresh=False):
    """Microphones by name, the standard one first. Listing does not open any of them."""
    import sounddevice as sd
    if fresh:sd._terminate();sd._initialize() # PortAudio looks for new devices only at its start. The caller makes sure that nothing plays.
    apis=sd.query_hostapis();api=next((i for i,a in enumerate(apis) if 'WASAPI' in a['name']),sd.default.hostapi if apis else -1);out=[]
    for i,d in enumerate(sd.query_devices()):
        if d['hostapi']!=api or d['max_input_channels']<1:continue
        name=d['name'];n=sum(v['device']==name for v in out);out.append(dict(name=name+(f' ({n+1})' if n else ''),device=name,index=i,channels=d['max_input_channels'],rate=int(d['default_samplerate']),standard=i==apis[api]['default_input_device']))
    return sorted(out,key=lambda v:not v['standard'])

class Hear:
    """The own voice in the headphones, with as little delay as the devices allow."""
    def __init__(self,rate):
        import sounddevice as sd
        self.queue=queue.Queue(8);self.left=np.zeros((0,1),'f')
        def output(out,frames,_,status):
            while len(self.left)<frames:
                try:self.left=np.concatenate([self.left,self.queue.get_nowait()])
                except queue.Empty:break
            n=min(frames,len(self.left));out.fill(0);out[:n]=self.left[:n];self.left=self.left[n:]
        self.stream=sd.OutputStream(samplerate=rate,channels=2,dtype='float32',latency='low',callback=output);self.stream.start()
    def put(self,data):
        try:self.queue.put_nowait(data.mean(1,keepdims=True).copy())
        except queue.Full:pass
    def close(self):self.stream.abort();self.stream.close()

class Microphone:
    """An open microphone. Only the recorder makes one, after a person pressed a button."""
    def __init__(self,device,rate,channels,feed,hear=False):
        if os.environ.get('HOSHI_TEST'):raise RuntimeError('Tests must not open a microphone')
        import sounddevice as sd
        if denied():raise ValueError(DENIED)
        found=next((d for d in inputs() if d['name']==device),None)
        if not found:raise ValueError('This microphone is not connected. Connect it and choose Refresh, or choose another one.')
        self.hear=None;self.stream=None
        def callback(data,frames,times,status):
            now=time.monotonic();age=times.currentTime-times.inputBufferAdcTime
            if not 0<=age<=2:age=self.stream.latency if self.stream else frames/rate
            feed(data,now-age,bool(status.input_overflow))
            if self.hear:self.hear.put(data)
        auto=sd.WasapiSettings(auto_convert=True) if 'WASAPI' in sd.query_hostapis(sd.query_devices(found['index'])['hostapi'])['name'] else None;problem=None
        for n,extra in ((min(channels,found['channels']),auto),(found['channels'],auto),(found['channels'],None)):
            try:
                self.stream=sd.InputStream(device=found['index'],samplerate=rate,channels=n,dtype='float32',latency='low' if hear else .08,callback=callback,extra_settings=extra);self.stream.start();break
            except sd.PortAudioError as exc:
                problem=exc
                if self.stream:self.stream.close();self.stream=None
        if not self.stream:
            text=str(problem);LOG.warning('Microphone: %s',text[:300])
            if denied() or '0x80070005' in text or 'denied' in text.lower():raise ValueError(DENIED)
            if 'sample rate' in text.lower():raise ValueError(f'This microphone does not support {rate/1000:g} kHz. Choose 48 kHz.')
            raise ValueError('The microphone could not be opened. Another program may use it alone, or it was disconnected.')
        if hear:
            try:self.hear=Hear(rate)
            except Exception as exc:LOG.warning('No monitoring: %s',exc)
    def close(self):
        h,self.hear=self.hear,None
        for s in (self.stream,h):
            try:
                if s is not None:(s.abort() if s is self.stream else None);s.close()
            except Exception as exc:LOG.warning('Closing the sound device: %s',exc)
