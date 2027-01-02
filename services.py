"""Everything a person or a connected agent can do to a project as a whole. Buttons and agent tools call the same functions."""
import os,threading,time
from pathlib import Path
from widgets import *
from work import jobs
from engine import checkpoints,format as shape,log
from engine.exporting import Progress,QUALITY,bitrate_for,HARDWARE
from engine.project import end,edit,uid,save,read,new,validate,tracks,MEDIA,EXT
from engine.media import probe
from engine import streams as S
from engine.timing import rate,cadence
from engine.resources import limits,heavy,low_priority

def name_of(m):return m.get('name') or Path(m['path']).name
# Projects --------------------------------------------------------------------
def make_project(root,name,w,h,fps,match_first=False):
    """Write an empty project into a folder of its own. An existing folder is never used."""
    from projects import valid_name
    name=valid_name(name.strip());root=Path(root)
    if not root.is_absolute():raise ValueError('Choose a full folder path for the project.')
    number,ntsc=shape.parse_rate(fps);p=validate(dict(new(w,h,number),ntsc=ntsc,match_first=match_first));folder=root/name
    try:folder.mkdir(parents=True,exist_ok=False)
    except FileExistsError:raise ValueError('This project folder already exists. Choose a different name.') from None
    path=folder/(name+EXT)
    try:save(path,p)
    except Exception:
        if not any(folder.iterdir()):folder.rmdir()
        raise
    return path
def size_of(preset=None,width=None,height=None,now=(1920,1080)):
    if preset:
        found=next((v for k,v in shape.PRESETS.items() if k.casefold()==str(preset).casefold()),None)
        if not found:raise ValueError('Choose a preset: '+', '.join(shape.PRESETS)+'. Or give width and height.')
        return found
    return width or now[0],height or now[1]
def change_format(e,w=None,h=None,fps=None,policy='preserve',keep='time',source='editor'):
    """One undoable step. Returns notes about anything that had to give."""
    seconds=e.f/rate(e.p);p,notes=shape.change(e.p,w,h,fps,policy,keep)
    if p==dict(e.p,match_first=False):return ['Nothing changed.']
    e.inpoint=0;e.outpoint=None;e.f=round(seconds*rate(p)) if keep=='time' else e.f;e.commit(p,source);e.timeline.fit();return notes
def rename_project(e,name):
    from projects import valid_name
    from studio import SET,remember
    src=e.path;dest=src.with_name(valid_name(name.strip())+EXT)
    if str(dest).casefold()!=str(src).casefold() and any(Path(str(dest)+x).exists() for x in ('','.bak','.recovery')):raise ValueError('A project with that name already exists in this folder.')
    old=checkpoints.folder(src);src.rename(dest)
    for x in ('.bak','.recovery'):
        if Path(str(src)+x).is_file():Path(str(src)+x).rename(str(dest)+x)
    if old.is_dir() and not checkpoints.folder(dest).exists():old.rename(checkpoints.folder(dest))
    e.home.swap(str(src),dest);e.path=dest;remember(dest);e.live.moved();e.title();return dest
def restore_checkpoint(e,key,source='editor'):
    """The present state becomes a checkpoint first, and Undo also returns to it."""
    p=checkpoints.load(e.path,key);checkpoints.create(e.path,e.p,'Before restore');e.commit(p,source)
# Media -----------------------------------------------------------------------
def expand(paths,limit=500):
    """Files in the given order. Folders give their media files, including subfolders."""
    out=[]
    for name in paths:
        f=Path(name)
        if f.is_dir():
            for root,dirs,files in os.walk(f):
                dirs[:]=sorted(d for d in dirs if not d.startswith('.') and not d.endswith('.checkpoints'));out+=[str(Path(root)/n) for n in sorted(files) if Path(n).suffix.lower() in MEDIA]
                if len(out)>limit:raise ValueError(f'That folder has more than {limit} media files. Choose a smaller one.')
        else:out.append(str(f))
    return list(dict.fromkeys(out))
def consolidate(good,root):
    """Copy probed files beside the project. Exclusive creation avoids replacing user files."""
    folder=root/'Consolidated'
    folder.mkdir(exist_ok=True)
    if folder.resolve()!=root.resolve()/'Consolidated':raise ValueError('Use a local project media directory.')
    results=[];made=[]
    try:return consolidating(good,folder,results,made),made
    except BaseException:
        for f in made:f.unlink(missing_ok=True)
        raise
def consolidating(good,folder,results,made):
    import hashlib,shutil,filecmp
    for m in good:
        src=Path(m['path'])
        if src.parent==folder:
            results.append(m)
            continue
        token=hashlib.sha256(os.path.normcase(str(src)).encode()).hexdigest()[:16]
        dest=folder/(token+'-'+src.name)
        if dest.exists():
            if dest.resolve()!=folder.resolve()/dest.name or not filecmp.cmp(src,dest,shallow=False):
                raise ValueError('Consolidated media differs. Choose a new source name.')
        else:
            with src.open('rb') as source,dest.open('xb') as target:
                try:shutil.copyfileobj(source,target,1024*1024)
                except OSError:
                    target.close()
                    dest.unlink(missing_ok=True)
                    raise
            made.append(dest)
        results.append(dict(m,path=str(dest),name=src.name))
    return results

def sound_only(m):
    """The same file as a sound. Nothing is converted or written."""
    if not m['audio']:raise ValueError('This file has no sound: '+Path(m['path']).name)
    return {k:v for k,v in m.items() if k not in ('width','height','rate','codec','rotation','alpha')}|dict(kind='audio')
def add_media(p,found,audio_only=False,folder=''):
    """New library entries. A file that is already there keeps its entry."""
    canonical=lambda m:(str(Path(m['path']).resolve()).casefold(),m['kind']=='audio')
    known={canonical(m):k for k,m in p['media'].items()};media={};ids=[]
    for m in found:
        if audio_only:m=sound_only(m)
        if folder:m=dict(m,bin=folder[:80])
        key=canonical(m);k=known.get(key)
        if not k:k=known[key]=uid();media[k]=m
        ids.append(k)
    return dict(p,media=p['media']|media) if media else p,ids
def relink_media(e,key,path,source='editor'):
    m=probe(path,rate(e.p));old=e.p['media'][key]
    if old['kind']=='audio' and m['kind']=='video':m=sound_only(m)
    if m['kind']!=old['kind']:raise ValueError('Choose the same source type')
    if any(c['media']==key and c['track'] in e.p.get('locked',[]) for c in e.p['clips']):raise ValueError('Unlock affected tracks first')
    e.commit(validate(dict(e.p,media=e.p['media']|{key:m|{k:old[k] for k in ('name','bin') if k in old}})),source)
def find_missing(p,folder,limit=20000):
    """Look for missing media in a folder by file name. A match must have the same type and length. Returns {id: new entry} and the ids that stay missing."""
    lost={k:m for k,m in p['media'].items() if not Path(m['path']).is_file()};names={}
    for k,m in lost.items():names.setdefault(Path(m['path']).name.casefold(),[]).append(k)
    found={};seen=0
    for root,dirs,files in os.walk(folder):
        dirs[:]=[d for d in dirs if not d.startswith('.')];seen+=len(files)
        if seen>limit:raise ValueError(f'That folder has more than {limit} files. Choose a smaller one.')
        for name in files:
            for k in names.get(name.casefold(),()):
                if k in found:continue
                old=lost[k]
                try:m=probe(str(Path(root)/name),rate(p))
                except Exception:continue
                if old['kind']=='audio' and m['kind']=='video' and m['audio']:m=sound_only(m)
                if m['kind']==old['kind'] and abs(m['frames']-old['frames'])<=1 and (m.get('width'),m.get('height'))==(old.get('width'),old.get('height')):found[k]=m|{n:old[n] for n in ('name','bin') if n in old}
    return found,[k for k in lost if k not in found]
def relink_found(e,found,source='editor'):
    if any(c['media'] in found and c['track'] in e.p.get('locked',[]) for c in e.p['clips']):raise ValueError('Unlock affected tracks first')
    e.commit(validate(dict(e.p,media=e.p['media']|{k:m for k,m in found.items() if k in e.p['media']})),source)
def duplicates(p):
    """Groups of library entries with the same content. Compares size, then the start, middle and end of each file."""
    import hashlib
    sizes={}
    for k,m in p['media'].items():
        f=Path(m['path'])
        if f.is_file():sizes.setdefault((f.stat().st_size,m['kind']),[]).append(k)
    out=[]
    for (size,_),keys in sizes.items():
        if len(keys)<2:continue
        same={}
        for k in keys:
            h=hashlib.sha256()
            with open(p['media'][k]['path'],'rb') as f:
                for at in sorted({0,max(0,size//2-262144),max(0,size-524288)}):f.seek(at);h.update(f.read(524288))
            same.setdefault(h.digest(),[]).append(k)
        out+=[v for v in same.values() if len(v)>1]
    return out
def merge_duplicates(e,groups,source='editor'):
    """Use the first entry of each group everywhere. Files on disk stay."""
    to={k:g[0] for g in groups for k in g[1:]};swap=lambda body:dict(body,clips=[dict(c,media=to.get(c['media'],c['media'])) for c in body['clips']])
    if any(c['media'] in to and c['track'] in e.p.get('locked',[]) for c in e.p['clips']):raise ValueError('Unlock affected tracks first')
    q=dict(swap(e.p),media={k:m for k,m in e.p['media'].items() if k not in to})
    if q.get('sequences'):q['sequences']={k:swap(v) for k,v in q['sequences'].items()}
    e.commit(validate(q),source);return len(to)
def separate(e,clip_id,source='editor'):
    """Give the sound of a video clip a life of its own. Works for linked pairs and for clips without a sound partner."""
    p=e.p;c=next((c for c in p['clips'] if c['id']==clip_id),None)
    if not c or not p['media'][c['media']]['audio']:raise ValueError('Select a video clip that has sound.')
    if c.get('link'):
        mate=next((o for o in p['clips'] if o.get('link')==c['link'] and o['id']!=c['id']),None);e.commit(edit(p,[dict(action='unlink',id=c['id'])]),source);return mate['id'] if mate else None
    if c['track'][0]=='A':raise ValueError('This clip is already a sound of its own.')
    if any(o['track'][0]=='A' and o['media']==c['media'] and o['at']==c['at'] and o['start']==c['start'] for o in p['clips']):raise ValueError('The sound is already separate.')
    from engine.tools import free_start
    ids=[t for t in tracks(p) if t[0]=='A' and t not in p.get('locked',[])];track=next((t for t in ids if free_start(p,t,c['at'],c['length'])==c['at']),None);ops=[]
    if not track:track=next(f'A{n}' for n in range(1,99) if f'A{n}' not in tracks(p));ops.append(dict(action='track',mode='add',track=track))
    q=edit(p,ops) if ops else p;sound=dict(c,id=uid(),track=track,part='audio');[sound.pop(k,None) for k in ('effects','grade','mask','transition','link','label')]
    sound['keys']={k:v for k,v in sound.get('keys',{}).items() if k in ('gain','pan')};sound.pop('ease',None)
    if not sound['keys']:sound.pop('keys')
    q=validate(dict(q,clips=[dict(o,part='video') if o['id']==c['id'] else o for o in q['clips']]+[sound]));e.commit(q,source);return sound['id']
def write_sound(src,dest,job,track=0):
    """Decode one sound track of a file to a new WAV next to the project. It starts with the first picture, so it stays in step."""
    import av,wave
    import numpy as np
    dest=Path(dest)
    if dest.exists():raise ValueError('Choose an unused filename.')
    part=dest.with_name(dest.name+'.part')
    try:
        with S.opened(src) as box_,wave.open(str(part),'wb') as w:
            if not box_.streams.audio:raise ValueError('This file has no sound.')
            w.setparams((2,2,48000,0,'NONE',''));turn=av.AudioResampler(format='s16',layout='stereo',rate=48000);s=S.sounds(box_)[track];total=float(box_.duration or 0)/1e6;zero=S.zero(box_,s);at=None
            for f in box_.decode(s):
                if job.cancel.is_set():return None
                for g in turn.resample(f):
                    data=g.to_ndarray().astype('<i2').reshape(-1,2)
                    if at is None:
                        at=round((float(f.time or 0)-zero)*48000)
                        if at>0:w.writeframes(bytes(4*min(at,48000*600)))
                        skip=max(0,-at)
                    if skip:n=min(skip,len(data));data=data[n:];skip-=n
                    w.writeframes(data.tobytes())
                if total and f.time:job.percent=min(99,int(100*f.time/total))
            for g in turn.resample(None):w.writeframes(g.to_ndarray().astype('<i2').tobytes())
        os.rename(part,dest);return str(dest)
    finally:part.unlink(missing_ok=True)
def start_extract(e,key,who='You',done=None,track=1,under=None):
    m=e.p['media'][key];folder=e.path.parent/'Generated';stem=Path(m['path']).stem+(f' sound {track}' if track>1 else '');n=1
    if type(track)!=int or not 1<=track<=m.get('sounds',1):raise ValueError(f"This file has {m.get('sounds',1)} sound track(s).")
    while (folder/f'{stem}{"" if n==1 else " "+str(n)}.wav').exists():n+=1
    dest=folder/f'{stem}{"" if n==1 else " "+str(n)}.wav'
    def work(job):
        folder.mkdir(exist_ok=True);low_priority()
        with heavy('Extracting sound',job.cancel):return write_sound(m['path'],dest,job,track-1)
    def after(job):
        if job.state=='finished' and e.alive:
            q,ids=add_media(e.p,[probe(dest,rate(e.p))]);job.result=dict(media=ids[0],path=str(dest))
            c=next((c for c in q['clips'] if c['id']==under),None) if under else None
            if c and not c.get('timing') and c['start']<q['media'][ids[0]]['frames']:
                # The new sound starts with the picture of the file, so the same source frames belong together.
                from engine.tools import free_start
                n=min(c['length'],q['media'][ids[0]]['frames']-c['start']);to=next((t for t in tracks(q) if t[0]=='A' and t not in q.get('locked',[]) and free_start(q,t,c['at'],n)==c['at']),None)
                if not to:to=next(f'A{i}' for i in range(1,99) if f'A{i}' not in tracks(q));q=edit(q,[dict(action='track',mode='add',track=to)])
                old={o['id'] for o in q['clips']};q=edit(q,[dict(action='overwrite',targets=[to],media=ids[0],start=c['start'],length=n,at=c['at'],only=True)]);job.result['clip']=next(o['id'] for o in q['clips'] if o['id'] not in old)
            e.commit(q,'MCP' if who!='You' else 'editor')
        if done:done(job)
    return jobs().run('extract',Path(m['path']).name,work,after,who)
def start_convert(e,path,kind,exe=None,who='You',done=None,drop=None):
    """Make a readable copy beside the project with the FFmpeg of the person, and import it. Only after a person agreed."""
    from engine import convert
    if kind not in convert.KINDS:raise ValueError('Kind is '+' or '.join(convert.KINDS)+'.')
    exe=exe or convert.program()
    if not exe:raise ValueError('No ffmpeg.exe was found on this computer. HoshiFrame Studio does not include or download one. Convert the file with a program you have, or install FFmpeg and try again.')
    folder=e.path.parent/'Converted';stem=Path(path).stem;end_=convert.KINDS[kind][1];n=1;sid=identity(e.p)
    while (folder/f'{stem}{"" if n==1 else " "+str(n)}{end_}').exists():n+=1
    dest=folder/f'{stem}{"" if n==1 else " "+str(n)}{end_}'
    def work(job):folder.mkdir(exist_ok=True);return convert.make(path,dest,kind,exe,job.cancel,lambda n:setattr(job,'percent',n))
    def after(job):
        if job.state=='finished' and job.result and e.alive:
            ids=e.imported([probe(dest,rate(e.p))],[],drop if sid==identity(e.p) else None,source='MCP' if who!='You' else 'editor');job.result=dict(job.result,media=ids[0])
        if done:done(job)
    return jobs().run('convert',Path(path).name,work,after,who)
def start_proxy(e,key,width=1280,who='You'):
    from performance import proxies_folder
    from engine.proxy import make
    m=e.p['media'][key]
    if m['kind']!='video':raise ValueError('Select a video first.')
    if width not in (480,720,960,1280):raise ValueError('Proxy width is 480, 720, 960 or 1280.')
    def after(job):
        if job.state=='finished' and job.result and e.alive:e.proxies[m['path']]=job.result;e.proxy_on=False;e.toggle_proxy();job.result=dict(ready=True)
    return jobs().run('proxy',Path(m['path']).name,lambda job:make(m['path'],cadence(e.p),width,'h264_mf',proxies_folder(),job.cancel,lambda n:setattr(job,'percent',n)),after,who)
# Linked renders ---------------------------------------------------------------
def linked_folder(e):return e.path.parent/'Linked'
def swap_media(e,key,m,source):
    """Give a library entry another file. Clips that reach beyond its new end get shorter. Returns how many."""
    if any(c['media']==key and c['track'] in e.p.get('locked',[]) for c in e.p['clips']):raise ValueError('Unlock affected tracks first')
    cut=0
    def fit(body):
        nonlocal cut
        out=[]
        for c in body['clips']:
            if c['media']==key and not c.get('timing') and c['start']+c['length']>m['frames']:
                if c['start']>=m['frames']:raise ValueError('The new version ends before a part that is used on the timeline. Change that clip first.')
                c=dict(c,length=m['frames']-c['start']);cut+=1
            out.append(c)
        return dict(body,clips=out)
    old=e.p['media'][key];q=dict(fit(e.p),media=e.p['media']|{key:m|{n:old[n] for n in ('name','bin') if n in old}})
    if q.get('sequences'):q['sequences']={k:fit(v) for k,v in q['sequences'].items()}
    e.commit(validate(q),source);return cut
def start_link(e,path,fps=None,key=None,who='You',done=None,permit=None):
    """Take the current state of a render as a new version. With key it replaces that library entry everywhere."""
    from engine import linked
    p=e.p;old=p['media'].get(key,{}).get('linked') if key else None;source='MCP' if permit or who!='You' else 'editor'
    def ready(k,v,m):
        """The answer for a render whose current state is already in the library."""
        from work import Job
        job=Job('link',Path(path).name,who,None);job.state='finished';job.percent=100
        job.result=dict(media=k,version=v['version'],fps=v['fps'],markers=v['markers'],missing_frames=v['missing'],transparent=bool(m.get('alpha')),seconds=round(m['frames']/rate(p),3),shortened_clips=0,reused=True)
        if done:done(job)
        return job
    if key and not old:raise ValueError('This media is not a linked render.')
    path=old['path'] if old else path
    identity=linked.identity(path)
    pending=getattr(e,'pending_links',{})
    e.pending_links=pending
    if identity in pending:
        job=pending[identity]
        if job.link_key!=key or job.link_fps!=fps:raise ValueError('Another version of this render is in progress.')
        return job
    if not key:
        for existing,m in p['media'].items():
            v=m.get('linked')
            if not v:continue
            if linked.matches(v,identity):
                return ready(existing,v,m)
    elif not fps and Path(p['media'][key]['path']).is_file() and linked.versions(p['media'][key])[-1:]==[(old['version'],p['media'][key]['path'])] and linked.state(p['media'][key])=='current':
        return ready(key,old,p['media'][key]) # Nothing changed, so nothing is read again.
    def work(job):return linked.take(path,rate(p),linked_folder(e),fps or (old or {}).get('fps') if not linked.notes(path).get('fps') else fps,(old or {}).get('base'),job.cancel,lambda n:setattr(job,'percent',round(n*100)))
    def after(job):
        pending.pop(identity,None)
        copy=job.result and job.result['path'] if job.state=='finished' else None
        if job.state=='finished' and job.result and not e.alive:
            job.state='failed';job.result=None;job.error='Project closed'
        if job.state=='finished' and job.result and e.alive:
            m=job.result;k=key;cut=0
            m['linked']['identity']=identity
            try:
                if permit and not permit():raise ValueError('Editing access changed during link.')
                if rate(e.p)!=rate(p):raise ValueError('The project frame rate changed meanwhile. Try again.')
                if key and e.p!=p:raise ValueError('Project changed during refresh. Inspect project_context before retrying.')
                if key:cut=swap_media(e,key,m,source)
                else:k=uid();e.commit(validate(dict(e.p,media=e.p['media']|{k:m|{'bin':'Linked'}})),source)
                v=m['linked'];job.result=dict(media=k,version=v['version'],seconds=round(m['frames']/rate(e.p),3),fps=v['fps'],transparent=bool(m.get('alpha')),missing_frames=v['missing'],markers=v['markers'],shortened_clips=cut)
            except Exception as exc:job.state='failed';job.result=None;job.error=str(exc)
        if job.state=='failed' and copy:Path(copy).unlink(missing_ok=True) # The library never got it.
        if done:done(job)
    job=jobs().run('link',Path(path).name,work,after,who)
    job.link_key=key;job.link_fps=fps;pending[identity]=job
    return job
def use_version(e,key,n,source='editor'):
    """Go back or forward to a copy that is still on disk."""
    from engine import linked
    old=e.p['media'][key];found=dict(linked.versions(old)) if old.get('linked') else {}
    if n not in found:raise ValueError('That version is not on disk. There are: '+(', '.join(map(str,found)) or 'none'))
    return swap_media(e,key,probe(found[n],rate(e.p))|dict(linked=old['linked']|dict(version=n)),source)
def link_markers(e,clip_id,source='editor'):
    """Put the event markers of a linked render on the timeline, where this clip shows them."""
    c=next((c for c in e.p['clips'] if c['id']==clip_id),None);v=c and e.p['media'][c['media']].get('linked')
    if not v or not v.get('markers'):raise ValueError('Select a clip of a linked render that has event markers.')
    if c.get('timing'):raise ValueError('Reset the speed of this clip first.')
    at=[c['at']+f-c['start'] for f in v['markers'] if c['start']<=f<c['start']+c['length']];e.commit(validate(dict(e.p,markers=sorted({*e.p['markers'],*at}))),source);return at
# Sound -----------------------------------------------------------------------
def listening():
    from engine.listen import Store
    from projects import cache_folder
    return Store(Path(cache_folder())/'listen')
def cached(e,kind,title,target,start,stop,extra,fn,done,who):
    """Run once per file, range and settings. A repeated request answers from the stored result."""
    from engine import listen
    p=e.p;listen.solo(p,target,start,stop);key=listen.key_of(p,target,start,stop,[kind,extra]);store=listening()
    def work(job):
        found=store.get(key)
        if found is not None and isinstance(found,dict):return found|dict(cached=True)
        r=fn(p,job,lambda n:setattr(job,'percent',n))
        if r is not None:store.put(key,r)
        return r
    return jobs().run(kind,title,work,done,who)
def start_listen(e,target,start=None,stop=None,features=None,points=48,highlight=15.,floor=-42,done=None,who='You'):
    from engine import listen
    features=list(features or listen.FEATURES);listen.known(features,points,highlight)
    return cached(e,'analysis','Audio analysis',target,start,stop,[sorted(features),points,highlight,floor],lambda p,job,tell:listen.analyze(p,target,start,stop,features,points,highlight,floor,job.cancel,tell),done,who)
def start_scenes(e,target,done=None,who='You'):
    """Differences between the frames of a video. The slow part, kept for the same file and range."""
    from engine import listen,scenes
    p=e.p;m,a,b,_=scenes.target_of(p,target);key=listen.key_of(p,target,a,b,['scenes1']);store=listening()
    def work(job):
        r=store.get(key)
        if r is None:r=scenes.measure(p,target,job.cancel,lambda n:setattr(job,'percent',n));store.put(key,r)
        return r
    return jobs().run('scenes','Find scenes',work,done,who)
def start_transcribe(e,target,start=None,stop=None,language='',done=None,who='You'):
    from engine import listen
    listen.python()
    return cached(e,'transcript','Transcription',target,start,stop,[language],lambda p,job,tell:listen.transcribe(p,target,start,stop,language,job.cancel,tell),done,who)
def start_react(e,layer,prop,amount,low_band=False,smooth=2,done=None,who='You',source='editor'):
    """Keyframes on a layer that follow the loudness of the timeline. They stay ordinary, editable keys."""
    from engine import art,listen
    p=e.p;v=next((v for v in p.get('layers',[]) if v['id']==layer),None)
    if not v:raise ValueError('Unknown layer.')
    if prop not in art.ANIMATED:raise ValueError('Animated properties are '+', '.join(art.ANIMATED)+'.')
    if type(amount) not in (int,float) or not -3000<=amount<=3000:raise ValueError('amount is -3000 to 3000.')
    if type(smooth)!=int or not 1<=smooth<=30:raise ValueError('smooth is 1–30 frames.')
    low,high,base=art.ANIMATED[prop];base=v.get(prop,base);a=v['at'];b=min(a+v['length'],end(p));step=max(smooth,-(-(b-a)//900))
    if b<=a:raise ValueError('There is no sound under this layer.')
    def work(job):
        levels=listen.loudness(p,a,b,step,low_band,job.cancel);return {str(i*step):round(max(low,min(high,base+amount*n)),2) for i,n in enumerate(levels)}
    def after(job):
        if job.state=='finished' and e.alive:
            now=next((n for n in e.p.get('layers',[]) if n['id']==layer),None)
            if now!=v:job.state='failed';job.error='The layer changed. Start again.'
            else:keys=job.result;e.live.who=who;e.commit(edit(e.p,[dict(action='layer',mode='set',id=layer,properties=dict(keys=dict(now['keys'],**{prop:keys})))]),source);job.result=dict(layer=layer,property=prop,keys=len(keys))
        if done:done(job)
        elif job.error:e.notify(job.error)
    return jobs().run('react','Sound animation',work,after,who)
def start_check(e,start=0,stop=None,done=None,who='You'):
    from engine import review
    p=e.p;return jobs().run('check','Project check',lambda job:review.check(p,start,stop,job.cancel),done,who)
def start_preview(e,start,stop,width=480,fps=None,quality='Small file',sound=True,done=None,who='You'):
    """A short real video in the cache. The same range is encoded only once."""
    from engine import review
    from projects import cache_folder
    p=e.p;stop=end(p) if stop is None else stop
    if type(start)!=int or type(stop)!=int or not 0<=start<stop<=end(p):raise ValueError(f'The range must be inside 0 to {end(p)}.')
    if (stop-start)/rate(p)>60:raise ValueError('Preview videos are up to 60 seconds. Use the export for more.')
    if type(width)!=int or not 120<=width<=1920:raise ValueError('Preview width is 120 to 1920.')
    def work(job):
        path,again=review.movie(p,Path(cache_folder())/'previews',start,stop,width,fps,quality,sound,job.cancel,lambda n:setattr(job,'percent',n))
        return path and check_file(path)|dict(cached=again,range=[start,stop])
    return jobs().run('preview','Preview',work,done,who,'export')
def start_collect(e,name,folder,done=None,who='You'):
    from engine import collect
    p=e.p;return jobs().run('collect',name,lambda job:collect.collect(p,name,folder,job.cancel,lambda n:setattr(job,'percent',n)),done,who)
def session_path(e):
    folder=e.path.parent;n=1
    while (f:=folder/f'{e.path.stem} session{"" if n==1 else " "+str(n)}.mp4').exists():n+=1
    return f
def start_session_video(e,rec,path=None,who='You',done=None,**given):
    from engine import session_video
    dest=Path(path) if path else session_path(e)
    if dest.suffix.lower()!='.mp4':raise ValueError('A session video is an MP4 file.')
    if who!='You' and dest.exists():raise ValueError('That file exists already. Choose another name.')
    return jobs().run('session',dest.name,lambda job:session_video.write(rec,dest,job.cancel,lambda n:setattr(job,'percent',n),**given),done,who,'export')
# Export ----------------------------------------------------------------------
_copy=(None,None,None)
def export_plan(p,dest,quality='Standard',codec='auto',first=0,stop=None,bitrate=None,audio=192,size=None,fps=None,hardware=True):
    """Check everything before any work starts. Returns the exact settings and warnings."""
    from engine import formats as F
    stop=end(p) if stop is None else stop
    if not end(p):raise ValueError('Add something to the timeline before exporting.')
    if type(first)!=int or type(stop)!=int or not 0<=first<stop<=end(p):raise ValueError(f'The export range must be inside 0 to {end(p)}, and the end must come after the start.')
    if quality not in QUALITY:raise ValueError('Quality is '+', '.join(QUALITY)+'.')
    dest=Path(dest);end_=dest.suffix.lower();kind,encoder=F.split({'.webm':'webm','.wav':'wav','.flac':'flac','.mkv':'av1'}.get(end_,'mp4') if codec=='auto' else codec);only=kind in F.SOUND_ONLY
    if audio not in (128,160,192,256,320):raise ValueError('Audio is 128, 160, 192, 256 or 320 kbit/s.')
    if F.missing(kind):raise ValueError(F.missing(kind))
    size=tuple(size or (p['w'],p['h']))
    if len(size)!=2 or any(type(n)!=int or n%2 or not 64<=n<=8192 for n in size):raise ValueError('Export size must be even numbers from 64 to 8192.')
    if abs(size[0]*p['h']/p['w']-size[1])>2:raise ValueError(f"The export must keep the shape of the project, {p['w']} × {p['h']}. Change the project size for another shape.")
    if fps is not None and not 1<=fps<=240:raise ValueError('Export frame rate must be from 1 to 240.')
    if bitrate is not None and not 500_000<=bitrate<=400_000_000:raise ValueError('Bitrate must be from 0.5 to 400 Mbit/s.')
    if end_ not in F.FORMATS[kind][1]:dest=dest.with_suffix(F.FORMATS[kind][1][0]) if end_ in F.ENDINGS else dest.with_name(dest.name+F.FORMATS[kind][1][0])
    from projects import valid_name
    valid_name(dest.name)
    if not dest.is_absolute() or not dest.parent.is_dir():raise ValueError('Choose an existing output folder.')
    if dest.exists():raise ValueError('A file with that name already exists. Choose another name.')
    given=bitrate;bitrate=int(bitrate or bitrate_for(*size,quality,kind));seconds=(stop-first)/rate(p);warn=[];rates=F.RATES.get(F.FORMATS[kind][3])
    if rates and audio not in rates:
        near=min(rates,key=lambda n:abs(n-audio));warn.append(f'The sound is encoded with {near} kbit/s. {F.AUDIO_LABELS[F.FORMATS[kind][3]]} offers '+', '.join(map(str,rates))+' here.');audio=near
    estimate=round(seconds*(288000 if kind=='wav' else 170000 if kind=='flac' else size[0]*size[1]*float(fps or rate(p))*.5+170000 if kind=='lossless' else (bitrate+audio*1000)/8))
    import shutil
    if shutil.disk_usage(dest.parent).free<estimate*1.2+200_000_000:warn.append('There may not be enough free space on that drive.')
    used={c['media'] for c in p['clips'] if c['at']<stop and c['at']+c['length']>first};missing=[name_of(p['media'][k]) for k in used if not Path(p['media'][k]['path']).is_file()]
    if missing:raise ValueError('Relink missing media first: '+', '.join(missing[:5]))
    if kind=='copy':
        from engine import passthrough
        global _copy
        if _copy[0] is not p or _copy[1]!=(first,stop,size,fps):_copy=(p,(first,stop,size,fps),passthrough.plan(p,first,stop,size,fps))
        warn.append('The picture is copied without loss. Quality and bitrate do not apply. Only the sound is encoded.')
    if only:warn.append('Only the sound is exported.')
    if size[0]>p['w'] and not only:warn.append('The export is larger than the project, so pictures are enlarged.')
    if kind=='lossless' and given:warn.append('FFV1 keeps everything, so quality and bitrate do not apply.')
    if fps and fps>rate(p)+.01 and not only:warn.append('The export frame rate is higher than the project, so frames repeat.')
    return dict(dest=dest,codec=encoder or (next((k for k in F.FORMATS[kind][2] if k not in F.HARDWARE),kind) if not hardware else kind),format=kind,first=first,stop=stop,bitrate=bitrate,audio=audio,size=size,fps=fps,seconds=round(seconds,2),bytes=estimate,warnings=warn)
def start_export(p,plan,who='You',done=None):
    from engine.worker import deliver
    report=Progress();report.path=str(plan['dest'])
    def work(job):
        def tell(n):job.percent=n
        ok=deliver(p,plan['dest'],job.cancel,tell,plan['codec'],plan['first'],plan['stop'],plan['bitrate'],plan['audio']*1000,size=plan['size'],fps=plan['fps'],report=report)
        return check_file(plan['dest'],plan) if ok else None
    return jobs().run('export',plan['dest'].name,work,done,who,'export',report)
def check_file(path,plan=None):
    """Read the finished file back. Values come from the file, not from the request."""
    import av
    from engine.formats import codec_of
    from engine.exporting import count_pictures
    with av.open(str(path)) as f:
        a=f.streams.audio[0] if f.streams.audio else None
        if not f.streams.video:
            frame=next(f.decode(a));return dict(path=str(path),bytes=Path(path).stat().st_size,seconds=round(float(f.duration or 0)/1e6,3),audio=dict(codec=codec_of(a),rate=a.codec_context.sample_rate,channels=a.codec_context.channels),readable=frame is not None)
        v=f.streams.video[0];c=v.codec_context;out=dict(path=str(path),bytes=Path(path).stat().st_size,width=c.width,height=c.height,fps=round(float(v.average_rate),3),frames=v.frames or count_pictures(path),seconds=round(float(f.duration or 0)/1e6,3),video=codec_of(v),audio=a and dict(codec=codec_of(a),rate=a.codec_context.sample_rate,channels=a.codec_context.channels))
        last=max(0,out['seconds']-1);f.seek(int(last*1e6));frame=next(f.decode(video=0),None);out['readable']=frame is not None
    return out
def measure_speed(p,plan,cancel=None):
    """Render short samples from the range to estimate the export time. Includes no encoder start-up."""
    if plan['codec']=='copy':return dict(estimated_seconds=round(1+plan['seconds']/60,1),sampled_ms_per_frame=0,compositor='none, the original video is kept',note='A copy takes a moment. The time depends on the drive.')
    if plan['format'] in ('wav','flac'):return dict(estimated_seconds=round(1+plan['seconds']/40,1),sampled_ms_per_frame=0,compositor='none, only the sound',note='Mixing sound takes a moment.')
    from engine.media import Render
    r=Render();r.gpu=limits.gpu;r.eager=r.upscale=True;spent=n=0;a,b=plan['first'],plan['stop']
    try:
        with heavy('Estimate',cancel):
            if limits.decode:r.configure('Auto')
            for i in range(5):
                f=a+(b-a)*(2*i+1)//10
                for j in range(4):
                    if cancel is not None and cancel.is_set() or f+j>=b:break
                    t=time.perf_counter();im=r.picture(p,f+j,plan['size'][0],video=True)
                    if hasattr(im,'frame'):im.frame(plan['size'])
                    if j:spent+=time.perf_counter()-t;n+=1
        per=spent/max(1,n);how=r.compositor
    finally:r.close()
    frames=(b-a) if not plan['fps'] else round((b-a)*plan['fps']/rate(p))
    return dict(estimated_seconds=round(max(per,.004)*frames*1.25+2,1),sampled_ms_per_frame=round(per*1000,1),compositor=how,note='Estimate from a few sampled frames.')
