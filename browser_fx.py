from widgets import *
from engine.registry import REGISTRY,action,is_filter
from engine.project import edit
from icons import tool
from engine import fx as params
import fields

NAME=Qt.UserRole
MODES=['All','Effects','Filters','Transitions','Audio effects','Favorites','Recent']

class Library(QTreeWidget):
    def mimeData(self,items):
        data=QMimeData()
        if items and items[0].data(0,NAME):data.setData('application/x-hoshiframe-effect',items[0].data(0,NAME).encode())
        return data

def sample(size=(240,135)):
    """Colorful stand-in used when there is no program frame."""
    from PIL import Image,ImageDraw
    w,h=size;im=Image.linear_gradient('L').resize(size);im=Image.merge('RGB',(im.point(lambda v:40+v*.7),im.point(lambda v:60+v*.35),im.point(lambda v:150-v*.2)))
    d=ImageDraw.Draw(im);d.ellipse((w*.62,h*.14,w*.8,h*.46),fill='#ffe3b0');d.polygon([(0,h),(w*.3,h*.42),(w*.62,h)],fill='#3a2f6b');d.polygon([(w*.35,h),(w*.7,h*.55),(w,h)],fill='#251f4a');return im

def preview(name,frame):
    """Render one catalog entry with the same functions used for playback and export."""
    from engine.effects import apply
    from engine.transitions import combine
    from PIL import Image
    im=(frame or sample()).convert('RGB');im.thumbnail((240,135));meta=REGISTRY[name]
    if meta['kind']=='transition':
        other=sample(im.size);return combine(im,other,.5,dict(name=name,frames=12,align='center',soft=10,ease=False,reverse=False)).convert('RGB')
    amount=meta['default'];item=params.item(name) if name in params.SPEC else dict(name=name,amount=amount,enabled=True)
    if name=='Color adjust':item['params'].update(exposure=.4,contrast=25,temperature=35)
    out=apply(im,dict(effects=[item],start=0,length=600),amount//2 if name.endswith(' in') else 0,im.width)
    base=Image.new('RGB',im.size,'#151620');out=out.resize(im.size) if out.size!=im.size else out
    base.paste(out,(0,0),out if out.mode=='RGBA' else None);return base

class Browser(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e;self.settings=e.settings
        self.search=QLineEdit(placeholderText='Search effects and transitions');self.search.setClearButtonEnabled(True)
        self.list=Library();self.list.setHeaderHidden(True);self.list.setIndentation(12)
        self.list.setDragEnabled(True);self.list.setDragDropMode(QAbstractItemView.DragOnly);self.list.setAccessibleName('Effects library')
        self.list.itemDoubleClicked.connect(lambda item,col:self.add(item.data(0,NAME)))
        self.search.textChanged.connect(self.build)
        self.tab=QComboBox();self.tab.addItems(MODES);self.tab.currentIndexChanged.connect(self.build)
        self.info=QLabel();self.info.setWordWrap(True);self.info.setMinimumHeight(66);self.info.setAlignment(Qt.AlignTop)
        self.picture=QLabel(alignment=Qt.AlignCenter);self.picture.setFixedSize(116,66);self.picture.setObjectName('preview')
        self.favorite=tool('star','Add to or remove from favorites',self.star,False)
        self.apply=btn('Apply to clip',lambda:self.add(self.name()),'primary')
        self.list.currentItemChanged.connect(self.describe);self.wanted=None
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(5)
        about=box(self.picture,self.info);foot=box(self.favorite,self.apply)
        for w in [self.search,self.tab,self.list,about,foot]:l.addWidget(w)
        for w in (about,foot):w.layout().setContentsMargins(0,0,0,0);w.layout().setStretch(1,1)
        l.setStretch(2,1);self.list.setMinimumHeight(60)
        self.setMinimumSize(150,60)
        self.build()
    def saved(self,mode):
        # Windows settings ignore letter case, so plain 'Recent' would overwrite the recent project list.
        return [n for n in self.settings.value('effects_'+mode.casefold(),[],type=list) if n in REGISTRY]
    def category(self,name):self.search.clear();self.tab.setCurrentText(name)
    def name(self):
        item=self.list.currentItem();return item.data(0,NAME) if item else None
    def describe(self,item=None,*_):
        name=self.name();meta=REGISTRY.get(name)
        self.apply.setEnabled(bool(meta));self.favorite.setEnabled(bool(meta));self.picture.setVisible(not meta or meta['kind']!='audio_fx')
        if not meta:self.info.setText('Choose an item, then drag it onto a clip or apply it to the selected clip.');self.picture.clear();self.wanted=None;return
        where={'effects':'Applies to video clips and images.','transition':'Applies to the second of two touching video clips.','audio_fx':'Applies to audio clips.'}[meta['kind']]
        self.info.setText(f"<b>{name}</b><br>{meta['about']}. {where}")
        self.apply.setText({'transition':'Apply to cut'}.get(meta['kind'],'Apply to clip'))
        self.favorite.setChecked(name in self.saved('Favorites'))
        if meta['kind']!='audio_fx':
            self.wanted=name;frame=self.e.program.original
            self.picture.setText('Rendering preview…')
            QTimer.singleShot(90,self,lambda:name==self.wanted and self.isVisible() and self.e.background(lambda:preview(name,frame),lambda im:name==self.wanted and self.picture.setPixmap(pix(im).scaled(self.picture.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)),quiet=True))
    def star(self):
        if self.name():
            self.settings.setValue('effects_favorites',sorted(set(self.saved('Favorites'))^{self.name()}))
            if self.tab.currentText()=='Favorites':self.build()
    def build(self,*_):
        self.list.clear();folders={}
        mode=self.tab.currentText();q=self.search.text().casefold()
        for name in self.saved(mode) if mode in ('Favorites','Recent') else list(REGISTRY):
            meta=REGISTRY.get(name)
            if not meta:continue
            kind=meta['kind']
            if mode=='Effects' and (kind!='effects' or is_filter(name)) or mode=='Filters' and (kind!='effects' or not is_filter(name)) or mode=='Transitions' and kind!='transition' or mode=='Audio effects' and kind!='audio_fx':continue
            group={'Grade':'Color looks','Essentials':'Basics','Sound':'Audio effects'}.get(meta['category'],meta['category'])
            if mode=='Filters':group='Color looks'
            if q not in (group+' '+name+' '+meta['about']).casefold():continue
            if group not in folders:folders[group]=QTreeWidgetItem(self.list,[group]);folders[group].setFlags(Qt.ItemIsEnabled)
            leaf=QTreeWidgetItem(folders[group],[name]);leaf.setData(0,NAME,name);leaf.setToolTip(0,meta['about'])
        if q or mode!='All':self.list.expandAll()
        if not folders:
            empty=QTreeWidgetItem(self.list,['Nothing found' if q or mode not in ('Favorites','Recent') else 'Nothing here yet']);empty.setFlags(Qt.NoItemFlags)
        self.describe()
    def add(self,name,key=None):
        if name not in REGISTRY:return
        # An effect dropped on one of several selected clips goes to all of them.
        chosen=self.e.selection();ids=chosen if not key or key in chosen else {key};kind=REGISTRY[name]['kind']
        if not ids:return self.e.notify('Select a clip on the timeline first, or drag the effect onto one.')
        if not self.e.bulk(ids,do='add',name=name):return
        lead=key or self.e.sel or next(iter(ids));c=next(c for c in self.e.p['clips'] if c['id']==lead)
        if kind=='audio_fx' and c['track'][0]!='A':
            from engine.project import paired
            c=paired(self.e.p,c) or c
        self.e.select(c['id'] if len(ids)<2 else lead,ids if len(ids)>1 else None)
        self.settings.setValue('effects_recent',([name]+[n for n in self.saved('Recent') if n!=name])[:16])
        self.e.panels.open(self.e.prop);self.e.inspect.show_page('FX')
        self.e.fx.kind.setCurrentIndex(['effects','audio_fx','transition'].index(kind));self.e.fx.reload(max(0,len(self.e.fx.items())-1))

def fieldrow(w,key):
    row=box(w,key);row.layout().setContentsMargins(0,0,0,0);return row

class StackInspector(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e
        self.kind=QComboBox();self.kind.addItems(['Video effects','Audio effects','Transition into this clip'])
        self.kind.currentIndexChanged.connect(lambda _:self.reload())
        self.list=QListWidget();self.list.setMinimumHeight(70);self.list.setMaximumHeight(110)
        self.list.currentRowChanged.connect(self.select)
        self.amount=QSpinBox(minimum=0,maximum=100)
        self.amount.setKeyboardTracking(False)
        self.amount.valueChanged.connect(lambda n:self.change('amount',n))
        self.slide=QSlider(Qt.Horizontal);self.slide.setAccessibleName('Effect amount')
        self.slide.valueChanged.connect(self.sliding);self.slide.sliderReleased.connect(lambda:self.amount.setValue(self.slide.value()))
        self.unit=QLabel('Amount');self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted')
        self.key=btn('◇',self.keyframe,'key');self.key.setToolTip('Set or remove an amount key at the playhead');self.key.setFixedSize(24,24)
        self.align=QComboBox();self.align.addItems(['center','start','end']);self.align.setToolTip('Position relative to the cut')
        self.soft=QSpinBox(maximum=100,suffix=' %');self.soft.setToolTip('Wipe softness')
        self.way=QComboBox()
        for label,v in (('Horizontal',(False,False)),('Horizontal, reversed',(True,False)),('Vertical',(False,True)),('Vertical, reversed',(True,True))):self.way.addItem(label,v)
        self.ease=QComboBox()
        for label,v in (('Even',False),('Smooth',True),('Speeds up','in'),('Slows down','out')):self.ease.addItem(label,v)
        self.smear=QSpinBox(maximum=100,suffix=' %');self.smear.setToolTip('Blur along the movement, for moving transitions and wipes')
        self.hold=QCheckBox('Repeat the edge frame');self.hold.setToolTip('For clips without spare frames beyond the cut. The first or last frame stands still during the transition.')
        for w in (self.align,self.way,self.ease):w.activated.connect(lambda _:self.apply_transition())
        for w in (self.soft,self.smear):w.setKeyboardTracking(False);w.valueChanged.connect(lambda _:self.apply_transition())
        self.hold.clicked.connect(lambda _:self.apply_transition())
        self.transition=QWidget();form=QFormLayout(self.transition);form.setContentsMargins(0,0,0,0)
        for label,w in (('Position',self.align),('Direction',self.way),('Speed',self.ease),('Soft edge',self.soft),('Motion blur',self.smear),('Short sources',self.hold)):form.addRow(label,w)
        self.controls=box(btn('Up',lambda:self.change('move',-1)),btn('Down',lambda:self.change('move',1)),btn('On / off',lambda:self.change('toggle')),btn('Reset',lambda:self.change('reset')))
        self.param_box=QWidget();self.param_form=QFormLayout(self.param_box);self.params={};self.param_name=None
        self.code_btn=btn('Edit shader text…',self.open_code);self.code_btn.setToolTip('Open it in Creative Coding')
        self.upgrade=btn('Use separate controls',lambda:self.change('params'));self.upgrade.setToolTip('Replaces the single amount with its own controls. The look changes slightly.')
        l=QVBoxLayout(self);l.setContentsMargins(8,8,8,8)
        for w in [self.kind,self.list,self.about,box(self.unit,self.slide,self.amount,self.key),self.param_box,self.code_btn,self.upgrade,self.controls,self.transition,box(btn('Add effect…',self.browse,'primary'),btn('Remove',lambda:self.change('delete')))]:
            if w.layout():w.layout().setContentsMargins(0,0,0,0)
            l.addWidget(w)
        l.addStretch()
    def open_code(self):self.e.shaders.open(dict(where='transition' if self.field()=='transition' else 'effect',id=self.e.sel,index=max(0,self.list.currentRow())))
    def browse(self):
        self.e.library.show();self.e.library.raise_()
        if self.e.page=='Essential':
            import workspace;workspace.browse(self.e,'Transitions' if self.field()=='transition' else 'Effects')
        if self.field()=='audio_fx':self.e.effects_browser.category('Audio effects')
    def field(self):return ['effects','audio_fx','transition'][self.kind.currentIndex()]
    def items(self):
        from copy import deepcopy
        value=deepcopy((self.e.current() or {}).get(self.field()))
        if self.field()=='transition':return [value] if value else []
        return value or []
    def reload(self,row=0):
        self.list.blockSignals(True);self.list.clear();unit=lambda i:REGISTRY[i['name']]['unit']
        for item in self.items():
            self.list.addItem(('●  ' if item.get('enabled',True) else '○  ')+params.title_of(item)+f"   {item.get('amount',item.get('frames'))} {unit(item)}"+('   ◆' if item.get('keys') else ''))
        self.list.setCurrentRow(row);self.list.blockSignals(False);self.select(row)
    def select(self,i):
        items=self.items()
        active=0<=i<len(items)
        trans=self.field()=='transition'
        self.controls.setVisible(not trans);self.transition.setVisible(trans);self.transition.setEnabled(active);self.controls.setEnabled(active)
        self.param_box.setVisible(False);self.code_btn.setVisible(False);self.upgrade.setVisible(False)
        self.amount.setEnabled(active);self.slide.setEnabled(active);self.key.setVisible(False)
        if not active:self.about.setText('Select a clip first.' if not self.e.current() else 'Nothing applied yet.');return
        item=items[i];meta=REGISTRY[item['name']]
        self.about.setText(meta['about']);self.key.setVisible(meta['keys'])
        self.unit.setText('Length' if meta['unit']=='frames' else 'Mix' if 'params' in item else 'Amount')
        self.show_params(item)
        for w in (self.amount,self.slide):
            w.blockSignals(True)
            w.setRange(meta['minimum'],meta['maximum'] if w is self.amount or meta['unit']!='frames' else min(120,meta['maximum']))
            w.setValue(item['frames'] if trans else item['amount'])
            w.blockSignals(False)
        self.amount.setSuffix(' fr' if meta['unit']=='frames' else ' %')
        if trans:
            from engine.transitions import TRAVEL
            for w in (self.soft,self.smear):w.blockSignals(True)
            self.align.setCurrentText(item.get('align','center'));self.soft.setValue(item.get('soft',0));self.smear.setValue(item.get('blur',0));self.hold.setChecked(item.get('hold',False))
            self.way.setCurrentIndex(item.get('reverse',False)+2*item.get('vertical',False));e=item.get('ease',False);self.ease.setCurrentIndex(2 if e=='in' else 3 if e=='out' else int(e));self.way.setEnabled(item['name'] in TRAVEL)
            for w in (self.soft,self.smear):w.blockSignals(False)
    def show_params(self,item):
        """One control per effect parameter. The form is rebuilt only when the effect changes."""
        name=item['name'];on='params' in item;self.param_box.setVisible(on);self.code_btn.setVisible('code' in item);shape=item.get('code',name);self.upgrade.setVisible(name in params.SPEC and not on)
        if not on:return
        if self.param_name!=shape:
            fields.clear(self.param_form);self.params={};self.param_name=shape
            for k,spec in params.spec_of(item).items():
                w=fields.field(spec['default'],spec=spec);w.setToolTip(spec.get('about',''));key=btn('◇',lambda k=k:self.set_param(k,None),'key');key.setFixedSize(24,22);key.setToolTip('Set or remove a key at the playhead')
                w.done.connect(lambda v,k=k:self.set_param(k,v))
                if hasattr(w,'live'):w.live.connect(lambda v,k=k:self.set_param(k,v,True))
                self.params[k]=(w,key);self.param_form.addRow(spec['label'],w if spec.get('color') else fieldrow(w,key))
        self.refresh_params(item)
    def refresh_params(self,item=None):
        """Follow the playhead for animated parameters."""
        items=self.items();i=self.list.currentRow();item=item or (items[i] if self.field()!='audio_fx' and 0<=i<len(items) else None);c=self.e.current()
        if not item or 'params' not in item or not c or self.param_name!=item.get('code',item['name']):return
        if self.field()=='transition':
            now=params.fresh(item)|item['params']
            for k,(w,key) in self.params.items():w.set(now[k]);key.hide()
            return
        x=self.e.f-c['at']+c['start'];now,_=params.values(item,x)
        for k,(w,key) in self.params.items():w.set(now[k]);key.setText('◆' if str(x) in item.get('pkeys',{}).get(k,{}) else '◇')
    def set_param(self,k,v,live=False):
        items=self.items();i=self.list.currentRow();c=self.e.current()
        if self.field()=='transition' and items and 'code' in items[0] and v is not None:
            items[0]['params'][k]=v;op=dict(action='transition',id=self.e.sel,config=items[0])
            if live:
                try:self.e.preview(edit(self.e.p,[op]))
                except ValueError as exc:self.e.notify(str(exc))
            else:self.e.preview(None);self.e.apply([op]);self.reload(i)
            return
        if self.field()!='effects' or not c or not 0<=i<len(items) or 'params' not in items[i]:return
        item=items[i];x=self.e.f-c['at'];points=item.get('pkeys',{}).get(k,{});t=str(x+c['start'])
        if v is None:
            if not 0<=x<c['length']:return self.e.notify('Move the playhead inside the clip to set a key.')
            if t in points:
                item['params'][k]=points.pop(t)
                if not points:item['pkeys'].pop(k)
            else:item.setdefault('pkeys',{}).setdefault(k,{})[t]=self.params[k][0].value()
        elif points and 0<=x<c['length']:points[t]=v
        else:item['params'][k]=v
        op=dict(action='effects',id=self.e.sel,items=items)
        if not live and v is not None and not points and len(self.e.selection())>1:
            self.e.preview(None);self.e.bulk(do='edit',name=item['name'],which=sum(q['name']==item['name'] for q in items[:i]),params={k:v});return self.reload(i)
        if live:
            try:self.e.preview(edit(self.e.p,[op]))
            except ValueError as exc:self.e.notify(str(exc))
        else:self.e.preview(None);self.e.apply([op]);self.reload(i)
    def sliding(self,n):
        """Live preview while dragging. One undo step on release."""
        if not self.slide.isSliderDown():return self.amount.setValue(n)
        self.amount.blockSignals(True);self.amount.setValue(n);self.amount.blockSignals(False)
        items=self.items();i=self.list.currentRow()
        if self.field()=='effects' and 0<=i<len(items):
            items[i]['amount']=n
            try:self.e.preview(edit(self.e.p,[dict(action='effects',id=self.e.sel,items=items)]))
            except ValueError as exc:self.e.notify(str(exc))
    def apply_transition(self):
        if self.field()!='transition' or not self.items():return
        item=self.items()[0];reverse,vertical=self.way.currentData();now=dict(align=self.align.currentText(),ease=self.ease.currentData(),soft=self.soft.value(),reverse=reverse)|{k:v for k,v in (('vertical',vertical),('hold',self.hold.isChecked()),('blur',self.smear.value())) if v or k in item}
        if any(item.get(k)!=v for k,v in now.items()):self.e.bulk(do='edit',name=item['name'],**now);self.reload()
    def keyframe(self):
        self.change('key')
    def change(self,command,value=0):
        items=self.items();i=self.list.currentRow()
        if not 0<=i<len(items):return
        if self.field()=='transition':
            if command=='delete':self.e.bulk(do='remove',name=items[0]['name'])
            if command=='amount':self.e.bulk(do='edit',name=items[0]['name'],frames=value)
            return
        item=items[i]
        if len(self.e.selection())>1 and command in ('amount','toggle','delete','reset'):
            # The same effect on the other selected clips follows.
            name=item['name'];which=sum(v['name']==name for v in items[:i]);self.e.preview(None)
            if command=='delete':self.e.bulk(do='remove',name=name)
            elif command=='reset':self.e.bulk(do='edit',name=name,which=which,amount=REGISTRY[name]['default'],**({'params':params.fresh(item)} if 'params' in item else {}))
            else:self.e.bulk(do='edit',name=name,which=which,**({'amount':value} if command=='amount' else {'enabled':not item['enabled']}))
            return self.reload(max(0,min(i,len(self.items())-1)))
        if command=='key':
            c=self.e.current();x=self.e.f-c['at']
            if not 0<=x<c['length']:return self.e.notify('Move the playhead inside the clip to set a key.')
            keys=item.setdefault('keys',{});t=str(x+c['start'])
            if t in keys:del keys[t]
            else:keys[t]=item['amount']
        if command=='delete':items.pop(i);i=max(0,i-1)
        if command=='params':items[i]=params.item(item['name'],100)|dict(enabled=item['enabled'])
        if command=='toggle':item['enabled']=not item['enabled']
        if command=='amount':item['amount']=value
        if command=='reset':
            item['amount']=REGISTRY[item['name']]['default'] if 'params' in item or item['name'] not in params.SPEC else 65;item.pop('keys',None)
            if 'params' in item:item['params']=params.fresh(item);item.pop('pkeys',None)
        if command=='move' and 0<=i+value<len(items):items.insert(i+value,items.pop(i));i+=value
        self.e.preview(None);self.e.op(self.field(),items=items);self.reload(i)
