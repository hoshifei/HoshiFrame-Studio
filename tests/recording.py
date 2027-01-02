"""Voice-over recording with a simulated sound card. No test here opens a real microphone or speaker.

python -m tests.recording engine | sync | controls | script | voice | mouse_empty | mouse_full
An error inside a Qt event only opens a message in the program, so here every one of them fails the test.
The simulated microphone hears what the simulated speaker plays, with the delays of real devices. So the recorded file must
fit the sound of the timeline, and the difference is the real synchronization error of the program."""
import os,sys,tempfile,threading,time,wave
from pathlib import Path
from types import SimpleNamespace as NS
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');os.environ['HOSHI_TEST']='1'
import faulthandler;faulthandler.dump_traceback_later(110,exit=True)
import numpy as np
from engine import recording
from engine.media import probe,mix,samples
from engine.project import edit,new,save,read,end
R=48000

def wav(path,x):
    x=np.asarray(x);x=x.reshape(len(x),-1)
    with wave.open(str(path),'wb') as w:w.setnchannels(x.shape[1]);w.setsampwidth(2);w.setframerate(R);w.writeframes((x.clip(-1,1)*32767).astype('<i2').tobytes())
def pcm(path):
    import av
    with av.open(str(path)) as f:
        out=[]
        for v in f.decode(audio=0):a=v.to_ndarray();out.append(a.T if v.format.is_planar else a.reshape(-1,v.layout.nb_channels))
    x=np.concatenate(out);return x.astype('f')/(1 if x.dtype.kind=='f' else 2**31 if x.dtype==np.int32 else 32768)
ERRORS=[]
class Room:
    """Air between a speaker and a microphone."""
    def __init__(self):self.log=[];self.lock=threading.Lock();self.outs=0
    def play(self,t,x):
        with self.lock:self.log.append((t,x))
    def hear(self,t,n):
        out=np.zeros(n,'f')
        with self.lock:near=[v for v in self.log if v[0]<t+n/R and v[0]+len(v[1])/R>t]
        for a,x in near:
            i=round((a-t)*R);lo=max(0,i);hi=min(n,i+len(x))
            if hi>lo:out[lo:hi]+=x[lo-i:hi-i]
        return out
class Speaker:
    room=None;latency=.06
    def __init__(self,samplerate,channels,dtype,latency,callback=None,blocksize=1024):self.fn=callback;self.n=blocksize;self.active=False;self.halt=threading.Event()
    def start(self):self.active=True;Speaker.room.outs+=1;self.t=threading.Thread(target=self.run,daemon=True);self.t.start()
    def run(self):
        import sounddevice as sd
        first=time.monotonic()+.06;k=0
        while not self.halt.is_set():
            due=first+k*self.n/R;time.sleep(max(0,due-.06-time.monotonic()));b=np.zeros((self.n,2),'f');now=time.monotonic()
            try:self.fn(b,self.n,NS(currentTime=now,outputBufferDacTime=due),NS(output_underflow=False))
            except (sd.CallbackAbort,sd.CallbackStop):break
            Speaker.room.play(due,b[:,0].copy());k+=1
        self.active=False
    def abort(self):self.halt.set()
    stop=close=abort
    def __enter__(self):self.start();return self
    def __exit__(self,*a):self.abort()
class Mic:
    """device, rate, channels, feed, hear: like recording.Microphone."""
    opened=[];mode='room';late=0.;wake=.05
    def __init__(self,device,rate,channels,feed,hear=False):
        if Mic.mode=='denied':raise ValueError(recording.DENIED)
        time.sleep(self.wake);Mic.opened.append(self);self.device=device;self.on=True;self.feed=feed;self.rate=rate;self.ch=channels;self.mode=Mic.mode;self.t=threading.Thread(target=self.run,daemon=True);self.t.start()
    def run(self):
        n=960;t0=time.monotonic();j=0;rng=np.random.default_rng(3)
        while self.on:
            a=t0+j*n/self.rate;time.sleep(max(0,a+n/self.rate+.012-time.monotonic()))
            if self.mode=='gone' and j>25:return
            x=np.arange(j*n,j*n+n);v={'room':lambda:Speaker.room.hear(a-Mic.late,n),'tone':lambda:.4*np.sin(x*.05),'loud':lambda:1.5*np.sin(x*.05),'silent':lambda:np.zeros(n),'gone':lambda:.4*np.sin(x*.05)}[self.mode]()
            if self.on:self.feed(np.repeat(np.asarray(v,'f')[:,None],self.ch,1),a+rng.uniform(-.001,.001))
            j+=1
    def close(self):self.on=False
class Trash:
    """Stands in for the recycle bin of the computer."""
    gone=[]
    @staticmethod
    def moveToTrash(f):Trash.gone.append(f);Path(f).unlink();return True
def shift(a,b):
    """Samples by which b is later than a."""
    n=1<<(len(a)+len(b)).bit_length();c=np.fft.irfft(np.fft.rfft(b,n)*np.conj(np.fft.rfft(a,n)),n);i=int(c.argmax());return i-n if i>n//2 else i

def engine(root):
    """Files, half an hour with drifting clocks, a full drive, lost blocks and a crash."""
    for bits in (16,24):
        for ch in (1,2):
            t=recording.Take(root/f'{bits}{ch}.wav',R,ch,bits);t.go(lambda:100.)
            x=.5*np.sin(np.arange(R)*.03)[:,None]*([1] if ch==1 else [1,.5])
            for i in range(0,R,960):t.feed(x[i:i+960],100+i/R)
            t.close();got=pcm(t.path);assert got.shape==(R,ch) and np.abs(got-x).max()<1e-4,(bits,ch,got.shape,np.abs(got-x).max());m=probe(t.path,30);assert m['frames']==30 and m['audio'];assert t.markpath.exists();t.done();assert not t.markpath.exists()
    assert t.count==50 and abs(t.peaks[:50].max()-.5)<.01
    # 31 minutes. The microphone runs 90 ppm fast and the output is the reference: 167 ms apart without correction.
    import ctypes,ctypes.wintypes as W
    class Mem(ctypes.Structure):_fields_=[('cb',W.DWORD),('f',W.DWORD)]+[(k,ctypes.c_size_t) for k in 'pw w a b c d page peak'.split()]
    k32=ctypes.WinDLL('kernel32');k32.GetCurrentProcess.restype=W.HANDLE;k32.K32GetProcessMemoryInfo.argtypes=[W.HANDLE,ctypes.c_void_p,W.DWORD]
    def used():m=Mem();m.cb=ctypes.sizeof(m);k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(),ctypes.byref(m),m.cb);return m.page/1e6
    t=recording.Take(root/'long.wav',R,1,16);t.go(lambda:0.,True);total=31*60;n=4800;fast=1+90e-6;before=used();most=0;began=time.monotonic();noise=np.random.default_rng(1).normal(0,.001,n).astype('f');pulse=np.ones(48,'f')*.8
    for j in range(int(total*fast*R/n)):
        a=j*n/(R*fast);x=noise.copy();s=np.floor(a/30+1)*30 # A pulse every 30 s of true time.
        i=round((s-a)*R*fast)
        if 0<=i<n-48:x[i:i+48]=pulse
        t.feed(x[:,None],a)
        if j%500==0:
            most=max(most,used()-before)
            while t.queue.qsize()>1000:time.sleep(.002)
    t.close();took=time.monotonic()-began;assert not t.problem and not t.lost,(t.problem,t.lost);worst=0;raw=np.memmap(t.path,'<i2',mode='r',offset=44)
    for s in range(30,total-30,30):
        w=np.abs(raw[int((s-.4)*R):int((s+.4)*R)].astype('i4'));hit=np.flatnonzero(w>15000)
        if len(hit):worst=max(worst,abs(hit[0]/R-.4))
    print(f'31 minutes: {t.seconds:.2f} s, {t.moved} corrections, worst error {worst*1000:.1f} ms, memory +{most:.0f} MB, {total/took:.0f} times real time');assert abs(t.seconds-total)<.12 and worst<.012 and most<80 and t.moved>10;del raw;t.path.unlink()
    # Lost blocks leave a gap of the same length, so later words stay in place.
    t=recording.Take(root/'lost.wav',R,1,16);t.go(lambda:0.);x=np.zeros(R*2,'f');x[R+4800:R+4900]=.9
    for i in range(0,2*R,960):
        if not 9600<=i<28800:t.feed(x[i:i+960,None],i/R,i==28800)
    t.close();got=pcm(t.path)[:,0];assert t.lost==1 and len(got)==2*R and abs(int(np.flatnonzero(got>.5)[0])-R-4800)<3
    # Playback that starts later: earlier sound is dropped to the sample. Delay correction moves the voice earlier.
    for delay,want in ((0,9600),(.1,4800)):
        zero=[None];t=recording.Take(root/f'late{delay}.wav',R,1,16,0,delay);t.go(lambda:zero[0]);x=np.zeros(R,'f');x[24000]=.9
        for i in range(0,R,960):
            if i==19200:t.call(lambda:None);zero[0]=.3
            t.feed(x[i:i+960,None],i/R)
        t.close();assert int(pcm(t.path)[:,0].argmax())==want
    # A drive that fills up ends the recording and keeps it.
    room=[10**12];t=recording.Take(root/'full.wav',R,1,16,free=lambda f:room[0]);t.go(lambda:0.);t.feed(x[:,None],0.);t.call(lambda:None);room[0]=5e7;t.checked=0;t.feed(x[:,None],1.);t.call(lambda:None);t.feed(x[:,None],2.);t.close();assert 'almost full' in t.problem and 0<t.seconds<=2 and len(pcm(t.path))==t.written
    try:recording.Take(root/'no.wav',free=lambda f:10);raise AssertionError
    except ValueError as exc:assert '300 MB' in str(exc)
    # A process that dies while it records: the file is repaired. A recording that still runs is left alone.
    import subprocess
    code="import sys,os,time,numpy as np;from pathlib import Path;from engine.recording import Take\nt=Take(Path(sys.argv[1])/'crash.wav',48000,1,24,info=dict(project='P',at=77,track='A2'));t.go(lambda:0.)\nfor i in range(200):t.feed(np.full((960,1),.25,'f'),i*.02)\nt.call(lambda:None);print(os.getpid(),flush=True);time.sleep(30)"
    folder=root/'crash';folder.mkdir();child=subprocess.Popen([sys.executable,'-c',code,str(folder)],stdout=subprocess.PIPE,text=True);pid=int(child.stdout.readline());assert recording.interrupted(folder,'P')==[];os.kill(pid,9);child.wait();time.sleep(.2)
    f=recording.interrupted(folder,'P');assert len(f)==1 and f[0]['at']==77 and f[0]['track']=='A2' and f[0]['seconds']>3 and recording.interrupted(folder,'Other')==[],f;assert np.allclose(pcm(f[0]['path']),.25,atol=1e-3)
    # The real microphone refuses to open in a test.
    try:recording.Microphone('x',R,1,None);raise AssertionError
    except RuntimeError:pass
    print('PASS files, half an hour, drift, lost sound, late playback, full drive and crash')

def studio_(root,length=8,name='p'):
    global app,spin,e,h,SET
    import studio,sounddevice as sd
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QMessageBox
    from tests.desk import film
    import record_ui;Trash.gone=[];record_ui.QFile=Trash;Speaker.room=Room();sd.OutputStream=Speaker;sd.InputStream=None;QMessageBox.question=staticmethod(lambda *a,**k:QMessageBox.Yes)
    if not globals().get('app'):app=studio.start()
    sys.excepthook=lambda t,v,tb:(ERRORS.append(repr(v)),sys.__excepthook__(t,v,tb))
    def spin(s=.1,until=None):
        stop=time.monotonic()+s
        while time.monotonic()<stop:
            app.processEvents();time.sleep(.002)
            if until and until():return True
        return until is None
    globals()['spin']=spin;studio.SET=SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);film(root/'a.mp4',length)
    x=np.random.default_rng(5).normal(0,.12,length*R);wav(root/'movie.wav',x);p=new(640,360,30);p['media'].update(v=probe(root/'a.mp4',30),m=probe(root/'movie.wav',30));p=edit(p,[dict(action='append',media='v',track='V1',at=0,part='video'),dict(action='append',media='m',track='A1',at=0)])
    path=root/(name+'.hoshiproject');save(path,p);h=studio.Home();h.open(path);e=h.live.editor;e.resize(1366,720);e.show();spin(.3);r=e.recorder;r.open=Mic;r.list=lambda fresh=False:[dict(name='Test microphone',channels=2,standard=True)];r.put('countdown',0);Mic.mode='room';Mic.opened.clear();return r
def clip_of():return next(c for c in e.p['clips'] if c['id']==e.sel)
def heard(c,quiet=()):
    """How late a recorded clip is against the movie sound at its place, in samples."""
    a=samples(e.p,c['at']);x=pcm(e.p['media'][c['media']]['path'])[:,0];ref=mix(dict(e.p,clips=[k for k in e.p['clips'] if k['track']=='A1']),a,len(x))[:,0];n=len(x)//2;return shift(ref[:n],x[:n]),shift(ref[n:],x[n:])

def sync(root,shots=None):
    """Start, pause, resume and stop on a playing timeline, measured in samples."""
    r=studio_(root);worst=[]
    for at in (0,37):
        e.seek(at);r.begin();assert spin(4,lambda:r.state=="recording"),(r.state,r.note,e.isVisible());assert spin(5,lambda:r.take.seconds>1.6);assert e.f>at+20;r.finish();c=clip_of();assert c['at']==at and c['track']=='A2' and not e.play.running and r.state=='off';d=heard(c);worst+=d;print('at',at,'late by',[round(v/48,2) for v in d],'ms');e.undo();assert len(e.p['clips'])==2 and Path(e.p['media'].get(c['media'],{}).get('path',root)).exists()
    # Pause and resume leave no gap and no shift.
    e.seek(10);r.begin();spin(4,lambda:r.take and r.take.seconds>1);r.pause();assert r.state=='paused' and not Mic.opened[-1].on and not e.play.running;s=r.take.seconds;assert e.f==10+int(s*30);spin(.4);assert r.take.seconds==s;opened=len(Mic.opened);r.pause();spin(4,lambda:r.take.seconds>s+1.2);assert len(Mic.opened)==opened+1;r.finish();c=clip_of();d=heard(c);worst+=d;print('pause and resume late by',[round(v/48,2) for v in d],'ms')
    x=pcm(e.p['media'][c['media']]['path'])[:,0];w=np.abs(x[:len(x)//480*480]).reshape(-1,480).max(1);assert (w<.01).sum()<=2,'gap of '+str((w<.01).sum()*10)+' ms'
    # A known late device is corrected by the setting.
    e.undo();Mic.late=.12;r.put('delay',120);e.seek(5);r.begin();spin(4,lambda:r.take and r.take.seconds>1.2);r.finish();d=heard(clip_of());worst+=d;Mic.late=0;r.put('delay',0);e.undo();assert max(map(abs,worst))<R*.004,worst
    # The timeline ends first. The recording goes on.
    e.seek(end(e.p)-20);r.begin();spin(4,lambda:r.take and r.take.seconds>2);assert r.state=='recording' and not e.play.running and 'ended' in r.note;r.finish();c=clip_of();assert c['length']>=58 and end(e.p)>=c['at']+c['length'];e.undo()
    # Silent playback: the movie is not in the room, the picture still runs.
    r.put('silent',True);e.seek(0);r.begin();spin(4,lambda:r.take and r.take.seconds>.8);assert e.f>10;r.finish();assert np.abs(pcm(e.p['media'][clip_of()['media']]['path'])).max()<.001;e.undo();r.put('silent',False)
    # Without playback.
    r.put('play',False);Mic.mode='tone';e.seek(50);r.begin();spin(4,lambda:r.take and r.take.seconds>.6);assert e.f==50 and not e.play.running;r.finish();c=clip_of();assert c['at']==50 and .5<c['length']/30<1.2
    # Saved, opened again and exported.
    e.save();q=read(e.path);assert q['clips'][-1]['id']==c['id']
    e.dirty=False;e.close();h.close();spin(.2);return root,q,c
def export(root):
    """The export holds the narration at its place, louder than the lowered movie."""
    from engine import encoders,exporting
    root,q,c=sync(root);q=edit(q,[dict(action='ducking',rule=dict(sources=['A2'],reduction=30))]);out=root/'out.mp4';from tests.clips import worker;assert worker(encoders.deliver)(q,out,threading.Event(),lambda *_:None,'h264_mf',report=exporting.Progress())
    x=pcm(out)[:,0];f=lambda s:round(s*R);at=c['at']/30;stop=at+c['length']/30;voice=pcm(q['media'][c['media']]['path'])[:,0];tone=lambda v:abs(np.exp(-1j*np.arange(len(v))*.05)@v)/len(v)*2
    inside=tone(x[f(at+.1):f(at+.4)]);before=tone(x[f(at-1):f(at-.7)]);
    assert inside>.2 and before<.02,(inside,before);start=next(k for k in range(-150,150) if tone(x[f(at+k/1000):f(at+k/1000)+480])>.14)/1000+.005;print(f'exported tone {inside:.2f} inside, {before:.3f} before, starts {start*1000:.0f} ms from its frame');assert abs(start)<.04
    print('PASS synchronization, pause, late devices, silent playback, end of the timeline, reopening and export')
def controls(root,shots=None):
    """Real buttons, keys and the timeline."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QMessageBox,QPushButton
    r=studio_(root);tl=e.timeline;P=e.voice_panel;Mic.mode='tone';asked=[];snap=lambda n:shots and (spin(.1),e.grab().save(f'{shots}/{n}.png'))
    # Opening the editor, the workspace and every tab leaves the microphone alone. The first use asks.
    e.record_voice();spin(.2);[(P.tabs.setCurrentIndex(i),spin(.1)) for i in (0,1,2,0)];assert not Mic.opened and P.isVisible() and e.page=='Voice-over'
    QMessageBox.question=staticmethod(lambda *a,**k:(asked.append(a[2]),QMessageBox.No)[1]);r.begin();assert not Mic.opened and r.state=='off' and 'Test microphone' in asked[0];QMessageBox.question=staticmethod(lambda *a,**k:QMessageBox.Yes)
    # Every audio track has a microphone button. A1 has sound here, so nothing is covered.
    def mic_at(t):y,n=tl.rows()[t];return tl.buttons(t,y,n)['record'].center()
    e.apply([dict(action='track',mode='add',track='A3')]);tl.set_height(46);spin(.1);assert all('record' in tl.buttons(t,0,46) for t in ('A1','A2','A3')) and 'record' not in tl.buttons('V1',0,46)
    e.seek(30);r.put('countdown',3);snap('idle');QTest.mouseClick(tl,Qt.LeftButton,Qt.NoModifier,mic_at('A3'));assert spin(3,lambda:r.state=='countdown');t0=time.monotonic();spin(.2);assert r.badge.isVisible() and r.badge.text()=='3' and Mic.opened[-1].on;snap('countdown');assert spin(4,lambda:r.state=='recording');assert 2.6<time.monotonic()-t0<3.4
    assert spin(4,lambda:r.take.seconds>1);assert 'REC' in r.badge.text() and P.clock.text()!='00:00.0' and P.level.v>.3 and P.go.text().endswith('Stop');snap('recording')
    # The waveform grows on the track, in the picture that is really drawn.
    y,n=tl.rows()['A3'];im=tl.grab().toImage();k=im.width()/tl.width();col=im.pixelColor(round((tl.x(40))*k),round((y+n/2)*k));assert col.red()>180,(col.getRgb());assert im.pixelColor(round(tl.x(28)*k),round((y+n/2)*k)).red()<60
    # Nothing can change the timeline now, neither a person nor an agent.
    f=e.f;before=e.p;e.seek(0);assert e.play.running and e.f>=f
    try:e.commit(edit(e.p,[dict(action='marker',at=3)]),'MCP Test');raise AssertionError
    except ValueError as exc:assert 'recording' in str(exc)
    e.undo();assert e.p is before
    QTest.mouseClick(P.pause,Qt.LeftButton);assert r.state=='paused' and P.pause.text()=='Resume' and not Mic.opened[-1].on;snap('paused');QTest.mouseClick(P.pause,Qt.LeftButton);assert spin(3,lambda:r.state=='recording');spin(.4);QTest.mouseClick(P.go,Qt.LeftButton);assert r.state=='off' and not r.badge.isVisible() and e.sel,r.note
    c=clip_of();first=c;assert c['track']=='A3' and c['at']==30 and e.p['media'][c['media']]['bin']=='Recordings' and Path(e.p['media'][c['media']]['path']).parent==root/'Recordings' and not list((root/'Recordings').glob('*.json'))
    # An ordinary clip: waveform picture, move, trim, split, effect, undo, redo.
    e.play.stop();assert spin(8,lambda:tl.strips.tile((e.p['media'][c['media']]['path'],'audio',0.,1.)) is not None);assert e.apply([dict(action='move',id=c['id'],at=60),dict(action='trim',id=c['id'],left=5,right=0),dict(action='split',id=c['id'],at=75)]);assert sum(v['track']=='A3' for v in e.p['clips'])==2;e.undo();on3=lambda:next(v for v in e.p['clips'] if v['track']=='A3');assert on3()==first;e.undo();assert not any(v['track']=='A3' for v in e.p['clips']);file=Path(e.p['media'].get(first['media'],dict(path=root/'Recordings'))['path']);assert len(list((root/'Recordings').glob('*.wav')))==1;e.undo(True);assert on3()==first;e.select(first['id'])
    # Again from the same place. The sound settings stay, the old file stays, undo brings the old take back.
    r.put('countdown',0);e.apply([dict(action='audio_fx',id=first['id'],items=[dict(name='Compressor',amount=50,enabled=True)])]);QTest.mouseClick(P.again,Qt.LeftButton);assert spin(3,lambda:r.state=='recording');spin(.6);QTest.keyClick(e,Qt.Key_F9);assert r.state=='off';c=clip_of();mine=[v for v in e.p['clips'] if v['track']=='A3'];assert mine==[c] and c['at']==30 and c['media']!=first['media'] and c['audio_fx'][0]['name']=='Compressor';e.undo();assert next(v for v in e.p['clips'] if v['track']=='A3')['media']==first['media'];e.undo(True);assert len(list((root/'Recordings').glob('*.wav')))==2
    # A track with sound at this place: another track, and the reason. Then a clip that is in the way further on.
    e.seek(35);r.begin('A3');spin(3,lambda:r.state=='recording');assert r.job['track']=='A2' and e.p['clips'];spin(.3);QTest.keyClick(e,Qt.Key_Space);assert r.state=='off' and clip_of()['track']=='A2' and clip_of()['at']==35;e.undo()
    e.seek(20);r.begin('A3');spin(3,lambda:r.take and r.take.seconds>.8);r.finish();assert clip_of()['track']!='A3' and sum(v['track']=='A3' for v in e.p['clips'])==1;e.undo()
    e.lock('A2');e.seek(0);r.begin('A2');spin(3,lambda:r.take and r.take.seconds>.3);assert r.job['track'] not in ('A1','A2');n=len(e.p['clips']);QTest.keyClick(e,Qt.Key_F9,Qt.ControlModifier|Qt.ShiftModifier);assert r.state=='off' and len(e.p['clips'])==n and e.f==0 and not Mic.opened[-1].on;e.lock('A2')
    # Cancel during the countdown and while the device wakes up closes it.
    assert len(Trash.gone)==1;have=len(list((root/'Recordings').iterdir()));r.put('countdown',3);r.begin();spin(3,lambda:r.state=='countdown');QTest.mouseClick(P.drop,Qt.LeftButton);assert r.state=='off' and not Mic.opened[-1].on;Mic.wake=.4;r.begin();spin(.05);assert r.state=='opening';r.cancel();spin(.6);assert not Mic.opened[-1].on and r.state=='off';Mic.wake=.05;r.put('countdown',0);assert len(list((root/'Recordings').iterdir()))==have
    # Problems: no permission, silence, too loud, unplugged. Each has its own explanation, and sound that exists is kept.
    Mic.mode='denied';r.begin();spin(1,lambda:r.state=='off');assert 'Privacy' in r.note and len(list((root/'Recordings').iterdir()))==have
    r.put('play',False);Mic.mode='silent';r.begin();assert spin(5,lambda:'muted' in r.note);r.cancel();Mic.mode='loud';r.begin();spin(3,lambda:r.take and r.take.seconds>.4);assert P.level.over;snap('loud');r.finish();assert 'Too loud' in r.note;e.undo()
    Mic.mode='gone';r.begin('A2');assert spin(5,lambda:r.state=='off');assert 'disconnected' in r.note and 'kept' in r.note and clip_of()['track']=='A2' and clip_of()['length']>12;e.undo()
    real=r.list;r.list=lambda fresh=False:[];n=len(Mic.opened);r.begin();assert r.state=='off' and 'No microphone' in r.note and len(Mic.opened)==n;r.list=real;r.put('device','Gone one');assert r.device()=='Gone one';r.put('device','')
    # The test shows the level and saves nothing.
    Mic.mode='tone';files=len(list((root/'Recordings').iterdir()));P.tabs.setCurrentIndex(1);QTest.mouseClick(P.mic.test,Qt.LeftButton);assert spin(2,lambda:P.level.v>.3),(r.state,r.note,P.level.v);snap('microphone');QTest.mouseClick(P.mic.test,Qt.LeftButton);assert r.state=='off' and 'good' in r.note,r.note
    assert len(list((root/'Recordings').iterdir()))==files
    # A mistake inside the program turns the microphone off.
    go=r.go;r.go=lambda:1/0;r.begin();spin(1,lambda:r.state=='off');assert r.state=='off' and not Mic.opened[-1].on;r.go=go
    # Stereo, 44.1 kHz, own folder. Closing the editor while it records keeps the take.
    r.put('channels',2);r.put('rate',44100);r.put('folder',str(root/'Own'));r.begin();spin(3,lambda:r.take and r.take.seconds>.5);r.finish();m=e.p['media'][clip_of()['media']];assert Path(m['path']).parent==root/'Own'
    with wave.open(m['path']) as w:assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(2,44100,3)
    e.undo();n=len(e.p['clips']);r.put('folder','');r.begin();spin(3,lambda:r.take and r.take.seconds>.5);e.dirty=True;e.close();assert r.state=='off' and len(e.p['clips'])==n+1 and not Mic.opened[-1].on
    # A recording that a crash cut off is offered when the project opens.
    save(root/'q.hoshiproject',read(root/'p.hoshiproject'));t=recording.Take(root/'Recordings'/'Narration cut.wav',R,1,24,info=dict(project=str(root/'q.hoshiproject'),at=40,track='A2'));t.go(lambda:0.);t.feed(np.full((R,1),.2,'f'),0.);t.call(lambda:None);t.sizes();[f.close() for f in (t.file,t.mark)];t.file=None
    h.open(root/'q.hoshiproject');e2=h.live.editor;e2.recorder.offer();c=next(v for v in e2.p['clips'] if e2.p['media'][v['media']].get('bin')=='Recordings');assert c['at']==40 and c['length']==30 and not list((root/'Recordings').glob('*.json'));e2.dirty=False;e2.close();h.close();print('PASS microphone buttons, countdown, live waveform, pause, retake, protection, problems, test, folders, closing and recovery')

def script(root,shots=None):
    """Teleprompter in Sinhala, Singlish and English, with recording by sections."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    import zipfile
    r=studio_(root);from PySide6.QtGui import QFontDatabase;QFontDatabase.addApplicationFont('C:/Windows/Fonts/Nirmala.ttc') # The offscreen platform skips font collections.
    Mic.mode='tone';e.record_voice();S=e.voice_panel.script;spin(.2);snap=lambda n:shots and (spin(.1),e.grab().save(f'{shots}/{n}.png'))
    parts=['\u0d86\u0dba\u0dd4\u0db6\u0ddd\u0dc0\u0db1\u0dca! \u0d85\u0daf \u0d85\u0db4\u0dd2 \u0d9a\u0dad\u0dcf \u0d9a\u0dbb\u0db1\u0dca\u0db1\u0dda \u0d85\u0dbd\u0dd4\u0dad\u0dca \u0da0\u0dd2\u0dad\u0dca\u200d\u0dbb\u0db4\u0da7\u0dba\u0d9a\u0dca \u0d9c\u0dd0\u0db1.','Machan, me film eka nam patta! Mama kiyannam aei kiyala.','The story begins in a small town. Nobody expects what comes next, and that is why the first act works so well.']+[f'Part {i}. '+'A longer sentence that fills some lines of the page. '*4 for i in range(4,9)]
    text='\n\n'.join(parts)
    for name,data in (('u8.txt',text.encode()),('u16.txt',text.encode('utf-16')),('bom.md',text.encode('utf-8-sig'))):(root/name).write_bytes(data);from_=__import__('engine.script',fromlist=['x']);assert from_.load(root/name)==text,name
    with zipfile.ZipFile(root/'d.docx','w') as z:z.writestr('word/document.xml','<w:document><w:body>'+''.join(f'<w:p><w:r><w:t xml:space="preserve">{v} &amp;</w:t></w:r></w:p>' for v in parts)+'</w:body></w:document>')
    assert from_.load(root/'d.docx').split('\n\n')[0]==parts[0]+' &';(root/'bad.docx').write_bytes(b'x')
    try:from_.load(root/'bad.docx');raise AssertionError
    except ValueError:pass
    # Import, save, open again. The script has no undo step of its own.
    steps=len(e.history);S.load(str(root/'u8.txt'));spin(.2);assert e.p['script']['text']==text and len(e.history)==steps and e.dirty and S.stack.currentIndex()==1 and len(S.view.items)==8;e.save();assert read(e.path)['script']['text']==text
    e.apply([dict(action='marker',at=5)]);S.show_(0);S.text.setPlainText(text+' More.');S.keep();e.undo();assert e.p['script']['text'].endswith('More.') and S.text.toPlainText().endswith('More.');S.text.setPlainText(text);S.keep();S.show_(1);spin(.1);snap('prompter')
    # Every Sinhala letter has a real glyph in the text that is drawn.
    from PySide6.QtGui import QTextLayout;block=S.view.document().findBlockByNumber(1);lay=QTextLayout(parts[0],block.begin().fragment().charFormat().font());lay.beginLayout();lay.createLine();lay.endLayout();runs=lay.glyphRuns();assert runs and all(g for run in runs for g in run.glyphIndexes()) and 'Nirmala' in runs[0].rawFont().familyName(),[(q.rawFont().familyName(),q.glyphIndexes()[:8]) for q in runs]
    # Speed and size change it. Pause holds it. The wheel moves it and it goes on from there.
    P=S.view;tops=P.spans();QTest.mouseClick(S.scroll,Qt.LeftButton);a=P.pos;spin(.5);slow=P.pos-a;S.speed.setValue(280);a=P.pos;spin(.5);assert slow>3 and 1.4<(P.pos-a)/slow<2.9,(slow,P.pos-a);e.setFocus();QTest.keyClick(e,Qt.Key_Space,Qt.ShiftModifier);a=P.pos;spin(.3);assert P.pos==a and not S.rolling;P.verticalScrollBar().setValue(int(a)+60);assert P.pos==int(a)+60;S.roll(True);spin(.2);assert int(a)+60<P.pos<a+160;S.roll(False);S.font_.setValue(40);assert P.spans()[-1][1]>tops[-1][1]*1.2;S.font_.setValue(24)
    # The whole script at reading speed: 60 words at 280 words a minute.
    words=sum(v['words'] for v in P.items);P.go(0);n=0
    while P.roll(.05,280) and n<20000:n+=1
    assert abs(n*.05/(words/280*60)-1)<.12,(n*.05,words/280*60);P.mark(0);P.to(0)
    # Sections: each one lands after the one before, is marked, and can be repeated alone. The text follows the recording.
    r.put('play',True);e.seek(0);ids=[]
    for i in range(2):
        assert P.at==i;QTest.mouseClick(S.section,Qt.LeftButton);assert spin(3,lambda:r.state=='recording');a=P.pos;spin(.7);assert S.rolling and P.pos>a and P.at==i,(i,S.rolling,P.pos,a,P.at);QTest.mouseClick(S.section,Qt.LeftButton);assert r.state=='off' and not S.rolling;ids.append(e.sel)
    x,y=[next(c for c in e.p['clips'] if c['id']==i) for i in ids];assert x['at']==0 and y['at']==x['at']+x['length'] and x['track']==y['track'];assert [S.done(v['key']) for v in P.items][:3]==[True,True,False] and P.at==2;snap('sections')
    S.step(-1);assert 'again' in S.section.text();QTest.mouseClick(S.section,Qt.LeftButton);spin(3,lambda:r.take and r.take.seconds>.3);r.finish();z=clip_of();assert z['at']==y['at'] and not any(c['id']==y['id'] for c in e.p['clips']) and S.done(P.items[1]['key']);e.undo();assert any(c['id']==y['id'] for c in e.p['clips'])
    e.save();q=read(e.path);assert len(q['script']['takes'])>=2;S.show_(0);S.text.setPlainText(text.replace('Machan','Malli'));S.show_(1);assert [S.done(v['key']) for v in P.items][:2]==[True,False]
    # A laptop screen: script, picture and timeline at the same time, nothing pushed out.
    for w,h_ in ((1366,700),(1280,650)):
        e.resize(w,h_);e.reset_layout();spin(.4);at=lambda v:v.mapTo(e,v.rect().topLeft());assert e.width()<=w+2 and e.height()<=h_+2,(e.width(),e.height());assert P.height()>=100 and P.width()>=300 and e.program.width()>=380 and e.program.height()>=180 and e.timeline.height()>=90,(P.size(),e.program.size(),e.timeline.size())
        for b in (e.voice_panel.go,e.voice_panel.drop,S.section,S.scroll,S.speed):p=at(b);assert b.isVisible() and p.x()>=0 and p.x()+b.width()<=w and p.y()+b.height()<=e.timeline.mapTo(e,e.timeline.rect().topLeft()).y()+4,(w,b,p)
        snap(f'laptop{w}')
    e.dirty=False;e.close();h.close();print('PASS script import, Sinhala, scrolling, sections, saving and laptop layout')

def voice(root,shots=None):
    """Clean-up, level, effects and lowering, measured. The recorded file never changes."""
    import hashlib
    from engine import dsp,ducking,automation
    from sound_ui import levels,noise_of
    rng=np.random.default_rng(2);t=np.arange(12*R)/R;talk=((t%3)<2).astype('f');voice_=.05*talk*(np.sin(2*np.pi*180*t)+.6*np.sin(2*np.pi*900*t)+.3*np.sin(2*np.pi*3000*t))*(1+.5*np.sin(2*np.pi*4*t));noise=rng.normal(0,.0035,len(t));x=voice_+noise;wav(root/'voice.wav',x);db=lambda v:20*np.log10(max(1e-9,float(np.sqrt(np.mean(np.square(v))))))
    r=studio_(root,14);p=e.p;key='n';m=probe(root/'voice.wav',30);m['bin']='Recordings';e.commit(edit(dict(p,media=p['media']|{key:m}),[dict(action='append',media=key,track='A2',at=30)]));c=next(c for c in e.p['clips'] if c['track']=='A2');cid=c['id'];sha=hashlib.sha256((root/'voice.wav').read_bytes()).hexdigest()
    solo=lambda items:mix(dict(e.p,clips=[dict(c,audio_fx=items)],ducking=dict(e.p['ducking'],enabled=False)) if 'ducking' in e.p else dict(e.p,clips=[dict(c,audio_fx=items)]),R,12*R)
    item=lambda n,**s:dict(name=n,amount=100,enabled=True,settings=s);raw=solo([]);quiet=lambda y:np.concatenate([y[int((3*k+2.4)*R):int((3*k+2.9)*R)] for k in range(3)]);loud=lambda y:np.concatenate([y[int((3*k+.3)*R):int((3*k+1.8)*R)] for k in range(3)])
    band=lambda y,f:abs(np.exp(-2j*np.pi*f*np.arange(len(y))/R)@y[:,0])/len(y);change=lambda y,f:20*np.log10(band(loud(y),f)/band(loud(raw),f))
    y=solo([item('Noise reduction',reduction=20,floor=round(noise_of(e.p,[cid])+9))]);nr=db(quiet(y))-db(quiet(raw));assert nr<-9 and abs(db(loud(y))-db(loud(raw)))<1.5,(nr,db(loud(y))-db(loud(raw)))
    y=solo([item('Noise gate',threshold=-40,reduction=20)]);gate=db(quiet(y))-db(quiet(raw));assert -22<gate<-15 and abs(db(loud(y))-db(loud(raw)))<1.5,(gate,db(loud(y))-db(loud(raw)))
    y=solo([item('Parametric EQ',low=6,low_freq=300,mid=0,high=-6,high_freq=3000)]);assert 2<change(y,180)<6.5 and abs(change(y,900))<2.5 and change(y,3000)<-2,[change(y,f) for f in (180,900,3000)]
    y=solo([item('High-pass',frequency=400)]);assert change(y,180)<-8 and abs(change(y,3000))<.5
    y=solo([item('Compressor',threshold=-40,ratio=8,attack=2,release=60)]);crest=lambda v:20*np.log10(np.abs(v).max())-db(v);assert crest(loud(y))<crest(loud(raw))-1,(crest(loud(y)),crest(loud(raw)))
    y=solo([item('Voice level',gain=30),item('Limiter',ceiling=-6)]);assert np.abs(y).max()<=10**(-6/20)*1.02 and db(loud(y))>-16,(np.abs(y).max(),db(loud(y)))
    s=(.2*np.random.default_rng(1).normal(0,1,2*R)).astype('f');s=np.fft.irfft(np.fft.rfft(s)*(np.fft.rfftfreq(len(s),1/R)>5000)).astype('f');d=dsp.run(np.stack([s,s],1),((('De-esser',100,(('strength',90),))),));assert db(d)<db(s)-1,(db(d),db(s))
    # Nothing is shifted in time, and old effects without exact settings sound as before.
    y=solo([item('High-pass',frequency=60),item('Noise reduction',reduction=8),item('Compressor'),item('Voice level',gain=6),item('Limiter')]);late=shift(raw[:4*R,0],y[:4*R,0]);print('delay of the whole chain',round(late/48,2),'ms');assert abs(late)<R*.002
    dsp.validate([dict(name='Compressor',amount=50,enabled=True)])
    for bad in (dict(name='Compressor',amount=50,enabled=True,settings=dict(ratio=99)),dict(name='Limiter',amount=50,enabled=True,settings=dict(x=1)),dict(name='Limiter',amount=50,enabled=True,settings=5)):
        try:dsp.validate([bad]);raise AssertionError
        except ValueError:pass
    # The panel: preset, a slider, off and on, level.
    e.record_voice();V=e.voice_panel.sound;e.voice_panel.tabs.setCurrentIndex(2);e.select(cid);spin(.2);V.refresh();V.use('Movie review');assert spin(9,lambda:'is on' in V.note.text());now=lambda:next(c for c in e.p['clips'] if c['id']==cid);assert [i['name'] for i in now()['audio_fx']][:2]==['High-pass','Noise reduction'] and len(now()['audio_fx'])==8;w=V.rows['Compressor'][1]['ratio'];w.set(6);w.done.emit(6);assert next(i for i in now()['audio_fx'] if i['name']=='Compressor')['settings']['ratio']==6;V.rows['Noise gate'][0].setChecked(False);assert not next(i for i in now()['audio_fx'] if i['name']=='Noise gate')['enabled']
    V.level();assert spin(20,lambda:'brought' in V.note.text()),V.note.text();got=levels(e.p,[cid],None,{cid:now()['audio_fx']})[cid];print('voice level',round(got[0],1),'dB, peak',round(got[1],1),'dB');assert abs(got[0]+18)<2 and got[1]<=-.8
    if shots:spin(.2);e.grab().save(shots+'/voice.png')
    # Lowering: measured in the mix, alone and next to the voice, from any starting point.
    V.duck.setChecked(True);assert e.p['ducking']['sources']==['A2'] and e.p['ducking']['enabled'];movie=lambda q,a,n:mix(dict(q,clips=q['clips']),a,n)-mix(dict(q,clips=[k for k in q['clips'] if k['track']=='A2']),a,n);q=e.p;g=q['ducking']['reduction'];full=movie(dict(q,ducking=dict(q['ducking'],enabled=False)),0,14*R);low=movie(q,0,14*R);at=lambda s,n=.2:db(low[int(s*R):int((s+n)*R)])-db(full[int(s*R):int((s+n)*R)])
    print('movie before, during and after the voice',[round(at(s),1) for s in (.3,2,13.7)]);assert abs(at(.3))<.1 and abs(at(2)+g)<.3 and at(3.4)<-g+1 and abs(at(13.5))<4
    a=mix(q,0,6*R);b=np.concatenate([mix(q,k,1024) for k in range(0,6*R-1024,1024)]);assert np.abs(a[:len(b)]-b).max()<1e-5,'depends on the start'
    e.apply([dict(action='move',id=cid,at=90)]);low=movie(e.p,0,4*R);assert abs(db(low[int(2*R):int(2.2*R)])-db(full[int(2*R):int(2.2*R)]))<.1,'The rule follows a moved voice';e.undo()
    start=time.perf_counter();[mix(q,k*1024,1024) for k in range(200)];on=time.perf_counter()-start;print(f'mixing with lowering takes {on/200*1000:.2f} ms per 21 ms of sound');assert on/200<.012
    V.duck.setChecked(False);assert not e.p['ducking']['enabled'] and ducking.gain(e.p,0,1024) is None
    # Pauses in a long clip, all of them closed in one undo step.
    long=np.concatenate([np.concatenate([.3*np.sin(np.arange(R)*.05),np.zeros(R)]) for _ in range(75)]);wav(root/'long.wav',long);p=e.p;e.commit(edit(dict(p,media=p['media']|{'l':probe(root/'long.wav',30)}),[dict(action='track',mode='add',track='A3'),dict(action='append',media='l',track='A3',at=0)]));c=next(c for c in e.p['clips'] if c['track']=='A3');e.select(c['id']);e.remove_silence();s=e.strip;assert spin(25,lambda:s.go.isEnabled()),s.note.text();assert len(s.found[c['id']])==75;s.run();n=[c for c in e.p['clips'] if c['track']=='A3'];assert len(n)==75 and sum(c['length'] for c in n)<30*105
    assert hashlib.sha256((root/'voice.wav').read_bytes()).hexdigest()==sha;e.dirty=False;e.close();h.close();print('PASS noise, gate, equalizer, compressor, de-esser, limiter, level, lowering and long pauses')
def bar(root,shots=None):
    """The row above the tracks: microphone, gain, level, warning, record, pause, stop, and a safe change of the microphone."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QPushButton
    r=studio_(root);two=[dict(name='Test microphone',channels=2,standard=True),dict(name='USB headset',channels=1,standard=False)];r.list=lambda fresh=False:two;B=e.record_bar;Mic.mode='tone';r.put('countdown',0);B.listed=False
    e.resize(1366,720);e.switch_page('Essential');spin(.3);shot=lambda n:shots and (spin(.1),e.grab().save(f'{shots}/{n}.png'))
    press=lambda w:(QTest.mouseMove(w),spin(.03),QTest.mouseClick(w,Qt.LeftButton))
    assert B.isVisible() and B.height()<=30 and not e.voice_dock.isVisible() and not Mic.opened;shot('bar_idle')
    # Device before recording: open the list, choose with the keyboard. Both places show it, and it is remembered.
    B.ask_names();assert [B.input.itemData(i) for i in range(B.input.count())]==['','Test microphone','USB headset'],B.input.count()
    B.input.setFocus();QTest.keyClick(B.input,Qt.Key_End);assert r.get('device')=='USB headset' and not Mic.opened
    B.gain.setFocus();B.gain.lineEdit().selectAll();QTest.keyClicks(B.gain,'6');QTest.keyClick(B.gain,Qt.Key_Return);assert r.get('gain')==6 and e.voice_panel.mic.gain.value()==6 and 'not the level of the microphone' in B.gain.toolTip();B.gain.setValue(0)
    press(B.test);assert spin(3,lambda:B.level.v>.3) and Mic.opened[-1].device=='USB headset' and B.clock.text()=='Test';press(B.test);assert r.state=='off' and not Mic.opened[-1].on
    e.seek(30);press(B.go);assert spin(3,lambda:r.take and r.take.seconds>.5),r.note;assert B.go.text().endswith('Stop') and B.clock.text()!='00:00.0' and B.level.v>.3 and e.page=='Essential' and not e.voice_dock.isVisible();shot('bar_recording')
    # Gain works at once and is measured in the file. Too loud lights the warning.
    n=r.take.written;r.set_gain(-12);spin(.4);assert not B.loud.isEnabled();B.gain.setValue(12);assert spin(2,lambda:B.loud.isEnabled());shot('bar_loud');B.gain.setValue(0);spin(.3);press(B.loud);assert not B.loud.isEnabled()
    press(B.pause);assert r.state=='paused' and not Mic.opened[-1].on;press(B.pause);assert spin(3,lambda:r.state=='recording')
    # Another microphone in the middle: keep, go on, stop. The question decides, never the list alone.
    asked=[];answer=[None];r.ask_switch=lambda name:(asked.append(name),answer[0])[1];first=Mic.opened[-1]
    def pick(name):B.input.setCurrentIndex(B.input.findData(name));B.input.activated.emit(B.input.currentIndex())
    pick('Test microphone');assert asked==['Test microphone'] and r.state=='recording' and first.on and r.get('device')=='USB headset' and B.input.currentData()=='USB headset'
    answer[0]='on';had=r.take.written;pick('Test microphone');assert spin(3,lambda:r.state=='recording' and r.take.written>had+R//4) and not first.on and Mic.opened[-1].device=='Test microphone' and r.get('device')=='Test microphone'
    answer[0]='stop';before=len(e.p['clips']);pick('USB headset');assert r.state=='off' and len(e.p['clips'])==before+1 and r.get('device')=='USB headset' and not Mic.opened[-1].on;c=clip_of();x=pcm(e.p['media'][c['media']]['path'])[:,0];w=np.abs(x[:len(x)//480*480]).reshape(-1,480).max(1)
    assert c['at']==30 and abs(w[10:40].max()-.4)<.01 and abs(w[len(w)//2:].max()-1)<.7 and w.min()<.12 and (w<.01).sum()<=2,(w.min(),w.max(),(w<.01).sum());e.undo()
    # The real question has three plain answers and Escape keeps the microphone.
    del r.ask_switch;from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMessageBox,QApplication
    e.seek(30);r.begin();spin(3,lambda:r.take and r.take.seconds>.3);seen=[]
    def close():q=QApplication.activeModalWidget();seen.extend(b.text() for b in q.buttons());QTest.keyClick(q,Qt.Key_Escape)
    QTimer.singleShot(300,close);pick('Test microphone');assert len(seen)==3 and r.state=='recording' and r.get('device')=='USB headset',seen;r.cancel()
    # A microphone that does not open after a change leaves the recording paused and complete.
    e.seek(30);r.begin();spin(3,lambda:r.take and r.take.seconds>.4);r.ask_switch=lambda n:'on';Mic.mode='denied';pick('Test microphone');spin(1,lambda:r.pending is None);assert r.state=='paused' and r.take.seconds>.4 and 'kept' in r.note,(r.state,r.note);Mic.mode='tone';press(B.go);assert r.state=='off' and clip_of()['at']==30;e.undo()
    # Small and scaled windows: record, pause, time and level always stay reachable. The rest folds into the menu.
    for size in ((1093,614),(911,512),(1366,720)):
        e.resize(*size);spin(.25);inside=[w for w in (B.go,B.pause,B.clock,B.level,B.loud,B.gear) if w.isVisible() and w.geometry().right()<=B.width()]
        assert not B.isVisible() or len(inside)==6,(size,len(inside),B.width());print(size,'row',B.width(),'folded',[i[2] for i in B.folded],'visible',B.isVisible());shot(f'bar_{size[0]}')
    for wide in (420,560,700,1000):B.resize(wide,28);B.arrange();parts=[w for w,*_ in filter(None,B.items) if w.isVisible()];assert all(w.geometry().right()<=wide for w in parts) and all(not a.geometry().intersects(b.geometry()) for i,a in enumerate(parts) for b in parts[i+1:]),wide
    # Hidden and shown by the button. Hidden it still appears while recording. All of it is remembered.
    e.resize(1366,720);spin(.2);press(e.record_button);assert not B.isVisible();r.begin();assert spin(3,lambda:r.state=='recording') and B.isVisible();spin(.3);r.cancel();assert not B.isVisible();r.set_follow('fixed');r.set_gain(3)
    e.dirty=False;e.close();h.open(root/'p.hoshiproject');globals()['e']=h.live.editor;e.resize(1366,720);e.show();spin(.3);B=e.record_bar;assert not B.isVisible() and B.follow.currentData()=='fixed' and B.gain.value()==3 and B.input.currentData()=='Test microphone' and e.recorder.state=='off',(B.isVisible(),B.follow.currentData(),B.gain.value(),B.input.currentData(),e.recorder.state);press(e.record_button);assert B.isVisible(),(e.timeline_area.height(),e.record_button.isChecked())
    assert not ERRORS,ERRORS;e.dirty=False;e.close();h.close();print('PASS recording bar')

def follow(root,shots=None):
    """Three ways the timeline moves while recording, and the hand of the person always wins."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint,QPointF
    from PySide6.QtGui import QWheelEvent
    r=studio_(root,20);tl=e.timeline;Mic.mode='tone';r.put('countdown',0);r.put('silent',True);e.resize(1366,720);spin(.3);seen=[]
    old=r.view.step
    def step():old();seen.append((tl.zoom,tl.bar.value(),tl.x(max(r.frame(),e.f if r.run else 0)),len(r.view.mode or '')))
    def run(at,seconds,mode,begin=None):
        r.set_follow(mode);e.seek(at);seen.clear();r.view.step=step;r.begin('A2');assert spin(3,lambda:r.state=='recording'),r.note;spin(seconds)
    def later(s):
        """Pretend that the recording is already this long. Only the view is asked, never the file."""
        real=type(r).frame;r.frame=lambda:real(r)+int(s*30)
    def stop():
        v=(tl.zoom,tl.bar.value());r.__dict__.pop('frame',None);r.finish();spin(.15);now=(tl.zoom,tl.bar.value());c=clip_of();e.undo();return v,now,c
    # Fixed: nothing moves, not even when the head leaves the view.
    tl.setzoom(400);tl.bar.setValue(300);spin(.05);z=(tl.zoom,tl.bar.value());run(30,2.2,'fixed');assert {s[:2] for s in seen}=={z} and seen[-1][2]>0,seen[-1];v,now,c=stop();assert v==now==z and c['at']==30,(v,now,z)
    # Follow: the zoom stays, the head stays visible with most of the wave, and the view moves in few steps.
    run(30,3,'follow');assert {s[0] for s in seen}=={400.} and all(152<=s[2]<=tl.width() for s in seen[2:]) and len({s[1] for s in seen})<=4 and seen[-1][1]>300,(seen[-1],{s[1] for s in seen})
    # The person scrolls away: it stays there. Back at the head it follows again.
    tl.bar.setValue(0);spin(.05);tl.setzoom(700,200);tl.bar.setValue(0);spin(.6);assert tl.bar.value()==0 and tl.zoom==700 and r.view.away
    tl.bar.setValue(round(r.frame()*tl.zoom/30-400));spin(.1);assert not r.view.away;spin(1.2);assert 152<=seen[-1][2]<=tl.width() and tl.zoom==700;v,now,c=stop();assert v==now and c['at']==30,(v,now)
    # Fitted when it begins stays fitted: the film stays whole, so nothing has to move at first.
    tl.fit();z=tl.zoom;run(300,.8,'follow');assert r.view.mode=='fit' and {s[0] for s in seen}=={z};later(25);began=len(seen);spin(2.8);zooms=[s[0] for s in seen[began:]];steps=[a/b for a,b in zip(zooms,zooms[1:])]
    assert zooms[-1]<z and all(1<=s<1.12 for s in steps) and tl.x(0)==152 and tl.x(r.frame())<tl.width() and zooms[-1]==zooms[-10],(z,zooms[-1],max(steps));quiet=tl.zoom;spin(.5);assert tl.zoom==quiet;shots and e.grab().save(f'{shots}/fit.png')
    v=(tl.zoom,tl.bar.value());r.__dict__.pop('frame');r.finish();spin(.2);assert tl.zoom==v[0] and clip_of()['at']==300;e.undo()
    # Two hours in fast motion: the zoom changes rarely, never back and forth, and all stays visible.
    tl.fit();run(0,.2,'fit');moves=0
    for s in range(0,7200,20):
        later(s)
        for _ in range(60):
            z=tl.zoom;r.view.step();assert tl.zoom<=z;moves+=tl.zoom!=z
            if tl.zoom==z:break
        assert tl.bar.value()==0 and tl.x(r.frame())<=tl.width()-10,(s,tl.x(r.frame()))
    print('two hours:',moves,'small zoom steps');assert moves<1200;v,now,c=stop();assert v[0]==now[0] and c['at']==0
    # Ctrl and wheel during a fitted recording: the own zoom stays.
    tl.fit();run(100,.3,'fit');at=QPointF(400,60);tl.wheelEvent(QWheelEvent(at,tl.mapToGlobal(at),QPoint(),QPoint(0,360),Qt.NoButton,Qt.ControlModifier,Qt.NoScrollPhase,False));z=tl.zoom;spin(.6);assert tl.zoom==z and r.view.mode=='follow';r.set_follow('fit');spin(1.5);assert tl.zoom<z and r.view.mode=='fit' and tl.x(end(e.p))<=tl.width()+2;stop()
    # Zoom and scrolling in all directions never touch the sound: still in place to the sample.
    r.put('silent',False);Mic.mode='room';r.set_follow('follow');e.seek(20);r.begin('A2');spin(3,lambda:r.state=='recording');stop_=time.monotonic()+2.5;i=0
    while time.monotonic()<stop_:tl.setzoom([20,300,2000,60][i%4]);tl.bar.setValue(i*97%900);spin(.08);i+=1
    r.finish();c=clip_of();d=heard(c);assert c['at']==20 and max(map(abs,d))<R*.004 and not r.last is None,d;print('shift while zooming',[round(v/48,2) for v in d],'ms');e.undo()
    # An empty timeline: growing from nothing, first on ten seconds.
    path=root/'empty.hoshiproject';save(path,new(640,360,30));e.dirty=False;e.close();h.open(path);globals()['e']=h.live.editor;r=e.recorder;r.open=Mic;r.list=lambda fresh=False:[dict(name='Test microphone',channels=2,standard=True)];Mic.mode='tone';e.resize(1366,720);e.show();spin(.3);tl=e.timeline
    r.begin();assert spin(5,lambda:r.take and r.take.seconds>2.6),r.note;assert r.view.mode=='fit' and tl.bar.value()==0 and tl.x(r.frame())<tl.width() and 9<tl.view()/tl.zoom<14,(tl.view()/tl.zoom);z=tl.zoom;r.finish();spin(.2);assert abs(tl.zoom-z)<1e-9 and clip_of()['at']==0
    assert not ERRORS,ERRORS;e.dirty=False;e.close();h.close();print('PASS follow modes')

def mouse_empty(root):mouse(root,(True,))
def mouse_full(root):mouse(root,(False,))
def mouse(root,cases):
    """What a person does: point, wait for the hint, click. In every workspace, with and without material, on every audio track."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint,QEvent
    from PySide6.QtWidgets import QPushButton,QToolButton,QApplication
    from PySide6.QtGui import QHelpEvent
    import studio,workspace;print('Program from',Path(studio.__file__).parent.parent.name)
    r=studio_(root,4);path=root/'empty.hoshiproject';save(path,new(640,360,30));count=0
    def at(w,p):return w.mapTo(e,p)
    def point(w,p):QTest.mouseMove(e.windowHandle(),at(w,p));spin(.02);app.sendEvent(w,QHelpEvent(QEvent.ToolTip,p,w.mapToGlobal(p)))
    def click(w,p):point(w,p);QTest.mouseClick(e.windowHandle(),Qt.LeftButton,Qt.NoModifier,at(w,p))
    def button(t):
        tl=e.timeline;y,n=tl.rows()[t]
        if y+n>tl.height() or y<34:tl.vbar.setValue(tl.vbar.value()+y-40);spin(.05);y,n=tl.rows()[t]
        return tl.buttons(t,y,n)['record'].center()
    for empty in cases:
        if empty:
            globals()['e'].dirty=False;globals()['e'].close();h.open(path);globals()['e']=h.live.editor;r=e.recorder;r.open=Mic;r.list=lambda fresh=False:[dict(name='Test microphone',channels=2,standard=True)]
        else:e.dirty=False;e.close();h.open(root/'p.hoshiproject');globals()['e']=h.live.editor;r=e.recorder;r.open=Mic;r.list=lambda fresh=False:[dict(name='Test microphone',channels=2,standard=True)]
        Mic.mode='tone';r.put('countdown',0);e.resize(1366,720);e.show();spin(.2);tl=e.timeline;e.apply([dict(action='track',mode='add',track='A3')])
        for page in ('Essential','Professional','AI Director','Voice-over'):
            e.switch_page(page);e.activateWindow();spin(.15);assert e.page==page
            # Over everything in the timeline, headers included, in small steps.
            for y in range(4,tl.height(),14):
                for x in [*range(2,154,9),*range(160,tl.width(),160)]:point(tl,QPoint(x,y))
            assert not ERRORS,(page,ERRORS)
            for t in ('A1','A2','A3'):
                e.seek(0);p=button(t);point(tl,p+QPoint(-40,0));point(tl,p);assert 'Record' in tl.toolTip() and t in tl.toolTip(),tl.toolTip();clips=len(e.p['clips']);have=set((root/'Recordings').glob('*.wav')) if (root/'Recordings').exists() else set()
                click(tl,p);assert spin(3,lambda:r.state=='recording'),(page,t,r.state,r.note);want=t if empty or t!='A1' else 'A2';assert r.job['track']==want,(page,t,r.job);assert spin(3,lambda:r.take.seconds>.35)
                point(tl,p);im=tl.grab().toImage();k=im.width()/tl.width();y,n=tl.rows()[want];col=im.pixelColor(round((tl.x(0)+6)*k),round((y+n/2)*k));assert 0<=y and y+n<=tl.height()+1 and col.red()>140>col.green()*.9 or col.red()>200,(page,t,want,y,n,col.getRgb())
                click(tl,button(want));assert r.state=='off' and len(e.p['clips'])==clips+1,(page,t,r.state,r.note);c=clip_of();f=Path(e.p['media'][c['media']]['path']);assert c['track']==want and c['at']==0 and f not in have and f.suffix=='.wav' and abs(len(pcm(f))/R*30-c['length'])<=1 and np.abs(pcm(f)).max()>.3;count+=1
                assert any(m for m in (r.note,)) and (e.voice_panel.isVisible() or 'recorded on '+want in e.statusBar().currentMessage()),e.statusBar().currentMessage()
                e.undo();assert len(e.p['clips'])==clips and f.exists()
            # The keys work in every workspace.
            e.setFocus();press=lambda k,m=Qt.NoModifier:QTest.keyClick(e,k,m);heard=lambda:spin(4,lambda:r.state=='recording' and r.take.seconds>.25);info=lambda:(page,r.state,r.note)
            e.seek(0);press(Qt.Key_F9);assert heard(),info()
            press(Qt.Key_F9,Qt.ShiftModifier);assert r.state=='paused' and not Mic.opened[-1].on,info();was=r.take.seconds
            press(Qt.Key_F9,Qt.ShiftModifier);assert spin(4,lambda:r.state=='recording' and r.take.seconds>was+.1),info();first=r.take
            press(Qt.Key_F9,Qt.ControlModifier);assert spin(1,lambda:r.take is not first) and heard(),info()
            press(Qt.Key_F9);assert r.state=='off' and clip_of()['at']==0,info();n=len(e.p['clips']);take=clip_of()['id']
            press(Qt.Key_F9,Qt.ControlModifier);assert heard() and r.job['replace']==take,info()
            press(Qt.Key_F9,Qt.ControlModifier|Qt.ShiftModifier);assert r.state=='off' and not Mic.opened[-1].on and len(e.p['clips'])==n and clip_of()['id']==take,info();e.undo()
        # Every control of the panel has been pointed at.
        for i in range(3):
            e.voice_panel.tabs.setCurrentIndex(i);spin(.1);[point(b,b.rect().center()) for b in e.voice_panel.findChildren(QPushButton) if b.isVisible()]
        assert not ERRORS,ERRORS
    # Two devices: refresh, choose the second in the list, test it, record with it.
    P=e.voice_panel;P.tabs.setCurrentIndex(1);r.list=lambda fresh=False:[dict(name=n,channels=2,standard=not i) for i,n in enumerate(('Test microphone','USB headset'))];spin(.1)
    def press_(b):assert b.isVisible() and b.isEnabled(),b.text();click(b,b.rect().center())
    press_(P.mic.fresh);box=P.mic.input;assert box.count()==3;box.setFocus();QTest.keyClick(box,Qt.Key_End);assert r.get('device')=='USB headset',(r.get('device'),box.currentText())
    press_(P.mic.test);assert spin(3,lambda:P.level.v>.2),r.note;assert Mic.opened[-1].device=='USB headset';press_(P.mic.test);assert r.state=='off' and not Mic.opened[-1].on and 'microphone is off' in r.note,r.note
    e.seek(0);press_(P.go);assert spin(3,lambda:r.take and r.take.seconds>.3) and Mic.opened[-1].device=='USB headset';press_(P.pause);assert r.state=='paused';press_(P.pause);assert spin(3,lambda:r.state=='recording');press_(P.again);assert spin(3,lambda:r.state=='recording' and r.take.seconds>.2),r.note;press_(P.drop);assert r.state=='off';e.seek(0)
    # An unexpected error says what to do, turns the microphone off and keeps what was said.
    import record_ui
    e.seek(0);r.begin();spin(3,lambda:r.take and r.take.seconds>.4);real=r.show_frame;r.show_frame=lambda f:{}['record'];n=len(e.p['clips']);r.pause();assert not Mic.opened[-1].on and r.state=='off' and len(e.p['clips'])==n+1 and 'kept' in r.note and "'record'" not in r.note,(r.state,r.note);r.show_frame=real;e.undo()
    real=recording.Take;record_ui.recording.Take=lambda *a,**k:1/0;r.begin();assert r.state=='off' and 'division' not in r.note and 'Test level' in r.note,r.note;record_ui.recording.Take=real;assert not ERRORS,ERRORS
    e.dirty=False;e.close();h.close();print('PASS',count,'recordings by pointing and clicking in four workspaces,','empty timeline' if cases[0] else 'with material')
if __name__=='__main__':
    part=sys.argv[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:globals()[{'sync':'export'}.get(part,part)](Path(d).resolve(),*sys.argv[2:])
    if ERRORS:raise SystemExit('Errors inside Qt events: '+'; '.join(ERRORS))
