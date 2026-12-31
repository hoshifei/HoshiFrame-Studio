from copy import deepcopy
import threading
from widgets import *
from engine import grading
from engine.tracks import tracks
from engine.project import end
from engine.loudness import measure

class Wheel(QWidget):
    def __init__(self,name,grade):
        super().__init__()
        self.name=name;self.grade=grade;self.xy=[0,0]
        self.setMinimumSize(64,88)
        self.setToolTip(name.title()+' • drag to set, double click to center')
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        x,y=self.width()/2,(self.height()-20)/2
        r=min(x,y)-4
        ring=QConicalGradient(x,y,0)
        for i in range(13):ring.setColorAt(i/12,QColor.fromHsv((i*30)%360,210,250))
        p.setBrush(ring);p.setPen(Qt.NoPen);p.drawEllipse(QPointF(x,y),r,r)
        g=QRadialGradient(x,y,r);g.setColorAt(0,QColor('#343641'));g.setColorAt(1,QColor(24,24,33,205))
        p.setBrush(g);p.drawEllipse(QPointF(x,y),r-3,r-3)
        p.setPen(QColor('#767287'));p.drawLine(QPointF(x-r,y),QPointF(x+r,y));p.drawLine(QPointF(x,y-r),QPointF(x,y+r))
        p.setBrush(Qt.white);p.drawEllipse(QPointF(x+r*self.xy[0]/100,y-r*self.xy[1]/100),3.5,3.5)
        p.setPen(Qt.white);p.drawText(0,self.height()-20,self.width(),20,Qt.AlignCenter,self.name.title())
    def mouseMoveEvent(self,e):
        x,y=self.width()/2,(self.height()-20)/2
        u,v=e.position().x()-x,y-e.position().y()
        r=max(1,min(x,y)-4,math.hypot(u,v))
        self.xy=[round(100*u/r),round(100*v/r)];self.update()
    def mouseReleaseEvent(self,e):
        self.mouseMoveEvent(e);self.grade.change(self.name,self.xy)
    def mouseDoubleClickEvent(self,e):self.grade.change(self.name,[0,0])

class Grade(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e
        self.combo=QComboBox();self.combo.activated.connect(self.refresh)
        self.fields={}
        self.wheels=[Wheel(w,self) for w in grading.WHEELS]
        self.wheelrow=box(*self.wheels)
        self.wheelrow.setFixedHeight(110)
        form=QWidget();layout=QGridLayout(form);layout.setSpacing(4)
        for i,k in enumerate(('amount',*grading.FIELDS)):
            s=QSpinBox(minimum=0 if k=='amount' else -100,maximum=100)
            s.setKeyboardTracking(False)
            s.valueChanged.connect(lambda v,k=k:self.change(k,v))
            self.fields[k]=s
            layout.addWidget(QLabel(k.title()),i//2,2*(i%2))
            layout.addWidget(s,i//2,2*(i%2)+1)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(box(self.wheelrow,form,None,vertical=True))
        outer=QVBoxLayout(self)
        self.bypass=btn('Before',lambda:None);self.bypass.setToolTip('Hold for ungraded preview')
        self.bypass.pressed.connect(lambda:self.compare(True));self.bypass.released.connect(lambda:self.compare(False))
        for w in [box(self.combo,btn('+ Node',lambda:self.add(grading.node())),btn('−',self.remove)),box(btn('↑',lambda:self.shift(-1)),btn('↓',lambda:self.shift(1)),btn('On/off',self.toggle),self.bypass),scroll,box(btn('Load LUT',self.load),btn('Save LUT',self.write),btn('Copy',self.copy),btn('Paste',self.paste))]:outer.addWidget(w)
        self.copied=None
    def nodes(self):
        return deepcopy((self.e.current() or {}).get('grade',[]))
    def compare(self,flag):
        self.e.stop()
        if flag:
            p=dict(self.e.p,clips=[dict(c,grade=[]) for c in self.e.p['clips']])
            self.e.play.request(p,self.e.f,800)
        else:self.e.display(self.e.f)
    def refresh(self,i=None):
        nodes=self.nodes()
        if i is None:i=max(0,self.combo.currentIndex())
        self.combo.clear()
        for j,n in enumerate(nodes):self.combo.addItem(f"{j+1:02d}  "+('●  ' if n['enabled'] else '○  ')+n['name'])
        self.combo.setCurrentIndex(min(i,len(nodes)-1))
        n=nodes[self.combo.currentIndex()] if nodes else grading.node()
        enabled=bool(nodes) and 'table' not in n
        for k,s in self.fields.items():
            s.blockSignals(True);s.setValue(n[k]);s.blockSignals(False);s.setEnabled(enabled or (k=='amount' and bool(nodes)))
        self.wheelrow.setEnabled(enabled)
        for w in self.wheels:w.xy=n[w.name];w.update()
    def commit(self,nodes,i=0):
        if not self.e.current():return self.e.notify('Select a video clip first.')
        self.e.op('grade',nodes=nodes);self.refresh(i)
    def add(self,node):
        data=self.nodes()+[node];self.commit(data,len(data)-1)
    def remove(self):
        data=self.nodes()
        if data:data.pop(self.combo.currentIndex());self.commit(data)
    def shift(self,n):
        data=self.nodes();i=self.combo.currentIndex()
        if 0<=i+n<len(data):data.insert(i+n,data.pop(i));self.commit(data,i+n)
    def change(self,k,v):
        data=self.nodes();i=self.combo.currentIndex()
        if data:data[i][k]=v;self.commit(data,i)
    def toggle(self):
        if self.nodes():self.change('enabled',not self.nodes()[self.combo.currentIndex()]['enabled'])
    def load(self):
        name=QFileDialog.getOpenFileName(self,'Normalized .cube','','3D LUT (*.cube)')[0]
        if name:self.add(grading.import_cube(Path(name)))
    def write(self):
        if not self.nodes():return
        name=QFileDialog.getSaveFileName(self,'New LUT','','Cube (*.cube)')[0]
        if name:grading.save_cube(self.nodes()[self.combo.currentIndex()],Path(name))
    def copy(self):self.copied=self.nodes()
    def paste(self):
        if self.copied is not None:self.commit(deepcopy(self.copied))

class Spectrum(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(76)
        self.pcm=None
        self.bars=[]
        self.timer=QTimer(self);self.timer.timeout.connect(self.sample);self.timer.start(80)
    def receive(self,pcm):self.pcm=pcm
    def sample(self):
        if not self.isVisible():return
        import numpy as np
        if self.pcm is None:
            if self.bars:self.bars=[];self.update()
            return
        mono=self.pcm.mean(axis=1);self.pcm=None
        fft=abs(np.fft.rfft(mono*np.hanning(len(mono)),2048))/max(1,len(mono)/4)
        boundaries=np.unique(np.geomspace(2,860,46).astype(int))
        self.bars=[max(0,min(1,1+20*math.log10(max(1e-6,max(fft[i:j])))/72)) for i,j in zip(boundaries,boundaries[1:])]
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#101321'));p.setPen(QColor('#aeaacc'))
        p.drawText(6,71,'47 Hz');p.drawText(self.width()-64,71,'20 kHz')
        w=self.width()/max(1,len(self.bars))
        for i,v in enumerate(self.bars):p.fillRect(QRectF(i*w,55-52*v,w-1,52*v),QColor.fromHsv(173+i*2,144,231))

class Mixer(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e;self.future=None;self.faders={}
        self.layout_box=QVBoxLayout(self)
        self.bus=QScrollArea();self.bus.setWidgetResizable(True)
        self.report=QLabel('Sequence mix    •    stereo 48 kHz')
        self.report.setWordWrap(True)
        self.scope=Spectrum();e.play.spectrum.connect(self.scope.receive)
        self.layout_box.addWidget(self.scope)
        self.layout_box.addWidget(self.bus);self.layout_box.addWidget(self.report)
        self.layout_box.addWidget(box(btn('Scan LUFS',self.scan),btn('Cancel',self.cancel),btn('Target −16',self.normalize)))
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(200)
        self.scan_project=None
    def refresh(self):
        p=self.e.p
        ids=list(tracks(p))+['master']
        if list(self.faders)!=ids:
            self.faders={}
            row=QWidget();l=QHBoxLayout(row)
            for t in ids:
                value=QLabel(alignment=Qt.AlignCenter)
                fader=QSlider(Qt.Vertical);fader.setRange(0,200);fader.setMinimumHeight(100)
                fader.valueChanged.connect(lambda v,vw=value:vw.setText(f'{v}%'))
                fader.sliderReleased.connect(lambda t=t,s=fader:self.e.volume(t,s.value()))
                fader.setToolTip(t+' gain, release to apply')
                muted=btn('M',lambda t=t:self.e.mute(t));muted.setCheckable(True)
                solo=btn('S',lambda t=t:self.e.op('track',track=t,mode='solo'));solo.setCheckable(True)
                muted.setEnabled(t!='master');solo.setEnabled(t!='master')
                name=QLabel(t,alignment=Qt.AlignCenter)
                self.faders[t]=(name,fader,muted,solo)
                col=box(name,value,fader,box(muted,solo),vertical=True)
                col.setMinimumWidth(84);l.addWidget(col)
            self.bus.setWidget(row)
        for t,(name,fader,m,s) in self.faders.items():
            name.setText(p.get('names',{}).get(t,t)[:9])
            fader.setValue(p['master'] if t=='master' else p['volumes'][t])
            fader.setEnabled(t not in p.get('locked',[]))
            m.setChecked(t in p['mute']);s.setChecked(t in p.get('solo',[]))
        if self.scan_project is not p and not self.future:self.report.setText('Scan current mix to measure loudness')
    def duck(self):
        if self.future:return
        from engine.automation import duck
        ids=[i for i in tracks(self.e.p) if i.startswith('A')]
        d=QDialog(self.e);d.setWindowTitle('Duck music   /   level detection')
        form=QFormLayout(d)
        speech=QComboBox();speech.addItems(ids)
        music=QComboBox();music.addItems(ids);music.setCurrentIndex(min(1,len(ids)-1))
        depth=QSpinBox(minimum=1,maximum=90,value=60,suffix=' %')
        form.addRow('Dialogue',speech);form.addRow('Music',music);form.addRow('Reduction',depth)
        form.addRow(btn('Build gain keys',d.accept))
        if not d.exec():return
        self.e.workspace.setCurrentText('Sound')
        import workspace
        workspace.preset(self.e,'Sound')
        self.scan_project=self.e.p
        self.report.setText('Detecting levels…')
        self.ducking=True
        self.future=self.e.tasks.submit(duck,self.scan_project,speech.currentText(),music.currentText(),depth.value())
    def scan(self):
        if self.future or not end(self.e.p):return
        self.abort=threading.Event();self.scan_project=self.e.p
        self.report.setText('Analyzing complete timeline…')
        self.future=self.e.tasks.submit(measure,self.scan_project,self.abort)
    def cancel(self):
        if self.future:
            if getattr(self,'ducking',False):self.scan_project=None;self.future.cancel()
            else:self.abort.set()
    def poll(self):
        if self.future and self.future.done():
            fut,self.future=self.future,None
            try:
                if getattr(self,'ducking',False):
                    self.ducking=False
                    if self.scan_project is self.e.p:
                        from engine.project import edit
                        self.e.commit(edit(self.e.p,fut.result()));self.report.setText('Music gain keys applied')
                    return
                self.result=fut.result()
                if not self.result or self.e.p is not self.scan_project:self.report.setText('Cancelled or changed');return
                self.report.setText('{lufs} LUFS   /   {peak} dBTP   /   LRA {lra} LU'.format(**self.result))
            except Exception as exc:self.scan_project=None;self.report.setText(str(exc))
    def normalize(self):
        if self.future or self.scan_project is not self.e.p or not getattr(self,'result',None):return self.report.setText('Scan this mix first')
        gain=min(-16-self.result['lufs'],-1-self.result['peak'])
        self.e.volume('master',min(200,round(self.e.p['master']*10**(gain/20))))
