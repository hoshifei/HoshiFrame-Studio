"""Media library and text presets."""
import json
import services
from widgets import *
import numpy as np
from engine.project import edit
from engine.timing import rate
from icons import tool,icon
from timeline import MEDIA_MIME

class MediaList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True);self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setResizeMode(QListView.Adjust);self.setMovement(QListView.Static);self.setUniformItemSizes(True);self.setWordWrap(False)
        self.setTextElideMode(Qt.ElideMiddle);self.setContextMenuPolicy(Qt.CustomContextMenu);self.setAccessibleName('Project media')
    def mimeData(self,items):
        data=QMimeData();data.setData(MEDIA_MIME,json.dumps([i.data(Qt.UserRole) for i in sorted(items,key=self.row)]).encode());return data
    def paintEvent(self,ev):
        super().paintEvent(ev)
        if any(not self.item(i).isHidden() for i in range(self.count())):return
        p=QPainter(self.viewport());p.setPen(QColor('#8d8ca8'))
        p.drawText(self.viewport().rect().adjusted(16,10,-16,-10),Qt.AlignCenter|Qt.TextWordWrap,'No media matches this filter.' if self.count() else 'Drop video, audio, images or folders here,\nor choose Import.')

class MediaBrowser(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e;self.list=MediaList();self.shown=None
        self.search=QLineEdit(placeholderText='Search media');self.search.setClearButtonEnabled(True);self.search.textChanged.connect(self.filter)
        self.kind=QComboBox();self.kind.addItems(['All media','Video','Audio','Images','Unused','Missing','Duplicates']);self.same=set();self.kind.currentIndexChanged.connect(self.pick)
        self.folder=QComboBox();self.folder.setToolTip('Show one bin');self.folder.currentIndexChanged.connect(self.filter);self.folder.hide()
        self.grid=tool('grid','Grid view',lambda:self.view(True),True);self.rows=tool('list','List view',lambda:self.view(False),False)
        self.order=QComboBox();self.order.addItems(['Import order','Name','Duration','Type','Newest file','Resolution']);self.order.setToolTip('Sort media');self.order.activated.connect(lambda _:self.fill(force=True))
        self.summary=QLabel();self.summary.setObjectName('muted');self.summary.setWordWrap(True)
        add=btn('Add to timeline',e.add_selected,'primary');add.setToolTip('Append the selection at the end of the main tracks')
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(5)
        self.add_menu=QMenu(self);[self.add_menu.addAction(t,f) for t,f in (('Import media…',e.files),('Import folder…',e.folder_dialog),('Import audio only…',lambda:e.files(True)),('Link a render…',self.link))];add_button=btn('Import',lambda:None,'primary');add_button.setMenu(self.add_menu);add_button.setToolTip('Media files, whole folders, or only the sound of a video');top=box(add_button,self.search);top.layout().setContentsMargins(0,0,0,0)
        row=box(self.kind,self.order,None,self.grid,self.rows);row.layout().setContentsMargins(0,0,0,0);row.layout().setSpacing(3)
        for c in (self.kind,self.order):c.setMinimumWidth(70);c.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        row.layout().setStretch(0,1);row.layout().setStretch(1,1)
        for w in (top,row,self.folder,self.list,self.summary,add):l.addWidget(w)
        self.setMinimumSize(150,60)
        self.list.customContextMenuRequested.connect(self.menu);self.list.currentItemChanged.connect(self.describe)
        e.timeline.strips.ready.connect(self.thumb);e.timeline.strips.partly.connect(self.thumb);self.view(e.settings.value('media_grid',True,type=bool))
    def category(self,name):self.kind.setCurrentText(name)
    def view(self,grid):
        self.is_grid=grid;self.e.settings.setValue('media_grid',grid);self.grid.setChecked(grid);self.rows.setChecked(not grid)
        self.list.setViewMode(QListView.IconMode if grid else QListView.ListMode);self.list.setMovement(QListView.Static);self.list.setDragEnabled(True)
        self.list.setIconSize(QSize(112,63) if grid else QSize(64,36));self.list.setSpacing(2);self.fill(force=True)
    def fill(self,force=False):
        """Rebuild only when the media pool changed."""
        media=self.e.p['media']
        if media is self.shown and not force:return
        previous=self.shown or {};self.shown=media;current=self.e.source_id
        self.list.blockSignals(True);self.list.clear();keys=list(media)
        if self.order.currentText()=='Name':keys.sort(key=lambda k:Path(media[k]['path']).name.casefold())
        if self.order.currentText()=='Duration':keys.sort(key=lambda k:-media[k]['frames'])
        if self.order.currentText()=='Type':keys.sort(key=lambda k:(media[k]['kind'],Path(media[k]['path']).name.casefold()))
        if self.order.currentText()=='Resolution':keys.sort(key=lambda k:-(media[k].get('width') or 0)*(media[k].get('height') or 0))
        if self.order.currentText()=='Newest file':
            def age(k):
                try:return -Path(media[k]['path']).stat().st_mtime
                except OSError:return 0
            keys.sort(key=age)
        for k in keys:
            m=media[k];name=m.get('name') or Path(m['path']).name
            length='Still' if m['kind']=='image' else tc(m['frames'],self.e.p['fps'])
            text=name+'\n'+length+('' if self.is_grid else '   •   '+self.detail(m))
            i=QListWidgetItem(self.blank(m['kind']),text,self.list);i.setData(Qt.UserRole,k);i.setToolTip(name+'\n'+self.detail(m)+'\n'+m['path'])
            if self.is_grid:i.setSizeHint(QSize(128,112));i.setTextAlignment(Qt.AlignHCenter|Qt.AlignTop)
            i.setData(Qt.UserRole+1,self.key(m))
        self.list.blockSignals(False)
        fresh=[k for k in keys if k not in previous]
        target=current if current in media and not fresh else (keys[-1] if keys else None)
        if target:self.list.setCurrentRow(keys.index(target))
        else:self.e.source(None)
        bins=sorted({m['bin'] for m in media.values() if m.get('bin')});now=self.folder.currentData();self.folder.blockSignals(True);self.folder.clear();self.folder.addItem('All bins',None);[self.folder.addItem(b,b) for b in bins];self.folder.setCurrentIndex(max(0,self.folder.findData(now)));self.folder.blockSignals(False);self.folder.setVisible(bool(bins))
        self.filter();self.request()
    def detail(self,m):
        parts=[]
        if m.get('width'):parts.append(f"{m['width']} × {m['height']}")
        if m.get('rate') and m['kind']=='video':parts.append(f"{m['rate']:.4g} fps"+(' (varies)' if m.get('variable') else ''))
        if m.get('codec'):parts.append(m['codec'].upper())
        parts.append('Audio' if m['kind']=='audio' else (f"{m['sounds']} sound tracks" if m.get('sounds',1)>1 else 'Sound') if m['audio'] else 'Image' if m['kind']=='image' else 'No sound')
        return '  •  '.join(parts)
    def key(self,m):
        seconds=m['frames']/rate(self.e.p)
        return (m['path'],'audio',0,min(seconds,60)) if m['kind']=='audio' else (m['path'],m['kind'],0 if m['kind']=='image' else round(min(2,seconds*.2)*2)/2,0)
    def blank(self,kind):
        pm=QPixmap(224,126);pm.fill(QColor('#232437'));p=QPainter(pm);p.setOpacity(.5)
        icon({'audio':'music','image':'image'}.get(kind,'media')).paint(p,QRect(84,35,56,56));p.end();return QIcon(pm)
    def request(self):
        """Ask for missing previews. Finished ones request the next few."""
        for i in range(self.list.count()):
            it=self.list.item(i)
            if not it.data(Qt.UserRole+2):
                key=it.data(Qt.UserRole+1);tile=self.wave(key) if key[1]=='audio' else self.e.timeline.strips.tile(key)
                if tile:self.set_icon(it,tile)
                elif tile is False:it.setData(Qt.UserRole+2,True)
    def thumb(self,key,value):self.request()
    def wave(self,key):
        """The first minute of a sound, from the same measured peaks as the timeline."""
        tl=self.e.timeline;v=tl.strips.waves(key[0])
        if not v:return v
        if not v.done:return None
        low,high,_=v.columns(np.linspace(0,max(.01,key[3]),113));return [float(x) for x in np.maximum(tl.loudness_of(high.max(1)),-tl.loudness_of(low.min(1)))]
    def set_icon(self,it,tile):
        pm=QPixmap(224,126);pm.fill(QColor('#15161f'));p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
        if isinstance(tile,list):
            p.setPen(Qt.NoPen);p.setBrush(QColor('#5fd6bf'));n=len(tile)
            for j,v in enumerate(tile):h=max(2,min(1,v)*110);p.drawRect(QRectF(j*224/n,63-h/2,max(1,224/n-.6),h))
        else:
            size=tile.size().scaled(224,126,Qt.KeepAspectRatio);p.drawPixmap(QRect((224-size.width())//2,(126-size.height())//2,size.width(),size.height()),tile)
        p.end();it.setIcon(QIcon(pm));it.setData(Qt.UserRole+2,True)
    def link(self):
        path=QFileDialog.getOpenFileName(self,'Choose the rendered video, or one picture of the sequence','','Renders (*.png *.jpg *.jpeg *.webp *.bmp *.mov *.mp4 *.mkv *.avi *.webm)')[0]
        if not path:return
        from engine import linked
        try:found=linked.find(path);info=linked.notes(path);lost=linked.gaps(found)
        except ValueError as exc:return self.e.notify(str(exc))
        fps=info.get('fps') or rate(self.e.p)
        if found[0]=='sequence':
            fps,ok=QInputDialog.getDouble(self,'Link a picture sequence',f'{len(found[1])} pictures'+(f', {len(lost)} frames are missing and repeat the one before' if lost else '')+'.\nFrames per second of the render:',fps,1,240,3)
            if not ok:return
        self.take(path,fps if found[0]=='sequence' else None)
    def take(self,path=None,fps=None,key=None):
        def done(job):
            if job.state!='finished' or not job.result:return self.e.notify(job.error or 'Cancelled.')
            r=job.result;self.e.notify(f"Version {r['version']} is ready."+(f" {r['shortened_clips']} clips were shortened, because the render is shorter now." if r['shortened_clips'] else '')+(f" {len(r['missing_frames'])} frames are missing." if r['missing_frames'] else ''),6000)
        try:services.start_link(self.e,path,fps,key,done=done);self.e.notify('Reading the render…')
        except ValueError as exc:self.e.notify(str(exc))
    def check_links(self):
        """Tell once when a linked render has changed on disk."""
        from engine import linked
        media=[(k,m) for k,m in self.e.p['media'].items() if m.get('linked')]
        if not media or getattr(self,'checking',False):return
        self.checking=True;told=self.__dict__.setdefault('told',set())
        def done(r):
            self.checking=False;fresh=[(k,m) for (k,m),v in zip(media,r) if v[0]=='changed' and v[1] not in told];told.update(v[1] for v in r if v[0]=='changed')
            if fresh:self.e.notify(', '.join(services.name_of(m) for _,m in fresh[:3])+(' has' if len(fresh)==1 else ' have')+' a newer render. Right-click it in the Media panel and choose Refresh linked render.',8000)
        def look(m):
            s=linked.state(m)
            try:return s,m['linked']['path']+linked.stamp(m['linked']['path'])
            except (ValueError,OSError):return s,''
        def broken(exc):self.checking=False
        self.e.background(lambda:[look(m) for _,m in media],done,quiet=True,failed=broken)
    def pick(self,*_):
        """A filter that needs the disk looks once, when it is chosen."""
        kind=self.kind.currentText();p=self.e.p;self.same=set()
        if kind=='Missing':self.same={k for k,m in p['media'].items() if not Path(m['path']).is_file()}
        if kind=='Duplicates':
            def done(groups):
                if self.kind.currentText()=='Duplicates':self.same={k for g in groups for k in g};self.filter()
            self.e.background(lambda:services.duplicates(p),done)
        self.filter()
    def find_missing(self):
        folder=QFileDialog.getExistingDirectory(self,'Folder to search for missing files')
        if folder:self.search_in(folder)
    def search_in(self,folder):
        e=self.e;p=e.p;e.notify('Looking for missing files…')
        def done(r):
            found,lost=r
            if e.p['media'] is not p['media']:return e.notify('The media changed meanwhile. Try again.')
            try:
                if found:services.relink_found(e,found)
            except ValueError as exc:return e.notify(str(exc))
            self.pick();e.notify(f'{len(found)} files found again'+(f', {len(lost)} still missing.' if lost else '.') if found or lost else 'No media is missing.')
        e.background(lambda:services.find_missing(p,folder),done)
    def guard(self,fn):
        try:fn()
        except ValueError as exc:self.e.notify(str(exc))
    def merge(self):
        e=self.e;p=e.p
        def done(groups):
            if e.p is not p:return e.notify('The project changed meanwhile. Try again.')
            if not groups:return e.notify('There are no duplicates.')
            try:n=services.merge_duplicates(e,groups)
            except ValueError as exc:return e.notify(str(exc))
            self.pick();e.notify(f'{n} duplicate entries merged. The files stay on disk, and undo brings the entries back.')
        e.background(lambda:services.duplicates(p),done)
    def filter(self,*_):
        q=self.search.text().casefold();kind=self.kind.currentText();media=self.e.p['media'];n=0
        used={c['media'] for body in (self.e.p,*self.e.p.get('sequences',{}).values()) for c in body['clips']}
        for i in range(self.list.count()):
            it=self.list.item(i);k=it.data(Qt.UserRole);m=media.get(k)
            ok=m and q in ' '.join((m.get('name',''),m.get('bin',''),Path(m['path']).name)).casefold() and self.folder.currentData() in (None,m.get('bin','')) and {'All media':True,'Video':m['kind']=='video','Audio':m['kind']=='audio','Images':m['kind']=='image','Unused':k not in used,'Missing':k in self.same,'Duplicates':k in self.same}[kind]
            it.setHidden(not ok);n+=bool(ok)
        self.count=n;self.list.viewport().update();self.describe()
    def describe(self,*_):
        i=self.list.currentItem();m=self.e.p['media'].get(i.data(Qt.UserRole)) if i else None
        self.summary.setText(self.detail(m) if m and not i.isHidden() else f'{self.count} item(s)' if self.list.count() else '')
    def chosen(self):return [i.data(Qt.UserRole) for i in sorted(self.list.selectedItems(),key=self.list.row) if not i.isHidden()]
    def label(self,keys,field):
        m=self.e.p['media'][keys[-1]];text,ok=QInputDialog.getText(self,'Rename in this project' if field=='name' else 'Move to bin','Name. The file keeps its own name.' if field=='name' else 'Bin name. Empty removes it from its bin.',text=m.get(field,'') or (Path(m['path']).name if field=='name' else ''))
        if ok:self.e.apply([{'action':'media','media':k,field:text.strip()} for k in (keys[-1:] if field=='name' else keys)])
    def properties(self,k):
        m=self.e.p['media'][k];f=Path(m['path']);there=f.is_file();rows=[('Name',services.name_of(m)),('File',str(f)),*([('Linked render',f"{m['linked']['path']}\nVersion {m['linked']['version']}"+(f"\nfrom {m['linked']['source']}" if m['linked'].get('source') else ''))] if m.get('linked') else []),*([('Transparency','Yes')] if m.get('alpha') else []),('State','Found' if there else 'Missing. Choose Relink.'),('Type',m['kind'].capitalize()),('Length',tc(m['frames'],self.e.p['fps'])+f"   ({m['frames']} frames)" if m['kind']!='image' else 'Still'),('Details',self.detail(m)),('Size on disk',f'{f.stat().st_size/1e6:.1f} MB' if there else '–'),('Bin',m.get('bin') or '–'),('Preview proxy','Ready' if m['path'] in self.e.proxies else 'None'),('Used by',f"{sum(c['media']==k for c in self.e.p['clips'])} clip(s) in this sequence")]
        d=QDialog(self);d.setWindowTitle('Media properties');form=QFormLayout(d);form.setContentsMargins(20,16,20,16)
        for name,value in rows:w=QLabel(value);w.setTextFormat(Qt.PlainText);w.setWordWrap(True);w.setMinimumWidth(330);w.setTextInteractionFlags(Qt.TextSelectableByMouse);form.addRow(name,w)
        form.addRow(box(btn('File details and decoding…',lambda:Report(self.e,m['path'],d).open()),None,btn('Close',d.accept)));d.exec()
    def menu(self,pos):
        e=self.e;menu=QMenu(self);keys=self.chosen()
        menu.addAction('Import media…',e.files);menu.addAction('Import folder…',e.folder_dialog);menu.addAction('Import audio only…',lambda:e.files(True))
        menu.addAction('Link a render…',self.link)
        menu.addAction('Find missing files in a folder…',self.find_missing);menu.addAction('Merge duplicates',self.merge)
        if keys:
            k=keys[-1];m=e.p['media'][k];menu.addSeparator()
            menu.addAction('Add to timeline',e.add_selected);menu.addAction('Place at playhead',lambda:e.place(keys,None,e.f))
            menu.addAction('Open in source monitor',lambda:e.panels.open(e.sourceDock))
            if m.get('linked'):
                from engine import linked
                menu.addSeparator();menu.addAction('Refresh linked render',lambda:self.take(key=k));old=menu.addMenu('Use version')
                for n,_ in reversed(linked.versions(m)):
                    a=old.addAction(f'Version {n}',lambda n=n:self.guard(lambda:services.use_version(e,k,n)));a.setCheckable(True);a.setChecked(n==m['linked']['version'])
                c=e.current()
                if m['linked'].get('markers') and c and c['media']==k:menu.addAction('Add its event markers to the timeline',lambda:self.guard(lambda:services.link_markers(e,c['id'])))
                menu.addAction('Show the render folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(m['linked']['path']) if Path(m['linked']['path']).is_dir() else Path(m['linked']['path']).parent))));menu.addSeparator()
            if m['kind']=='video':menu.addAction('Build preview proxy…',e.proxy)
            if m['audio']:
                menu.addSeparator();menu.addAction('Add only the sound to the timeline',lambda:e.place(keys,'A1',e.f,part='audio'));menu.addAction('Analyze audio',lambda:e.analyze_audio(k));menu.addAction('Transcribe…',lambda:e.transcribe(k))
                if m['kind']=='video':menu.addAction('Write the sound to a WAV file',lambda:services.start_extract(e,k))
                if m.get('sounds',1)>1:
                    more=menu.addMenu(f"Other sound tracks ({m['sounds']-1})");c=e.current();c=c if c and c['media']==k and not c.get('timing') else None
                    for n in range(2,m['sounds']+1):more.addAction(f'Add sound track {n} '+('under the selected clip' if c else 'to the library'),lambda n=n:self.guard(lambda:services.start_extract(e,k,track=n,under=c and c['id'])))
            menu.addSeparator();menu.addAction('Media properties…',lambda:self.properties(k));menu.addAction('File details and decoding…',lambda:Report(e,m['path']).open());menu.addAction('Rename…',lambda:self.label(keys,'name'));menu.addAction('Move to bin…',lambda:self.label(keys,'bin'));menu.addAction('Relink…',e.relink);menu.addAction('Show in folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(m['path']).parent))))
            menu.addAction('Remove from project',lambda:e.remove_media(keys))
        menu.exec(self.list.mapToGlobal(pos))

PRESETS=[('Title','Large centered title',dict(text='Your title',y=470,width=800,height=170,preset='Fade')),
    ('Subtitle','Smaller line below the center',dict(text='Your subtitle',y=640,width=620,height=80,color='#d9d2ee',preset='Fade')),
    ('Lower third','Name or place near the bottom left',dict(text='Name or place',x=270,y=820,width=420,height=80,preset='Slide')),
    ('Pop','Bouncy emphasis',dict(text='WOW!',width=460,height=190,color='#ffe08a',preset='Pop')),
    ('Typewriter','Letters appear one by one',dict(text='Once upon a time',width=700,height=100,preset='Typewriter')),
    ('Corner note','Small text at the top right',dict(text='Note',x=850,y=90,width=220,height=54,preset='Still'))]

class TextPanel(QWidget):
    """Adds and edits real canvas text layers."""
    def __init__(self,e):
        super().__init__();self.e=e;l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(5)
        self.presets=QListWidget();self.presets.setMinimumHeight(118);self.presets.setAccessibleName('Text presets')
        for name,about,props in PRESETS:
            i=QListWidgetItem(name+'\n'+about,self.presets);i.setData(Qt.UserRole,name)
        self.presets.itemDoubleClicked.connect(lambda i:self.add(i.data(Qt.UserRole)));self.presets.setCurrentRow(0)
        self.text=QPlainTextEdit();self.text.setFixedHeight(64);self.text.setPlaceholderText('Select a text layer to edit it');self.text.setTabChangesFocus(True)
        self.color=btn('Color…',lambda:e.canvas.color('color'));from engine.art import PRESETS as MOTION
        self.motion=QComboBox();self.motion.addItems(MOTION);self.motion.activated.connect(lambda _:e.canvas.set(preset=self.motion.currentText()))
        self.fields=box(self.text,box(btn('Apply text',self.apply,'primary'),self.color,None,btn('Delete',e.canvas.remove)),box(QLabel('Animation'),self.motion),vertical=True)
        for w in (QLabel('Presets'),self.presets,btn('Add at playhead',lambda:self.add(self.presets.currentItem().data(Qt.UserRole)),'primary'),QLabel('Selected text'),self.fields):l.addWidget(w)
        self.fields.layout().setContentsMargins(0,0,0,0)
    def add(self,name):
        e=self.e;props=next(p for n,_,p in PRESETS if n==name)
        p=edit(e.p,[dict(action='layer',mode='add',kind='Text',at=e.f,length=e.p['fps']*4,properties=props)])
        e.canvas.selected=p['layers'][-1]['id'];e.commit(p)
        # Entrance animations start invisible, so show the title once it has arrived.
        e.seek(e.f+e.p['fps']);e.pick_layer();self.text.setFocus();self.text.selectAll()
    def apply(self):
        text=self.text.toPlainText().strip()
        if text:self.e.canvas.set(text=text)
    def refresh(self):
        v=self.e.canvas.current();on=bool(v and v['kind']=='Text');self.fields.setEnabled(on)
        if self.text.toPlainText()!=(v['text'] if on else ''):self.text.setPlainText(v['text'] if on else '')
        if on:self.motion.setCurrentText(v['preset']);self.color.setStyleSheet('border-bottom:3px solid '+v['color'])

class Report(QDialog):
    """What a file contains and whether this computer can use it."""
    def __init__(self,e,path,parent=None):
        super().__init__(parent or e);self.e=e;self.path=str(path);self.data=None;self.setWindowTitle('File details');self.resize(620,500);l=QVBoxLayout(self)
        self.view=QPlainTextEdit('Reading the file…');self.view.setReadOnly(True);self.view.setAccessibleName('File details');l.addWidget(self.view)
        note=QLabel('The copied report holds no file name, folder or user name.');note.setObjectName('muted');note.setWordWrap(True);l.addWidget(note)
        self.copy=btn('Copy report',self.take);self.copy.setEnabled(False);l.addWidget(box(self.copy,None,btn('Close',self.accept)))
        from engine import diagnose
        e.background(lambda:diagnose.facts(self.path),self.show_)
    def show_(self,data):
        from engine import diagnose
        try:self.data=data;self.view.setPlainText(data['file']+'\n\n'+diagnose.text(data));self.copy.setEnabled(True)
        except RuntimeError:pass # The window was closed.
    def take(self):
        from engine import diagnose
        QApplication.clipboard().setText(diagnose.text(self.data));self.e.notify('Report copied.')

class Refusal(QDialog):
    """Files that were not imported, why, and what can be done. Nothing is imported in part without a choice."""
    def __init__(self,e,text,lost,drop=None):
        super().__init__(e);self.e=e;self.drop=drop;self.lost=lost;self.setWindowTitle('Not everything was imported');self.setAttribute(Qt.WA_DeleteOnClose);self.resize(600,300);l=QVBoxLayout(self)
        words=QLabel(text);words.setTextFormat(Qt.PlainText);words.setWordWrap(True);words.setTextInteractionFlags(Qt.TextSelectableByMouse);l.addWidget(words,1)
        self.which=QComboBox();self.which.addItems([b[0] for b in lost]);self.which.setAccessibleName('File');self.which.setVisible(len(lost)>1);l.addWidget(self.which)
        self.sound=btn('Import only the sound',self.only_sound);self.convert=btn('Convert a copy…',self.make,'primary');self.details=btn('Details…',lambda:Report(e,self.path(),self).open())
        l.addWidget(box(self.details,self.sound,None,self.convert,btn('Close',self.reject)));self.which.currentIndexChanged.connect(self.offer);self.offer()
    def offer(self,_=None):self.sound.setEnabled('sound' in self.lost[max(0,self.which.currentIndex())].ways)
    def path(self):return self.lost[max(0,self.which.currentIndex())].path
    def only_sound(self):self.e.import_files([self.path()],self.drop,audio_only=True);self.accept()
    def make(self):
        d=Convert(self.e,self.path(),self.drop)
        if d.exec():self.accept()

class Convert(QDialog):
    """Ask before anything is converted. The program is one the person already has."""
    def __init__(self,e,path,drop=None):
        from engine import convert
        super().__init__(e);self.e=e;self.path=path;self.drop=drop;self.setWindowTitle('Convert a copy');self.resize(560,300);l=QVBoxLayout(self)
        about=QLabel(f'“{Path(path).name}” stays as it is. A copy that HoshiFrame Studio can read is written to the folder “Converted” beside the project. The first two seconds are converted and checked before the rest.');about.setWordWrap(True);about.setTextFormat(Qt.PlainText);l.addWidget(about)
        self.kind=QComboBox()
        for k,(name,_,_) in convert.KINDS.items():self.kind.addItem(name,k)
        self.note=QLabel();self.note.setWordWrap(True);self.kind.currentIndexChanged.connect(self.tell);l.addWidget(self.kind);l.addWidget(self.note)
        self.exe=convert.program(e.settings.value('ffmpeg021') or None) or convert.program();self.where=QLabel();self.where.setWordWrap(True);self.where.setTextFormat(Qt.PlainText);l.addWidget(self.where);l.addStretch()
        self.go=btn('Convert',self.start,'primary');l.addWidget(box(btn('Choose ffmpeg.exe…',self.choose),None,btn('Cancel',self.reject),self.go));self.tell()
    def tell(self,_=None):
        from engine import convert
        self.note.setText(convert.KINDS[self.kind.currentData()][2]);self.go.setEnabled(bool(self.exe))
        self.where.setText('Uses '+self.exe if self.exe else 'This needs the free program FFmpeg. HoshiFrame Studio does not include or download it. If you have it, choose its ffmpeg.exe. You can also convert the file with any other program and import the result.')
    def choose(self):
        from engine import convert
        name=QFileDialog.getOpenFileName(self,'Choose ffmpeg.exe','','ffmpeg.exe (ffmpeg.exe)')[0]
        if name:self.exe=convert.program(name);self.e.settings.setValue('ffmpeg021',self.exe or '');self.tell()
    def start(self):
        def done(job):
            if not self.e.alive:return
            if job.state=='finished' and job.result:self.e.notify('The converted copy is in the library.',6000)
            else:self.e.notify('Conversion failed. '+(job.error or '') if job.state=='failed' else 'Conversion cancelled. No file was kept.',9000)
        services.start_convert(self.e,self.path,self.kind.currentData(),self.exe,done=done,drop=self.drop);self.e.notify('The copy is made in the background. See the status at the bottom.');self.accept()
