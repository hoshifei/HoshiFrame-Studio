"""The picture monitor: exact drawing, zoom, pan, full screen, and a tool row that folds when it is narrow."""
from widgets import *
from icons import tool,icon

QUALITY=('Auto','Full','Half','Quarter','Eighth')
ZOOMS=('Fit','25 %','50 %','75 %','100 %','150 %','200 %')

class Screen(QLabel):
    """Shows one picture. zoom 0 fits it. Otherwise zoom is percent of project pixels on the physical screen."""
    changed=Signal()
    def __init__(self,text):
        super().__init__(text,alignment=Qt.AlignCenter)
        self.guides=False;self.stats=False;self.info='';self.zoom=0;self.pan=QPointF();self.grab_at=None
        self.frame=self.original=self.large=None;self.size_of=None;self.view=None;self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu);self.customContextMenuRequested.connect(self.menu)
    # Geometry ---------------------------------------------------------------
    def base(self):
        """Project size in pixels. The picture itself can be smaller during playback."""
        if self.size_of:return self.size_of()
        return (self.frame.width(),self.frame.height()) if self.frame else (16,9)
    def shown(self):
        """Picture rectangle in widget coordinates, on whole physical pixels."""
        w,h=self.base();ratio=self.devicePixelRatioF();W,H=max(1,self.width()*ratio),max(1,self.height()*ratio)
        k=self.zoom/100 if self.zoom else min(W/w,H/h);a=max(1,round(w*k));a-=not self.zoom and round(a*h/w)>H;b=max(1,round(a*h/w))
        if self.zoom:
            self.pan=QPointF(*(max(-m,min(m,v)) for v,m in ((self.pan.x(),max(0,(a-W)/2)),(self.pan.y(),max(0,(b-H)/2)))))
            x,y=round((W-a)/2+self.pan.x()),round((H-b)/2+self.pan.y())
        else:x,y=round((W-a)/2),round((H-b)/2)
        return QRectF(x/ratio,y/ratio,a/ratio,b/ratio)
    def need(self):
        """Width in physical pixels at which a picture is drawn one to one."""
        return max(1,round(self.shown().width()*self.devicePixelRatioF()))
    def percent(self):return round(100*self.need()/max(1,self.base()[0]))
    def set_zoom(self,value,at=None):
        """Keep the picture point below at in place."""
        value=0 if not value else max(5,min(800,int(value)));r=self.shown()
        if at is not None:
            u,v=(at.x()-r.x())/r.width(),(at.y()-r.y())/r.height();self.zoom=value;ratio=self.devicePixelRatioF()
            w,h=(n*value/100/ratio for n in self.base());self.pan=QPointF((at.x()-u*w-(self.width()-w)/2)*ratio,(at.y()-v*h-(self.height()-h)/2)*ratio)
        else:self.zoom=value;self.pan=QPointF()
        self.view=None;self.update();self.changed.emit()
    def wheelEvent(self,e):
        n=e.angleDelta()
        if e.modifiers()&Qt.ControlModifier and n.y():self.set_zoom((self.zoom or self.percent())*(1.15 if n.y()>0 else 1/1.15)+(1 if n.y()>0 else 0),e.position());e.accept()
        elif self.zoom:
            d=QPointF(n.y() if e.modifiers()&Qt.ShiftModifier else n.x(),0 if e.modifiers()&Qt.ShiftModifier else n.y());self.pan+=d;self.update();e.accept()
        else:e.ignore()
    def mousePressEvent(self,e):
        if e.button()==Qt.MiddleButton and self.zoom:self.grab_at=(e.position(),QPointF(self.pan));self.setCursor(Qt.ClosedHandCursor);e.accept()
        else:super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        if self.grab_at:self.pan=self.grab_at[1]+(e.position()-self.grab_at[0])*self.devicePixelRatioF();self.update()
        else:super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
        if self.grab_at and e.button()==Qt.MiddleButton:self.grab_at=None;self.unsetCursor()
        else:super().mouseReleaseEvent(e)
    # Picture ----------------------------------------------------------------
    def present(self,im):
        self.original=im;self.frame=pix(im);self.view=None;self.update()
        if self.large:self.large.present(im)
    def rescale(self):self.view=None;self.update()
    def resizeEvent(self,e):super().resizeEvent(e);self.view=None;self.changed.emit()
    def paintEvent(self,event):
        if not self.frame:return super().paintEvent(event)
        p=QPainter(self);p.fillRect(self.rect(),QColor('#08090e'));area=self.shown();ratio=self.devicePixelRatioF()
        size=QSize(round(area.width()*ratio),round(area.height()*ratio))
        if size.width()<=self.frame.width():
            # Reduce once with an area filter. A picture of the exact size is drawn untouched.
            if self.view is None or self.view.size()!=size:self.view=self.frame if self.frame.size()==size else self.frame.scaled(size,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
            p.drawPixmap(area,self.view,QRectF(self.view.rect()))
        else:
            p.setRenderHint(QPainter.SmoothPixmapTransform,self.percent()<300);p.drawPixmap(area,self.frame,QRectF(self.frame.rect()))
        self.overlay(p,area);p.end()
    def overlay(self,p,area):
        p.setClipRect(self.rect());art=getattr(self,'art_widget',None)
        if art and art.drag:
            p.save();w,h=area.width(),area.height();p.translate(area.topLeft());p.setPen(QPen(QColor('#b486ff'),2));pts=QPolygonF([QPointF(x*w/1000,y*h/1000) for x,y in art.drag])
            if art.mode=='Pen':p.drawPolyline(pts)
            elif art.mode in ('Bubble','Ellipse'):p.drawEllipse(QRectF(pts[0],pts[-1]).normalized())
            else:p.drawRect(QRectF(pts[0],pts[-1]).normalized())
            p.restore()
        if self.guides:
            p.setPen(QPen(QColor(242,237,255,160),1,Qt.DashLine))
            for k in (.8,.9):p.drawRect(area.adjusted(area.width()*(1-k)/2,area.height()*(1-k)/2,-area.width()*(1-k)/2,-area.height()*(1-k)/2))
            c=area.center();p.drawLine(QPointF(c.x()-8,c.y()),QPointF(c.x()+8,c.y()));p.drawLine(QPointF(c.x(),c.y()-8),QPointF(c.x(),c.y()+8))
        if getattr(self,'handles',None):p.save();self.handles.paint(p);p.restore()
        if self.stats and self.info:
            lines=self.info.split('\n');f=p.fontMetrics();w=max(f.horizontalAdvance(t) for t in lines)+16;h=f.height()*len(lines)+10
            p.fillRect(QRectF(6,6,w,h),QColor(10,11,18,190));p.setPen(QColor('#e6e6f2'));p.drawText(QRectF(14,11,w,h),Qt.AlignLeft,self.info)
    # Menu -------------------------------------------------------------------
    def menu(self,pos):
        m=QMenu(self)
        for text,state,fn in (('Safe margins',self.guides,self.safe),('Playback information',self.stats,self.information)):a=m.addAction(text,fn);a.setCheckable(True);a.setChecked(state)
        m.addSeparator();z=m.addMenu('Zoom')
        for text in ZOOMS:z.addAction(text,lambda t=text:self.set_zoom(0 if t=='Fit' else int(t.split()[0])))
        m.addAction('Full screen • Escape exits',self.full);m.addAction('Save displayed frame…',self.capture);m.exec(self.mapToGlobal(pos))
    def safe(self):self.guides=not self.guides;self.update();self.changed.emit()
    def information(self):self.stats=not self.stats;self.update();self.changed.emit()
    def full(self):
        if self.frame is None:return
        d=QDialog(self);l=QVBoxLayout(d);l.setContentsMargins(0,0,0,0);d.setStyleSheet('background:black')
        big=Screen('');big.size_of=self.base;big.guides,big.stats,big.info=self.guides,self.stats,self.info;big.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);l.addWidget(big)
        q=QShortcut(QKeySequence('Space'),d);q.activated.connect(self.playback)
        self.large=big;big.present(self.original);big.changed.connect(self.changed.emit);d.setWindowState(Qt.WindowFullScreen);self.full_dialog=d;QTimer.singleShot(0,self.changed.emit);d.exec()
        self.large=self.full_dialog=None;d.deleteLater();self.changed.emit()
    def capture(self):
        if self.frame is None:return
        name=QFileDialog.getSaveFileName(self,'New preview PNG','','PNG (*.png)')[0]
        if name:
            if not name.lower().endswith('.png'):name+='.png'
            if Path(name).exists():raise ValueError('Choose an unused file')
            if not self.frame.save(name):raise ValueError('Cannot save')

class Fold(QWidget):
    """One row that never forces a panel to stay wide. What does not fit moves into the menu at its end.
    items: (widget, rank, text). Higher ranks fold first, rank 0 always stays. None is a stretch."""
    def __init__(self,*items,height=28,gap=2):
        super().__init__();self.items=[i if i is None or isinstance(i,tuple) else (i,0,'') for i in items];self.gap=gap;self.folded=[]
        for i in self.items:
            if i:i[0].setParent(self)
        self.more=tool('more','More controls',self.menu);self.more.setParent(self);self.setFixedHeight(height);self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    def minimumSizeHint(self):return QSize(60,self.height())
    def sizeHint(self):return QSize(sum(self.wide(i[0])+self.gap for i in self.items if i),self.height())
    def wide(self,w):return max(w.minimumWidth(),min(w.maximumWidth(),max(w.sizeHint().width(),w.minimumSizeHint().width())))
    def resizeEvent(self,e):self.arrange()
    def arrange(self):
        room=self.width()-8;use=[i for i in self.items if i and not i[0].property('off')]
        total=lambda v,extra:sum(self.wide(i[0])+self.gap for i in v)+extra
        keep=list(use)
        for rank in sorted({i[1] for i in use if i[1]},reverse=True):
            if total(keep,0 if len(keep)==len(use) else 29)<=room:break
            keep=[i for i in keep if i[1]!=rank]
        self.folded=[i for i in use if i not in keep and i[2]];show=bool(self.folded);spare=max(0,room-total(keep,29 if show else 0));gaps=sum(i is None for i in self.items) or 1;x=4.
        for i in self.items:
            if i is None:x+=spare/gaps;continue
            w=i[0]
            if i not in keep:w.hide();continue
            n=self.wide(w);h=min(self.height()-2,max(w.minimumHeight(),min(w.maximumHeight(),w.sizeHint().height())));w.setGeometry(round(x),(self.height()-h)//2,n,h);w.show();x+=n+self.gap
        self.more.setVisible(show);self.more.move(self.width()-29,(self.height()-25)//2)
    def menu(self):
        m=QMenu(self)
        for w,_,text in self.folded:
            if isinstance(w,QComboBox):
                sub=m.addMenu(text)
                for n in range(w.count()):
                    a=sub.addAction(w.itemText(n),lambda n=n,w=w:(w.setCurrentIndex(n),w.activated.emit(n)));a.setCheckable(True);a.setChecked(n==w.currentIndex())
            elif isinstance(w,QAbstractButton):
                a=m.addAction(w.icon(),text,w.click)
                if w.isCheckable():a.setCheckable(True);a.setChecked(w.isChecked())
        self.shown_menu=m;m.exec(self.more.mapToGlobal(QPoint(0,self.more.height())))
