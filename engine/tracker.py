"""Local normalized patch tracking. Confidence gates stop rather than silently drifting."""
import numpy as np
from PIL import Image,ImageFilter,ImageDraw,ImageChops
from .media import Render
from .project import end
from .art import at
from .timing import rate

def follow(p,layer_id,start,count,abort=None,progress=None):
    target=next((item for item in p.get('layers',[]) if item['id']==layer_id),None)
    if not target or type(start)!=int or type(count)!=int or not 2<=count<=360 or not target['at']<=start<target['at']+target['length']:
        raise ValueError('Select an active layer and 2–360 frames')
    v=at(target,start,rate(p))
    scene=dict(p,layers=[],tones=[],captions=[])
    stop=min(start+count,end(scene),target['at']+target['length'])
    if start+2>stop:raise ValueError('No underlying video in range')
    render=Render()
    w=min(528,p['w'],round(528*p['w']/p['h']))
    h=round(w*p['h']/p['w'])
    x,y=round(v['x']*w/1000),round(v['y']*h/1000)
    radius=max(4,min(w,h)//26);search=max(10,min(w,h)//12)
    result=[];score=1.
    for f in range(start,stop):
        if abort and abort.is_set():return []
        gray=np.asarray(render.picture(scene,f,w).convert('L'),dtype='f')
        if f==start:
            if not (radius<=x<w-radius and radius<=y<h-radius):raise ValueError('Start farther from the frame edge')
            original=gray[y-radius:y+radius+1,x-radius:x+radius+1].copy()
            template=original.copy()
            if original.std()<6:raise ValueError('Choose a point with more texture or contrast')
        else:
            x0=max(0,x-search-radius);y0=max(0,y-search-radius)
            patch=gray[y0:y+search+radius+1,x0:x+search+radius+1]
            blocks=np.lib.stride_tricks.sliding_window_view(patch,template.shape)
            centered=blocks-blocks.mean(axis=(2,3),keepdims=True)
            ref=template-template.mean()
            corr=(centered*ref).sum(axis=(2,3))/np.maximum(1,np.sqrt((centered**2).sum(axis=(2,3))*(ref**2).sum()))
            j,i=np.unravel_index(corr.argmax(),corr.shape)
            score=float(corr[j,i])
            if score<.72:break
            x=int(x0+i+radius);y=int(y0+j+radius)
            template=.55*original+.45*blocks[j,i]
        result.append([f,round(x*1000/w),round(y*1000/h),round(score,3)])
        if progress:progress(round(100*(f-start+1)/(stop-start)))
    return result

def key_ops(p,layer_id,points):
    target=next(item for item in p['layers'] if item['id']==layer_id)
    keys={k:dict(v) for k,v in target['keys'].items()}
    for f,x,y,_ in points:
        for k,v in [('x',x),('y',y)]:keys.setdefault(k,{})[str(f-target['at'])]=v
    return dict(action='layer',mode='set',id=layer_id,properties=dict(keys=keys))
