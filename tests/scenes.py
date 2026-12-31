"""Scene cuts, lyrics on recognised times, exports without encoding, and one layer shown alone."""
from tests.clips import aac,h264
import os,sys,tempfile,threading,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(80,exit=True)
import av,numpy as np
from fractions import Fraction
from engine.project import new,edit,clip,end,validate
from engine.media import probe,Render
from engine import scenes,lyrics,passthrough
from engine.encoders import deliver
from engine.exporting import Progress
CUTS=[40,75,130,160]
def film(path,n=200,gop=1000,flash=(100,),size=(640,360),rate=30):
    """Moving noise-like pictures with known cuts and one flash. Key pictures at each cut."""
    rng=np.random.default_rng(3);w,h=size;looks=[np.kron(rng.integers(0,256,(6,10,3)),np.ones((h//6,w//10,1))) for _ in range(len(CUTS)+1)]
    with av.open(str(path),'w') as f:
        v=h264(f,rate);v.width,v.height=w,h;v.pix_fmt='yuv420p';v.gop_size=gop;a=aac(f)
        for i in range(n):
            im=np.roll(looks[sum(i>=c for c in CUTS)],i*3,1).copy()
            if i in flash:im[:]=255
            fr=av.VideoFrame.from_ndarray(im.astype('uint8'),format='rgb24');fr.pts=i;fr.time_base=Fraction(1,rate)
            if i in CUTS:fr.pict_type=av.video.frame.PictureType.I
            for p in v.encode(fr):f.mux(p)
            t=np.arange(1600)+i*1600;s=av.AudioFrame.from_ndarray(np.tile((.3*np.sin(t*2*np.pi*440/48000)).astype('f4'),(2,1)),format='fltp',layout='stereo');s.sample_rate=48000;s.pts=i*1600
            for p in a.encode(s):f.mux(p)
        for x in (v,a):
            for p in x.encode():f.mux(p)
def pictures(path):
    with av.open(str(path)) as f:return [(round(x.time*30),x.to_ndarray(format='rgb24')) for x in f.decode(video=0)]
def engine(root):
    film(root/'a.mp4');m=probe(root/'a.mp4',30);p=new(640,360,30);p['media']['a']=m;p=edit(p,[dict(action='append',media='a',track='V1',at=0)]);c=p['clips'][0]
    data=scenes.measure(p,'a');got=[v['frame'] for v in scenes.cuts(p,'a',data)];assert got==CUTS,got
    assert [v['frame'] for v in scenes.cuts(p,'a',data,50,1.5)]==[75,130],scenes.cuts(p,'a',data,50,1.5);q=edit(p,[dict(action='trim',id=c['id'],left=20,right=20),dict(action='move',id=c['id'],at=100,track='V1')]);d=scenes.measure(q,c['id']);v=scenes.cuts(q,c['id'],d);assert [x['at'] for x in v]==[100+f-20 for f in CUTS],v
    q=edit(q,scenes.splits(next(x for x in q['clips'] if x['id']==c['id']),v));assert [x['start'] for x in sorted(q['clips'],key=lambda x:x['at']) if x['track']=='V1']==[20,*CUTS];validate(q);print('PASS exact scene cuts, flash, shortest scene and splitting',flush=True)
    # Copying keeps every picture bit for bit.
    seen=pictures(root/'a.mp4');r=Progress();ok=deliver(p,root/'whole.mp4',threading.Event(),lambda n:None,'copy',0,None,None,192000,size=(640,360),report=r);assert ok and r.encoder=='copy' and r.text()['percent']==100
    out=pictures(root/'whole.mp4');assert len(out)==200 and all(i==a and np.array_equal(x,y) for i,((a,x),(_,y)) in enumerate(zip(out,seen)))
    q=edit(p,[dict(action='trim',id=c['id'],left=40,right=40)]);q=edit(q,[dict(action='move',id=c['id'],at=0,track='V1')]);assert deliver(q,root/'part.mp4',threading.Event(),lambda n:None,'copy');out=pictures(root/'part.mp4');assert len(out)==120 and all(i==a and np.array_equal(x,seen[i+40][1]) for i,(a,x) in enumerate(out)),(len(out),out[0][0])
    with av.open(str(root/'part.mp4')) as f:s=np.concatenate([x.to_ndarray()[0] for x in f.decode(audio=0)]);assert abs(len(s)-120*1600)<2100 and .15<np.abs(s[4000:-4000]).max()<.6,(len(s),np.abs(s).max())
    late=edit(p,[dict(action='trim',id=c['id'],left=50,right=0)]);late=edit(late,[dict(action='move',id=c['id'],at=0,track='V1')])
    for bad,why in ((late,'10 frames earlier'),(edit(p,[dict(action='set',id=c['id'],key='brightness',value=120)]),'effect'),(edit(p,[dict(action='trim',id=c['id'],left=0,right=7)]),'end right before'),(edit(p,[dict(action='caption',at=0,stop=9,text='x')]),'captions'),(dict(p,w=1280,h=720),'size')):
        try:passthrough.plan(bad);raise SystemExit('copied '+why)
        except passthrough.Impossible as exc:assert why in str(exc),exc
    stop=threading.Event();stop.set();assert not deliver(p,root/'no.mp4',stop,lambda n:None,'copy') and not (root/'no.mp4').exists() and len(list(root.glob('*.mp4')))==3;print('PASS copied exports are identical, and every other case is refused with its reason',flush=True)
    # Lyrics: exact lines on heard times, near spelling, and honest estimates.
    say='we run into the night the city lights are bright nothing here'.split();words=[dict(at=30+i*15,stop=40+i*15,text=t) for i,t in enumerate(say)];lines=['We run into the night,','The city lights are bryght','Oh oh oh','And we sing along'];r=lyrics.align(words,lines,30,0,600);v=r['cues']
    assert [x['text'] for x in v]==lines and [x['estimated'] for x in v]==[False,False,True,True] and v[0]['at']==30 and v[1]['at']==105 and v[1]['stop']==175 and all(a['stop']<=b['at'] for a,b in zip(v,v[1:])),v
    l,t=lyrics.read('[ar:Someone]\n[00:01.50]First\n[00:03.00][00:09.00]Again\n',30);assert l==['First','Again'] and [x['at'] for x in t]==[45,90,270];assert lyrics.read('one\ntwo',30)==(['one','two'],None);print('PASS lyrics on heard times, estimates and LRC',flush=True)
def window(root,shots=None):
    import studio,services
    from PySide6.QtCore import QSettings
    from studio import Home,save
    film(root/'a.mp4');p=new(640,360,30);p['media']['a']=probe(root/'a.mp4',30);p=edit(p,[dict(action='append',media='a',track='V1',at=0),dict(action='layer',mode='add',kind='Text',at=0,length=60,properties=dict(text='Alone'))]);studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'S.hoshiproject',p);h=Home();h.open(root/'S.hoshiproject');e=h.live.editor;e.resize(1300,800);e.show()
    def spin(s,until=lambda:False):
        stop=time.monotonic()+s
        while time.monotonic()<stop and not until():app.processEvents();time.sleep(.003)
        return until()
    c=next(c for c in e.p['clips'] if c['track']=='V1');e.select(c['id']);e.find_scenes();w=e.scene_window;w.search();assert spin(20,lambda:w.found),w.note.text();assert [v['at'] for v in w.found]==CUTS;shots and w.grab().save(shots+'/scenes.png')
    w.show_cut(w.list.item(1));assert e.f==75;w.markers();assert len(e.p['markers'])==4;w.split();assert sum(c['track']=='V1' for c in e.p['clips'])==5 and sum(c['track']=='A1' for c in e.p['clips'])==5;e.undo();assert sum(c['track']=='V1' for c in e.p['clips'])==1
    w.data=dict(times=[],change=[]);w.fill();e.apply([dict(action='trim',id=c['id'],left=0,right=9)]);w.data=dict(times=[0],change=[0.]);w.fill();assert 'changed' in w.note.text();w.close()
    # One layer alone changes only the monitor.
    layer=e.p['layers'][0]['id'];before=e.p;e.isolate(layer);q=e.shown();assert not q['clips'] and [v['id'] for v in q['layers']]==[layer] and e.p is before and e.shown() is q;im=np.asarray(Render().picture(q,20).convert('RGB'));assert im[:40].max()<8 and im.max()>200
    e.isolate(None);assert e.shown() is e.p;e.isolate(layer);e.canvas.selected=layer;e.apply([dict(action='layer',mode='remove',id=layer)]);assert e.shown() is e.p and e.alone is None
    from delivery import Delivery
    e.undo();e.undo();d=Delivery(e);d.codec.setCurrentIndex(d.codec.findData('copy'));spin(.2);assert not d.go.isEnabled() and 'titles' in d.warning.text(),d.warning.text();d.close();e.dirty=False;e.close();h.close();print('PASS scene window, layer alone and the reason in the export window',flush=True)
if __name__=='__main__':
    from studio import start
    app=start();a=sys.argv[1:];part=a.pop(0) if a and a[0] in ('engine','window') else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for name,f in (('engine',engine),('window',window)):
            if part in (None,name):(Path(d)/name).mkdir();f(Path(d).resolve()/name,*(a if name=='window' else []))
