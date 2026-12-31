"""Declarative motion design: easing, styling, groups, camera moves and reusable compositions.
Compositions are plain data. Nothing in them is ever executed."""
from bisect import bisect_right
from copy import deepcopy
from functools import lru_cache
from uuid import uuid4
import math,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops,ImageColor

EASES={'Linear':(0,0,1,1),'Ease in':(.42,0,1,1),'Ease out':(0,0,.58,1),'Ease in out':(.42,0,.58,1),'Smooth zoom':(.65,0,.35,1),'Overshoot':(.34,1.56,.64,1),'Hold':None}
# Optional whole-number layer properties. All of them accept keyframes.
EXTRA={'scale':(0,1000,100),'rx':(-80,80,0),'ry':(-80,80,0),'border':(0,100,0),'shadow':(0,100,0),'shadow_blur':(0,200,40),'shadow_x':(-200,200,0),
       'shadow_y':(-200,200,20),'glow':(0,100,0),'glow_size':(1,200,40),'angle':(-360,360,0),'size':(0,500,0)}
COLORS=('border_color','shadow_color','glow_color')
FONTS={'Segoe UI Bold':('segoeuib.ttf','DejaVuSans-Bold.ttf'),'Segoe UI':('segoeui.ttf','DejaVuSans.ttf'),'Segoe UI Light':('segoeuil.ttf',),'Arial':('arial.ttf',),'Arial Bold':('arialbd.ttf',),
       'Georgia':('georgia.ttf',),'Georgia Bold':('georgiab.ttf',),'Impact':('impact.ttf',),'Bahnschrift':('bahnschrift.ttf',),'Trebuchet Bold':('trebucbd.ttf',),
       'Consolas':('consola.ttf','DejaVuSansMono.ttf'),'Consolas Bold':('consolab.ttf',),'Cascadia Mono':('CascadiaMono.ttf','consola.ttf'),'Courier New':('cour.ttf',)}
OPTIONAL=(*EXTRA,*COLORS,'font','align','fill','mask','ease','parent','reveal','code','scene','assets','revisions','stages','sound','name','offset','target','stack','shader')
REVEALS=('letter','word','line');REVEAL_STYLES=('Fade','Rise','Drop','Pop','Slide','Wave')

@lru_cache(64)
def face(name,size):
    for file in (*FONTS.get(name,()),'segoeuib.ttf','DejaVuSans.ttf'):
        try:return ImageFont.truetype(file,size)
        except OSError:pass
    return ImageFont.load_default(size)

# Easing ------------------------------------------------------------------
def bezier(points,x):
    if points is None:return 0. if x<1 else 1.
    if x<=0 or x>=1:return 0. if x<=0 else 1.
    x1,y1,x2,y2=points;lo,hi=0.,1.
    if (x1,y1,x2,y2)==(0,0,1,1):return x
    for _ in range(22):
        t=(lo+hi)/2
        if 3*(1-t)**2*t*x1+3*(1-t)*t*t*x2+t**3<x:lo=t
        else:hi=t
    return 3*(1-t)**2*t*y1+3*(1-t)*t*t*y2+t**3
def curve(keys,x,eases=None):
    """Value of a keyframed property. An ease belongs to the key that starts the segment."""
    pairs=sorted((int(k),v) for k,v in keys.items());times=[k for k,_ in pairs]
    i=bisect_right(times,x)
    if i==0:return pairs[0][1]
    if i==len(pairs):return pairs[-1][1]
    (a,u),(b,v)=pairs[i-1],pairs[i];t=(x-a)/(b-a);ease=(eases or {}).get(str(a))
    if ease:t=bezier(EASES[ease] if isinstance(ease,str) else ease,t)
    return u+(v-u)*t
def check_ease(eases,keyed):
    if not isinstance(eases,dict):raise ValueError('Invalid easing')
    for prop,items in eases.items():
        if prop not in keyed or not isinstance(items,dict) or len(items)>1000:raise ValueError('Invalid easing property')
        for k,v in items.items():
            if not k.isdigit():raise ValueError('Easing uses key frame numbers')
            if isinstance(v,str):
                if v not in EASES:raise ValueError('Choose an easing: '+', '.join(EASES))
            elif not isinstance(v,list) or len(v)!=4 or not all(type(n) in (int,float) and math.isfinite(n) for n in v) or not (0<=v[0]<=1 and 0<=v[2]<=1 and -3<=v[1]<=4 and -3<=v[3]<=4):raise ValueError('A custom curve is [x1,y1,x2,y2] with x from 0 to 1')

# Validation --------------------------------------------------------------
def validate(p,v,ids):
    for k,(low,high,_) in EXTRA.items():
        if k in v and (type(v[k]) not in (int,float) or not math.isfinite(v[k]) or not low<=v[k]<=high):raise ValueError(f'Layer {k} must be from {low} to {high}')
    for k in COLORS:
        if k in v and not re.fullmatch('#[0-9A-Fa-f]{6}',str(v[k])):raise ValueError('Use RGB hex colors')
    if not fonts.ok(v.get('font','Segoe UI')):raise ValueError('Choose a listed font')
    if v.get('align','center') not in ('left','center','right') or v.get('fill','solid') not in ('solid','gradient'):raise ValueError('Invalid alignment or fill')
    if not isinstance(v.get('name',''),str) or len(v.get('name',''))>80:raise ValueError('Invalid layer name')
    if v.get('mask'):
        from .masks import validate as check
        check(v['mask'])
    if 'ease' in v:
        from .art import FIELDS
        check_ease(v['ease'],(*FIELDS,*EXTRA))
    r=v.get('reveal')
    if r is not None and (not isinstance(r,dict) or set(r)-{'by','style','each','duration','out'} or r.get('by') not in REVEALS or r.get('style') not in REVEAL_STYLES or any(type(r.get(k,100))!=int or not 1<=r.get(k,100)<=5000 for k in ('each','duration')) or type(r.get('out',False))!=bool):raise ValueError('Reveal needs by, style, each and duration in milliseconds')
    if (v['kind']=='Code')!=('code' in v):raise ValueError('Code layers need code settings')
    if 'code' in v:
        from .mockup import check as check_code
        check_code(v['code'])
    if v.get('target') is not None:
        from .aim import check as check_target
        check_target(v['target'],v,ids)
    if (v['kind']=='Shader')!=('shader' in v):raise ValueError('Shader layers need shader settings')
    if 'shader' in v:
        from .shaders import check_item
        if not isinstance(v['shader'],dict) or set(v['shader'])-{'code','params','pkeys','files'} or check_item(v['shader']).kind!='generator':raise ValueError('A Shader layer needs a generator. It cannot read other pictures.')
    if (v['kind']=='Adjustment')!=('stack' in v):raise ValueError('Adjustment layers need an effect stack')
    if 'stack' in v:
        from .effects import check_stack
        from .fx import LAYER
        check_stack(v['stack'])
        if any(e['name'] in LAYER for e in v['stack']):raise ValueError(' and '.join(LAYER)+' work on clips only')
    seen=set();parent=v.get('parent')
    while parent:
        up=ids.get(parent)
        if not up or up['kind']!='Group' or parent==v['id'] or parent in seen or len(seen)>5:raise ValueError('A parent must be a group without loops')
        seen.add(parent);parent=up.get('parent')

# Groups ------------------------------------------------------------------
def world(v,d,f,fps,ids,aspect=16/9):
    """Apply the parent groups to evaluated layer values d."""
    from .art import at
    parent=v.get('parent')
    while parent:
        up=ids[parent];g=at(up,f,fps);k=g.get('scale',100)/100;r=math.radians(g['rotation'])
        x,y=(d['x']-500)*k,(d['y']-500)*k
        d['x']=g['x']+x*math.cos(r)-y*math.sin(r)/aspect;d['y']=g['y']+x*math.sin(r)*aspect+y*math.cos(r)
        d['scale']=d.get('scale',100)*k;d['rotation']+=g['rotation'];d['opacity']*=g['opacity']/100
        parent=up.get('parent')
    return d
def shown(v,f,ids):
    while v:
        if not v['enabled'] or not v['at']<=f<v['at']+v['length']:return False
        v=ids.get(v.get('parent'))
    return True

# Perspective -------------------------------------------------------------
def homography(w,h,rx=0,ry=0,rz=0,scale=1):
    """Forward map of centered picture coordinates, with a mild lens."""
    a,b,c=[math.radians(n) for n in (rx,ry,rz)];F=1.4*max(w,h)
    X=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])
    Y=np.array([[math.cos(b),0,math.sin(b)],[0,1,0],[-math.sin(b),0,math.cos(b)]])
    Z=np.array([[math.cos(c),-math.sin(c),0],[math.sin(c),math.cos(c),0],[0,0,1]])
    R=X@Y@Z
    return np.array([[R[0,0]*scale,R[0,1]*scale,0],[R[1,0]*scale,R[1,1]*scale,0],[R[2,0]*scale/F,R[2,1]*scale/F,1]])
def tilt(im,rx,ry):
    w,h=im.size;H=homography(w,h,rx,ry);corners=[H@np.array([x,y,1]) for x in (-w/2,w/2) for y in (-h/2,h/2)]
    if min(q[2] for q in corners)<.05:return im
    W=math.ceil(2*max(abs(q[0]/q[2]) for q in corners))+2;T=math.ceil(2*max(abs(q[1]/q[2]) for q in corners))+2
    M=np.array([[1,0,w/2],[0,1,h/2],[0,0,1]])@np.linalg.inv(H)@np.array([[1,0,-W/2],[0,1,-T/2],[0,0,1]]);M/=M[2,2]
    return im.convert('RGBa').transform((W,T),Image.Transform.PERSPECTIVE,tuple(M.flat[:8]),Image.Resampling.BICUBIC).convert('RGBA')
from . import gpu,fonts
fonts.find()
gpu.SHADERS['warp']=gpu.CUBIC+'void main(){vec3 p=vec3(uv*size,1.);float w=dot(c.xyz,p);vec2 q=vec2(dot(a.xyz,p),dot(b.xyz,p))/w/size;vec4 v=cubic(src,q*size,size);float inside=step(0.,q.x)*step(0.,q.y)*step(q.x,1.)*step(q.y,1.)*step(0.,w);o=vec4(v.rgb*inside,1.);}'
def camera(canvas,d):
    """Move the picture made by everything below the camera layer."""
    W,H=canvas.size;zoom=max(.01,d.get('scale',100)/100)
    if zoom==1 and d['x']==500 and d['y']==500 and not d['rotation'] and not d.get('rx') and not d.get('ry'):return
    M=homography(W,H,d.get('rx',0),d.get('ry',0),-d['rotation'],zoom)
    M=np.array([[1,0,W*d['x']/1000],[0,1,H*d['y']/1000],[0,0,1]])@np.linalg.inv(M)@np.array([[1,0,-W/2],[0,1,-H/2],[0,0,1]]);M/=M[2,2]
    if canvas.g:
        canvas.set(canvas.g.run('warp',canvas.tex(),(W,H),a=(*M[0],0),b=(*M[1],0),c=(*M[2],0)))
    else:canvas.set(canvas.pil('RGB').transform((W,H),Image.Transform.PERSPECTIVE,tuple(M.flat[:8]),Image.Resampling.BICUBIC))

# Styling -----------------------------------------------------------------
def ramp(w,h,a,b,angle):
    r=math.radians(angle);yy,xx=np.mgrid[0:h,0:w].astype('f')
    t=(xx/w-.5)*math.cos(r)+(yy/h-.5)*math.sin(r);t=np.clip(t/(abs(math.cos(r))+abs(math.sin(r)))+.5,0,1)[:,:,None]
    return Image.fromarray((np.array(ImageColor.getrgb(a),'f')*(1-t)+np.array(ImageColor.getrgb(b),'f')*t).round().astype('uint8'))
def halo_steps(d,k):
    for name,x,y,size in (('shadow',d.get('shadow_x',0),d.get('shadow_y',20),d.get('shadow_blur',40)),('glow',0,0,d.get('glow_size',40))):
        if d.get(name):dx,dy,s=x*k,y*k,max(.3,size*k/2);yield name,dx,dy,s,math.ceil(s*3+max(abs(dx),abs(dy)))
def halos_gpu(g,t,d,k):
    """Shadow and glow of a premultiplied layer texture. Takes ownership of t."""
    for name,dx,dy,s,pad in halo_steps(d,k):
        size=(t.width()+2*pad,t.height()+2*pad);wide=g.run('copy_pad',t,size,a=(pad,pad));g.give(t);soft=g.blur(wide,s)
        color=[v/255 for v in ImageColor.getrgb(d.get(name+'_color',d['color'] if name=='glow' else '#000000'))]
        t=g.run('halo',wide,size,aux=soft,a=(round(dx),round(dy),d[name]/100*(1.8 if name=='glow' else 1)),b=color);g.give(wide,soft)
    return t
def placed(size,cx,cy,rx,ry,rotation,scale):
    """Rows of the map from frame pixels to layer pixels, or None when it is edge-on."""
    w,h=size;H=homography(w,h,rx,ry) if rx or ry else np.eye(3)
    if min((H@np.array([x,y,1]))[2] for x in (-w/2,w/2) for y in (-h/2,h/2))<.05:H=np.eye(3)
    r=math.radians(rotation);c,s=math.cos(r)*scale,math.sin(r)*scale
    M=np.array([[1,0,cx],[0,1,cy],[0,0,1]])@np.array([[c,-s,0],[s,c,0],[0,0,1]])@H@np.array([[1,0,-w/2],[0,1,-h/2],[0,0,1]])
    M=np.linalg.inv(M);return M/abs(M[2,2]) if M[2,2] else M
def styled(d):return d.get('fill')=='gradient' or d.get('mask') or any(d.get(k) for k in ('border','shadow','glow'))
def decorate(im,d,k,halos=True):
    """Fill, border, mask, shadow and glow. The layer stays centered. k is output pixels per 1080 lines."""
    if d.get('fill')=='gradient' and d['kind'] in ('Text','Rectangle','Ellipse','Pen'):
        fill=ramp(*im.size,d['color'],d['accent'],d.get('angle',0));fill.putalpha(im.getchannel('A'));im=fill
    n=round(d.get('border',0)*k)
    if n:
        alpha=im.getchannel('A')
        if d['kind']=='Text':
            pad=n+1;grown=Image.new('L',(im.width+2*pad,im.height+2*pad));grown.paste(alpha,(pad,pad));line=grown.filter(ImageFilter.GaussianBlur(n/2)).point(lambda v:min(255,v*6))
            out=Image.new('RGBA',grown.size,d.get('border_color','#000000'));out.putalpha(line);out.alpha_composite(im,(pad,pad));im=out
        else:
            inner=Image.new('L',(im.width+2,im.height+2));inner.paste(alpha,(1,1));inner=inner.filter(ImageFilter.GaussianBlur(max(.5,n/3))) if d['kind']!='Rectangle' else None
            if inner is None:
                inner=Image.new('L',im.size);r=min(im.size)*d['radius']/200;ImageDraw.Draw(inner).rounded_rectangle((n,n,im.width-1-n,im.height-1-n),max(0,r-n),fill=255) if min(im.size)>2*n+1 else None
            else:inner=inner.crop((1,1,im.width+1,im.height+1)).point(lambda v:max(0,min(255,(v-128)*2)))
            out=Image.new('RGBA',im.size,d.get('border_color','#ffffff'));out.putalpha(alpha);body=im.copy();body.putalpha(ImageChops.multiply(alpha,inner));out.alpha_composite(body);im=out
    if d.get('mask'):
        from .masks import apply as masked
        im=masked(im,d['mask'])
    if not halos:return im
    for name,dx,dy,s,pad in halo_steps(d,k):
        halo=Image.new('L',(im.width+2*pad,im.height+2*pad));halo.paste(im.getchannel('A'),(pad+round(dx),pad+round(dy)));halo=halo.filter(ImageFilter.GaussianBlur(s))
        strength=d[name]/100*(1.8 if name=='glow' else 1);out=Image.new('RGBA',halo.size,d.get(name+'_color',d['color'] if name=='glow' else '#000000'));out.putalpha(halo.point(lambda v:min(255,int(v*strength))))
        out.alpha_composite(im,(pad,pad));im=out
    return im

# Text --------------------------------------------------------------------
def text(d,w,h,H,out=None):
    """Styled text. With reveal, letters, words or lines enter one after another."""
    draw=ImageDraw.Draw(Image.new('L',(1,1)));name=d.get('font','Segoe UI Bold');body=d['text'];size=max(4,round(d.get('size',0)*H/1000)) if d.get('size') else max(1,int(h*.8))
    def lines(f):
        rows=[]
        for row in body.split('\n'):
            acc=''
            for word in row.split(' '):
                trial=acc+' '+word if acc else word
                if d.get('size') and acc and draw.textlength(trial,font=f)>w:rows.append(acc);acc=word
                else:acc=trial
            rows.append(acc)
        return rows
    f=face(name,size);rows=lines(f)
    if not d.get('size'):
        wide=max(draw.textlength(r,font=f) for r in rows);k=min(1,w/max(1,wide),1/(len(rows)*1.2*.8));f=face(name,max(1,int(size*k)));size=max(1,int(size*k))
    step=size*1.22;top=h/2-step*len(rows)/2+step/2;im=Image.new('RGBA',(w,max(h,math.ceil(step*len(rows)))));offset=(im.height-h)/2
    r=d.get('reveal');pen=ImageDraw.Draw(im);align=d.get('align','center');units=[]
    for j,row in enumerate(rows):
        width=draw.textlength(row,font=f);x={'left':0,'center':(w-width)/2,'right':w-width}[align];y=top+offset+j*step
        parts=[row] if not r or r['by']=='line' else re.findall(r'\S+\s*',row) if r['by']=='word' else list(row)
        done=''
        for part in parts:units.append((part,x+draw.textlength(done,font=f),y));done+=part
    if not r:
        for part,x,y in units:pen.text((x,y),part,font=f,fill=d['color'],anchor='lm')
        return im
    t=d['time']*1000;each,span=r.get('each',60),r.get('duration',350);style=r['style'];n=len(units);left=out*1000 if out is not None else 1e9
    for i,(part,x,y) in enumerate(units):
        u=min(1,max(0,(t-i*each)/span))
        if r.get('out'):u=min(u,min(1,max(0,(left-(n-1-i)*each*.5)/span)))
        if u<=0 or not part.strip():continue
        e=1-(1-u)**3;alpha=round(255*min(1,u*1.6));dx=dy=0;zoom=1
        if style=='Rise':dy=(1-e)*size*.8
        elif style=='Drop':dy=-(1-e)*size*.8
        elif style=='Slide':dx=-(1-e)*size
        elif style=='Pop':zoom=max(.05,1-(1-u)**2*math.cos(5*u))
        elif style=='Wave':dy=(1-e)*size*.5+math.sin(t/260-i*.6)*size*.08
        g=face(name,max(1,round(size*zoom)));color=(*ImageColor.getrgb(d['color']),alpha);mid=x+draw.textlength(part.rstrip(),font=f)/2
        # Drawn on its own layer so overlapping letters blend correctly.
        cell=Image.new('RGBA',(math.ceil(draw.textlength(part,font=g))+8,math.ceil(size*zoom*1.6)+4));ImageDraw.Draw(cell).text((4,cell.height/2),part,font=g,fill=color,anchor='lm')
        px,py=round((mid-draw.textlength(part.rstrip(),font=g)/2 if zoom!=1 else x)+dx-4),round(y+dy-cell.height/2)
        im.alpha_composite(cell,(max(0,px),max(0,py)),(max(0,-px),max(0,-py)))
    return im

# Reusable compositions ---------------------------------------------------
FORMAT='hoshi-composition'
def pack(p,ids,name):
    """Turn layers into reusable data. Children of a chosen group come along."""
    layers=p.get('layers',[]);chosen=set(ids)
    while True:
        more={v['id'] for v in layers if v.get('parent') in chosen}-chosen
        if not more:break
        chosen|=more
    items=[deepcopy(v) for v in layers if v['id'] in chosen]
    if not items:raise ValueError('Select a layer or group first')
    if any(v['kind'] in ('Image','Sequence') for v in items):raise ValueError('Compositions cannot contain project images or sequences')
    first=min(v['at'] for v in items)
    for v in items:
        v['at']-=first
        if v.get('parent') not in chosen:v.pop('parent',None)
        if v.get('target') and v['target']['layer'] not in chosen:v.pop('target')
    from .timing import rate
    return dict(format=FORMAT,version=1,name=name[:80],fps=rate(p),layers=items)
def place(data,at,fps,length=None):
    """Fresh, editable layers from composition data. They still pass full project validation."""
    if not isinstance(data,dict) or data.get('format')!=FORMAT or data.get('version')!=1 or not isinstance(data.get('layers'),list) or not 1<=len(data['layers'])<=200:raise ValueError('This is not a HoshiFrame composition')
    if type(data.get('fps')) not in (int,float) or not 1<=data['fps']<=240:raise ValueError('Invalid composition frame rate')
    from .art import make,FIELDS
    k=fps/data['fps'];names={};out=[]
    for v in data['layers']:
        if not isinstance(v,dict) or v.get('kind') in ('Image','Sequence',None):raise ValueError('Invalid composition layer')
        allowed=set(FIELDS)|set(OPTIONAL)|{'id','kind','at','length','enabled','color','accent','text','preset','keys','points','mesh','perspective','pose'}
        if set(v)-allowed:raise ValueError('Unknown composition property: '+', '.join(sorted(set(v)-allowed)))
        names[v.get('id')]=uuid4().hex
    scale=lambda items:{str(round(int(f)*k)):x for f,x in items.items()}
    for v in data['layers']:
        v=deepcopy(v);old=v.pop('id',None);item=make(v.pop('kind'),at+round(v.pop('at',0)*k),max(1,round(v.pop('length',150)*k)),**v);item['id']=names[old]
        item['keys']={n:scale(x) for n,x in item['keys'].items()}
        if 'ease' in item:item['ease']={n:scale(x) for n,x in item['ease'].items()}
        if item.get('parent'):item['parent']=names.get(item['parent'],'missing')
        if isinstance(item.get('target'),dict):item['target']=dict(item['target'],layer=names.get(item['target'].get('layer'),'missing'))
        out.append(item)
    roots=[v for v in out if not v.get('parent')]
    if len(roots)>1:
        first=min(v['at'] for v in out);group=make('Group',first,max(v['at']+v['length'] for v in out)-first,name=str(data.get('name','Composition'))[:80])
        for v in roots:v['parent']=group['id']
        out.insert(0,group)
    if length:
        full=max(v['at']+v['length'] for v in out)-at
        for v in out:
            if v['at']+v['length']==at+full:v['length']=max(1,at+length-v['at'])
    return out
