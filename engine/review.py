"""Automatic checks of a finished range and small previews. Findings are measured, not judged."""
import hashlib,json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from . import art,mockup,motion
from .project import end
from .timing import rate

def camera_map(d,W,H):
    """Matrix from the flat picture to the frame for one evaluated camera."""
    M=motion.homography(W,H,d.get('rx',0),d.get('ry',0),-d['rotation'],max(.01,d.get('scale',100)/100));back=np.array([[1,0,W*d['x']/1000],[0,1,H*d['y']/1000],[0,0,1]])@np.linalg.inv(M)@np.array([[1,0,-W/2],[0,1,-H/2],[0,0,1]]);return np.linalg.inv(back)
def move(M,points):
    q=np.c_[np.asarray(points,'f'),np.ones(len(points))]@M.T;return q[:,:2]/q[:,2:]
def corners(d,size,W,H,box=None):
    """Four corners of a layer picture, or of a part of it, in frame pixels before the camera."""
    w,h=size;x0,y0,x1,y1=box or (0,0,w,h);turn=0 if 'mesh' in d else d['rotation'];M=np.linalg.inv(motion.placed((w,h),W*d['x']/1000,H*d['y']/1000,d.get('rx',0),d.get('ry',0),turn,1));return move(M,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
def seen(p,f,W,H):
    """Visible layers at a frame: (layer, evaluated values, corners after all cameras above it, zoom)."""
    layers=p.get('layers',[]);ids={v['id']:v for v in layers};fps=rate(p);out=[]
    for v in layers:
        if v['kind'] in ('Group','Adjustment') or not motion.shown(v,f,ids):continue
        d=art.at(v,f,fps)
        if v['kind']=='Camera':
            if v.get('target'):
                from .aim import follow
                d=follow(p,v,d,f,fps,W,H)
            M=camera_map(d,W,H);out=[(a,b,move(M,q),z*d.get('scale',100)/100) for a,b,q,z in out];continue
        if d.get('parent'):motion.world(v,d,f,fps,ids,W/H)
        if d['opacity']<8:continue
        zoom=d.get('scale',100)/100;w,h=max(2,d['width']*W/1000*zoom),max(2,d['height']*H/1000*zoom);box=None
        if v['kind']=='Bubble':h=w
        if v['kind']=='Text':
            im=art.face_of(Flat(W,H),v,dict(d,color='#ffffff',size=d['size']) if d.get('size') else dict(d,color='#ffffff'),p,f,None,round(w),round(h),1,zoom,(0,0));box=im.getchannel('A').getbbox();h=im.height
            if not box:continue
        out.append((v,d,corners(d,(w,h),W,H,box),zoom))
    return out
class Flat:
    """Only the size of a picture. Enough to lay out text."""
    g=None
    def __init__(self,W,H):self.size=(W,H)
def area(q):
    x,y=q[:,0],q[:,1];return abs(float(np.dot(x,np.roll(y,1))-np.dot(y,np.roll(x,1))))/2
def covers(q,W,H,slack=2.):
    """True when the quad reaches over all four corners of the frame."""
    side=np.sign(np.cross(np.r_[q[1]-q[0],0],np.r_[q[2]-q[1],0])[2]) or 1
    for c in ((0,0),(W,0),(W,H),(0,H)):
        for a,b in zip(q,np.roll(q,-1,axis=0)):
            e=b-a
            if side*(e[0]*(c[1]-a[1])-e[1]*(c[0]-a[0]))<-slack*np.hypot(*e):return False
    return True
def check(p,start=0,stop=None,cancel=None,render=None):
    """Findings for a range. Pictures are sampled, so a problem between samples can be missed."""
    from .media import Render,mix,samples,RATE
    stop=end(p) if stop is None else stop
    if type(start)!=int or type(stop)!=int or not 0<=start<stop<=end(p):raise ValueError(f'The range must be inside 0 to {end(p)}.')
    found=[];fps=rate(p);W=540 if p['h']>p['w'] else 960;W=min(W,p['w']);H=round(W*p['h']/p['w'])
    def note(code,level,text,f,**more):
        old=next((v for v in found if v['code']==code and v.get('id')==more.get('id') and v.get('with')==more.get('with')),None)
        if old:old['frames'][1]=max(old['frames'][1],f)
        elif len(found)<80:found.append(dict(code=code,level=level,message=text,frames=[f,f],**more))
    for k,m in p['media'].items():
        uses=[c for c in p['clips'] if c['media']==k and c['at']<stop and c['at']+c['length']>start]
        if uses and not Path(m['path']).is_file():note('missing_media','error','The file '+Path(m['path']).name+' is missing.',uses[0]['at'],id=k)
    layers=[v for v in p.get('layers',[]) if v['enabled'] and v['at']<stop and v['at']+v['length']>start]
    from .fonts import missing
    for v in layers:
        name=(v.get('code') or {}).get('font') if v['kind']=='Code' else v.get('font')
        if missing(name):note('missing_font','warning',f'The font {name} is not on this computer. The standard font is used.',v['at'],id=v['id'])
    marks={start+(stop-1-start)*i//23 for i in range(24)}|{max(start,min(stop-1,v['at']+int(v['length']*u))) for v in layers if v['kind'] in ('Text','Camera','Code') for u in (.5,.95)}
    for v in layers:
        if v['kind']=='Camera':marks|={f for q in v['keys'].values() for f in (v['at']+int(n) for n in q) if start<=f<stop}
    marks=sorted(marks);marks=marks[::math.ceil(len(marks)/160)];small=min(W,H)
    for f in marks:
        if cancel is not None and cancel.is_set():return None
        items=seen(p,f,W,H);texts=[i for i in items if i[0]['kind']=='Text'];name=lambda v:(v.get('name') or v['text'] or v['kind']).replace('\n',' ')[:30]
        for v,d,q,_ in texts:
            low,high=q.min(axis=0),q.max(axis=0);wide=np.maximum(high-low,1);lost=1-float(np.prod(np.clip(np.minimum(high,(W,H))-np.maximum(low,(0,0)),0,None)/wide));entering=f-v['at']<fps*.7 or v['at']+v['length']-f<fps*.7
            if lost>.02 and not entering:note('text_outside','error' if lost>.25 else 'warning',f'{round(100*lost)} % of “{name(v)}” is outside the frame.',f,id=v['id'])
            line=(q[3]-q[0]);tall=float(np.hypot(*line))/max(1,d['text'].count('\n')+1)
            if tall<small*.016:note('text_small','warning',f'“{name(v)}” is about {tall/small*100:.1f} % of the frame. Small screens may not show it.',f,id=v['id'])
        for i,(a,_,q,_) in enumerate(texts):
            for b,_,r,_ in texts[i+1:]:
                lap=np.clip(np.minimum(q.max(axis=0),r.max(axis=0))-np.maximum(q.min(axis=0),r.min(axis=0)),0,None);share=float(np.prod(lap))/max(1,min(area(q),area(r)))
                if share>.12 and a['text']!=b['text']:note('text_overlap','warning',f'“{name(a)}” and “{name(b)}” overlap.',f,id=a['id'],**{'with':b['id']})
        for v,d,q,_ in items:
            if v['kind']=='Code':
                c=d['code'];k=(H if H<=W else W)/1080*d.get('scale',100)/100;size=max(1,c['size']*k)
                if c['size']*(H if H<=W else W)/1080*float(np.hypot(*(q[1]-q[0])))/max(1,d['width']*W/1000)<small*.013:note('text_small','warning','The code text is very small.',f,id=v['id'])
                body=mockup.state(c,d['time'])[0];wide=motion.face(c['font'],40).getlength('M')/40*size;room=(d['width']*W/1000*d.get('scale',100)/100)/wide-(5 if c['numbers'] else 2);long_=max((len(r.replace('\t','    ')) for r in body.split('\n')),default=0)
                if long_>room:note('code_cut','warning',f'Code lines up to {long_} characters do not fit. About {int(room)} are visible.',f,id=v['id'])
        if any(v['kind']=='Camera' for v in layers):
            # A background that would fill the frame without the camera should also fill it with the camera.
            backs=[(v,q) for v,d,q,_ in items if v['kind'] in ('Gradient','Rectangle','Image','Sequence') and v['width']>=990 and v['height']>=990 and not v['keys'].get('width')]
            if backs and not any(covers(q,W,H) for _,q in backs) and not any(c['track'][0]=='V' and c['at']<=f<c['at']+c['length'] for c in p['clips']):note('camera_border','error','The camera shows the edge of the background.',f,id=backs[0][0]['id'])
    render=render or Render();blank=[]
    for f in marks[::max(1,len(marks)//24)]:
        if cancel is not None and cancel.is_set():return None
        try:im=np.asarray(render.picture(p,f,min(192,p['w'])).convert('RGB'),'f')
        except Exception as exc:note('cannot_render','error','A frame could not be made: '+str(exc)[:100],f);continue
        if im.max()<10:blank.append(f)
    for f in blank:note('empty_frame','warning','The picture is black.',f)
    a=samples(p,start);total=samples(p,stop)-a;peak=0.;clip=[]
    for i in range(0,total,RATE*2):
        if cancel is not None and cancel.is_set():return None
        x=np.abs(mix(p,a+i,min(RATE*2,total-i)));peak=max(peak,float(x.max(initial=0)));hot=np.flatnonzero(x.max(axis=1)>=1.)
        if len(hot)>3:clip.append((start+int((i+hot[0])/RATE*fps),start+int((i+hot[-1])/RATE*fps),len(hot)))
    for lo,hi,n in clip:note('audio_clipping','warning','The sound is too loud and clips. Lower the clip, track or master volume.',lo);note('audio_clipping','',' ',hi)
    if total and peak<.001 and any(p['media'][c['media']]['audio'] for c in p['clips']):note('silent','warning','The range has no audible sound.',start)
    order={'error':0,'warning':1};found.sort(key=lambda v:(order[v['level']],v['frames'][0]))
    return dict(range=[start,stop],findings=found,errors=sum(v['level']=='error' for v in found),peak=round(peak,3),sampled_frames=len(marks),note='Sampled check. It does not judge taste or read meaning.')

# Previews ------------------------------------------------------------------------
def pictures(p,start,stop,count=6,width=240,columns=None,cancel=None,even=True):
    """Labelled frames in one picture: evenly spaced, which also shows motion when the range is short."""
    from .media import Render
    r=Render();r.eager=True;count=max(1,min(count,stop-start));frames=[start+((stop-1-start)*i//(count-1) if count>1 else (0 if stop-start==1 else 0)) for i in range(count)];high=round(width*p['h']/p['w']);cols=columns or (count if p['h']>p['w'] and count<=8 else min(3,count));rows=math.ceil(count/cols);bar=18 if count>1 else 0
    sheet=Image.new('RGB',(cols*width+(cols-1)*4,rows*(high+bar)),'#12131e');pen=ImageDraw.Draw(sheet)
    try:
        for i,f in enumerate(frames):
            if cancel is not None and cancel.is_set():return None
            im=r.picture(p,f,min(p['w'],width)).convert('RGB')
            if im.size!=(width,high):im=im.resize((width,high),Image.LANCZOS)
            x,y=i%cols*(width+4),i//cols*(high+bar);sheet.paste(im,(x,y))
            if bar:pen.text((x+4,y+high+3),f'{f}   {f/rate(p):.2f} s',fill='#cfcfe6')
    finally:r.close()
    return sheet,frames
def key_of(p,*extra):
    files=[]
    for m in p['media'].values():
        try:s=Path(m['path']).stat();files.append((m['path'],s.st_size,s.st_mtime_ns))
        except OSError:files.append(m['path'])
    return hashlib.sha256(json.dumps([p,files,extra],sort_keys=True).encode()).hexdigest()[:32]
def movie(p,folder,start,stop,width,fps=None,quality='Small file',sound=True,cancel=None,progress=lambda n:None,limit=512):
    """A short real export at small size. The same request again returns the same file at once."""
    import threading
    from .encoders import deliver
    from .exporting import QUALITY
    from .resources import trim
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);w=max(64,round(width/2)*2);h=round(w*p['h']/p['w']/2)*2
    if quality not in QUALITY:raise ValueError('Quality is '+', '.join(QUALITY)+'.')
    dest=folder/(key_of(p,start,stop,w,fps,quality,sound)+'.mp4')
    if dest.is_file():dest.touch();return str(dest),True
    q=p if sound else dict(p,master=0)
    if not deliver(q,dest,cancel or threading.Event(),progress,'auto',start,stop,max(400_000,round(w*h*QUALITY[quality])),128000,size=(w,h),fps=fps):return None,False
    trim(folder,limit,[dest]);return str(dest),False
