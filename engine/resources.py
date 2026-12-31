"""One place for performance limits. No Qt here, so the engine and tests can use it alone."""
import ctypes,os,sys,threading,time
from contextlib import contextmanager
from pathlib import Path

CORES=os.cpu_count() or 4
# preview: widest paused picture, play: widest playing picture, cache: preview memory in MB,
# threads: per decoder and encoder (0 lets FFmpeg choose), tiles: timeline pictures in flight.
MODES={
    'Eco':dict(preview=960,play=960,cache=32,threads=2,tiles=2,proxy=1920),
    'Balanced':dict(preview=2560,play=1920,cache=64,threads=min(4,max(2,CORES//2)),tiles=8,proxy=3840),
    'Performance':dict(preview=4096,play=4096,cache=192,threads=0,tiles=8,proxy=0),
}
OPTIONS=('preview','play','cache','threads','proxy')
RANGES=dict(preview=(320,4096),play=(320,4096),cache=(16,1024),threads=(0,32),proxy=(0,8192))

class Limits:
    def __init__(self):
        self.mode='Balanced';self.changed={};self.gpu=True;self.auto_proxy=False;self.pause=True;self.disk=4096
        self.decode=True;self.encode=True;self.device='Auto';self.vram=384 # Hardware use and graphics memory for kept pictures in MB.
        self.playing=threading.Event()
        self.heavy=threading.Lock();self.job=''
    def __getattr__(self,name):
        if name in MODES['Balanced']:return self.changed.get(name,MODES[self.mode][name])
        raise AttributeError(name)
    def set(self,mode=None,**values):
        if mode is not None:
            if mode not in MODES:raise ValueError('Choose Eco, Balanced or Performance')
            self.mode=mode;self.changed={}
        for key,value in values.items():
            if key in ('gpu','auto_proxy','pause','decode','encode'):setattr(self,key,bool(value))
            elif key=='device' and value in ('Auto','Power saving'):self.device=value
            elif key=='vram' and 64<=value<=4096:self.vram=int(value)
            elif key=='disk' and 256<=value<=102400:self.disk=int(value)
            elif key in RANGES and RANGES[key][0]<=value<=RANGES[key][1]:self.changed[key]=int(value)
            else:raise ValueError('Invalid performance setting: '+key)
    def text(self):
        import json
        return json.dumps(dict(mode=self.mode,changed=self.changed,gpu=self.gpu,auto_proxy=self.auto_proxy,pause=self.pause,disk=self.disk,decode=self.decode,encode=self.encode,device=self.device,vram=self.vram))
    def read(self,text):
        """Damaged settings fall back to the defaults."""
        import json
        try:
            v=json.loads(text);self.set(v['mode'],**v['changed'],**{k:v[k] for k in ('gpu','auto_proxy','pause','disk')},**{k:v[k] for k in ('decode','encode','device','vram') if k in v})
        except (ValueError,KeyError,TypeError):self.set('Balanced')
limits=Limits()

class Memory(ctypes.Structure):
    _fields_=[('size',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','free','page_total','page_free','v_total','v_free','x')]
def memory():
    """Free and total physical memory in MB."""
    if sys.platform!='win32':
        page=os.sysconf('SC_PAGE_SIZE');return os.sysconf('SC_AVPHYS_PAGES')*page>>20,os.sysconf('SC_PHYS_PAGES')*page>>20
    m=Memory(size=ctypes.sizeof(Memory));ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free>>20,m.total>>20
def room():
    """Memory in MB that Windows can still promise to programs. When it ends, every program gets errors."""
    if sys.platform!='win32':return memory()[0]
    m=Memory(size=ctypes.sizeof(Memory));ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));return m.page_free>>20

class Cancelled(Exception):pass

@contextmanager
def heavy(name,cancel=None,need=0):
    """Exports, proxies, speech and analysis take turns, so they never load the machine together."""
    while not limits.heavy.acquire(timeout=.1):
        if cancel is not None and cancel.is_set():raise Cancelled(name)
    limits.job=name
    try:
        if need and memory()[0]<need:raise ValueError(f'{name} needs about {need} MB of free memory and {memory()[0]} MB is available. Close other programs and try again.')
        yield
    finally:limits.job='';limits.heavy.release()

def breathe(cancel=None):
    """Background work waits here while the user is playing the timeline."""
    while limits.pause and limits.playing.is_set() and not (cancel is not None and cancel.is_set()):time.sleep(.05)

def low_priority():
    """Lower the calling thread, so the interface and playback always go first."""
    if sys.platform=='win32':
        k=ctypes.windll.kernel32;k.GetCurrentThread.restype=ctypes.c_void_p
        k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()),-1)

def full_speed():
    """Windows slows processes without a window to save power. An export the user waits for should not be slowed."""
    if sys.platform=='win32':
        class State(ctypes.Structure):_fields_=[('version',ctypes.c_ulong),('control',ctypes.c_ulong),('state',ctypes.c_ulong)]
        k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=ctypes.c_void_p;v=State(1,5,0)
        k.SetProcessInformation(ctypes.c_void_p(k.GetCurrentProcess()),4,ctypes.byref(v),ctypes.sizeof(v))

def usage(folder,pattern='*.mp4'):
    files=[(f.stat().st_mtime,f.stat().st_size,f) for f in Path(folder).glob(pattern) if f.is_file()] if Path(folder).is_dir() else []
    return sum(f[1] for f in files),sorted(files)
def trim(folder,limit_mb,keep=(),pattern='*.mp4'):
    """Remove the oldest generated files until the folder fits. Files in use stay."""
    total,files=usage(folder,pattern);gone=0;keep={str(Path(k)) for k in keep}
    for _,size,path in files:
        if total<=limit_mb<<20:break
        if str(path) in keep:continue
        try:path.unlink()
        except OSError:continue
        total-=size;gone+=size
    return gone
