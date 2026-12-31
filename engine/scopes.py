"""Video scopes: measurements of the picture that is shown. Values are 8 bit gamma RGB, luma and color difference as in Rec. 709."""
import numpy as np

KR,KG,KB=.2126,.7152,.0722
SIDE=256
SKIN=123. # Degrees. Skin of every complexion lies near this line, because blood gives it its hue.
KINDS=('Histogram','Parade','Waveform','Vectorscope')
ABOUT={'Histogram':'How many pixels have each brightness, dark on the left and bright on the right. Bars piled up at an edge mean lost detail.',
'Parade':'Red, green and blue beside each other, from left to right as in the picture. Equal heights in a grey area mean neutral color.',
'Waveform':'Brightness from bottom (black) to top (white), from left to right as in the picture.',
'Vectorscope':'Color without brightness. The angle is the hue and the distance from the center is the saturation. Skin lies along the marked line.'}

def sample(frame,limit=160000):
    """Real pixels of the frame, evenly spaced. Averaging would hide clipped areas."""
    frame=frame if frame.mode=='RGB' else frame.convert('RGB');step=max(1,int(np.ceil((frame.width*frame.height/limit)**.5)))
    return np.asarray(frame if step==1 else frame.resize((max(1,frame.width//step),max(1,frame.height//step)),0)) # 0 takes single pixels.
def luma(a):a=a.astype('f',copy=False);return a[...,0]*KR+a[...,1]*KG+a[...,2]*KB
def chroma(a):
    """Cb and Cr from -0.5 to 0.5."""
    y=luma(a);return (a[...,2]-y)/255/(2*(1-KB)),(a[...,0]-y)/255/(2*(1-KR))
def grid(i,j,w=SIDE,h=SIDE):return np.bincount((j.ravel()*w+i.ravel()),minlength=w*h).reshape(h,w)
LOG=np.log1p(np.arange(4096,dtype='f'))
def glow(count,gain):return np.minimum(1,LOG[np.minimum(count,4095)]*(gain/4))
def point(rgb,zoom=1):
    """Place of a colour in the vectorscope, 0 to 1 from the left and from the top."""
    b,r=chroma(np.array(rgb,dtype='f'));return .5+float(b)*zoom,.5-float(r)*zoom
TARGETS={n:c for n,c in (('R',(191,0,0)),('Yl',(191,191,0)),('G',(0,191,0)),('Cy',(0,191,191)),('B',(0,0,191)),('Mg',(191,0,191)))} # 75 % bars.

v,u=np.mgrid[0:SIDE,0:SIDE].astype('f')/(SIDE-1);u=(u-.5)*2;v=(.5-v)*2
HUES=np.stack([.75+v*.9,.75-u*.2-v*.45,.75+u*.9],-1).clip(.3,1)*255 # The trace has the hue of its place, so a cast is easy to name.
del u,v

def draw(kind,a,gain=1.,zoom=1,color=False):
    """One scope as an RGB array of 256 by 256. gain is the trace brightness."""
    if kind=='Histogram':
        out=np.zeros((SIDE,SIDE,3),'f');rows=np.arange(SIDE,0,-1)[:,None];counts=[np.bincount(a[...,i].ravel(),minlength=256) for i in range(3)];top=max(1,np.sort(np.concatenate([c[1:255] for c in counts]))[-3])
        for i,c in enumerate(counts):out[...,i]=(rows<=np.minimum(SIDE,c/top*SIDE*.92*gain)[None])*190
        return out.astype('uint8')
    h,w=a.shape[:2];x=np.broadcast_to((np.arange(w)*SIDE//w)[None],(h,w))
    if kind=='Parade':
        out=np.zeros((SIDE,SIDE,3),'f');third=SIDE//3;tint=np.array([(255,86,86),(96,240,120),(104,142,255)],'f')
        for i in range(3):out+=glow(grid(x*(third-1)//SIDE+i*third,255-a[...,i].astype(int))*3,gain)[...,None]*tint[i]
        return np.minimum(255,out).astype('uint8')
    if kind=='Waveform':
        if color:return np.stack([255*glow(grid(x,255-a[...,i].astype(int)),gain) for i in range(3)],-1).astype('uint8')
        g=glow(grid(x,255-np.rint(luma(a)).astype(int)),gain);return (g[...,None]*np.array((196,255,214),'f')).astype('uint8')
    b,r=chroma(a);i=np.rint((.5+b*zoom)*(SIDE-1)).astype(int);j=np.rint((.5-r*zoom)*(SIDE-1)).astype(int);ok=(i>=0)&(i<SIDE)&(j>=0)&(j<SIDE);g=glow(grid(i[ok],j[ok]),gain)
    return (g[...,None]*HUES).astype('uint8')

def measure(frame):
    """The same measurements as numbers."""
    a=sample(frame);y=luma(a);b,r=chroma(a);s=np.hypot(b,r);angle=float(np.degrees(np.arctan2(r.mean(),b.mean()))%360);p=lambda q:round(float(np.percentile(y,q))/2.55,1)
    return dict(luma_percent=dict(low=p(1),middle=p(50),high=p(99),average=round(float(y.mean())/2.55,1)),clipped_white_percent=round(float((a.max(-1)>=254).mean())*100,2),crushed_black_percent=round(float((a.max(-1)<=1).mean())*100,2),
        rgb_average=[round(float(v),1) for v in a.reshape(-1,3).mean(0)],saturation_percent=round(float(s.mean())*200,1),color_cast=dict(degrees=round(angle),strength_percent=round(float(np.hypot(b.mean(),r.mean()))*200,1)))
