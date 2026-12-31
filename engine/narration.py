"""Narration from sentences: splitting, cache, persistent workers and joining. No Qt here."""
import hashlib,json,os,queue,re,subprocess,sys,threading,time,wave
from pathlib import Path
from .resources import heavy,limits,memory,Cancelled,trim
from .voices import engine

ROOT=Path(__file__).resolve().parents[1];PYTHON=ROOT/'.ai/Scripts/python.exe';WORKER=ROOT/'voice_worker.py'
IDLE=240;CACHE_MB=500;SHORT={'mr','mrs','ms','dr','prof','st','vs','etc','e.g','i.e','no','fig','jr','sr','inc','approx'}

def split(text,limit=380):
    """Sentences with a flag for the start of a new paragraph. Nothing of the text is lost."""
    out=[]
    for block in re.split(r'\n\s*\n|\n',text.replace('\r','')):
        block=' '.join(block.split());first=True;parts=[];begin=0
        for m in re.finditer(r'[.!?…]+["”’\')\]]*\s+',block):
            word=block[begin:m.start()].split(' ')[-1].lower().lstrip('("“')
            if m.group().strip()=='.' and (word in SHORT or len(word)==1 and word.isalpha() and word!='i'):continue
            parts.append(block[begin:m.end()].strip());begin=m.end()
        parts.append(block[begin:].strip())
        for s in parts:
            while len(s)>limit:
                cut=max(s.rfind(c,60,limit) for c in (', ','; ',': ',' – '))
                cut=cut+1 if cut>0 else max(s.rfind(' ',60,limit),0) or limit;out.append(dict(text=s[:cut].strip(),paragraph=first));s=s[cut:].strip();first=False
            if s:out.append(dict(text=s,paragraph=first));first=False
    return out

def check(script):
    if not isinstance(script,dict) or set(script)-{'engine','voice','speed','gap','pause','sentences'}:raise ValueError('Invalid narration')
    e=engine(script.get('engine','kokoro'))
    if e['status']!='supported':raise ValueError(e['name']+' is not supported yet')
    s=dict(engine='kokoro',voice='am_adam',speed=1.,gap=.12,pause=.5)|script;items=s['sentences']
    if s['voice'] not in e['voices']:raise ValueError('Unknown voice')
    if any(type(s[k]) not in (int,float) or not a<=s[k]<=b for k,a,b in (('speed',.6,1.6),('gap',0,3),('pause',0,5))):raise ValueError('Speed 0.6–1.6, gap 0–3 s, paragraph pause 0–5 s')
    if not isinstance(items,list) or not 1<=len(items)<=3000:raise ValueError('Enter 1–3000 sentences')
    for i in items:
        if not isinstance(i,dict) or set(i)-{'text','paragraph','speed'} or not isinstance(i.get('text'),str) or not re.search(r'\w',i['text']) or len(i['text'])>1000 or type(i.get('paragraph',False))!=bool:raise ValueError('Each sentence needs up to 1000 characters with at least one word')
        if 'speed' in i and (type(i['speed']) not in (int,float) or not .6<=i['speed']<=1.6):raise ValueError('Speed 0.6–1.6')
    return s

class Worker:
    def __init__(self,setup,python=None,script=None):
        flags=0x08000000|0x00004000 if sys.platform=='win32' else 0   # No window, below normal priority.
        self.answers=queue.Queue();self.device='';self.load=0
        self.process=subprocess.Popen([str(python or PYTHON),'-I','-B',str(script or WORKER)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',creationflags=flags)
        threading.Thread(target=self.listen,daemon=True).start();self.send(setup)
    def listen(self):
        for line in self.process.stdout:
            try:self.answers.put(json.loads(line))
            except ValueError:pass
        self.answers.put(None)
    def send(self,job):
        try:self.process.stdin.write(json.dumps(job)+'\n');self.process.stdin.flush()
        except OSError:raise ValueError('The speech program stopped unexpectedly') from None
    def alive(self):return self.process.poll() is None
    def close(self):
        self.process.kill();self.process.wait()

class Narrator:
    """Keeps the model loaded between requests and gives the memory back after a few idle minutes."""
    def __init__(self,models,cache,python=None,script=None):
        self.models=models;self.cache=Path(cache);self.python=python;self.script=script;self.workers=[];self.kind=None;self.timer=None;self.lock=threading.RLock();self.stats={}
    def available(self):return Path(self.python or PYTHON).is_file()
    def key(self,s,item):
        e=engine(s['engine']);v=e['voices'][s['voice']]['file']['sha256'];raw=json.dumps([1,e['id'],[f['sha256'] for f in e['files']],v,round(item.get('speed',s['speed']),3),item['text']]);return self.cache/(hashlib.sha256(raw.encode()).hexdigest()[:40]+'.wav')
    def ready(self,s,item):return self.key(s,item).is_file()
    def count(self):
        """A second worker is about a quarter faster and needs 1.3 GB more memory."""
        return 2 if limits.mode=='Performance' and memory()[0]>6000 else 1
    def start(self,e,n,cancel):
        kind=(e['id'],str(self.models.folder))
        if self.kind!=kind or any(not w.alive() for w in self.workers):self.close()
        self.kind=kind;files={f['path']:dict(path=str(self.models.find(e,f)),sha256=f['sha256']) for f in e['files']};cores=max(1,(os.cpu_count() or 4)//2);fresh=[]
        while len(self.workers)<n:
            w=Worker(dict(adapter=e['adapter'],files=files,threads=max(1,{'Eco':min(2,cores)}.get(limits.mode,cores//n)),gpu=limits.gpu),self.python,self.script);self.workers.append(w);fresh.append(w)
        for w in fresh:
            r=self.wait(w,cancel,180)
            if 'fatal' in r:self.close();raise ValueError(r['fatal'])
            w.device=r['device'];w.load=r['load']
    def wait(self,w,cancel,seconds):
        end=time.monotonic()+seconds
        while True:
            try:r=w.answers.get(timeout=.1)
            except queue.Empty:
                if cancel.is_set():self.close();raise Cancelled('Speech')
                if time.monotonic()>end:self.close();raise ValueError('The speech program did not answer')
                continue
            if r is None:self.close();raise ValueError('The speech program stopped unexpectedly. Memory may be low.')
            return r
    def generate(self,script,emit=None,cancel=None):
        """Create every missing sentence. emit(index, seconds, cached) arrives as soon as a sentence can be played."""
        s=check(script);e=engine(s['engine']);cancel=cancel or threading.Event();emit=emit or (lambda *a:None);self.cache.mkdir(parents=True,exist_ok=True);paths=[self.key(s,i) for i in s['sentences']];jobs={};began=time.monotonic();made=0.
        for n,p in enumerate(paths):
            if p.is_file():os.utime(p);emit(n,length(p),True)
            else:jobs.setdefault(p,[]).append(n)
        if jobs:
            if not self.available():raise ValueError('The optional speech runtime is missing. See INSTALLATION.md.')
            lost=self.models.missing(e,s['voice'])
            if lost:raise ValueError('This voice is not installed. Open Voice Studio → Models.')
            with self.lock,heavy('Speech',cancel,0 if self.workers else e['need']):
                if self.timer:self.timer.cancel()
                self.start(e,min(self.count(),len(jobs)),cancel);voice=e['voices'][s['voice']]['file'];voice=dict(path=str(self.models.find(e,voice)),sha256=voice['sha256']);todo=list(jobs.items());busy={}
                try:
                    while todo or busy:
                        for w in self.workers:
                            if w not in busy and todo:
                                p,places=todo.pop(0);item=s['sentences'][places[0]];w.send(dict(id=places[0],text=item['text'],voice=voice,speed=item.get('speed',s['speed']),out=str(p)));busy[w]=(p,places)
                        for w in list(busy):
                            if len(busy)>1 and w.answers.empty() and w.alive():
                                if cancel.is_set():self.close();raise Cancelled('Speech')
                                time.sleep(.01);continue
                            r=self.wait(w,cancel,180);p,places=busy.pop(w)
                            if 'error' in r:raise ValueError(f"Sentence {places[0]+1}: {r['error']}")
                            made+=r['seconds']
                            for n in places:emit(n,r['seconds'],False)
                except BaseException:self.close();raise
                finally:self.rest()
        took=time.monotonic()-began;self.stats=dict(made=round(made,2),took=round(took,2),device=self.workers[0].device if self.workers else '',workers=len(self.workers),reused=len(paths)-sum(len(v) for v in jobs.values()));trim(self.cache,CACHE_MB,paths,'*.wav');return paths
    def rest(self):
        self.timer=threading.Timer(IDLE,self.sleep);self.timer.daemon=True;self.timer.start()
    def sleep(self):
        if self.lock.acquire(blocking=False):
            try:self.close()
            finally:self.lock.release()
    def close(self):
        for w in self.workers:w.close()
        self.workers=[]

def length(path):
    with wave.open(str(path),'rb') as w:return w.getnframes()/w.getframerate()
def join(script,paths,dest):
    """One WAV with pauses. Returns (start, stop, text) in seconds, exact because the audio lengths are known."""
    s=check(script);times=[];at=0
    with wave.open(str(paths[0]),'rb') as w:fps=w.getframerate()
    with open(dest,'xb') as raw,wave.open(raw,'wb') as out:
        out.setparams((1,2,fps,0,'NONE',''))
        for n,(p,item) in enumerate(zip(paths,s['sentences'])):
            if n:quiet=round(fps*(s['pause'] if item.get('paragraph') else s['gap']));out.writeframes(bytes(2*quiet));at+=quiet
            with wave.open(str(p),'rb') as w:
                if w.getframerate()!=fps:raise ValueError('Mixed sample rates')
                count=w.getnframes();out.writeframes(w.readframes(count))
            times.append((at/fps,(at+count)/fps,item['text']));at+=count
    return times
