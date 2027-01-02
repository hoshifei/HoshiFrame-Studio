import math
from pathlib import Path
from functools import lru_cache
from fractions import Fraction
import tempfile, os
import av
from av.video.reformatter import Colorspace
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from .formats import codec_of,unreadable,undecodable,unfinished
from . import streams as S
from .dsp import block_for
from .grading import grade
from .masks import apply as masked
from .effects import apply_to
from .fx import Pic,LAYER,values,shadow
from .fx_old import CARD as OLD
from . import gpu,shaders
from .resources import limits,heavy,low_priority
from .transitions import spans,combine,combine_gpu,on_card
from .timing import rate,cadence,source,pcm as retimed_pcm
from .tracks import tracks
from .project import TRACKS, MEDIA, end, validate
from .motion import curve
from .transform import Placement,GEOMETRY,ALL

RATE=48000
def samples(p,f):
    return round(f*RATE/cadence(p))

class EncoderUnavailable(ValueError):
    """The selected encoder could not start on this computer."""

MATRICES={1:Colorspace.ITU709,4:Colorspace.FCC,5:Colorspace.ITU601,6:Colorspace.ITU601,7:Colorspace.SMPTE240M,9:Colorspace.BT2020,10:Colorspace.BT2020}
def is_hd(w,h):
    return max(w,h)>=1280 or min(w,h)>=720

def matrix(frame):
    """Honor the stream tag. Untagged material follows the usual HD and SD convention."""
    return MATRICES.get(int(frame.colorspace),Colorspace.ITU709 if is_hd(frame.width,frame.height) else Colorspace.ITU601)

def turned(frame):
    return round((getattr(frame,'rotation',0) or 0)/90)%4*90

def shown_size(frame,stream=None):
    """Upright picture size with square pixels."""
    w,h=frame.width,frame.height
    aspect=getattr(stream,'sample_aspect_ratio',None)
    if aspect and aspect>0:w=w*float(aspect)
    return (h,w) if turned(frame) in (90,270) else (w,h)

def see_through(frame):return any(c.is_alpha for c in frame.format.components)
def raster(frame,w,h,raw=False,alpha=False):
    """Upright RGB image at the requested size, or the converted frame itself when raw is possible."""
    angle=turned(frame)
    size=(h,w) if angle in (90,270) else (w,h)
    if alpha and see_through(frame):
        # Scale with premultiplied color, so transparent pixels do not tint the edges.
        im=Image.fromarray(frame.reformat(format='rgba',src_colorspace=matrix(frame)).to_ndarray());size=max(1,size[0]),max(1,size[1])
        if im.size!=size:im=im.convert('RGBa').resize(size,Image.Resampling.BICUBIC,reducing_gap=2).convert('RGBA')
        return im.transpose({90:Image.Transpose.ROTATE_90,180:Image.Transpose.ROTATE_180,270:Image.Transpose.ROTATE_270}[angle]) if angle else im
    im=frame.reformat(width=max(1,size[0]),height=max(1,size[1]),format='rgb24',src_colorspace=matrix(frame))
    if raw and not angle:return im
    im=im.to_image()
    return im.transpose({90:Image.Transpose.ROTATE_90,180:Image.Transpose.ROTATE_180,270:Image.Transpose.ROTATE_270}[angle]) if angle else im

def open_still(path):
    with Image.open(path) as im:return ImageOps.exif_transpose(im).convert('RGBA')

def output_tags(w,h):
    """Matrix, primaries and transfer written to delivery and proxy files."""
    return (Colorspace.ITU709,1,1,1) if is_hd(w,h) else (Colorspace.ITU601,6,6,6)

def tag(target,w,h):
    _,target.colorspace,target.color_primaries,target.color_trc=output_tags(w,h)
    target.color_range=1

def to_video(im):
    """Convert composited RGB to correctly tagged limited-range YUV."""
    frame=av.VideoFrame.from_image(im).reformat(format='yuv420p',dst_colorspace=output_tags(*im.size)[0])
    tag(frame,*im.size)
    return frame

def still_gif(path):
    try:
        with Image.open(path) as im:return getattr(im,'n_frames',1)==1
    except OSError:return False
def probe(file,fps,picture=True):
    """A library entry for a file. picture=False is a person's choice to use only its sound."""
    path=Path(file).resolve(strict=True)
    if str(path).startswith('\\\\'):path=Path(file).absolute() # Keep the letter of a mapped drive.
    ext=path.suffix.lower()
    if ext not in MEDIA:raise ValueError('This file type is not supported: '+(ext or path.name))
    if not path.is_file():raise ValueError('Choose a file, not a folder.')
    if str(path).startswith('\\\\'):raise ValueError('Network paths are not supported. Map the folder to a drive letter first.')
    if ext in ('.jpg','.jpeg','.png','.bmp','.webp') or ext=='.gif' and still_gif(path):
        with Image.open(path) as im: im.verify()
        with Image.open(path) as im:
            w,h=im.size
            if im.getexif().get(274,1) in (5,6,7,8):w,h=h,w
        return dict(path=str(path),frames=round(5*fps),kind='image',audio=False,width=w,height=h)
    try:src=S.opened(path)
    except av.error.InvalidDataError as exc:raise ValueError(unfinished(path) or 'This file is damaged, or it is not a video or sound file.') from exc
    with src:
        heard=S.sounds(src);v=S.video(src) if picture and ext not in SOUND_FILES else None;mute='';audio=bool(heard)
        if audio and heard[0].codec_context is None:audio=False;mute=unreadable(heard[0],path)
        if mute and not v:raise ValueError(mute)
        if not v and not audio:raise ValueError('No playable video or audio was found in this file.')
        extra={'unheard':mute} if mute else {}
        if v:
            # A video that cannot be shown is an error with its reason. It never becomes a sound file without a word.
            first=first_picture(src,v,path);w,h=map(round,shown_size(first,v));turn=turned(first);clear=see_through(first)
            extra|=dict(width=w,height=h,rate=S.pace(v) or float(fps),codec=codec_of(v))
            if S.variable(v):extra['variable']=True
            if turn:extra['rotation']=turn
            if clear:extra['alpha']=True # Entries without this key keep their opaque look from earlier versions.
        else:
            try:sample=next(src.decode(heard[0]),None)
            except av.error.FFmpegError as exc:raise ValueError(undecodable(heard[0],path,exc)) from exc
            if sample is None:raise ValueError('The sound of this file is empty or damaged.')
        if len(heard)>1:extra['sounds']=len(heard)
        main=v or heard[0];seconds=S.length(src,main) if main.duration or src.duration else None
    if seconds is None:
        with S.opened(path) as again:seconds=S.length(again,S.video(again) if v else S.sound(again))
    if seconds<=0 and not v:raise ValueError('No playable video or audio was found in this file.')
    return dict(**extra,path=str(path),frames=max(1,round(seconds*fps)),kind='video' if v else 'audio',audio=audio)
SOUND_FILES=('.mp3','.m4a','.wav','.flac','.aac','.ogg','.opus','.aif','.aiff')
def first_picture(src,v,path):
    if v.codec_context is None:raise ValueError(unreadable(v,path))
    try:first=next(src.decode(v),None)
    except av.error.DecoderNotFoundError as exc:raise ValueError(unreadable(v,path)) from exc
    except av.error.FFmpegError as exc:raise ValueError(undecodable(v,path,exc)) from exc
    if first is None:raise ValueError(undecodable(v,path))
    return first

class Decoder:
    def __init__(self,path,device=None):
        from av.codec.hwaccel import HWAccel
        self.path=path;self.src=S.opened(path);self.v=S.video(self.src);self.windows=self.v.codec_context is not None and self.v.codec_context.name.endswith('_mf')
        if device and self.windows:self.v.codec_context.options={'hw':'1'} # The decoder of Windows chooses the graphics card itself.
        elif device:self.src.close();self.src=S.opened(path,hwaccel=HWAccel(device,allow_software_fallback=False));self.v=S.video(self.src)
        if not device:
            self.v.thread_type='AUTO'
            if limits.threads:self.v.codec_context.thread_count=limits.threads
        self.last=-10
    def frame(self,t):
        v=self.v
        if t<self.last or t-self.last>1:
            self.jump(t)
            if self.current is None:
                self.last=-10
                raise ValueError(f'No picture could be decoded near {t:.2f} seconds.')
        while self.next is not None and float((self.next.pts-(v.start_time or 0))*v.time_base)<=t+1e-6:
            self.current=self.next
            self.next=next(self.frames,None)
        self.last=t
        return self.current
    def jump(self,t):
        """Go to a time. A few containers, such as GIF, cannot search. They are read again from the start."""
        v=self.v;want=int(t/v.time_base)+(v.start_time or 0)
        try:
            self.src.seek(want,stream=v);self.frames=self.src.decode(v);self.current=self.next=next(self.frames,None)
            if self.current is None or self.current.pts is None or self.current.pts<=want or t<=0:return
        except (av.error.PermissionError,av.error.OSError):pass
        if not self.short():return
        self.src.close();self.src=S.opened(self.path);self.v=S.video(self.src);self.v.thread_type='AUTO';self.frames=self.src.decode(self.v);self.current=self.next=next(self.frames,None)
    def short(self):return 'gif' in self.src.format.name
    def __del__(self):
        if hasattr(self,'src'): self.src.close()

@lru_cache(12)
def audio_block(path,block):
    data=np.zeros((RATE*2,2),np.float32)
    with S.opened(path) as src:
        stream=S.sound(src);origin=S.zero(src,stream)
        if block: src.seek(int((block*2-.25+origin)/stream.time_base),stream=stream)
        conv=av.AudioResampler(format='fltp',layout='stereo',rate=RATE)
        def copy(frame):
            pos=round((frame.time-origin-block*2)*RATE)
            a=max(0,pos)
            b=min(len(data),pos+frame.samples)
            if b>a: data[a:b]=frame.to_ndarray().T[a-pos:b-pos]
        for frame in src.decode(stream):
            for out in conv.resample(frame): copy(out)
            if frame.time-origin>block*2+2.05: break
        for out in conv.resample(None): copy(out)
    return data

def envelope(c,x):
    return np.minimum(1,np.minimum(x/c['fadeIn'] if c['fadeIn'] else 1,
                                    (c['length']-x)/c['fadeOut'] if c['fadeOut'] else 1))

@lru_cache(16)
def typed(text,speed):
    import json
    from .mockup import sound
    return [(round(i*100/speed),pcm) for i,pcm in sound(json.loads(text),RATE)]
def keyboard(p,start,n,data):
    """Optional key sounds of animated code layers."""
    from .mockup import text_of
    for v in p.get('layers',[]):
        if v['kind']!='Code' or not v['enabled'] or not v['speed'] or not v['code']['typing']['sound']:continue
        base=samples(p,v['at']);skip=samples(p,v.get('offset',0));stop=samples(p,v['at']+v['length'])
        for i,pcm in typed(text_of(v['code']),v['speed']):
            if i<skip:continue
            i+=base-skip;a=max(start,i);b=min(start+n,i+len(pcm),stop)
            if b>a:data[a-start:b-start]+=pcm[a-i:b-i,None]*(p['master']/100)
def mix(p,start,n):
    from .synth import mix_into
    from .ducking import gain as lowered,lowers
    data=np.zeros((n,2),np.float32);duck=lowered(p,start,n)
    mix_into(data,p,start)
    if not p.get('solo'):
        from .sequences import project
        for layer in p.get('layers',[]):
            if layer['kind']!='Sequence' or not layer['enabled']:continue
            base=samples(p,layer['at']);a=max(start,base);b=min(start+n,samples(p,layer['at']+layer['length']))
            if b>a:data[a-start:b-start]+=mix(project(p,layer['sequence']),a-base,b-a)*(p['master']/100)
    if not p.get('solo'):keyboard(p,start,n,data)
    for c in p['clips']:
        m=p['media'][c['media']]
        track=c['track']
        if c.get('part')=='video' or not m['audio'] or track in p['mute']: continue
        if p.get('solo') and track not in p['solo']:continue
        base=samples(p,c['at'])
        a=max(start,base)
        b=min(start+n,samples(p,c['at']+c['length']))
        gain=p['master']*p['volumes'][track]/1e6
        pan=c['pan']/100
        levels=np.array([min(1,1-pan),min(1,1+pan)])*gain
        while a<b:
            block,i=divmod(a-base+samples(p,c['start']),2*RATE)
            count=min(b-a,2*RATE-i)
            x=(np.arange(count)+a-base)*rate(p)/RATE
            fadein=np.clip(x/c['fadeIn'],0,1) if c['fadeIn'] else 1
            fadeout=np.clip((c['length']-x)/c['fadeOut'],0,1) if c['fadeOut'] else 1
            if c.get('audio_in')=='power':fadein=np.sin(np.pi*.5*fadein)
            if c.get('audio_out')=='power':fadeout=np.sin(np.pi*.5*fadeout)
            env=np.broadcast_to(np.minimum(fadein,fadeout),(count,))[:,None]
            pans=c.get('keys',{}).get('pan')
            if pans:
                times=sorted(map(int,pans))
                moves=np.interp(x+c['start'],times,[pans[str(i)] for i in times])/100
                levels=np.stack([np.minimum(1,1-moves),np.minimum(1,1+moves)],axis=1)*gain
            points=c.get('keys',{}).get('gain')
            if points:
                times=sorted(map(int,points))
                env=env*np.interp(x+c['start'],times,[points[str(i)] for i in times])[:,None]
            else:env=env*c['gain']
            raw=retimed_pcm(m['path'],c,p,a-base,count) if c.get('timing') else block_for(m['path'],block,c,p)[i:i+count]
            data[a-start:a-start+count]+=raw*levels*env if duck is None or not lowers(p,track) else raw*levels*env*duck[a-start:a-start+count]
            a+=count
    return data

def animated(c,x):
    values={}
    for key,points in c.get('keys',{}).items():
        if points:
            values[key]=float(curve(points,c['start']+x,c.get('ease',{}).get(key)))
    return c|values

@lru_cache(256)
def by_windows(path):
    try:
        with S.opened(path) as f:return S.video(f).codec_context.name.endswith('_mf')
    except Exception:return False

class PreviewDecoder:
    def __init__(self,path,mode):
        self.path=path
        # On its own, the decoder of Windows is faster on the processor, because finished pictures need no way back from the card.
        self.modes=iter(([None] if by_windows(path) else ['cuda','d3d11va',None]) if mode=='Auto' else ([mode,None] if mode in ('cuda','d3d11va') else [None]))
        self.backend=None
        self.device=None
    def frame(self,t):
        while True:
            if self.backend is None:
                self.device=next(self.modes)
                try:self.backend=Decoder(self.path,self.device)
                except Exception:
                    if self.device is None:raise
                    continue
            try:
                frame=self.backend.frame(t)
                if self.device and not self.backend.windows and not self.backend.v.codec_context.is_hwaccel:raise ValueError('Hardware decoder inactive')
                return frame
            except Exception:
                if self.device is None:raise
                self.backend=None

def faded(im,alpha):
    if alpha>=1:return im
    mask=(im.getchannel('A') if im.mode=='RGBA' else Image.new('L',im.size,255)).point(lambda i:i*alpha)
    im=im.convert('RGBA') if im.mode!='RGBA' else im.copy()
    im.putalpha(mask);return im

class Render:
    def __init__(self):
        self.proxies={}
        self.device='CPU'
        self.configure('CPU')
        self.still=lru_cache(4)(open_still)
        still=self.still # No reference to self, so decoders close with the renderer.
        self.resized=lru_cache(8)(lambda path,w,h:still(path).resize((w,h),Image.Resampling.BICUBIC,reducing_gap=2))
        self.depth=0
        self.gpu=True;self.compositor='CPU';self.eager=False # eager: also use the GPU for simple layers.
        self.upscale=False # Exports may be larger than the project.
        self.art={} # Rasterized layers that do not change between frames.

    def configure(self,mode):
        if hasattr(self,'decoder'):self.decoder.cache_clear()
        self.preview_mode=mode
        self.device='CPU' if mode=='CPU' else 'Pending'
        # A slot separates simultaneous uses of one file, so they do not seek against each other.
        self.decoder=lru_cache(8)(lambda path,slot=0:Decoder(path) if mode=='CPU' else PreviewDecoder(path,mode))
    def close(self):
        self.decoder.cache_clear();g=getattr(gpu.local,'gpu',None)
        if g:g.ctx.makeCurrent(g.surface)
        self.art.clear();gpu.release()
    def picture(self,p,f,width=None,under=None,video=False):
        """One finished frame. With video, the GPU may return a started copy of video samples instead."""
        if not self.depth:self.used={}
        self.depth+=1
        try:return self.compose(p,f,width,under,video)
        finally:self.depth-=1
    def shot(self,p,c,x):
        """Upright size of the picture and a function that rasterizes it."""
        m=p['media'][c['media']];path=m['path']
        if m['kind']=='image':
            return self.still(path).size,lambda w,h,raw=False:self.resized(path,w,h)
        proxy=self.proxies.get(path)
        proxy=proxy if proxy and Path(proxy).is_file() else None
        slot=self.used.get(path,0);self.used[path]=slot+1
        decoder=self.decoder(proxy or path,slot)
        frame=decoder.frame(source(c,x)/rate(p))
        self.device=getattr(decoder,'device',None) or 'CPU'
        size=shown_size(frame,getattr(decoder,'backend',decoder).v)
        if proxy and m.get('width'):
            # Original-size framing must not depend on the proxy resolution.
            size=(m['width'],m['height'])
            if (size[0]>size[1])!=(frame.width>frame.height) and not turned(frame):size=size[::-1]
        return size,lambda w,h,raw=False:raster(frame,w,h,alpha=True) if m.get('alpha') and see_through(frame) else frame if raw=='frame' else raster(frame,w,h,raw)
    def direct(self,p,f,size):
        """Video samples of a frame that is only one untouched, full-frame clip. Nothing is composited then."""
        if any(v['enabled'] and v['at']<=f<v['at']+v['length'] for v in p.get('layers',[])) or p.get('burn',True) and any(c['at']<=f<c['stop'] for c in p.get('captions',[])):return None
        here=[c for c in p['clips'] if c['track'].startswith('V') and c['track'] not in p['mute'] and c['at']<=f<c['at']+c['length']]
        if len(here)!=1 or any(a<=f<b for _,a,b,*_ in spans(p)):return None
        c=here[0];m=p['media'][c['media']];x=f-c['at']
        if m['kind']!='video' or m.get('alpha') or any(c.get(k) for k in ('keys','grade','mask','rotation','blur')) or any(e['enabled'] for e in c.get('effects',[])) or any(c[k]!=100 for k in ('brightness','contrast','saturation','opacity')) or envelope(c,x)<1:return None
        self.used={};decoder=self.decoder(m['path'],0);frame=decoder.frame(source(c,x)/rate(p));self.device=getattr(decoder,'device',None) or 'CPU'
        w,h=shown_size(frame,getattr(decoder,'backend',decoder).v);place=Placement(p,c,w,h)
        if turned(frame) or place.rotation or (place.left,place.top,place.right,place.bottom)!=(0,0,1,1) or abs(place.width*place.sx-p['w'])>1 or abs(place.height*place.sy-p['h'])>1 or abs(place.px-place.ax*place.width*place.sx)>.5 or abs(place.py-place.ay*place.height*place.sy)>.5:return None
        out=frame.reformat(width=size[0],height=size[1],format='yuv420p',src_colorspace=matrix(frame),dst_colorspace=output_tags(*size)[0],dst_color_range=1);tag(out,*size)
        return out
    def draw(self,canvas,p,c,x,source_clip):
        """Prepare one clip and place it on the canvas. Both are Pic objects."""
        w,h=canvas.size;k=w/p['w'];g=canvas.g
        stack=[e for e in c.get('effects',[]) if e['enabled'] and e.get('params') is not None and e['name'] in LAYER]
        (fw,fh),fetch=self.shot(p,c,x)
        place=Placement(p,c,fw,fh)
        tw,th=place.width*place.sx*k,place.height*place.sy*k
        if tw<.5 or th<.5:return
        # Projects from 0.1.3 and earlier rotate before effects and masks. Keep their look.
        legacy=not c.get('xform') and not stack;keys=source_clip.get('keys',{})
        exact=legacy and bool(source_clip['rotation'] or keys.get('rotation') or c.get('effects'))
        moving=any(keys.get(name) for name in GEOMETRY) and not exact
        if not moving:tw,th=max(1,round(tw)),max(1,round(th))
        limit=lambda full,native,size:max(1,min(math.ceil(full),round(max(size,min(native,4*size)))))
        bw,bh=(tw,th) if exact else (limit(tw,fw,w),limit(th,fh,h))
        if moving:
            # A stepped working size lets animated stills reuse their cached resize.
            bw,bh=[max(1,math.ceil(n/128)*128) for n in (bw,bh)]
        im=fetch(bw,bh,'frame' if g and p['media'][c['media']]['kind']=='video' else bool(g));small=None
        if g and isinstance(im,av.VideoFrame):
            source_frame=im;weights={5:(.299,.587,.114),1:(.2126,.7152,.0722)}.get(int(matrix(im)));t=None if turned(im) or not weights else g.video(im,bw,bh,weights)
            if t:small=lambda:source_frame.reformat(width=max(2,source_frame.width//8),height=max(2,source_frame.height//8),format='rgb24',src_colorspace=matrix(source_frame)).to_image();im=Pic.on(t,g)
            else:im=raster(im,bw,bh,True)
        box=(min(bw-1,round(place.left*bw)),min(bh-1,round(place.top*bh)),max(1,round(place.right*bw)),max(1,round(place.bottom*bh)))
        box=(*box[:2],max(box[0]+1,box[2]),max(box[1]+1,box[3]))
        pic=im if isinstance(im,Pic) else Pic(im,g) if isinstance(im,Image.Image) else Pic(None,g,im)
        if box!=(0,0,bw,bh):
            if g:pic.set(g.run('cut',pic.tex(),(box[2]-box[0],box[3]-box[1]),gpu.RGBA8,a=box[:2]))
            else:pic.cpu(lambda im:im.crop(box))
        if g and any(c[key]!=100 for key in ('brightness','contrast','saturation')):
            small=small() if small else pic.im.convert('RGB').reduce(max(1,min(pic.size)//90)) if pic.im else pic.g.read(pic.t).reduce(max(1,min(pic.size)//90)) if pic.frame is None else Image.fromarray(np.ascontiguousarray(np.frombuffer(pic.frame.planes[0],np.uint8).reshape(-1,pic.frame.planes[0].line_size)[:pic.frame.height:8,:pic.frame.width*3].reshape(-1,pic.frame.width,3)[:,::8]))
            small=ImageEnhance.Brightness(small).enhance(c['brightness']/100).convert('L')
            pic.pass_('adjust',a=(c['brightness']/100,c['contrast']/100,c['saturation']/100,int(np.asarray(small).mean()+.5)/255))
        elif not g:
            for key,cls in [('brightness',ImageEnhance.Brightness),('contrast',ImageEnhance.Contrast),('saturation',ImageEnhance.Color)]:
                if c[key]!=100:pic.cpu(lambda im:cls(im).enhance(c[key]/100))
        sigma=c['blur']*k*bw/tw
        if sigma:pic.set(g.blur(pic.tex(),sigma)) if g else pic.cpu(lambda im:im.filter(ImageFilter.GaussianBlur(sigma)))
        if legacy and c['rotation']:pic.cpu(lambda im:im.convert('RGBA').rotate(-c['rotation'],expand=True,resample=Image.Resampling.BILINEAR))
        if c.get('grade'):pic.cpu(lambda im:grade(im,c['grade']))
        apply_to(pic,c,x,w*bw/tw)
        if c.get('mask'):pic.cpu(lambda im:masked(im,c['mask']))
        alpha=c['opacity']*.01*envelope(c,x)
        if legacy and (c['rotation'] or pic.size!=(box[2]-box[0],box[3]-box[1])):
            self.put(canvas,pic,(w-pic.size[0])//2,(h-pic.size[1])//2,alpha);pic.free();return
        if stack:
            blur=next((e for e in stack if e['name']=='Motion blur'),None);spots=[place]
            if blur:
                v,mix=values(blur,x+c['start']);n=round(v['samples'])
                if mix and v['shutter'] and any(keys.get(name) for name in GEOMETRY):
                    spots=[Placement(p,animated(source_clip,x+((i+.5)/n-.5)*v['shutter']/360*mix),fw,fh) for i in range(n)]
            layer=self.gather(canvas,pic,spots,k,box,bw,bh,alpha,moving)
            for e in stack:
                if e['name']=='Drop shadow':shadow(layer,e,x+c['start'],w)
            self.over(canvas,layer)
        else:self.spot(canvas,pic,place,k,box,bw,bh,alpha,moving)
        pic.free()
    def put(self,canvas,pic,left,top,alpha=1):
        """Paste without resampling."""
        if canvas.g and (canvas.im is None or pic.im is None):
            g=canvas.g;cw,ch=pic.size
            layer=g.run('place',pic.tex(),canvas.size,a=(left,top,1,0),b=(0,0,cw,ch),c=(0,0,1,1),d=(alpha,))
            self.over(canvas,Pic.on(layer,g));return
        im=faded(pic.pil(),alpha);canvas.im.paste(im,(left,top),im if im.mode=='RGBA' else None);canvas.set(canvas.im)
    def over(self,canvas,layer):
        g=canvas.g
        if g:
            canvas.set(g.run('over',layer.tex(),canvas.size,aux=canvas.tex()));layer.free()
        else:canvas.im.paste(layer.im,(0,0),layer.im)
    def gather(self,canvas,pic,spots,k,box,bw,bh,alpha,moving):
        """Place on an empty layer. Several spots are averaged into motion blur."""
        g=canvas.g;w,h=canvas.size;total=None
        for i,place in enumerate(spots):
            if g:one=g.run('place',pic.tex(),(w,h),**self.where(place,k,box,bw,bh,pic.size,alpha,moving or len(spots)>1))
            else:
                one=Pic(Image.new('RGBA',(w,h)));self.spot(one,pic,place,k,box,bw,bh,alpha,moving or len(spots)>1);one=one.im
            if len(spots)==1:return Pic.on(one,g) if g else Pic(one)
            if g:
                following=g.run('gather' if total else 'start',one,(w,h),aux=total,a=(1/len(spots),));g.give(total,one);total=following
            else:
                v=np.asarray(one,np.float32)/255;v=np.dstack([v[:,:,:3]*v[:,:,3:],v[:,:,3]]);total=v if total is None else total+v
        if g:
            out=g.run('straight',total,(w,h));g.give(total);return Pic.on(out,g)
        total/=len(spots);a=total[:,:,3:]
        return Pic(Image.fromarray((np.dstack([total[:,:,:3]/np.maximum(a,1e-6),a])*255+.5).clip(0,255).astype(np.uint8)))
    def where(self,place,k,box,bw,bh,size,alpha,moving):
        """Shader values for a placement."""
        tw,th=place.width*place.sx*k,place.height*place.sy*k
        if not moving:tw,th=max(1,round(tw)),max(1,round(th))
        cw,ch=size;ox,oy=place.px*k,place.py*k
        if not moving and not place.rotation%360:
            left,top=ox-place.ax*tw+box[0]*tw/bw,oy-place.ay*th+box[1]*th/bh
            ox+=math.floor(left+1e-6)-left;oy+=math.floor(top+1e-6)-top
        return dict(a=(ox,oy,place.cos,place.sin),b=((place.ax*bw-box[0])/cw,(place.ay*bh-box[1])/ch,cw*tw/bw,ch*th/bh),c=(0,0,1,1),d=(alpha,))
    def spot(self,canvas,pic,place,k,box,bw,bh,alpha,moving):
        if canvas.g:
            layer=canvas.g.run('place',pic.tex(),canvas.size,**self.where(place,k,box,bw,bh,pic.size,alpha,moving))
            self.over(canvas,Pic.on(layer,canvas.g));return
        w,h=canvas.size;out=canvas.im;im=faded(pic.pil(),alpha)
        tw,th=place.width*place.sx*k,place.height*place.sy*k
        if not moving:tw,th=max(1,round(tw)),max(1,round(th))
        def paste(im,at):
            if out.mode=='RGBA':out.alpha_composite(im.convert('RGBA'),(max(0,at[0]),max(0,at[1])),(max(0,-at[0]),max(0,-at[1])))
            else:out.paste(im,at,im if im.mode=='RGBA' else None)
        if place.rotation%360:
            self.turn(paste,(w,h),im,place,k,box,bw,bh);return
        left=place.px*k-place.ax*tw+box[0]*tw/bw;top=place.py*k-place.ay*th+box[1]*th/bh
        if not moving and (bw,bh)==(tw,th):
            paste(im,(math.floor(left+1e-6),math.floor(top+1e-6)));return
        # Fractional sizes and positions are resampled directly so slow moves stay smooth.
        zx,zy=tw/bw,th/bh
        x0,y0=max(0,round(left)),max(0,round(top))
        x1,y1=min(w,round(left+im.width*zx)),min(h,round(top+im.height*zy))
        if x1<=x0 or y1<=y0:return
        region=(max(0,(x0-left)/zx),max(0,(y0-top)/zy),min(im.width,(x1-left)/zx),min(im.height,(y1-top)/zy))
        if region[2]-region[0]<1e-3 or region[3]-region[1]<1e-3:return
        paste(im.resize((x1-x0,y1-y0),Image.Resampling.BILINEAR,box=region),(x0,y0))
    def turn(self,paste,size,im,place,k,box,bw,bh):
        """Rotate about the anchor with antialiased edges."""
        corners=place.corners()
        x0,y0=[max(0,math.floor(min(q[i] for q in corners)*k)-1) for i in (0,1)]
        x1,y1=[min(n,math.ceil(max(q[i] for q in corners)*k)+1) for i,n in enumerate(size)]
        if x1<=x0 or y1<=y0:return
        im=ImageOps.expand(im.convert('RGBA'),1,(0,0,0,0)).convert('RGBa')
        ux,uy=bw/(place.width*place.sx*k),bh/(place.height*place.sy*k)
        dx,dy=x0-place.px*k,y0-place.py*k
        cx,cy=place.ax*bw-box[0]+1,place.ay*bh-box[1]+1
        cos,sin=place.cos,place.sin
        data=(cos*ux,sin*ux,cx+(cos*dx+sin*dy)*ux,-sin*uy,cos*uy,cy+(cos*dy-sin*dx)*uy)
        paste(im.transform((x1-x0,y1-y0),Image.Transform.AFFINE,data,Image.Resampling.BILINEAR).convert('RGBA'),(x0,y0))
    def costly(self,p,f):
        """The GPU pays off only when a frame needs more than decoding and pasting."""
        for c in p['clips']:
            if not c['track'].startswith('V') or not c['at']<=f<c['at']+c['length']:continue
            if c['blur'] or c['rotation'] or any(c[k]!=100 for k in ('brightness','contrast','saturation')) or any(v for key,v in c.get('keys',{}).items() if key in ALL and key!='opacity'):return True
            if any(e['enabled'] and (e.get('params') is not None or e['name'] in ('Gaussian blur','Custom shader') or e['name'] in OLD) for e in c.get('effects',[])):return True
        if self.eager and any(a<=f<b and on_card(cfg) for _,a,b,_,_,cfg in spans(p)):return True
        return any(v['enabled'] and v['at']<=f<v['at']+v['length'] and (self.eager or v['kind'] in ('Glass panel','Bubble','Camera','Adjustment','Gradient','Particles','Code','Shader','2D Graphic') or any(v.get(n) or v['keys'].get(n) for n in ('rotation','rx','ry','shadow','glow'))) for v in p.get('layers',[]))
    def compose(self,p,f,width=None,under=None,video=False):
        shaders.clock.rate=rate(p)
        g=gpu.current() if self.gpu and self.costly(p,f) else None
        if g:
            slots=dict(self.used)
            try:
                g.ctx.makeCurrent(g.surface);canvas=self.layers(p,f,width,under,g);self.compositor=g.name
                if video and canvas.t is not None:out=Started(g,g.nv12(canvas.t,is_hd(*canvas.size)));canvas.free();return out
                out=canvas.pil('RGB');canvas.free();return out
            except (RuntimeError,TypeError) as exc:
                gpu.fail(exc);self.used=slots
        self.compositor='CPU'
        return self.layers(p,f,width,under,None).pil('RGB')
    def layers(self,p,f,width,under,g):
        w=width or p['w']
        if not self.upscale:w=min(w,p['w'])
        h=round(w*p['h']/p['w'])
        if isinstance(under,Pic):canvas=Pic.on(g.run('copy',under.tex(),(w,h)),g)
        else:canvas=Pic(under.copy() if under is not None else Image.new('RGB',(w,h)),g) if under is not None or not g else Pic.on(g.run('flat',None,(w,h),a=(0,0,0,1)),g)
        blends={t:(a,b,l,r,cfg) for t,a,b,l,r,cfg in spans(p) if a<=f<b}
        for track in reversed(tracks(p)):
            if track.startswith('A'):continue
            if track in p['mute']: continue
            if track in blends:
                a,b,l,r,cfg=blends[track]
                card=canvas.g is not None and on_card(cfg)
                def shot(c):
                    item=dict(c)
                    item.pop('transition',None)
                    if f<c['at']:
                        item['start']-=c['at']-f
                        item['at']=f
                    item['length']=max(item['length'],f-item['at']+1)
                    if cfg.get('hold') and p['media'][c['media']]['kind']!='image': # Repeat the edge frame where the source ends.
                        item['start']=min(max(0,item['start']),p['media'][c['media']]['frames']-1-(f-item['at']))
                    q=dict(p,clips=[item],captions=[],layers=[]);return self.layers(q,f,w,canvas,g) if card else self.picture(q,f,w,canvas.pil('RGB'))
                if card:
                    one,two=shot(l),shot(r);canvas.set(combine_gpu(g,one,two,(f-a)/(b-a-1),cfg));one.free();two.free();continue
                canvas.set(combine(shot(l),shot(r),(f-a)/(b-a-1),cfg))
                continue
            for c in p['clips']:
                x=f-c['at']
                if c['track']!=track or not 0<=x<c['length']: continue
                self.draw(canvas,p,animated(c,x),x,c)
        from .art import composite
        if under is None:composite(canvas,p,f,self)
        from .captions import paint,overlay
        if canvas.g and canvas.im is None:
            key,draw=overlay((w,h),p,f)
            if key:
                pic=self.art.get(key)
                if pic is None:
                    from .art import keep
                    im=draw();box=im.getbbox() if im else None
                    if box:pic=Pic.on(g.run('plus',g.upload(im.crop(box)),(box[2]-box[0],box[3]-box[1])),g);pic.spot=box
                    if pic:keep(self.art,key,pic)
                if pic:x,y=pic.spot[:2];g.run('lay',pic.t,(w,h),onto=canvas.t,a=(1,0,-x),b=(0,1,-y),c=(0,0,1),d=(1,))
        else:paint(canvas.set(canvas.pil('RGB')).im,p,f)
        return canvas

class Started:
    """A finished GPU frame on its way to memory."""
    def __init__(self,g,item):self.g=g;self.item=item
    def frame(self,size):
        self.g.ctx.makeCurrent(self.g.surface);frame=self.g.finish(self.item);tag(frame,*size);return frame

def export(*args,**kw):
    from .exporting import export
    return export(*args,**kw)
