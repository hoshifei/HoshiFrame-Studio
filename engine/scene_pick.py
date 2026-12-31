"""Finding and outlining objects of a 3D scene on the screen. Only arithmetic, no graphics card."""
import numpy as np
from . import scene_shapes as shapes
from .scene_gl import rotation
from .scene_language import SHAPES

def project(cam,points,w,h):
    """Screen places of world points, with their depth. Points behind the camera give nan."""
    p=np.atleast_2d(np.asarray(points,float));q=np.c_[p,np.ones(len(p))]@cam['VP'].T;z=q[:,3:4];ok=z[:,0]>1e-6;out=np.full((len(p),3),np.nan);out[ok,0]=(q[ok,0]/z[ok,0]*.5+.5)*w;out[ok,1]=(.5-q[ok,1]/z[ok,0]*.5)*h;out[ok,2]=z[ok,0];return out
def ray(cam,x,y):
    """Start and direction of the line of sight through a place from 0 to 1."""
    X,Y,Z=cam['axes'];a,b=(2*x-1)*cam['tan'][0],(1-2*y)*cam['tan'][1]
    if cam['flat']:return cam['eye']+X*a+Y*b,-Z
    d=X*a+Y*b-Z;return cam['eye'],d/np.linalg.norm(d)
def parts(scene,view,thing):
    """(corners and faces, world matrices) of an object."""
    W=view.matrix(thing);p=thing.props
    if thing.kind=='model':W=W@np.diag([p.get('fit',1)]*3+[1.])
    M=W[None]
    if 'copies' in p:
        pts,sc,ro,_=p['copies'];up=view.matrix(thing.parent) if thing.parent is not None else np.eye(4);X=np.zeros((len(pts),4,4));X[:,:3,:3]=rotation(ro)*sc[:,None,:];X[:,:3,3]=pts;X[:,3,3]=1;M=up@X@(np.linalg.inv(up)@W)
    for key,data,_ in scene.ready.get(thing,[]):yield (data if key is not None else shapes.field(p,view.env)),M
def hit(mesh,M,o,d):
    """Distance to the first face of a mesh on a line, or None."""
    v,f=mesh
    try:inv=np.linalg.inv(M)
    except np.linalg.LinAlgError:return None
    o=(inv@np.r_[o,1])[:3];d=inv[:3,:3]@d;a=v[f[:,0],:3].astype(float);e1=v[f[:,1],:3]-a;e2=v[f[:,2],:3]-a;p=np.cross(d,e2);det=np.einsum('ij,ij->i',e1,p)
    with np.errstate(all='ignore'):
        k=1/det;s=o-a;u=np.einsum('ij,ij->i',s,p)*k;q=np.cross(s,e1);w=q@d*k;t=np.einsum('ij,ij->i',e2,q)*k;ok=(np.abs(det)>1e-14)&(u>=0)&(w>=0)&(u+w<=1)&(t>1e-6)
    return float(t[ok].min()) if ok.any() else None
def pick(scene,view,cam,x,y,behind=()):
    """The nearest object at a place from 0 to 1. Clicking again reaches what is behind."""
    o,d=ray(cam,x,y);found=[]
    for v in scene.things:
        if v.kind not in SHAPES or not view.on(v) or view.get(v,'opacity')<=0:continue
        best=None
        for mesh,M in parts(scene,view,v):
            c=(mesh[0][:,:3].max(0)+mesh[0][:,:3].min(0))/2;r=float(np.linalg.norm(mesh[0][:,:3]-c,axis=1).max());C=M[:,:3,:3]@c+M[:,:3,3];R=r*np.linalg.norm(M[:,:3,:3],axis=1).max(1);k=C-o;near=np.where((np.linalg.norm(np.cross(k,d),axis=1)<=R)&(k@d>-R))[0]
            for i in near[np.argsort(k[near]@d)][:60]:
                t=hit(mesh,M[i],o,d)
                if t is not None and (best is None or t<best):best=t
        if best is not None:found.append((best,v.name))
    names=[n for _,n in sorted(found)];return next((n for n in names if n not in behind),names[0] if names else None)
def outline(scene,view,thing):
    """Eight corners of the box around an object, or None. Many copies give one box around all."""
    low=high=None
    for mesh,M in parts(scene,view,thing):
        a,b=mesh[0][:,:3].min(0),mesh[0][:,:3].max(0);box=np.array([[x,y,z] for x in (a[0],b[0]) for y in (a[1],b[1]) for z in (a[2],b[2])])
        if len(M)==1 and low is None and len(scene.ready[thing])==1:return box@M[0][:3,:3].T+M[0][:3,3]
        q=np.einsum('nij,kj->nki',M[:,:3,:3],box)+M[:,None,:3,3];q=q.reshape(-1,3);low=q.min(0) if low is None else np.minimum(low,q.min(0));high=q.max(0) if high is None else np.maximum(high,q.max(0))
    return None if low is None else np.array([[x,y,z] for x in (low[0],high[0]) for y in (low[1],high[1]) for z in (low[2],high[2])])
EDGES=((0,1),(0,2),(0,4),(1,3),(1,5),(2,3),(2,6),(3,7),(4,5),(4,6),(5,7),(6,7))
