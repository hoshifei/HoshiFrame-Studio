"""Linked renders, for example from Blender. The render stays where it is. HoshiFrame keeps numbered copies beside the project:
a rendered video is copied, and a picture sequence becomes one lossless file that keeps its transparency.
An optional small data file with frame rate, first frame and event markers is read as data only. Nothing from a render folder is ever executed."""
import hashlib,json,os,re,shutil
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import av
import numpy as np
from PIL import Image
from .resources import heavy,breathe,low_priority,Cancelled

PICTURES={'.png','.jpg','.jpeg','.webp','.bmp'};VIDEOS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'};NUMBERED=re.compile(r'^(.*?)(\d+)$');LONGEST=20000
def sequence(path):
    """Numbered pictures that belong together with this one, as {number: path}."""
    path=Path(path);m=NUMBERED.match(path.stem)
    if not m:raise ValueError('The picture name needs a frame number, such as shot_0001.png.')
    out={}
    for f in path.parent.iterdir():
        n=NUMBERED.match(f.stem)
        if n and n[1]==m[1] and f.suffix.lower()==path.suffix.lower() and not f.is_symlink() and f.is_file():
            if len(n[2])>10:raise ValueError('Frame number is too large.')
            index=int(n[2])
            if index in out:raise ValueError('Ambiguous frame number.')
            out[index]=f
    if out and max(out)-min(out)>=LONGEST:raise ValueError('Sequence span is too large.')
    if len(out)>LONGEST:raise ValueError(f'A linked sequence has at most {LONGEST} pictures.')
    return out
def find(path):
    """What a chosen file or folder means: ('video', file) or ('sequence', {number: file})."""
    path=Path(path)
    if path.is_dir():
        groups={}
        for f in path.iterdir():
            n=NUMBERED.match(f.stem)
            if f.suffix.lower() in PICTURES and n and not f.is_symlink() and f.is_file():groups.setdefault((n[1],f.suffix.lower()),[]).append(f)
        if groups:return 'sequence',sequence(max(groups.values(),key=len)[0])
        films=[f for f in path.iterdir() if f.suffix.lower() in VIDEOS and not f.is_symlink() and f.is_file()]
        if len(films)==1:return 'video',films[0]
        raise ValueError('This folder has no numbered pictures'+(' and more than one video. Choose the video itself.' if films else '.'))
    if not path.is_file():raise ValueError('The render is not there: '+path.name)
    if path.suffix.lower() in VIDEOS:return 'video',path
    if path.suffix.lower() in PICTURES:return 'sequence',sequence(path)
    raise ValueError('Link a video or numbered PNG, JPEG, WebP or BMP pictures.')
def files(found):return sorted(found[1].values()) if found[0]=='sequence' else [found[1]]
def identity(path):
    found=find(path)
    if found[0]=='video':return os.path.normcase(str(found[1].resolve()))
    shots=found[1]
    if not shots or max(shots)-min(shots)>=LONGEST:raise ValueError('Invalid sequence span.')
    first=shots[min(shots)].resolve()
    return os.path.normcase(str(first.parent/(NUMBERED.match(first.stem)[1]+'*'+first.suffix)))
def matches(v,target):
    if v.get('identity'):return v['identity']==target
    try:return identity(v['path'])==target
    except (ValueError,OSError):return False
def stamp(path):
    """Changes when a file of the render changes."""
    h=hashlib.sha256()
    for f in files(find(path)):
        s=f.stat();h.update(f'{f.name}|{s.st_size}|{s.st_mtime_ns}\n'.encode())
    return h.hexdigest()[:24]
def notes(path):
    """The data file beside a render. Every value is checked, unknown ones are ignored."""
    path=Path(path);folder=path if path.is_dir() else path.parent;f=folder/'hoshi-link.json'
    if f.is_symlink() or not f.is_file():return {}
    if f.stat().st_size>1_000_000:raise ValueError('hoshi-link.json is too large.')
    try:v=json.loads(f.read_text('utf8'))
    except ValueError:raise ValueError('hoshi-link.json cannot be read.') from None
    if not isinstance(v,dict) or v.get('format')!='hoshi-link':raise ValueError('hoshi-link.json has an unknown format.')
    out={};number=lambda x,a,b:type(x) in (int,float) and a<=x<=b
    if number(v.get('fps'),1,240):out['fps']=float(v['fps'])
    if type(v.get('start'))==int and abs(v['start'])<10**7:out['start']=v['start']
    if isinstance(v.get('source'),str):out['source']=v['source'][:300]
    out['markers']=[dict(frame=m['frame'],name=str(m.get('name',''))[:80]) for m in v.get('markers',[])[:500] if isinstance(m,dict) and type(m.get('frame'))==int] if isinstance(v.get('markers',[]),list) else []
    return out
def see(path):
    with Image.open(path) as im:return 'A' in im.getbands() or 'transparency' in im.info
def gaps(found):
    if found[0]!='sequence':return []
    k=found[1];return [n for n in range(min(k),max(k)+1) if n not in k]
def next_path(folder,name):
    base=re.sub(r'[^\w \-]+','_',name).strip(' _') or 'Render';taken=[int(m[1]) for f in Path(folder).glob(base+' v*') if (m:=re.fullmatch(re.escape(base)+r' v(\d+)',f.stem))];return base,max(taken,default=0)+1

def rest(cancel):
    breathe(cancel)
    if cancel is not None and cancel.is_set():raise Cancelled('Linked render')
def take(path,project_fps,folder,fps=None,name=None,cancel=None,progress=lambda n:None):
    """Copy the current state of a render as the next version. Returns a library entry."""
    from .media import probe
    found=find(path);before=stamp(path);info=notes(path);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    base,version=next_path(folder,name or (files(found)[0].stem.rstrip('0123456789').rstrip('_-. ') if found[0]=='sequence' else found[1].stem) or Path(path).parent.name)
    if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():raise ValueError('Choose a local project folder.')
    size=sum(f.stat().st_size for f in files(found));room=shutil.disk_usage(folder).free
    if room<size*4+1_000_000_000:raise ValueError('There is not enough free storage for a copy of this render.')
    dest=folder/f'{base} v{version:03}{found[1].suffix.lower() if found[0]=="video" else ".mkv"}';part=dest.with_name(dest.stem+'.'+os.urandom(8).hex()+'.part'+dest.suffix);missing=gaps(found);fps=float(fps or info.get('fps') or project_fps)
    if not 1<=fps<=240:raise ValueError('Linked render FPS must be 1–240.')
    try:
        with heavy('Linked render',cancel):
            low_priority()
            if found[0]=='video':
                with open(found[1],'rb') as a,open(part,'wb') as b:
                    done=0
                    while chunk:=a.read(4<<20):
                        rest(cancel)
                        b.write(chunk);done+=len(chunk);progress(done/max(1,size))
            else:
                from fractions import Fraction
                shots=found[1];first,last=min(shots),max(shots)
                with Image.open(shots[first]) as im:w,h=im.size
                if w*h>40_000_000:raise ValueError('The pictures are larger than 40 megapixels.')
                clear=any(see(shots[n]) for n in {first,last,sorted(shots)[len(shots)//2]})
                with ExitStack() as stack,av.open(str(part),'w') as out:
                    v=out.add_stream('ffv1',rate=Fraction(fps).limit_denominator(1001));v.width,v.height,v.pix_fmt=w,h,'bgra' if clear else 'bgr0';v.gop_size=1;v.options={'level':'3','slices':'12','slicecrc':'0'};v.thread_type='AUTO'
                    def picture(n):
                        try:
                            with Image.open(shots[n]) as pic:im=pic.convert('RGBA')
                        except OSError:raise ValueError(f'{shots[n].name} cannot be read. The render may still be running.') from None
                        if im.size!=(w,h):raise ValueError(f'{shots[n].name} has another size than the first picture.')
                        return np.asarray(im)
                    # Reading pictures takes longest. A few are read ahead at the same time, never the whole sequence.
                    im=None;pool=ThreadPoolExecutor(3,'pictures',initializer=low_priority);line=deque();todo=iter(sorted(shots));stack.callback(pool.shutdown,True,cancel_futures=True)
                    for i,n in enumerate(range(first,last+1)):
                        rest(cancel)
                        while len(line)<4 and (k:=next(todo,None)) is not None:line.append(pool.submit(picture,k))
                        if n in shots:im=line.popleft().result()
                        frame=av.VideoFrame.from_ndarray(im,format='rgba').reformat(format=v.pix_fmt);frame.pts=i
                        for packet in v.encode(frame):out.mux(packet)
                        progress((i+1)/(last-first+1))
                    for packet in v.encode():out.mux(packet)
        if stamp(path)!=before:raise ValueError('The render changed while it was read. Wait until it is finished, then refresh.')
        if dest.exists():raise ValueError('A newer copy already exists. Refresh the library first.')
        part.rename(dest)
    except Cancelled:return None
    finally:part.unlink(missing_ok=True)
    m=probe(dest,project_fps);first=min(found[1]) if found[0]=='sequence' else info.get('start',0);rate_=m.get('rate',fps)
    marks=sorted({round((v['frame']-first)/rate_*project_fps) for v in info.get('markers',[]) if 0<=v['frame']-first<m['frames']/project_fps*rate_})
    m['linked']=dict(path=str(Path(path).resolve()),stamp=before,version=version,fps=rate_,missing=missing[:50],markers=marks,base=base)
    if info.get('source'):m['linked']['source']=info['source']
    return m
def versions(m):
    """Numbered copies of this linked render that are still on disk."""
    v=m['linked'];folder=Path(m['path']).parent;out=[]
    for f in folder.glob(v['base']+' v*'):
        n=re.fullmatch(re.escape(v['base'])+r' v(\d+)',f.stem)
        if n and f.suffix.lower() in ('.mkv',*VIDEOS):out.append((int(n[1]),str(f)))
    return sorted(out)
def state(m):
    """current, changed or missing."""
    try:return 'current' if stamp(m['linked']['path'])==m['linked']['stamp'] else 'changed'
    except (ValueError,OSError):return 'missing'
def valid(v):
    ok=isinstance(v,dict) and set(v)<={'path','stamp','version','fps','missing','markers','base','source','identity'} and isinstance(v.get('identity',''),str) and isinstance(v.get('path'),str) and isinstance(v.get('stamp'),str) and type(v.get('version'))==int and isinstance(v.get('base'),str) and not re.search(r'[\\/:*?"<>|\[\]]',v['base']) and all(isinstance(v.get(k,[]),list) and all(type(n)==int for n in v.get(k,[])) for k in ('missing','markers'))
    if not ok:raise ValueError('Invalid linked render')
