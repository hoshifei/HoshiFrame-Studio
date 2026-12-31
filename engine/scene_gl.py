"""Draws 3D scenes with OpenGL 3.3, in the size that the output needs.

On a computer with a usable graphics card the picture is drawn in the context of the compositor and stays there as a
texture. Otherwise a hidden context of its own is used, at last with the software OpenGL that comes with Qt. All of them
run the same shaders. A frame depends only on the scene, its time and the size, never on the frame before it."""
import copy,ctypes as C,itertools,json,math,os,sys,threading
from collections import OrderedDict
import numpy as np
from PIL import Image
from . import scene_shapes as shapes
from .log import LOG
from .scene_glsl import NOISE,ENV,MAIN_V,MAIN_F,SHADE_V,SHADE_F,DUST_V,DUST_F,FULL_V,HEAD,DOWN,UP,FOCUS,FILL,KEEP,FINAL
from . import scene_fx as fx
from .scene_language import SCHEMA,SHAPES,SETTINGS,MATERIAL,PATTERNS,SceneError,Thing,moves,ready,value

# Scene totals. Above the first number the scene gives a warning, above the second one it is refused.
BUDGET=dict(triangles=(1_500_000,12_000_000),particles=(150_000,1_000_000),copies=(40_000,400_000),lights=(8,8))
I,U,F,S,P=C.c_int,C.c_uint,C.c_float,C.c_ssize_t,C.c_void_p
CORE=dict(glEnable=(U,),glDisable=(U,),glBlendFunc=(U,U),glClear=(U,),glClearColor=(F,)*4,glDepthFunc=(U,),glDepthMask=(C.c_ubyte,),glCullFace=(U,),glViewport=(I,)*4,glBindTexture=(U,U),glTexParameteri=(U,U,I),glTexImage2D=(U,I,I,I,I,I,U,U,P),glReadPixels=(I,I,I,I,U,U,P),glGenTextures=(I,P),glDeleteTextures=(I,P),glPixelStorei=(U,I),glGetIntegerv=(U,P),glPolygonOffset=(F,F),glDrawBuffer=(U,),glReadBuffer=(U,),glScissor=(I,)*4,glDrawArrays=(U,I,I),glFinish=())
MORE=dict(glGenBuffers=(I,P),glDeleteBuffers=(I,P),glBindBuffer=(U,U),glBufferData=(U,S,P,U),glGenVertexArrays=(I,P),glDeleteVertexArrays=(I,P),glBindVertexArray=(U,),glEnableVertexAttribArray=(U,),glDisableVertexAttribArray=(U,),glVertexAttribPointer=(U,I,U,C.c_ubyte,I,P),glVertexAttribDivisor=(U,U),glVertexAttrib4f=(U,F,F,F,F),glDrawElementsInstanced=(U,I,U,P,I),glDrawArraysInstanced=(U,I,I,I),
    glGenFramebuffers=(I,P),glDeleteFramebuffers=(I,P),glBindFramebuffer=(U,U),glFramebufferTexture2D=(U,U,U,U,I),glCheckFramebufferStatus=(U,),glBlitFramebuffer=(I,)*8+(U,U),glGenRenderbuffers=(I,P),glDeleteRenderbuffers=(I,P),glBindRenderbuffer=(U,U),glRenderbufferStorageMultisample=(U,I,U,I,I),glFramebufferRenderbuffer=(U,U,U,U),glDrawBuffers=(I,P),
    glActiveTexture=(U,),glGenerateMipmap=(U,),glCreateShader=(U,),glShaderSource=(U,I,P,P),glCompileShader=(U,),glGetShaderiv=(U,U,P),glGetShaderInfoLog=(U,I,P,P),glCreateProgram=(),glAttachShader=(U,U),glLinkProgram=(U,),glGetProgramiv=(U,U,P),glGetProgramInfoLog=(U,I,P,P),glUseProgram=(U,),glDeleteProgram=(U,),glDeleteShader=(U,),glGetUniformLocation=(U,C.c_char_p),glUniform1i=(I,I),glUniform1f=(I,F),glUniform4fv=(I,I,P),glUniformMatrix4fv=(I,I,C.c_ubyte,P),glUniformMatrix3fv=(I,I,C.c_ubyte,P),glTexImage3D=(U,I,I,I,I,I,I,U,U,P),glGenSamplers=(I,P),glDeleteSamplers=(I,P),glBindSampler=(U,U),glSamplerParameteri=(U,U,I))
BACK=dict(glCreateShader=U,glCreateProgram=U,glCheckFramebufferStatus=U,glGetUniformLocation=I)

class GL:
    """The functions of one OpenGL library. A context must be current."""
    def __init__(self,dll):
        dll.wglGetProcAddress.restype=P;dll.wglGetProcAddress.argtypes=[C.c_char_p];self.dll=dll
        for name,args in CORE.items():setattr(self,name,C.WINFUNCTYPE(None,*args)((name,dll)))
        for name,args in MORE.items():
            at=dll.wglGetProcAddress(name.encode())
            if not at:raise RuntimeError(name+' is missing')
            setattr(self,name,C.WINFUNCTYPE(BACK.get(name),*args)(at))
        dll.glGetString.restype=C.c_char_p;self.name=(dll.glGetString(0x1F01) or b'').decode('ascii','replace')
    def get(self,what):v=(I*4)();self.glGetIntegerv(what,v);return v[0]
    def one(self,make):v=U();getattr(self,make)(1,C.byref(v));return v.value
    def drop(self,what,v):getattr(self,what)(1,C.byref(U(v)))

class Own:
    """A hidden OpenGL 3.3 context for this thread, on the graphics card or in software."""
    def __init__(self,soft):
        from ctypes import wintypes as W
        if soft:
            import PySide6
            dll=C.WinDLL(os.path.join(os.path.dirname(PySide6.__file__),'opengl32sw.dll'))
        else:dll=C.WinDLL('opengl32.dll')
        user,gdi=C.WinDLL('user32'),C.WinDLL('gdi32');user.CreateWindowExW.restype=W.HWND;user.CreateWindowExW.argtypes=[W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,I,I,I,I,W.HWND,W.HMENU,W.HINSTANCE,P];user.GetDC.restype=W.HDC;user.GetDC.argtypes=[W.HWND];user.DestroyWindow.argtypes=[W.HWND];user.ReleaseDC.argtypes=[W.HWND,W.HDC]
        self.user=user;self.dll=dll;self.window=user.CreateWindowExW(0,'STATIC','',0,0,0,8,8,None,None,None,None);self.dc=user.GetDC(self.window)
        class Format(C.Structure):_fields_=[('size',W.WORD),('version',W.WORD),('flags',W.DWORD),('type',C.c_ubyte),('color',C.c_ubyte),('a',C.c_ubyte*13),('depth',C.c_ubyte),('stencil',C.c_ubyte),('b',C.c_ubyte*3),('c',W.DWORD*3)]
        f=Format(size=C.sizeof(Format),version=1,flags=0x24,color=32,depth=24,stencil=8);a,b=(dll.wglChoosePixelFormat,dll.wglSetPixelFormat) if soft else (gdi.ChoosePixelFormat,gdi.SetPixelFormat);a.argtypes=[W.HDC,P];b.argtypes=[W.HDC,I,P]
        dll.wglCreateContext.restype=P;dll.wglCreateContext.argtypes=[W.HDC];dll.wglMakeCurrent.argtypes=[W.HDC,P];dll.wglDeleteContext.argtypes=[P];dll.wglGetProcAddress.restype=P;dll.wglGetProcAddress.argtypes=[C.c_char_p]
        n=a(self.dc,C.byref(f));first=n and b(self.dc,n,C.byref(f)) and dll.wglCreateContext(self.dc)
        if not first or not dll.wglMakeCurrent(self.dc,first):self.window and user.DestroyWindow(self.window);raise RuntimeError('No OpenGL context')
        at=dll.wglGetProcAddress(b'wglCreateContextAttribsARB');self.ctx=None
        if at:self.ctx=C.WINFUNCTYPE(P,W.HDC,P,P)(at)(self.dc,None,(I*7)(0x2091,3,0x2092,3,0x9126,1,0))
        dll.wglMakeCurrent(self.dc,None);dll.wglDeleteContext(first)
        if not self.ctx:user.DestroyWindow(self.window);raise RuntimeError('No OpenGL 3.3')
        self.current();self.gl=GL(dll);self.soft=soft or any(k in self.gl.name.lower() for k in ('llvmpipe','gdi generic','basic render'))
        if not soft and self.soft:self.close();raise RuntimeError('Only software OpenGL')
        self.draw=Renderer(self.gl,self.soft)
    def current(self):
        if not self.dll.wglMakeCurrent(self.dc,self.ctx):raise RuntimeError('OpenGL is not available')
    def rest(self):self.dll.wglMakeCurrent(self.dc,None)
    def close(self):self.dll.wglMakeCurrent(self.dc,None);self.dll.wglDeleteContext(self.ctx);self.user.DestroyWindow(self.window)

def linear(c):
    c=np.nan_to_num(np.clip(np.asarray(c,float),0,8));return tuple((c**2.2).tolist())
def rotation(v):
    """Turns around z, then x, then y. Degrees, one row or many."""
    a=np.radians(np.asarray(v,float).reshape(-1,3));c,s=np.cos(a),np.sin(a);x,y,z=0,1,2;R=np.empty((len(a),3,3))
    R[:,0,0]=c[:,y]*c[:,z]+s[:,y]*s[:,x]*s[:,z];R[:,0,1]=-c[:,y]*s[:,z]+s[:,y]*s[:,x]*c[:,z];R[:,0,2]=s[:,y]*c[:,x];R[:,1,0]=c[:,x]*s[:,z];R[:,1,1]=c[:,x]*c[:,z];R[:,1,2]=-s[:,x];R[:,2,0]=-s[:,y]*c[:,z]+c[:,y]*s[:,x]*s[:,z];R[:,2,1]=s[:,y]*s[:,z]+c[:,y]*s[:,x]*c[:,z];R[:,2,2]=c[:,y]*c[:,x];return R
NUMBERS={float,int}
def quiet(band,t):return np.zeros_like(t) if isinstance(t,np.ndarray) else 0.
def place(position,turn,scale):M=np.eye(4);M[:3,:3]=rotation(turn)[0]*np.asarray(scale,float);M[:3,3]=position;return M
class View:
    """One scene at one time: values of formulas, positions and the camera."""
    def __init__(self,scene,t,aspect,sound=None,free=None):
        self.free=free;self.scene=scene;self.t=float(t);self.env=dict(t=self.t,audio=sound or quiet);self.world={};self.aspect=aspect
    def get(self,thing,name):
        s=SCHEMA[thing.kind][name];v=thing.props.get(name,s['default'])
        if type(v) is Thing:return tuple(self.matrix(v)[:3,3].tolist())
        if name in thing.live if thing.live is not None else moves(v):
            with np.errstate(all='ignore'):v=value(v,self.env)
            if type(v) is tuple:v=tuple([0. if not math.isfinite(x) else float(x) for x in v])
            else:v=float(v) if math.isfinite(v) else 0.
            if s['type']=='number':v=min(max(v,s['low']),s['high'])
            elif s['type']=='vector':v=tuple([min(max(x,s['low']),s['high']) for x in (v if type(v) is tuple else (v,v,v))])
        return v
    def on(self,thing):
        while thing is not None:
            p=thing.props
            if self.t<p.get('start',0) or p.get('stop') is not None and self.t>=p['stop'] or 'visible' in p and self.get(thing,'visible')<.5:return False
            thing=thing.parent
        return True
    def matrix(self,thing):
        if thing in self.world:return self.world[thing]
        s=SCHEMA[thing.kind];M=place(self.get(thing,'position') if 'position' in s else (0,0,0),self.get(thing,'rotation') if 'rotation' in s else (0,0,0),self.get(thing,'scale') if 'scale' in s else (1,1,1))
        if thing.parent is not None:M=self.matrix(thing.parent)@M
        self.world[thing]=M;return M
    def camera(self):
        """The camera that is active now, as eye, view, projection and settings."""
        got=[c for c in self.scene.cameras() if c.props.get('start',0)<=self.t] or self.scene.cameras()[:1];c=max(got,key=lambda c:(c.props.get('start',0),c.index)) if got else None
        g=(lambda n:self.free.get(n,SCHEMA['camera'][n]['default'])) if self.free else (lambda n:self.get(c,n)) if c else lambda n:SCHEMA['camera'][n]['default']
        k=(self.t-c.props.get('start',0))/c.props['blend'] if c and c.props.get('blend') and not self.free else 1
        if k<1 and len(got)>1:
            old=max((q for q in got if q is not c),key=lambda c:(c.props.get('start',0),c.index));k=max(0,k);k=k*k*k*(k*(6*k-15)+10);last=g
            def g(n):
                a,b=self.get(old,n),last(n)
                if n not in ('position','target','fov','roll','height','shake'):return b
                return tuple([x+(y-x)*k for x,y in zip(a,b)]) if type(b) is tuple else a+(b-a)*k
        eye,to=np.array(g('position'),float),np.array(g('target'),float);k=g('shake')
        if k:
            from .scene_language import noise1
            j=np.array([noise1(self.t*3+i*7,i) for i in range(6)])*k;eye=eye+j[:3]*.06;to=to+j[3:]*.08
        z=eye-to;z=z/max(1e-9,np.linalg.norm(z)) if np.linalg.norm(z)>1e-9 else np.array([0,0,1.]);x=np.cross([0,1,0] if abs(z[1])<.9999 else [0,0,-1],z);x/=np.linalg.norm(x);y=np.cross(z,x);r=math.radians(g('roll'));x,y=x*math.cos(r)+y*math.sin(r),y*math.cos(r)-x*math.sin(r)
        V=np.eye(4);V[:3,:3]=[x,y,z];V[:3,3]=-V[:3,:3]@eye;near,far=g('near'),g('far');far=max(far,near*2);PJ=np.zeros((4,4));A=self.aspect
        if g('kind')=='orthographic':h=g('height')/2/min(1,A);w=h*A;PJ[0,0],PJ[1,1],PJ[2,2],PJ[2,3],PJ[3,3]=1/w,1/h,-2/(far-near),-(far+near)/(far-near),1;tx,ty=w,h
        else:k=math.tan(math.radians(g('fov'))/2);ty=k/min(1,A);tx=ty*A;PJ[0,0],PJ[1,1],PJ[2,2],PJ[2,3],PJ[3,2]=1/tx,1/ty,-(far+near)/(far-near),-2*far*near/(far-near),-1
        return dict(thing=c,eye=eye,target=to,axes=(x,y,z),V=V,P=PJ,VP=PJ@V,near=near,far=far,flat=g('kind')=='orthographic',tan=(tx,ty))
def still(thing):
    """True when neither this object nor what it is in ever moves."""
    if thing.fixed is not None:return thing.fixed
    return not any(moves(thing.props.get(k)) for k in ('position','rotation','scale')) and (thing.parent is None or still(thing.parent))
def timed(x):
    from .scene_language import T,Expr
    return x is T or type(x) in (Expr,) and (x.name=='audio' or any(timed(a) for a in x.args)) or type(x) is tuple and any(timed(a) for a in x)

serial=itertools.count(1)
def prepare(scene,assets=None):
    """Build all shapes once. Counts what the scene needs and refuses what would be too much."""
    done=getattr(scene,'ready',None)
    if done is not None:return done
    out={};levels=scene.levels={};tri=dots=copies=0;warn=[];book=scene.book={};assets=assets or {}
    for v in scene.things:
        if v.kind in SHAPES:
            n=len(v.props['copies'][0]) if 'copies' in v.props else 1;copies+=n if n>1 else 0
            try:
                if v.kind=='model':
                    name=v.props.get('asset','');item=assets.get(name)
                    if not item:raise SceneError(f'There is no model named “{name}” in this scene. Add the file to the layer first.' if name else 'model() needs the name of an added file.')
                    key,parts=shapes.model(item['path']);parts=[(('model',key,i),q['mesh'],q) for i,q in enumerate(parts)]
                elif v.kind=='land':
                    fixed=tuple((k,v.props[k]) for k in ('size','form','detail','features','rugged','erosion','valley','seed') if k in v.props);key=('land',fixed)
                    if key not in book:book[key]=shapes.land(dict(fixed))
                    pieces,span,cell=book[key];parts=[((key,i,0),q[0],None) for i,q in enumerate(pieces)];levels[v]=dict(span=span,cell=cell,forms=[[((key,i,n),m) for n,m in enumerate(q)] for i,q in enumerate(pieces)])
                elif v.kind=='surface':
                    if timed(v.props.get('height')):parts=[(None,None,None)];tri+=2*v.props.get('detail',64)**2*n;out[v]=parts;continue
                    key=('surface',next(serial));parts=[(key,shapes.field(v.props,dict(t=0.,audio=quiet)),None)]
                else:
                    fixed=tuple((k,v.props[k]) for k in SHAPES[v.kind] if k in v.props);key=(v.kind,fixed)
                    if key not in book:book[key]=shapes.build(v.kind,dict(fixed))
                    parts=[(key,book[key],None)]
            except SceneError as exc:raise SceneError(exc.text,exc.line or v.line) from None
            except (ValueError,IndexError,FloatingPointError,np.linalg.LinAlgError):raise SceneError(f'{v.kind}() cannot make a shape from these values.',v.line) from None
            for k in ('texture','normal_map',*fx.MAPS):
                if v.props.get(k) and v.props[k] not in assets:raise SceneError(f'There is no picture named “{v.props[k]}” in this scene. Add the file to the layer first.',v.line)
            tri+=sum(len(m[1]) for _,m,_ in parts)*n;out[v]=parts
        elif v.kind=='particles':
            p=v.props;src=p.get('source')
            if src is not None and (src.kind not in SHAPES or src.kind in ('surface','land')):raise SceneError('source must be a solid object, such as a sphere, text or model.',v.line)
            dots+=len(p['points']) if p.get('points') else p.get('burst',0) or int(min(p.get('rate',40)*p.get('life',2),(max(0,(p.get('stop') if p.get('stop') is not None else 1e9)-p.get('start',0)))*p.get('rate',40)))
    # Work every formula out a few times now, so that a mistake is found here and not while a frame is drawn.
    for t in (0.,scene.duration*.37,scene.duration):
        view=View(scene,t,scene.aspect)
        for v in [*scene.things,*scene.settings.values()]:
            try:
                for k,x in v.props.items():
                    if k in SCHEMA[v.kind] and moves(x) and SCHEMA[v.kind][k]['type']!='formula':view.get(v,k)
                if v.kind=='surface':shapes.field(dict(v.props,detail=3),view.env)
            except SceneError as exc:raise SceneError(exc.text,exc.line or v.line) from None
            except (TypeError,ValueError,IndexError,ArithmeticError):raise SceneError(f'A formula of “{v.name}” cannot be worked out.',v.line) from None
    lights=sum(v.kind in ('sun','point','spot') for v in scene.things)
    for name,n in (('triangles',tri),('particles',dots),('copies',copies)):
        a,b=BUDGET[name]
        if n>b:raise SceneError(f'This scene needs {n:,} {name}. The limit is {b:,}.')
        if n>a:warn.append(f'{n:,} {name}. This may play slowly on this computer.')
    if lights>8:warn.append(f'{lights} lights. At one time the 8 most important ones are used.')
    # From here on nothing in the scene changes, so what moves is known once.
    for v in [*scene.things,*scene.settings.values()]:v.live=frozenset(k for k,x in v.props.items() if moves(x))
    for v in scene.things:v.fixed=still(v)
    from . import scene_motion
    for v in scene.things:
        if v.kind=='model' and v.props.get('animation'):
            try:warn+=[f'{v.name}: {n}' for n in sorted(scene_motion.clip_of(assets[v.props['asset']]['path'],v.props)[1]['notes'])]
            except SceneError as exc:raise SceneError(exc.text,v.line) from None
    scene.uid=next(serial);scene.ready=out;scene.totals=dict(objects=sum(v.kind in SHAPES for v in scene.things),triangles=tri,particles=dots,copies=copies,lights=lights);scene.warnings=warn;scene.assets=assets;scene.rich=fx.wanted(scene);scene.bursts={};return out

class Renderer:
    """Draws in one OpenGL context. Everything that is kept has a size limit."""
    def __init__(self,gl,soft=False):
        self.gl=gl;self.soft=soft;self.known={};self.programs={};self.meshes=OrderedDict();self.pictures=OrderedDict();self.stages=OrderedDict();self.groups=OrderedDict();self.bytes=0;self.now=None;self.empty=gl.one('glGenVertexArrays');self.spans={};self.tall=1080;self.glassy=[];self.sampler=None;self.air=None;self.sources=OrderedDict();self.scratch=gl.one('glGenBuffers');self.shadow=None;self.white=self.texture(('white',),Image.new('RGBA',(1,1),'white'))
        self.samples=0 if soft else min(4,gl.get(0x8D57))
    def close(self):
        g=self.gl
        for p,*_ in self.programs.values():g.glDeleteProgram(p)
        for m in self.meshes.values():self.forget(m)
        for t in self.pictures.values():g.drop('glDeleteTextures',t[0])
        for s in self.stages.values():self.strike(s)
        for b,_ in self.groups.values():g.drop('glDeleteBuffers',b)
        if self.shadow:g.drop('glDeleteTextures',self.shadow[1]);g.drop('glDeleteFramebuffers',self.shadow[0])
        for t in (*self.sources.values(),*((self.air,) if self.air else ())):g.drop('glDeleteTextures',t)
        if self.sampler:g.drop('glDeleteSamplers',self.sampler)
        g.drop('glDeleteBuffers',self.scratch);g.drop('glDeleteVertexArrays',self.empty);self.programs.clear();self.meshes.clear();self.pictures.clear();self.stages.clear();self.groups.clear()
    # Programs
    def use(self,name,vertex,fragment):
        got=self.programs.get(name);g=self.gl
        if not got:
            ids=[]
            for kind,text in ((0x8B31,vertex),(0x8B30,fragment)):
                s=g.glCreateShader(kind);raw=text.encode();p=C.c_char_p(raw);g.glShaderSource(s,1,C.byref(p),None);g.glCompileShader(s);ok=I();g.glGetShaderiv(s,0x8B81,C.byref(ok))
                if not ok.value:b=C.create_string_buffer(2000);g.glGetShaderInfoLog(s,2000,None,b);raise RuntimeError(name+' shader: '+b.value.decode('ascii','replace')[:600])
                ids.append(s)
            p=g.glCreateProgram()
            for s in ids:g.glAttachShader(p,s)
            g.glLinkProgram(p);ok=I();g.glGetProgramiv(p,0x8B82,C.byref(ok))
            if not ok.value:b=C.create_string_buffer(2000);g.glGetProgramInfoLog(p,2000,None,b);raise RuntimeError(name+' program: '+b.value.decode('ascii','replace')[:600])
            for s in ids:g.glDeleteShader(s)
            got=self.programs[name]=(p,{},{})
        g.glUseProgram(got[0]);self.now=got
    def at(self,name):
        p,seen,_=self.now
        if name not in seen:seen[name]=self.gl.glGetUniformLocation(p,name.encode())
        return seen[name]
    def set(self,**v):
        have=self.now[2]
        for name,x in v.items():
            at=self.at(name)
            if at<0:continue
            if isinstance(x,int):
                if have.get(name)!=(x,):self.gl.glUniform1i(at,x);have[name]=(x,)
                continue
            if type(x) is tuple and len(x)<=4 and set(map(type,x))<=NUMBERS:
                if have.get(name)==x:continue # The program still holds this value.
                have[name]=x;self.gl.glUniform4fv(at,1,(C.c_float*4)(*[n if -1e6<n<1e6 else 0. if n!=n else math.copysign(1e6,n) for n in x]));continue
            have.pop(name,None)
            a=np.asarray(x,'f4')
            if not np.isfinite(a).all():a=np.nan_to_num(a,posinf=1e6,neginf=-1e6)
            if a.shape==(4,4) and type(x) is not list:self.gl.glUniformMatrix4fv(at,1,1,a.ctypes.data)
            else:
                a=np.atleast_2d(a);b=np.zeros((len(a),4),'f4');b[:,:a.shape[1]]=a;self.gl.glUniform4fv(at,len(b),b.ctypes.data)
    # Stored things
    def forget(self,m):
        g=self.gl;g.drop('glDeleteVertexArrays',m['vao'])
        for b in m['buffers']:g.drop('glDeleteBuffers',b)
        self.bytes-=m['bytes']
    def mesh(self,key,data):
        m=self.meshes.get(key)
        if m:self.meshes.move_to_end(key);return m
        g=self.gl;v,f=data;vao=g.one('glGenVertexArrays');a,b=g.one('glGenBuffers'),g.one('glGenBuffers');g.glBindVertexArray(vao);v=np.ascontiguousarray(v,'f4');f=np.ascontiguousarray(f,'u4')
        g.glBindBuffer(0x8892,a);g.glBufferData(0x8892,v.nbytes,v.ctypes.data,0x88E4);g.glBindBuffer(0x8893,b);g.glBufferData(0x8893,f.nbytes,f.ctypes.data,0x88E4)
        for i,(n,o) in enumerate(((3,0),(3,12),(2,24))):g.glEnableVertexAttribArray(i);g.glVertexAttribPointer(i,n,0x1406,0,32,o)
        m=dict(vao=vao,buffers=(a,b),count=f.size,bytes=v.nbytes+f.nbytes,low=v[:,:3].min(0),high=v[:,:3].max(0));m['ball']=((m['low']+m['high'])/2,float(np.linalg.norm(m['high']-m['low']))/2)
        if key is None:return m
        self.meshes[key]=m;self.bytes+=m['bytes']
        while self.bytes>192<<20 and len(self.meshes)>1:self.forget(self.meshes.pop(next(iter(self.meshes))))
        return m
    def texture(self,key,im,color=True):
        got=self.pictures.get(key)
        if got:self.pictures.move_to_end(key);return got[0]
        g=self.gl;im=im() if callable(im) else im;im=im.convert('RGBA');t=g.one('glGenTextures');g.glActiveTexture(0x84C0);g.glBindTexture(0x0DE1,t);g.glPixelStorei(0x0CF5,1);data=im.tobytes();g.glTexImage2D(0x0DE1,0,0x8C43 if color else 0x8058,*im.size,0,0x1908,0x1401,data);g.glGenerateMipmap(0x0DE1)
        for n,v in ((0x2801,0x2703),(0x2800,0x2601),(0x2802,0x2901),(0x2803,0x2901)):g.glTexParameteri(0x0DE1,n,v)
        self.pictures[key]=(t,im.width*im.height*5)
        while sum(v[1] for v in self.pictures.values())>256<<20 and len(self.pictures)>2:
            old=next(k for k in self.pictures if k!=('white',));g.drop('glDeleteTextures',self.pictures.pop(old)[0])
        return t
    def plain(self,w,h,form,kind=0x1406,layout=0x1908,compare=False,data=None):
        g=self.gl;t=g.one('glGenTextures');g.glBindTexture(0x0DE1,t);g.glTexImage2D(0x0DE1,0,form,w,h,0,layout,kind,data.ctypes.data if data is not None else None)
        for n,v in ((0x2801,0x2601),(0x2800,0x2601),(0x2802,0x812F),(0x2803,0x812F)):g.glTexParameteri(0x0DE1,n,v)
        if compare:g.glTexParameteri(0x0DE1,0x884C,0x884E);g.glTexParameteri(0x0DE1,0x884D,0x0203)
        return t
    def buffer(self,*textures,depth=None):
        g=self.gl;f=g.one('glGenFramebuffers');g.glBindFramebuffer(0x8D40,f)
        for i,t in enumerate(textures):g.glFramebufferTexture2D(0x8D40,0x8CE0+i,0x0DE1,t,0)
        if depth:g.glFramebufferTexture2D(0x8D40,0x8D00,0x0DE1,depth,0)
        if textures:g.glDrawBuffers(len(textures),(U*len(textures))(*[0x8CE0+i for i in range(len(textures))]))
        else:g.glDrawBuffer(0);g.glReadBuffer(0)
        if g.glCheckFramebufferStatus(0x8D40)!=0x8CD5:raise RuntimeError('Out of graphics memory')
        return f
    def strike(self,s):
        for f in s['frames']:self.gl.drop('glDeleteFramebuffers',f)
        for t in s['textures']:self.gl.drop('glDeleteTextures',t)
        for r in s['stores']:self.gl.drop('glDeleteRenderbuffers',r)
    def stage(self,w,h):
        """Buffers for one picture size."""
        s=self.stages.get((w,h))
        if s:self.stages.move_to_end((w,h));return s
        g=self.gl
        while self.stages:self.strike(self.stages.popitem(last=False)[1])
        s=dict(frames=[],textures=[],stores=[]);self.stages[(w,h)]=s
        tex=lambda *a,**k:(s['textures'].append(self.plain(*a,**k)),s['textures'][-1])[1];buf=lambda *a,**k:(s['frames'].append(self.buffer(*a,**k)),s['frames'][-1])[1]
        s['pair']=[]
        for i in range(2):a,b=tex(w,h,0x881A),tex(w,h,0x881A);d=tex(w,h,0x81A6,0x1405,0x1902) if i==0 else None;s['pair'].append((buf(a,b,depth=d),a,b,d))
        if self.samples>1:
            f=g.one('glGenFramebuffers');s['frames'].append(f);g.glBindFramebuffer(0x8D40,f)
            for at,form in ((0x8CE0,0x881A),(0x8CE1,0x881A),(0x8D00,0x81A6)):r=g.one('glGenRenderbuffers');s['stores'].append(r);g.glBindRenderbuffer(0x8D41,r);g.glRenderbufferStorageMultisample(0x8D41,self.samples,form,w,h);g.glFramebufferRenderbuffer(0x8D40,at,0x8D41,r)
            g.glDrawBuffers(2,(U*2)(0x8CE0,0x8CE1))
            if g.glCheckFramebufferStatus(0x8D40)!=0x8CD5:raise RuntimeError('Out of graphics memory')
            s['many']=f
        s['small']=[];a,b=w,h
        for _ in range(7):
            a,b=max(1,(a+1)//2),max(1,(b+1)//2)
            if min(a,b)<3 and s['small']:break
            t,u=tex(a,b,0x881A),tex(a,b,0x881A);s['small'].append((a,b,buf(t),t,buf(u),u))
        return s
    # One frame
    def group(self,key,rows):
        """Places and colors of equal objects. Those that never move are kept."""
        g=self.gl
        if key is not None:
            got=self.groups.get(key)
            if got:self.groups.move_to_end(key);g.glBindBuffer(0x8892,got[0]);return
            b=g.one('glGenBuffers');self.groups[key]=(b,rows.nbytes)
            while (len(self.groups)>400 or sum(v[1] for v in self.groups.values())>96<<20) and len(self.groups)>1:g.drop('glDeleteBuffers',self.groups.pop(next(iter(self.groups)))[0])
        else:b=self.scratch
        rows=np.ascontiguousarray(rows,'f4');g.glBindBuffer(0x8892,b);g.glBufferData(0x8892,rows.nbytes,rows.ctypes.data,0x88E4 if key else 0x88E0)
    def instances(self,m,key,rows,offset=0):
        g=self.gl;g.glBindVertexArray(m['vao']);self.group(key,rows)
        for i in range(4):g.glEnableVertexAttribArray(3+i);g.glVertexAttribPointer(3+i,4,0x1406,0,64,i*16+offset*64);g.glVertexAttribDivisor(3+i,1)
    @staticmethod
    def join(solid,sig,rows,ball,item):
        a=solid.get(sig)
        if a:a['more'].append(rows);a['balls'].append(ball);a['count']+=1
        else:solid[sig]=dict(item,more=[rows],balls=[ball])
    def collect(self,scene,view):
        """Everything visible, joined where shape and look are the same."""
        solid=OrderedDict();clear=[];get=view.get;loose=[];glassy=self.glassy=[]
        for v,parts in scene.ready.items():
            if not view.on(v):continue
            p=v.props;mark=(scene.uid,v.index);known=self.known.get(mark)
            if known and all(self.mesh(key,data) is item['mesh'] for key,data,item,_ in known):
                for key,data,item,sig in known:self.join(solid,sig,item['rows'],item['ball'],item)
                continue
            fresh=[] if v.kind not in ('model','surface','land') and not any(p.get(k) for k in (*fx.MAPS,'shader')) and 'copies' not in p and not p.get('texture') and not p.get('normal_map') and still(v) and not v.live else None
            W=view.matrix(v)
            if v.kind=='model':W=W@np.diag([p.get('fit',1)]*3+[1.])
            color=linear(get(v,'color')) if 'color' in p or v.kind!='model' else None;opacity=get(v,'opacity')
            if opacity<=0:continue
            glow=get(v,'glow');em=p.get('emission');em=linear(get(v,'emission')) if em is not None else color;c2=p.get('color2');c2=linear(get(v,'color2')) if c2 is not None else None
            pattern=PATTERNS.index(p.get('pattern','none'));grad=('none','x','y','z','radial').index(p.get('gradient','none'))
            for key,data,info in (self.pieces(scene,view,v,W) if v.kind=='land' else self.posed(scene,v,view,loose) if p.get('animation') and v.kind=='model' else parts):
                if key is None and data is not None:m=data;mk=id(m)
                elif key is None:m=self.mesh(None,shapes.field(p,view.env));loose.append(m);mk=id(m)
                else:m=self.mesh(key,data);mk=key
                base=color or linear(tuple(x**(1/2.2) for x in info['color']));q=info or {};op=opacity*q.get('opacity',1);metal=get(v,'metallic') if 'metallic' in p or not info else q.get('metallic',0);rough=get(v,'roughness') if 'roughness' in p or not info else q.get('roughness',.8);e=[x*glow for x in (em or base)] if glow else (0,0,0);strength=glow
                if info and not glow and q.get('glow'):e=[x*q['glow'] for x in q['emission']];strength=-1 if q.get('shine') else q['glow']
                pic=lambda n,k,c=True:self.texture((*(key or q['name']),n),q[n],c) if q.get(n) else None
                tb,tn,tm,te=pic('base',0),pic('normal',1,False),pic('mr',2,False),pic('shine',3)
                for n,c in (('texture',True),('normal_map',False)):
                    if p.get(n):
                        f=scene.assets[p[n]]['path'];s=os.stat(f);t=self.texture((f,s.st_mtime_ns,n),lambda f=f:shapes.picture(open(f,'rb').read()),c)
                        if c:tb=t
                        else:tn=t
                more=()
                if p.get('emission_map'):te=self.picture_of(scene,p['emission_map'],'emission_map',True);strength=-1
                look=dict(mat=(metal,rough,get(v,'bump'),1. if tm else 0.),emi=(*e,strength),col2=(*(c2 or (base if pattern==0 else tuple(x*.25 for x in base))),1. if c2 else 0.),pat=(pattern,p.get('pattern_scale') if type(p.get('pattern_scale')) in (int,float) else get(v,'pattern_scale'),0,view.t*.05),low=(*m['low'],1. if tb else 0.),high=(*m['high'],q.get('cut',0)),flags=(get(v,'reveal') if 'reveal' in p else 2.,grad,1. if tn else 0.,1.),lit=p.get('lit',True),shadow=p.get('shadow',True))
                if v.kind=='land':
                    s=scene.levels[v];hue=lambda n:(*linear(get(v,n)),0.);look['pat']=(12,p['pattern_scale'] if type(p.get('pattern_scale')) in (int,float) else 60/max(p.get('size',(60,8,60))[0],1),0,0);look['low']=(*m['low'][:1],s['span'][0],m['low'][2],0.);look['high']=(m['high'][0],s['span'][1],m['high'][2],0.);look['land']=([hue(n+'_color') for n in ('low','ground','high','cliff','snow')],(get(v,'ground_from'),get(v,'high_from'),get(v,'snow_from'),get(v,'cliff_from')));pattern=12
                    if 'roughness' not in p:look['mat']=(metal,.92,*look['mat'][2:])
                if scene.rich:
                    size=m['ball'][1]*float(np.linalg.norm(W[:3,:3],axis=0).max());x=q if p.get('extras') else {};maps=[self.picture_of(scene,p[n],n,False) if p.get(n) else None for n in fx.MAPS[:3]];maps[2]=maps[2] or (self.texture((*(key or q['name']),'ao'),x['ao'],False) if x.get('ao') else None)
                    glass=max(get(v,'glass'),x.get('glass',0));look['ex0']=(glass,get(v,'ior') if 'ior' in p else x.get('ior',1.5),max(get(v,'coat'),x.get('coat',0)),get(v,'coat_roughness') if 'coat_roughness' in p else x.get('coat_roughness',.05));look['ex1']=(get(v,'mirror') if v.kind=='plane' else 0.,0.,get(v,'fuzz'),0.);look['ex2']=(*(1. if t else 0. for t in maps),get(v,'texture_scale'));look['ex3']=(size*.7,1.,.22,.006);more=tuple(maps);look['shader']=p.get('shader') or ''
                    if scene.levels.get(v):look['shadow']=p.get('shadow',True)
                if look['flags'][0]>=1:look['flags']=(2.,*look['flags'][1:])
                if 'copies' in p:
                    pts,sc,ro,co=p['copies'];n=len(pts);fixed=still(v) and not v.live&{'color','opacity'};gkey=('copies',scene.uid,v.index,mk) if fixed else None;rows=None
                    if gkey is None or gkey not in self.groups:
                        up=view.matrix(v.parent) if v.parent is not None else np.eye(4);own=np.linalg.inv(up)@W;X=np.zeros((n,4,4));X[:,:3,:3]=rotation(ro)*sc[:,None,:];X[:,:3,3]=pts;X[:,3,3]=1;A=up@X@own;rows=np.zeros((n,16),'f4');rows[:,:12]=A[:,:3].reshape(n,12);rows[:,12:15]=base if co is None else np.clip(co,0,1)**2.2;rows[:,15]=op
                        self.spheres=getattr(self,'spheres',{});c=A[:,:3,3];self.spheres[(scene.uid,v.index)]=(c.mean(0),float(np.linalg.norm(c-c.mean(0),axis=1).max())+m['ball'][1]*float(np.abs(A[:,:3,:3]).max()))
                        if len(self.spheres)>500:self.spheres.pop(next(iter(self.spheres)))
                    ball=self.spheres.get((scene.uid,v.index),((0,0,0),1.))
                else:n=1;gkey=None;rows=np.empty((1,16),'f4');rows[0,:12]=W[:3].ravel();rows[0,12:15]=base;rows[0,15]=op;c,r=m['ball'];ball=(W[:3,:3]@c+W[:3,3],r*float(np.linalg.norm(W[:3,:3],axis=0).max()))
                item=dict(mesh=m,look=look,rows=rows,count=n,key=gkey,ball=ball,tex=(tb,tn,tm,te,*more),flat=v.kind in ('plane','surface','land'),thing=v)
                if scene.rich and look['ex0'][0]>0:glassy.append(item)
                elif op<1 or pattern==8:clear.append(item)
                elif n>1 or gkey:solid[(id(item),)]=item
                else:
                    sig=(mk,tuple(np.round(np.concatenate([np.ravel(look[k]) for k in (('mat','emi','col2','pat','flags') if not scene.rich else ('mat','emi','col2','pat','flags','ex0','ex1','ex2','ex3'))]),5).tolist()),look['lit'],look['shadow'],item['tex'],look.get('shader'))
                    if fresh is not None and key is not None:fresh.append((key,data,item,sig))
                    self.join(solid,sig,rows,ball,item)
            if fresh and len(fresh)==len(parts):
                if len(self.known)>4000:self.known.clear()
                self.known[mark]=fresh
        for a in solid.values():
            if 'more' in a and len(a['more'])>1:a['rows']=np.concatenate(a['more'])
        return list(solid.values()),clear,loose
    def picture_of(self,scene,name,use,color):
        f=scene.assets[name]['path'];s=os.stat(f);return self.texture((f,s.st_mtime_ns,use),lambda:shapes.picture(open(f,'rb').read()),color)
    def pieces(self,scene,view,v,W):
        """The pieces of a land, each as fine as it is seen: a triangle below one pixel is not worth its time."""
        q=scene.levels[v];cam=view.camera();grow=float(np.linalg.norm(W[:3,:3],axis=0).max());eye=(np.linalg.inv(W)@[*cam['eye'],1])[:3] if abs(np.linalg.det(W[:3,:3]))>1e-12 else np.zeros(3);out=[]
        for forms in q['forms']:
            (key,m),*_=forms;low,high=m[0][:,:3].min(0) if key not in self.spans else self.spans[key][0],m[0][:,:3].max(0) if key not in self.spans else self.spans[key][1];self.spans[key]=(low,high)
            near=max(1e-3,float(np.linalg.norm(np.maximum(0,np.maximum(low-eye,eye-high)))));pixels=q['cell']/near/(cam['tan'][1]*2)*self.tall if not cam['flat'] else q['cell']*grow/(cam['tan'][1]*2)*self.tall
            n=0 if pixels>.7 else 1 if pixels>.35 else 2;out.append((*forms[n],None))
        if len(self.spans)>4000:self.spans.clear()
        return out
    def posed(self,scene,v,view,loose):
        """The parts of an animated model at this moment. They are worked out for each picture and then forgotten."""
        from . import scene_motion
        p=v.props;out=[]
        for (key,mesh_,info),now in zip(scene.ready[v],scene_motion.pose(scene.assets[p['asset']]['path'],p,view)):
            if now is None:out.append((key,mesh_,info));continue
            m=self.mesh(None,now);loose.append(m);out.append((None,m,dict(info,name=key)))
        return out
    def light(self,scene,view,solid,eye):
        lights=[v for v in scene.things if v.kind in ('sun','point','spot') and view.on(v)];amb=np.zeros(3);any_=False;rows=[]
        for v in scene.things:
            if v.kind=='ambient':any_=True;amb+=np.array(linear(view.get(v,'color')))*view.get(v,'intensity')
        if not any(v.kind in ('sun','point','spot') for v in scene.things) and not any_:amb=np.full(3,.12);rows.append((((0,0,0),0.),(2.6,2.5,2.4),(*(np.array((-.5,-1,-.75))/1.35),0),(1,0),True,None))
        for v in lights:
            power_=view.get(v,'intensity');c=np.array(linear(view.get(v,'color')))*power_
            if power_<=0:continue
            if v.kind=='sun':d=np.array(view.get(v,'direction'),float);d/=max(1e-9,np.linalg.norm(d));rows.append((((0,0,0),0.),c,(*d,0),(1,0),v.props.get('shadow',True),v))
            else:
                at=view.matrix(v)[:3,3] if v.kind=='point' else np.array(view.get(v,'position'),float)
                if v.kind=='point':rows.append(((at,1.),c,(0,0,0,0),(view.get(v,'range'),0),False,v))
                else:d=np.array(view.get(v,'target'),float)-at;d/=max(1e-9,np.linalg.norm(d));a=math.radians(view.get(v,'angle'));s=view.get(v,'soft');rows.append(((at,2.),c*4,(*d,math.cos(a)),(view.get(v,'range'),math.cos(a*(1-s))+1e-4),v.props.get('shadow',True),v))
        if len(rows)>8:rows=sorted(rows,key=lambda r:-(float(np.max(r[1]))*(1e3 if r[0][1]==0 else 1/(1+float(np.sum((np.asarray(r[0][0])-eye)**2))))))[:8]
        n=len(rows);A=np.zeros((4,8,4))
        for i,(p,c,d,x,_,_) in enumerate(rows):A[0,i,:3],A[0,i,3]=p;A[1,i,:3]=c;A[2,i]=d;A[3,i,:2]=x
        self.shades=None
        if scene.rich:A[3,:,2]=-1.
        cast=next((i for i,r in enumerate(rows) if r[4]),-1);L=np.eye(4);size=0
        balls=[b for s in solid if s['look']['shadow'] and not s['flat'] for b in s.get('balls',[s['ball']])]
        if scene.rich and balls and any(r[4] for r in rows):self.many(scene,view,rows,A,balls,solid);return dict(lp=A[0],lc=A[1],ld=A[2],lx=A[3],amb=(*amb,n)),L,(-1,0,0)
        if cast>=0 and balls:
            size=1024 if self.soft else 2048;low=np.min([np.asarray(c)-r for c,r in balls],0);high=np.max([np.asarray(c)+r for c,r in balls],0);mid=(low+high)/2;R=min(60.,max(r+float(np.linalg.norm(np.asarray(c)-mid)) for c,r in balls))*1.02+1e-3;d=np.array(rows[cast][2][:3],float);z=-d;x=np.cross([0,1,0] if abs(z[1])<.99 else [1,0,0],z);x/=np.linalg.norm(x);y=np.cross(z,x);V=np.eye(4);V[:3,:3]=[x,y,z]
            if rows[cast][0][1]==0:V[:3,3]=-V[:3,:3]@(mid+z*R*2);J=np.diag([1/R,1/R,-2/(R*4),1.]);J[2,3]=-1.;L=J@V;bias=.0012
            else:e=np.asarray(rows[cast][0][0],float);V[:3,3]=-V[:3,:3]@e;k=1/math.tan(math.acos(max(-1,min(1,rows[cast][2][3])))+.02);far=max(1.,float(np.linalg.norm(mid-e))+R);near=max(.05,far*.02);J=np.zeros((4,4));J[0,0]=J[1,1]=k;J[2,2]=-(far+near)/(far-near);J[2,3]=-2*far*near/(far-near);J[3,2]=-1;L=J@V;bias=.0006
            self.cast(L,size,[s for s in solid if s['look']['shadow']])
        else:cast=-1;bias=0
        return dict(lp=A[0],lc=A[1],ld=A[2],lx=A[3],amb=(*amb,n)),L,(cast,1/size if size else 0,bias)
    def many(self,scene,view,rows,A,balls,solid):
        """Up to four lights with shadows, side by side in one depth picture."""
        st=scene.settings.get('shadows');get=(lambda n:view.get(st,n)) if st else (lambda n:dict(count=1,softness=0,strength=1,detail=1)[n]);which=[i for i,r in enumerate(rows) if r[4]][:int(get('count'))];n=len(which);tile=(1024 if self.soft else 2048)*int(get('detail') if not self.soft else 1);size=tile*(2 if n>1 else 1);k=.5 if n>1 else 1.
        low=np.min([np.asarray(c)-r for c,r in balls],0);high=np.max([np.asarray(c)+r for c,r in balls],0);mid=(low+high)/2;R=min(400.,max(r+float(np.linalg.norm(np.asarray(c)-mid)) for c,r in balls))*1.02+1e-3;SL=np.tile(np.eye(4),(4,1,1));sb=np.zeros((4,4));sn=np.zeros((4,4))
        for j,i in enumerate(which):
            at,_,d,x,_,v=rows[i];d=np.array(d[:3],float);z=-d;a=np.cross([0,1,0] if abs(z[1])<.99 else [1,0,0],z);a/=np.linalg.norm(a);b=np.cross(z,a);V=np.eye(4);V[:3,:3]=[a,b,z];own=view.get(v,'width') if v is not None and v.props.get('width') is not None else None;soft=(own if own is not None else .35)*get('softness')
            if at[1]==0:V[:3,3]=-V[:3,:3]@(mid+z*R*2);J=np.diag([1/R,1/R,-2/(R*4),1.]);J[2,3]=-1.;sb[j]=(soft*.1/(2*R),.0007,R*2/tile*1.5,R*.006);sn[j]=(0,0,0,R*4)
            else:e=np.asarray(at[0],float);V[:3,3]=-V[:3,:3]@e;t=math.tan(math.acos(max(-1,min(1,rows[i][2][3])))+.02);dist=float(np.linalg.norm(mid-e));far=max(1.,dist+R);near=max(.05,far*.02);J=np.zeros((4,4));J[0,0]=J[1,1]=1/t;J[2,2]=-(far+near)/(far-near);J[2,3]=-2*far*near/(far-near);J[3,2]=-1;sb[j]=(soft*.5/(2*t*max(.5,dist)),.00025,dist*t*2/tile*1.5,0);sn[j]=(near,far,1,0)
            SL[j]=J@V;A[3,i,2]=j
        self.cast(None,size,[s for s in solid if s['look']['shadow']],[(SL[j],((j&1)*tile,(j>>1)*tile,tile,tile)) for j in range(n)]);self.shades=dict(ss=(n,k,1/size,get('strength')),sb=[tuple(r) for r in sb],sn=[tuple(r) for r in sn],**{f'SL[{j}]':SL[j] for j in range(4)})
    def cast(self,L,size,items,tiles=None):
        g=self.gl
        if not self.shadow or self.shadow[2]!=size:
            if self.shadow:g.drop('glDeleteTextures',self.shadow[1]);g.drop('glDeleteFramebuffers',self.shadow[0])
            t=self.plain(size,size,0x81A6,0x1405,0x1902,True);self.shadow=(self.buffer(depth=t),t,size)
        tiles=tiles or [(L,(0,0,size,size))];g.glBindFramebuffer(0x8D40,self.shadow[0]);g.glViewport(0,0,size,size);g.glDepthMask(1);g.glEnable(0x0B71);g.glClear(0x100);g.glEnable(0x8037);g.glPolygonOffset(2.,3.);self.use('shade',SHADE_V,SHADE_F)
        for L,box in tiles:
            g.glViewport(*box);self.set(L=L)
            for s in items:self.set(flags=s['look']['flags']);self.instances(s['mesh'],s['key'],s['rows']);g.glDrawElementsInstanced(4,s['mesh']['count'],0x1405,None,s['count'])
        g.glDisable(0x8037)
    def paint(self,item,first=0,count=None):
        k=item['look']
        if self.base:self.choose(k.get('shader',''));self.set(ex0=k['ex0'],ex1=(k['ex1'][0]*self.glossy,*k['ex1'][1:]),ex2=k['ex2'],ex3=k['ex3'],**(dict(lcol=k['land'][0],lset=k['land'][1]) if 'land' in k else {}))
        self.set(mat=k['mat'],emi=k['emi'],col2=k['col2'],pat=k['pat'],low=k['low'],high=k['high'],flags=k['flags'],fogc=(*self.fog,0. if k['lit'] else 1.))
        for unit,t in enumerate(item['tex']):self.bind(unit+(unit>3),t or self.white)
        self.instances(item['mesh'],item['key'],item['rows'],first);self.gl.glDrawElementsInstanced(4,item['mesh']['count'],0x1405,None,item['count'] if count is None else count)
    def bind(self,unit,t):self.gl.glActiveTexture(0x84C0+unit);self.gl.glBindTexture(0x0DE1,t)
    def scene(self,scene,view,w,h,target):
        """Draw objects and particles into the first pair of buffers."""
        g=self.gl;self.tall=h;cam=view.camera();solid,clear,loose=self.collect(scene,view);lights,L,shade=self.light(scene,view,solid,cam['eye']);st=scene.settings
        fog=st.get('fog');self.fog=linear(view.get(fog,'color')) if fog else (0,0,0);z=cam['axes'][2];fogs=(view.get(fog,'density') if fog else 0,view.get(fog,'start') if fog else 0,z[1],z[2])
        self.base=None
        if scene.rich:self.richly(scene,view,cam,w,h,target,solid,clear,lights,fogs)
        else:
            g.glBindFramebuffer(0x8D40,target);g.glViewport(0,0,w,h);g.glDepthMask(1);g.glClearColor(0,0,0,0);g.glClear(0x4100);g.glEnable(0x0B71);g.glDepthFunc(0x0203)
            self.use('main',MAIN_V,MAIN_F);self.set(VP=cam['VP'],L=L,eye=(*cam['eye'],float(cam['flat'])),shade=(*shade,z[0]),fogs=fogs,**lights);self.mirror(scene,view)
            self.set(tb=0,tn=1,tm=2,te=3,ts=4)
            if self.shadow:self.bind(4,self.shadow[1])
            else:
                t=self.plain(1,1,0x81A6,0x1405,0x1902,True);self.shadow=(self.buffer(depth=t),t,1);g.glBindFramebuffer(0x8D40,target);self.bind(4,t)
            for s in solid:self.paint(s)
            g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303);g.glDepthMask(0)
            if clear:
                f=-cam['axes'][2]
                for s in sorted(clear,key=lambda s:-float((np.asarray(s['ball'][0])-cam['eye'])@f)):
                    if s['count']>1 and s['rows'] is not None and s['key'] is None:s['rows']=s['rows'][np.argsort(-(s['rows'][:,[3,7,11]]-cam['eye'])@f)]
                    if s['flat']:self.paint(s);continue
                    g.glEnable(0x0B44);g.glCullFace(0x0404);self.paint(s);g.glCullFace(0x0405);self.paint(s);g.glDisable(0x0B44)
            self.dust(scene,view,cam,w,h);g.glDisable(0x0BE2);g.glDepthMask(1);g.glDisable(0x0B71)
        for m in loose:m['bytes']=0;self.forget(m)
        return cam
    # Scenes that use scene_fx
    def choose(self,name):
        """The program for a material, with all values that belong to the picture."""
        key='rich '+name if name in self.users else 'rich'
        if self.now is not self.programs.get(key) or key not in self.filled:
            if key!='rich' and key not in self.programs:
                try:self.use(key,MAIN_V,self.users[name][0])
                except RuntimeError as exc:LOG.warning('Material shader %s: %s',name,exc);self.users.pop(name);return self.choose('')
            else:self.use(key,MAIN_V,self.text)
            if key not in self.filled:self.set(**self.base,**(self.users[name][1] if name in self.users and key!='rich' else {}));self.environment();self.filled.add(key)
    text=fx.rich(MAIN_F)
    def richly(self,scene,view,cam,w,h,target,solid,clear,lights,fogs):
        g=self.gl;st=scene.settings;z=cam['axes'][2];self.users=fx.user_shaders(scene,view);self.environment=lambda:self.mirror(scene,view);self.glossy=1.
        if self.sampler is None:
            self.sampler=g.one('glGenSamplers')
            for n,v in ((0x2801,0x2600),(0x2800,0x2600),(0x2802,0x812F),(0x2803,0x812F),(0x884C,0)):g.glSamplerParameteri(self.sampler,n,v)
        if not self.shadow:t=self.plain(1,1,0x81A6,0x1405,0x1902,True);self.shadow=(self.buffer(depth=t),t,1)
        shades=self.shades or dict(ss=(0,1,1,1),sb=[(0.,)*4]*4,sn=[(0.,)*4]*4)
        def values(cam,w,h,cut):z=cam['axes'][2];return dict(VP=cam['VP'],L=np.eye(4),eye=(*cam['eye'],float(cam['flat'])),shade=(-1,0,0,z[0]),fogs=(*fogs[:2],z[1],z[2]),clip=cut,scr=(w,h,5.5,6.),tb=0,tn=1,tm=2,te=3,ts=4,tr=5,tk=6,ta=7,tmir=8,tbeh=9,tdep=10,**shades,**lights)
        def ready_(cam,target,w,h,cut):
            self.base=values(cam,w,h,cut);self.filled=set();g.glBindFramebuffer(0x8D40,target);g.glViewport(0,0,w,h);g.glDepthMask(1);g.glDisable(0x0BE2);g.glEnable(0x0B71);g.glDepthFunc(0x0203)
            for unit in (4,10):self.bind(unit,self.shadow[1])
            g.glBindSampler(10,self.sampler)
        def see_through(items,cam,swap_=False):
            if not items:return
            f=-cam['axes'][2];g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303);g.glDepthMask(0)
            for s in sorted(items,key=lambda s:-float((np.asarray(s['ball'][0])-cam['eye'])@f)):
                if s['count']>1 and s['rows'] is not None and s['key'] is None:s['rows']=s['rows'][np.argsort(-(s['rows'][:,[3,7,11]]-cam['eye'])@f)]
                if s['flat']:self.paint(s);continue
                g.glEnable(0x0B44)
                for side in ((0x0405,0x0404) if swap_ else (0x0404,0x0405)):g.glCullFace(side);self.paint(s)
                g.glDisable(0x0B44)
            g.glDepthMask(1);g.glDisable(0x0BE2)
        try:
            floor=next((s for s in [*solid,*clear] if s['look']['ex1'][0]>0),None)
            for unit in (8,9):self.bind(unit,self.white)
            if floor:
                # The scene from the other side of the mirror, in half size and with smaller copies for a rough surface.
                M=floor['rows'][0][:12].reshape(3,4);normal=np.cross(M[:,0],M[:,1]);cam2,cut=fx.mirrored(cam,M[:,3],normal);a,b=max(1,w//2),max(1,h//2);m=self.extra(w,h,'mirror',a,b,True)
                ready_(cam2,m[0],a,b,cut);g.glClearColor(0,0,0,0);g.glClear(0x4100);self.glossy=0.;other=lambda items:[s for s in items if s['look']['ex1'][0]<=0]
                for s in other(solid):self.paint(s)
                see_through(other(clear),cam2,True)
                for s in self.glassy:s['look']['ex3']=(s['look']['ex3'][0],0.,.1,.006);self.paint(s);s['look']['ex3']=(s['look']['ex3'][0],1.,.22,.006)
                g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303);g.glDepthMask(0);self.dust(scene,view,cam2,a,b);g.glDisable(0x0BE2);g.glDepthMask(1);self.glossy=1.;self.shrink(m[1])
            ready_(cam,target,w,h,(0,0,0,1));g.glClearColor(0,0,0,0);g.glClear(0x4100)
            if floor:self.bind(8,m[1])
            for s in solid:self.paint(s)
            see_through(clear,cam)
            f=-cam['axes'][2]
            for i,s in enumerate(sorted(self.glassy,key=lambda s:float(s['ball'][1])-float((np.asarray(s['ball'][0])-cam['eye'])@f))):
                if i<8:self.behind(scene,view,cam,w,h,s,float((np.asarray(s['ball'][0])-cam['eye'])@f))
                g.glBindFramebuffer(0x8D40,target);g.glViewport(0,0,w,h);g.glDisable(0x0BE2);g.glDepthMask(1);g.glEnable(0x0B71)
                for unit in (4,10):self.bind(unit,self.shadow[1])
                self.bind(9,self.back)
                if floor:self.bind(8,m[1])
                self.paint(s)
        finally:g.glBindSampler(10,0);self.base=None
        g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303);g.glDepthMask(0);self.dust(scene,view,cam,w,h);g.glDisable(0x0BE2);g.glDepthMask(1);g.glDisable(0x0B71);self.lit=dict(lights,**shades)
    def extra(self,w,h,name,a,b,depth=False):
        """A further picture that belongs to a size, made at its first use."""
        s=self.stage(w,h)
        if name not in s:
            if depth=='only':d=self.plain(a,b,0x81A6,0x1405,0x1902);s['textures'].append(d);f=self.buffer(depth=d);s['frames'].append(f);s[name]=(f,d);return s[name]
            t=self.plain(a,b,0x881A);s['textures'].append(t);d=None
            if depth:d=self.plain(a,b,0x81A6,0x1405,0x1902);s['textures'].append(d)
            u=self.plain(a,b,0x881A) if depth else None
            if u:s['textures'].append(u)
            f=self.buffer(*([t,u] if u else [t]),depth=d);s['frames'].append(f);s[name]=(f,t)
        return s[name]
    def shrink(self,t):g=self.gl;g.glActiveTexture(0x84C0);g.glBindTexture(0x0DE1,t);g.glGenerateMipmap(0x0DE1);g.glTexParameteri(0x0DE1,0x2801,0x2703)
    def resolve(self,w,h):
        """From the picture with several samples to the plain one."""
        g=self.gl;s=self.stage(w,h);many,first=s.get('many'),s['pair'][0]
        if many:
            g.glBindFramebuffer(0x8CA8,many);g.glBindFramebuffer(0x8CA9,first[0])
            for i in range(2):g.glReadBuffer(0x8CE0+i);g.glDrawBuffers(2,(U*2)(0x8CE0 if i==0 else 0,0x8CE1 if i else 0));g.glBlitFramebuffer(0,0,w,h,0,0,w,h,0x4000|(0x100 if i==0 else 0),0x2600)
            g.glDrawBuffers(2,(U*2)(0x8CE0,0x8CE1));g.glReadBuffer(0x8CE0)
    def behind(self,scene,view,cam,w,h,item,far):
        """What a glass object shows: all that was drawn before it, and the particles behind it."""
        g=self.gl;first=self.stage(w,h)['pair'][0];self.resolve(w,h)
        if self.stage(w,h).get('many'):g.glBindFramebuffer(0x8D40,first[0]);g.glViewport(0,0,w,h);g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303);g.glDepthMask(0);g.glEnable(0x0B71);self.dust(scene,view,cam,w,h)
        front=self.extra(w,h,'front',w,h,'only');g.glBindFramebuffer(0x8D40,front[0]);g.glViewport(0,0,w,h);g.glDisable(0x0BE2);g.glEnable(0x0B71);g.glDepthMask(1);g.glClear(0x100);self.use('shade',SHADE_V,SHADE_F);self.set(L=cam['VP'],flags=item['look']['flags']);self.instances(item['mesh'],item['key'],item['rows']);g.glDrawElementsInstanced(4,item['mesh']['count'],0x1405,None,item['count'])
        f,t=self.extra(w,h,'behind',w,h);g.glDisable(0x0B71);g.glDisable(0x0BE2);self.full('fx sum',HEAD+fx.SUM,f,w,h,first[1],first[2],first[3],front[1],a=(far,),b=(cam['near'],cam['far'],float(cam['flat']),h/w));self.shrink(t);self.back=t
    def after(self,scene,view,cam,w,h,draft):
        """Contact shadows, clouds and haze. They read how far everything is, so they come after the objects."""
        g=self.gl;st=scene.settings;clouds=[v for v in scene.things if v.kind=='cloud' and view.on(v)];o,air=st.get('occlusion'),st.get('haze')
        if not (clouds or o or air):return
        s=self.stage(w,h);first,free=s['pair']
        if 'flat' not in s:s['flat']=self.buffer(first[1],first[2]);s['frames'].append(s['flat'])
        x,y,z=cam['axes'];place_=dict(eye=(*cam['eye'],0.),rx=(*x,cam['tan'][0]),ry=(*y,cam['tan'][1]),rz=tuple(-z),b=(cam['near'],cam['far'],float(cam['flat']),h/w));g.glDisable(0x0B71);g.glDepthMask(0)
        if o and view.get(o,'strength')>0:
            self.full('fx contact',HEAD+fx.CONTACT,free[0],w,h,first[1],first[2],first[3],a=(view.get(o,'radius'),view.get(o,'strength'),h/w),**place_);g.glEnable(0x0BE2);g.glBlendFunc(0,0x0300);self.full('fx soften',HEAD+fx.SOFTEN,s['flat'],w,h,free[1],free[1],first[3],**place_);g.glDisable(0x0BE2)
        if (clouds or air) and self.air is None:
            t=self.air=g.one('glGenTextures');g.glActiveTexture(0x84C0+5);g.glBindTexture(0x806F,t);d=fx.volume();g.glPixelStorei(0x0CF5,1);g.glTexImage3D(0x806F,0,0x8058,64,64,64,0,0x1908,0x1401,d.ctypes.data)
            for n,v in ((0x2801,0x2601),(0x2800,0x2601),(0x2802,0x2901),(0x2803,0x2901),(0x8072,0x2901)):g.glTexParameteri(0x806F,n,v)
        g.glEnable(0x0BE2);g.glBlendFunc(1,0x0303)
        if clouds or air:g.glActiveTexture(0x84C0+5);g.glBindTexture(0x806F,self.air)
        L=self.lit;sun=next((i for i in range(int(L['amb'][3]+.5)) if L['lp'][i][3]<.5),None);to=-L['ld'][sun][:3] if sun is not None else np.array((.4,.8,.45));shine=L['lc'][sun][:3] if sun is not None else (0,0,0);f=-z
        for v in sorted(clouds,key=lambda v:-float((view.matrix(v)[:3,3]-cam['eye'])@f)):
            q=lambda n:view.get(v,n);M=view.matrix(v)
            if abs(np.linalg.det(M[:3,:3]))<1e-12 or q('opacity')<=0:continue
            box=q('size');r=np.random.default_rng(int(q('seed'))).uniform(0,9,3);move=np.array(q('drift'))*view.t;k=q('detail')*4/min(box)
            self.use('fx cloud',FULL_V,HEAD+fx.CLOUD);self.mirror(scene,view);self.full('fx cloud',HEAD+fx.CLOUD,s['flat'],w,h,first[2],first[2],first[3],a=(28 if draft or self.soft else 72,view.t),inv=np.linalg.inv(M),c0=(*linear(q('color')),q('density')*6/min(box)),c1=linear(q('color2')),box=box,cs=(k,q('opacity'),.62-.5*q('cover'),float(q('form')=='nebula')),cg=(*(r-move*k),q('glow')),sun=tuple(to/max(1e-9,np.linalg.norm(to))),sunc=tuple(shine),amb=L['amb'],sv=5,**place_)
        if air and view.get(air,'density')>0:
            q=lambda n:view.get(air,n);self.bind(6,self.shadow[1]);self.full('fx haze',HEAD+fx.HAZE,s['flat'],w,h,first[2],first[2],first[3],a=(max(8,int(q('steps'))//(2 if draft else 1)),view.t),air=(*linear(q('color')),q('density')),air2=(q('floor'),q('falloff'),q('noise'),q('noise_scale')),air3=(q('reach'),q('forward'),q('light')),sv=5,ts=6,**L,**place_)
        g.glDisable(0x0BE2);g.glDepthMask(1);g.glActiveTexture(0x84C0+5);g.glBindTexture(0x806F,0)
    def mirror(self,scene,view):
        e=scene.settings.get('environment');get=(lambda n:view.get(e,n)) if e else (lambda n:SETTINGS['environment'][n]['default']);a=math.radians(get('turn'));self.set(esky=linear(get('sky')),ehor=linear(get('horizon')),egnd=linear(get('ground')),eset=(get('strength'),get('softbox'),math.cos(a),math.sin(a)))
    def dust(self,scene,view,cam,w,h):
        g=self.gl;first=True;t=view.t
        for v in scene.things:
            if v.kind!='particles':continue
            p=v.props;get=lambda n:view.get(v,n);life=get('life');start=get('start');stop=get('stop');points=p.get('points');form=bool(points)
            if form and not view.on(v) or not form and 'visible' in p and get('visible')<.5 or v.parent is not None and not view.on(v.parent):continue
            if form:lo,n=0,len(points)
            elif p.get('burst'):
                if not start<=t<start+life:continue
                lo,n=0,int(p['burst'])
            else:
                rate=get('rate')
                if rate<=0 or t<start:continue
                until=min(t,stop) if stop is not None else t;lo=max(0,int(math.floor((t-life-start)*rate)));n=int(math.floor((until-start)*rate))+1-lo
                if n<=0:continue
            forces=any(k in p for k in ('colors','attract','vortex','source','brightness_vary'));name='dust+' if forces else 'dust'
            if first!=name:self.use(name,fx.dust(DUST_V) if forces else DUST_V,DUST_F);self.set(V=cam['V'],PJ=cam['P']);first=name
            if forces:self.push(scene,view,v,get)
            src=p.get('source')
            if src is not None:
                a=max(start,t-life);b=max(a+1e-4,min(t,stop) if stop is not None else t);O=np.stack([View(scene,x,view.aspect,view.env['audio']).matrix(src)[:3,3] for x in np.linspace(a,b,32)]) if not still(src) else np.tile(view.matrix(src)[:3,3],(32,1))
            elif v.parent is not None or moves(p.get('position')):
                # Where the source was when each particle left it.
                a=max(start,t-life);b=max(a+1e-4,min(t,stop) if stop is not None else t);ts=np.linspace(a,b,32)
                if form:O=np.tile(view.matrix(v)[:3,3],(32,1))
                elif v.parent is None:
                    with np.errstate(all='ignore'):q=value(p['position'],dict(t=ts,audio=view.env['audio']))
                    O=np.stack([np.broadcast_to(np.asarray(x,float),(32,)) for x in q],1)
                else:O=np.stack([View(scene,x,view.aspect,view.env['audio']).matrix(v)[:3,3] for x in ts])
            else:a,b=start,start+1;O=np.tile(np.array(get('position'),float),(32,1))
            shape=get('shape');blend=get('blend');add=blend=='add' or blend=='auto' and shape in ('glow','spark','star','ring');size=get('size');end=get('end_size') if p.get('end_size') is not None else size if form else 0.;c0=linear(get('color'));c1=linear(get('end_color')) if p.get('end_color') is not None else c0;o=get('opacity')
            kind=dict(glow=0,spark=1,star=2,ring=3,snow=4,petal=5,square=7,smoke=8)[shape];grow=1 if shape!='smoke' or p.get('end_size') is not None else 0
            self.set(t0=(t,start,lo,get('seed')),life=(life,get('vary'),max(1e-6,get('rate')),float(bool(p.get('burst')))),vel=(get('speed'),0 if form else get('trail'),0,get('drag')),dir=(*get('direction'),math.radians(get('spread'))),grav=(*get('gravity'),get('turbulence')),size=(size,end if grow else size*2.5,kind,get('spin')),c0=(*c0,o),c1=(*c1,o),box=(*get('box'),float(bool(p.get('ring')))),form=(float(form),get('gather'),get('scatter'),get('fade')),orig=np.vstack([O,[a,max(1e-4,b-a),0]]),px=(cam['tan'][1]/h*1.1,float(cam['flat']),get('twinkle'),get('glow')),add=(float(add),))
            if form:
                key=('points',scene.uid,v.index);g.glBindVertexArray(self.empty);rows=None
                if key not in self.groups:rows=np.array(points,'f4')
                self.group(key,rows);g.glEnableVertexAttribArray(0);g.glVertexAttribPointer(0,3,0x1406,0,0,None);g.glVertexAttribDivisor(0,1)
            else:g.glBindVertexArray(self.empty);g.glDisableVertexAttribArray(0);g.glVertexAttrib4f(0,0,0,0,1)
            if get('depth'):g.glEnable(0x0B71)
            else:g.glDisable(0x0B71)
            g.glDrawArraysInstanced(4,0,6,n)
        g.glEnable(0x0B71)
    def push(self,scene,view,v,get):
        """Forces, colors and the source of particles that use them."""
        p=v.props;g=self.gl;pal=[linear(c) for c in p.get('colors',())];src=p.get('source');M=np.eye(4);t=None
        if src is not None:
            key=(scene.uid,src.index);M=view.matrix(src).copy()
            if src.kind=='model':M=M@np.diag([src.props.get('fit',1)]*3+[1.])
            M[:3,3]=0;t=self.sources.get(key)
            if t is None:
                q=shapes.points_on(shapes.join([m for _,m,_ in scene.ready[src]]));q=np.ascontiguousarray(np.c_[q,np.ones(len(q))],'f4');t=self.sources[key]=self.plain(1024,1,0x8814,0x1406,data=q)
                while len(self.sources)>16:g.drop('glDeleteTextures',self.sources.popitem(last=False)[1])
        self.bind(0,t or self.white);to=p.get('attract');self.set(tsrc=0,srcM=M,fz=(len(pal),get('brightness_vary'),float(t is not None),get('vortex')),pull=(*(get('attract') if to is not None else (0,0,0)),get('pull') if to is not None else 0.),axis_=get('axis'),**(dict(pal=np.array([(*c,1.) for c in pal]+[(0,0,0,0)]*(6-len(pal)))) if pal else {}))
    def sharp(self,view,f,cam):
        """The distance that is in focus. With a target it follows the object."""
        v=f.props.get('target');return view.get(f,'distance') if v is None else max(.01,float((cam['eye']-view.matrix(v)[:3,3])@cam['axes'][2]) if 'position' in SCHEMA[v.kind] else view.get(f,'distance'))
    def full(self,name,fragment,target,w,h,*textures,**values):
        g=self.gl;g.glBindFramebuffer(0x8D40,target);g.glViewport(0,0,w,h);self.use(name,FULL_V,fragment);self.set(s0=0,s1=1,s2=2,s3=3,**values)
        for i,t in enumerate(textures):self.bind(i,t)
        g.glBindVertexArray(self.empty);g.glDrawArrays(4,0,3)
    def frame(self,scene,t,w,h,target,sound=None,draft=False,free=None):
        """Draw a whole picture into a frame buffer. Rows run from top to bottom, colors are multiplied with alpha."""
        g=self.gl;s=self.stage(w,h);A=w/h;first=s['pair'][0];many=s.get('many');st=scene.settings;view=View(scene,t,A,sound,free);blur=st.get('shutter');n=1 if not blur or draft else int(blur.props.get('samples',6));length=view.get(blur,'angle')/360/scene.fps if blur else 0
        def one(view):
            cam=self.scene(scene,view,w,h,many or first[0])
            if scene.rich:self.resolve(w,h);self.after(scene,view,cam,w,h,draft);return cam
            if many:
                g.glBindFramebuffer(0x8CA8,many);g.glBindFramebuffer(0x8CA9,first[0])
                for i in range(2):g.glReadBuffer(0x8CE0+i);g.glDrawBuffers(2,(U*2)(0x8CE0 if i==0 else 0,0x8CE1 if i else 0));g.glBlitFramebuffer(0,0,w,h,0,0,w,h,0x4000|(0x100 if i==0 else 0),0x2600)
                g.glDrawBuffers(2,(U*2)(0x8CE0,0x8CE1));g.glReadBuffer(0x8CE0)
            return cam
        if n>1 and length>0:
            other=s['pair'][1];g.glBindFramebuffer(0x8D40,other[0]);g.glClearColor(0,0,0,0);g.glClear(0x4000)
            for i in range(n):
                cam=one(View(scene,max(0,t+length*((i+.5)/n-.5)),A,sound,free));g.glEnable(0x0BE2);g.glBlendFunc(1,1);self.full('keep',KEEP,other[0],w,h,first[1],first[2],a=(1/n,));g.glDisable(0x0BE2)
            c0,c1=other[1],other[2];free=None
        else:cam=one(view);c0,c1=first[1],first[2];free=s['pair'][1]
        f=st.get('focus')
        if f and free and view.get(f,'amount')>0:self.full('focus',FOCUS,free[0],w,h,c0,c1,first[3],a=(self.sharp(view,f,cam),view.get(f,'amount'),view.get(f,'range'),.03),b=(cam['near'],cam['far'],float(cam['flat']),h/w));self.full('fill',FILL,first[0],w,h,free[1],free[2],b=(0,0,0,h/w));c0,c1=first[1],first[2]
        b=st.get('bloom');power_=view.get(b,'strength') if b else .35;glow=c1;amount=0.
        if power_>0:
            small=s['small'];a=(w,h,None,c0)
            for i,(x,y,f0,t0,_,_) in enumerate(small):
                if i==0:self.full('down',DOWN,f0,x,y,c0,c1,a=(.5/w,.5/h,view.get(b,'threshold') if b else 1.))
                else:u=small[i-1];self.full('down',DOWN,f0,x,y,u[3],u[3],a=(1/u[0],1/u[1],-1.))
            last=small[-1][3];r=.35+.6*(view.get(b,'radius') if b else .6)
            for i in range(len(small)-2,-1,-1):x,y,_,t0,f1,t1=small[i];self.full('up',UP,f1,x,y,last,t0,a=(.5/small[i+1][0],.5/small[i+1][1],r));last=t1
            glow=last;amount=power_
        e=st.get('exposure');G=(lambda n:view.get(e,n)) if e else (lambda n:SETTINGS['exposure'][n]['default']);bg=st.get('background');v=st.get('vignette');x,y,z=cam['axes'];c=(0,0,0);c2=c;op=0.;kind=0
        if bg:c=tuple(np.clip(view.get(bg,'color'),0,1));c2=tuple(np.clip(view.get(bg,'color2'),0,1)) if bg.props.get('color2') is not None else c;op=view.get(bg,'opacity');kind=('vertical','radial','environment').index(bg.props.get('kind','vertical'))
        g.glBindFramebuffer(0x8D40,target);g.glViewport(0,0,w,h);self.use('final',FULL_V,FINAL);self.mirror(scene,view)
        self.full('final',FINAL,target,w,h,c0,c1,glow,a=(amount,view.get(v,'amount') if v else 0.),b=(kind,),bga=(*c,op),bgb=c2,look=(G('value'),('film','soft','none').index(G('tone')),G('contrast'),G('saturation')),rx=(*x,cam['tan'][0]),ry=(*y,cam['tan'][1]),rz=tuple(-z))
        return cam
building=threading.RLock();built=OrderedDict()
local=threading.local();state=dict(name='',soft=False,reason='')
def on_card(gpu):
    """The renderer inside of a compositor context, made at the first use."""
    if getattr(gpu,'scenes',None) is None:gpu.scenes=Renderer(GL(C.WinDLL('opengl32')));state.update(name=gpu.scenes.gl.name,soft=False)
    return gpu.scenes
def own():
    """The hidden context of this thread."""
    if getattr(local,'own',None) is None:
        from .resources import limits
        want=os.environ.get('HOSHI_GL','');got=None
        for soft in ((True,) if want=='soft' or not limits.gpu else (False,True)):
            try:
                if not soft:
                    from .gpu import prefer
                    prefer(limits.device)
                got=Own(soft);break
            except (RuntimeError,OSError) as exc:state['reason']=str(exc);LOG.warning('3D context: %s',exc)
        if not got:raise RuntimeError('3D scenes need OpenGL 3.3, which is not available on this computer.')
        local.own=got;state.update(name=got.gl.name,soft=got.soft)
    local.own.current();return local.own
def release():
    """Free the hidden context of this thread."""
    got=getattr(local,'own',None)
    if got:local.own=None;got.current();got.draw.close();got.close()
def of_layer(layer,rate,aspect,cancel=None):
    """The worked out scene of a layer."""
    scene=ready(layer['scene'],layer['length']/rate,aspect,rate,cancel)
    a=layer.get('assets') or {};key=(id(scene),repr(sorted((k,v['path']) for k,v in a.items())),json.dumps(layer.get('shaders') or {},sort_keys=True))
    with building:
        got=built.get(key)
        if got and got[0] is scene:built.move_to_end(key);return got[1]
        # Layers with the same text can use other files, so each gets a scene of its own.
        new=copy.copy(scene);new.ready=None;new.shaders=layer.get('shaders') or {};new.rate=rate;new.length=layer['length']/rate;prepare(new,a);built[key]=(scene,new)
        while len(built)>24:built.popitem(last=False)
        return new
def sound_of(layer):
    """Measured loudness that is stored with the layer. Each band is a row of values from 0 to 1."""
    v=layer.get('sound')
    if not v:return None
    rate=v['rate']
    def read(band,t):
        a=np.asarray(v['bands'].get(band,[0.]),float)/255;x=np.asarray(t,float)*rate;r=np.interp(x,np.arange(len(a)),a);return r if r.ndim else float(r)
    return read
def on_target(gpu,layer,t,w,h,rate,draft=False):
    """Draw a layer into a texture of the compositor."""
    r=on_card(gpu);g=r.gl;scene=of_layer(layer,rate,round(w/h,3));out=gpu.target(w,h);old=g.get(0x85B5)
    try:r.frame(scene,t,w,h,out.handle(),sound_of(layer),draft)
    finally:
        g.glBindVertexArray(old);g.glActiveTexture(0x84C0);g.glUseProgram(0);g.glDisable(0x0B71);g.glDisable(0x0BE2);g.glDisable(0x0B44);g.glDepthMask(1);g.glBindBuffer(0x8892,0)
    return out
def picture(scene,t,w,h,sound=None,draft=False,free=None):
    """Draw with a context of its own. Returns a picture with straight alpha."""
    o=own();g=o.gl;k=2 if o.soft and not draft and w*h<=2_600_000 else 1;W,H=w*k,h*k;key=(W,H)
    if getattr(o,'size',None)!=key:
        if getattr(o,'out',None):g.drop('glDeleteFramebuffers',o.out[0]);g.drop('glDeleteTextures',o.out[1])
        t_=o.draw.plain(W,H,0x8058,0x1401);o.out=(o.draw.buffer(t_),t_);o.size=key
    try:
        o.draw.frame(scene,t,W,H,o.out[0],sound,draft,free);g.glBindFramebuffer(0x8D40,o.out[0]);g.glPixelStorei(0x0D05,1);a=np.empty((H,W,4),np.uint8);g.glReadPixels(0,0,W,H,0x1908,0x1401,a.ctypes.data)
    finally:o.rest()
    if k>1:a=a.reshape(h,2,w,2,4).astype('u2').sum((1,3));a=((a+2)//4).astype('u1')
    al=a[...,3:4].astype('f4');rgb=np.where(al>0,a[...,:3]*255./np.maximum(al,1),0);return Image.fromarray(np.concatenate([np.minimum(255,rgb+.5).astype('u1'),a[...,3:4]],2),'RGBA')
