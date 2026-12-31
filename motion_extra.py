"""Motion Studio parts for sound-synced typing, following cameras and adjustment layers. All edits are ordinary layer edits."""
import json
from widgets import *
from fields import *
from engine import aim,fx,mockup,typing
from engine.effects import NAMES
from engine.timing import rate

class TypingLane(QWidget):
    """One bar per typed line over the length of the layer. Drag a bar to move it, or its right edge to change its end."""
    def __init__(self,studio):super().__init__();self.s=studio;self.setFixedHeight(64);self.setMouseTracking(True);self.grab=None;self.setAccessibleName('Typing times');self.setToolTip('Drag a bar to move a line, or its right edge to change when it ends. Red bars are too fast to type.')
    def layer(self):v=self.s.e.canvas.current();return v if v and 'code' in v else None
    def x(self,v,f):return (f-v['at'])*(self.width()-2)/v['length']+1
    def rows(self):v=self.layer();return typing.lane(v,rate(self.s.e.p)) if v and v['speed'] else []
    def paintEvent(self,event):
        q=QPainter(self);q.fillRect(self.rect(),QColor('#141523'));v=self.layer()
        if v:
            q.setPen(QColor(120,220,220,90))
            for b in self.s.e.p.get('beats',[]):
                if v['at']<=b<v['at']+v['length']:q.drawLine(int(self.x(v,b)),0,int(self.x(v,b)),8)
            q.setPen(QColor(245,171,220,150))
            for b in self.s.e.p['markers']:
                if v['at']<=b<v['at']+v['length']:q.drawLine(int(self.x(v,b)),0,int(self.x(v,b)),self.height())
            for a,b,text,pace,i in self.rows():
                if self.grab and self.grab[0]==i:a,b=self.grab[3:]
                r=QRectF(self.x(v,a),14+22*(i%2),max(3,self.x(v,b)-self.x(v,a)),19);q.setPen(Qt.NoPen);q.setBrush(QColor('#a3455d' if pace>typing.FASTEST else '#6d4fc4'));q.drawRoundedRect(r,4,4);q.setPen(QColor('#ffffff'));q.drawText(r.adjusted(4,0,-2,0),Qt.AlignVCenter|Qt.AlignLeft,q.fontMetrics().elidedText(text.strip(),Qt.ElideRight,int(r.width()-6)))
            if v['at']<=self.s.e.f<v['at']+v['length']:q.setPen(QColor('#ffffff'));q.drawLine(int(self.x(v,self.s.e.f)),0,int(self.x(v,self.s.e.f)),self.height())
        q.end()
    def hit(self,pos):
        v=self.layer()
        for a,b,text,pace,i in self.rows():
            lo,hi=self.x(v,a),self.x(v,b)
            if lo-2<=pos.x()<=max(hi,lo+6)+3 and 14+22*(i%2)<=pos.y()<=33+22*(i%2):return i,'end' if pos.x()>hi-5 else 'move',a,b
    def mousePressEvent(self,e):
        found=self.hit(e.position());v=self.layer()
        if found and v['code']['script']:i,how,a,b=found;self.grab=[i,how,(e.position().x(),a,b),a,b]
        elif v:self.s.e.seek(max(v['at'],min(v['at']+v['length']-1,round(v['at']+e.position().x()*v['length']/self.width()))))
    def mouseMoveEvent(self,e):
        if not self.grab:found=self.hit(e.position());self.setCursor(Qt.SizeHorCursor if found and found[1]=='end' else Qt.ArrowCursor);return
        v=self.layer();i,how,(x,a,b),*_=self.grab;d=round((e.position().x()-x)*v['length']/self.width());marks=[*self.s.e.p.get('beats',[]),*self.s.e.p['markers']];near=lambda f:min(marks,key=lambda m:abs(m-f),default=f) if marks and abs(min(marks,key=lambda m:abs(m-f))-f)*self.width()/v['length']<6 else f
        if how=='move':c=near(max(v['at'],a+d));self.grab[3:]=[c,c+b-a]
        else:self.grab[4]=max(a+2,near(b+d))
        self.update()
    def mouseReleaseEvent(self,e):
        if not self.grab:return
        i,how,(x,a,b),c,d=self.grab;self.grab=None;v=self.layer()
        if (a,b)==(c,d):return self.s.e.seek(a)
        fps=rate(self.s.e.p);script=json.loads(json.dumps(v['code']['script']));script[i]|=dict(at=round(max(0,typing.seconds(v,c,fps)),3))
        if script[i]['do']=='type':script[i]['until']=round(max(0,typing.seconds(v,d,fps)),3)
        self.s.e.apply([dict(action='layer',mode='set',id=v['id'],properties=dict(code=dict(v['code'],script=script)))]);self.update()

LABELS=dict(zoom='Zoom',smooth='Smoothness',ahead='Look ahead',speed='Fastest move',strength='Strength',margin='Safe margin',text='Smallest text',max_zoom='Largest zoom');UNITS=dict(zoom='%',smooth='s',ahead='s',speed='%/s',strength='%',margin='%',text='%',max_zoom='%')
class Follow(QWidget):
    """Settings of a camera layer that follows another layer."""
    def __init__(self,studio):
        super().__init__();self.s=studio;self.busy=False;f=QFormLayout(self);f.setContentsMargins(0,0,0,0);h=QLabel('Camera follows');h.setObjectName('section');f.addRow(h);self.layer=QComboBox();self.what=Choice(aim.FOLLOW,'line');self.w={};f.addRow('Layer',self.layer);f.addRow('Follow',self.what)
        for k,(lo,hi,v) in aim.SPEC.items():self.w[k]=Slide(lo,hi,v,UNITS[k]);f.addRow(LABELS[k],self.w[k]);self.w[k].done.connect(lambda _:self.save())
        self.layer.activated.connect(lambda _:self.save());self.what.done.connect(lambda _:self.save());self.f=f;self.w['text'].setToolTip('Zooms in until letters have at least this share of the shorter frame side. 0 is off.')
    def save(self):
        v=self.s.e.canvas.current()
        if self.busy or not v or v['kind']!='Camera':return
        key=self.layer.currentData();self.s.e.apply([dict(action='layer',mode='set',id=v['id'],properties=dict(target=dict(layer=key,follow=self.what.value(),**{k:w.value() for k,w in self.w.items()}) if key else None))])
    def refresh(self,v):
        on=bool(v) and v['kind']=='Camera';self.setVisible(on)
        if not on:return
        self.busy=True;t=v.get('target') or {};self.layer.clear();self.layer.addItem('Nothing',None)
        for n in self.s.e.p['layers']:
            if n['kind'] not in ('Camera','Adjustment'):self.layer.addItem(n.get('name') or (n['text'].split('\n')[0][:26] if n['kind']=='Text' else n['kind']),n['id'])
        self.layer.setCurrentIndex(max(0,self.layer.findData(t.get('layer'))));self.what.set(t.get('follow','line'))
        for k,w in self.w.items():w.set(t.get(k,aim.SPEC[k][2]));self.f.setRowVisible(w,bool(t))
        self.f.setRowVisible(self.what,bool(t));self.busy=False
class Stack(QWidget):
    """Effects of an adjustment layer. They change everything below it."""
    def __init__(self,studio):
        super().__init__();self.s=studio;l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);h=QLabel('Effects on everything below');h.setObjectName('section');l.addWidget(h);self.pick=QComboBox();self.pick.addItems([n for n in fx.SPEC if n not in fx.LAYER]);l.addWidget(box(self.pick,btn('Add effect',self.add)));self.list=QListWidget();self.list.setMaximumHeight(90);self.list.currentRowChanged.connect(lambda _:self.form());l.addWidget(self.list);self.f=QFormLayout();l.addLayout(self.f);l.addWidget(box(btn('Remove effect',self.drop),None));self.busy=False
    def stack(self):v=self.s.e.canvas.current();return json.loads(json.dumps(v['stack'])) if v and 'stack' in v else None
    def write(self,items):v=self.s.e.canvas.current();self.s.e.apply([dict(action='layer',mode='set',id=v['id'],properties=dict(stack=items))])
    def add(self):
        items=self.stack()
        if items is not None:self.row=len(items);self.write([*items,fx.item(self.pick.currentText())]);self.list.setCurrentRow(self.list.count()-1)
    def drop(self):
        items=self.stack();i=self.list.currentRow()
        if items and i>=0:items.pop(i);self.write(items)
    def refresh(self,v):
        on=bool(v) and 'stack' in v;self.setVisible(on)
        if not on:return
        names=[fx.title_of(e) for e in v['stack']]
        if [self.list.item(i).text() for i in range(self.list.count())]!=names:
            row=self.list.currentRow();self.busy=True;self.list.clear();self.list.addItems(names);self.busy=False;self.list.setCurrentRow(min(max(0,row),len(names)-1))
    def form(self):
        if self.busy:return
        clear(self.f);items=self.stack();i=self.list.currentRow()
        if not items or not 0<=i<len(items) or items[i].get('params') is None:return
        def change(key,value):
            now=self.stack();now[i]['params' if key!='amount' else key]=now[i]['params']|{key:value} if key!='amount' else int(value);self.write(now)
        for key,spec in fx.spec_of(items[i]).items():
            value=items[i]['params'].get(key,spec['default']);w=Color(value) if spec.get('color') else Slide(spec['min'],spec['max'],value,spec['unit']);w.done.connect(lambda v,k=key:change(k,v));self.f.addRow(spec['label'],w)
        w=Slide(0,100,items[i]['amount'],'%',True);w.done.connect(lambda v:change('amount',v));self.f.addRow('Mix',w)

def sync_dialog(studio):
    """Choose what the typed lines follow."""
    e=studio.e;v=e.canvas.current()
    if not v or 'code' not in v:return e.notify('Select a code layer first.')
    d=QDialog(e);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('Sync typing to sound');f=QFormLayout(d);f.setContentsMargins(20,16,20,16);source=QComboBox()
    for name,key in (('Captions: type the caption text','captions'),('Beats: one line per beat','beats'),('Bars: one line per bar','bars'),('Markers: one line per marker','markers')):source.addItem(name,key)
    every=QSpinBox(minimum=1,maximum=64);every.setPrefix('every ');form=QLineEdit('{text}');form.setToolTip('Written around each caption, for example  sing("{text}")');problem=QLabel('Captions come from Transcribe or the Captions panel. Beats come from Analyze audio.');problem.setWordWrap(True);problem.setObjectName('muted')
    f.addRow('Follow',source);f.addRow('Use',every);f.addRow('Caption format',form);f.addRow(problem)
    def show():f.setRowVisible(form,source.currentData()=='captions');f.setRowVisible(every,source.currentData()!='captions')
    source.currentIndexChanged.connect(show);show()
    def go():
        from engine.project import edit
        op=dict(action='layer',mode='sync',id=v['id'],source=source.currentData(),every=every.value(),format=form.text())
        try:p=edit(e.p,[op])
        except ValueError as exc:problem.setText(str(exc));return
        e.apply([op]);warn=typing.notes(next(n for n in p['layers'] if n['id']==v['id']));e.notify(warn[0]['message'] if warn else 'Typing now follows the sound. Drag the bars to fine-tune it.');d.accept()
    d.go=go;d.source=source;d.every=every;d.problem=problem;f.addRow(box(None,btn('Cancel',d.reject),btn('Sync',go,'primary')));studio.sync_window=d;d.show();return d
