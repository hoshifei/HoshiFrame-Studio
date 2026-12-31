"""Creative Coding: the text, the 3D view and the objects of a 3D Scene layer.

Texts are worked out and drawn on one worker thread, so typing and the timeline never wait. Only Run, a change in the
view or a change of a property writes to the project, always as one undo step that is also a revision."""
import copy,threading,time,re,math,json,hashlib
from collections import deque
import numpy as np
from widgets import *
from PySide6.QtGui import QSyntaxHighlighter,QTextCursor,QTextFormat,QTextCharFormat,QPolygonF
from icons import tool
from fields import Slide,Color,Choice,Check,Line
from workspace import ToolRow
from engine import scene_language as language,scenes3d,scene_gl,scene_pick,log
from engine.scene_language import SceneError,SCHEMA,SHAPES,API
from engine.scene_templates import TEMPLATES
from engine.project import edit
from engine.timing import rate

KIND='3D Scene'
class Painter(QObject):
    """One worker with a drawing context of its own. Only the newest request of each kind is worked on."""
    ready=Signal(object)
    def __init__(self):
        super().__init__();self.lock=threading.Condition();self.waiting={};self.stopped=False;self.cancel=threading.Event();self.thread=None;self.busy=self.using=False
    def ask(self,kind,**job):
        with self.lock:
            if self.stopped:return
            if kind=='check':
                old=self.waiting.get('check')
                if not job['then'] and old and old['then']:return # An edit that waits is newer than any look at a draft.
                if job['then'] or not self.using:self.cancel.set()
                self.cancel=job['cancel']=threading.Event()
            self.waiting[kind]=dict(job,kind=kind)
            if not self.thread:self.thread=threading.Thread(target=self.work,name='scene',daemon=True);self.thread.start()
            self.lock.notify()
    def stop(self):self.cancel.set()
    def close(self):
        with self.lock:self.stopped=True;self.cancel.set();self.waiting.clear();self.lock.notify()
        if self.thread:self.thread.join(4)
    def work(self):
        idle=0
        while True:
            with self.lock:
                self.busy=False
                if not self.waiting and not self.stopped:
                    if not self.lock.wait(20):
                        idle=1 # Graphics memory is given back while nobody looks.
                if self.stopped:break
                job=next((self.waiting.pop(k) for k in ('check','draw') if k in self.waiting),None);self.busy=bool(job);self.using=bool(job and job.get('then'))
            if not job:
                if idle:scene_gl.release();idle=0
                continue
            try:out=getattr(self,job['kind'])(job)
            except language.Stopped:out=dict(stopped=True)
            except (SceneError,ValueError) as exc:out=dict(error=scenes3d.problem(exc))
            except Exception as exc:log.record(exc,'3D view failed');out=dict(error=dict(line=None,message=log.explain(exc)))
            try:self.ready.emit(job|out)
            except RuntimeError:break
        scene_gl.release()
    def check(self,job):
        t=time.perf_counter();scene=scenes3d.worked_out(job['layer'],job['p'],job['cancel']);return dict(scene=scene,ms=round((time.perf_counter()-t)*1000))
    def draw(self,job):
        scene=scenes3d.worked_out(job['layer'],job['p']);w,h=job['size'];t=time.perf_counter();sound=scene_gl.sound_of(job['layer']);im=scene_gl.picture(scene,job['t'],w,h,sound,job['draft'],job['free']);view=scene_gl.View(scene,job['t'],w/h,sound,job['free']);cam=view.camera();marks=[]
        for v in scene.things:
            if v.kind in SHAPES or v.kind in ('ambient','sun') or len(marks)>60:continue
            place=view.get(v,'position')
            if v.kind=='camera' and not job['free']:continue
            q=(view.matrix(v)[:3,3] if v.kind in ('group','point','particles') else place);marks.append((v.name,v.kind,scene_pick.project(cam,[q],1,1)[0]))
        chosen=scene.names.get(job['chosen']);box=axes=None
        if chosen and 'position' in SCHEMA[chosen.kind]:
            if chosen.kind in SHAPES:
                c=scene_pick.outline(scene,view,chosen);box=scene_pick.project(cam,c,1,1) if c is not None else None
            M=view.matrix(chosen) if chosen.kind in (*SHAPES,'group','point','particles') else scene_gl.place(view.get(chosen,'position'),(0,0,0),(1,1,1));up=view.matrix(chosen.parent)[:3,:3] if chosen.parent is not None else np.eye(3);o=M[:3,3];size=.16*max(.05,abs(float((cam['eye']-o)@cam['axes'][2])))*(cam['tan'][1] if not cam['flat'] else 1)*2.2;ends=[o]+[o+up[:,i]/max(1e-9,np.linalg.norm(up[:,i]))*size for i in range(3)];axes=(scene_pick.project(cam,ends,1,1),[size/max(1e-9,np.linalg.norm(up[:,i])) for i in range(3)])
        raw=im.tobytes();return dict(image=QImage(raw,w,h,w*4,QImage.Format_RGBA8888).copy(),cam=cam,marks=marks,box=box,axes=axes,ms=(time.perf_counter()-t)*1000,scene=scene)

# Text -------------------------------------------------------------------------
class Colors(QSyntaxHighlighter):
    RULE=re.compile(r'(?P<comment>#[^\n"\']*$)|(?P<string>"[^"\n]*"?|\'[^\'\n]*\'?)|(?P<number>\b\d[\d.]*\b)|(?P<word>\b(?:'+'|'.join(language.WORDS_)+r')\b)|(?P<call>\b[A-Za-z_]\w*(?=\s*\())|(?P<named>\b[a-z_0-9]+(?=\s*=[^=]))|(?P<look>\b(?:'+'|'.join((*language.LOOKS,'t','pi','duration'))+r')\b)')
    SHADE=dict(comment='#6f7a9c',string='#a5e88f',number='#ffb86b',word='#c792ff',call='#7fd4ff',named='#f0b8d8',look='#ffd98a')
    def highlightBlock(self,text):
        for m in self.RULE.finditer(text):
            f=QTextCharFormat();f.setForeground(QColor(self.SHADE[m.lastgroup]));self.setFormat(m.start(),m.end()-m.start(),f)
            if m.lastgroup=='string' and re.fullmatch(r'["\']#[0-9a-fA-F]{6}["\']',m.group()):f.setBackground(QColor(m.group()[1:-1]));f.setForeground(QColor('#000' if QColor(m.group()[1:-1]).lightness()>128 else '#fff'));self.setFormat(m.start(),m.end()-m.start(),f)
class Gutter(QWidget):
    def __init__(self,text):super().__init__(text);self.text=text
    def paintEvent(self,ev):self.text.numbers(ev)
    def mousePressEvent(self,ev):
        c=self.text.cursorForPosition(QPoint(0,int(ev.position().y())));c.select(QTextCursor.LineUnderCursor);self.text.setTextCursor(c)
class Text(QPlainTextEdit):
    run=Signal();search=Signal();note='# '   # What begins a comment.
    def __init__(self,colors=None,words=None,name='Scene text'):
        super().__init__();self.setFont(QFont('Consolas',11));self.setLineWrapMode(QPlainTextEdit.NoWrap);self.setAccessibleName(name);self.setMinimumSize(120,80);self.colors=(colors or Colors)(self.document());self.gutter=Gutter(self);self.error=None
        self.blockCountChanged.connect(lambda _:self.margins());self.updateRequest.connect(self.moved);self.cursorPositionChanged.connect(self.mark);self.margins()
        words=sorted(words or {*API,*language.MATH,*language.LOOKS,*language.EASES,*(k for s in SCHEMA.values() for k in s)});self.done=QCompleter(words,self);self.done.setWidget(self);self.done.setCaseSensitivity(Qt.CaseInsensitive);self.done.activated.connect(self.complete)
    def margins(self):self.setViewportMargins(self.fontMetrics().horizontalAdvance('9')*max(2,len(str(self.blockCount())))+16,0,0,0);self.place()
    def place(self):r=self.contentsRect();self.gutter.setGeometry(r.left(),r.top(),self.viewportMargins().left(),r.height())
    def resizeEvent(self,ev):super().resizeEvent(ev);self.place()
    def moved(self,rect,dy):self.gutter.scroll(0,dy) if dy else self.gutter.update()
    def numbers(self,ev):
        p=QPainter(self.gutter);p.fillRect(ev.rect(),QColor('#14152a'));p.setFont(self.font());b=self.firstVisibleBlock();now=self.textCursor().blockNumber()
        while b.isValid():
            r=self.blockBoundingGeometry(b).translated(self.contentOffset())
            if r.top()>ev.rect().bottom():break
            n=b.blockNumber();bad=n+1==self.error
            if bad:p.fillRect(QRectF(0,r.top(),self.gutter.width(),r.height()),QColor('#7a2140'))
            p.setPen(QColor('#ffffff' if bad else '#d6cfff' if n==now else '#5f6288'));p.drawText(QRectF(0,r.top(),self.gutter.width()-8,r.height()),Qt.AlignRight|Qt.AlignVCenter,str(n+1));b=b.next()
    def mark(self):
        def row(cursor,color):s=QTextEdit.ExtraSelection();s.format.setBackground(QColor(color));s.format.setProperty(QTextFormat.FullWidthSelection,True);s.cursor=cursor;s.cursor.clearSelection();return s
        out=[row(self.textCursor(),'#1d1f3d')]
        if self.error and self.error<=self.blockCount():out.append(row(QTextCursor(self.document().findBlockByNumber(self.error-1)),'#43182c'))
        self.setExtraSelections(out);self.gutter.update()
    def fault(self,line):
        if line!=self.error:self.error=line;self.mark()
    def go(self,line):
        b=self.document().findBlockByNumber(max(0,line-1))
        if b.isValid():self.setTextCursor(QTextCursor(b));self.centerCursor()
    def word(self):
        c=self.textCursor();text=c.block().text()[:c.positionInBlock()];return re.search(r'[A-Za-z_]\w*$',text)
    def complete(self,word):
        m=self.word();c=self.textCursor()
        if m:c.movePosition(QTextCursor.Left,QTextCursor.KeepAnchor,len(m.group()))
        c.insertText(word);self.setTextCursor(c)
    def suggest(self,force=False):
        m=self.word();part=m.group() if m else ''
        if len(part)<(1 if force else 3):return self.done.popup().hide()
        self.done.setCompletionPrefix(part)
        if not self.done.completionCount() or self.done.completionCount()==1 and self.done.currentCompletion()==part:return self.done.popup().hide()
        self.done.popup().setCurrentIndex(self.done.completionModel().index(0,0));r=self.cursorRect();r.setWidth(190);r.translate(self.viewportMargins().left(),0);self.done.complete(r)
    def replace(self,text):
        """Another text as one undoable step."""
        if text==self.toPlainText():return
        c=self.textCursor();line=c.blockNumber();c.beginEditBlock();c.select(QTextCursor.Document);c.insertText(text);c.endEditBlock();bar=self.verticalScrollBar().value();self.go(line+1);self.verticalScrollBar().setValue(bar)
    def lines(self,fn):
        c=self.textCursor();a,b=sorted((c.anchor(),c.position()));doc=self.document();first,last=doc.findBlock(a).blockNumber(),doc.findBlock(b).blockNumber();rows=[doc.findBlockByNumber(i).text() for i in range(first,last+1)];new=fn(rows);c.beginEditBlock();c.setPosition(doc.findBlockByNumber(first).position());e=doc.findBlockByNumber(last);c.setPosition(e.position()+len(e.text()),QTextCursor.KeepAnchor);c.insertText('\n'.join(new));c.setPosition(doc.findBlockByNumber(first).position(),QTextCursor.KeepAnchor);c.endEditBlock();self.setTextCursor(c)
    def keyPressEvent(self,ev):
        k,ctrl=ev.key(),bool(ev.modifiers()&Qt.ControlModifier)
        if self.done.popup().isVisible() and k in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Tab,Qt.Key_Escape):
            if k!=Qt.Key_Escape:self.complete(self.done.popup().currentIndex().data() or self.done.currentCompletion())
            return self.done.popup().hide()
        if ctrl and k in (Qt.Key_Return,Qt.Key_Enter):return self.run.emit()
        if ctrl and k==Qt.Key_F:return self.search.emit()
        if ctrl and k==Qt.Key_Space:return self.suggest(True)
        if ctrl and k==Qt.Key_Slash:
            n=self.note.strip();return self.lines(lambda rows:[re.sub(r'^(\s*)'+n+' ?',r'\1',r) for r in rows] if all(r.lstrip().startswith(n) for r in rows if r.strip()) else [re.sub(r'^(\s*)',r'\1'+self.note,r) if r.strip() else r for r in rows])
        if k==Qt.Key_Tab:
            if self.textCursor().hasSelection():return self.lines(lambda rows:['    '+r if r.strip() else r for r in rows])
            return self.textCursor().insertText(' '*(4-self.textCursor().positionInBlock()%4))
        if k==Qt.Key_Backtab:return self.lines(lambda rows:[r[min(4,len(r)-len(r.lstrip())):] for r in rows])
        if k in (Qt.Key_Return,Qt.Key_Enter):
            c=self.textCursor();text=c.block().text()[:c.positionInBlock()];pad=len(text)-len(text.lstrip());c.insertText('\n'+' '*(pad+(4 if text.rstrip().endswith((':','(','[','{')) else 0)));self.setTextCursor(c);return self.ensureCursorVisible()
        super().keyPressEvent(ev)
        if ev.text().isalnum() or ev.text()=='_':self.suggest()
        elif self.done.popup().isVisible():self.done.popup().hide()
    def event(self,ev):
        # Single keys such as I or O are shortcuts of the timeline. Inside of the text they are letters.
        if ev.type()==QEvent.ShortcutOverride and (not ev.modifiers()&(Qt.ControlModifier|Qt.AltModifier) or ev.modifiers()&Qt.ControlModifier and ev.key() in (Qt.Key_Z,Qt.Key_Y,Qt.Key_F,Qt.Key_C,Qt.Key_V,Qt.Key_X,Qt.Key_A,Qt.Key_Slash,Qt.Key_Space,Qt.Key_Return)):ev.accept();return True
        return super().event(ev)

# View --------------------------------------------------------------------------
AXES=('#ff5d73','#6fe39a','#62a8ff')
class Viewport(QWidget):
    """The scene as it is drawn, with a free camera, selection and handles."""
    def __init__(self,studio):
        super().__init__();self.s=studio;self.shot=None;self.free=None;self.mode='position';self.drag=None;self.seen=[];self.setMinimumSize(150,100);self.setFocusPolicy(Qt.StrongFocus);self.setMouseTracking(True);self.setAccessibleName('3D view')
    def area(self):
        a=self.s.aspect();w,h=self.width(),self.height();w,h=(w,w/a) if w/a<=h else (h*a,h);return QRectF((self.width()-w)/2,(self.height()-h)/2,w,h)
    def at(self,p):r=self.area();return (p.x()-r.x())/max(1,r.width()),(p.y()-r.y())/max(1,r.height())
    def point(self,q):r=self.area();return QPointF(r.x()+q[0]*r.width(),r.y()+q[1]*r.height())
    def resizeEvent(self,ev):super().resizeEvent(ev);self.s.draw(True)
    def showEvent(self,ev):super().showEvent(ev);self.s.draw()
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform);p.fillRect(self.rect(),QColor('#0b0c16'));r=self.area()
        if not self.s.layer():
            p.setPen(QColor('#a8a7c0'));p.drawText(self.rect().adjusted(16,0,-16,0),Qt.AlignCenter|Qt.TextWordWrap,'Select a 3D Scene layer, or press New scene.');return
        p.save();p.setClipRect(r);n=14
        for i in range(int(r.width()//n)+1):
            for j in range(int(r.height()//n)+1):p.fillRect(QRectF(r.x()+i*n,r.y()+j*n,n,n),QColor('#1b1d2c' if (i+j)%2 else '#222436'))
        if self.shot:p.drawImage(r,self.shot['image'])
        if self.shot and not self.s.playing():
            if getattr(self.s,'guides',None) and self.s.guides.isChecked():
                p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor(255,255,255,95),1))
                for k in (1/3,2/3):p.drawLine(QPointF(r.x()+r.width()*k,r.y()),QPointF(r.x()+r.width()*k,r.bottom()));p.drawLine(QPointF(r.x(),r.y()+r.height()*k),QPointF(r.right(),r.y()+r.height()*k))
                p.setPen(QPen(QColor(255,207,107,130),1,Qt.DashLine));p.drawRect(QRectF(r).adjusted(r.width()*.05,r.height()*.05,-r.width()*.05,-r.height()*.05));m=QRectF(r).center();p.drawLine(m-QPointF(9,0),m+QPointF(9,0));p.drawLine(m-QPointF(0,9),m+QPointF(0,9))
            f=p.font();f.setPointSizeF(7.5);p.setFont(f)
            for name,kind,q in self.shot['marks']:
                if np.isnan(q[0]):continue
                c=self.point(q);on=name==self.s.chosen;p.setPen(QPen(QColor('#ffffff' if on else '#c9b6ff'),1.4));p.setBrush(QColor('#5b3fd6' if on else '#292350'))
                if kind=='camera':p.drawRect(QRectF(c.x()-6,c.y()-4,9,8));p.drawPolygon(QPolygonF([QPointF(c.x()+3,c.y()),QPointF(c.x()+8,c.y()-4),QPointF(c.x()+8,c.y()+4)]))
                elif kind=='group':p.drawRect(QRectF(c.x()-3,c.y()-3,6,6))
                else:p.drawEllipse(c,4.5,4.5)
            if self.shot['box'] is not None and self.shot['chosen']==self.s.chosen:
                p.setPen(QPen(QColor('#b99cff'),1.3));p.setBrush(Qt.NoBrush);b=self.shot['box']
                for i,j in scene_pick.EDGES:
                    if not np.isnan(b[i][0]+b[j][0]):p.drawLine(self.point(b[i]),self.point(b[j]))
            for i,(a,b) in enumerate(self.handles()):
                p.setPen(QPen(QColor(AXES[i]),3 if self.drag and self.drag.get('axis')==i else 2));p.drawLine(a,b);p.setBrush(QColor(AXES[i]));p.drawEllipse(b,5,5) if self.mode!='scale' else p.drawRect(QRectF(b.x()-5,b.y()-5,10,10));p.setPen(QColor('#ffffff'));p.drawText(b+QPointF(7,4),'XYZ'[i])
        p.restore();p.setPen(QColor('#8d8cab'));text='Free view' if self.free else 'Scene camera'
        if self.shot:text+=f"   {self.shot['image'].width()}×{self.shot['image'].height()}   {self.shot['ms']:.0f} ms"
        p.drawText(self.rect().adjusted(8,0,-8,-6),Qt.AlignLeft|Qt.AlignBottom,text)
        if self.hasFocus():p.setPen(QPen(QColor('#8f7bff'),1));p.setBrush(Qt.NoBrush);p.drawRect(self.rect().adjusted(0,0,-1,-1))
    def handles(self):
        a=self.shot and self.shot['axes']
        if not a or self.shot['chosen']!=self.s.chosen or np.isnan(a[0][:,0]).any():return []
        q=[self.point(v) for v in a[0]];return [(q[0],q[i+1]) for i in range(3)]
    def look(self):
        """Free camera from where the scene camera is now."""
        if not self.free and self.shot:
            c=self.shot['cam'];d=c['eye']-c['target'];r=max(.05,float(np.linalg.norm(d)));t=c['thing'];self.free=dict(target=tuple(map(float,c['target'])),r=r,yaw=math.atan2(d[0],d[2]),pitch=math.asin(max(-1,min(1,d[1]/r))),fov=math.degrees(math.atan(c['tan'][1]*min(1,self.s.aspect())))*2 if not c['flat'] else 45);self.s.marks()
        return self.free
    def camera(self):
        v=self.free
        if not v:return None
        a=(math.cos(v['pitch'])*math.sin(v['yaw']),math.sin(v['pitch']),math.cos(v['pitch'])*math.cos(v['yaw']));return dict(position=tuple(v['target'][i]+a[i]*v['r'] for i in range(3)),target=v['target'],fov=min(150,max(5,v['fov'])))
    def mousePressEvent(self,ev):
        self.setFocus();p=ev.position();self.drag=dict(start=p,last=p,moved=False,button=ev.button(),shift=bool(ev.modifiers()&Qt.ShiftModifier))
        if ev.button()==Qt.LeftButton:
            for i,(a,b) in enumerate(self.handles()):
                d=b-a;n=max(1e-6,d.x()**2+d.y()**2);k=((p.x()-a.x())*d.x()+(p.y()-a.y())*d.y())/n
                if .25<=k<=1.25 and math.hypot(p.x()-a.x()-k*d.x(),p.y()-a.y()-k*d.y())<8:self.drag.update(axis=i,line=(d,n),begin=self.s.now(self.mode));break
    def mouseMoveEvent(self,ev):
        g=self.drag;p=ev.position()
        if not g:return self.setCursor(Qt.OpenHandCursor if any(math.hypot(b.x()-p.x(),b.y()-p.y())<9 for a,b in self.handles()) else Qt.ArrowCursor)
        if not g['moved'] and (p-g['start']).manhattanLength()<4:return
        g['moved']=True;d=p-g['last'];g['last']=p
        if 'axis' in g:
            if g['begin'] is None:return
            line,n=g['line'];k=((p.x()-g['start'].x())*line.x()+(p.y()-g['start'].y())*line.y())/n;new=list(g['begin']);i=g['axis']
            if self.mode=='position':new[i]+=k*self.shot['axes'][1][i] if 'unit' not in g else k*g['unit'];g.setdefault('unit',self.shot['axes'][1][i])
            elif self.mode=='rotation':new[i]+=round(k*90,1)
            else:new=[v*max(.02,1+k) for v in new] if g['shift'] else [v*max(.02,1+k) if j==i else v for j,v in enumerate(new)]
            g['value']=[round(v,3) for v in new];return self.s.sketch(self.mode,g['value'])
        v=self.look()
        if not v:return
        if g['button']==Qt.LeftButton and not g['shift']:v['yaw']-=d.x()*.008;v['pitch']=max(-1.5,min(1.5,v['pitch']+d.y()*.008))
        else:
            X,Y,_=self.shot['cam']['axes'];k=v['r']*math.tan(math.radians(v['fov']/2))*2/max(1,self.area().height());v['target']=tuple(float(v['target'][i]-X[i]*d.x()*k+Y[i]*d.y()*k) for i in range(3))
        self.s.draw(True)
    def mouseReleaseEvent(self,ev):
        g,self.drag=self.drag,None
        if not g:return
        if 'value' in g:return self.s.change(self.mode,g['value'])
        if not g['moved'] and g['button']==Qt.LeftButton:self.choose(ev.position())
    def choose(self,p):
        if not self.shot:return
        near=[(math.hypot(self.point(q).x()-p.x(),self.point(q).y()-p.y()),n) for n,_,q in self.shot['marks'] if not np.isnan(q[0])];near=[v for v in near if v[0]<9]
        if near:return self.s.select(min(near)[1])
        x,y=self.at(p)
        if not (0<=x<=1 and 0<=y<=1):return
        scene,cam=self.shot['scene'],self.shot['cam'];view=scene_gl.View(scene,self.shot['t'],self.s.aspect(),scene_gl.sound_of(self.shot['layer']),self.shot['free']);same=(round(p.x()/6),round(p.y()/6));self.seen=self.seen if getattr(self,'spot',None)==same else [];self.spot=same
        name=scene_pick.pick(scene,view,cam,x,y,self.seen)
        if name in self.seen:self.seen=[]
        if name:self.seen.append(name)
        self.s.select(name)
    def wheelEvent(self,ev):
        v=self.look()
        if v:v['r']=min(5000,max(.02,v['r']*.9**(ev.angleDelta().y()/120)));self.s.draw(True)
    def keyPressEvent(self,ev):
        k=ev.key();v={Qt.Key_G:'position',Qt.Key_R:'rotation',Qt.Key_S:'scale'}.get(k)
        if v and not ev.modifiers():return self.s.set_mode(v)
        if k==Qt.Key_Escape:
            if self.s.wide:return self.s.fullscreen()
            return self.s.select(None)
        if k==Qt.Key_Home:return self.s.scene_camera()
        if k==Qt.Key_Delete and self.s.chosen:return self.s.delete()
        super().keyPressEvent(ev)
    def event(self,ev):
        if ev.type()==QEvent.ShortcutOverride and not ev.modifiers() and ev.key() in (Qt.Key_G,Qt.Key_R,Qt.Key_S,Qt.Key_Delete,Qt.Key_Home,Qt.Key_Escape):ev.accept();return True
        return super().event(ev)

class Keys(QWidget):
    """Keyframes of the chosen object. Drag a key to move it, click a row to move the playhead."""
    ROW=22;LEFT=92
    def __init__(self,studio):super().__init__();self.s=studio;self.rows=[];self.drag=None;self.pick=None;self.setMinimumHeight(48);self.setFocusPolicy(Qt.StrongFocus);self.setAccessibleName('Keyframes of the object')
    def fill(self,rows):self.rows=rows;self.pick=None;self.setMinimumHeight(max(48,20+self.ROW*len(rows)));self.update()
    def x(self,t):return self.LEFT+t/max(.01,self.s.length())*(self.width()-self.LEFT-12)
    def t(self,x):return min(self.s.length(),max(0,(x-self.LEFT)/max(1,self.width()-self.LEFT-12)*self.s.length()))
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.fillRect(self.rect(),QColor('#12131f'));L=self.s.length();step=next((v for v in (.1,.25,.5,1,2,5,10,30,60,300) if self.x(v)-self.x(0)>=46),600);f=p.font();f.setPointSizeF(7.5);p.setFont(f)
        for i in range(int(L/step)+1):x=self.x(i*step);p.setPen(QColor('#2b2d48'));p.drawLine(QPointF(x,14),QPointF(x,self.height()));p.setPen(QColor('#8d8cab'));p.drawText(QPointF(x+2,11),f'{i*step:g} s')
        for t,name in self.s.moments():p.setPen(QPen(QColor('#ffcf6b'),1,Qt.DashLine));p.drawLine(QPointF(self.x(t),12),QPointF(self.x(t),self.height()))
        if not self.rows:p.setPen(QColor('#8d8cab'));p.drawText(self.rect().adjusted(8,14,-8,0),Qt.AlignCenter|Qt.TextWordWrap,'Press ◆ beside a property to animate it here.')
        for i,(prop,frames,ease) in enumerate(self.rows):
            y=20+i*self.ROW+self.ROW/2;p.setPen(QColor('#d9d6ee'));p.drawText(QRectF(6,y-9,self.LEFT-10,18),Qt.AlignVCenter,prop);p.setPen(QPen(QColor('#3a3d66'),2))
            if frames:p.drawLine(QPointF(self.x(frames[0][0]),y),QPointF(self.x(frames[-1][0]),y))
            for j,(t,_) in enumerate(frames):
                x=self.x(self.drag[2] if self.drag and self.drag[:2]==(i,j) else t);p.setPen(Qt.NoPen);p.setBrush(QColor('#ffffff' if self.pick==(i,j) else '#a98bff'));p.drawPolygon(QPolygonF([QPointF(x,y-6),QPointF(x+6,y),QPointF(x,y+6),QPointF(x-6,y)]))
        x=self.x(self.s.time());p.setPen(QPen(QColor('#ff7ac8'),1.4));p.drawLine(QPointF(x,0),QPointF(x,self.height()))
    def find(self,p):
        for i,(_,frames,_) in enumerate(self.rows):
            for j,(t,_) in enumerate(frames):
                if abs(self.x(t)-p.x())<8 and abs(20+i*self.ROW+self.ROW/2-p.y())<10:return i,j
    def mousePressEvent(self,ev):
        self.setFocus();self.pick=self.find(ev.position())
        if self.pick:self.drag=(*self.pick,self.rows[self.pick[0]][1][self.pick[1]][0])
        else:self.s.seek(self.t(ev.position().x()))
        self.update()
    def mouseMoveEvent(self,ev):
        if self.drag:self.drag=(*self.drag[:2],round(self.t(ev.position().x()),3));self.update()
        elif ev.buttons()&Qt.LeftButton:self.s.seek(self.t(ev.position().x()))
    def mouseReleaseEvent(self,_):
        g,self.drag=self.drag,None
        if g and abs(self.rows[g[0]][1][g[1]][0]-g[2])>.005:
            prop,frames,ease=self.rows[g[0]];rows=[list(v) for v in frames];rows[g[1]][0]=g[2];self.s.write(lambda s:scenes3d.put_keys(s,self.s.chosen,prop,rows,ease),f'Moved a {prop} key')
    def keyPressEvent(self,ev):
        if ev.key() in (Qt.Key_Delete,Qt.Key_Backspace) and self.pick:prop,frames,ease=self.rows[self.pick[0]];rows=[v for j,v in enumerate(frames) if j!=self.pick[1]];return self.s.write(lambda s:scenes3d.put_keys(s,self.s.chosen,prop,rows,ease),f'Removed a {prop} key')
        super().keyPressEvent(ev)
    def contextMenuEvent(self,ev):
        at=self.find(ev.pos())
        if not at:return
        prop,frames,_=self.rows[at[0]];m=QMenu(self);[m.addAction(k,lambda k=k:self.s.write(lambda s:scenes3d.put_keys(s,self.s.chosen,prop,frames,k),f'{prop} ease {k}')) for k in language.EASES];m.exec(ev.globalPos())
class Three(QWidget):
    done=Signal(object)
    def __init__(self,value,low,high):
        super().__init__();self.boxes=[QDoubleSpinBox(decimals=3,minimum=max(low,-1e6),maximum=min(high,1e6),singleStep=.1) for _ in range(3)];l=QHBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(2)
        for i,b in enumerate(self.boxes):b.setKeyboardTracking(False);b.setButtonSymbols(QAbstractSpinBox.NoButtons);b.setMinimumWidth(44);b.setStyleSheet(f'border-left:3px solid {AXES[i]}');b.setAccessibleName('XYZ'[i]);l.addWidget(b)
        self.set(value)
        for b in self.boxes:b.valueChanged.connect(lambda _:self.done.emit(self.value()))
    def set(self,v):
        for b,x in zip(self.boxes,v):b.blockSignals(True);b.setValue(float(x));b.blockSignals(False)
    def value(self):return [round(b.value(),3) for b in self.boxes]
GROUPS=(('Place',('position','target','direction','rotation','scale','visible','start','stop')),('Look',('color','material','metallic','roughness','glow','emission','opacity','color2','gradient','pattern','pattern_scale','bump','texture','normal_map','reveal','shadow','lit')),('Glass and coat',('glass','ior','coat','coat_roughness','fuzz','mirror')),('Pictures and shader',('roughness_map','metallic_map','occlusion_map','emission_map','texture_scale','shader')))

class Studio(QObject):
    """Holds the three panels of the workspace together. The 2D workspace changes the values below."""
    KIND=KIND;NEW='New scene';NONE='No 3D scene yet';FILTER='Models and pictures (*.glb *.gltf *.obj *.png *.jpg *.jpeg *.webp *.bmp)';QUALITY='scene_quality018'
    TEMPLATES=TEMPLATES;SCHEMA=SCHEMA;SHAPES=SHAPES;LOOKS=language.LOOKS;API=API;GROUPS=GROUPS
    def __init__(self,e,settings):
        super().__init__(e);self.e=e;self.settings=settings;self.painter=self.painting();self.painter.ready.connect(self.arrived);self.chosen=None;self.key=None;self.saved='';self.scene=None;self.loading=False;self.wide=False;self.dirty=False;self.pending=None;self.fields={};self.asked=None;self.last_f=None;self.sketching=self.ahead=None
        self.text=self.editor();self.text.textChanged.connect(self.typed);self.text.run.connect(self.run);self.text.search.connect(self.find);self.text.cursorPositionChanged.connect(self.hint)
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.setInterval(350);self.delay.timeout.connect(self.check);self.rest=QTimer(self);self.rest.setSingleShot(True);self.rest.setInterval(220);self.rest.timeout.connect(lambda:self.draw())
        self.which=QLabel();self.which.setObjectName('muted');self.which.setMinimumWidth(1)
        new=btn(self.NEW,lambda:None,'primary');menu=QMenu(new);[menu.addAction(k,lambda k=k:self.create(k)) for k in self.TEMPLATES];new.setMenu(menu);self.run_=btn('Run',self.run,'primary');self.run_.setToolTip('Use this text in the project   (Ctrl+Enter)');self.stop_=btn('Stop',self.stop);self.stop_.setToolTip('Stop working out the scene, and stop playback');self.reset_=btn('Reset',self.reset);self.reset_.setToolTip('Go back to the text that is in the project')
        more=btn('More',lambda:None);m=QMenu(more)
        for name,fn in (('Find and replace   Ctrl+F',self.find),*self.files(),('Remove a file…',self.drop_file),('Listen to the timeline sound',self.listen),('Type this scene as code',lambda:self.film('scene')),('Show its revisions as code',lambda:self.film('revisions')),('Functions and examples',self.help)):m.addAction(name,fn)
        more.setMenu(m);self.seek_=box(*(self.wanted(),),vertical=False);self.console=QListWidget();self.console.setMinimumHeight(36);self.console.setAccessibleName('Console');self.console.setWordWrap(True);self.console.itemClicked.connect(lambda i:i.data(Qt.UserRole) and (self.text.go(i.data(Qt.UserRole)),self.text.setFocus()))
        self.tip=QLabel();self.tip.setObjectName('muted');self.tip.setMinimumWidth(1);self.tip.setTextFormat(Qt.PlainText);split=QSplitter(Qt.Vertical);split.addWidget(self.text);split.addWidget(self.console);split.setStretchFactor(0,5);split.setStretchFactor(1,1);split.setSizes([400,80]);split.setChildrenCollapsible(True)
        self.code=box(ToolRow(new,self.run_,self.stop_,self.reset_,more),self.which,self.seek_,split,self.tip,vertical=True);self.code.layout().setStretch(3,1);self.code.layout().setContentsMargins(3,2,3,2);self.code.layout().setSpacing(3);self.seek_.hide()
        self.view=self.viewport();self.modes={k:btn(n,lambda k=k:self.set_mode(k)) for k,n in (('position','Move'),('rotation','Turn'),('scale','Size'))}
        for (k,b),s in zip(self.modes.items(),'GRS'):b.setCheckable(True);b.setToolTip(f'{b.text()} the chosen object with the colored handles   ({s})'+('. Hold Shift for all sides.' if k=='scale' else ''))
        self.eye=btn('Free view',self.toggle_view);self.eye.setCheckable(True);self.eye.setToolTip('Look around without changing the scene: drag to circle, Shift or right drag to move, wheel to go closer. Home goes back.');self.keep=btn('Use as camera',self.use_view);self.keep.setToolTip('Write this view into the camera of the scene');self.quality=QComboBox();self.quality.addItems(['Fast','Balanced','Full size']);self.quality.setToolTip('Size of the picture while something moves. When it rests, the full quality is drawn.\nFull size always draws the pixels of the project.');self.quality.setCurrentText(settings.value(self.QUALITY,'Balanced'));self.quality.currentTextChanged.connect(lambda v:(settings.setValue(self.QUALITY,v),self.draw()))
        self.full=tool('full','Fill the screen   (Esc goes back)',self.fullscreen);self.view_box=box(ToolRow(*self.tools()),self.view,vertical=True);self.view_box.layout().setStretch(1,1);self.view_box.layout().setContentsMargins(3,2,3,2);self.view_box.layout().setSpacing(3)
        self.tree=QTreeWidget();self.tree.setHeaderHidden(True);self.tree.setMinimumHeight(60);self.tree.setAccessibleName('Objects');self.tree.currentItemChanged.connect(lambda i,_:None if self.loading else self.select(i.data(0,Qt.UserRole) if i else None));add=btn('Add',lambda:None);menu=QMenu(add)
        for name,line in self.adds():menu.addAction(name,lambda name=name,line=line:self.append(line,'Added '+name.lower()))
        add.setMenu(menu);self.form_box=QWidget();self.form=QFormLayout(self.form_box);self.form.setContentsMargins(3,3,3,3);self.form.setSpacing(3);self.form.setRowWrapPolicy(QFormLayout.WrapLongRows);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(self.form_box);scroll.setMinimumHeight(50);self.scroll=scroll;part=QSplitter(Qt.Vertical);part.addWidget(box(ToolRow(add,btn('Copy',self.copy),btn('Delete',self.delete),btn('Go to line',self.to_line)),self.tree,vertical=True));part.addWidget(scroll);part.setSizes([210,300])
        self.keys=Keys(self);keys=QScrollArea();keys.setWidgetResizable(True);keys.setWidget(self.keys);self.history=QListWidget();self.history.setWordWrap(True);self.history.setAccessibleName('Revisions');hist=box(ToolRow(btn('Restore',self.restore),btn('Rename…',self.rename),btn('Mark at playhead',self.stamp),btn('Unmark',lambda:self.stamp(False)),btn('Code video',lambda:self.film('revisions'))),self.history,vertical=True)
        self.tabs=QTabWidget();self.tabs.addTab(part,'Objects');self.tabs.addTab(keys,'Keyframes');self.tabs.addTab(hist,'Revisions');self.objects=self.tabs;self.tabs.setMinimumSize(150,84);self.view_box.setMinimumSize(150,84);self.code.setMinimumSize(170,110);self.set_mode('position');self.marks()
        for d in (self.view,):d.destroyed.connect(self.painter.stop)
    def wanted(self):
        self.word=QLineEdit();self.word.setPlaceholderText('Find');self.other=QLineEdit();self.other.setPlaceholderText('Replace with');self.word.returnPressed.connect(self.next)
        for w in (self.word,self.other):w.setMinimumWidth(60)
        return box(self.word,self.other,btn('Next',self.next),btn('Replace',self.swap),btn('All',lambda:self.swap(True)),btn('×',lambda:self.seek_.hide()))
    # What the 2D workspace does in its own way
    def painting(self):return Painter()
    def editor(self):return Text()
    def viewport(self):return Viewport(self)
    def adds(self):return ADD
    def files(self):return (('Add a model or picture…',self.add_file),('Material shaders…',self.materials))
    def clips(self,v,now):
        from engine import scene_motion
        try:names=[a['name'] for a in scene_motion.about(self.layer()['assets'][v.props['asset']]['path']).get('animations',[])]
        except (KeyError,language.SceneError):names=[]
        return ['',*names,*([now] if now and now not in names else [])]
    def materials(self):
        if self.layer():Materials(self).exec()
    def tools(self):
        self.guides=btn('Guides',self.view.update);self.guides.setCheckable(True);self.guides.setToolTip('Lines at the thirds, the middle and the safe area. They are never in the video.')
        return (*self.modes.values(),None,self.eye,self.keep,self.guides,None,self.quality,self.full,btn('▶',self.play))
    def counted(self,s):t=s.totals;return f"{t['objects']} objects, {t['triangles']:,} triangles, {t['particles']:,} particles, {t['lights']} lights"
    def field(self,v,k,f,value):
        """A control for a kind of value that only the 2D language has."""
    # State
    def layer(self):
        rows=self.e.p.get('layers',[]);want=self.e.canvas.selected;v=next((v for v in rows if v['id']==want and v['kind']==self.KIND),None)
        if v:return v
        return next((v for v in rows if v['id']==self.key and v['kind']==self.KIND),None) or next((v for v in reversed(rows) if v['kind']==self.KIND),None)
    def aspect(self):v=self.layer();return max(.05,min(20,scenes3d.shape_of(v,self.e.p))) if v else 16/9
    def length(self):v=self.layer();return v['length']/rate(self.e.p) if v else 5
    def time(self):
        v=self.layer()
        if not v:return 0.
        from engine.art import at
        return max(0.,at(v,min(max(self.e.f,v['at']),v['at']+v['length']-1),rate(self.e.p))['time'])
    def seek(self,t):
        v=self.layer()
        if v:self.e.seek(min(v['at']+v['length']-1,v['at']+max(0,round(t*rate(self.e.p)*100/max(1,v['speed'])-v.get('offset',0)))))
    def playing(self):return bool(self.e.play.running)
    def shown(self):return any(w.isVisible() and not w.visibleRegion().isEmpty() for w in (self.text,self.view,self.objects))
    def moments(self):return self.scene.markers if self.scene else []
    def place(self):return folder()/f"{self.e.p.get('id','project')}-{self.key}.txt"
    def refresh(self):
        """The project changed, or another layer was chosen."""
        v=self.layer();key=v['id'] if v else None
        if key!=self.key:
            self.leave();self.key=key;self.sketching=self.ahead=None;self.scene=None;self.chosen=None;self.view.free=None;self.view.shot=None;self.saved=v['scene'] if v else '';draft=self.draft_of() if v else None;self.show_text(draft if draft is not None else self.saved,True);self.dirty=draft is not None and draft!=self.saved
            if self.dirty:self.say('This text was not used yet. Press Run to use it, or Reset.',None)
            self.check()
        elif v and v['scene']!=self.saved:
            mine=self.dirty;self.saved=v['scene']
            if not mine or self.text.toPlainText()==self.saved:self.show_text(self.saved);self.dirty=False;self.check()
            else:self.say('The scene was changed elsewhere, for example by an agent or Undo. Run keeps your text, Reset takes the other one.',None)
        self.marks();self.revisions();self.draw()
    def show_text(self,text,fresh=False):
        self.loading=True
        if fresh:self.text.setPlainText(text)
        else:self.text.replace(text)
        self.loading=False
    def draft_of(self):
        try:s=self.place().read_text(encoding='utf8');return s if len(s)<=language.SOURCE else None
        except (OSError,ValueError):return None
    def leave(self):
        """Keep a text that was not used yet, so that closing never loses it."""
        if not self.key:return
        try:
            if self.dirty:self.place().write_text(self.text.toPlainText(),encoding='utf8')
            else:self.place().unlink(missing_ok=True)
        except OSError:pass
    def close(self):self.leave();self.delay.stop();self.rest.stop();self.painter.close()
    def marks(self):
        v=self.layer();self.which.setText((v.get('name') or self.KIND)+(f"   from {v['at']/rate(self.e.p):.1f} s"+('   ● not used yet' if self.dirty else '')) if v else self.NONE);self.eye.setChecked(bool(self.view.free));self.keep.setEnabled(bool(self.view.free))
        for w in (self.run_,self.reset_,self.text):w.setEnabled(bool(v))
        for k,b in self.modes.items():b.setChecked(k==self.view.mode)
    def say(self,text,line=None,bad=False,clear=True):
        if clear:self.console.clear()
        it=QListWidgetItem(('Line '+str(line)+': ' if line else '')+text);it.setData(Qt.UserRole,line);it.setForeground(QColor('#ff8fa3' if bad else '#c9c6e4'));self.console.addItem(it)
    # Working out
    def typed(self):
        if self.loading:return
        self.ahead=None;self.dirty=self.text.toPlainText()!=self.saved;self.marks();self.delay.start()
    def draft(self):v=self.layer();return dict(v,scene=self.sketching or self.text.toPlainText()) if v else None
    def check(self,then=None,source=None,note=''):
        self.delay.stop();v=self.layer()
        if not v:self.console.clear();self.fill();return
        self.pending=then or (self.pending if source is None else None);self.painter.ask('check',layer=dict(v,scene=source if source is not None else self.text.toPlainText()),p=self.e.p,then=then,note=note)
    def arrived(self,job):
        if not self.e.alive or job['layer']['id']!=self.key:return
        if job['kind']=='draw':
            if 'image' in job:self.view.shot=job;self.view.update()
            return
        if job.get('stopped'):
            if job.get('then') and self.ahead in (None,job['layer']['scene']):self.ahead=self.sketching=None;self.say('Stopped.')
            return
        if 'error' in job:
            self.text.fault(job['error']['line'] if job['layer']['scene']==self.text.toPlainText() else None);self.say(job['error']['message'],job['error']['line'],True)
            if job.get('then'):self.sketching=self.ahead=None;self.draw()
            return
        self.scene=s=job['scene'];self.text.fault(None);self.say(f"Ready in {job['ms']} ms.   "+self.counted(s))
        for w in s.warnings:self.say(w,None,False,False)
        for n in s.notes[:60]:self.say(str(n[1]) if isinstance(n,(tuple,list)) else str(n),n[0] if isinstance(n,(tuple,list)) else None,False,False)
        if job.get('then'):job['then'](job)
        self.fill();self.draw()
    def draw(self,moving=False):
        """Ask for a picture. While something moves it is smaller, then the full quality follows."""
        v=self.draft();self.keys.update()
        if not v or not self.view.isVisible() or self.view.visibleRegion().isEmpty():return
        if self.playing():
            if time.monotonic()-(self.asked or 0)<.07:return
            moving=True
        self.asked=time.monotonic();r=self.view.area();k=self.view.devicePixelRatioF();a=self.aspect();q=self.quality.currentText()
        if q=='Full size':h=round(v['height']*self.e.p['h']/1000);h=min(h,2160)
        else:h=r.height()*k
        if moving and q!='Full size':h=min(h,300 if q=='Fast' else 460)
        w,h=max(16,round(h*a)),max(16,round(h));c=min(1,3840/w);self.painter.ask('draw',layer=v,p=self.e.p,t=self.time(),size=(max(16,round(w*c)),max(16,round(h*c))),draft=moving and q!='Full size',free=self.view.camera(),chosen=self.chosen)
        if moving and not self.playing():self.rest.start()
    def tick(self):
        """The playhead moved."""
        if self.e.f!=self.last_f:self.last_f=self.e.f;self.draw(self.playing());self.values()
    # Editing
    def commit(self,**op):
        v=self.layer()
        if not v:return False
        try:self.e.commit(edit(self.e.p,[dict(action='layer',mode='scene',id=v['id'],**op)]));return True
        except ValueError as exc:self.say(getattr(exc,'text',str(exc)),getattr(exc,'line',None),True);self.e.notify(getattr(exc,'text',str(exc)));return False
    def run(self):
        if not self.layer():return self.e.notify(f'Press {self.NEW} first.')
        def use(job):
            source=job['layer']['scene'];self.dirty=False;before=self.saved;self.saved=source
            if source!=before and not self.commit(do='source',source=source,note='Run'):self.saved=before;self.dirty=True
            self.marks()
        self.check(use)
    def write(self,fn,note):
        """Change the text by a function, check it on the worker and use it."""
        v=self.layer()
        if not v:return
        try:source=fn(self.ahead if self.ahead is not None else self.text.toPlainText())
        except (ValueError,SceneError) as exc:self.sketching=self.ahead=None;return self.say(getattr(exc,'text',str(exc)),getattr(exc,'line',None),True)
        self.ahead=source # A second quick edit continues from this one.
        def use(job):
            if self.ahead!=source:return
            self.sketching=self.ahead=None;before=self.saved;self.saved=source;self.dirty=False;self.show_text(source)
            if source!=before and not self.commit(do='source',source=source,note=note):self.saved=before;self.dirty=True
            self.marks()
        self.check(use,source,note)
    def stop(self):self.painter.stop();self.e.stop();self.say('Stopped.')
    def reset(self):
        v=self.layer()
        if v:self.saved=v['scene'];self.show_text(self.saved);self.dirty=False;self.leave();self.marks();self.check()
    def create(self,name):
        n=max(30,round(6*rate(self.e.p)));before={v['id'] for v in self.e.p.get('layers',[])}
        try:p=edit(self.e.p,[dict(action='layer',mode='add',kind=self.KIND,at=self.e.f,length=n,properties=dict(scene=self.TEMPLATES[name],name=name))])
        except ValueError as exc:return self.e.notify(getattr(exc,'text',str(exc)))
        self.e.canvas.selected=next(v['id'] for v in p['layers'] if v['id'] not in before);self.e.commit(p)
    def append(self,line,note):self.write(lambda s:s.rstrip('\n')+'\n'+line+'\n',note)
    def thing(self):return self.scene.names.get(self.chosen) or self.scene.settings.get(self.chosen) if self.scene and self.chosen else None
    def now(self,prop):
        v=self.thing()
        if not v or prop not in self.SCHEMA[v.kind]:return None
        x=self.world().get(v,prop);return list(x) if isinstance(x,tuple) else x
    def world(self):v=self.layer();return scene_gl.View(self.scene,self.time(),self.aspect(),scene_gl.sound_of(v))
    def animated(self,prop):return scenes3d.frames_of(self.text.toPlainText(),self.chosen,prop) if self.chosen else None
    def edited(self,source,prop,value):
        """A value at the playhead: a key when the property has keys, otherwise the value itself."""
        return scenes3d.add_key(source,self.chosen,prop,round(self.time(),3),value) if scenes3d.frames_of(source,self.chosen,prop) else scenes3d.put(source,self.chosen,{prop:value})
    def change(self,prop,value):
        if self.chosen:self.write(lambda s:self.edited(s,prop,value),f'{self.chosen}: {prop}')
    def sketch(self,prop,value):
        try:self.sketching=self.edited(self.text.toPlainText(),prop,value);self.draw(True)
        except (ValueError,SceneError):self.sketching=None
    def key_here(self,prop):
        v=self.now(prop)
        if v is None:return
        t=round(self.time(),3);old=self.animated(prop);on=old and any(abs(r[0]-t)<.02 for r in old[0]);v=scenes3d.hexed(v) if self.SCHEMA[self.thing().kind][prop]['type']=='color' else [round(x,4) for x in v] if isinstance(v,list) else round(v,4)
        def fn(s):
            if on:
                rest=[r for r in old[0] if abs(r[0]-t)>=.02];s2=scenes3d.put_keys(s,self.chosen,prop,rest,old[1]);return s2 if rest else scenes3d.put(s2,self.chosen,{prop:v})
            return scenes3d.add_key(s,self.chosen,prop,t,v)
        self.write(fn,('Removed a ' if on else 'Added a ')+prop+' key')
    def select(self,name):
        if name==self.chosen:return
        self.chosen=name;self.fill();QTimer.singleShot(0,self,lambda:self.scroll.verticalScrollBar().setValue(0));self.draw()
    def set_mode(self,k):self.view.mode=k;self.marks();self.view.update()
    def delete(self):
        name=self.chosen
        if name and self.thing() and self.thing().index>=0:self.chosen=None;self.write(lambda s:scenes3d.drop(s,name),'Removed '+name)
        elif name:self.e.notify('Change or remove this setting in the text.')
    def copy(self):
        v=self.thing()
        if not v or v.index<0 or not v.line:return self.e.notify('Choose an object first.')
        rows=self.text.toPlainText().split('\n');block=next(((a,b) for a,b in scenes3d.statements(self.text.toPlainText()) if a<=v.line<=b),None);line='\n'.join(rows[v.line-1:block[1]]) if block else ''
        if rows[v.line-1][:1] in ' \t' or re.match(r'(for|if|with|def|while)\b',line):return self.e.notify('This object is made by a loop or function. Copy its lines in the text.')
        name=v.name+' copy';line=re.sub(r'\bname\s*=\s*("[^"]*"|\'[^\']*\')',f'name={json.dumps(name,ensure_ascii=False)}',line,1) if re.search(r'\bname\s*=',line) else line;line=re.sub(r'^\s*\w+\s*=\s*','',line);self.append(line,'Copied '+v.name)
    def to_line(self):
        v=self.thing()
        if v and v.line:self.text.go(v.line);self.text.setFocus()
    # Panels
    def fill(self):
        self.loading=True;self.tree.clear();items={}
        if self.scene:
            for v in [*self.scene.things,*self.scene.settings.values()][:800]:
                it=QTreeWidgetItem([f'{v.name}   ·   {v.kind}' if v.name!=v.kind and not v.name.startswith(v.kind+' ') else v.name]);it.setData(0,Qt.UserRole,v.name);up=items.get(v.parent.name) if v.parent is not None else None;(up.addChild if up else self.tree.addTopLevelItem)(it);items[v.name]=it
            self.tree.expandAll()
            if self.chosen in items:self.tree.setCurrentItem(items[self.chosen])
            elif self.chosen:self.chosen=None
        self.loading=False;self.build();v=self.thing();rows=[]
        if v:
            for (what,name,prop),_ in self.safe_entries():
                if what=='key' and name==v.name:
                    got=self.animated(prop)
                    if got:rows.append((prop,*got))
        self.keys.fill(rows)
    def safe_entries(self):
        try:return list(scenes3d.entries(self.text.toPlainText()).items())
        except (SceneError,ValueError):return []
    def build(self):
        v=self.thing();self.fields={}
        while self.form.rowCount():self.form.removeRow(0)
        if not v:self.form.addRow(QLabel('Click an object in the view or in the list.'));return
        world=self.world();s=self.SCHEMA[v.kind];order=[k for _,ks in self.GROUPS for k in ks if k in s];order=[k for k in s if k not in order]+order;files=(self.layer() or {}).get('assets',{})
        if v.kind in self.SHAPES and self.LOOKS:
            look=Choice(['Look…',*self.LOOKS],'Look…');look.done.connect(lambda k:k!='Look…' and self.write(lambda t:scenes3d.put(t,v.name,{a:(scenes3d.hexed(b) if a=='color' else b) for a,b in self.LOOKS[k].items()}),f'{v.name}: {k}'));self.form.addRow('Look',look)
        for k in order:
            f=s[k];what=f['type'];keyed=self.animated(k);free=language.moves(v.props.get(k)) and not keyed
            if what in ('points','faces','outline','formula','colors'):continue
            value=world.get(v,k)
            own=None if free else self.field(v,k,f,value)
            if own is None and what=='object':continue
            if own is not None:w=own
            elif free:w=QLabel('moves by a formula');w.setObjectName('muted');w.setToolTip('Change it in the text.')
            elif what=='number':
                if value is None:w=btn('Set',lambda k=k,f=f:self.change(k,max(f['low'],min(f['high'],1))))
                else:low,high=f['low'],f['high'];high=min(high,max(1,abs(value)*3,(f['default'] or 0)*4)) if high>20 else high;low=max(low,-high) if low<-20 else low;w=Slide(low,high,value,whole=type(f['default'])==int and f['still'] and high>12)
            elif what=='vector':w=Three(value,f['low'],f['high'])
            elif what=='color':w=Color(scenes3d.hexed(value)) if value is not None else btn('Set',lambda k=k:self.change(k,'#ffffff'))
            elif what=='choice':w=Choice(f['choices'],value)
            elif what=='bool':w=Check(value)
            elif k=='shader' and what=='text':w=Choice(['',*(self.layer() or {}).get('shaders',{})],value)
            elif k=='animation' and v.kind=='model':w=Choice(self.clips(v,value),value)
            elif k in ('texture','normal_map','asset','roughness_map','metallic_map','occlusion_map','emission_map'):w=Choice(['',*[n for n,x in files.items() if (x['kind']=='model')==(k=='asset')]],value)
            else:w=Line(str(value))
            if hasattr(w,'done'):w.done.connect(lambda x,k=k:self.change(k,x))
            if hasattr(w,'live'):w.live.connect(lambda x,k=k:self.sketch(k,x))
            w.setAccessibleName(k);row=w
            if not f['still'] and value is not None and not free:
                b=btn('◆' if keyed else '◇',lambda k=k:self.key_here(k));b.setFixedSize(24,22);b.setToolTip('Add or remove a keyframe at the playhead');b.setAccessibleName('Key '+k);row=box(w,b);row.layout().setContentsMargins(0,0,0,0);row.layout().setSpacing(2)
            self.fields[k]=w;self.form.addRow(k.replace('_',' ').capitalize(),row)
    def values(self):
        """Animated values follow the playhead."""
        v=self.thing()
        if not v or self.playing() or not self.objects.isVisible():return
        world=self.world()
        for k,w in self.fields.items():
            if hasattr(w,'set') and language.moves(v.props.get(k)):x=world.get(v,k);w.set(scenes3d.hexed(x) if self.SCHEMA[v.kind][k]['type']=='color' else x)
    def revisions(self):
        v=self.layer();rows=(v or {}).get('revisions',[]);row=self.history.currentRow();self.history.clear()
        for r in reversed(rows):
            it=QListWidgetItem(f"{r['n']}   {time.strftime('%H:%M',time.localtime(r['time']))}   {r.get('note') or 'Change'}   ·   {r.get('by','')}"+(f"   ◆ {r['marker']:.2f} s" if r.get('marker') is not None else '')+('\n      '+', '.join(r['changes'][:4]) if r.get('changes') else ''));it.setData(Qt.UserRole,r['n']);self.history.addItem(it)
        self.history.setCurrentRow(max(0,min(row,self.history.count()-1)))
        if not rows:self.history.addItem('Each Run and each change is kept here.')
    def picked(self):i=self.history.currentItem();return i.data(Qt.UserRole) if i else None
    def restore(self):
        n=self.picked()
        if n:self.dirty=False;self.commit(do='restore',revision=n)
    def rename(self):
        n=self.picked()
        if not n:return
        text,ok=QInputDialog.getText(self.objects,'Revision',f'Name of revision {n}')
        if ok:self.commit(do='label',revision=n,note=text)
    def stamp(self,on=True):
        n=self.picked()
        if n:self.commit(do='label',revision=n,value=round(self.time(),3) if on is not False else None)
    def film(self,source):
        """A Code layer above the scene that types in time with it."""
        v=self.layer()
        if not v:return
        try:
            from engine.mockup import default
            ops=[dict(action='layer',mode='add',kind='Code',at=v['at'],length=v['length'],properties=dict(name='Code of '+(v.get('name') or self.KIND),width=900,height=360,y=760,code=default(text='',language='Python',title='scene.py',size=22)))];p=edit(self.e.p,ops);new=p['layers'][-1]['id'];p=edit(p,[dict(action='layer',mode='sync',id=new,source=source,scene=v['id'])]);self.e.commit(p);self.e.notify('The code layer was added above the scene. Move or style it like every layer.')
        except ValueError as exc:self.say(getattr(exc,'text',str(exc)),None,True)
    # View
    def toggle_view(self):
        if self.view.free:self.scene_camera()
        else:self.view.look();self.draw()
        self.marks()
    def scene_camera(self):self.view.free=None;self.marks();self.draw()
    def use_view(self):
        c=self.view.camera()
        if not c:return
        cam=self.view.shot['cam']['thing'] if self.view.shot else None;new={k:[round(x,3) for x in v] if isinstance(v,tuple) else round(v,2) for k,v in c.items()};self.view.free=None
        if cam is None:self.append(f"camera({scenes3d.written(new['position'])}, {scenes3d.written(new['target'])}, fov={new['fov']:g})",'Camera from the view')
        else:self.write(lambda s:scenes3d.put(s,cam.name,new),'Camera from the view')
    def fullscreen(self):
        """The view alone on the whole screen. It is the same panel, so nothing is drawn twice."""
        d=self.e.view3d_dock;self.wide=not self.wide
        if self.wide:self.floated=d.isFloating();d.setFloating(True);d.showFullScreen();self.view.setFocus()
        else:d.showNormal();d.setFloating(self.floated)
        QTimer.singleShot(60,self,self.draw)
    def play(self):
        v=self.layer()
        if v and not self.playing() and not v['at']<=self.e.f<v['at']+v['length']-1:self.e.seek(v['at'])
        self.e.toggle()
    # Files and sound
    def add_file(self):
        v=self.layer()
        if not v:return
        path,_=QFileDialog.getOpenFileName(self.code,'Add a file','',self.FILTER)
        if path:
            from pathlib import Path
            name=re.sub(r'[^\w .-]','',Path(path).stem)[:50] or 'file'
            if self.commit(do='asset',object=name,value=path):self.e.notify(f'Use it by its name: '+(f'model("{name}")' if path.lower().endswith(scenes3d.FILES['model']) else f'texture="{name}"'))
    def drop_file(self):
        names=list((self.layer() or {}).get('assets',{}))
        if not names:return self.e.notify('This scene uses no files.')
        name,ok=QInputDialog.getItem(self.code,'Remove a file','The file itself stays where it is.',names,0,False)
        if ok:self.commit(do='asset',object=name,value=None)
    def listen(self):
        v=self.layer()
        if not v:return
        p=self.e.p;self.say('Measuring the sound of the timeline…')
        def work():return measured(p,v)
        def done(sound):
            if self.layer() and self.layer()['id']==v['id'] and self.commit(do='sound',value=sound):self.say('The sound is measured. Use audio("bass"), audio("mid"), audio("high"), audio("level") or audio("beat").')
        self.e.background(work,done)
    # Help and search
    def hint(self):
        c=self.text.textCursor();text=c.block().text();at=c.positionInBlock();names=[m.group(1) for m in re.finditer(r'([A-Za-z_]\w*)\s*\(',text[:at+1])] or re.findall(r'[A-Za-z_]\w*',text[:at]);name=next((n for n in reversed(names) if n in self.API),None);full='   —   '.join(self.API[name]) if name else f'Line {c.blockNumber()+1}';self.tip.setText(self.tip.fontMetrics().elidedText(full,Qt.ElideRight,max(80,self.tip.width())));self.tip.setToolTip(full if name else '')
    def find(self):self.seek_.show();self.word.setFocus();self.word.selectAll()
    def next(self):
        if self.word.text() and not self.text.find(self.word.text()):
            c=self.text.textCursor();c.setPosition(0);self.text.setTextCursor(c)
            if not self.text.find(self.word.text()):self.e.notify('Not found.')
    def swap(self,every=False):
        a,b=self.word.text(),self.other.text()
        if not a:return
        if every:return self.text.replace(self.text.toPlainText().replace(a,b))
        c=self.text.textCursor()
        if c.selectedText()==a:c.insertText(b)
        self.next()
    def manual(self):return manual()
    def help(self):
        d=QDialog(self.code);d.setWindowTitle(f'Functions of {self.KIND} layers');d.resize(760,520);text=QTextBrowser();text.setHtml(self.manual());l=QVBoxLayout(d);l.addWidget(text);l.addWidget(btn('Close',d.accept));d.exec()
LAVA="""// name: Lava
// kind: material
uniform float heat = 3.0; // 0 .. 10, Heat
uniform vec3 hot = vec3(1.0, 0.35, 0.05); // Hot color

// p is the place on the object, n its direction, uv its texture place.
// Set metallic, roughness, height and emission here. Return the color.
vec4 surface(vec3 p, vec3 n, vec2 uv) {
    vec2 q = vec2(atan(p.x, p.z) * 2.0, p.y * 3.0);
    float c = cells(q * 2.0 + time * 0.1);
    float k = smoothstep(0.2, 0.02, abs(c - 0.55));
    height = c * 0.8;
    roughness = 0.85;
    emission = hot * k * heat;
    return vec4(vec3(0.05), 1.0);
}
"""
class Materials(QDialog):
    """The material shaders of one scene: text, values and the objects that use them."""
    def __init__(self,s):
        from shader_ui import Colors as Paint
        super().__init__(s.code);self.s=s;self.setWindowTitle('Material shaders of this scene');self.resize(760,600);self.names=QComboBox();self.names.setAccessibleName('Material shader');self.names.currentTextChanged.connect(self.load);self.text=Text(Paint,['surface','metallic','roughness','height','emission','noise','fbm','cells','time'],'Material shader text');self.text.note='// ';self.say=QLabel('A material shader is tried in a separate process before the scene uses it.');self.say.setWordWrap(True);self.values=QWidget();self.form=QFormLayout(self.values);self.form.setContentsMargins(0,0,0,0);l=QVBoxLayout(self)
        l.addWidget(ToolRow(self.names,btn('New…',self.new),btn('Try and save',self.save,'primary'),btn('Use on the chosen object',self.use),btn('Remove',self.remove)));l.addWidget(self.text,1);l.addWidget(self.say);l.addWidget(self.values);b=btn('Close',self.accept);b.setAutoDefault(False);l.addWidget(b);self.fill()
    def all(self):return (self.s.layer() or {}).get('shaders',{})
    def fill(self,name=None):
        self.names.blockSignals(True);self.names.clear();self.names.addItems(list(self.all()));self.names.setCurrentText(name or self.names.currentText());self.names.blockSignals(False);self.load()
    def load(self,_=None):
        from engine import shaders
        d=self.all().get(self.names.currentText());self.text.setPlainText(d['code'] if d else LAVA)
        while self.form.rowCount():self.form.removeRow(0)
        if not d:return
        q=shaders.read(d['code'])
        for k,x in q.params.items():
            v=d.get('params',{}).get(k,x['default']);w=Color(v) if x.get('color') else Slide(x['min'],x['max'],v,whole=bool(x.get('whole') or x.get('switch')));w.done.connect(lambda v,k=k:self.s.commit(do='shader',object=self.names.currentText(),properties={k:v}));self.form.addRow(x['label'],w)
    def new(self):
        name,ok=QInputDialog.getText(self,'New material shader','Name',text='Lava')
        if ok and name.strip():self.store(name.strip(),LAVA)
    def store(self,name,code):
        """The trial runs in the background. The window stays usable."""
        from engine import shaders
        self.say.setText('Trying the shader…');self.setEnabled(False)
        def done(got):
            self.setEnabled(True)
            if not got['ok']:self.text.fault(got.get('line')) if hasattr(self.text,'fault') else None;self.say.setText((f"Line {got['line']}: " if got.get('line') else '')+got['error']);return
            if self.s.commit(do='shader',object=name,value=code):self.fill(name);self.say.setText(f"Works. One Full HD picture filled with it takes about {got['ms']:.1f} ms. Use it with shader=\"{name}\".")
        def work():
            try:
                if shaders.read(code).kind!='material':return dict(ok=False,error='Write the function vec4 surface(vec3 p, vec3 n, vec2 uv).')
                return shaders.trial(code)
            except language.SceneError as exc:return dict(ok=False,line=exc.line,error=exc.text)
        self.s.e.background(work,done)
    def save(self):self.store(self.names.currentText() or 'Material',self.text.toPlainText())
    def use(self):
        v=self.s.thing()
        if not v or v.kind not in SHAPES:self.say.setText('Choose an object in the scene first.');return
        if self.names.currentText():self.s.write(lambda t:scenes3d.put(t,v.name,dict(shader=self.names.currentText())),f'{v.name}: material shader');self.say.setText(f'{v.name} uses this material now.')
    def remove(self):
        n=self.names.currentText()
        if n and self.s.commit(do='shader',object=n,value=None):self.fill()
def measured(p,v):
    """Loudness of the timeline below a layer."""
    from engine.listen import pcm_of,HZ
    n=min(v['length'],round(600*rate(p)));speed=v['speed']/100 or 1;skip=v.get('offset',0);first=max(0,v['at']-skip);return scenes3d.loudness(pcm_of(p,first,n+min(skip,v['at'])),HZ,30/speed if speed<=1 else 30)
def folder():
    from pathlib import Path
    import os
    f=Path(os.environ.get('LOCALAPPDATA','.'))/'HoshiFrame'/'drafts';f.mkdir(parents=True,exist_ok=True);return f
def manual():
    from html import escape
    rows=''.join(f'<tr><td style="padding:3px 12px 3px 0"><code>{escape(a)}</code></td><td style="padding:3px 0">{escape(b)}</td></tr>' for a,b in API.values());props=', '.join(sorted({k for s in SHAPES for k in SCHEMA[s] if k in language.MATERIAL or k in language.COMMON}))
    return f'<p>Each line makes an object. <code>t</code> is the time in seconds since the start of the layer. A value that uses t moves by itself.</p><p>All shapes also take: {props}.</p><p>Eases: {", ".join(language.EASES)}.</p><table>{rows}</table>'
ADD=(('Land','land((60, 8, 60), form="mountains", seed=1)'),('Cloud','cloud((0, 4, -6), (8, 3, 5))'),('Glass ball','sphere(0.6, material="clear glass")'),('Air with light','haze("#ffffff", density=0.05)'),('Soft shadows','shadows(3, softness=1)'),('Contact shadows','occlusion(1, 0.5)'),('Box','box((1, 1, 1), bevel=0.05)'),('Ball','sphere(0.5)'),('Cylinder','cylinder(0.4, 1)'),('Cone','cone(0.5, 1)'),('Plane','plane((4, 4), rotation=(-90, 0, 0))'),('Ring','torus(0.6, 0.12)'),('Gem','crystal(0.5, 1.4)'),('3D text','text("Text", size=1, depth=0.25)'),('Outline','extrude("star", depth=0.3, bevel=0.03)'),('Round line','tube([(-1, 0, 0), (0, 0.6, 0), (1, 0, 0)], radius=0.05)'),('Land','surface(lambda x, z: noise(x, z) * 0.4, size=(8, 8))'),
    ('Particles','particles((0, 0, 0), rate=60, life=2, speed=1)'),('Firework','firework((0, 1, 0), 0.5, "gold")'),('Point light','point((2, 2, 2), "#ffffff", 8)'),('Sun','sun((-0.5, -1, -0.6), "#ffffff", 3)'),('Spot light','spot((0, 4, 3), (0, 0, 0), "#ffffff", 30)'),('Camera','camera((0, 1, 5), (0, 0, 0), fov=45, start=t_)'.replace('start=t_','start=1')),('Background','background("#080a18", "#1d1640")'),('Glow','bloom(0.8, 0.9)'),('Fog','fog("#1a1838", 0.05)'),('Depth of field','focus(5, 1)'),('Motion blur','shutter(180)'))
