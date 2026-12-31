"""One change for many clips. The editor and the agents share this, so both skip the same clips for the same reasons."""
from copy import deepcopy
from pathlib import Path
from .shaders import starter,carry,ShaderError
from . import fx,transform

PARTS={'effects':('effects',),'color':('grade','brightness','contrast','saturation'),'transform':('x','y','scale','scale_x','scale_y','rotation','anchor_x','anchor_y','crop_left','crop_right','crop_top','crop_bottom','fit','uniform','xform'),
    'opacity':('opacity','blur'),'fades':('fadeIn','fadeOut'),'sound':('gain','pan','audio_fx'),'mask':('mask',),'transition':('transition',),'label':('label',)}
VIDEO=('effects','color','transform','opacity','mask','transition')
DO={'add':'name (effect, audio effect or transition), optional amount, params, frames. Custom shader and Shader transition also take code and files','edit':'name, and amount, params, enabled, code or files. Changes this effect on every clip that has it.','remove':'optional name. Without it all effects go.',
    'enable':'enabled, optional name','reset':'parts','paste':'source (clip ID) or look, optional parts','set':'properties, optional relative:true','label':'color'}

def clip(p,key):return next((c for c in p['clips'] if c['id']==key),None)
def title(p,c):return f"{Path(p['media'][c['media']]['path']).name} on {c['track']}"

def look(c):
    """Everything that can be pasted, with keyframes counted from the start of the clip."""
    out={k:deepcopy(c[k]) for fields in PARTS.values() for k in fields if k in c};base=c['start'];move=lambda points:{str(int(f)-base):v for f,v in points.items()}
    out['keys']={k:move(v) for k,v in c.get('keys',{}).items() if v};out['ease']={k:move(v) for k,v in c.get('ease',{}).items() if v}
    for item in out.get('effects',[]):shift(item,-base)
    out['of']='sound' if c['track'][0]=='A' else 'picture';return out
def shift(item,by):
    if item.get('keys'):item['keys']={str(int(f)+by):v for f,v in item['keys'].items() if int(f)+by>=0 or by<0}
    if item.get('pkeys'):item['pkeys']={k:{str(int(f)+by):v for f,v in points.items() if int(f)+by>=0 or by<0} for k,points in item['pkeys'].items()}

def paste(c,look,parts):
    """Put the chosen parts of a look on a clip, in place."""
    sound=c['track'][0]=='A';parts=[k for k in parts if (k not in VIDEO if sound else k!='sound')]
    look=deepcopy(look);room=range(c['start'],c['start']+c['length'])
    for part in parts:
        for k in PARTS[part]:
            if k in look:c[k]=look[k]
            else:c.pop(k,None)
            for group in ('keys','ease'):
                points={str(int(f)+c['start']):v for f,v in look.get(group,{}).get(k,{}).items() if int(f)+c['start'] in room};mine=c.get(group,{})
                if points and (group=='keys' or k in c.get('keys',{})):c.setdefault(group,{})[k]=points
                else:mine.pop(k,None)
        if part=='effects':
            for item in c.get('effects',[]):shift(item,c['start'])
    from .project import LIMITS
    for k,(_,_,default) in LIMITS.items():c.setdefault(k,default)

def plan(p,ids,change):
    """Operations for all clips that can take the change, and the others with the reason."""
    from .project import edit,paired
    from .registry import REGISTRY
    if not isinstance(change,dict) or change.get('do') not in DO:raise ValueError('change.do is one of: '+', '.join(DO))
    if not isinstance(ids,(list,tuple,set)) or not ids:raise ValueError('Select one or more clips.')
    do=change['do'];ops=[];skipped=[];done=set();order=[c for c in p['clips'] if c['id'] in set(ids)];missing=set(ids)-{c['id'] for c in order}
    if missing:raise ValueError('No clip has this ID: '+', '.join(sorted(missing))[:80])
    name=change.get('name');meta=REGISTRY.get(name) if name else None
    if name and not meta:raise ValueError(f'{name} is not an effect or transition.')
    if do in ('add','edit') and not meta:raise ValueError('Name an effect or transition.')
    kind=meta['kind'] if meta else None;parts=change.get('parts') or (['effects','color','transform','opacity','sound','fades'] if do=='paste' else ['effects','sound'])
    if set(parts)-set(PARTS):raise ValueError('Parts: '+', '.join(PARTS))
    if do=='paste':
        source=change.get('look')
        if source is None:
            c=clip(p,change.get('source'))
            if not c:raise ValueError('The clip to copy from no longer exists.')
            source=look(c)
    def leave(c,why):skipped.append(dict(id=c['id'],name=title(p,c),reason=why))
    for c in order:
        sound=c['track'][0]=='A'
        if c['track'] in p.get('locked',[]):leave(c,'its track is locked');continue
        if kind=='audio_fx' and not sound:
            mate=paired(p,c)
            if not mate:leave(c,'it has no sound clip');continue
            if mate['id'] in done:continue
            c=mate;sound=True
            if c['track'] in p.get('locked',[]):leave(c,'its track is locked');continue
        elif kind in ('effects','transition') and sound:
            # The linked picture in the same selection already takes it.
            if not (paired(p,c) and paired(p,c)['id'] in ids):leave(c,'it is a sound clip')
            continue
        if c['id'] in done:continue
        done.add(c['id'])
        try:new=one(p,c,change,do,name,meta,kind,sound,parts,source if do=='paste' else None)
        except ValueError as exc:leave(c,str(exc));continue
        if new:ops+=new
    if ops:
        try:edit(p,ops)
        except ValueError:
            # Find the clips that cannot take it. The rest still changes.
            q=p;good=[]
            for op in ops:
                try:q=edit(q,[op]);good.append(op)
                except ValueError as exc:
                    c=clip(p,op['id'])
                    if not any(v['id']==c['id'] for v in skipped):leave(c,str(exc))
            ops=good
    return ops,skipped

def with_text(item,change):
    """Text, parameters and pictures of a custom shader out of a change."""
    out={}
    if 'code' in change:
        if 'code' not in item:raise ValueError('Only Custom shader and Shader transition have code.')
        try:out=carry(item,change['code'])
        except ShaderError as exc:raise ValueError(f'Shader line {exc.line}: {exc.text}' if exc.line else 'Shader: '+exc.text) from None
    if 'code' in item:
        if change.get('params'):out['params']=out.get('params',item.get('params',{}))|change['params']
        if 'files' in change:out['files']=change['files']
    return out
def one(p,c,change,do,name,meta,kind,sound,parts,source):
    """Operations for one clip. A ValueError is the reason to skip it."""
    from .project import LIMITS
    stack=deepcopy(c.get('audio_fx' if sound else 'effects',[]));field='audio_fx' if sound else 'effects';me=c['id']
    if do=='add':
        if kind=='transition':
            before=next((v for v in p['clips'] if v['track']==c['track'] and v['at']+v['length']==c['at']),None)
            if not before:raise ValueError('no clip touches its start')
            return [dict(action='transition',id=me,config=dict(name=name,frames=change.get('frames',meta['default']),align=change.get('align','center'),soft=change.get('soft',10),ease=change.get('ease',True),reverse=change.get('reverse',False))|starter(name)|with_text(starter(name),change)|{k:change[k] for k in ('vertical','hold','blur') if k in change})]
        if len(stack)>=16:raise ValueError('it already has 16 effects')
        item=fx.item(name) if name in fx.SPEC else dict(name=name,amount=meta['default'],enabled=True)
        if 'amount' in change:item['amount']=change['amount']
        if 'code' in item or 'code' in change:item=item|with_text(item,change)
        elif change.get('params'):item['params']=item.get('params',{})|change['params']
        return [dict(action=field,id=me,items=stack+[item])]
    if do=='edit':
        if kind=='transition':
            if (c.get('transition') or {}).get('name')!=name:raise ValueError('it does not have '+name)
            new=with_text(c['transition'],change);old={k:v for k,v in c['transition'].items() if k not in ('code','params','pkeys','files')} if 'code' in change else c['transition']
            return [dict(action='transition',id=me,config=old|new|{k:change[k] for k in ('frames','align','soft','ease','reverse','vertical','hold','blur') if k in change})]
        found=[i for i in stack if i['name']==name]
        if not found:raise ValueError('it does not have '+name)
        item=found[min(change.get('which',0),len(found)-1)]
        for k in ('amount','enabled'):
            if k in change:item[k]=change[k]
        if 'code' in item or 'code' in change:
            new=with_text(item,change)
            if 'code' in change:
                for k in ('code','params','pkeys','files'):item.pop(k,None)
            item.update(new)
        elif change.get('params'):
            if 'params' not in item:raise ValueError(name+' uses a single amount here')
            item['params']|=change['params']
        return [dict(action=field,id=me,items=stack)]
    if do in ('remove','enable'):
        if kind=='transition' or do=='remove' and not name and c.get('transition') and 'transition' in change.get('parts',[]):
            if not c.get('transition'):raise ValueError('it has no transition')
            return [dict(action='transition',id=me,config=None)]
        if not stack or name and not any(i['name']==name for i in stack):raise ValueError('it has no '+(name or 'effects'))
        if do=='remove':items=[i for i in stack if name and i['name']!=name]
        else:
            if type(change.get('enabled'))!=bool:raise ValueError('enabled is true or false')
            items=[i|dict(enabled=change['enabled']) if not name or i['name']==name else i for i in stack]
        return [dict(action=field,id=me,items=items)] if items!=stack else []
    if do in ('reset','paste'):
        usable=[k for k in parts if (k not in VIDEO if sound else k!='sound')]
        if not usable:raise ValueError('it is a sound clip' if sound else 'it is a picture clip')
        if do=='paste' and source.get('of')=='sound' and not sound:usable=[k for k in usable if k in ('fades','label')]
        elif do=='paste' and source.get('of')=='picture' and sound:usable=[k for k in usable if k in ('fades','label')]
        if not usable:raise ValueError('picture and sound settings do not mix')
        return [dict(action='attributes',id=me,look=source if do=='paste' else {},parts=usable)]
    if do=='set':
        props=change.get('properties')
        if not isinstance(props,dict) or not props:raise ValueError('properties is missing')
        ranges=LIMITS|transform.FIELDS;out=[]
        for k,v in props.items():
            if k in ('fit','uniform'):
                if sound:raise ValueError('it is a sound clip')
            elif k not in ranges:raise ValueError(f'{k} is not a clip property')
            elif k in ('gain','pan') and not sound:raise ValueError('it is a picture clip')
            elif sound and k not in ('gain','pan','fadeIn','fadeOut'):raise ValueError('it is a sound clip')
            elif change.get('relative'):v=min(ranges[k][1],max(ranges[k][0],round(c.get(k,ranges[k][2])+v,3)));v=int(v) if v==int(v) else v
            at=change.get('at');keyed=c.get('keys',{}).get(k)
            if keyed:
                if at is None or not c['at']<=at<c['at']+c['length']:raise ValueError(f'{k} is animated. Move the playhead inside the clip.')
                out.append(dict(action='keyframe',id=me,key=k,at=at,value=v))
            else:out.append(dict(action='transform',id=me,properties={k:v}) if k in transform.ALL and not sound or k in ('fit','uniform') else dict(action='set',id=me,key=k,value=v))
        return out
    if do=='label':return [dict(action='label',id=me,color=change.get('color'))]

def explain(skipped):
    """One line for people about clips that stayed as they were."""
    if not skipped:return ''
    reasons={}
    for v in skipped:reasons.setdefault(v['reason'],[]).append(v['name'])
    return f"{len(skipped)} clip{'s' if len(skipped)>1 else ''} skipped: "+'; '.join(f"{names[0]}{f' and {len(names)-1} more' if len(names)>1 else ''}, {why.rstrip('.')}" for why,names in list(reasons.items())[:3])+'.'
