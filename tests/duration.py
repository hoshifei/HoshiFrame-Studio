"""Generate a single continuous moving test source with silent stereo audio."""
from tests.clips import aac,h264
from engine.media import *
import sys,time
def generate(path,seconds):
    if path.exists():raise FileExistsError(path)
    with av.open(str(path),'w') as out:
        v=h264(out,6)
        v.cctx.width,v.cctx.height=160,90
        a=aac(out);a.cctx.layout='stereo'
        zero=np.zeros((2,48000),dtype='f')
        for s in range(seconds):
            for f in range(6):
                i=s*6+f
                image=Image.new('RGB',(160,90),(35+i%180,65,115))
                x=i%148
                image.paste('white',(x,20,x+12,70))
                frame=av.VideoFrame.from_image(image);frame.pts=i
                for pkt in v.encode(frame):out.mux(pkt)
            af=av.AudioFrame.from_ndarray(zero,format='fltp',layout='stereo')
            af.sample_rate=RATE;af.pts=s*RATE
            for pkt in a.encode(af):out.mux(pkt)
        for stream in (v,a):
            for pkt in stream.encode():out.mux(pkt)
def check(path):
    now=time.perf_counter()
    counts=[0,0];ends=[0.,0.]
    with av.open(str(path)) as src:
        for packet in src.demux():
            for f in packet.decode():
                k=int(isinstance(f,av.AudioFrame))
                counts[k]+=1
                ends[k]=f.time+(f.samples/RATE if k else 1/6)
    print('Decoded frames',counts,'stream ends',ends,'seconds elapsed',round(time.perf_counter()-now,2))
    assert abs(ends[0]-ends[1])<.025
if __name__=='__main__':
    path=Path(sys.argv[1])
    if not path.exists():generate(path,int(sys.argv[2]))
    check(path)
