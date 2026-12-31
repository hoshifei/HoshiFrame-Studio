"""glTF skinning with bind-space normalization and editable local Euler offsets."""
import numpy as np
from math import isfinite

def transform(item):
    if 'matrix' in item:return np.asarray(item['matrix'],dtype=float).reshape((4,4)).T
    x,y,z,w=item.get('rotation',[0,0,0,1])
    length=np.linalg.norm([x,y,z,w])
    if length==0:raise ValueError('Invalid quaternion')
    x,y,z,w=np.array([x,y,z,w])/length
    basis=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                    [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                    [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    t=np.eye(4)
    t[:3,:3]=basis@np.diag(item.get('scale',[1,1,1]))
    t[:3,3]=item.get('translation',[0,0,0])
    return t

def read(doc,access,vertices,joints,weights):
    skin=doc['skins'][0];nodes=doc['nodes']
    if len(nodes)>256 or len(skin['joints'])>128:raise ValueError('Maximum 128 joints and 256 nodes')
    parent=[-1]*len(nodes)
    for i,node in enumerate(nodes):
        for child in node.get('children',[]):
            if parent[child]!=-1:raise ValueError('Node has multiple parents')
            parent[child]=i
    ibm=[np.eye(4).tolist() for _ in skin['joints']]
    if 'inverseBindMatrices' in skin:
        ibm=access(skin['inverseBindMatrices'],'MAT4').reshape((-1,4,4)).transpose((0,2,1)).tolist()
    points=np.asarray(vertices,dtype='f')
    center=(points.max(axis=0)+points.min(axis=0))/2
    size=float(np.linalg.norm(points-center,axis=1).max())
    rig=dict(parent=parent,rest=[transform(v).tolist() for v in nodes],bind=ibm,joints=skin['joints'],
             labels=[nodes[i].get('name',f'Joint {j+1}')[:80] for j,i in enumerate(skin['joints'])],
             indices=joints,weights=weights,center=center.tolist(),size=size)
    validate(rig,len(vertices),{})
    return rig

def validate(r,n,pose):
    total=len(r['parent']);count=len(r['joints'])
    if not 1<=total<=256 or not 1<=count<=128 or len(r['labels'])!=count:raise ValueError('Invalid hierarchy')
    if any(type(j)!=int or not 0<=j<total for j in r['joints']) or len(set(r['joints']))!=count:raise ValueError('Invalid joint')
    for i in range(total):
        visited=set()
        while i!=-1:
            if i in visited or type(i)!=int or not 0<=i<total:raise ValueError('Cyclic or broken hierarchy')
            visited.add(i);i=r['parent'][i]
    for k,shape in [('indices',(n,4)),('weights',(n,4)),('center',(3,)),('rest',(total,4,4)),('bind',(count,4,4))]:
        array=np.asarray(r[k])
        if array.shape!=shape or not np.isfinite(array).all() or np.abs(array).max()>1e6:raise ValueError('Bad '+k)
        if k=='indices' and (array.dtype.kind not in 'iu' or array.min()<0 or array.max()>=count):raise ValueError('Invalid joint reference')
        if k=='weights' and (array.min()<0 or array.max()>1 or np.any(array.sum(axis=1)<.01)):raise ValueError('Invalid weights')
    if not .000001<r['size']<=1e6:raise ValueError('Rig scale out of range')
    for k,anim in pose.items():
        if not k.isdigit() or not 0<=int(k)<count or len(anim)>1000:raise ValueError('Bad joint keys')
        for f,values in anim.items():
            if not f.isdigit() or int(f)>10000000 or len(values)!=3 or not all(type(v)==int and abs(v)<=360 for v in values):raise ValueError('Bad joint transform')

def angles(layer,index,frame):
    keys=layer.get('pose',{}).get(str(index),{})
    if not keys:return [0,0,0]
    times=sorted(map(int,keys))
    return [float(np.interp(frame,times,[keys[str(t)][k] for t in times])) for k in range(3)]

def deform(layer):
    from .geometry import rotate
    mesh=layer['mesh']
    original=np.asarray(mesh['vertices'])
    if 'rig' not in mesh:return original
    rig=mesh['rig']
    local=np.array(rig['rest'],dtype=float)
    for i,j in enumerate(rig['joints']):
        local[j,:3,:3]=local[j,:3,:3]@rotate(*angles(layer,i,layer.get('frame',0)))
    world={}
    def resolve(i):
        if i not in world:
            parent=rig['parent'][i]
            world[i]=local[i] if parent<0 else resolve(parent)@local[i]
        return world[i]
    matrices=np.stack([resolve(i) for i in rig['joints']])@np.asarray(rig['bind'])
    xyz=original*rig['size']+rig['center']
    xyz=np.column_stack([xyz,np.ones(len(xyz))])
    weights=np.asarray(rig['weights']);weights=weights/weights.sum(axis=1,keepdims=True)
    skin=(matrices[np.asarray(rig['indices'])]*weights[:,:,None,None]).sum(axis=1)
    result=(np.einsum('ijk,ik->ij',skin,xyz)[:,:3]-rig['center'])/rig['size']
    if not np.isfinite(result).all() or np.abs(result).max()>50:raise ValueError('Unsupported rig transforms')
    return result
