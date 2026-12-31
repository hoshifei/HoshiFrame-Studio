"""Edits use integer frame offsets. All callers commit only validated snapshots."""
from copy import deepcopy

def cut_neighbors(p,c,op):
    track=c['track']
    group=sorted((v for v in p['clips'] if v['track']==track),key=lambda v:v['at'])
    i=group.index(c)
    before=group[i-1] if i else None
    after=group[i+1] if i+1<len(group) else None
    delta=op['delta']
    if type(delta)!=int:raise ValueError('Use whole frames')
    mode=op['action']
    if mode=='slip':
        c['start']+=delta
        return
    if mode=='ripple_trim':
        side=op['side']
        if side not in ('left','right'):raise ValueError('Unknown side')
        if side=='left':c['start']+=delta
        c['length']-=delta
        for item in group[i+1:]:item['at']-=delta
        return
    if not after or after['at']!=c['at']+c['length']:
        raise ValueError('Requires a touching next clip')
    if mode=='slide':
        if not before or before['at']+before['length']!=c['at']:
            raise ValueError('Requires a touching previous clip')
        before['length']+=delta
        c['at']+=delta
    else:c['length']+=delta
    after['at']+=delta
    after['start']+=delta
    after['length']-=delta

def effects_copy(c,source,limits):
    from .transform import FIELDS
    for key in (*limits,*FIELDS,'fit','uniform','xform','effects','grade','audio_fx'):
        if key in source:c[key]=deepcopy(source[key])
        else:c.pop(key,None)

def guard(old,new):
    if old.get('sid','main')!=new.get('sid','main'):
        saved=new.get('sequences',{}).get(old.get('sid','main'))
        if not saved or saved['clips']!=old['clips']:raise ValueError('Sequence switch must preserve prior content')
        return
    for track in old.get('locked',[]):
        def entries(p):return [c for c in p['clips'] if c['track']==track]
        if entries(old)!=entries(new) or old['volumes'][track]!=new['volumes'][track]:
            raise ValueError('Track '+track+' is locked. Unlock it from its track header first.')

def overlaps(p):
    """Pairs of clip IDs sharing time on one track."""
    groups={};found=set()
    for c in p['clips']:groups.setdefault(c['track'],[]).append(c)
    for group in groups.values():
        active=[]
        for c in sorted(group,key=lambda v:v['at']):
            active=[v for v in active if v['at']+v['length']>c['at']]
            found.update(frozenset((v['id'],c['id'])) for v in active)
            active.append(c)
    return found

def free_start(p,track,at,length,ignore=()):
    """Closest start where a clip of this length fits without covering another."""
    at=max(0,at)
    busy=sorted((c['at'],c['at']+c['length']) for c in p['clips'] if c['track']==track and c['id'] not in ignore)
    options=[];edge=0
    for a,b in busy+[(float('inf'),0)]:
        if a-edge>=length:options.append(min(max(at,edge),a-length))
        edge=max(edge,b)
    return int(min(options,key=lambda n:(abs(n-at),n)))

def snap_edges(p,ignore=(),extra=()):
    extra=(*extra,*p.get('beats',()))
    edges={0,*p['markers'],*extra}
    for c in p['clips']:
        if c['id'] not in ignore:edges.update((c['at'],c['at']+c['length']))
    return edges

def snap_offset(edges,points,threshold):
    """Smallest shift that puts one of the points on an edge, or zero, and that edge."""
    best=min(((e-n,e) for e in edges for n in points),key=lambda t:(abs(t[0]),t[1]),default=(0,None))
    return best if abs(best[0])<=threshold else (0,None)

def nearest(p,clip,at,threshold,extra=()):
    edges=snap_edges(p,{clip['id']},extra)
    targets=[e-n for e in edges for n in (0,clip['length']) if e>=n]
    best=min(targets,key=lambda t:(abs(t-at),t))
    return best if abs(best-at)<=threshold else at
