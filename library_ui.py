"""The panel of the Creative Asset Library: find, look at, use, save and exchange assets."""
from widgets import *
from pathlib import Path
from PySide6.QtCore import QMimeData
from engine import library
from engine.scene_language import SceneError
from icons import tool,icon

MIME='application/x-hoshiframe-asset';ID=Qt.UserRole;SIZE=QSize(112,63);SHOTS=20
VIEWS={'All assets':'all','Favorites':'favorites','My assets':'mine','Recently used':'recent'}
ACTION=dict(layers='Add at the playhead',effects='Add to the clip',sound='Add to the clip',transition='Use at the cut',material='Use on the object',part='Add to the 3D scene')
def said(exc):return (f'Line {exc.line}: ' if getattr(exc,'line',None) else '')+(getattr(exc,'text',None) or str(exc))

class Shelf(QListWidget):
    """Pictures with names. An asset can be dragged to the timeline."""
    def __init__(self):
        super().__init__();self.setViewMode(QListView.IconMode);self.setMovement(QListView.Static);self.setResizeMode(QListView.Adjust);self.setIconSize(SIZE);self.setGridSize(QSize(SIZE.width()+10,SIZE.height()+26));self.setUniformItemSizes(True);self.setWordWrap(False);self.setTextElideMode(Qt.ElideRight);self.setDragEnabled(True);self.setDragDropMode(QAbstractItemView.DragOnly);self.setAccessibleName('Assets');self.setMinimumHeight(80)
    def mimeData(self,items):
        d=QMimeData()
        if items:d.setData(MIME,items[0].data(ID).encode())
        return d

class Values(QDialog):
    """What an asset offers to change, before it is used."""
    def __init__(self,parent,a):
        from fields import Color,Slide,Check
        super().__init__(parent);self.setWindowTitle(a['name']);self.resize(420,120);self.rows={};form=QFormLayout();self.a=a
        for o in library.options(a):
            k=o['kind'];v=o['value']
            if k=='color':w=Color(v);w.done.connect(lambda x,n=o['name']:self.rows.update({n:x}))
            elif k=='number' and 'min' in o:w=Slide(o['min'],o['max'],v,whole=o['whole']);w.done.connect(lambda x,n=o['name']:self.rows.update({n:x}))
            elif k=='number':
                w=QDoubleSpinBox();w.setRange(-1e6,1e6);w.setDecimals(0 if type(v)==int else 3);w.setValue(v);w.valueChanged.connect(lambda x,n=o['name'],whole=type(v)==int:self.rows.update({n:round(x) if whole else x}))
            elif k=='switch':w=Check(v);w.done.connect(lambda x,n=o['name']:self.rows.update({n:x}))
            else:
                w=QLineEdit(v if k=='text' else repr(v));w.textChanged.connect(lambda x,n=o['name'],text=k=='text':self.rows.update({n:x if text else self.read(x)}))
            w.setAccessibleName(o['label']);form.addRow(o['label'],w)
        area=QWidget();area.setLayout(form);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(area);l=QVBoxLayout(self);l.addWidget(scroll);use=btn(ACTION[a['type']],self.accept,'primary');l.addWidget(box(btn('Cancel',self.reject),use));self.resize(440,min(560,130+34*form.rowCount()))
    def read(self,text):
        import ast
        try:return ast.literal_eval(text)
        except (ValueError,SyntaxError,MemoryError,RecursionError):return text
class Describe(QDialog):
    """Name, category and description of an asset."""
    def __init__(self,parent,title,name='',category='Other',about='',tags=(),author='',license='',copy=None):
        super().__init__(parent);self.setWindowTitle(title);self.resize(440,300);f=QFormLayout(self);self.name=QLineEdit(name);self.category=QComboBox();self.category.addItems(library.CATEGORIES);self.category.setCurrentText(category);self.about=QPlainTextEdit(about);self.about.setMaximumHeight(80);self.about.setTabChangesFocus(True);self.tags=QLineEdit(', '.join(tags));self.tags.setPlaceholderText('Words to find it, separated by commas');self.author=QLineEdit(author);self.author.setPlaceholderText('Optional');self.license=QLineEdit(license);self.license.setPlaceholderText('Optional, for example CC BY 4.0')
        for k,w in (('Name',self.name),('Category',self.category),('Description',self.about),('Tags',self.tags),('Author',self.author),('License',self.license)):w.setAccessibleName(k);f.addRow(k,w)
        self.copy=QCheckBox(f'Replace “{copy}”') if copy else None
        if self.copy:f.addRow('',self.copy)
        ok=btn('Save',self.accept,'primary');f.addRow(box(btn('Cancel',self.reject),ok));self.name.setFocus();self.name.selectAll()
    def values(self):return dict(name=self.name.text().strip(),category=self.category.currentText(),about=self.about.toPlainText(),tags=[t.strip() for t in self.tags.text().split(',') if t.strip()],author=self.author.text(),license=self.license.text())

class Assets(QWidget):
    changed=Signal()
    def __init__(self,e):
        super().__init__();self.e=e;self.shots=[];self.at=0;self.asked=None;self.drawing=False;self.failed=set()
        self.search=QLineEdit(placeholderText='Search assets');self.search.setClearButtonEnabled(True);self.search.textChanged.connect(self.build);self.category=QComboBox();self.category.addItems(['Every category',*library.CATEGORIES]);self.category.setAccessibleName('Category');self.category.currentIndexChanged.connect(self.build);self.which=QComboBox();self.which.addItems(VIEWS);self.which.setAccessibleName('Shown assets');self.which.currentIndexChanged.connect(self.build)
        for w in (self.category,self.which):w.setMinimumWidth(60);w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.list=Shelf();self.list.currentItemChanged.connect(self.show_asset);self.list.itemDoubleClicked.connect(lambda i:self.use(i.data(ID)));self.list.setContextMenuPolicy(Qt.CustomContextMenu);self.list.customContextMenuRequested.connect(lambda q:self.menu().exec(self.list.mapToGlobal(q)))
        self.list.verticalScrollBar().valueChanged.connect(lambda _:self.pictures())
        self.picture=QLabel(alignment=Qt.AlignCenter);self.picture.setObjectName('preview');self.picture.setFixedSize(176,99);self.info=QLabel();self.info.setWordWrap(True);self.info.setAlignment(Qt.AlignTop);self.info.setTextFormat(Qt.RichText);self.info.setMinimumWidth(60)
        self.star=tool('star','Add to or remove from favorites',self.favorite,False);self.values=btn('Values…',self.with_values);self.values.setToolTip('Change text, colors and numbers before the asset is used');self.go=btn('Add',lambda:self.use(),'primary');self.more=btn('More',lambda:None);m=QMenu(self.more);m.aboutToShow.connect(lambda:self.fill(m));self.more.setMenu(m)
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(5);about=box(self.picture,self.info);foot=box(self.star,self.values,self.more);self.foot=foot;self.column=l;top=box(self.category,self.which)
        for w in (self.search,top,self.list,about,foot,self.go):l.addWidget(w)
        for w in (top,about,foot):w.layout().setContentsMargins(0,0,0,0);w.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Fixed)
        about.layout().setStretch(1,1);foot.layout().addStretch(1);self.wide=None;l.setStretch(2,1);self.setMinimumSize(150,60);self.timer=QTimer(self);self.timer.setInterval(110);self.timer.timeout.connect(self.step);self.wait=QTimer(self);self.wait.setSingleShot(True);self.wait.setInterval(350);self.wait.timeout.connect(self.play)
        self.changed.connect(self.build);self.told=self.changed.emit;library.listeners.append(self.told);self.destroyed.connect(lambda _=None,fn=self.told:fn in library.listeners and library.listeners.remove(fn));self.build()
    def resizeEvent(self,ev):
        super().resizeEvent(ev);wide=self.width()>=330;roomy=wide and self.height()>=340
        if (wide,roomy)==self.wide:return
        self.wide=(wide,roomy);size=SIZE if roomy else QSize(84,47);self.list.setIconSize(size);self.list.setGridSize(QSize(size.width()+(10 if roomy else 7),size.height()+26));self.picture.setFixedSize(*((176,99) if roomy else (96,54)))
        (self.foot.layout() if wide else self.column).addWidget(self.go);self.shots=[]
        if self.current():self.show_asset()
    # The list
    def current(self):
        i=self.list.currentItem();return library.get(i.data(ID),quiet=True) if i and i.data(ID) else None
    def build(self,*_):
        keep=self.current();self.list.clear();c=self.category.currentText();rows=library.search(self.search.text(),c if self.category.currentIndex() else None,VIEWS[self.which.currentText()])
        for a in rows:
            i=QListWidgetItem(a['name']);i.setData(ID,a['id']);i.setToolTip(a['name']+(('\n'+a['about']) if a.get('about') else ''));i.setTextAlignment(Qt.AlignHCenter|Qt.AlignTop);self.list.addItem(i);self.paint(i,a,library.picture(a,make=False))
            if keep and a['id']==keep['id']:self.list.setCurrentItem(i)
        if not rows:
            i=QListWidgetItem('Nothing found' if self.search.text() or self.which.currentText()=='All assets' else {'Favorites':'No favorites yet','My assets':'Nothing saved yet','Recently used':'Nothing used yet'}[self.which.currentText()]);i.setFlags(Qt.NoItemFlags);self.list.addItem(i)
        self.show_asset();QTimer.singleShot(60,self,self.pictures)
    def paint(self,item,a,im):
        if im is not None:item.setIcon(QIcon(pix(im.convert('RGB').resize((SIZE.width()*2,SIZE.height()*2)))));item.setData(ID+1,True)
        else:
            p=QPixmap(SIZE*2);p.fill(QColor('#1b1d2f'));q=QPainter(p);icon('music' if a['type']=='sound' else 'star').paint(q,QRect(SIZE.width()-24,SIZE.height()-24,48,48));q.end();item.setIcon(QIcon(p));item.setData(ID+1,a['type']=='sound')
    def pictures(self):
        """Draw missing pictures of visible assets, one after another and never while the video plays."""
        if self.drawing or not self.isVisible() or self.e.play.running:return
        area=self.list.viewport().rect();item=next((i for i in map(self.list.item,range(self.list.count())) if i.data(ID) and not i.data(ID+1) and i.data(ID) not in self.failed and self.list.visualItemRect(i).intersects(area)),None)
        if not item:return
        key=item.data(ID);a=library.get(key,quiet=True)
        if not a:return
        self.drawing=True
        def done(im):
            self.drawing=False
            for i in map(self.list.item,range(self.list.count())):
                if i.data(ID)==key:self.paint(i,a,im)
            if self.current() and self.current()['id']==key and not self.shots:self.still(im)
            self.pictures()
        def failed(_):self.drawing=False;self.failed.add(key);self.pictures()
        self.e.background(lambda:library.picture(a),done,True,failed)
    def showEvent(self,ev):super().showEvent(ev);QTimer.singleShot(80,self,self.pictures)
    def hideEvent(self,ev):super().hideEvent(ev);self.timer.stop()
    # The chosen asset
    def show_asset(self,*_):
        a=self.current();self.timer.stop();self.shots=[];self.asked=None
        for w in (self.star,self.values,self.go):w.setEnabled(bool(a))
        if not a:self.picture.clear();self.info.setText('Choose an asset, or drag it to the timeline.');self.go.setText('Add');return
        from html import escape
        lost=library.missing(a);self.info.setText(f"<b>{escape(a['name'])}</b><br>{escape(a.get('about',''))}<br><span style='color:#9a98b8'>{escape(a.get('category',''))}"+(f" · version {a['version']}" if a.get('version',1)>1 else '')+(f" · by {escape(a['author'])}" if a.get('author') and not a.get('builtin') else '')+'</span>'+(f"<br><span style='color:#ffcf6b'>Missing font: {escape(', '.join(lost))}. The standard font is used.</span>" if lost else ''))
        self.go.setText(ACTION[a['type']]);self.star.setChecked(a['id'] in library.state()['favorites']);self.values.setEnabled(bool(library.options(a)));self.still(library.picture(a,make=False));self.wait.start()
    def still(self,im):
        if im is None:self.picture.setPixmap(icon('music' if (self.current() or {}).get('type')=='sound' else 'star').pixmap(36,36))
        else:self.picture.setPixmap(pix(im.convert('RGB')).scaled(self.picture.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def play(self):
        """A short moving preview. It is drawn once, small, in the background."""
        a=self.current()
        if not a or a['type']=='sound' or not self.isVisible() or self.e.play.running or a['id'] in self.failed:return
        key=self.asked=a['id']
        def work():
            from engine.media import Render
            r=Render();r.gpu=False;r.eager=True;out=[];n=SHOTS;long=library.seconds(a)
            try:
                for i in range(n):
                    if self.asked!=key:return None
                    out.append(library.frame(a,i*long/n,240,r))
            finally:r.close()
            return out
        def done(out):
            if out and self.asked==key:self.shots=[pix(im).scaled(self.picture.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation) for im in out];self.at=0;self.timer.start(round(library.seconds(a)*1000/len(out)))
        self.e.background(work,done,True,lambda _:None)
    def step(self):
        if not self.shots or not self.isVisible():return self.timer.stop()
        self.at=(self.at+1)%len(self.shots);self.picture.setPixmap(self.shots[self.at])
    def favorite(self):
        a=self.current()
        if a:
            library.star(a['id'])
            if VIEWS[self.which.currentText()]=='favorites':self.build()
    # Using
    def with_values(self):
        a=self.current()
        if a:
            d=Values(self,a)
            if d.exec():self.use(a['id'],values=d.rows)
    def use(self,key=None,at=None,clip=None,values=None):
        """Put an asset where it belongs: the timeline, a clip, an object or a scene."""
        a=library.get(key,quiet=True) if key else self.current();e=self.e
        if not a:return
        where={}
        if a['type']=='layers':where['at']=e.f if at is None else max(0,at)
        elif a['type'] in ('effects','sound','transition'):
            where['id']=clip or e.sel or (next((v['id'] for v in e.p.get('layers',[]) if v['id']==e.canvas.selected and v['kind']=='Adjustment'),None) if a['type']=='effects' else None)
            if not where['id']:return e.notify('Select a clip on the timeline first, or drag the asset onto one.')
        else:
            v=e.coding.layer()
            if not v:return e.notify('Add or select a 3D Scene layer first. Creative Coding has a button for a new scene.')
            where['id']=v['id']
            if a['type']=='material':
                thing=e.coding.thing()
                if not thing or thing.kind not in e.coding.SHAPES:return e.notify('Choose the object in the 3D view or in its list first.')
                where['object']=thing.name
        if values:where['values']=values
        def work(p=e.p):return p,library.apply(p,a,**where)
        def done(r):
            old,(p,ids)=r
            if old is not e.p:                           # Something else was edited meanwhile.
                try:p,ids=library.apply(e.p,a,**where)
                except (ValueError,SceneError) as exc:return e.notify(said(exc))
            e.commit(p);library.used(a['id'])
            if a['type']=='layers':e.canvas.selected=ids[0];e.canvas.refresh();e.notify(f"“{a['name']}” was added at the playhead." if at is None else f"“{a['name']}” was added.")
            else:e.notify(f"“{a['name']}” is in use.")
        e.background(work,done,True,lambda exc:e.notify(said(exc)))
    # Saving and exchanging
    def menu(self):m=QMenu(self);self.fill(m);return m
    def fill(self,m):
        m.clear();e=self.e;a=self.current();own=a and not a.get('builtin');clip=next((c for c in e.p['clips'] if c['id']==e.sel),None);layer=any(v['id']==e.canvas.selected for v in e.p.get('layers',[]));thing=e.coding.thing() if e.coding.layer() else None
        rows=[('Save the selected layer…',self.save_layer,layer),('Save the effects of the clip…',lambda:self.save_clip('effects'),clip and clip.get('effects')),('Save the sound effects of the clip…',lambda:self.save_clip('sound'),clip),('Save the transition of the clip…',lambda:self.save_clip('transition'),clip and clip.get('transition')),('Save the material of the 3D object…',self.save_material,thing is not None),None,('Import a package…',self.bring,True),('Export as a package…',self.send,a),None,('Edit the description…',self.describe,own),('Remove from the library',self.drop,own)]
        for r in rows:
            if r is None:m.addSeparator();continue
            act=m.addAction(r[0]);act.setEnabled(bool(r[2]));act.triggered.connect(lambda _=False,fn=r[1]:fn())
    def ask(self,title,name,category):
        a=self.current();d=Describe(self,title,name,category,copy=a['name'] if a and not a.get('builtin') else None);return (d.values(),a['id'] if d.copy and d.copy.isChecked() else None) if d.exec() else (None,None)
    def store(self,make,title,name,category):
        v,old=self.ask(title,name,category)
        if v:self.saving(lambda:library.keep(make(**v),old))
    def saving(self,work):
        def done(r):
            a,how=r;self.e.notify(f"“{a['name']}” is already in the library." if how else f"“{a['name']}” is saved in the library.");self.reveal(a)
        self.e.background(work,done,True,lambda exc:self.e.notify(said(exc)))
    def reveal(self,a):
        self.search.clear();self.category.setCurrentIndex(0);self.which.setCurrentText('My assets' if not a.get('builtin') else 'All assets');self.build()
        for i in map(self.list.item,range(self.list.count())):
            if i.data(ID)==a['id']:self.list.setCurrentItem(i);self.list.scrollToItem(i)
    def save_layer(self):
        e=self.e;v=next((v for v in e.p.get('layers',[]) if v['id']==e.canvas.selected),None)
        if v:self.store(lambda p=e.p,**k:library.from_layers(p,[v['id']],**k),'Save the layer as an asset',v.get('name') or v['kind'],library.guess('layers',dict(layers=[v])))
    def save_clip(self,what):self.store(lambda p=self.e.p,k_=self.e.sel,**k:library.from_clip(p,k_,what,**k),'Save as an asset',dict(effects='My effects',sound='My sound',transition='My transition')[what],library.guess(what,None))
    def save_material(self):c=self.e.coding;t=c.thing();self.store(lambda p=self.e.p,**k:library.from_object(p,c.layer()['id'],t.name,**k),'Save the material as an asset',t.name.capitalize()+' material','Materials')
    def bring(self):
        names,_=QFileDialog.getOpenFileNames(self,'Import assets','',f'HoshiFrame assets (*{library.SUFFIX})');self.load(names)
    def load(self,names):
        if not names:return
        def work():
            good=[];bad=[]
            for n in names:
                try:good.append(library.load(n))
                except (ValueError,SceneError,OSError) as exc:bad.append(f'{Path(n).name}: {said(exc)}')
            return good,bad
        def done(r):
            good,bad=r
            if good:self.reveal(good[-1][0])
            new=sum(how is None for _,how,_ in good);text=[f'{new} imported.' if new else '',(f"“{good[0][0]['name']}” is already in the library." if len(good)==1 else f'{len(good)-new} were already in the library.') if len(good)>new else '',*bad];lost=sorted({f for _,_,m in good for f in m});text+=['Missing fonts: '+', '.join(lost)+'. Import them with the Text panel.'] if lost else [];self.e.notify(' '.join(t for t in text if t),9000)
        self.e.background(work,done,True,lambda exc:self.e.notify(said(exc)))
    def send(self):
        a=self.current();import re
        path,_=QFileDialog.getSaveFileName(self,'Export the asset',re.sub(r'[<>:"/\\|?*]','',a['name'])+library.SUFFIX,f'HoshiFrame assets (*{library.SUFFIX})')
        if path:self.e.background(lambda:library.export(a['id'],path),lambda f:self.e.notify(f'Saved {Path(f).name}.'),True,lambda exc:self.e.notify(said(exc)))
    def describe(self):
        a=self.current();d=Describe(self,'Description',a['name'],a.get('category','Other'),a.get('about',''),a.get('tags',[]),a.get('author',''),a.get('license',''))
        if d.exec():
            try:self.reveal(library.rename(a['id'],**d.values()))
            except ValueError as exc:self.e.notify(str(exc))
    def drop(self):
        a=self.current()
        if QMessageBox.question(self,'Remove from the library',f"Remove “{a['name']}”? Projects that use it keep working.")==QMessageBox.Yes:library.remove(a['id'])
