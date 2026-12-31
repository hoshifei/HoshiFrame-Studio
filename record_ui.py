"""Voice-over: recording onto the timeline, the teleprompter and the sound of the voice.

The microphone is opened only by Recorder.begin, resume and test. All three are reached only by a button or key that a
person presses. No agent tool leads here."""
import bisect,functools,threading,time,uuid
from sound_ui import *
from engine import recording,script as scripts
from engine.dsp import SETTINGS
from fields import Slide
from icons import icon
from engine import log
from record_bar import View,fill_devices,SOFTWARE

DEFAULTS=dict(device='',gain=0.,channels=1,rate=48000,bits=24,countdown=3,delay=0,play=True,silent=False,hear=False,folder='',track='',follow='follow')
def stamp(s):return f'{int(s//60):02}:{s%60:04.1f}'

def guarded(f):
    """A mistake in the program must never leave the microphone on or lose what was said."""
    @functools.wraps(f)
    def run(self,*a,**k):
        try:return f(self,*a,**k)
        except Exception as exc:self.fault(exc)
    return run
class Recorder(QObject):
    """One recording at a time. States: off, opening, countdown, recording, paused, testing."""
    changed=Signal();ticked=Signal();noted=Signal(str);placed=Signal(str);adjusted=Signal(str)
    def __init__(self,e,settings,open_=None,list_=None):
        super().__init__(e);self.e=e;self.set=settings;self.open=open_ or recording.Microphone;self.list=list_ or recording.inputs
        self.state='off';self.take=self.mic=self.job=self.pending=self.run=None;self.last=None;self.own=False;self.note='The microphone is off. It is used only while you record or test it.';self.found=[]
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.badge=None;self.view=View(self)
    # Settings ---------------------------------------------------------------
    def get(self,k):
        d=DEFAULTS[k];v=self.set.value('rec_'+k,d)
        try:return (v if type(v)==bool else str(v).lower()=='true') if type(d)==bool else type(d)(v)
        except (TypeError,ValueError):return d
    def put(self,k,v):
        if self.get(k)!=v:self.set.setValue('rec_'+k,v);self.adjusted.emit(k)
    def set_gain(self,v):
        """Works at once, also during a recording."""
        self.put('gain',float(v))
        if self.take:self.take.gain=10**(float(v)/20)
    def set_follow(self,mode):self.put('follow',mode);self.view.choose(mode)
    def ask_switch(self,name):
        """What to do with a running recording: stop, go on, or nothing."""
        q=QMessageBox(QMessageBox.Question,'Change the microphone?',f'A recording is running. How should it change to “{name or "Standard microphone"}”?',parent=self.e);q.setInformativeText('Until you choose, the present microphone keeps recording.')
        stop=q.addButton('Stop and keep it',QMessageBox.AcceptRole);on=q.addButton('Pause, change, go on',QMessageBox.ActionRole);no=q.addButton('Keep this microphone',QMessageBox.RejectRole);q.setDefaultButton(no);q.setEscapeButton(no);q.exec();return {stop:'stop',on:'on'}.get(q.clickedButton())
    @guarded
    def choose(self,name):
        """Another microphone. A running recording never changes without a clear answer. True when it was changed."""
        if name==self.get('device'):return True
        if self.state=='testing':self.end_test()
        elif self.state in ('opening','countdown') and not self.take.written:self.cancel();self.put('device',name);self.say('The microphone was changed. Press Record again.',True);return True
        elif self.active:
            job=self.job;how=self.ask_switch(name)
            if not how:return False
            if self.job is job and self.active: # It may have ended while the question was open.
                if how=='stop':self.finish()
                else:
                    if self.state=='recording':self.pause()
                    self.put('device',name)
                    if self.state=='paused':self.pause()
                    return True
        self.put('device',name);return True
    def folder(self):return Path(self.get('folder')) if self.get('folder') else self.e.path.parent/'Recordings'
    def devices(self,fresh=False):
        """Known microphones. A fresh search restarts the sound system, so it waits until nothing plays."""
        if fresh:
            self.e.stop();self.e.scrubber.want=None
            stop=time.monotonic()+1.5
            while time.monotonic()<stop and any(t.name in ('hoshi-audio','hoshi-scrub') for t in threading.enumerate()):time.sleep(.01)
            if any(t.name in ('hoshi-audio','hoshi-scrub') for t in threading.enumerate()):fresh=False
        try:self.found=self.list(fresh) if fresh else self.list()
        except Exception as exc:self.found=[];self.say('The sound system of Windows did not answer: '+str(exc)[:120])
        return self.found
    def device(self):
        names=[d['name'] for d in self.found or self.devices()];want=self.get('device')
        if want:return want # A chosen microphone that is missing is reported. Another one is never used silently.
        return names[0] if names else ''
    @property
    def active(self):return self.state in ('opening','countdown','recording','paused')
    def say(self,text,loud=False):
        self.note=text;self.noted.emit(text)
        if loud:self.e.notify(text,7000)
        elif not (getattr(self.e,'voice_panel',None) and self.e.voice_panel.isVisible()):self.e.statusBar().showMessage(text,7000) # The panel is not in every workspace.
    def enter(self,state):
        self.state=state;self.timer.start(33) if state!='off' else (self.timer.stop(),self.view.stop());self.e.timeline.setToolTip('');self.e.timeline.update();self.show_badge();self.changed.emit()
    # Permission of the person ------------------------------------------------
    def allowed(self):
        if self.set.value('rec_allowed',False,type=bool):return True
        q=QMessageBox.question(self.e,'Use the microphone?',f'HoshiFrame will record from “{self.device()}”.\n\nThe microphone is on only while you record or test it. Recordings stay on this computer. AI agents cannot start it.')
        if q!=QMessageBox.Yes:return False
        self.set.setValue('rec_allowed',True);return True
    # Where it goes -------------------------------------------------------------
    def free(self,t,at,ignore=()):
        p=self.e.p;return t in tracks(p) and t[0]=='A' and t not in p.get('locked',[]) and not any(c['track']==t and c['id'] not in ignore and c['at']<=at<c['at']+c['length'] for c in p['clips'])
    def target(self,track,at,ignore=()):
        """The wanted track, or the next free one. Existing sound is never covered."""
        ids=[t for t in tracks(self.e.p) if t[0]=='A'];names=self.e.p.get('names',{});voice=[t for t in ids if names.get(t)=='Narration']
        if track is None:track=self.get('track') if self.get('track') in ids else (voice or [t for t in ids if t!='A1'] or ['new'])[0]
        if self.free(track,at,ignore):return track,''
        other=next((t for t in voice+[t for t in ids if t not in voice and t!='A1'] if self.free(t,at,ignore)),None) or next(f'A{n}' for n in range(2,100) if f'A{n}' not in ids)
        why='is locked' if track in self.e.p.get('locked',[]) else 'already has sound here'
        return other,'' if track=='new' else f'{track} {why}. The recording goes to {other}.'
    # Recording -----------------------------------------------------------------
    def toggle(self,track=None):
        if self.state in ('recording','paused'):self.finish()
        elif self.active:self.cancel()
        else:self.begin(track)
    @guarded
    def begin(self,track=None,at=None,section=None,replace=None):
        if self.state=='testing':self.end_test()
        if self.state!='off':return
        e=self.e;e.stop()
        if not self.devices():return self.say('No microphone was found. Connect one and choose Refresh.',True)
        if not self.allowed():return
        at=e.f if at is None else at;old={replace} if replace else set();track,why=self.target(track,at,old);path=recording.file_name(self.folder())
        try:self.take=recording.Take(path,self.get('rate'),self.get('channels'),self.get('bits'),self.get('gain'),self.get('delay')/1000,dict(project=str(e.path),at=at,track=track))
        except (OSError,ValueError) as exc:self.take=None;return self.say('The recording could not start: '+(exc.strerror or 'the folder cannot be used') if isinstance(exc,OSError) else str(exc),True)
        self.job=dict(track=track,at=at,section=section,replace=replace);self.quiet=False;self.say(why or 'Opening the microphone…',bool(why));e.seek(at);self.connect_()
    def connect_(self):
        """Some devices need a second to wake up, so this never blocks the window."""
        box=self.pending={};args=(self.device(),self.get('rate'),self.get('channels'),self.take.feed,self.get('hear'))
        def work():
            try:mic=self.open(*args)
            except Exception as exc:box['error']=exc;return
            with lock:
                if box.get('gone'):late=True
                else:box['mic']=mic;late=False
            if late:mic.close()
        lock=box['lock']=threading.Lock();threading.Thread(target=work,name='hoshi-microphone',daemon=True).start();self.enter('testing' if self.job is None else 'opening')
    def ready(self):
        box=self.pending
        if box is None or 'error' not in box and 'mic' not in box:return
        self.pending=None
        if 'error' in box:
            exc=box['error'];text=str(exc) if isinstance(exc,ValueError) else 'The microphone could not be opened.';log.LOG.warning('Microphone: %r',exc)
            if self.take.written:self.enter('paused');return self.say(text+' The recording so far is kept. Resume again or stop.',True)
            self.scrap(False);self.enter('off');return self.say(text,True)
        self.mic=box['mic'];self.take.last=time.monotonic()
        if self.job is None:self.until=time.monotonic()+60;return self.say('Testing. Speak normally. The level should reach the yellow part. Nothing is saved.')
        n=0 if self.take.written else self.get('countdown');self.zero=time.monotonic()+n
        if n:self.enter('countdown')
        else:self.go()
    def go(self):
        e=self.e;p=e.p;j=self.job;t=self.take;f=j['at']+int(t.seconds*rate(p)+1e-6);q=dict(p,clips=[c for c in p['clips'] if c['id']!=j['replace']]) if j['replace'] else p
        if self.get('silent'):q=dict(q,master=0)
        self.run=None
        if self.get('play') and f<end(q)-1:
            play=e.play;self.loop=play.loop;play.loop=False;e.until=None;play.play(q,f);run=self.run=play.running;e.pplay.setIcon(icon('pause'));shift=(f-j['at'])/rate(p)
            def zero():
                c=play.audio_clock
                if c and c[0] is run:return c[1]-shift
                return play.clock-shift if play.clock and time.monotonic()>=play.wait_until else None
            t.go(zero,True)
        else:
            start=time.monotonic()-t.seconds;t.go(lambda:start)
        if not self.view.mode:self.view.start()
        tl=e.timeline;row=self.view.mode!='fixed' and tl.rows().get(j['track'])
        if row:tl.vbar.setValue(tl.vbar.value()+(row[0]+row[1]-tl.height() if row[0]+row[1]>tl.height() else min(0,row[0]-tl.height()//3) if row[0]<34 else 0))
        self.enter('recording');self.say('Recording on '+j['track']+'.')
    def halt(self):
        """Microphone and playback off. What was said before is written."""
        if self.pending is not None:
            with self.pending['lock']:self.pending['gone']=True;mic=self.pending.get('mic')
            self.pending=None
            if mic:mic.close()
        if self.take:self.take.hold()
        if self.mic:self.mic.close();self.mic=None
        if self.run:
            self.e.play.loop=self.loop
            if self.e.play.running is self.run:self.e.stop()
            self.run=None
    @guarded
    def pause(self):
        if self.state=='recording':self.halt();self.enter('paused');self.show_frame(self.frame());self.say('Paused. The microphone is off.')
        elif self.state=='paused':self.say('Opening the microphone…');self.connect_()
    def frame(self):return self.job['at']+int(self.take.seconds*rate(self.e.p)+1e-6)
    def show_frame(self,f):
        self.own=True
        try:self.e.seek(f)
        finally:self.own=False
    @guarded
    def finish(self,why=''):
        if self.state in ('opening','countdown') and not self.take.written:return self.cancel()
        if not self.active:return
        self.halt();t,j=self.take,self.job;t.close();why=why or t.problem;clips,lost,near=t.clips,t.lost,t.near
        if t.seconds<.1:self.scrap();self.enter('off');return self.say(why or 'The recording was too short.',bool(why))
        self.take=None;self.enter('off')
        try:c=self.place(t.path,j)
        except Exception as exc:log.record(exc,'Recording could not be placed');self.job=None;return self.say(f'Your voice is saved in {t.path}, but it could not be put on the timeline. Import this file with File → Import. '+(str(exc) if isinstance(exc,(OSError,ValueError)) else ''),True)
        t.done();self.job=None;self.last=c['id'];self.placed.emit(j['section'] or '');self.say((why+' Everything until then is kept. ' if why else '')+f"{stamp(t.seconds)} recorded on {c['track']}."+(' Too loud in places. Lower the level or move back a little.' if clips else '')+(f' The computer lost sound {lost} times. The gaps are silent.' if lost else ''),bool(why))
        self.changed.emit()
    def place(self,path,j):
        """Onto the timeline as one undo step, together with everything that belongs to it."""
        e=self.e;p=e.p;key=uuid.uuid4().hex;m=probe(path,rate(p));m['bin']='Recordings';old=next((c for c in p['clips'] if c['id']==j['replace']),None);ignore={old['id']} if old else set();at,track=j['at'],j['track'];ops=[]
        if track in tracks(p) and (track in p.get('locked',[]) or free_start(p,track,at,m['frames'],ignore)!=at):
            track=next((t for t in tracks(p) if t[0]=='A' and t!='A1' and t not in p.get('locked',[]) and free_start(p,t,at,m['frames'],ignore)==at),None) or next(f'A{n}' for n in range(2,100) if f'A{n}' not in tracks(p));e.notify(f"{j['track']} had no room for the whole recording. It is on {track}. Nothing was covered.",7000)
        if track not in tracks(p):
            ops.append(dict(action='track',mode='add',track=track))
            if 'Narration' not in p.get('names',{}).values():ops.append(dict(action='track',mode='rename',track=track,name='Narration'))
        if old:
            if old['track'] in p.get('locked',[]):old=None
            else:ops.append(dict(action='delete',id=old['id']))
        before={c['id'] for c in p['clips']};q=edit(dict(p,media=p['media']|{key:m}),ops+[dict(action='append',media=key,track=track,at=at)]);new=next(c for c in q['clips'] if c['id'] not in before)
        if old:new_=dict(new,**{k:old[k] for k in ('gain','pan','audio_fx','label') if k in old});q=dict(q,clips=[new_ if c is new else c for c in q['clips']]);new=new_
        if j['section'] and 'script' in q:q=dict(q,script=dict(q['script'],takes=q['script']['takes']|{j['section']:new['id']}))
        r=q.get('ducking')
        if r and r['enabled'] and track not in r['sources']:q=dict(q,ducking=dict(r,sources=[*r['sources'],track]))
        e.commit(q);e.select(new['id']);e.seek(min(at+new['length'],end(q)));return new
    def scrap(self,bin_=True):
        """Drop the unfinished recording. The file goes to the recycle bin."""
        t,self.take=self.take,None;self.job=None
        if not t or not t.path:return
        t.close()
        if t.seconds<.1 or not bin_:t.path.unlink(missing_ok=True)
        else:
            r=QFile.moveToTrash(str(t.path))
            if not (r[0] if isinstance(r,tuple) else r):self.say('The recycle bin did not take the recording. It stays in '+t.path.name)
        t.markpath.unlink(missing_ok=True)
    @guarded
    def cancel(self):
        if not self.active:return
        self.halt();at=self.job['at'];self.scrap();self.enter('off');self.e.seek(at);self.say('Cancelled. Nothing was added. An unfinished recording is in the recycle bin.')
    def recorded(self,key):
        c=next((c for c in self.e.p['clips'] if c['id']==key),None);return c if c and self.e.p['media'][c['media']].get('bin')=='Recordings' else None
    @guarded
    def retake(self):
        """Again from the same place. The earlier file stays, so undo brings the earlier take back."""
        if self.active:j=self.job;self.cancel();return self.begin(j['track'],j['at'],j['section'],j['replace'])
        c=self.recorded(self.e.sel) or self.recorded(self.last)
        if not c:return self.say('Select a recording on the timeline first.',True)
        if c['track'] in self.e.p.get('locked',[]):return self.say(c['track']+' is locked.',True)
        takes=self.e.p.get('script',{}).get('takes',{});self.begin(c['track'],c['at'],next((k for k,v in takes.items() if v==c['id']),None),c['id'])
    # Test ------------------------------------------------------------------------
    @guarded
    def test(self):
        if self.state=='testing':return self.end_test()
        if self.state!='off':return
        self.e.stop()
        if not self.devices():return self.say('No microphone was found. Connect one and choose Refresh.',True)
        if self.allowed():self.job=None;self.take=recording.Take(None,self.get('rate'),self.get('channels'),self.get('bits'),self.get('gain'));self.say('Opening the microphone…');self.connect_()
    def end_test(self):
        loud=self.take.loud if self.take else 0;self.halt();self.take.close();self.take=None;self.enter('off')
        self.say('Test ended. The microphone is off. '+('Only silence arrived. Check that it is not muted.' if loud==0 else 'It was too loud. Lower the level in Windows or move back.' if loud>=.998 else 'It was quiet. Raise the level or move closer.' if loud<.08 else 'The level was good.'))
    # Clock -------------------------------------------------------------------------
    def poll(self):
        try:self.step()
        except Exception as exc:self.fault(exc)
    def fault(self,exc):
        log.record(exc,'Recording failed');why=log.explain(exc) if isinstance(exc,(OSError,MemoryError,ValueError)) else 'A fault inside HoshiFrame stopped the recording. Details are in Help → Open log folder.';t=self.take
        try:self.halt()
        except Exception as x:
            log.record(x,'Microphone could not be closed properly')
            if self.mic:mic,self.mic=self.mic,None;mic.close()
        if t and t.path and t.written and self.job:self.state='paused';return self.finish(why)
        self.take=None;self.job=None
        if t:
            try:t.close();t.path and t.path.unlink(missing_ok=True);t.path and t.markpath.unlink(missing_ok=True)
            except OSError as x:log.record(x,'Empty recording could not be removed')
        self.enter('off');self.say(why+' The microphone is off. Press Test level in the Microphone tab, then record again.',True)
    def step(self):
        t=self.take;now=time.monotonic()
        if self.pending is not None:self.ready()
        elif self.state=='testing' and (now>self.until or now-t.last>3):self.end_test()
        elif self.state=='countdown':
            if now>=self.zero:self.go()
        elif self.state=='recording':
            if t.problem:self.finish(t.problem)
            elif now-t.last>1.5:self.finish('The microphone stopped sending sound. It may be disconnected.')
            elif self.run and self.e.play.running is not self.run:
                self.e.play.loop=self.loop
                if self.e.f<end(self.e.play.p)-1:self.finish() # Stopped with a key. Like in other editors that ends the recording.
                else:self.run=None;self.say('The timeline has ended. The recording goes on.')
            elif not self.quiet and t.seconds>3 and t.loud==0:self.quiet=True;self.say('Only complete silence arrives. The microphone may be muted, or Windows blocks it.',True)
        if self.state=='recording':
            tl=self.e.timeline
            self.view.step()
            row=tl.rows().get(self.job['track'])
            QWidget.update(tl,0,row[0],tl.width(),row[1]) if row else QWidget.update(tl)
        self.show_badge();self.ticked.emit()
    def show_badge(self):
        """Countdown and recording sign on the picture."""
        if self.badge is None:self.badge=QLabel(self.e.program);self.badge.setAttribute(Qt.WA_TransparentForMouseEvents);self.badge.setTextFormat(Qt.PlainText)
        b=self.badge
        if self.state=='countdown':text,style=str(max(1,math.ceil(self.zero-time.monotonic()))),'font-size:64px;font-weight:700;color:#fff;background:rgba(150,20,45,215);border-radius:14px;padding:4px 30px'
        elif self.state=='recording':text,style='●  REC  '+stamp(self.take.seconds)+('   TOO LOUD' if self.take.clips and self.take.level>.9 else ''),'font-weight:700;color:#fff;background:rgba(190,25,50,225);border-radius:5px;padding:3px 9px'
        elif self.state=='paused':text,style='❚❚  Paused  '+stamp(self.take.seconds),'font-weight:700;color:#1b1407;background:rgba(245,205,100,230);border-radius:5px;padding:3px 9px'
        else:return b.hide()
        if b.text()!=text:
            b.setText(text)
            if b.styleSheet()!=style:b.setStyleSheet(style)
            b.adjustSize()
        w=self.e.program;b.move((w.width()-b.width())//2,(w.height()-b.height())//2 if self.state=='countdown' else 8);b.show();b.raise_()
    def paint(self,p,tl,head):
        """The growing recording with its waveform, over the cached timeline."""
        if not self.active or not self.job:return
        j,t=self.job,self.take;y,n=tl.rows().get(j['track'],(tl.height()-34,34));x=tl.x(j['at']);w=max(3,round(t.seconds*tl.zoom));left=max(head,x);right=min(tl.width(),x+w);mid=y+n/2
        if right<=left:return
        p.setPen(QPen(QColor('#ff5c74'),1.5));p.setBrush(QColor(150,28,52,190));p.drawRoundedRect(QRectF(x,y+2,w,n-4),4,4)
        peaks,count=t.peaks,t.count;xs=np.arange(left,right);a=np.minimum(count,((xs-x)/tl.zoom*recording.WAVES).astype(int));b=np.minimum(count,np.maximum(a+1,((xs+1-x)/tl.zoom*recording.WAVES).astype(int)))
        good=a<count
        if good.any():
            edges=a[good];tops=np.maximum.reduceat(peaks[:count],edges) if len(edges)>1 else peaks[edges];tops=np.where(b[good]-edges<=1,peaks[edges],tops)
            for px,v,k in zip(xs[good],tops,tl.loudness_of(tops)):h=max(1,float(k)*(n-8)/2);p.fillRect(QRectF(px,mid-h,1,2*h),QColor('#fff27a' if v>=.89 else '#ffd3da') if v<.998 else QColor('#ff3030'))
        p.setPen(QColor('#fff'));p.drawText(QRect(left+5,y+3,150,16),Qt.AlignVCenter,('❚❚ ' if self.state=='paused' else '● ')+stamp(t.seconds))
    # Lifecycle ----------------------------------------------------------------------
    def shutdown(self):
        if self.state=='testing':self.end_test()
        elif self.active:self.finish()
    def blocks(self):
        """True while a recording holds the timeline."""
        return self.active and not self.own
    def offer(self):
        """Recordings that a crash cut off can be used."""
        for r in recording.interrupted(self.folder(),self.e.path):
            q=QMessageBox.question(self.e,'Recording found',f"A recording of {stamp(r['seconds'])} was interrupted. It can be saved.\n\nAdd it to the timeline at its place?")
            if q==QMessageBox.Yes:
                at=r['at'];track,_=self.target(r['track'],at)
                try:c=self.place(r['path'],dict(track=track,at=at,section=None,replace=None));self.last=c['id']
                except (OSError,ValueError) as exc:self.say('The recording could not be added: '+str(exc),True);continue
            else:self.say('The recording stays in '+r['path'].name)
            r['mark'].unlink(missing_ok=True)

class Prompter(QTextEdit):
    """Large text that moves past a reading line."""
    chosen=Signal(int)
    LINE=.3
    def __init__(self):
        super().__init__();self.setReadOnly(True);self.setFocusPolicy(Qt.NoFocus);self.setFrameShape(QFrame.NoFrame);self.setMinimumHeight(90);self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn);self.viewport().setCursor(Qt.ArrowCursor);self.setTextInteractionFlags(Qt.NoTextInteraction)
        self.setStyleSheet('background:#0c0d14');self.items=[];self.at=0;self.size_=26;self.pos=0.;self.own=False;self.verticalScrollBar().valueChanged.connect(self.moved);self.press=None
    def fill(self,items,done,at=0):
        self.items=items;self.at=min(at,max(0,len(items)-1));self.done=done;self.build()
    def build(self):
        d=self.document();self.own=True;self.clear();c=QTextCursor(d);small=QTextCharFormat();small.setFontPointSize(9);big=QTextCharFormat();big.setFontPointSize(self.size_);big.setFontFamilies(['Segoe UI','Nirmala UI','Iskoola Pota']);b=QTextBlockFormat();b.setLineHeight(125,QTextBlockFormat.ProportionalHeight.value);b.setBottomMargin(self.size_*.7);h=QTextBlockFormat();h.setLeftMargin(8);b.setLeftMargin(8);b.setRightMargin(8)
        for i,s in enumerate(self.items):
            ok=self.done(s['key']);small.setForeground(QColor('#5fe0a4' if ok else '#8d8ca8'))
            (c.setBlockFormat(h) if i==0 else c.insertBlock(h));c.setCharFormat(small);c.insertText(f"{i+1}   {'● recorded' if ok else '○ not recorded'}",small);c.block().setUserState(i)
            big.setForeground(QColor('#ffffff' if i==self.at else '#a3a2b8'));c.insertBlock(b);c.insertText(s['text'].replace('\n','\u2028'),big);c.block().setUserState(i)
        self.edges();self.own=False;self.to(self.at)
    def edges(self):
        f=self.document().rootFrame().frameFormat();n=self.viewport().height();f.setTopMargin(n*self.LINE);f.setBottomMargin(n*(1-self.LINE));own,self.own=self.own,True;self.document().rootFrame().setFrameFormat(f);self.own=own
    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        if self.items and ev.size().height()!=ev.oldSize().height():self.edges();self.to(self.at)
    def spans(self):
        """Top and bottom of every section in the document."""
        out=[];lay=self.document().documentLayout();b=self.document().begin()
        while b.isValid():
            r=lay.blockBoundingRect(b);i=b.userState()
            if i>=0:
                if i==len(out):out.append([r.top(),r.bottom()])
                else:out[i][1]=r.bottom()
            b=b.next()
        return out
    def go(self,y):self.pos=max(0.,min(float(y),float(self.verticalScrollBar().maximum())));self.own=True;self.verticalScrollBar().setValue(round(self.pos));self.own=False
    def moved(self,v):
        if not self.own:self.pos=float(v)
    def to(self,i):
        s=self.spans()
        if 0<=i<len(s):self.go(s[i][0]-self.viewport().height()*self.LINE)
    def mark(self,i):
        if i==self.at or not 0<=i<len(self.items):return
        self.own=True
        for k in (self.at,i):
            b=self.document().findBlockByNumber(2*k+1);c=QTextCursor(b);c.movePosition(QTextCursor.EndOfBlock,QTextCursor.KeepAnchor);f=QTextCharFormat();f.setForeground(QColor('#ffffff' if k==i else '#a3a2b8'));c.mergeCharFormat(f)
        self.at=i;self.own=False
    def roll(self,seconds,wpm,only=None):
        """Move on at a reading speed. False at the end."""
        s=self.spans()
        if not s:return False
        line=self.pos+self.viewport().height()*self.LINE;tops=[a for a,_ in s];i=max(0,bisect.bisect_right(tops,line+1)-1);k=only if only is not None else i;self.mark(k)
        speed=(s[i][1]-s[i][0])/max(.5,self.items[i]['words']/wpm*60);stop=s[k][1] if only is not None else s[-1][1]
        if line>=stop-4:return False
        self.go(self.pos+speed*seconds);return True
    def mousePressEvent(self,ev):
        i=self.cursorForPosition(ev.position().toPoint()).block().userState()
        if i>=0:self.mark(i);self.to(i);self.chosen.emit(i)

class ScriptPage(QWidget):
    def __init__(self,panel):
        super().__init__();self.panel=panel;self.e=panel.e;self.r=panel.r;self.set=panel.r.set;self.known=None;self.rolling=False;self.only=None;self.tick=time.monotonic()
        self.text=QPlainTextEdit(placeholderText='Paste or write the narration here. An empty line starts a new section.');self.text.setAccessibleName('Narration script');f=self.text.font();f.setFamilies(['Segoe UI','Nirmala UI','Iskoola Pota']);f.setPointSize(12);self.text.setFont(f);self.text.setMinimumHeight(90)
        self.view=Prompter();self.view.size_=int(self.set.value('rec_font',26));self.stack=QStackedWidget();self.stack.addWidget(self.text);self.stack.addWidget(self.view);self.typing=QTimer(self);self.typing.setSingleShot(True);self.typing.timeout.connect(self.keep);self.text.textChanged.connect(lambda:self.typing.start(700))
        self.edit_=btn('Write',lambda:self.show_(0));self.read=btn('Read',lambda:self.show_(1));[b.setCheckable(True) for b in (self.edit_,self.read)]
        self.scroll=btn('Scroll',self.roll);self.scroll.setCheckable(True);self.scroll.setToolTip('Start or pause the moving text (Shift+Space). The wheel moves it by hand.')
        self.font_=QSpinBox(minimum=12,maximum=90,value=self.view.size_,suffix=' pt');self.font_.setToolTip('Size of the text');self.font_.valueChanged.connect(self.resize_)
        self.speed=QSpinBox(minimum=40,maximum=320,singleStep=5,value=int(self.set.value('rec_speed',140)),suffix=' wpm');self.speed.setToolTip('Speed of the moving text in words per minute');self.speed.valueChanged.connect(lambda v:(self.set.setValue('rec_speed',v),self.count()))
        self.follow=QCheckBox('With recording');self.follow.setToolTip('The text starts, pauses and stops together with the recording.');self.follow.setChecked(self.set.value('rec_follow',True,type=bool));self.follow.toggled.connect(lambda v:self.set.setValue('rec_follow',v))
        self.section=btn('Record section',self.record);self.section.setToolTip('Record only the marked section at the playhead. A recorded section is replaced at its place.');self.about=QLabel();self.about.setObjectName('muted');self.about.setWordWrap(True)
        l=QVBoxLayout(self);l.setContentsMargins(4,4,4,4);l.setSpacing(4);l.addWidget(tight(self.edit_,self.read,btn('Import…',self.load),None,self.font_,self.speed));l.addWidget(self.stack,1);l.addWidget(tight(self.scroll,btn('‹',lambda:self.step(-1)),btn('›',lambda:self.step(1)),self.section,None,self.follow));l.addWidget(self.about)
        self.view.chosen.connect(lambda _:self.states());self.r.placed.connect(self.next_section);self.timer=QTimer(self);self.timer.timeout.connect(self.move_);self.timer.start(33);self.show_(0)
    def show_(self,i):
        if i:self.keep()
        self.stack.setCurrentIndex(i);self.edit_.setChecked(not i);self.read.setChecked(bool(i));self.fill() if i else self.roll(False);self.states()
    def items(self):return scripts.sections(self.text.toPlainText())
    def takes(self):return self.e.p.get('script',{}).get('takes',{})
    def done(self,key):return any(c['id']==self.takes().get(key) for c in self.e.p['clips'])
    def fill(self):self.view.fill(self.items(),self.done,self.view.at);self.count()
    def count(self):
        s=self.items();n=sum(v['words'] for v in s);self.about.setText(f"{len(s)} sections, {n} words, about {stamp(n/self.speed.value()*60)[:5]} minutes. {sum(self.done(v['key']) for v in s)} recorded." if s else '')
    def keep(self):
        """The script belongs to the project, not to the undo list."""
        self.typing.stop();text=self.text.toPlainText()[:scripts.MOST];old=self.e.p.get('script',{'text':'','takes':{}})
        if text!=old['text'] and not self.r.active:self.known=dict(text=text,takes=old['takes']);self.e.keep_script(self.known)
        self.count()
    def refresh(self):
        """Follow the project: opened, undone, or a section was recorded."""
        s=self.e.p.get('script')
        if s is self.known and not self.stack.currentIndex():return
        if (s or {}).get('text','')!=self.text.toPlainText() and not self.typing.isActive():self.text.blockSignals(True);self.text.setPlainText((s or {}).get('text',''));self.text.blockSignals(False)
        self.known=s
        if self.stack.currentIndex():self.fill()
        self.states()
    def load(self,path=None):
        path=path or QFileDialog.getOpenFileName(self,'Import a script',str(self.e.path.parent),'Scripts (*.txt *.md *.docx)')[0]
        if not path:return
        try:text=scripts.load(path)
        except (OSError,ValueError) as exc:return self.e.notify('The script could not be opened: '+str(exc))
        if self.text.toPlainText().strip() and QMessageBox.question(self,'Replace the script?','The present script is replaced. Recordings stay on the timeline.')!=QMessageBox.Yes:return
        self.text.setPlainText(text);self.keep();self.show_(1)
    def resize_(self,v):self.view.size_=v;self.set.setValue('rec_font',v);self.view.build() if self.stack.currentIndex() else None
    def step(self,n):
        if not self.stack.currentIndex():self.show_(1)
        i=max(0,min(len(self.view.items)-1,self.view.at+n))
        if self.view.items:self.view.mark(i);self.view.to(i);self.states()
    def current(self):return self.view.items[self.view.at] if self.view.items else None
    def roll(self,on=None):
        on=(not self.rolling) if on is None or type(on)!=bool else on
        if on and not self.stack.currentIndex():self.show_(1)
        self.rolling=on and bool(self.view.items);self.tick=time.monotonic();self.scroll.setChecked(self.rolling);self.scroll.setText('Pause text' if self.rolling else 'Scroll')
    def move_(self):
        now=time.monotonic();gone,self.tick=now-self.tick,now
        if self.rolling and self.isVisible() and not self.view.roll(min(.2,gone),self.speed.value(),self.only):self.roll(False)
    def record(self):
        if self.r.active:return self.r.finish()
        if not self.stack.currentIndex():self.show_(1)
        s=self.current()
        if not s:return self.e.notify('Write or import a script first.')
        self.view.to(self.view.at);old=next((c for c in self.e.p['clips'] if c['id']==self.takes().get(s['key'])),None)
        if old:self.r.begin(old['track'],old['at'],s['key'],old['id'])
        else:self.r.begin(section=s['key'])
    def states(self):
        s=self.current();self.section.setText('Stop' if self.r.active else 'Record section again' if s and self.done(s['key']) else 'Record section')
    def next_section(self,key):
        """A recorded section is ticked and the next one is ready."""
        if key and self.stack.currentIndex() and self.current() and self.current()['key']==key:self.step(1)
    def follow_recorder(self,old,new):
        job=self.r.job or {}
        if new in ('opening','countdown') and old=='off' and self.view.items and self.stack.currentIndex():self.only=self.view.at if job.get('section') else None
        if self.follow.isChecked() and self.stack.currentIndex():
            if new=='recording':self.roll(True)
            elif old=='recording':self.roll(False)
        if new=='off':self.only=None
        self.text.setReadOnly(self.r.active);self.states()

def tight(*w):
    b=box(*w);b.layout().setContentsMargins(0,0,0,0);b.layout().setSpacing(4);return b
class MicPage(QWidget):
    def __init__(self,panel):
        super().__init__();self.r=r=panel.r;self.e=panel.e;form=QFormLayout(self);form.setContentsMargins(6,6,6,6);form.setVerticalSpacing(5);form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.input=QComboBox();self.input.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.input.setMinimumContentsLength(14);self.input.activated.connect(lambda i:r.choose(self.input.itemData(i) or ''))
        self.fresh=btn('Refresh',lambda:self.fill(True));self.fresh.setToolTip('Look for microphones that were connected just now');self.test=btn('Test level',lambda:r.test());self.test.setToolTip('Turns the microphone on for up to a minute. Nothing is saved.')
        self.track=QComboBox();self.track.activated.connect(lambda i:r.put('track',self.track.itemData(i)))
        def choice(k,items):
            w=QComboBox();[w.addItem(t,v) for t,v in items];w.setCurrentIndex(max(0,w.findData(r.get(k))));w.activated.connect(lambda i:r.put(k,w.itemData(i)));return w
        def check(k,text,tip):
            w=QCheckBox(text);w.setChecked(r.get(k));w.setToolTip(tip);w.toggled.connect(lambda v:r.put(k,v));return w
        self.gain=Slide(-24,30,r.get('gain'),'dB');self.gain.setToolTip(SOFTWARE);self.gain.live.connect(r.set_gain);self.gain.done.connect(r.set_gain);r.adjusted.connect(self.adopt)
        self.channels=choice('channels',(('Mono',1),('Stereo',2)));self.rate=choice('rate',(('48 kHz',48000),('44.1 kHz',44100),('96 kHz',96000)));self.bits=choice('bits',(('24 bit',24),('16 bit',16)))
        self.count=QSpinBox(minimum=0,maximum=10,value=r.get('countdown'),suffix=' s',specialValueText='Off');self.count.valueChanged.connect(lambda v:r.put('countdown',v))
        self.delay=QSpinBox(minimum=-500,maximum=1000,value=r.get('delay'),suffix=' ms');self.delay.setToolTip('The delay that devices report is corrected already. When your voice is still late, enter by how much. Negative when it is early.');self.delay.valueChanged.connect(lambda v:r.put('delay',v))
        self.play=check('play','Play the timeline while recording','The picture and sound run from the playhead.');self.silent=check('silent','Without its sound','For loudspeakers. The timeline plays silently, so the microphone cannot record the movie.');self.hear=check('hear','Hear myself in headphones','Only with headphones. With loudspeakers it whistles. A short delay is normal.')
        self.folder=QLabel();self.folder.setObjectName('muted');self.folder.setWordWrap(True)
        form.addRow('Microphone',self.input);form.addRow('',tight(self.test,self.fresh,None));form.addRow('Recording gain',self.gain);form.addRow('Track',self.track);form.addRow('Countdown',self.count);form.addRow(self.play);form.addRow(self.silent);form.addRow(self.hear);form.addRow('Quality',tight(self.channels,self.rate,self.bits,None));form.addRow('Delay correction',self.delay);form.addRow('Folder',self.folder)
        form.addRow('',tight(btn('Choose…',self.choose),btn('Beside the project',lambda:self.choose('')),None));form.addRow('',tight(btn('Windows sound settings',lambda:QDesktopServices.openUrl(QUrl('ms-settings:sound'))),btn('Microphone privacy',lambda:QDesktopServices.openUrl(QUrl('ms-settings:privacy-microphone'))),None))
        self.listed=False
    def showEvent(self,ev):
        super().showEvent(ev)
        if not self.listed:self.listed=True;self.fill()
    def adopt(self,k):
        """The recording bar changed a setting."""
        w=dict(gain=self.gain,countdown=self.count,play=self.play,silent=self.silent,hear=self.hear).get(k);v=self.r.get(k)
        if k=='gain':w.bar.isSliderDown() or w.set(v)
        elif k=='countdown':w.setValue(v)
        elif w:w.setChecked(v)
        elif k=='device':
            if self.input.findData(v)<0:self.input.addItem(v or 'Standard microphone',v)
            self.input.setCurrentIndex(self.input.findData(v))
    def fill(self,fresh=False):
        """Lists the names. That does not turn a microphone on."""
        if self.r.state!='off':return
        if not fill_devices(self.input,self.r,fresh):self.r.say('No microphone was found. Connect one and choose Refresh.')
    def refresh(self):
        p=self.e.p;ids=[t for t in tracks(p) if t[0]=='A'];have=[self.track.itemText(i) for i in range(self.track.count())];rows=[('Automatic','')]+[(t+('   '+p['names'][t] if p.get('names',{}).get(t) else ''),t) for t in ids]+[('New track','new')]
        if have!=[t for t,_ in rows]:self.track.clear();[self.track.addItem(t,v) for t,v in rows]
        self.track.setCurrentIndex(max(0,self.track.findData(self.r.get('track'))));self.folder.setText(str(self.r.folder()))
        on=self.r.active or self.r.state=='testing'
        for w in (self.input,self.fresh,self.channels,self.rate,self.bits,self.track,self.count,self.play,self.silent,self.hear,self.delay):w.setEnabled(not on)
        self.test.setEnabled(not self.r.active);self.test.setText('Stop test' if self.r.state=='testing' else 'Test level')
    def choose(self,path=None):
        if path is None or type(path)==bool:
            path=QFileDialog.getExistingDirectory(self,'Folder for recordings',str(self.e.path.parent))
            if not path:return
        self.r.put('folder',path);self.refresh()

# Order matters: clean first, shape, then level.
CHAIN=(('High-pass','Rumble filter',(('frequency','Below','Hz'),)),('Noise reduction','Noise reduction',(('reduction','Strength','dB'),('floor','Noise level','dB'))),('Noise gate','Noise gate',(('threshold','Opens at','dB'),('reduction','Lowers by','dB'))),
 ('Parametric EQ','Equalizer',(('low','Warmth','dB'),('mid','Clearness','dB'),('high','Air','dB'))),('De-esser','De-esser',(('strength','Strength','%'),)),('Compressor','Compressor',(('threshold','Starts at','dB'),('ratio','Ratio',': 1'))),('Voice level','Voice level',(('gain','Gain','dB'),)),('Limiter','Limiter',(('ceiling','Never above','dB'),)))
PRESETS={'Movie review':{'High-pass':dict(frequency=85),'Noise reduction':dict(reduction=10,floor=-52),'Noise gate':dict(threshold=-50,reduction=12),'Parametric EQ':dict(low=2,mid=2.5,high=1.5),'De-esser':dict(strength=40),'Compressor':dict(threshold=-26,ratio=3.5),'Voice level':dict(gain=0),'Limiter':dict(ceiling=-1)},
 'Noisy room':{'High-pass':dict(frequency=110),'Noise reduction':dict(reduction=20,floor=-44),'Noise gate':dict(threshold=-44,reduction=20),'Parametric EQ':dict(low=0,mid=3,high=0),'Compressor':dict(threshold=-22,ratio=3),'Voice level':dict(gain=0),'Limiter':dict(ceiling=-1)},
 'Light':{'High-pass':dict(frequency=75),'Compressor':dict(threshold=-20,ratio=2),'Limiter':dict(ceiling=-1)}}
class VoicePage(QWidget):
    """The sound of recorded clips. The files never change."""
    def __init__(self,panel):
        super().__init__();self.e=panel.e;self.r=panel.r;self.rows={};self.cancel_=threading.Event();l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(4)
        self.who=QLabel();self.who.setObjectName('muted');self.who.setWordWrap(True);self.all=QCheckBox('All clips on this track');self.all.setChecked(True);self.all.toggled.connect(lambda _:self.refresh())
        self.preset=QComboBox();self.preset.addItems(['Choose a preset…',*PRESETS]);self.preset.activated.connect(lambda i:i and self.use(self.preset.itemText(i)))
        self.clear_=btn('Remove all',lambda:self.write([]));l.addWidget(self.who);l.addWidget(tight(self.all,None));l.addWidget(tight(self.preset,self.clear_,None))
        self.goal=QSpinBox(minimum=-30,maximum=-9,value=-18,suffix=' dB');self.even=btn('Set voice level',self.level);self.even.setToolTip('Measures every clip and brings speech to the same average level. The limiter keeps the peaks safe.');l.addWidget(tight(self.even,self.goal,None))
        for name,title,controls in CHAIN:
            head=QCheckBox(title);head.toggled.connect(lambda on,n=name:self.changed(n));form=QFormLayout();form.setContentsMargins(18,0,0,4);form.setVerticalSpacing(2);sl={}
            for k,label,unit in controls:
                a,b,d=SETTINGS[name][k];w=Slide(a,b,d,unit,digits=1);w.done.connect(lambda _,n=name:self.changed(n));form.addRow(label,w);sl[k]=w
            l.addWidget(head);l.addLayout(form);self.rows[name]=(head,sl)
        self.duck=QCheckBox('Lower other sound while the voice speaks');self.duck.setToolTip('Works live and follows the voice when clips move. No keyframes, and the clips stay as they are.');self.duck.toggled.connect(lambda _:self.rule());l.addWidget(self.duck);form=QFormLayout();form.setContentsMargins(18,0,0,4);form.setVerticalSpacing(2);self.lower={}
        from engine.ducking import FIELDS
        for k,label,unit in (('reduction','Lower by','dB'),('threshold','Voice is louder than','dB'),('attack','Fade down','s'),('hold','Stay down','s'),('release','Fade up','s')):
            a,b,d=FIELDS[k];w=Slide(a,b,d,unit);w.done.connect(lambda _:self.rule());form.addRow(label,w);self.lower[k]=w
        l.addLayout(form);l.addWidget(tight(btn('Strip Silence…',self.e.remove_silence),None));self.note=QLabel();self.note.setObjectName('muted');self.note.setWordWrap(True);l.addWidget(self.note);l.addStretch();self.loading=False
    def targets(self):
        p=self.e.p;ids=sounds(self.e);base=next((c for c in p['clips'] if ids and c['id']==ids[0]),None) or self.r.recorded(self.r.last)
        if not base:return []
        return [c for c in p['clips'] if c['track']==base['track'] and p['media'][c['media']]['audio']] if self.all.isChecked() else [c for c in p['clips'] if c['id'] in (ids or [base['id']])]
    def voice_track(self):
        p=self.e.p;found=[c['track'] for c in p['clips'] if p['media'][c['media']].get('bin')=='Recordings'];named=[t for t,n in p.get('names',{}).items() if n=='Narration' and t in tracks(p)]
        return list(dict.fromkeys(found+named))
    def refresh(self):
        if not self.isVisible():return
        self.loading=True;cs=self.targets();items={i['name']:i for i in (cs[0].get('audio_fx',[]) if cs else [])};n=len(cs);self.who.setText(f"{cs[0]['track']}, {n} clip{'s' if n>1 else ''}" if cs else 'Select a recording or another clip with sound.')
        for name,(head,sl) in self.rows.items():
            i=items.get(name);head.blockSignals(True);head.setChecked(bool(i and i['enabled']));head.blockSignals(False);head.setEnabled(bool(cs))
            for k,w in sl.items():w.set((i or {}).get('settings',{}).get(k,SETTINGS[name][k][2]));w.setEnabled(bool(cs))
        for w in (self.preset,self.clear_,self.even):w.setEnabled(bool(cs))
        r=self.e.p.get('ducking');self.duck.blockSignals(True);self.duck.setChecked(bool(r and r['enabled']));self.duck.blockSignals(False)
        if r:[w.set(r[k]) for k,w in self.lower.items()]
        self.loading=False
    def write(self,items,each=None):
        """Sound effects of other kinds on a clip stay."""
        cs=self.targets();ops=[];names={n for n,_,_ in CHAIN}
        for c in cs:
            mine=[dict(i,settings=dict(i.get('settings',{}))) for i in (each[c['id']] if each else items)];other=[i for i in c.get('audio_fx',[]) if i['name'] not in names];late=[i for i in mine if i['name'] in ('Voice level','Limiter')];new=[i for i in mine if i not in late]+other+late
            if len(new)>8:new=[i for i in new if i['enabled']]
            if len(new)>8:return self.note.setText('A clip can have eight sound effects. Remove one of the others first.')
            ops.append(dict(action='audio_fx',id=c['id'],items=new))
        if ops:self.note.setText('');self.e.apply(ops)
    def items(self,c):return [i for i in c.get('audio_fx',[]) if i['name'] in self.rows]
    def changed(self,name):
        cs=self.targets()
        if self.loading or not cs:return
        head,sl=self.rows[name];kept={i['name']:i for i in self.items(cs[0])}
        if name in kept or head.isChecked():kept[name]=dict(name=name,amount=100,enabled=head.isChecked(),settings=kept.get(name,{}).get('settings',{})|{k:w.value() for k,w in sl.items()})
        elif not kept:return
        self.write([kept[n] for n,_,_ in CHAIN if n in kept])
    def use(self,name):
        """A preset fits itself to the noise that is really in the pauses."""
        v={k:dict(s) for k,s in PRESETS[name].items()};self.preset.setCurrentIndex(0);p=self.e.p;ids=[c['id'] for c in self.targets()];self.note.setText('Listening to the pauses…')
        def done(noise):
            if self.e.p is not p:return self.note.setText('The project changed meanwhile. Choose the preset again.')
            if noise is not None:
                for n,k,add in (('Noise reduction','floor',9),('Noise gate','threshold',9)):
                    if n in v:a,b,_=SETTINGS[n][k];v[n][k]=round(max(a,min(b,noise+add)))
            self.write([dict(name=n,amount=100,enabled=True,settings=v[n]) for n,_,_ in CHAIN if n in v]);self.note.setText(name+' is on.'+(f' Background noise is at {noise:.0f} dB.' if noise is not None else ''))
        if ids:self.e.background(lambda:noise_of(p,ids,self.cancel_),done,failed=lambda x:self.note.setText(str(x)))
    def level(self):
        cs=self.targets();p=self.e.p;goal=self.goal.value()
        if not cs:return
        fx={c['id']:[i for i in c.get('audio_fx',[]) if i['name'] not in ('Voice level','Limiter')] for c in cs};self.even.setEnabled(False);self.note.setText('Measuring…')
        def done(found):
            self.even.setEnabled(True)
            if self.e.p is not p:return self.note.setText('The project changed meanwhile. Try again.')
            if not found:return self.note.setText('These clips are silent.')
            each={}
            for c in cs:
                have={i['name']:i for i in self.items(c)}
                if c['id'] in found:
                    low,high,_=SETTINGS['Voice level']['gain'];have['Voice level']=dict(name='Voice level',amount=100,enabled=True,settings=dict(gain=round(max(low,min(high,goal-found[c['id']][0])),1)))
                    if not have.get('Limiter',{}).get('enabled'):have['Limiter']=dict(name='Limiter',amount=100,enabled=True,settings=dict(ceiling=-1))
                each[c['id']]=[have[n] for n,_,_ in CHAIN if n in have]
            self.write(None,each);self.note.setText(f'{len(found)} clips brought to {goal} dB on average.')
        self.e.background(lambda:levels(p,[c['id'] for c in cs],self.cancel_,fx),done,failed=lambda x:(self.even.setEnabled(True),self.note.setText(str(x))))
    def rule(self):
        if self.loading:return
        old=self.e.p.get('ducking');on=self.duck.isChecked()
        if not old and not on:return
        sources=(old or {}).get('sources') or self.voice_track()
        if not sources:
            cs=self.targets();sources=[cs[0]['track']] if cs else []
        if not sources:self.duck.blockSignals(True);self.duck.setChecked(False);self.duck.blockSignals(False);return self.note.setText('Record or select the voice first.')
        self.e.apply([dict(action='ducking',rule=dict(old or {},enabled=on,sources=sources,**{k:w.value() for k,w in self.lower.items()}))]);self.note.setText('The voice is on '+', '.join(sources)+'. All other clips with sound get quieter.' if on else '')

class VoicePanel(QWidget):
    """Voice Studio for the own voice: recorder on top, script, microphone and sound below."""
    def __init__(self,e,settings):
        super().__init__();self.e=e;self.r=e.recorder;self.old='off';l=QVBoxLayout(self);l.setContentsMargins(5,5,5,5);l.setSpacing(4)
        self.go=btn('●  Record',lambda:self.r.toggle(),'primary');self.pause=btn('Pause',lambda:self.r.pause());self.again=btn('Retake',lambda:self.r.retake());self.again.setToolTip('Record again from the same place. The earlier file stays and undo brings it back.');self.drop=btn('Cancel',lambda:self.r.cancel());self.clock=QLabel('00:00.0');self.clock.setObjectName('time')
        self.level=Level();self.level.setToolTip('Good speech reaches the yellow part. The box lights up red when it was too loud.');self.note=QLabel(self.r.note);self.note.setWordWrap(True);self.note.setObjectName('muted');self.tabs=QTabWidget();self.tabs.setDocumentMode(True)
        self.script=ScriptPage(self);self.mic=MicPage(self);self.sound=VoicePage(self)
        for w,t in ((self.script,'Script'),(self.mic,'Microphone'),(self.sound,'Voice sound')):
            if w is not self.script:
                s=QScrollArea();s.setWidgetResizable(True);s.setFrameShape(QFrame.NoFrame);w.setObjectName('page');s.setWidget(w);w=s
            self.tabs.addTab(w,t)
        l.addWidget(tight(self.go,self.pause,self.again,self.drop,None));row=tight(self.level,self.clock);row.layout().setStretch(0,1);l.addWidget(row);l.addWidget(self.note);l.addWidget(self.tabs,1);l.setSizeConstraint(QLayout.SetNoConstraint);self.setMinimumSize(250,110) # Small windows stay small.
        self.tabs.currentChanged.connect(lambda _:self.refresh());self.r.changed.connect(self.states);self.r.ticked.connect(self.tick);self.r.noted.connect(self.note.setText);self.states()
    def tick(self):
        t=self.r.take
        if t:self.level.feed(t.level);self.clock.setText(stamp(t.seconds) if t.path else 'Test')
    def states(self):
        s=self.r.state;on=self.r.active
        if s!=self.old:
            old,self.old=self.old,s
            if old=='off':self.level.hold=0;self.level.over=False
            if s=='off':self.level.v=0;self.level.update()
            self.script.follow_recorder(old,s)
        self.go.setText('■  Stop' if s in ('recording','paused') else '■  Cancel start' if on else '●  Record');self.pause.setText('Resume' if s=='paused' else 'Pause');self.pause.setEnabled(s in ('recording','paused'));self.drop.setEnabled(on);self.again.setEnabled(s!='testing');self.mic.refresh();self.script.states()
    def refresh(self):self.script.refresh();self.mic.refresh();self.sound.refresh()
    def closing(self):self.script.keep();self.script.timer.stop();self.sound.cancel_.set()
