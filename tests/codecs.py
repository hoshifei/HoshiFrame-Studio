"""Reading and writing of every format. Inspects the files themselves. Parts: read, write, build."""
import sys,tempfile,threading,math
from fractions import Fraction
from engine.media import *
from engine import formats as F,encoders
from engine.exporting import Progress
from engine.project import new,edit
from tests.clips import h264,aac
# Codecs that must not be inside of this program. Windows or nobody does them.
BANNED=('h264','hevc','aac','aac_fixed','aac_latm','libx264','libx264rgb','libx265','libopenh264','h264_nvenc','hevc_nvenc','h264_amf','hevc_amf','h264_qsv','hevc_qsv','h264_cuvid','hevc_cuvid','libfdk_aac','vc1','wmv3','vvc','libvvenc','evc','prores','prores_ks','prores_aw','eac3','truehd','dca','libmp3lame')
def film(path,codec,w,h,n=40,rate=30,sound=None):
    with av.open(str(path),'w') as f:
        v=h264(f,rate) if codec=='h264_mf' else f.add_stream(codec,rate=rate);v.width,v.height,v.pix_fmt=w,h,'yuv420p'
        if codec!='h264_mf' and codec!='ffv1':v.bit_rate=6_000_000
        v.gop_size=15;a=(aac(f) if sound=='aac_mf' else f.add_stream(sound,rate=48000,layout='stereo')) if sound else None
        for i in range(n):
            q=av.VideoFrame.from_image(Image.new('RGB',(w,h),(20+i*5,20+i*5,20+i*5))).reformat(format='yuv420p');q.pts=i;q.time_base=Fraction(1,rate)
            for p in v.encode(q):f.mux(p)
        if a:
            x=np.zeros((2,1600*n),'f4');x[:,24000:24060]=.8;s=av.AudioFrame.from_ndarray(x,format='fltp',layout='stereo');s.sample_rate=48000;s.pts=0
            for p in a.encode(s):f.mux(p)
        for s in [v]+([a] if a else []):
            for p in s.encode():f.mux(p)
def level(frame):return float(np.asarray(frame.to_image().convert('L'),float).mean())
def read(d):
    for codec,ending,sound in (('h264_mf','.mp4','aac_mf'),('h264_mf','.mkv','aac_mf'),('h264_mf','.mov','pcm_s16le'),('libvpx-vp9','.webm','libopus'),('libsvtav1','.mkv','libopus'),('libsvtav1','.mp4','libopus'),('ffv1','.mkv','flac')):
        for w,h in ((640,360),(360,640)):
            path=d/f'{codec}{w}{sound}{ending}';film(path,codec,w,h,sound=sound);m=probe(path,30);assert (m['width'],m['height'],m['frames'],m['audio'])==(w,h,40,True),m
            k=Decoder(str(path));seen=[]
            for i in (0,1,2,17,16,39,3,30,31,5,14,15,38):seen.append((i,level(k.frame(i/30+.001))))
            assert all(abs(v-(20+i*5))<4 for i,v in seen),(codec,ending,seen)
            x=np.abs(audio_block(str(path),0)[:,0]);at=int(np.argmax(x>.3));assert abs(at-24000)<=(24 if ending=='.mkv' or ending=='.webm' else 2),(codec,ending,sound,at)
        print('PASS reading',m['codec'],ending,sound,'exact pictures in any order, sound on its sample',flush=True)
    for layout,n in (('mono',1),('stereo',2),('5.1',6)):
        path=d/(layout+'.wav')
        with av.open(str(path),'w') as out:
            a=out.add_stream('pcm_s16le',rate=48000);a.cctx.layout=layout;frame=av.AudioFrame.from_ndarray(np.full((1,4800*n),5000,np.int16),format='s16',layout=layout);frame.sample_rate=48000
            for packet in a.encode(frame):out.mux(packet)
            for packet in a.encode():out.mux(packet)
        pcm=audio_block(str(path),0);assert pcm.shape==(96000,2) and pcm.max()>.05
    print('PASS mono, stereo and 5.1',flush=True)
def write(d):
    import services
    src=d/'src.mp4';film(src,'h264_mf',640,360,sound='aac_mf');p=new(640,360,30);p['media']['m']=probe(src,30);p=edit(p,[dict(action='append',media='m',track='V1',audio_track='A1',at=0)]);have=F.available();assert set(have)>={'av1','webm','lossless','wav','flac'},have
    want=dict(mp4=('h264','aac'),av1=('av1','opus'),webm=('vp9','opus'),lossless=('ffv1','flac'),wav=(None,'pcm_s24le'),flac=(None,'flac'))
    for kind in want:
        if kind not in have:print('not here',kind,F.missing(kind));continue
        for ending in F.FORMATS[kind][1]:
            for hard in ((True,False) if kind in ('mp4','av1') and ending=='.mp4' else (True,)):
                r=Progress();plan=services.export_plan(p,d/f'{kind}{hard}{ending}',codec=kind,hardware=hard);assert encoders.deliver(p,plan['dest'],threading.Event(),lambda n:None,plan['codec'],plan['first'],plan['stop'],plan['bitrate'],plan['audio']*1000,size=plan['size'],report=r)
                assert hard or r.encoder not in F.HARDWARE;info=services.check_file(plan['dest']);assert (info.get('video'),info['audio']['codec'])==want[kind] and abs(info['seconds']-40/30)<.06,info
                with av.open(str(plan['dest'])) as f:assert f.streams.audio[0].codec_context.sample_rate==48000
                if want[kind][0]:
                    with av.open(str(plan['dest'])) as f:got=[level(x) for x in f.decode(video=0)]
                    assert len(got)==40==info['frames'] and all(abs(v-(20+i*5))<5 for i,v in enumerate(got)),(kind,got)
                at=int(np.argmax(np.abs(audio_block(str(plan['dest']),0)[:,0])>.3));assert abs(at-24000)<=(3 if ending in ('.mp4','.wav','.flac') else 24),(kind,at) # MKV counts in milliseconds.
                print('PASS writing',kind,ending,r.encoder,'pictures and sound in place',*r.notes,flush=True)
    # Names, wrong endings, cancelling and refusals.
    plan=services.export_plan;assert plan(p,d/'Film.mp4',codec='webm')['dest'].name=='Film.webm' and plan(p,d/'Film',codec='wav')['dest'].name=='Film.wav' and plan(p,d/'Film.flac')['format']=='flac' and plan(p,d/'v1.5 cut')['dest'].name=='v1.5 cut.mp4'
    q=plan(p,d/'y.mp4',audio=320);assert q['audio']==192 and '192' in ' '.join(q['warnings'])
    for old in ('libx264','h264_nvenc','mpeg4'):assert plan(p,d/'z.mp4',codec=old)['format']=='mp4'
    try:plan(p,d/'z.mp4',codec='prores');raise SystemExit('accepted')
    except ValueError as exc:assert 'webm' in str(exc)
    stop=threading.Event();stop.set();n=len(list(d.iterdir()))
    for kind in ('webm','wav','lossless'):assert not encoders.deliver(p,plan(p,d/'stopped',codec=kind)['dest'],stop,lambda n:None,kind)
    assert len(list(d.iterdir()))==n
    old=F.windows_video;F.windows_video=lambda:False
    try:
        assert 'Media Feature Pack' in F.missing('mp4') and 'webm' in F.available();plan(p,d/'z.mp4');raise SystemExit('accepted')
    except ValueError as exc:assert 'Media Feature Pack' in str(exc)
    finally:F.windows_video=old
    print('PASS endings, old names, limits, cancelling and a Windows without codecs',flush=True)
def build():
    """What the installed FFmpeg really contains. Development installations from PyPI contain more, so only packages must pass."""
    found=sorted(set(BANNED)&set(av.codecs_available));print('codecs in this build:',' '.join(sorted(av.codecs_available)));assert not found,'not allowed in a package: '+', '.join(found)
    lib=next(Path(av.__file__).parents[1].glob('av.libs'));names=sorted(f.name for f in lib.glob('*.dll'));assert not [n for n in names if any(k in n.lower() for k in ('x264','x265','openh264','fdk','lame'))],names
    for f in lib.glob('*.dll'):
        data=f.read_bytes()
        for mark in (b'x264 - core 1',b'x265 [info]',b'openh264'):assert mark not in data,(f.name,mark)
    print('PASS no codec of its own for H.264, HEVC and AAC',names,flush=True)
if __name__=='__main__':
    part=sys.argv[1] if len(sys.argv)>1 else ''
    with tempfile.TemporaryDirectory() as t:
        for name,fn in (('read',read),('write',write)):
            if part in ('',name):(Path(t)/name).mkdir();fn(Path(t)/name)
    if part=='build':build()
    av.logging.set_level(av.logging.PANIC)
