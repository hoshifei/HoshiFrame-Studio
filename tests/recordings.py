"""Short files like those of recorders, phones and other editors, and what HoshiFrame makes of them.

    python -m tests.recordings make <folder>    write the files (the FFmpeg of a development installation has every encoder)
    python -m tests.recordings read <folder>    import them with the decoders of this Python, for example of a package
"""
import sys,json,time
from fractions import Fraction
from pathlib import Path
import av,numpy as np
# name: (file, video encoder, pixel format, size, rate, options, sound encoders, extras)
CASES={
 'OBS MKV H.264 60':('obs.mkv','libx264','yuv420p',(1920,1080),60,{},('aac','aac'),{}),
 'OBS hybrid MP4, fragmented':('obs-hybrid.mp4','libx264','yuv420p',(1920,1080),60,{},('aac',),dict(mux={'movflags':'frag_keyframe+empty_moov+default_base_moof'})),
 'OBS MKV H.264 4:4:4':('obs444.mkv','libx264','yuv444p',(1280,720),60,{},('aac',),{}),
 'OBS MKV stopped by a crash':('obs-crash.mkv','libx264','yuv420p',(1280,720),60,{},('aac',),dict(cut=.8)),
 'ShadowPlay H.264 variable rate, two sounds':('shadowplay.mp4','libx264','yuv420p',(1920,1080),60,{},('aac','aac'),dict(vfr=True)),
 'ShadowPlay HEVC':('shadowplay-hevc.mp4','libx265','yuv420p',(1920,1080),60,{},('aac',),{}),
 'ShadowPlay AV1':('shadowplay-av1.mp4','libsvtav1','yuv420p',(1920,1080),60,{},('aac',),{}),
 'AMD AV1 10 bit':('amd-av1-10.mkv','libsvtav1','yuv420p10le',(1920,1080),60,{},('libopus',),{}),
 'AMD H.264 1440p60':('amd1440.mp4','libx264','yuv420p',(2560,1440),60,{},('aac',),{}),
 'Game Bar H.264 30':('gamebar.mp4','libx264','yuv420p',(1920,1080),30,{},('aac',),{}),
 'Full range H.264':('fullrange.mp4','libx264','yuvj420p',(1280,720),30,{},('aac',),{}),
 'H.264 10 bit':('high10.mp4','libx264','yuv420p10le',(1280,720),30,{},('aac',),{}),
 'H.264 4:2:2':('high422.mov','libx264','yuv422p',(1280,720),30,{},('pcm_s16le',),{}),
 'Phone H.264 turned':('phone.mp4','libx264','yuv420p',(1280,720),30,{},('aac',),dict(turn=90)),
 'Phone HEVC 10 bit':('phone-hevc.mov','libx265','yuv420p10le',(1280,720),30,{},('aac',),{}),
 'Sound stream first':('soundfirst.mp4','libx264','yuv420p',(1280,720),30,{},('aac',),dict(first='sound')),
 'Screen recorder WebM VP9':('screen.webm','libvpx-vp9','yuv420p',(1280,720),30,{},('libopus',),{}),
 'Screen recorder AVI MPEG-4':('screen.avi','mpeg4','yuv420p',(1280,720),30,{},('pcm_s16le',),{}),
 'Odd size H.264':('odd.mkv','libx264','yuv444p',(1279,721),30,{},('aac',),{}),
 'H.264 with Opus':('opus.mkv','libx264','yuv420p',(1280,720),30,{},('libopus',),{}),
 'Small meme clip':('meme.mp4','libx264','yuv420p',(320,240),25,{},('aac',),{}),
 'No sound':('silent.mp4','libx264','yuv420p',(1280,720),30,{},(),{}),
 'Cover picture with sound':('cover.mp4',None,None,(0,0),30,{},('aac',),dict(cover=True)),
 'ProRes':('prores.mov','prores_ks','yuv422p10le',(1280,720),30,{},('pcm_s16le',),{}),
 'DNxHR':('dnxhr.mov','dnxhd','yuv422p',(1280,720),30,{'profile':'dnxhr_sq'},('pcm_s16le',),{}),
 'H.264 with E-AC-3 sound':('eac3.mp4','libx264','yuv420p',(1280,720),30,{},('eac3',),{}),
}
SECONDS=2
def picture(i,n,w,h):
    """A flash in the second in which the beep sounds, and a level that names the frame."""
    im=np.full((h,w,3),20+i*200//n,np.uint8);return im
def make(path,enc,fmt,size,rate,options,sounds,x):
    w,h=size;n=SECONDS*rate
    with av.open(str(path),'w',options=x.get('mux',{})) as f:
        def video():
            if x.get('cover'):return None
            v=f.add_stream(enc,rate=rate);v.width,v.height,v.pix_fmt=w,h,fmt;v.gop_size=rate;v.options=dict(options)|({'preset':'ultrafast'} if enc in ('libx264','libx265') else {'preset':'12'} if enc=='libsvtav1' else {'cpu-used':'8','deadline':'realtime'} if enc=='libvpx-vp9' else {})|({'x265-params':'log-level=none'} if enc=='libx265' else {})
            v.time_base=v.codec_context.time_base=Fraction(1,rate*100)
            if enc not in ('prores_ks','dnxhd'):v.bit_rate=4_000_000
            return v
        def sound():
            out=[]
            for s in sounds:
                a=f.add_stream(s,rate=48000);a.layout='stereo'
                if s.startswith(('aac','libopus','eac3')):a.bit_rate=128000
                out.append(a)
            return out
        if x.get('first')=='sound':A=sound();v=video()
        else:v=video();A=sound()
        for k,a in enumerate(A):
            pcm=np.zeros((2,48000*SECONDS),'f4');t=np.arange(4800)/48000;pcm[:,48000:52800]=.6*np.sin(2*np.pi*(440*(k+1))*t);s=av.AudioFrame.from_ndarray(pcm,format='fltp',layout='stereo');s.sample_rate=48000;s.pts=0
            fifo=av.AudioFifo();fifo.write(s)
            while c:=fifo.read(a.codec_context.frame_size or 1024,partial=True):
                for p in a.encode(c):f.mux(p)
            for p in a.encode():f.mux(p)
        if v:
            for i in range(n):
                if x.get('vfr') and i%7 in (3,4):continue # Recorders leave out frames that did not change.
                q=av.VideoFrame.from_ndarray(picture(i,n,w,h),format='rgb24').reformat(format=fmt)
                q.pts=i*100;q.time_base=Fraction(1,rate*100)
                for p in v.encode(q):f.mux(p)
            for p in v.encode():f.mux(p)
    if x.get('turn'):turn(path,x['turn'])
    if x.get('cut'):b=path.read_bytes();path.write_bytes(b[:int(len(b)*x['cut'])])
    if x.get('cover'):cover(path)
def turn(path,angle):
    """The display matrix of a phone, written into the track header."""
    b=bytearray(path.read_bytes());at=b.index(b'tkhd');at+=44;one=(65536).to_bytes(4,'big');minus=(-65536).to_bytes(4,'big',signed=True);z=bytes(4)
    b[at:at+36]=z+one+z+minus+z+z+(720*65536).to_bytes(4,'big')+z+(1<<30).to_bytes(4,'big');path.write_bytes(b)
def cover(path):
    """A sound file with a picture on its front. It is not a video."""
    from PIL import Image
    temp=path.with_name('plain.m4a');path.replace(temp);jpg=path.with_suffix('.jpg');Image.new('RGB',(300,300),'purple').save(jpg)
    with av.open(str(temp)) as a,av.open(str(jpg)) as j,av.open(str(path),'w') as f:
        v=f.add_stream_from_template(j.streams.video[0]);v.disposition=av.stream.Disposition.attached_pic;s=f.add_stream_from_template(a.streams.audio[0])
        for p in j.demux(j.streams.video[0]):
            if p.dts is not None:p.stream=v;f.mux(p)
        for p in a.demux(a.streams.audio[0]):
            if p.dts is not None:p.stream=s;f.mux(p)
    temp.unlink();jpg.unlink()
def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    for name,c in CASES.items():
        try:make(folder/c[0],*c[1:])
        except Exception as exc:print('not made',name,repr(exc)[:160])
    print(len(list(folder.iterdir())),'files',sum(f.stat().st_size for f in folder.iterdir())//1024,'KB')
def read(folder):
    from engine.media import probe,Decoder,audio_block
    for name,c in CASES.items():
        f=Path(folder)/c[0]
        if not f.is_file():continue
        t=time.perf_counter()
        try:m=probe(str(f),60)
        except Exception as exc:print(f'{name:44} REFUSED  {type(exc).__name__}: {str(exc)[:190]}');continue
        out=[m['kind'],'sound' if m['audio'] else 'no sound',m.get('codec'),m.get('width'),m.get('height'),round(m.get('rate',0),2),m['frames']]
        if m.get('unheard'):out.append('UNHEARD')
        if m['kind']=='video':
            for dev in (None,'d3d11va'):
                try:
                    d=Decoder(str(f),dev);got=[float(np.asarray(d.frame(s).to_image().convert('L').resize((1,1)))[0,0]) for s in (0,1,1.9,.5)];want=[20+int(s*c[4]+1e-6)*200//(SECONDS*c[4]) for s in (0,1,1.9,.5)]
                    out.append(('CPU' if not dev else 'GPU')+(' right' if all(abs(a-b)<8 for a,b in zip(got,want)) else f' WRONG {[round(v) for v in got]} {want}'))
                except Exception as exc:out.append(('CPU' if not dev else 'GPU')+' fails '+type(exc).__name__)
        if m['audio']:
            x=np.abs(audio_block(str(f),0)[:,0]);at=int(np.argmax(x>.2));out.append(f'beep at {at/48000:.3f}')
        print(f'{name:44}',*out,f'{time.perf_counter()-t:.2f}s',flush=True)
if __name__=='__main__':dict(make=build,read=read)[sys.argv[1]](sys.argv[2])
