"""Effects with their own parameters. Each formula exists for the GPU and the CPU.

An effect item without 'params' keeps its older one-amount look. With 'params',
'amount' is the mix with the untouched picture. Pixel sizes refer to a frame
1920 wide, so preview and export agree at every resolution.
"""
import math,re
import numpy as np
from PIL import Image,ImageFilter
from . import gpu

P=lambda label,low,high,default,unit='',about='':dict(label=label,min=low,max=high,default=default,unit=unit,about=about)
COLOR=lambda label,default:dict(label=label,color=True,default=default)
SPEC={
'Gaussian blur':dict(radius=P('Radius',0,200,14,'px'),horizontal=P('Horizontal',0,100,100,'%'),vertical=P('Vertical',0,100,100,'%')),
'Directional blur':dict(length=P('Length',0,600,80,'px'),angle=P('Angle',-180,180,0,'°')),
'Motion blur':dict(shutter=P('Shutter angle',0,720,180,'°','180° looks like a film camera'),samples=P('Samples',2,24,10,'','More samples are smoother and slower')),
'Bloom':dict(threshold=P('Threshold',0,100,60,'%'),radius=P('Radius',0,200,40,'px'),intensity=P('Intensity',0,300,90,'%')),
'Glow':dict(threshold=P('Threshold',0,100,35,'%'),radius=P('Radius',0,200,24,'px'),intensity=P('Intensity',0,300,100,'%'),color=COLOR('Color','#ffffff')),
'Grain':dict(strength=P('Strength',0,100,22,'%'),size=P('Size',1,12,2,'px'),color=P('Color',0,100,0,'%'),speed=P('Speed',0,100,100,'%')),
'Vignette':dict(strength=P('Strength',0,100,60,'%'),size=P('Size',0,100,55,'%'),softness=P('Softness',0,100,60,'%'),roundness=P('Roundness',0,100,40,'%')),
'Chromatic aberration':dict(shift=P('Shift',0,120,10,'px'),radial=P('Radial',0,100,100,'%','0 shifts evenly, 100 grows toward the edges'),angle=P('Angle',-180,180,0,'°')),
'Drop shadow':dict(distance=P('Distance',0,400,24,'px'),angle=P('Angle',-180,180,45,'°'),radius=P('Blur',0,200,24,'px'),opacity=P('Opacity',0,100,60,'%'),color=COLOR('Color','#000000')),
'Color adjust':dict(exposure=P('Exposure',-4,4,0,'stops'),contrast=P('Contrast',-100,100,0),saturation=P('Saturation',-100,100,0),temperature=P('Temperature',-100,100,0),tint=P('Tint',-100,100,0),highlights=P('Highlights',-100,100,0),shadows=P('Shadows',-100,100,0)),
'Light leak':dict(intensity=P('Intensity',0,200,80,'%'),position=P('Position',0,100,0,'%'),size=P('Size',5,200,45,'%'),speed=P('Speed',0,400,100,'%'),color=COLOR('Color','#ff7038')),
}
from . import fx_more
SPEC|=fx_more.spec(P,COLOR)
NEW=('Motion blur','Color adjust',*fx_more.NEW,'Custom shader') # Not in the older one-amount catalog.
LAYER=('Drop shadow','Motion blur') # Work on the placed clip, so they may leave its frame.

def spec_of(e):
    """The parameters of one effect item. A custom shader brings its own."""
    if e['name']!='Custom shader':return SPEC[e['name']]
    from .shaders import read
    return read(e['code']).params
def title_of(e):
    if e['name']!='Custom shader':return e['name']
    from .shaders import read
    return read(e['code']).name
def fresh(e):return {k:v['default'] for k,v in spec_of(e).items()}
def defaults(name):return {k:v['default'] for k,v in SPEC[name].items()}
def item(name,amount=100,**params):
    if name=='Custom shader':
        from .shaders import starter
        return dict(name=name,amount=amount,enabled=True)|starter(name)|(dict(params=params) if params else {})
    return dict(name=name,amount=amount,enabled=True,params=defaults(name)|params)

def valid(spec,v):
    if spec.get('color'):return isinstance(v,str) and bool(re.fullmatch('#[0-9A-Fa-f]{6}',v))
    return type(v) in (int,float) and math.isfinite(v) and spec['min']<=v<=spec['max']

def check(e):
    """Validate the optional parameter part of one effect item."""
    if e['name']=='Custom shader':
        from .shaders import check_item
        if check_item(e).kind not in ('effect','generator'):raise ValueError('This shader is a transition or a material, not an effect.')
        return
    if 'code' in e or 'files' in e:raise ValueError('Only a custom shader has code.')
    params,keys=e.get('params'),e.get('pkeys')
    if params is None:
        if keys is not None:raise ValueError('Parameter keys need parameters.')
        if e['name'] in NEW:raise ValueError(e['name']+' needs params. Defaults: '+str(defaults(e['name'])))
        return
    spec=SPEC.get(e['name'])
    if spec is None:raise ValueError(e['name']+' has no separate parameters.')
    if not isinstance(params,dict) or set(params)-set(spec):raise ValueError(f"{e['name']} parameters are {', '.join(spec)}.")
    for k,v in params.items():
        if not valid(spec[k],v):raise ValueError(f"{e['name']} {spec[k]['label']} "+('must be a color such as #ff7038.' if spec[k].get('color') else f"must be between {spec[k]['min']} and {spec[k]['max']}."))
    if keys is not None:
        if not isinstance(keys,dict):raise ValueError('Invalid parameter keys')
        for k,points in keys.items():
            if k not in spec or spec[k].get('color') or not isinstance(points,dict) or len(points)>1000:raise ValueError('This parameter cannot be animated.')
            if any(not str(f).isdigit() or not valid(spec[k],v) for f,v in points.items()):raise ValueError('Invalid parameter key')

def values(e,frame):
    """Parameters and mix of one item at a source frame."""
    out=fresh(e)|e['params']
    for k,points in e.get('pkeys',{}).items():
        if points:
            pairs=sorted((int(f),v) for f,v in points.items());out[k]=float(np.interp(frame,*zip(*pairs)))
    amount=e['amount']
    if e.get('keys'):
        pairs=sorted((int(f),v) for f,v in e['keys'].items());amount=float(np.interp(frame,*zip(*pairs)))
    return out,amount/100

def rgb(color):return tuple(int(color[i:i+2],16)/255 for i in (1,3,5))

gpu.SHADERS.update({
'blend':'void main(){vec4 s=texture(src,uv);vec4 f=texture(aux,uv);o=mix(s,f,a.x);}',
'screen':'void main(){vec4 s=texture(src,uv);vec3 l=clamp(texture(aux,uv).rgb*a.xyz*a.w,0.,1.);o=vec4(1.-(1.-s.rgb)*(1.-l),s.a);}',
'bright':'void main(){vec4 s=texture(src,uv);o=vec4(s.rgb*clamp((luma(s.rgb)-a.x)/max(.02,1.-a.x),0.,1.)*s.a,1.);}',
'direction':'void main(){vec4 s=vec4(0.);for(int i=0;i<25;i++)s+=texture(src,uv+a.xy*(float(i)/24.-.5));o=s/25.;}',
'vignette':'''void main(){vec4 s=texture(src,uv);vec2 p=(uv-.5)*2.;p.x*=mix(1.,size.x/size.y,a.w);
float e=mix(.25,1.6,a.y);float f=mix(.02,1.,a.z);o=vec4(s.rgb*(1.-a.x*smoothstep(e-f,e+f,length(p))),s.a);}''',
'chroma':'''void main(){vec4 s=texture(src,uv);vec2 k=mix(a.xy,(uv-.5)*2.*a.w,a.z)/size;
o=vec4(texture(src,uv-k).r,s.g,texture(src,uv+k).b,s.a);}''',
'grain':'''uint mixbits(uint v){v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;v^=v>>16;return v;}
float noise(uvec2 p,uint n){return float(mixbits(p.x*1973u+p.y*9277u+n*26699u)>>8)/16777215.-.5;}
void main(){vec4 s=texture(src,uv);uvec2 p=uvec2(floor(uv*size/a.y));uint n=uint(a.w);
float g=noise(p,n);vec3 v=mix(vec3(g),vec3(g,noise(p,n+7919u),noise(p,n+15838u)),a.z);o=vec4(clamp(s.rgb+v*a.x,0.,1.),s.a);}''',
'color':'''void main(){vec4 s=texture(src,uv);vec3 v=s.rgb*a.x*vec3(1.+.25*b.x,1.-.2*b.y,1.-.25*b.x);v=(v-.5)*a.y+.5;
float l=clamp(luma(v),0.,1.);v+=.35*b.w*pow(1.-l,3.)+.35*b.z*l*l*l;v=mix(vec3(luma(v)),v,a.z);o=vec4(clamp(v,0.,1.),s.a);}''',
'leak':'''void main(){vec4 s=texture(src,uv);float x=(uv.x-a.y+.1*sin(uv.y*5.+a.w))/a.z;
vec3 l=clamp(b.rgb*a.x*exp(-x*x)*(1.+.2*sin(uv.y*9.+a.w*1.7)),0.,1.);o=vec4(1.-(1.-s.rgb)*(1.-l),s.a);}''',
# Straight-alpha layer in src. The shadow comes from the blurred alpha in aux.
'shadow':'''void main(){vec4 s=texture(src,uv);vec2 q=uv-a.xy/size;float m=texture(aux,q).a*a.z*step(0.,q.x)*step(0.,q.y)*step(q.x,1.)*step(q.y,1.);
float t=s.a+m*(1.-s.a);o=vec4(t>0.?(s.rgb*s.a+b.rgb*m*(1.-s.a))/t:vec3(0.),t);}''',
'gather':'void main(){vec4 s=texture(src,uv);o=texture(aux,uv)+vec4(s.rgb*s.a,s.a)*a.x;}',
'start':'void main(){vec4 s=texture(src,uv);o=vec4(s.rgb*s.a,s.a)*a.x;}',
'straight':'void main(){vec4 s=texture(src,uv);o=s.a>0.?vec4(s.rgb/s.a,s.a):vec4(0.);}',
})

class Pic:
    """A picture that lives in main memory or on the GPU and moves only when a step needs it."""
    def __init__(self,im,g=None,frame=None):
        self.im=im;self.t=None;self.g=g;self.frame=frame # frame is a decoded RGB frame not yet copied to an image.
        self.size=im.size if im else (frame.width,frame.height) if frame else None
    @classmethod
    def on(cls,t,g):
        self=cls(None,g);self.t=t;self.size=(t.width(),t.height());return self
    def tex(self):
        if self.t is None:self.t=self.g.upload(self.im if self.im is not None else self.frame)
        return self.t
    def pil(self,mode=None):
        if self.im is None:self.im=self.frame.to_image() if self.frame is not None else self.g.read(self.t,mode or 'RGBA')
        return self.im
    def set(self,value):
        """Replace the content. The previous target returns to the pool."""
        if self.t is not None and self.g:self.g.give(self.t)
        self.frame=None
        if isinstance(value,Image.Image):self.im,self.t,self.size=value,None,value.size
        else:self.im,self.t,self.size=None,value,(value.width(),value.height())
        return self
    def cpu(self,fn):return self.set(fn(self.pil()))
    def free(self):
        if self.t is not None and self.g:self.g.give(self.t)
        self.t=None
    def pass_(self,name,**v):return self.set(self.g.run(name,self.tex(),self.size,**v))

def split(im):
    """RGB as float 0-1 and the alpha channel, if any."""
    alpha=im.getchannel('A') if im.mode=='RGBA' else None
    return np.asarray(im.convert('RGB'),np.float32)/255,alpha
def join(v,alpha):
    im=Image.fromarray(np.clip(v*255+.5,0,255).astype(np.uint8))
    if alpha is not None:im.putalpha(alpha)
    return im
def luma(v):return (v@np.array([.299,.587,.114],np.float32))[:,:,None]
def grid(w,h):
    return (np.arange(w,dtype=np.float32)[None,:]+.5)/w,(np.arange(h,dtype=np.float32)[:,None]+.5)/h
def bilinear(v,x,y):
    h,w=v.shape[:2];x=np.clip(x,0,w-1);y=np.clip(y,0,h-1)
    x0=x.astype(int);y0=y.astype(int);x1=np.minimum(x0+1,w-1);y1=np.minimum(y0+1,h-1);fx=x-x0;fy=y-y0
    if v.ndim==3:fx=fx[...,None];fy=fy[...,None]
    return (v[y0,x0]*(1-fx)+v[y0,x1]*fx)*(1-fy)+(v[y1,x0]*(1-fx)+v[y1,x1]*fx)*fy
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def noise(x,y,n):
    with np.errstate(over='ignore'):
        v=np.uint32(1973)*x+np.uint32(9277)*y+np.uint32(n*26699&0xffffffff)
        v^=v>>np.uint32(16);v*=np.uint32(0x7feb352d);v^=v>>np.uint32(15);v*=np.uint32(0x846ca68b);v^=v>>np.uint32(16)
    return (v>>np.uint32(8)).astype(np.float32)/16777215-.5
def soft(im,sx,sy):return im.filter(ImageFilter.GaussianBlur((sx,sy)))

def cpu(im,name,v,u,frame):
    if name in fx_more.MINE:return fx_more.cpu(im,name,v,u,frame)
    w,h=im.size
    if name=='Gaussian blur':return soft(im,v['radius']*u*v['horizontal']/100,v['radius']*u*v['vertical']/100)
    a,alpha=split(im)
    if name=='Directional blur':
        r=math.radians(v['angle']);dx,dy=math.cos(r)*v['length']*u,math.sin(r)*v['length']*u
        px,py=math.ceil(abs(dx)/2)+1,math.ceil(abs(dy)/2)+1
        wide=Image.fromarray(np.pad(np.asarray(im),((py,py),(px,px),(0,0)),mode='edge'));total=np.zeros((h,w,len(im.getbands())),np.float32)
        for i in range(25):
            t=i/24-.5
            total+=np.asarray(wide.transform((w,h),Image.Transform.AFFINE,(1,0,px+dx*t,0,1,py+dy*t),Image.Resampling.BILINEAR),np.float32)
        return Image.fromarray(np.clip(total/25+.5,0,255).astype(np.uint8))
    if name in ('Bloom','Glow'):
        th=v['threshold']/100;light=a*np.clip((luma(a)-th)/max(.02,1-th),0,1)
        if alpha is not None:light=light*(np.asarray(alpha,np.float32)/255)[:,:,None]
        light=np.asarray(soft(join(light,None),v['radius']*u,v['radius']*u),np.float32)/255
        light=np.clip(light*np.array(rgb(v.get('color','#ffffff')),np.float32)*v['intensity']/100,0,1)
        return join(1-(1-a)*(1-light),alpha)
    x,y=grid(w,h)
    if name=='Vignette':
        edge=.25+1.35*v['size']/100;fall=.02+.98*v['softness']/100
        d=np.hypot((x-.5)*2*(1+(w/h-1)*v['roundness']/100),(y-.5)*2)
        return join(a*(1-v['strength']/100*smooth(edge-fall,edge+fall,d))[:,:,None],alpha)
    if name=='Chromatic aberration':
        r=math.radians(v['angle']);s=v['shift']*u;k=v['radial']/100
        dx=np.broadcast_to(math.cos(r)*s*(1-k)+(x-.5)*2*s*k,(h,w));dy=np.broadcast_to(math.sin(r)*s*(1-k)+(y-.5)*2*s*k,(h,w))
        px=np.broadcast_to(np.arange(w,dtype=np.float32),(h,w));py=np.broadcast_to(np.arange(h,dtype=np.float32)[:,None],(h,w))
        return join(np.dstack([bilinear(a[:,:,0],px-dx,py-dy),a[:,:,1],bilinear(a[:,:,2],px+dx,py+dy)]),alpha)
    if name=='Grain':
        size=max(1,v['size']*u);n=int(frame*v['speed']/100)
        gx,gy=np.floor((np.arange(w)+.5)/size).astype(np.uint32)[None,:],np.floor((np.arange(h)+.5)/size).astype(np.uint32)[:,None]
        g=noise(gx,gy,n)[:,:,None];c=v['color']/100
        if c:g=g*(1-c)+c*np.concatenate([g,noise(gx,gy,n+7919)[:,:,None],noise(gx,gy,n+15838)[:,:,None]],2)
        return join(np.clip(a+g*v['strength']/100,0,1),alpha)
    if name=='Color adjust':
        t,ti=v['temperature']/100,v['tint']/100
        a=(a*2**v['exposure']*np.array([1+.25*t,1-.2*ti,1-.25*t],np.float32)-.5)*(1+v['contrast']/100)+.5
        l=np.clip(luma(a),0,1);a=a+.35*v['shadows']/100*(1-l)**3+.35*v['highlights']/100*l**3
        l=luma(a);return join(np.clip(l+(a-l)*(1+v['saturation']/100),0,1),alpha)
    if name=='Light leak':
        ph=frame*v['speed']/100*.08;d=(x-v['position']/100+.1*np.sin(y*5+ph))/(v['size']/100)
        light=(v['intensity']/100*np.exp(-d*d)*(1+.2*np.sin(y*9+ph*1.7)))[:,:,None]*np.array(rgb(v['color']),np.float32)
        return join(1-(1-a)*(1-np.clip(light,0,1)),alpha)
    raise ValueError('Unknown effect '+name)

def run(pic,e,frame,width):
    """Apply one in-frame effect. width is the clip's full width in output pixels."""
    v,mix=values(e,frame);name=e['name'];u=width/1920
    if mix<=0 or name in LAYER:return pic
    if not pic.g:
        im=pic.pil();out=cpu(im,name,v,u,frame)
        return pic.set(out if mix>=1 else Image.blend(im,out.convert(im.mode),mix))
    g=pic.g;w,h=pic.size;t=pic.tex();size=(w,h)
    if name in fx_more.MINE:out=fx_more.card(g,t,name,v,u,frame)
    elif name=='Gaussian blur':out=g.blur(t,v['radius']*u*v['horizontal']/100,v['radius']*u*v['vertical']/100)
    elif name=='Directional blur':
        r=math.radians(v['angle']);out=g.run('direction',t,size,a=(math.cos(r)*v['length']*u/w,math.sin(r)*v['length']*u/h))
    elif name in ('Bloom','Glow'):
        light=g.run('bright',t,size,a=(v['threshold']/100,));halo=g.blur(light,v['radius']*u)
        out=g.run('screen',t,size,aux=halo,a=(*rgb(v.get('color','#ffffff')),v['intensity']/100));g.give(light,halo)
    elif name=='Vignette':out=g.run('vignette',t,size,a=[v[k]/100 for k in ('strength','size','softness','roundness')])
    elif name=='Chromatic aberration':
        r=math.radians(v['angle']);s=v['shift']*u;out=g.run('chroma',t,size,a=(math.cos(r)*s,math.sin(r)*s,v['radial']/100,s))
    elif name=='Grain':out=g.run('grain',t,size,a=(v['strength']/100,max(1,v['size']*u),v['color']/100,int(frame*v['speed']/100)))
    elif name=='Color adjust':
        out=g.run('color',t,size,a=(2**v['exposure'],1+v['contrast']/100,1+v['saturation']/100),b=[v[k]/100 for k in ('temperature','tint','highlights','shadows')])
    elif name=='Light leak':out=g.run('leak',t,size,a=(v['intensity']/100,v['position']/100,v['size']/100,frame*v['speed']/100*.08),b=rgb(v['color']))
    if mix<1:
        mixed=g.run('blend',t,size,aux=out,a=(mix,));g.give(out);out=mixed
    return pic.set(out)

def shadow(layer,e,frame,width):
    """Add a drop shadow under a placed layer."""
    v,mix=values(e,frame);u=width/1920;r=math.radians(v['angle'])
    dx,dy=math.cos(r)*v['distance']*u,math.sin(r)*v['distance']*u;power=v['opacity']/100*mix;s=v['radius']*u
    if layer.g:
        g=layer.g;t=layer.tex();blurred=g.blur(t,s) if s>.05 else None
        out=g.run('shadow',t,layer.size,aux=blurred or t,a=(dx,dy,power),b=rgb(v['color']));g.give(blurred)
        return layer.set(out)
    im=layer.pil().convert('RGBA');w,h=im.size
    matte=im.getchannel('A').filter(ImageFilter.GaussianBlur(s)).transform((w,h),Image.Transform.AFFINE,(1,0,-dx,0,1,-dy),Image.Resampling.BILINEAR)
    base=Image.new('RGBA',(w,h),v['color']);base.putalpha(matte.point(lambda i:i*power));base.alpha_composite(im)
    return layer.set(base)
from .shaders import read as _read
from .shader_library import EXAMPLES as _EXAMPLES
SPEC['Custom shader']=_read(_EXAMPLES['Liquid glass']).params # Of the first text. Every other text brings its own.
