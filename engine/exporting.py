"""Rendering, encoding and writing overlap, joined by short queues.

The calling thread composites. A second thread converts, encodes, mixes audio
and writes the file. Projects without footage also composite on several CPU
threads when no graphics processor is available.
"""
import os,queue,tempfile,threading,time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
import av
import numpy as np
from .resources import limits,CORES,low_priority,room
from .timing import cadence,rate

from .formats import ENCODERS,FORMATS,HARDWARE,AUDIO_LABELS,RATES,split,container
# Bits per pixel and second at 30 frames per second. Standard is the rate used since 0.1.3.
QUALITY={'Small file':3,'Standard':6,'High':9,'Maximum':14}

def bitrate_for(w,h,quality='Standard',kind='mp4'):return max(2000000 if quality=='Standard' else 1000000,round(w*h*QUALITY[quality]*FORMATS[kind][4]))
def sound_stream(out,name,rate,bits):
    """A stereo sound stream. Opens it, so a missing encoder is noticed before any picture is made."""
    from .media import EncoderUnavailable
    try:
        a=out.add_stream(name,rate=rate);c=a.codec_context;c.layout='stereo'
        if name in RATES:c.bit_rate=min(RATES[name],key=lambda n:abs(n*1000-bits))*1000
        if name=='flac':c.format='s32'
        c.open();return a
    except Exception as exc:raise EncoderUnavailable(f'The sound encoder {AUDIO_LABELS.get(name,name)} could not start on this computer.') from exc
_cards=[0,1,2] # The one that worked last comes first.
def card_for(size,rate,bits):
    """The number of a graphics card whose H.264 encoder starts now. Which one can work depends on the card that draws in this process."""
    for n in list(_cards):
        try:
            c=av.CodecContext.create('h264_mf','w');c.width,c.height=size;c.pix_fmt='nv12';c.time_base=1/Fraction(rate);c.framerate=Fraction(rate);c.bit_rate=int(bits);c.options=ENCODERS['h264_mf_gpu'][2]|{'gpu':str(n)};c.open();_cards.remove(n);_cards.insert(0,n);return {'gpu':str(n)}
        except Exception:pass
    return {}
def video_stream(out,name,rate,size,bits,gop=None,threads=None):
    """A video stream with an encoder that has really started, or EncoderUnavailable."""
    from .media import EncoderUnavailable,tag
    codec,pixels,options=ENCODERS[name][:3] if name in ENCODERS else (name,'yuv420p',{})
    # AMD's first AV1 generation writes whole blocks of 64 × 16. A 1080 line picture would get 1082 lines.
    if codec=='av1_amf' and (size[0]%64 or size[1]%16):raise EncoderUnavailable(f'AV1 of AMD graphics cards cannot make {size[0]} × {size[1]}.')
    try:v=out.add_stream(codec,rate=rate)
    except Exception as exc:raise EncoderUnavailable(name+' is not available in this build.') from exc
    c=v.codec_context;c.width,c.height=size;c.pix_fmt=pixels;tag(c,*size);c.options=dict(options)|(card_for(size,rate,bits) if name=='h264_mf_gpu' else {})
    if codec!='ffv1':c.bit_rate=int(bits)
    c.gop_size=gop or max(1,round(rate*(1 if codec=='ffv1' else 2)))
    if threads:c.thread_count=threads
    elif codec=='libvpx-vp9':c.thread_count=min(8,CORES)
    try:c.open()
    except Exception as exc:raise EncoderUnavailable(name+' could not start on this computer.') from exc
    return v
def count_pictures(path):
    """Pictures in a finished file. MKV and WebM do not store the number, so their packets are counted."""
    with av.open(str(path)) as f:
        v=f.streams.video[0];return v.frames or sum(1 for q in f.demux(v) if q.pts is not None)

class Progress:
    """Measured state of one export. The interface and agents read text() at any time."""
    def __init__(self):
        self.stage='Waiting';self.frame=self.total=0;self.start=self.end=None;self.compositor=self.encoder=self.decoder='';self.notes=[];self.error='';self.path='';self.size=0;self.temp=''
        self.spent=dict(render=0.,encode=0.,audio=0.,wait=0.);self.paused=threading.Event();self.held=0.;self.marks=deque(maxlen=60)
    def step(self,n):self.frame=n;self.marks.append((time.perf_counter()-self.held,n))
    def seconds(self):return 0 if self.start is None else (self.end or time.perf_counter())-self.start-self.held
    def fps(self):
        if self.end:return self.frame/max(1e-6,self.seconds())
        if len(self.marks)<2:return 0.
        (a,m),(b,n)=self.marks[0],self.marks[-1];return (n-m)/max(1e-6,b-a)
    def text(self):
        speed=self.fps();left=None if self.end or not speed else round((self.total-self.frame)/speed,1)
        return dict(stage='Paused' if self.paused.is_set() and not self.end else self.stage,frame=self.frame,total=self.total,percent=round(100*self.frame/max(1,self.total),1),fps=round(speed,1),seconds=round(self.seconds(),1),left=left,compositor=self.compositor,encoder=self.encoder,decoder=self.decoder,
            hardware_encoder=self.encoder in HARDWARE,notes=list(self.notes),error=self.error,path=self.path,bytes=self.size,spent={k:round(v,2) for k,v in self.spent.items()})

class Encoder(threading.Thread):
    """Owns the output file while frames arrive in order."""
    def __init__(self,out,v,a,p,clock,size,report,cancel):
        super().__init__(daemon=True,name='Export encoder')
        self.out,self.v,self.a,self.p,self.clock,self.size,self.report,self.cancel=out,v,a,p,clock,size,report,cancel
        self.items=queue.Queue(4);self.error=None;self.done=self.heard=0
    def put(self,item):
        while True:
            if self.error:raise self.error
            if self.cancel.is_set() and item is not None:return
            try:self.items.put(item,timeout=.1);return
            except queue.Full:pass
    def run(self):
        low_priority()
        try:
            while True:
                item=self.items.get()
                if item is None:break
                if not self.cancel.is_set():self.write(*item)
            if not self.cancel.is_set():
                for stream in (self.v,self.a):
                    for pkt in stream.encode():self.out.mux(pkt)
        except Exception as exc:self.error=exc
        if self.error:
            while item is not None: # Let the renderer notice instead of blocking on a full queue.
                try:item=self.items.get(timeout=2)
                except queue.Empty:break
    def write(self,n,picture):
        from .media import to_video,mix,RATE
        t=time.perf_counter();frame=picture if isinstance(picture,av.VideoFrame) else to_video(picture)
        if frame.format.name!=self.v.codec_context.pix_fmt:
            color=frame.colorspace,frame.color_primaries,frame.color_trc,frame.color_range;frame=frame.reformat(format=self.v.codec_context.pix_fmt)
            frame.colorspace,frame.color_primaries,frame.color_trc,frame.color_range=color
        frame.pts=n;frame.time_base=self.v.codec_context.time_base
        for pkt in self.v.encode(frame):self.out.mux(pkt)
        now=time.perf_counter();self.report.spent['encode']+=now-t
        # Sound is mixed in half-second blocks, just ahead of the picture.
        if n<self.heard:return self.count(n)
        self.heard=min(self.report.total,n+max(1,round(self.v.codec_context.framerate/2)))
        pos,stop,origin=self.clock(n),self.clock(self.heard),self.clock(0)
        pcm=mix(self.p,pos,stop-pos)
        af=av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm.clip(-1,1).T),format='fltp',layout='stereo')
        af.sample_rate=RATE;af.pts=pos-origin;af.time_base=Fraction(1,RATE)
        for pkt in self.a.encode(af):self.out.mux(pkt)
        self.report.spent['audio']+=time.perf_counter()-now;self.count(n)
    def count(self,n):self.done=n+1;self.report.step(n+1)

def frames(p,order,render,size,report,cancel):
    """Yield finished pictures in order. Several are in progress at a time."""
    from .media import Started,Render,to_video
    from . import gpu
    width=size[0];clips=any(c['track'].startswith('V') and p['media'][c['media']]['kind']=='video' for c in p['clips']) or any(v['kind']=='Sequence' for v in p.get('layers',[]))
    made=[];pending=deque()
    if not clips and p.get('layers') and not (render.gpu and gpu.current()):
        # Every frame is independent here, so CPU cores can share the work.
        # Each one draws with up to a gigabyte of its own, so little free memory means fewer of them.
        count=max(1,min(4,CORES//3,limits.threads or 4,(room()-2000)//1200))
        if count>1:
            report.compositor=f'CPU • {count} threads';local=threading.local();made=[]
            def one(f):
                if cancel.is_set():return None
                if not hasattr(local,'render'):low_priority();local.render=Render();local.render.gpu=False;local.render.upscale=True;made.append(local.render)
                return to_video(local.render.picture(p,f,width))
            with ThreadPoolExecutor(count,'Export picture') as pool:
                try:
                    for f in order:
                        pending.append(pool.submit(one,f))
                        if len(pending)>count+1:yield pending.popleft().result()
                    while pending:yield pending.popleft().result()
                finally:
                    for job in pending:job.cancel()
            for r in made:r.art.clear();r.decoder.cache_clear()
            return
    for f in order:
        picture=render.direct(p,f,size);how='Direct video'
        if picture is None:picture=render.picture(p,f,width,video=True);how=render.compositor
        if how not in made:made.append(how);report.compositor=' + '.join(made)
        if render.device not in ('CPU','Pending'):report.decoder=render.device
        pending.append(picture)
        if len(pending)>2:
            done=pending.popleft();yield done.frame(size) if isinstance(done,Started) else done
    while pending:
        done=pending.popleft();yield done.frame(size) if isinstance(done,Started) else done

def export(p,dest,cancel,progress,codec='h264_mf',first=0,stop=None,bitrate=None,audio_rate=192000,size=None,fps=None,report=None,use_gpu=None,decode=None):
    """Write one video file with one encoder. size and fps default to the project. Returns False when cancelled."""
    from .media import Render,EncoderUnavailable,validate,end,samples,RATE
    from .formats import OLD
    codec=OLD.get(codec,codec) if codec!='auto' else 'h264_mf'
    if stop is None:stop=end(p)
    if not 0<=first<stop<=end(p):raise ValueError('The export range must start before it ends and stay inside the sequence.')
    validate(p)
    if not end(p):raise ValueError('Add something to the timeline before exporting.')
    dest=Path(dest)
    if dest.exists():raise ValueError('A file with that name already exists. Choose another name.')
    size=tuple(size or (p['w'],p['h']))
    if len(size)!=2 or any(type(n)!=int or n%2 or not 64<=n<=8192 for n in size) or abs(size[0]*p['h']/p['w']-size[1])>2:raise ValueError('Export size must be even numbers from 64 to 8192 with the shape of the project.')
    own=Fraction(cadence(p));speed=Fraction(fps).limit_denominator(1001) if fps else own
    if not 1<=speed<=240:raise ValueError('Export frame rate must be from 1 to 240.')
    total=max(1,round((stop-first)*speed/own)) if speed!=own else stop-first
    order=range(first,stop) if speed==own else [min(stop-1,first+int(n*own/speed)) for n in range(total)]
    origin=samples(p,first)
    clock=(lambda n:samples(p,first+n)) if speed==own else (lambda n:origin+round(n*RATE/speed))
    report=report or Progress();report.total=total;report.frame=0;report.path=str(dest);report.encoder=codec;report.compositor='';report.marks.clear();report.stage='Preparing';report.start=time.perf_counter();report.held=0.;report.end=None
    for k in report.spent:report.spent[k]=0.
    render=Render();render.gpu=limits.gpu if use_gpu is None else use_gpu;render.eager=render.upscale=True
    if limits.decode if decode is None else decode:render.configure('Auto')
    writer=None
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=dest.suffix,delete=False) as tmp:pass
    report.temp=tmp.name
    try:
        kind=split(codec)[0] if codec in ENCODERS else 'mp4'
        if dest.suffix.lower() not in FORMATS[kind][1]:raise ValueError(f'{FORMATS[kind][0]} needs the ending '+' or '.join(FORMATS[kind][1])+'.')
        with av.open(tmp.name,'w',format=container(dest),options={'movflags':'+faststart'} if dest.suffix.lower()=='.mp4' else {}) as out:
            v=video_stream(out,codec,speed,size,bitrate or bitrate_for(*size,kind=kind),threads=limits.threads if limits.mode=='Eco' else None)
            a=sound_stream(out,FORMATS[kind][3],RATE,audio_rate)
            writer=Encoder(out,v,a,p,clock,size,report,cancel);writer.start();report.stage='Rendering and encoding'
            source=frames(p,order,render,size,report,cancel);n=0
            try:
                while True:
                    if report.paused.is_set():
                        t=time.perf_counter()
                        while report.paused.is_set() and not cancel.is_set():time.sleep(.05)
                        report.held+=time.perf_counter()-t
                    if cancel.is_set():break
                    t=time.perf_counter();picture=next(source,None);now=time.perf_counter();report.spent['render']+=now-t
                    if picture is None:break
                    writer.put((n,picture));report.spent['wait']+=time.perf_counter()-now;n+=1
                    progress(min(99,int(writer.done*100/total)))
            finally:
                source.close()
                try:writer.put(None)
                except Exception:pass
                report.stage='Finishing';writer.join()
            if writer.error:
                # A driver can also refuse the first pictures. Then the next encoder gets the whole job.
                if codec in HARDWARE:raise EncoderUnavailable(f'{HARDWARE[codec]} stopped: {writer.error}') from writer.error
                raise writer.error
        if cancel.is_set():return False
        report.stage='Checking the file'
        with av.open(tmp.name) as check:
            stream=check.streams.video[0]
            if not check.streams.audio or count_pictures(tmp.name)!=total or (stream.codec_context.width,stream.codec_context.height)!=size:raise ValueError('Output validation failed')
        (os.rename if os.name=='nt' else os.link)(tmp.name,dest);report.size=dest.stat().st_size;progress(100)
        return True
    finally:
        render.close();report.end=time.perf_counter()
        Path(tmp.name).unlink(missing_ok=True)

def sound(p,dest,cancel,progress,kind='wav',first=0,stop=None,report=None):
    """Write only the mixed sound, in blocks of half a second."""
    from .media import mix,validate,end,samples,RATE
    validate(p);stop=end(p) if stop is None else stop;dest=Path(dest)
    if not 0<=first<stop<=end(p):raise ValueError('The export range must start before it ends and stay inside the sequence.')
    if dest.exists():raise ValueError('A file with that name already exists. Choose another name.')
    if dest.suffix.lower() not in FORMATS[kind][1]:raise ValueError(f'{FORMATS[kind][0]} needs the ending '+' or '.join(FORMATS[kind][1])+'.')
    report=report or Progress();report.total=stop-first;report.frame=0;report.path=str(dest);report.encoder=FORMATS[kind][3];report.compositor='None, only the sound';report.marks.clear();report.start=time.perf_counter();report.held=0.;report.end=None;report.stage='Mixing the sound'
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=dest.suffix,delete=False) as tmp:pass
    report.temp=tmp.name;block=max(1,round(rate(p)/2));origin=samples(p,first)
    try:
        with av.open(tmp.name,'w',format=container(dest)) as out:
            a=sound_stream(out,FORMATS[kind][3],RATE,0)
            for f in range(first,stop,block):
                while report.paused.is_set() and not cancel.is_set():time.sleep(.05);report.held+=.05
                if cancel.is_set():return False
                pos,until=samples(p,f),samples(p,min(stop,f+block));t=time.perf_counter()
                af=av.AudioFrame.from_ndarray(np.ascontiguousarray(mix(p,pos,until-pos).clip(-1,1).T),format='fltp',layout='stereo');af.sample_rate=RATE;af.pts=pos-origin;af.time_base=Fraction(1,RATE)
                for x in a.encode(af):out.mux(x)
                report.spent['audio']+=time.perf_counter()-t;report.step(min(stop,f+block)-first);progress(min(99,int(100*report.frame/report.total)))
            for x in a.encode():out.mux(x)
        report.stage='Checking the file'
        with av.open(tmp.name) as check:
            if not check.streams.audio or abs(float(check.duration or 0)/1e6-(samples(p,stop)-origin)/RATE)>.05:raise ValueError('Output validation failed')
        (os.rename if os.name=='nt' else os.link)(tmp.name,dest);report.size=dest.stat().st_size;progress(100);return True
    finally:report.end=time.perf_counter();Path(tmp.name).unlink(missing_ok=True)
