"""Geometry of 3D scenes. Each shape becomes corners (position, normal, texture place) and triangles.
Model files are read as data only. Nothing in them is executed, and they can only refer to pictures in their own folder."""
import base64,io,json,math,struct,threading
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
from .scene_language import SceneError,value

CORNERS=2_000_000;lock=threading.Lock()
def mesh(p,n,uv,faces):
    p,n,uv=(np.asarray(v,'f4').reshape(-1,k) for v,k in ((p,3),(n,3),(uv,2)));return np.concatenate([p,n,uv],1),np.asarray(faces,'u4').reshape(-1,3)
def join(parts):
    base=0;v=[];f=[]
    for a,b in parts:v.append(a);f.append(b+base);base+=len(a)
    return np.concatenate(v).astype('f4'),np.concatenate(f).astype('u4')
def unit(v):v=np.asarray(v,float);return v/np.maximum(1e-12,np.linalg.norm(v,axis=-1,keepdims=True))
def flat(p,faces):
    p=np.asarray(p,float);f=np.asarray(faces);q=p[f].reshape(-1,3);n=np.repeat(unit(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])),3,0);a=np.abs(n);uv=np.where(a[:,:1]>.6,q[:,[2,1]],np.where(a[:,1:2]>.6,q[:,[0,2]],q[:,:2]));return mesh(q,n,uv,np.arange(len(q)))
def smooth(p,faces,uv=None):
    p=np.asarray(p,float);f=np.asarray(faces);c=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]);n=np.zeros_like(p)
    for k in range(3):np.add.at(n,f[:,k],c)
    return mesh(p,unit(n),p[:,:2] if uv is None else uv,f)
def sheet(p,n,uv,rows,cols,turn=False):
    """Triangles between neighbours of a grid of corners."""
    i=np.arange((rows-1)*cols).reshape(rows-1,cols)[:,:-1].ravel();a,b,c,d=i,i+1,i+cols+1,i+cols;f=np.concatenate([np.stack([a,b,c],1),np.stack([a,c,d],1)]);return mesh(p,n,uv,f[:,::-1] if turn else f)
def sphere(radius,detail):
    a,b=np.meshgrid(np.linspace(0,math.tau,detail+1),np.linspace(0,math.pi,detail//2+2));n=np.stack([np.sin(b)*np.sin(a),np.cos(b),np.sin(b)*np.cos(a)],-1).reshape(-1,3);return sheet(n*radius,n,np.stack([a/math.tau,b/math.pi],-1),*a.shape,turn=True)
def torus(radius,thickness,detail):
    a,b=np.meshgrid(np.linspace(0,math.tau,detail+1),np.linspace(0,math.tau,max(8,min(32,detail//4))+1));n=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)],-1);c=np.stack([np.cos(a),np.sin(a),a*0],-1)*radius;return sheet((c+n*thickness).reshape(-1,3),n.reshape(-1,3),np.stack([a/math.tau,b/math.tau],-1),*a.shape)
def revolve(profile,detail,closed_ends=False):
    """A profile of (radius, y), from bottom to top, around the y axis. Sharp corners stay sharp."""
    p=np.asarray(profile,float);keep=np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1e-9];p=p[keep]
    if len(p)<2:raise SceneError('A profile needs two different points.')
    d=unit(np.diff(p,axis=0));side=np.stack([d[:,1],-d[:,0]],1);parts=[];a=np.linspace(0,math.tau,detail+1);ring=np.stack([np.sin(a),np.cos(a)],1);run=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];run/=run[-1]
    for i in range(len(d)):
        n0=unit(side[i]+side[i-1]) if i and d[i]@d[i-1]>.75 else side[i];n1=unit(side[i]+side[i+1]) if i+1<len(d) and d[i]@d[i+1]>.75 else side[i];rows=[]
        for (r,y),n,u in ((p[i],n0,run[i]),(p[i+1],n1,run[i+1])):rows.append((np.stack([ring[:,0]*r,np.full(len(a),y),ring[:,1]*r],1),np.stack([ring[:,0]*n[0],np.full(len(a),n[1]),ring[:,1]*n[0]],1),np.stack([a/math.tau,np.full(len(a),u)],1)))
        parts.append(sheet(*(np.concatenate(v) for v in zip(*rows)),2,detail+1))
    return join(parts)
def box(size,bevel):
    s=np.asarray(size,float)/2;b=min(bevel,float(s.min())*.98) if s.min()>0 else 0;parts=[]
    for axis in range(3):
        for sign in (-1,1):
            u,v=(axis+1)%3,(axis+2)%3
            line=lambda h:np.array([-h,h]) if b<=0 else np.r_[-h+b-b*np.tan(np.linspace(math.pi/4,0,5)),h-b+b*np.tan(np.linspace(0,math.pi/4,5))]
            x,y=line(s[u]),line(s[v]);X,Y=np.meshgrid(x,y);q=np.zeros((X.size,3));q[:,u]=X.ravel();q[:,v]=Y.ravel();q[:,axis]=sign*s[axis];n=np.zeros_like(q);n[:,axis]=sign
            if b>0:inner=np.clip(q,-s+b,s-b);n=unit(q-inner);q=inner+n*b
            uv=np.stack([X.ravel()/max(1e-9,2*s[u])+.5,Y.ravel()/max(1e-9,2*s[v])+.5],1)
            if axis==0:uv=uv[:,::-1]
            parts.append(sheet(q,n,uv,len(y),len(x),turn=sign<0))
    return join(parts)
def crystal(radius,height,detail):
    a=np.arange(detail)*math.tau/detail;h=height/2;w=height*.16;r=lambda k,y:np.stack([np.sin(a)*radius*k,np.full(detail,y),np.cos(a)*radius*k],1);p=np.concatenate([[[0,h,0],[0,-h,0]],r(1,w),r(.94,-w)]);f=[]
    for i in range(detail):
        j=(i+1)%detail;t,u,b,c=2+i,2+j,2+detail+i,2+detail+j;f+=[(0,t,u),(1,c,b),(t,b,c),(t,c,u)]
    return flat(p,f)
def tube(points,radius,end,closed,round_,detail):
    from .scene_language import smoothpath
    p=np.asarray(points,float)
    if round_ and len(p)>2:p=smoothpath(p,closed)(np.linspace(0,1,min(1200,max(12,len(p)*8))))
    elif closed:p=np.concatenate([p,p[:1]])
    p=p[np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1e-7]]
    if len(p)<2:raise SceneError('A tube needs two different points.')
    d=unit(np.gradient(p,axis=0));u=np.cross(d[0],[0,1,0] if abs(d[0][1])<.9 else [1,0,0]);u=unit(u);U=[u]
    for i in range(1,len(p)):u=U[-1]-d[i]*(U[-1]@d[i]);U.append(unit(u) if np.linalg.norm(u)>1e-6 else U[-1])
    U=np.array(U);V=np.cross(d,U);a=np.linspace(0,math.tau,detail+1);k=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];k/=k[-1];r=radius+((radius if end is None else end)-radius)*k
    n=U[:,None]*np.cos(a)[None,:,None]+V[:,None]*np.sin(a)[None,:,None];q=p[:,None]+n*r[:,None,None];uv=np.stack(np.broadcast_arrays(a[None]/math.tau,k[:,None]),-1);parts=[sheet(q.reshape(-1,3),n.reshape(-1,3),uv,len(p),detail+1)]
    if not closed:
        for i,s in ((0,-1),(-1,1)):
            c=np.concatenate([[p[i]],q[i][:-1]]);f=[(0,1+j,1+(j+1)%detail) if s>0 else (0,1+(j+1)%detail,1+j) for j in range(detail)];parts.append(mesh(c,np.tile(d[i]*s,(len(c),1)),np.tile([0,float(k[i])],(len(c),1)),f))
    return join(parts)

# Outlines ---------------------------------------------------------------------
def area(p):x,y=p[:,0],p[:,1];return .5*float(np.sum(x*np.roll(y,-1)-np.roll(x,-1)*y))
def inside(q,p):
    a,b=p,np.roll(p,-1,0);c=(a[:,1]>q[1])!=(b[:,1]>q[1])
    with np.errstate(all='ignore'):x=a[:,0]+(q[1]-a[:,1])*(b[:,0]-a[:,0])/(b[:,1]-a[:,1])
    return bool(np.count_nonzero(c&(q[0]<x))&1)
def clean(p):
    p=np.asarray(p,float)
    if len(p)>1 and np.allclose(p[0],p[-1]):p=p[:-1]
    size=max(1e-9,float(np.ptp(p,axis=0).max())) if len(p) else 1
    if len(p):p=p[np.linalg.norm(p-np.roll(p,1,0),axis=1)>size*1e-5]
    if len(p)>3: # Points in the middle of a straight line only cost time.
        a,b=p-np.roll(p,1,0),np.roll(p,-1,0)-p;p=p[np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>1e-7*size*size] if len(p) else p
    return p
def nest(contours):
    """Groups of one outer line and its holes."""
    c=[p for p in map(clean,contours) if len(p)>2 and abs(area(p))>1e-10];deep=[sum(inside(p[0],q) for j,q in enumerate(c) if j!=i) for i,p in enumerate(c)];out=[]
    for i,p in enumerate(c):
        if deep[i]%2:continue
        holes=[q if area(q)<0 else q[::-1] for j,q in enumerate(c) if deep[j]==deep[i]+1 and inside(q[0],p)];out.append((p if area(p)>0 else p[::-1],holes))
    return out
def triangles(outer,holes):
    """Ear clipping. Returns corner numbers in the order outer, holes."""
    pts=np.concatenate([outer,*holes]);ring=list(range(len(outer)));base=len(outer);starts=[]
    for h in holes:starts.append(range(base,base+len(h)));base+=len(h)
    cross=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    for h in sorted(starts,key=lambda r:-max(pts[i][0] for i in r)):
        m=max(h,key=lambda i:pts[i][0]);M=pts[m];best=None;at=None
        for k in range(len(ring)):
            a,b=pts[ring[k]],pts[ring[(k+1)%len(ring)]]
            if (a[1]>M[1])==(b[1]>M[1]):continue
            x=a[0]+(M[1]-a[1])*(b[0]-a[0])/(b[1]-a[1])
            if x>=M[0]-1e-12 and (best is None or x<best):best=x;at=k if a[0]>b[0] else (k+1)%len(ring)
        if at is None:continue
        P=pts[ring[at]];I=np.array([best,M[1]]);angle=None
        for k,i in enumerate(ring): # A corner between the hole and that place hides it. The one with the smallest angle is free.
            q=pts[i]
            if q[0]<M[0] or i==ring[at]:continue
            s=[cross(M,I,q),cross(I,P,q),cross(P,M,q)]
            if min(s)>=-1e-14 or max(s)<=1e-14:
                g=abs(math.atan2(q[1]-M[1],q[0]-M[0]))
                if angle is None or g<angle:angle=g;at=k
        n=h.index(m);loop=list(h)[n:]+list(h)[:n];ring=ring[:at+1]+loop+[loop[0],ring[at]]+ring[at+1:]
    out=[];left=0;k=0
    P=pts.tolist()
    while len(ring)>3 and left<=len(ring):
        n=len(ring);a,b,c=ring[k%n-1],ring[k%n],ring[(k+1)%n];A,B,C=P[a],P[b],P[c];good=cross(A,B,C)>1e-14
        if good:
            q=pts[[i for i in ring if i not in (a,b,c)]]
            if len(q):
                s=[(v[0]-u[0])*(q[:,1]-u[1])-(v[1]-u[1])*(q[:,0]-u[0]) for u,v in ((A,B),(B,C),(C,A))];good=not bool(np.any((s[0]>=0)&(s[1]>=0)&(s[2]>=0)&~np.all(np.isclose(q[:,None],np.array([A,B,C])[None],atol=1e-12).all(-1).any(1)[:,None],1)))
        if good or left>=len(ring)-1:
            if good or abs(cross(A,B,C))>1e-14:out.append((a,b,c))
            ring.pop(k%n);left=0;k=max(0,k%n-1)
        else:k+=1;left+=1
    if len(ring)==3:out.append(tuple(ring))
    return out
def solid(contours,depth,bevel):
    parts=[];z=depth/2
    for outer,holes in nest(contours):
        loops=[outer,*holes];small=min(float(np.ptp(outer,axis=0).min()),depth);b=min(bevel,small*.45) if bevel>0 else 0;tri=np.array(triangles(outer,holes))
        if not len(tri):continue
        rings=[(b*(1-math.cos(a)),z-b*(1-math.sin(a)),math.cos(a),math.sin(a)) for a in np.linspace(math.pi/2,0,4)] if b else [(0,z,1,0)];rings=[(i,y,c,s) for i,y,c,s in rings];rings+=[(i,-y,c,-s) for i,y,c,s in rings[::-1]]
        shifted=[]
        for p in loops:
            e=unit(np.roll(p,-1,0)-p);inn=np.stack([-e[:,1],e[:,0]],1);was=np.roll(inn,1,0);m=inn+was;m=m/np.maximum(.35,np.sum(m*m,1,keepdims=True)/2);shifted.append(p+m*b);out=-inn;bent=np.sum(e*np.roll(e,1,0),1);n0=np.where(bent[:,None]>.8,unit(out+np.roll(out,1,0)),out);n1=np.where(np.roll(bent,-1)[:,None]>.8,unit(out+np.roll(out,-1,0)),out)
            long=np.r_[0,np.cumsum(np.linalg.norm(np.roll(p,-1,0)-p,axis=1))];k=len(p);V=[];N=[];UV=[]
            for i,y,c,s in rings:
                q=p+m*i;r=np.roll(q,-1,0);V.append(np.stack([np.c_[q,np.full(k,y)],np.c_[r,np.full(k,y)]],1));N.append(np.stack([np.c_[n0*c,np.full(k,s)],np.c_[n1*c,np.full(k,s)]],1));UV.append(np.stack([np.c_[long[:-1],np.full(k,y)],np.c_[long[1:],np.full(k,y)]],1))
            V,N,UV=(np.stack(v).reshape(-1,w) for v,w in ((V,3),(N,3),(UV,2)));f=[]
            for j in range(len(rings)-1):
                a=j*2*k+np.arange(k)*2;c=a+2*k;f+=[np.stack([a,c,c+1],1),np.stack([a,c+1,a+1],1)]
            parts.append(mesh(V,N,UV,np.concatenate(f)))
        q=np.concatenate(shifted) if b else np.concatenate(loops);k=len(q)
        for y,s in ((z,1),(-z,-1)):parts.append(mesh(np.c_[q,np.full(k,y)],np.tile([0,0,s],(k,1)),q,tri if s>0 else tri[:,::-1]))
    if not parts:raise SceneError('This outline has no area.')
    return join(parts)
def symbol(name):
    a=np.linspace(0,math.tau,97)[:-1]
    if name=='star':k=np.arange(10);r=np.where(k%2,.42,1)*.5;b=k*math.pi/5;return [np.stack([np.sin(b)*r,np.cos(b)*r],1)]
    if name=='heart':return [np.stack([16*np.sin(a)**3,13*np.cos(a)-5*np.cos(2*a)-2*np.cos(3*a)-np.cos(4*a)],1)/34]
    if name in ('hexagon','triangle'):n=6 if name=='hexagon' else 3;b=np.arange(n)*math.tau/n;return [np.stack([np.sin(b),np.cos(b)],1)*.5]
    if name=='petal':r=np.abs(np.sin(a/2))**.7;return [np.stack([np.sin(a)*r*.32,-np.cos(a)*r*.55+(np.abs(a-math.pi)<.12)*-.06],1)]
    if name=='arrow':return [np.array([(-.5,-.15),(.05,-.15),(.05,-.4),(.5,0),(.05,.4),(.05,.15),(-.5,.15)],float)]
    if name=='gear':b=np.linspace(0,math.tau,97)[:-1];r=np.where((np.arange(96)//4)%2,.5,.4);return [np.stack([np.sin(b)*r,np.cos(b)*r],1),np.stack([np.sin(a),np.cos(a)],1)*.17]
    return [np.stack([np.sin(a),np.cos(a)],1)*.5]
def drawing(text):
    """The outline part of an SVG path: M L H V C S Q T Z and their small forms."""
    import re
    parts=re.findall(r'([MmLlHhVvCcSsQqTtZz])|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d{1,2})?)|([^\s,])',text)
    if any(p[2] for p in parts):raise SceneError('This drawing uses something else than M L H V C S Q T Z.')
    out=[];line=[];at=np.zeros(2);last=None;cmd=None;i=0;need=dict(M=2,L=2,H=1,V=1,C=6,S=4,Q=4,T=2)
    while i<len(parts):
        if parts[i][0]:
            cmd=parts[i][0];i+=1
            if cmd in 'Zz':
                if line:at=np.array(line[0]);out.append(line);line=[]
                last=None;continue
        if not cmd or cmd in 'Zz':raise SceneError('This drawing is not written correctly.')
        k=need[cmd.upper()];v=[p[1] for p in parts[i:i+k]]
        if len(v)<k or '' in v:raise SceneError('This drawing ends too early.')
        v=np.array(v,float);i+=k;small=cmd.islower();C=cmd.upper()
        if C in 'HV':q=at.copy();a=C=='V';q[int(a)]=v[0]+(at[int(a)] if small else 0);pts=[q];C='L'
        else:pts=list(v.reshape(-1,2)+(at if small else 0))
        if C=='M':
            if line:out.append(line)
            line=[tuple(pts[0])];at=pts[0];cmd='l' if small else 'L';last=None;continue
        if not line:line=[tuple(at)]
        if C=='L':line.append(tuple(pts[0]));last=None
        else:
            if C in 'ST':pts=[2*at-last if last is not None else at,*pts]
            k=np.linspace(0,1,13)[1:,None];p=[at,*pts]
            c=p[0]*(1-k)**3+3*p[1]*k*(1-k)**2+3*p[2]*k*k*(1-k)+p[3]*k**3 if len(p)==4 else p[0]*(1-k)**2+2*p[1]*k*(1-k)+p[2]*k*k;line+=[tuple(q) for q in c];last=p[-2]
        at=np.array(line[-1])
        if sum(map(len,out))+len(line)>4000:raise SceneError('This drawing has too many points.')
    if line:out.append(line)
    if not out:raise SceneError('This drawing is empty.')
    c=[np.array(p,float)*(1,-1) for p in out];box=np.concatenate(c);low,high=box.min(0),box.max(0);return [(p-(low+high)/2)/max(1e-9,float((high-low).max())) for p in c]
@lru_cache(64)
def letters(text,font,spacing,align):
    """Outlines of a text. One unit is the height of a line."""
    from PySide6.QtGui import QFont,QGuiApplication,QPainterPath,QFontMetricsF,QFontDatabase
    if QGuiApplication.instance() is None:raise SceneError('3D letters need the running application.')
    with lock:
        from .fonts import qt
        f=qt(font,200) or QFont(font);f.setPixelSize(200);f.setHintingPreference(QFont.PreferNoHinting);f.setLetterSpacing(QFont.AbsoluteSpacing,spacing*200)
        if font.lower().endswith(' black') and not f.exactMatch():f.setWeight(QFont.Black)
        path=QPainterPath();m=QFontMetricsF(f);rows=text.split('\n');wide=[m.horizontalAdvance(r) for r in rows]
        for i,r in enumerate(rows):path.addText({'left':0,'center':-wide[i]/2,'right':-wide[i]}[align],i*m.lineSpacing(),f,r)
        path=path.simplified();polys=[np.array([(q.x(),-q.y()) for q in poly],float)/200 for poly in path.toSubpathPolygons()]
        middle=(m.capHeight()-(len(rows)-1)*m.lineSpacing())/400
    return tuple(p-(0,middle) for p in polys if len(p)>2)
def text_fill(text,font,count,size,seed):
    """Random places inside of letters."""
    got=nest(letters(text,font,0.,'center'));r=np.random.default_rng(seed);tri=[]
    for o,h in got:p=np.concatenate([o,*h]);tri+=[p[list(t)] for t in triangles(o,h)]
    if not tri:raise SceneError('These letters have no area.')
    t=np.array(tri);w=np.abs((t[:,1,0]-t[:,0,0])*(t[:,2,1]-t[:,0,1])-(t[:,1,1]-t[:,0,1])*(t[:,2,0]-t[:,0,0]));i=r.choice(len(t),count,p=w/w.sum());a,b=r.random((2,count));over=a+b>1;a[over],b[over]=1-a[over],1-b[over];q=t[i,0]+(t[i,1]-t[i,0])*a[:,None]+(t[i,2]-t[i,0])*b[:,None];return np.c_[q*size,np.zeros(count)]
def field(p,env):
    """A surface from a height formula."""
    s=p.get('size',(10,1,10));n=p.get('detail',64);n=int(n);x,z=np.meshgrid(np.linspace(-s[0]/2,s[0]/2,n+1),np.linspace(-s[2]/2,s[2]/2,n+1));h=p.get('height',0.);
    with np.errstate(all='ignore'):y=np.nan_to_num(np.broadcast_to(np.asarray(value(h,dict(env,x=x,z=z)),float),x.shape),posinf=0,neginf=0).clip(-1e4,1e4)
    gx=np.gradient(y,s[0]/n,axis=1);gz=np.gradient(y,s[2]/n,axis=0);return sheet(np.stack([x,y,z],-1).reshape(-1,3),unit(np.stack([-gx,np.ones_like(y),-gz],-1).reshape(-1,3)),np.stack([x/s[0]+.5,z/s[2]+.5],-1),n+1,n+1,turn=True)
def slopes(x,y,cells,seed):
    """Gradient noise from -1 to 1 on a grid. It has no visible squares, unlike noise from single values."""
    r=np.random.default_rng(seed);a=r.uniform(0,math.tau,(256,));perm=r.permutation(256)
    gx,gy=np.cos(a).astype('f4'),np.sin(a).astype('f4');x=x*cells;y=y*cells;i=np.floor(x).astype('i4');j=np.floor(y).astype('i4');u=(x-i).astype('f4');v=(y-j).astype('f4')
    def corner(di,dj):h=perm[(perm[(i+di)&255]+j+dj)&255];return gx[h]*(u-di)+gy[h]*(v-dj)
    s=u*u*u*(u*(u*6-15)+10);t=v*v*v*(v*(v*6-15)+10);a0=corner(0,0);b0=corner(1,0);a1=corner(0,1);b1=corner(1,1);p=a0+(b0-a0)*s;q=a1+(b1-a1)*s;return (p+(q-p)*t)*1.45
def heights(form,n,features,rugged,erosion,valley,seed,wide=1.):
    """Heights from 0 to 1 of a piece of land, on n+1 by n+1 places."""
    seed=int(seed);x,y=np.meshgrid(np.linspace(0,1,n+1)*wide,np.linspace(0,1,n+1));x=x.astype('f4');y=y.astype('f4');k=features
    layers=max(3,min(9,int(math.log2(max(4,n/k)))));gain=.36+.2*rugged
    wx=slopes(x,y,k*.8,seed+91);wy=slopes(x,y,k*.8,seed+92);bend=.22/k if form!='dunes' else .12/k;x2=x+wx*bend;y2=y+wy*bend
    def soft(count,g,a=x2,b=y2):
        out=0.;p=1.;s=0.
        for i in range(count):out=out+p*slopes(a,b,k*2.03**i,seed+i);s+=p;p*=g
        return out/s
    if form in ('mountains','canyon'):
        # Ridges carry finer ridges. The finer ones are weak in the valleys, as if water had filled them.
        out=0.;p=1.;s=0.;w=1.
        for i in range(layers):r=(1-np.abs(slopes(x2,y2,k*2.03**i,seed+i)))**2;out=out+p*r*w;s+=p;w=np.clip(r*w*1.5,0,1);p*=gain
        h=out/s;h=h*(.55+.45*(slopes(x,y,k*.45,seed+50)*.5+.5))
        if form=='canyon':h=1-h;m=np.clip((h-.25)/.6,0,1);step=6;f=m*step;h=(np.floor(f)+np.clip((f-np.floor(f))*2.4-.7,0,1))/step*.85+soft(layers,gain)*.05+.05
    elif form=='hills':h=soft(layers,gain*.75)*.5+.5
    elif form=='dunes':
        a=y*k*1.6+wx*.45+slopes(x,y,k*.5,seed+3)*.5;f=a-np.floor(a);h=np.where(f<.72,(f/.72)**1.5,((1-f)/.28)**1.1)*(.6+.4*slopes(x,y,k*.7,seed+4))+.12*soft(3,.4)
    else:
        r=np.hypot(x/wide-.5,y-.5)*2;h=soft(layers,gain)*.55+.5-r*r*.55
    if erosion>0:
        # Loose ground slides from steep places down until the slope holds it.
        h=np.asarray(h,'f4').copy();h-=h.min();h/=max(1e-6,float(h.max()));hold=(1.3-erosion)*k*1.7/n
        for _ in range(int(8+40*erosion)):
            u=np.zeros_like(h);v=np.zeros_like(h);u[:,1:-1]=(h[:,2:]-h[:,:-2])*.5;v[1:-1]=(h[2:]-h[:-2])*.5;q=np.sqrt(u*u+v*v);loose=np.clip((q-hold)/np.maximum(q,1e-9),0,1)*.24
            for axis in (0,1):
                A,B=((slice(None,-1),),(slice(1,None),)) if axis==0 else ((slice(None),slice(None,-1)),(slice(None),slice(1,None)));m=(h[B]-h[A])*(loose[A]+loose[B])*.5;h[A]+=m;h[B]-=m
    h=np.asarray(h,'f4');h=h-h.min();h=h/max(1e-6,float(h.max()))
    if valley>0:c=np.abs(x/wide-.5+wx*.03)*2;h=h*(1-valley*(1-np.clip((c-.12)/.5,0,1)**2*(3-2*np.clip((c-.12)/.5,0,1))))
    return h
def land(p):
    """Ground in square pieces, each in three finenesses. Far pieces use fewer triangles. Returns pieces and their coarser forms."""
    from .scene_language import SCHEMA
    g=lambda k:p.get(k,SCHEMA['land'][k]['default']);w,top,d=g('size');n=int(g('detail'))//16*16 or 16;h=heights(g('form'),n,g('features'),g('rugged'),g('erosion'),g('valley'),g('seed'),w/d).astype(float)*top
    x,z=np.meshgrid(np.linspace(-w/2,w/2,n+1),np.linspace(-d/2,d/2,n+1));N=unit(np.stack([-np.gradient(h,w/n,axis=1),np.ones_like(h),-np.gradient(h,d/n,axis=0)],-1));P=np.stack([x,h,z],-1);T=np.stack([x/w+.5,z/d+.5],-1);pieces=4 if n>=64 else 1;m=n//pieces;out=[]
    for j in range(pieces):
        for i in range(pieces):
            forms=[]
            for step in (1,2,4):
                a,b=slice(j*m,(j+1)*m+1,step),slice(i*m,(i+1)*m+1,step);q=[v[a,b] for v in (P,N,T)];q=[np.pad(v,((1,1),(1,1),(0,0)),'edge') for v in q];drop=max(w,d)/n*step*1.5;q[0]=q[0].copy();s=q[0].shape
                # A short skirt hides the seam between pieces of different fineness.
                for e in ((0,slice(None)),(-1,slice(None)),(slice(None),0),(slice(None),-1)):q[0][e+(1,)]-=drop
                forms.append(sheet(q[0].reshape(-1,3),q[1].reshape(-1,3),q[2],s[0],s[1],turn=True))
            out.append(forms)
    return out,(0.,float(h.max())),max(w,d)/n
def points_on(mesh_,count=1024,seed=3):
    """Evenly spread places on the surface of a mesh."""
    v,f=mesh_;p=v[:,:3].astype(float);a,b,c=p[f[:,0]],p[f[:,1]],p[f[:,2]];s=np.linalg.norm(np.cross(b-a,c-a),axis=1);r=np.random.default_rng(seed);total=s.sum()
    if not total>0:return np.repeat(p[:1],count,0)
    i=np.searchsorted(np.cumsum(s)/total,r.random(count)).clip(0,len(f)-1);u,w=r.random((2,count));flip=u+w>1;u=np.where(flip,1-u,u);w=np.where(flip,1-w,w);return a[i]+(b[i]-a[i])*u[:,None]+(c[i]-a[i])*w[:,None]
def build(kind,p):
    """Corners and triangles of a shape with fixed values."""
    from .scene_language import SCHEMA
    g=lambda k:p.get(k,SCHEMA[kind][k]['default']);n=int(g('detail')) if 'detail' in SCHEMA[kind] else 0
    if kind=='box':return box(g('size'),g('bevel'))
    if kind=='sphere':return sphere(g('radius'),n)
    if kind=='torus':return torus(g('radius'),g('thickness'),n)
    if kind=='plane':w,h=g('size')[:2];return mesh([(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],[(0,0,1)]*4,[(0,1),(1,1),(1,0),(0,0)],[(0,1,2),(0,2,3)])
    if kind=='cylinder':r,h=g('radius'),g('height')/2;t=r if g('top') is None else g('top');side=[(r,-h),(t,h)];return revolve(side if g('open') else [(0,-h),*side,(0,h)],n)
    if kind=='cone':r,h=g('radius'),g('height')/2;return revolve([(0,-h),(r,-h),(0,h)],n)
    if kind=='crystal':return crystal(g('radius'),g('height'),n)
    if kind=='lathe':
        q=p.get('points')
        if not q or min(r for r,_ in q)<0:raise SceneError('lathe() needs points (radius, y) with a radius from 0.')
        return revolve(q if q[0][1]<=q[-1][1] else q[::-1],n)
    if kind=='tube':
        if not p.get('points'):raise SceneError('tube() needs points.')
        return tube(p['points'],g('radius'),g('end_radius'),g('closed'),g('smooth'),n)
    if kind=='extrude':
        o=p.get('outline')
        if o is None:raise SceneError('extrude() needs an outline.')
        return solid([np.array(o[1],float)] if type(o) is tuple else drawing(o) if o[:1] in 'Mm' and o not in ('Mm',) and ' ' in o or o[:1]=='M' else symbol(o),g('depth'),g('bevel'))
    if kind=='text':
        s=g('size')
        if not g('text').strip():return mesh([(0,0,0)]*3,[(0,0,1)]*3,[(0,0)]*3,[(0,1,2)])
        return solid([q*s for q in letters(g('text'),g('font'),float(g('spacing')),g('align'))],max(.001,g('depth')),g('bevel'))
    if kind=='mesh':
        v,f=p.get('vertices'),p.get('faces')
        if not v or not f:raise SceneError('mesh() needs vertices and faces.')
        t=[(q[0],q[i],q[i+1]) for q in f for i in range(1,len(q)-1)]
        if max(map(max,t))>=len(v):raise SceneError('A face uses a corner that does not exist.')
        return (smooth if g('smooth') else flat)(v,t)
    raise SceneError(f'{kind} has no shape.')

# Model files -------------------------------------------------------------------
KINDS={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'};WIDE=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
def picture(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ('PNG','JPEG','WEBP','BMP') or im.width*im.height>70_000_000:raise ValueError('This texture is not supported.')
        im.draft('RGB',(2048,2048));im=im.convert('RGBA');im.thumbnail((2048,2048));return im
def read_model(path):
    """Parts of a model: corners, triangles, color, metal, roughness, glow and pictures. Fits into one unit."""
    path=Path(path)
    if path.stat().st_size>256_000_000:raise ValueError('A model may have at most 256 MB.')
    if path.suffix.lower()=='.obj':
        v=[];uv=[];nn=[];corner=[];faces=[];seen={}
        with open(path,encoding='utf8',errors='replace') as f:
            for row in f:
                q=row.split()
                if not q:continue
                if q[0]=='v':v.append([float(x) for x in q[1:4]])
                elif q[0]=='vt':uv.append([float(q[1]),1-float(q[2]) if len(q)>2 else 0])
                elif q[0]=='f':
                    ids=[]
                    for c in q[1:]:
                        a=(c.split('/')+['',''])[:3];i=int(a[0]);j=int(a[1]) if a[1] else 0;k=(i-1 if i>0 else len(v)+i,j-1 if j>0 else len(uv)+j if j else -1)
                        if k not in seen:seen[k]=len(corner);corner.append(k)
                        ids.append(seen[k])
                    faces+=[(ids[0],ids[i],ids[i+1]) for i in range(1,len(ids)-1)]
                if len(corner)>CORNERS:raise ValueError('This model is too large.')
        if not faces or any(not 0<=a<len(v) or b>=len(uv) for a,b in corner):raise ValueError('This OBJ file has no usable faces.')
        parts=[dict(mesh=smooth([v[a] for a,_ in corner],faces,[uv[b] if b>=0 else (0,0) for _,b in corner]))]
    else:
        raw=path.read_bytes();blob=None
        if raw[:4]==b'glTF':
            at=12;doc=None
            while at+8<=len(raw):
                n,kind=struct.unpack_from('<II',raw,at);chunk=raw[at+8:at+8+n];at+=8+n
                if kind==0x4E4F534A:doc=json.loads(chunk)
                elif kind==0x004E4942 and blob is None:blob=chunk
        else:doc=json.loads(raw)
        if not isinstance(doc,dict):raise ValueError('This model cannot be read.')
        if set(doc.get('extensionsRequired',[]))-{'KHR_materials_unlit','KHR_materials_emissive_strength','KHR_texture_transform','KHR_mesh_quantization'}:raise ValueError('This model uses compressed data that is not supported. Export it without Draco or Meshopt.')
        def content(uri):
            if uri.startswith('data:'):return base64.b64decode(uri.split(',',1)[1])
            from urllib.parse import unquote
            f=(path.parent/unquote(uri)).resolve()
            if '://' in uri or path.parent.resolve() not in f.parents or not f.is_file() or f.stat().st_size>256_000_000:raise ValueError('A file of this model is missing or outside of its folder.')
            return f.read_bytes()
        store=[content(b['uri']) if 'uri' in b else blob for b in doc.get('buffers',[])]
        def view(i):v=doc['bufferViews'][i];b=v.get('byteOffset',0);return store[v['buffer']][b:b+v['byteLength']],v.get('byteStride')
        def read(i):
            a=doc['accessors'][i];t=np.dtype(KINDS[a['componentType']]);w=WIDE[a['type']];n=a['count']
            if n>CORNERS*3:raise ValueError('This model is too large.')
            if 'sparse' in a or 'bufferView' not in a:raise ValueError('This model uses sparse data that is not supported.')
            data,step=view(a['bufferView']);step=step or t.itemsize*w;o=a.get('byteOffset',0);out=np.ndarray((n,w),t,data,o,(step,t.itemsize)).copy()
            return out.astype('f4')/np.iinfo(t).max if a.get('normalized') and t.kind in 'iu' else out
        pics={}
        def image(info):
            if not info:return None
            i=doc['textures'][info['index']].get('source')
            if i is None:return None
            if i not in pics:
                d=doc['images'][i];pics[i]=picture(content(d['uri']) if 'uri' in d else view(d['bufferView'])[0])
            return pics[i]
        parts=[];total=0;book=None
        if doc.get('animations'):
            from . import scene_motion
            book=scene_motion.collect(doc,read)
        def rig(i,n,q,a,p,g,uv,f):
            if any(k.startswith('JOINTS_') and k!='JOINTS_0' for k in a):book['notes'].add('Only the four strongest bones of each corner are used.')
            skin=n.get('skin') if 'JOINTS_0' in a and 'WEIGHTS_0' in a else None;share=read(a['WEIGHTS_0']).astype(float) if skin is not None else None
            if share is not None:share/=np.maximum(1e-9,share.sum(1,keepdims=True))
            shapes_=[(read(m['POSITION']).astype(float) if 'POSITION' in m else np.zeros_like(p),read(m['NORMAL']).astype(float) if 'NORMAL' in m else None) for m in q.get('targets',[])[:64]]
            return dict(node=i,p=p,n=read(a['NORMAL']).astype(float) if 'NORMAL' in a else smooth(p,f)[0][:,3:6].astype(float),uv=uv,f=f,skin=skin,joints=read(a['JOINTS_0']).astype('i8') if skin is not None else None,share=share,shapes=shapes_,weights=doc['meshes'][n['mesh']].get('weights'))
        def visit(i,M,deep):
            nonlocal total
            if deep>60:raise ValueError('This model is nested too deeply.')
            n=doc['nodes'][i];L=np.eye(4)
            if 'matrix' in n:L=np.array(n['matrix'],float).reshape(4,4).T
            else:
                x,y,z,w=n.get('rotation',(0,0,0,1));R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]);L[:3,:3]=R*np.array(n.get('scale',(1,1,1)),float);L[:3,3]=n.get('translation',(0,0,0))
            M=M@L
            for q in doc['meshes'][n['mesh']]['primitives'] if 'mesh' in n else []:
                if q.get('mode',4)!=4 or 'POSITION' not in q['attributes']:
                    if book:book['notes'].add('Lines and points are left out.')
                    continue
                a=q['attributes'];p=read(a['POSITION']).astype(float);f=read(q['indices']).astype('i8').reshape(-1,3) if 'indices' in q else np.arange(len(p)//3*3).reshape(-1,3);total+=len(p)
                if total>CORNERS or f.size and f.max()>=len(p):raise ValueError('This model is too large or damaged.')
                w=p@M[:3,:3].T+M[:3,3];f0=f;uv=read(a['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in a else np.zeros((len(p),2))
                if np.linalg.det(M[:3,:3])<0:f=f[:,::-1]
                g=mesh(w,unit(read(a['NORMAL']).astype(float)@np.linalg.pinv(M[:3,:3])),uv,f) if 'NORMAL' in a else smooth(w,f,uv)
                m=doc.get('materials',[{}])[q['material']] if 'material' in q else {};b=m.get('pbrMetallicRoughness',{});c=b.get('baseColorFactor',(1,1,1,1));e=m.get('emissiveFactor',(0,0,0));k=m.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1)
                parts.append(dict(mesh=g,color=tuple(c[:3]),opacity=c[3] if m.get('alphaMode')=='BLEND' else 1,cut=m.get('alphaCutoff',.5) if m.get('alphaMode')=='MASK' else 0,metallic=b.get('metallicFactor',1),roughness=b.get('roughnessFactor',1),emission=tuple(e),glow=float(k) if any(e) else 0,base=image(b.get('baseColorTexture')),normal=image(m.get('normalTexture')),mr=image(b.get('metallicRoughnessTexture')),shine=image(m.get('emissiveTexture'))))
                x=m.get('extensions',{});part=parts[-1];part.update(glass=float(x.get('KHR_materials_transmission',{}).get('transmissionFactor',0)),ior=float(np.clip(x.get('KHR_materials_ior',{}).get('ior',1.5),1,3)),coat=float(x.get('KHR_materials_clearcoat',{}).get('clearcoatFactor',0)),coat_roughness=float(x.get('KHR_materials_clearcoat',{}).get('clearcoatRoughnessFactor',.05)),ao=image(m.get('occlusionTexture')))
                if book:part.update(rig=rig(i,n,q,a,p,g,uv,f0),book=book)
            for c in n.get('children',[]):visit(c,M,deep+1)
        scenes=doc.get('scenes');roots=scenes[doc.get('scene',0)].get('nodes',[]) if scenes else range(len(doc.get('nodes',[])))
        for i in roots:visit(i,np.eye(4),0)
        if not parts:raise ValueError('This model has no visible parts.')
    low=np.min([p['mesh'][0][:,:3].min(0) for p in parts],0);high=np.max([p['mesh'][0][:,:3].max(0) for p in parts],0);k=1/max(1e-9,float((high-low).max()))
    for p in parts:v=p['mesh'][0].copy();v[:,:3]=(v[:,:3]-(low+high)/2)*k;p['mesh']=(v.astype('f4'),p['mesh'][1])
    return parts
_models={}
def model(path):
    """Read once, and again when the file changes. Problems become one plain sentence."""
    try:
        s=Path(path).stat();key=(str(path),s.st_mtime_ns,s.st_size)
        with lock:
            if key in _models:return key,_models[key]
        got=read_model(path)
        with lock:
            while len(_models)>7:_models.pop(next(iter(_models)))
            _models[key]=got
        return key,got
    except SceneError:raise
    except FileNotFoundError:raise SceneError('The model file is missing: '+Path(path).name) from None
    except (KeyError,IndexError,TypeError,struct.error,OSError,UnicodeDecodeError,json.JSONDecodeError) as exc:raise SceneError('The model cannot be read: '+Path(path).name) from None
    except ValueError as exc:raise SceneError(str(exc)[:200] if type(exc) is ValueError else 'The model cannot be read.') from None
