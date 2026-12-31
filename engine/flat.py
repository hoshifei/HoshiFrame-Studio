"""The vocabulary of 2D graphics. The language itself is the one of 3D scenes: checked, limited and without access to anything.

The canvas is W by H points with 0, 0 at the upper left. Its shorter side is always 1080 points, so a graphic looks the
same at every size of the output."""
import math
import numpy as np
from . import scene_language as L
from .scene_language import num,pick,tint,flag,word,dots,vec,Expr,T,SceneError,plain,whole,number,moves,curve,eased,smoothpath,tidy,ITEMS

def pair(low,high,default,still=False):return dict(type='pair',low=low,high=high,default=default,still=still)
def object_():return dict(type='object',default=None,still=True)
def drawing_(default=None):return dict(type='drawing',default=default,still=True)
BLENDS=('normal','multiply','screen','overlay','add','darken','lighten','soft light','hard light','difference','dodge','burn')
PLACE=dict(position=pair(-20000,20000,(0,0)),rotation=num(-1e6,1e6,0),scale=pair(-100,100,(1,1)),skew=num(-80,80,0),pivot=pair(-20000,20000,None),opacity=num(0,1,1),blend=pick('normal',*BLENDS),z=num(-1000,1000,0,True),
    start=num(0,36000,0,True),stop=num(0,36000,None,True),visible=num(0,1,1))
EFFECTS=dict(blur=num(0,300,0),shadow=tint(),shadow_blur=num(0,300,24),shadow_offset=pair(-2000,2000,(0,12)),shadow_opacity=num(0,1,.5),glow=num(0,4,0),glow_size=num(1,300,30),mask=object_(),mask_mode=pick('alpha','alpha','inverted','luma'))
PAINT=dict(fill=tint(),fill2=tint(),gradient=pick('none','none','linear','radial','conic'),angle=num(-1e6,1e6,0),fill_opacity=num(0,1,1),stroke=tint(),stroke_width=num(0,2000,4),stroke_opacity=num(0,1,1),cap=pick('round','round','butt','square'),join=pick('round','round','miter','bevel'),dash=pair(0,5000,None),dash_offset=num(-1e6,1e6,0),
    trim_start=num(0,1,0),trim_end=num(0,1,1),trim_shift=num(-1000,1000,0))
LETTERS=dict(font=word('Segoe UI'),weight=num(100,900,600,True),italic=flag(False),align=pick('center','left','center','right'),tracking=num(-1,5,0),line_height=num(.4,5,1.2,True),width=num(1,20000,None,True),base=flag(False),reveal=num(0,1,1),by=pick('letter','letter','word','line','all'),style=pick('rise','fade','rise','drop','pop','slide','lift','type','turn'),overlap=num(0,.99,.7,True),order=pick('forward','forward','backward','center','random'))
SHAPES=dict(rect=dict(size=pair(0,20000,(400,240)),radius=num(0,10000,0)),circle=dict(radius=num(0,10000,120)),ellipse=dict(size=pair(0,20000,(300,200))),line=dict(a=pair(-20000,20000,(0,0)),b=pair(-20000,20000,(300,0))),
    polygon=dict(points=dots(5000,2),closed=flag(True),smooth=flag(False)),star=dict(points=num(3,200,5,True),radius=num(0,10000,120),inner=num(0,1,.45),round=num(0,1,0,True)),arc=dict(radius=num(0,10000,120),thickness=num(0,10000,40),begin=num(-1e6,1e6,0),end=num(-1e6,1e6,270)),
    path=dict(d=drawing_(),to=drawing_(),morph=num(0,1,0),rule=pick('nonzero','nonzero','evenodd')),
    text=dict(text=word('Text',2000),size=num(1,4000,80),along=drawing_(),shift=num(-10,10,0))|LETTERS,counter=dict(value=num(-1e12,1e12,0),digits=num(0,6,0,True),prefix=word('',40),suffix=word('',40),separator=word(',',3),size=num(1,4000,120))|{k:v for k,v in LETTERS.items() if k not in ('width','line_height')})
PICTURES=dict(image=dict(asset=word(None),size=pair(1,20000,None),fit=pick('cover','cover','contain','stretch'),radius=num(0,10000,0)),svg=dict(asset=word(None),width=num(1,20000,None,True)))
SETTINGS=dict(background=dict(color=tint((.05,.05,.1)),color2=tint(),gradient=pick('linear','linear','radial','conic'),angle=num(-1e6,1e6,90),opacity=num(0,1,1)),motion_blur=dict(angle=num(0,360,180,True),samples=num(2,12,6,True)))
SCHEMA={k:PLACE|EFFECTS|PAINT|v for k,v in SHAPES.items()}|{k:PLACE|EFFECTS|v for k,v in PICTURES.items()}|dict(group=PLACE|EFFECTS|dict(clip=drawing_()))|SETTINGS
FIRST=dict(rect=['size','radius'],circle=['radius'],ellipse=['size'],line=['a','b'],polygon=['points'],star=['points','radius','inner'],arc=['radius','thickness','begin','end'],path=['d'],text=['text','size'],counter=['value','size'],image=['asset','size'],svg=['asset','width'],group=['name'],background=['color','color2'],motion_blur=['angle','samples'])
ALIAS=dict(rectangle='rect',oval='ellipse',ring_shape='arc',picture='image')

def two(m,points,size=2):
    """A list of points with two numbers."""
    bad=lambda s:(_ for _ in ()).throw(SceneError('points: '+s));return L.checked_points([*points,points[-1]] if type(points) is list and len(points)==1 else points,2,50000,bad)
def follow(m,points,start=0,stop=None,ease='smooth',closed=False):
    """A position that moves along a round line through points, or along path data."""
    at=track(points,closed);stop=m.scene.duration if stop is None else plain(stop);start=plain(start);fn=eased(ease)
    if stop<=start:raise SceneError('follow() must stop after it starts.')
    return Expr('follow',lambda env,t:tuple([float(x) for x in at(float(fn(min(1,max(0,(float(t)-start)/(stop-start))))))]),T)
def facing(m,points,start=0,stop=None,ease='smooth',closed=False):
    """The direction of follow() in degrees, for rotation."""
    at=track(points,closed);stop=m.scene.duration if stop is None else plain(stop);start=plain(start);fn=eased(ease)
    if stop<=start:raise SceneError('facing() must stop after it starts.')
    def run(env,t):u=float(fn(min(1,max(0,(float(t)-start)/(stop-start)))));a,b=at(max(0,u-.004)),at(min(1,u+.004));return math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
    return Expr('facing',run,T)
def track(points,closed):
    from .flat_shapes import outlines,drawing
    bad=lambda s:(_ for _ in ()).throw(SceneError('path: '+s))
    if type(points)==str:
        got=outlines(drawing(points,bad),400)
        if not got:raise SceneError('This path has no length.')
        p=np.concatenate([g[0] for g in got])
        return lambda u:(np.interp(u*(len(p)-1),np.arange(len(p)),p[:,0]),np.interp(u*(len(p)-1),np.arange(len(p)),p[:,1]))
    return smoothpath(L.checked_points(points,2,500,bad),bool(closed))
def listed(m,a):m.hold(len(a));return [tuple([float(x) for x in p]) for p in a]
def grid(m,x,y=1,gap=100,center=None):
    x,y=whole(x,1,1000,'grid'),whole(y,1,1000,'grid');gx,gy=(plain(v) for v in (gap if type(gap) is tuple and len(gap)==2 else (gap,gap)));cx,cy=center or m.root['center']
    if x*y>ITEMS:raise SceneError('This grid is too large.')
    return listed(m,[(cx+(i-(x-1)/2)*gx,cy+(j-(y-1)/2)*gy) for j in range(y) for i in range(x)])
def ring(m,count,radius=200,turn=0,center=None):
    cx,cy=center or m.root['center'];n=whole(count,1,ITEMS,'ring');r=plain(radius);return listed(m,[(cx+r*math.sin(a),cy-r*math.cos(a)) for a in (i*math.tau/n+math.radians(plain(turn)) for i in range(n))])
def scatter(m,count,size=None,center=None,seed=None):
    r=m.rng if seed is None else np.random.default_rng(whole(seed,0,2**31,'seed'));w,h=size or (m.root['W'],m.root['H']);cx,cy=center or m.root['center'];return listed(m,r.uniform(-.5,.5,(whole(count,1,ITEMS,'scatter'),2))*[plain(w),plain(h)]+[cx,cy])
def along(m,points,count=50,closed=False):
    at=track(points,closed);n=whole(count,2,ITEMS,'along');return listed(m,[at(i/(n if closed and type(points)!=str else n-1)) for i in range(n)])
def copies(m,thing,points,scale=1,rotation=0,colors=None,delay=0,seed=1):
    """One object many times. delay lets each copy live a little later than the one before."""
    thing=m.scene.find(thing)
    if thing.kind in SETTINGS:raise SceneError('copies() needs an object.')
    pts=np.array(two(m,points),float);n=len(pts) if not (type(points) is list and len(points)==1) else 1;pts=pts[:n];r=np.random.default_rng(whole(seed,0,2**31,'seed'))
    if n>5000:raise SceneError('copies() makes at most 5000 copies.')
    def each(v,what):
        if number(v):return np.full(n,float(v))
        if type(v) is tuple and len(v)==2:return r.uniform(float(v[0]),float(v[1]),n)
        if type(v) is list and len(v)==n and all(number(x) for x in v):return np.array(v,float)
        raise SceneError(f'{what}: use one number, (low, high) or a list with {n} numbers.')
    if colors is not None:
        if type(colors) is not list or not colors:raise SceneError('colors is a list of colors.')
        table=[L.color(c) for c in colors];colors=[table[i%len(table)] for i in range(n)]
    m.hold(n*4);thing.props['copies']=(pts,each(scale,'scale'),each(rotation,'rotation'),colors,np.arange(n)*float(delay) if number(delay) else each(delay,'delay'));return thing
def distance(m,a,b):
    if any(type(v) is not tuple or len(v)!=2 for v in (a,b)):raise SceneError('distance() needs two points.')
    return m.formula('distance',lambda env,x,y,u,v:np.hypot(u-x,v-y),*a,*b)
SHARED=('range','keys','ramp','wave','pulse','when','mix','audio','random','seed','len','set','key','remove','marker','print','min','max','int','round','str','pow','enumerate','zip','hsv')
FUNCTIONS={k:L.FUNCTIONS[k] for k in SHARED}|dict(follow=follow,facing=facing,grid=grid,ring=ring,scatter=scatter,along=along,copies=copies,distance=distance)
API=dict(
    rect=('rect(size=(400, 240), radius=0, position=(cx, cy), fill="#8a4dff")','A rectangle around its position. radius rounds the corners.'),circle=('circle(radius=120, position=..., fill=...)','A circle.'),ellipse=('ellipse(size=(300, 200))','An ellipse.'),line=('line((x, y), (x, y), stroke="white", stroke_width=6)','A straight line.'),
    polygon=('polygon([(x, y), ...], closed=True, smooth=False)','A shape or line through points. smooth makes it round.'),star=('star(5, radius=120, inner=0.45)','A star. inner=1 gives a regular polygon.'),arc=('arc(radius=120, thickness=40, begin=0, end=270)','A part of a ring, clockwise from the top. thickness equal to radius gives a slice.'),
    path=('path("M 0 0 C ...", to="M ...", morph=ramp(0, 1))','SVG path data with curves. With to and morph it becomes another shape.'),text=('text("Hello", size=80, font="Segoe UI", weight=600, reveal=ramp(0, 1), by="letter", style="rise")','Text, sharp at every size. reveal from 0 to 1 brings it in by letter, word or line. Styles: '+', '.join(LETTERS['style']['choices'])+'. along="M ..." puts it on a path.'),
    counter=('counter(ramp(0, 2, 0, 2500), size=120, digits=0, prefix="$", suffix="")','A number that may change over time.'),image=('image("asset name", size=(400, 300), fit="cover", radius=20)','A picture that was added to this graphic.'),svg=('svg("asset name", width=400)','An SVG drawing that was added to this graphic.'),
    group=('group("name", position=..., opacity=..., clip="M ...")','Holds other objects: with group("name"): and indented lines. They move, fade and blur together. clip cuts them to a shape.'),copies=('copies(object, points, scale=1, rotation=0, colors=[...], delay=0.05)','Repeats an object at points. delay lets each copy start later.'),
    background=('background(color, color2, gradient="linear", angle=90)','A filled background. Without it the graphic is transparent.'),motion_blur=('motion_blur(angle=180, samples=6)','Smears what moves. More samples take longer.'),
    follow=('follow([(x, y), ...] or "M ...", start, stop, "smooth")','A position that moves along a line.'),facing=('facing(points, start, stop)','The direction of follow(), for rotation.'),
    grid=('grid(x, y, gap)','Points in rows around the middle.'),ring=('ring(count, radius)','Points on a circle.'),scatter=('scatter(count, (width, height))','Random points.'),along=('along(points or "M ...", count)','Evenly spaced points on a line.'),distance=('distance((x, y), (x, y))','How far two points are apart.'))|{k:L.API[k] for k in SHARED if k in L.API}
def canvas(a):
    """Width and height in whole points. The aspect comes rounded, and 1920.24 points would put the middle beside the middle."""
    return (float(round(1080*a)),1080.) if a>=1 else (1080.,float(round(1080/a)))
def root(scene):
    W,H=canvas(scene.aspect);return dict(W=W,H=H,cx=W/2,cy=H/2,center=(W/2,H/2))
FLAT=L.Dialect('2D Graphic',SCHEMA,FIRST,ALIAS,SETTINGS,API,FUNCTIONS,{},(*SHAPES,*PICTURES,'group'),root)
START='''# A title with a line that draws itself. Change a value and press Run.
background("#12122a", "#2a1650")
line((cx - 260, cy + 70), (cx + 260, cy + 70), stroke="#ff7ac8", stroke_width=8, trim_end=ramp(0.3, 1.1), name="line")
text("Hello, 2D", size=150, weight=700, position=(cx, cy - 20), fill="white", fill2="#b48cff", gradient="linear", angle=90, reveal=ramp(0, 1.2), name="title")
'''
