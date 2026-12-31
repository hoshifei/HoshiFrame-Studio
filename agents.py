"""Live view of connected agents: cursors, highlights, history and replay. Only real committed edits appear here."""
from glob import escape as glob_escape
import ctypes,sys
from widgets import *
from engine.activity import describe,Recording,clean
from engine.project import end
from timeline import HEAD

COLORS=['#ff8fc7','#58d8d0','#ffc061','#8fb4ff','#a4e06a','#ff9b7a','#d79bff']
SPEEDS=['1×','2×','5×','20×']
def calm():
    """True when Windows is set to show no animations."""
    if sys.platform!='win32':return False
    on=ctypes.c_int(1);return bool(ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(on),0)) and not on.value

class AgentView(QWidget):
    """Drawn over the timeline. The timer runs only while something moves."""
    SHOWN=10
    def __init__(self,e):
        super().__init__(e.timeline);self.e=e;self.setAttribute(Qt.WA_TransparentForMouseEvents);self.setAttribute(Qt.WA_NoSystemBackground)
        self.on=True;self.reduced=calm();self.speed=1.;self.queue=[];self.now=None;self.cursors={};self.clock=QElapsedTimer();self.timer=QTimer(self);self.timer.setInterval(33);self.timer.timeout.connect(self.step);e.timeline.installEventFilter(self);self.hide()
    def eventFilter(self,o,ev):
        if ev.type()==QEvent.Resize:self.resize(o.size())
        return False
    def color(self,who):
        c=self.cursors.setdefault(who,dict(color=COLORS[len(self.cursors)%len(COLORS)],x=None,y=None));return c['color']
    def show_edit(self,who,events):
        if not self.on or not events:return
        self.color(who);seen=[v for v in events if v['kind']!='project'][:self.SHOWN]
        self.queue+=[(who,v) for v in seen];self.queue=self.queue[-3*self.SHOWN:]
        if not self.timer.isActive() and self.queue:self.resize(self.parent().size());self.show();self.raise_();self.clock.start();self.timer.start()
    def clear(self):self.queue=[];self.now=None;self.timer.stop();self.hide()
    def rect(self,s):
        """Where a clip or layer is drawn right now, so scrolling and zooming stay correct."""
        t=self.e.timeline
        if s['what']=='clip':
            row=t.rows().get(s['track'])
            if not row:return None
            y,h=row
        else:
            from timeline import RULER,LANE
            n,_=t.lanes();y,h=RULER-t.vbar.value(),LANE
        a,b=t.x(s['at']),t.x(s['at']+s['length']);return QRectF(a,y+2,max(4,b-a-1),h-4)
    def place(self,v,u=1.):
        r=self.rect(v['to']) if 'to' in v else self.rect(v['was'])
        if v['what']=='layer' and v['kind']!='delete':
            r=next((QRectF(q) for q,kind,_,item in getattr(self.e.timeline,'assets',[]) if kind=='layer' and item['id']==v['id']),r)
        if r and v['kind'] in ('move','trim') and v['what']=='clip' and u<1:
            a=self.rect(v['was'])
            if a:r=QRectF(*[p+(q-p)*u for p,q in zip(a.getRect(),r.getRect())])
        return r
    def step(self):
        dt=self.clock.restart()/1000*self.speed
        if self.now is None:
            if not self.queue:
                self.idle=getattr(self,'idle',0)+dt
                if self.idle>2.5*self.speed:self.clear();self.idle=0
                return
            who,v=self.queue.pop(0);self.idle=0;self.now=dict(who=who,v=v,t=0.)
            c=self.cursors[who];self.now['from']=(c['x'],c['y'])
        n=self.now;n['t']+=dt;still=self.reduced;travel=.0 if still else .32;act=.9 if still else .62
        r=self.place(n['v'],0);c=self.cursors[n['who']]
        if r:
            w=self.width();goal=self.place(n['v'],1 if still else self.ease(max(0,n['t']-travel)/act)) or r
            left,right=max(HEAD+6,goal.left()),min(w-20,goal.right());x=(left+right)/2 if right>left else min(max(goal.center().x(),HEAD+6),w-20);y=min(max(goal.center().y(),30),self.height()-14)
            if still or n['from'][0] is None:c['x'],c['y']=x,y
            else:
                u=self.ease(n['t']/travel);c['x']=n['from'][0]+(x-n['from'][0])*u;c['y']=n['from'][1]+(y-n['from'][1])*u
        n['u']=1. if still else self.ease(max(0,n['t']-travel)/act)
        if n['t']>=travel+act:self.now=None
        self.update()
    def ease(self,u):u=min(1,max(0,u));return u*u*(3-2*u)
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);f=p.font();f.setPixelSize(11);p.setFont(f)
        if self.now and 'u' in self.now:
            n=self.now;v=n['v'];color=QColor(self.cursors[n['who']]['color']);r=self.place(v,n['u'])
            p.save();p.setClipRect(HEAD,0,self.width()-HEAD,self.height())
            if r:
                fade=1-n['u'] if v['kind']=='delete' else 1;fill=QColor(color);fill.setAlpha(int(70*fade));line=QColor(color);line.setAlpha(int(255*fade))
                if v['kind']=='create' and not self.reduced:r=QRectF(r.left(),r.top(),max(4,r.width()*n['u']),r.height())
                p.setPen(QPen(line,2,Qt.DashLine if v['kind']=='delete' else Qt.SolidLine));p.setBrush(fill);p.drawRoundedRect(r,4,4)
                if v['kind']=='split':p.drawLine(QPointF(r.left(),r.top()-6),QPointF(r.left(),r.bottom()+6))
                for frame in v.get('frames',[]):
                    x=self.e.timeline.x(frame);s=4+3*(1-n['u']);p.setPen(Qt.NoPen);p.setBrush(QColor('#fff3a0'));p.drawPolygon(QPolygonF([QPointF(x,r.center().y()-s),QPointF(x+s,r.center().y()),QPointF(x,r.center().y()+s),QPointF(x-s,r.center().y())]))
            p.restore()
        for who,c in self.cursors.items():
            if c['x'] is None or not (self.now and self.now['who']==who or not self.now):continue
            x,y=c['x'],c['y'];color=QColor(c['color']);p.setPen(QPen(QColor('#14141c'),1.2));p.setBrush(color)
            p.drawPolygon(QPolygonF([QPointF(x,y),QPointF(x,y+15),QPointF(x+4,y+11.5),QPointF(x+10.5,y+11)]))
            text=who+('   '+self.now['v']['text'] if self.now else '');text=p.fontMetrics().elidedText(text,Qt.ElideRight,300);w=p.fontMetrics().horizontalAdvance(text)+14
            q=QRectF(min(x+10,self.width()-w-4),min(y+13,self.height()-20),w,18);p.setPen(Qt.NoPen);p.drawRoundedRect(q,5,5);p.setPen(QColor('#14141c'));p.drawText(q,Qt.AlignCenter,text)

class VideoDialog(QDialog):
    """Settings of a session video."""
    def __init__(self,e,rec):
        from engine import session_video as V
        super().__init__(e);self.e=e;self.rec=rec;self.setWindowTitle('Video of this session');form=QFormLayout(self);form.setContentsMargins(20,16,20,16);n=len(rec.steps)
        self.mode=QComboBox();self.mode.addItem('Showcase, with captions and names','showcase');self.mode.addItem('Clean, only picture, timeline and cursor','clean');self.size=QComboBox();self.size.addItems([s.replace('x',' × ') for s in V.SIZES]);self.size.setCurrentIndex(1)
        self.fps=QComboBox();self.fps.addItems(['24','30','60']);self.fps.setCurrentIndex(1);self.speed=QComboBox();[self.speed.addItem('Normal' if s==1 else f'{s} times faster',s) for s in V.SPEEDS];self.speed.setCurrentIndex(1)
        self.first=QSpinBox(minimum=1,maximum=n,value=1);self.last=QSpinBox(minimum=1,maximum=n,value=n);self.ending=QSpinBox(minimum=0,maximum=60,value=4,suffix=' s')
        self.captions=QCheckBox('Captions');self.trails=QCheckBox('Cursor trails');self.names=QCheckBox('Agent names');self.files=QCheckBox('File names');self.lines=QCheckBox('Changed 3D code');self.people=QCheckBox('My own edits');self.people.setChecked(True);self.names.setToolTip('Off shows Agent 1, Agent 2');self.files.setToolTip('Off hides the names of your files on the timeline. Captions can still contain them.')
        self.opening=QLineEdit(maxLength=80);self.opening.setPlaceholderText('Optional');self.parts=QLineEdit();self.parts.setPlaceholderText('Optional, for example 1-8, 40-55');self.parts.setToolTip('Several excerpts instead of one range')
        self.note=QLabel();self.note.setObjectName('muted');self.note.setWordWrap(True);self.go=btn('Create video…',self.run,'primary')
        for name,w in (('Style',self.mode),('Size',self.size),('Frames per second',self.fps),('Speed',self.speed),('From step',self.first),('To step',self.last),('Show the result for',self.ending),('Opening title',self.opening),('Only these steps',self.parts),('Show',box(self.captions,self.trails,self.names,self.files,self.lines,self.people))):form.addRow(name,w)
        form.addRow(self.note);form.addRow(box(None,btn('Close',self.reject),self.go));self.mode.currentIndexChanged.connect(self.style_)
        for w in (self.size,self.fps,self.speed):w.currentIndexChanged.connect(self.check)
        for w in (self.first,self.last,self.ending):w.valueChanged.connect(self.check)
        for w,n in ((self.opening,'Opening title'),(self.parts,'Only these steps')):w.setAccessibleName(n);w.textChanged.connect(self.check)
        self.people.toggled.connect(self.check);self.style_()
    def style_(self,*_):
        for w in (self.captions,self.trails,self.names,self.files,self.lines):w.setChecked(self.mode.currentData()=='showcase')
        self.check()
    def excerpts(self):
        text=self.parts.text().strip()
        if not text:return None
        import re
        rows=[re.fullmatch(r'\s*(\d+)\s*(?:[-–]\s*(\d+))?\s*',x) for x in text.split(',')]
        if not all(rows):raise ValueError('Write steps like this: 1-8, 40-55.')
        return [[int(m[1]),int(m[2] or m[1])] for m in rows]
    def given(self):return dict(opening=self.opening.text().strip(),excerpts=self.excerpts(),mode=self.mode.currentData(),size=self.size.currentText().replace(' × ','x'),fps=int(self.fps.currentText()),speed=self.speed.currentData(),first=self.first.value(),last=self.last.value(),ending=self.ending.value(),people=self.people.isChecked(),captions=self.captions.isChecked(),trails=self.trails.isChecked(),names=self.names.isChecked(),files=self.files.isChecked(),code=self.lines.isChecked())
    def check(self,*_):
        from engine import session_video as V
        try:o=V.options(**self.given());steps,t=V.plan(self.rec,o);self.note.setText(f'{len(steps)} steps, {t+o["ending"]:.0f} seconds. Drawn from the recorded edits, not from your screen. Pauses are shortened.');self.go.setEnabled(True)
        except ValueError as exc:self.note.setText(str(exc));self.go.setEnabled(False)
    def run(self):
        import services
        path=QFileDialog.getSaveFileName(self,'Save session video',str(services.session_path(self.e)),'Video (*.mp4)')[0]
        if path:services.start_session_video(self.e,self.rec,path,done=lambda j:self.e.notify('The session video is ready: '+Path(path).name if j.state=='finished' and j.result else j.error or 'Cancelled.',7000),**self.given());self.e.notify('Creating the session video…');self.accept()

class AgentPanel(QWidget):
    def __init__(self,e,settings):
        super().__init__();self.e=e;self.set=settings;self.view=AgentView(e);self.rec=Recording();self.tasks={};self.replay=None;self.index=0
        self.state=QLabel();self.state.setObjectName('section');self.state.setWordWrap(True);self.state.setTextFormat(Qt.PlainText)
        self.on=QCheckBox('Show agent cursors');self.reduced=QCheckBox('Reduced motion');self.keep=QCheckBox('Save sessions on this computer');self.keep.setToolTip('Writes each edit of agents and yourself to a local file for later replay. It holds file names and paths, but no media.')
        self.speed=QComboBox();self.speed.addItems(['Slow','Normal','Fast']);self.speed.setCurrentIndex(settings.value('agent_speed015',1,int));self.speed.setToolTip('Cursor animation speed')
        self.on.setChecked(settings.value('agent_view015',True,bool));self.reduced.setChecked(settings.value('agent_calm015',self.view.reduced,bool));self.keep.setChecked(settings.value('agent_record015',False,bool))
        self.follow=QCheckBox('Follow agent');self.follow.setToolTip('Move the timeline and the playhead to each edit of an agent');self.follow.setChecked(settings.value('agent_follow016',False,bool));self.hold=btn('Pause agents',self.pause);self.hold.setToolTip('Agents can still look, but not change anything until you continue');self.end=btn('Stop agents',lambda:(e.live.grant('Off'),self.refresh()));self.end.setToolTip('Ends the connection of every agent')
        for w in (self.on,self.reduced,self.keep,self.follow):w.toggled.connect(lambda _:self.options())
        self.speed.currentIndexChanged.connect(lambda _:self.options())
        self.history=QListWidget();self.history.setAccessibleName('Edit history of this session');self.history.itemDoubleClicked.connect(lambda i:self.start(i.data(Qt.UserRole)))
        self.play=btn('Replay',self.toggle,'primary');self.rate=QComboBox();self.rate.addItems(SPEEDS);self.rate.setCurrentIndex(1);self.rate.setToolTip('Replay speed. Long pauses are shortened.');self.slider=QSlider(Qt.Horizontal);self.slider.valueChanged.connect(self.jump);self.close_=btn('End replay',self.stop);self.where=QLabel('Replay shows recorded edits. It never contacts an agent and never changes your project.');self.where.setWordWrap(True);self.where.setObjectName('muted')
        l=QVBoxLayout(self);l.setContentsMargins(10,8,10,8);l.setSpacing(6)
        for w in (self.state,box(self.hold,self.end,None,btn('Access…',e.permissions)),box(self.on,self.follow,None),box(self.reduced,None,self.speed),box(self.keep,None,btn('Create video…',self.make_video)),self.history,self.slider,box(self.play,self.rate,self.close_,None,btn('Open session…',self.open)),self.where):
            if isinstance(w,QWidget) and w.layout():w.layout().setContentsMargins(0,0,0,0)
            l.addWidget(w)
        l.setStretch(5,1);self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.next);self.tick=QTimer(self);self.tick.timeout.connect(lambda:self.isVisible() and self.refresh());self.tick.start(1000);self.options();self.controls()
    def options(self):
        v=self.view;v.on=self.on.isChecked();v.reduced=self.reduced.isChecked();v.speed=(.6,1.,2.)[self.speed.currentIndex()]
        if not v.on:v.clear()
        for k,w in (('agent_view015',self.on),('agent_calm015',self.reduced),('agent_record015',self.keep),('agent_follow016',self.follow)):self.set.setValue(k,w.isChecked())
        self.set.setValue('agent_speed015',self.speed.currentIndex())
        if self.keep.isChecked()!=bool(self.rec.path):self.rec=Recording(self.folder()/(self.e.path.stem[:40]+QDateTime.currentDateTime().toString(' yyyy-MM-dd HH-mm-ss')+'.hoshisession') if self.keep.isChecked() else None);self.fill()
        self.refresh()
    def folder(self):return Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))/'Sessions'
    def pause(self):self.e.live.pause(not self.e.live.held);self.refresh()
    def text(self):
        """State for agents. Counts come from the recording itself."""
        rec=self.replay or self.rec;return dict(shown=self.on.isChecked(),follow=self.follow.isChecked(),recording=bool(self.rec.path),session=self.rec.path.stem if self.rec.path else None,steps=len(rec.steps),replaying=bool(self.replay),replay_step=self.index if self.replay else None,agents=[dict(name=n,task=self.tasks.get(n,'')) for n in dict.fromkeys(self.e.live.names.get(c,'Agent') for c in self.e.live.active())])
    def sessions(self):
        files=sorted(self.folder().glob('*.hoshisession'),key=lambda f:-f.stat().st_mtime) if self.folder().is_dir() else [];return [dict(session=f.stem,bytes=f.stat().st_size) for f in files[:40]]
    def latest(self):
        """The newest saved session of this project, for example the one that was just stopped."""
        return max(((f.stat().st_mtime,f.stem) for f in self.folder().glob(glob_escape(self.e.path.stem[:40])+' *.hoshisession')),default=(0,None))[1]
    def recording(self,name=None):
        """A saved session by name, or the one of this window."""
        if not name and not self.rec.steps:name=self.latest()
        if not name:
            if not self.rec.steps:raise ValueError('Nothing was recorded in this session yet.')
            r=Recording();r.base=self.rec.base;r.steps=list(self.rec.steps);r.last=self.rec.last;return r
        f=next((f for f in self.folder().glob('*.hoshisession') if f.stem==name),None)
        if not f:raise ValueError('Unknown session. Use action sessions.')
        return Recording.load(f)
    def make_video(self):
        rec=self.replay
        if not rec:
            try:rec=self.recording()
            except ValueError as exc:return self.e.notify(str(exc)+' Open a saved session first, or let an agent work.')
        VideoDialog(self.e,rec).exec()
    def replay_session(self,name=None,speed=2):
        rec=None
        if not name and not self.rec.steps:name=self.latest()
        if name:
            f=next((f for f in self.folder().glob('*.hoshisession') if f.stem==name),None)
            if not f:raise ValueError('Unknown session. Use action sessions.')
            rec=Recording.load(f)
        elif not self.rec.steps:raise ValueError('Nothing was recorded in this session yet.')
        self.rate.setCurrentIndex(max(0,min(3,(1,2,5,20).index(speed) if speed in (1,2,5,20) else 1)));self.stop()
        if rec:self.start(0,rec)
        self.toggle()
    def task(self,who,text):self.tasks[who]=clean(text,160);self.refresh()
    def refresh(self):
        live=self.e.live;names=[live.names.get(c,'Agent') for c in live.active()] if live.mode!='Off' else []
        lines=[f'{n}   •   {self.tasks[n]}' if self.tasks.get(n) else f'{n}   •   connected' for n in dict.fromkeys(names)]
        self.state.setText('\n'.join((['Paused by you']if live.held else [])+lines) or 'No agent is connected.');self.hold.setText('Continue agents' if live.held else 'Pause agents');self.hold.setEnabled(live.mode=='Edit');self.end.setEnabled(live.mode!='Off')
    def record(self,old,new,source,who):
        """Called for each committed change. Edits of the user are recorded too, because a replay needs every step."""
        if self.replay:self.stop()
        ai=source.startswith('MCP')
        if not ai and self.rec.base is None and self.e.live.mode=='Off' and not self.rec.path:return
        events=describe(old,new);name=who if ai else 'You'
        try:step=self.rec.add(old,new,name,self.tasks.get(name,''),ai,events)
        except OSError as exc:self.rec.path=None;self.keep.setChecked(False);self.e.notify('The session could not be saved: '+str(exc)[:120]);return
        if len(self.rec.steps)==1:self.fill()
        else:self.row(step,len(self.rec.steps))
        self.controls()
        if ai and not self.e.play.running:QTimer.singleShot(0,lambda:(self.go_along(events),self.view.show_edit(name,events)))
    def go_along(self,events):
        spot=next((v['to'] for v in events if v.get('to')),None)
        if not self.follow.isChecked() or not spot or not self.e.alive or self.replay:return
        self.e.seek(min(end(self.e.p),spot['at']+min(10,spot['length']//2)));self.e.timeline.reveal(spot['at'])
    def row(self,s,i):
        texts=[v['text'] for v in s['events']];item=QListWidgetItem(QDateTime.fromSecsSinceEpoch(int(s['t'])).toString('HH:mm:ss')+'   '+s['who']+'   '+(texts[0] if texts else 'Changed')+(f'   +{len(texts)-1}' if len(texts)>1 else ''));item.setData(Qt.UserRole,i);item.setToolTip('\n'.join(([s['task']] if s['task'] else [])+texts[:20]))
        if s['ai']:item.setForeground(QColor(self.view.color(s['who'])))
        self.history.addItem(item);self.history.scrollToBottom()
    def fill(self):
        self.history.clear()
        for i,s in enumerate(self.rec.steps,1):self.row(s,i)
    # Replay ------------------------------------------------------------------
    def controls(self):
        on=bool(self.replay);n=len((self.replay or self.rec).steps);self.slider.setRange(0,max(0,n));self.slider.setEnabled(on);self.close_.setEnabled(on);self.play.setEnabled(n>0);self.play.setText('Pause' if self.timer.isActive() else 'Continue' if on and self.index<n else 'Replay')
    def start(self,index=0,rec=None):
        self.e.stop();self.view.clear();self.replay=rec or self.replay or self.rec;self.states=list(self.replay.states());self.controls();self.go(index)
    def toggle(self):
        if self.timer.isActive():self.timer.stop();self.controls();return
        if not self.replay or self.index>=len(self.replay.steps):self.start(0)
        self.timer.start(400);self.controls()
    def go(self,i):
        """Show one recorded state. The project itself stays untouched."""
        self.index=i=max(0,min(i,len(self.replay.steps)));p=self.states[i];e=self.e;e.timeline.draft=p;s=self.replay.steps[i-1] if i else None
        if i:
            v=next((v for v in describe(self.states[i-1],p) if v.get('to')),None)
            if v:e.f=min(max(0,end(p)-1),v['to']['at']+min(5,v['to']['length']-1))
            if not self.jumping and s['ai']:self.view.show_edit(s['who'],describe(self.states[i-1],p))
        e.timeline.sync();e.preview(p);self.slider.blockSignals(True);self.slider.setValue(i);self.slider.blockSignals(False);self.where.setText(f'Replaying step {i} of {len(self.replay.steps)}'+(f'   •   {s["who"]}: {s["events"][0]["text"] if s["events"] else "Changed"}' if s else '   •   Start')+'. Your project is not changed.');self.controls()
    jumping=False
    def jump(self,i):
        if self.replay:self.jumping=True;self.go(i);self.jumping=False
    def next(self):
        steps=self.replay.steps
        if self.index<len(steps):self.go(self.index+1)
        if self.index<len(steps):gap=min(2.,max(.6,steps[self.index]['t']-steps[self.index-1]['t']));self.timer.start(int(1000*gap/int(self.rate.currentText()[:-1])))
        self.controls()
    def stop(self):
        if not self.replay:return
        self.timer.stop();self.replay=None;self.states=[];self.view.clear();e=self.e;e.timeline.draft=None;e.timeline.sync();e.preview(None);e.seek(min(e.f,max(0,end(e.p)-1)));self.where.setText('Replay ended. Your project was not changed.');self.controls()
    def open(self):
        self.folder().mkdir(parents=True,exist_ok=True);f,_=QFileDialog.getOpenFileName(self,'Open session',str(self.folder()),'HoshiFrame session (*.hoshisession)')
        if f:self.load(f)
    def load(self,f):
        try:rec=Recording.load(f)
        except (ValueError,OSError) as exc:self.e.notify(str(exc));return
        self.stop();self.start(0,rec)
