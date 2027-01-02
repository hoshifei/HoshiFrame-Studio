"""A two minute edit as a person would make it: source ranges, blade, ripple, narration, ducking, fades, transitions, copied looks, captions.
The finished file is decoded, and its pictures and its sound are measured. A folder argument keeps the file."""
from tests.clips import aac,h264,worker
import os,sys,tempfile,threading,time
from pathlib import Path
from fractions import Fraction
os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import numpy as np,av
FPS=30;RATE=48000
@worker
def film(path,color,seconds,hz):
    """Every picture carries its own number as eight black or white fields, so a wrong frame can be recognised."""
    with av.open(str(path),'w') as f:
        v=h264(f,FPS);v.width,v.height,v.pix_fmt=640,360,'yuv420p';a=aac(f);a.layout='stereo'
        for i in range(seconds*FPS):
            im=np.zeros((360,640,3),'uint8');im[:]=color
            for b in range(10):im[20:80,20+b*60:70+b*60]=255 if i>>b&1 else 0
            x=av.VideoFrame.from_ndarray(im);x.pts=i;x.time_base=Fraction(1,FPS)
            for q in v.encode(x):f.mux(q)
        t=np.arange(RATE*seconds)/RATE;s=(.2*np.sin(2*np.pi*hz*t)).astype('f')
        for i in range(0,len(s),1024):
            x=av.AudioFrame.from_ndarray(np.ascontiguousarray(np.stack([s[i:i+1024]]*2)),'fltp','stereo');x.sample_rate=RATE;x.pts=i
            for q in a.encode(x):f.mux(q)
        for k in (v,a):
            for q in k.encode():f.mux(q)
def tune(path,parts,seconds):
    import wave
    t=np.arange(RATE*seconds)/RATE;s=np.zeros(len(t))
    for at,stop,hz,level in parts:m=(t>=at)&(t<stop);s[m]+=level*np.sin(2*np.pi*hz*t[m])
    with wave.open(str(path),'wb') as f:f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes((np.repeat(s[:,None],2,1)*32000).astype('<i2').tobytes())
def number(im):return sum(1<<b for b in range(10) if im[30:70,30+b*60:60+b*60].mean()>128)
def level(pcm,at,stop,hz):
    """Strength of one note in a part of the sound."""
    s=pcm[int(at*RATE):int(stop*RATE)];t=np.arange(len(s))/RATE;return 2*abs(np.mean(s*np.exp(-2j*np.pi*hz*t)))
def main(root,keep=None):
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    from engine import gpu,worker
    from engine.automation import duck
    from engine.media import probe
    from engine.project import new,edit,end,save,read
    film(root/'A.mp4',(40,90,160),30,400);film(root/'B.mp4',(160,70,50),30,600);tune(root/'Music.wav',[(0,120,200,.3)],120);tune(root/'Voice.wav',[(0,8,1000,.4)],8)
    p=new(640,360,FPS);p['media']={k:probe(root/n,FPS) for k,n in (('a','A.mp4'),('b','B.mp4'),('m','Music.wav'),('n','Voice.wav'))};do=lambda *ops:edit(p,list(ops))
    # Ranges marked in the source monitor go to the timeline: 24 shots of 150 frames from changing places of two films.
    shots=[('ab'[i%2],(i*67)%700) for i in range(24)]
    for i,(m,s) in enumerate(shots):p=do(dict(action='overwrite',media=m,at=i*150,length=150,start=s,targets=['V1','A1']))
    assert end(p)==3600
    video=lambda:sorted((c for c in p['clips'] if c['track']=='V1'),key=lambda c:c['at']);sound=lambda t:sorted((c for c in p['clips'] if c['track']==t),key=lambda c:c['at'])
    # Blade at 1000, 1030, take the middle out and close the gap. Everything after it moves by 30 frames, on both tracks.
    c=next(c for c in video() if c['at']<=1000<c['at']+c['length']);p=do(dict(action='split',id=c['id'],at=1000));c=next(c for c in video() if c['at']==1000);p=do(dict(action='split',id=c['id'],at=1030));c=next(c for c in video() if c['at']==1000);p=do(dict(action='ripple',id=c['id']))
    if end(p)!=3570:raise AssertionError(('ripple',end(p)))
    # The original sound becomes quiet, music and narration come in. The music makes room for the narration by its measured level.
    p=do(dict(action='bulk',ids=[c['id'] for c in sound('A1')],change=dict(do='set',properties=dict(gain=25))));p=do(dict(action='track',mode='add',track='A3'));p=do(dict(action='overwrite',media='m',at=0,length=3570,start=0,targets=['A3']),*[dict(action='overwrite',media='n',at=x,length=240,start=0,targets=['A2']) for x in (300,1500,2700)])
    p=edit(p,duck(p,'A2','A3',70));m=sound('A3')[0];p=do(dict(action='set',id=m['id'],key='fadeIn',value=60),dict(action='set',id=m['id'],key='fadeOut',value=90))
    # A look for many clips at once, copied to others, with dissolves and a caption.
    v=video();p=do(dict(action='bulk',ids=[v[2]['id']],change=dict(do='add',name='Color adjust',params=dict(exposure=.4))));p=do(*[dict(action='attributes',id=x['id'],source=v[2]['id'],parts=['effects']) for x in v[4:7]]);assert all(x.get('effects') for x in video()[4:7])
    p=do(dict(action='transition',id=v[9]['id'],config=dict(name='Cross Dissolve',frames=20)),dict(action='caption',at=1510,stop=1600,text='A caption over the picture'));save(root/'Long.hoshiproject',p);assert read(root/'Long.hoshiproject')['clips']==p['clips']
    dest=(Path(keep) if keep else root)/'Long edit.mp4';gpu.prepare();t=time.perf_counter()
    from engine.exporting import Progress
    r=Progress();worker.deliver(p,dest,threading.Event(),lambda n:None,'auto',report=r);took=time.perf_counter()-t
    # Every picture away from the dissolve shows the frame that the timeline promises.
    want={};cut=next(x['at'] for x in video() if x['id']==v[9]['id'])
    for x in video():
        for f in range(x['at'],x['at']+x['length']):want[f]=(x['media'],x['start']+f-x['at'])
    wrong=[];n=0
    with av.open(str(dest)) as f:
        for i,x in enumerate(f.decode(video=0)):
            n+=1
            if abs(i-cut)>14 and i%7==0:
                im=x.to_ndarray(format='rgb24');got=number(im);blue=im[200:300,50:600,2].mean()>im[200:300,50:600,0].mean()
                if got!=want[i][1] or blue!=(want[i][0]=='a'):wrong.append((i,got,want[i]))
    assert n==3570 and not wrong,(n,wrong[:5],len(wrong))
    with av.open(str(dest)) as f:pcm=np.concatenate([x.to_ndarray() for x in f.decode(audio=0)],1).mean(0)
    assert abs(len(pcm)/RATE-119)<.05,len(pcm)/RATE
    music=lambda a,b:level(pcm,a,b,200);free,under=music(25,45),music(12,17);assert free>.12 and under<free*.55,('ducking',free,under)
    assert music(0,.3)<free*.3 and music(118.6,119)<free*.3,('fades',music(0,.3),music(118.6,119),free)
    for at in (10,50,90):assert level(pcm,at+.5,at+7.5,1000)>.15 and level(pcm,at-.6,at-.05,1000)<.01,('narration',at)
    assert .01<max(level(pcm,20.5,24.5,400),level(pcm,20.5,24.5,600))<.1 and abs(pcm).max()<1
    print(f'PASS professional: {n} pictures in {took:.1f} s ({n/took:.0f} per second), {r.compositor}, {r.encoder}. Music {20*np.log10(under/free):.1f} dB under the narration.')
    worker.close()
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d),sys.argv[1] if len(sys.argv)>1 else None)
