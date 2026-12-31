import os, time, threading
import importlib
from collections import OrderedDict,deque
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QObject,QTimer,Signal
from engine.media import Render, mix, samples, RATE
from engine.project import end
from engine.timing import rate
from engine.resources import limits
from engine import gpu,shaders
from ahead import Ahead,heavy

STEPS=(1,.75,.5,.375,.25)
def timed(picture,*args):
    shaders.quick.on=True   # Playback never waits for the trial of a new shader.
    start=time.perf_counter();im=picture(*args);return im,(time.perf_counter()-start)*1000

class Playback(QObject):
    error=Signal(str)
    ended=Signal()
    peak=Signal(float)
    stereo=Signal(float,float)
    spectrum=Signal(object)
    def __init__(self,show,advance):
        super().__init__()
        self.show=show
        self.advance=advance
        self.pool=ThreadPoolExecutor(1)
        self.renderer=Render();self.ahead=Ahead();self.fixed=False;self.asked=0.;self.plans=(None,False)
        self.pool.submit(importlib.import_module,'sounddevice')
        self.cache=OrderedDict()
        self.snapshot=None
        self.cache_bytes=0
        self.audio_clock=None
        self.starved=0;self.underflows=0;self.clock_floor=0.
        self.loop=False;self.reverse=False
        self.level=0;self.cost=0.;self.samples=0;self.drawn=0;self.last_size=(0,0)
        self.skips=0;self.last_shown=None
        self.wait_until=0
        self.future=self.pending=self.running=None
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(8)
    def configure(self,mode):
        self.stop()
        self.snapshot=None
        self.pending=None
        self.pool.submit(self.renderer.configure,mode)
    def flush(self):
        self.cache.clear();self.cache_bytes=0
    def close(self):
        """Free decoders and the GPU context on the thread that made them."""
        self.ahead.close();self.stop();self.timer.stop();self.pool.submit(self.renderer.close);self.pool.shutdown(False)
    def request(self,p,f,width):
        if self.snapshot is not p:
            self.snapshot=p
            self.cache.clear()
            self.cache_bytes=0
        self.width=max(width,1);self.pending=(p,f,self.width)
    def many(self,p):
        """True for a project that plays better with several processes."""
        if self.plans[0] is not p:self.plans=(p,heavy(p))
        return self.plans[1]
    def tick(self):
        if self.running:
            now=time.monotonic()
            elapsed=max(0,now-self.clock)
            sync=self.audio_clock
            if sync and sync[0] is self.running:
                elapsed=min(sync[2],max(0,now-sync[1]))
                if sync[2]>= (end(self.p)-self.first)/rate(self.p)-1/RATE:elapsed=max(0,now-sync[1])
            elif now<self.wait_until:elapsed=0
            self.clock_floor=max(self.clock_floor,elapsed)
            elapsed=self.clock_floor
            f=self.first+(-1 if self.reverse else 1)*int(elapsed*rate(self.p))
            if f>=end(self.p) or f<0:
                if self.loop:
                    self.play(self.p,end(self.p)-1 if self.reverse else 0,self.reverse)
                    return
                self.stop();self.ended.emit()
                f=0 if f<0 else end(self.p)-1
            self.advance(f)
            if self.running and self.parallel(f):self.follow(f)
        else:self.rest()
        if self.future and self.future.done():
            try:
                result,cost=self.future.result()
                p,f,w=self.active
                if self.running:self.learn(cost,1000/rate(p))
                if self.snapshot is p:
                    self.cache[f,w]=result
                    self.cache_bytes+=result.width*result.height*4
                    while self.cache_bytes>limits.cache*1024**2 and len(self.cache)>1:
                        old=self.cache.popitem(last=False)[1]
                        self.cache_bytes-=old.width*old.height*4
                    if not self.fed:self.present(result,f)
            except Exception as e:
                self.stop()
                self.error.emit(str(e))
            self.future=None
        if self.pending and not self.future:
            self.active=self.pending
            _,f,w=self.active
            if (f,w) in self.cache:
                self.present(self.cache[f,w],f)
                self.cache.move_to_end((f,w))
            else:self.future=self.pool.submit(timed,self.renderer.picture,*self.active)
            self.pending=None
    def parallel(self,f):
        """Playback from the helpers. False while they are not ready, so the usual way goes on."""
        a=self.ahead
        if self.reverse or not self.allow or not self.many(self.p):return False
        a.check()
        if not a.ready:a.start();return False
        p,_,w=self.pending or (self.snapshot,0,self.width)
        if a.run is None or a.run[0] is not p or a.run[1]!=w:a.begin(p,f+1,w)
        a.feed(f,end(p));return a.failed=='' and (bool(a.pictures) or self.fed)
    fed=False
    def follow(self,f):
        self.fed=True;self.pending=None;got=self.ahead.take(f)
        if got and (self.last_shown is None or got[1]>self.last_shown):
            self.present(*got);self.learn(self.ahead.cost/max(1,len(self.ahead.helpers)),1000/rate(self.p))
    def rest(self):
        """While nothing plays, helpers of a heavy project get ready. The first playback then starts at full speed."""
        now=time.monotonic()
        if now-self.asked<.7:return
        self.asked=now;self.ahead.check()
        p=self.snapshot
        if p is None or self.pending or self.future or not self.many(p) or p is not self.calm:self.calm=p;return
        if self.ahead.state=='off' and self.allow:self.ahead.start()
        elif self.ahead.ready:self.ahead.prepare(p,self.active[1],self.active[2])
    calm=None;allow=not os.environ.get('HOSHI_TEST');width=640
    def present(self,image,f):
        if self.running:
            if self.last_shown is not None:self.skips+=max(0,abs(f-self.last_shown)-1)
            self.last_shown=f;self.drawn+=1;self.finished=time.monotonic()
            if self.drawn==1:self.begun=self.finished
        self.last_size=(image.width,image.height);self.show(image)
    def learn(self,cost,budget):
        """Follow the time per picture. The first pictures open files and compile, so they do not count."""
        self.samples+=1
        if self.samples<=3:return
        self.cost=cost if self.samples==4 else self.cost*.85+cost*.15
        if self.samples>=9 and self.cost>budget*.9 and self.level<len(STEPS)-1:self.level+=1;self.samples=0
        elif self.samples>=45 and self.level and self.cost*(STEPS[self.level-1]/STEPS[self.level])**2<budget*.7:self.level-=1;self.samples=0
    def adaptive(self,width):return max(160,round(width*STEPS[self.level]))
    def speed(self):
        """Pictures shown per second, from the first picture until now or until playback ended."""
        return (self.drawn-1)/max(.001,(time.monotonic() if self.running else self.finished)-self.begun) if self.drawn>1 else 0.
    def stop(self):
        if self.running:self.running.set();limits.playing.clear()
        self.running=None;self.fed=False;self.ahead.halt();self.ahead.failed=''
        self.peak.emit(0)
        self.stereo.emit(0,0)
    def play(self,p,f,reverse=False):
        self.stop()
        if not end(p):return
        self.p=p
        self.skips=0;self.last_shown=None;self.reverse=reverse;self.drawn=0;self.samples=0;self.level=0
        self.first=(f if 0<f<end(p) else end(p)-1) if reverse else (f if f<end(p)-1 else 0)
        self.clock_floor=0.;self.starved=0;self.underflows=0
        self.clock=time.monotonic()
        self.audio_clock=None
        self.wait_until=self.clock+(3 if p.get('tones') or any(p['media'][c['media']]['audio'] for c in p['clips']) else 0)
        self.running=threading.Event();limits.playing.set()
        self.advance(self.first)
        if self.reverse:
            self.wait_until=0;return
        threading.Thread(target=self.audio,args=(p,self.first,self.running),daemon=True,name='hoshi-audio').start()
    def audio(self,p,f,stop):
        if not p.get('tones') and not any(p['media'][c['media']]['audio'] for c in p['clips']):return
        try:
            import sounddevice as sd
            total=samples(p,end(p));base=pos=samples(p,f)
            queue=deque();done=threading.Event();block=1024
            def produce():
                nonlocal pos
                n=min(block,total-pos)
                if n<=0:return
                audio=mix(p,pos,n)
                levels=abs(audio).max(axis=0)
                queue.append((pos-base,audio.clip(-1,1),levels))
                pos+=n
            while len(queue)<5 and pos<total and not stop.is_set():produce()
            if stop.is_set():return
            last_levels=None
            last_audio=None
            def output(buffer,frames,times,status):
                nonlocal last_levels,last_audio
                buffer.fill(0)
                if stop.is_set():raise sd.CallbackAbort
                if status.output_underflow:self.underflows+=1
                if not queue:
                    if done.is_set():raise sd.CallbackStop
                    self.starved+=1
                    return
                offset,pcm,last_levels=queue.popleft()
                if frames!=block:raise sd.CallbackAbort
                buffer[:len(pcm)]=pcm
                last_audio=pcm
                delay=times.outputBufferDacTime-times.currentTime
                if not 0<=delay<=2:delay=stream.latency
                anchor=time.monotonic()+delay-offset/RATE
                self.audio_clock=(stop,anchor,(offset+len(pcm))/RATE)
            stream=sd.OutputStream(samplerate=RATE,channels=2,dtype='float32',latency='low',blocksize=block,callback=output)
            with stream:
                while not stop.is_set() and stream.active:
                    if last_levels is not None:
                        levels=last_levels
                        last_levels=None
                        if last_audio is not None:self.spectrum.emit(last_audio)
                        self.stereo.emit(*map(float,levels))
                        self.peak.emit(float(max(levels)))
                    if pos<total and len(queue)<20:produce()
                    else:
                        if pos>=total:done.set()
                        stop.wait(.007)
                if stop.is_set():stream.abort()
                elif not done.is_set():raise RuntimeError('Output stream ended early')
        except Exception as e:
            if not stop.is_set():
                self.audio_clock=None
                self.wait_until=0
                self.error.emit('Audio unavailable • '+str(e))

class Scrub:
    """Short pieces of the finished mix while the playhead is dragged. Only the newest place is played, and only an output is opened."""
    LENGTH=.09;IDLE=.7
    def __init__(self,opened=None):self.opened=opened or self.speaker;self.lock=threading.Condition();self.want=None;self.thread=None;self.shut=False;self.failed=False;self.played=0
    @staticmethod
    def speaker():
        import sounddevice as sd
        s=sd.OutputStream(samplerate=RATE,channels=2,dtype='float32',latency='low');s.start();return s
    @classmethod
    def piece(cls,p,f):
        a=samples(p,f);n=min(int(RATE*cls.LENGTH),max(0,samples(p,end(p))-a))
        if n<64:return None
        import numpy as np
        pcm=mix(p,a,n).clip(-1,1);r=min(n//2,RATE//100);ramp=np.linspace(0,1,r,dtype='f')[:,None];pcm=pcm.copy();pcm[:r]*=ramp;pcm[-r:]*=ramp[::-1];return pcm.astype('f')
    def at(self,p,f):
        if self.shut or self.failed:return
        with self.lock:
            self.want=(p,f)
            if self.thread is None:self.thread=threading.Thread(target=self.run,daemon=True,name='hoshi-scrub');self.thread.start()
            self.lock.notify()
    def run(self):
        out=None
        try:
            while True:
                with self.lock:
                    if self.want is None:self.lock.wait(self.IDLE)
                    want,self.want=self.want,None
                    if want is None or self.shut:self.thread=None;return
                pcm=self.piece(*want)
                if pcm is None:continue
                if out is None:out=self.opened()
                out.write(pcm);self.played+=1
        except Exception:
            with self.lock:self.failed=True;self.thread=None
        finally:
            if out is not None:
                try:out.stop();out.close()
                except Exception:pass
    def close(self):
        with self.lock:self.shut=True;self.want=None;self.lock.notify()
