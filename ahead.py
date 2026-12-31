"""Playback of heavy scenes with several rendering processes.

Drawing a 3D scene is limited by one processor core, not by the graphics card. Two or three processes draw the next
pictures at the same time and hand them over through shared memory. When a process ends unexpectedly the editor goes on
with its own renderer. Pictures are never made smaller here: size is decided by the monitor as before.
"""
import json,math,threading,time
from multiprocessing import shared_memory
from PIL import Image
from engine import worker
from engine.log import LOG
from engine.resources import limits,memory
from engine.timing import rate
from engine.project import end

HEAVY=('3D Scene','Code','Procedural 3D','Shader','2D Graphic','Sequence')
KEEP=240        # Seconds an unused set of processes stays ready.
SLOTS=3         # Pictures under way in one process: one drawn, the others next in line.
LEAD=9          # How far ahead of the clock pictures are made.
def heavy(p):
    """Only projects with drawn layers profit. Ordinary footage decodes best in one place."""
    return any(v['enabled'] and v['kind'] in HEAVY[:1]+HEAVY[3:5] for v in p.get('layers',[]))
def count():
    """Processes that fit into the free memory and the processor."""
    from engine.resources import CORES
    if not worker.enabled or limits.mode=='Eco':return 0
    free=memory()[0];most=3 if CORES>=12 and limits.mode=='Performance' else 2
    return next((n for n in range(most,0,-1) if CORES>=6 and free>900+450*n),0)

def moments(p):
    """Frames where something new appears: starts of drawn layers and of the stages of 3D scenes."""
    out=set();last=end(p)-1
    for v in p.get('layers',[]):
        if v['enabled'] and v['kind'] in HEAVY:
            out.add(v['at']);out|={v['at']+max(0,round((s[0]-v.get('offset',0))*rate(p)))+k for s in v.get('stages') or [] for k in (2,15)}
    return sorted(f for f in out if 0<=f<=last)

class Helper:
    def __init__(self):self.w=worker.take('preview',fresh=True);self.w.listen=self.hear;self.mem=None;self.size=0;self.free=[];self.known={};self.jobs={};self.done=None;self.cost=0.;self.gpu='';self.warmed=0
    def room(self,n):
        """Shared memory for SLOTS pictures of n bytes."""
        if n>self.size:
            self.drop();self.mem=shared_memory.SharedMemory(create=True,size=n*SLOTS);self.size=n;self.free=list(range(SLOTS))
    def drop(self):
        if self.mem:
            try:self.mem.close();self.mem.unlink()
            except OSError:pass
        self.mem=None;self.size=0
    def hear(self,m):
        if self.done:self.done(self,m)
    def close(self):self.w.listen=None;self.w.stop();worker.give(self.w);self.drop()

class Ahead:
    """The set of helpers of one player. All methods but take() are quick and run on the interface thread."""
    def __init__(self):self.helpers=[];self.state='off';self.lock=threading.Lock();self.pictures={};self.epoch=0;self.text=(None,'',0);self.next=0;self.run=None;self.failed='';self.used=time.monotonic();self.cost=0.;self.crashes=0;self.number=0;self.warm=False
    @property
    def ready(self):return self.state=='ready' and bool(self.helpers) and all(h.w.alive for h in self.helpers)
    def start(self):
        """Start the processes in the background, once."""
        if self.state in ('starting','ready') or self.crashes>2:return
        n=count()
        if not n:return
        self.state='starting'
        def work():
            made=[]
            try:
                for _ in range(n):h=Helper();h.done=self.arrived;made.append(h)
            except Exception as exc:
                LOG.warning('Playback helpers unavailable: %s',exc)
                for h in made:h.close()
                self.state='off';self.crashes+=1;return
            with self.lock:
                if self.state=='closed':
                    for h in made:h.close()
                    return
                self.helpers=made;self.state='ready'
        threading.Thread(target=work,daemon=True).start()
    def packed(self,p):
        if self.text[0] is not p:self.number+=1;self.text=(p,json.dumps(p),self.number)
        return self.text[1:]
    def prepare(self,p,f,width):
        """Let every process compile the scene and load its files while nothing plays."""
        self.used=time.monotonic()
        if self.ready and not self.run and (self.text[0] is not p or not self.warm):
            self.warm=True;self.begin(p,f,width);self.run=None;frames=[f,*moments(p)][:40]
            for h in self.helpers:self.ask(h,f,width);h.w.send(do='ready',id='r',number=self.text[2],epoch=self.epoch,frames=frames,width=width)
    def begin(self,p,f,width):
        self.packed(p)
        with self.lock:self.epoch+=1;self.pictures.clear()
        self.run=(p,width);self.next=f;self.used=time.monotonic()
        for h in self.helpers:h.w.send(do='epoch',id='e',epoch=self.epoch)
    def halt(self):
        if self.run:
            self.run=None
            with self.lock:self.epoch+=1;self.pictures.clear()
            for h in self.helpers:h.w.send(do='epoch',id='e',epoch=self.epoch)
    def ask(self,h,f,width):
        p=self.text[0];height=max(1,round(width*p['h']/p['w']));n=width*(height+2)*3
        if n>h.size:
            if len(h.free)<SLOTS and h.size:return False
            h.room(n)
        if not h.free:return False
        number=self.text[2]
        if h.known.get('n')!=number:h.known['n']=number;h.w.send(do='project',id='p',number=number,text=self.text[1])
        slot=h.free.pop();h.w.send(do='picture',id='f',number=number,frame=f,width=width,slot=slot,room=h.size,name=h.mem.name,epoch=self.epoch);return True
    def feed(self,f,stop):
        """Hand out the next pictures. Frames that can no longer be ready in time are left out and count as dropped."""
        if not self.run:return
        p,width=self.run;late=max(1,math.ceil(self.cost*rate(p)/1000)) if self.cost else 1
        if self.next<=f:self.next=f+late
        while self.next<min(stop,f+LEAD):
            h=max(self.helpers,key=lambda h:len(h.free) if h.size else SLOTS)
            if not self.ask(h,self.next,width):break
            self.next+=1
    def arrived(self,h,m):
        """On the reading thread of a process."""
        if 'slot' not in m:
            if m.get('warm'):h.warmed=self.text[2]
            if m.get('error'):self.failed=m['error']
            return
        try:
            if m.get('w') and m['epoch']==self.epoch:
                n=m['w']*m['h']*3;at=m['slot']*m['room'];im=Image.frombytes('RGB',(m['w'],m['h']),bytes(h.mem.buf[at:at+n]))
                with self.lock:
                    if m['epoch']==self.epoch:self.pictures[m['frame']]=im
                self.cost=self.cost*.8+m['ms']*.2 if self.cost else m['ms'];h.gpu=m['gpu']
            elif m.get('error'):self.failed=m['error']
        finally:h.free.append(m['slot'])
    def take(self,f):
        """The newest finished picture that is not in the future, and its frame."""
        with self.lock:
            ready=[k for k in self.pictures if k<=f]
            if not ready:return None
            k=max(ready);im=self.pictures[k]
            for old in ready:del self.pictures[old]
            return im,k
    def check(self):
        """Forget processes that ended, and all of them after a long pause."""
        if self.state!='ready':return
        if not all(h.w.alive for h in self.helpers):
            self.crashes+=1;LOG.warning('A playback process ended. The editor draws by itself until new ones are ready.');self.shut();self.state='off'
        elif time.monotonic()-self.used>KEEP and not self.run:self.shut();self.state='off'
    def shut(self):
        self.run=None
        with self.lock:got,self.helpers=self.helpers,[];self.pictures.clear();self.epoch+=1
        self.warm=False
        def work():
            for h in got:h.close()
        threading.Thread(target=work,daemon=True).start()
    def close(self):self.shut();self.state='closed'
