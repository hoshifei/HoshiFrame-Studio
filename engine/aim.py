"""Camera layers that follow something. The path is worked out once from the project alone, so preview and export agree."""
import json,math
from collections import OrderedDict
import numpy as np
from . import mockup,motion

FOLLOW=('line','cursor','highlight','layer')
SPEC={'zoom':(100,600,160),'smooth':(0,5,.6),'ahead':(0,3,.25),'speed':(1,500,80),'strength':(0,100,100),'margin':(0,45,8),'text':(0,20,0),'max_zoom':(100,800,300)}
def check(t,v,ids):
    if v['kind']!='Camera':raise ValueError('Only a camera can follow a layer.')
    if not isinstance(t,dict) or set(t)-{'layer','follow','bounds',*SPEC} or not isinstance(t.get('layer'),str):raise ValueError('A camera target has layer, follow, bounds and '+', '.join(SPEC)+'.')
    if t.get('follow','line') not in FOLLOW or type(t.get('bounds',True))!=bool:raise ValueError('follow is '+', '.join(FOLLOW)+'.')
    for k,(low,high,_) in SPEC.items():
        if k in t and (type(t[k]) not in (int,float) or not math.isfinite(t[k]) or not low<=t[k]<=high):raise ValueError(f'Camera target {k} must be from {low} to {high}.')
    up=ids.get(t['layer'])
    if up and up['kind'] in ('Camera','Adjustment'):raise ValueError('A camera cannot follow this layer.')
def box(p,layer,f,fps,ids,W,H,follow):
    """(left, top, right, bottom, cursor x, letter height) in frame pixels, before any camera."""
    from .art import at
    f=max(layer['at'],min(layer['at']+layer['length']-1,f));d=at(layer,f,fps)
    if d.get('parent'):motion.world(layer,d,f,fps,ids,W/H)
    zoom=d.get('scale',100)/100;w,h=max(2,d['width']*W/1000*zoom),max(2,d['height']*H/1000*zoom);area=(0,0,w,h);cx=w/2;tall=0
    if layer['kind']=='Code' and follow!='layer':
        k=(H if H<=W else W)/1080*zoom;area,cx,tall=mockup.spot(layer['code'],d['time'],round(w),round(h),k,follow)
    M=np.linalg.inv(motion.placed((w,h),W*d['x']/1000,H*d['y']/1000,d.get('rx',0),d.get('ry',0),d['rotation'] if 'mesh' not in d else 0,1))
    q=np.array([[area[0],area[1],1],[area[2],area[1],1],[area[2],area[3],1],[area[0],area[3],1],[cx,(area[1]+area[3])/2,1]])@M.T;q=q[:,:2]/q[:,2:]
    return (*q[:4].min(axis=0),*q[:4].max(axis=0),q[4][0],tall)
def path(p,cam,fps,W,H):
    """Center and zoom for every step of the camera layer."""
    ids={v['id']:v for v in p['layers']};t={k:v[2] for k,v in SPEC.items()}|dict(follow='line',bounds=True)|cam['target'];layer=ids[t['layer']];n=cam['length'];step=max(1,round(fps/30),math.ceil(n/20000));count=(n-1)//step+1;out=np.zeros((count,3));ahead=round(t['ahead']*fps);margin=t['margin']/100;a=1. if not t['smooth'] else 1-math.exp(-step/fps/(t['smooth']/2));most=t['speed']/100*step/fps;s=t['strength']/100;one=two=None
    for i in range(count):
        x0,y0,x1,y1,cx,tall=box(p,layer,cam['at']+i*step+ahead,fps,ids,W,H,t['follow']);z=t['zoom']/100
        if t['text'] and tall:z=max(z,t['text']/100*min(W,H)/tall)
        z=min(z,t['max_zoom']/100);wide,room=(x1-x0)/W,1-2*margin
        if t['follow'] in ('layer','highlight') and max(wide,(y1-y0)/H)*z>room:z=max(1.,room/max(wide,(y1-y0)/H,1e-6))
        x=(x0+x1)/2/W;y=(y0+y1)/2/H
        if t['follow']=='cursor' or wide*z>room:
            # The line is wider than the view. Keep its start in sight as long as the cursor stays visible.
            half=room/2/z;x=max(x0/W+half,cx/W-half) if t['follow']!='cursor' else cx/W
        want=np.array([.5+(x-.5)*s,.5+(y-.5)*s,1+(z-1)*s])
        if two is None:one=want.copy();two=want.copy()
        else:
            one+=(want-one)*a;move=(one-two)*a;far=math.hypot(move[0],move[1])
            if far>most:move[:2]*=most/far
            two=two+move
        out[i]=two
    return out,step
_paths=OrderedDict()
def follow(p,cam,d,f,fps,W,H):
    """Evaluated camera values with the target applied. Without a target they stay as they are."""
    t=cam.get('target');ids={v['id']:v for v in p['layers']}
    if not t or t['layer'] not in ids:return d
    chain=[];up=ids[t['layer']]
    while up:chain.append(up);up=ids.get(up.get('parent'))
    # The shape of the frame matters, its size does not.
    key=json.dumps([t,cam['at'],cam['length'],round(fps,4),round(W/H,3),[{k:v for k,v in c.items() if k!='mesh'} for c in chain]],sort_keys=True);found=_paths.get(key)
    if found is None:
        scale=1080/min(W,H);found=path(p,cam,fps,W*scale,H*scale);_paths[key]=found
        while len(_paths)>8:_paths.popitem(last=False)
    line,step=found;u=min(len(line)-1,max(0,(f-cam['at'])/step));i=int(u);x,y,z=line[i]+(line[min(len(line)-1,i+1)]-line[i])*(u-i)
    r=math.radians(d['rotation']);need=abs(math.cos(r))+abs(math.sin(r))*max(W/H,H/W);z*=d.get('scale',100)/100
    if t.get('bounds',True):z=max(z,need)
    x=d['x']+1000*(x-.5);y=d['y']+1000*(y-.5) # The point of the picture that the view centers on.
    if t.get('bounds',True):
        # The picture always covers the frame, so no edge can appear.
        free=500*(1-need/z);x=max(500-free,min(500+free,x));y=max(500-free,min(500+free,y))
    return d|dict(x=x,y=y,scale=z*100)
