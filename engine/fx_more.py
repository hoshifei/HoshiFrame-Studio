"""More effects with their own controls: motion around a point, distortion, light, glass and atmosphere.
Every formula exists twice, as a shader and with NumPy, and tests.gpu compares both."""
import math
import numpy as np
from PIL import Image
from . import gpu

def spec(P,COLOR):
    x,y=P('Center X',-50,150,50,'%'),P('Center Y',-50,150,50,'%');speed=lambda d=100:P('Speed',0,400,d,'%','0 stands still')
    return {
    'Radial blur':dict(angle=P('Angle',0,90,8,'°'),x=x,y=y),'Zoom blur':dict(strength=P('Strength',0,100,18,'%'),x=x,y=y),
    'Sharpen':dict(strength=P('Strength',0,400,90,'%'),radius=P('Radius',.5,20,2,'px','Small keeps fine detail, large adds clarity')),
    'Pixelate':dict(size=P('Block size',2,400,28,'px')),
    'Wave':dict(amplitude=P('Amplitude',0,300,22,'px'),length=P('Wave length',10,3000,420,'px'),angle=P('Direction',-180,180,0,'°'),speed=speed()),
    'Ripple':dict(amplitude=P('Amplitude',0,300,18,'px'),length=P('Wave length',10,2000,160,'px'),falloff=P('Falloff',0,100,40,'%'),speed=speed(),x=x,y=y),
    'Twirl':dict(angle=P('Angle',-1080,1080,120,'°'),radius=P('Radius',10,2500,600,'px'),x=x,y=y),
    'Bulge':dict(strength=P('Strength',-100,100,50,'%','Negative values pinch'),radius=P('Radius',10,2500,500,'px'),x=x,y=y),
    'RGB split':dict(shift=P('Shift',0,300,12,'px'),angle=P('Angle',-180,180,0,'°')),
    'Digital glitch':dict(strength=P('Shift',0,600,90,'px'),amount=P('Amount of bands',0,100,35,'%'),height=P('Band height',2,400,34,'px'),split=P('Color split',0,100,14,'px'),speed=speed()),
    'Light rays':dict(threshold=P('Threshold',0,100,60,'%'),length=P('Length',0,100,55,'%'),intensity=P('Intensity',0,400,140,'%'),color=COLOR('Color','#fff0d0'),x=x,y=P('Center Y',-50,150,10,'%')),
    'Halation':dict(threshold=P('Threshold',0,100,55,'%'),radius=P('Radius',0,200,34,'px'),intensity=P('Intensity',0,300,90,'%'),color=COLOR('Color','#ff5a36')),
    'Light sweep':dict(intensity=P('Intensity',0,300,90,'%'),position=P('Position',-50,150,20,'%'),width=P('Width',1,100,12,'%'),angle=P('Angle',-180,180,20,'°'),speed=speed(100),color=COLOR('Color','#ffffff')),
    'Liquid Glass':dict(x=x,y=y,width=P('Width',2,150,46,'%'),height=P('Height',2,150,46,'%'),roundness=P('Roundness',0,100,45,'%'),refraction=P('Refraction',0,400,90,'px'),edge=P('Edge width',5,400,90,'px'),blur=P('Frost',0,80,5,'px'),tint=P('Tint',0,100,8,'%'),shine=P('Edge light',0,200,70,'%')),
    'Gradient':dict(first=COLOR('First color','#6b3df5'),second=COLOR('Second color','#ff8a5c'),opacity=P('Opacity',0,100,45,'%'),angle=P('Angle',-180,180,35,'°'),radial=P('Radial',0,100,0,'%','0 is a straight gradient, 100 a round one'),size=P('Size',5,300,100,'%'),light=P('Add as light',0,100,0,'%','0 covers the picture, 100 only brightens it'),x=x,y=y),
    'Atmosphere':dict(density=P('Density',0,100,45,'%'),scale=P('Scale',40,2000,520,'px'),contrast=P('Contrast',0,100,45,'%'),speed=speed(),height=P('Only at the bottom',0,100,0,'%'),color=COLOR('Color','#c9d2e6')),
    }
MINE=tuple(spec(lambda *a,**k:0,lambda *a:0))
NEW=('Gradient','Atmosphere')
WARP={'Wave':1,'Ripple':2,'Twirl':3,'Bulge':4}

gpu.SHADERS.update({
# a=mode and values, b.xy=center in pixels, b.zw and c more values
'fx warp':'''void main(){vec2 p=uv*size,c0=b.xy,q=p;int m=int(a.x+.5);vec2 e=p-c0;float r=length(e);
if(m==1){vec2 k=vec2(cos(a.w),sin(a.w));q=p+vec2(-k.y,k.x)*a.y*sin(6.2831853*dot(p,k)/a.z+b.z);}
else if(m==2)q=p+e/max(r,.001)*a.y*sin(6.2831853*r/a.z-b.z)*exp(-3.*a.w*r/(size.x*.5));
else if(m==3){float t=max(0.,1.-r/a.z),g=a.y*t*t;q=c0+vec2(cos(g)*e.x-sin(g)*e.y,sin(g)*e.x+cos(g)*e.y);}
else{float t=1.-clamp(r/a.z,0.,1.);q=c0+e*(1.-a.y*.8*t*t);}
o=texture(src,q/size);}''',
'fx around':'''void main(){vec2 p=uv*size,e=p-b.xy;vec4 s=vec4(0.);for(int i=0;i<24;i++){float t=float(i)/23.;
vec2 q=a.x>.5?e*(1.-a.y*t):vec2(cos(a.y*(t-.5))*e.x-sin(a.y*(t-.5))*e.y,sin(a.y*(t-.5))*e.x+cos(a.y*(t-.5))*e.y);s+=texture(src,(b.xy+q)/size);}o=s/24.;}''',
'fx sharp':'void main(){vec4 s=texture(src,uv);o=vec4(clamp(s.rgb+(s.rgb-texture(aux,uv).rgb)*a.x,0.,1.),s.a);}',
'fx blocks':'''void main(){vec2 q=floor(uv*size/a.x);vec4 s=vec4(0.);for(int i=0;i<4;i++)for(int j=0;j<4;j++)s+=texture(src,min((q+(vec2(i,j)+.5)/4.)*a.x,size-.5)/size);o=s/16.;}''',
'fx parts':'''void main(){vec4 s=texture(src,uv);vec2 k=a.xy/size;o=vec4(texture(src,uv-k).r,s.g,texture(src,uv+k).b,s.a);}''',
'fx glitch':'''uint mixbits(uint v){v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;v^=v>>16;return v;}
float noise(uvec2 p,uint n){return float(mixbits(p.x*1973u+p.y*9277u+n*26699u)>>8)/16777215.-.5;}
void main(){uint n=uint(a.w),y=uint(floor(uv.y*size.y/a.z));vec4 s=texture(src,uv);if(noise(uvec2(1u,y),n)+.5>=a.y){o=s;return;}
float x=uv.x+noise(uvec2(2u,y),n)*2.*a.x/size.x,k=b.x/size.x;vec4 v=texture(src,vec2(x,uv.y));o=vec4(texture(src,vec2(x-k,uv.y)).r,v.g,texture(src,vec2(x+k,uv.y)).b,v.a);}''',
'fx sweep':'''void main(){vec4 s=texture(src,uv);float t=(dot(uv-.5,vec2(cos(a.w),sin(a.w)))-(a.y-.5))/a.z;vec3 l=clamp(b.rgb*a.x*exp(-t*t),0.,1.);o=vec4(1.-(1.-s.rgb)*(1.-l),s.a);}''',
# a=center and half size in pixels, b=corner, refraction, edge width, tint, c.x=edge light. aux is the frosted picture.
'fx glass':'''void main(){vec4 s=texture(src,uv);vec2 p=uv*size,e=p-a.xy;float r=b.x;vec2 q=abs(e)-a.zw+r;float d=-(length(max(q,0.))+min(max(q.x,q.y),0.)-r);float m=clamp(d+.5,0.,1.);
if(m<=0.){o=s;return;}vec2 n=e/a.zw;n=n*n*n*n*n;n=n/max(length(n),1e-6);float t=clamp(1.-d/b.z,0.,1.);vec3 v=texture(aux,(p-n*t*t*b.y)/size).rgb;v=mix(v,vec3(1.),b.w);
float g=pow(t,6.)*c.x*(.35+.65*abs(dot(n,vec2(.6,.8))));v=1.-(1.-v)*(1.-clamp(g,0.,1.));o=vec4(mix(s.rgb,v,m),s.a);}''',
# a=opacity, angle, radial, size  b.xy=center in uv, b.z=as light  c,d=colors
'fx ramp':'''void main(){vec4 s=texture(src,uv);vec2 e=uv-b.xy;float l=dot(e,vec2(cos(a.y),sin(a.y)))/a.w+.5,r=length(vec2(e.x*size.x/size.y,e.y))/a.w*1.2;float t=smoothstep(0.,1.,mix(l,r,a.z));
vec3 v=mix(c.rgb,d.rgb,t);o=vec4(mix(mix(s.rgb,v,a.x),1.-(1.-s.rgb)*(1.-v*a.x),b.z),s.a);}''',
'fx fog':'''uint mixbits(uint v){v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;v^=v>>16;return v;}
float cell(vec2 i,uint n){uvec2 p=uvec2(i+4096.);return float(mixbits(p.x*1973u+p.y*9277u+n*26699u)>>8)/16777215.;}
float field(vec2 q,uint n){vec2 i=floor(q),f=q-i;f=f*f*(3.-2.*f);return mix(mix(cell(i,n),cell(i+vec2(1.,0.),n),f.x),mix(cell(i+vec2(0.,1.),n),cell(i+vec2(1.,1.),n),f.x),f.y);}
void main(){vec4 s=texture(src,uv);vec2 q=uv*size/a.y;float v=.5*field(q+vec2(a.w,0.),1u)+.3*field(q*2.03+vec2(a.w*1.7,a.w*.3),2u)+.2*field(q*4.1+vec2(a.w*2.6,-a.w*.4),3u);
float w=.5-.45*a.z;v=smoothstep(.5-w,.5+w,v)*a.x*mix(1.,smoothstep(0.,1.,uv.y),b.w);o=vec4(mix(s.rgb,b.rgb,v),s.a);}''',
})

def rgb(color):return tuple(int(color[i:i+2],16)/255 for i in (1,3,5))
def place(v,w,h):return v['x']/100*w,v['y']/100*h
def sweep_at(v,frame):return (v['position']/100+frame*v['speed']/100*.012+.5)%2-.5

def card(g,t,name,v,u,frame):
    """The effect as a new texture."""
    w,h=size=(t.width(),t.height());cx,cy=place(v,w,h) if 'x' in v else (0,0);r=math.radians
    if name in WARP:
        ph=frame*v.get('speed',0)/100*.16
        a={'Wave':lambda:(v['amplitude']*u,v['length']*u,r(v['angle'])),'Ripple':lambda:(v['amplitude']*u,v['length']*u,v['falloff']/100),'Twirl':lambda:(r(v['angle']),v['radius']*u),'Bulge':lambda:(v['strength']/100,v['radius']*u)}[name]()
        return g.run('fx warp',t,size,a=(WARP[name],*a),b=(cx,cy,ph))
    if name=='Radial blur':return g.run('fx around',t,size,a=(0,r(v['angle'])),b=(cx,cy))
    if name=='Zoom blur':return g.run('fx around',t,size,a=(1,v['strength']/100),b=(cx,cy))
    if name=='Sharpen':soft=g.blur(t,max(.3,v['radius']*u));out=g.run('fx sharp',t,size,aux=soft,a=(v['strength']/100,));g.give(soft);return out
    if name=='Pixelate':return g.run('fx blocks',t,size,a=(max(1,v['size']*u),))
    if name=='RGB split':return g.run('fx parts',t,size,a=(math.cos(r(v['angle']))*v['shift']*u,math.sin(r(v['angle']))*v['shift']*u))
    if name=='Digital glitch':return g.run('fx glitch',t,size,a=(v['strength']*u,v['amount']/100,max(1,v['height']*u),int(frame*v['speed']/100/3)),b=(v['split']*u,))
    if name in ('Light rays','Halation'):
        light=g.run('bright',t,size,a=(v['threshold']/100,));halo=g.blur(light,v['radius']*u) if name=='Halation' else g.run('fx around',light,size,a=(1,v['length']/100),b=(cx,cy))
        if name=='Light rays':fine=g.run('fx around',halo,size,a=(1,v['length']/2400),b=(cx,cy));g.give(halo);halo=fine # A short second pass fills the gaps.
        out=g.run('screen',t,size,aux=halo,a=(*rgb(v['color']),v['intensity']/100));g.give(light,halo);return out
    if name=='Light sweep':return g.run('fx sweep',t,size,a=(v['intensity']/100,sweep_at(v,frame),v['width']/100,r(v['angle'])),b=rgb(v['color']))
    if name=='Liquid Glass':
        hw,hh,corner=glass_size(v,w,h);soft=g.blur(t,v['blur']*u) if v['blur']*u>.05 else None
        out=g.run('fx glass',t,size,aux=soft or t,a=(cx,cy,hw,hh),b=(corner,v['refraction']*u,max(1,v['edge']*u),v['tint']/100),c=(v['shine']/100,))
        if soft:g.give(soft)
        return out
    if name=='Gradient':return g.run('fx ramp',t,size,a=(v['opacity']/100,r(v['angle']),v['radial']/100,v['size']/100),b=(v['x']/100,v['y']/100,v['light']/100),c=rgb(v['first']),d=rgb(v['second']))
    if name=='Atmosphere':return g.run('fx fog',t,size,a=(v['density']/100,v['scale']*u,v['contrast']/100,frame*v['speed']/100*.012),b=(*rgb(v['color']),v['height']/100))
def glass_size(v,w,h):
    hw,hh=max(1,v['width']/200*w),max(1,v['height']/200*h);return hw,hh,max(.5,min(hw,hh)*v['roundness']/100)

def cell(ix,iy,n):
    from .fx import noise
    return noise((ix+4096).astype(np.uint32),(iy+4096).astype(np.uint32),n)+.5
def field(x,y,n):
    ix,iy=np.floor(x),np.floor(y);fx,fy=x-ix,y-iy;fx=fx*fx*(3-2*fx);fy=fy*fy*(3-2*fy)
    top=cell(ix,iy,n)*(1-fx)+cell(ix+1,iy,n)*fx;low=cell(ix,iy+1,n)*(1-fx)+cell(ix+1,iy+1,n)*fx;return top*(1-fy)+low*fy
def around(im,zoomed,k,cx,cy):
    """Average of 24 turned or scaled copies. The border pixels continue outside, as on the graphics card."""
    w,h=im.size;far=max(abs(cx),abs(w-cx))+max(abs(cy),abs(h-cy));pad=min(max(w,h),math.ceil(far*(0 if zoomed else abs(k)/2))+2);pads=((pad,pad),(pad,pad),(0,0))
    a=np.asarray(im);a=a if a.ndim==3 else a[...,None];wide=Image.fromarray(np.pad(a,pads,mode='edge'));total=0.
    for i in range(24):
        t=i/23
        if zoomed:s=1-k*t;m=(s,0,cx-s*cx+pad,0,s,cy-s*cy+pad)
        else:c,n=math.cos(k*(t-.5)),math.sin(k*(t-.5));m=(c,-n,cx-c*cx+n*cy+pad,n,c,cy-n*cx-c*cy+pad)
        total=total+np.asarray(wide.transform((w,h),Image.Transform.AFFINE,m,Image.Resampling.BILINEAR),np.float32)
    return Image.fromarray(np.clip(total/24+.5,0,255).astype('uint8'))

def cpu(im,name,v,u,frame):
    from .fx import split,join,luma,grid,bilinear,smooth,soft,noise
    w,h=im.size;cx,cy=place(v,w,h) if 'x' in v else (0,0);r=math.radians
    if name=='Radial blur':return around(im,False,r(v['angle']),cx,cy)
    if name=='Zoom blur':return around(im,True,v['strength']/100,cx,cy)
    x,y=grid(w,h);px,py=np.broadcast_to(x*w,(h,w)),np.broadcast_to(y*h,(h,w));back=lambda a:Image.fromarray(np.clip(a+.5,0,255).astype('uint8'));whole=lambda:np.asarray(im,np.float32)
    if name in WARP:
        ex,ey=px-cx,py-cy;d=np.hypot(ex,ey);ph=frame*v.get('speed',0)/100*.16
        if name=='Wave':c,s=math.cos(r(v['angle'])),math.sin(r(v['angle']));k=v['amplitude']*u*np.sin(2*np.pi*(px*c+py*s)/(v['length']*u)+ph);qx,qy=px-s*k,py+c*k
        elif name=='Ripple':k=v['amplitude']*u*np.sin(2*np.pi*d/(v['length']*u)-ph)*np.exp(-3*v['falloff']/100*d/(w*.5))/np.maximum(d,.001);qx,qy=px+ex*k,py+ey*k
        elif name=='Twirl':t=np.maximum(0,1-d/(v['radius']*u));k=r(v['angle'])*t*t;c,s=np.cos(k),np.sin(k);qx,qy=cx+c*ex-s*ey,cy+s*ex+c*ey
        else:t=1-np.clip(d/(v['radius']*u),0,1);k=1-v['strength']/100*.8*t*t;qx,qy=cx+ex*k,cy+ey*k
        return back(bilinear(whole(),qx-.5,qy-.5))
    if name=='Pixelate':
        size=max(1,v['size']*u);bx,by=np.arange(math.ceil(w/size)),np.arange(math.ceil(h/size));a=whole();total=0.
        for i in range(4):
            for j in range(4):gx,gy=np.meshgrid(np.minimum((bx+(i+.5)/4)*size,w-.5),np.minimum((by+(j+.5)/4)*size,h-.5));total=total+bilinear(a,gx-.5,gy-.5)
        ix,iy=np.floor((np.arange(w)+.5)/size).astype(int),np.floor((np.arange(h)+.5)/size).astype(int);return back((total/16)[iy][:,ix])
    a,alpha=split(im)
    if name=='Sharpen':return join(np.clip(a+(a-split(soft(im,max(.3,v['radius']*u),max(.3,v['radius']*u)))[0])*v['strength']/100,0,1),alpha)
    if name=='RGB split':
        dx,dy=math.cos(r(v['angle']))*v['shift']*u,math.sin(r(v['angle']))*v['shift']*u;return join(np.dstack([bilinear(a[:,:,0],px-.5-dx,py-.5-dy),a[:,:,1],bilinear(a[:,:,2],px-.5+dx,py-.5+dy)]),alpha)
    if name=='Digital glitch':
        n=int(frame*v['speed']/100/3);band=np.floor((np.arange(h)+.5)/max(1,v['height']*u)).astype(np.uint32);one=np.ones(h,np.uint32);on=noise(one,band,n)+.5<v['amount']/100;off=(noise(one*2,band,n)*2*v['strength']*u)[:,None];k=v['split']*u;full=whole()/255
        out=full.copy()
        if on.any():
            q=px[on]-.5+off[on];yy=py[on]-.5;moved=bilinear(full,q,yy);moved[...,0]=bilinear(full[...,0],q-k,yy);moved[...,2]=bilinear(full[...,2],q+k,yy);out[on]=moved
        return back(out*255)
    if name in ('Light rays','Halation'):
        th=v['threshold']/100;light=a*np.clip((luma(a)-th)/max(.02,1-th),0,1)
        if alpha is not None:light=light*(np.asarray(alpha,np.float32)/255)[:,:,None]
        halo=join(light,None);halo=soft(halo,v['radius']*u,v['radius']*u) if name=='Halation' else around(around(halo,True,v['length']/100,cx,cy),True,v['length']/2400,cx,cy)
        return join(1-(1-a)*(1-np.clip(np.asarray(halo,np.float32)/255*np.array(rgb(v['color']),'f')*v['intensity']/100,0,1)),alpha)
    if name=='Light sweep':
        t=((x-.5)*math.cos(r(v['angle']))+(y-.5)*math.sin(r(v['angle']))-(sweep_at(v,frame)-.5))/(v['width']/100);return join(1-(1-a)*(1-np.clip(np.exp(-t*t)[:,:,None]*np.array(rgb(v['color']),'f')*v['intensity']/100,0,1)),alpha)
    if name=='Liquid Glass':
        hw,hh,corner=glass_size(v,w,h);ex,ey=px-cx,py-cy;qx,qy=np.abs(ex)-hw+corner,np.abs(ey)-hh+corner;d=corner-np.hypot(np.maximum(qx,0),np.maximum(qy,0))-np.minimum(np.maximum(qx,qy),0);m=np.clip(d+.5,0,1)[:,:,None]
        nx,ny=(ex/hw)**5,(ey/hh)**5;n=np.maximum(np.hypot(nx,ny),1e-6);nx,ny=nx/n,ny/n;t=np.clip(1-d/max(1,v['edge']*u),0,1);k=t*t*v['refraction']*u;b=split(soft(im,v['blur']*u,v['blur']*u))[0] if v['blur']*u>.05 else a
        g=bilinear(b,px-nx*k-.5,py-ny*k-.5);g=g+(1-g)*v['tint']/100;rim=np.clip(t**6*v['shine']/100*(.35+.65*np.abs(nx*.6+ny*.8)),0,1)[:,:,None];return join(a+(1-(1-g)*(1-rim)-a)*m,alpha)
    if name=='Gradient':
        ex,ey=x-v['x']/100,y-v['y']/100;s=v['size']/100;line=(ex*math.cos(r(v['angle']))+ey*math.sin(r(v['angle'])))/s+.5;ring=np.hypot(ex*w/h,ey)/s*1.2;k=v['radial']/100;t=smooth(0,1,line*(1-k)+ring*k)[:,:,None]
        c=np.array(rgb(v['first']),'f')*(1-t)+np.array(rgb(v['second']),'f')*t;p=v['opacity']/100;k=v['light']/100;return join((a+(c-a)*p)*(1-k)+(1-(1-a)*(1-c*p))*k,alpha)
    if name=='Atmosphere':
        size=v['scale']*u;qx,qy=px/size,py/size;t=frame*v['speed']/100*.012;f=.5*field(qx+t,qy,1)+.3*field(qx*2.03+t*1.7,qy*2.03+t*.3,2)+.2*field(qx*4.1+t*2.6,qy*4.1-t*.4,3);s=.5-.45*v['contrast']/100
        k=v['height']/100;f=smooth(.5-s,.5+s,f)*v['density']/100*(1-k+k*smooth(0,1,y));return join(a+(np.array(rgb(v['color']),'f')-a)*f[:,:,None],alpha)
