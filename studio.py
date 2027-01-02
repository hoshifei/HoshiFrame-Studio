import json,os
import sys,time,threading
if __name__=='__main__':sys.modules['studio']=sys.modules['__main__'] # Other modules must find this one, not load a second copy.
from concurrent.futures import ThreadPoolExecutor
from widgets import *
import workspace
import editing,bindings
from icons import icon,tool,cursor
from projects import CreateProject,location,thumbnail,cover,valid_name,index_project,card,CardDelegate,INFO
from engine.project import *
from engine.timing import rate,cadence
from engine.media import probe,export
from engine.encoders import deliver,LABELS as CODECS
from engine.formats import FORMATS
from engine.version import VERSION
from engine import log
from playback import Playback,Scrub
from engine import gpu
from engine.resources import limits
from performance import proxies_folder,restore
from work import jobs
import services,build

SET=QSettings('HoshiFrame','Studio')
def recent():
    # Version 0.1.3 could mix effect names into this list. Keep projects only.
    return [n for n in SET.value('recent',[],type=list) if n.lower().endswith(EXT)]
def remember(path):
    SET.setValue('recent',([str(path)]+[i for i in recent() if i!=str(path)])[:40])
def file_name(parent,title,ext):
    name=QFileDialog.getSaveFileName(parent,title,'',f'File (*{ext})',options=QFileDialog.DontConfirmOverwrite)[0]
    if not name:return
    path=Path(name if name.endswith(ext) else name+ext)
    if path.exists():raise ValueError('Choose an unused filename')
    return path
def error(e):
    """Show a problem. Unexpected ones are also written to the log."""
    if isinstance(e,Exception):
        if not isinstance(e,ValueError):log.record(e)
        e=log.explain(e)
    QMessageBox.warning(QApplication.activeWindow(),'HoshiFrame Studio',str(e)[:700])
def unhandled(typ,value,tb):
    if issubclass(typ,KeyboardInterrupt):return sys.__excepthook__(typ,value,tb)
    window=QApplication.activeWindow()
    if isinstance(value,ValueError) and isinstance(window,Editor):window.notify(str(value));return
    log.LOG.error('Unhandled error',exc_info=(typ,value,tb))
    if sys.stderr:sys.__excepthook__(typ,value,tb)
    error(log.explain(value) if isinstance(value,Exception) else str(value))
def about(parent):
    from build import ROOT
    texts=next((p for p in (ROOT.parent/'licenses',ROOT/'packaging'/'licenses') if p.is_dir()),ROOT)
    box=QMessageBox(QMessageBox.Information,'About HoshiFrame Studio',f'<b>HoshiFrame Studio {VERSION}</b> • Public Alpha<br>Copyright © 2026 Hoshifei (Roberrydev) and contributors<br><br>Free software under the GNU General Public License, version 3 only. You may pass it on and change it under that license. It comes with ABSOLUTELY NO WARRANTY.<br><br>It uses Qt and PySide6, PyAV with FFmpeg, x264 and x265, Python, NumPy, Pillow and others. Their licenses are in the folder below.',QMessageBox.Close,parent)
    box.setAttribute(Qt.WA_DeleteOnClose);more=box.addButton('License texts',QMessageBox.ActionRole);more.clicked.connect(lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(texts))));box.open()
def open_logs():
    folder=log.folder();folder.mkdir(parents=True,exist_ok=True);QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
def apply_style():
    colors=QPalette()
    for role,name in [(QPalette.Window,'#191a26'),(QPalette.Base,'#14151f'),(QPalette.AlternateBase,'#1c1d2b'),(QPalette.Button,'#292b3f'),(QPalette.Text,'#e6e6f2'),(QPalette.WindowText,'#e6e6f2'),(QPalette.ButtonText,'#e6e6f2'),(QPalette.PlaceholderText,'#7f8099'),(QPalette.Light,'#34364c'),(QPalette.Midlight,'#2b2d40'),(QPalette.Mid,'#262839'),(QPalette.Dark,'#0c0d14'),(QPalette.Highlight,SET.value('accent','#7441cb')),(QPalette.HighlightedText,'#ffffff'),(QPalette.ToolTipBase,'#262839'),(QPalette.ToolTipText,'#f2f1fb'),(QPalette.Link,'#c79bff')]:colors.setColor(role,QColor(name))
    QApplication.instance().setPalette(colors)
    QApplication.instance().setStyleSheet(style(SET.value('accent','#7441cb'),int(SET.value('font',13))))

class Home(QMainWindow):
    found=Signal(str,object,object)
    def __init__(self):
        super().__init__()
        self.setWindowTitle('HoshiFrame Studio '+VERSION)
        self.resize(1250,740)
        brand=QLabel('<table cellspacing="0"><tr><td style="font-size:34px;color:#c58aff;padding-right:9px">✦</td><td><b style="font-size:17px">HoshiFrame</b><br><span style="color:#a9a8c0">Studio '+VERSION+'</span></td></tr></table>')
        brand.setMargin(12);self.page='home'
        def link(glyph,text,fn):
            b=btn('   '+text,fn,'nav');b.setIcon(icon(glyph));b.setIconSize(QSize(18,18));b.setCheckable(True);return b
        self.links=dict(home=link('home','Home',lambda:self.go('home')),projects=link('folder','All projects',lambda:self.go('projects')))
        extra=[link('gear','Settings',self.settings),link('book','Documentation',self.docs),link('list','Log folder',open_logs),link('book','About',lambda:about(self))]
        for b in extra:b.setCheckable(False)
        free=QLabel('Free and open source');free.setObjectName('muted');free.setMargin(14)
        rail=box(brand,*self.links.values(),None,*extra,free,vertical=True)
        rail.setFixedWidth(206);rail.layout().setSpacing(2)
        rail.setObjectName('rail')
        self.order=QComboBox();self.order.addItems(['Recently opened','Name','Last modified']);self.order.activated.connect(self.refresh)
        self.search=QLineEdit(placeholderText='Search projects');self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(130);self.search.setMaximumWidth(245)
        self.search.textChanged.connect(self.filter)
        self.list=QListWidget();self.list.setObjectName('cards');self.list.setMouseTracking(True)
        self.delegate=CardDelegate(self.list);self.list.setItemDelegate(self.delegate)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.context)
        self.list.itemActivated.connect(lambda i:self.launch(i.data(Qt.UserRole)))
        self.head=QLabel('Recent projects')
        self.head.setObjectName('heading')
        self.banner=Banner()
        self.actions=box(btn('New project',self.create,'hero'),btn('Open project…',self.open,'open'),None)
        self.actions.layout().setSpacing(10);self.actions.layout().setContentsMargins(0,0,0,0)
        self.empty=QLabel(alignment=Qt.AlignCenter);self.empty.setObjectName('muted')
        self.grid_button=tool('grid','Grid view',lambda:self.view(True),True);self.list_button=tool('list','List view',lambda:self.view(False),False)
        bar=box(self.head,None,self.order,self.grid_button,self.list_button,self.search);bar.layout().setContentsMargins(0,0,0,0)
        self.bar=bar
        from firststeps import Begin
        self.begin=Begin(self);body=box(self.banner,self.actions,self.begin,bar,self.empty,self.list,vertical=True)
        body.layout().setContentsMargins(26,16,26,18)
        body.layout().setSpacing(14);body.layout().setStretch(5,1)
        root=box(rail,body);root.layout().setContentsMargins(0,0,0,0);root.layout().setSpacing(0)
        root.setObjectName('home')
        self.setCentralWidget(root)
        self.pool=ThreadPoolExecutor(1,'home');self.items={};self.found.connect(self.fill)
        self.view(SET.value('home_grid',True,type=bool));self.go('home')
        from bridge.live import Live
        self.live=Live(self,SET)
    def go(self,page):
        """Only this decides whether the banner is visible. Searching never does."""
        self.page=page
        self.banner.setVisible(page=='home');self.actions.setVisible(page=='home')
        self.head.setText('Recent projects' if page=='home' else 'All projects')
        for k,b in self.links.items():b.setChecked(k==page)
        if page=='projects':self.search.setFocus()
        self.refresh()
    def watch_update(self):
        """Say so when the program files change under a running window."""
        self.outdated=False
        def look():
            if not self.outdated and build.changed():self.outdated=True;log.LOG.info('Program files changed while running')
            for w in (self,self.live.editor):
                if self.outdated and w and not getattr(w,'update_note',None):
                    w.update_note=btn('Updated   •   save and restart',lambda w=w:QMessageBox.information(w,'HoshiFrame Studio was updated',build.NOTICE));w.update_note.setToolTip(build.NOTICE);w.statusBar().addPermanentWidget(w.update_note)
        self.update_timer=QTimer(self);self.update_timer.timeout.connect(look);self.update_timer.start(5000);self.look_update=look
    def projects(self):self.go('projects')
    def view(self,grid):
        self.grid=self.delegate.grid=grid;SET.setValue('home_grid',grid)
        self.grid_button.setChecked(grid);self.list_button.setChecked(not grid)
        self.list.setViewMode(QListView.IconMode if grid else QListView.ListMode)
        self.list.setMovement(QListView.Static);self.list.setResizeMode(QListView.Adjust);self.list.setSpacing(4 if grid else 0)
        self.refresh()
    def refresh(self,*args):
        """List names at once. Details and covers arrive from a worker."""
        pins=SET.value('pins',[],type=list)
        def sortkey(v):
            try:when=-Path(v).stat().st_mtime
            except OSError:when=0
            return (v not in pins,[0,Path(v).stem.casefold(),when][self.order.currentIndex()])
        self.list.clear();self.items={}
        names=recent()
        if self.page=='projects':
            # Also list saved projects from the default folder that are no longer in the recent list.
            root=Path(location(SET));names+=[str(f) for depth in ('*','*/*') for f in root.glob(depth+EXT) if str(f) not in names] if root.is_dir() else []
        for name in sorted(names,key=sortkey):
            item=QListWidgetItem(self.list);item.setToolTip(name);item.setData(Qt.UserRole,name)
            item.setData(Qt.DisplayRole,Path(name).stem)
            missing=not Path(name).is_file();item.setData(INFO,dict(name=Path(name).stem,pinned=name in pins,missing=missing,recovery=Path(name+'.recovery').exists(),lines=['File not found','Right-click to locate it'] if missing else ['Reading…']))
            self.items[name]=item
            self.pool.submit(self.look,name,missing)
        self.filter()
    def look(self,name,missing):
        """Worker: read card details and the cached cover, creating a cover when there is none."""
        info=image=None
        try:
            if not missing:info=card(name)
            for file in (thumbnail(name),Path(name+'.jpg')):
                if file.exists():image=QImage(str(file));break
            self.found.emit(name,info,image)
            if info and not info['empty'] and (image is None or image.isNull()):
                cover(read(name),name)
                if thumbnail(name).exists():self.found.emit(name,info,QImage(str(thumbnail(name))))
        except RuntimeError:pass # The window closed.
        except Exception as exc:
            log.LOG.info('Project card unavailable: %s',type(exc).__name__)
            try:self.found.emit(name,None,image)
            except RuntimeError:pass
    def fill(self,name,info,image):
        item=self.items.get(name)
        if not item:return
        d=dict(item.data(INFO))
        if image is not None and not image.isNull():d['pixmap']=QPixmap.fromImage(image)
        if info:
            try:when=time.strftime('%d %b %Y, %H:%M',time.localtime(Path(name).stat().st_mtime))
            except OSError:when=''
            d['lines']=[f"{info['length']}  •  {info['w']}×{info['h']}  •  {info['fps']:g} fps",('Recovery copy available   •   ' if d['recovery'] else 'Modified ')+when]
        elif not d['missing']:d['lines']=['This file cannot be read','It may be damaged or from a newer version']
        item.setData(INFO,d)
    def filter(self,*_):
        q=self.search.text().casefold();n=0
        for name,item in self.items.items():
            hide=q not in Path(name).stem.casefold();item.setHidden(hide);n+=not hide
        self.empty.setText('' if n else 'No projects match your search.' if self.items else 'Your projects will appear here. Everything stays on this computer.')
        self.empty.setVisible(not n);self.list.setVisible(bool(n));fresh=self.page=='home' and not self.items;self.begin.setVisible(fresh);self.bar.setVisible(not fresh)
    def launch(self,name):
        if name and Path(name).is_file():self.open(name)
        elif name and QMessageBox.question(self,'Project not found',Path(name).name+' is not at its last location. Do you want to locate it?')==QMessageBox.Yes:self.relink(name)
    def swap(self,old,new):
        for key in ('recent','pins'):
            values=[str(new) if v==old else v for v in SET.value(key,[],type=list)];SET.setValue(key,list(dict.fromkeys(values)))
        was,now=thumbnail(old),thumbnail(new)
        if was.exists() and not now.exists():
            # Another program, for example a virus scanner, can hold the cover for a moment. The project is renamed all the same.
            try:was.rename(now)
            except OSError:
                try:now.write_bytes(was.read_bytes())
                except OSError as exc:log.LOG.info('Cover not taken along: %s',exc)
    def relink(self,name):
        path=QFileDialog.getOpenFileName(self,'Locate '+Path(name).name,str(Path(name).parent),f'HoshiFrame (*{EXT})')[0]
        if path:read(path);self.swap(name,Path(path));self.refresh()
    def rename(self,name):
        src=Path(name)
        title,ok=QInputDialog.getText(self,'Rename project','New name',text=src.stem)
        if not ok or title.strip()==src.stem:return
        dest=src.with_name(valid_name(title.strip())+EXT)
        if Path(name+'.recovery').exists():raise ValueError('This project has a recovery copy. Open the project once, then rename it.')
        # A change of letter case is the same file on Windows.
        if str(dest).casefold()!=str(src).casefold() and any(Path(str(dest)+ext).exists() for ext in ('','.bak','.recovery')):raise ValueError('A project with that name already exists in this folder.')
        read(src);src.rename(dest)
        self.swap(name,dest);self.refresh()
    def duplicate(self,name):
        src=Path(name);n=1
        while src.with_name(f'{src.stem} copy{"" if n==1 else " "+str(n)}{EXT}').exists():n+=1
        dest=src.with_name(f'{src.stem} copy{"" if n==1 else " "+str(n)}{EXT}')
        save(dest,read(src));remember(dest);self.refresh()
    def forget(self,name):
        """Remove from the list only. Files are not touched."""
        for key in ('recent','pins'):SET.setValue(key,[v for v in SET.value(key,[],type=list) if v!=name])
        self.refresh()
    def erase(self,name):
        files=[Path(name+ext) for ext in ('','.bak','.recovery') if Path(name+ext).is_file()]
        q=QMessageBox(QMessageBox.Warning,'Delete project',f'Move the project “{Path(name).stem}” to the Recycle Bin?',QMessageBox.Cancel,self)
        q.setInformativeText('This includes: '+', '.join(f.name for f in files)+'. Your imported videos, sounds and images are not deleted.')
        yes=q.addButton('Move to Recycle Bin',QMessageBox.DestructiveRole);q.setDefaultButton(QMessageBox.Cancel);q.exec()
        if q.clickedButton() is not yes:return
        failed=[f.name for f in files if not QFile.moveToTrash(str(f))]
        if failed:return error('Could not move to the Recycle Bin: '+', '.join(failed)+'. Close programs using them and try again.')
        self.forget(name)
        try:thumbnail(name).unlink(missing_ok=True)
        except PermissionError:pass # The picture is only a cache and can stay.
    def pin(self,name):
        pins=SET.value('pins',[],type=list);SET.setValue('pins',[v for v in pins if v!=name] if name in pins else pins+[name]);self.refresh()
    def context(self,pos):
        i=self.list.itemAt(pos)
        if i and i.data(Qt.UserRole):self.menu(i.data(Qt.UserRole)).exec(self.list.mapToGlobal(pos))
    def menu(self,name):
        there=Path(name).is_file();menu=QMenu(self)
        def add(text,fn,on=True):
            act=menu.addAction(text);act.setEnabled(on);act.triggered.connect(lambda *_:fn(name))
        if there:add('Open',self.launch)
        else:add('Locate missing project…',self.relink)
        add('Rename…',self.rename,there);add('Duplicate',self.duplicate,there)
        add('Unpin' if name in SET.value('pins',[],type=list) else 'Pin to top',self.pin)
        add('Show project files',lambda n:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(n).parent))),Path(name).parent.is_dir())
        menu.addSeparator();add('Remove from recent projects',self.forget);add('Delete project…',self.erase,there)
        return menu
    def closeEvent(self,ev):
        # Nobody can answer a question of a window that is not on screen, for example in an automated run.
        if jobs().active('export') and seen_by_user(self):
            if QMessageBox.question(self,'Export is running','An export is still running. Cancel it and quit?')!=QMessageBox.Yes:ev.ignore();return
        self.live.enable('Off');self.live.presence(gone=True)
        if not jobs().drain():log.LOG.warning('A background job did not stop in time.')
        self.pool.shutdown(False,cancel_futures=True);super().closeEvent(ev)
    def settings(self):
        d=QDialog(self)
        d.setWindowTitle('Settings')
        form=QFormLayout(d)
        for title,key,value,low,high in [('Font size','font',13,10,18),('Recovery interval (seconds)','seconds',30,5,600)]:
            s=QSpinBox(minimum=low,maximum=high,value=int(SET.value(key,value)))
            s.valueChanged.connect(lambda n,k=key:SET.setValue(k,n))
            form.addRow(title,s)
        def choose_root():
            root=QFileDialog.getExistingDirectory(d,'Default projects location',location(SET))
            if root:SET.setValue('projects',root);loc.setText(root)
        loc=QLabel(location(SET));loc.setWordWrap(True)
        form.addRow(btn('Projects folder…',choose_root),loc)
        def color():
            c=QColorDialog.getColor()
            if c.isValid():SET.setValue('accent',c.name())
        from performance import Performance
        form.addRow(btn('Performance…',lambda:Performance(d,SET).exec()))
        form.addRow(btn('Accent color',color),btn('Done',d.accept))
        d.exec();apply_style()
    def docs(self):
        d=QDialog(self);d.resize(740,530)
        l=QVBoxLayout(d)
        b=QTextBrowser()
        b.setMarkdown(Path(__file__).with_name('README.md').read_text(encoding='utf-8'))
        l.addWidget(b);d.exec()
    def create(self):
        d=CreateProject(self,SET)
        if d.exec():
            self.open(d.path)
            if not d.skip.isChecked():self.editor.files()
    def open(self,path=None,recover=None):
        path=path or QFileDialog.getOpenFileName(self,'Open trusted local project','',f'HoshiFrame (*{EXT})')[0]
        if not path:return
        path=Path(path)
        if path.suffix!=EXT:raise ValueError('Choose a .hoshiproject file.')
        if not path.is_file():raise ValueError(path.name+' was not found. It may have been moved or deleted.')
        recovery=Path(str(path)+'.recovery')
        if recover is None:recover=recovery.exists() and QMessageBox.question(self,'Recover unsaved work','HoshiFrame Studio closed before this project was saved. Open the recovered copy? Your last saved version stays on disk until you save.')==QMessageBox.Yes
        p=read(recovery if recover else path)
        from engine.collect import rehome
        p,again,letters=rehome(p,path)
        missing=[Path(m['path']).name for m in p['media'].values() if not Path(m['path']).is_file()]
        self.opened=recovery if recover else path
        self.editor=Editor(self,path,p)
        self.editor.dirty=recover or bool(again)
        remember(path)
        self.editor.title();self.editor.show_status()
        self.editor.showMaximized();self.hide()
        if again and not missing:self.editor.notify(f'{again} files were found beside the project. Save to keep the new places.',7000)
        if letters:
            names=', '.join(Path(f).stem for f in letters[:6]);box_=QMessageBox(QMessageBox.Question,'Fonts of this project',f'This project came with {len(letters)} font(s) that are not in HoshiFrame Studio yet: {names}. Add them?',QMessageBox.Yes|QMessageBox.No,self.editor);box_.setAttribute(Qt.WA_DeleteOnClose);box_.accepted.connect(lambda:None);box_.buttonClicked.connect(lambda b,box_=box_,e=self.editor:box_.standardButton(b)==QMessageBox.Yes and e.add_fonts(letters));box_.open()
        if missing:self.editor.notify(f'{len(missing)} media file(s) are missing: '+', '.join(missing[:4])+('…' if len(missing)>4 else '')+'. Right-click them in the library and choose Relink.',10000)

class Editor(QMainWindow):
    progress=Signal(int)
    def __init__(self,home,path,p):
        super().__init__()
        self.home,self.path,self.p=home,path,p
        self.f=self.sf=0
        self.sel=self.source_id=self.source_project=None
        self.dirty=self.razor=False
        self.snap_distance=max(2,min(30,int(SET.value('snap019',8))))
        self.trim_mode=self.copied=None
        self.snap=True;self.magnetic=bool(int(SET.value('magnetic015',0)))
        self.history=[];self.future=[]
        # Exports and proxies, short background work and assistant analysis never wait for each other.
        self.scrubber=Scrub();self.jobs=ThreadPoolExecutor(1,'export');self.tasks=ThreadPoolExecutor(2,'task');self.analysis=ThreadPoolExecutor(1,'analysis')
        self.running=[];self.settings=SET;self.strip=None
        self.alive=True;self.handover=False;self.until=None
        self.codec=SET.value('format020','mp4')
        if self.codec not in FORMATS:self.codec='mp4'
        self.draft=None;self.layer_active=False;self.clipboard=[];self.page='';self.group=set()
        self.cover_due=0;self.refit_timer=QTimer(self);self.refit_timer.setSingleShot(True);self.refit_timer.timeout.connect(lambda:self.play.running or self.play.request(self.draft or self.p,self.f,self.preview_width()))
        self.proxies={};self.proxy_on=False;self.proxy_queue=[];self.proxy_job=None;self.proxy_stop=threading.Event();self.proxy_failed=set();self.proxy_due=False
        gpu.prepare()
        self.inpoint=0;self.outpoint=None
        self.probing=None
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setDockNestingEnabled(True)
        self.docks=[]
        self.screen,self.play,self.time=self.monitor(False)
        self.src,self.sp,self.stime=self.monitor(True)
        self.setCentralWidget(self.screen)
        self.toast=Toast(self)
        from stage import Handles
        from media_ui import MediaBrowser,TextPanel
        from inspector import Inspector
        from scopes_ui import Scopes
        from browser_fx import Browser,StackInspector
        from canvas_ui import Canvas,Lab,Motion
        from subtitles import Subtitles
        from finishing import Grade,Mixer
        from director import Director
        self.handles=Handles(self,self.program)
        self.timeline=Timeline(self);self.timeline.row=max(28,min(240,SET.value('row017',46,type=int)))
        self.media_browser=MediaBrowser(self);self.media=self.media_browser.list
        QApplication.instance().applicationStateChanged.connect(self.returned)
        self.media.currentItemChanged.connect(self.source)
        self.media.itemDoubleClicked.connect(lambda item:self.panels.open(self.sourceDock))
        self.canvas=Canvas(self);self.lab=Lab(self);self.motion=Motion(self)
        from motion_ui import MotionStudio
        self.motion_studio=MotionStudio(self)
        self.program.art_widget=self.canvas
        self.inspect=Inspector(self);self.controls=self.inspect.controls
        self.effects_browser=Browser(self);self.fx=StackInspector(self);self.scopes=Scopes(self,SET)
        self.inspect.page('FX',self.fx)
        self.texts_panel=TextPanel(self);self.subtitles=Subtitles(self)
        self.context=QPlainTextEdit();self.context.setReadOnly(True)
        self.grader=Grade(self);self.mixer=Mixer(self)
        self.live=home.live;self.live.attach(self);self.director_panel=Director(self)
        from agents import AgentPanel
        self.agents_panel=AgentPanel(self,SET)
        from exports_ui import ExportPanel
        self.exports_panel=ExportPanel(self)
        from coding_ui import Studio as Coding
        self.coding=Coding(self,SET)
        from shader_ui import Shading,Hub
        from flat_ui import Drawing2D
        self.flat=Drawing2D(self,SET);self.shaders=Shading(self,SET);self.coding_hub=Hub(self,SET,scene=('3D scene','Write a scene of 3D objects',(self.coding.code,self.coding.view_box,self.coding.objects)),flat=('2D graphic','Draw and animate shapes, text and SVG drawings',(self.flat.code,self.flat.view_box,self.flat.objects)),shader=('Shader','Write an effect, a background or a transition',(self.shaders.code,self.shaders.view_box,self.shaders.side)))
        from library_ui import Assets
        from record_ui import Recorder,VoicePanel
        self.recorder=Recorder(self,SET);self.voice_panel=VoicePanel(self,SET)
        self.assets=Assets(self);self.tool=QLabel()
        for name,title,w,wrap in [('bin','Media',self.media_browser,False),('sourceDock','Source',self.src,False),('library','Effects',self.effects_browser,False),
                ('assets_dock','Assets',self.assets,False),('texts','Text',self.texts_panel,True),('subs','Captions',self.subtitles,True),('prop','Properties',self.inspect,False),
                ('color_dock','Grade',self.grader,True),('scopes_dock','Scopes',self.scopes,False),('sound_dock','Mixer',self.mixer,True),('voice_dock','Voice-over',self.voice_panel,False),('art_dock','Canvas layers',self.canvas,True),
                ('lab_dock','Synth lab',self.lab,True),('motion_dock','Layer keys',self.motion,False),('studio_dock','Motion Studio',self.motion_studio,False),('insights','Project context',self.context,False),
                ('director','AI Director',self.director_panel,True),('agents_dock','Live agents',self.agents_panel,True),('exports_dock','Exports',self.exports_panel,True),
                ('code3d_dock','Code',self.coding_hub.code,False),('view3d_dock','Live view',self.coding_hub.view,False),('scene3d_dock','Objects and controls',self.coding_hub.side,False)]:
            setattr(self,name,self.dock(title,w,Qt.LeftDockWidgetArea,wrap))
        self.timeline.strips.ready.connect(lambda _:self.alive and self.inspect.refresh())
        self.seq=self.dock('Timeline',workspace.timeline_layout(self),Qt.BottomDockWidgetArea)
        self.setDockOptions(QMainWindow.AllowTabbedDocks|QMainWindow.AllowNestedDocks|QMainWindow.GroupedDragging)
        self.setTabPosition(Qt.AllDockWidgetAreas,QTabWidget.North)
        self.nav=workspace.navigation(self);self.screen.setMinimumSize(200,140)
        from panels import Panels
        self.panels=Panels(self,SET)
        self.status=QLabel();self.status.setObjectName('muted');self.tool.setObjectName('muted')
        self.statusBar().addWidget(self.tool);self.statusBar().addPermanentWidget(self.status)
        self.statusBar().addPermanentWidget(self.exports_panel.chip)
        self.busy=QProgressBar();self.busy.setRange(0,0);self.busy.setFixedSize(90,10);self.busy.setTextVisible(False);self.busy.hide()
        self.statusBar().addPermanentWidget(self.busy)
        self.meter=QProgressBar(maximum=100);self.meter.setFixedSize(92,14)
        self.meter.setFormat('Peak %p%')
        self.play.peak.connect(self.show_peak)
        self.statusBar().addPermanentWidget(self.meter)
        self.menus()
        self.mode(False)
        self.sync()
        last=SET.value('workspace014','Essential')
        workspace.preset(self,last if last in workspace.LAYOUTS else 'Essential')
        self.restored=False;self.proxy_scan()
        self.autotimer=QTimer(self);self.autotimer.timeout.connect(self.auto)
        self.autotimer.start(int(SET.value('seconds',30))*1000)
        self.check=QTimer(self);self.check.timeout.connect(self.finish);self.check.start(60)
        self.title()
    def title(self):
        self.setWindowTitle(('● ' if self.dirty else '')+self.path.stem+'   —   HoshiFrame Studio '+VERSION)
    def show_peak(self,v):
        n=min(100,int(v*100))
        if n!=self.meter.value():self.meter.setValue(n);self.meter.setFormat('CLIP' if v>=1 else 'Peak %p%')
    def showEvent(self,ev):
        super().showEvent(ev)
        if not self.restored:
            self.restored=True
            # Saved dock sizes only make sense once the window has its real size.
            QTimer.singleShot(0,self,self.restore_layout)
    def restore_layout(self):
        if not self.panels.recall(self.page):workspace.sizes(self,self.page)
        workspace.tidy(self)
        self.timeline.fit()
        if seen_by_user(self):QTimer.singleShot(900,self,self.recorder.offer)
    def reset_layout(self,everything=False):
        self.panels.restore();self.panels.forget(None if everything else self.page);self.timeline.set_height(46);workspace.preset(self,self.page if self.page in workspace.LAYOUTS else 'Essential',fresh=True)
    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        workspace.compact(self)
        if getattr(self,'panels',None) and ev.oldSize().isValid():self.panels.resized()
        if self.toast.isVisible():self.toast.move((self.width()-self.toast.width())//2,58)
    # Messages and background work ----------------------------------------
    def notify(self,text,ms=5000):
        self.statusBar().showMessage(str(text).split('\n')[0][:120],ms+3000);self.toast.say(str(text),ms)
    def returned(self,state):
        """Back from another program: a linked render may be new."""
        if self.alive and state==Qt.ApplicationActive:self.media_browser.check_links()
    def background(self,fn,done=None,quiet=False,failed=None):
        """Run fn on a worker and hand its result to done on the interface thread."""
        self.running.append((self.tasks.submit(fn),done,quiet,failed))
    def settle(self):
        for item in [i for i in self.running if i[0].done()]:
            self.running.remove(item);future,done,quiet,failed=item
            try:result=future.result()
            except Exception as exc:
                log.record(exc,'Background task failed')
                if failed:failed(exc)
                elif not quiet:self.notify(log.explain(exc))
                continue
            if done:done(result)
        self.busy.setVisible(any(not i[2] for i in self.running))
    def dock(self,name,w,side,wrap=False):
        if wrap:
            # Tall panels scroll. Their height can never push the timeline out of the window.
            scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);w.setObjectName('page')
            scroll.setWidget(w);scroll.setMinimumSize(170,60);w=scroll
        d=QDockWidget(name,self);d.setObjectName(name);d.setWidget(w)
        self.addDockWidget(side,d);self.docks.append(d)
        return d
    def monitor(self,source):
        label=editing.Screen('Select media to preview it here' if source else 'Add media to the timeline to start')
        label.setObjectName('screen');label.setMinimumSize(60,34)
        label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        def show(im):
            if not source:
                note=f'{self.play.renderer.device} decode'
                if note!=getattr(self,'note',''):self.note=note;self.show_status()
            if hasattr(self,'scopes'):self.scopes.feed(im,source)
            label.present(im);self.report(source)
        player=Playback(show,self.sadvance if source else self.advance)
        player.configure(SET.value('decoder','CPU'))
        player.error.connect(lambda msg:self.notify(msg,7000))
        stamp=QLabel('00:00:00:00');stamp.setObjectName('time')
        seek=self.sseek if source else self.scrub
        slider=editing.Range(self) if source else QSlider(Qt.Horizontal)
        slider.sliderMoved.connect(seek)
        slider.actionTriggered.connect(lambda _:seek(slider.sliderPosition()))
        if source:self.sslider=slider;self.sourceScreen=label
        else:self.slider=slider;self.program=label
        def step(n):seek((self.sf if source else self.f)+n)
        head,row=editing.monitor_row(self,source,stamp,step,label,player)
        result=box(head,label,slider,row,*([editing.source_row(self)] if source else []),vertical=True)
        result.layout().setStretch(1,1)
        return result,player,stamp
    def menus(self):
        self.commands={};self.default_keys={}
        def menu(title,actions):
            m=self.menuBar().addMenu(title)
            for text,key,fn in actions:
                act=m.addAction(text)
                act.triggered.connect(lambda checked=False,fn=fn:fn())
                name=title+' / '+text
                self.commands[name]=act;self.default_keys[name]=key
            return m
        menu('File',[('Import','Ctrl+I',self.files),('Import folder…','',self.folder_dialog),('Import audio only…','',lambda:self.files(True)),('Project size and frame rate…','',self.format_dialog),('Checkpoints…','',self.checkpoint_dialog),('Save','Ctrl+S',self.save),('Save As','Ctrl+Shift+S',lambda:self.save(True)),('Export MP4','Ctrl+M',self.output),('Collect project and files…','',self.collect),('Show exports','',lambda:(self.exports_dock.show(),self.exports_dock.raise_())),('Home','',self.close)])
        menu('Edit',[('Keyboard shortcuts…','Ctrl+Alt+K',lambda:bindings.Bindings(self,SET).exec()),('Undo','Ctrl+Z',self.undo),('Redo','Ctrl+Shift+Z',lambda:self.undo(True)),('Cut','Ctrl+X',self.cut),('Copy','Ctrl+C',self.copy),('Paste','Ctrl+V',self.paste),('Duplicate','Ctrl+D',self.duplicate),('Delete selection','',self.delete),('Select all','Ctrl+A',self.select_all)])
        menu('Clip',[('Speed and duration…','Ctrl+R',self.speed_dialog),('Find scenes…','',self.find_scenes),('Freeze at playhead','',lambda:self.op('retime',length=self.current()['length'],freeze=True,at=self.f) if self.current() else None),('Append video only','',lambda:self.patch('video')),('Append audio only','',lambda:self.patch('audio')),('Separate audio','',self.separate_audio),('Relink source…','',self.relink),('Match frame','',self.match),('Split','Ctrl+K',self.split),('Split all tracks','Ctrl+Shift+K',self.split_all),('Append','',self.add),('Reset transform','',lambda:self.op('transform',reset=True)),('Fill frame','',lambda:self.op('transform',properties=dict(fit='fill'))),('Fit inside frame','',lambda:self.op('transform',properties=dict(fit='fit'))),('Ripple delete','Shift+Delete',lambda:self.op('ripple')),('Marker','',self.marker)])
        menu('Markers',[('Add marker','Ctrl+Shift+M',self.marker),('Previous','',lambda:self.jump_marker(False)),('Next','',lambda:self.jump_marker(True)),('Clear markers','',lambda:self.commit(dict(self.p,markers=[]))),('Detect beats in selected clip','',self.detect_beats),('Clear beats','',lambda:self.apply([dict(action='beats',frames=[])]) if self.p.get('beats') else None),('Clear In and Out','Alt+X',self.clear_range),('Clear source In and Out','',lambda:editing.srcclear(self)),('Use this frame as project cover','',self.set_cover),('Automatic project cover','',lambda:self.set_cover(None))])
        menu('Render',[('Check project…','',self.check_project),('Build preview proxy…','',self.proxy),('Toggle preview proxies','Ctrl+Alt+P',self.toggle_proxy),('Preview decoder…','',self.decoder_dialog),('Test video encoders…','',self.encoders),('Performance and hardware…','',self.performance)])
        menu('Sequence',[('New sequence…','',lambda:self.sequence('new')),('Duplicate…','',lambda:self.sequence('duplicate')),('Rename…','',lambda:self.sequence('rename')),('Manage tracks…','',lambda:editing.TrackDialog(self).exec()),('Insert source','',lambda:editing.change(self,'insert')),('Overwrite source','',lambda:editing.change(self,'overwrite')),('Lift','',lambda:editing.change(self,'lift')),('Extract','',lambda:editing.change(self,'extract')),('Fit sequence','\\',self.timeline.fit),('Zoom to selection','',lambda:self.timeline.fit(True)),('Zoom in','Ctrl+=',lambda:self.zoom(1.4)),('Zoom out','Ctrl+-',lambda:self.zoom(.75)),('Frame zoom','',lambda:self.timeline.setzoom(self.p['fps']*24)),('Track height','',self.height_dialog),('Close all gaps','',self.close_gaps),('Snapping distance…','',self.snap_dialog),('Link or unlink','Ctrl+L',self.link)])
        sound=menu('Sound',[('Recording bar','',lambda:self.show_record_bar(self.record_bar.isHidden())),('Voice-over workspace','',self.record_voice),('Record or stop narration','F9',lambda:self.recorder.toggle()),('Pause or resume recording','Shift+F9',lambda:self.recorder.pause()),('Record again','Ctrl+F9',lambda:self.recorder.retake()),('Cancel recording','Ctrl+Shift+F9',lambda:self.recorder.cancel()),('Strip Silence…','',self.remove_silence),('Match clip levels…','',self.match_levels),('Analyze audio…','',self.analyze_audio),('Transcribe…','',self.transcribe),('Separate audio from video','',self.separate_audio),('Power crossfade','',lambda:self.op('crossfade',curve='power')),('Linear crossfade','',lambda:self.op('crossfade',curve='linear')),('Duck music under dialogue…','',self.mixer.duck)])
        hear=sound.addAction('Hear sound while scrubbing');hear.setCheckable(True);hear.setChecked(bool(SET.value('scrub018',1,int)));hear.toggled.connect(lambda on:SET.setValue('scrub018',int(on)))
        import tracking_ui
        menu('Tools',[('Clip mask…','',lambda:tracking_ui.mask(self)),('Track canvas layer…','',lambda:tracking_ui.Track(self).exec())]+[(title,'',lambda k=k:self.set_tool(k)) for title,k in [('Slip   Y','slip'),('Slide   U','slide'),('Rolling edit   N','roll'),('Ripple trim   B','ripple_trim')]]+
             [('Copy attributes','Ctrl+Alt+C',self.copy_look),('Paste attributes','Ctrl+Alt+V',self.paste_look),('Paste selected attributes…','Ctrl+Alt+Shift+V',lambda:self.paste_look(True)),('Copy effects','Ctrl+Alt+E',self.copy_look),('Paste effects','Ctrl+Alt+Shift+E',lambda:self.paste_look(parts=['effects','color','sound']))])
        m=menu('Window',[('Reset workspace layout','Ctrl+Alt+0',self.reset_layout),('Reset all workspaces','',lambda:self.reset_layout(True)),('Maximize the panel under the mouse','Ctrl+Alt+M',self.maximize_panel),('Collapse or open side panels','Ctrl+Alt+B',lambda:self.panels.sides()),('Save layout as…','',self.save_layout)])
        names=m.addAction('Show tool names');names.setCheckable(True);names.toggled.connect(lambda on:(SET.setValue('labels017',int(on)),self.show_labels(on)));names.setChecked(bool(SET.value('labels017',0,type=int)))
        self.saved_layouts=m.addMenu('Saved layouts');self.saved_layouts.aboutToShow.connect(self.list_layouts)
        panels=m.addMenu('Panels')
        def fill():
            panels.clear()
            for d in self.docks:a=panels.addAction(d.windowTitle().split('   ')[0],lambda d=d:self.panels.toggle(d));a.setCheckable(True);a.setChecked(not d.isHidden())
        self.panels_menu=panels;panels.aboutToShow.connect(fill);fill()
        menu('Agent',[('Voice Studio…','',self.voice),('Local speech and captions…','',self.speech),('Assistant Settings…','',self.permissions)])
        menu('Help',[('First steps…','',self.first_steps),('Guide','',self.home.docs),('Open log folder','',open_logs),('About','',lambda:about(self))])
        bindings.add_tools(self,self.timeline_tools());bindings.apply(self,SET)
        self.workspace=QComboBox();self.workspace.setFixedWidth(112)
        workspace.configure_pages(self,SET,m)
        self.quality.setCurrentIndex(max(0,min(4,SET.value('playback017',0,type=int))));self.squality.setCurrentIndex(self.quality.currentIndex())
        self.quality.activated.connect(lambda i:(SET.setValue('playback017',i),self.play.running or self.seek(self.f)))
        self.program.size_of=lambda:(self.p['w'],self.p['h']);self.program.changed.connect(self.refit)
        self.sourceScreen.changed.connect(lambda:self.source_project and not self.sp.running and self.sadvance(self.sf))
        pages=box(*self.page_buttons.values());pages.layout().setContentsMargins(0,0,0,0);pages.layout().setSpacing(0)
        corner=box(tool('undo','Undo   (Ctrl+Z)',self.undo),tool('redo','Redo   (Ctrl+Shift+Z)',lambda:self.undo(True)),pages,self.workspace,btn('Export',self.output,'primary'))
        corner.layout().setContentsMargins(4,3,8,3);corner.layout().setSpacing(5)
        self.corner=corner
        corner.setFixedSize(corner.sizeHint());self.pages_box=pages;self.corner_wide=corner.width()
        bar=self.menuBar()
        bar.setMinimumHeight(38)
        bar.setCornerWidget(corner,Qt.TopRightCorner)
        corner.show()
    def save_layout(self):
        name,ok=QInputDialog.getText(self,'Save layout','Name of this layout')
        if ok:self.panels.save_as(name);self.notify('Layout saved. Window → Saved layouts opens it.',3000)
    def list_layouts(self):
        m=self.saved_layouts;m.clear();names=self.panels.layouts()
        for name in names:m.addAction(name,lambda n=name:self.panels.load(n))
        if not names:m.addAction('No saved layouts').setEnabled(False);return
        gone=m.addMenu('Delete')
        for name in names:gone.addAction(name,lambda n=name:self.panels.drop(n))
    def maximize_panel(self):
        if self.panels.big:return self.panels.restore()
        w=QApplication.widgetAt(QCursor.pos())
        while w is not None and not isinstance(w,QDockWidget) and w is not self:w=w.parentWidget()
        self.panels.maximize(w if isinstance(w,QDockWidget) else None)
    def detect_beats(self):
        """Local analysis of the selected clip's sound. Beats show on the ruler and snap."""
        from engine.beats import clip_beats
        c=self.current()
        if not c or not self.p['media'][c['media']]['audio']:return self.notify('Select a clip with music first.')
        p=self.p;self.notify('Listening for beats…')
        def done(r):
            if self.p is not p:return self.notify('The timeline changed. Run beat detection again.')
            if len(r['frames'])<3:return self.notify('No steady beat was found in this clip.')
            keep=[f for f in p.get('beats',[]) if not c['at']<=f<c['at']+c['length']]
            self.apply([dict(action='beats',frames=keep+r['frames'])]);self.notify(f"Found {len(r['frames'])} beats, about {r['bpm']:.0f} BPM."+(' The pulse is weak, so check them.' if r['confidence']<.2 else ''))
        self.background(lambda:clip_beats(p,c),done)
    def analyze_audio(self,key=None):
        from listen_ui import analyze
        return analyze(self,key)
    def transcribe(self,key=None):
        from listen_ui import transcribe
        return transcribe(self,key)
    def check_project(self):
        """Look for measurable problems. Choosing one moves the playhead there."""
        if not end(self.p):return self.notify('The timeline is empty.')
        self.notify('Checking the project…');services.start_check(self,done=self.show_check)
    def show_check(self,job):
        if job.state!='finished' or not self.alive:return self.notify(job.error or 'The check stopped.')
        from PySide6.QtWidgets import QListWidget
        r=job.result;d=QDialog(self);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('Project check');lay=QVBoxLayout(d);lay.setContentsMargins(20,16,20,16);rows=QListWidget();rows.setMinimumSize(560,240);rows.setWordWrap(True)
        for v in r['findings']:rows.addItem(f"{'Problem' if v['level']=='error' else 'Notice'}   {v['frames'][0]/rate(self.p):.2f} s   {v['message']}")
        rows.currentRowChanged.connect(lambda i:self.seek(min(end(self.p),r['findings'][i]['frames'][0])))
        note=QLabel(('Select a line to go to its frame.' if r['findings'] else 'Nothing was found.')+f" {r['sampled_frames']} frames were sampled.");note.setObjectName('muted');lay.addWidget(rows);lay.addWidget(note);d.rows=rows;self.check_window=d;d.show()
    def set_cover(self,frame=-1):
        """Store the chosen frame with the project. None returns to automatic."""
        p=dict(self.p);p.pop('cover',None)
        if frame is not None:p['cover']=self.f
        self.commit(p);self.notify('This frame is now the project cover.' if frame is not None else 'The project cover is chosen automatically.')
        self.refresh_cover()
    def refresh_cover(self):
        p,path=self.p,self.path;self.background(lambda:cover(p,path,force=True),quiet=True)
    def sequence(self,mode):
        title,ok=QInputDialog.getText(self,'Sequence','Name',text=sequences.title(self.p) if mode=='rename' else f'Sequence {len(sequences.items(self.p))+1:02d}')
        if ok and title.strip():self.op('sequence',mode=mode,title=title.strip())
    def switch_sequence(self,index):
        if index>=0:
            sid=self.tabs.tabData(index)
            if sid and sid!=sequences.identity(self.p):self.op('sequence',mode='switch',sid=sid)
    def speed_dialog(self):
        c=self.current()
        if not c:return self.notify('Select a clip first.')
        d=QDialog(self);d.setWindowTitle('Speed and duration')
        form=QFormLayout(d)
        span=c.get('timing',[0,c['length']])[1]
        frames=QSpinBox(minimum=1,maximum=10000000,value=c['length'])
        speed=QLabel()
        reverse=QCheckBox('Reverse source')
        pitch=QCheckBox('Preserve pitch • up to 90 s, 50–200%')
        if c.get('timing'):reverse.setChecked(c['timing'][3]);pitch.setChecked(c['timing'][5])
        frames.valueChanged.connect(lambda n:speed.setText(f'{100*span/n:.2f}%'))
        speed.setText(f'{100*span/frames.value():.2f}%')
        form.addRow('Duration in frames',frames);form.addRow('Speed',speed);form.addRow(reverse);form.addRow(pitch)
        form.addRow(btn('Apply',d.accept,'primary'))
        if d.exec():self.op('retime',length=frames.value(),reverse=reverse.isChecked(),pitch=pitch.isChecked())
    def jump_marker(self,forward):
        points=[i for i in self.p['markers'] if (i>self.f if forward else i<self.f)]
        if points:self.seek(min(points) if forward else max(points))
    def patch(self,part):
        k=self.source_id
        m=self.p['media'].get(k)
        if not m or (part=='audio' and not m['audio']) or (part=='video' and m['kind']=='audio'):
            return self.notify('Select media that contains '+('sound.' if part=='audio' else 'a picture.'))
        t='A1' if part=='audio' else 'V1'
        at=max([0]+[i['at']+i['length'] for i in self.p['clips'] if i['track']==t])
        self.insert_media(k,t,at,part)
    def relink(self):
        k=self.source_id
        if k not in self.p['media']:return
        path=QFileDialog.getOpenFileName(self,'Relink selected source')[0]
        if path:services.relink_media(self,k,path)
    def match(self):
        c=self.current()
        if not c:return
        for i in range(self.media.count()):
            if self.media.item(i).data(Qt.UserRole)==c['media']:
                self.media.setCurrentRow(i);self.panels.open(self.sourceDock)
                self.sseek(timing.source(c,self.f-c['at']));return
    @property
    def voices(self):
        """Created on first use, so the editor starts without it."""
        if not getattr(self,'voice_studio',None):
            from voice_ui import VoiceStudio
            self.voice_studio=VoiceStudio(self,SET)
        return self.voice_studio
    def record_voice(self):
        """Open the voice-over workspace. The microphone stays off until Record is pressed."""
        self.switch_page('Voice-over');self.panels.open(self.voice_dock)
    def microphone_settings(self):
        """The full settings in the present workspace."""
        self.panels.open(self.voice_dock);self.voice_panel.tabs.setCurrentIndex(1)
    def show_record_bar(self,on):SET.setValue('rec_bar',on);self.fit_record_bar()
    def fit_record_bar(self):
        """One row above the tracks. A very low timeline shows it only while the microphone is on."""
        want=SET.value('rec_bar',True,type=bool);self.record_button.setChecked(want);self.record_bar.setVisible(self.recorder.state!='off' or want and self.timeline_area.height()>=190)
    def keep_script(self,value):
        """Save the narration script in the project without an undo step."""
        if value['text'] or 'script' in self.p:self.p=dict(self.p,script=value);self.dirty=True;self.title()
    def remove_silence(self):
        """Strip Silence for the selected clips. It stays open beside the timeline, which shows what will be cut."""
        import sound_ui
        if self.recorder.active:return self.notify('Stop the recording first.')
        if not self.strip:self.strip=sound_ui.Strip(self);self.strip.show();w=self.program;at=w.mapToGlobal(QPoint(w.width()-self.strip.width()-8,8));self.strip.move(max(at.x(),self.mapToGlobal(QPoint(0,0)).x()+8),at.y())
        self.strip.show();self.strip.raise_()
    def find_scenes(self):
        import scenes_ui;self.scene_window=scenes_ui.Scenes(self);self.scene_window.show()
    def match_levels(self):
        import sound_ui;self.loudness=sound_ui.Loudness(self);self.loudness.show()
    def voice(self):self.voices.show();self.voices.raise_()
    def speech(self):
        from speech import Speech
        self.stop()
        Speech(self).exec()
    def permissions(self):
        from bridge.settings import Settings
        dialog=Settings(self)
        dialog.exec()
        dialog.deleteLater()
    def keyPressEvent(self,e):
        if isinstance(self.focusWidget(),(QLineEdit,QAbstractSpinBox,QPlainTextEdit)) or e.modifiers() & Qt.ControlModifier:return super().keyPressEvent(e)
        tool=bindings.pressed(self,e)
        extra={Qt.Key_Backspace:self.delete,Qt.Key_Plus:lambda:self.zoom(1.4),Qt.Key_Escape:self.escape}
        if tool:tool.trigger()
        elif e.key() in extra:extra[e.key()]()
        else:super().keyPressEvent(e)
    def cut_point(self,forward):
        points={i for c in self.p['clips']+self.p.get('layers',[]) for i in (c['at'],c['at']+c['length'])}
        self.seek(min([i for i in points if i>self.f] or [end(self.p)]) if forward else max([i for i in points if i<self.f] or [0]))
    def timeline_tools(self):
        """Every timeline key, so all of them can be changed in Keyboard shortcuts."""
        def creative(mode):self.switch_page('Canvas');self.canvas.choose(mode)
        tools={'Play or pause':('Space',self.toggle),'Stop':('K',self.stop),'Play forward':('L',lambda:self.shuttle(False)),'Play backward':('J',lambda:self.shuttle(True)),
            'Previous frame':('Left',lambda:self.scrub(self.f-1)),'Next frame':('Right',lambda:self.scrub(self.f+1)),
            'Back one second':('Shift+Left',lambda:self.seek(self.f-self.p['fps'])),'Forward one second':('Shift+Right',lambda:self.seek(self.f+self.p['fps'])),
            'Previous cut':('Up',lambda:self.cut_point(False)),'Next cut':('Down',lambda:self.cut_point(True)),
            'Go to start':('Home',lambda:self.seek(0)),'Go to end':('End',lambda:self.seek(end(self.p))),
            'Delete':('Del',self.delete),'Zoom in':('=',lambda:self.zoom(1.4)),'Zoom out':('-',lambda:self.zoom(.75)),
            'Zoom to selection':('Shift+F',lambda:self.timeline.fit(True)),'Taller tracks':('Alt+Up',lambda:self.timeline.set_height(self.timeline.row+8)),'Shorter tracks':('Alt+Down',lambda:self.timeline.set_height(self.timeline.row-8)),'Keyframe lanes':('Shift+K',self.timeline.show_keys),'Previous keyframe':('Alt+Left',lambda:self.key_point(False)),'Next keyframe':('Alt+Right',lambda:self.key_point(True)),
            'Safe margins':('Shift+G',lambda:self.program.safe()),'Full screen preview':('Ctrl+F',lambda:self.program.full()),
            'Select tool':('V',lambda:self.mode(False)),'Razor tool':('C',lambda:self.mode(True)),'Snapping':('S',lambda:self.mode(self.razor,True)),'Magnetic editing':('M',self.toggle_magnet),
            'Text tool':('T',lambda:creative('Text')),'Pen tool':('P',lambda:creative('Pen')),
            'Track select forward':('A',lambda:self.set_tool('forward')),'Track select backward':('Shift+A',lambda:self.set_tool('backward')),
            'Insert source':(',',lambda:editing.change(self,'insert')),'Overwrite with source':('.',lambda:editing.change(self,'overwrite')),
            'Scroll the script':('Shift+Space',lambda:self.voice_panel.script.roll()),
            'Mark In':('I',lambda:self.mark_range(True)),'Mark Out':('O',lambda:self.mark_range(False)),
            'Trim start to playhead':('Q',lambda:self.ripple('left')),'Trim end to playhead':('W',lambda:self.ripple('right'))}
        for name,key,mode in [('Hand tool','H','hand'),('Zoom tool','Z','zoom'),('Slip tool','Y','slip'),('Slide tool','U','slide'),('Rolling edit tool','N','roll'),('Ripple trim tool','B','ripple_trim'),('Rate stretch tool','R','rate')]:
            tools[name]=(key,lambda m=mode:self.set_tool(m))
        return tools
    def toggle_magnet(self):
        """Magnetic editing closes the gap after a delete or an edge trim."""
        self.magnetic=not self.magnetic;SET.setValue('magnetic015',int(self.magnetic));self.magnet_button.setChecked(self.magnetic)
        self.notify('Magnetic editing is '+('on. Deletes and trims close the gap.' if self.magnetic else 'off. Gaps stay open.'),2500)
    def escape(self):
        if not self.timeline.cancel() and not self.handles.cancel():self.mode(False);self.canvas.choose('Select')
    def height_dialog(self):
        n,ok=QInputDialog.getInt(self,'Track height','Pixels',self.timeline.row,28,160)
        if ok:self.timeline.set_height(n)
    def link(self):
        c=self.current()
        if not c:return
        if c.get('link'):self.op('unlink');return
        for i in self.p['clips']:
            if i['track'][0]!=c['track'][0] and all(i[k]==c[k] for k in ('media','at','length','start')):
                self.op('link',other=i['id']);return
        self.notify('Align matching audio and video first.')
    def mark_range(self,left):
        if left:
            self.inpoint=min(self.f,max(0,end(self.p)-1))
            if self.outpoint and self.outpoint<=self.f:self.outpoint=None
        else:
            self.outpoint=min(end(self.p),self.f+1)
            if self.inpoint>=self.outpoint:self.inpoint=0
        self.timeline.update()
        self.ranges.setText(f'{self.inpoint} – {self.outpoint or end(self.p)}')
        self.toolrow.arrange()
    def clear_range(self):
        self.inpoint=0;self.outpoint=None;self.ranges.setText('');self.timeline.update()
        self.toolrow.arrange()
    def go_time(self):
        try:nums=[int(i) for i in self.entry.text().replace(';',':').split(':')]
        except ValueError:self.entry.setText(tc(self.f,self.p['fps']));return self.notify('Type a time as HH:MM:SS:FF or a frame number.')
        f=nums[0] if len(nums)==1 else sum(n*m for n,m in zip(reversed(nums),[1,self.p['fps'],60*self.p['fps'],3600*self.p['fps']]))
        self.setFocus();self.seek(f)
    def choose(self,m):
        if m in ('select','razor'):self.mode(m=='razor')
        else:self.set_tool(m)
    def ripple(self,side):
        c=self.current()
        if c and c['at']<=self.f<c['at']+c['length']:
            self.op('ripple_trim',side=side,delta=self.f-c['at'] if side=='left' else c['at']+c['length']-self.f)
    def lock(self,t):
        self.commit(dict(self.p,locked=sorted(set(self.p.get('locked',[]))^{t})))
    def set_tool(self,mode):
        self.mode(False)
        self.trim_mode=mode
        workspace.activate(self,mode)
        self.tool.setText(mode.replace('_',' ').capitalize()+' tool')
    def tool_cursor(self):
        self.timeline.setCursor(Qt.OpenHandCursor if self.trim_mode=='hand' else cursor(self.trim_mode or 'razor') if self.trim_mode or self.razor else Qt.ArrowCursor)
    def mode(self,razor,switch=False):
        if not switch:self.trim_mode=None
        self.razor=razor
        workspace.activate(self,self.trim_mode or ('razor' if razor else 'select'))
        if switch:self.snap=not self.snap
        self.snap_button.setChecked(self.snap)
        self.tool.setText(('Razor' if razor else 'Select')+' tool   •   Snapping '+('on' if self.snap else 'off'))
    def zoom(self,z):
        self.timeline.setzoom(self.timeline.zoom*z)
    def stop(self):
        self.until=None;self.play.stop();self.sp.stop()
        self.pplay.setIcon(icon('play'));self.splay.setIcon(icon('play'))
    def key_point(self,forward):
        """Go to the next or previous keyframe of the selected clips, or of the whole sequence."""
        frames={c['at']+int(f)-c['start'] for c in self.chosen() or self.p['clips'] for v in c.get('keys',{}).values() for f in v if 0<=int(f)-c['start']<c['length']}
        f=min((v for v in frames if v>self.f),default=None) if forward else max((v for v in frames if v<self.f),default=None)
        self.seek(f) if f is not None else self.notify('No more keyframes in this direction.',1500)
    def shuttle(self,reverse):
        if self.recorder.active:return self.recorder.toggle()
        self.stop();self.play.play(self.p,self.f,reverse)
        if self.play.running:self.pplay.setIcon(icon('pause'))
    def toggle(self,source=False):
        if self.recorder.active:return self.recorder.toggle() # Space ends a recording.
        if self.recorder.state=='testing':self.recorder.end_test()
        player=self.sp if source else self.play
        was=player.running
        self.stop()
        if not was and (not source or self.source_project):
            (self.splay if source else self.pplay).setIcon(icon('pause'))
            player.play(self.source_project if source else self.p,self.sf if source else self.f)
    def advance(self,f):
        if self.until is not None and f>=self.until:
            f=self.until-1;self.stop()
        if self.f==f:return
        self.display(f)
    def play_range(self,a,b):
        """Play from a and stop before b."""
        self.seek(a);self.toggle();self.until=b
    def display(self,f):
        old,self.f=self.f,f
        text=tc(f,self.p['fps'])
        self.time.setText(text)
        if not self.entry.hasFocus():self.entry.setText(text)
        self.slider.blockSignals(True);self.slider.setValue(f);self.slider.blockSignals(False)
        moving=bool(self.play.running)
        if moving and self.recorder.state!='recording':self.timeline.reveal(f) # A recording follows in its own way.
        self.timeline.playhead(old,f);self.timeline.bar.update()
        self.inspect.refresh(moving)
        if self.motion.isVisible():self.motion.update()
        self.play.request(self.shown(),f,self.preview_width(moving))
        self.program.update();self.coding.tick();self.flat.tick();self.shaders.tick()
    def width_for(self,screen,player,choice,moving):
        """Paused pictures are drawn at the exact pixels of the monitor. Only Auto playback adapts to the computer."""
        full=self.p['w'];need=min(full,max((v.need() for v in (screen,screen.large) if v),default=full))
        if not moving:return max(1,min(need,limits.preview) if not choice and not screen.zoom else need)
        if choice:return max(1,round(full/2**(choice-1)))
        return max(1,min(need,limits.play,player.adaptive(need)))
    def preview_width(self,moving=False):return self.width_for(self.program,self.play,self.quality.currentIndex(),moving)
    def refit(self):
        """The monitor changed its size or zoom."""
        if not self.play.running and getattr(self,'refit_timer',None):self.refit_timer.start(60)
    def report(self,source=False):
        """Tell what is really shown. Nothing here is estimated."""
        player,screen,label=(self.sp,self.sourceScreen,self.sdrops) if source else (self.play,self.program,self.drops)
        w,h=player.last_size;skipped=player.skips;label.setText(f'{w} × {h}'+(f'   {skipped} dropped' if skipped else ''));label.setStyleSheet('color:#ffb35c' if skipped else '')
        if screen.stats or screen.large:
            gap=1000/rate(self.p);shown=f'{player.speed():.1f} of {rate(self.p):.4g} fps' if player.drawn>1 else 'Paused'
            screen.info=f'{w} × {h}   zoom {screen.percent()} %\n{shown}   {skipped} dropped\n{player.cost:.1f} ms per picture of {gap:.1f} ms\n{player.renderer.device} decode   {player.renderer.compositor}'
            if screen.large:screen.large.info=screen.info
        label.parentWidget().arrange()
    def preview(self,draft):
        """Show an uncommitted edit in the monitor. None returns to the project."""
        self.draft=draft
        self.play.request(self.shown(),self.f,min(960,self.preview_width()) if draft else self.preview_width());self.program.update()
    alone=None;_alone=(None,None)
    def shown(self):
        """What the monitor draws. One layer can be shown alone. The project and exports never change by that."""
        p=self.draft or self.p
        if not self.alone:return p
        layer=next((v for v in p.get('layers',[]) if v['id']==self.alone),None)
        if not layer:self.alone=None;return p
        if self._alone[0] is not p or self._alone[1]!=self.alone:self._alone=(p,self.alone);self._alone_view=dict(p,layers=[dict(layer,enabled=True)],clips=[],captions=[])
        return self._alone_view
    def isolate(self,key=None):
        self.alone=key;self.play.request(self.shown(),self.f,self.preview_width());self.program.update();self.notify('Only this layer is shown in the monitor. The project and exports stay as they are.' if key else 'All layers are shown.')
    def scrub(self,f):
        """Move the playhead by hand and hear the place."""
        old=self.f;self.seek(f)
        if self.f!=old and SET.value('scrub018',1,int) and not os.environ.get('HOSHI_TEST'):self.scrubber.at(self.p,self.f)
    def seek(self,f):
        if self.recorder.blocks():return self.notify('Stop the recording before you move the playhead.',2500)
        self.stop();self.display(max(0,min(f,end(self.p))))
    def sadvance(self,f):
        if self.source_project:
            self.sf=max(0,min(f,end(self.source_project)-1))
            self.stime.setText(tc(self.sf,self.p['fps']))
            self.sslider.setValue(self.sf)
            self.sp.request(self.source_project,self.sf,self.width_for(self.sourceScreen,self.sp,self.squality.currentIndex(),bool(self.sp.running)))
    def sseek(self,f):
        self.stop();self.sadvance(f)
    def source(self,item,*_):
        self.source_project=None
        k=item.data(Qt.UserRole) if item else None
        if k not in self.p['media']:self.source_id=None;editing.marked(self);return
        m=self.p['media'][k]
        self.source_id=k
        if m.get('width',0)>=3840 or m.get('codec') in ('hevc','av1'):self.statusBar().showMessage('Demanding footage. A preview proxy plays more smoothly   (Render → Build preview proxy)',4500)
        self.source_project=dict(self.p,solo=[],layers=[],tones=[],captions=[],clips=[clip(self.p,k,'A1' if m['kind']=='audio' else 'V1',0)],mute=[])
        a,b=self.source_marks.get(k,(0,m['frames']));self.source_in,self.source_out=(a,b) if 0<=a<b<=m['frames'] else (0,m['frames'])
        self.source_title.setText('Source')
        self.source_total.setText(tc(m['frames'],self.p['fps']))
        self.sslider.setMaximum(m['frames']-1);editing.marked(self)
        self.sseek(self.source_in)
    def current(self):
        return next((c for c in self.p['clips'] if c['id']==self.sel),None)
    def selection(self):
        return self.group|({self.sel} if self.sel else set())
    def select(self,key,group=None):
        self.sel=key;self.group=set(group or ())
        self.layer_active=False
        self.fx.reload();self.grader.refresh();self.inspect.refresh()
        self.timeline.update();self.program.update()
    def pick_layer(self):
        """A title or canvas layer is the active item."""
        self.sel=None;self.group=set();self.layer_active=bool(self.canvas.current())
        self.motion_studio.refresh();self.fx.reload();self.inspect.refresh();self.texts_panel.refresh();self.timeline.update();self.program.update()
    def show_status(self):
        self.format_button.setText(self.format_text())
        self.status.setText(f"{'Unsaved changes' if self.dirty else 'Saved'}   •   {self.p['w']} × {self.p['h']}   •   {rate(self.p):.4g} fps   •   {getattr(self,'note','')}")
    def sync(self):
        self.stop()
        sid=sequences.identity(self.p)
        if getattr(self,'last_sid',sid)!=sid:
            self.f=0;self.inpoint=0;self.outpoint=None;self.sel=None;self.layer_active=False
        self.last_sid=sid
        self.tabs.blockSignals(True)
        while self.tabs.count():self.tabs.removeTab(0)
        for key,name in sequences.items(self.p):
            idx=self.tabs.addTab(name);self.tabs.setTabData(idx,key)
            if key==sid:self.tabs.setCurrentIndex(idx)
        self.tabs.setVisible(self.tabs.count()>1)
        self.tabs.blockSignals(False)
        self.seq.setWindowTitle('Timeline   •   '+sequences.title(self.p))
        self.program_title.setText('Program   •   '+sequences.title(self.p))
        self.media_browser.fill()
        self.inpoint=min(self.inpoint,max(0,end(self.p)-1))
        if self.outpoint and self.outpoint>end(self.p):self.outpoint=None
        self.subtitles.refresh();self.mixer.refresh()
        self.canvas.refresh();self.coding.refresh();self.flat.refresh();self.shaders.refresh();self.lab.refresh();self.motion.update();self.texts_panel.refresh()
        if self.insights.isVisible() or not self.context.toPlainText():
            from bridge.context import summary
            self.context.setPlainText(json.dumps(summary(self.p,self.live.revision,self.live.history,max(0,self.live.revision-3)),indent=2))
        ids={c['id'] for c in self.p['clips']};layer=self.layer_active and self.canvas.current()
        self.select(self.sel if self.sel in ids else None,self.group&ids)
        if layer:self.pick_layer()
        self.program_total.setText(tc(end(self.p),self.p['fps']))
        for target,kind in [(self.video_target,'V'),(self.audio_target,'A')]:
            previous=target.currentText()
            target.clear();target.addItems([t for t in tracks(self.p) if t.startswith(kind)]+['Off'])
            target.setCurrentText(previous if target.findText(previous)>=0 else kind+'1')
        self.slider.setMaximum(end(self.p))
        self.timeline.sync();self.seek(self.f)
        self.show_status();self.title();self.voice_panel.refresh()
    def commit(self,p,source='editor'):
        agent=source.startswith('MCP')
        if agent:self.director_panel.work.guard() # Every route of an agent ends here.
        if self.recorder.blocks():raise ValueError('A recording is running. Stop or cancel it first.')
        guard(self.p,p)
        verified(p)
        self.live.changed(self.p,p,source)
        self.history=(self.history+[self.p])[-80:]
        self.future=[]
        self.draft=None;self.p=p;self.dirty=True;self.sync()
        if agent:self.director_panel.work.edits+=self.director_panel.work.running()
    def undo(self,redo=False,source='editor'):
        if self.recorder.active:return self.notify('Stop the recording first.',2500)
        src,dst=(self.future,self.history) if redo else (self.history,self.future)
        if src:
            self.live.changed(self.p,src[-1],source+' redo' if redo else source+' undo')
            dst.append(self.p);self.draft=None;q=src.pop();self.p=dict(q,script=self.p['script']) if 'script' in self.p and self.p.get('sid')==q.get('sid') and q.get('script') is not self.p['script'] else q;self.dirty=True;self.sync()
        else:self.notify('Nothing to '+('redo.' if redo else 'undo.'),2000)
    def op(self,action,**kw):
        self.apply([dict(action=action,id=self.sel,**kw)])
    def apply(self,ops,keep=True):
        """One undoable, validated transaction. Problems are explained instead of raised."""
        try:self.commit(edit(self.p,ops));return True
        except ValueError as exc:self.notify(str(exc));self.select(self.sel,self.group);self.preview(None)
    # Timeline commands ------------------------------------------------------
    def chosen(self):return [c for c in self.p['clips'] if c['id'] in self.selection()]
    def split(self,targets=None,at=None,extra=()):
        """Cut at the playhead, or cut the given clips and layers at a frame."""
        aimed=targets is not None;at=self.f if at is None else at
        inside=lambda c:c['at']<at<c['at']+c['length']
        if not aimed:
            targets=[c for c in self.chosen() if inside(c)]
            if not self.selection() and not self.layer_active:targets=[c for c in self.p['clips'] if inside(c) and c['track'] not in self.p.get('locked',[])]
        seen=set();ops=list(extra)
        for c in targets:
            if inside(c) and c.get('link',c['id']) not in seen:seen.add(c.get('link',c['id']));ops.append(dict(action='split',id=c['id'],at=at))
        if not aimed and not self.sel:
            v=self.canvas.current() if self.layer_active else None
            ops+=[dict(action='layer',mode='split',id=i['id'],frame=at) for i in ([v] if v else [] if self.layer_active else self.p.get('layers',[])) if inside(i)]
        if ops:self.apply(ops)
        else:
            short=not aimed and any(c['at']==at and c['length']==1 for c in self.chosen() or self.p['clips'])
            self.notify('This clip is one frame long. It cannot be cut.' if short else 'The playhead is on a cut or beside the clip. Move it inside a clip or title, or click with the blade (C).')
    def split_all(self):
        """Cut every unlocked track at the playhead, whatever is selected."""
        at=self.f;inside=lambda v:v['at']<at<v['at']+v['length']
        clips=[c for c in self.p['clips'] if c['track'] not in self.p.get('locked',[]) and inside(c)]
        self.split(clips,at,[dict(action='layer',mode='split',id=v['id'],frame=at) for v in self.p.get('layers',[]) if v['kind']!='Group' and inside(v)])
    def gap_at(self,track,f):
        """The empty stretch before a clip on a track: (track, first frame, length), or None."""
        rows=[c for c in self.p['clips'] if c['track']==track]
        if track in self.p.get('locked',[]) or any(c['at']<=f<c['at']+c['length'] for c in rows):return None
        after=min((c['at'] for c in rows if c['at']>f),default=None);before=max((c['at']+c['length'] for c in rows if c['at']+c['length']<=f),default=0)
        return (track,before,after-before) if after is not None and after>before else None
    def close_gap(self,gap):
        """Move everything behind a gap on its track, with linked sound."""
        track,at,n=gap;self.apply([dict(action='shift_group',ids=[c['id'] for c in self.p['clips'] if c['track']==track and c['at']>=at+n],delta=-n)])
    def close_gaps(self):
        """Remove the stretches where no track has anything. Clips and layers keep their timing to each other."""
        items=[*self.p['clips'],*self.p.get('layers',[]),*self.p.get('tones',[])];last=0;gaps=[]
        for a,b in sorted((v['at'],v['at']+v['length']) for v in items):
            if a>last:gaps.append((last,a-last))
            last=max(last,b)
        if not gaps:return self.notify('There is no empty stretch across all tracks.')
        ops=[]
        for at,n in reversed(gaps):
            ids=[c['id'] for c in self.p['clips'] if c['at']>=at+n]
            if ids:ops.append(dict(action='shift_group',ids=ids,delta=-n))
        back=lambda v:v['at']-sum(n for at,n in gaps if v['at']>=at+n)
        ops+=[dict(action=k,mode='set',id=v['id'],properties=dict(at=back(v))) for k,rows in (('layer',self.p.get('layers',[])),('tone',self.p.get('tones',[]))) for v in rows if back(v)!=v['at']]
        if self.apply(ops):self.notify(f"{len(gaps)} {'gap' if len(gaps)==1 else 'gaps'} closed.",2500)
    def snap_dialog(self):
        n,ok=QInputDialog.getInt(self,'Snapping distance','How close an edge must be to jump, in pixels',self.snap_distance,2,30)
        if ok:self.snap_distance=n;SET.setValue('snap019',n)
    def delete(self):
        if self.layer_active:return self.canvas.remove()
        if not self.selection():return self.notify('Select something on the timeline first.',2500)
        if self.magnetic:
            seen=set();ops=[]
            for c in sorted(self.chosen(),key=lambda c:-c['at']):
                if c.get('link',c['id']) not in seen:seen.add(c.get('link',c['id']));ops.append(dict(action='ripple',id=c['id']))
            return self.apply(ops)
        self.apply([dict(action='delete_group',ids=list(self.selection()))])
    def copy(self):
        chosen=self.selection();links={c['link'] for c in self.chosen() if c.get('link')}
        self.clipboard=deepcopy([c for c in self.p['clips'] if c['id'] in chosen or c.get('link') in links])
        if not self.clipboard:self.notify('Select clips to copy.',2500)
        return bool(self.clipboard)
    def cut(self):
        if self.copy():self.delete()
    def paste(self,at=None):
        """Place copied clips at the playhead, or in the next space that fits all of them."""
        at=self.f if at is None else at
        clips=[c for c in self.clipboard if c['media'] in self.p['media']]
        if not clips:return self.notify('Copy a clip first.',2500)
        if any(c['track'] not in tracks(self.p) for c in clips):return self.notify('This sequence does not have the tracks used by the copied clips. Add them first.')
        from timeline import room
        first=min(c['at'] for c in clips);spot=room(self.p,[(c['track'],c['at']-first,c['length']) for c in clips],at)
        old={c['id'] for c in self.p['clips']}
        if self.apply([dict(action='paste',clips=clips,at=spot)]):
            fresh=[c['id'] for c in self.p['clips'] if c['id'] not in old];self.select(fresh[0],fresh)
            if spot!=at:self.notify('Placed in the next free space at '+tc(spot,self.p['fps'])+'.')
    def duplicate(self):
        keep=self.clipboard
        if self.copy():self.paste(max(c['at']+c['length'] for c in self.clipboard))
        self.clipboard=keep
    def select_all(self):
        ids=[c['id'] for c in self.p['clips']];self.select(ids[0] if ids else None,ids)
    def label(self,color):self.bulk(do='label',color=color)
    def bulk(self,ids=None,**change):
        """One change for all selected clips, as one undo step. Says which clips could not take it."""
        from engine import bulk
        ids=list(ids or self.selection())
        if not ids:self.notify('Select one or more clips on the timeline first.');return False
        try:ops,skipped=bulk.plan(self.p,ids,change)
        except ValueError as exc:self.notify(str(exc));return False
        short=[s['id'] for s in skipped if 'source handles' in s['reason']] if change.get('do')=='add' and 'hold' not in change else []
        if short:
            # No spare frames beyond the cut: keep the edge frame standing there, and say so.
            more,rest=bulk.plan(self.p,short,change|{'hold':True})
            if more:ops=ops+more;skipped=[s for s in skipped if s['id'] not in short]+rest
        done=bool(ops) and self.apply(ops)
        if done and short and not skipped:self.notify('The source has no spare frames at '+(f'{len(short)} cuts' if len(short)>1 else 'this cut')+'. The edge frame stands still during the transition. Trim the clips to avoid that.',7000)
        if skipped:self.notify((f"Changed {len({o['id'] for o in ops})} clips. " if ops else 'Nothing changed. ')+bulk.explain(skipped),7000)
        return done
    def copy_look(self):
        from engine import bulk
        c=self.current()
        if not c:return self.notify('Select the clip to copy from.')
        self.copied=bulk.look(c);self.notify('Copied. Select one or more clips and paste attributes or effects.',2500)
    def paste_look(self,ask=False,parts=None):
        if not self.copied:return self.notify('Copy the attributes of a clip first.')
        if ask:
            parts=self.pick_parts('Paste selected attributes','Paste to the selected clips')
            if not parts:return
        self.bulk(do='paste',look=self.copied,**({'parts':parts} if parts else {}))
    def pick_parts(self,title,action):
        from engine import bulk
        d=QDialog(self);d.setWindowTitle(title);l=QVBoxLayout(d);l.setContentsMargins(18,14,18,14);names={'effects':'Effects','color':'Color and grade','transform':'Position, scale, rotation and crop','opacity':'Opacity and blur','fades':'Fades','sound':'Volume, pan and audio effects','mask':'Mask','transition':'Transition','label':'Color label'};rows={}
        for k in bulk.PARTS:rows[k]=QCheckBox(names[k]);rows[k].setChecked(k not in ('mask','transition','label'));l.addWidget(rows[k])
        l.addWidget(box(None,btn('Cancel',d.reject),btn(action,d.accept,'primary')));return [k for k,b in rows.items() if b.isChecked()] if d.exec() else []
    def look_presets(self):
        try:v=json.loads(SET.value('looks017','{}'));return v if isinstance(v,dict) else {}
        except (TypeError,ValueError):return {}
    def save_look(self,name=None):
        from engine import bulk
        c=self.current()
        if not c:return self.notify('Select a clip first.')
        if name is None:
            name,ok=QInputDialog.getText(self,'Save effect preset','Name of this preset')
            if not ok:return
        name=str(name).strip()[:40]
        if not name:return self.notify('Give the preset a name.')
        keep=bulk.look(c);keep={k:v for k,v in keep.items() if k in ('effects','grade','brightness','contrast','saturation','audio_fx','of')}
        SET.setValue('looks017',json.dumps(self.look_presets()|{name:keep}));self.notify('Preset saved: '+name,2500)
    def apply_look(self,name,ids=None):
        look=self.look_presets().get(name)
        if not look:raise ValueError('Presets: '+(', '.join(self.look_presets()) or 'none')+'.')
        return self.bulk(ids,do='paste',look=look,parts=['effects','color'] if look.get('of')!='sound' else ['sound'])
    def drop_look(self,name):SET.setValue('looks017',json.dumps({k:v for k,v in self.look_presets().items() if k!=name}))
    def add_track(self,kind):
        self.op('track',mode='add',track=next(kind+str(n) for n in range(1,1000) if kind+str(n) not in tracks(self.p)))
    def rename_track(self,t):
        name,ok=QInputDialog.getText(self,'Rename track '+t,'Name',text=self.p.get('names',{}).get(t,''))
        if ok:self.op('track',mode='rename',track=t,name=name.strip()[:36])
    def keyframe(self,key,toggle=False):
        """Set a key from the shown value. The inspector button also removes a key that is already here."""
        c=self.current()
        if not c:return
        value=self.controls[key].value();value=int(value) if float(value).is_integer() else round(value,3)
        here=str(self.f-c['at']+c['start']) in c.get('keys',{}).get(key,{})
        remove=toggle and here or bool(QApplication.keyboardModifiers() & Qt.ShiftModifier)
        self.op('keyframe',key=key,at=self.f,value=None if remove else value)
    def volume(self,t,n):
        p=deepcopy(self.p)
        if t=='master':p['master']=n
        else:p['volumes'][t]=n
        self.commit(p)
    def marker(self):
        if self.f not in self.p['markers']:self.commit(dict(self.p,markers=self.p['markers']+[self.f]))
    def mute(self,t):
        self.commit(dict(self.p,mute=list(set(self.p['mute'])^{t})))
    def plugin(self):
        name=QFileDialog.getOpenFileName(self,'Apply grade','plugins','Grade (*.hoshiplugin)')[0]
        if name:
            data=json.loads(Path(name).read_bytes())
            if data['api']!=1 or not data['grade'].keys()<={'contrast','brightness','saturation'}:raise ValueError('Unsupported grade')
            self.commit(edit(self.p,[dict(action='set',id=self.sel,key=k,value=v) for k,v in data['grade'].items()]))
    def files(self,audio_only=False):
        self.import_files(QFileDialog.getOpenFileNames(self,'Import only the sound of these files' if audio_only else 'Import media','','Media ('+' '.join('*'+i for i in MEDIA)+')')[0],audio_only=audio_only)
    def folder_dialog(self):
        folder=QFileDialog.getExistingDirectory(self,'Import all media in a folder')
        if folder:
            found=services.expand([folder])
            if not found:return self.notify('That folder has no supported media files.')
            self.import_files(found,folder=Path(folder).name)
    def format_text(self):
        from engine.format import aspect
        p=self.p;return f"{p['w']} × {p['h']}   •   {aspect(p['w'],p['h'])}   •   {rate(p):.5g} fps"
    def show_exports(self):
        """Bring the list of exports to the front, beside the properties unless the user placed it elsewhere."""
        d=self.exports_dock
        self.panels.open(d)
    def format_dialog(self):
        from format_ui import FormatPanel
        self.stop();self.format_panel=FormatPanel(self);self.format_panel.open_at(self.format_button)
    def separate_audio(self):
        c=self.current()
        if not c:return self.notify('Select a video clip with sound first.')
        key=services.separate(self,c['id'])
        if key:self.select(key);self.notify('The sound is now a clip of its own. Move or edit it freely.')
    def checkpoint_dialog(self):
        from engine import checkpoints
        d=QDialog(self);d.setWindowTitle('Checkpoints');d.resize(460,360);l=QVBoxLayout(d);about=QLabel('A checkpoint is a full copy of this project next to its file. Restoring one keeps your present state as another checkpoint.');about.setWordWrap(True);about.setObjectName('muted');items=QListWidget();name=QLineEdit(placeholderText='Name of the new checkpoint')
        def fill():
            items.clear()
            for v in checkpoints.items(self.path):i=QListWidgetItem(f"{v['id'][6:8]}.{v['id'][4:6]}.{v['id'][:4]}  {v['id'][9:11]}:{v['id'][11:13]}   {v['label']}",items);i.setData(Qt.UserRole,v['id'])
        def make():checkpoints.create(self.path,self.p,name.text() or 'Checkpoint');name.clear();fill()
        def back():
            if items.currentItem():services.restore_checkpoint(self,items.currentItem().data(Qt.UserRole));d.accept();self.notify('Checkpoint restored. Undo returns to the earlier state.')
        for w in (about,box(name,btn('Create',make,'primary')),items,box(btn('Restore',back),None,btn('Close',d.accept))):l.addWidget(w)
        fill();d.exec()
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        self.import_files([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
    @staticmethod
    def gather(names,fps,audio_only=False):
        """Read each file on its own, so one bad file cannot stop the others."""
        good,bad=[],[]
        for name in names:
            try:
                m=probe(name,fps,not audio_only);quiet=m.pop('unheard','');good.append(m)
                if quiet:bad.append(Refused(name,'Imported without sound. '+quiet,kept=True))
            except Exception as exc:
                plain=type(exc) is ValueError # Decoder errors also derive from ValueError.
                if not plain:log.LOG.warning('Import failed for a %s file: %s',Path(name).suffix,type(exc).__name__)
                bad.append(Refused(name,str(exc) if plain else 'The file was not found.' if isinstance(exc,FileNotFoundError) else 'The file is damaged or not a supported format.'))
        return good,bad
    def add_fonts(self,names):
        from engine import fonts
        from fields import Font
        good,bad=[],[]
        for n in names:
            try:good.append(fonts.add(n))
            except (ValueError,OSError) as exc:bad.append(f'{Path(n).name}: {exc}')
        Font.refresh();self.notify('Added '+', '.join(good) if good else bad[0],6000)
    def import_files(self,names,drop=None,audio_only=False,folder=''):
        if not names:return
        fps=rate(self.p);sid=sequences.identity(self.p);letters=[n for n in names if Path(n).suffix.lower() in ('.ttf','.otf')];names=[n for n in names if n not in letters]
        if letters:self.add_fonts(letters)
        kits=[n for n in names if Path(n).suffix.lower()=='.hoshiasset'];names=[n for n in names if n not in kits]
        if kits:self.panels.open(self.assets_dock);self.assets.load(kits)
        if not names:return
        self.statusBar().showMessage(f'Importing {len(names)} file(s)…')
        self.background(lambda:self.gather(services.expand(names),fps,audio_only),lambda r:self.imported(*r,drop if sid==sequences.identity(self.p) else None,fps,audio_only,folder))
    def load(self,names):
        """Import and wait. Used by scripts and tests."""
        if names:self.imported(*self.gather(names,rate(self.p)))
    def imported(self,good,bad,drop=None,fps=None,audio_only=False,folder='',source='editor'):
        """Add read files to the library. Returns their media IDs."""
        self.statusBar().clearMessage()
        if audio_only:bad=bad+[(Path(m['path']).name,'This file has no sound.') for m in good if not m['audio']];good=[m for m in good if m['audio']]
        if fps and fps!=rate(self.p):
            for m in good:m['frames']=max(1,round(m['frames']*rate(self.p)/fps))
        p=self.p;after,ids=services.add_media(p,good,audio_only,folder);media={k:m for k,m in after['media'].items() if k not in p['media']}
        first=next((m for m in media.values() if m['kind']=='video'),None)
        if first and p.get('match_first') and not p['clips']:
            w,h=first['width'],first['height']
            fps=round(first['rate'])
            if 64<=min(w,h) and max(w,h)<=4096 and w%2==h%2==0 and 1<=fps<=120:
                p=dict(p,w=w,h=h,fps=fps,ntsc=fps in (24,30,60,120) and abs(first['rate']-fps*1000/1001)<.003,match_first=False)
                scale=rate(p)/rate(self.p)
                resize=lambda m:dict(m,frames=max(1,round(m['frames']*scale))) if m['kind']!='image' else dict(m,frames=round(5*rate(p)))
                media={k:probe(m['path'],rate(p)) if Path(m['path']).is_file() else resize(m) for k,m in (p['media']|media).items()}
            else:self.notify('The first video has an unusual size or frame rate. The project keeps its own settings.')
        if media:self.commit(dict(p,media=p['media']|media),source)
        self.proxy_scan()
        if drop and ids:self.place(ids,*drop,source)
        if bad:
            text=f'Imported {len(good)} of {len(good)+len(bad)} files.\n\n'+'\n'.join(f'{n}: {why}' for n,why in bad[:8])+(f'\n…and {len(bad)-8} more' if len(bad)>8 else '')
            lost=[b for b in bad if getattr(b,'ways',None) and not b.kept and not audio_only]
            if good or source!='editor' or lost:self.notify(text,9000)
            else:error(text)
            if lost and source=='editor':self.refused(text,lost,drop)
        elif good and not media and not drop:self.notify('This media is already in the project.',3000)
        return ids
    def refused(self,text,lost,drop=None):
        """Say why a file was not imported and offer what can be done about it."""
        from media_ui import Refusal
        self.refusal=Refusal(self,'\n\n'.join(f'{n}\n{why}' for n,why in lost[:6]),lost,drop);self.refusal.show()
    def add(self):
        if self.source_id in self.p['media']:self.append([self.source_id])
    def add_selected(self):self.append(self.media_browser.chosen())
    def append(self,ids):
        """Add after the last clip on the main tracks."""
        if not ids:return self.notify('Select media in the library first.')
        self.place(ids,None,max([0]+[c['at']+c['length'] for c in self.p['clips'] if c['track'] in (('A1',) if self.p['media'][ids[0]]['kind']=='audio' else ('V1',))]))
    def place(self,ids,track,at,source='editor',part=None):
        """Put media on the timeline without covering anything. Returns why it was not possible, or None."""
        from timeline import landing
        p=self.p;first=None
        try:
            for k in ids:
                spot=landing(p,k,track or ('A1' if p['media'][k]['kind']=='audio' else 'V1'),at,part=part)
                if not spot:raise ValueError('That track is locked. Unlock it or choose another one.')
                p=edit(p,[dict(action='append',media=k,track=spot[0],audio_track=spot[1],at=spot[2],part='audio' if spot[0][0]=='A' and p['media'][k]['kind']!='audio' else None)])
                clip_=next(c for c in reversed(p['clips']) if c['track']==spot[0] and c['at']==spot[2]);first=first or clip_
                at=clip_['at']+clip_['length']
        except ValueError as exc:self.notify(str(exc));return str(exc)
        self.sel=first['id'];self.group=set();self.layer_active=False
        self.commit(p,source);self.seek(first['at'])
    def place_range(self,v,track,at,source='editor'):
        """Put a marked source range on free timeline space."""
        from timeline import landing
        if v['media'] not in self.p['media']:return
        spot=landing(self.p,v['media'],track,at,v['length'],v.get('part'))
        if not spot:return self.notify('That track is locked, or the file has no '+('sound.' if v.get('part')=='audio' else 'picture.'))
        targets=[t for t in spot[:2] if t];before={c['id'] for c in self.p['clips']}
        try:p=edit(self.p,[dict(action='overwrite',targets=targets,media=v['media'],start=v['start'],length=v['length'],at=spot[2],only=True)])
        except ValueError as exc:return self.notify(str(exc))
        first=next(c for c in p['clips'] if c['id'] not in before);self.sel=first['id'];self.group=set();self.layer_active=False;self.commit(p,source);self.seek(first['at'])
    def insert_media(self,k,t,at,part=None):
        p=edit(self.p,[dict(action='append',media=k,track=t,at=at,part=part)])
        self.sel=p['clips'][len(self.p['clips'])]['id']
        self.commit(p);self.seek(at)
    def remove_media(self,ids):
        """Take media out of the project. Source files are never touched."""
        used=sum(c['media'] in ids for body in (self.p,*self.p.get('sequences',{}).values()) for c in body['clips'])
        if used and QMessageBox.question(self,'Remove from project',f'{used} timeline clip(s) use this media and will be removed too. Your source files stay on disk. Continue?')!=QMessageBox.Yes:return
        self.apply([dict(action='remove_media',media=k,clips=True) for k in ids])
    def clear_recovery(self):
        recovery=Path(str(self.path)+'.recovery')
        if recovery.is_file():
            try:read(recovery)
            except Exception:return
            recovery.unlink()
    def auto(self):
        if self.dirty:
            try:save(str(self.path)+'.recovery',self.p);self.live.written(str(self.path)+'.recovery')
            except Exception as e:log.record(e,'Autosave failed');self.notify('Autosave failed. '+log.explain(e),9000)
    def save(self,copy=False,path=None):
        path=path or (file_name(self,'Save As',EXT) if copy else self.path)
        if not path:return False
        save(path,self.p);moved=path!=self.path
        self.path=path;remember(path)
        if moved:self.live.moved(copy=True)
        self.live.written(path)
        self.clear_recovery()
        index_project(self.p,path);self.dirty=False;self.refresh_cover();self.sync()
        self.statusBar().showMessage('Saved '+path.name,3000)
        return True
    def toggle_proxy(self):
        self.proxy_on=not self.proxy_on
        proxies=self.proxies.copy() if self.proxy_on else {}
        for player in (self.play,self.sp):
            player.configure(SET.value('decoder','CPU'))
            player.pool.submit(setattr,player.renderer,'proxies',proxies)
        self.seek(self.f);self.sseek(self.sf)
        self.statusBar().showMessage(f'Preview proxies enabled for {len(proxies)} file(s)' if proxies else 'Previewing originals',6000)
    def performance(self):
        from performance import Performance
        Performance(self,SET,self).exec()
    def limits_changed(self):
        for player in (self.play,self.sp):player.configure(SET.value('decoder','CPU'))
        self.flush();self.seek(self.f);self.proxy_scan()
    def flush(self):
        for player in (self.play,self.sp):player.flush()
        self.timeline.strips.refresh();self.timeline.update()
    def drop_proxies(self):
        """Stop using and building proxies, so their files can be deleted."""
        self.proxy_queue=[];self.proxy_stop.set()
        self.proxies={};self.proxy_on=True;self.toggle_proxy()
        for player in (self.play,self.sp):player.pool.submit(player.renderer.decoder.cache_clear).result(10)
    def proxy_scan(self):
        """Queue automatic proxies for demanding video, one at a time."""
        if not limits.auto_proxy:self.proxy_queue=[];return
        for m in self.p['media'].values():
            if m['kind']=='video' and not m.get('alpha') and max(m['width'],m['height'])>limits.proxy and m['path'] not in self.proxies and m['path'] not in self.proxy_queue and m['path'] not in self.proxy_failed:self.proxy_queue.append(m['path'])
    def hold_proxy(self):
        """Work the user started goes before an automatic proxy."""
        if self.proxy_job:self.proxy_queue.insert(0,self.proxy_job[0]);self.proxy_stop.set()
    def proxy_step(self):
        from engine.proxy import make
        from engine.resources import trim
        if self.proxy_job and self.proxy_job[1].done():
            path,job=self.proxy_job;self.proxy_job=None
            try:output=job.result()
            except Exception as exc:output=None;log.record(exc,'Automatic proxy failed')
            if output:
                self.proxies[path]=output;self.proxy_due=True
                trim(Path(output).parent,limits.disk,self.proxies.values())
            elif not self.proxy_stop.is_set():self.proxy_failed.add(path)
        if self.proxy_due and not self.play.running and not self.draft:self.proxy_due=False;self.proxy_on=False;self.toggle_proxy()
        if self.proxy_queue and not self.proxy_job and not jobs().active() and not self.play.running:
            path=self.proxy_queue.pop(0)
            if not Path(path).is_file():return
            self.proxy_stop=threading.Event()
            self.proxy_job=(path,self.jobs.submit(make,path,cadence(self.p),1280,'h264_mf',proxies_folder(),self.proxy_stop,lambda n:None))
    def proxy(self):
        if self.source_id not in self.p['media']:return
        if self.p['media'][self.source_id]['kind']!='video':return error('Select a video first.')
        value,ok=QInputDialog.getItem(self,'Build proxy','Long edge in pixels',['720','480','960','1280'],0,False)
        if ok:self.hold_proxy();services.start_proxy(self,self.source_id,int(value));self.notify('The proxy is built in the background. See the status at the bottom.')
    def decoder_dialog(self):
        mode,ok=QInputDialog.getItem(self,'Preview acceleration','Decoder for both monitors (automatic retries CPU)',['Auto','CPU','cuda','d3d11va'],0,False)
        if ok:
            SET.setValue('decoder',mode)
            for player in (self.play,self.sp):player.configure(mode)
            self.seek(self.f);self.sseek(self.sf)
    def encoders(self):
        from engine.encoders import probe_encoders
        if self.probing or jobs().active():return
        self.notify('Encoding short test clips on the available devices…')
        self.probing=self.tasks.submit(probe_encoders)
    def first_steps(self):
        from firststeps import Steps
        Steps(self).exec()
    def collect(self):
        """Copy the project with everything it uses into one new folder."""
        import services
        from engine import collect as C
        from projects import valid_name
        p=self.p
        def ask(todo):
            size=todo['size'];text=f"{len(todo['files'])} files and {len(todo['fonts'])} fonts, {size/2**30:.2f} GB.\n\n"+(f"Missing and left out: {', '.join(todo['missing'][:6])}\n\n" if todo['missing'] else '')+(f"Fonts that are not installed here: {', '.join(todo['missing_fonts'][:6])}\n\n" if todo['missing_fonts'] else '')+'Your original files stay where they are.'
            name,ok=QInputDialog.getText(self,'Collect project and files',text+'\n\nName of the new folder:',text=self.path.stem+' collected')
            if not ok or not name.strip():return
            folder=QFileDialog.getExistingDirectory(self,'Where should the new folder be?',str(self.path.parent.parent))
            if folder:services.start_collect(self,valid_name(name.strip()),folder,done=lambda j:self.notify(f"Collected in {Path(j.result['path']).parent.name}: {j.result['files']} files, {j.result['fonts']} fonts." if j.state=='finished' and j.result else j.error or 'Cancelled.',8000));self.notify('Collecting files…')
        self.background(lambda:C.plan(p),ask)
    def output(self):
        if not end(self.p):return error('Add something to the timeline before exporting.')
        from delivery import Delivery
        from engine import worker
        worker.warm()
        self.stop()
        dialog=Delivery(self)
        if not dialog.exec():return
        self.codec=dialog.codec.currentData();SET.setValue('format020',self.codec)
        self.export(dialog.plan);self.show_exports()
    @property
    def job(self):return next(iter(jobs().active('export')+jobs().active('proxy')),None)
    def export(self,plan,who='You'):
        """Start in the background. The present state is exported, so editing can go on."""
        self.stop();self.hold_proxy()
        def done(job):
            if not self.alive:return
            from exports_ui import headline,encoder_name
            if job.state=='cancelled':self.notify('Export cancelled. No file was kept.')
            elif job.state=='failed':self.notify('Export failed. '+(job.error or ''),9000)
            else:self.notify('Export complete: '+job.title+'\n'+headline(job.text()|dict(state='finished'))+'\nEncoded with '+encoder_name(job.report.encoder)+('' if not job.report.notes else '. The first choice could not start: '+' '.join(job.report.notes)),9000);QApplication.alert(self)
        return services.start_export(self.p,plan,who,done)
    def finish(self):
        self.settle();self.proxy_step()
        if self.probing and self.probing.done():
            job,self.probing=self.probing,None
            try:result=job.result()
            except Exception as exc:return error(exc)
            self.statusBar().clearMessage()
            options=[k for k,v in result.items() if v]
            if not options:return error('No encoder passed the 1280 × 720 test.')
            text='These encoders made a correct 1280 × 720 test video on this computer. Exports try them from top to bottom.\n\n'+'\n'.join('✓  '+CODECS[o] for o in options);left=[CODECS[o] for o in result if o not in options]
            QMessageBox.information(self,'Video encoders',text+('\n\nNot usable here: '+', '.join(left) if left else ''))
    def closeEvent(self,e):
        self.recorder.shutdown();self.voice_panel.script.keep();self.stop()
        if self.dirty and not seen_by_user(self):self.auto() # Keeps a recovery copy. The next start offers it.
        elif self.dirty:
            e.ignore()
            q=QMessageBox.question(self,'Unsaved edits','Save changes?',QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel)
            if q==QMessageBox.Cancel:return
            if q==QMessageBox.Save:
                if not self.save():return
            else:self.clear_recovery()
            e.accept()
        self.proxy_stop.set();self.voice_panel.closing()
        if getattr(self,'voice_studio',None):self.voice_studio.closing()
        self.alive=False;self.coding.close();self.flat.close();self.shaders.close();self.exports_panel.close_()
        if not self.handover:self.live.detach(self)
        for player in [self.sp,self.play]:
            player.close()
            self.scrubber.close()
        self.mixer.cancel();self.mixer.timer.stop()
        self.timeline.strips.close()
        for pool in (self.jobs,self.tasks,self.analysis):pool.shutdown(False)
        if self.restored:self.panels.restore();self.panels.keep(self.page)
        SET.setValue('workspace014',self.page);SET.setValue('row017',getattr(self,'normal_row',None) or self.timeline.row)
        self.check.stop();self.autotimer.stop()
        if not self.handover:self.home.refresh();self.home.show()
        import tidy
        tidy.release(self,dict(alive=False,handover=self.handover,path=self.path,p=dict(self.p),history=[],future=[],home=self.home,live=self.live,dirty=False));self.deleteLater()

class Refused(tuple):
    """(name, reason) of a file that was not imported, or not completely. The path is kept to offer ways on."""
    def __new__(cls,path,why,kept=False):self=super().__new__(cls,(Path(path).name,why));self.path=str(path);self.kept=kept;self.ways=self.look() if not kept else ();return self
    def look(self):
        """Ways on for a file whose content is fine but cannot be read here. Nothing for a damaged or missing one."""
        from engine import diagnose
        try:d=diagnose.facts(self.path);return tuple(d['ways']) if str(d.get('code','')).startswith('unsupported') else ()
        except Exception:return ()
def seen_by_user(window):return (window.isVisible() or window.isMinimized()) and not window.testAttribute(Qt.WA_DontShowOnScreen) and QApplication.platformName()!='offscreen' or bool(os.environ.get('HOSHI_ASK'))
def start():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setOrganizationName('HoshiFrame');app.setApplicationName('Studio')
    app.setStyle('Fusion');restore(SET)
    apply_style()
    logo=QPixmap(120,120);logo.fill(Qt.transparent)
    painter=QPainter(logo);painter.setRenderHint(QPainter.Antialiasing)
    g=QLinearGradient(10,0,90,120);g.setColorAt(0,QColor('#f9ccff'));g.setColorAt(1,QColor('#7731ea'))
    painter.setBrush(g);painter.setPen(Qt.NoPen)
    painter.drawPolygon(QPolygon([QPoint(x,y) for x,y in [(68,1),(76,44),(119,60),(73,71),(51,119),(43,76),(1,60),(47,46)]]))
    painter.end();app.setWindowIcon(QIcon(logo))
    return app

def launch(argv=(),show=True):
    """The whole application, as the shortcut starts it."""
    app=start()
    log.setup(VERSION)
    sys.excepthook=unhandled
    home=Home()
    if show:home.showMaximized();app.processEvents()
    build.load() # From here on an update on disk cannot mix two versions in this process.
    from bridge.session import sweep
    sweep();home.live.resume();home.live.tell();home.watch_update()
    build.hold()
    import tidy
    home.collector=tidy.Collector(home,lambda:bool(home.editor and home.editor.alive and home.editor.play.running))
    wanted=argv[1] if len(argv)==2 and argv[0]=='--open' else argv[0] if len(argv)==1 and argv[0].lower().endswith(EXT) else None # Windows passes only the path for a double click.
    if wanted:QTimer.singleShot(0,lambda:home.open(Path(wanted)))
    return app,home

if __name__=='__main__':
    app,home=launch(sys.argv[1:])
    sys.exit(app.exec())
