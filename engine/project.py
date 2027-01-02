from . import timing,sequences
from .tracks import tracks,manage,validate_tracks,splice
from .skills import validate_skills
from .effects import check_stack
from .tools import cut_neighbors,guard,effects_copy,overlaps,free_start
from . import transform
import json, os, tempfile, uuid, threading
from pathlib import Path
from copy import deepcopy

TRACKS = ['V2','V1','A1','A2']
LIMITS = dict(brightness=(0,200,100),contrast=(0,200,100),saturation=(0,200,100),
              blur=(0,30,0),opacity=(0,100,100),gain=(0,1585,100),pan=(-100,100,0),
              fadeIn=(0,600,0),fadeOut=(0,600,0),scale=(1,1000,100),rotation=(-3600,3600,0))
WHOLE=('fadeIn','fadeOut')
KEYABLE=(*transform.KEYABLE,'gain','pan')
LABELS=('red','orange','yellow','green','teal','blue','pink','gray')
PLACING=('append','move','duplicate','trim','retime','shift_group','paste')
EXT = '.hoshiproject'
def uid():
    return uuid.uuid4().hex

def new(w=1920,h=1080,fps=30):
    return dict(version=1,w=w,h=h,fps=fps,media={},clips=[],mute=[],master=100,
                volumes={t:100 for t in TRACKS},markers=[])

def end(p):
    return max((c['at']+c['length'] for field in ('clips','layers','tones') for c in p.get(field,[])),default=0)

def clip(p,m,track,at):
    return dict(id=uid(),media=m,track=track,at=at,start=0,length=p['media'][m]['frames'],
                xform=1,**{k:v[2] for k,v in LIMITS.items()})

def clone(v):
    """Copy plain project data. Much faster than deepcopy for long timelines."""
    if type(v) is dict:return {k:clone(x) if type(x) in (dict,list) else x for k,x in v.items()}
    if type(v) is list:return [clone(x) if type(x) in (dict,list) else x for x in v]
    return deepcopy(v)

LAST=threading.local()
def verified(p):
    """Validate unless this exact object was the last one validated here. Snapshots never change."""
    return p if getattr(LAST,'project',None) is p else validate(p)

def validate(p,all_sequences=True):
    def check(ok,message='The project contains a value this version does not understand.'):
        if not ok: raise ValueError(message)
    def integer(x,a,b,name='Value'):
        check(type(x) is int and a<=x<=b,f'{name} must be a whole number from {a} to {b}.')
    from . import art,synth
    art.validate(p);synth.validate(p)
    from .transitions import spans
    check(p['version']==1,'This project was made by an unsupported version of HoshiFrame Studio.')
    if p.get('cover') is not None:integer(p['cover'],0,10000000,'Cover frame')
    from .captions import valid
    valid(p.get('captions',[]))
    if 'caption_style' in p:
        from .captions import valid_style
        valid_style(p['caption_style'])
    validate_skills(p.get('skills',{}))
    for k in ('w','h'):
        integer(p[k],64,4096,'Frame size')
        check(p[k]%2==0,'Frame width and height must be even numbers.')
    integer(p['fps'],1,120,'Frame rate')
    if p.get('ntsc'):check(p['fps'] in (24,30,60,120))
    integer(p['master'],0,200)
    for t in TRACKS: integer(p['volumes'][t],0,200)
    validate_tracks(p)
    for t in p.get('locked',[]):check(t in tracks(p))
    for t in p['mute']: check(t in tracks(p))
    for f in p['markers']: integer(f,0,10000000)
    if 'beats' in p:
        from .beats import check as check_beats
        check_beats(p['beats'])
    if 'ducking' in p:
        from .ducking import validate as check_ducking
        check_ducking(p['ducking'])
    if 'script' in p:
        from .script import validate as check_script
        check_script(p['script'])
    for m in p['media'].values():
        path=Path(m['path'])
        if 'linked' in m:
            from .linked import valid
            valid(m['linked'])
        check(path.is_absolute() and path.suffix.lower() in MEDIA,'Unsupported media path: '+path.name)
        check(not str(path).startswith(('\\\\','//')),'Network paths are not supported. Map the folder to a drive letter: '+path.name)
        integer(m['frames'],1,10000000)
        check(m['kind'] in ('image','video','audio'))
        check(type(m['audio']) is bool)
    seen=set();names=set(tracks(p))
    from .grading import check as check_grade
    from .masks import validate as validate_mask
    from .motion import check_ease
    from .dsp import validate as validate_audio
    for c in p['clips']:
        check(c['id'] not in seen and isinstance(c['id'],str),'Two clips share the same ID.')
        seen.add(c['id'])
        check(c['media'] in p['media'],'A clip refers to media that is not in this project.')
        m=p['media'][c['media']]
        part=c.get('part')
        check(part in (None,'audio','video'))
        if part=='audio':check(m['audio'],'That media has no sound.')
        if part=='video':check(m['kind']!='audio','That media has no picture.')
        kind='A' if part=='audio' or m['kind']=='audio' else 'V'
        if c['track'] not in names:check(False,f"Track {c['track']} does not exist. Add it from Sequence → Manage tracks.")
        check(c['track'][0]==kind,'Audio clips belong on audio tracks.' if kind=='A' else 'Video clips and images belong on video tracks.')
        integer(c['length'],1,10000000,'Clip length in frames')
        integer(c['at'],0,10000000,'Clip start');integer(c['start'],0,10000000,'Source start')
        transform.validate(c)
        check(c.get('label') in (None,*LABELS),'Unknown clip color label. Use: '+', '.join(LABELS))
        timing.validate(p,c)
        for k,(a,b,_) in LIMITS.items():
            if k in WHOLE:integer(c[k],a,b,k)
            elif not transform.number(c[k],a,b):check(False,f'{k.title()} must be between {a} and {b}.')
        validate_mask(c.get('mask'))
        check_grade(c.get('grade',[]))
        if c.get('grade'):check(c['track'].startswith('V'))
        validate_audio(c.get('audio_fx',[]))
        if c.get('audio_fx'):check(m['audio'] and part!='video')
        check_stack(c.get('effects',[]))
        if c.get('effects'):check(c['track'].startswith('V'))
        if 'ease' in c:check_ease(c['ease'],transform.KEYABLE)
        for key,points in c.get('keys',{}).items():
            check(key in KEYABLE and isinstance(points,dict),'That property cannot be animated.')
            low,high=(LIMITS|transform.FIELDS)[key][:2]
            for f,val in points.items():
                check(str(int(f))==f)
                integer(int(f),0,max(m['frames'],c['start']+c['length'])-1)
                check(transform.number(val,low,high),f'{key.title()} keys must be between {low} and {high}.')
    spans(p)
    if all_sequences:sequences.validate_all(p,validate);LAST.project=p
    return p

MEDIA=set('.mp4 .mov .mkv .avi .webm .m4v .ts .mts .m2ts .mpg .mpeg .flv .3gp .mxf .gif .mp3 .m4a .flac .ogg .opus .wav .aac .aif .aiff .png .jpg .jpeg .bmp .webp'.split())
def read(path):
    return validate(json.loads(Path(path).read_bytes()))

def atomic(path,data):
    path=Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try: os.replace(f.name,path)
    finally: Path(f.name).unlink(missing_ok=True)

def save(path,p):
    path=Path(path)
    if path.suffix not in (EXT,'.recovery'): raise ValueError('Invalid project extension')
    data=json.dumps(validate(p),allow_nan=False).encode()
    if path.exists():
        read(path)
        if path.suffix==EXT:
            backup=Path(str(path)+'.bak')
            if backup.exists():read(backup)
            atomic(backup,path.read_bytes())
    atomic(path,data)

def soften(c,side):
    """Clear edge treatment on a new cut. The picture and sound must continue across it."""
    if side=='in':
        c['fadeIn']=0
        c.pop('audio_in',None);c.pop('transition',None)
        if c.get('effects'):c['effects']=[e for e in c['effects'] if not e['name'].endswith(' in')]
    else:
        c['fadeOut']=0
        c.pop('audio_out',None)

def _apply(project,ops):
    p=clone(project)
    for op in ops:
        action=op['action']
        c=next((i for i in p['clips'] if i['id']==op.get('id')),None)
        if action=='append':
            p['clips'].append(clip(p,op['media'],op['track'],op['at']))
        elif action=='mix':
            p['volumes'][op['track']]=op['volume']
        elif c is None: raise ValueError('Select a clip')
        elif action in ('roll','slide','slip','ripple_trim'):cut_neighbors(p,c,op)
        elif action=='remove_ranges':
            ranges=op['ranges']
            if not isinstance(ranges,list) or not 1<=len(ranges)<=5000:raise ValueError('Expected 1–5000 ranges')
            gaps,ripple,fade=op.get('gaps',False),op.get('ripple',True),op.get('fade',0)
            if type(gaps)!=bool or type(ripple)!=bool or type(fade)!=int or not 0<=fade<=30:raise ValueError('gaps and ripple are true or false, fade is 0 to 30 frames')
            if c.get('timing'):raise ValueError('Cut ranges out of a clip before its speed is changed')
            pieces=[]
            pos=removed=0
            for a,b in ranges+[[c['length'],c['length']]]:
                if type(a)!=int or type(b)!=int or not pos<=a<=b<=c['length']:raise ValueError('Invalid cut range')
                if a>pos:
                    piece=dict(deepcopy(c),id=uid() if pieces else c['id'],at=c['at']+pos-(0 if gaps else removed),start=c['start']+pos,length=a-pos)
                    if pos:soften(piece,'in');piece['fadeIn']=min(fade,(a-pos)//2)
                    if a<c['length']:soften(piece,'out');piece['fadeOut']=min(fade,(a-pos)//2)
                    pieces.append(piece)
                removed+=b-a
                pos=b
            if not pieces:raise ValueError('Would remove entire clip')
            for other in p['clips']:
                if ripple and not gaps and other['track']==c['track'] and other['at']>=c['at']+c['length']:other['at']-=removed
            i=p['clips'].index(c)
            p['clips'][i:i+1]=pieces
        elif action=='retime':timing.retime(c,op)
        elif action=='transition':
            if op.get('config') is None:c.pop('transition',None)
            else:c['transition']=deepcopy(op['config'])
        elif action=='automation':
            c.setdefault('keys',{})[op['property']]=deepcopy(op['keys'])
        elif action=='crossfade':
            from .automation import crossfade
            crossfade(p,op)
        elif action=='mask':
            if c['track'][0]!='V':raise ValueError('Select video')
            c['mask']=deepcopy(op['mask'])
        elif action=='ease':
            if op['ease'] is not None:
                from .motion import check_ease
                check_ease({op['property']:{str(op['frame']):op['ease']}},transform.KEYABLE)
            keys=c.get('keys',{}).get(op['property'],{});at=str(op['frame'])
            if at not in keys:raise ValueError('Set a key at this frame first')
            if op['ease'] in (None,'Linear'):c.get('ease',{}).get(op['property'],{}).pop(at,None)
            else:c.setdefault('ease',{}).setdefault(op['property'],{})[at]=op['ease']
        elif action=='grade':c['grade']=deepcopy(op['nodes'])
        elif action=='audio_fx':c['audio_fx']=deepcopy(op['items'])
        elif action=='effects':c['effects']=deepcopy(op['items'])
        elif action=='attributes':
            from . import bulk
            source=next((v for v in p['clips'] if v['id']==op.get('source')),None)
            if 'parts' in op or 'look' in op:
                if not source and 'look' not in op:raise ValueError('Missing source')
                parts=op.get('parts') or list(bulk.PARTS)
                if set(parts)-set(bulk.PARTS):raise ValueError('Parts: '+', '.join(bulk.PARTS))
                bulk.paste(c,bulk.look(source) if source else op['look'],parts)
            else:
                if not source:raise ValueError('Missing source')
                effects_copy(c,source,LIMITS)
        elif action=='duplicate':
            p['clips'].append(dict(deepcopy(c),id=uid(),at=op['at'],track=op.get('track',c['track'])))
        elif action=='split':
            n=op['at']-c['at']
            if not 0<n<c['length']:raise ValueError('Move the playhead inside the clip to split it.')
            # Each half owns its nested data. Only the outer edges keep their fades.
            right=dict(deepcopy(c),id=uid(),at=op['at'],start=c['start']+n,length=c['length']-n)
            soften(right,'in');soften(c,'out')
            c['length']=n
            p['clips'].insert(p['clips'].index(c)+1,right)
        elif action=='trim':
            left=op['left']
            if p['media'][c['media']]['kind']=='image' and c['start']+left<0:
                # Stills have no source limit. Shift their time base so keys stay on the same pictures.
                shift=-(c['start']+left);c['start']+=shift
                for item in (c,*c.get('effects',[])):
                    if item.get('keys') and item is c:c['keys']={k:{str(int(f)+shift):v for f,v in points.items()} for k,points in c['keys'].items()}
                    elif item.get('keys'):item['keys']={str(int(f)+shift):v for f,v in item['keys'].items()}
            c.update(start=c['start']+left,at=c['at']+left,length=c['length']-left-op['right'])
        elif action=='move': c.update(at=op['at'],track=op.get('track',c['track']))
        elif action=='keyframe' and op['key'] in KEYABLE:
            at=op['at']-c['at']
            if not 0<=at<c['length']:raise ValueError('Move the playhead inside the clip to set a key.')
            if op['key'] in transform.FIELDS:c['xform']=1
            points=c.setdefault('keys',{}).setdefault(op['key'],{})
            index=str(at+c['start'])
            if op['value'] is None:points.pop(index,None)
            else:points[index]=op['value']
        elif action=='key_move':
            points=c.get('keys',{}).get(op['key'],{});a,b=str(op['at']-c['at']+c['start']),str(op['to']-c['at']+c['start'])
            if a not in points:raise ValueError('There is no key at that frame.')
            if not 0<=op['to']-c['at']<c['length']:raise ValueError('Keep the key inside the clip.')
            if a!=b:
                if b in points:raise ValueError('Another key is already at that frame.')
                points[b]=points.pop(a);curve=c.get('ease',{}).get(op['key'],{})
                if a in curve:curve[b]=curve.pop(a)
        elif action=='set' and op['key'] in LIMITS: c[op['key']]=op['value']
        elif action=='set' and op['key'] in (*transform.FIELDS,'fit','uniform'):
            c.update({op['key']:op['value'],'xform':1})
        elif action=='transform':
            if c['track'][0]!='V':raise ValueError('Select a video clip or image to transform.')
            if op.get('reset'):transform.reset(c)
            changes=op.get('properties',{})
            if not set(changes)<=set(transform.ALL)|{'fit','uniform'}:raise ValueError('Unknown transform property. Use: '+', '.join((*transform.ALL,'fit','uniform')))
            x=None if op.get('at') is None else op['at']-c['at']
            if x is not None and not 0<=x<c['length']:raise ValueError('Move the playhead inside the clip to set a key.')
            c['xform']=1
            for k,value in changes.items():
                keys=c.get('keys',{}).get(k)
                if x is not None and k in transform.ALL and (keys or op.get('key')):
                    c.setdefault('keys',{}).setdefault(k,{})[str(x+c['start'])]=value
                else:c[k]=value
        elif action=='label':
            if op['color'] is None:c.pop('label',None)
            else:c['label']=op['color']
        elif action in ('delete','ripple'):
            p['clips'].remove(c)
            if action=='ripple':
                for i in p['clips']:
                    if i['track']==c['track'] and i['at']>=c['at']+c['length']: i['at']-=c['length']
        else: raise ValueError('Unsupported edit: '+str(action)[:40])
        if action in LOOKS and op is not ops[-1]:continue # Checked together at the end of the list.
        guard(project,p)
        validate(p)
    return p


def paired(p,c):
    if c and c.get('link'):
        return next((v for v in p['clips'] if v.get('link')==c['link'] and v['id']!=c['id']),None)

def verify_links(p):
    groups={}
    for c in p['clips']:
        if c.get('link'):groups.setdefault(c['link'],[]).append(c)
    for pair in groups.values():
        if len(pair)!=2 or {v.get('part') for v in pair}!={'audio','video'} or pair[0].get('timing')!=pair[1].get('timing') or any(pair[0][k]!=pair[1][k] for k in ('media','at','start','length')):
            raise ValueError('Would desynchronize linked clips. Unlink first.')
    return p

def counterpart(p,mate,track,at,length,ignore):
    """Follow a linked move to the same numbered track only where that track can take it."""
    target=mate['track'][0]+track[1:]
    if target in tracks(p) and target not in p.get('locked',[]) and free_start(p,target,at,length,ignore)==at:return target
    return mate['track']

def check_space(old,new):
    fresh=overlaps(new)-overlaps(old)
    if not fresh:return
    pair=next(iter(fresh))
    a,b=sorted((c for c in new['clips'] if c['id'] in pair),key=lambda c:c['at'])
    name=Path(new['media'][a['media']]['path']).name
    raise ValueError(f"Clips would overlap on {b['track']} at frame {b['at']} ({name} ends at {a['at']+a['length']}). Choose a gap, another track or use overwrite.")

LOOKS=('effects','audio_fx','set','label','attributes','keyframe','key_move','ease','grade','transition','transform','mask')
def together(ops):
    """Neighbouring operations that only change how clips look are applied and checked as one list. That keeps large selections fast."""
    out=[]
    for op in ops:
        if op['action'] in LOOKS:
            if out and type(out[-1])==list:out[-1].append(op)
            else:out.append([op])
        else:out.append(op)
    return out
def edit(project,ops):
    p=clone(project)
    for op in together(ops):
        LAST.project=None # Branches below change p in place.
        if type(op)==list:
            p=_apply(p,op);guard(project,p);verify_links(verified(p));continue
        action=op['action']
        c=next((v for v in p['clips'] if v['id']==op.get('id')),None)
        mate=paired(p,c)
        if action=='bulk':
            from . import bulk
            ops_,skipped=bulk.plan(p,op['ids'],op['change'])
            if not ops_ and skipped:raise ValueError(bulk.explain(skipped))
            if ops_:p=edit(p,ops_)
        elif action=='sequence':p=sequences.change(p,op)
        elif action=='layer':
            from .art import modify
            modify(p,op)
        elif action=='asset':
            from .library import operation
            p=operation(p,op)
        elif action=='tone':
            from .synth import modify
            modify(p,op)
        elif action=='track':manage(p,op)
        elif action in ('insert','overwrite','lift','extract'):splice(p,op)
        elif action=='shift_group':
            keys=set(op['ids']);links={v['link'] for v in p['clips'] if v['id'] in keys and v.get('link')}
            for v in p['clips']:
                if v['id'] in keys or v.get('link') in links:v['at']+=op['delta']
        elif action=='delete_group':
            keys=set(op['ids']);links={v['link'] for v in p['clips'] if v['id'] in keys and v.get('link')}
            p['clips']=[v for v in p['clips'] if v['id'] not in keys and v.get('link') not in links]
        elif action=='paste':
            items=deepcopy(op['clips'])
            if not items:raise ValueError('Copy a clip first.')
            first=min(v['at'] for v in items);links={}
            for v in items:
                v.update(id=uid(),at=v['at']-first+op['at'])
                v.pop('transition',None)
                if v.get('link'):v['link']=links.setdefault(v['link'],uid())
            counts=[v.get('link') for v in items]
            for v in items:
                if v.get('link') and counts.count(v['link'])!=2:v.pop('link')
            p['clips'].extend(items)
        elif action=='remove_media':
            if op['media'] not in p['media']:raise ValueError('That media is no longer in the project.')
            for body in (p,*p.get('sequences',{}).values()):
                used=[v for v in body['clips'] if v['media']==op['media']]
                stills=[v for v in body.get('layers',[]) if v.get('media')==op['media']]
                if (used or stills) and not op.get('clips'):raise ValueError(f'This media is used by {len(used)+len(stills)} timeline item(s).')
                body['clips']=[v for v in body['clips'] if v['media']!=op['media']]
                if stills:body['layers']=[v for v in body['layers'] if v.get('media')!=op['media']]
            p['media'].pop(op['media'])
        elif action=='caption' and op.get('mode') in ('set','remove'):
            cues=p.get('captions',[]);i=op.get('index')
            if type(i)!=int or not 0<=i<len(cues):raise ValueError('Unknown caption index')
            if op['mode']=='remove':cues.pop(i)
            else:cues[i]=dict(at=op['at'],stop=op['stop'],text=op['text'])
        elif action=='captions':p['captions']=[dict(at=c['at'],stop=c['stop'],text=c['text']) for c in op['cues']]
        elif action=='master':
            if type(op['volume'])!=int:raise ValueError('Volume is a whole number from 0 to 200.')
            p['master']=op['volume']
        elif action=='cover':
            if op['frame'] is None:p.pop('cover',None)
            else:p['cover']=op['frame']
        elif action=='media':
            m=p['media'].get(op['media'])
            if not m:raise ValueError('That media is no longer in the project.')
            for k in ('name','bin'):
                if k in op:
                    if not isinstance(op[k],str) or len(op[k])>80:raise ValueError('Names have up to 80 characters.')
                    if op[k].strip():m[k]=op[k].strip()
                    else:m.pop(k,None)
        elif action=='caption':
            p.setdefault('captions',[]).append(dict(at=op['at'],stop=op['stop'],text=op['text']))
        elif action=='caption_style':
            if op.get('style') is None:p.pop('caption_style',None)
            else:p['caption_style']=dict(op['style'])
        elif action=='beats':
            from .beats import check as check_beats
            check_beats(op['frames']);p['beats']=sorted(set(op['frames']))
            if not p['beats']:p.pop('beats')
        elif action=='ducking':
            if op.get('rule') is None:p.pop('ducking',None)
            else:
                from .ducking import rule
                r=op['rule']
                if not isinstance(r,dict) or 'sources' not in r:raise ValueError('rule needs sources, a list of audio tracks with the voice.')
                p['ducking']=rule(**r)
        elif action=='marker':
            p['markers']=sorted(set(p['markers'])-{op['at']} if op.get('mode')=='remove' else set(p['markers']+[op['at']]))
        elif action=='append':
            m=p['media'][op['media']]
            part=op.get('part')
            t=op['track']
            if t.startswith('A'):part='audio'
            v=clip(p,op['media'],t,op['at'])
            if part:v['part']=part
            p['clips'].append(v)
            if m['kind']=='video' and m['audio'] and not part:
                a=clip(p,v['media'],op.get('audio_track') or ('A'+t[1:] if 'A'+t[1:] in tracks(p) else 'A1'),v['at'])
                v['part']='video';a['part']='audio'
                v['link']=a['link']=uid()
                p['clips'].append(a)
        elif action=='unlink' and mate:
            c.pop('link');mate.pop('link')
        elif action=='link' and c and not mate:
            other=next((i for i in p['clips'] if i['id']==op['other']),None)
            if not other or other.get('link'):raise ValueError('Choose an unlinked companion')
            c['link']=other['link']=uid()
        elif mate and action in ('retime','split','move','trim','duplicate','delete','ripple','slip','slide','roll','ripple_trim','remove_ranges'):
            second=dict(op,id=mate['id'])
            if 'track' in op:
                second['track']=mate['track'] if c['track']==op['track'] else counterpart(p,mate,op['track'],op['at'],mate['length'],{c['id'],mate['id']} if action=='move' else set())
            before={v['id'] for v in p['clips']}
            p=_apply(p,[op,second])
            if action in ('split','duplicate','remove_ranges'):
                added=[v for v in p['clips'] if v['id'] not in before]
                for left,right in zip(added[:len(added)//2],added[len(added)//2:]):
                    left['link']=right['link']=uid()
        else:p=_apply(p,[op])
        guard(project,p)
        verify_links(validate(p) if action in ('split','duplicate','remove_ranges') else verified(p))
    if any(op['action'] in PLACING and not op.get('overlap') for op in ops):
        if project.get('sid','main')==p.get('sid','main'):check_space(project,p)
    return p
