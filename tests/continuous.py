"""Unpaced full-sequence check including 345.6 million stereo samples."""
from engine.media import *
from engine.project import new,clip
import sys,time
path=Path(sys.argv[1])
p=new(160,90,6);p['media']['m']=probe(path,6)
p['clips']=[clip(p,'m','V1',0)]
r=Render();start=time.perf_counter()
assert end(p)==43200
count=0
for i in range(end(p)):
    frame=r.picture(p,i)
    x=i%148
    assert frame.getpixel((x+5,45))[0]>190,(i,x)
    if i%12==0:
        pcm=mix(p,samples(p,i),96000)
        assert np.isfinite(pcm).all() and pcm.max()==0
        count+=len(pcm)
    if (i+1)%10800==0:print(i+1,'video frames',count,'stereo samples',round(time.perf_counter()-start,2),'elapsed',flush=True)
assert count==345600000
print('PASS continuous unpaced sequence')
