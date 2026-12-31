"""Track IDs survive renames and reordering. Legacy projects use the default layout."""
import re
from copy import deepcopy
from uuid import uuid4
DEFAULT=['V2','V1','A1','A2']

def tracks(p):
    return p.get('tracks',DEFAULT)

def validate_tracks(p):
    ids=tracks(p)
    if not isinstance(ids,list) or not 2<=len(ids)<=32 or not {'V1','A1'}<=set(ids) or len(set(ids))!=len(ids):
        raise ValueError('Keep V1 and A1 and at most 32 distinct tracks')
    if any(not re.fullmatch('[VA][1-9][0-9]{0,2}',k) for k in ids) or ids!=sorted(ids,key=lambda k:k[0]=='A'):
        raise ValueError('Video tracks must be above audio')
    for k in ids:
        if type(p['volumes'][k])!=int or not 0<=p['volumes'][k]<=200:raise ValueError('Invalid volume')
    for k,name in p.get('names',{}).items():
        if k not in ids or not isinstance(name,str) or len(name)>36:raise ValueError('Invalid track name')
    for field in ['solo','sync_tracks']:
        if any(k not in ids for k in p.get(field,[])):raise ValueError('Unknown track')

def manage(p,op):
    ids=p['tracks']=list(tracks(p))
    t=op['track'];mode=op['mode']
    if mode=='add':
        if t in ids:raise ValueError('Track already exists')
        ids.insert(0 if t.startswith('V') else len(ids),t)
        p['volumes'][t]=100
        return
    if t not in ids:raise ValueError('Unknown track')
    if mode=='remove':
        if t in ('V1','A1') or t in p.get('locked',[]) or any(i['track']==t for i in p['clips']):
            raise ValueError('Only empty unlocked secondary tracks can be removed')
        ids.remove(t)
        if t not in DEFAULT:p['volumes'].pop(t)
        p.get('names',{}).pop(t,None)
        for field in ['mute','solo','sync_tracks']:
            if t in p.get(field,[]):p[field].remove(t)
    elif mode in ('up','down'):
        i=ids.index(t);j=i+(1 if mode=='down' else -1)
        if not 0<=j<len(ids) or ids[j][0]!=t[0]:raise ValueError('End of track group')
        ids[i],ids[j]=ids[j],ids[i]
    elif mode=='rename':p.setdefault('names',{})[t]=op['name']
    elif mode in ('solo','mute','sync_tracks'):
        p[mode]=sorted(set(p.get(mode,[]))^{t})
    else:raise ValueError('Unknown track operation')

def scope(p,targets):
    result=set(targets)
    if not result<=set(tracks(p)):raise ValueError('There is no track '+', '.join(sorted(result-set(tracks(p))))+'. Add it first.')
    for c in p['clips']:
        if c['track'] in result and c.get('link'):
            result.update(v['track'] for v in p['clips'] if v.get('link')==c['link'])
    return result

def splice(p,op):
    mode=op['action']
    at=op['at'];length=op['length']
    if not all(type(i)==int and 0<=i<=10000000 for i in (at,length)) or length==0:raise ValueError('Invalid edit range')
    insert=mode=='insert'
    stop=at+(0 if insert else length)
    delta=length if insert else -length if mode=='extract' else 0
    only=mode=='overwrite' and bool(op.get('only'))
    targets=scope(p,op['targets']+p.get('sync_tracks',[])) if not only else set(op['targets'])
    if only:
        if not targets<=set(tracks(p)):raise ValueError('There is no track '+', '.join(sorted(result-set(tracks(p))))+'. Add it first.')
        # Replacing only the picture or only the sound leaves the other half of a linked clip as it is, on its own.
        hit={c['link'] for c in p['clips'] if c.get('link') and c['track'] in targets and c['at']<stop and c['at']+c['length']>at}
        kept={c['link'] for c in p['clips'] if c.get('link') in hit and c['track'] not in targets}
        for c in p['clips']:
            if c.get('link') in kept:c.pop('link')
    if not targets:raise ValueError('Choose target tracks')
    from .project import soften
    output=[];links={}
    for c in p['clips']:
        a=c['at'];b=a+c['length']
        if c['track'] not in targets or b<=at:output.append(c);continue
        if a>=stop:
            c['at']+=delta;output.append(c);continue
        if a<at:
            left=dict(c,length=at-a);soften(left,'out');output.append(left)
        if b>stop:
            right=dict(deepcopy(c),start=c['start']+stop-a,length=b-stop,at=stop+delta)
            soften(right,'in')
            if a<at:
                right['id']=uuid4().hex
                if c.get('link'):right['link']=links.setdefault(c['link'],uuid4().hex)
            output.append(right)
    p['clips']=output
    if mode in ('lift','extract'):return
    from .project import clip
    key=op['media'];m=p['media'][key]
    order=op['targets']
    if len(order)!=len(set(order)) or not 1<=len(order)<=2:raise ValueError('Choose a video and/or audio track')
    link=uuid4().hex if len(order)==2 else None
    for t in order:
        item=clip(p,key,t,at)
        item.update(start=op.get('start',0),length=length,part='audio' if t[0]=='A' else 'video')
        if link:item['link']=link
        p['clips'].append(item)
