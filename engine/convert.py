"""Convert a copy of a file that cannot be read here, with an FFmpeg program the person already has.

HoshiFrame Studio includes no such program and downloads none. Nothing starts before a person agrees. A short piece is
converted and checked first, then the whole file, and the result is compared with the original. The original is only read."""
import json,os,re,shutil,subprocess,threading
from pathlib import Path
from .resources import heavy,low_priority,Cancelled

HIDDEN=dict(creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.DEVNULL)
KINDS={'lossless':('Lossless (FFV1)','.mkv','Keeps every pixel, also 10 bit and 4:4:4. Very large files.'),
    'h264':('H.264, high quality','.mp4','Much smaller. Encodes again in 8 bit and 4:2:0, so fine color detail of a 10 bit or 4:4:4 original gets lost.')}
def program(chosen=None):
    """The ffmpeg.exe of the person: the chosen one, or the one on the PATH. Never one from the folder of a media file."""
    f=chosen or shutil.which('ffmpeg',path=os.pathsep.join(p for p in os.environ.get('PATH','').split(os.pathsep) if p and Path(p).is_absolute()))
    return str(Path(f).resolve()) if f and Path(f).is_file() and Path(f).suffix.lower()=='.exe' else None
def encoders(exe):
    out=subprocess.run([exe,'-hide_banner','-encoders'],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=30,**HIDDEN).stdout
    return set(re.findall(r'^ [VA][\w.]{5} (\S+)',out,re.M))
def command(exe,src,dest,kind,have,first=None):
    """Time stamps are kept as they are, so a varying frame rate stays in step with the sound."""
    from .formats import codec_of
    from . import streams as S
    with S.opened(src) as f:sounds=[codec_of(s) for s in S.sounds(f)];v=S.video(f);place=S.videos(f).index(v) if v else 0;index=v.index if v else None
    keep={'aac','mp3','ac3','opus'} if kind=='h264' else {'aac','mp3','ac3','opus','flac','vorbis','pcm_s16le','pcm_s24le'}
    if kind=='lossless':picture=['-c:v','ffv1','-level','3','-g','1','-slices','12','-slicecrc','1'];need='ffv1'
    else:
        need=next((e for e in ('libx264','h264_mf','libopenh264') if e in have),None)
        picture={'libx264':['-c:v','libx264','-preset','medium','-crf','14'],'h264_mf':['-c:v','h264_mf','-rate_control','quality','-quality','95'],'libopenh264':['-c:v','libopenh264','-b:v','60M']}.get(need,[])+['-pix_fmt','yuv420p']
    if not need or need not in have:raise ValueError('This FFmpeg has no encoder for it. Choose the other kind, or another FFmpeg.')
    sound=[]
    for i,name in enumerate(sounds):sound+=[f'-c:a:{i}','copy'] if name in keep else [f'-c:a:{i}','flac'] if kind=='lossless' else [f'-c:a:{i}','aac',f'-b:a:{i}','320k']
    return [exe,'-hide_banner','-nostdin','-loglevel','error','-protocol_whitelist','file,pipe','-progress','pipe:1','-i','file:'+str(src),*(['-map',f'0:{index}'] if v else []),'-map','0:a?','-sn','-dn','-fps_mode:v','passthrough',*(['-t',str(first)] if first else []),*picture,*sound,*(['-movflags','+faststart'] if kind=='h264' else []),'-n','file:'+str(dest)]
def run(line,cancel,tick=lambda s:None):
    p=subprocess.Popen(line,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',errors='replace',**(HIDDEN|dict(creationflags=HIDDEN['creationflags']|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))))
    said=[];reader=threading.Thread(target=lambda:said.extend(p.stderr.readlines()[-20:]),daemon=True);reader.start()
    watcher=threading.Event()
    def watch():
        while not watcher.wait(.2):
            if cancel is not None and cancel.is_set():p.kill();return
    guard=threading.Thread(target=watch,daemon=True);guard.start()
    try:
        for row in p.stdout:
            if row.startswith('out_time_us=') and row[12:].strip().isdigit():tick(int(row[12:])/1e6)
        p.wait()
    finally:
        watcher.set()
        if p.poll() is None:p.kill();p.wait()
    reader.join(5)
    if cancel is not None and cancel.is_set():raise Cancelled('Conversion')
    if p.returncode:raise ValueError('FFmpeg could not convert this file. '+re.sub(r'file:\S+|[A-Za-z]:\\[^\s:]+','the file',' '.join(said))[-300:].strip())
def check(src,dest,short=None):
    """The copy must open here, with the size, length and number of sound tracks of the original."""
    from . import streams as S
    from .media import probe,Decoder
    m=probe(dest,100)
    with S.opened(src) as a,S.opened(dest) as b:
        v,w=S.video(a),S.video(b)
        if bool(v)!=bool(w) or len(S.sounds(a))!=len(S.sounds(b)):raise ValueError('The converted copy has other streams than the original.')
        if v:
            old=getattr(v.codec_context,'width',None),getattr(v.codec_context,'height',None)
            new=w.codec_context.width,w.codec_context.height
            if all(old) and old!=new:raise ValueError('The converted copy has another size than the original.')
        want=S.length(a,v or S.sound(a))
    got=m['frames']/100
    if short is None and abs(got-want)>max(.25,want*.002):raise ValueError(f'The converted copy is {got:.2f} s long, the original {want:.2f} s.')
    if v:d=Decoder(str(dest));d.frame(0);d.frame(max(0,got/2));d.frame(max(0,got-.2))
    return dict(seconds=got,width=m.get('width'),height=m.get('height'),sounds=m.get('sounds',int(m['audio'])))
def make(src,dest,kind,exe,cancel=None,progress=lambda n:None):
    """Sample, check, convert, check. Returns what was made."""
    from . import streams as S
    if kind not in KINDS:raise ValueError('Kind is '+' or '.join(KINDS)+'.')
    src,dest=Path(src),Path(dest)
    if dest.exists():raise ValueError('Choose an unused filename.')
    have=encoders(exe)
    with S.opened(src) as f:total=S.length(f,S.video(f) or S.sound(f))
    sample=dest.with_name(dest.stem+'.sample'+dest.suffix);part=dest.with_name(dest.stem+'.part'+dest.suffix)
    for f in (sample,part):
        if f.exists():raise ValueError('Another conversion of this file is running.')
    try:
        with heavy('Converting',cancel):
            if total>12:
                run(command(exe,src,sample,kind,have,2),cancel);check(src,sample,True)
                # A short piece tells how large the result gets, before the drive is full.
                size=sample.stat().st_size/2*total;room=shutil.disk_usage(dest.parent).free
                if size*1.3+(1<<30)>room:raise ValueError(f'The copy needs about {size/2**30:.1f} GB. There is not enough free space on that drive.')
            progress(3);run(command(exe,src,part,kind,have),cancel,lambda s:progress(min(97,3+round(94*s/max(.1,total)))))
            result=check(src,part);os.rename(part,dest);return result|dict(path=str(dest),kind=kind,bytes=dest.stat().st_size)
    except Cancelled:return None
    finally:
        for f in (sample,part):f.unlink(missing_ok=True)
