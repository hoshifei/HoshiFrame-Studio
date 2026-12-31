"""An incoming clip owns the edit point. Only true source handles may extend material."""
import numpy as np
from PIL import Image,ImageFilter,ImageChops,ImageOps
from .visual import zoom,image
NAMES=('Cross Dissolve','Additive Dissolve','Film Dissolve','Dip to Black','Dip to White','Blur Dissolve',
       'Linear Wipe','Radial Wipe','Clock Wipe','Iris Round','Iris Diamond','Checkerboard','Venetian Blinds','Gradient Wipe',
       'Push','Slide','Split','Cross Zoom','Smooth Zoom','Whip Pan','Spin','3D Flip','Flash','Glitch','Liquid Distortion','Glass Refraction','Shader transition')

def validate(cfg):
    if not isinstance(cfg,dict) or cfg.keys()-{'name','frames','align','soft','reverse','ease','vertical','hold','blur','code','params','files'}:raise ValueError('Unknown transition option')
    if cfg['name']=='Shader transition':
        from .shaders import check_item
        if check_item(cfg).kind!='transition':raise ValueError('A transition shader reads start() and target().')
    elif cfg.keys()&{'code','params','files'}:raise ValueError('Only a custom shader has code.')
    if cfg['name'] not in NAMES:raise ValueError(f"There is no transition “{cfg['name']}”. Some names: "+', '.join([n for n in NAMES if str(cfg['name']).lower() in n.lower()] or list(NAMES)[:6]))
    if type(cfg['frames'])!=int or not 2<=cfg['frames']<=600:raise ValueError('Expected 2–600 transition frames')
    if cfg.get('align','center') not in ('start','center','end') or type(cfg.get('soft',0))!=int or not 0<=cfg.get('soft',0)<=100:raise ValueError('Invalid transition settings')
    if any(type(cfg.get(k,False))!=bool for k in ['reverse','vertical','hold']):raise ValueError('Expected a boolean')
    if type(cfg.get('ease',False))!=bool and cfg['ease'] not in ('in','out'):raise ValueError('ease is true, false, in or out')
    if type(cfg.get('blur',0))!=int or not 0<=cfg.get('blur',0)<=100:raise ValueError('Transition motion blur is 0 to 100')
def timed(t,cfg):
    e=cfg.get('ease');return t*t if e=='in' else t*(2-t) if e=='out' else t*t*(3-2*t) if e else t
def passes(t,cfg):
    """Moments to average for motion blur. 100 is a full frame of movement."""
    k=cfg.get('blur',0)/100/cfg['frames']
    return [t] if not k or not 0<t<1 else [min(1.,max(0.,t+k*(i/7-.5))) for i in range(8)]

def spans(p):
    ends={}
    for c in p['clips']:ends[c['track'],c['at']+c['length']]=c
    result=[]
    for right in p['clips']:
        cfg=right.get('transition')
        if cfg is None:continue
        validate(cfg)
        cut=right['at']
        left=ends.get((right['track'],cut))
        if not left or not right['track'].startswith('V'):raise ValueError('Choose the second video clip of a touching pair')
        if left.get('timing') or right.get('timing'):raise ValueError('Reset retiming before adding this transition')
        n=cfg['frames']
        pre={'start':0,'center':n//2,'end':n}[cfg.get('align','center')]
        post=n-pre
        if pre>left['length'] or post>right['length']:raise ValueError('Shorten the transition to fit the clips')
        for c,used,needed in [] if cfg.get('hold') else [(right,right['start'],pre),(left,p['media'][left['media']]['frames']-left['start']-left['length'],post)]:
            if p['media'][c['media']]['kind']!='image' and used<needed:
                raise ValueError(f"Insufficient source handles. Need {pre} head frames and {post} tail frames. Trim before joining, or turn on hold to repeat the edge frame.")
        if any(t==right['track'] and a<cut+post and b>cut-pre for t,a,b,*_ in result):raise ValueError('Overlapping transitions')
        result.append((right['track'],cut-pre,cut+post,left,right,cfg))
    return result

def average_zoom(im,k,speed):
    from .visual import average
    n=1+round(8*speed);return average(zoom(im,k*(1-.09*speed*(i/n))) for i in range(n))

SMOOTH=('Cross Dissolve','Additive Dissolve','Film Dissolve','Dip to Black','Dip to White','Blur Dissolve','Flash')
TRAVEL={n:i for i,n in enumerate(('Push','Slide','Whip Pan','Split','Cross Zoom','Smooth Zoom','Spin','3D Flip','Glitch','Liquid Distortion','Glass Refraction','Linear Wipe','Radial Wipe','Clock Wipe','Iris Round','Iris Diamond','Checkerboard','Venetian Blinds','Gradient Wipe'),1)}
def on_card(cfg):
    """Transitions that also exist for the graphics card. All of them do, but new ones may start on the processor."""
    return cfg['name']=='Shader transition' or cfg['name'] in SMOOTH or cfg['name'] in TRAVEL
def combine_gpu(g,first,last,t,cfg):
    """combine() for textures. Returns a new texture."""
    size=first.size;w,h=size;t=min(1.,max(0.,t));moments=passes(t,cfg)
    if len(moments)>1:
        total=None
        for m in moments:
            one=combine_gpu(g,first,last,m,dict(cfg,blur=0));out=g.run('gather' if total else 'start',one,size,aux=total,a=(1/len(moments),));g.give(one)
            if total:g.give(total)
            total=out
        return total
    t=timed(t,cfg)
    name=cfg['name']
    if name=='Shader transition':
        from .shaders import mix_gpu
        return mix_gpu(g,first,last,t,cfg)
    if name in TRAVEL:return g.run('travel',first.tex(),size,aux=last.tex(),a=(t,TRAVEL[name],max(.0001,cfg.get('soft',0)*.004),bool(cfg.get('reverse'))),b=(bool(cfg.get('vertical')),))
    mode={'Additive Dissolve':1,'Film Dissolve':2,'Dip to Black':3,'Dip to White':3,'Flash':4}.get(name,0)
    out=g.run('shift',first.tex(),size,aux=last.tex(),a=(t,mode,4*t*(1-t),1 if name=='Dip to White' else 0),b=(round(t*w)/w,0,0,0));s=4*t*(1-t)*w*.035
    if name=='Blur Dissolve' and s>.05:soft=g.blur(out,s);g.give(out);out=soft
    return out
def combine(first,last,t,cfg):
    name=cfg['name']
    if t<=0:return first
    if t>=1:return last
    moments=passes(t,cfg)
    if len(moments)>1:
        from .visual import average
        return average(combine(first,last,m,dict(cfg,blur=0)).convert('RGB') for m in moments)
    if name=='Shader transition':
        from .shaders import mix
        return mix(first,last,timed(t,cfg),cfg)
    if cfg.get('vertical') and name in TRAVEL:
        turn=Image.Transpose.TRANSPOSE;return combine(first.transpose(turn),last.transpose(turn),t,dict(cfg,vertical=False)).transpose(turn)
    t=timed(t,cfg)
    if cfg.get('reverse'):
        return ImageOps.mirror(combine(ImageOps.mirror(first),ImageOps.mirror(last),t,dict(cfg,reverse=False,ease=False)))
    w,h=first.size
    pulse=4*t*(1-t)
    def blend(a,b):return Image.blend(a,b,t)
    if name=='Cross Dissolve':return blend(first,last)
    if name=='Additive Dissolve':
        return ImageChops.add(Image.blend(Image.new('RGB',(w,h)),first,(1-t)**.5),Image.blend(Image.new('RGB',(w,h)),last,t**.5))
    if name=='Film Dissolve':
        return image(np.sqrt((1-t)*np.asarray(first,dtype='f')**2+t*np.asarray(last,dtype='f')**2))
    if name.startswith('Dip'):
        return Image.blend(first if t<.5 else last,Image.new('RGB',(w,h),name.split()[-1]),1-abs(2*t-1))
    if name=='Blur Dissolve':return blend(first,last).filter(ImageFilter.GaussianBlur(pulse*w*.035))
    if name in ('Push','Slide','Whip Pan'):
        x=round(t*w)
        result=first.copy() if name=='Slide' else ImageChops.offset(first,-x,0)
        result.paste(last,(w-x,0))
        if name=='Whip Pan':
            from .visual import average
            return average(ImageChops.offset(result,round(i*pulse*w*.018),0) for i in range(-5,6))
        return result
    if name=='Split':
        result=last.copy()
        gap=round(w*t/2)
        result.paste(first.crop((0,0,w//2,h)),(-gap,0))
        result.paste(first.crop((w//2,0,w,h)),(w//2+gap,0))
        return result
    if name=='Cross Zoom':return blend(zoom(first,1-.65*t),zoom(last,1+.7*(1-t)))
    if name=='Smooth Zoom':
        # Both pictures move at one continuous, eased speed. The blur follows that speed.
        e=t*t*t*(t*(6*t-15)+10);speed=30*t*t*(1-t)*(1-t)/1.875
        a=average_zoom(first,1/(1+1.6*e),speed) if t<.62 else None;b=average_zoom(last,1/(1+1.2*(1-e)),speed) if t>.38 else None
        return a if b is None else b if a is None else Image.blend(a,b,(t-.38)/.24)
    if name=='Spin':return zoom(blend(first,last),1-.34*pulse).rotate(360*t,resample=Image.Resampling.BILINEAR)
    if name=='3D Flip':
        side=first if t<.5 else last
        # Perspective projection of a centered card rotating around its vertical axis.
        theta=np.pi*(t if t<.5 else t-1)
        co=max(.0001,np.cos(theta));si=np.sin(theta)
        x=np.linspace(-1,1,w,dtype='f')
        u=x/np.maximum(.0001,co+x*si*.35)
        valid=np.abs(u)<=1
        result=Image.new('RGB',(w,h))
        if valid.any():
            columns=np.where(valid)[0]
            sub=side.load()
            for j in columns:
                height=max(1,int(h/(1-u[j]*si*.35)))
                sx=min(w-1,max(0,int((u[j]+1)*.5*w)))
                result.paste(side.crop((sx,0,sx+1,h)).resize((1,height)),(int(j),(h-height)//2))
        return result
    if name=='Flash':return Image.blend(blend(first,last),Image.new('RGB',(w,h),'white'),pulse**4)
    out=Image.new('RGB',(w,h))
    for row in range(0,h,192):
        stop=min(h,row+192)
        y,x=np.mgrid[row:stop,:w].astype('f')
        x=(x+.5)/w;y=(y+.5)/h
        dx=x-.5;dy=y-.5
        if name=='Linear Wipe':d=x
        elif name=='Radial Wipe':d=np.hypot(x,y)/1.415
        elif name=='Clock Wipe':d=np.arctan2(dx,-dy)%(2*np.pi)/(2*np.pi)
        elif name=='Iris Round':d=np.hypot(dx,dy)*1.414
        elif name=='Iris Diamond':d=np.abs(dx)+np.abs(dy)
        elif name=='Checkerboard':d=((np.floor(x*10)+np.floor(y*8))%2+x*10%1)*.5
        elif name=='Venetian Blinds':d=y*12%1
        elif name=='Gradient Wipe':d=(x+y+.14*np.sin(y*18+x*16)+.14)/2.28
        else:
            if name=='Glitch':
                xx=x+pulse*.15*np.sin(np.floor(y*21)*42+round(t*10))
                yy=y
            elif name=='Liquid Distortion':
                xx=x+pulse*.07*np.sin(y*14+t*12);yy=y+pulse*.058*np.sin(x*18-t*15)
            elif name=='Glass Refraction':
                xx=x+pulse*(x*13%1-.5)*.18;yy=y+pulse*.03*np.cos(x*83)
            else:raise ValueError('Unknown transition')
            ix=np.clip((xx*w).astype(int),0,w-1);iy=np.clip((yy*h).astype(int),0,h-1)
            tile=blend(Image.fromarray(np.asarray(first)[iy,ix]),Image.fromarray(np.asarray(last)[iy,ix]))
            out.paste(tile,(0,row));continue
        width=max(.0001,cfg.get('soft',0)*.004)
        mask=image(255*np.clip(.5+(t-d)/width,0,1))
        region=(0,row,w,stop)
        out.paste(Image.composite(last.crop(region),first.crop(region),mask),(0,row))
    return out
