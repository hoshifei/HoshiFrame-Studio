"""Movement stored in model files: moving parts, skeletons and changing shapes. Worked out with arithmetic, nothing of the file is executed."""
import math
import numpy as np
from . import scene_shapes as shapes
from .scene_language import SceneError

LIMIT=300_000      # Corners that may be moved for each picture.
def turn(q):
    q=np.asarray(q,float);q=q/np.maximum(1e-12,np.linalg.norm(q,axis=-1,keepdims=True));x,y,z,w=np.moveaxis(q,-1,0)
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(*q.shape[:-1],3,3)
def sample(channel,t):
    """The value of one channel at a time. Turns take the short way."""
    T,V,how,path=channel;n=len(T);t=min(max(t,float(T[0])),float(T[-1]));i=int(np.searchsorted(T,t,'right'))-1;i=min(max(i,0),n-1);j=min(i+1,n-1);d=float(T[j]-T[i]);k=(t-float(T[i]))/d if d>0 else 0.
    if how=='CUBICSPLINE':
        a,b=V[i],V[j];v=(2*k**3-3*k*k+1)*a[1]+(k**3-2*k*k+k)*d*a[2]+(-2*k**3+3*k*k)*b[1]+(k**3-k*k)*d*b[0];return v
    if how=='STEP' or i==j:return V[j] if k>=1 else V[i]
    a,b=V[i],V[j]
    if path!='rotation':return a+(b-a)*k
    c=float(a@b)
    if c<0:b,c=-b,-c
    if c>.9995:return a+(b-a)*k
    w=math.acos(c);return (math.sin((1-k)*w)*a+math.sin(k*w)*b)/math.sin(w)
def collect(doc,read):
    """Clips, nodes and skeletons of a file, with a list of what is not supported."""
    notes=set();clips=[]
    for i,a in enumerate(doc.get('animations',[])[:200]):
        rows=[];end=0.
        for c in a.get('channels',[]):
            path=c['target'].get('path');node=c['target'].get('node')
            if path not in ('translation','rotation','scale','weights') or node is None:notes.add('Animated materials and lights are left out.');continue
            s=a['samplers'][c['sampler']];T=read(s['input']).astype(float).ravel();V=read(s['output']).astype(float);how=s.get('interpolation','LINEAR');n=len(T)
            if not n or not np.isfinite(V).all() or (np.diff(T)<0).any():raise ValueError('The animation of this model is damaged.')
            V=V.reshape((n,3,-1) if how=='CUBICSPLINE' else (n,-1));rows.append((node,path,(T,V,how,path)));end=max(end,float(T[-1]))
        if rows:clips.append(dict(name=str(a.get('name') or f'Clip {i+1}')[:60],length=end,rows=rows))
    nodes=[dict(t=np.array(n.get('translation',(0,0,0)),float),r=np.array(n.get('rotation',(0,0,0,1)),float),s=np.array(n.get('scale',(1,1,1)),float),m=np.array(n['matrix'],float).reshape(4,4).T if 'matrix' in n else None,kids=list(n.get('children',[])),w=n.get('weights')) for n in doc.get('nodes',[])]
    skins=[dict(joints=list(s['joints']),back=read(s['inverseBindMatrices']).astype(float).reshape(-1,4,4).transpose(0,2,1) if 'inverseBindMatrices' in s else np.tile(np.eye(4),(len(s['joints']),1,1))) for s in doc.get('skins',[])]
    roots=set(range(len(nodes)))-{k for n in nodes for k in n['kids']};return dict(clips=clips,nodes=nodes,skins=skins,roots=sorted(roots),notes=notes,fit={})
def places(book,clip,t):
    """The world matrix of each node and the weights of its shapes at a time."""
    now={}
    for node,path,c in clip['rows'] if clip else ():
        if 0<=node<len(book['nodes']):now.setdefault(node,{})[path]=sample(c,t)
    W=[None]*len(book['nodes']);weights={}
    todo=[(r,np.eye(4)) for r in book['roots']]
    while todo:
        i,M=todo.pop();n=book['nodes'][i];q=now.get(i,{})
        if W[i] is not None:continue
        if n['m'] is not None and not q:L=n['m']
        else:L=np.eye(4);L[:3,:3]=turn(q.get('rotation',n['r']))*q.get('scale',n['s']);L[:3,3]=q.get('translation',n['t'])
        W[i]=M@L;todo+=[(k,W[i]) for k in n['kids']]
        if 'weights' in q or n['w'] is not None:weights[i]=np.asarray(q.get('weights',n['w']),float)
    return W,weights
def moved(part,book,W,weights):
    """Corners of one part at the places of its skeleton and shapes."""
    r=part['rig'];p,n=r['p'],r['n'];w=weights.get(r['node'],r['weights'])
    if r['shapes'] and w is not None:
        p=p.copy();n=n.copy()
        for (dp,dn),x in zip(r['shapes'],w):
            if abs(x)>1e-5:
                p+=dp*x
                if dn is not None:n+=dn*x
    if r['skin'] is not None:
        s=book['skins'][r['skin']];J=np.stack([W[j] if W[j] is not None else np.eye(4) for j in s['joints']])@s['back'][:len(s['joints'])];j=np.minimum(r['joints'],len(J)-1);M=np.einsum('nk,nkab->nab',r['share'],J[j]);p=np.einsum('nab,nb->na',M[:,:3,:3],p)+M[:,:3,3];n=np.einsum('nab,nb->na',M[:,:3,:3],n);f=r['f']
    else:
        M=W[r['node']];f=r['f'];n=n@np.linalg.pinv(M[:3,:3]);p=p@M[:3,:3].T+M[:3,3]
        if np.linalg.det(M[:3,:3])<0:f=f[:,::-1]
    return p,n,f
def book_of(path):
    parts=shapes.model(path)[1];return parts,next((p['book'] for p in parts if p.get('book')),None)
def clip_of(path,p):
    parts,book=book_of(path);name=p.get('animation','');clips=book['clips'] if book else []
    if not clips:raise SceneError('This model file has no animation. Move the model with its position and rotation.')
    clip=clips[0] if name.lower()=='first' else next((c for c in clips if c['name'].lower()==name.lower()),None)
    if clip is None:raise SceneError(f'There is no animation “{name}” in this model. It has: '+', '.join(c['name'] for c in clips[:20]))
    if sum(len(q['rig']['p']) for q in parts if q.get('rig'))>LIMIT:raise SceneError(f'This model is too large to be animated. At most {LIMIT:,} corners.')
    return parts,book,clip
def when(p,view,clip):
    """Second inside of the clip."""
    get=lambda n,d:value_(p.get(n,d),view);a=min(p.get('trim_start') or 0.,clip['length']);b=p.get('trim_end');b=clip['length'] if b is None else min(b,clip['length'])
    if b<=a:return a
    t=view.t*get('animation_speed',1.)+p.get('animation_offset',0.);span=b-a
    return a+(t%span if p.get('loop',True) else min(max(t if get('animation_speed',1.)>=0 else span+t,0.),span))
def value_(v,view):
    from .scene_language import value
    return value(v,view.env)
def fitted(book,parts,clip,start):
    """Middle and size of the first pose. A skeleton can have another size than the resting corners."""
    key=(clip['name'],round(start,4))
    if key not in book['fit']:
        W,w=places(book,clip,start);q=[moved(x,book,W,w)[0] for x in parts if x.get('rig')];low=np.min([x.min(0) for x in q],0);high=np.max([x.max(0) for x in q],0);book['fit'][key]=((low+high)/2,1/max(1e-9,float((high-low).max())))
    return book['fit'][key]
def pose(path,p,view):
    """The parts of a model at this moment, in the same order as the parts of the file."""
    parts,book,clip=clip_of(path,p);t=when(p,view,clip);mid,k=fitted(book,parts,clip,min(p.get('trim_start') or 0.,clip['length']));W,w=places(book,clip,t);out=[]
    for x in parts:
        if not x.get('rig'):out.append(None);continue
        q,n,f=moved(x,book,W,w);out.append(shapes.mesh((q-mid)*k,shapes.unit(n),x['rig']['uv'],f))
    return out
def about(path):
    """What a model file offers, for the editor and for agents."""
    parts,book=book_of(path);out=dict(parts=len(parts),corners=sum(len(p['mesh'][0]) for p in parts))
    if book:out.update(animations=[dict(name=c['name'],seconds=round(c['length'],3)) for c in book['clips']],skeleton=bool(book['skins']),shapes=any(p.get('rig') and p['rig']['shapes'] for p in parts),notes=sorted(book['notes']))
    return out
