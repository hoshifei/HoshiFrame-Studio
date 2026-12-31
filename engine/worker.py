"""Supervised rendering processes. The editor sends a request, watches it, and stays alive when the process does not.

An export writes its file inside the process, so no picture crosses the border. A shader of a user is tried here,
small first, before the editor's own graphics context ever sees it.
"""
import atexit,json,os,subprocess,sys,threading,time
from collections import deque
from pathlib import Path
from .log import LOG
from .resources import limits,memory

ROOT=Path(__file__).resolve().parents[1]
SILENCE=45      # Seconds without a sign of life before a process counts as stuck.
IDLE=90         # An unused process ends after this time.
MEMORY=dict(export=6144,shader=2048,preview=4096)
enabled=True    # Tests and diagnosis can render in the editor instead.
class Crashed(RuntimeError):
    """The process ended or stopped answering. The message is for people."""

class Process:
    def __init__(self,kind='export'):
        self.kind=kind;self.boxes={};self.gate=threading.Lock();self.next=0;self.busy=False;self.used=time.monotonic();self.tail=deque(maxlen=12);self.ready=threading.Event();self.gpu=False;self.listen=None
        exe=Path(sys.executable);exe=exe.with_name('python.exe') if exe.name.lower()=='pythonw.exe' else exe
        self.p=subprocess.Popen([str(exe),'-W','ignore',str(ROOT/'render_worker.py'),limits.text()],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',errors='replace',
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.fence=fence(self.p,MEMORY[kind])
        threading.Thread(target=self.read,daemon=True).start();threading.Thread(target=lambda:self.tail.extend(self.p.stderr),daemon=True).start()
    @property
    def alive(self):return self.p.poll() is None
    def read(self):
        for line in self.p.stdout:
            try:m=json.loads(line)
            except ValueError:continue
            if 'ready' in m:self.gpu=m['gpu'];self.ready.set();continue
            if self.listen and type(m.get('id')) is str:
                try:self.listen(m)
                except Exception as exc:LOG.warning('Preview process: %s',exc)
                continue
            box=self.boxes.get(m.get('id'))
            if box:box['last']=time.monotonic();box['news'].append(m);box['bell'].set()
        self.ready.set()
        for box in list(self.boxes.values()):box['bell'].set()
    def send(self,**m):
        try:
            with self.gate:self.p.stdin.write(json.dumps(m)+'\n');self.p.stdin.flush()
        except (OSError,ValueError):pass
    def stop(self):
        try:
            if self.fence:
                import win32job
                win32job.TerminateJobObject(self.fence,1)   # Also ends the real interpreter behind the launcher of a virtual environment.
            self.p.kill();self.p.wait(5)
        except Exception:pass
    def call(self,do,cancel=None,tick=None,paused=None,seconds=None,silence=SILENCE,**m):
        """Run one task. Raises ValueError for a problem of the task and Crashed when the process is lost."""
        self.next+=1;key=self.next;box=self.boxes[key]=dict(news=deque(),bell=threading.Event(),last=time.monotonic());start=time.monotonic();asked=None;held=False
        try:
            self.send(id=key,do=do,limits=limits.text(),**m)
            while True:
                box['bell'].wait(.1);box['bell'].clear()
                while box['news']:
                    n=box['news'].popleft()
                    if 'result' in n:return n['result']
                    if 'error' in n:
                        if n['kind']=='Cancelled':return None
                        raise ValueError(n['error'])
                    if tick:tick(n)
                now=time.monotonic()
                if not self.alive:raise Crashed(self.reason())
                if cancel is not None and cancel.is_set():
                    if asked is None:asked=now;self.send(id=key,do='cancel')
                    elif now-asked>10:self.stop();return None
                if paused is not None and paused.is_set()!=held:held=paused.is_set();self.send(id=key,do='pause' if held else 'go')
                if held:box['last']=now
                if now-box['last']>silence or seconds and now-start>seconds:
                    self.stop();raise Crashed('The render process stopped answering and was ended.' if not seconds or now-start<=seconds else f'The render process needed more than {seconds:g} seconds and was ended.')
        finally:self.boxes.pop(key,None);self.used=time.monotonic()
    def reason(self):
        code=self.p.poll() or 0;code&=0xffffffff
        LOG.error('Render process ended with code %#x: %s',code,' '.join(self.tail)[-600:])
        return 'The render process ran out of its memory budget.' if any('MemoryError' in t or 'bad_alloc' in t for t in self.tail) else f'The render process ended unexpectedly (code {code:#x}). This is usually the graphics driver.'

def fence(p,megabytes):
    """A Windows job object: a memory limit, and the process ends with the editor even after a crash of the editor."""
    try:
        import win32job
        job=win32job.CreateJobObject(None,'');info=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        info['BasicLimitInformation']['LimitFlags']=win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE|win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY;info['ProcessMemoryLimit']=megabytes<<20
        win32job.SetInformationJobObject(job,win32job.JobObjectExtendedLimitInformation,info);win32job.AssignProcessToJobObject(job,int(p._handle));return job
    except Exception as exc:LOG.warning('No limits for the render process: %s',exc)

_pool=[];_lock=threading.Lock()
def take(kind,fresh=False):
    """A free process of this kind, or a new one."""
    with _lock:
        sweep()
        for w in _pool:
            if not fresh and w.kind==kind and not w.busy:w.busy=True;return w
        w=Process(kind);w.busy=True;_pool.append(w)
    if not w.ready.wait(25) or not w.alive:w.stop();raise Crashed('The render process could not start.')
    return w
def warm(kind='export'):
    """Start a process ahead of its first task, so an export begins at once."""
    def work():
        try:give(take(kind))
        except (Crashed,OSError) as exc:LOG.warning('%s',exc)
    if enabled:threading.Thread(target=work,daemon=True).start()
def give(w):
    w.busy=False;w.used=time.monotonic()
    t=threading.Timer(IDLE+1,sweep);t.daemon=True;t.start()
def sweep():
    for w in list(_pool):
        if not w.alive or not w.busy and time.monotonic()-w.used>IDLE:w.stop();_pool.remove(w)
def close():
    for w in list(_pool):w.stop()
    _pool.clear()
atexit.register(close)
def run(kind,do,retry=True,**m):
    """One task with one restart after a crash."""
    for again in (retry,False):
        w=take(kind)
        try:return w.call(do,**m)
        except Crashed as exc:
            w.stop()
            if not again:raise
            LOG.warning('Render process restarted: %s',exc);note=m.get('tick')
            if note:note(dict(restarted=str(exc)))
        finally:give(w)

# In the editor ----------------------------------------------------------------
def deliver(p,dest,cancel,progress,codec='mp4',first=0,stop=None,bitrate=None,audio_rate=192000,size=None,fps=None,report=None,used=None):
    """encoders.deliver in a process of its own, with the same report."""
    from . import encoders
    from .exporting import Progress
    from .resources import heavy,Cancelled
    report=report or Progress();kw=dict(size=size,fps=fps)
    if not enabled:return encoders.deliver(p,dest,cancel,progress,codec,first,stop,bitrate,audio_rate,report=report,used=used,**kw)
    temp=set()
    def tick(m):
        if 'restarted' in m:clean();report.notes.append('Started again after a problem: '+m['restarted']);report.frame=0;report.marks.clear();return
        s=m['state']
        for k in ('stage','total','compositor','encoder','decoder','error','size','spent'):setattr(report,k,s[k])
        report.notes[:]=[n for n in report.notes if n.startswith('Started again')]+s['notes']
        if s['temp']:temp.add(s['temp'])
        if s['frame']>report.frame:report.step(s['frame'])
        progress(m['percent'])
    def clean():
        for f in temp:
            for _ in range(20):
                try:Path(f).unlink(missing_ok=True);break
                except OSError:time.sleep(.1)
        temp.clear()
    report.stage='Starting';report.path=str(dest);report.start=time.perf_counter();report.end=None;report.held=0.
    dest=Path(dest)
    try:
        with heavy('Export',cancel):
            out=run('export','export',project=p,dest=str(dest),codec=codec,first=first,stop=stop,bitrate=bitrate,audio=audio_rate,cancel=cancel,tick=tick,paused=report.paused,**kw)
        ok=bool(out and out['ok'])
        if out and out['ok']:report.held=out['held'];report.size=dest.stat().st_size
        if used is not None and out:used.append(out['encoder'])
        if ok:progress(100)
        report.stage='Finished' if ok else 'Cancelled';return ok
    except Cancelled:report.stage='Cancelled';return False
    except Crashed as exc:raise ValueError(f'{exc} Your project is not affected. Try again, or turn off the graphics card in the export settings.') from exc
    finally:clean();report.end=time.perf_counter()

# In the process ---------------------------------------------------------------
def task_export(m,job,say):
    from . import encoders
    from .exporting import Progress
    report=Progress();report.paused=job['paused'];report.temp='';over=threading.Event();percent=[0]
    fields=('stage','frame','total','compositor','encoder','decoder','notes','error','size','spent','temp')
    def beat():
        while not over.wait(.2):say(state={k:getattr(report,k) for k in fields},percent=percent[0])
    threading.Thread(target=beat,daemon=True).start()
    try:ok=encoders.deliver(m['project'],m['dest'],job['cancel'],lambda n:percent.__setitem__(0,n),m['codec'],m['first'],m['stop'],m['bitrate'],m['audio'],size=m['size'],fps=m['fps'],report=report)
    finally:over.set();say(state={k:getattr(report,k) for k in fields},percent=percent[0])
    return dict(ok=bool(ok),encoder=report.encoder,held=report.held)
def task_shader(m,job,say):
    from . import shaders
    return shaders.attempt(m['source'])
_seen={'epoch':0};_render=[]
def task_project(m,job,say):
    _seen['project']=(m['number'],json.loads(m['text']))
def task_ready(m,job,say):
    """Compile scenes and load files before playback. Ends as soon as something newer is asked."""
    for f in m['frames']:
        if m['epoch']<_seen['epoch'] or _seen.get('project',(0,))[0]!=m['number'] or not _render:break
        try:_render[0].picture(_seen['project'][1],f,m['width'])
        except Exception:pass
    say(warm=True)
def task_picture(m,job,say):
    """One picture of playback, written into shared memory."""
    from . import gpu
    out=dict(slot=m['slot'],epoch=m['epoch'],frame=m['frame'],room=m['room'])
    if m['epoch']<_seen['epoch'] or _seen.get('project',(0,))[0]!=m['number']:return say(**out)
    if not _render:
        from .media import Render
        r=Render();r.eager=True;_render.append(r)
        r.configure('Auto' if limits.decode else 'CPU')
    _render[0].gpu=limits.gpu;t=time.perf_counter()
    try:
        im=_render[0].picture(_seen['project'][1],m['frame'],m['width'])
        if im.mode!='RGB':im=im.convert('RGB')
        data=im.tobytes()
        if len(data)>m['room']:raise ValueError('The picture is larger than expected.')
        got=_seen.get('memory')
        if not got or got[0]!=m['name']:
            from multiprocessing import shared_memory
            if got:got[1].close()
            got=_seen['memory']=(m['name'],shared_memory.SharedMemory(name=m['name'],track=False))
        at=m['slot']*m['room'];got[1].buf[at:at+len(data)]=data
        say(**out,w=im.width,h=im.height,ms=round((time.perf_counter()-t)*1000,2),gpu=_render[0].compositor)
    except Exception as exc:say(**out,error=str(exc)[:300])
def task_test(m,job,say):
    """Controlled failures for the tests: end, hang, or ask for too much memory."""
    if m['how']=='end':os._exit(77)
    if m['how']=='hang':time.sleep(600)
    if m['how']=='memory':
        keep=[]
        for _ in range(400):keep.append(bytearray(64<<20))
    return dict(pid=os.getpid())
QUIET=('project','picture','ready')
TASKS=dict(export=task_export,shader=task_shader,test=task_test,project=task_project,picture=task_picture,ready=task_ready)
