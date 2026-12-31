"""Creative Coding for shaders: the text, a live view and the parameters.

A text is checked at once, then runs in a process of its own before this program draws it. Drawing happens on one
thread with a hidden context, so typing and the timeline never wait. Only Run, Add and a parameter write to the project."""
import json,re,threading,time
from pathlib import Path
from widgets import *
from PySide6.QtGui import QSyntaxHighlighter,QTextCharFormat
from fields import field,fieldrow_,clear
from workspace import ToolRow
from coding_ui import Text,folder
from engine import shaders,gpu,scene_gl,log
from engine.shader_library import EXAMPLES,GUIDE,sample
from engine.shaders import ShaderError
from engine.project import edit,clone
from engine.timing import rate

BLANK={'Empty effect':'// name: My effect\nuniform float amount = 0.5; // 0 .. 1, Amount\n\nvec4 shade(vec2 uv) {\n    vec4 c = source(uv);\n    return vec4(mix(c.rgb, vec3(luma(c.rgb)), amount), c.a);\n}\n',
'Empty background':'// name: My background\nuniform vec3 color = vec3(0.4, 0.3, 0.9); // Color\n\nvec4 shade(vec2 uv) {\n    return vec4(color * (1.0 - uv.y), 1.0);\n}\n',
'Empty transition':'// name: My transition\n\nvec4 shade(vec2 uv) {\n    return mix(start(uv), target(uv), progress);\n}\n'}
SIZES={'Fast':480,'Balanced':854,'Full size':None}
class Colors(QSyntaxHighlighter):
    RULE=re.compile(r'(?P<comment>//[^\n]*)|(?P<number>\b\d[\d.]*(?:e[+-]?\d+)?\b|\.\d+)|(?P<word>\b(?:uniform|const|return|if|else|for|break|continue|in|out|inout|true|false)\b)|(?P<kind>\b(?:'+'|'.join(sorted(shaders.TYPES|{'sampler2D'}))+r')\b)|(?P<given>\b(?:uv|'+'|'.join(shaders.GIVEN)+r')\b)|(?P<call>\b[A-Za-z_]\w*(?=\s*\())')
    SHADE=dict(comment='#6f7a9c',number='#ffb86b',word='#c792ff',kind='#a5e88f',given='#f0b8d8',call='#7fd4ff')
    def highlightBlock(self,text):
        for m in self.RULE.finditer(text):f=QTextCharFormat();f.setForeground(QColor(self.SHADE[m.lastgroup]));self.setFormat(m.start(),m.end()-m.start(),f)
WORDS=[*shaders.TYPES,*shaders.GIVEN,*shaders.WEIGHT,'uniform','sampler2D','return','shade','random','random2','luma','hsv','palette','rotate','box','inside','over','mix','clamp','smoothstep','step','fract','floor','length','normalize','dot','sin','cos','atan','pow','exp','abs','min','max','radians','mod','reflect','refract']

class Painter(QObject):
    """Tries new texts and draws. Only the newest request is worked on."""
    ready=Signal(object)
    def __init__(self):super().__init__();self.lock=threading.Condition();self.job=None;self.stopped=self.busy=False;self.cancel=threading.Event();self.thread=None;self.inputs=None
    def ask(self,**job):
        with self.lock:
            if self.stopped:return
            if self.job and self.job.get('then') and not job.get('then'):job['then']=self.job['then'] # Something waits for this trial.
            self.job=job
            if not self.thread:self.thread=threading.Thread(target=self.work,name='shader',daemon=True);self.thread.start()
            self.lock.notify()
    def stop(self):self.cancel.set()
    def close(self):
        with self.lock:self.stopped=True;self.cancel.set();self.job=None;self.lock.notify()
        if self.thread:self.thread.join(4)
    def work(self):
        shaders.quick.hidden=True;r=None
        while True:
            with self.lock:
                self.busy=False
                if not self.job and not self.stopped and not self.lock.wait(20) and r:self.inputs=None;r.close();r=None;scene_gl.release();continue
                if self.stopped:break
                job,self.job=self.job,None
                if not job:continue
                self.busy=True;self.cancel.clear()
            out={}
            try:
                out['trial']=shaders.trial(job['source'],self.cancel)
                if out['trial']['ok']:
                    from engine.media import Render
                    if not r:r=Render();r.gpu=False
                    s=shaders.read(job['source']);w,h=job['size'];key=(job['feed'],w,h,s.kind)
                    if s.kind in ('effect','transition') and (not self.inputs or self.inputs[0]!=key):self.inputs=(key,self.feed(r,job,s,w,h))
                    a,b=self.inputs[1] if self.inputs and s.kind in ('effect','transition') else (None,None);t=time.perf_counter()
                    im=shaders.picture(s,job['values'],w,h,a,b,job['files'],unit=max(w,h)/1920,**job['moment']);raw=im.tobytes();out.update(image=QImage(raw,w,h,w*4,QImage.Format_RGBA8888).copy(),ms=(time.perf_counter()-t)*1000)
            except (ShaderError,ValueError) as exc:out['trial']=dict(ok=False,line=getattr(exc,'line',None),error=getattr(exc,'text',str(exc)))
            except Exception as exc:log.record(exc,'Shader view failed');out['trial']=dict(ok=False,line=None,error=log.explain(exc))
            try:self.ready.emit(job|out)
            except RuntimeError:break
        if r:r.close()
        scene_gl.release()
    def feed(self,r,job,s,w,h):
        """The pictures that the text reads: from the timeline without this shader, or test pictures."""
        p,(f,g)=job['p'],job['frames'];fit=lambda im:im.convert('RGBA').resize((w,h))
        if p is None:return fit(sample(0)),fit(sample(1))
        a=fit(r.picture(p,f,w));return a,(fit(r.picture(p,g,w)) if s.kind=='transition' else None)

class View(QWidget):
    def __init__(self,s):super().__init__();self.s=s;self.image=None;self.note='';self.setMinimumSize(150,100);self.setAccessibleName('Shader view')
    def paintEvent(self,_):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#0c0d16'))
        if not self.image:p.setPen(QColor('#8d8cab'));p.drawText(self.rect().adjusted(12,12,-12,-12),Qt.AlignCenter|Qt.TextWordWrap,self.note or 'Choose New to begin with an example.');return
        size=self.image.size().scaled(self.size()-QSize(8,8),Qt.KeepAspectRatio);r=QRect(QPoint((self.width()-size.width())//2,(self.height()-size.height())//2),size);p.fillRect(r,QColor('#23243a'));p.fillRect(r,QBrush(QColor('#2f3150'),Qt.Dense4Pattern))
        p.setRenderHint(QPainter.SmoothPixmapTransform);p.drawImage(r,self.image)
        if self.note:p.setPen(QColor('#cfcbe8'));p.drawText(r.adjusted(8,6,-8,-6),Qt.AlignLeft|Qt.AlignBottom,self.note)
    def resizeEvent(self,ev):super().resizeEvent(ev);self.s.draw()
    def showEvent(self,ev):super().showEvent(ev);self.s.draw()

class Shading(QObject):
    """Holds the three panels together."""
    tried=Signal()
    def __init__(self,e,settings):
        super().__init__(e);self.e=e;self.settings=settings;self.place=None;self.saved='';self.item=dict(code='',params={});self.good=None;self.loading=False;self.pending=None;self.rows={};self.shape=None;self.began=time.perf_counter();self.t=0.;self.own=''
        self.painter=Painter();self.painter.ready.connect(self.arrived);self.text=Text(Colors,WORDS,'Shader text');self.text.note='// ';self.text.textChanged.connect(self.typed);self.text.run.connect(self.run);self.text.search.connect(lambda:self.e.notify('Search is in the menu of 3D scenes. Here, use Ctrl+Space for suggestions.'))
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.setInterval(350);self.delay.timeout.connect(self.check);self.clock=QTimer(self);self.clock.setInterval(33);self.clock.timeout.connect(self.beat)
        new=btn('New shader',lambda:None,'primary');m=QMenu(new)
        for group,names in (('Effects',[n for n in EXAMPLES if shaders.read(EXAMPLES[n]).kind=='effect']),('Backgrounds and masks',[n for n in EXAMPLES if shaders.read(EXAMPLES[n]).kind=='generator']),('Transitions',[n for n in EXAMPLES if shaders.read(EXAMPLES[n]).kind=='transition'])):
            sub=m.addMenu(group);[sub.addAction(n,lambda n=n:self.create(EXAMPLES[n])) for n in names]
        m.addSeparator();[m.addAction(n,lambda t=t:self.create(t)) for n,t in BLANK.items()];new.setMenu(m)
        self.run_=btn('Run',self.run,'primary');self.run_.setToolTip('Use this text in the project   (Ctrl+Enter)');self.reset_=btn('Reset',self.reset);self.reset_.setToolTip('Go back to the text that is in the project');self.stop_=btn('Stop',self.stop);self.stop_.setToolTip('Stop the trial and the moving view')
        more=btn('More',lambda:None);m=QMenu(more);[m.addAction(n,f) for n,f in (('Language and functions',self.help),('Save text as file…',self.save_file),('Open text file…',self.open_file))];more.setMenu(m)
        self.uses=QComboBox();self.uses.setAccessibleName('Shader in this project');self.uses.setMinimumWidth(60);self.uses.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);self.uses.activated.connect(self.chosen)
        self.console=QListWidget();self.console.setMinimumHeight(36);self.console.setWordWrap(True);self.console.setAccessibleName('Shader messages');self.console.itemClicked.connect(lambda i:i.data(Qt.UserRole) and (self.text.go(i.data(Qt.UserRole)),self.text.setFocus()))
        split=QSplitter(Qt.Vertical);split.addWidget(self.text);split.addWidget(self.console);split.setSizes([400,70]);split.setStretchFactor(0,5)
        self.code=box(ToolRow(new,self.run_,self.stop_,self.reset_,more),self.uses,split,vertical=True);self.slim(self.code,2)
        self.view=View(self);self.play_=btn('▶',self.toggle);self.play_.setCheckable(True);self.play_.setToolTip('Move the view. Without it, the view follows the playhead or the slider.');self.feed_=QComboBox();self.feed_.addItems(['Timeline','Test picture']);self.feed_.setToolTip('The picture that an effect or transition reads in this view');self.feed_.currentTextChanged.connect(lambda _:self.draw())
        self.quality=QComboBox();self.quality.addItems(SIZES);self.quality.setCurrentText(settings.value('shader_quality019','Balanced'));self.quality.setToolTip('Size of this view. The project and exports always use full quality.');self.quality.currentTextChanged.connect(lambda v:(settings.setValue('shader_quality019',v),self.draw()))
        self.bar=QSlider(Qt.Horizontal);self.bar.setRange(0,1000);self.bar.setAccessibleName('Time in the view');self.bar.valueChanged.connect(self.slid);self.when=QLabel('0.00 s');self.when.setObjectName('muted');self.when.setFixedWidth(58)
        line=QWidget();l=QHBoxLayout(line);l.setContentsMargins(2,0,2,0);l.addWidget(self.bar,1);l.addWidget(self.when);self.view_box=box(ToolRow(self.play_,self.feed_,self.quality),self.view,line,vertical=True);self.slim(self.view_box,1)
        self.adders={k:btn(n,lambda k=k:self.use(k)) for k,n in (('clip','Add to clip'),('transition','Use as transition'),('layer','Add as layer'),('all','Add over everything'))}
        for k,t in (('clip','Add it as an effect to the selected clips'),('transition','Put it between the selected clip and the one before'),('layer','Add it as a layer at the playhead'),('all','Add an adjustment layer at the playhead. It changes everything below')):self.adders[k].setToolTip(t)
        self.form_box=QWidget();self.form=QFormLayout(self.form_box);self.form.setContentsMargins(4,4,4,4);self.form.setSpacing(4);self.form.setRowWrapPolicy(QFormLayout.WrapLongRows);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(self.form_box);scroll.setMinimumHeight(50);self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted')
        self.tools=ToolRow(*self.adders.values());self.side=box(self.tools,self.about,scroll,vertical=True);self.slim(self.side,2)
        for w,(a,b) in ((self.code,(170,110)),(self.view_box,(150,84)),(self.side,(150,84))):w.setMinimumSize(a,b)
        self.recall();self.tried.connect(self.show_tried);self.tell=self.tried.emit;shaders.listeners.append(self.tell)
    def show_tried(self):
        """A shader that the monitor waited for was tried. Pictures drawn without it are dropped, also one that was on its way."""
        def again():
            if self.e.alive:self.e.play.snapshot=None;self.e.preview(self.e.draft)
        again();QTimer.singleShot(350,self,again)
    def slim(self,w,row):w.layout().setContentsMargins(3,2,3,2);w.layout().setSpacing(3);w.layout().setStretch(row,1)
    # State
    def shown(self):return any(w.isVisible() and not w.visibleRegion().isEmpty() for w in (self.text,self.view,self.form_box))
    def file(self):return folder()/f"{self.e.p.get('id','project')}-shader.json"
    def recall(self):
        try:d=json.loads(self.file().read_text('utf8'));text=d['text'] if isinstance(d.get('text'),str) else ''
        except (OSError,ValueError,AttributeError):text=''
        self.load(text or EXAMPLES['Drifting color'],None)
    def leave(self):
        """A text that is not in the project survives closing."""
        f=self.file()
        try:
            if self.dirty() and self.text.toPlainText() not in EXAMPLES.values():f.write_text(json.dumps(dict(text=self.text.toPlainText())),'utf8')
            else:f.unlink(missing_ok=True)
        except OSError as exc:log.LOG.info('Shader draft not kept: %s',exc)
    def close(self):
        if self.tell in shaders.listeners:shaders.listeners.remove(self.tell)
        self.leave();self.clock.stop();self.delay.stop();self.painter.close()
    def dirty(self):return self.text.toPlainText()!=self.saved
    def find(self,want=None):
        want=want or self.place;return next((v for v in shaders.places(self.e.p) if want and all(v[k]==want[k] for k in ('where','id','index'))),None)
    def load(self,text,place,item=None):
        self.loading=True;self.text.replace(text);self.text.document().setModified(False);self.loading=False;self.place={k:place[k] for k in ('where','id','index')} if place else None;self.saved=text if place else '';self.item=clone(item) if item else dict(code=text,params={});self.own='';self.shape=None;self.fill_uses();self.check()
    def create(self,text):
        if self.dirty() and self.place and not self.ask_leave():return
        self.load(text,None);self.text.setFocus()
    def ask_leave(self):return QMessageBox.question(self.code,'Shader text','The changed text was not used yet. Leave it?')==QMessageBox.Yes
    def open(self,place):
        """Show the shader of an effect, layer or transition."""
        v=self.find(place)
        if not v:return self.e.notify('This shader is no longer in the project.')
        self.e.coding_hub.mode('shader');self.e.switch_page('Creative Coding');self.load(v['item']['code'],v,v['item'])
    def fill_uses(self):
        rows=shaders.places(self.e.p);self.uses.blockSignals(True);self.uses.clear();self.uses.addItem('Not in the project yet: '+(self.name() or 'new text') if not self.place else 'New text',None)
        for v in rows:
            self.uses.addItem(v['label'],{k:v[k] for k in ('where','id','index')})
            if self.place==self.uses.itemData(self.uses.count()-1):self.uses.setCurrentIndex(self.uses.count()-1)
        self.uses.blockSignals(False)
    def name(self):
        try:return shaders.read(self.text.toPlainText()).name
        except ShaderError:return ''
    def chosen(self,i):
        d=self.uses.itemData(i)
        if self.dirty() and self.place and not self.ask_leave():return self.fill_uses()
        if d:v=self.find(d);self.load(v['item']['code'],v,v['item']);self.e.seek(v['at']) if not v['at']<=self.e.f<v['at']+v['length'] else None
        else:self.load(self.text.toPlainText(),None,self.item)
    def refresh(self):
        """The project changed: by this panel, undo, an agent or the inspector."""
        if self.place:
            v=self.find()
            if not v:self.place=None;self.saved=''
            elif v['item']['code']!=self.saved:
                if self.dirty():self.saved=v['item']['code'] # Keep what is being written. Reset shows the new text.
                else:return self.load(v['item']['code'],v,v['item'])
            elif not self.dirty():self.item=clone(v['item'])
        now=self.e.canvas.current() if self.e.canvas.selected else None
        if now and 'shader' in now and not self.dirty() and (not self.place or self.place['id']!=now['id']) and self.last_layer!=now['id']:self.last_layer=now['id'];return self.load(now['shader']['code'],dict(where='layer',id=now['id'],index=0),now['shader'])
        self.last_layer=now['id'] if now else None
        if self.shown():self.fill_uses();self.values();self.draw()
    last_layer=None
    # Checking
    def say(self,text,line=None,bad=False):
        self.console.clear();it=QListWidgetItem((f'Line {line}: ' if line else '')+text);it.setData(Qt.UserRole,line);it.setForeground(QColor('#ff8fa3' if bad else '#c9c6e4'));self.console.addItem(it)
    def typed(self):
        if not self.loading:self.good=None;self.run_.setEnabled(True);self.delay.start()
    def check(self,then=None):
        self.delay.stop();self.good=None;text=self.text.toPlainText();bad=shaders.problem(text)
        if bad:self.text.fault(bad['line']);self.say(bad['message'],bad['line'],True);self.about.setText('');return False
        s=shaders.read(text);self.item=shaders.carry(self.item,text)
        if s.key!=self.shape:self.build(s)
        self.say('Trying the shader in a separate process…');self.draw(then);return True
    def arrived(self,job):
        if not self.e.alive or job['source']!=self.text.toPlainText():return
        t=job['trial'];self.good=t['ok'];s=shaders.read(job['source'])
        if not t['ok']:self.text.fault(t.get('line'));self.view.note='';self.say(t['error'],t.get('line'),True);return
        self.text.fault(None);slow=t['ms']>shaders.SLOW;note=f"{s.name} is ready. About {t['ms']:.1f} ms for one Full HD picture on {t.get('gpu') or 'this computer'}."+(' This is heavy: playback may need a smaller preview.' if slow else '')
        if self.console.count()!=1 or self.console.item(0).text()!=note:self.say(note)
        self.view.image=job.get('image');self.view.note=f"{job['size'][0]} × {job['size'][1]}   {job['ms']:.1f} ms";self.view.update()
        if job.get('then'):job['then']()
    def frames(self,s):
        """The frames that the text reads, and the project without this shader."""
        p=self.e.p;v=self.find() if self.place else None;f=self.e.f
        if self.feed_.currentText()!='Timeline' or not p['clips'] and not p.get('layers'):return None,(0,0)
        if s.kind=='transition':
            c=next((c for c in p['clips'] if c['id']==(v['id'] if v else self.e.sel) and c['track'][0]=='V'),None);before=c and next((b for b in p['clips'] if b['track']==c['track'] and b['at']+b['length']==c['at']),None)
            if not before:return None,(0,0)
            q=clone(p);next(x for x in q['clips'] if x['id']==c['id']).pop('transition',None);return q,(c['at']-1,c['at'])
        if v and v['where'] in ('effect','adjustment'):
            q=clone(p)
            for n in shaders.places(q):
                if all(n[k]==self.place[k] for k in ('where','id','index')):n['item']['enabled']=False
            p=q
        elif v:return None,(0,0)
        from engine.project import end
        return (p,(f,f)) if f<end(p) else (None,(0,0))
    def span(self):
        v=self.find() if self.place else None
        try:kind=shaders.read(self.item['code']).kind
        except ShaderError:kind=''
        return v['length'] if v else round((1 if kind=='transition' else 5)*rate(self.e.p))
    def draw(self,then=None):
        text=self.text.toPlainText()
        if not then and (self.good is False or not self.shown() or self.item['code']!=text):return
        try:s=shaders.read(text)
        except ShaderError:return
        p=self.e.p;W,H=p['w'],p['h'];v=self.find() if self.place else None
        if v and v['where']=='layer':q=next(q for q in p['layers'] if q['id']==v['id']);W,H=max(2,p['w']*q['width']/1000),max(2,p['h']*q['height']/1000)
        side=SIZES[self.quality.currentText()] or max(p['w'],p['h']);k=min(1,side/max(W,H));size=(max(2,round(W*k)),max(2,round(H*k)));fps=rate(p);n=self.span();x=self.t*fps
        if v and not self.play_.isChecked() and v['at']<=self.e.f<v['at']+v['length']:x=self.e.f-v['at'];self.t=x/fps;self.bar.blockSignals(True);self.bar.setValue(round(1000*x/max(1,n)));self.bar.blockSignals(False)
        self.when.setText(f'{self.t:.2f} s');q,frames=self.frames(s) if s.kind in ('effect','transition') else (None,(0,0))
        self.painter.ask(source=text,values=shaders.key_values(self.item,round(x)+(v['base'] if v else 0)),files=dict(self.item.get('files') or {}),size=size,p=q,frames=frames,feed=(id(self.e.p) if q else 0,frames,self.place and tuple(self.place.values())),moment=dict(time_=self.t,frame=round(x),duration=n/fps,progress=min(1,x/max(1,n-1))),then=then)
    def tick(self):
        """The playhead moved."""
        if self.shown() and self.place and not self.play_.isChecked() and not self.e.play.running:self.values();self.draw()
    def toggle(self):
        if self.play_.isChecked():self.began=time.perf_counter()-self.t;self.clock.start()
        else:self.clock.stop()
    def beat(self):
        if not self.shown():return
        if self.painter.busy:return
        self.t=(time.perf_counter()-self.began)%max(.1,self.span()/rate(self.e.p));self.bar.blockSignals(True);self.bar.setValue(round(1000*self.t*rate(self.e.p)/max(1,self.span())));self.bar.blockSignals(False);self.draw()
    def slid(self,n):
        self.t=n/1000*self.span()/rate(self.e.p);v=self.find() if self.place else None
        if self.play_.isChecked():self.began=time.perf_counter()-self.t
        elif v:return self.e.seek(min(v['at']+v['length']-1,v['at']+round(self.t*rate(self.e.p))))
        self.draw()
    def stop(self):self.painter.stop();self.play_.setChecked(False);self.clock.stop();self.say('Stopped.')
    # Using it
    def run(self):
        """Write the text to its place. A text without a place only runs in the view."""
        def write():
            v=self.find() if self.place else None
            if not v:return
            text=self.text.toPlainText();new=shaders.carry(v['item'],text)
            for k in ('params','files'):
                if self.item.get(k):new[k]=clone(self.item[k])
            old,self.saved=self.saved,text
            if not self.e.apply([shaders.put(self.e.p,v,new)]):self.saved=old
        self.check(write)
    def reset(self):
        v=self.find() if self.place else None
        if v:self.load(v['item']['code'],v,v['item'])
    def use(self,how):
        """Add the shader to the project."""
        def go():
            e=self.e;item={k:clone(v) for k,v in self.item.items() if k in ('code','params','files')};s=shaders.read(item['code']);n=round(5*rate(e.p));before={(v['where'],v['id'],v['index']) for v in shaders.places(e.p)}
            if how=='clip':done=e.bulk(do='add',name='Custom shader',**item)
            elif how=='transition':done=e.bulk(do='add',name='Shader transition',**item)
            elif how=='layer':done=e.apply([dict(action='layer',mode='add',kind='Shader',at=e.f,length=n,properties=dict(shader=item,name=s.name))])
            else:done=e.apply([dict(action='layer',mode='add',kind='Adjustment',at=e.f,length=n,properties=dict(name=s.name,stack=[dict(name='Custom shader',amount=100,enabled=True)|item]))])
            new=[v for v in shaders.places(e.p) if (v['where'],v['id'],v['index']) not in before]
            if done and new:self.load(new[-1]['item']['code'],new[-1],new[-1]['item'])
        if how in ('clip','transition') and not self.e.selection():return self.e.notify('Select a clip on the timeline first.')
        self.check(go)
    # Parameters
    def build(self,s):
        clear(self.form);self.rows={};self.shape=s.key;fits=dict(clip=s.kind in ('effect','generator'),transition=s.kind=='transition',layer=s.kind=='generator',all=s.kind=='effect');self.tools.off={b for k,b in self.adders.items() if not fits[k]};self.tools.arrange();self.about.setText(s.about)
        for k,spec in s.params.items():
            w=field(spec['default'],spec=spec);key=None
            if not spec.get('color') and s.kind!='transition':key=btn('◇',lambda k=k:self.key(k),'key');key.setFixedSize(24,22);key.setToolTip('Set or remove a key at the playhead')
            w.done.connect(lambda v,k=k:self.change(k,v))
            if hasattr(w,'live'):w.live.connect(lambda v,k=k:self.change(k,v,True))
            self.rows[k]=(w,key);self.form.addRow(spec['label'],fieldrow_(w,key) if key else w)
        for n in s.images:
            b=btn('Choose picture…',lambda n=n:self.picture(n));b.setMinimumWidth(1);self.rows['file '+n]=(b,None);self.form.addRow(n.replace('_',' ').capitalize(),b)
        if not s.params and not s.images:l=QLabel('Write a line such as\nuniform float amount = 0.5; // 0 .. 1, Amount\nto get a control here.');l.setObjectName('muted');l.setWordWrap(True);self.form.addRow(l)
        self.values()
    def local(self):
        v=self.find() if self.place else None
        return self.e.f-v['at']+v['base'] if v else round(self.t*rate(self.e.p))
    def values(self):
        try:s=shaders.read(self.item['code'])
        except ShaderError:return
        x=self.local();now={k:v['default'] for k,v in s.params.items()}|shaders.key_values(self.item,x)
        for k,(w,key) in self.rows.items():
            if k.startswith('file '):f=self.item.get('files',{}).get(k[5:]);w.setText(Path(f).name if f else 'Choose picture…');continue
            if k in now:w.set(bool(now[k]) if s.params[k].get('switch') else now[k])
            if key:key.setText('◆' if str(x) in self.item.get('pkeys',{}).get(k,{}) else '◇');key.setEnabled(bool(self.place))
    def change(self,k,v,live=False):
        """A parameter: at once in the view, and in the project when this text is there."""
        v=int(v) if type(v)==bool else v;item=clone(self.item);points=item.get('pkeys',{}).get(k)
        if points:points[str(self.local())]=v
        else:item.setdefault('params',{})[k]=v
        self.write(item,live)
    def write(self,item,live=False):
        place=self.find() if self.place and not self.dirty() else None
        if not live:self.item=item
        if not place:self.item=item;return self.draw()
        op=shaders.put(self.e.p,place,item)
        if live:
            self.item,old=item,self.item;self.draw();self.item=old
            try:self.e.preview(edit(self.e.p,[op]))
            except ValueError as exc:self.e.notify(str(exc))
        else:self.e.preview(None);self.e.apply([op])
    def key(self,k):
        v=self.find() if self.place else None;x=self.local()
        if not v or self.dirty():return self.e.notify('Run the text first. Keys belong to a shader in the project.')
        if not v['at']<=self.e.f<v['at']+v['length']:return self.e.notify('Move the playhead over this shader to set a key.')
        item=clone(self.item);points=item.setdefault('pkeys',{}).setdefault(k,{})
        if str(x) in points:
            item.setdefault('params',{})[k]=points.pop(str(x))
            if not points:item['pkeys'].pop(k)
        else:n=self.rows[k][0].value();points[str(x)]=int(n) if type(n)==bool else n
        self.write(item)
    def picture(self,n):
        f,_=QFileDialog.getOpenFileName(self.code,'Picture for '+n,'','Pictures (*.png *.jpg *.jpeg *.webp *.bmp)')
        if f:item=clone(self.item);item.setdefault('files',{})[n]=str(Path(f).resolve());self.write(item);self.values()
    # Files and help
    def save_file(self):
        f,_=QFileDialog.getSaveFileName(self.code,'Save shader text',(self.name() or 'shader')+'.glsl','Shader text (*.glsl)')
        if f:Path(f).write_text(self.text.toPlainText(),'utf8');self.e.notify('Saved '+Path(f).name)
    def open_file(self):
        f,_=QFileDialog.getOpenFileName(self.code,'Open shader text','','Shader text (*.glsl *.frag *.txt)')
        if not f:return
        try:text=Path(f).read_text('utf8') if Path(f).stat().st_size<=shaders.LIMIT['source']*4 else None
        except (OSError,UnicodeDecodeError):text=None
        self.create(text) if text is not None else self.e.notify('This is not a shader text.')
    def help(self):
        d=QDialog(self.code);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('Shader language');d.resize(720,560);t=QTextBrowser();t.setMarkdown(GUIDE);l=QVBoxLayout(d);l.addWidget(t);l.addWidget(btn('Close',d.accept));d.open()

class Hub(QObject):
    """One workspace for several kinds of creative text. Each kind brings a text, a view and a side panel."""
    def __init__(self,e,settings,**kinds):
        super().__init__(e);self.e=e;self.settings=settings;self.kinds=kinds;self.stacks=[QStackedWidget() for _ in range(3)];self.buttons={};row=QWidget();l=QHBoxLayout(row);l.setContentsMargins(3,3,3,0);l.setSpacing(3)
        for k,(title,tip,parts) in kinds.items():
            for s,w in zip(self.stacks,parts):s.addWidget(w)
            b=btn(title,lambda k=k:self.mode(k));b.setCheckable(True);b.setToolTip(tip);l.addWidget(b);self.buttons[k]=b
        l.addStretch();self.code=QWidget();v=QVBoxLayout(self.code);v.setContentsMargins(0,0,0,0);v.setSpacing(0);v.addWidget(row);v.addWidget(self.stacks[0],1);self.view,self.side=self.stacks[1:];self.now=None;self.mode(settings.value('coding_mode019','scene'))
    def mode(self,k):
        k=k if k in self.kinds else next(iter(self.kinds));self.now=k;self.settings.setValue('coding_mode019',k)
        for n,b in self.buttons.items():b.setChecked(n==k)
        for s in self.stacks:s.setCurrentIndex(list(self.kinds).index(k))
