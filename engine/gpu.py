"""OpenGL compositing through Qt. Optional: every caller keeps a CPU path.

prepare() runs once on the GUI thread. Each rendering thread then gets its own
context. Pixels stay straight-alpha RGB in display space, like the CPU path.
"""
import ctypes,os,sys,threading,time
import numpy as np
from PIL import Image
from .log import LOG

RGBA,UBYTE,TEX2D,RGBA8,RGBA16F=0x1908,0x1401,0x0DE1,0x8058,0x881A
spare=[];lock=threading.Lock();local=threading.local()
enabled=True
state=dict(ready=False,name='',reason='Not started',prefer='')

def prefer(choice='Auto'):
    """Ask for the fast graphics processor of a laptop with two. Works for this process only and
    only before the first OpenGL context. The renderer name shows what Windows really gave us."""
    if state['prefer'] or sys.platform!='win32':return
    state['prefer']=choice
    if choice!='Power saving':
        # Loading NVIDIA's public library selects its processor. It is absent on other computers.
        try:ctypes.WinDLL('nvapi64.dll')
        except OSError:pass

VERTEX='''#version 330 core
out vec2 uv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0.,1.);}'''
HEAD='''#version 330 core
in vec2 uv;out vec4 o;uniform sampler2D src;uniform sampler2D aux;uniform sampler2D third;uniform vec2 size;
uniform vec4 a;uniform vec4 b;uniform vec4 c;uniform vec4 d;
float luma(vec3 v){return dot(v,vec3(.299,.587,.114));}
'''
VERTICES={};HEADS={}
CUBIC='''vec4 cubic(sampler2D t,vec2 q,vec2 n){vec2 p=q-.5;vec2 i=floor(p);vec2 f=p-i;
vec2 w0=f*(-.5+f*(1.-.5*f)),w1=1.+f*f*(-2.5+1.5*f),w2=f*(.5+f*(2.-1.5*f)),w3=f*f*(-.5+.5*f);vec2 w=w1+w2;
vec2 x0=(i-.5)/n,x1=(i+.5+w2/w)/n,x3=(i+2.5)/n;
vec4 r=texture(t,vec2(x0.x,x0.y))*w0.x*w0.y+texture(t,vec2(x1.x,x0.y))*w.x*w0.y+texture(t,vec2(x3.x,x0.y))*w3.x*w0.y
+texture(t,vec2(x0.x,x1.y))*w0.x*w.y+texture(t,vec2(x1.x,x1.y))*w.x*w.y+texture(t,vec2(x3.x,x1.y))*w3.x*w.y
+texture(t,vec2(x0.x,x3.y))*w0.x*w3.y+texture(t,vec2(x1.x,x3.y))*w.x*w3.y+texture(t,vec2(x3.x,x3.y))*w3.x*w3.y;return clamp(r,0.,1.);}
'''
# Row 0 of every texture is the top of the picture, so uv matches image coordinates.
SHADERS={
'copy':'void main(){o=texture(src,uv);}',
'shift':'''void main(){float t=a.x;int m=int(a.y+.5);vec4 s=texture(src,uv),l=texture(aux,uv);
if(m==5||m==6){float x=1.-b.x;if(uv.x>=x)o=texture(aux,vec2(uv.x-x,uv.y));else o=m==5?texture(src,vec2(uv.x+b.x,uv.y)):s;return;}
if(m==1)o=vec4(min(vec3(1.),s.rgb*sqrt(1.-t)+l.rgb*sqrt(t)),1.);
else if(m==2)o=vec4(sqrt((1.-t)*s.rgb*s.rgb+t*l.rgb*l.rgb),1.);
else if(m==3)o=vec4(mix(t<.5?s.rgb:l.rgb,vec3(a.w),1.-abs(2.*t-1.)),1.);
else o=vec4(mix(mix(s.rgb,l.rgb,t),vec3(1.),m==4?a.z*a.z*a.z*a.z:0.),1.);}''',
'flat':'void main(){o=a;}',
# Transitions that move or wipe. a=time, kind, soft edge, mirrored. b.x=vertical, with x and y swapped. Same formulas as transitions.combine.
'travel':'''float T,P;vec2 Z;vec4 S(sampler2D s,vec2 q){if(q.x<0.||q.y<0.||q.x>1.||q.y>1.)return vec4(0.,0.,0.,1.);if(a.w>.5)q.x=1.-q.x;return texture(s,b.x>.5?q.yx:q);}
vec4 E(sampler2D s,vec2 q){vec2 n=Z;q=(floor(clamp(q,vec2(0.),vec2(.999999))*n)+.5)/n;return S(s,q);}
vec4 M(vec2 q){return mix(S(src,q),S(aux,q),T);}
vec4 push(vec2 q,bool stay){float x=floor(T*Z.x+.5)/Z.x;return q.x>=1.-x?S(aux,vec2(q.x-1.+x,q.y)):S(src,stay?q:vec2(q.x+x,q.y));}
vec4 many(sampler2D s,vec2 q,float k,float v){vec4 r=vec4(0.);int n=1+int(floor(8.*v+.5));for(int i=0;i<n;i++)r+=S(s,.5+(q-.5)*k*(1.-.09*v*float(i)/float(n)));return r/float(n);}
void main(){T=a.x;P=4.*T*(1.-T);int m=int(a.y+.5);vec2 q=b.x>.5?uv.yx:uv;Z=b.x>.5?size.yx:size;if(a.w>.5)q.x=1.-q.x;vec2 e=q-.5;float D=0.;
if(m==1){o=push(q,false);return;}if(m==2){o=push(q,true);return;}
if(m==3){vec4 r=vec4(0.);for(int i=-5;i<=5;i++)r+=push(vec2(fract(q.x-floor(float(i)*P*Z.x*.018+.5)/Z.x),q.y),false);o=r/11.;return;}
if(m==4){float g=T*.5;o=q.x<.5-g?S(src,vec2(q.x+g,q.y)):q.x>=.5+g?S(src,vec2(q.x-g,q.y)):S(aux,q);return;}
if(m==5){o=mix(S(src,.5+e*(1.-.65*T)),S(aux,.5+e*(1.+.7*(1.-T))),T);return;}
if(m==6){float z=T*T*T*(T*(6.*T-15.)+10.),v=30.*T*T*(1.-T)*(1.-T)/1.875;if(T<=.38)o=many(src,q,1./(1.+1.6*z),v);else if(T>=.62)o=many(aux,q,1./(1.+1.2*(1.-z)),v);
else o=mix(many(src,q,1./(1.+1.6*z),v),many(aux,q,1./(1.+1.2*(1.-z)),v),(T-.38)/.24);return;}
if(m==7){float r=6.2831853*T;vec2 v=e*Z;v=vec2(cos(r)*v.x-sin(r)*v.y,sin(r)*v.x+cos(r)*v.y)/Z+.5;if(v.x<0.||v.y<0.||v.x>1.||v.y>1.){o=vec4(0.,0.,0.,1.);return;}o=M(.5+(v-.5)*(1.-.34*P));return;}
if(m==8){float h=3.14159265*(T<.5?T:T-1.),C=max(.0001,cos(h)),N=sin(h)*.35,x=e.x*2.,u=x/max(.0001,C+x*N);if(abs(u)>1.){o=vec4(0.,0.,0.,1.);return;}vec2 v=vec2((u+1.)*.5,e.y*(1.-u*N)+.5);o=T<.5?S(src,v):S(aux,v);return;}
if(m==9){vec2 v=vec2(q.x+P*.15*sin(floor(q.y*21.)*42.+floor(T*10.+.5)),q.y);o=mix(E(src,v),E(aux,v),T);return;}
if(m==10){vec2 v=vec2(q.x+P*.07*sin(q.y*14.+T*12.),q.y+P*.058*sin(q.x*18.-T*15.));o=mix(E(src,v),E(aux,v),T);return;}
if(m==11){vec2 v=vec2(q.x+P*(fract(q.x*13.)-.5)*.18,q.y+P*.03*cos(q.x*83.));o=mix(E(src,v),E(aux,v),T);return;}
if(m==12)D=q.x;else if(m==13)D=length(q)/1.415;else if(m==14)D=mod(atan(e.x,-e.y),6.2831853)/6.2831853;else if(m==15)D=length(e)*1.414;else if(m==16)D=abs(e.x)+abs(e.y);
else if(m==17)D=(mod(floor(q.x*10.)+floor(q.y*8.),2.)+fract(q.x*10.))*.5;else if(m==18)D=fract(q.y*12.);else D=(q.x+q.y+.14*sin(q.y*18.+q.x*16.)+.14)/2.28;
o=mix(S(src,q),S(aux,q),clamp(.5+(T-D)/a.z,0.,1.));}''',
'cut':'void main(){o=texelFetch(src,ivec2(gl_FragCoord.xy)+ivec2(a.xy),0);}',
'scale':CUBIC+'void main(){vec2 n=vec2(textureSize(src,0));o=vec4(cubic(src,uv*n,n).rgb,1.);}',
# Decoded video samples. a=matrix weights, b=offset and gains of brightness and color, c.x=1 for separate color planes
'video':'''void main(){float y=(texture(src,uv).r-b.x)*b.y;vec2 q=uv+vec2(.25/vec2(textureSize(aux,0)).x,0.);
vec2 k=((c.x>.5?vec2(texture(aux,q).r,texture(third,q).r):texture(aux,q).rg)-128./255.)*b.z;
float r=y+2.*(1.-a.x)*k.y,l=y+2.*(1.-a.z)*k.x;o=vec4(clamp(vec3(r,(y-a.x*r-a.z*l)/a.y,l),0.,1.),1.);}''',
# Layers use premultiplied color. a.xy=left,top of the picture inside the larger target
'pad':'void main(){vec2 q=(uv*size-a.xy)/vec2(textureSize(src,0));vec4 s=texture(src,q);float m=step(0.,q.x)*step(0.,q.y)*step(q.x,1.)*step(q.y,1.);o=vec4(s.rgb*s.a,s.a)*m;}',
'halo':'void main(){vec4 s=texture(src,uv);float m=min(1.,texture(aux,uv-a.xy/size).a*a.z)*(1.-s.a);o=s+vec4(b.rgb*m,m);}',
'plus':'void main(){vec4 s=texture(src,uv);o=vec4(s.rgb*s.a,s.a);}',
# a,b,c=rows of the map from output pixels to layer pixels, d=opacity
'lay':CUBIC+'''void main(){vec3 p=vec3(uv*size,1.);float w=dot(c.xyz,p);if(w<=0.){o=vec4(0.);return;}
vec2 n=vec2(textureSize(src,0));vec2 q=vec2(dot(a.xyz,p),dot(b.xyz,p))/w;
vec2 g=max(vec2(1e-4),vec2(length(vec2(dFdx(q.x),dFdy(q.x))),length(vec2(dFdx(q.y),dFdy(q.y)))));
vec2 e=min(q,n-q)/g+.5;float m=clamp(e.x,0.,1.)*clamp(e.y,0.,1.);if(m<=0.){o=vec4(0.);return;}
o=cubic(src,q,n)*m*d.x;}''',
# Four brightness samples, or two color pairs, per output pixel. a=matrix weights, b.x=height
'nv12':'''vec3 at(int x,int y){ivec2 n=textureSize(src,0)-1;return clamp(texelFetch(src,min(ivec2(x,y),n),0).rgb,0.,1.);}
float Y(vec3 v){return (16.+219.*dot(v,a.xyz))/255.;}
vec2 C(int x,int y){vec3 v=.25*(at(x,y)+at(x+1,y)+at(x,y+1)+at(x+1,y+1));float l=dot(v,a.xyz);
return vec2(128.+112.*(v.b-l)/(1.-a.z),128.+112.*(v.r-l)/(1.-a.x))/255.;}
void main(){ivec2 p=ivec2(gl_FragCoord.xy);int h=int(b.x);
if(p.y<h){int x=p.x*4;o=vec4(Y(at(x,p.y)),Y(at(x+1,p.y)),Y(at(x+2,p.y)),Y(at(x+3,p.y)));}
else{int x=p.x*4,y=(p.y-h)*2;o=vec4(C(x,y),C(x+2,y));}}''',
'over':'void main(){vec4 s=texture(src,uv);vec4 k=texture(aux,uv);o=vec4(mix(k.rgb,s.rgb,s.a),max(k.a,s.a));}',
# a=origin x,y and cos,sin; b=anchor x,y and pixel scale x,y; c=crop box in uv; d=opacity
'place':'''void main(){vec2 p=uv*size-a.xy;vec2 q=vec2(a.z*p.x+a.w*p.y,-a.w*p.x+a.z*p.y);
vec2 t=q/b.zw+b.xy;vec2 e=min((t-c.xy)*b.zw,(c.zw-t)*b.zw);float m=clamp(min(e.x,e.y)+.5,0.,1.);
vec2 h=.5/vec2(textureSize(src,0));vec4 s=texture(src,clamp(t,c.xy+h,c.zw-h));o=vec4(s.rgb,s.a*m*d.x);}''',
'adjust':'void main(){vec4 s=texture(src,uv);vec3 v=clamp(s.rgb*a.x,0.,1.);v=clamp(mix(vec3(a.w),v,a.y),0.,1.);v=clamp(mix(vec3(luma(v)),v,a.z),0.,1.);o=vec4(v,s.a);}',
'half':'''void main(){vec2 h=.5/vec2(textureSize(src,0));o=.25*(texture(src,uv+h)+texture(src,uv-h)+texture(src,uv+vec2(h.x,-h.y))+texture(src,uv+vec2(-h.x,h.y)));}''',
# a.xy=step in uv, a.z=sigma in steps
'gauss':'''void main(){vec4 s=texture(src,uv);float w=1.;for(int i=1;i<=15;i++){float g=exp(-.5*float(i*i)/(a.z*a.z));if(g<.002)break;
s+=g*(texture(src,uv+a.xy*float(i))+texture(src,uv-a.xy*float(i)));w+=2.*g;}o=s/w;}''',
}

def prepare(count=4):
    """Create offscreen surfaces. Returns True when this Qt platform can render."""
    global fmt
    from .resources import limits
    prefer(limits.device)
    from PySide6.QtGui import QGuiApplication,QOffscreenSurface,QSurfaceFormat
    if state['ready']:return True
    app=QGuiApplication.instance()
    if not app or app.platformName() in ('offscreen','minimal'):
        state['reason']='No graphics platform';return False
    fmt=QSurfaceFormat();fmt.setVersion(3,3);fmt.setProfile(QSurfaceFormat.CoreProfile)
    for _ in range(count):
        s=QOffscreenSurface();s.setFormat(fmt);s.create()
        if s.isValid():spare.append(s)
    state.update(ready=bool(spare),reason='' if spare else 'No offscreen surface')
    return state['ready']

def current():
    """The compositor of this thread, or None."""
    if not enabled or not state['ready']:return None
    if not hasattr(local,'gpu'):
        local.gpu=None
        with lock:surface=spare.pop() if spare else None
        if surface is None:return None
        try:local.gpu=Gpu(surface);state['name']=local.gpu.name
        except Exception as exc:
            LOG.warning('GPU compositing unavailable: %s',exc);state['reason']=str(exc)
            with lock:spare.append(surface)
    return local.gpu

def release():
    """Free this thread's context. Call from the thread that used it."""
    gpu=getattr(local,'gpu',None)
    if hasattr(local,'gpu'):del local.gpu
    if gpu:
        gpu.close()
        with lock:spare.append(gpu.surface)

def fail(exc):
    """Use the CPU for the rest of the session after a driver error."""
    LOG.warning('GPU compositing stopped: %s',exc)
    state.update(ready=False,reason=str(exc))
    local.gpu=None

class Gpu:
    def __init__(self,surface):
        from PySide6.QtGui import QOpenGLContext
        from PySide6.QtOpenGL import QOpenGLVertexArrayObject
        self.surface=surface
        self.ctx=QOpenGLContext();self.ctx.setFormat(fmt)
        if not self.ctx.create() or not self.ctx.makeCurrent(surface):raise RuntimeError('No OpenGL 3.3 context')
        self.f=self.ctx.functions()
        self.name=str(self.f.glGetString(0x1F01))
        if any(k in self.name for k in ('GDI Generic','llvmpipe','Basic Render')):raise RuntimeError('Only software OpenGL is available')
        self.vao=QOpenGLVertexArrayObject();self.vao.create();self.vao.bind()
        self.programs={};self.free={};self.textures={};self.spots={};self.raw=raw_functions();self.buffers=[];self.planes={};self.scenes=None
        self.f.glDisable(0x0BE2);self.f.glPixelStorei(0x0CF5,1);self.f.glPixelStorei(0x0D05,1)
    def close(self):
        self.ctx.makeCurrent(self.surface)
        if self.scenes:self.scenes.close();self.scenes=None
        for b in self.buffers:self.raw.glDeleteBuffers(1,ctypes.byref(ctypes.c_uint(b)))
        self.buffers.clear();self.planes.clear();self.free.clear();self.textures.clear();self.programs.clear();self.vao.destroy();self.ctx.doneCurrent()
    # Targets are pooled by size, because animated clips request the same sizes again.
    def target(self,w,h,kind=RGBA16F):
        from PySide6.QtOpenGL import QOpenGLFramebufferObject,QOpenGLFramebufferObjectFormat
        pool=self.free.get((w,h,kind))
        if pool:return pool.pop()
        self.free={k:v for k,v in self.free.items() if v}
        if sum(map(len,self.free.values()))>24:
            for key in list(self.free)[:len(self.free)//2]:del self.free[key]
        form=QOpenGLFramebufferObjectFormat();form.setInternalTextureFormat(kind)
        fbo=QOpenGLFramebufferObject(w,h,form)
        if not fbo.isValid():raise RuntimeError('Out of graphics memory')
        self.f.glBindTexture(TEX2D,fbo.texture())
        for name,value in ((0x2801,0x2601),(0x2800,0x2601),(0x2802,0x812F),(0x2803,0x812F)):self.f.glTexParameteri(TEX2D,name,value)
        fbo.kind=kind
        return fbo
    def give(self,*items):
        for t in items:
            if t is not None and hasattr(t,'kind'):self.free.setdefault((t.width(),t.height(),t.kind),[]).append(t)
        # Keep at most about 256 MB of idle targets. The oldest sizes go first.
        total=sum(w*h*(8 if kind==RGBA16F else 4)*len(v) for (w,h,kind),v in self.free.items() if v)
        from .resources import limits
        while total>limits.vram<<19:
            key=next(k for k,v in self.free.items() if v);self.free[key].pop();total-=key[0]*key[1]*(8 if key[2]==RGBA16F else 4)
            if not self.free[key]:del self.free[key]
    def floats(self,v):
        """A small table of vectors for shaders."""
        from PySide6.QtOpenGL import QOpenGLTexture
        t=QOpenGLTexture(QOpenGLTexture.Target2D);t.setFormat(QOpenGLTexture.RGB32F);t.setSize(len(v),1);t.setMipLevels(1);t.allocateStorage()
        t.setMinMagFilters(QOpenGLTexture.Nearest,QOpenGLTexture.Nearest)
        self.f.glBindTexture(TEX2D,t.textureId());self.f.glTexSubImage2D(TEX2D,0,0,0,len(v),1,0x1907,0x1406,v.astype('f').tobytes());return Uploaded(t,len(v),1)
    def plane(self,slot,data,line,w,h,pair=False):
        """Copy one plane of a decoded frame into a texture that is reused for the next frame."""
        from PySide6.QtOpenGL import QOpenGLTexture
        old=self.planes.get(slot)
        if not old or (old.w,old.h,old.pair)!=(w,h,pair):
            t=QOpenGLTexture(QOpenGLTexture.Target2D);t.setFormat(QOpenGLTexture.RG8_UNorm if pair else QOpenGLTexture.R8_UNorm);t.setSize(w,h);t.setMipLevels(1);t.allocateStorage()
            t.setMinMagFilters(QOpenGLTexture.Linear,QOpenGLTexture.Linear);t.setWrapMode(QOpenGLTexture.ClampToEdge);old=self.planes[slot]=Uploaded(t,w,h);old.pair=pair
        self.f.glBindTexture(TEX2D,old.texture());self.f.glPixelStorei(0x0CF2,line//2 if pair else line)
        self.raw.glTexSubImage2D(TEX2D,0,0,0,w,h,0x8227 if pair else 0x1903,UBYTE,data);self.f.glPixelStorei(0x0CF2,0);return old
    def video(self,frame,w,h,weights):
        """Upload a decoded frame as it is and convert it here. None when the format is unusual."""
        name=frame.format.name
        if not self.raw or name not in ('yuv420p','yuvj420p','nv12') or frame.width%2 or frame.height%2:return None
        fw,fh=frame.width,frame.height;full=name=='yuvj420p' or int(frame.color_range)==2;q=frame.planes;separate=name!='nv12'
        y=self.plane('y',q[0].buffer_ptr,q[0].line_size,fw,fh);u=self.plane('u',q[1].buffer_ptr,q[1].line_size,fw//2,fh//2,not separate)
        v=self.plane('v',q[2].buffer_ptr,q[2].line_size,fw//2,fh//2) if separate else None
        t=self.run('video',y,(fw,fh),RGBA8,aux=u,third=v,a=weights,b=(0,1,1) if full else (16/255,255/219,255/224),c=(separate,))
        while t.width()>=2*w and t.height()>=2*h:t=self.chain('half',t,((t.width()+1)//2,(t.height()+1)//2))
        return t if (t.width(),t.height())==(w,h) else self.chain('scale',t,(w,h))
    def upload(self,im):
        from PySide6.QtOpenGL import QOpenGLTexture
        raw=not isinstance(im,Image.Image)
        if raw:w,h=im.width,im.height
        else:
            if im.mode not in ('RGB','RGBA'):im=im.convert('RGB')
            w,h=im.size
        t=QOpenGLTexture(QOpenGLTexture.Target2D)
        t.setFormat(QOpenGLTexture.RGBA8_UNorm);t.setSize(w,h);t.setMipLevels(1);t.allocateStorage()
        t.setMinMagFilters(QOpenGLTexture.Linear,QOpenGLTexture.Linear);t.setWrapMode(QOpenGLTexture.ClampToEdge)
        plane=im.planes[0] if raw else None
        if raw:
            # Decoded frames go straight to the driver. Rows may be padded.
            self.f.glPixelStorei(0x0CF2,plane.line_size//3) if plane.line_size%3==0 else None
        if raw and plane.line_size%3==0:data=bytes(plane)
        elif raw:data=np.ascontiguousarray(np.frombuffer(plane,np.uint8).reshape(-1,plane.line_size)[:h,:w*3]).tobytes()
        else:data=im.tobytes()
        self.f.glBindTexture(TEX2D,t.textureId())
        self.f.glTexSubImage2D(TEX2D,0,0,0,w,h,0x1907 if raw or im.mode=='RGB' else RGBA,UBYTE,data)
        self.f.glPixelStorei(0x0CF2,0)
        return Uploaded(t,w,h)
    def program(self,name):
        if name not in self.programs:
            from PySide6.QtOpenGL import QOpenGLShaderProgram,QOpenGLShader
            p=QOpenGLShaderProgram()
            code=SHADERS[name]
            if not p.addShaderFromSourceCode(QOpenGLShader.Vertex,VERTICES.get(name,VERTEX)) or not p.addShaderFromSourceCode(QOpenGLShader.Fragment,HEADS.get(name,HEAD)+code) or not p.link():
                raise RuntimeError(name+' shader: '+p.log())
            self.programs[name]=p
        return self.programs[name]
    def run(self,name,src,size,kind=RGBA16F,aux=None,third=None,onto=None,vertices=3,more=None,**values):
        """Draw one full pass and return its new target. Inputs stay owned by the caller.
        With onto, premultiplied output is blended over that existing target."""
        from PySide6.QtGui import QVector2D,QVector4D
        out=onto or self.target(*size,kind)
        out.bind();self.f.glViewport(0,0,*size)
        p=self.program(name);p.bind()
        for unit,(label,tex) in enumerate((('src',src),('aux',aux),('third',third),*(more or {}).items())):
            if tex is None:continue
            self.f.glActiveTexture(0x84C0+unit);self.f.glBindTexture(TEX2D,tex.texture());p.setUniformValue1i(label,unit)
        p.setUniformValue('size',QVector2D(*size))
        for key,v in values.items():p.setUniformValue(key,QVector4D(*(list(map(float,v))+[0]*4)[:4]))
        if onto:self.f.glEnable(0x0BE2);self.f.glBlendFunc(1,0x0303)
        self.f.glDrawArrays(4,0,vertices)
        if onto:self.f.glDisable(0x0BE2)
        return out
    def chain(self,name,t,size=None,**values):
        """Like run(), and gives the input back to the pool."""
        out=self.run(name,t,size or (t.width(),t.height()),**values);self.give(t);return out
    def blur(self,src,sx,sy=None):
        """Gaussian blur with sigma in pixels. Wide blurs work on reduced copies."""
        sy=sx if sy is None else sy
        t=src;w,h=src.width(),src.height();fx=fy=1
        def step(name,size,**v):
            nonlocal t
            out=self.run(name,t,size,**v)
            if t is not src:self.give(t)
            t=out
        while (sx/fx>5 or sy/fy>5) and min(t.width(),t.height())>4:
            nw=max(1,t.width()//2) if sx/fx>5 else t.width();nh=max(1,t.height()//2) if sy/fy>5 else t.height()
            step('half',(nw,nh));fx=w/nw;fy=h/nh
        if sx>.05:step('gauss',(t.width(),t.height()),a=(1/t.width(),0,max(.05,(max(0,sx*sx-(fx*fx-1)/12))**.5/fx)))
        if sy>.05:step('gauss',(t.width(),t.height()),a=(0,1/t.height(),max(.05,(max(0,sy*sy-(fy*fy-1)/12))**.5/fy)))
        if (t.width(),t.height())!=(w,h):step('copy',(w,h))
        return t if t is not src else self.run('copy',src,(w,h))
    def nv12(self,t,hd):
        """Convert to video samples on the GPU and start the copy to memory. finish() returns them."""
        w,h=t.width(),t.height();size=((w+3)//4,h+(h+1)//2)
        out=self.run('nv12',t,size,RGBA8,a=(.2126,.7152,.0722) if hd else (.299,.587,.114),b=(h,))
        out.bind();count=size[0]*size[1]*4;r=self.raw
        if not r:
            data=bytearray(count);self.f.glReadPixels(0,0,*size,RGBA,UBYTE,data);self.give(out);return (None,data,w,h)
        if self.buffers:b=self.buffers.pop()
        else:
            n=ctypes.c_uint();r.glGenBuffers(1,ctypes.byref(n));b=n.value
        r.glBindBuffer(0x88EB,b);r.glBufferData(0x88EB,count,None,0x88E1)
        r.glReadPixels(0,0,*size,RGBA,UBYTE,None);r.glBindBuffer(0x88EB,0);self.f.glFlush();self.give(out)
        return (b,count,w,h)
    def finish(self,item):
        """Wait for one started copy. Returns a video frame."""
        import av
        b,data,w,h=item;r=self.raw
        if b is not None:
            r.glBindBuffer(0x88EB,b);at=r.glMapBufferRange(0x88EB,0,data,1)
            if not at:raise RuntimeError('OpenGL could not return a frame')
            data=(ctypes.c_ubyte*data).from_address(at)
        try:
            v=np.frombuffer(data,np.uint8).reshape(h+(h+1)//2,-1);frame=av.VideoFrame(w,h,'nv12')
            for plane,rows,n in ((frame.planes[0],v[:h],w),(frame.planes[1],v[h:],(w+1)//2*2)):
                np.frombuffer(plane,np.uint8).reshape(-1,plane.line_size)[:len(rows),:n]=rows[:,:n]
        finally:
            if b is not None:r.glUnmapBuffer(0x88EB);r.glBindBuffer(0x88EB,0);self.buffers.append(b)
        if self.f.glGetError():raise RuntimeError('OpenGL error while reading a frame')
        return frame
    def read(self,t,mode='RGB'):
        w,h=t.width(),t.height()
        final=t if getattr(t,'kind',None)==RGBA8 else self.run('copy',t,(w,h),RGBA8)
        final.bind()
        n=3 if mode=='RGB' else 4
        data=bytearray(w*h*n)
        self.f.glReadPixels(0,0,w,h,0x1907 if n==3 else RGBA,UBYTE,data)
        if self.f.glGetError():raise RuntimeError('OpenGL error while reading a frame')
        if final is not t:self.give(final)
        return Image.frombytes('RGB' if n==3 else 'RGBA',(w,h),data)

class Raw:pass
def raw_functions():
    """Buffer calls that Qt does not wrap. Without them frames are read directly."""
    if sys.platform!='win32':return None
    try:
        dll=ctypes.WinDLL('opengl32');dll.wglGetProcAddress.restype=ctypes.c_void_p;dll.wglGetProcAddress.argtypes=[ctypes.c_char_p]
        P,I,U,S=ctypes.c_void_p,ctypes.c_int,ctypes.c_uint,ctypes.c_ssize_t;r=Raw()
        for name,back,args in (('glGenBuffers',None,(I,P)),('glDeleteBuffers',None,(I,P)),('glBindBuffer',None,(U,U)),('glBufferData',None,(U,S,P,U)),('glMapBufferRange',P,(U,S,S,U)),('glUnmapBuffer',ctypes.c_ubyte,(U,))):
            at=dll.wglGetProcAddress(name.encode())
            if not at:return None
            setattr(r,name,ctypes.WINFUNCTYPE(back,*args)(at))
        r.glReadPixels=ctypes.WINFUNCTYPE(None,I,I,I,I,U,U,P)(('glReadPixels',dll));r.glTexSubImage2D=ctypes.WINFUNCTYPE(None,U,I,I,I,I,I,U,U,P)(('glTexSubImage2D',dll));return r
    except (OSError,AttributeError):return None

class Uploaded:
    def __init__(self,t,w,h):self.t=t;self.w=w;self.h=h
    def texture(self):return self.t.textureId()
    def width(self):return self.w
    def height(self):return self.h
