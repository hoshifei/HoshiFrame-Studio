"""Batches of edit operations with references, exact error positions and a report of what changed."""
import difflib,math,re
from .project import edit,end,check_space,PLACING,LIMITS,validate
from . import transform
from .bulk import PARTS,DO,plan
from .dsp import SETTINGS

# action: required fields, optional fields, meaning. The documentation for agents is made from this table.
OPS={
'append':('media track at','part audio_track overlap','Place a whole media item. Video with sound also adds a linked audio clip. part video or audio takes one side.'),
'insert':('media at length targets','start','Insert a source range on 1–2 tracks and push later clips.'),'overwrite':('media at length targets','start only','Replace a range on 1–2 tracks with a source range. only=true touches no other track, so replacing only the sound keeps the picture and separates that pair.'),
'lift':('at length targets','','Clear a range.'),'extract':('at length targets','','Remove a range and close the gap.'),
'move':('id at','track overlap',''),'trim':('id left right','overlap','Frames removed from each side. Negative extends.'),'split':('id at','',''),
'delete':('id','',''),'ripple':('id','','Delete and close the gap.'),'delete_group':('ids','',''),'shift_group':('ids delta','overlap',''),'duplicate':('id at','track overlap',''),
'roll':('id delta','','Move the cut after this clip.'),'slide':('id delta','',''),'slip':('id delta','','Change the shown source range.'),'ripple_trim':('id side delta','',''),
'remove_ranges':('id ranges','gaps ripple fade','Cut clip-relative [start,end) ranges out. Every rest is its own clip. gaps=true leaves the holes, ripple=false does not move later clips of the track, fade: frames at the new edges.'),'retime':('id length','reverse freeze at pitch overlap','Change speed by giving a new length in frames.'),
'set':('id key value','','Keys: '+', '.join(LIMITS)+', x, y, scale_x, scale_y, crop_left, crop_right, crop_top, crop_bottom, fit. gain is percent: 100 = 0 dB, 200 = +6 dB, 1585 = +24 dB.'),
'transform':('id','properties reset at key','Several transform values at once. at + key=true sets keyframes.'),'keyframe':('id key at value','','value null removes.'),'key_move':('id key at to','','Move a key to another timeline frame with its easing.'),'ease':('id property frame ease','','frame is the source-based key index of the clip.'),
'effects':('id items','','Replaces the ordered effect stack. item: name, enabled, amount, params (names and limits in studio_catalog topic effects). Always give params, {} takes the defaults: such effects run on the graphics card. Without params the older, slower look is used.'),'grade':('id nodes','',''),'mask':('id mask','','{shape: Ellipse or Rectangle, x, y, width, height, feather, invert}, 0–1000 of the frame. null removes.'),'audio_fx':('id items','','Replaces the sound effects. item: name, enabled, amount 0-100, optional settings with exact values for '+', '.join(SETTINGS)+'.'),
'transition':('id','config','On the incoming clip. null removes. config: name, frames, align start|center|end, soft 0-100, ease true|false|in|out, reverse, vertical, blur 0-100 (motion blur), hold (repeat the edge frame when the source has no spare frames).'),'crossfade':('id','curve',''),'automation':('id property keys','',''),'attributes':('id','source parts look','Copy the look of clip source. parts: '+', '.join(PARTS)+'.'),
'bulk':('ids change','','One change for many clips, one undo step. change.do: '+'; '.join(f'{k}: {v}' for k,v in DO.items())+'. parts: '+', '.join(PARTS)+'. paste also takes preset, a name saved in the editor. Clips that cannot take it are listed under skipped with the reason.'),
'link':('id other','',''),'unlink':('id','',''),'label':('id color','','red, orange, yellow, green, teal, blue, pink, gray or null.'),'mix':('track volume','','0–200.'),'master':('volume','','0–200.'),
'track':('mode track','name','add, remove, up, down, rename, solo, mute, sync_tracks.'),'ducking':('rule','','Lower other sound while a voice speaks, as a live rule. rule: sources ["A2"], targets ["A1"] or null for all others, reduction 1-60 dB, threshold, attack, hold, release in seconds, enabled. null removes the rule.'),'marker':('at','mode','mode remove deletes it.'),'beats':('frames','',''),
'caption':('at stop text','mode index','mode set or remove with index edits an existing cue.'),'caption_style':('style','',''),'captions':('cues','','Replace all cues.'),'cover':('frame','','Thumbnail frame, null for automatic.'),
'layer':('mode','kind at length properties id ids property frame value ease template options composition source scene lines snap every keep format index name frames amount decay joint angles new do object text replace revision revisions note by stops seconds','See topic layers.'),
'tone':('mode','properties id','See topic audio.'),'asset':('name','at length id object values','Use an asset of the Creative Asset Library by name or ID. at for graphics, scenes and titles; id of a clip for effects, transitions and sound; id of a 3D layer for lights, cameras and particles, with object for materials. values changes what the asset offers.'),'paste':('clips at','overlap',''),'sequence':('mode','title sid','new, duplicate, rename, switch. Not together with other operations.'),'media':('media','name bin','Rename or sort a media reference.'),'remove_media':('media','clips','Files on disk stay.')}
LAYER={'add':'kind at length','set':'id properties','key':'id property frame value','ease':'id ease','group':'ids','ungroup':'id','split':'id frame','move':'id index','remove':'id','insert':'at','pulse':'id frames','sync':'id','layouts':'id stops','scene':'id do','pose':'id joint frame'}
LIMIT=300

class BatchError(ValueError):
    """Says which operation failed and how to correct it."""
    def __init__(self,index,op,message,property=None,received=None,expected=None,correction=None,line=None):
        self.detail={k:v for k,v in dict(operation=index,action=op.get('action') if isinstance(op,dict) else None,property=property,received=received,expected=expected,correction=correction,line=line).items() if v is not None}
        super().__init__(('The batch' if index is None else f'Operation {index}')+(f" ({op['action']})" if isinstance(op,dict) and isinstance(op.get('action'),str) else '')+': '+(f'Line {line}: ' if line else '')+message)

def ranges(kind,key):
    from .art import FIELDS
    from .motion import EXTRA
    return ((FIELDS|EXTRA) if kind=='layer' else (LIMITS|transform.FIELDS)).get(key)
def near(word,options):
    found=difflib.get_close_matches(str(word),list(options),1);return f'Use {found[0]}.' if found else None

def check(i,op):
    if not isinstance(op,dict):raise BatchError(i,op,'An operation is an object with an action.',received=str(op)[:60])
    action=op.get('action')
    if action not in OPS:raise BatchError(i,op,'Unknown action.',property='action',received=action,expected=sorted(OPS),correction=near(action,OPS))
    need,extra,about=OPS[action]
    if action=='layer':
        if op.get('mode') not in LAYER:raise BatchError(i,op,'Unknown layer mode.',property='mode',received=op.get('mode'),expected=list(LAYER),correction=near(op.get('mode'),LAYER))
        need+=' '+LAYER[op['mode']]
    for k in need.split():
        if k not in op:raise BatchError(i,op,f'{k} is missing.',property=k,expected=(need+(' optional: '+extra if extra else '')).strip(),correction=about or None)
    known={'action','as',*need.split(),*extra.split()}
    for k in op:
        if k not in known:raise BatchError(i,op,f'{k} is not used by this operation.',property=k,received=op[k] if type(op[k]) in (int,float,str,bool) else None,expected=sorted(known-{'action','as'}),correction=near(k,known))
    def number(key,value,kind):
        r=ranges(kind,key)
        if r and value is not None and (type(value) not in (int,float) or not math.isfinite(value) or not r[0]<=value<=r[1]):raise BatchError(i,op,f'{key} is outside its range.',property=key,received=value,expected=f'a number from {r[0]} to {r[1]}',correction=f'The default is {r[2]}.')
    if action in ('set','keyframe'):number(op['key'],op['value'],'clip')
    if action=='transform':
        for k,v in op.get('properties',{}).items():number(k,v,'clip')
    if action=='layer':
        if op['mode'] in ('add','set'):
            for k,v in op.get('properties',{}).items():number(k,v,'layer')
        if op['mode']=='key':number(op['property'],op['value'],'layer')
    for k in ('at','length','stop','frame','start'):
        if k in op and op[k] is not None and type(op[k])!=int:raise BatchError(i,op,f'{k} must be a whole frame number.',property=k,received=op[k],expected='whole sequence frames',correction=f'Use {round(op[k])}.' if type(op[k])==float and math.isfinite(op[k]) else 'Multiply seconds by the frame rate.')

def resolve(i,op,names):
    """Replace "$name" by the ID of an object made earlier in the same batch."""
    def one(v):
        if isinstance(v,str) and re.fullmatch(r'\$[\w.-]+',v):
            if v[1:] not in names:raise BatchError(i,op,'Unknown reference.',received=v,expected=['$'+k for k in list(names)[:20]],correction='Give an earlier operation "as":"'+v[1:].split('.')[0]+'".')
            return names[v[1:]]
        if isinstance(v,list) and len(v)<=600:return [one(x) for x in v]
        return v
    out={k:one(v) for k,v in op.items() if k!='as'}
    if op.get('action')=='layer' and isinstance(out.get('properties'),dict) and 'parent' in out['properties']:out['properties']=dict(out['properties'],parent=one(out['properties']['parent']))
    return out

FIELDS=('clips','layers','tones')
def by_id(p):return {v['id']:(name,v) for name in FIELDS for v in p.get(name,[])}
def report(old,new):
    """IDs and frames that differ between two states."""
    a,b=by_id(old),by_id(new);out=dict(created=[],modified=[],removed=[]);low,high=[],[]
    for k,(name,v) in b.items():
        if k not in a:out['created'].append(dict(id=k,type=name[:-1],at=v['at'],length=v['length'],**({'track':v['track']} if name=='clips' else {'kind':v.get('kind') or v.get('wave')})))
        elif a[k][1]!=v:out['modified'].append(k)
        else:continue
        for x in (v,a[k][1]) if k in a else (v,):low.append(x['at']);high.append(x['at']+x['length'])
    for k,(name,v) in a.items():
        if k not in b:out['removed'].append(k);low.append(v['at']);high.append(v['at']+v['length'])
    if any(old.get(k)!=new.get(k) for k in ('w','h','fps','master','volumes','mute','solo','tracks','burn','caption_style')):low,high=[0],[max(end(old),end(new))]
    cues=lambda p:{(c['at'],c['stop'],c['text']) for c in p.get('captions',[])}
    for c in cues(old)^cues(new):low.append(c[0]);high.append(c[1])
    out['changed_frames']=[min(low),max(high)] if low else None
    return out

def warnings(old,new):
    from pathlib import Path
    out=[];before=by_id(old);last=max((c['at']+c['length'] for c in new['clips']),default=0)
    for k,(name,v) in by_id(new).items():
        if k in before and before[k][1]==v:continue
        if name=='layers':
            if v['kind']=='Code':
                from .typing import notes
                out+=notes(v)
            if v['kind'] not in ('Camera','Group','Adjustment') and not v.get('parent') and not v['keys'].get('x') and not v['keys'].get('y') and not (-v['width']/2<v['x']<1000+v['width']/2 and -v['height']/2<v['y']<1000+v['height']/2):out.append(dict(code='outside_frame',id=k,message='This layer is outside the picture.'))
            if last and v['at']>=last:out.append(dict(code='after_end',id=k,message=f'This layer starts after the last clip ends at frame {last}.'))
        if name=='clips' and not Path(new['media'][v['media']]['path']).is_file():out.append(dict(code='missing_media',id=k,message='The source file is missing.'))
    return out[:20]

def run(project,ops,limit=LIMIT):
    """Apply all operations or none. Returns the new project and its report."""
    if not isinstance(ops,list) or not 1<=len(ops)<=limit:raise ValueError(f'Use 1–{limit} operations')
    p=project;names={};placing=False;skipped=[]
    for i,op in enumerate(ops):
        check(i,op)
        if op['action']=='sequence' and len(ops)>1:raise BatchError(i,op,'Change sequences in a batch of their own.')
        use=resolve(i,op,names)
        if op['action'] in PLACING:placing|=not op.get('overlap');use['overlap']=True
        try:
            if use['action']=='bulk':skipped+=[v|dict(operation=i) for v in plan(p,use['ids'],use['change'])[1]]
            q=edit(p,[use])
        except KeyError as exc:raise BatchError(i,op,f'{exc.args[0]} was not found.',received=str(exc.args[0])[:60]) from None
        except (TypeError,AttributeError,IndexError) as exc:raise BatchError(i,op,'A value has the wrong type.',received=str(exc)[:120]) from None
        except ValueError as exc:
            if 'id' in use and use['id'] not in by_id(p):raise BatchError(i,op,'No item has this ID.',property='id',received=op['id'],correction='Read IDs with inspect_timeline or inspect_scene.') from None
            raise BatchError(i,op,getattr(exc,'text',None) or str(exc),line=getattr(exc,'line',None)) from None
        if op.get('as'):
            fresh=[v['id'] for name in FIELDS for v in q.get(name,[]) if v['id'] not in by_id(p)];key=str(op['as']).lstrip('$')
            if not re.fullmatch(r'[\w-]{1,40}',key):raise BatchError(i,op,'A reference name has letters, digits, - and _.',property='as',received=op['as'])
            if fresh:
                names[key]=fresh[0]
                for n,v in enumerate(fresh):names[f'{key}.{n}']=v
                sound=next((c['id'] for c in q['clips'] if c['id'] in fresh[1:] and c.get('part')=='audio'),None)
                if sound:names[key+'.audio']=sound
        p=q
    if placing and project.get('sid','main')==p.get('sid','main'):
        try:check_space(project,p)
        except ValueError as exc:raise BatchError(None,None,str(exc),correction='The whole batch was checked together. Set overlap=true on every operation in the batch that places clips, and only when clips may cover each other.') from None
    return p,report(project,p)|dict(references=names,warnings=warnings(project,p))|({'skipped':skipped} if skipped else {})
