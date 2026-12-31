"""Finite scene instructions. No expressions, imports, URLs, paths or callbacks."""
from functools import lru_cache
import math,re
import numpy as np
from PIL import Image,ImageDraw,ImageColor
from . import geometry

DEFAULT="""1 crystal 0 0 0 .52 36 #82f4ff
2.5 torus 0 0 0 .94 -18 #a780ff"""
SHAPES='cube crystal plane sphere cylinder cone torus stars burst'.split()

@lru_cache(maxsize=8)
def shape(kind):
    if kind in ('cube','crystal'):
        m=getattr(geometry,kind)()
        return np.array(m['vertices']),np.array(m['faces'])
    if kind=='plane':
        return np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]],float),np.array([[0,1,2],[0,2,3]])
    points=[];faces=[]
    n=12
    if kind=='torus':
        profile=[(.8+.13*math.cos(a),.13*math.sin(a)) for a in np.linspace(0,math.tau,7)]
    elif kind=='sphere':
        profile=[(math.cos(a),math.sin(a)) for a in np.linspace(-math.pi/2,math.pi/2,7)]
    elif kind=='cone':profile=[(0,-.8),(.76,-.8),(0,.9)]
    else:profile=[(0,-.7),(.7,-.7),(.7,.7),(0,.7)]
    for j,(r,y) in enumerate(profile):
        for i in range(n):
            a=i*math.tau/n
            points.append([r*math.cos(a),y,r*math.sin(a)])
            if j:
                k=j*n+i;l=j*n+(i+1)%n
                faces.extend([[k,l,l-n],[k,l-n,k-n]])
    return np.array(points),np.array(faces)

def parse(source):
    if type(source)!=str or not 1<=len(source)<=4096:raise ValueError('Use 1–4096 source characters.')
    return checked(source)

@lru_cache(maxsize=64)
def checked(source):
    objects=[];triangles=particles=0
    for number,line in enumerate(source.splitlines(),1):
        if not line.strip():continue
        try:
            start,kind,x,y,z,size,spin,color=line.split()
            start,x,y,z,size,spin=map(float,(start,x,y,z,size,spin))
            if kind not in SHAPES or not re.fullmatch('#[0-9a-fA-F]{6}',color):raise ValueError()
            if not (0<=start<=3600 and 0<size<=1.5 and -720<=spin<=720 and all(-2<=v<=2 for v in (x,y,z))):raise ValueError()
        except ValueError:
            raise ValueError(f'Line {number} needs seconds shape x y z size spin #RRGGBB within limits.') from None
        if kind in ('stars','burst'):particles+=96
        else:triangles+=len(shape(kind)[1])
        if triangles>480 or particles>768 or len(objects)>=24:raise ValueError('Maximum 24 objects, 480 triangles and 768 particles.')
        objects.append((start,kind,(x,y,z),size,spin,color))
    if not objects:raise ValueError('Add a shape.')
    return tuple(objects)

@lru_cache(maxsize=24)
def cloud(seed):
    r=np.random.default_rng(seed)
    dirs=r.normal(size=(96,3))
    return dirs/np.linalg.norm(dirs,axis=1)[:,None]*r.uniform(.35,1,(96,1))

def picture(d,w,h):
    t=d['time'];vertices=[];faces=[];colors=[];clouds=[];base=0
    for index,(start,kind,position,size,spin,color) in enumerate(parse(d['scene'])):
        age=t-start
        if age<0:continue
        if kind in ('stars','burst'):
            if kind=='burst' and age>=1.6:continue
            points=cloud(index)@geometry.rotate(0,age*spin,0).T*size
            if kind=='burst':
                points*=1-math.exp(-age*3)
                points[:,1]-=.19*age**2
            clouds.append((points+position,color,1-age/1.6 if kind=='burst' else .86))
            continue
        v,f=shape(kind)
        growth=min(1.,age/.48) if start else 1.
        points=v@geometry.rotate(0,age*spin,age*spin*.42).T*size*growth*growth*(3-2*growth)
        vertices.append(points+position);faces.extend((f+base).tolist());base+=len(v)
        colors.extend([np.array(ImageColor.getrgb(color),dtype=float)]*len(f))
    if vertices:
        mesh=dict(vertices=np.concatenate(vertices),faces=faces)
        im=geometry.draw_mesh(dict(d,rotation=0,mesh=mesh),w,h,colors)
    else:im=Image.new('RGBA',(w,h))
    if clouds:
        overlay=Image.new('RGBA',(w,h));draw=ImageDraw.Draw(overlay)
        for points,color,a in clouds:
            xyz=points@geometry.rotate(d['tilt'],d['yaw'],0).T
            for x,y,z in xyz:
                scale=min(w,h)*.43/(max(.15,1-z*.24) if d.get('perspective',True) else 1)
                u=w*.5+x*scale;v=h*.5-y*scale;r=max(.65,scale*.005*a)
                for m,alpha in ((3,38),(1,255)):
                    draw.ellipse((u-r*m,v-r*m,u+r*m,v+r*m),fill=(*ImageColor.getrgb(color),int(a*alpha)))
        im.alpha_composite(overlay)
    return im

def typing_lines(source,at,fps,speed=24):
    """Author line completions at the exact onset of each shape."""
    starts=[o[0] for o in parse(source)]
    lines=[];last=at
    for text,start in zip((s for s in source.splitlines() if s.strip()),starts):
        stop=at+round(start*fps)
        if stop<=last:raise ValueError('Use increasing positive times for synced typing.')
        lines.append(dict(text=text,at=max(last,stop-max(1,round(len(text)*fps/speed))),stop=stop))
        last=stop
    return lines
