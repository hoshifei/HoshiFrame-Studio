"""Panels: title bars, maximize, collapse to the window edge, remembered layouts and proportional sizes."""
import base64,json
from widgets import *
from icons import tool,icon
from shiboken6 import isValid

class Title(QWidget):
    """Slim title bar. Qt still moves and docks the panel when it is dragged."""
    def __init__(self,manager,dock):
        super().__init__();self.manager=manager;self.dock=dock;self.setAttribute(Qt.WA_StyledBackground);self.setObjectName('paneltitle');self.setFixedHeight(25)
        self.name=QLabel(dock.windowTitle());self.name.setMinimumWidth(1);self.name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.fold=tool('collapse','Collapse to the window edge',lambda:manager.collapse(dock));self.big=tool('maximize','Maximize or restore   (double-click the title)',lambda:manager.maximize(dock))
        self.free=tool('float','Float in its own window, or dock again',lambda:dock.setFloating(not dock.isFloating()));self.off=tool('close','Close. Window → Panels opens it again.',dock.close)
        l=QHBoxLayout(self);l.setContentsMargins(9,0,4,0);l.setSpacing(0);l.addWidget(self.name,1)
        for b in (self.fold,self.big,self.free,self.off):b.setFixedSize(23,22);b.setIconSize(QSize(14,14));b.setFocusPolicy(Qt.NoFocus);l.addWidget(b)
    def minimumSizeHint(self):return QSize(96,25)
    sizeHint=minimumSizeHint
    def resizeEvent(self,e):super().resizeEvent(e);self.free.setVisible(self.width()>190)
    def mouseDoubleClickEvent(self,e):self.manager.maximize(self.dock);e.accept()

class Panels(QObject):
    def __init__(self,e,settings):
        super().__init__(e);self.e=e;self.settings=settings;self.big=None;self.before=None;self.share={};self.folded={};self.busy=False
        self.note=QTimer(self);self.note.setSingleShot(True);self.note.setInterval(150);self.note.timeout.connect(self.remember)
        self.settle=QTimer(self);self.settle.setSingleShot(True);self.settle.setInterval(0);self.settle.timeout.connect(self.scale)
        self.edge={}
        for side,area in (('left',Qt.LeftToolBarArea),('right',Qt.RightToolBarArea)):
            bar=QToolBar('Collapsed panels, '+side,e);bar.setObjectName('Collapsed '+side);bar.setMovable(False);bar.setToolButtonStyle(Qt.ToolButtonTextOnly);bar.toggleViewAction().setVisible(False);e.addToolBar(area,bar);bar.hide();self.edge[side]=bar
        for d in e.docks:
            d.setFeatures(QDockWidget.DockWidgetClosable|QDockWidget.DockWidgetMovable|QDockWidget.DockWidgetFloatable);d.setTitleBarWidget(Title(self,d));d.installEventFilter(self)
            d.visibilityChanged.connect(self.names);d.topLevelChanged.connect(self.names)
    def names(self,*_):
        """A tab already shows the name, so the title bar below does not repeat it."""
        if not isValid(self.e) or not self.e.alive:return
        for d in self.e.docks:
            t=d.titleBarWidget()
            if t is None:continue
            t.name.setText('' if self.e.tabifiedDockWidgets(d) and not d.isFloating() else d.windowTitle());t.fold.setVisible(not d.isFloating() and d is not self.e.seq)
    # Sizes ------------------------------------------------------------------
    def eventFilter(self,obj,ev):
        if ev.type()==QEvent.Resize and not self.busy:self.note.start()
        return False
    def begin(self):
        """A new workspace is being arranged. Nothing that was planned for the old one may touch it."""
        self.note.stop();self.settle.stop();self.share={};self.busy=True
    def done(self):
        self.e.layout().activate();self.busy=False;self.remember()
    def docked(self):return [d for d in self.e.docks if d.isVisible() and not d.isFloating() and not d.visibleRegion().isEmpty()]
    def remember(self):
        """Keep each panel's part of the window, so that a smaller window shrinks all of them together."""
        if self.busy or self.big or self.e.isMinimized():return
        w,h=max(1,self.e.width()),max(1,self.e.height());self.share={d.objectName():(d.width()/w,d.height()/h) for d in self.docked()}
    def resized(self):
        self.busy=True;self.e.nav.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if self.e.height()<820 else Qt.ToolButtonTextUnderIcon)
        self.note.stop();self.settle.start()
    def scale(self):
        e=self.e;e.layout().activate() # Give the docks the new window size first.
        if not self.big:
            docks=[d for d in self.docked() if d.objectName() in self.share]
            if not self.share:
                import workspace;workspace.sizes(e,e.page)
            elif docks:
                for axis,size in ((0,e.width()),(1,e.height())):e.resizeDocks(docks,[max(60,round(self.share[d.objectName()][axis]*size)) for d in docks],(Qt.Horizontal,Qt.Vertical)[axis])
                e.layout().activate()
        QTimer.singleShot(0,self,self.free)
    def free(self):
        self.busy=False
        if self.e.alive:import workspace;workspace.tidy(self.e) # Positions are final now.
    # Maximize ---------------------------------------------------------------
    def maximize(self,dock=None):
        """dock None is the program monitor. The same call restores the layout."""
        e=self.e
        if self.big:return self.restore()
        if dock is not None and dock.isFloating():return dock.showNormal() if dock.isMaximized() else dock.showMaximized()
        self.remember();self.before=(e.saveState(14),dict(self.share),e.nav.isVisible());self.big=dock or 'program';self.busy=True;e.setUpdatesEnabled(False)
        try:
            for d in e.docks:
                if d is not dock:d.hide()
            e.nav.hide()
            if dock is not None:e.centralWidget().hide();dock.show();dock.raise_()
        finally:e.setUpdatesEnabled(True)
        self.marks();QTimer.singleShot(0,self,self.free)
    def restore(self):
        if not self.big:return
        state,share,nav=self.before;self.big=self.before=None;self.busy=True;self.e.centralWidget().show();self.e.restoreState(state,14);self.e.nav.setVisible(nav);self.share=share;self.names();self.marks();self.settle.start()
    def marks(self):
        for d in self.e.docks:d.titleBarWidget().big.setIcon(icon('restore' if self.big is d else 'maximize'))
        b=getattr(self.e,'big_button',None)
        if b:b.setIcon(icon('restore' if self.big=='program' else 'maximize'))
    def open(self,dock):
        """Show a panel. One that has no place yet joins the tabs of a side instead of squeezing the others."""
        e=self.e
        if self.big and self.big is not dock:self.restore()
        for key,v in list(self.folded.items()):
            if dock.objectName() in v[2]:self.expand(key)
        if dock.isHidden() and not dock.isFloating() and dock is not e.seq:
            side=[d for d in (e.prop,*reversed(e.docks)) if d is not dock and d is not e.seq and d in self.docked()];e.tabifyDockWidget(side[0],dock) if side else e.addDockWidget(Qt.RightDockWidgetArea,dock)
        dock.show();dock.raise_();self.names();QTimer.singleShot(0,self,lambda:self.e.alive and __import__('workspace').tidy(self.e))
    def toggle(self,dock):dock.close() if not dock.isHidden() else self.open(dock)
    # Collapse ---------------------------------------------------------------
    def collapse(self,dock):
        """Fold a panel, with the tabs beside it, into a named button at the window edge."""
        e=self.e
        if self.big:self.restore()
        if dock.isFloating() or dock is e.seq:return
        group=[d for d in e.docks if d is dock or d in e.tabifiedDockWidgets(dock)];group=[d for d in group if not d.isHidden()];self.remember()
        side='right' if dock.mapTo(e,QPoint(dock.width()//2,0)).x()>e.width()/2 else 'left';wide=dock.width()/max(1,e.width());bar=self.edge[side]
        for d in group:d.hide()
        key=dock.objectName();act=bar.addAction(' · '.join(d.windowTitle() for d in group[:3])+(' …' if len(group)>3 else ''));act.setToolTip('Open '+', '.join(d.windowTitle() for d in group));button=bar.widgetForAction(act);self.folded[key]=(act,bar,[d.objectName() for d in group],wide)
        turn=Upright(act.text(),lambda:self.expand(key));turn.setToolTip(act.toolTip());bar.removeAction(act);act=bar.addWidget(turn);self.folded[key]=(act,bar,[d.objectName() for d in group],wide);bar.show()
    def expand(self,key):
        act,bar,names,wide=self.folded.pop(key);bar.removeAction(act);act.deleteLater();bar.setVisible(any(b is bar for _,b,*_ in self.folded.values()));docks=[d for d in self.e.docks if d.objectName() in names]
        for d in docks:d.show()
        first=next(d for d in docks if d.objectName()==key);first.raise_();self.e.resizeDocks([first],[round(wide*self.e.width())],Qt.Horizontal);self.names()
    def unfold(self):
        """Forget collapsed groups when a whole layout is loaded."""
        for act,bar,*_ in self.folded.values():bar.removeAction(act);act.deleteLater()
        self.folded={};[b.hide() for b in self.edge.values()]
    def sides(self):
        """Hide all side panels, or bring the collapsed ones back."""
        if self.folded:
            for key in list(self.folded):self.expand(key)
            return
        done=set()
        for d in self.docked():
            if d is not self.e.seq and d.objectName() not in done and not d.isHidden():done|={d.objectName()}|{t.objectName() for t in self.e.tabifiedDockWidgets(d)};self.collapse(d)
    # Remembered layouts -----------------------------------------------------
    def pack(self):
        if self.busy:self.scale();self.busy=False
        self.remember();return dict(state=base64.b64encode(bytes(self.e.saveState(14))).decode(),share=self.share,nav=not self.e.nav.isHidden())
    def unpack(self,v):
        e=self.e;self.unfold();self.busy=True
        if not e.restoreState(QByteArray(base64.b64decode(v['state'])),14):self.busy=False;return False
        for b in self.edge.values():b.hide()
        e.nav.setVisible(bool(v.get('nav')));self.share={k:tuple(s) for k,s in v['share'].items()};self.names();self.settle.start();return True
    def read(self,key):
        try:v=json.loads(self.settings.value(key,'{}'));return v if isinstance(v,dict) else {}
        except (TypeError,ValueError):return {}
    def keep(self,page):
        """Remember how the user left this workspace."""
        if not page or self.big or self.folded:return
        all_=self.read('pages017');all_[page]=self.pack();self.settings.setValue('pages017',json.dumps(all_))
    def recall(self,page):
        v=self.read('pages017').get(page)
        try:return bool(v) and self.unpack(v)
        except (KeyError,ValueError,TypeError):return False
    def forget(self,page=None):
        all_=self.read('pages017');all_={} if page is None else {k:v for k,v in all_.items() if k!=page};self.settings.setValue('pages017',json.dumps(all_))
    def layouts(self):return self.read('layouts017')
    def save_as(self,name):
        name=str(name).strip()[:40]
        if not name:raise ValueError('Give the layout a name.')
        if self.big:self.restore()
        self.settings.setValue('layouts017',json.dumps(self.layouts()|{name:self.pack()|dict(page=self.e.page)}))
    def load(self,name):
        v=self.layouts().get(name)
        if not v:raise ValueError('Saved layouts: '+(', '.join(self.layouts()) or 'none')+'.')
        if self.big:self.restore()
        if v.get('page')!=self.e.page:self.e.switch_page(v['page'])
        self.unpack(v)
    def drop(self,name):self.settings.setValue('layouts017',json.dumps({k:v for k,v in self.layouts().items() if k!=name}))

class Upright(QAbstractButton):
    """Name of a collapsed panel, written upwards."""
    def __init__(self,text,fn):
        super().__init__();self.setText(text);self.setAccessibleName('Open '+text);self.setCursor(Qt.PointingHandCursor);self.clicked.connect(lambda:fn())
    def sizeHint(self):return QSize(24,self.fontMetrics().horizontalAdvance(self.text())+22)
    minimumSizeHint=sizeHint
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.fillRect(self.rect().adjusted(1,2,-1,-2),QColor('#34364e' if self.underMouse() else '#232538'));p.setPen(QColor('#e6e6f2'));p.translate(0,self.height());p.rotate(-90);p.drawText(QRect(0,0,self.height(),self.width()),Qt.AlignCenter,self.text())
