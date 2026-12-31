"""Flat composition stack with normalized coordinates, timelines and typed assets."""
from uuid import uuid4
from copy import deepcopy
from functools import lru_cache
import math,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps,ImageColor
from .geometry import cube,crystal,draw_mesh
from . import gpu
from .fx import Pic
from . import motion,mockup,aim,scenes3d,shaders,flat,flat_draw
PRIVATE={'assets','shaders','revisions','stages','sound'} # Only changed through their own operations, which check them.

KINDS=('Text','Rectangle','Ellipse','Pen','Gradient','Glass panel','Bubble','Particles','Waves','Cube','Crystal','Model','Image','Sequence','Code','Group','Camera','Adjustment','Procedural 3D','3D Scene','2D Graphic','Shader')
PRESETS=('Still','Fade','Slide','Bounce','Pop','Spring','Elastic','Rotate','Scale','Typewriter','Float','Liquid','Orbit')
FIELDS={'x':(-1000,2000,500),'y':(-1000,2000,500),'width':(1,2000,400),'height':(1,2000,400),'opacity':(0,100,100),
        'rotation':(-1080,1080,0),'tilt':(-360,360,20),'yaw':(-1080,1080,-28),'light':(-180,180,-35),
        'blur':(0,100,28),'bend':(0,100,48),'rim':(0,100,65),'tint':(0,100,22),'radius':(0,100,28),
        'stroke':(1,100,8),'speed':(0,400,100)}
ANIMATED=FIELDS|motion.EXTRA
def make(kind,at,length,**overrides):
    data=dict(id=uuid4().hex,kind=kind,at=at,length=length,enabled=True,color='#9671ff',accent='#43dedb',
              text='HoshiFrame',preset='Still',keys={},points=[],**{k:v[2] for k,v in FIELDS.items()})
    if kind=='Procedural 3D':
        from .procedural import DEFAULT
        data.update(scene=DEFAULT,width=950,height=700,tilt=24,yaw=-18)
    if kind in scenes3d.KINDS:data.update(scene=scenes3d.START if kind=='3D Scene' else flat.START,width=1000,height=1000,color='#ffffff')
    if kind=='Shader':
        from .shader_library import START
        data.update(shader=dict(code=START,params={}),width=1000,height=1000,color='#ffffff')
    if kind=='Cube':data['mesh']=cube()
    if kind=='Crystal':data['mesh']=crystal()
    if kind=='Text':data.update(width=540,height=120,color='#ffffff')
    if kind=='Gradient':data.update(width=1000,height=1000,color='#101530',accent='#492784')
    if kind in ('Particles','Waves','Pen'):data.update(width=1000,height=1000)
    if kind=='Bubble':data['width']=210
    if kind=='Code':data.update(width=620,height=640,code=mockup.default(),color='#ffffff')
    if kind in ('Group','Camera','Adjustment'):data.update(width=1000,height=1000)
    if kind=='Adjustment':data['stack']=[]
    data.update(overrides)
    return data

def number(v,low,high):return type(v) in (int,float) and math.isfinite(v) and low<=v<=high
def validate(p):
    layers=p.get('layers',[])
    if type(layers)!=list or len(layers)>256 or len({v['id'] for v in layers})!=len(layers):raise ValueError('Invalid layer count or IDs')
    ids={v['id']:v for v in layers}
    for v in layers:
        motion.validate(p,v,ids)
        if v['kind']=='Procedural 3D':
            from .procedural import parse
            parse(v.get('scene'))
        elif v['kind'] in scenes3d.KINDS:scenes3d.validate(v)
        elif v['kind']=='Shader' and not any(k in v for k in ('scene','assets','shaders','revisions','stages')):
            if 'sound' in v:scenes3d.validate_sound(v['sound'])
        elif any(k in v for k in ('scene',*PRIVATE)):raise ValueError('Only 3D layers accept scene source.')
        if v['kind'] not in KINDS or v['preset'] not in PRESETS or type(v['enabled'])!=bool:raise ValueError('Unknown layer or motion')
        if any(not number(v[k],low,high) for k,(low,high,_) in FIELDS.items()):raise ValueError('Invalid layer properties')
        if not all(re.fullmatch('#[0-9A-Fa-f]{6}',v[k]) for k in ('color','accent')):raise ValueError('Use RGB hex colors')
        if not isinstance(v['text'],str) or len(v['text'])>1000 or type(v['at'])!=int or type(v['length'])!=int or v['at']<0 or not 1<=v['length']<=10000000:raise ValueError('Invalid layer interval')
        if v['kind']=='Image' and p['media'][v['media']]['kind']!='image':raise ValueError('Use an imported image')
        if len(v['points'])>5000 or any(len(pt)!=2 or not all(type(n)==int and abs(n)<=5000 for n in pt) for pt in v['points']):raise ValueError('Invalid stroke')
        if type(v.get('offset',0))!=int or not 0<=v.get('offset',0)<=10000000:raise ValueError('Invalid layer offset')
        for prop,values in v['keys'].items():
            if prop not in ANIMATED or len(values)>1000 or any(not k.isdigit() or int(k)>10000000 or not number(n,*ANIMATED[prop][:2]) for k,n in values.items()):raise ValueError('Invalid animation key')
        if v['kind'] in ('Model','Cube','Crystal'):
            mesh=v['mesh'];verts=mesh['vertices'];faces=mesh['faces']
            if 'rig' in mesh:
                from .rig import validate as check_rig
                check_rig(mesh['rig'],len(verts),v.get('pose',{}))
            if not 3<=len(verts)<=12000 or not 1<=len(faces)<=6000:raise ValueError('Invalid geometry')
            if any(len(pt)!=3 or any(not isinstance(x,(int,float)) or abs(x)>1.001 or not math.isfinite(x) for x in pt) for pt in verts):raise ValueError('Invalid vertex')
            if any(len(pt)!=3 or any(type(x)!=int or not 0<=x<len(verts) for x in pt) for pt in faces):raise ValueError('Invalid face')

def modify(p,op):
    layers=p.setdefault('layers',[])
    mode=op['mode']
    def family(key):
        found={key}
        while True:
            more={v['id'] for v in layers if v.get('parent') in found}-found
            if not more:return found
            found|=more
    if mode=='group':
        chosen=[v for v in layers if v['id'] in op['ids']]
        if len(chosen)!=len(set(op['ids'])) or not chosen:raise ValueError('Select existing layers to group')
        parents={v.get('parent') for v in chosen}
        if len(parents)>1:raise ValueError('Group layers from the same group')
        first=min(v['at'] for v in chosen);g=make('Group',first,max(v['at']+v['length'] for v in chosen)-first,name=op.get('name','Group'),**({'id':op['new']} if op.get('new') else {}))
        if parents!={None}:g['parent']=parents.pop()
        layers.insert(layers.index(chosen[0]),g)
        for v in chosen:v['parent']=g['id']
        return
    if mode=='insert':
        from .timing import rate
        if 'template' in op:
            from .templates import build
            data=build(op['template'],op.get('options',{}),rate(p),op.get('length'))
        else:data=op['composition']
        layers.extend(motion.place(data,op['at'],rate(p),op.get('length')));return
    if mode=='add':
        changes=op.get('properties',{})
        if not set(changes)<=(set(FIELDS)|set(motion.OPTIONAL)|{'id','text','preset','points','color','accent','media','sequence','mesh','perspective','keys'})-PRIVATE:raise ValueError('Unsupported property')
        layers.append(make(op['kind'],op['at'],op['length'],**deepcopy(changes)))
        if op['kind'] in scenes3d.KINDS:scenes3d.check(layers[-1]['scene'],layers[-1],p)
        return
    i=next((i for i,v in enumerate(layers) if v['id']==op['id']),None)
    if i is None:raise ValueError('Select a layer')
    v=layers[i]
    if mode=='scene':
        if v['kind'] not in scenes3d.KINDS:raise ValueError('Select a 3D Scene or 2D Graphic layer')
        scenes3d.modify(p,v,op)
    elif mode=='pose':
        if 'rig' not in v.get('mesh',{}):raise ValueError('Select a skinned mesh')
        timeline=v.setdefault('pose',{}).setdefault(str(op['joint']),{})
        frame=str(op['frame']-v['at'])
        if op.get('angles') is None:timeline.pop(frame,None)
        else:timeline[frame]=list(op['angles'])
    elif mode=='remove':
        gone=family(v['id']);layers[:]=[n for n in layers if n['id'] not in gone]
        for n in layers:
            if n.get('target') and n['target']['layer'] in gone:n.pop('target')
    elif mode=='ungroup':
        if v['kind']!='Group':raise ValueError('Select a group')
        for n in layers:
            if n.get('parent')==v['id']:
                if v.get('parent'):n['parent']=v['parent']
                else:n.pop('parent')
        layers.pop(i)
    elif mode=='sync':
        from .typing import sync
        sync(p,v,op)
    elif mode=='layouts':
        from .timing import rate as speed
        arrange(v,op['stops'],op.get('seconds'),speed(p),bool(op.get('keep')))
    elif mode=='pulse':
        from .beats import pulse
        pulse(v,op['frames'],op.get('property','scale'),op.get('amount',14),op.get('decay',8),ANIMATED)
    elif mode=='split':
        n=op['frame']-v['at']
        if v['kind']=='Group':raise ValueError('Ungroup this layer before splitting it.')
        if not 0<n<v['length']:raise ValueError('Move the playhead inside the layer to split it.')
        right=deepcopy(v);right.update(id=uuid4().hex,at=v['at']+n,length=v['length']-n)
        for k,points in v.get('shader',{}).get('pkeys',{}).items():
            if not points:continue
            pairs=sorted((int(t),x) for t,x in points.items());middle=float(np.interp(n,*zip(*pairs)));v['shader']['pkeys'][k]={str(t):x for t,x in pairs if t<n}|{str(n):middle};right['shader']['pkeys'][k]={'0':middle}|{str(t-n):x for t,x in pairs if t>n}
        for side,first in ((v,True),(right,False)):
            for k,keys in v['keys'].items() if first else right['keys'].items():
                if not keys:continue
                pairs=sorted((int(t),value) for t,value in keys.items());middle=round(float(np.interp(n,*zip(*pairs))))
                part={str(t if first else t-n):value for t,value in pairs if (t<n if first else t>n)}
                part[str(n if first else 0)]=middle;side['keys'][k]=part
        if v['length']>n:v['length']=n
        if 'ease' in v:right['ease']={k:{str(int(t)-n):e for t,e in items.items() if int(t)>=n} for k,items in v['ease'].items()}
        right['offset']=v.get('offset',0)+n # Motion continues instead of playing its entrance again.
        layers.insert(i+1,right)
    elif mode=='move':layers.insert(max(0,min(len(layers)-1,op['index'])),layers.pop(i))
    elif mode=='set':
        changes=op['properties']
        if not set(changes)<=(set(FIELDS)|set(motion.OPTIONAL)|{'at','length','text','preset','points','color','accent','enabled','perspective','keys'})-PRIVATE:raise ValueError('Unsupported change')
        if v['kind'] in scenes3d.KINDS and 'scene' in changes:
            changes=dict(changes);scenes3d.modify(p,v,dict(do='source',source=changes.pop('scene'),by=op.get('by')))
        if v['kind']=='Group' and 'at' in changes and 'length' not in changes:
            for n in layers:
                if n['id'] in family(v['id'])-{v['id']}:n['at']=max(0,n['at']+changes['at']-v['at'])
        v.update(deepcopy(changes))
        for k in motion.OPTIONAL:
            if k in changes and changes[k] is None:v.pop(k)
    elif mode=='key':
        if type(op['frame'])!=int or op['frame']<v['at']:raise ValueError(f"frame is a sequence frame. This layer starts at {v['at']}, so use {v['at']} or later.")
        k=op['property'];time=str(op['frame']-v['at'])
        keys=v['keys'].setdefault(k,{})
        if op['value'] is None:
            keys.pop(time,None);v.get('ease',{}).get(k,{}).pop(time,None)
        else:keys[time]=op['value']
        if op.get('ease') and op['value'] is not None:v.setdefault('ease',{}).setdefault(k,{})[time]=op['ease']
    elif mode=='ease':
        for k in [op['property']] if op.get('property') else list(v['keys']):
            for time in [str(op['frame']-v['at'])] if 'frame' in op else list(v['keys'].get(k,{})):
                if op['ease'] in (None,'Linear'):v.get('ease',{}).get(k,{}).pop(time,None)
                elif time in v['keys'].get(k,{}):v.setdefault('ease',{}).setdefault(k,{})[time]=op['ease']
    else:raise ValueError('Unsupported layer operation')

# Middle, width, height in thousandths of the frame, and how large the contents are.
PLACES={'full':(500,500,940,900,1.),'middle':(500,500,640,680,.85),'left':(262,500,470,860,.8),'right':(738,500,470,860,.8),'top':(500,262,900,460,.8),'bottom':(500,738,900,460,.8),
        'top left':(205,230,360,390,.55),'top right':(795,230,360,390,.55),'bottom left':(205,770,360,390,.55),'bottom right':(795,770,360,390,.55),'hidden':(None,None,None,None,None)}
def arrange(v,stops,seconds,fps,keep=False):
    """Move a window through layouts: named places, or x, y, width and height of its own. zoom enlarges the letters of a Code layer. keep adds to the movement that is there."""
    if not isinstance(stops,list) or not 1<=len(stops)<=60 or not all(isinstance(s,dict) for s in stops):raise ValueError('stops is a list such as [{"at": 0, "place": "full"}, {"at": 90, "place": "right"}].')
    known={'at','place','x','y','width','height','zoom','seconds','ease','opacity'};props=['x','y','width','height','opacity']+(['scale'] if v['kind']=='Code' else []);code=v['kind']=='Code';last=None
    if not keep:
        for k in props:v['keys'].pop(k,None);v.get('ease',{}).pop(k,None)
    for i,s in enumerate(stops):
        if set(s)-known:raise ValueError('A layout has '+', '.join(sorted(known))+'.')
        f=s.get('at')
        if type(f)!=int or not v['at']<=f<v['at']+v['length'] or (last and f<=last[0]):raise ValueError(f"at is a rising sequence frame from {v['at']} to {v['at']+v['length']-1}.")
        place=s.get('place')
        if place is not None and place not in PLACES:raise ValueError('Places: '+', '.join(PLACES)+'.')
        box=PLACES[place or 'full'];now=at(v,f,fps) if keep and not last else v;old=last[1] if last else {k:now.get(k,100) for k in props} if keep else dict(x=v['x'],y=v['y'],width=v['width'],height=v['height'],opacity=v['opacity'] or 100,scale=v.get('scale',100));new=dict(old)
        if place=='hidden':new['opacity']=0
        else:
            new['opacity']=100
            # The letters keep their proportion to the window: it is laid out larger and drawn smaller, which stays smooth while it moves.
            z=(s.get('zoom') or (box[4] if place else old['scale']/100)) if code and type(s.get('zoom',1)) in (int,float) else 1;was=old['scale']/100 if code else 1
            wide,high=(box[2],box[3]) if place else (old['width']*was,old['height']*was);new.update(x=box[0] if place else old['x'],y=box[1] if place else old['y'])
            new.update(width=min(2000,round(s.get('width',wide)/z,2)),height=min(2000,round(s.get('height',high)/z,2)),**({'scale':round(z*100,2)} if code else {}))
        for k in ('x','y','opacity'):
            if k in s:new[k]=s[k]
        if 'zoom' in s and (not code or type(s['zoom']) not in (int,float) or not .2<=s['zoom']<=4):raise ValueError('zoom is 0.2 to 4, for Code layers.')
        n=0 if i==0 and (not keep or f==v['at']) else round((s.get('seconds') or seconds or .8)*fps)
        if n<0 or n>60*fps:raise ValueError('seconds of a move is up to 60.')
        for k in props:
            a=f-v['at'];keys=v['keys'].setdefault(k,{})
            for q in [q for q in keys if a<int(q)<a+n]:keys.pop(q);v.get('ease',{}).get(k,{}).pop(q,None)
            if n:keys.setdefault(str(a),old[k])
            keys[str(a+n)]=new[k]
            if n:v.setdefault('ease',{}).setdefault(k,{})[str(a)]=s.get('ease') or 'Ease in out'
        last=(f+n,new)
    for k in props:
        if len(set(v['keys'][k].values()))==1:v['keys'].pop(k);v.get('ease',{}).pop(k,None)
        # One value that never changes is an ordinary property.
        if k not in v['keys']:
            v[k]=last[1][k]
def at(v,f,fps):
    x=f-v['at']
    d=v.copy()
    for k,values in v['keys'].items():
        if values:
            d[k]=float(motion.curve(values,x,v.get('ease',{}).get(k)))
    t=(x+v.get('offset',0))/fps*d['speed']/100
    d['time']=t;d['frame']=x
    u=min(1,t/.85)
    ease=1-(1-u)**3
    scale=1
    preset=d['preset']
    if preset in ('Fade','Slide','Pop','Scale'):d['opacity']*=ease
    if preset=='Slide':d['x']-=350*(1-ease)
    if preset=='Bounce':d['y']-=220*abs(math.cos(9*u))*(1-u)**2
    if preset=='Pop':scale=1-(1-u)**2*math.cos(5*u)
    if preset=='Spring':d['x']+=260*math.exp(-6*t)*math.cos(16*t)
    if preset=='Elastic':scale=1-.65*math.exp(-4*t)*math.cos(18*t)
    if preset=='Rotate':d['rotation']+=t*50
    if preset=='Scale':scale=.3+.7*ease
    if preset=='Typewriter':d['text']=d['text'][:int(t*16)]
    if preset=='Float':d['y']+=26*math.sin(t*2)
    if preset=='Liquid':d['width']*=1+.1*math.sin(t*3);d['height']*=1+.07*math.cos(t*3)
    if preset=='Orbit':d['yaw']+=55*t
    d['width']*=scale;d['height']*=scale
    return d

@lru_cache(48)
def font(size):
    for face in ('segoeuib.ttf','DejaVuSans-Bold.ttf'):
        try:return ImageFont.truetype(face,size)
        except OSError:pass
    return ImageFont.load_default(size)

def glass(background,d,box):
    x,y,w,h=box
    round_shape=d['kind']=='Bubble'
    r=min(w,h)*(.5 if round_shape else d['radius']/200)
    radius=d['blur']*w/6000
    region=background.crop((x,y,x+w,y+h)).convert('RGB')
    rgb=np.asarray(region.filter(ImageFilter.GaussianBlur(radius)),dtype='f')
    tint=np.array(ImageColor.getrgb(d['color']),dtype='f')
    result=Image.new('RGBA',(w,h))
    for start in range(0,h,96):
        stop=min(h,start+96)
        yy,xx=np.mgrid[start:stop,0:w].astype('f')
        u=xx-w/2;v=yy-h/2
        qx=np.abs(u)-w*.5+r;qy=np.abs(v)-h*.5+r
        dist=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
        rim=np.exp(-np.abs(dist)/max(1,min(w,h)*.075))
        k=1-d['bend']*.003*(1-rim)
        ox=np.clip((u*k+w/2).astype(int),0,w-1);oy=np.clip((v*k+h/2).astype(int),0,h-1)
        sample=rgb[oy,ox].copy()
        sample[:,:,0]=rgb[oy,np.clip(ox+(rim*3).astype(int),0,w-1),0]
        highlight=np.exp(-((xx/w-.30)**2*62+(yy/h-.18)**2*135))
        edge=np.exp(-np.abs(dist+max(1,h*.008))/max(1,h*.006))
        lighting=np.clip(.6+.45*np.cos(np.arctan2(v,u)-math.radians(d['light'])),.1,1)
        shine=(edge*lighting*.95+rim*.27+highlight*.8+(.9-yy/h)*.13)*d['rim']*2.55
        color=sample*(1-d['tint']*.01)+tint*d['tint']*.01+shine[:,:,None]
        result.paste(Image.fromarray(np.dstack([np.clip(color,0,255),np.clip(.5-dist,0,1)*255]).astype('uint8')),(0,start))
    return result

gpu.SHADERS.update({
# Same formulas as glass() below. a=w,h,radius,bend; b=tint color and amount; c=light angle, rim, origin
'region':'void main(){vec2 q=(uv*size+a.xy)/a.zw;o=vec4(texture(src,q).rgb*step(0.,q.x)*step(0.,q.y)*step(q.x,1.)*step(q.y,1.),1.);}',
'glass':"""void main(){vec2 px=uv*size-.5;vec2 p=px-size*.5;float r=a.x;vec2 q=abs(p)-size*.5+r;
float dist=length(max(q,0.))+min(max(q.x,q.y),0.)-r;float low=min(size.x,size.y);
float rim=exp(-abs(dist)/max(1.,low*.075));float k=1.-a.y*.003*(1.-rim);
vec2 t=clamp(floor(p*k+size*.5),vec2(0.),size-1.);vec3 v=texture(src,(t+.5)/size).rgb;
v.r=texture(src,vec2((min(t.x+floor(rim*3.),size.x-1.)+.5)/size.x,(t.y+.5)/size.y)).r;
vec2 n=px/size;float hl=exp(-(pow(n.x-.30,2.)*62.+pow(n.y-.18,2.)*135.));
float edge=exp(-abs(dist+max(1.,size.y*.008))/max(1.,size.y*.006));
float light=clamp(.6+.45*cos(atan(p.y,p.x)-a.z),.1,1.);
float shine=(edge*light*.95+rim*.27+hl*.8+(.9-n.y)*.13)*a.w*2.55/255.;
o=vec4(clamp(mix(v,b.rgb,b.w)+shine,0.,1.),clamp(.5-dist,0.,1.));}""",
})
def glass_gpu(canvas,d,box):
    g=canvas.g;x,y,w,h=box;W,H=canvas.size
    r=min(w,h)*(.5 if d['kind']=='Bubble' else d['radius']/200)
    region=g.run('region',canvas.tex(),(w,h),a=(x,y,W,H));soft=g.blur(region,d['blur']*w/6000)
    out=g.run('glass',soft,(w,h),a=(r,d['bend'],math.radians(d['light']),d['rim']),b=(*[v/255 for v in ImageColor.getrgb(d['color'])],d['tint']*.01))
    g.give(region,soft);return Pic.on(out,g)

# Particles are small discs. Each vertex triple pair reads its disc from a tiny texture.
gpu.VERTICES['dots']='''#version 330 core
uniform sampler2D src;uniform vec2 size;uniform vec4 a;uniform vec4 b;out vec2 q;out float r;out float k;
void main(){int i=gl_VertexID/6;int j=gl_VertexID%6;vec2 c=vec2(j==1||j==2||j==4?1.:-1.,j>=2&&j!=3?1.:-1.);vec3 s=texelFetch(src,ivec2(i,0),0).xyz;
float t=a.z;vec2 p=b.xy*vec2(s.x+.026*cos(t+s.y*7.),fract(s.y-t*(.01+.07*s.z)))+a.xy;r=max(.6,b.x*.004*s.z*s.z);k=(70.+160.*s.z)/255.;
q=c*(r+1.);gl_Position=vec4((p+.5+q)/size*2.-1.,0.,1.);}'''
gpu.SHADERS['dots']='void main(){float m=clamp(r+.5-length(q),0.,1.)*k*d.x;o=vec4(c.rgb*m,m);}'
gpu.HEADS['dots']='''#version 330 core
in vec2 q;in float r;in float k;out vec4 o;uniform vec4 c;uniform vec4 d;
'''
gpu.SHADERS.update({'copy_pad':'void main(){vec2 q=(uv*size-a.xy)/vec2(textureSize(src,0));o=texture(src,q)*step(0.,q.x)*step(0.,q.y)*step(q.x,1.)*step(q.y,1.);}',
'sky':'''void main(){vec2 p=(uv*size-a.xy)/a.zw;vec2 e=min(uv*size-a.xy,a.xy+a.zw-uv*size)+.5;float m=clamp(e.x,0.,1.)*clamp(e.y,0.,1.)*d.x;
float x=clamp(p.x*192.-.5,0.,191.),y=clamp(p.y*128.-.5,0.,127.);float t=clamp(.16+x/300.+y/550.+.12*sin(y/31.+x/85.+b.w),0.,1.);o=vec4(mix(b.rgb,c.rgb,t)*m,m);}'''})
@lru_cache(1)
def dust():return np.random.default_rng(87).random((110,3)).astype('f')
def rgb(color):return [v/255 for v in ImageColor.getrgb(color)]
def face_of(canvas,layer,d,p,f,render,w,h,k,zoom,spot):
    """The unplaced picture of one layer, or None when it shows nothing now."""
    from .timing import rate
    W,H=canvas.size;kind=d['kind'];color=d['color'];t=d['time']
    if kind=='Procedural 3D':
        from .procedural import picture
        return picture(d,w,h)
    if kind=='3D Scene':return scenes3d.picture(layer,d,w,h,rate(p),render)
    if kind=='2D Graphic':return flat_draw.layer_picture(layer,d,w,h,rate(p))
    if kind=='Shader':return shaders.layer_run(None,layer,d,w,h,max(W,H)/1920)
    if kind=='Code':return mockup.paint(d['code'],t,w,h,k,d['radius']*.6)
    im=Image.new('RGBA',(w,h));draw=ImageDraw.Draw(im)
    if kind=='Text' and any(n in d for n in ('font','size','align','reveal','fill')):
        if 'size' in d:d=dict(d,size=d['size']*zoom)
        im=motion.text(d,w,h,H,(layer['at']+layer['length']-f)/rate(p))
    elif kind=='Text':
        face=font(max(1,int(h*.8)))
        bounds=draw.textbbox((0,0),d['text'],font=face)
        if bounds[2]>w:face=font(max(1,int(h*.8*w/bounds[2])))
        draw.multiline_text((w/2,h/2),d['text'],font=face,fill=color,anchor='mm',align='center')
    elif kind=='Gradient':
        yy,xx=np.mgrid[:128,:192].astype('f')
        a=np.clip(.16+xx/300+yy/550+.12*np.sin(yy/31+xx/85+t*.65),0,1)[:,:,None]
        im=Image.fromarray(((1-a)*ImageColor.getrgb(color)+a*ImageColor.getrgb(d['accent'])).astype('uint8')).resize((w,h)).convert('RGBA')
    elif kind in ('Rectangle','Ellipse'):
        # Newer styled layers get smooth edges. Older layers keep their exact pixels.
        n=4 if any(name in d for name in motion.OPTIONAL if name!='offset') and w*h<3000000 else 1
        shape=Image.new('L',(w*n,h*n));pen=ImageDraw.Draw(shape);whole=(0,0,w*n-1,h*n-1)
        if kind=='Rectangle':pen.rounded_rectangle(whole,min(w,h)*n*d['radius']/200,fill=255)
        else:pen.ellipse(whole,fill=255)
        if n>1:shape=shape.reduce(n)
        solid=Image.new('RGBA',(w,h),color);im=Image.new('RGBA',(w,h));im.paste(solid,(0,0),shape.point(lambda v:255 if v else 0));im.putalpha(shape)
    elif kind=='Pen':
        if d['points']:draw.line([(u*w/1000,v*h/1000) for u,v in d['points']],fill=color,width=max(1,int(w*d['stroke']/1000)),joint='curve')
    elif kind in ('Glass panel','Bubble'):im=glass((canvas.g.read(canvas.tex()) if canvas.g else canvas.pil('RGB')),d,(*spot,w,h))
    elif kind=='Sequence':
        from .sequences import project
        from .project import end
        sub=project(p,d['sequence'])
        if f-d['at']>=end(sub):return None
        im=ImageOps.contain(render.picture(sub,f-d['at'],min(w,sub['w'])).convert('RGBA'),(w,h))
    elif kind=='Image':im=ImageOps.contain(render.still(p['media'][d['media']]['path']),(w,h))
    elif kind in ('Cube','Crystal','Model'):im=draw_mesh(d,min(w,1800),min(h,1800)).resize((w,h))
    elif kind=='Particles':
        rng=np.random.default_rng(87)
        for u,v,phase in rng.random((110,3)):
            px=w*(u+.026*math.cos(t+v*7));py=h*((v-t*(.01+.07*phase))%1);r=max(.6,w*.004*phase**2)
            draw.ellipse((px-r,py-r,px+r,py+r),fill=(*ImageColor.getrgb(color),int(70+160*phase)))
    elif kind=='Waves':
        for i in range(29):
            draw.line([(u*w/180,h*(.48+.21*math.sin(u/33+i*.041+t*.61)+.11*math.cos(u/21+t)+i*.005)) for u in range(181)],fill=(*ImageColor.getrgb(color),50+i*5),width=max(1,w//900))
    return im
def adjust(canvas,d,x,w):
    """Run an effect stack on everything below. Opacity is the strength of the whole stack."""
    from .effects import apply_to
    amount=max(0,min(100,d['opacity']))/100;stack=[e if amount==1 else dict(e,amount=round(e['amount']*amount)) for e in d['stack']]
    if amount and stack:apply_to(canvas,dict(effects=stack,start=0),x,w)
STATIC=('Text','Rectangle','Ellipse','Pen','Image')
def composite_gpu(canvas,p,f,render):
    """Same layers as composite(), blended on the GPU. The CPU only draws letters, shapes and meshes."""
    from .timing import rate
    g=canvas.g;W,H=canvas.size;fps=rate(p);ids={v['id']:v for v in p.get('layers',[])}
    base=canvas.tex()
    if not hasattr(base,'kind'):canvas.set(g.run('copy',base,(W,H)))
    for layer in p.get('layers',[]):
        if layer['kind']=='Group' or not motion.shown(layer,f,ids):continue
        d=at(layer,f,fps);kind=d['kind']
        if kind=='Camera':motion.camera(canvas,aim.follow(p,layer,d,f,fps,W,H) if layer.get('target') else d);continue
        if kind=='Adjustment':adjust(canvas,d,f-layer['at'],W);continue
        if d.get('parent'):motion.world(layer,d,f,fps,ids,W/H)
        opacity=max(0,min(100,d['opacity']))/100;zoom=d.get('scale',100)/100
        if not opacity:continue
        # Animated zooms keep one drawing size, so letters do not change shape between frames.
        sizes=layer['keys'].get('scale');full=max(sizes.values())/100*(zoom/max(1e-6,float(motion.curve(sizes,f-layer['at'],layer.get('ease',{}).get('scale')))/100)) if sizes and kind!='Sequence' else zoom
        up=layer.get('parent')
        while up:
            if ids[up]['keys'].get('scale') or ids[up]['preset'] in ('Pop','Scale','Elastic'):full=2**(math.ceil(math.log2(max(.01,full))*4-1e-6)/4);break
            up=ids[up].get('parent')
        while full>2*zoom>0:full/=2
        if kind in ('Glass panel','Bubble','Gradient','Particles') or kind in ('3D Scene','2D Graphic','Shader') or full*full*d['width']*d['height']*W*H>16e12:full=zoom
        full=full or .01
        w,h=max(2,round(d['width']*W/1000*full)),max(2,round(d['height']*H/1000*full))
        if kind=='Bubble':h=w
        if w*h>20000000:raise ValueError('Reduce layer dimensions for this resolution')
        cx,cy=W*d['x']/1000,H*d['y']/1000;turned=d['rotation'] if 'mesh' not in d else 0;rx,ry=d.get('rx',0),d.get('ry',0)
        moving=turned or rx or ry or zoom!=full or any(layer['keys'].get(n) for n in ('x','y'))
        plain=not motion.styled(d);t=d['time'];k=(H if H<=W else W)/1080*full;target=canvas.tex()
        if kind=='Gradient' and plain and not (turned or rx or ry):
            left,top=(cx-w/2,cy-h/2) if moving else (round(cx)-w//2,round(cy)-h//2)
            g.run('sky',None,(W,H),onto=target,a=(left,top,w,h),b=(*rgb(d['color']),t*.65),c=rgb(d['accent']),d=(opacity,));continue
        if kind=='Particles' and plain and not (turned or rx or ry):
            if 'dots' not in render.art:render.art['dots']=Pic.on(g.floats(dust()),g)
            g.f.glEnable(0x0C11);x0,y0=max(0,round(cx-w/2)),max(0,round(cy-h/2));g.f.glScissor(x0,y0,max(0,min(W,round(cx+w/2))-x0),max(0,min(H,round(cy+h/2))-y0))
            g.run('dots',render.art['dots'].t,(W,H),onto=target,vertices=660,a=(cx-w/2,cy-h/2,t),b=(w,h),c=rgb(d['color']),d=(opacity,));g.f.glDisable(0x0C11);continue
        if kind in ('Glass panel','Bubble') and not turned and plain and not rx and not ry:
            x,y=round(cx)-w//2,round(cy)-h//2;pic=glass_gpu(canvas,d,(x,y,w,h));render.put(canvas,pic,x,y,opacity);pic.free();continue
        if 'scale' in d:d=dict(d,scale=full*100)
        key=None;looks=tuple(repr(d.get(n)) for n in motion.OPTIONAL if n not in ('code','ease','name','parent','offset','scale','rx','ry'))
        if kind=='Code':
            c=d['code'];source=mockup.text_of(c);key=('Code',w,h,k,mockup.settings(source),mockup.moment(source,t,h,k),d['radius'],*looks)
        elif kind in STATIC and not d.get('reveal'):key=(kind,w,h,k,d['color'],d['accent'],d['text'],d['radius'],d['stroke'],repr(d['points']) if d['points'] else '',d.get('media') and p['media'][d['media']]['path'],*looks)
        ready=render.art.get(key) if key else None
        if ready is None:
            if kind=='Shader' and plain:
                made=shaders.layer_run(g,layer,d,w,h,max(W,H)/1920)
                if made is None:continue
                ready=Pic.on(motion.halos_gpu(g,g.chain('plus',made),d,k),g)
            elif kind=='3D Scene' and plain:
                # Drawn on the graphics card in the size of the output and never copied to memory.
                ready=Pic.on(motion.halos_gpu(g,scenes3d.texture(g,layer,d,w,h,fps,render),d,k),g)
            else:
                im=face_of(canvas,layer,d,p,f,render,w,h,k,full,(round(cx)-w//2,round(cy)-h//2))
                if im is None:continue
                im=im.convert('RGBA')
                if not plain:im=motion.decorate(im,d,k,False)
                up=g.upload(im);ready=Pic.on(motion.halos_gpu(g,g.run('plus',up,im.size),d,k),g)
            if key:keep(render.art,key,ready)
        n=ready.size
        if not moving:cx,cy=round(cx)-n[0]//2+n[0]/2,round(cy)-n[1]//2+n[1]/2
        M=motion.placed(n,cx,cy,rx,ry,turned,zoom/full)
        g.run('lay',ready.t,(W,H),onto=canvas.tex(),a=M[0],b=M[1],c=M[2],d=(opacity,))
        if not key:ready.free()
    return canvas
def keep(art,key,pic):
    """Keep recent layers. Older ones leave when they need more than the limit."""
    from .resources import limits
    limit=limits.vram<<19;art[key]=pic
    while len(art)>24 or sum(v.size[0]*v.size[1]*8 for v in art.values() if v.t is not None)>limit and len(art)>2:
        old=next(k for k in art if k!='dots');art.pop(old).free()
def composite(canvas,p,f,render):
    if canvas.g:return composite_gpu(canvas,p,f,render)
    W,H=canvas.size;ids={v['id']:v for v in p.get('layers',[])}
    for layer in p.get('layers',[]):
        if layer['kind']=='Group' or not motion.shown(layer,f,ids):continue
        from .timing import rate
        d=at(layer,f,rate(p));kind=d['kind']
        if kind=='Camera':motion.camera(canvas,aim.follow(p,layer,d,f,rate(p),W,H) if layer.get('target') else d);continue
        if kind=='Adjustment':adjust(canvas,d,f-layer['at'],W);continue
        if d.get('parent'):motion.world(layer,d,f,rate(p),ids,W/H)
        d['opacity']=max(0,min(100,d['opacity']));zoom=d.get('scale',100)/100
        w,h=max(2,round(d['width']*W/1000*zoom)),max(2,round(d['height']*H/1000*zoom))
        if kind=='Bubble':h=w
        cx,cy=round(W*d['x']/1000),round(H*d['y']/1000)
        x,y=cx-w//2,cy-h//2
        if w*h>20000000:raise ValueError('Reduce layer dimensions for this resolution')
        color=d['color'];t=d['time'];ready=None
        key=(kind,w,h,color,d['text'],d['radius'],d['stroke'],repr(d['points']),d.get('media') and p['media'][d['media']]['path'],round(d['rotation'],2),round(d['opacity'],1),*(repr(d[k]) for k in motion.OPTIONAL if k in d and k not in ('ease','parent','offset','name'))) if kind in STATIC and not d.get('reveal') else None
        k=H/1080*zoom if H<=W else W/1080*zoom
        if kind=='Code':
            c=d['code'];key=('Code',w,h,mockup.text_of(c),repr(mockup.state(c,t)),mockup.state(c,max(0,t-.2))[1],int(t%1.06<.6),d['radius'],round(d['rotation'],2),round(d['opacity'],1),*(repr(d.get(n)) for n in motion.OPTIONAL if n not in ('code','ease','name')),zoom)
        if key in render.art:ready=render.art[key]
        else:
            im=face_of(canvas,layer,d,p,f,render,w,h,k,zoom,(x,y))
            if im is None:continue
        if ready is None:
            if motion.styled(d):im=motion.decorate(im.convert('RGBA'),d,k)
            if d.get('rx') or d.get('ry'):im=motion.tilt(im.convert('RGBA'),d.get('rx',0),d.get('ry',0))
            if d['rotation'] and 'mesh' not in d:im=im.rotate(-d['rotation'],resample=Image.Resampling.BICUBIC,expand=True)
            if d['opacity']<100:im.putalpha(im.getchannel('A').point(lambda i:i*d['opacity']/100))
            ready=Pic(im,canvas.g)
            if key:
                if len(render.art)>23:render.art.pop(next(iter(render.art)))
                render.art[key]=ready
        if ready.g is not canvas.g:ready=Pic(ready.pil(),canvas.g)
        render.put(canvas,ready,cx-ready.size[0]//2,cy-ready.size[1]//2)
    return canvas
