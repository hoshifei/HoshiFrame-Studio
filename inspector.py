"""Clip properties. Labels can be dragged, animated values follow the playhead."""
from widgets import *
from engine import transform
from engine.project import LIMITS,edit
from engine.media import animated
from engine import volume
from volume_ui import GainBox

TITLES=dict(x='Position X',y='Position Y',scale='Scale',scale_x='Width',scale_y='Height',rotation='Rotation',anchor_x='Anchor X',anchor_y='Anchor Y',
    opacity='Opacity',crop_left='Crop left',crop_right='Crop right',crop_top='Crop top',crop_bottom='Crop bottom',fadeIn='Fade in',fadeOut='Fade out',
    blur='Blur',brightness='Brightness',contrast='Contrast',saturation='Saturation',gain='Volume',pan='Pan')
UNITS=dict(x=' px',y=' px',rotation='°',fadeIn=' fr',fadeOut=' fr',blur=' px',pan='')
RANGES=LIMITS|{k:v for k,v in transform.ALL.items()}
KEYED=(*transform.KEYABLE,'gain','pan')

def neat(v):
    """Whole numbers stay integers in project files."""
    return int(v) if float(v).is_integer() else round(float(v),3)

class Scrub(QLabel):
    """Property name. Drag sideways to change the value with a live preview."""
    def __init__(self,panel,key):
        super().__init__(TITLES[key]);self.panel=panel;self.key=key;self.start=None
        self.setObjectName('scrub');self.setCursor(Qt.SizeHorCursor);self.setToolTip('Drag left or right to adjust. Hold Shift for larger steps.')
    def mousePressEvent(self,e):
        s=self.panel.controls[self.key]
        if e.button()==Qt.LeftButton and s.isEnabled():self.start=(e.globalPosition().x(),s.value());self.draft=None
    def mouseMoveEvent(self,e):
        if not self.start:return
        s=self.panel.controls[self.key];lo,hi,_=RANGES[self.key]
        span=2 if hi-lo>5000 else .5
        if self.key=='gain':value=volume.percent(max(volume.LOW-1,min(volume.HIGH,round(max(volume.LOW,volume.decibels(self.start[1]))+(e.globalPosition().x()-self.start[0])*(.5 if e.modifiers() & Qt.ShiftModifier else .1),1))))
        else:value=min(hi,max(lo,self.start[1]+round((e.globalPosition().x()-self.start[0])*span*(5 if e.modifiers() & Qt.ShiftModifier else 1))))
        self.draft=self.panel.draft(self.key,value)
        s.blockSignals(True);s.setValue(value);s.blockSignals(False)
        if self.draft:self.panel.e.preview(self.draft)
    def mouseReleaseEvent(self,e):
        if not self.start:return
        self.start=None;draft,self.draft=self.draft,None
        self.panel.e.preview(None)
        if draft and draft!=self.panel.e.p:self.panel.e.commit(draft)

class Inspector(QTabWidget):
    def __init__(self,e):
        super().__init__();self.e=e;self.controls={};self.keys={};self.hold=[]
        self.setUsesScrollButtons(True);self.setDocumentMode(True);self.tabBar().setDrawBase(False)
        self.none=QLabel('Select a clip on the timeline to edit its properties.');self.none.setObjectName('muted');self.none.setWordWrap(True)
        video=self.form()
        video.addRow(self.none)
        self.section(video,'Transform',lambda:self.quiet(do='reset',parts=['transform']))
        self.fit=QComboBox();self.fit.addItems(['Fit inside frame','Fill frame','Original size'])
        self.fit.activated.connect(lambda i:self.quiet(do='set',properties=dict(fit=transform.FITS[i])))
        video.addRow('Frame',self.fit)
        for k in ('x','y','scale'):self.row(video,k)
        self.uniform=QCheckBox('Uniform scale');self.uniform.setToolTip('Turn off to stretch width and height separately')
        self.uniform.clicked.connect(self.toggle_uniform);video.addRow('',self.uniform)
        for k in ('scale_x','scale_y','rotation','anchor_x','anchor_y'):self.row(video,k)
        self.section(video,'Crop',lambda:self.quiet(do='set',properties={k:0 for k in transform.FIELDS if k.startswith('crop')},at=e.f))
        for k in ('crop_left','crop_right','crop_top','crop_bottom'):self.row(video,k)
        self.section(video,'Blending')
        for k in ('opacity','fadeIn','fadeOut','blur'):self.row(video,k)
        self.video=video
        color=self.form();self.section(color,'Basic color',lambda:self.quiet(do='set',properties=dict(brightness=100,contrast=100,saturation=100)))
        for k in ('brightness','contrast','saturation'):self.row(color,k)
        color.addRow(btn('Load grade preset…',e.plugin))
        sound=self.form();self.section(sound,'Clip audio',lambda:self.e.apply(volume.fixed(self.e.p,self.e.selection(),100)))
        self.row(sound,'gain');self.controls['gain'].setToolTip('Volume of this clip in dB, from −60 to +24, or Mute. 0 dB is the original level.\nThe volume of the track and the recording gain of the microphone are separate.');self.loud=QLabel();self.loud.setWordWrap(True);sound.addRow('',self.loud);self.row(sound,'pan')
        self.section(sound,'Track volume')
        from engine.project import TRACKS
        for t in TRACKS+['master']:
            if t[0]=='V':continue
            s=QSpinBox(minimum=0,maximum=200,value=100,suffix=' %');s.setKeyboardTracking(False)
            s.valueChanged.connect(lambda n,t=t:e.volume(t,n));self.controls[t]=s;sound.addRow(t.title() if t=='master' else t,s)
        self.pages={}
        for name,l in (('Video',video),('Color',color),('Audio',sound)):self.page(name,l.parentWidget())
    def form(self):
        w=QWidget();w.setObjectName('page');self.hold.append(w);l=QFormLayout(w)
        l.setContentsMargins(10,8,8,10);l.setHorizontalSpacing(8);l.setVerticalSpacing(5);l.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        return l
    def page(self,name,w):
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.setWidget(w);w.setObjectName('page')
        self.pages[name]=scroll;self.addTab(scroll,name)
    def show_page(self,name):
        if name in self.pages:self.setCurrentWidget(self.pages[name])
    def section(self,form,title,reset=None):
        label=QLabel(title);label.setObjectName('section')
        row=box(label,None,*([btn('Reset',reset,'link')] if reset else []));row.layout().setContentsMargins(0,8,0,2)
        form.addRow(row)
    def row(self,form,k):
        lo,hi,default=RANGES[k]
        whole=k in ('fadeIn','fadeOut')
        s=GainBox() if k=='gain' else (QSpinBox if whole else QDoubleSpinBox)(minimum=lo,maximum=hi)
        if not whole and k!='gain':s.setDecimals(1)
        s.setValue(default);s.setSuffix('' if k=='gain' else UNITS.get(k,' %'));s.setKeyboardTracking(False);s.setFocusPolicy(Qt.StrongFocus);s.setMinimumWidth(66)
        s.setAccessibleName(TITLES[k])
        s.wheelEvent=lambda ev:ev.ignore() # Scrolling the panel must not change values.
        s.valueChanged.connect(lambda n,k=k:self.change(k,n))
        self.controls[k]=s;items=[s]
        if k in KEYED:
            b=btn('◇',lambda k=k:self.e.keyframe(k,True),'key');b.setFixedSize(24,24);self.keys[k]=b;items.append(b)
        line=box(*items);line.layout().setContentsMargins(0,0,0,0);line.layout().setSpacing(3);line.layout().setStretch(0,1)
        form.addRow(Scrub(self,k),line)
    def operation(self,k,value):
        e=self.e;c=e.current();value=neat(value);inside=c['at']<=e.f<c['at']+c['length']
        if k in transform.ALL:return dict(action='transform',id=c['id'],properties={k:value},at=e.f if inside else None)
        if c.get('keys',{}).get(k) and inside:return dict(action='keyframe',id=c['id'],key=k,at=e.f,value=value)
        return dict(action='set',id=c['id'],key=k,value=value)
    def draft(self,k,value):
        from engine import bulk
        try:
            if len(self.e.selection())<2:return edit(self.e.p,[self.operation(k,value)])
            ops,_=bulk.plan(self.e.p,self.e.selection(),dict(do='set',properties={k:neat(value)},at=self.e.f));return edit(self.e.p,ops) if ops else None
        except ValueError as exc:self.e.notify(str(exc))
    def change(self,k,value):
        """A value typed here goes to every selected clip that has this property."""
        if not self.e.current():return
        if len(self.e.selection())>1:self.quiet(do='set',properties={k:neat(value)},at=self.e.f)
        else:self.e.apply([self.operation(k,value)])
    def quiet(self,**change):
        """Picture values skip the linked sound clips. That needs no message, but other reasons do."""
        from engine import bulk
        try:ops,skipped=bulk.plan(self.e.p,self.e.selection(),change)
        except ValueError as exc:return self.e.notify(str(exc))
        if ops:self.e.apply(ops)
        rest=[v for v in skipped if not v['reason'].startswith('it is a')]
        if rest or not ops:self.e.notify(bulk.explain(rest or skipped))
    def show_loud(self,c):
        """Measured peak of the clip after its volume, so distortion is seen before it is heard."""
        t=self.e.timeline;m=c and self.e.p['media'][c['media']];waves=t.strips.waves(m['path']) if m and m['audio'] and c.get('part')!='video' else None;top=volume.loudest(self.e.p,c,waves) if waves else None;bad=volume.warning(top)
        self.loud.setText(bad+'. Lower it, or right-click the clip and choose Volume.' if bad else f'Loudest place {volume.decibels(top*100):.1f} dB' if top else '');self.loud.setStyleSheet('color:#ff7d8d' if bad else 'color:#8d8ca8');self.loud.setVisible(bool(self.loud.text()))
    def toggle_uniform(self,on):
        c=self.e.current();props=dict(uniform=on)
        if on and (c.get('scale_x',100),c.get('scale_y',100))!=(100,100):
            props.update(scale=neat(min(1000,max(1,c['scale']*c.get('scale_x',100)/100))),scale_x=100,scale_y=100)
        self.e.op('transform',properties=props)
    def refresh(self,playing=False):
        e=self.e;c=e.current()
        if playing and not (c and c.get('keys')):return
        x=min(max(0,e.f-c['at']),c['length']-1) if c else 0
        now=animated(c,x) if c else {}
        video=bool(c) and c['track'][0]=='V';audio=bool(c) and not video
        uniform=not c or (c.get('uniform',True) and c.get('scale_x',100)==c.get('scale_y',100)==100)
        if hasattr(e,'fx') and e.fx.isVisible() and not playing:e.fx.refresh_params()
        for k,s in self.controls.items():
            if s.hasFocus() and playing:continue
            s.blockSignals(True)
            if k in RANGES:
                s.setValue(now.get(k,RANGES[k][2]))
                on=audio if k in ('gain','pan') else bool(c) if k in ('fadeIn','fadeOut') else video
                s.setEnabled(on and not (uniform and k in ('scale_x','scale_y')))
            else:s.setValue(e.p['master'] if k=='master' else e.p['volumes'][k])
            s.blockSignals(False)
        for k,b in self.keys.items():
            points=(c or {}).get('keys',{}).get(k,{})
            here=bool(c) and str(e.f-c['at']+c['start']) in points
            b.setText('◆' if here else '◇');b.setEnabled(self.controls[k].isEnabled())
            if b.property('animated')!=bool(points):b.setProperty('animated',bool(points));b.style().unpolish(b);b.style().polish(b)
            b.setToolTip(('Remove this key' if here else 'Add a key at the playhead')+(f'   •   {len(points)} key(s)' if points else ''))
        if playing:return
        self.show_loud(c if audio else None);n=len(e.selection());self.none.setVisible(not c or n>1);self.none.setText('Select a clip on the timeline to edit its properties.' if not c else f'{n} clips selected. Changes go to all of them.')
        for w in (self.fit,self.uniform):w.setEnabled(video)
        self.fit.setCurrentIndex(transform.FITS.index(c.get('fit','fit')) if c else 0);self.uniform.setChecked(uniform)
