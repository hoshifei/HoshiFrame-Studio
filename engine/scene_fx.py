"""Richer 3D: glass, clear coat, mirrors, several soft shadows, land, clouds, haze and contact shadows.

Only scenes that ask for one of these use the shaders below, so all older scenes keep their exact picture and speed.
These are approximations made for speed, not ray tracing. Glass bends the picture that lies behind it. A mirror draws the
scene a second time from the other side of one flat surface. Other reflections show the environment, not other objects."""
import math,re
from functools import lru_cache
import numpy as np
from .scene_language import SETTINGS,moves
from .scene_glsl import ENV,MAIN_F

MAPS=('roughness_map','metallic_map','occlusion_map','emission_map')
ASKS=dict(glass=0,coat=0,fuzz=0,mirror=0)
def wanted(scene):
    """True when a scene uses anything of this file."""
    if any(k in scene.settings for k in ('shadows','occlusion','haze')):return True
    for v in scene.things:
        p=v.props
        if v.kind in ('land','cloud') or p.get('extras') or p.get('shader') or any(k in p and p[k]!=0 for k in ASKS) or any(p.get(k) for k in MAPS[:3]) or 'texture_scale' in p:return True
    return False

def swap(s,*pairs):
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f'Shader anchor used {s.count(a)} times: {a[:50]}')
        s=s.replace(a,b)
    return s
DECLARE='''float grit=0.;uniform vec4 ex0,ex1,ex2,ex3,clip,scr,ss,lset;uniform mat4 VP;uniform mat4 SL[4];uniform vec4 sb[4],sn[4],lcol[5];uniform sampler2D tr,tk,ta,tmir,tbeh,tdep;
float metallic,roughness,height;vec3 emission;
'''
SHADOW='''float grain(){return fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));}
float away(float z,int k){return sn[k].z>.5?sn[k].x*sn[k].y/max(1e-5,sn[k].y-z*(sn[k].y-sn[k].x)):z*sn[k].w;}
float shadow(int k,vec3 n){vec4 q=SL[k]*vec4(wp+n*sb[k].z,1.);if(q.w<=0.)return 1.;vec3 p=q.xyz/q.w*.5+.5;if(any(lessThan(p,vec3(0.)))||any(greaterThan(p,vec3(1.))))return 1.;
vec2 o=ss.y<.75?vec2(k&1,k>>1)*.5:vec2(0.),lo=o+ss.z,hi=o+ss.y-ss.z;vec2 c=o+p.xy*ss.y;float r=1.4*ss.z,turn=grain()*6.2831853,zr=away(p.z,k);
if(sb[k].x>0.){float b=0.,m=0.,wide=clamp(sb[k].x*(sn[k].z>.5?.35:zr*.12+.02),2.*ss.z,.12*ss.y);for(int i=0;i<16;i++){float a=float(i)*2.39996323+turn,e=sqrt((float(i)+.5)/16.)*wide;float d=away(textureLod(tdep,clamp(c+vec2(cos(a),sin(a))*e,lo,hi),0.).r,k);if(d<zr*(1.-2e-3)-sb[k].w){b+=d;m+=1.;}}
if(m<.5)return 1.;b/=m;r=clamp(sb[k].x*(zr-b)/(sn[k].z>.5?b:1.)*ss.y,r,.12*ss.y);}
float s=0.;for(int i=0;i<32;i++){float a=float(i)*2.39996323+turn,e=sqrt((float(i)+.5)/32.)*r;s+=texture(ts,vec3(clamp(c+vec2(cos(a),sin(a))*e,lo,hi),p.z-sb[k].y*(1.+r/ss.z*.25)));}
vec2 e=min(p.xy,1.-p.xy);return mix(1.,s/32.,smoothstep(0.,.04,min(e.x,e.y)));}
'''
LAND='''if(k==12){float y=(op.y-low.y)/max(1e-5,high.y-low.y),j=fbm(op*pat.y*.35)-.5,f=m-.5;y+=j*.16+f*.05;float up=on.y;c.rgb=mix(lcol[0].rgb,lcol[1].rgb,smoothstep(lset.x-.03,lset.x+.05,y));c.rgb=mix(c.rgb,lcol[2].rgb,smoothstep(lset.y-.12,lset.y+.1,y));
float steep=smoothstep(lset.w-.1,lset.w+.12,1.-up+f*.12);c.rgb=mix(c.rgb,lcol[3].rgb,steep);float snow=smoothstep(lset.z-.05,lset.z+.05,y)*(1.-smoothstep(.3,.62,1.-up+f*.1));c.rgb=mix(c.rgb,lcol[4].rgb,snow);c.rgb*=.78+.44*m;rough=mix(rough,.55,snow);float gd=length(wp-eye.xyz),g1=exp(-gd*.03),g2=exp(-gd*.055),n1=fbm(op*pat.y*5.3),n2=fbm(op*pat.y*23.+3.);grit=(n1*1.6*g1+n2*.7*g2+.001)*(1.-snow*.7);c.rgb*=1.+(1.-snow*.8)*((n1-.5)*1.1*g1+(n2-.5)*1.3*g2);}
'''
def rich(source):
    """The main fragment shader with everything of this file."""
    a=source.index('float shadow(){');b=source.index('void main(){if(flags.x')
    s=source[:a]+SHADOW+'//USER\n'+source[b:]
    s=swap(s,("uniform sampler2DShadow ts;\n","uniform sampler2DShadow ts;\n"+DECLARE),
        ("void main(){if(flags.x<=0.||uv.y>flags.x)discard;","void main(){if(flags.x<=0.||uv.y>flags.x||dot(clip,vec4(wp,1.))<0.)discard;vec2 st=uv*ex2.w;"),
        ("if(k>0){if(k==8)",LAND+"if(k>0&&k!=12){if(k==8)"),
        ("float shape(vec3 p,vec3 n,vec2 q,float s,int k){","float shape(vec3 p,vec3 n,vec2 q,float s,int k){if(k==12){lit=0.;return fbm(p*s);}"),
        ("vec4 x=texture(tb,uv);","vec4 x=texture(tb,st);"),("vec4 x=texture(tm,uv);","vec4 x=texture(tm,st);"),("e*=texture(te,uv).rgb;","e*=texture(te,st).rgb;"),("vec3 x=texture(tn,uv).xyz","vec3 x=texture(tn,st).xyz"),
        ("if(mat.z>0.||flags.z>.5){vec3 dx","if(ex2.x>.5)rough*=texture(tr,st).g;if(ex2.y>.5)metal*=texture(tk,st).r;float ao=ex2.z>.5?texture(ta,st).r:1.;vec3 ng=n;metallic=metal;roughness=rough;height=grit;emission=e;\n//CALL\n{vec3 dx"),
        ("if(mat.z>0.){float h=k==0?fbm(op*pat.y*4.):m;","if(true){float h=height!=0.?height:mat.z<=0.?0.:k==0?fbm(op*pat.y*4.):m;"),("n=normalize(abs(q)*n-g*mat.z*.06);","if(abs(q)>1e-18&&(height!=0.||mat.z>0.))n=normalize(abs(q)*n-g*(height!=0.?max(mat.z,1.):mat.z)*.06);"),
        ("vec3 light=vec3(0.),spec=vec3(0.);","vec3 light=vec3(0.),spec=vec3(0.),coat=vec3(0.);float ct=clamp(ex0.w,.03,1.);ct*=ct;ct*=ct;"),
        ("if(i==int(shade.x))at*=shadow();","if(lx[i].z>=0.)at*=shadow(int(lx[i].z+.5),ng);"),
        ("*min(D*G,60.)*fr;}","*min(D*G,60.)*fr;if(ex0.z>0.){float cn=max(0.,dot(ng,h)),cq=cn*cn*(ct-1.)+1.;coat+=lc[i].rgb*at*max(0.,dot(ng,l))*min(ct/(3.14159265*cq*cq)*.25/max(.04,vh*vh),60.)*(.04+.96*pow(1.-vh,5.));}}"),
        ("light+=df*(amb.rgb+env(n,1.)*mix(.7,1.,occ));spec+=env(r,rough)*(f0*ab.x+ab.y);","""light+=df*(amb.rgb+env(n,1.)*mix(.7,1.,occ))*ao;if(ex1.z>0.)light+=c.rgb*ex1.z*pow(1.-nv,3.)*(amb.rgb+env(n,1.))*2.;vec3 fk=f0*ab.x+ab.y,es=env(r,rough)*fk*ao;
if(ex1.x>0.){vec2 q=gl_FragCoord.xy/scr.xy+(n-ng).xz*.12;float lod=rough*scr.z,wide=rough*rough*.05;vec4 q4=vec4(0.);for(int i=0;i<12;i++){float a=float(i)*2.39996323+grain()*6.28,e=sqrt((float(i)+.5)/12.)*wide;q4+=textureLod(tmir,clamp(q+vec2(cos(a),sin(a)*1.6)*e,.001,.999),lod*.7);}q4/=12.;vec3 mk=max(fk,vec3(ex1.x));es=es*(1.-q4.a)+q4.rgb*mk;light*=1.-ex1.x*q4.a*.85;}
spec+=es;if(ex0.z>0.){float cf=ex0.z*(.04+.96*pow(1.-max(0.,dot(ng,v)),5.));light*=1.-cf;spec=spec*(1.-cf)+env(reflect(-v,ng),ex0.w)*cf+coat*ex0.z;}"""),
        ("vec3 res=light*alpha+spec+e*alpha;","""vec3 res=light*alpha+spec+e*alpha;if(ex0.x>0.){vec3 t=refract(-v,n,1./ex0.y);vec3 T=pow(max(c.rgb,1e-4),vec3(mix(1.,2.6,1.-nv)));vec4 bh=vec4(0.);
if(ex3.y>.5){float lod=rough*scr.w;for(int i=0;i<3;i++){vec4 a=VP*vec4(wp+refract(-v,n,1./(ex0.y*(1.+float(i-1)*ex3.w)))*ex3.x,1.);vec4 g=textureLod(tbeh,clamp(a.xy/max(1e-5,a.w)*.5+.5,.001,.999),lod);bh[i]=g[i];bh.a+=g.a/3.;}}
vec3 ev=env(t,rough);vec3 thru=(bh.rgb+ev*(1.-bh.a)*ex3.z)*T+env(reflect(t,-n),rough)*T*.35*pow(1.-nv,2.);res=mix(res,thru+spec+e,ex0.x);alpha=mix(alpha,mix(bh.a,1.,max(ex3.z,.0)),ex0.x);}"""))
    return s
def with_user(source,shader,declare,start):
    """Put a checked material shader into the main shader."""
    s=swap(source,('//USER\n',declare+shader+'\n'),('//CALL\n',start+"vec4 uc=surface(op,on,st);if(any(isnan(uc))||any(isinf(uc)))uc=vec4(1.,0.,1.,1.);c=vec4(clamp(uc.rgb,0.,8.)*tint.rgb*1.,clamp(uc.a,0.,1.)*tint.a);metal=clamp(metallic,0.,1.);rough=clamp(roughness,.03,1.);e=clamp(emission,0.,200.);if(any(isnan(e)))e=vec3(0.);\n"))
    return s

# Whole pictures after the objects ---------------------------------------------------
# Whatever stands before the glass is not seen through it. Its place is filled from its surroundings.
SUM='''float turn_(float d){return b.z>.5?b.x+d*(b.y-b.x):b.x*b.y/max(1e-6,b.y-d*(b.y-b.x));}
bool back(vec2 p){float g=textureLod(s3,p,0.).r;return turn_(textureLod(s2,p,0.).r)>=(g<1.?turn_(g)*.9995:a.x);}
vec4 at(vec2 p){return textureLod(s0,p,0.)+vec4(textureLod(s1,p,0.).rgb,0.);}
void main(){o1=vec4(0.);if(back(uv)){o=at(uv);return;}vec4 c=vec4(0.);float n=0.;for(int k=1;k<=6&&n<3.;k++)for(int i=0;i<12;i++){float g=float(i)*.5235988+float(k)*.4,r=.004*float(k*k);vec2 p=uv+vec2(cos(g)*b.w,sin(g))*r;if(back(p)){c+=at(p);n+=1.;}}o=n>0.?c/n:vec4(0.);}'''
DEPTH='''uniform vec4 eye,rx,ry,rz;
float far_(vec2 p){float d=textureLod(s2,p,0.).r;return b.z>.5?b.x+d*(b.y-b.x):b.x*b.y/max(1e-6,b.y-d*(b.y-b.x));}
vec3 ray(vec2 p){p=p*2.-1.;return b.z>.5?rz.xyz:rz.xyz+rx.xyz*p.x*rx.w+ry.xyz*p.y*ry.w;}
vec3 from(vec2 p){p=p*2.-1.;return b.z>.5?eye.xyz+rx.xyz*p.x*rx.w+ry.xyz*p.y*ry.w:eye.xyz;}
float grain(){return fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));}
'''
# a = radius, strength, picture height over width
CONTACT=DEPTH+'''void main(){float d=far_(uv);if(d>b.y*.98){o=vec4(1.);return;}vec3 p=from(uv)+ray(uv)*d;vec2 x=vec2(1.)/vec2(textureSize(s2,0));vec3 q0=from(uv+vec2(x.x,0.))+ray(uv+vec2(x.x,0.))*far_(uv+vec2(x.x,0.)),q1=from(uv-vec2(x.x,0.))+ray(uv-vec2(x.x,0.))*far_(uv-vec2(x.x,0.)),q2=from(uv+vec2(0.,x.y))+ray(uv+vec2(0.,x.y))*far_(uv+vec2(0.,x.y)),q3=from(uv-vec2(0.,x.y))+ray(uv-vec2(0.,x.y))*far_(uv-vec2(0.,x.y));
vec3 dx=dot(q0-p,q0-p)<dot(q1-p,q1-p)?q0-p:p-q1,dy=dot(q2-p,q2-p)<dot(q3-p,q3-p)?q2-p:p-q3,n=normalize(cross(dx,dy));if(dot(n,-ray(uv))<0.)n=-n;
float k=0.,t=grain()*6.2831853,r=a.x/(b.z>.5?ry.w:d*ry.w)*.5;r=min(r,.25);for(int i=0;i<24;i++){float e=sqrt((float(i)+.5)/24.)*r,g=float(i)*2.39996323+t;vec2 c=uv+vec2(cos(g)*a.z,sin(g))*e;vec3 v=from(c)+ray(c)*far_(c)-p;float l=length(v);k+=max(0.,dot(n,v)/max(l,1e-5)-.06)*smoothstep(a.x*1.6,a.x*.3,l);}o=vec4(vec3(max(0.,1.-a.y*k/24.*2.2)),1.);}'''
SOFTEN=DEPTH+'''void main(){vec2 x=vec2(1.)/vec2(textureSize(s2,0));float d=far_(uv),w=0.,s=0.;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){vec2 c=uv+vec2(i,j)*x*1.3;float k=exp(-abs(far_(c)-d)/max(1e-4,d*.01));s+=texture(s0,c).r*k;w+=k;}o=vec4(vec3(s/w),1.);o1=vec4(1.);}'''
# Light that is scattered by the air on its way to the camera.
HAZE=DEPTH+'''uniform vec4 air,air2,air3,lp[8],lc[8],ld[8],lx[8],amb,ss,sb[4],sn[4];uniform mat4 SL[4];uniform sampler3D sv;uniform sampler2DShadow ts;
float shade_(int k,vec3 w){vec4 q=SL[k]*vec4(w,1.);if(q.w<=0.)return 1.;vec3 p=q.xyz/q.w*.5+.5;if(any(lessThan(p,vec3(0.)))||any(greaterThan(p,vec3(1.))))return 1.;vec2 o=ss.y<.75?vec2(k&1,k>>1)*.5:vec2(0.);return texture(ts,vec3(o+p.xy*ss.y,p.z-sb[k].y));}
void main(){float end=min(min(far_(uv),b.y),air3.x);vec3 e=from(uv),d=ray(uv);float l=length(d);int N=int(a.x);float dt=end/float(N),t=dt*grain();vec3 c=vec3(0.);float T=1.;int n=int(amb.w+.5);vec3 vd=d/l;
for(int i=0;i<N;i++){vec3 p=e+d*t;float k=air.w*exp(-max(0.,p.y-air2.x)*air2.y);if(air2.z>0.)k*=max(0.,1.+air2.z*(textureLod(sv,p*air2.w*.11+vec3(a.y*.013,0.,a.y*.021),0.).r*2.6-1.4));if(k>1e-6){vec3 s=amb.rgb+.02;for(int j=0;j<n;j++){vec3 L;float at=1.;if(lp[j].w<.5)L=-ld[j].xyz;else{L=lp[j].xyz-p;float z=length(L);L/=max(1e-5,z);float w=clamp(1.-pow(z/lx[j].x,4.),0.,1.);at=w*w/(z*z+.04);if(lp[j].w>1.5)at*=smoothstep(ld[j].w,lx[j].y,dot(-L,ld[j].xyz));}if(at<=0.)continue;if(lx[j].z>=0.)at*=shade_(int(lx[j].z+.5),p);float g=air3.y,m=dot(vd,L);s+=lc[j].rgb*at*air3.z*(1.-g*g)/(12.566*pow(max(1e-3,1.+g*g-2.*g*m),1.5))*3.;}
float x=exp(-k*dt*l);c+=T*(1.-x)*s*air.rgb;T*=x;}t+=dt;}o=vec4(min(c,vec3(200.)),1.-T);o1=vec4(0.);}'''
# A cloud or nebula inside of a box. s3v holds soft noise in three directions.
CLOUD=DEPTH+ENV+'''uniform mat4 inv;uniform vec4 c0,c1,box,cs,cg,sun,sunc,amb;uniform sampler3D sv;
float dense(vec3 p,bool fine){vec3 q=p/(box.xyz*.5);float r=length(q);if(r>=1.)return 0.;vec3 w=p*cs.x+cg.xyz;float n=textureLod(sv,w*.23,0.).r*.62+textureLod(sv,w*.61+.37,0.).g*.27;n+=fine?textureLod(sv,w*1.9+.11,0.).b*.17:.085;if(cs.w>.5){float f=abs(textureLod(sv,w*.37+.7,0.).a*2.-1.);n=n*.55+(1.-f)*.42;}
float edge=1.-r*r;if(cs.w<.5)edge*=smoothstep(-1.,-.55,q.y)*1.1;return max(0.,n-(1.-edge)*.75-cs.z)*c0.w*3.;}
void main(){float end=far_(uv);vec3 e=from(uv),d=ray(uv);vec3 lo=(inv*vec4(e,1.)).xyz,ld_=(inv*vec4(d,0.)).xyz;vec3 s0_=(-box.xyz*.5-lo)/ld_,s1_=(box.xyz*.5-lo)/ld_;vec3 mn=min(s0_,s1_),mx=max(s0_,s1_);float t0=max(max(mn.x,mn.y),max(mn.z,b.x)),t1=min(min(mx.x,mx.y),min(mx.z,end));if(t1<=t0){discard;}
int N=int(a.x);float dt=(t1-t0)/float(N),t=t0+dt*grain(),T=1.,len=length(ld_);vec3 c=vec3(0.),sl=normalize((inv*vec4(sun.xyz,0.)).xyz);float reach=min(box.x,min(box.y,box.z))*.09,g=.55,m=dot(normalize(d),sun.xyz),ph=mix(1.,(1.-g*g)/pow(max(1e-3,1.+g*g-2.*g*m),1.5)*.6,.55);
for(int i=0;i<N;i++){vec3 p=lo+ld_*t;float k=dense(p,true);if(k>.001){float x=0.;for(int j=1;j<=4;j++)x+=dense(p+sl*reach*float(j*j)*.55,false)*float(j);float li=exp(-x*reach*1.1)*(1.-.5*exp(-k*reach*6.));float u=clamp(k/(c0.w*1.2),0.,1.);vec3 s=mix(c1.rgb,c0.rgb,.35+.65*li)*(sunc.rgb*li*ph*.55+amb.rgb+env(vec3(0.,.6,0.),1.)*.55);s=mix(s,mix(c1.rgb,c0.rgb,smoothstep(.05,.75,u)),step(.001,cg.w)*.8)+mix(c1.rgb,c0.rgb,smoothstep(.05,.75,u))*cg.w*(.25+u);float q=exp(-k*dt*len);c+=T*(1.-q)*s;T*=q;if(T<.01)break;}t+=dt;}
float A=(1.-T)*cs.y;o=vec4(min(c*cs.y,vec3(200.)),A);o1=vec4(0.);}'''
def volume(size=64,seed=5):
    """Soft noise in three directions that repeats without a seam, four independent ones."""
    r=np.random.default_rng(seed);out=np.zeros((size,size,size,4),np.float32)
    for c in range(4):
        total=np.zeros((size,)*3,np.float32);power=1.;sum_=0.
        for cells in (4,8,16):
            g=r.random((cells,)*3).astype(np.float32);x=np.arange(size)*cells/size;i=np.floor(x).astype(int);f=(x-i).astype(np.float32);f=f*f*f*(f*(f*6-15)+10);j=(i+1)%cells
            a=g[i]*(1-f)[:,None,None]+g[j]*f[:,None,None];a=a[:,i]*(1-f)[None,:,None]+a[:,j]*f[None,:,None];a=a[:,:,i]*(1-f)[None,None,:]+a[:,:,j]*f[None,None,:];total+=a*power;sum_+=power;power*=.5
        total/=sum_;low,high=np.percentile(total,(1,99));out[...,c]=np.clip((total-low)/(high-low),0,1)
    return np.ascontiguousarray((out*255+.5).astype('u1'))
def mirrored(cam,point,normal):
    """The camera on the other side of a flat mirror, and the plane that cuts away what lies behind it."""
    n=np.asarray(normal,float);n=n/max(1e-9,np.linalg.norm(n));p=np.asarray(point,float)
    if (cam['eye']-p)@n<0 and not cam['flat']:n=-n
    R=np.eye(4);R[:3,:3]-=2*np.outer(n,n);R[:3,3]=2*(p@n)*n;turn=R[:3,:3];V=cam['V']@R;x,y,z=(turn@a for a in cam['axes'])
    return dict(cam,eye=(R@[*cam['eye'],1])[:3],target=(R@[*cam['target'],1])[:3],axes=(x,y,z),V=V,VP=cam['P']@V),(*n,-float(p@n)-1e-3)

def dust(source):
    """Particles with forces, several colors and an object as their source. The place still follows only from number and time."""
    return swap(source,("px;flat out vec4 tint;","px,fz,pull,axis_,pal[6];uniform mat4 srcM;uniform sampler2D tsrc;flat out vec4 tint;"),
        ("*.3*min(1.,a);return p;}","""*.3*min(1.,a);
if(fz.w!=0.){vec3 x=normalize(axis_.xyz+1e-6),r_=p-orig[31].xyz,h_=x*dot(r_,x),f=r_-h_;float g=fz.w*a/(.35+length(f)),c=cos(g),s_=sin(g);p=orig[31].xyz+h_+f*c+cross(x,f)*s_;}
if(pull.w>0.)p=mix(p,pull.xyz,1.-exp(-pull.w*a*a));else if(pull.w<0.){vec3 f=p-pull.xyz;float z=length(f);p+=f/max(z,1e-4)*-pull.w*a*a*.5/(.5+z);}return p;}"""),
        ("vec3 o=mix(orig[j].xyz,orig[j+1].xyz,f-float(j))+(s-.5)*box.xyz;","vec3 o=mix(orig[j].xyz,orig[j+1].xyz,f-float(j))+(s-.5)*box.xyz;if(fz.z>.5)o+=(srcM*vec4(texelFetch(tsrc,ivec2(int(h(i*7U+3U)&1023U),0),0).xyz,0.)).xyz;"),
        ("tint=mix(c0,c1,a/L);","tint=mix(c0,c1,a/L);if(fz.x>.5){vec3 c=pal[int(r(i,11U)*fz.x*.9999)].rgb;tint.rgb=c1==c0?c:mix(c,c1.rgb,a/L*a/L);}tint.rgb*=1.-fz.y*r(i,12U);"))
KEEP=frozenset('if else for return break continue const in out inout true false metallic roughness emission height surface'.split())
@lru_cache(64)
def material(source):
    """A checked material shader as a part of the main shader. Its names get a prefix, so they never meet those of the main shader."""
    from . import shaders;s=shaders.read(source);decl=start='';known=shaders.BUILT|shaders.TYPES|KEEP
    rename=lambda t:re.sub(r'(?<![\w.])[A-Za-z_]\w*',lambda m:m.group() if m.group() in known else 'us_'+m.group(),t)
    for n,kind in s.types.items():decl+=f'uniform vec4 u_{n};{kind} us_{n};';start+=f'us_{n}='+dict(float='u_%s.x',int='int(floor(u_%s.x+.5))',bool='u_%s.x>.5',vec2='u_%s.xy',vec3='u_%s.xyz')[kind]%n+';'
    decl='uniform vec4 h_time,h_sound,h_more;float us_time,us_frame,us_duration,us_progress,us_aspect,us_level,us_bass,us_mid,us_treble,us_beat;vec2 us_resolution,us_pixel;\n'+rename(shaders.LIBRARY)+decl
    start='us_time=h_time.x;us_frame=h_time.y;us_duration=h_time.z;us_progress=h_time.w;us_bass=h_sound.x;us_mid=h_sound.y;us_treble=h_sound.z;us_beat=h_sound.w;us_level=h_more.x;us_resolution=scr.xy;us_aspect=scr.x/scr.y;us_pixel=1./scr.xy;'+start
    return with_user(rich(MAIN_F),rename(s.body),decl,start)
def user_shaders(scene,view):
    """The material shaders that this scene uses and that passed their trial, with their values now."""
    from . import shaders;out={};used={v.props.get('shader') for v in scene.things}
    for n,d in (scene.shaders or {}).items():
        if n not in used or not shaders.allowed(d['code']):continue
        audio=view.env.get('audio');sound={k:float(audio(b,view.t)) for k,b in (('level','level'),('bass','bass'),('mid','mid'),('treble','high'),('beat','beat'))} if callable(audio) else None
        v=shaders.uniforms(shaders.read(d['code']),d.get('params',{}),1920,1080,view.t,round(view.t*scene.rate),scene.length,view.t/max(1e-6,scene.length),sound);v.pop('h_size');out[n]=(material(d['code']),v)
    return out
