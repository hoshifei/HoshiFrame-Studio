from widgets import *
from engine import art,geometry,synth
from icons import tool
from engine.project import edit

class Canvas(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e
        self.selected=None;self.drag=None;self.mode='Select';self.busy=False
        self.items=QListWidget();self.items.setFixedHeight(115)
        self.items.currentRowChanged.connect(self.pick)
        self.kind=QComboBox();self.kind.addItems(art.KINDS)
        self.props={}
        fields=QWidget();self.form=QFormLayout(fields)
        self.form.setContentsMargins(2,2,2,2);self.form.setSpacing(3)
        self.motion=QComboBox();self.motion.addItems(art.PRESETS)
        self.motion.activated.connect(lambda _:self.set(preset=self.motion.currentText()))
        self.form.addRow('Motion',self.motion)
        self.text=QLineEdit();self.text.editingFinished.connect(lambda:self.set(text=self.text.text()) if self.current() and self.text.text()!=self.current()['text'] else None)
        self.form.addRow('Text',self.text)
        self.primary=btn('Color',lambda:self.color('color'))
        self.accent=btn('End color',lambda:self.color('accent'))
        self.form.addRow(box(self.primary,self.accent))
        self.perspective=QCheckBox('Perspective')
        self.perspective.clicked.connect(lambda value:self.set(perspective=value))
        self.form.addRow(self.perspective)
        self.scene_btn=btn('Edit 3D source…',self.edit_scene)
        self.form.addRow(self.scene_btn)
        self.sync_btn=btn('Type 3D source…',self.sync_scene)
        self.form.addRow(self.sync_btn)
        self.pose_btn=btn('Pose joint…',self.pose);self.form.addRow(self.pose_btn)
        for key,(a,b) in {'at':(0,10000000),'length':(1,10000000),**{k:v[:2] for k,v in art.FIELDS.items()}}.items():
            s=QSpinBox(minimum=a,maximum=b)
            s.setKeyboardTracking(False)
            s.valueChanged.connect(lambda n,k=key:self.set(**{k:n}))
            self.props[key]=s
            if key in art.FIELDS:
                button=btn('◇',lambda k=key:self.key(k))
                button.setToolTip('Add key here or remove an existing key')
                button.setFixedSize(24,22)
                self.form.addRow(key.title(),box(s,button))
            else:self.form.addRow(key.title(),s)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setWidget(fields)
        self.tools=QWidget();tools=QHBoxLayout(self.tools);tools.setContentsMargins(0,0,0,0)
        self.buttons={}
        for name,k in [('select','Select'),('pen','Pen'),('text','Text'),('box','Rectangle'),('ellipse','Ellipse'),('cube','Cube'),('star','Bubble')]:
            b=tool(name,k+'   /   drag on the program monitor',lambda k=k:self.choose(k),k=='Select')
            self.buttons[k]=b;tools.addWidget(b)
        from tracking_ui import Track
        l=QVBoxLayout(self)
        for w in (self.tools,box(self.kind,btn('+ Layer',lambda:self.add(self.kind.currentText()),'primary')),self.items,
                  box(btn('↑',lambda:self.move(1)),btn('↓',lambda:self.move(-1)),btn('Visible',self.toggle),btn('Track…',lambda:Track(e).exec()),btn('Delete',self.remove)),self.scroll):l.addWidget(w)
        e.program.installEventFilter(self)
    def current(self):
        return next((v for v in self.e.p.get('layers',[]) if v['id']==self.selected),None)
    def choose(self,k):
        self.mode=k
        for name,b in self.buttons.items():b.setChecked(k==name)
        self.e.program.setCursor(Qt.ArrowCursor if k=='Select' else Qt.CrossCursor)
    def refresh(self):
        self.busy=True
        self.items.clear()
        if hasattr(self.e,'motion_studio'):self.e.motion_studio.refresh()
        layers=list(reversed(self.e.p.get('layers',[])))
        for v in layers:
            label=v.get('name') or v['kind']+('  '+v['text'][:16] if v['kind']=='Text' else '')
            self.items.addItem(('●   ' if v['enabled'] else '○   ')+label+f"     {v['at']}–{v['at']+v['length']}")
        row=next((i for i,v in enumerate(layers) if v['id']==self.selected),0)
        self.items.setCurrentRow(row)
        self.busy=False;self.pick(row)
    def pick(self,i):
        if self.busy:return
        layers=self.e.p.get('layers',[])
        self.selected=layers[-1-i]['id'] if 0<=i<len(layers) else None
        if self.items.hasFocus():self.e.pick_layer()
        v=self.current()
        if hasattr(self.e,'motion'):self.e.motion.update()
        if hasattr(self.e,'coding') and v and v['kind']=='3D Scene' and v['id']!=self.e.coding.key:self.e.coding.refresh()
        if hasattr(self.e,'flat') and v and v['kind']=='2D Graphic' and v['id']!=self.e.flat.key:self.e.flat.refresh()
        self.scroll.setEnabled(bool(v))
        if not v:return
        self.busy=True
        self.motion.setCurrentText(v['preset'])
        self.text.setText(v['text'])
        self.form.setRowVisible(self.text,v['kind']=='Text')
        self.perspective.setChecked(v.get('perspective',True))
        self.pose_btn.setVisible('rig' in v.get('mesh',{}))
        self.sync_btn.setVisible(v['kind']=='Code')
        self.scene_btn.setVisible(v['kind'] in ('Procedural 3D','3D Scene','2D Graphic','Shader'))
        self.perspective.setVisible('mesh' in v or v['kind']=='Procedural 3D')
        self.accent.setVisible(v['kind']=='Gradient')
        for b,k in [(self.primary,'color'),(self.accent,'accent')]:b.setStyleSheet('border-bottom:4px solid '+v[k])
        for k,s in self.props.items():
            s.blockSignals(True);s.setValue(round(v[k]));s.blockSignals(False)
            s.setToolTip('Local keyframes: '+str(v['keys'].get(k,{})))
            if k in art.FIELDS:
                row=s.parentWidget()
                visible=True
                if k in ('yaw','tilt'):visible='mesh' in v or v['kind']=='Procedural 3D'
                if k in ('blur','bend','rim','tint'):visible=v['kind'] in ('Glass panel','Bubble')
                if k=='light':visible='mesh' in v or v['kind']=='Procedural 3D' or v['kind'] in ('Glass panel','Bubble')
                if k=='radius':visible=v['kind'] in ('Glass panel','Rectangle')
                if k=='stroke':visible=v['kind']=='Pen'
                if v['kind'] in ('Group','Camera','Adjustment') and k in ('width','height','speed','radius'):visible=False
                self.form.setRowVisible(row,visible)
        self.busy=False
    def sync_scene(self):
        scenes=[v for v in self.e.p['layers'] if v['kind'] in ('Procedural 3D','3D Scene','2D Graphic')]
        if not scenes:return self.e.notify('Add a 3D Scene or 2D Graphic layer first.')
        labels=[f"{n+1}   {v.get('name',v['kind'])}   /   frame {v['at']}" for n,v in enumerate(scenes)]
        choice,ok=QInputDialog.getItem(self,'Type 3D source','Replace typing with the timed lines of',labels,0,False)
        if ok:self.change('sync',source='scene',scene=scenes[labels.index(choice)]['id'])
    def edit_scene(self):
        from procedural_ui import SceneDialog
        item=self.current()
        if item and item['kind']=='2D Graphic':self.e.coding_hub.mode('flat');return self.e.switch_page('Creative Coding')
        if item and item['kind']=='3D Scene':self.e.coding_hub.mode('scene');return self.e.switch_page('Creative Coding')
        if item and item['kind']=='Shader':return self.e.shaders.open(dict(where='layer',id=item['id'],index=0))
        if not item or item['kind']!='Procedural 3D':return
        dialog=SceneDialog(self,item,self.e.p)
        if dialog.exec() and self.current() is item:self.set(scene=dialog.source.toPlainText())
    def pose(self):
        from engine.rig import angles
        item=self.current()
        dlg=QDialog(self);dlg.setWindowTitle('Joint rotation   /   local axes')
        form=QFormLayout(dlg);joints=QComboBox()
        joints.addItems(item['mesh']['rig']['labels']);form.addRow('Joint',joints)
        xyz=[QSpinBox(minimum=-360,maximum=360) for i in range(3)]
        for k,field in zip('XYZ',xyz):form.addRow(k+' degrees',field)
        def update(i):
            for control,n in zip(xyz,angles(item,i,self.e.f-item['at'])):control.setValue(round(n))
        joints.currentIndexChanged.connect(update);update(0)
        form.addRow(btn('Remove current key',lambda:dlg.done(2)),btn('Set pose key',dlg.accept))
        code=dlg.exec()
        if code:self.change('pose',joint=joints.currentIndex(),frame=self.e.f,angles=None if code==2 else [i.value() for i in xyz])
    def add(self,k,**properties):
        if k=='Model':
            path=QFileDialog.getOpenFileName(self,'Import one mesh','','Geometry (*.obj *.glb *.gltf)')[0]
            if not path:return
            properties['mesh']=geometry.load(path)
        elif k=='Sequence':
            from engine.sequences import identity,items
            available=[(i,t) for i,t in items(self.e.p) if i!=identity(self.e.p)]
            if not available:raise ValueError('Add a second sequence first')
            names=[f'{j+1}  {title}' for j,(key,title) in enumerate(available)]
            choice,ok=QInputDialog.getItem(self,'Nested sequence','Source',names,0,False)
            if not ok:return
            properties.update(sequence=available[names.index(choice)][0],width=1000,height=1000)
        elif k=='Image':
            key=self.e.source_id
            if self.e.p['media'].get(key,{}).get('kind')!='image':raise ValueError('Select an imported still in Project Media first.')
            properties['media']=key
        elif k=='Pen' and not properties:
            self.choose(k);return
        elif k=='Group':return self.e.notify('Select layers in Motion Studio → Style, then choose Group.')
        elif k=='Text':
            text,ok=QInputDialog.getText(self,'Title','Text')
            if not ok or not text:return
            properties['text']=text
        p=edit(self.e.p,[dict(action='layer',mode='add',kind=k,at=self.e.f,length=self.e.p['fps']*5,properties=properties)])
        self.selected=p['layers'][-1]['id']
        self.e.commit(p)
    def change(self,mode,**props):
        if self.current() and not self.busy:self.e.commit(edit(self.e.p,[dict(action='layer',mode=mode,id=self.selected,**props)]))
    def set(self,**properties):self.change('set',properties=properties)
    def remove(self):self.change('remove')
    def toggle(self):
        if self.current():self.set(enabled=not self.current()['enabled'])
    def move(self,delta):
        if self.current():self.change('move',index=self.e.p['layers'].index(self.current())+delta)
    def key(self,k):
        v=self.current()
        if v:
            if not v['at']<=self.e.f<v['at']+v['length']:return self.e.notify('Move the playhead inside the layer to set a key.')
            n=None if str(self.e.f-v['at']) in v['keys'].get(k,{}) else v[k]
            self.change('key',property=k,frame=self.e.f,value=n)
    def color(self,k):
        v=self.current()
        if v:
            c=QColorDialog.getColor(QColor(v[k]),self)
            if c.isValid():self.set(**{k:c.name()})
    def eventFilter(self,obj,event):
        if self.mode=='Select' or obj!=self.e.program or event.type() not in (QEvent.MouseButtonPress,QEvent.MouseMove,QEvent.MouseButtonRelease):return False
        if not obj.frame:return False
        r=obj.shown();u=round(1000*(event.position().x()-r.x())/max(1,r.width()));v=round(1000*(event.position().y()-r.y())/max(1,r.height()))
        if event.type()==QEvent.MouseButtonPress:
            if event.button()!=Qt.LeftButton:return False
            self.e.stop()
            self.drag=[(u,v)];return True
        if not self.drag:return False
        if event.type()==QEvent.MouseMove:
            if len(self.drag)<4800:self.drag.append((u,v))
            obj.update();return True
        a,b=self.drag[0];points=self.drag;self.drag=None;obj.update()
        if self.mode=='Pen':self.add('Pen',points=points)
        elif abs(a-u)+abs(b-v)>12:self.add(self.mode,x=(a+u)//2,y=(b+v)//2,width=max(4,abs(a-u)),height=max(4,abs(b-v)))
        else:self.add(self.mode,x=u,y=v)
        return True

class Lab(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e
        self.events=QComboBox();self.events.activated.connect(self.pick)
        self.osc=QComboBox();self.osc.addItems(synth.OSC)
        self.fields={}
        form=QFormLayout()
        for key,(lo,hi) in synth.LIMITS.items():
            s=QSpinBox(minimum=lo,maximum=hi)
            self.fields[key]=s;form.addRow(key.title(),s)
        w=QWidget();w.setLayout(form)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(w)
        l=QVBoxLayout(self)
        for w in [QLabel('SYNTH    /    48 kHz    •    stereo'),self.events,self.osc,scroll,box(btn('New',self.add,'primary'),btn('Apply',lambda:self.edit('set')),btn('Remove',lambda:self.edit('remove'))),btn('Run JSON layer / sound recipe…',self.recipe)]:l.addWidget(w)
    def refresh(self):
        index=self.events.currentIndex()
        self.events.clear()
        for v in self.e.p.get('tones',[]):self.events.addItem(f"{v['wave']}    /    {v['frequency']} Hz    •    {v['at']}f")
        self.pick(min(max(index,0),self.events.count()-1))
    def pick(self,i):
        if i<0:return
        self.events.setCurrentIndex(i)
        for k,s in self.fields.items():s.setValue(self.e.p['tones'][i][k])
        self.osc.setCurrentText(self.e.p['tones'][i]['wave'])
    def add(self):
        self.e.commit(edit(self.e.p,[dict(action='tone',mode='add',properties=dict(at=self.e.f,length=self.e.p['fps'],wave=self.osc.currentText()))]))
        self.pick(self.events.count()-1)
    def edit(self,mode):
        i=self.events.currentIndex()
        if i<0:return
        props={k:s.value() for k,s in self.fields.items()}
        self.e.commit(edit(self.e.p,[dict(action='tone',id=self.e.p['tones'][i]['id'],mode=mode,properties=dict(props,wave=self.osc.currentText()))]))
    def recipe(self):
        import json
        txt,ok=QInputDialog.getMultiLineText(self,'Lab','JSON array of layer and tone operations',json.dumps([dict(action='layer',kind='Particles',mode='add',at=self.e.f,length=120)],indent=2))
        if ok:
            if len(txt)>16384:raise ValueError('Recipe too large')
            ops=json.loads(txt)
            if type(ops)!=list or len(ops)>32 or any(v['action'] not in ('tone','layer') for v in ops):raise ValueError('Maximum 32 layer or tone operations')
            self.e.commit(edit(self.e.p,ops))

class Motion(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e;self.setMinimumWidth(200)
        self.setToolTip('Click the graph to move to a frame. Values are normalized separately per property.')
    def mousePressEvent(self,event):
        item=self.e.canvas.current()
        if item:self.e.seek(item['at']+round((item['length']-1)*max(0,min(1,(event.position().x()-14)/(self.width()-28)))))
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor('#151626'))
        item=self.e.canvas.current()
        p.setPen(QColor('#ddd8ff'))
        if not item:
            p.drawText(self.rect(),Qt.AlignCenter,'Choose a layer');return
        p.drawText(14,28,item['kind']+'    /    '+item['preset'])
        w=self.width()-28;h=max(16,self.height()-105)
        for i in range(9):
            p.setPen(QColor('#313047'));p.drawLine(14+int(i*w/8),52,14+int(i*w/8),52+h)
            p.drawLine(14,52+int(i*h/8),14+w,52+int(i*h/8))
        def x(time):return 14+w*time/max(1,item['length']-1)
        n=0
        for prop,values in item['keys'].items():
            if not values:continue
            low=min(values.values());span=max(1,max(values.values())-low)
            color=QColor.fromHsv((265+n*112)%360,145,250)
            p.setPen(QPen(color,2));p.setBrush(color)
            path=QPolygonF()
            for k,v in sorted(values.items(),key=lambda pair:int(pair[0])):
                pt=QPointF(x(int(k)),52+h*(.93-.86*(v-low)/span))
                path.append(pt);p.drawEllipse(pt,3,3)
            p.drawPolyline(path);p.drawText(14+(n%3)*65,74+h+16*(n//3),prop);n+=1
        if not n:
            p.setPen(QColor('#c5bbde'));p.drawText(self.rect(),Qt.AlignCenter,'Add keys with ◇')
        pos=int(x(self.e.f-item['at']))
        p.setPen(QPen(QColor('#f5abdc'),1));p.drawLine(pos,42,pos,52+h)
