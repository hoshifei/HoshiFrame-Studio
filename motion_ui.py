"""Motion Studio panel. Everything here edits ordinary canvas layers."""
import json
from widgets import *
from fields import *
from engine import motion,mockup,art
from engine.templates import TEMPLATES,defaults
from engine.project import edit
from motion_extra import TypingLane,Follow,Stack,sync_dialog

STYLE=[('Size and depth',['scale','rx','ry']),('Text',['size']),('Border',['border','border_color']),('Shadow',['shadow','shadow_blur','shadow_x','shadow_y','shadow_color']),('Glow',['glow','glow_size','glow_color'])]
NAMES=dict(scale='Scale',rx='Tilt up or down',ry='Turn left or right',size='Font size (0 fits)',border='Width',border_color='Color',shadow='Strength',shadow_blur='Softness',shadow_x='Shift right',shadow_y='Shift down',shadow_color='Color',glow='Strength',glow_size='Softness',glow_color='Color',angle='Angle')
def folder():
    f=Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))/'Compositions';return f

class MotionStudio(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e;self.shown=None;self.busy=False
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);self.tabs=QTabWidget();l.addWidget(self.tabs)
        def page(title):
            w=QWidget();v=QVBoxLayout(w);v.setContentsMargins(4,6,4,4);s=QScrollArea();s.setWidgetResizable(True);s.setFrameShape(QFrame.NoFrame);s.setWidget(w);self.tabs.addTab(s,title);return v
        a=page('Templates');self.templates=QListWidget();self.templates.setMinimumHeight(150);self.templates.setAccessibleName('Templates')
        for name,(about,_) in TEMPLATES.items():
            i=QListWidgetItem(name+'\n'+about,self.templates);i.setData(Qt.UserRole,name)
        self.options=QFormLayout();self.values={};self.templates.currentRowChanged.connect(lambda _:self.describe());self.templates.itemDoubleClicked.connect(lambda _:self.add())
        a.addWidget(self.templates);a.addLayout(self.options);a.addWidget(btn('Add at playhead',self.add,'primary'))
        label=QLabel('My compositions');label.setObjectName('section');a.addWidget(label);self.saved=QListWidget();self.saved.setMinimumHeight(60);self.saved.setMaximumHeight(110);self.saved.itemDoubleClicked.connect(lambda _:self.insert());a.addWidget(self.saved)
        a.addWidget(box(btn('Add',self.insert),btn('Save selection…',self.keep),btn('Import…',self.load),btn('Export…',self.write),btn('Delete',self.drop)));a.addStretch()
        b=page('Style');self.title=QLabel();self.title.setObjectName('section');b.addWidget(self.title);self.style_form=QFormLayout();self.widgets={};self.keys={}
        for heading,names in STYLE:
            h=QLabel(heading);h.setObjectName('section');self.style_form.addRow(h);self.widgets['#'+heading]=h
            for k in names:self.row(k)
        self.style_form.addRow('Fill',self.make('fill',Choice(('solid','gradient'),'solid')));self.style_form.addRow('End color',self.make('accent',Color('#43dedb')));self.row('angle')
        self.style_form.addRow('Font',self.make('font',Font('Segoe UI Bold')));self.style_form.addRow('Align',self.make('align',Choice(('left','center','right'),'center')))
        self.reveal=Choice(('None',*motion.REVEAL_STYLES),'None');self.by=Choice(motion.REVEALS,'word');self.each=Slide(10,1000,120,'ms',True);self.out=Check(False);self.out.setText('Also leave')
        for w in (self.reveal,self.by,self.each,self.out):w.done.connect(lambda _:self.set_reveal())
        self.reveal_row=box(self.by,self.each,self.out);self.style_form.addRow('Text entrance',self.reveal);self.style_form.addRow(self.reveal_row);b.addLayout(self.style_form)
        self.follow=Follow(self);self.stack=Stack(self);b.addWidget(self.follow);b.addWidget(self.stack)
        h=QLabel('Keyframe easing');h.setObjectName('section');b.addWidget(h);self.ease=Choice((*motion.EASES,'Custom…'),'Linear');self.ease.setToolTip('Used from the key at or before the playhead until the next key')
        b.addWidget(box(self.ease,btn('Apply here',lambda:self.set_ease(False)),btn('All keys',lambda:self.set_ease(True))))
        h=QLabel('Arrange');h.setObjectName('section');b.addWidget(h)
        self.members=QListWidget();self.members.setSelectionMode(QAbstractItemView.ExtendedSelection);self.members.setMinimumHeight(110);self.members.setToolTip('Select several layers to group them. Lower rows are behind.');self.members.itemClicked.connect(self.choose);b.addWidget(self.members)
        b.addWidget(box(btn('Group',self.group),btn('Ungroup',self.ungroup),None));b.addWidget(box(btn('Add camera',lambda:e.canvas.add('Camera')),btn('Add adjustment layer',lambda:e.canvas.add('Adjustment')),None));b.addWidget(box(btn('Pulse on beats',self.pulse),btn('React to sound…',self.react),None));b.addStretch()
        c=page('Code');self.none=QLabel('Select a code layer, or add the Code editor template.');self.none.setWordWrap(True);c.addWidget(self.none);self.code_box=QWidget();c.addWidget(self.code_box);f=self.code_form=QFormLayout(self.code_box);f.setContentsMargins(0,0,0,0);self.code={}
        def put(label,key,w):
            self.code[key]=w;w.done.connect(lambda v,k=key:self.set_code(k,v));f.addRow(label,w) if label else f.addRow(w)
        note=QLabel('Shown as a picture. This text is never run.');note.setObjectName('muted');f.addRow(note);put('','text',Body('',170))
        put('Style','style',Choice(('editor','terminal'),'editor'));put('Language','language',Choice(mockup.WORDS,'Python'));put('Theme','theme',Choice(mockup.THEMES,'Hoshi Night'));put('Window','chrome',Choice(('mac','windows','none'),'mac'));put('File name','title',Line(''));put('Tabs (comma)','tabs',Line(''));put('Font','font',Choice(('Consolas','Consolas Bold','Cascadia Mono','Courier New'),'Consolas'));put('Font size','size',Slide(8,120,26,whole=True))
        put('Cursor','cursor',Choice(('bar','block','line','none'),'bar'));put('Line numbers','numbers',Check(True));put('Mark active line','active_line',Check(True));put('Highlight lines','highlight',Line(''))
        put('Type by','typing.by',Choice(('character','word','line','none'),'character'));put('Speed per second','typing.speed',Slide(1,200,18));put('Natural pauses','typing.pauses',Slide(0,100,40,'%'));put('Start after','typing.start',Slide(0,60,0,'s'));put('Auto indent','typing.indent',Check(True));put('Auto scroll','typing.scroll',Check(True));put('Key sounds','typing.sound',Slide(0,100,0,'%'))
        put('Steps','script',Body('',110));self.code['script'].setToolTip('Optional, one JSON step per line. Steps: type, output, command, delete, select, pause, theme, move, highlight. "at" sets a time in seconds.')
        f.addRow(box(btn('Add step…',self.step),btn('Fit layer to typing',self.fit)))
        h=QLabel('Typing times');h.setObjectName('section');f.addRow(h);self.lane=TypingLane(self);f.addRow(self.lane);f.addRow(box(btn('Sync to sound…',lambda:sync_dialog(self)),None))
        h=QLabel('Code look');h.setObjectName('section');f.addRow(h)
        put('Line height','line_height',Slide(1,3,1.5));put('Letter spacing','spacing',Slide(-4,30,0));put('Side padding','pad_x',Slide(0,300,0,whole=True));put('Top and bottom','pad_y',Slide(0,300,0,whole=True));put('Gutter','gutter',Slide(0,200,0,whole=True));put('Interface size','ui_size',Slide(8,60,19,whole=True))
        put('Indent guides','guides',Check(False));put('Bracket colors','brackets',Check(False));put('Status bar','status',Check(False));put('Smooth cursor','glide',Check(False));c.addStretch()
        self.templates.setCurrentRow(0);self.fill_saved();self.refresh()
    # Templates ------------------------------------------------------------
    def describe(self):
        clear(self.options);name=self.templates.currentItem().data(Qt.UserRole);self.values={}
        for k,v in TEMPLATES[name][1].items():
            w=field(v[0] if isinstance(v,list) else v,v if isinstance(v,list) else None);self.values[k]=w;self.options.addRow(k.replace('_',' ').title(),w)
    def add(self):
        name=self.templates.currentItem().data(Qt.UserRole);self.place(dict(template=name,options={k:w.value() for k,w in self.values.items()}))
    def place(self,what):
        """Insert as one undo step and select the new group."""
        e=self.e;n=len(e.p.get('layers',[]))
        if e.apply([dict(action='layer',mode='insert',at=e.f,**what)]):
            new=e.p['layers'][n:];e.canvas.selected=next((v['id'] for v in new if v['kind']=='Code'),new[0]['id']);e.canvas.refresh();e.pick_layer();e.seek(e.f+min(e.p['fps'],new[0]['length']-1))
    def fill_saved(self):
        self.saved.clear()
        for f in sorted(folder().glob('*.json')) if folder().is_dir() else []:self.saved.addItem(f.stem)
    def chosen(self):
        i=self.saved.currentItem()
        if not i:self.e.notify('Choose a saved composition first.')
        return folder()/(i.text()+'.json') if i else None
    def insert(self):
        f=self.chosen()
        if f:self.place(dict(composition=self.read(f)))
    def read(self,f):
        if f.stat().st_size>20<<20:raise ValueError('This composition is too large')
        return json.loads(f.read_text(encoding='utf8'))
    def keep(self,name=None):
        v=self.e.canvas.current()
        if not v:return self.e.notify('Select a layer or group first.')
        from projects import valid_name
        if name is None:
            name,ok=QInputDialog.getText(self,'Save composition','Name',text=v.get('name') or v['kind'])
            if not ok:return
        data=motion.pack(self.e.p,self.picked() or [v['id']],valid_name(name.strip()));f=folder()/(name.strip()+'.json')
        if f.exists() and QMessageBox.question(self,'Replace composition',f'Replace "{f.stem}"?')!=QMessageBox.Yes:return
        f.parent.mkdir(parents=True,exist_ok=True)
        from engine.project import atomic
        atomic(f,json.dumps(data).encode());self.fill_saved();self.e.notify('Saved composition '+f.stem)
    def load(self):
        name=QFileDialog.getOpenFileName(self,'Import composition','','HoshiFrame composition (*.json)')[0]
        if name:self.place(dict(composition=self.read(Path(name))))
    def write(self):
        f=self.chosen()
        if not f:return
        name=QFileDialog.getSaveFileName(self,'Export composition',f.name,'HoshiFrame composition (*.json)')[0]
        if name:Path(name).write_bytes(f.read_bytes())
    def drop(self):
        f=self.chosen()
        if f and QMessageBox.question(self,'Delete composition',f'Delete the saved composition "{f.stem}"? Projects that already use it keep their layers.')==QMessageBox.Yes:f.unlink();self.fill_saved()
    # Style ----------------------------------------------------------------
    def make(self,k,w):self.widgets[k]=w;w.done.connect(lambda v:self.set(k,v));return w
    def row(self,k):
        if k in motion.EXTRA:
            lo,hi,v=motion.EXTRA[k];w=self.make(k,Slide(lo,hi,v,whole=True));w.live.connect(lambda v:self.set(k,v,True));key=btn('◇',lambda:self.key(k),'key');key.setFixedSize(24,22);key.setToolTip('Set or remove a key at the playhead');self.keys[k]=key;self.style_form.addRow(NAMES[k],box(w,key))
        else:self.style_form.addRow(NAMES[k],self.make(k,Color('#000000')))
    def set(self,k,v,live=False):
        item=self.e.canvas.current()
        if not item or self.busy:return
        at=self.e.f-item['at']
        op=dict(action='layer',id=item['id'],mode='key',property=k,frame=self.e.f,value=v) if item['keys'].get(k) and 0<=at<item['length'] else dict(action='layer',id=item['id'],mode='set',properties={k:v})
        if live:
            try:self.e.preview(edit(self.e.p,[op]))
            except ValueError as exc:self.e.notify(str(exc))
        else:self.e.preview(None);self.e.apply([op])
    def key(self,k):
        v=self.e.canvas.current()
        if not v:return
        x=self.e.f-v['at']
        if not 0<=x<v['length']:return self.e.notify('Move the playhead inside the layer to set a key.')
        self.e.apply([dict(action='layer',mode='key',id=v['id'],property=k,frame=self.e.f,value=None if str(x) in v['keys'].get(k,{}) else self.widgets[k].value())])
    def set_reveal(self):
        v=self.e.canvas.current()
        if v and not self.busy:self.set('reveal',None if self.reveal.value()=='None' else dict(by=self.by.value(),style=self.reveal.value(),each=self.each.value(),duration=v.get('reveal',{}).get('duration',400),out=self.out.value()))
    def set_ease(self,every):
        v=self.e.canvas.current()
        if not v or not any(v['keys'].values()):return self.e.notify('Select a layer with keyframes first.')
        ease=self.ease.value()
        if ease=='Custom…':
            text,ok=QInputDialog.getText(self,'Custom curve','Four numbers x1, y1, x2, y2',text='0.3, 0, 0.1, 1')
            if not ok:return
            try:ease=[float(n) for n in text.split(',')]
            except ValueError:return self.e.notify('Write four numbers separated by commas.')
        if every:return self.e.apply([dict(action='layer',mode='ease',id=v['id'],ease=ease)])
        ops=[]
        for k,points in v['keys'].items():
            before=[int(f) for f in points if int(f)<=self.e.f-v['at']]
            if before:ops.append(dict(action='layer',mode='ease',id=v['id'],property=k,frame=v['at']+max(before),ease=ease))
        self.e.apply(ops) if ops else self.e.notify('There is no key before the playhead.')
    def picked(self):return [i.data(Qt.UserRole) for i in self.members.selectedItems()]
    def choose(self,item):
        self.e.canvas.selected=item.data(Qt.UserRole);marked=self.picked();self.e.canvas.refresh();self.e.pick_layer()
        for i in range(self.members.count()):self.members.item(i).setSelected(self.members.item(i).data(Qt.UserRole) in marked)
    def group(self):
        ids=self.picked()
        if not ids:return self.e.notify('Select one or more layers in the list.')
        from engine.project import uid
        new=uid();
        if self.e.apply([dict(action='layer',mode='group',id=None,ids=ids,new=new)]):self.e.canvas.selected=new;self.e.canvas.refresh();self.e.pick_layer()
    def ungroup(self):
        v=self.e.canvas.current()
        if not v or v['kind']!='Group':return self.e.notify('Select a group first.')
        self.e.apply([dict(action='layer',mode='ungroup',id=v['id'])])
    def pulse(self):
        v=self.e.canvas.current();beats=self.e.p.get('beats',[])
        if not v:return self.e.notify('Select a layer first.')
        if not beats:return self.e.notify('Detect beats first: select a clip with music, then Markers → Detect beats.')
        self.e.apply([dict(action='layer',mode='pulse',id=v['id'],frames=[f for f in beats if v['at']<=f<v['at']+v['length']])])
    def react(self):
        """Write keyframes that follow the loudness of the timeline."""
        v=self.e.canvas.current()
        if not v:return self.e.notify('Select a layer first.')
        name,ok=QInputDialog.getItem(self,'React to sound','Property',['scale','glow','opacity','y','rotation'],0,False)
        if not ok:return
        amount,ok=QInputDialog.getInt(self,'React to sound','Change at full loudness',12,-500,500)
        if ok:
            import services
            try:services.start_react(self.e,v['id'],name,amount);self.e.notify('Listening to the timeline…')
            except ValueError as exc:self.e.notify(str(exc))
    # Code -----------------------------------------------------------------
    def set_code(self,k,v):
        item=self.e.canvas.current()
        if self.busy or not item or 'code' not in item:return
        c=json.loads(json.dumps(item['code']))
        try:
            if k=='tabs':v=[t.strip() for t in v.split(',') if t.strip()]
            elif k=='highlight':v=sorted({n for part in v.replace(' ','').split(',') if part for a,_,b in [part.partition('-')] for n in range(int(a),int(b or a)+1)})
            elif k=='script':v=[json.loads(row) for row in v.split('\n') if row.strip()]
        except ValueError:return self.e.notify('Use line numbers such as 2, 4-6.' if k=='highlight' else 'Each step must be one line of JSON.')
        if k.startswith('typing.'):c['typing'][k[7:]]=v
        elif k in mockup.LOOKS and v==mockup.LOOKS[k][2] or k in mockup.FLAGS and not v:c.pop(k,None)
        else:c[k]=v
        if c!=item['code']:self.e.apply([dict(action='layer',mode='set',id=item['id'],properties=dict(code=c))])
    def step(self):
        v=self.e.canvas.current()
        if not v or 'code' not in v:return
        kind,ok=QInputDialog.getItem(self,'Add step','Step',list(mockup.STEPS),0,False)
        if not ok:return
        sample=dict(type=dict(text='new text'),output=dict(text='output\n'),command=dict(text='command'),delete=dict(count=5),select=dict(count=5),pause=dict(seconds=1),theme=dict(name='Ocean'),move=dict(line=1),highlight=dict(lines=[1]))[kind]
        w=self.code['script'];w.setPlainText((w.toPlainText().rstrip()+'\n').lstrip()+json.dumps(dict(do=kind,**sample)));w.flush()
    def fit(self):
        v=self.e.canvas.current()
        if v and 'code' in v and v['speed']:
            from engine.timing import rate
            n=round((mockup.duration(v['code'])*100/v['speed']+1.5)*rate(self.e.p));up=next((g for g in self.e.p['layers'] if g['id']==v.get('parent')),None)
            self.e.apply([dict(action='layer',mode='set',id=v['id'],properties=dict(length=n))]+([dict(action='layer',mode='set',id=up['id'],properties=dict(length=max(up['length'],v['at']+n-up['at'])))] if up else []))
    # State ------------------------------------------------------------------
    def refresh(self):
        self.busy=True;layers=self.e.p.get('layers',[]);v=self.e.canvas.current();ids={n['id']:n for n in layers}
        def depth(n):
            k=0
            while n.get('parent'):n=ids[n['parent']];k+=1
            return k
        marked=set(self.picked());marked=marked if len(marked)>1 and v and v['id'] in marked else set();self.members.clear()
        for n in reversed(layers):
            i=QListWidgetItem('    '*depth(n)+(n.get('name') or (n['text'].split('\n')[0][:26] if n['kind']=='Text' else n['kind'])),self.members);i.setData(Qt.UserRole,n['id']);i.setSelected(n['id'] in marked or bool(v) and n['id']==v['id'])
        self.title.setText((v.get('name') or v['kind']) if v else 'Select a layer to style it');flat=bool(v) and v['kind'] not in ('Group','Camera','Adjustment');text=bool(v) and v['kind']=='Text'

        shape=text or bool(v) and v['kind'] in ('Rectangle','Ellipse','Pen');gradient=bool(v) and v.get('fill')=='gradient'
        for k,w in self.widgets.items():
            on=bool(v) and (k in ('scale','#Size and depth') or k in ('rx','ry') and v['kind']!='Group' or k in ('size','font','align','#Text') and text or k=='fill' and shape or k in ('angle','accent') and gradient or flat and (k.split('_')[0].strip('#').lower() in ('border','shadow','glow')))
            self.style_form.setRowVisible(w.parentWidget() if k in self.keys else w,bool(on))
            if v and k[0]!='#':
                d=art.at(v,max(v['at'],min(self.e.f,v['at']+v['length']-1)),self.e.p['fps']) if v['keys'].get(k) else v
                w.set(d.get(k,motion.EXTRA[k][2] if k in motion.EXTRA else {'font':'Segoe UI Bold','align':'center','fill':'solid','border_color':'#ffffff','glow_color':v['color']}.get(k,'#000000')))
        for k,b in self.keys.items():b.setText('◆' if v and str(self.e.f-v['at']) in v['keys'].get(k,{}) else '◇')
        self.style_form.setRowVisible(self.reveal,text);self.style_form.setRowVisible(self.reveal_row,text and bool(v.get('reveal')))
        if text:
            r=v.get('reveal') or {};self.reveal.set(r.get('style','None'));self.by.set(r.get('by','word'));self.each.set(r.get('each',120));self.out.set(r.get('out',False))
        self.follow.refresh(v);self.stack.refresh(v);self.lane.update();c=v.get('code') if v else None;self.none.setVisible(not c);self.code_box.setVisible(bool(c))
        if c:
            for k,w in self.code.items():
                value=c['typing'][k[7:]] if k.startswith('typing.') else ', '.join(map(str,c[k])) if k in ('tabs','highlight') else '\n'.join(json.dumps(s,ensure_ascii=False) for s in c[k]) if k=='script' else c.get(k,mockup.LOOKS[k][2] if k in mockup.LOOKS else False)
                w.set(value)
        self.busy=False
