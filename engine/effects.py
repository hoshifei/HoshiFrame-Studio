from PIL import Image,ImageFilter,ImageOps,ImageChops,ImageEnhance
import numpy as np
from functools import lru_cache

NAMES=('Sharpen','Bloom','Vignette','Pixelate','Median denoise','Grain','Exposure','Warmth','Cool tone','Monochrome','Mirror','Wipe in','Slide in','Dissolve in','Flip vertical','Gaussian blur','Tint','Crop edges')

from . import shaders
from .visual import EXTRA,extra
from . import fx,fx_old
NAMES=NAMES+EXTRA

def check_stack(items):
    if type(items)!=list or len(items)>16:raise ValueError('Up to 16 effects per clip')
    for item in items:
        if set(item)-{'name','amount','enabled','keys','params','pkeys','code','files'} or not {'name','amount','enabled'}<=item.keys() or item['name'] not in NAMES+fx.NEW or type(item['enabled'])!=bool or type(item['amount'])!=int or not 0<=item['amount']<=100:
            raise ValueError('Invalid effect')
        fx.check(item)

        for k,v in item.get('keys',{}).items():
            if not k.isdigit() or type(v)!=int or not 0<=v<=100:raise ValueError('Invalid effect automation')

@lru_cache(3)
def vignette(w,h):
    x=np.linspace(-1,1,w,dtype='f')
    y=np.linspace(-1,1,h,dtype='f')[:,None]
    return Image.fromarray((255*np.clip(1.2-.65*(x*x+y*y),0,1)).astype('uint8'))



def apply(im,c,x,w):
    return apply_to(fx.Pic(im),c,x,w).pil()

def apply_to(pic,c,x,w):
    """Run the stack on a Pic. w is the full clip width in output pixels."""
    for item in c.get('effects',[]):
        if not item['enabled']:continue
        if item['name']=='Custom shader':shaders.effect(pic,item,x,c,w);continue
        if item.get('params') is not None:
            fx.run(pic,item,x+c['start'],w);continue
        value=item['amount']
        if item.get('keys'):
            keys=sorted((int(i),v) for i,v in item['keys'].items())
            value=round(np.interp(x+c['start'],*zip(*keys)))
        if not value:continue
        if pic.g and item['name']=='Gaussian blur':pic.set(pic.g.blur(pic.tex(),value/100*w*.025))
        elif pic.g and item['name'] in fx_old.CARD:pic.set(fx_old.run(pic.g,pic.tex(),item['name'],value,c,x,w))
        else:pic.cpu(lambda im:single(im,item['name'],value,c,x,w))
    return pic

def single(im,name,value,c,x,w):
    """One effect from the older one-amount catalog."""
    a=value/100
    if name in EXTRA:return extra(im,name,a,x+c['start'])
    if name=='Dissolve in':
        im=im.convert('RGBA')
        alpha=min(1,x/max(1,min(value,c['length']-1)))
        im.putalpha(im.getchannel('A').point(lambda v:round(v*alpha)))
        return im
    if name=='Flip vertical':
        im=ImageOps.flip(im)
        return im
    if name=='Gaussian blur':
        im=im.filter(ImageFilter.GaussianBlur(a*w*.025))
        return im
    if name=='Crop edges':
        dx,dy=int(im.width*a*.4),int(im.height*a*.4)
        im=im.crop((dx,dy,im.width-dx,im.height-dy)).resize(im.size)
        return im
    if name in ('Wipe in','Slide in'):
        t=min(1,x/max(1,min(value,c['length']-1)))
        if t<1:
            im=im.convert('RGBA')
            result=Image.new('RGBA',im.size)
            if name=='Slide in':result.paste(im,(round((t-1)*im.width),0))
            else:result.paste(im.crop((0,0,round(t*im.width),im.height)),(0,0))
            im=result
        return im
    if name=='Mirror':
        im=ImageOps.mirror(im)
        return im
    rgb=im.convert('RGB')
    if name=='Sharpen':other=rgb.filter(ImageFilter.UnsharpMask(radius=max(.5,w/800),percent=250))
    elif name=='Bloom':other=ImageChops.screen(rgb,rgb.filter(ImageFilter.GaussianBlur(w*.008)))
    elif name=='Vignette':other=Image.composite(rgb,Image.new('RGB',rgb.size),vignette(*rgb.size))
    elif name=='Pixelate':
        n=max(8,110-value)
        other=rgb.resize((n,max(1,n*rgb.height//rgb.width)),Image.Resampling.BOX).resize(rgb.size,Image.Resampling.NEAREST)
        a=1
    elif name=='Median denoise':other=rgb.filter(ImageFilter.MedianFilter(3))
    elif name=='Grain':
        rng=np.random.default_rng(c['start']+x)
        grid=rng.integers(80,177,(180,320),dtype=np.uint8)
        noise=Image.fromarray(grid).resize(rgb.size,Image.Resampling.NEAREST)
        other=ImageChops.add(rgb,noise.convert('RGB'),offset=-128)
    elif name=='Tint':other=rgb.point([min(255,round(i*k)) for k in (1.1,.75,1.15) for i in range(256)])
    elif name=='Exposure':other=ImageEnhance.Brightness(rgb).enhance(2)
    elif name=='Monochrome':other=ImageOps.grayscale(rgb).convert('RGB')
    else:
        factors=(1.18,1,.82) if name=='Warmth' else (.82,1,1.18)
        other=rgb.point([min(255,round(i*k)) for k in factors for i in range(256)])
    result=Image.blend(rgb,other,a)
    if im.mode=='RGBA':result.putalpha(im.getchannel('A'))
    return result

def scopes(frame):
    rgb=np.asarray(frame.resize((256,144)),dtype=np.int32)
    r,g,b=rgb.transpose(2,0,1)
    y=(54*r+183*g+19*b)//256
    x=np.broadcast_to(np.arange(256),y.shape)
    def plot(i,j):
        bins=np.bincount((np.clip(255-j,0,255)*256+np.clip(i,0,255)).ravel(),minlength=65536)
        return np.clip(72*np.log1p(bins.reshape(256,256)),0,255).astype('uint8')
    waveform=plot(x,y)
    vector=plot(128+(b-y)*55//100,128+(r-y)*63//100)
    parade=np.stack([plot((x+256*i)//3,ch) for i,ch in enumerate([r,g,b])],axis=-1)
    hist=np.array([np.bincount(c.ravel(),minlength=256) for c in [r,g,b]])
    heights=255*np.log1p(hist)/np.log1p(hist.max())
    chart=((np.arange(255,-1,-1)[:,None,None]<heights.T[None,:,:])*200).astype('uint8')
    return [Image.fromarray(v).convert('RGB') for v in (chart,parade,waveform,vector)]
