"""Owned preview files stay outside projects. Never substitute source audio or delivery media."""
import hashlib,os,tempfile
from pathlib import Path
import av
from .resources import heavy,low_priority,breathe,Cancelled
from .formats import windows_video
from .media import Decoder,probe,turned,raster,to_video,tag,output_tags,matrix

def token(path,fps,width,codec):
    stat=Path(path).stat()
    return hashlib.sha256(str(('v2',path,stat.st_size,stat.st_mtime_ns,fps,width,codec)).encode()).hexdigest()

def existing(path,fps,folder,width=1280):
    for codec in ('h264_mf','libx264'): # The second name belongs to proxies from before 0.2.0. They still play.
        dest=Path(folder)/(token(path,fps,width,codec)+'.mp4')
        if dest.is_file():return str(dest)

def make(path,fps,width,codec,folder,cancel,progress):
    try:
        with heavy('Proxy',cancel):
            low_priority();return build(path,fps,width,codec,folder,cancel,progress)
    except Cancelled:return None

def build(path,fps,width,codec,folder,cancel,progress):
    m=probe(path,fps)
    if m.get('alpha'):raise ValueError('A video with transparency plays from the original, so it keeps its transparent parts.')
    if m['kind']!='video' or codec not in ('h264_mf','mjpeg') or width not in (480,720,960,1280):
        raise ValueError('Choose a video and a supported preset')
    folder=Path(folder);folder.mkdir(exist_ok=True,parents=True)
    key=token(path,fps,width,codec)
    dest=folder/(key+'.mp4')
    if dest.exists() and probe(dest,fps)['frames']==m['frames']:return str(dest)
    scale=min(1,width/max(m['width'],m['height']))
    w,h=[max(2,round(m[k]*scale/2)*2) for k in ('width','height')]
    with tempfile.NamedTemporaryFile(dir=folder,suffix='.mp4',delete=False) as temp:pass
    try:
        decoder=Decoder(path)
        with av.open(temp.name,'w') as dst:
            if not windows_video():codec='mjpeg' # Larger, but it needs nothing from Windows.
            stream=dst.add_stream(codec,rate=fps)
            ctx=stream.cctx
            ctx.width,ctx.height,ctx.pix_fmt=w,h,'yuv420p' if codec=='h264_mf' else 'yuvj420p'
            ctx.gop_size=8;ctx.thread_count=2;ctx.bit_rate=max(2000000,round(w*h*fps*.16)) if codec=='h264_mf' else round(w*h*fps*2)
            tag(ctx,w,h)
            if codec=='h264_mf':ctx.options={'profile':'77','rate_control':'u_vbr'}
            last=-1
            for i in range(m['frames']):
                breathe(cancel)
                if cancel.is_set():return None
                source=decoder.frame(i/fps)
                # Bake phone rotation and color into the proxy so it matches the original.
                if turned(source):frame=to_video(raster(source,w,h))
                else:
                    frame=source.reformat(width=w,height=h,format='yuv420p',src_colorspace=matrix(source),dst_colorspace=output_tags(w,h)[0])
                    if frame is source:frame=av.VideoFrame.from_ndarray(frame.to_ndarray(),format='yuv420p')
                    tag(frame,w,h)
                frame.pts=i
                frame.time_base=__import__('fractions').Fraction(1,1)/fps
                frame.pict_type=0
                for pkt in stream.encode(frame):dst.mux(pkt)
                value=(i+1)*100//m['frames']
                if value!=last:progress(value);last=value
                if i%120==0 and os.stat(temp.name).st_size>2*1024**3:raise ValueError('Proxy exceeds 2 GiB job limit')
            for pkt in stream.encode():dst.mux(pkt)
        if probe(temp.name,fps)['frames']!=m['frames'] or key!=token(path,fps,width,codec):
            raise ValueError('Source changed or proxy duration mismatch')
        if dest.exists():raise ValueError('Cache collision. Choose another preset.')
        os.rename(temp.name,dest)
        return str(dest)
    finally:Path(temp.name).unlink(missing_ok=True)
