"""Active sequence stays at the root for v1 compatibility. Inactive bodies reference the same media table."""
from copy import deepcopy
from uuid import uuid4
SHARED=('version','fps','ntsc','media','skills','order','sequences')
def identity(p):return p.get('sid','main')
def title(p):return p.get('title','Sequence 01')
def body(p):return {k:v for k,v in p.items() if k not in SHARED}
def items(p):
    active=identity(p)
    pool=p.get('sequences',{})
    return [(s,title(p if s==active else pool[s])) for s in p.get('order',[active])]

def project(p,key):
    if key==identity(p):return p
    other=dict(p.get('sequences',{}))
    target=other.pop(key)
    other[identity(p)]=body(p)
    shared={k:p[k] for k in SHARED if k in p}
    shared['sequences']=other
    return shared|target

def change(p,op):
    from .project import new
    mode=op['mode']
    if mode=='rename':
        p['title']=op['title'];return p
    if mode=='switch':return project(p,op['sid'])
    if mode not in ('new','duplicate'):raise ValueError('Unknown sequence mode')
    sid=uuid4().hex
    previous=identity(p)
    p.setdefault('sid',previous)
    p.setdefault('order',[previous]).append(sid)
    p['match_first']=False
    item=deepcopy(body(p)) if mode=='duplicate' else body(new(p['w'],p['h'],p['fps']))
    item.update(sid=sid,title=op['title'])
    p.setdefault('sequences',{})[sid]=item
    return project(p,sid)

def validate_all(p,validate):
    if not p.get('sequences') and not p.get('order'):
        if any(v['kind']=='Sequence' for v in p.get('layers',[])):raise ValueError('No nested sequence available')
        if not isinstance(title(p),str) or not 1<=len(title(p))<=80:raise ValueError('Name must be 1–80 characters')
        return
    pool=p.get('sequences',{})
    if not isinstance(pool,dict) or len(pool)>15 or identity(p) in pool:raise ValueError('Up to sixteen sequences')
    if len(p['order'])!=len(pool)+1 or set(p['order'])!=set(pool)|{identity(p)}:raise ValueError('Invalid sequence order')
    shared={k:p[k] for k in SHARED if k in p and k not in ('order','sequences')}
    for sid,item in pool.items():
        if identity(item)!=sid or any(k in item for k in SHARED):raise ValueError('Invalid sequence body')
        validate(shared|item,False)
    graph={}
    for sid,item in (pool|{identity(p):p}).items():
        if not isinstance(title(item),str) or not 1<=len(title(item))<=80:raise ValueError('Name must be 1–80 characters')
        graph[sid]=[v['sequence'] for v in item.get('layers',[]) if v['kind']=='Sequence']
    def walk(sid,path):
        if sid not in graph or sid in path or len(path)>4:raise ValueError('Missing, cyclic or excessively deep nested sequence')
        count=1
        for dep in graph[sid]:
            count+=walk(dep,path|{sid})
            if count>32:raise ValueError('Too many nested instances')
        return count
    for sid in graph:walk(sid,set())
