"""Scopes panel. It measures what the monitor shows and never changes the picture."""
import time
import json
from widgets import *
from icons import tool
from monitor import Fold
from engine import scopes

LAYOUTS={'All four':scopes.KINDS,'Waveform and vectorscope':('Waveform','Vectorscope'),'Parade and vectorscope':('Parade','Vectorscope'),'Histogram and waveform':('Histogram','Waveform')}|{k:(k,) for k in scopes.KINDS}
class Trace(QWidget):
    def __init__(self,panel,kind):
        super().__init__();self.panel=panel;self.kind=kind;self.image=None;self.setMinimumSize(60,50);self.setMouseTracking(True);self.setAccessibleName(kind);self.setToolTip(f'<b>{kind}</b><br>{scopes.ABOUT[kind]}<br><i>This measures the picture. It is not an effect.</i>')
    def area(self):
        r=QRectF(self.rect()).adjusted(30 if self.kind!='Vectorscope' else 4,18,-5,-15 if self.kind=='Histogram' else -5)
        if self.kind=='Vectorscope':n=min(r.width(),r.height());r=QRectF(r.center().x()-n/2,r.center().y()-n/2,n,n)
        return r
    def set(self,array):
        k=next((k for k in (4,2) if self.area().height()*self.devicePixelRatioF()*k<=300),1) # Small scopes keep the brightest point of each block, so thin traces stay visible.
        if k>1:n=array.shape[0]//k;array=array.reshape(n,k,n,k,3).max((1,3))
        h,w=array.shape[:2];self.image=QImage(array.tobytes(),w,h,3*w,QImage.Format_RGB888).copy();self.update()
    def paintEvent(self,_):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#0b0c12'));r=self.area();p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        if self.image and r.width()>4 and r.height()>4:p.drawImage(r,self.image)
        f=p.font();f.setPixelSize(11);p.setFont(f);p.setPen(QColor('#d9d7ee'));p.drawText(QRectF(6,1,self.width()-10,16),Qt.AlignVCenter,self.kind+('   frozen' if self.panel.freeze.isChecked() else ''))
        if self.panel.lines.isChecked():self.scale(p,r)
    def scale(self,p,r):
        faint=QColor(150,150,190,70);text=QColor('#9c9bb6')
        if self.kind=='Vectorscope':
            z=self.panel.zoomed();p.setPen(faint);c=r.center();p.drawLine(QPointF(r.left(),c.y()),QPointF(r.right(),c.y()));p.drawLine(QPointF(c.x(),r.top()),QPointF(c.x(),r.bottom()));p.save();p.setClipRect(r)
            for part in (.25,.5,.75,1):n=r.width()/2*part*z;p.drawEllipse(c,n,n)
            for name,rgb in scopes.TARGETS.items():
                x,y=scopes.point(rgb,z);q=QPointF(r.x()+x*r.width(),r.y()+y*r.height())
                if r.contains(q):p.setPen(QPen(QColor(*[min(255,v+64) for v in rgb]),1.2));p.drawRect(QRectF(q.x()-5,q.y()-5,10,10));p.setPen(text);p.drawText(q+QPointF(8,4),name)
            a=math.radians(scopes.SKIN);p.setPen(QPen(QColor('#ffc49a'),1.4,Qt.DashLine));end=c+QPointF(math.cos(a),-math.sin(a))*r.width()/2*.95;p.drawLine(c,end);p.setPen(QColor('#ffc49a'));p.drawText(end+QPointF(-26,-4),'Skin');p.restore();return
        for i in range(5):
            if self.kind=='Histogram':
                x=r.left()+r.width()*i/4;p.setPen(faint);p.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom()));p.setPen(text);p.drawText(QRectF(min(max(0,x-20),self.width()-40),r.bottom()+1,40,14),Qt.AlignCenter,str(round(i*63.75)))
            else:
                y=r.bottom()-r.height()*i/4;p.setPen(faint);p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y));p.setPen(text);p.drawText(QRectF(0,y-7,26,14),Qt.AlignRight|Qt.AlignVCenter,str(i*25))
        if self.kind=='Parade':
            for i in (1,2):x=r.left()+r.width()*i/3;p.setPen(faint);p.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom()))
    def mouseMoveEvent(self,e):
        """The exact value below the mouse."""
        r=self.area();q=e.position()
        if not r.contains(q):return self.panel.read.setText('')
        u,v=(q.x()-r.x())/r.width(),1-(q.y()-r.y())/r.height()
        if self.kind=='Histogram':t=f'Value {round(u*255)} of 255'
        elif self.kind=='Vectorscope':
            x,y=(u-.5)*2/self.panel.zoomed(),(v-.5)*2/self.panel.zoomed();t=f'Hue {round(math.degrees(math.atan2(y,x))%360)}°, saturation {round(math.hypot(x,y)*100)} %'
        else:t=f'{round(v*100)} % ({round(v*255)} of 255)'
        self.panel.read.setText(t)
    def leaveEvent(self,_):self.panel.read.setText('')
    def mouseDoubleClickEvent(self,_):self.panel.focus(self.kind)

class Scopes(QWidget):
    def __init__(self,e,settings):
        super().__init__();self.e=e;self.settings=settings;self.pictures={False:None,True:None};self.fresh=False;self.back='All four';self.last=0.;self.cost=0.;self.setMinimumSize(150,60)
        self.which=QComboBox();self.which.addItems(LAYOUTS);self.which.setToolTip('Scopes to show. Double-click a scope to see it alone.');self.which.currentTextChanged.connect(self.build)
        self.origin=QComboBox();self.origin.addItems(['Program','Source']);self.origin.setToolTip('Measure the sequence, or the clip in the source monitor');self.origin.currentIndexChanged.connect(self.touch)
        self.freeze=tool('pause','Freeze the scopes to compare',self.touch,False);self.lines=tool('safe','Scale, grid and skin tone line',lambda:(self.keep(),self.update_all()),True)
        self.color=tool('filters','Waveform: brightness, or red, green and blue together',self.touch,False);self.zoom=QComboBox();self.zoom.addItems(['1×','2×','4×']);self.zoom.setToolTip('Vectorscope zoom for weak colors');self.zoom.currentIndexChanged.connect(self.touch)
        self.gain=QSlider(Qt.Horizontal);self.gain.setRange(20,400);self.gain.setValue(100);self.gain.setFixedWidth(74);self.gain.setToolTip('Trace brightness');self.gain.setAccessibleName('Trace brightness');self.gain.valueChanged.connect(self.touch)
        self.read=QLabel();self.read.setObjectName('muted');self.read.setFixedHeight(16);self.read.setMinimumWidth(1)
        bar=Fold((self.which,0,''),(self.origin,3,'Measure'),(self.freeze,1,'Freeze'),(self.lines,4,'Scale and grid'),(self.color,5,'Color waveform'),(self.zoom,5,'Vectorscope zoom'),(self.gain,2,''))
        self.traces={k:Trace(self,k) for k in scopes.KINDS};self.box=QWidget();self.grid=QGridLayout(self.box);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(3)
        l=QVBoxLayout(self);l.setContentsMargins(3,2,3,2);l.setSpacing(2);l.addWidget(bar);l.addWidget(self.box,1);l.addWidget(self.read)
        try:saved=json.loads(settings.value('scopes017','{}'));saved=saved if isinstance(saved,dict) else {}
        except (TypeError,ValueError):saved={}
        self.which.setCurrentText(saved.get('which','All four'));self.lines.setChecked(saved.get('lines',True) is True);self.build()
        self.timer=QTimer(self);self.timer.setInterval(60);self.timer.timeout.connect(self.work);self.timer.start()
    def keep(self):self.settings.setValue('scopes017',json.dumps(dict(which=self.which.currentText(),lines=self.lines.isChecked())))
    def zoomed(self):return 2**max(0,self.zoom.currentIndex())
    def shown(self):return LAYOUTS[self.which.currentText()]
    def focus(self,kind):
        if self.shown()==(kind,):self.which.setCurrentText(self.back)
        else:self.back=self.which.currentText();self.which.setCurrentText(kind)
    def build(self,*_):
        for t in self.traces.values():self.grid.removeWidget(t);t.setParent(self.box);t.hide()
        self.keep();self.place()
    def place(self):
        """Side by side or below each other, whichever gives larger scopes."""
        kinds=self.shown();n=len(kinds);w,h=max(1,self.box.width()),max(1,self.box.height());columns=1 if n==1 else max((c for c in ((1,2) if n==2 else (1,2,4))),key=lambda c:min(w/c,1.4*h/-(-n//c)));self.columns=columns
        for t in self.traces.values():self.grid.removeWidget(t)
        for i in range(4):self.grid.setRowStretch(i,int(i<-(-n//columns)));self.grid.setColumnStretch(i,int(i<columns))
        for i,k in enumerate(kinds):self.grid.addWidget(self.traces[k],i//columns,i%columns);self.traces[k].show()
        self.touch()
    def resizeEvent(self,e):super().resizeEvent(e);QTimer.singleShot(0,self,self.place)
    def update_all(self):[t.update() for t in self.traces.values()]
    def feed(self,image,source=False):
        """A new picture of a monitor. Work happens only while the panel is on screen."""
        self.pictures[source]=image
        if source==bool(self.origin.currentIndex()):self.fresh=True
    def touch(self,*_):self.fresh=True;self.update_all()
    def work(self):
        if not self.fresh or self.freeze.isChecked() or not self.isVisible() or self.visibleRegion().isEmpty():return
        if self.e.play.running and time.perf_counter()-self.last<.1:return
        self.last=time.perf_counter();self.fresh=False;image=self.pictures[bool(self.origin.currentIndex())];t=time.perf_counter()
        if image is None:
            for k in self.shown():self.traces[k].image=None;self.traces[k].update()
            return
        # Playback needs smooth pictures more than fine traces.
        a=scopes.sample(image,40000 if self.e.play.running or self.e.sp.running else 160000)
        for k in self.shown():self.traces[k].set(scopes.draw(k,a,self.gain.value()/100,self.zoomed(),self.color.isChecked()))
        self.cost=time.perf_counter()-t
