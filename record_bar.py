"""Recording without a large panel: one row above the tracks. And how the timeline follows a recording."""
from widgets import *
from monitor import Fold
from sound_ui import Level
from icons import icon,tool
from engine.project import end

MODES=(('Fit entire timeline','fit','The whole timeline stays visible. It zooms out gently while the recording grows.'),('Follow playhead','follow','Keeps your zoom and scrolls along. A timeline that is already fitted stays fitted.'),('Fixed view','fixed','Never zooms or scrolls by itself.'))
SOFTWARE='Recording gain, added by HoshiFrame after the microphone.\nThis is not the level of the microphone itself, which Windows controls (gear → Windows microphone level).\nIt cannot repair sound that is already too loud in the microphone. The volume of clips and tracks is separate.'

def fill_devices(box,r,fresh=False):
    """Lists the names. That does not turn a microphone on."""
    found=r.devices(fresh) if fresh or r.state=='off' else r.found;want=r.get('device');box.blockSignals(True);box.clear();box.addItem('Standard microphone'+(f" ({found[0]['name']})" if found else ''),'')
    for d in found:box.addItem(d['name'],d['name'])
    if want and box.findData(want)<0:box.addItem(want+(' (not connected)' if found else ''),want)
    box.setCurrentIndex(max(0,box.findData(want)));box.blockSignals(False);return found

class View:
    """Zoom and scrolling while a recording grows. It only moves the view: sound, timing and clips never depend on it."""
    def __init__(self,r):self.r=r;self.tl=r.e.timeline;self.mode=None;self.span=0;self.seen=None;self.away=False
    def last(self):
        """End of everything on the timeline together with the growing recording."""
        r=self.r;return max(end(r.e.p),r.frame() if r.job and r.take else 0)
    def start(self):
        tl=self.tl;want=self.r.get('follow');full=not end(self.r.e.p) or tl.zoom<=tl.fit_zoom()*1.02 and tl.bar.value()<=1 # All of it is visible now.
        self.mode='fit' if want=='follow' and full else want;self.span=tl.view()*tl.fps()/tl.zoom;self.away=False;self.keep()
    def choose(self,mode):
        """Picked by the person, also in the middle of a recording."""
        if self.mode:self.mode=mode;self.away=False;self.span=self.tl.view()*self.tl.fps()/self.tl.zoom;self.keep()
    def keep(self):tl=self.tl;self.seen=(tl.zoom,tl.bar.value(),tl.width())
    def stop(self):self.mode=None
    def step(self):
        """About 30 times a second. Most calls change nothing, so nothing is painted again."""
        tl=self.tl
        if not self.mode:return
        head=max(self.r.frame(),self.r.e.f if self.r.run else 0);fps=tl.fps();stop=end(self.r.e.p)
        if self.seen[2]==tl.width() and self.seen[:2]!=(tl.zoom,tl.bar.value()):
            # The person zoomed or scrolled. That view wins. A fitted view becomes a followed one.
            if self.mode=='fit':self.mode='follow'
            self.away=not HEAD_<=tl.x(head)<=tl.width()
        tl.ranges()
        if self.mode=='fit':
            # The goal moves rarely and leaves room to grow. The zoom glides there.
            if head>=stop and head>self.span*.92 or stop>self.span*1.001:self.span=max(stop,head*1.3,self.r.job['at']+10*fps)
            goal=tl.view()*fps/self.span
            if tl.zoom>goal*1.0005:tl.zoom_to(goal if tl.zoom<goal*1.004 else tl.zoom+(goal-tl.zoom)*.16)
            if tl.bar.value():tl.bar.setValue(int(tl.bar.value()*.7))
        elif self.mode=='follow':
            x=tl.x(head);room=tl.view()
            if self.away and HEAD_<=x<=tl.width()-8:self.away=False
            if not self.away and (x>HEAD_+room*.9 or x<HEAD_):tl.bar.setValue(round(head*tl.zoom/fps-room*.72))
        self.keep()
HEAD_=152

class RecordBar(Fold):
    """Microphone, level, gain, record, pause, stop and time in one row. It shares every setting with the Voice-over workspace."""
    def __init__(self,e):
        self.e=e;self.r=r=e.recorder
        self.go=btn('●  Record',lambda:r.toggle(),'primary');self.go.setFixedWidth(96);self.go.setToolTip('Record your voice at the playhead   (F9)')
        self.pause=tool('pause','Pause or resume the recording   (Shift+F9)',lambda:r.pause());self.clock=QLabel('00:00.0');self.clock.setFixedWidth(52);self.clock.setToolTip('Length of the recording')
        self.input=QComboBox();self.input.setMinimumWidth(110);self.input.setMaximumWidth(190);self.input.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.input.setMinimumContentsLength(12);self.input.setToolTip('Microphone. It stays off until you record or test.');self.input.setAccessibleName('Microphone');self.input.activated.connect(self.pick)
        self.level=Level();self.level.setMinimumWidth(84);self.level.setMaximumWidth(150);self.level.setToolTip('Live level while the microphone is on. Good speech reaches the yellow part.')
        self.loud=btn('',self.calm);self.loud.setFixedWidth(74);self.loud.setAccessibleName('Too loud');self.loud.setToolTip('The microphone sound was cut off. Lower the recording gain or move back. Click to clear the warning.')
        self.gain=QDoubleSpinBox(minimum=-24,maximum=30,decimals=1,singleStep=1,value=r.get('gain'));self.gain.setPrefix('Gain ');self.gain.setSuffix(' dB');self.gain.setFixedWidth(112);self.gain.setToolTip(SOFTWARE);self.gain.setAccessibleName('Recording gain');self.gain.valueChanged.connect(lambda v:r.set_gain(v))
        self.test=btn('Test',lambda:r.test());self.test.setFixedWidth(62);self.test.setToolTip('Shows your level for up to a minute. Nothing is saved.')
        self.follow=QComboBox();self.follow.setFixedWidth(142);self.follow.setAccessibleName('View while recording')
        for i,(t,k,tip) in enumerate(MODES):self.follow.addItem(t,k);self.follow.setItemData(i,tip,Qt.ToolTipRole)
        self.follow.setToolTip('How the timeline moves while you record\n'+'\n'.join(f'{t}: {tip}' for t,_,tip in MODES));self.follow.activated.connect(lambda i:r.set_follow(self.follow.itemData(i)))
        self.gear=tool('gear','Recording options',self.options);self.hide_=tool('close','Hide this row. The microphone button in the toolbar shows it again.',lambda:e.show_record_bar(False))
        super().__init__((self.go,0,'Record'),(self.pause,0,'Pause'),(self.clock,0,''),(self.level,0,''),(self.loud,0,''),(self.input,2,'Microphone'),(self.gain,1,''),(self.test,4,'Test level'),(self.follow,3,'View while recording'),None,(self.gear,0,'Options'),(self.hide_,5,''),gap=5)
        self.old='off';self.listed=False;r.changed.connect(self.states);r.ticked.connect(self.tick);r.adjusted.connect(self.adopt);self.adopt('follow');self.names();self.states()
    def names(self):
        want=self.r.get('device');self.input.clear();self.input.addItem(want or 'Standard microphone',want)
    def ask_names(self):
        """Only when somebody comes near, so the editor starts as fast as before."""
        if not self.listed and self.r.state=='off':self.listed=True;fill_devices(self.input,self.r)
    def enterEvent(self,ev):self.ask_names();super().enterEvent(ev)
    def menu(self):self.ask_names();super().menu()
    def pick(self,i):
        if not self.r.choose(self.input.itemData(i) or ''):self.adopt('device')
    def adopt(self,k):
        """A setting changed here or in the Voice-over workspace."""
        if k=='gain':self.gain.blockSignals(True);self.gain.setValue(self.r.get('gain'));self.gain.blockSignals(False)
        elif k=='follow':self.follow.setCurrentIndex(max(0,self.follow.findData(self.r.get('follow'))))
        elif k=='device':
            want=self.r.get('device')
            if self.input.findData(want)<0:self.input.addItem(want or 'Standard microphone',want)
            self.input.setCurrentIndex(self.input.findData(want))
    def calm(self):self.level.over=False;self.level.update();self.warn(False)
    def warn(self,on):
        if self.loud.property('hot')!=on:self.loud.setProperty('hot',on);self.loud.setEnabled(on);self.loud.setText('Too loud' if on else '');self.loud.setStyleSheet('background:#c22740;color:#fff;font-weight:700;padding:3px 2px' if on else 'background:transparent;border:none')
    def tick(self):
        t=self.r.take
        if t:self.level.feed(t.level);self.clock.setText(stamp_(t.seconds) if t.path else 'Test');self.level.over and self.warn(True)
    def states(self):
        s=self.r.state;on=self.r.active
        if s!=self.old:
            if self.old=='off':self.level.hold=0;self.calm()
            if s=='off':self.level.v=0;self.level.update()
            self.old=s;self.e.fit_record_bar()
        self.warn(bool(self.loud.property('hot')));self.go.setText('■  Stop' if s in ('recording','paused') else '■  Cancel' if on else '●  Record');self.pause.setEnabled(s in ('recording','paused'));self.pause.setIcon(icon('play' if s=='paused' else 'pause'));self.test.setEnabled(not on);self.test.setText('Stop test' if s=='testing' else 'Test')
    def options(self):
        m=QMenu(self);r=self.r;on=r.state!='off'
        def flag(text,k):
            a=m.addAction(text);a.setCheckable(True);a.setChecked(r.get(k));a.setEnabled(not on);a.toggled.connect(lambda v:r.put(k,v))
        m.addAction('Look for microphones again',lambda:fill_devices(self.input,r,True)).setEnabled(not on)
        m.addAction('Windows microphone level…',lambda:QDesktopServices.openUrl(QUrl('ms-settings:sound')));count=m.addMenu('Countdown');count.setEnabled(not on)
        for n in (0,3,5,10):a=count.addAction(f'{n} seconds' if n else 'Off',lambda n=n:r.put('countdown',n));a.setCheckable(True);a.setChecked(r.get('countdown')==n)
        m.addSeparator();flag('Play the timeline while recording','play');flag('Without its sound (for loudspeakers)','silent');flag('Hear myself in headphones','hear');m.addSeparator()
        m.addAction('All microphone settings…',self.e.microphone_settings);m.addAction('Voice-over workspace',self.e.record_voice).setEnabled(not on);self.opened=m;m.popup(self.gear.mapToGlobal(QPoint(0,self.gear.height())))
def stamp_(s):return f'{int(s//60):02}:{s%60:04.1f}'
