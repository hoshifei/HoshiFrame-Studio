"""Bounded static geometry. No texture URLs, external buffers or executable scenes."""
import base64,json,struct,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageColor

def normalize(vertices,faces):
    if not 3<=len(vertices)<=12000 or not 1<=len(faces)<=6000:raise ValueError('Use a simplified model, up to 6000 triangles')
    points=np.asarray(vertices,dtype='f')
    if points.shape!=(len(vertices),3) or not np.isfinite(points).all():raise ValueError('Invalid positions')
    points=points-(points.max(axis=0)+points.min(axis=0))/2
    size=float(np.linalg.norm(points,axis=1).max())
    if not size or not math.isfinite(size):raise ValueError('Empty mesh')
    tri=np.asarray(faces,dtype=np.int64)
    if tri.shape!=(len(faces),3) or tri.min()<0 or tri.max()>=len(vertices):raise ValueError('Invalid faces')
    return {'vertices':(points/size).round(6).tolist(),'faces':tri.tolist()}

def load(path):
    path=Path(path)
    if path.stat().st_size>8*1024*1024:raise ValueError('Use a model below 8 MiB')
    if path.suffix.lower()=='.obj':
        verts=[];tri=[]
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            parts=line.split('#')[0].split()
            if not parts:continue
            if parts[0]=='v':verts.append(list(map(float,parts[1:4])))
            if parts[0]=='f':
                idx=[int(t.split('/')[0]) for t in parts[1:]]
                idx=[i-1 if i>0 else len(verts)+i for i in idx]
                tri.extend([idx[0],idx[j],idx[j+1]] for j in range(1,len(idx)-1))
        return normalize(verts,tri)
    data=path.read_bytes()
    if data[:4]==b'glTF':
        _,version,length,n,kind=struct.unpack_from('<4sIIII',data)
        if version!=2 or kind!=0x4e4f534a or length!=len(data):raise ValueError('Expected GLB 2.0')
        doc=json.loads(data[20:20+n]);size,typ=struct.unpack_from('<II',data,20+n)
        if typ!=0x004e4942:raise ValueError('Missing binary chunk')
        blob=data[28+n:28+n+size]
    else:
        doc=json.loads(data)
        uri=doc['buffers'][0]['uri']
        if not uri.startswith(('data:application/octet-stream;base64,','data:application/gltf-buffer;base64,')):raise ValueError('Embedded glTF data only. Export a GLB.')
        blob=base64.b64decode(uri.split(',',1)[1],validate=True)
    if len(doc['buffers'])!=1 or len(doc['meshes'])!=1 or len(doc.get('skins',[]))>1:raise ValueError('Choose one mesh with at most one skin')
    def access(i,position):
        spec=doc['accessors'][i];view=doc['bufferViews'][spec['bufferView']]
        if 'sparse' in spec or view.get('buffer',0)!=0:raise ValueError('Unsupported accessor')
        typ=position if isinstance(position,str) else ('VEC3' if position else 'SCALAR')
        if spec['type']!=typ:raise ValueError('Unexpected geometry type')
        dtype=np.dtype({5126:'<f4',5121:'u1',5123:'<u2',5125:'<u4'}[spec['componentType']])
        offset=spec.get('byteOffset',0)+view.get('byteOffset',0)
        n=spec['count'];k=dict(VEC3=3,VEC4=4,MAT4=16,SCALAR=1)[typ]
        if not 1<=n<=18000:raise ValueError('Large mesh')
        stride=view.get('byteStride',k*dtype.itemsize)
        if stride<k*dtype.itemsize:raise ValueError('Invalid stride')
        result=np.ndarray((n,k),dtype,buffer=blob,offset=offset,strides=(stride,dtype.itemsize))
        if spec.get('normalized') and dtype.kind=='u':return result.astype(float)/np.iinfo(dtype).max
        return result
    vertices=[];faces=[];joints=[];weights=[]
    for prim in doc['meshes'][0]['primitives']:
        if prim.get('mode',4)!=4:raise ValueError('Expected triangles')
        verts=access(prim['attributes']['POSITION'],True)
        if doc.get('skins'):
            joints.extend(access(prim['attributes']['JOINTS_0'],'VEC4').tolist())
            weights.extend(access(prim['attributes']['WEIGHTS_0'],'VEC4').tolist())
        idx=access(prim['indices'],False).astype(int).ravel() if 'indices' in prim else np.arange(len(verts))
        if idx.max()>=len(verts) or len(vertices)+len(verts)>12000:raise ValueError('Bad mesh indices or size')
        faces.extend((idx.reshape(-1,3)+len(vertices)).tolist());vertices.extend(verts.tolist())
    mesh=normalize(vertices,faces)
    if doc.get('skins'):
        from .rig import read
        mesh['rig']=read(doc,access,vertices,joints,weights)
    return mesh

def cube():
    v=[[x,y,z] for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    quads=[[0,2,3,1],[4,5,7,6],[1,3,7,5],[0,4,6,2],[2,6,7,3],[0,1,5,4]]
    return normalize(v,[[a,b,c] for q in quads for a,b,c in (q[:3],[q[0],q[2],q[3]])])

def crystal():
    verts=[[0,-1,0],[0,1,0]]+[[math.cos(i*math.pi/3)*.68,0,math.sin(i*math.pi/3)*.68] for i in range(6)]
    return normalize(verts,[[j,2+i,2+(i+1)%6] for j in [0,1] for i in range(6)])

def rotate(x,y,z):
    a,b,c=np.radians([x,y,z]);sa,sb,sc=np.sin([a,b,c]);ca,cb,cc=np.cos([a,b,c])
    return np.array([[cc,-sc,0],[sc,cc,0],[0,0,1]])@np.array([[cb,0,sb],[0,1,0],[-sb,0,cb]])@np.array([[1,0,0],[0,ca,-sa],[0,sa,ca]])

def draw_mesh(layer,width,height,colors=None):
    # Rasterize triangles using barycentric coverage and a depth buffer.
    mesh=layer['mesh']
    from .rig import deform
    points=deform(layer)@rotate(layer['tilt'],layer['yaw'],layer['rotation']).T
    points[:,1]*=-1
    projected=points[:,:2]*min(width,height)*.43
    depth=points[:,2]
    if layer.get('perspective',True):
        factor=1/np.maximum(.15,1-depth*.24)
        projected*=factor[:,None];depth=factor
    projected+=[width*.5,height*.5]
    color=np.array(ImageColor.getrgb(layer['color']),dtype='f')
    pixels=np.zeros((height,width,4),dtype='uint8')
    zbuf=np.full((height,width),-np.inf,dtype='f')
    light=rotate(-35,layer['light'],0)@np.array([0.,0.,1.])
    light[1]*=-1
    for face,indices in enumerate(mesh['faces']):
        if colors is not None:color=colors[face]
        pts=points[indices];normal=np.cross(pts[1]-pts[0],pts[2]-pts[0])
        norm=np.linalg.norm(normal)
        if norm<1e-9:continue
        normal/=norm
        if normal[2]<0:normal*=-1
        tri=projected[indices]
        (a,b),(c,d),(e,f)=tri
        det=(d-f)*(a-e)+(e-c)*(b-f)
        if abs(det)<.0001:continue
        x0,y0=np.maximum(0,np.floor(tri.min(axis=0)).astype(int))
        x1,y1=np.minimum([width,height],np.ceil(tri.max(axis=0)).astype(int)+1)
        if x0>=x1 or y0>=y1:continue
        y,x=np.ogrid[y0:y1,x0:x1]
        u=((d-f)*(x-e)+(e-c)*(y-f))/det
        v=((f-b)*(x-e)+(a-e)*(y-f))/det
        z=depth[indices];zz=z[0]*u+z[1]*v+z[2]*(1-u-v)
        old=zbuf[y0:y1,x0:x1]
        mask=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)&(zz>old)
        old[mask]=zz[mask]
        ndl=max(0,float(normal@light))
        spec=max(0,2*ndl*normal[2]-light[2])**16
        shade=color*(.36+.76*ndl)+np.array([25,32,75])*(1-normal[2])**2+spec*230
        pixels[y0:y1,x0:x1][mask]=[*np.clip(shade,0,255).astype(int),255]
    return Image.fromarray(pixels)
