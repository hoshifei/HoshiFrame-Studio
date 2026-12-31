"""The shaders of 3D scenes. scene_gl draws with them, scene_fx adds to them."""
NOISE='''
float h1(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.x+p.y)*p.z);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h1(i),h1(i+vec3(1,0,0)),f.x),mix(h1(i+vec3(0,1,0)),h1(i+vec3(1,1,0)),f.x),f.y),mix(mix(h1(i+vec3(0,0,1)),h1(i+vec3(1,0,1)),f.x),mix(h1(i+vec3(0,1,1)),h1(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float r=0.,a=.5;for(int i=0;i<5;i++){r+=a*n3(p);p=p*2.03+17.1;a*=.5;}return r/.97;}
'''
ENV='''uniform vec4 esky,ehor,egnd,eset;
float bx(float x,float w,float s){return smoothstep(-w-s,-w+s,x)-smoothstep(w-s,w+s,x);}
float soft(vec3 d,vec3 l,float w,float h,float s){float k=dot(d,l);if(k<=.05)return 0.;vec3 r=normalize(cross(vec3(0,1,0),l)),u=cross(l,r);vec3 p=d/k;return bx(dot(p,r),w,s)*bx(dot(p,u),h,s)*smoothstep(.05,.3,k);}
vec3 env(vec3 d,float r){float c=eset.z,s=eset.w;d=vec3(c*d.x-s*d.z,d.y,s*d.x+c*d.z);float q=mix(.05,.9,r);
vec3 v=mix(egnd.rgb,ehor.rgb,smoothstep(-q,q*.35,d.y));v=mix(v,esky.rgb,smoothstep(-.05*q,.3+q,d.y));float b=.02+r*.75,g=1./(1.+5.*r);
v+=eset.y*g*(vec3(3.2)*soft(d,normalize(vec3(.62,.62,.55)),.42,.55,b)+vec3(2.1)*soft(d,normalize(vec3(-.85,.28,.5)),.16,.95,b)+vec3(1.5)*soft(d,normalize(vec3(.1,.4,-1.)),.9,.22,b)+vec3(.55)*soft(d,normalize(vec3(.2,-.5,1.)),1.1,.10,b)+vec3(1.2)*soft(d,normalize(vec3(0.,1.,.05)),.35,.9,b)+vec3(.62)*soft(d,normalize(vec3(-.3,.22,1.)),.75,.42,b+.25));return v*eset.x;}
'''
MAIN_V='''#version 330 core
layout(location=0) in vec3 P;layout(location=1) in vec3 N;layout(location=2) in vec2 T;layout(location=3) in vec4 I0;layout(location=4) in vec4 I1;layout(location=5) in vec4 I2;layout(location=6) in vec4 K;
uniform mat4 VP,L;out vec3 wp,wn,op,on;out vec2 uv;out vec4 tint,sp;flat out float id;
void main(){vec4 p=vec4(P,1.);wp=vec3(dot(I0,p),dot(I1,p),dot(I2,p));vec3 a=vec3(I0.x,I1.x,I2.x),b=vec3(I0.y,I1.y,I2.y),c=vec3(I0.z,I1.z,I2.z);wn=(cross(b,c)*N.x+cross(c,a)*N.y+cross(a,b)*N.z)*sign(dot(a,cross(b,c))+1e-20);
op=P;on=N;uv=T;tint=K;id=dot(vec3(I0.w,I1.w,I2.w),vec3(1.7,2.3,3.1));sp=L*vec4(wp,1.);gl_Position=VP*vec4(wp,1.);}'''
MAIN_F='''#version 330 core
in vec3 wp,wn,op,on;in vec2 uv;in vec4 tint,sp;flat in float id;layout(location=0) out vec4 o0;layout(location=1) out vec4 o1;
uniform vec4 eye,mat,emi,col2,pat,low,high,flags,amb,fogc,fogs,shade;uniform vec4 lp[8],lc[8],ld[8],lx[8];uniform sampler2D tb,tn,tm,te;uniform sampler2DShadow ts;
'''+NOISE+ENV+'''
float lit=0.;
float shape(vec3 p,vec3 n,vec2 q,float s,int k){vec3 a=abs(n);vec2 f=a.y>.6?p.xz:a.x>.6?p.zy:p.xy;lit=0.;
if(k==1)return smoothstep(.3,.7,fbm(p*s));if(k==2){vec3 c=floor(p*s+1e-3);return mod(c.x+c.y+c.z,2.);}if(k==3)return smoothstep(-.1,.1,sin(p.y*s*6.2831853));
if(k==4){vec2 b=f*s*vec2(1.,2.);b.x+=.5*mod(floor(b.y),2.);vec2 e=fract(b);return 1.-(smoothstep(.02,.06,e.x)*smoothstep(.98,.94,e.x)*smoothstep(.04,.12,e.y)*smoothstep(.96,.88,e.y));}
if(k==5){if(a.y>.6)return 0.;vec2 b=f*s+.5,e=fract(b);float w=smoothstep(.18,.22,e.x)*smoothstep(.82,.78,e.x)*smoothstep(.2,.24,e.y)*smoothstep(.8,.76,e.y);lit=w*step(.5,h1(vec3(floor(b)+fract(id)*97.,dot(n,vec3(3,5,7))+id)))*(.45+.55*h1(vec3(floor(b)+7.,id)));return w;}
if(k==6)return smoothstep(.0,1.,.5+.5*sin((p.x+p.y*.6)*s*3.+fbm(p*s)*9.));if(k==7)return smoothstep(.49,.53,fbm(p*s+3.));if(k==8)return smoothstep(.46,.78,fbm(p*s+vec3(pat.w,0.,0.)));
if(k==9)return .5+.5*sin(length(p.xz)*s*14.+fbm(p*vec3(s,s*.2,s))*7.);if(k==10)return 1.-smoothstep(.28,.32,length(fract(f*s)-.5));
if(k==11){vec2 e=abs(fract(f*s-.5)-.5)/max(vec2(1e-4),fwidth(f*s));lit=1.-min(1.,min(e.x,e.y)/1.6);return lit;}return 0.;}
float shadow(){if(shade.x<0.)return 1.;vec3 p=sp.xyz/sp.w*.5+.5;if(sp.w<=0.||any(lessThan(p,vec3(0.)))||any(greaterThan(p,vec3(1.))))return 1.;float r=0.;
for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++)r+=texture(ts,vec3(p.xy+vec2(x,y)*shade.y*.8,p.z-shade.z));r/=25.;vec2 e=min(p.xy,1.-p.xy);return mix(1.,r,smoothstep(0.,.04,min(e.x,e.y)));}
void main(){if(flags.x<=0.||uv.y>flags.x)discard;vec3 n=normalize(wn),v=normalize(eye.xyz-wp);if(eye.w>.5)v=normalize(vec3(shade.w,fogs.z,fogs.w));if(dot(n,v)<0.&&flags.w>.5)n=-n;
int k=int(pat.x+.5);float m=shape(op,on,uv,pat.y,k),glowing=1.;vec4 c=tint;float metal=mat.x,rough=mat.y;vec3 e=emi.rgb;
if(flags.y>.5){float g=flags.y<1.5?(op.x-low.x)/max(1e-6,high.x-low.x):flags.y<2.5?(op.y-low.y)/max(1e-6,high.y-low.y):flags.y<3.5?(op.z-low.z)/max(1e-6,high.z-low.z):length(op-.5*(low.xyz+high.xyz))/max(1e-6,.5*length(high.xyz-low.xyz));c.rgb=mix(c.rgb,col2.rgb,clamp(g,0.,1.));if(col2.w<.5)e*=clamp(g,0.,1.);else e=mix(e,col2.rgb*emi.w,clamp(g,0.,1.));}
if(k>0){if(k==8)c.a*=m;else c.rgb=mix(c.rgb,col2.rgb,m);if(k==5){metal=mix(metal,.0,m);rough=mix(rough,.08,m);e=col2.rgb*emi.w*lit;}else if(k==11)e=col2.rgb*emi.w*lit;else if(k!=8)e=mix(e,col2.rgb*emi.w,m);}
if(low.w>.5){vec4 x=texture(tb,uv);c*=x;if(high.w>0.&&c.a<high.w)discard;if(high.w>0.)c.a=1.;}
if(mat.w>.5){vec4 x=texture(tm,uv);rough*=x.g;metal*=x.b;}if(emi.w<-.5)e*=texture(te,uv).rgb;
if(mat.z>0.||flags.z>.5){vec3 dx=dFdx(wp),dy=dFdy(wp);
if(flags.z>.5){vec2 ux=dFdx(uv),uy=dFdy(uv);vec3 a=cross(dy,n),b=cross(n,dx);vec3 t=a*ux.x+b*uy.x,w=a*ux.y+b*uy.y;float q=max(dot(t,t),dot(w,w));if(q>0.){q=inversesqrt(q);vec3 x=texture(tn,uv).xyz*2.-1.;x.y=-x.y;n=normalize(t*q*x.x+w*q*x.y+n*max(.05,x.z));}}
if(mat.z>0.){float h=k==0?fbm(op*pat.y*4.):m;vec3 a=cross(dy,n),b=cross(n,dx);float q=dot(dx,a);vec3 g=sign(q)*(dFdx(h)*a+dFdy(h)*b);n=normalize(abs(q)*n-g*mat.z*.06);}}
if(tint.a<=0.)discard;
if(fogc.w>.5){o0=vec4(c.rgb,1.)*c.a+vec4(e,0.);o1=vec4(0.);return;}
rough=clamp(rough,.03,1.);float nv=max(1e-3,dot(n,v)),al=rough*rough,a2=al*al;vec3 f0=mix(vec3(.04),c.rgb,metal),df=c.rgb*(1.-metal);vec3 light=vec3(0.),spec=vec3(0.);int count=int(amb.w+.5);
for(int i=0;i<count;i++){vec3 l;float at=1.;if(lp[i].w<.5)l=-ld[i].xyz;else{l=lp[i].xyz-wp;float d=length(l);l/=max(1e-5,d);float w=clamp(1.-pow(d/lx[i].x,4.),0.,1.);at=w*w/(d*d+.01);if(lp[i].w>1.5)at*=smoothstep(ld[i].w,lx[i].y,dot(-l,ld[i].xyz));}
float nl=dot(n,l);if(nl<=0.||at<=0.)continue;if(i==int(shade.x))at*=shadow();if(at<=0.)continue;vec3 h=normalize(l+v);float nh=max(0.,dot(n,h)),vh=max(0.,dot(v,h)),q=nh*nh*(a2-1.)+1.;float D=a2/(3.14159265*q*q),G=.5/(nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2)+1e-6);vec3 fr=f0+(1.-f0)*pow(1.-vh,5.);light+=lc[i].rgb*at*nl*(1.-fr)*df/3.14159265;spec+=lc[i].rgb*at*nl*min(D*G,60.)*fr;}
vec3 r=reflect(-v,n);vec4 c0=vec4(-1.,-.0275,-.572,.022)*rough+vec4(1.,.0425,1.04,-.04);float a4=min(c0.x*c0.x,exp2(-9.28*nv))*c0.x+c0.y;vec2 ab=vec2(-1.04,1.04)*a4+c0.zw;float occ=.55+.45*n.y;
light+=df*(amb.rgb+env(n,1.)*mix(.7,1.,occ));spec+=env(r,rough)*(f0*ab.x+ab.y);float alpha=c.a;if(alpha<1.){float fr=pow(1.-nv,4.);alpha=mix(alpha,1.,fr*.7);}
vec3 res=light*alpha+spec+e*alpha;float s=max(max(spec.r,spec.g),spec.b);alpha=clamp(max(alpha,min(1.,s*.6)),0.,1.);
if(fogs.x>0.){float d=max(0.,length(eye.xyz-wp)-fogs.y);float k=1.-exp(-d*fogs.x);res=mix(res,fogc.rgb*alpha,k);}o0=vec4(min(res,vec3(400.)),alpha);o1=vec4(0.);}'''
SHADE_V='''#version 330 core
layout(location=0) in vec3 P;layout(location=2) in vec2 T;layout(location=3) in vec4 I0;layout(location=4) in vec4 I1;layout(location=5) in vec4 I2;uniform mat4 L;out vec2 uv;void main(){vec4 p=vec4(P,1.);uv=T;gl_Position=L*vec4(dot(I0,p),dot(I1,p),dot(I2,p),1.);}'''
SHADE_F='''#version 330 core
in vec2 uv;uniform vec4 flags;void main(){if(flags.x<=0.||uv.y>flags.x)discard;}'''
# Every particle is worked out from its number and the time. Nothing is stored between frames.
DUST_V='''#version 330 core
layout(location=0) in vec3 goal;uniform mat4 V,PJ;uniform vec4 t0,life,vel,dir,grav,size,c0,c1,box,form,orig[33],px;flat out vec4 tint;flat out float kind;out vec2 q;
uint h(uint x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;return x^(x>>16);}
float r(uint i,uint k){return float(h(i*31U+h(k+uint(t0.w)))>>8)/16777216.;}
vec3 at(float a,vec3 o,vec3 v,vec3 s){float k=vel.w;float e=k>.001?(1.-exp(-k*a))/k:a;vec3 p=o+v*e+grav.xyz*(k>.001?(a-e)/k:.5*a*a);if(grav.w>0.)p+=grav.w*vec3(sin(a*1.7+s.x*40.)-sin(s.x*40.),sin(a*1.3+s.y*40.)-sin(s.y*40.),cos(a*1.9+s.z*40.)-cos(s.z*40.))*.3*min(1.,a);return p;}
void main(){uint i=uint(gl_InstanceID)+uint(t0.z);float a,L;vec3 p,b;vec3 s=vec3(r(i,1U),r(i,2U),r(i,3U));float w=r(i,4U),vary=life.y;vec2 c=vec2(gl_VertexID==1||gl_VertexID==2||gl_VertexID==4,gl_VertexID==2||gl_VertexID==4||gl_VertexID==5)*2.-1.;q=c;kind=size.z;float fadeout=1.;
if(form.x>.5){float g=clamp(form.y*1.6-w*.6,0.,1.);g=g*g*(3.-2.*g);vec3 u=normalize(s-.5+1e-4)*form.z*(.4+.6*r(i,5U))+orig[0].xyz;p=mix(u+vec3(sin(t0.x*.6+s.x*30.),cos(t0.x*.5+s.y*30.),sin(t0.x*.4+s.z*30.))*form.z*.06,goal+orig[0].xyz,g);b=p;a=w;L=1.;}
else{float birth=life.w>.5?t0.y:t0.y+float(i)/life.z;a=t0.x-birth;L=life.x*(1.-vary*.8*s.x);if(a<0.||a>L){gl_Position=vec4(2.,2.,2.,1.);return;}
float f=clamp((birth-orig[32].x)/max(1e-5,orig[32].y),0.,1.)*31.;int j=min(30,int(f));vec3 o=mix(orig[j].xyz,orig[j+1].xyz,f-float(j))+(s-.5)*box.xyz;
vec3 d=normalize(dir.xyz),x=normalize(abs(d.y)<.95?cross(d,vec3(0,1,0)):cross(d,vec3(1,0,0))),y=cross(d,x);float co=mix(1.,cos(dir.w),r(i,6U)),ph=6.2831853*r(i,7U),si=sqrt(max(0.,1.-co*co));if(box.w>.5){co=0.;si=1.;}vec3 v=(d*co+(x*cos(ph)+y*sin(ph))*si)*vel.x*(1.-vary*r(i,8U));
p=at(a,o,v,s);b=vel.y>0.?at(max(0.,a-vel.y*min(1.,1.4-a/L)),o,v,s):p;fadeout=form.w<=0.?1.:smoothstep(1.,1.-form.w,a/L)*smoothstep(0.,.03,a/L+.012);}
float z=mix(size.x,size.y,a/L)*(1.-vary*.6*r(i,9U));vec4 e=V*vec4(p,1.),g=V*vec4(b,1.);float one=px.x*(px.y>.5?1.:max(.001,-e.z));float k=1.;if(z<one){k=z/one;k*=k;z=one;}
vec2 dl=e.xy-g.xy;float len=length(dl);if(vel.y>0.&&len>1e-5){vec2 u=dl/len,n=vec2(-u.y,u.x);vec4 m=c.x>0.?e:g;m.xy+=u*c.x*z+n*c.y*z*(c.x>0.?1.:.35);e=m;kind=6.;}
else{float an=(w*6.2831853+radians(size.w)*a*(w>.5?1.:-1.))*step(1.5,kind);float cs=cos(an),sn=sin(an);vec2 v2=vec2(cs*c.x-sn*c.y,sn*c.x+cs*c.y);if(kind>3.5&&kind<5.5)v2.x*=.35+.65*abs(cos(a*2.3+w*20.));e.xy+=v2*z;}
float tw=1.;if(px.z>0.)tw=1.-px.z*(.5+.5*sin(t0.x*(2.+5.*s.y)+s.z*60.));tint=mix(c0,c1,a/L);tint=vec4(tint.rgb*px.w,tint.a*fadeout*k*tw);gl_Position=PJ*e;}'''
DUST_F='''#version 330 core
flat in vec4 tint;flat in float kind;in vec2 q;layout(location=0) out vec4 o0;layout(location=1) out vec4 o1;uniform vec4 add;
void main(){float r=length(q),a;int k=int(kind+.5);if(k==0)a=pow(max(0.,1.-r),2.2)+.9*smoothstep(.3,.12,r);else if(k==1)a=max(pow(max(0.,1.-r),3.),smoothstep(.16,0.,abs(q.y))*max(0.,1.-abs(q.x)));else if(k==2){vec2 p=abs(q);a=max(smoothstep(.12,0.,p.y)*max(0.,1.-p.x),smoothstep(.12,0.,p.x)*max(0.,1.-p.y))+pow(max(0.,1.-r*1.6),2.);}
else if(k==3)a=smoothstep(1.,.92,r)*smoothstep(.68,.76,r);else if(k==4){float g=atan(q.y,q.x);a=smoothstep(1.,.5,r)*.75;a*=.75+.25*cos(g*6.);}else if(k==5){vec2 p=q*vec2(1.7,1.);a=smoothstep(1.,.86,length(p-vec2(0.,-.02))+.25*max(0.,p.y)*abs(p.x));}
else if(k==6)a=pow(max(0.,1.-abs(q.y)),1.6)*mix(.0,1.,smoothstep(-1.,.8,q.x))*smoothstep(1.,.82,q.x);else if(k==7)a=1.;else{float g=max(0.,1.-r);a=g*g*(3.-2.*g)*.55;}
a=clamp(a,0.,1.)*tint.a;if(a<=.0005)discard;vec3 c=tint.rgb*a;if(add.x>.5){o0=vec4(0.);o1=vec4(c,0.);}else{o0=vec4(c,a);o1=vec4(0.);}}'''
FULL_V='''#version 330 core
out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0.,1.);}'''
HEAD='#version 330 core\nin vec2 uv;layout(location=0) out vec4 o;layout(location=1) out vec4 o1;uniform sampler2D s0,s1,s2,s3;uniform vec4 a,b;\n'
DOWN=HEAD+'''void main(){vec2 h=a.xy;vec4 c;if(a.z>=0.){c=vec4(0.);for(int y=-1;y<=1;y+=2)for(int x=-1;x<=1;x+=2){vec2 p=uv+h*vec2(x,y);vec3 v=texture(s0,p).rgb+texture(s1,p).rgb;float m=max(v.r,max(v.g,v.b)),k=max(0.,m-a.z);k=k*k/(k+.5+1e-5);v*=k/max(m,1e-5);c.rgb+=v/(1.+max(v.r,max(v.g,v.b))*.05);}o=vec4(c.rgb*.25,1.);return;}
c=texture(s0,uv)*4.+texture(s0,uv-h)+texture(s0,uv+h)+texture(s0,uv+vec2(h.x,-h.y))+texture(s0,uv-vec2(h.x,-h.y));o=c/8.;}'''
UP=HEAD+'''void main(){vec2 h=a.xy;vec4 c=texture(s0,uv+vec2(-h.x*2.,0.))+texture(s0,uv+vec2(h.x*2.,0.))+texture(s0,uv+vec2(0.,h.y*2.))+texture(s0,uv-vec2(0.,h.y*2.))+2.*(texture(s0,uv+h)+texture(s0,uv-h)+texture(s0,uv+vec2(h.x,-h.y))+texture(s0,uv-vec2(h.x,-h.y)));o=vec4(mix(texture(s1,uv).rgb,c.rgb/12.,a.z),1.);}'''
# a = focus distance, amount, sharp range, largest circle. b = near, far, orthographic, height over width
FOCUS=HEAD+'''float z(vec2 p){float d=texture(s2,p).r;return b.z>.5?b.x+d*(b.y-b.x):b.x*b.y/max(1e-6,b.y-d*(b.y-b.x));}float circle(float d){return clamp(a.y*.012*max(0.,abs(d-a.x)-a.z)/max(.05,d)*3.,0.,a.w);}
void main(){float d=z(uv),r=circle(d);vec4 c=texture(s0,uv);vec3 g=texture(s1,uv).rgb;float w=1.,n=r;for(int i=0;i<16;i++){float t=float(i)*.785398+(i>7?.39:0.);n=max(n,circle(z(uv+vec2(cos(t)*b.w,sin(t))*a.w*(i>7?.35:.8))));}n=min(a.w,n*1.1+.0006);for(int i=1;i<=48;i++){float k=sqrt(float(i)/48.)*n,t=float(i)*2.39996323;vec2 p=uv+vec2(cos(t)*b.w,sin(t))*k;float e=z(p),q=circle(e);if(e>d+.05*d)q=min(q,r*1.5+.0005);float m=smoothstep(k-.0015,k+.0015,q);c+=texture(s0,p)*m;g+=texture(s1,p).rgb*m;w+=m;}o=c/w;o1=vec4(g/w,r);}'''
# Closes the gaps between the samples of FOCUS, or a small bright point becomes a pattern of dots. The size of the circle comes in the alpha of the glow.
FILL=HEAD+'''void main(){vec4 c=texture(s0,uv),g=texture(s1,uv);float r=g.a,k=min(r*.3,.0046),w=1.;if(k>.0004)for(int i=1;i<=20;i++){float t=float(i)*2.39996323;vec2 p=uv+vec2(cos(t)*b.w,sin(t))*k*sqrt(float(i)/20.);vec4 e=texture(s1,p);float m=smoothstep(.3*r,.8*r,e.a);c+=texture(s0,p)*m;g+=e*m;w+=m;}o=c/w;o1=vec4(g.rgb/w,0.);}'''
KEEP=HEAD+'void main(){o=texture(s0,uv)*a.x;o1=texture(s1,uv)*a.x;}'
FINAL=HEAD+NOISE+ENV+'''uniform vec4 bga,bgb,look,rx,ry,rz;
vec3 tone(vec3 c){c=max(c,0.)*look.x;if(look.y<.5)c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);else if(look.y<1.5)c=1.-exp(-c);c=pow(clamp(c,0.,1.),vec3(1./2.2));c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,look.w);return clamp((c-.5)*look.z+.5,0.,1.);}
void main(){vec2 uv=vec2(uv.x,1.-uv.y);vec4 c=texture(s0,uv);vec3 g=texture(s1,uv).rgb+texture(s2,uv).rgb*a.x;c.a=clamp(c.a,0.,1.);vec3 s=c.a>1e-4?tone(c.rgb/c.a+g):vec3(0.),e=tone(g);vec3 r=s*c.a+e*(1.-c.a);float al=max(c.a,c.a+(1.-c.a)*max(e.r,max(e.g,e.b)));
if(bga.w>0.){vec3 k;if(b.x>1.5){vec2 p=uv*2.-1.;k=tone(env(normalize(rx.xyz*p.x*rx.w+ry.xyz*p.y*ry.w+rz.xyz),.35));}else k=mix(bga.rgb,bgb.rgb,b.x>.5?smoothstep(0.,1.,length(uv-.5)*1.35):1.-uv.y);r+=k*bga.w*(1.-al);al=al+(1.-al)*bga.w;}
if(a.y>0.){float v=1.-a.y*smoothstep(.35,1.05,length(uv-.5)*1.35);r*=v;}r+=(h1(vec3(gl_FragCoord.xy,1.))-.5)/255.*al;o=vec4(clamp(r,0.,al),al);}'''
