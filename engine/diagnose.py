"""What a media file contains, what of it can be used here, and the ways on when something cannot.

facts() opens the file and really decodes the first picture and the first sound. text() is a report to share:
it holds no folder, file name, user name or computer name."""
import os,platform
from pathlib import Path
import av
from . import streams as S
from .formats import NAMES,codec_of,tag_of,unreadable,undecodable,unfinished,windows_video
from .version import VERSION

ROTATE={0:0}
WAYS=dict(convert='Convert a copy with an FFmpeg program of your own. The original stays as it is.',
    sound='Import only the sound, if that is all you need.',
    extension='Install “HEVC Video Extensions” from the Microsoft Store and import the file again.',
    record='Record in H.264 with the color format NV12, or in AV1. OBS: Settings → Output and Settings → Advanced.',
    remux='Repair the recording with the program that made it. OBS: File → Remux Recordings.',
    again='Copy or download the file again. It may be incomplete.')
def name_of(code):return NAMES.get(code,(code or 'unknown').upper())
def number(v,digits=3):return None if not v else round(float(v),digits)
def video_facts(src,v,path):
    c=v.codec_context;out=dict(codec=codec_of(v),name=name_of(codec_of(v)),profile=str(getattr(c,'profile',None) or '') or None,width=getattr(c,'width',None),height=getattr(c,'height',None),average_rate=number(v.average_rate),nominal_rate=number(v.guessed_rate),seconds=number(v.duration*v.time_base) if v.duration else None)
    out['variable_rate']=S.variable(v);out['decoder']=None;out['status']='failed'
    if c is None:code=tag_of(path,v.index);return out|dict(codec=code,name=name_of(code),problem=unreadable(v,path))
    try:frame=next(src.decode(v),None)
    except av.error.DecoderNotFoundError:return out|dict(problem=unreadable(v,path))
    except (av.error.FFmpegError,ValueError,OSError) as exc:return out|dict(problem=undecodable(v,path,exc))
    if frame is None:return out|dict(problem=undecodable(v,path))
    own=c.name.endswith('_mf')
    out|=dict(status='ready',width=frame.width,height=frame.height,pixel_format=frame.format.name,decoder='Windows Media Foundation' if own else 'included ('+c.name+')',hardware='The decoder of Windows may use the graphics card' if own else 'CUDA or D3D11 when chosen and supported, otherwise the processor',full_range=int(frame.color_range)==2)
    turn=int(getattr(frame,'rotation',0) or 0)
    if turn%360:out['rotation']=turn%360
    return out
def sound_facts(path,i):
    with S.opened(path) as src:
        s=S.sounds(src)[i];c=s.codec_context;out=dict(track=i+1,codec=codec_of(s),name=name_of(codec_of(s)),sample_rate=getattr(c,'sample_rate',None),channels=getattr(c,'channels',None),title=(s.metadata.get('title') or s.metadata.get('handler_name') or '')[:60] or None,status='failed')
        if c is None:code=tag_of(path,s.index);return out|dict(codec=code,name=name_of(code),problem=unreadable(s,path))
        try:ok=next(src.decode(s),None) is not None
        except (av.error.FFmpegError,ValueError,OSError):ok=False
        return out|(dict(status='ready',decoder='Windows Media Foundation' if c.name.endswith('_mf') else 'included ('+c.name+')') if ok else dict(problem=undecodable(s,path)))
def facts(path):
    """Everything about one file. A problem is a value here, never an exception."""
    path=Path(path);out=dict(file=path.name,bytes=None,container=None,video=None,audio=[],video_streams=0,audio_streams=0,seconds=None,warnings=[],usable='nothing',ways=[])
    try:out['bytes']=path.stat().st_size
    except OSError:return out|dict(problem='The file was not found.',code='missing')
    if path.suffix.lower() in ('.png','.jpg','.jpeg','.bmp','.webp'):
        from PIL import Image
        try:
            with Image.open(path) as im:return out|dict(container=im.format,usable='picture',video=dict(codec=im.format.lower(),name=im.format,width=im.width,height=im.height,pixel_format=im.mode,status='ready',decoder='Pillow'))
        except OSError:return out|dict(problem='The picture is damaged.',code='damaged',ways=['again'])
    try:
        with S.opened(path) as src:
            out|=dict(container=src.format.name,seconds=number(src.duration/av.time_base) if src.duration else None,video_streams=len(S.videos(src)),audio_streams=len(S.sounds(src)))
            v=S.video(src);out['video']=video_facts(src,v,path) if v else None
            if v and S.sounds(src):
                gap=S.zero(src)-float((S.sounds(src)[0].start_time or 0)*S.sounds(src)[0].time_base)
                if abs(gap)>.0005:out['sound_starts_before_picture_ms']=round(gap*1000,1)
    except (av.error.FFmpegError,OSError,ValueError):
        cut=unfinished(path);return out|dict(problem=cut or 'This file is damaged, or it is not a video or sound file.',code='unfinished' if cut else 'damaged',ways=['remux'] if cut else ['again'])
    for i in range(min(out['audio_streams'],16)):
        try:out['audio'].append(sound_facts(path,i))
        except (av.error.FFmpegError,OSError,ValueError):out['audio'].append(dict(track=i+1,status='failed',problem='This sound track cannot be read.'))
    v=out['video'];picture=bool(v and v['status']=='ready');sound=bool(out['audio'] and out['audio'][0]['status']=='ready')
    out['usable']='picture and sound' if picture and sound else 'picture' if picture else 'only the sound' if sound else 'nothing'
    if v and not picture:
        out|=dict(problem=v['problem'],code='unsupported_video');hevc=v['codec']=='hevc'
        out['ways']=(['extension'] if hevc and windows_video() else [])+['convert']+(['sound'] if sound else [])+(['record'] if v['codec'] in ('h264','hevc') else [])
    elif not v and not sound:out|=dict(problem=out['audio'][0]['problem'] if out['audio'] else 'No playable video or sound was found in this file.',code='unsupported_audio' if out['audio'] else 'empty',ways=['convert'] if out['audio'] else ['again'])
    if picture and out['audio'] and not sound:out['warnings'].append('The picture is used without sound. '+out['audio'][0].get('problem',''));out['ways']=['convert']
    if picture and v['variable_rate']:out['warnings'].append('The frame rate varies. Pictures are placed by their time stamps, so the sound stays in step.')
    if len(out['audio'])>1:out['warnings'].append(f"The file has {len(out['audio'])} sound tracks. A clip plays the first one. The others can be added as sounds of their own.")
    if out['seconds'] is None:out['warnings'].append('The file holds no length, as after a recording that was interrupted. The length was counted.')
    return out
def text(d):
    """A report to share. Names of files and tracks are left out."""
    v=d['video'] or {};rows=[('HoshiFrame Studio',VERSION),('Windows',platform.version()),('FFmpeg',av.ffmpeg_version_info if hasattr(av,'ffmpeg_version_info') else av.__version__),('File type',Path(d['file']).suffix.lower()),('Size',f"{d['bytes']/1e6:.1f} MB" if d['bytes'] else 'unknown'),('Container',d['container'] or 'not readable'),('Length',f"{d['seconds']} s" if d['seconds'] else 'not stored'),('Streams',f"{d['video_streams']} video, {d['audio_streams']} sound"),('Usable',d['usable'])]
    if v:
        rows+=[('Video',v['name']+(', '+v['profile'] if v.get('profile') else '')),('Resolution',f"{v.get('width')} × {v.get('height')}"),('Frame rate',f"{v.get('average_rate')} average, {v.get('nominal_rate')} nominal"+(', variable' if v.get('variable_rate') else '')),('Pixel format',v.get('pixel_format') or 'unknown'),('Video decoder',v.get('decoder') or 'none'),('Hardware',v.get('hardware') or '–'),('Video status',v['status'])]
        if v.get('rotation'):rows.append(('Rotation',f"{v['rotation']}°"))
    for a in d['audio']:rows.append((f"Sound {a['track']}",f"{a.get('name','unknown')}, {a.get('sample_rate')} Hz, {a.get('channels')} channels, {a['status']}"))
    if d.get('problem'):rows.append(('Problem',d['problem']))
    rows+=[('Note',w) for w in d['warnings']]+[('Way on',WAYS[w]) for w in d['ways']]
    return '\n'.join(f'{a}: {b}' for a,b in rows)
