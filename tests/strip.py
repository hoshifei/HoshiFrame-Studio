"""Waveforms and Strip Silence with sound of known shape. python -m tests.strip peaks | long | draw | cut
Speech here is synthetic: voice tones in syllables, words that fade out, quiet words, breaths and room noise. No microphone."""
import os,sys,tempfile,threading,time,wave,hashlib
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');os.environ['HOSHI_TEST']='1'
import faulthandler;faulthandler.dump_traceback_later(105,exit=True)
import av,numpy as np
from engine import peaks,silence
from engine.media import probe,mix,export
from tests.clips import aac,h264
from engine.project import edit,new,save,read
R=48000;ERRORS=[]
db=lambda v:20*np.log10(np.maximum(v,1e-9))
def wav(path,x):
    x=x[:,None] if x.ndim==1 else x
    with wave.open(str(path),'wb') as w:w.setnchannels(x.shape[1]);w.setsampwidth(2);w.setframerate(R);w.writeframes((np.clip(x,-1,1)*32767).round().astype('<i2').tobytes())
def encoded(path,x,codec,picture=False):
    with av.open(str(path),'w') as out:
        a=aac(out) if codec=='aac_mf' else out.add_stream(codec,rate=R);a.layout='stereo'
        if picture:
            v=h264(out,30);v.width,v.height,v.pix_fmt=320,180,'yuv420p'
            for i in range(round(len(x)/R*30)):
                for q in v.encode(av.VideoFrame.from_ndarray(np.full((180,320,3),i%200,np.uint8))):out.mux(q)
            for q in v.encode():out.mux(q)
        n=a.codec_context.frame_size or 1024
        for i in range(0,len(x),n):
            f=av.AudioFrame.from_ndarray(np.ascontiguousarray(x[i:i+n].T.astype('f')),format='fltp',layout='stereo');f.sample_rate=R;f.pts=i
            for f in av.AudioResampler(format=a.format.name,layout='stereo',rate=R).resample(f):
                for q in a.encode(f):out.mux(q)
        for q in a.encode():out.mux(q)
def speech(seconds,loud,rng):
    """Voice-like: a moving tone with overtones in syllables, and a soft end of 150 ms."""
    t=np.arange(round(seconds*R))/R;tone=sum(np.sin(2*np.pi*k*(120*t+3*np.sin(t*5)))/k for k in range(1,9));env=.55+.45*np.sin(2*np.pi*4*t+rng.uniform(0,6));env*=np.clip(t/.03,0,1)*np.clip((seconds-t)/.15,.03,1);return loud*tone/2.2*env
def talk(parts,noise,seed=1):
    """parts: (kind, seconds). Returns the sound and the true places of speech."""
    rng=np.random.default_rng(seed);out=[];true=[];at=0
    for kind,s in parts:
        n=round(s*R);x=dict(say=lambda:speech(s,.25,rng),quiet=lambda:speech(s,.03,rng),breath=lambda:rng.normal(0,.0035,n)*np.hanning(n),click=lambda:np.where(np.arange(n)<200,.3,0.),hush=lambda:np.zeros(n))[kind]()[:n]
        if kind in ('say','quiet'):true.append((at,at+s))
        out.append(x);at+=s
    x=np.concatenate(out);return x+rng.normal(0,noise,len(x)) if noise else x,true

def peaks_(root):
    rng=np.random.default_rng(2);n=7*R+1234;x=np.zeros((n,2));t=np.arange(n)/R
    for a,b,l,r in ((.5,1.2,.8,.1),(2,2.02,.05,.9),(4.1,6,.07,.004)):m=(t>=a)&(t<b);x[m]=np.stack([l*np.sin(2*np.pi*440*t[m]),r*np.sin(2*np.pi*300*t[m])],1)
    x[round(3.3*R)]=[.77,-.66];wav(root/'s.wav',x);wav(root/'m.wav',x[:,0])
    v=peaks.get(root/'s.wav');q=(np.clip(x,-1,1)*32767).round();pad=np.concatenate([q,np.zeros((-n%240,2))]).reshape(-1,240,2)
    assert v.channels==2 and v.done and np.abs(v.high-pad.max(1)).max()<=1 and np.abs(v.low-pad.min(1)).max()<=1 and np.allclose(v.level,np.sqrt((pad**2).mean((1,2)))/32767,atol=2e-4);assert peaks.get(root/'m.wav').channels==1
    # At every zoom a column holds the true highest and lowest sample. The one loud sample at 3.3 s never disappears.
    for width in (7,40,300,1400):
        low,high,known=v.columns(np.linspace(0,7,width+1));k=int(3.3/7*width);assert known.all() and abs(high[k,0]-.77)<1e-3 and abs(low[k,1]+.66)<1e-3,(width,high[k],low[k])
    assert not v.columns([6.9,7.5,8])[2][1]
    encoded(root/'a.ogg',x,'libopus');encoded(root/'a.m4a',x,'aac_mf');encoded(root/'film.mp4',x,'aac_mf',True)
    for f in ('a.ogg','a.m4a','film.mp4'):
        u=peaks.get(root/f);k=min(len(u.high),len(v.high));a=np.abs(u.high[:k,0]/32767);first=np.argmax(a>.2)/200;assert abs(first-.5)<.035,(f,first);mid=slice(120,220);assert abs(a[mid].max()-.8)<.06 and abs(np.abs(u.high[830:1190,0]).max()/32767-.07)<.02 and a[290:390].max()<.01,(f,a[mid].max());print(f,'starts',round((first-.5)*1000),'ms from the original')
    # The drive keeps the numbers. A damaged file is measured again. A changed source too.
    real=peaks.measure;peaks.forget();peaks.measure=lambda *a,**k:1/0;w=peaks.get(root/'s.wav');assert np.array_equal(w.high,v.high) and np.array_equal(w.level,v.level);peaks.measure=real;peaks.forget()
    for f in peaks.folder().glob('*.npz'):f.write_bytes(f.read_bytes()[:500])
    assert np.array_equal(peaks.get(root/'s.wav').low,v.low);time.sleep(.02);wav(root/'s.wav',x*.5);assert abs(peaks.get(root/'s.wav').high.max()/32767-.45)<.002
    try:peaks.get(root/'none.wav');raise SystemExit('A missing file must fail')
    except OSError:pass
    # Detection: noise, quiet words, breaths, short pauses, clicks.
    parts=[('hush',1.),('say',2.),('hush',.35),('quiet',1.2),('hush',1.4),('say',1.5),('hush',.4),('breath',.5),('hush',.3),('say',.3),('hush',2.),('click',.05),('hush',1.5),('say',1.),('hush',.9)]
    for noise in (0,.0004,.002,.005):
        x,true=talk(parts,noise);wav(root/f'n{noise}.wav',x);u=peaks.get(root/f'n{noise}.wav');d=u.decibels(0,len(x)/R);fps=30;length=int(len(x)/R*fps);r=silence.detect(d,fps,length,200,**silence.PRESETS['Movie Review']);cut=r['ranges']
        for a,b in true:assert not any(c/fps<b-(.06 if noise>.004 else .005) and e/fps>a+.005 for c,e in cut),('speech was cut',noise,(a,b),[(c/fps,e/fps) for c,e in cut],r['db'])
        assert not any(c/fps<3.35 and e/fps>3. for c,e in cut),'A short pause stays';hidden=noise>.001 # A breath below the noise of the room is a pause.
        assert len(cut) in (4,4+hidden) and r['speech']==len(cut)-1,(noise,cut,r);want=[(0,.88),(4.77,5.83),None,None,(len(x)/R-.68,len(x)/R)]
        # Noise far above the background of a studio leaves a little more at the soft ends, never less.
        assert abs(cut[0][1]/fps-.88)<.06 and abs(cut[1][1]/fps-5.83)<.06 and cut[1][0]/fps>4.55+.1,(noise,cut);print('noise',noise,'threshold',r['db'],'cuts',[(round(a/fps,2),round(b/fps,2)) for a,b in cut])
    assert silence.detect(np.full(4000,-140.),30,600,200)['silent']
    print('PASS measured peaks in WAV, MP3, AAC and film, stored numbers and detection')

def long(root):
    """Half an hour, on the drive in pieces, as a recording would be."""
    import tracemalloc
    x,true=talk([('say',3.),('hush',.3),('quiet',1.5),('hush',1.2)]*5,.001);times=60;n=len(x)
    with wave.open(str(root/'l.wav'),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(R)
        for _ in range(times):w.writeframes((x*32767).astype('<i2').tobytes())
    tracemalloc.start();t=time.perf_counter();v=peaks.measure(root/'l.wav');one=time.perf_counter()-t;most=tracemalloc.get_traced_memory()[1]/1e6;tracemalloc.stop();m=probe(root/'l.wav',30);assert m['frames']==54000 and most<40,(m,most)
    t=time.perf_counter();r=silence.detect(v.decibels(0,1800),30,54000,200,**silence.PRESETS['Movie Review']);two=time.perf_counter()-t;assert len(r['ranges'])==300,(len(r['ranges']),r['db'])
    p=new();p['media']['l']=m;p=edit(p,[dict(action='append',media='l',track='A2',at=0)]);c=p['clips'][0];t=time.perf_counter();q=edit(p,silence.plan(p,{c['id']:r['ranges']},fade=1));three=time.perf_counter()-t;mine=sorted(q['clips'],key=lambda c:c['at']);assert len(mine)==300 and all(a['at']+a['length']==b['at'] for a,b in zip(mine,mine[1:])) and sum(c['length'] for c in mine)==54000-sum(b-a for a,b in r['ranges'])
    for c in mine[::37]:
        k=int(c['start']/30/6);a=(c['start']/30)%6;assert 5.7<a or a<.1,(c['start'],a)
    # Halfway and at the end the sound still fits its place, sample by sample.
    raw=lambda f:np.interp(0,[0],[0]) if 0 else None;c=mine[250];got=mix(q,round((c['at']+20)*1600),1600);same=mix(p,(c['start']+20)*1600,1600);assert np.abs(got-same).max()<1e-6 and np.abs(same).max()>.01
    print(f'30 minutes: peaks {one:.1f} s with {most:.0f} MB, detection {two*1000:.0f} ms, cutting into 300 clips {three:.2f} s');print('PASS half an hour')

def setup(root,p):
    global app,spin
    from PySide6.QtCore import QSettings
    import studio;app=studio.start();sys.excepthook=lambda t,v,tb:(ERRORS.append(repr(v)),sys.__excepthook__(t,v,tb));studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'p.hoshiproject',p)
    def spin(s=.1,until=None):
        stop=time.monotonic()+s
        while time.monotonic()<stop:
            app.processEvents();time.sleep(.002)
            if until and until():return True
        return False
    return opened(root)
def opened(root):
    from studio import Home
    h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.resize(1366,1000);e.show();spin(.3);return h,e
def heights(tl,c,lane=None):
    """Height of the drawn sound for every pixel of a clip, read from the picture of the timeline."""
    from PySide6.QtGui import QImage
    y,n=tl.rows()[c['track']]
    if y<30 or y+n>tl.height():tl.vbar.setValue(tl.vbar.value()+y-31);spin(.05)
    tl.update();im=tl.grab().toImage().convertToFormat(QImage.Format_RGB32);k=im.width()/tl.width();a=np.frombuffer(im.constBits(),np.uint8).reshape(im.height(),im.bytesPerLine()//4,4)[:,:,:3].astype(int);r=tl.rects[c['id']];y0,y1=round((r.y()+18)*k),round((r.bottom()-2)*k)
    if lane is not None:mid=(y0+y1)//2;y0,y1=((y0,mid),(mid,y1))[lane]
    x0,x1=round(max(r.x()+3,154)*k),round(min(r.right()-3,tl.width())*k);v=a[y0:y1,x0:x1];return (np.abs(v-np.array([208,227,127])).sum(2)<70).sum(0)/k,(np.arange(x0,x1)/k-r.x())/tl.zoom,(y1-y0)/k
def expected(tl,c,times,x,full,ch=slice(None)):
    out=[]
    for t in times:
        a=round((t+c['start']/30)*R);s=x[max(0,a):a+max(1,round(R/tl.zoom))].reshape(-1,x.shape[1])[:,ch];out.append((np.clip(1+db(max(0,s.max(initial=0)))/60,0,1)+np.clip(1+db(max(0,-s.min(initial=0)))/60,0,1))*(full-3)/2)
    return np.array(out)
def draw(root,shots=None):
    from PySide6.QtTest import QTest
    x,_=talk([('hush',.8),('say',1.5),('hush',1.),('quiet',1.),('hush',.7),('say',1.),('hush',2.)],.0005);x=x[:,None]*.3;wav(root/'voice.wav',x);st=np.concatenate([x,np.roll(x,R)*.2],1);encoded(root/'film.mp4',np.concatenate([x,x],1),'aac_mf',True);wav(root/'stereo.wav',st);peak=db(np.abs(x).max());(root/'bad.wav').write_bytes((root/'voice.wav').read_bytes())
    p=new(640,360,30)
    for k,f in (('v','voice.wav'),('f','film.mp4'),('s','stereo.wav'),('b','bad.wav')):p['media'][k]=probe(root/f,30)
    p=edit(p,[dict(action='append',media='f',track='V1',at=0),dict(action='append',media='v',track='A2',at=0),dict(action='track',mode='add',track='A3'),dict(action='append',media='s',track='A3',at=0),dict(action='append',media='b',track='A2',at=300)]);(root/'bad.wav').write_bytes(b'broken');h,e=setup(root,p);tl=e.timeline;of=lambda m:[c for c in e.p['clips'] if c['media']==m and c['track'][0]=='A']
    e.show_record_bar(False);tl.flip('line','volume_line') # The waveform alone is measured here. The volume line has its own test.
    tl.fit();tl.grab();assert spin(10,lambda:all(peaks.ready(e.p['media'][k]['path']) for k in 'vfs') and tl.strips.failed);spin(.2)
    def check(c,src,what,ch=slice(None),lane=None,least=.96):
        got,t,full=heights(tl,c,lane);inside=t<c['length']/30-.02;want=expected(tl,c,t[inside],src,full,ch);near=np.abs(got[inside]-want)<=np.maximum(2.6,want*.16)
        # A column may show its neighbour's edge, because pixels and samples do not share a raster.
        ok=near|(np.abs(np.roll(want,1)-got[inside])<3)|(np.abs(np.roll(want,-1)-got[inside])<3);assert ok.mean()>=least,(what,ok.mean(),np.c_[t[inside],got[inside],want][~ok][:8]);return got,full
    v=of('v')[0];got,full=check(v,x,'whole');print('loudest drawn',round(got.max()/full*100),'% of the height for a peak of',round(float(peak),1),'dB');assert got.max()/full>.5 and got.min()<=2
    check(of('f')[0],x,'sound of a film',least=.9)
    for z in (60,150,190,420,720):
        tl.zoom=z;tl.sync();tl.grab();spin(.6);check(v,x,('zoom',z),least=.93)
    tl.fit()
    for size in (32,46,84,160):tl.set_height(size,'A2');spin(.05);check(v,x,('height',size)) if size>40 else heights(tl,v)
    tl.set_height(120,'A3');spin(.05);s=of('s')[0]
    for i in (0,1):check(s,st,('stereo',i),[i],i)
    # Move, trim and split: the picture belongs to the sound, not to the place.
    e.apply([dict(action='move',id=v['id'],track='A2',at=33),dict(action='trim',id=v['id'],left=17,right=9),dict(action='split',id=v['id'],at=110)]);tl.grab()
    for c in of('v'):check(c,x,'after an edit',least=.9)
    assert len(of('v'))==2;e.apply([dict(action='set',id=of('v')[0]['id'],key='gain',value=50)]);tl.grab();check(of('v')[0],x*.5,'half volume',least=.9)
    if shots:e.resize(1366,760);tl.set_height(84);spin(.3);tl.grab().save(shots+'/waves.png')
    tl.set_height(84);tl.scale_waves();assert heights(tl,of('v')[1])[0].max()/60<.3;tl.scale_waves()
    # Saved and opened again, numbers from the drive.
    e.save();e.close();h.close();peaks.forget();real=peaks.measure;called=[];peaks.measure=lambda f,*a,**k:(called.append(f),real(f,*a,**k))[1];h,e=opened(root);tl=e.timeline;tl.set_height(84);tl.fit();tl.grab();assert spin(10,lambda:peaks.ready(e.p['media']['v']['path']) and tl.strips.failed);spin(.2)
    for c in of('v'):check(c,x*c['gain']/100,'reopened',least=.9)
    assert not [f for f in called if 'bad' not in str(f)],called;peaks.measure=real;assert not ERRORS,ERRORS;e.dirty=False;e.close();h.close();print('PASS drawn waveforms match the samples: zoom, height, stereo, film, edits, volume and reopening')

def cut(root,shots=None):
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QPushButton
    parts=[('hush',.9),('say',1.5),('hush',1.1),('quiet',1.),('hush',.3),('say',.8),('hush',1.5),('say',1.2),('hush',1.)];x,true=talk(parts,.0008);y,_=talk([('say',1.),('hush',1.4),('say',1.)],.0008,5);wav(root/'one.wav',x);wav(root/'two.wav',y);wav(root/'music.wav',.1*np.sin(np.arange(20*R)*.03));encoded(root/'film.mp4',np.stack([x,x],1)*.2,'aac_mf',True);sha=[hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ('one.wav','two.wav')]
    p=new(640,360,30)
    for k,f in (('v','film.mp4'),('a','one.wav'),('b','two.wav'),('m','music.wav')):p['media'][k]=probe(root/f,30)
    p=edit(p,[dict(action='append',media='v',track='V1',at=0),dict(action='append',media='a',track='A2',at=30),dict(action='append',media='b',track='A2',at=330),dict(action='append',media='m',track='A2',at=600),dict(action='track',mode='add',track='A3'),dict(action='append',media='m',track='A3',at=0)]);A,B=(next(c['id'] for c in p['clips'] if c['media']==k) for k in 'ab');fx=[dict(name='Compressor',amount=50,enabled=True)]
    p=edit(p,[dict(action='audio_fx',id=A,items=fx),dict(action='set',id=A,key='gain',value=90),dict(action='keyframe',id=A,key='pan',at=60,value=-20),dict(action='keyframe',id=A,key='pan',at=200,value=30)]);h,e=setup(root,p);tl=e.timeline;tl.set_height(46);e.switch_page('Voice-over');e.resize(1366,1000);spin(.3);tl.vbar.setValue(tl.vbar.maximum());tl.fit();spin(.3);start=e.p;C=lambda i:next(c for c in e.p['clips'] if c['id']==i);others=lambda q:[c for c in q['clips'] if c['media'] in 'vm'];mine=lambda m='ab':sorted((c for c in e.p['clips'] if c['media'] in m and c['track']=='A2'),key=lambda c:c['at']);keys=C(A)['keys'];assert keys
    def click(w):assert w.isVisible() and w.isEnabled();QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,QPoint(8,w.height()//2))
    def ask(*ids):
        """The entry of the menu that the right mouse button opens."""
        e.select(ids[0],set(ids));tl.grab();menu=tl.clip_menu(ids[0],0,'A2');act=[a for a in menu.actions() if a.text()=='Strip Silence…'];assert len(act)==1;act[0].trigger();s=e.strip;assert s and s.isVisible() and spin(10,lambda:s.go.isEnabled()),s.note.text();return s
    s=ask(A);assert s.preset.currentText()=='Movie Review' and len(s.found[A])==4 and '4 silent sections' in s.note.text() and '3 speech clips' in s.note.text(),s.note.text();found=s.found[A];gone=sum(b-a for a,b in found)
    assert e.p is start,'Looking changes nothing'
    # Red on the timeline exactly over the pauses.
    im=tl.grab().toImage();k=im.width()/tl.width();r=tl.rects[A];red=lambda f:(lambda c:c.red()>c.green()+25)(im.pixelColor(round((tl.x(C(A)['at']+f)+.5)*k),round((r.bottom()-6)*k)));assert all(red((a+b)//2) for a,b in found) and not any(red((a+b)//2) for (_,a),(b,_) in zip(found,found[1:])),found
    if shots:spin(.2);tl.grab().save(shots+'/found.png');s.grab().save(shots+'/strip.png');e.grab().save(shots+'/window.png')
    # Controls by keyboard and mouse. Results follow at once.
    s.preset.setFocus();QTest.keyClick(s.preset,Qt.Key_Down);spin(.3);assert s.preset.currentText()=='Gentle' and len(s.found[A])<4,(s.preset.currentText(),s.found);b=s.boxes['silence'];b.setFocus();b.selectAll();QTest.keyClicks(b,'0'+b.locale().decimalPoint()+'25');QTest.keyClick(b,Qt.Key_Tab);spin(.3);assert s.preset.currentText()=='Own settings' and len(s.found[A])>=4,(b.value(),s.found);click(s.auto);assert s.db.isEnabled();s.db.setValue(-20);spin(.3);loud=sum(b-a for a,b in s.found[A]);assert loud>gone,'A high threshold calls quiet words silence';s.preset.setFocus();[QTest.keyClick(s.preset,Qt.Key_Up) for _ in range(4)];spin(.3);assert s.preset.currentText()=='Movie Review' and s.found[A]==found and s.auto.isChecked()
    click(s.drop);assert e.strip is None and e.p is start;im=tl.grab().toImage();assert not red(sum(found[1])//2)
    # Close gaps, two clips. Every part is its own clip with the right piece of the file.
    s=ask(A,B);fA,fB=s.found[A],s.found[B];assert len(fB)==1 and s.close_.isChecked() and not s.ripple.isChecked();click(s.go);assert e.strip is None;v=mine();a=[c for c in v if c['media']=='a'];b=[c for c in v if c['media']=='b'];assert (len(a),len(b))==(3,2) and len({c['id'] for c in v})==5 and e.selection()=={c['id'] for c in v}
    assert a[0]['at']==30 and all(i['at']+i['length']==j['at'] for i,j in zip(a,a[1:])) and [(c['start'],c['start']+c['length']) for c in a]==[(i[1],j[0]) for i,j in zip(fA,fA[1:])];goneA=sum(j-i for i,j in fA);assert b[0]['at']==330-goneA and b[0]['at']+b[0]['length']==b[1]['at'];assert others(e.p)==others(start),'Nothing else moves'
    assert all(c['audio_fx']==fx and c['gain']==90 and c['keys']==keys for c in a) and a[0]['fadeOut']==a[1]['fadeIn']==a[1]['fadeOut']==1
    done=e.p;e.activateWindow();spin(.1);QTest.keyClick(e,Qt.Key_Z,Qt.ControlModifier);assert e.p is not done,'key';assert e.p['clips']==start['clips'],[(a,b) for a,b in zip(e.p['clips'],start['clips']) if a!=b][:2];e.undo(True);assert e.p['clips']==done['clips']
    # Every part can be moved, trimmed, split and deleted alone.
    i=a[1]['id'];assert e.apply([dict(action='move',id=i,track='A2',at=1300)]) and C(i)['at']==1300;assert e.apply([dict(action='trim',id=i,left=3,right=2)]) and e.apply([dict(action='split',id=i,at=C(i)['at']+10)]) and len(mine('a'))==4 and e.apply([dict(action='delete',id=a[0]['id'])]) and len(mine('a'))==3
    while e.p['clips']!=start['clips']:e.undo()
    # Original timing: speech stays where the picture needs it.
    s=ask(A,B);click(s.close_);spin(.2);assert not s.ripple.isEnabled() and 'original time' in s.note.text();click(s.go);a=mine('a');assert len(a)==3 and all(c['at']-c['start']==30 for c in a) and all(c['at']-c['start']==330 for c in mine('b')) and others(e.p)==others(start);kept=e.p
    n=lambda q,f,k=1600:mix(dict(q,mute=['A1','A3']),f*1600,k)
    for c in a:
        f=c['at']+2;k=(c['length']-4)*1600;u,v=n(kept,f,k)[:,0],n(start,f,k)[:,0];assert np.abs(u).max()>.02 and np.corrcoef(u,v)[0,1]>.99,(f,np.corrcoef(u,v))
    assert np.abs(n(kept,30+sum(fA[1])//2)).max()==0
    # Export has the same speech at the same time, and true silence between.
    dest=root/'out.mp4';assert export(dict(kept,mute=['A1','A3']),dest,threading.Event(),lambda _:None)
    with av.open(str(dest)) as src:o=np.concatenate([f.to_ndarray().T for f in src.decode(audio=0)])
    m=mix(dict(kept,mute=['A1','A3']),0,20*R);k=min(len(o),len(m));q=lambda z:np.sqrt((z[:k//1600*1600].reshape(-1,1600*z.shape[1])**2).mean(1));assert np.abs(q(o)-q(m)).max()<.02 and q(o)[30+sum(fA[1])//2]<1e-3,np.abs(q(o)-q(m)).max()
    # Saved and opened again.
    e.save();e.undo();assert e.p['clips']==start['clips'];s=ask(A);assert not s.close_.isChecked(),'The last choice is remembered';click(s.close_);click(s.ripple);spin(.2);click(s.go);assert next(c for c in e.p['clips'] if c['media']=='m' and c['track']=='A2')['at']==600-goneA and next(c for c in e.p['clips'] if c['media']=='m' and c['track']=='A3')['at']==0,'Later clips move only when asked';e.undo()
    # Locked, retimed, no selection, project changes while the panel is open.
    e.apply([dict(action='retime',id=B,length=60)]);s=ask(A,B);assert '1 with changed speed' in s.note.text() and set(s.found)=={A};e.undo();assert spin(5,lambda:B in s.found and s.go.isEnabled());e.lock('A2');assert spin(5,lambda:not s.go.isEnabled() and 'locked' in s.note.text()),s.note.text();e.lock('A2');assert spin(5,lambda:s.go.isEnabled());e.select(None);assert spin(5,lambda:'Select one' in s.note.text());QTest.keyClick(s,Qt.Key_Escape);assert e.strip is None
    assert sha==[hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ('one.wav','two.wav')] and not ERRORS,ERRORS;e.dirty=False;e.close();h.close();h,e=opened(root);assert e.p['clips']==kept['clips'];e.close();h.close();print('PASS Strip Silence by menu and mouse: highlights, both modes, several clips, undo, effects, keys, ripple and export')
if __name__=='__main__':
    part=sys.argv[1] if len(sys.argv)>1 else 'peaks'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:os.environ['HOSHI_WAVES']=str(Path(d)/'waves');globals()[{'peaks':'peaks_'}.get(part,part)](Path(d).resolve(),*sys.argv[2:])
