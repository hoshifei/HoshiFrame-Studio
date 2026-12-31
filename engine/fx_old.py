"""The older one-amount effects on the graphics card. Each follows the formula of its processor version in effects.py and visual.py."""
import numpy as np
from PIL import Image
from . import gpu
POINT={'Exposure':0,'Warmth':1,'Cool tone':2,'Monochrome':3,'Tint':4,'Saturation':5,'Invert':6,'Solarize':7,'Gamma':8,'RGB curve':9,'Levels':10,'Vibrance':11,'Shadow lift':12,'Highlight recovery':13,'Color balance':14,'Three-way grade':15,'Vignette':16,'Lens flare':17,'Light sweep':18,'Light leak':19,'Threshold':20}
MOVE={'Mirror':0,'Flip vertical':1,'Wave':2,'Ripple':3,'Twirl':4,'Bulge':5,'Barrel lens':6,'VHS':7,'RGB split':8}
MIX={'Sharpen':0,'Bloom':1,'Glow':2,'Halation':3,'Grain':4}
CARD={*POINT,*MOVE,*MIX}
gpu.SHADERS|={
'fx old point':'''float hold(float v){return floor(clamp(v,0.,1.)*255.+.5)/255.;}
void main(){vec4 s=texture(src,uv);vec3 r=s.rgb,q=r;int m=int(a.x+.5);float k=a.y,f=a.z,g=dot(r,vec3(.299,.587,.114)),l=(r.r+r.g+r.b)/3.;vec2 p=uv*size-.5,x=p/max(vec2(1.),size-1.);
if(m==0)q=r*2.;else if(m==1)q=r*vec3(1.18,1.,.82);else if(m==2)q=r*vec3(.82,1.,1.18);else if(m==3)q=vec3(g);else if(m==4)q=r*vec3(1.1,.75,1.15);
else if(m==5)q=mix(vec3(g),r,2.4);else if(m==6)q=1.-r;else if(m==7)q=mix(r,1.-r,step(vec3(124.5/255.),r));else if(m==8)q=pow(r,vec3(.55));else if(m==9)q=r*r*(3.-2.*r);
else if(m==10)q=(r-34./255.)*255./188.;else if(m==11){float n=max(r.r,max(r.g,r.b))-min(r.r,min(r.g,r.b));q=r+(r-l)*(1.-n)*1.45;}
else if(m==12)q=r+76./255.*pow(1.-l,3.);else if(m==13)q=r-80./255.*l*l*l;else if(m==14)q=r+vec3(22.,-20.,13.)/255.;
else if(m==15)q=r+((1.-l)*(1.-l)*vec3(-8.,9.,40.)+l*l*vec3(30.,13.,-14.)+l*(1.-l)*vec3(18.,-43.,14.))/255.;
else if(m==16){vec2 e=x*2.-1.;q=r*clamp(1.2-.65*dot(e,e),0.,1.);}
else if(m==17){float d=length(x-vec2(.24,.31));q=r+(260.*exp(-d*14.)+70.*exp(-1500.*(d-.19)*(d-.19))+50.*exp(-2000.*(x.y-.31)*(x.y-.31)))/255.*vec3(1.,.8,.46)*k;k=1.;}
else if(m==18){float d=x.x-.32*x.y+.35-mod(f,90.)/60.;q=r+185./255.*exp(-100.*d*d)*vec3(.82,.9,1.)*k;k=1.;}
else if(m==19){q=r+240./255.*exp(-5.*x.x)*(1.+.27*sin(x.y*9.+f*.08))*vec3(1.,.42,.24)*k;k=1.;}
else if(m==20){q=vec3(step(k*255.+.5,floor(g*255.+.5)));k=1.;}
o=vec4(mix(r,clamp(q,0.,1.),k),s.a);}''',
'fx old move':'''vec4 at(vec2 p){return texelFetch(src,ivec2(clamp(floor(p*(size-1.)+.5),vec2(0.),size-1.)),0);}
void main(){int m=int(a.x+.5);float k=a.y,f=a.z;vec2 q=uv*size-.5,p=q/max(vec2(1.),size-1.),e=p-.5;float r=length(e),n;vec4 s=texture(src,uv);
if(m==0){o=texture(src,vec2(1.-uv.x,uv.y));return;}if(m==1){o=texture(src,vec2(uv.x,1.-uv.y));return;}
if(m==8){ivec2 z=ivec2(size),i=ivec2(q+.5);int d=int(a.w+.5);o=vec4(texelFetch(src,ivec2((i.x-d+z.x)%z.x,i.y),0).r,s.g,texelFetch(src,ivec2((i.x+d)%z.x,i.y),0).b,s.a);return;}
if(m==2)p.x+=k*.065*sin(p.y*24.+f*.14);else if(m==3)p+=e*(.045*k*sin(65.*r-f*.25)/(r+.01));
else if(m==4){n=3.*k*max(0.,1.-r*2.);p=.5+vec2(e.x*cos(n)-e.y*sin(n),e.y*cos(n)+e.x*sin(n));}
else if(m==5)p=.5+(1.-.85*k*max(0.,1.-4.*r*r))*e;else if(m==6)p=.5+(1.+1.3*k*r*r)*e;
else p.x+=.018*k*sin(p.y*82.+f*.6);
vec3 c=at(p).rgb;if(m==7&&int(q.y+.5)%3==0)c*=1.-.34*k;o=vec4(c,s.a);}''',
'fx old bright':'void main(){vec3 r=texture(src,uv).rgb;o=vec4(vec3(clamp((dot(r,vec3(.299,.587,.114))-135./255.)*2.2,0.,1.)),1.);}',
'fx old mix':'''void main(){vec4 s=texture(src,uv);vec3 r=s.rgb,h=texture(aux,uv).rgb,q=r;int m=int(a.x+.5);
if(m==0){vec3 d=r-h;q=r+d*2.5*step(vec3(2.5/255.),abs(d));}else if(m==1||m==2)q=1.-(1.-r)*(1.-h);
else if(m==3){float n=clamp(h.r-texture(third,uv).r,0.,1.);q=1.-(1.-r)*(1.-n*vec3(1.,75./255.,28./255.));}
else q=r+texelFetch(aux,ivec2(uv*vec2(320.,180.)),0).rgb-128./255.;
o=vec4(mix(r,clamp(q,0.,1.),a.y),s.a);}'''}
def run(g,t,name,value,c,x,w):
    """The effect as a new texture. The input stays with the caller."""
    size=tw,th=t.width(),t.height();a=value/100;f=x+c['start'];unit=max(1,max(size)/240)
    if name in POINT:return g.run('fx old point',t,size,a=(POINT[name],a,f))
    if name in MOVE:return g.run('fx old move',t,size,a=(MOVE[name],a,f,max(1,round(a*unit*5))))
    bright=None
    if name=='Grain':aux=g.upload(Image.fromarray(np.random.default_rng(f).integers(80,177,(180,320),dtype=np.uint8)).convert('RGB'))
    elif name=='Sharpen':aux=g.blur(t,max(.5,w/800))
    elif name=='Bloom':aux=g.blur(t,w*.008)
    else:bright=g.run('fx old bright',t,size);aux=g.blur(bright,unit*3)
    out=g.run('fx old mix',t,size,aux=aux,third=bright,a=(MIX[name],a));g.give(*[v for v in (aux,bright) if v is not None]);return out
