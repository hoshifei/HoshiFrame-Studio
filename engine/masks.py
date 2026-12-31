from PIL import Image, ImageDraw,ImageFilter,ImageChops

def validate(v):
    if not v:return
    if v['shape'] not in ('Rectangle','Ellipse') or type(v['invert'])!=bool:raise ValueError('Unsupported mask')
    for k in ['x','y','width','height','feather']:
        if type(v[k])!=int or not (0 if k not in ('width','height') else 1)<=v[k]<=1000:raise ValueError('Invalid mask dimensions')

def apply(im,v):
    if not v:return im
    w,h=im.size
    x,y=v['x']*w/1000,v['y']*h/1000
    a,b=v['width']*w/2000,v['height']*h/2000
    mask=Image.new('L',im.size,255 if v['invert'] else 0)
    draw=ImageDraw.Draw(mask)
    (draw.ellipse if v['shape']=='Ellipse' else draw.rectangle)((x-a,y-b,x+a,y+b),fill=0 if v['invert'] else 255)
    if v['feather']:mask=mask.filter(ImageFilter.GaussianBlur(min(w,h)*v['feather']/1000))
    out=im.convert('RGBA')
    out.putalpha(ImageChops.multiply(mask,out.getchannel('A')))
    return out
