"""Original deterministic SDR spatial effects. Coordinate fields are normalized."""
from PIL import Image,ImageFilter,ImageOps,ImageChops,ImageEnhance
import numpy as np
import math

GROUPS={
 'Optics':['Box blur','Directional blur','Radial blur','Zoom blur','Aperture blur','Detail sharpen'],
 'Grade':['Brightness / contrast','Hue rotation','Saturation','RGB curve','Levels','Color balance','Vibrance','Three-way grade','Invert','Shadow lift','Highlight recovery','Gamma','Solarize'],
 'Light':['Glow','Lens flare','Light rays','Light sweep','Light leak','Halation'],
 'Distort':['Wave','Ripple','Twirl','Bulge','Luminance displacement','Barrel lens','Chromatic aberration','RGB split','Digital glitch','VHS'],
 'Stylize':['Posterize','Edges','Emboss','Ink cartoon','Halftone','Mosaic tiles','Pencil sketch','Oil daubs','Threshold'],
 'Composite':['Drop shadow','Outer glow','Green key','Luma key','Liquid Glass']}
EXTRA=tuple(n for names in GROUPS.values() for n in names)

def image(arr):
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

def zoom(im,k):
    w,h=im.size
    return im.transform(im.size,Image.Transform.AFFINE,(k,0,(1-k)*w/2,0,k,(1-k)*h/2),Image.Resampling.BILINEAR)

def average(seq):
    result=next(seq)
    for i,frame in enumerate(seq,2):result=Image.blend(result,frame,1/i)
    return result

def extra(im,name,a,f):
    rgb=im.convert('RGB')
    w,h=im.size
    mx=max(w,h)
    unit=max(1,mx/240)
    alpha=im.getchannel('A') if im.mode=='RGBA' else Image.new('L',im.size,255)
    def finish(other,mix=a):
        result=Image.blend(rgb,other.convert('RGB'),float(mix))
        if im.mode=='RGBA':result.putalpha(alpha)
        return result
    if name=='Box blur':return finish(rgb.filter(ImageFilter.BoxBlur(unit*a*7)),1)
    if name=='Directional blur':
        return finish(average(ImageChops.offset(rgb,round(i*unit*a),round(i*unit*a*.42)) for i in range(-6,7)),1)
    if name=='Radial blur':
        return finish(average(rgb.rotate(i*a*2,resample=Image.Resampling.BILINEAR) for i in range(-5,6)),1)
    if name=='Zoom blur':return finish(average(zoom(rgb,1-i*.03*a) for i in range(10)),1)
    if name=='Aperture blur':
        # Sample a disk with a golden-angle spiral.
        r=unit*a*7
        return finish(average(ImageChops.offset(rgb,round(r*math.sqrt(i/21)*math.cos(i*2.4)),round(r*math.sqrt(i/21)*math.sin(i*2.4))) for i in range(22)),1)
    if name=='Detail sharpen':return finish(rgb.filter(ImageFilter.SHARPEN))
    if name=='Brightness / contrast':return finish(ImageEnhance.Contrast(ImageEnhance.Brightness(rgb).enhance(1.14)).enhance(1.45))
    if name=='Hue rotation':
        hue,sat,v=rgb.convert('HSV').split()
        return finish(Image.merge('HSV',(hue.point([(i+round(a*200))%256 for i in range(256)]),sat,v)),1)
    if name=='Saturation':return finish(ImageEnhance.Color(rgb).enhance(2.4))
    if name=='Invert':return finish(ImageOps.invert(rgb))
    if name=='Solarize':return finish(ImageOps.solarize(rgb,125))
    if name=='Gamma':return finish(rgb.point(lambda x:255*(x/255)**.55))
    if name=='RGB curve':return finish(rgb.point([round(255*(3*x*x-2*x*x*x)) for channel in range(3) for x in np.linspace(0,1,256)]))
    if name=='Levels':return finish(rgb.point(lambda x:(x-34)*255/188))
    if name=='Posterize':return finish(ImageOps.posterize(rgb,max(1,7-round(a*6))),1)
    if name=='Edges':return finish(rgb.filter(ImageFilter.FIND_EDGES))
    if name=='Emboss':return finish(rgb.filter(ImageFilter.EMBOSS))
    if name=='Oil daubs':return finish(ImageOps.posterize(rgb,4).filter(ImageFilter.ModeFilter(5)))
    if name=='Ink cartoon':
        ink=rgb.convert('L').filter(ImageFilter.FIND_EDGES).point(lambda v:0 if v>38 else 255)
        return finish(ImageChops.multiply(ImageOps.posterize(rgb.filter(ImageFilter.MedianFilter(3)),3),ink.convert('RGB')))
    if name=='Threshold':return finish(rgb.convert('L').point(lambda v:255 if v>a*255 else 0),1)
    if name=='Pencil sketch':
        gray=rgb.convert('L')
        return finish(image(np.asarray(gray,dtype='f')*255/np.maximum(1,np.asarray(gray.filter(ImageFilter.GaussianBlur(unit*2))))))
    if name=='RGB split':
        r,g,b=rgb.split()
        d=max(1,round(a*unit*5))
        return finish(Image.merge('RGB',(ImageChops.offset(r,d,0),g,ImageChops.offset(b,-d,0))),1)
    if name=='Chromatic aberration':
        r,g,b=rgb.split()
        return finish(Image.merge('RGB',(zoom(r,1-.06*a),g,zoom(b,1+.06*a))),1)
    if name in ('Drop shadow','Outer glow'):
        matte=alpha.filter(ImageFilter.GaussianBlur(unit*3))
        base=Image.new('RGBA',im.size)
        shadow=Image.new('RGBA',im.size,'black' if name=='Drop shadow' else '#ceb0ff')
        shadow.putalpha(matte.point(lambda v:v*a))
        offset=round(unit*4) if name=='Drop shadow' else 0
        base.alpha_composite(shadow,(offset,offset))
        base.alpha_composite(im.convert('RGBA'))
        return base
    if name=='Light rays':
        highlights=rgb.point(lambda v:(v-175)*3)
        rays=average(zoom(highlights,1-i*.044) for i in range(14))
        return finish(ImageChops.screen(rgb,rays))
    if name in ('Glow','Halation'):
        bright=rgb.convert('L').point(lambda v:(v-135)*2.2)
        halo=bright.filter(ImageFilter.GaussianBlur(unit*3))
        if name=='Halation':
            halo=ImageChops.subtract(halo,bright)
            color=ImageOps.colorize(halo,'black','#ff4b1c')
        else:color=halo.convert('RGB')
        return finish(ImageChops.screen(rgb,color))
    if name in ('Three-way grade','Vibrance','Shadow lift','Highlight recovery','Color balance','Green key','Luma key'):
        arr=np.asarray(rgb,dtype=np.float32)
        lum=arr.mean(axis=2,keepdims=True)/255
        if name in ('Green key','Luma key'):
            val=arr[:,:,1]-np.maximum(arr[:,:,0],arr[:,:,2]) if name=='Green key' else 255-lum[:,:,0]*255
            mask=image(np.asarray(alpha)*np.clip((180-140*a-val)/20,0,1))
            rgb.putalpha(mask)
            return rgb
        if name=='Color balance':v=arr+np.array([22,-20,13],dtype='f')
        elif name=='Vibrance':
            v=arr+(arr-lum*255)*(1-np.ptp(arr,axis=2,keepdims=True)/255)*1.45
        elif name=='Shadow lift':v=arr+76*(1-lum)**3
        elif name=='Highlight recovery':v=arr-80*lum**3
        else:v=arr+(1-lum)**2*[-8,9,40]+lum**2*[30,13,-14]+lum*(1-lum)*[18,-43,14]
        return finish(image(v))
    # Limit scratch arrays independently of sequence size.
    source=np.asarray(rgb)
    out=Image.new('RGB',rgb.size)
    for row in range(0,h,192):
        stop=min(h,row+192)
        yy,xx=np.mgrid[row:stop,0:w].astype(np.float32)
        x=xx/max(1,w-1);y=yy/max(1,h-1)
        dx=x-.5;dy=y-.5
        r=np.hypot(dx,dy)
        def sample(u,v):
            return source[np.clip(np.rint(v*(h-1)).astype(int),0,h-1),np.clip(np.rint(u*(w-1)).astype(int),0,w-1)]
        tile=source[row:stop].astype('f')
        if name=='Wave':arr=sample(x+a*.065*np.sin(y*24+f*.14),y)
        elif name=='Ripple':
            shift=.045*a*np.sin(65*r-f*.25)/(r+.01)
            arr=sample(x+dx*shift,y+dy*shift)
        elif name=='Twirl':
            theta=3*a*np.maximum(0,1-r*2)
            arr=sample(.5+dx*np.cos(theta)-dy*np.sin(theta),.5+dy*np.cos(theta)+dx*np.sin(theta))
        elif name=='Bulge':
            k=1-.85*a*np.maximum(0,1-4*r*r)
            arr=sample(.5+k*dx,.5+k*dy)
        elif name=='Barrel lens':
            k=1+1.3*a*r*r
            arr=sample(.5+k*dx,.5+k*dy)
        elif name=='Luminance displacement':
            val=(tile.mean(axis=2)/255-.5)*a*.19
            arr=sample(x+val,y-val)
        elif name=='Digital glitch':
            band=np.sin(np.floor(y*24)*23+f)
            arr=sample((x+np.where(band>.4,band*a*.16,0))%1,y)
        elif name=='VHS':
            arr=sample(x+.018*a*np.sin(y*82+f*.6),y)*(1-(yy%3==0)[:,:,None]*.34*a)
        elif name=='Mosaic tiles':
            u,v=x*12,y*8
            arr=sample((u.astype(int)+.5)/12,(v.astype(int)+.5)/8)*np.where(((u%1)<.09)|((v%1)<.09),.4,1)[:,:,None]
            arr=tile*(1-a)+a*arr
        elif name=='Liquid Glass':
            k=np.sqrt(np.maximum(0,1-6*r*r))
            refracted=sample(.5+dx*(1-a*.45*k),.5+dy*(1-a*.45*k))
            shine=np.exp(-180*(dx+dy+.29)**2)*110+np.exp(-5000*(r-.40)**2)*130
            arr=np.where((r<.41)[:,:,None],refracted*.92+a*(shine[:,:,None]+[10,18,38]),tile)
        elif name=='Halftone':
            dots=np.hypot(x*35%1-.5,y*25%1-.5)
            arr=tile*(1-a)+a*255*(dots<np.sqrt(tile.mean(axis=2)/650))[:,:,None]
        elif name in ('Lens flare','Light sweep','Light leak'):
            if name=='Lens flare':
                dist=np.hypot(x-.24,y-.31)
                light=260*np.exp(-dist*14)+70*np.exp(-1500*(dist-.19)**2)+50*np.exp(-2000*(y-.31)**2)
                color=[1,.8,.46]
            elif name=='Light sweep':
                light=185*np.exp(-100*(x-.32*y+.35-(f%90)/60)**2);color=[.82,.9,1]
            else:
                light=240*np.exp(-5*x)*(1+.27*np.sin(y*9+f*.08));color=[1,.42,.24]
            arr=tile+a*light[:,:,None]*color
        else:raise ValueError('Unknown operation')
        out.paste(image(arr),(0,row))
    return finish(out,1)
