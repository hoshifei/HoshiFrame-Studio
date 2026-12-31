"""Workspaces. Every layout is built from a description, so switching never depends on earlier sizes."""
from widgets import *
from icons import tool,icon

class Meters(QWidget):
    def __init__(self):
        super().__init__()
        self.levels=(0,0);self.over=[False,False]
        self.setFixedWidth(54);self.setMinimumHeight(60)
        self.setToolTip('Program level in dBFS during playback.\nA red light at the top stays on when the sound was too loud and distorts. Click to reset it.')
    def set(self,l,r):
        if (l,r)==self.levels:return
        self.levels=l,r;self.over=[self.over[0] or l>=1,self.over[1] or r>=1]
        self.update()
    def mousePressEvent(self,_):self.over=[False,False];self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        h=max(10,self.height()-34)
        gradient=QLinearGradient(0,h,0,0)
        for pos,color in [(0,'#148773'),(.72,'#55e6aa'),(.88,'#f5df54'),(1,'#fd6271')]:gradient.setColorAt(pos,QColor(color))
        for i,value in enumerate(self.levels):
            x=6+i*14
            p.fillRect(x,10,10,h,QColor('#0c0d14'))
            db=20*math.log10(max(.001,value))
            level=round(h*min(1,max(0,1+db/60)))
            p.fillRect(x,10+h-level,10,level,gradient)
            p.fillRect(x,2,10,4,QColor('#ff4254' if self.over[i] else '#33313f'))
            p.setPen(QColor('#a8a7c0'));p.drawText(x+1,h+26,'LR'[i])
        step=12 if h>90 else 20 if h>50 else 60
        for n in range(0,61,step):p.drawText(35,14+round(h*n/60),str(-n))

class ToolRow(QWidget):
    """Toolbar that wraps when narrow instead of pushing controls out of the window."""
    def __init__(self,*items,gap=2):
        super().__init__()
        self.items=items;self.gap=gap;self.off=set() # Items that do not fit the situation.
        for w in items:
            if w is not None:w.setParent(self)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed);self.setFixedHeight(30)
    def minimumSizeHint(self):return QSize(160,30)
    sizeHint=minimumSizeHint
    def size_of(self,w):
        size=w.sizeHint().expandedTo(w.minimumSizeHint())
        return size.boundedTo(w.maximumSize()).expandedTo(w.minimumSize())
    def resizeEvent(self,e):self.arrange()
    def label(self,buttons,on):
        """Names beside the icons, for people who are new to the tools."""
        for b in buttons:b.setText(b.help[3] if on else '');b.setMinimumWidth(0);b.setMaximumWidth(16777215);b.setFixedWidth(b.fontMetrics().horizontalAdvance(b.help[3])+34 if on else 27)
        self.arrange()
    def arrange(self):
        limit=max(1,self.width()-4);rows=[[]];x=0
        for w in self.items:
            if w in self.off or isinstance(w,QLabel) and not w.text():w.hide();continue # Empty text must not take a row of its own.
            n=8 if w is None else self.size_of(w).width()
            if w is not None and x and x+n>limit:rows.append([]);x=0
            rows[-1].append((w,x+2,n));x+=n+self.gap
        for j,row in enumerate(rows):
            for w,x,n in row:
                if w is None:continue
                h=min(26,self.size_of(w).height())
                w.setGeometry(x,j*28+2+(26-h)//2,n,h);w.show()
        if self.height()!=28*len(rows)+2:self.setFixedHeight(28*len(rows)+2)

TOOLS=[ # icon and mode, name, command in the shortcut editor, what it does, short label
('select','Select','Select tool','Click, drag or draw a box to select and move clips.','Select'),('forward','Track select forward','Track select forward','Selects this clip and all later clips on the track.','Forward'),('backward','Track select backward','Track select backward','Selects this clip and all earlier clips on the track.','Backward'),
('razor','Razor','Razor tool','Click a clip to cut it there. Shift cuts all tracks.','Razor'),('ripple_trim','Ripple trim','Ripple trim tool','Drag an edge to trim. Later clips move along, so no gap stays.','Ripple'),('roll','Rolling edit','Rolling edit tool','Drag a cut to move it. The total length stays the same.','Roll'),
('slip','Slip','Slip tool','Drag inside a clip to show another part of its source.','Slip'),('slide','Slide','Slide tool','Drag a clip between its neighbors, which adapt.','Slide'),('rate','Rate stretch','Rate stretch tool','Drag an edge to change the speed to fit the new length.','Rate'),
('hand','Hand','Hand tool','Drag to scroll the timeline.','Hand'),('zoom','Zoom','Zoom tool','Click to zoom in, with Shift to zoom out.','Zoom')]

class Area(QWidget):
    def __init__(self,e,*rows):
        super().__init__();self.e=e;l=QVBoxLayout(self)
        for w in rows:l.addWidget(w)
    def resizeEvent(self,ev):super().resizeEvent(ev);self.e.fit_record_bar()

def timeline_layout(e):
    e.buttons={};e.group=set();e.waves=e.thumbs=True
    from bindings import explain,PLAIN
    e.helped=[]
    def make(name,title,command,about,fn,checked=None,short=None):return explain(e,tool(name,title,fn,checked),title,command,about,short)
    for mode,title,command,about,short in TOOLS:e.buttons[mode]=make(mode,title,PLAIN+command,about,lambda m=mode:e.choose(m),False,short)
    e.stereo=Meters()
    e.play.stereo.connect(e.stereo.set)
    e.entry=QLineEdit();e.entry.setFixedWidth(98);e.entry.setObjectName('time');e.entry.setAlignment(Qt.AlignCenter)
    e.entry.setToolTip('Playhead. Type HH:MM:SS:FF or a frame number, then press Enter')
    e.entry.returnPressed.connect(e.go_time)
    e.snap_button=make('snap','Snapping',PLAIN+'Snapping','Dragged edges jump to clips, markers and the playhead. Hold Ctrl to pause it.',lambda:e.mode(e.razor,True),True,'Snap')
    e.magnet_button=make('magnet','Magnetic editing',PLAIN+'Magnetic editing','Deleting and trimming close the gap by themselves.',e.toggle_magnet,e.magnetic,'Close gaps')
    e.ranges=QLabel();e.ranges.setFixedWidth(110);e.ranges.setToolTip('In and out range   (I and O)');e.ranges.setObjectName('muted')
    import editing
    e.video_target=QComboBox();e.audio_target=QComboBox()
    for target in (e.video_target,e.audio_target):target.setFixedWidth(58);target.setToolTip('Target track for insert, overwrite, lift and extract')
    def toggle(k):
        setattr(e,k,not getattr(e,k));e.timeline.update()
    t=e.timeline;record=e.record_button=make('mic','Recording bar','Sound / Recording bar','Shows or hides the row for recording your voice. The microphone stays off until you press Record.',lambda:e.show_record_bar(e.record_button.isChecked()),True)
    e.toolrow=ToolRow(e.entry,None,*e.buttons.values(),None,
        make('text','Text',PLAIN+'Text tool','Opens the canvas to write a title directly on the picture.',lambda:e.commands[PLAIN+'Text tool'].trigger()),None,
        make('razor_all','Split at playhead','Clip / Split','Cuts the selected clips, or all clips below the playhead.',lambda:e.split(),None,'Split'),make('trash','Delete',PLAIN+'Delete','Removes the selection and leaves a gap.',lambda:e.delete()),
        make('ripple_delete','Ripple delete','Clip / Ripple delete','Removes the clip and closes the gap.',lambda:e.op('ripple')),None,
        e.snap_button,e.magnet_button,make('link','Linked selection','Sequence / Link or unlink','Links or unlinks the picture and sound of a clip.',e.link,None,'Link'),make('marker','Add marker','Markers / Add marker','Marks the frame at the playhead.',e.marker,None,'Marker'),
        make('wave','Waveforms',None,'Shows the sound inside audio clips.',lambda:toggle('waves'),True),make('image','Thumbnails',None,'Shows pictures inside video clips.',lambda:toggle('thumbs'),True),None,
        e.video_target,e.audio_target,record,
        make('insert','Insert',PLAIN+'Insert source','Puts the marked source at the playhead and pushes later clips.',lambda:editing.change(e,'insert')),
        make('overwrite','Overwrite',PLAIN+'Overwrite with source','Puts the marked source at the playhead over what is there.',lambda:editing.change(e,'overwrite')),None,e.ranges)
    e.show_labels=lambda on:(e.toolrow.label(e.helped,on))
    e.tabs=QTabBar();e.tabs.setExpanding(False);e.tabs.setMovable(False)
    e.tabs.currentChanged.connect(e.switch_sequence)
    view=box(t,t.vbar);view.layout().setContentsMargins(0,0,0,0);view.layout().setSpacing(0)
    t.slider.setFixedWidth(100);t.tall.setFixedWidth(64)
    foot=box(tool('fit','Fit sequence   (\\)',t.fit),tool('minus','Zoom out   (-)',lambda:e.zoom(.75)),t.slider,tool('plus','Zoom in   (+)',lambda:e.zoom(1.4)),tool('fit_clip','Zoom to selection   (Shift+F)',lambda:t.fit(True)),t.bar,tool('rows','Show or hide keyframe lanes   (Shift+K)',t.show_keys),t.tall)
    foot.layout().setContentsMargins(2,2,2,2);foot.layout().setSpacing(3);foot.setFixedHeight(29)
    e.foot=foot
    from record_bar import RecordBar
    e.record_bar=RecordBar(e)
    middle=e.timeline_area=Area(e,e.tabs,e.toolrow,e.record_bar,view,foot)
    # Only the track view stretches. Its own scrollbars reach everything, so nothing else has to give way.
    middle.layout().setContentsMargins(0,0,0,0);middle.layout().setSpacing(0);middle.layout().setStretch(3,1)
    w=box(middle,e.stereo);w.layout().setContentsMargins(2,2,2,2);w.layout().setSpacing(2)
    return w

PRIMARY=['Essential','Professional','AI Director']
PAGES=['Editing','Motion','VFX','Color','Sound','Voice-over','Canvas','Creative Coding','Lab','Captions','Assembly','Effects','Scopes','Vertical','AI Editing','All Panels']
# left and right are stacked groups of tabbed docks. bottom sits beside the timeline.
SMALL=1450 # Narrower windows use the 'small' part of a layout.
LAYOUTS={
'Essential':dict(left=['bin library assets_dock texts subs'],right=['prop'],seq=.42,lw=.27,rw=.22),
'Professional':dict(left=['sourceDock'],right=['prop color_dock scopes_dock sound_dock'],bottom=['bin library assets_dock'],seq=.46,lw=.36,rw=.23,bw=.22),
'AI Director':dict(left=['director agents_dock insights bin library assets_dock'],right=['prop'],seq=.44,lw=.26,rw=.2,small=dict(left=['director agents_dock insights bin library assets_dock prop'],right=[],lw=.29)),
'Editing':dict(left=['sourceDock','bin'],right=['prop'],seq=.42,lw=.26,rw=.22),
'Motion':dict(left=['studio_dock assets_dock'],right=['art_dock motion_dock'],seq=.36,lw=.3,rw=.24),
'VFX':dict(left=['library'],right=['prop'],tab='FX',seq=.38,lw=.24,rw=.26),
'Color':dict(left=['scopes_dock prop'],right=['color_dock'],tab='Color',seq=.3,lw=.31,rw=.29),
'Sound':dict(right=['sound_dock'],seq=.5,rw=.4,row=72),
'Voice-over':dict(left=['voice_dock'],seq=.33,lw=.4),
'Canvas':dict(right=['art_dock'],seq=.28,rw=.27),
'Creative Coding':dict(left=['code3d_dock assets_dock'],right=['view3d_dock','scene3d_dock'],seq=.26,lw=.31,rw=.42,rh=.52),
'Lab':dict(left=['sound_dock'],right=['lab_dock'],seq=.34,lw=.32,rw=.25),
'Captions':dict(right=['subs'],seq=.42,rw=.3),
'Assembly':dict(left=['sourceDock','bin'],seq=.5,lw=.28),
'Effects':dict(left=['library'],right=['prop'],tab='FX',seq=.38,lw=.24,rw=.3),
'Audio':dict(right=['prop'],tab='Audio',seq=.5,rw=.3),
'Scopes':dict(right=['scopes_dock prop'],seq=.32,rw=.42),
'Vertical':dict(right=['prop'],seq=.32,rw=.26),
'AI Editing':dict(left=['insights'],right=['prop'],seq=.42,lw=.26,rw=.22),
'All Panels':dict(left=['bin library assets_dock texts insights sourceDock motion_dock studio_dock'],right=['prop color_dock scopes_dock sound_dock voice_dock art_dock lab_dock subs director agents_dock exports_dock code3d_dock view3d_dock scene3d_dock'],seq=.4,lw=.28,rw=.28),
}
NAV=[('Media','media','bin','All media'),('Audio','music','bin','Audio'),('Text','text','texts',None),('Captions','captions','subs',None),
     ('Effects','star','library','Effects'),('Transitions','transition','library','Transitions'),('Filters','filters','library','Filters'),('Assets','folder','assets_dock',None)]

def navigation(e):
    """Category strip of the Essential workspace."""
    bar=QToolBar('Categories',e);bar.setObjectName('Categories');bar.setMovable(False);bar.setFloatable(False)
    bar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon);bar.setIconSize(QSize(20,20))
    bar.toggleViewAction().setVisible(False)
    group=QActionGroup(e);e.nav_actions={}
    for name,glyph,dock,mode in NAV:
        act=bar.addAction(icon(glyph),name);act.setCheckable(True);group.addAction(act);e.nav_actions[name]=act
        act.setToolTip('Show '+name.lower())
        act.triggered.connect(lambda _=False,n=name:browse(e,n))
    e.addToolBar(Qt.TopToolBarArea,bar);bar.hide()
    return bar

def browse(e,name):
    """Show one category in the left panel."""
    _,_,target,mode=next(v for v in NAV if v[0]==name)
    if mode and target=='bin':e.media_browser.category(mode)
    if mode and target=='library':e.effects_browser.category(mode)
    dock=getattr(e,target)
    if e.page=='Essential':
        dock.show()
        for other in ('bin','library','assets_dock','texts','subs'):
            if other!=target:getattr(e,other).hide()
    else:dock.show()
    dock.raise_()
    e.nav_actions[name].setChecked(True)

def preset(e,name,fresh=False):
    """Open a workspace as the user left it. fresh ignores what was remembered."""
    if name not in LAYOUTS:return
    panels=getattr(e,'panels',None);ready=panels and getattr(e,'restored',False)
    if ready:
        panels.restore()
        if not fresh:panels.keep(e.page)
        panels.unfold();panels.begin()
    e.setUpdatesEnabled(False)
    try:
        arrange(e,name)
        # Dock sizes are only final once Qt has laid the new arrangement out.
        QTimer.singleShot(0,e,lambda:e.alive and e.page==name and ((ready and not fresh and panels.recall(name)) or (sizes(e,name),panels and panels.done()),tidy(e)))
    finally:e.setUpdatesEnabled(True)
    e.update()

def layout(e,name):
    """The description for this window. Small windows group optional panels as tabs."""
    spec=LAYOUTS[name];return spec|spec.get('small',{}) if e.width()<SMALL else spec

def arrange(e,name):
    spec=layout(e,name);e.page=name
    e.program.setCursor(Qt.ArrowCursor)
    if e.canvas.mode!='Select':e.canvas.choose('Select')
    for d in e.docks:
        if d.isFloating():d.setFloating(False)
        e.removeDockWidget(d)
    for corner,area in ((Qt.BottomLeftCorner,Qt.BottomDockWidgetArea),(Qt.BottomRightCorner,Qt.BottomDockWidgetArea),(Qt.TopLeftCorner,Qt.LeftDockWidgetArea),(Qt.TopRightCorner,Qt.RightDockWidgetArea)):e.setCorner(corner,area)
    shown=[];stacks=[]
    def place(groups,area):
        previous=None
        for names in groups:
            docks=[getattr(e,n) for n in names.split()]
            if previous:e.splitDockWidget(previous,docks[0],Qt.Vertical)
            else:e.addDockWidget(area,docks[0])
            previous=docks[0];shown.extend(docks);stacks.append(docks)
        return previous
    place(spec.get('left',[]),Qt.LeftDockWidgetArea)
    place(spec.get('right',[]),Qt.RightDockWidgetArea)
    beside=place(spec.get('bottom',[]),Qt.BottomDockWidgetArea)
    if beside:e.splitDockWidget(beside,e.seq,Qt.Horizontal)
    else:e.addDockWidget(Qt.BottomDockWidgetArea,e.seq)
    # Qt adds a split next to a tabbed dock as another tab, which would hide the timeline. So tabs come last.
    for docks in stacks:
        for d in docks[1:]:e.tabifyDockWidget(docks[0],d)
    for d in e.docks:
        if d not in shown and d is not e.seq:e.addDockWidget(Qt.RightDockWidgetArea,d);d.hide()
    for d in (*shown,e.seq):d.show()
    for names in (*spec.get('left',[]),*spec.get('right',[]),*spec.get('bottom',[])):getattr(e,names.split()[0]).raise_()
    e.nav.setVisible(name=='Essential')
    if name=='Essential':browse(e,'Media')
    e.inspect.show_page(spec.get('tab','Video'))
    want=spec.get('row')
    if want and e.timeline.row<want:e.normal_row=e.timeline.row;e.timeline.set_height(want)
    elif not want and getattr(e,'normal_row',None):e.timeline.set_height(e.normal_row);e.normal_row=None
    if hasattr(e,'workspace'):mark(e)
    sizes(e,name)

def tidy(e):
    """Qt can leave the tab bar of a previous arrangement behind. Hide any that no longer has docks."""
    e.layout().activate()
    live=[{d.windowTitle()}|{o.windowTitle() for o in e.tabifiedDockWidgets(d)} for d in e.docks if d.isVisible() or e.tabifiedDockWidgets(d)]
    found={}
    for bar in e.findChildren(QTabBar,options=Qt.FindDirectChildrenOnly):
        bar.setDrawBase(False);bar.setElideMode(Qt.ElideNone);bar.setUsesScrollButtons(True)
        titles={bar.tabText(i) for i in range(bar.count())}
        if len(titles)<2 or not any(titles<=group for group in live):bar.hide();continue
        # The same panels can be tabs on another side now. Then only the bar that touches them is real.
        docks=[d.geometry() for d in e.docks if d.windowTitle() in titles];found.setdefault(frozenset(titles),[]).append((min(abs(bar.geometry().bottom()-g.top())+abs(bar.x()-g.x())+abs(bar.width()-g.width()) for g in docks),id(bar),bar))
    for bars in found.values():
        for _,_,bar in sorted(bars)[1:]:bar.hide()

def sizes(e,name):
    spec=layout(e,name);w,h=e.width(),e.height()
    first=lambda side:getattr(e,spec[side][0].split()[0])
    for side,key in (('left','lw'),('right','rw')):
        if spec.get(side):
            dock=first(side)
            if name=='Essential' and side=='left':dock=next((getattr(e,n) for n in ('bin','library','assets_dock','texts','subs') if getattr(e,n).isVisible()),dock)
            e.resizeDocks([dock],[round(w*spec[key])],Qt.Horizontal)
    e.resizeDocks([e.seq],[round(h*spec['seq'])],Qt.Vertical)
    if spec.get('rh'):room=h*(1-spec['seq']);e.resizeDocks([first('right'),getattr(e,spec['right'][1].split()[0])],[round(room*spec['rh']),round(room*(1-spec['rh']))],Qt.Vertical)
    if spec.get('bottom'):e.resizeDocks([first('bottom'),e.seq],[round(w*spec['bw']),round(w*(1-spec['bw']))],Qt.Horizontal)

def mark(e):
    for name,b in e.page_buttons.items():b.setChecked(name==e.page)
    e.workspace.setCurrentIndex(e.workspace.findText(e.page))

def compact(e):
    """In a narrow window the workspace buttons move into the list, so the menus stay reachable."""
    if not hasattr(e,'corner'):return
    bar=e.menuBar();menus=sum(bar.actionGeometry(a).width() or bar.fontMetrics().horizontalAdvance(a.text())+20 for a in bar.actions());small=e.width()<menus+e.corner_wide+10
    if small!=e.pages_box.isHidden() or e.corner.width()<60:
        e.pages_box.setVisible(not small);have=e.workspace.findText(PRIMARY[0])>=0
        if small and not have:e.workspace.insertItems(0,PRIMARY)
        elif not small and have:[e.workspace.removeItem(e.workspace.findText(n)) for n in PRIMARY]
        e.workspace.setCurrentIndex(e.workspace.findText(e.page));e.corner.setFixedSize(e.corner_wide-(e.pages_box.sizeHint().width()+5 if small else 0),e.corner.height());bar.setCornerWidget(e.corner,Qt.TopRightCorner);e.corner.show()

def activate(e,m):
    for k,b in e.buttons.items():b.setChecked(k==m)
    e.tool_cursor()

def configure_pages(e,settings,menu):
    """Three primary workspaces plus a customizable list of specialized ones."""
    def switch(name):
        preset(e,name);settings.setValue('workspace014',name)
    e.switch_page=switch
    e.page_buttons={}
    for name in PRIMARY:
        b=btn(name,lambda n=name:switch(n),'segment');b.setCheckable(True);b.setToolTip(name+' workspace')
        e.page_buttons[name]=b
    e.workspace.setPlaceholderText('Advanced')
    e.workspace.setToolTip('Specialized workspaces')
    e.workspace.activated.connect(lambda _:switch(e.workspace.currentText()))
    def populate():
        e.workspace.clear()
        keys=settings.value('pages013',PAGES,type=list)
        if 'Creative Coding' not in keys and not settings.value('pages018',False,type=bool):keys=[*keys,'Creative Coding'] # New since this list was saved.
        if 'Voice-over' not in keys and not settings.value('pages0191',False,type=bool):keys=[*keys,'Voice-over']
        e.workspace.addItems([k for k in keys if k in PAGES] or PAGES)
        e.workspace.setCurrentIndex(-1)
    def customize():
        dialog=QDialog(e);dialog.setWindowTitle('Advanced workspaces')
        l=QVBoxLayout(dialog)
        l.addWidget(QLabel('Drag to reorder. Uncheck to hide from the Advanced list.'))
        choices=QListWidget()
        choices.setDragDropMode(QAbstractItemView.InternalMove)
        choices.setMinimumHeight(360)
        l.addWidget(choices)
        active=[e.workspace.itemText(i) for i in range(e.workspace.count())]
        for page in active+[n for n in PAGES if n not in active]:
            it=QListWidgetItem(page,choices)
            it.setCheckState(Qt.Checked if page in active else Qt.Unchecked)
        l.addWidget(btn('Apply',dialog.accept,'primary'))
        if dialog.exec():
            keys=[choices.item(i).text() for i in range(choices.count()) if choices.item(i).checkState()==Qt.Checked]
            settings.setValue('pages013',keys or PAGES);settings.setValue('pages018',True);settings.setValue('pages0191',True);populate();mark(e)
    for page in PRIMARY:menu.addAction(page+' workspace',lambda checked=False,n=page:switch(n))
    sub=menu.addMenu('Advanced workspaces')
    for page in PAGES:sub.addAction(page,lambda checked=False,n=page:switch(n))
    menu.addAction('Customize advanced workspaces…',customize)
    menu.addSeparator()
    populate()
