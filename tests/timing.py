from tests.clips import h264
import tempfile,threading,wave
from engine.project import *
from engine.media import *
from engine.timing import rate
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    src=root/'move.mp4'
    p=dict(new(160,90,30),ntsc=True)
    with av.open(str(src),'w') as out:
        stream=h264(out,Fraction(30000,1001))
        stream.cctx.width,stream.cctx.height=160,90
        for i in range(60):
            frame=av.VideoFrame.from_image(Image.new('RGB',(160,90),(4*i,42,100)))
            for pkt in stream.encode(frame):out.mux(pkt)
        for pkt in stream.encode():out.mux(pkt)
    wav=root/'tone.wav'
    with wave.open(str(wav),'wb') as w:
        w.setparams((1,2,48000,0,'NONE',''))
        w.writeframes((np.sin(np.arange(96096)*2*np.pi*440/48000)*18000).astype('<i2').tobytes())
    for k,file in [('v',src),('a',wav)]:p['media'][k]=probe(file,rate(p))
    p['clips']=[clip(p,'v','V1',0),clip(p,'a','A1',0)]
    v,a=p['clips']
    render=Render()
    reverse=edit(p,[dict(action='retime',id=v['id'],length=60,reverse=True)])
    assert render.picture(reverse,0).getpixel((10,10))[0]>222
    assert render.picture(reverse,59).getpixel((10,10))[0]<8
    frozen=edit(p,[dict(action='retime',id=v['id'],length=60,freeze=True,at=30)])
    assert render.picture(frozen,5).tobytes()==render.picture(frozen,55).tobytes()
    for pitch in (False,True):
        q=edit(p,[dict(action='retime',id=c['id'],length=90,pitch=pitch) for c in [v,a]])
        data=mix(q,12000,48000)[:,0]
        hz=np.argmax(abs(np.fft.rfft(data)))
        assert abs(hz-(440 if pitch else 293))<6,hz
        print('Pitch lock',pitch,hz)
    edited=edit(q,[dict(action='split',id=v['id'],at=32)])
    assert render.picture(edited,50).tobytes()==render.picture(q,50).tobytes()
    dest=root/'retime.mp4'
    assert export(edited,dest,threading.Event(),lambda _:None)
    with av.open(str(dest)) as src:
        s=src.streams.video[0]
        assert s.average_rate==Fraction(30000,1001) and s.frames==90
        assert abs(src.duration/1000000-3.003)<.022,src.duration # Up to one block of AAC.
    render.decoder.cache_clear()
    print('PASS 30000/1001, duration, split, reverse and hold')
