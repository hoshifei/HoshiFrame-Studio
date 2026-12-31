"""The scene language of 3D Scene layers.

A scene is a short text that looks like Python. It is never given to Python to run. The text is only parsed, and this
file walks through the parsed tree itself. It knows a fixed list of constructs and a fixed list of functions. There is no
import, no attribute of a Python object, no file, no network and no process that a scene could name. Steps, sizes and
nesting have limits that do not depend on the speed of the computer, so a scene gives the same result everywhere.

Values that change over time are formulas. `t` is the time in seconds, and `sin(t*2)` does not call anything. It makes a
small formula that is worked out for each frame. The text runs once, and a frame only works out formulas."""
import ast,math,re,threading,time
from collections import OrderedDict
import numpy as np

SOURCE=60000;STEPS=600_000;DEPTH=24;THINGS=1500;ITEMS=60_000;WORDS=2000;SECONDS=6.
class SceneError(ValueError):
    """A problem in a scene, with the line it is on."""
    def __init__(self,text,line=None):super().__init__((f'Line {line}: ' if line else '')+text);self.text=text;self.line=line
class Stopped(Exception):pass

# Formulas -------------------------------------------------------------------
class Expr:
    __slots__=('fn','args','name')
    def __init__(self,name,fn,*args):self.name,self.fn,self.args=name,fn,args
def value(x,env):
    """The value of a formula, or of a group of numbers that holds formulas, at one time or at many."""
    if type(x) is Expr:return x.fn(env,*[value(a,env) for a in x.args])
    if type(x) is tuple:return tuple([value(a,env) for a in x])
    return x
def moves(x):return type(x) is Expr or type(x) in (tuple,list) and any(moves(v) for v in x)
def spread(fn):
    """Work on numbers, and on groups of numbers part by part."""
    def run(env,*a):
        n=next((len(v) for v in a if type(v) is tuple),0)
        if not n:return fn(*a)
        if any(type(v) is tuple and len(v)!=n for v in a):raise SceneError('These groups of numbers have different lengths.')
        return tuple([fn(*[v[i] if type(v) is tuple else v for v in a]) for i in range(n)])
    return run
def divide(a,b):
    if type(b) in (int,float) and b==0:raise SceneError('Division by zero.')
    with np.errstate(all='ignore'):return a/b
def power(a,b):
    if type(a) in (int,float) and type(b) in (int,float):
        if abs(b)>64 or abs(a)>1e6 or a==0 and b<0 or a<0 and b!=int(b):raise SceneError('This power is outside of the limits.')
        return float(a)**b
    with np.errstate(all='ignore'):return np.power(np.abs(a),np.clip(b,-64,64))
def remainder(a,b):
    if type(b) in (int,float) and b==0:raise SceneError('Division by zero.')
    with np.errstate(all='ignore'):return np.mod(a,b) if isinstance(a,np.ndarray) or isinstance(b,np.ndarray) else a%b
def back(x):return 1+2.70158*(x-1)**3+1.70158*(x-1)**2
def bounce(x):
    x=np.asarray(x,float);n=7.5625
    return np.where(x<1/2.75,n*x*x,np.where(x<2/2.75,n*(x-1.5/2.75)**2+.75,np.where(x<2.5/2.75,n*(x-2.25/2.75)**2+.9375,n*(x-2.625/2.75)**2+.984375)))
EASES={'linear':lambda x:x,'smooth':lambda x:x*x*(3-2*x),'smoother':lambda x:x**3*(x*(6*x-15)+10),'in':lambda x:x**3,'out':lambda x:1-(1-x)**3,'expo':lambda x:np.where(np.asarray(x)>=1,1.,1-2.**(-10*np.asarray(x,float))),
    'back':back,'bounce':bounce,'elastic':lambda x:np.where(np.asarray(x)<=0,0.,np.where(np.asarray(x)>=1,1.,1+2.**(-10*np.asarray(x,float))*np.sin((np.asarray(x,float)*10-.75)*2.0943951))),'hold':lambda x:np.where(np.asarray(x)>=1,1.,0.)}
def eased(name):
    if name not in EASES:raise SceneError('Unknown ease. Use '+', '.join(EASES)+'.')
    return EASES[name]
def noise1(x,seed=0):
    x=np.asarray(x,float);i=np.floor(x);f=x-i;f=f*f*(3-2*f)
    def h(n):v=np.sin(n*127.1+seed*311.7)*43758.5453;return (v-np.floor(v))*2-1
    r=h(i)*(1-f)+h(i+1)*f;return r if r.ndim else float(r)
def noise(x,y=None,z=None):
    """Smooth random values from -1 to 1 along one, two or three directions."""
    if y is None:return noise1(x)
    a=np.broadcast_arrays(*[np.asarray(v,float) for v in (x,y,0 if z is None else z)]);i=[np.floor(v) for v in a];f=[v-n for v,n in zip(a,i)];f=[v*v*(3-2*v) for v in f];out=0.
    def h(p,q,r):v=np.sin(p*127.1+q*311.7+r*74.7)*43758.5453;return (v-np.floor(v))*2-1
    for k in range(8 if z is not None else 4):
        o=(k&1,k>>1&1,k>>2&1);w=1.
        for n in range(3):w=w*(f[n] if o[n] else 1-f[n])
        out=out+w*h(i[0]+o[0],i[1]+o[1],i[2]+o[2])
    return out if np.ndim(out) else float(out)
def layers(a,ridge):
    """Noise with finer noise on top: fbm(x, z, detail) or with y between. detail is the number of layers, up to 8."""
    n=5
    if len(a)>2:
        *a,n=a
        if not isinstance(n,(int,float)) or not 1<=n<=8:raise SceneError('The last value of fbm() and ridged() is the number of layers, 1 to 8.')
    out=0.;k=1.;total=0.
    for i in range(int(n)):
        s=2.03**i;v=noise(*[np.asarray(x,float)*s+i*17.13 for x in a]);v=(1-np.abs(v))**2*2-1 if ridge else v;out=out+v*k;total+=k;k*=.5
    out=out/total;return out if np.ndim(out) else float(out)
def curve(times,rows,ease):
    """Keyframes. Works for one time and for many."""
    times=np.array(times,float);rows=np.array(rows,float);fn=eased(ease);wide=rows.ndim==2
    def run(env,x):
        x=np.asarray(x,float);i=np.clip(np.searchsorted(times,x,'right')-1,0,max(0,len(times)-2));j=np.minimum(i+1,len(times)-1);gap=np.maximum(1e-9,times[j]-times[i])
        k=np.asarray(fn(np.clip((x-times[i])/gap,0,1)))
        if wide:r=rows[i]+(rows[j]-rows[i])*k[...,None];return tuple([r[...,c] if r.ndim>1 else float(r[c]) for c in range(rows.shape[1])])
        r=rows[i]+(rows[j]-rows[i])*k;return r if np.ndim(r) else float(r)
    return run
def smoothpath(points,closed=False):
    """A round line through all points, as a function of 0 to 1."""
    p=np.array(points,float)
    if closed:p=np.concatenate([p,p[:1]])
    before=2*p[0]-p[1] if not closed else p[-2];after=2*p[-1]-p[-2] if not closed else p[1];q=np.concatenate([[before],p,[after]]);n=len(p)-1
    def at(u):
        u=np.clip(np.asarray(u,float),0,1)*n;i=np.minimum(np.floor(u).astype(int),n-1);f=(u-i)[...,None];a,b,c,d=q[i],q[i+1],q[i+2],q[i+3]
        return .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3)
    return at
def hex_color(text):
    m=re.fullmatch('#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})',text)
    if not m:raise SceneError(f'“{text[:20]}” is not a color. Use “#ff8800”, a name or (red, green, blue) from 0 to 1.')
    v=m[1] if len(m[1])==6 else ''.join(c*2 for c in m[1]);return tuple([int(v[i:i+2],16)/255 for i in (0,2,4)])
NAMES={k:hex_color(v) for k,v in dict(white='#ffffff',black='#000000',gray='#808080',red='#ff3b3b',orange='#ff8c3a',yellow='#ffd84a',green='#48d17a',teal='#2ec4b6',cyan='#4fe3ff',blue='#3d6bff',navy='#0b1030',purple='#8a4dff',violet='#b48cff',pink='#ff7ac8',magenta='#ff3fd0',brown='#7a4a2a',gold='#ffc65c',silver='#dfe3ea',copper='#e08a5b').items()}
def color(v):
    if type(v)==str:return NAMES[v] if v in NAMES else hex_color(v)
    if type(v) is tuple and len(v)==3:return v
    if type(v) is Expr:return v
    raise SceneError('A color is “#ff8800”, a name such as “gold”, or (red, green, blue) from 0 to 1.')

# What a scene is made of -------------------------------------------------------
class Thing:
    """An object, light, camera, particle source or setting of a scene."""
    __slots__=('kind','name','props','parent','line','index','live','fixed')
    def __init__(self,kind,name,line,index):self.kind,self.name,self.line,self.index=kind,name,line,index;self.props={};self.parent=None;self.live=self.fixed=None
def num(low,high,default,still=False):return dict(type='number',low=low,high=high,default=default,still=still)
def vec(low,high,default,still=False):return dict(type='vector',low=low,high=high,default=default,still=still)
def pick(default,*choices):return dict(type='choice',choices=choices,default=default,still=True)
def tint(default=None):return dict(type='color',default=default,still=False)
def flag(default):return dict(type='bool',default=default,still=True)
def word(default,limit=80):return dict(type='text',limit=limit,default=default,still=True)
def dots(limit,size=3):return dict(type='points',limit=limit,size=size,default=None,still=True)
COMMON=dict(position=vec(-1000,1000,(0,0,0)),rotation=vec(-1e6,1e6,(0,0,0)),scale=vec(-1000,1000,(1,1,1)),start=num(0,36000,0,True),stop=num(0,36000,None,True),visible=num(0,1,1))
PATTERNS=('none','noise','checker','stripes','bricks','windows','marble','planet','clouds','wood','dots','grid','land')
MATERIAL=dict(color=tint((.72,.70,.85)),metallic=num(0,1,0),roughness=num(0,1,.45),glow=num(0,100,0),emission=tint(),opacity=num(0,1,1),color2=tint(),gradient=pick('none','none','x','y','z','radial'),
    pattern=pick('none',*PATTERNS),pattern_scale=num(.01,500,4),bump=num(0,10,0),texture=word(''),normal_map=word(''),reveal=num(0,1,1),shadow=flag(True),lit=flag(True),
    glass=num(0,1,0),ior=num(1,3,1.5),coat=num(0,1,0),coat_roughness=num(0,1,.05),fuzz=num(0,4,0),roughness_map=word(''),metallic_map=word(''),occlusion_map=word(''),emission_map=word(''),texture_scale=num(.001,1000,1),shader=word(''))
LOOKS=dict(gold=dict(color=(1,.72,.30),metallic=1,roughness=.2),chrome=dict(color=(.93,.94,.97),metallic=1,roughness=.06),silver=dict(color=(.86,.88,.92),metallic=1,roughness=.25),copper=dict(color=(.92,.52,.33),metallic=1,roughness=.24),
    glass=dict(color=(.80,.90,1),metallic=0,roughness=.04,opacity=.22),neon=dict(glow=4,roughness=.5),matte=dict(metallic=0,roughness=.95),plastic=dict(metallic=0,roughness=.28),rubber=dict(metallic=0,roughness=.8),water=dict(color=(.12,.42,.62),roughness=.05,opacity=.7),
    **{'clear glass':dict(color=(.97,.985,1),glass=1,roughness=.02,ior=1.5),'frosted glass':dict(color=(.93,.96,1),glass=1,roughness=.38,ior=1.45),'tinted glass':dict(color=(1,.62,.34),glass=1,roughness=.03,ior=1.5),'diamond':dict(color=(1,1,1),glass=1,roughness=.01,ior=2.4),
    'car paint':dict(color=(.62,.03,.07),metallic=.55,roughness=.38,coat=1,coat_roughness=.03),'lacquer':dict(color=(.02,.02,.03),roughness=.5,coat=1,coat_roughness=.02),'ceramic':dict(color=(.93,.91,.87),roughness=.55,coat=.8,coat_roughness=.08),'velvet':dict(color=(.32,.03,.10),roughness=.95,fuzz=1.6),'brushed steel':dict(color=(.72,.73,.76),metallic=1,roughness=.38)})
SHAPES=dict(
    box=dict(size=vec(0,1000,(1,1,1),True),bevel=num(0,.5,0,True)),sphere=dict(radius=num(.0001,1000,.5,True),detail=num(4,96,36,True)),cylinder=dict(radius=num(0,1000,.5,True),height=num(.0001,1000,1,True),top=num(0,1000,None,True),detail=num(3,128,40,True),open=flag(False)),
    cone=dict(radius=num(.0001,1000,.5,True),height=num(.0001,1000,1,True),detail=num(3,128,40,True)),plane=dict(size=vec(.0001,2000,(1,1,1),True),mirror=num(0,1,0)),torus=dict(radius=num(.0001,1000,.5,True),thickness=num(.0001,500,.14,True),detail=num(6,256,112,True)),
    crystal=dict(radius=num(.0001,1000,.5,True),height=num(.0001,1000,1.4,True),detail=num(3,12,6,True)),tube=dict(points=dots(2000),radius=num(.0001,100,.05,True),end_radius=num(0,100,None,True),closed=flag(False),smooth=flag(True),detail=num(3,48,10,True)),
    extrude=dict(outline=dict(type='outline',default=None,still=True),depth=num(.0001,1000,.3,True),bevel=num(0,10,0,True)),lathe=dict(points=dots(500,2),detail=num(3,128,48,True)),
    text=dict(text=word('Text',200),size=num(.001,1000,1,True),depth=num(0,100,.2,True),bevel=num(0,5,.02,True),font=word('Segoe UI Black'),spacing=num(-1,5,0,True),align=pick('center','left','center','right')),
    mesh=dict(vertices=dots(20000),faces=dict(type='faces',default=None,still=True),smooth=flag(False)),surface=dict(size=vec(.0001,2000,(10,1,10),True),detail=num(2,512,64,True),height=dict(type='formula',default=None,still=True)),
    model=dict(asset=word(''),fit=num(0,1000,1,True),animation=word(''),animation_speed=num(-20,20,1),animation_offset=num(-3600,3600,0,True),trim_start=num(0,3600,0,True),trim_end=num(0,3600,None,True),loop=flag(True),extras=flag(False)),
    land=dict(size=vec(.01,5000,(60,8,60),True),form=pick('mountains','mountains','hills','dunes','islands','canyon'),detail=num(16,768,320,True),features=num(.2,20,3,True),rugged=num(0,1,.5,True),erosion=num(0,1,.4,True),valley=num(0,1,0,True),seed=num(0,1e6,0,True),
        low_color=tint((.52,.45,.33)),ground_color=tint((.22,.33,.15)),high_color=tint((.36,.32,.29)),cliff_color=tint((.27,.25,.25)),snow_color=tint((.93,.95,1)),ground_from=num(-1,2,.1),high_from=num(-1,2,.5),snow_from=num(-1,2,.78),cliff_from=num(0,1.5,.42)))
OUTLINES=('star','heart','hexagon','triangle','circle','petal','arrow','gear')
LIGHT=dict(color=tint((1,1,1)),intensity=num(0,10000,1))
OTHERS=dict(
    group=dict(COMMON),
    ambient=dict(LIGHT,intensity=num(0,100,.25)),sun=dict(LIGHT,width=num(0,20,None),direction=vec(-100,100,(-.5,-1,-.6)),intensity=num(0,1000,3),shadow=flag(True),visible=COMMON['visible']),
    point=dict(LIGHT,position=COMMON['position'],intensity=num(0,10000,8),range=num(.01,10000,20),visible=COMMON['visible'],start=COMMON['start'],stop=COMMON['stop']),
    spot=dict(LIGHT,position=vec(-1000,1000,(0,4,3)),target=vec(-1000,1000,(0,0,0)),intensity=num(0,10000,30),angle=num(1,89,28),soft=num(0,1,.35),range=num(.01,10000,40),width=num(0,20,None),shadow=flag(True),visible=COMMON['visible'],start=COMMON['start'],stop=COMMON['stop']),
    camera=dict(position=vec(-10000,10000,(0,1,5)),target=vec(-10000,10000,(0,0,0)),fov=num(5,150,45),roll=num(-1e5,1e5,0),kind=pick('perspective','perspective','orthographic'),height=num(.001,10000,4),shake=num(0,10,0),near=num(.001,100,.05,True),far=num(1,100000,500,True),start=num(0,36000,0,True),blend=num(0,600,0,True)),
    cloud=dict(COMMON,size=vec(.001,5000,(6,3,4),True),density=num(0,100,1),color=tint((1,1,1)),color2=tint((.42,.45,.62)),form=pick('cloud','cloud','nebula'),detail=num(.1,20,1),cover=num(0,1,.5),glow=num(0,50,0),opacity=num(0,1,1),drift=vec(-1000,1000,(0,0,0),True),seed=num(0,1e6,0,True)),
    particles=dict(position=vec(-1000,1000,(0,0,0)),rate=num(0,100000,40,True),burst=num(0,200000,0,True),start=num(-3600,36000,0,True),stop=num(0,36000,None,True),life=num(.01,3600,2,True),speed=num(0,1000,1,True),spread=num(0,180,25,True),direction=vec(-1,1,(0,1,0),True),
        gravity=vec(-1000,1000,(0,-1,0),True),drag=num(0,50,0,True),turbulence=num(0,100,0,True),size=num(0,100,.05),end_size=num(0,100,None),color=tint((1,.8,.5)),end_color=tint(),opacity=num(0,1,1),fade=num(0,1,.6,True),shape=pick('glow','glow','spark','star','ring','snow','petal','square','smoke'),
        trail=num(0,10,0,True),spin=num(-10000,10000,0,True),box=vec(0,1000,(0,0,0),True),vary=num(0,1,.3,True),twinkle=num(0,1,0),seed=num(0,1e6,0,True),glow=num(0,100,1),points=dots(60000),gather=num(0,1,1),scatter=num(0,1000,3,True),blend=pick('auto','auto','add','normal'),visible=COMMON['visible'],depth=flag(True),
        colors=dict(type='colors',default=None,still=True),brightness_vary=num(0,1,0,True),attract=vec(-1000,1000,None),pull=num(-100,100,1),vortex=num(-100,100,0),axis=vec(-1,1,(0,1,0),True),source=dict(type='object',default=None,still=True)))
SETTINGS=dict(
    background=dict(color=tint((.02,.02,.06)),color2=tint(),kind=pick('vertical','vertical','radial','environment'),opacity=num(0,1,1)),
    environment=dict(sky=tint((.36,.40,.62)),horizon=tint((.16,.13,.26)),ground=tint((.03,.03,.06)),strength=num(0,50,1),softbox=num(0,50,1),turn=num(-1e6,1e6,0)),
    fog=dict(color=tint((.05,.05,.12)),density=num(0,10,.03),start=num(0,1000,0)),bloom=dict(strength=num(0,10,.6),threshold=num(0,20,1),radius=num(0,1,.6)),
    exposure=dict(value=num(0,50,1),tone=pick('film','film','soft','none'),contrast=num(.2,3,1),saturation=num(0,3,1)),
    focus=dict(target=dict(type='object',default=None,still=True),distance=num(.01,10000,5),amount=num(0,10,1),range=num(0,1000,.3)),shutter=dict(angle=num(0,720,180),samples=num(1,24,6,True)),
    vignette=dict(amount=num(0,1,.3)),
    shadows=dict(count=num(1,4,3,True),softness=num(0,10,1),strength=num(0,1,1),detail=num(1,2,1,True)),occlusion=dict(strength=num(0,3,1),radius=num(.001,100,.5)),
    haze=dict(color=tint((1,1,1)),density=num(0,10,.05),floor=num(-1000,1000,0),falloff=num(0,20,.3),noise=num(0,2,.5),noise_scale=num(.001,100,1),light=num(0,50,1),forward=num(-.9,.9,.45),reach=num(.1,10000,60),steps=num(8,96,40,True)))
SCHEMA={k:COMMON|MATERIAL|v for k,v in SHAPES.items()}|OTHERS|SETTINGS
FIRST=dict(shadows=['count','softness'],occlusion=['strength','radius'],haze=['color','density'],land=['size'],cloud=['position','size'],box=['size'],sphere=['radius'],cylinder=['radius','height'],cone=['radius','height'],plane=['size'],torus=['radius','thickness'],crystal=['radius','height'],tube=['points','radius'],extrude=['outline','depth'],lathe=['points'],text=['text','size','depth'],mesh=['vertices','faces'],surface=['height','size'],model=['asset'],
    group=['name'],ambient=['color','intensity'],sun=['direction','color','intensity'],point=['position','color','intensity'],spot=['position','target','color','intensity'],camera=['position','target','fov'],particles=['position'],background=['color','color2'],environment=['sky','horizon','ground'],fog=['color','density'],bloom=['strength','threshold'],exposure=['value'],focus=['distance','amount'],shutter=['angle','samples'],vignette=['amount'])
ALIAS=dict(cube='box',terrain='surface',text3d='text',light='point',emitter='particles')
def allowed(kind,name,d=None):
    d=d or SPACE
    if name=='parent' and kind in d.inside:return True
    return name in d.SCHEMA[kind]
def checked(kind,name,v,d=None):
    """A property value with its type and range checked. Formulas are limited to their range when a frame is worked out."""
    s=(d or SPACE).SCHEMA[kind][name];what=s['type']
    def bad(text):raise SceneError(f'{kind} {name}: {text}')
    if moves(v) and s['still'] and what!='formula':bad('this cannot change over time.')
    if type(v) is Thing:
        if name in ('target','position') and what=='vector' or what=='object':return v
        bad('an object cannot be used here.')
    if what=='number':
        if type(v)==bool:v=int(v)
        if type(v) is Expr:return v
        if type(v) not in (int,float):bad('use a number.')
        if not s['low']<=v<=s['high']:bad(f'use {s["low"]:g} to {s["high"]:g}.')
        return v
    if what=='vector':
        if type(v) in (int,float) and name in ('scale','size','gravity'):v=(v,v,v) if name!='gravity' else (0,-v,0)
        if type(v) is Expr:return v
        if type(v) is list:v=tuple(v)
        if type(v) is tuple and len(v)==2 and name=='size':v=(v[0],v[1],1) if kind=='plane' else (v[0],1,v[1])
        if type(v) is not tuple or len(v)!=3 or any(type(x) not in (int,float,Expr) for x in v):bad('use three numbers, such as (0, 1, 0).')
        if any(type(x) is not Expr and not s['low']<=x<=s['high'] for x in v):bad(f'use {s["low"]:g} to {s["high"]:g}.')
        return v
    if what=='pair':
        if type(v) in (int,float):v=(v,v)
        if type(v) is Expr:return v
        if type(v) is list:v=tuple(v)
        if type(v) is not tuple or len(v)!=2 or any(type(x) not in (int,float,Expr) for x in v):bad('use two numbers, such as (100, 40).')
        if any(type(x) is not Expr and not s['low']<=x<=s['high'] for x in v):bad(f'use {s["low"]:g} to {s["high"]:g}.')
        return v
    if what=='drawing':
        from .flat_shapes import drawing
        return drawing(v,bad)
    if what=='colors':
        if type(v) not in (list,tuple) or not 1<=len(v)<=6 or moves(v):bad('use a list of 1 to 6 colors.')
        return tuple([color(tuple(c) if type(c) is list else c) for c in v])
    if what=='color':return color(tuple(v) if type(v) is list else v)
    if what=='bool':
        if type(v) not in (bool,int):bad('use True or False.')
        return bool(v)
    if what=='choice':
        if v not in s['choices']:bad('use '+', '.join(s['choices'])+'.')
        return v
    if what=='text':
        if type(v)!=str or len(v)>s['limit']:bad(f'use a text of up to {s["limit"]} letters.')
        return v
    if what=='outline':
        if type(v)==str and (v in OUTLINES or v[:1] in 'Mm' and len(v)<=20000):return v
        return ('points',checked_points(v,2,2000,bad))
    if what=='points':return checked_points(v,s['size'],s['limit'],bad)
    if what=='faces':
        if type(v) not in (list,tuple) or not 1<=len(v)<=20000 or any(type(f) not in (list,tuple) or not 3<=len(f)<=8 or any(type(i)!=int or not 0<=i<20000 for i in f) for f in v):bad('use a list of corner numbers, such as [(0, 1, 2)].')
        return tuple([tuple(f) for f in v])
    if what=='formula':return v
    bad('unknown type.')
def checked_points(v,size,limit,bad):
    if type(v) not in (list,tuple) or not 2<=len(v)<=limit:bad(f'use a list of 2 to {limit} points.')
    out=[]
    for q in v:
        if type(q) not in (list,tuple) or len(q)!=size or any(type(x) not in (int,float) or not abs(x)<=10000 for x in q):bad(f'each point needs {size} plain numbers.')
        out.append(tuple(q))
    return tuple(out)

class Scene:
    """The result of a scene text. It holds only checked values and formulas."""
    def __init__(self,duration,aspect,fps,d=None):self.d=d or SPACE;self.things=[];self.names={};self.settings={};self.markers=[];self.duration,self.aspect,self.fps=duration,aspect,fps;self.steps=0;self.warnings=[];self.audio=False;self.notes=[]
    def add(self,kind,name,line,parent=None):
        if len(self.things)>=THINGS:raise SceneError(f'A scene has at most {THINGS} objects. Use copies() for many equal ones.')
        base=str(name or kind)[:60];n=1;name=base+' 1' if base==kind else base
        while name in self.names:n+=1;name=f'{base} {n}'
        thing=Thing(kind,name,line,len(self.things));thing.parent=parent;self.things.append(thing);self.names[name]=thing;return thing
    def find(self,who):
        if type(who) is Thing:return who
        if type(who)==str and who in self.names:return self.names[who]
        if type(who)==str and who in self.d.SETTINGS:return self.setting(who,None)
        near=[n for n in self.names if type(who)==str and who.lower()[:4] in n.lower()][:4];raise SceneError(f'There is no object named “{str(who)[:40]}”.'+(' Similar: '+', '.join(near)+'.' if near else ''))
    def setting(self,kind,line):
        if kind not in self.settings:self.settings[kind]=Thing(kind,kind,line,-1)
        return self.settings[kind]
    def cameras(self):return [v for v in self.things if v.kind=='camera']

class Func:
    __slots__=('name','params','defaults','body','scope')
class Break(Exception):pass
class Continue(Exception):pass
class Return(Exception):
    def __init__(self,v):self.v=v

T=Expr('t',lambda env:env['t'])
BIN={ast.Add:('+',lambda a,b:a+b),ast.Sub:('-',lambda a,b:a-b),ast.Mult:('*',lambda a,b:a*b),ast.Div:('/',divide),ast.FloorDiv:('//',lambda a,b:np.floor(divide(a,b)) if isinstance(a,np.ndarray) or isinstance(b,np.ndarray) else math.floor(divide(a,b))),ast.Mod:('%',remainder),ast.Pow:('**',power)}
BIN={k:(n,spread(f)) for k,(n,f) in BIN.items()}
COMPARE={ast.Lt:lambda a,b:a<b,ast.LtE:lambda a,b:a<=b,ast.Gt:lambda a,b:a>b,ast.GtE:lambda a,b:a>=b,ast.Eq:lambda a,b:a==b,ast.NotEq:lambda a,b:a!=b}
def number(x):return type(x) in (int,float) or isinstance(x,(np.floating,np.integer))
def tidy(x):
    """Plain numbers only. Very large ones would use memory without a limit, so they are refused."""
    if isinstance(x,(np.floating,np.integer,np.bool_)):x=x.item()
    if isinstance(x,np.ndarray) and x.ndim==0:x=x.item()
    if type(x) is tuple:return tuple([tidy(v) for v in x])
    if type(x)==int and abs(x)>2**53 or type(x)==float and not math.isfinite(x):raise SceneError('A number became too large.')
    return x
MATH={'sin':np.sin,'cos':np.cos,'tan':np.tan,'abs':np.abs,'floor':np.floor,'ceil':np.ceil,'fract':lambda x:x-np.floor(x),'exp':lambda x:np.exp(np.clip(x,-700,50)),'sqrt':lambda x:np.sqrt(np.maximum(0,x)),'log':lambda x:np.log(np.maximum(1e-12,x)),'sign':np.sign,'radians':np.radians,'degrees':np.degrees,'atan2':np.arctan2,
    'clamp':lambda x,a=0,b=1:np.minimum(np.maximum(x,a),b),'fbm':lambda *a:layers(a,False),'ridged':lambda *a:layers(a,True),'smoothstep':lambda a,b,x:(lambda k:k*k*(3-2*k))(np.clip((x-a)/np.where(np.asarray(b-a)==0,1e-9,b-a),0,1)),'noise':noise}
# Names that came later. Older texts may use them for values of their own, and that stays possible.
FREE=frozenset(('land','cloud','shadows','occlusion','haze','fbm','ridged'))
COUNTS=dict(fbm=(1,4),ridged=(1,4),atan2=(2,2),clamp=(1,3),smoothstep=(3,3),noise=(1,3))

class Machine:
    """Walks through the parsed text."""
    def __init__(self,scene,cancel=None):
        self.scene=scene;self.cancel=cancel;self.steps=0;self.depth=0;self.started=time.monotonic();self.rng=np.random.default_rng(1);self.parents=[];self.line=None;self.items=0
        self.root=dict(t=T,pi=math.pi,tau=math.tau,duration=scene.duration,aspect=scene.aspect,fps=scene.fps)
        self.d=scene.d
        for k,v in self.d.LOOKS.items():self.root[k]=dict(v)
        self.root|=self.d.root(scene)
    def tick(self,n=1):
        self.steps+=n
        if self.steps>STEPS:raise SceneError('This scene does too much work. A loop may never end, or it makes too many things one by one. Use copies() or particles() for many.',self.line)
        if self.steps&1023<n:
            if self.cancel is not None and self.cancel.is_set():raise Stopped()
            if time.monotonic()-self.started>SECONDS:raise SceneError('This scene takes too long to work out.',self.line)
    def hold(self,n):
        self.items+=n
        if self.items>ITEMS*8:raise SceneError('This scene makes too many values.')
        self.tick(max(1,n//16))
    def lookup(self,scope,name):
        for s in reversed(scope):
            if name in s:return s[name]
        d=self.d
        if name in d.API or name in d.ALIAS or name in MATH:return name if name not in d.ALIAS else d.ALIAS[name]
        import difflib
        near=difflib.get_close_matches(name,[*self.root,*d.API,*d.ALIAS,*MATH,*(k for s in scope for k in s)],1);raise SceneError(f'“{name}” is not known here.'+(f' Did you mean “{near[0]}”?' if near else ''))
    # Statements
    def block(self,body,scope):
        for node in body:
            self.line=node.lineno;self.tick()
            try:self.statement(node,scope)
            except SceneError as exc:
                if exc.line is None:raise SceneError(exc.text,self.line) from None
                raise
    def statement(self,n,scope):
        k=type(n)
        if k is ast.Expr:self.ev(n.value,scope)
        elif k is ast.Assign:
            v=self.ev(n.value,scope)
            for target in n.targets:self.assign(target,v,scope)
        elif k is ast.AugAssign:self.assign(n.target,self.binary(type(n.op),self.ev(n.target,scope),self.ev(n.value,scope)),scope)
        elif k is ast.If:self.block(n.body if self.truth(self.ev(n.test,scope)) else n.orelse,scope)
        elif k is ast.For:
            if n.orelse:raise SceneError('else after a loop is not available.')
            for v in self.each(self.ev(n.iter,scope)):
                self.tick();self.assign(n.target,v,scope)
                try:self.block(n.body,scope)
                except Continue:pass
                except Break:break
        elif k is ast.While:
            while self.truth(self.ev(n.test,scope)):
                self.tick()
                try:self.block(n.body,scope)
                except Continue:pass
                except Break:break
        elif k is ast.FunctionDef:
            a=n.args
            if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or n.decorator_list:raise SceneError('Functions use simple names in brackets.')
            f=Func();f.name=n.name;f.params=[x.arg for x in a.args];f.defaults=[self.ev(x,scope) for x in a.defaults];f.body=n.body;f.scope=list(scope);scope[-1][n.name]=f
        elif k is ast.Return:raise Return(self.ev(n.value,scope) if n.value else None)
        elif k is ast.Pass:pass
        elif k is ast.Break:raise Break()
        elif k is ast.Continue:raise Continue()
        elif k is ast.With:
            if len(n.items)!=1:raise SceneError('Use one group after with.')
            g=self.ev(n.items[0].context_expr,scope)
            if type(g) is not Thing or g.kind not in ('group',*SHAPES):raise SceneError('Use with group("name"): and the objects of the group below it.')
            if n.items[0].optional_vars:self.assign(n.items[0].optional_vars,g,scope)
            self.parents.append(g)
            try:self.block(n.body,scope)
            finally:self.parents.pop()
        else:raise SceneError(NOT.get(k.__name__,f'{k.__name__} is not part of the scene language.'))
    def assign(self,target,v,scope):
        if type(target) is ast.Name:
            if target.id in self.d.API and target.id not in FREE or target.id=='t':raise SceneError(f'“{target.id}” is a name of the scene language. Choose another name.')
            scope[-1][target.id]=v
        elif type(target) in (ast.Tuple,ast.List):
            got=list(self.each(v))
            if len(got)!=len(target.elts):raise SceneError(f'{len(target.elts)} names need {len(target.elts)} values, but there are {len(got)}.')
            for a,b in zip(target.elts,got):self.assign(a,b,scope)
        elif type(target) is ast.Attribute:
            thing=self.ev(target.value,scope)
            if type(thing) is not Thing:raise SceneError('Only objects have properties.')
            self.change(thing,{target.attr:v})
        elif type(target) is ast.Subscript:
            box=self.ev(target.value,scope);i=self.ev(target.slice,scope)
            if type(box) is not list or type(i)!=int or not -len(box)<=i<len(box):raise SceneError('Only a place inside of a list can be replaced.')
            box[i]=v
        else:raise SceneError('This cannot be given a value.')
    def truth(self,v):
        if type(v) is Expr:raise SceneError('A choice in the text is made once, before time starts. Use when(t > 2, a, b) for a value that changes.')
        return bool(v)
    def each(self,v):
        if type(v) is range or type(v) in (list,tuple,str):return v
        raise SceneError('Use a list or range() here.')
    # Values
    def ev(self,n,scope):
        self.tick();k=type(n)
        if k is ast.Constant:
            v=n.value
            if v is None or type(v) in (bool,int,float,str):return tidy(v)
            raise SceneError('This kind of value is not available.')
        if k is ast.Name:return self.lookup(scope,n.id)
        if k is ast.Call:return self.call(n,scope)
        if k is ast.BinOp:return self.binary(type(n.op),self.ev(n.left,scope),self.ev(n.right,scope))
        if k is ast.UnaryOp:
            v=self.ev(n.operand,scope)
            if type(n.op) is ast.Not:return when_not(v) if type(v) is Expr else not v
            if type(n.op) is ast.USub:return self.binary(ast.Mult,v,-1) if type(v) in (Expr,tuple) else -v if number(v) else self.wrong('-',v,'')
            if type(n.op) is ast.UAdd:return v
        if k is ast.Tuple:return tuple([self.ev(x,scope) for x in n.elts])
        if k is ast.List:self.hold(len(n.elts));return [self.ev(x,scope) for x in n.elts]
        if k is ast.Dict:
            if any(x is None for x in n.keys):raise SceneError('** is not available.')
            return {self.ev(a,scope):self.ev(b,scope) for a,b in zip(n.keys,n.values) if type(a) is ast.Constant and type(a.value)==str or self.wrong('{}','','')}
        if k is ast.Compare:
            left=self.ev(n.left,scope);out=True
            for op,right in zip(n.ops,n.comparators):
                right=self.ev(right,scope)
                if type(op) in (ast.In,ast.NotIn):r=(left in self.each(right))!=(type(op) is ast.NotIn)
                elif type(op) not in COMPARE:raise SceneError('Use <, <=, >, >=, == or !=.')
                elif type(left) is Expr or type(right) is Expr:r=Expr('compare',(lambda f:lambda env,a,b:f(a,b))(COMPARE[type(op)]),left,right)
                else:
                    try:r=COMPARE[type(op)](left,right)
                    except TypeError:self.wrong('and',left,right)
                out=both(out,r) if out is not True else r;left=right
            return out
        if k is ast.BoolOp:
            got=None
            for x in n.values:
                v=self.ev(x,scope)
                if type(v) is Expr or type(got) is Expr:got=v if got is None else both(got,v) if type(n.op) is ast.And else either(got,v);continue
                got=v
                if bool(v)!=(type(n.op) is ast.And):return v
            return got
        if k is ast.IfExp:return self.ev(n.body if self.truth(self.ev(n.test,scope)) else n.orelse,scope)
        if k is ast.Subscript:
            box=self.ev(n.value,scope)
            if type(n.slice) is ast.Slice:
                a,b,c=(self.ev(x,scope) if x else None for x in (n.slice.lower,n.slice.upper,n.slice.step))
                if type(box) not in (list,tuple,str) or any(type(x) not in (int,type(None)) for x in (a,b,c)) or c==0:raise SceneError('Use whole numbers for a part of a list.')
                out=box[a:b:c];self.hold(len(out));return out
            i=self.ev(n.slice,scope)
            if type(i)==float and i==int(i):i=int(i)
            if type(box) is dict and i in box:return box[i]
            if type(box) is Expr and i in (0,1,2):return Expr('part',lambda env,v,j=i:v[j] if type(v) is tuple else v,box)
            if type(box) not in (list,tuple,str) or type(i)!=int:raise SceneError('Use a whole number to take one item of a list.')
            if not -len(box)<=i<len(box):raise SceneError(f'The list has {len(box)} items, so there is no number {i}.')
            return box[i]
        if k is ast.Attribute:
            v=self.ev(n.value,scope)
            if type(v) is Thing:
                if n.attr=='name':return v.name
                if allowed(v.kind,n.attr) and n.attr!='parent':return v.props.get(n.attr,SCHEMA[v.kind][n.attr]['default'])
                raise SceneError(f'A {v.kind} has no property “{n.attr}”.')
            if type(v) is tuple and n.attr in ('x','y','z') and len(v)>'xyz'.index(n.attr):return v['xyz'.index(n.attr)]
            raise SceneError('A dot is only used for the properties of an object, such as star.position.')
        if k is ast.ListComp:
            out=[];inner=[*scope,{}]
            def step(i):
                if i==len(n.generators):out.append(self.ev(n.elt,inner));self.hold(1);return
                g=n.generators[i]
                for v in self.each(self.ev(g.iter,inner)):
                    self.tick();self.assign(g.target,v,inner)
                    if all(self.truth(self.ev(c,inner)) for c in g.ifs):step(i+1)
            step(0);return out
        if k is ast.JoinedStr:
            text=''
            for part in n.values:
                if type(part) is ast.Constant:text+=str(part.value);continue
                v=self.ev(part.value,scope);form=''
                if part.format_spec:form=''.join(x.value for x in part.format_spec.values if type(x) is ast.Constant)
                if type(v) not in (int,float,str,bool) or not re.fullmatch(r'0?\d{0,2}(\.\d{1,2})?[dfg]?',form):raise SceneError('Texts can hold numbers and words, such as f"{n:02d}".')
                try:text+=format(int(v) if form.endswith('d') and type(v)==float and v==int(v) else v,form)
                except ValueError:raise SceneError('This number format does not fit the value.') from None
            if len(text)>WORDS:raise SceneError('This text is too long.')
            return text
        if k is ast.Lambda:
            f=Func();f.name='formula';f.params=[x.arg for x in n.args.args];f.defaults=[];f.body=n.body;f.scope=list(scope);return f
        raise SceneError(NOT.get(k.__name__,f'{k.__name__} is not part of the scene language.'))
    def wrong(self,op,a,b):raise SceneError(f'“{op}” does not work with these values.')
    def binary(self,op,a,b):
        if op not in BIN:raise SceneError('Use +, -, *, /, //, % or **.')
        name,fn=BIN[op]
        if type(a)==str and type(b)==str and name=='+':
            if len(a)+len(b)>WORDS:raise SceneError('This text is too long.')
            return a+b
        if type(a) is list and type(b) is list and name=='+':self.hold(len(a)+len(b));return a+b
        fine=lambda v:number(v) or type(v) in (bool,Expr) or type(v) is tuple and len(v)<=4 and all(number(x) or type(x) is Expr for x in v)
        if not fine(a) or not fine(b):self.wrong(name,a,b)
        if moves(a) or moves(b):return Expr(name,fn,a,b)
        return tidy(fn(None,a,b))
    # Calls
    def call(self,n,scope):
        if type(n.func) is ast.Attribute:
            box=self.ev(n.func.value,scope)
            if type(box) is list and n.func.attr=='append' and len(n.args)==1:self.hold(1);box.append(self.ev(n.args[0],scope));return None
            raise SceneError('Only list.append(value) is called with a dot.')
        f=self.ev(n.func,scope);args=[];line=n.lineno
        for a in n.args:
            if type(a) is ast.Starred:args.extend(self.each(self.ev(a.value,scope)))
            else:args.append(self.ev(a,scope))
        named={}
        for x in n.keywords:
            if x.arg is None:raise SceneError('** is not available.')
            named[x.arg]=self.ev(x.value,scope)
        return self.use(f,args,named,line)
    def use(self,f,args,named,line=None):
        self.tick()
        if type(f) is Func:
            if len(args)>len(f.params) or any(k not in f.params for k in named):raise SceneError(f'{f.name}() uses: '+', '.join(f.params))
            local=dict(zip(f.params[len(f.params)-len(f.defaults):],f.defaults))|dict(zip(f.params,args))|named
            if len(local)<len(f.params):raise SceneError(f'{f.name}() needs: '+', '.join(p for p in f.params if p not in local))
            self.depth+=1
            if self.depth>DEPTH:self.depth-=1;raise SceneError(f'{f.name}() calls itself too often. At most {DEPTH} levels are possible.')
            try:
                if type(f.body) is not list:return self.ev(f.body,[*f.scope,local])
                self.block(f.body,[*f.scope,local])
            except Return as r:return r.v
            finally:self.depth-=1
            return None
        if type(f)!=str:raise SceneError('This is not a function.')
        if f in MATH:
            low,high=COUNTS.get(f,(1,1))
            if not low<=len(args)<=high:raise SceneError(f'{f}() takes {low}'+(f' to {high}' if high>low else '')+' values.')
            if named or any(not (number(v) or type(v) in (Expr,bool,tuple)) for v in args):raise SceneError(f'{f}() needs numbers.')
            return self.formula(f,spread(MATH[f]),*args)
        if f in self.d.FUNCTIONS:
            try:return self.d.FUNCTIONS[f](self,*args,**named)
            except TypeError as exc:
                if 'argument' in str(exc):raise SceneError(f'Use {self.d.API[f][0]}') from None
                raise SceneError(f'{f}() does not work with these values.') from None
        return self.make(f,args,named,line)
    def formula(self,name,fn,*args):
        if any(moves(a) for a in args):return Expr(name,fn,*args)
        try:return tidy(fn(None,*args))
        except TypeError:raise SceneError(f'{name}() does not work with these values.') from None
    def make(self,kind,args,named,line):
        d=self.d;given=dict(zip(d.FIRST.get(kind,[]),args))
        if len(args)>len(d.FIRST.get(kind,[])):raise SceneError(f'{kind}() has too many values without a name. Write {d.API[kind][0]}')
        for k in given:
            if k in named:raise SceneError(f'{k} is given twice.')
        given|=named;look=given.pop('material',None)
        if kind in d.SETTINGS:thing=self.scene.setting(kind,line)
        else:
            parent=given.pop('parent',self.parents[-1] if self.parents and kind in d.inside else None)
            if parent is not None:parent=self.scene.find(parent)
            thing=self.scene.add(kind,given.pop('name',None),line,parent)
        if look is not None:
            if type(look)==str and look in d.LOOKS:look=d.LOOKS[look]
            if type(look) is not dict:raise SceneError('Use a material such as gold, or material(color="#ff8800").')
            given=dict(look)|given
        self.change(thing,given)
        return thing
    def change(self,thing,given):
        SCHEMA,LOOKS=self.d.SCHEMA,self.d.LOOKS
        for k,v in given.items():
            if k=='material' and LOOKS:
                look=LOOKS.get(v) if type(v)==str else v
                if type(look) is not dict:raise SceneError('Use a material such as gold.')
                self.change(thing,look);continue
            if not allowed(thing.kind,k,self.d):
                import difflib
                near=difflib.get_close_matches(k,SCHEMA[thing.kind],1);raise SceneError(f'{thing.kind}() has no “{k}”.'+(f' Did you mean “{near[0]}”?' if near else ' It has: '+', '.join(SCHEMA[thing.kind])))
            if k=='parent':
                up=self.scene.find(v) if v is not None else None;at=up
                while at is not None:
                    if at is thing:raise SceneError('An object cannot be inside of itself.')
                    at=at.parent
                thing.parent=up;continue
            if v is None and SCHEMA[thing.kind][k]['default'] is None:thing.props.pop(k,None);continue
            if k=='height' and thing.kind=='surface':
                if type(v) is not Func or len(v.params)!=2:raise SceneError('surface() needs a formula with two names, such as lambda x, z: sin(x) * 0.3.')
                v=self.use(v,[Expr('x',lambda env:env['x']),Expr('z',lambda env:env['z'])],{})
                if not (number(v) or type(v) is Expr):raise SceneError('The formula of a surface must give a height.')
            if SCHEMA[thing.kind][k]['type'] in ('points','faces','outline','drawing') and type(v) in (list,tuple):self.hold(len(v))
            if (k=='target' or SCHEMA[thing.kind][k]['type']=='object') and type(v)==str:v=self.scene.find(v)
            if v is thing:raise SceneError('An object cannot use itself.')
            thing.props[k]=checked(thing.kind,k,v,self.d)
def both(a,b):return Expr('and',lambda env,x,y:np.logical_and(x,y),a,b)
def either(a,b):return Expr('or',lambda env,x,y:np.logical_or(x,y),a,b)
def when_not(a):return Expr('not',lambda env,x:np.logical_not(x),a)
NOT=dict(Import='import is not available. Everything a scene needs is already here.',ImportFrom='import is not available. Everything a scene needs is already here.',ClassDef='Classes are not available. Use def and group().',Try='try is not available.',Global='global is not available.',Nonlocal='nonlocal is not available.',Delete='del is not available.',Raise='raise is not available.',Assert='assert is not available.',
    AsyncFunctionDef='async is not available.',Await='await is not available.',Yield='yield is not available.',SetComp='Use a list in [ ] instead.',DictComp='Use a list in [ ] instead.',GeneratorExp='Put [ ] around this list.',Set='Use a list in [ ] instead.',NamedExpr=':= is not available.',Match='match is not available. Use if.')

# Functions that make values -----------------------------------------------------
def whole(v,low,high,what):
    if type(v)==float and v==int(v):v=int(v)
    if type(v)!=int or not low<=v<=high:raise SceneError(f'{what}: use a whole number from {low} to {high}.')
    return v
def plain(v,what='This'):
    if not number(v):raise SceneError(what+' needs a plain number.')
    return float(v)
def number_list(m,*a):
    if not 1<=len(a)<=3:raise SceneError('Use range(count).')
    a=[whole(v,-10**6,10**6,'range') for v in a]
    if len(a)==3 and a[2]==0:raise SceneError('range() needs a step.')
    r=range(*a)
    if len(r)>ITEMS:raise SceneError('This range is too long.')
    return r
def rows_of(values):
    if all(type(v)==str or type(v) is tuple and len(v)==3 for v in values) and any(type(v)==str for v in values):values=[color(v) for v in values]
    if moves(values):raise SceneError('Keyframe values are plain numbers. Add two animations with + instead.')
    if all(number(v) for v in values):return [float(v) for v in values]
    if all(type(v) is tuple and len(v)==len(values[0]) and all(number(x) for x in v) for v in values):return [[float(x) for x in v] for v in values]
    raise SceneError('Keyframes need values of one kind: numbers, (x, y, z) or colors.')
def keys(m,frames,ease='smooth'):
    if type(frames) not in (list,tuple) or not 1<=len(frames)<=2000 or any(type(f) not in (list,tuple) or len(f)!=2 for f in frames):raise SceneError('Use keys([(0, value), (2, value)], "smooth").')
    times=[plain(f[0],'A time') for f in frames]
    if any(b<=a for a,b in zip(times,times[1:])):raise SceneError('The times of keyframes must grow.')
    return Expr('keys',curve(times,rows_of([f[1] for f in frames]),ease),T)
def ramp(m,start,stop,a=0,b=1,ease='smooth'):
    start,stop=plain(start,'start'),plain(stop,'stop')
    if stop<=start:raise SceneError('ramp() must stop after it starts.')
    return Expr('ramp',curve([start,stop],rows_of([a,b]),ease),T)
def wave(m,speed=1,low=-1,high=1,phase=0):return m.formula('wave',spread(lambda t,s,a,b,p:a+(b-a)*(.5+.5*np.sin((t*s+p)*math.tau))),T,speed,low,high,phase)
def pulse(m,at,length=.5,attack=.04):
    at,length,attack=plain(at),max(.001,plain(length)),max(.0001,plain(attack))
    return Expr('pulse',lambda env,t:np.where(t<at,0.,np.where(t<at+attack,(t-at)/attack,np.exp(-np.maximum(0,t-at-attack)*4.6/length))) if isinstance(t,np.ndarray) else 0. if t<at else (t-at)/attack if t<at+attack else math.exp(-min(700,(t-at-attack)*4.6/length)),T)
def when(m,test,a,b):
    if type(a)==str or type(b)==str:a,b=color(a),color(b)
    if type(test) is not Expr:return a if test else b
    def run(env,q,x,y):return tuple([np.where(q,i,j) if isinstance(q,np.ndarray) else i if q else j for i,j in zip(x,y)]) if type(x) is tuple else np.where(q,x,y) if isinstance(q,np.ndarray) else x if q else y
    if type(a) is tuple and type(b) is tuple and len(a)!=len(b):raise SceneError('Both values of when() must be of one kind.')
    return Expr('when',run,test,a,b)
def mix(m,a,b,k):
    if type(a)==str or type(b)==str:a,b=color(a),color(b)
    return m.formula('mix',spread(lambda x,y,q:x+(y-x)*np.minimum(np.maximum(q,0),1)),a,b,k)
def path(m,points,start=0,stop=None,ease='smooth',closed=False):
    pts=checked_points(points,3,500,lambda s:(_ for _ in ()).throw(SceneError('path(): '+s)));at=smoothpath(pts,bool(closed));stop=m.scene.duration if stop is None else plain(stop);start=plain(start);fn=eased(ease)
    if stop<=start:raise SceneError('path() must stop after it starts.')
    def run(env,t):r=at(fn(np.clip((np.asarray(t,float)-start)/(stop-start),0,1)));return tuple([r[...,i] if r.ndim>1 else float(r[i]) for i in range(3)])
    return Expr('path',run,T)
def orbit(m,center=(0,0,0),radius=5,height=1,speed=20,angle=0):
    if type(center) is not tuple:raise SceneError('The center needs three numbers.')
    a=m.binary(ast.Mult,m.binary(ast.Add,m.binary(ast.Mult,T,speed),angle),math.pi/180);s,c=m.formula('sin',spread(np.sin),a),m.formula('cos',spread(np.cos),a);add=lambda x,y:m.binary(ast.Add,x,y)
    return (add(center[0],m.binary(ast.Mult,s,radius)),add(center[1],height),add(center[2],m.binary(ast.Mult,c,radius)))
def audio(m,band='level'):
    if band not in ('level','bass','mid','high','beat'):raise SceneError('Use level, bass, mid, high or beat.')
    m.scene.audio=True;return Expr('audio',lambda env,t:env['audio'](band,t),T)
def random(m,a=1,b=None):
    if type(a) is list or type(a) is tuple and b is None:
        if not a:raise SceneError('The list is empty.')
        return a[int(m.rng.integers(len(a)))]
    a,b=(0,a) if b is None else (a,b);return float(m.rng.uniform(plain(a),plain(b)))
def seed(m,n):m.rng=np.random.default_rng(whole(n,0,2**31,'seed'))
def minimum(fn,name):
    def run(m,*a):
        if len(a)==1 and type(a[0]) in (list,tuple):a=tuple(a[0])
        if len(a)<2:raise SceneError(f'{name}() needs at least two numbers.')
        out=a[0]
        for v in a[1:]:out=m.formula(name,spread(fn),out,v)
        return out
    return run
def length(m,v):
    if type(v) not in (list,tuple,str,range):raise SceneError('len() needs a list or text.')
    return len(v)
def pointlist(m,a):m.hold(len(a));return [tuple([float(x) for x in p]) for p in a]
def grid(m,x,y=1,z=1,gap=1):
    x,y,z=(whole(v,1,500,'grid') for v in (x,y,z));gap=plain(gap)
    if x*y*z>ITEMS:raise SceneError('This grid has too many points.')
    return pointlist(m,np.stack(np.meshgrid(*[(np.arange(n)-(n-1)/2)*gap for n in (x,y,z)],indexing='ij'),-1).reshape(-1,3))
def ring(m,count,radius=1,y=0,turn=0):a=np.arange(whole(count,1,ITEMS,'ring'))*math.tau/count+math.radians(plain(turn));return pointlist(m,np.stack([np.sin(a)*plain(radius),np.full(len(a),plain(y)),np.cos(a)*plain(radius)],-1))
def spiral(m,count,radius=1,height=2,turns=4,top=None):
    k=np.linspace(0,1,whole(count,2,ITEMS,'spiral'));r=plain(radius)+((plain(radius) if top is None else plain(top))-plain(radius))*k;a=k*plain(turns)*math.tau;return pointlist(m,np.stack([np.sin(a)*r,(k-.5)*plain(height),np.cos(a)*r],-1))
def scatter(m,count,size=(10,0,10),seed=None):
    if type(size) is not tuple or len(size)!=3:raise SceneError('scatter() needs a size such as (10, 0, 10).')
    r=m.rng if seed is None else np.random.default_rng(whole(seed,0,2**31,'seed'));return pointlist(m,(r.random((whole(count,1,ITEMS,'scatter'),3))-.5)*[plain(v) for v in size])
def ball(m,count,radius=1):
    n=whole(count,1,ITEMS,'ball');i=np.arange(n)+.5;y=1-2*i/n;r=np.sqrt(1-y*y);a=i*math.pi*(3-math.sqrt(5));return pointlist(m,np.stack([np.cos(a)*r,y,np.sin(a)*r],-1)*plain(radius))
def line(m,a,b,count=10):
    k=np.linspace(0,1,whole(count,2,ITEMS,'line'))[:,None];return pointlist(m,np.array(checked_points([a,b],3,2,lambda s:(_ for _ in ()).throw(SceneError('line(): '+s))),float)[0]*(1-k)+np.array(b,float)*k)
def along(m,points,count=50,closed=False):return pointlist(m,smoothpath(checked_points(points,3,2000,lambda s:(_ for _ in ()).throw(SceneError('along(): '+s))),bool(closed))(np.linspace(0,1,whole(count,2,ITEMS,'along'))))
def text_points(m,text,count=2000,size=1,font='Segoe UI Black',seed=1):
    from .scene_shapes import text_fill
    if type(text)!=str or not 1<=len(text)<=60:raise SceneError('text_points() needs a short text.')
    return pointlist(m,text_fill(text,str(font)[:80],whole(count,10,ITEMS,'text_points'),plain(size),whole(seed,0,2**31,'seed')))
def copies(m,thing,points,scale=1,rotation=(0,0,0),colors=None,seed=1):
    thing=m.scene.find(thing)
    if thing.kind not in SHAPES:raise SceneError('copies() needs an object with a shape.')
    pts=np.array(checked_points([*points,points[-1]] if type(points) is list and len(points)==1 else points,3,50000,lambda s:(_ for _ in ()).throw(SceneError('copies(): '+s))),float);n=len(pts);r=np.random.default_rng(whole(seed,0,2**31,'seed'))
    def spreaded(v,size):
        """One value, a range (low, high) or one value for each copy."""
        if number(v):return np.full((n,size),float(v))
        if type(v) is list:
            if len(v)!=n:raise SceneError(f'There are {n} copies, but {len(v)} values.')
            a=np.array([x if type(x) is tuple else (x,)*size for x in v],float)
            if a.shape!=(n,size):raise SceneError('These values do not fit.')
            return a
        if type(v) is tuple and len(v)==2 and number(v[0]):return r.uniform(float(v[0]),float(v[1]),(n,1))@np.ones((1,size))
        if type(v) is tuple and len(v)==2:return r.uniform(np.array(v[0],float),np.array(v[1],float),(n,3))
        if type(v) is tuple and len(v)==3 and size==3:return np.tile(np.array(v,float),(n,1))
        raise SceneError('Use one value, (low, high) or a list with one value for each copy.')
    if colors is not None:
        if type(colors) is not list or not colors:raise SceneError('colors is a list of colors.')
        table=np.array([color(c) for c in colors],float);colors=table if len(table)==n else table[r.integers(len(table),size=n)]
    m.hold(n);thing.props['copies']=(pts,spreaded(scale,3),spreaded(rotation,3),colors);return thing
def material(m,look=None,**props):
    base=dict(LOOKS[look]) if type(look)==str and look in LOOKS else dict(look) if type(look) is dict else {} if look is None else None
    if base is None:raise SceneError('Known materials: '+', '.join(LOOKS))
    for k,v in props.items():
        if k not in MATERIAL:raise SceneError(f'A material has no “{k}”. It has: '+', '.join(MATERIAL))
        base[k]=v
    return base
def set_(m,who,**props):thing=m.scene.find(who);m.change(thing,props);return thing
def key(m,who,prop,frames,ease='smooth'):
    if type(prop)!=str:raise SceneError('Use key(object, "position", [(0, value), (2, value)]).')
    thing=m.scene.find(who);m.change(thing,{prop:keys(m,frames,ease)});return thing
def remove(m,who):
    thing=m.scene.find(who);gone={thing}
    for v in m.scene.things:
        if v.parent in gone:gone.add(v)
    m.scene.things=[v for v in m.scene.things if v not in gone];m.scene.names={k:v for k,v in m.scene.names.items() if v not in gone}
def marker(m,at,text=''):
    if len(m.scene.markers)>=500:raise SceneError('A scene has at most 500 markers.')
    m.scene.markers.append((max(0,plain(at,'A marker')),str(text)[:80]))
def stars(m,count=600,radius=60,size=.12,color='white',twinkle=.6,seed=3):
    p=ball(m,whole(count,1,20000,'stars'),1);r=np.random.default_rng(whole(seed,0,2**31,'seed'));q=r.normal(size=(len(p),3));q=q/np.linalg.norm(q,axis=1)[:,None]*plain(radius);return m.make('particles',[],dict(name='stars',points=[tuple(map(float,v)) for v in q],size=size,color=color,twinkle=twinkle,shape='glow',seed=seed,vary=.8),m.line)
def firework(m,position,time=0,color='gold',size=1,color2=None,style='ball',launch=True,count=260,seed=None):
    time,size=plain(time,'time'),plain(size,'size');seed=int(m.rng.integers(1,10**5)) if seed is None else whole(seed,0,10**6,'seed')
    if style not in ('ball','willow','ring','palm'):raise SceneError('Use ball, willow, ring or palm.')
    if type(position) is not tuple or len(position)!=3 or moves(position):raise SceneError('A firework needs a plain position.')
    soft=dict(ball=dict(speed=5*size,drag=1.9,gravity=(0,-.9*size,0),life=1.9,trail=.16),willow=dict(speed=3.6*size,drag=1.3,gravity=(0,-1.5*size,0),life=3.2,trail=.42),ring=dict(speed=5*size,drag=2,gravity=(0,-.6*size,0),life=1.7,trail=.1),palm=dict(speed=5.4*size,drag=1.6,gravity=(0,-1.7*size,0),life=2.5,trail=.55))[style]
    g=m.make('particles',[],dict(name='firework',position=position,burst=whole(count,1,20000,'count') if style!='palm' else min(count,60),start=time,spread=180,size=.055*size,end_size=.012*size,color=color,end_color=color2 or color,glow=5,shape='spark',vary=.16 if style!='ring' else .02,fade=.75,seed=seed,**soft),m.line)
    if style=='ring':g.props['direction']=(0,0,1);g.props['spread']=90;g.props['box']=(0,0,0);g.props['ring']=True
    m.make('point',[],dict(name='firework light',position=position,color=color,intensity=Expr('flash',lambda env,t:np.where((t>=time)&(t<time+1.6),np.exp(-np.maximum(0,np.asarray(t)-time)*3.2),0.)*28*size,T),range=30*size,start=time,stop=time+1.6),m.line)
    if launch and time>.05:
        rise=min(time,1.1);x,y,z=(plain(v) for v in position);low=y-4.5*size
        m.make('particles',[],dict(name='rocket',position=Expr('rise',curve([time-rise,time],[[x,low,z],[x,y,z]],'out'),T),rate=90,start=time-rise,stop=time,life=.55,speed=.25*size,spread=30,direction=(0,-1,0),size=.04*size,color='#ffe9b8',end_color='#ff7a2e',glow=3,shape='glow',seed=seed+1,vary=.5),m.line)
    return g
def note(m,*a):
    if len(m.scene.notes)<200:m.scene.notes.append((m.line,' '.join('formula' if type(v) is Expr else v.name if type(v) is Thing else str(v) for v in a)[:200]))
FUNCTIONS=dict(range=number_list,keys=keys,ramp=ramp,wave=wave,pulse=pulse,when=when,mix=mix,path=path,orbit=orbit,audio=audio,random=random,seed=seed,len=length,grid=grid,ring=ring,spiral=spiral,scatter=scatter,ball=ball,line=line,along=along,text_points=text_points,copies=copies,material=material,set=set_,key=key,remove=remove,marker=marker,stars=stars,firework=firework,print=note)
FUNCTIONS['min']=minimum(np.minimum,'min');FUNCTIONS['max']=minimum(np.maximum,'max')
FUNCTIONS['int']=lambda m,v:whole(math.floor(plain(v)),-2**53,2**53,'int');FUNCTIONS['round']=lambda m,v,n=0:tidy(round(plain(v),whole(n,0,10,'round'))) if n else int(round(plain(v)));FUNCTIONS['str']=lambda m,v:str(v)[:WORDS] if type(v) in (int,float,str,bool) else m.wrong('str',v,'')
def vector_function(name,fn,count):
    def run(m,*a):
        if len(a)!=count or any(type(v) not in (tuple,list) or len(v)!=3 for v in a):raise SceneError(f'{name}() needs {count} group'+('s' if count>1 else '')+' of three numbers.')
        flat=[x for v in a for x in v]
        if any(type(x) not in (int,float,Expr) or type(x)==bool for x in flat):raise SceneError(f'{name}() needs numbers.')
        work=lambda env,*q:fn(*[q[i*3:i*3+3] for i in range(count)])
        if not moves(tuple(flat)):r=work(None,*flat);return tuple([float(x) for x in r]) if type(r) is tuple else float(r)
        whole_=Expr(name,work,*flat)
        return whole_ if name in ('length','dot') else tuple([Expr(name,(lambda k:lambda env,*q:work(env,*q)[k])(k),*flat) for k in range(3)])
    return run
def size_of(a):return np.sqrt(a[0]*a[0]+a[1]*a[1]+a[2]*a[2])
FUNCTIONS['length']=vector_function('length',size_of,1);FUNCTIONS['dot']=vector_function('dot',lambda a,b:a[0]*b[0]+a[1]*b[1]+a[2]*b[2],2)
FUNCTIONS['normalize']=vector_function('normalize',lambda a:tuple([x/np.maximum(1e-12,size_of(a)) for x in a]),1);FUNCTIONS['cross']=vector_function('cross',lambda a,b:(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]),2)
FUNCTIONS['pow']=lambda m,a,b:m.binary(ast.Pow,a,b)
FUNCTIONS['enumerate']=lambda m,v:(m.hold(len(m.each(v))),[(i,x) for i,x in enumerate(v)])[1];FUNCTIONS['zip']=lambda m,*v:(m.hold(sum(len(m.each(x)) for x in v)),list(zip(*v)))[1];FUNCTIONS['hsv']=lambda m,h,s=1,v=1:m.formula('hsv',lambda env,h,s,v:tuple([v-v*s*np.clip(np.minimum((n+h*6)%6,4-(n+h*6)%6),0,1) for n in (5,3,1)]),h,s,v)

# Name: how to write it, and what it does. The editor, the guide for agents and the documentation all use this list.
API=dict(
    box=('box(size=(1, 1, 1), bevel=0, color=..., material=...)','A box. bevel rounds its edges.'),sphere=('sphere(radius=0.5)','A ball.'),cylinder=('cylinder(radius=0.5, height=1, top=None)','A cylinder. top gives another radius at the top.'),cone=('cone(radius=0.5, height=1)','A cone.'),plane=('plane(size=(1, 1))','A flat sheet that faces the camera. Turn it with rotation=(-90, 0, 0) to make a floor.'),torus=('torus(radius=0.5, thickness=0.14)','A ring.'),crystal=('crystal(radius=0.5, height=1.4, detail=6)','A cut gem.'),
    tube=('tube(points, radius=0.05, end_radius=None, reveal=ramp(0, 2))','A round line through points. reveal lets it grow.'),extrude=('extrude("star" or "M0 0 L1 0 L1 1 Z" or [(x, y), ...], depth=0.3, bevel=0)','A flat outline with depth, for logos and symbols. '+', '.join(OUTLINES)+'.'),lathe=('lathe([(radius, y), ...])','A profile turned around the y axis.'),
    text=('text("2027", size=1, depth=0.2, bevel=0.02, font="Segoe UI Black")','Real 3D letters.'),mesh=('mesh(vertices, faces, smooth=False)','Your own corners and faces.'),surface=('surface(lambda x, z: noise(x) * 0.5, size=(10, 10), detail=64)','Land or water from a formula.'),model=('model("asset name", fit=1, animation="Walk" or "first", animation_speed=1, trim_start=0, trim_end=None, loop=True, extras=False)','A GLB, glTF or OBJ file that was added to this scene. animation plays a clip of the file. extras uses its glass, clear coat and occlusion.'),
    land=('land(size=(60, 8, 60), form="mountains", seed=1, features=3, rugged=0.5, erosion=0.4, valley=0)','Ground with height, cliffs and snow. Forms: mountains, hills, dunes, islands, canyon. Colors: low_color, ground_color, high_color, cliff_color, snow_color.'),
    cloud=('cloud(position=(0, 4, -8), size=(6, 3, 4), density=1, form="cloud" or "nebula", color, color2, glow=0, cover=0.5, drift=(0.1, 0, 0))','A soft cloud or glowing nebula with depth. It is drawn after glass and particles.'),
    group=('group("name", position=...)','Holds other objects. Use parent=, or with group("name"): and indented lines.'),copies=('copies(object, points, scale=(0.5, 1), rotation=..., colors=[...])','Draws one object many times, very fast.'),
    ambient=('ambient(color, intensity)','Even light from everywhere.'),sun=('sun(direction, color, intensity, shadow=True)','Parallel light with shadows.'),point=('point(position, color, intensity, range=20)','Light in all directions.'),spot=('spot(position, target, color, intensity, angle=28)','A cone of light.'),
    camera=('camera(position, target, fov=45, start=0)','A camera. The one with the latest start is active, so several cameras make cuts. blend=1 glides over from the camera before. target can be an object.'),particles=('particles(position, rate=40 or burst=200, life=2, speed=1, spread=25, gravity=1, shape="glow", trail=0, points=None, gather=1)','Many small lights. With points they form a shape, and gather from 0 to 1 collects them. colors=[...] mixes colors, attract=(x, y, z) with pull draws them in (negative pushes away), vortex turns them around, source="object" lets them leave the surface of an object.'),
    background=('background(color, color2)','A filled background. Without it the scene is transparent.'),environment=('environment(sky, horizon, ground, strength=1, softbox=1)','What metal and glass mirror.'),fog=('fog(color, density)','Haze over distance.'),bloom=('bloom(strength, threshold)','Bright parts shine.'),shadows=('shadows(count=3, softness=1)','Soft shadows for up to 4 suns and spots. width on a light makes its shadow softer with distance.'),occlusion=('occlusion(strength=1, radius=0.5)','Darkens corners and contact places.'),haze=('haze(color, density=0.05, falloff=0.3, noise=0.5, light=1)','Air that catches light, with visible beams from spots and suns.'),
    fbm=('fbm(x, z, 5)','Noise in several layers, for land and clouds. The last number is how many.'),ridged=('ridged(x, z, 5)','Like fbm, with sharp ridges.'),exposure=('exposure(value, tone="film", contrast=1, saturation=1)','Brightness and tone.'),focus=('focus(distance, amount)','Depth of field.'),shutter=('shutter(angle=180, samples=6)','Motion blur.'),vignette=('vignette(amount)','Darker corners.'),
    firework=('firework(position, time, color, size=1, style="ball")','A rocket and its burst. Styles: ball, willow, ring, palm.'),stars=('stars(count, radius)','A sky of small stars.'),material=('material("gold", roughness=0.3)','A look to reuse with material=. Ready ones: '+', '.join(LOOKS)+'.'),
    keys=('keys([(0, a), (2, b)], "smooth")','Keyframes. Eases: '+', '.join(EASES)+'.'),ramp=('ramp(start, stop, a, b, "smooth")','From a to b between two times.'),wave=('wave(speed, low, high)','Up and down, speed times each second.'),pulse=('pulse(time, length)','A quick flash that fades.'),path=('path(points, start, stop)','A position that moves along a round line.'),orbit=('orbit(center, radius, height, speed)','A position that circles. Useful for cameras.'),when=('when(t > 2, a, b)','One of two values, for each frame.'),mix=('mix(a, b, amount)','Between two numbers, positions or colors.'),audio=('audio("bass")','The sound that was measured for this layer, 0 to 1: level, bass, mid, high, beat.'),
    set=('set("name", position=(0, 1, 0))','Changes an object that already exists.'),key=('key("name", "position", [(0, a), (2, b)])','Keyframes for an object that already exists.'),remove=('remove("name")','Removes an object and what is inside of it.'),marker=('marker(time, "text")','A moment that the timeline and code animation can use.'),
    random=('random(low, high) or random(list)','Always the same numbers for the same seed.'),seed=('seed(7)','Starts another series of random numbers.'),grid=('grid(x, y, z, gap)','Points in rows.'),ring=('ring(count, radius)','Points on a circle.'),spiral=('spiral(count, radius, height, turns)','Points on a spiral.'),scatter=('scatter(count, (10, 0, 10))','Random points.'),ball=('ball(count, radius)','Points on a ball.'),line=('line(a, b, count)','Points between two places.'),along=('along(points, count)','Points on a round line.'),text_points=('text_points("2027", 3000, size=2)','Points inside of letters, for particles.'),
    range=('range(count)','Whole numbers for a loop.'),len=('len(list)','How many items.'),min=('min(a, b)','The smaller one.'),max=('max(a, b)','The larger one.'),int=('int(x)','Whole number below.'),round=('round(x, digits)','Rounded number.'),str=('str(x)','As text.'),pow=('pow(a, b)','Power.'),length=('length((x, y, z))','How long a direction is.'),normalize=('normalize((x, y, z))','The same direction with length 1.'),dot=('dot(a, b)','How much two directions agree.'),cross=('cross(a, b)','A direction at right angles to two others.'),enumerate=('enumerate(list)','Numbers and items.'),zip=('zip(a, b)','Two lists side by side.'),hsv=('hsv(hue, 1, 1)','A color from the color wheel, 0 to 1.'),print=('print(value)','Shows a value in the console.'))
WORDS_=('for','in','if','elif','else','def','return','with','while','break','continue','pass','and','or','not','True','False','None','lambda')

class Dialect:
    """A vocabulary for the same small language: kinds of objects with their properties, functions and ready looks."""
    def __init__(self,name,schema,first,alias,settings,api,functions,looks,inside,root=lambda scene:{}):
        self.name,self.SCHEMA,self.FIRST,self.ALIAS,self.SETTINGS,self.API,self.FUNCTIONS,self.LOOKS,self.inside,self.root=name,schema,first,alias,settings,api,functions,looks,frozenset(inside),root
SPACE=Dialect('3D Scene',SCHEMA,FIRST,ALIAS,SETTINGS,API,FUNCTIONS,LOOKS,(*SHAPES,'group','point','particles','cloud'))
def deep(source):
    """Nesting and size before parsing, because the parser itself has no useful limits."""
    if type(source)!=str or not source.strip():raise SceneError('The scene is empty.')
    if len(source)>SOURCE:raise SceneError(f'A scene has at most {SOURCE} characters.')
    if '\0' in source:raise SceneError('The text holds characters that are not allowed.')
    level=0
    for ch in source:
        if ch in '([{':
            level+=1
            if level>40:raise SceneError('Too many brackets inside of each other.')
        elif ch in ')]}':level=max(0,level-1)
    for i,row in enumerate(source.splitlines(),1):
        if len(row)>4000 or len(row)-len(row.lstrip())>200:raise SceneError('This line is too long.',i)
def parsed(source):
    import warnings
    deep(source)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');tree=ast.parse(source,mode='exec')
    except SyntaxError as exc:raise SceneError(PLAIN.get(exc.msg.split(' (')[0],'This is not written correctly: '+exc.msg+'.'),exc.lineno) from None
    except (RecursionError,MemoryError,ValueError):raise SceneError('This text is nested too deeply.') from None
    # The walk below calls itself for each level, so the depth is limited here.
    stack=[(tree,0)];count=0
    while stack:
        node,level=stack.pop();count+=1
        if level>120 or count>120_000:raise SceneError('This text is nested too deeply or too long.',getattr(node,'lineno',None))
        stack.extend((c,level+1) for c in ast.iter_child_nodes(node))
    return tree
PLAIN={'unexpected EOF while parsing':'The text ends too early. A bracket may be open.','invalid syntax':'This is not written correctly.','unexpected indent':'This line starts too far to the right.','unindent does not match any outer indentation level':'The start of this line does not match the lines above.'}
def compile_scene(source,duration=10.,aspect=1.,fps=30.,cancel=None,d=None):
    """Work out a scene text. Raises SceneError with the line."""
    scene=Scene(float(duration),float(aspect),float(fps),d);m=Machine(scene,cancel);tree=parsed(source)
    try:m.block(tree.body,[m.root,{}])
    except SceneError:raise
    except Return:raise SceneError('return is only used inside of def.',m.line) from None
    except (Break,Continue):raise SceneError('break and continue are only used inside of a loop.',m.line) from None
    except RecursionError:raise SceneError('This text is nested too deeply.',m.line) from None
    except Stopped:raise
    except (TypeError,ValueError,KeyError,IndexError,OverflowError,ZeroDivisionError,AttributeError,FloatingPointError):raise SceneError('These values do not fit together.',m.line) from None
    scene.steps=m.steps;return scene
_cache=OrderedDict();_lock=threading.Lock()
def ready(source,duration=10.,aspect=1.,fps=30.,cancel=None,d=None):
    """Like compile_scene, and remembers the latest scenes."""
    key=((d or SPACE).name,source,round(duration,4),round(aspect,4),round(fps,3))
    with _lock:
        if key in _cache:_cache.move_to_end(key);got=_cache[key]
        else:got=None
    if got is None:
        try:got=compile_scene(source,duration,aspect,fps,cancel,d)
        except SceneError as exc:got=exc
        with _lock:
            _cache[key]=got
            while len(_cache)>24:_cache.popitem(last=False)
    if isinstance(got,SceneError):raise SceneError(got.text,got.line)
    return got
