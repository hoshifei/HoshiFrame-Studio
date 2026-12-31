"""The 2D workspace of Creative Coding: a canvas with handles, guides and safe areas, beside the text of a 2D Graphic layer.

It works like the 3D workspace. Each change writes a readable line of text and is one undo step and one revision."""
import math,re,time
from coding_ui import *
from coding_ui import Studio,Painter,Text
from PySide6.QtGui import QTransform
from engine import flat,flat_draw,flat_shapes
from engine.flat_templates import FLAT_TEMPLATES
from engine.scene_gl import sound_of

EDITABLE=300   # An SVG with more parts is used as one picture.
class FlatPainter(Painter):
    def draw(self,job):
        scene=scenes3d.worked_out(job['layer'],job['p']);w,h=job['size'];t=time.perf_counter();sound=sound_of(job['layer']);im=flat_draw.picture(scene,job['t'],w,h,sound);ms=(time.perf_counter()-t)*1000;raw=im.tobytes()
        return dict(image=QImage(raw,w,h,w*4,QImage.Format_RGBA8888).copy(),boxes={} if job['draft'] and len(scene.things)>150 else flat_draw.boxes(scene,job['t'],sound),ms=ms,scene=scene,order=order(scene))
def order(scene):
    """Names from the back to the front, groups before what they hold."""
    out=[]
    def walk(parent):
        for v in scene.kids.get(parent,()):
            if v not in scene.masks:out.append(v.name);walk(v)
    walk(None);return out
class Two(QWidget):
    done=Signal(object)
    def __init__(self,value,low,high):
        super().__init__();self.boxes=[QDoubleSpinBox(decimals=2,minimum=low,maximum=high,singleStep=1 if high>200 else .1) for _ in range(2)];l=QHBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(2)
        for i,b in enumerate(self.boxes):b.setKeyboardTracking(False);b.setButtonSymbols(QAbstractSpinBox.NoButtons);b.setMinimumWidth(52);b.setAccessibleName(('Horizontal','Vertical')[i]);l.addWidget(b)
        self.set(value)
        for b in self.boxes:b.valueChanged.connect(lambda _:self.done.emit([round(b.value(),2) for b in self.boxes]))
    def set(self,v):
        for b,x in zip(self.boxes,v):b.blockSignals(True);b.setValue(float(x));b.blockSignals(False)
class Canvas(QWidget):
    """The graphic as it is drawn, with selection, handles, guides, zoom and safe areas."""
    HAND=4.5
    def __init__(self,studio):
        super().__init__();self.s=studio;self.shot=None;self.free=None;self.mode='position';self.zoom=1.;self.pan=QPointF();self.drag=None;self.guides=[];self.seen=[];self.spot=None;self.safe=self.lines=False;self.setMinimumSize(150,100);self.setFocusPolicy(Qt.StrongFocus);self.setMouseTracking(True);self.setAccessibleName('2D canvas')
    def camera(self):return None
    def points(self):return flat.canvas(self.s.aspect())
    def area(self):
        a=self.s.aspect();w,h=self.width()-16,self.height()-26;w,h=(w,w/a) if w/a<=h else (h*a,h);w,h=max(8,w*self.zoom),max(8,h*self.zoom);return QRectF((self.width()-w)/2+self.pan.x(),(self.height()-h)/2+self.pan.y(),w,h)
    def k(self):return self.area().width()/self.points()[0]
    def to(self,q):r=self.area();k=self.k();return QPointF(r.x()+q[0]*k,r.y()+q[1]*k)
    def back(self,p):r=self.area();k=self.k();return (p.x()-r.x())/k,(p.y()-r.y())/k
    def resizeEvent(self,ev):super().resizeEvent(ev);self.s.draw(True)
    def showEvent(self,ev):super().showEvent(ev);self.s.draw()
    def fit(self):self.zoom=1.;self.pan=QPointF();self.s.draw();self.update()
    def box(self):
        """The chosen object as it was drawn last: corners, middle and matrix."""
        return self.shot['boxes'].get(self.s.chosen) if self.shot and self.s.chosen else None
    def handles(self):
        got=self.box()
        if not got:return {}
        c=[self.to(q) for q in got[0]];top=(c[0]+c[1])/2;mid=self.to(got[1]);d=top-mid;n=max(1e-6,math.hypot(d.x(),d.y()));up=d/n if n>1 else QPointF(0,-1)
        return dict(nw=c[0],ne=c[1],se=c[2],sw=c[3],n=top,e=(c[1]+c[2])/2,s=(c[2]+c[3])/2,w=(c[3]+c[0])/2,turn=top+up*22)
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform);p.fillRect(self.rect(),QColor('#0b0c16'));r=self.area()
        if not self.s.layer():
            p.setPen(QColor('#a8a7c0'));p.drawText(self.rect().adjusted(16,0,-16,0),Qt.AlignCenter|Qt.TextWordWrap,'Press New graphic and choose a start, or select a 2D Graphic layer.');return
        seen=r.intersected(QRectF(self.rect()));p.save();p.setClipRect(seen);n=14
        for i in range(max(0,int((seen.x()-r.x())//n)),int((seen.right()-r.x())//n)+1):
            for j in range(max(0,int((seen.y()-r.y())//n)),int((seen.bottom()-r.y())//n)+1):p.fillRect(QRectF(r.x()+i*n,r.y()+j*n,n,n),QColor('#1b1d2c' if (i+j)%2 else '#222436'))
        if self.shot:p.drawImage(r,self.shot['image'])
        p.setBrush(Qt.NoBrush)
        if self.lines:
            W,H=self.points();p.setPen(QPen(QColor(255,255,255,34),1))
            for i in range(1,math.ceil(W/120)):p.drawLine(self.to((i*120,0)),self.to((i*120,H)))
            for i in range(1,math.ceil(H/120)):p.drawLine(self.to((0,i*120)),self.to((W,i*120)))
        if self.safe:
            for k,c in ((.05,'#ffcf6b'),(.1,'#7be0c0')):p.setPen(QPen(QColor(c),1,Qt.DashLine));p.drawRect(r.adjusted(r.width()*k,r.height()*k,-r.width()*k,-r.height()*k))
        p.restore();p.setPen(QPen(QColor('#34365a'),1));p.drawRect(r)
        if self.shot and not self.s.playing():
            p.setPen(QPen(QColor('#ff7ac8'),1,Qt.DashLine));W,H=self.points()
            for axis,x in self.guides:p.drawLine(self.to((x,0) if axis==0 else (0,x)),self.to((x,H) if axis==0 else (W,x)))
            h=self.handles()
            if h:
                p.setPen(QPen(QColor('#b99cff'),1.4));p.drawPolygon(QPolygonF([h[k] for k in ('nw','ne','se','sw')]));p.drawLine(h['n'],h['turn']);p.setBrush(QColor('#ffffff'))
                for k,q in h.items():p.drawEllipse(q,self.HAND+.5,self.HAND+.5) if k=='turn' else p.drawRect(QRectF(q.x()-self.HAND,q.y()-self.HAND,2*self.HAND,2*self.HAND))
        p.setPen(QColor('#8d8cab'));p.setBrush(Qt.NoBrush);text=f'{self.k()*100:.0f} %'
        if self.shot:text+=f"   {self.shot['image'].width()}×{self.shot['image'].height()}   {self.shot['ms']:.0f} ms"
        if self.drag and self.drag.get('say'):text+='   '+self.drag['say']
        p.drawText(self.rect().adjusted(8,0,-8,-4),Qt.AlignLeft|Qt.AlignBottom,text)
        if self.hasFocus():p.setPen(QPen(QColor('#8f7bff'),1));p.drawRect(self.rect().adjusted(0,0,-1,-1))
    # Hands
    def grab_(self,p):return next((k for k,q in reversed(self.handles().items()) if math.hypot(q.x()-p.x(),q.y()-p.y())<9),None)
    def under(self,p):
        """All objects at a place, the front one first. What is inside of a group comes before the group."""
        if not self.shot:return []
        x=QPointF(*self.back(p));near=4/self.k();out=[]
        for n in reversed(self.shot['order']):
            got=self.shot['boxes'].get(n)
            if not got:continue
            q=QPolygonF([QPointF(*c) for c in got[0]]);b=q.boundingRect()
            if q.containsPoint(x,Qt.WindingFill) or min(b.width(),b.height())<near*2 and b.adjusted(-near,-near,near,near).contains(x):out.append(n)
        return out
    def parent_(self,name):
        v=self.shot['scene'].names.get(name);up=v.parent if v else None;got=self.shot['boxes'].get(up.name) if up is not None else None;return got[2] if got else QTransform()
    def mousePressEvent(self,ev):
        self.setFocus();p=ev.position()
        if ev.button()!=Qt.LeftButton:self.drag=dict(kind='pan',last=p);return
        hand=self.grab_(p);found=self.under(p)
        if not hand and self.s.chosen not in found:self.choose(p,found);self.drag=dict(kind='move',start=p,fresh=True)
        else:self.drag=dict(kind='turn' if hand=='turn' else 'size' if hand else 'move',hand=hand,start=p,fresh=False)
        if self.s.chosen:self.begin()
        elif self.drag['kind']=='move':self.drag=None
    def begin(self):
        """Remember where the object is. A place that comes from a formula is not overwritten."""
        g=self.drag;prop=dict(move='position',turn='rotation',size='scale')[g['kind']];got=self.box();v=self.s.thing()
        g.update(prop=prop,box=got,value=None,ready=bool(got and v and prop in flat.SCHEMA[v.kind]))
        if g['ready']:
            g['free']=language.moves(v.props.get(prop)) and not self.s.animated(prop);g['begin']=self.s.now(prop);M=self.parent_(self.s.chosen);pos=self.s.now('position');g['up'],g['ok']=M.inverted()
            q=M.map(QPointF(*pos)) if v.kind not in ('path','polygon','line') and self.s.now('pivot') is None else QPointF(*got[1]);g['middle']=q
    def mouseMoveEvent(self,ev):
        g=self.drag;p=ev.position()
        if not g:
            k=self.grab_(p);self.setCursor(Qt.ArrowCursor if not k else Qt.CrossCursor if k=='turn' else {'n':Qt.SizeVerCursor,'s':Qt.SizeVerCursor,'e':Qt.SizeHorCursor,'w':Qt.SizeHorCursor}.get(k,Qt.SizeFDiagCursor if k in ('nw','se') else Qt.SizeBDiagCursor));return
        if g['kind']=='pan':self.pan+=p-g['last'];g['last']=p;self.update();self.s.draw(True);return
        if not g['ready'] or not g.get('moved') and (p-g['start']).manhattanLength()<4:return
        if g['free']:
            if not g.get('told'):g['told']=True;self.s.e.notify(f"The {g['prop']} of {self.s.chosen} comes from a formula. Change it in the text.")
            return
        g['moved']=True;a,b=QPointF(*self.back(g['start'])),QPointF(*self.back(p));held=ev.modifiers()
        if g['kind']=='move':
            d=b-a
            if held&Qt.ShiftModifier:d=QPointF(d.x(),0) if abs(d.x())>abs(d.y()) else QPointF(0,d.y())
            if not held&Qt.AltModifier:d=self.snap(d)
            else:self.guides=[]
            e=g['up'].map(d)-g['up'].map(QPointF(0,0));new=[round(g['begin'][0]+e.x(),1),round(g['begin'][1]+e.y(),1)];g['say']=f'{new[0]:g}, {new[1]:g}'
        elif g['kind']=='turn':
            m=g['middle'];angle=lambda q:math.degrees(math.atan2(q.y()-m.y(),q.x()-m.x()));new=g['begin']+(angle(b)-angle(a)+180)%360-180;new=round(new/15)*15 if held&Qt.ShiftModifier else round(new,1);g['say']=f'{new:g}°'
        else:
            # The hand stays under the pointer: measured in the object's own directions, from its middle.
            M=g['box'][2];back,ok=M.inverted()
            if not ok:return
            m=back.map(g['middle']);u,v=back.map(a)-m,back.map(b)-m;kx=v.x()/u.x() if abs(u.x())>1e-3 else 1;ky=v.y()/u.y() if abs(u.y())>1e-3 else 1;h=g['hand']
            if len(h)==2:
                n=u.x()**2+u.y()**2;k=(u.x()*v.x()+u.y()*v.y())/max(1e-6,n)
                if not held&Qt.ShiftModifier:kx=ky=k
            elif h in 'ns':kx=1
            else:ky=1
            new=[round(max(-100,min(100,x*k)),4) for x,k in zip(g['begin'],(kx,ky))];g['say']=f'{new[0]*100:.0f} % × {new[1]*100:.0f} %'
        g['value']=new;self.s.sketch(g['prop'],new);self.update()
    def snap(self,d):
        """Hold on to the middle and edges of the canvas and of other objects."""
        g=self.drag;W,H=self.points();near=6/self.k();self.guides=[];c=g['box'][0];out=[]
        if 'marks' not in g:
            v=self.shot['scene'].names.get(self.s.chosen);inside={v.name} if v else set()
            for n in self.shot['order']:
                x=self.shot['scene'].names.get(n)
                if x is not None and x.parent is not None and x.parent.name in inside:inside.add(n)
            g['marks']=[[0,L/2,L,L*.05,L*.95] for L in (W,H)]
            for n in self.shot['order'][:80]:
                q=self.shot['boxes'].get(n)
                if q and n not in inside:
                    for i in (0,1):e=[z[i] for z in q[0]];g['marks'][i]+=[min(e),(min(e)+max(e))/2,max(e)]
        for i,move in enumerate((d.x(),d.y())):
            e=[z[i] for z in c];best=min(((abs(x+move-m),m-x,m) for x in (min(e),(min(e)+max(e))/2,max(e)) for m in g['marks'][i]),default=None)
            if best and best[0]<near:move=best[1];self.guides.append((i,best[2]))
            out.append(move)
        return QPointF(*out)
    def mouseReleaseEvent(self,ev):
        g,self.drag=self.drag,None;self.guides=[];self.update()
        if not g or g['kind']=='pan':return
        if g.get('value') is not None:return self.s.change(g['prop'],g['value'])
        if not g.get('fresh') and not g.get('moved') and not g.get('told') and not g.get('hand'):self.choose(ev.position(),self.under(ev.position()),True)
    def choose(self,p,found,again=False):
        """Another click at the same place goes to what lies below."""
        if again and self.s.chosen in found:i=found.index(self.s.chosen)+1;return self.s.select(found[i%len(found)])
        self.s.select(found[0] if found else None)
    def mouseDoubleClickEvent(self,ev):
        if self.s.chosen:self.s.to_line()
    def wheelEvent(self,ev):
        if not self.s.layer():return
        p=ev.position();x=self.back(p);self.zoom=max(.2,min(24,self.zoom*1.15**(ev.angleDelta().y()/120)));self.pan+=p-self.to(x);self.update();self.s.draw(True)
    def nudge(self,x,y):
        v=self.s.thing()
        if not v or 'position' not in flat.SCHEMA[v.kind]:return
        if language.moves(v.props.get('position')) and not self.s.animated('position'):return self.s.e.notify('This position comes from a formula. Change it in the text.')
        # Fast presses add up, also before the text of the first one was worked out.
        last=getattr(self,'near',None);q=last[1] if self.s.ahead is not None and last and last[0]==v.name else self.s.now('position');new=[round(q[0]+x,1),round(q[1]+y,1)];self.near=(v.name,new);self.s.change('position',new)
    def keyPressEvent(self,ev):
        k=ev.key();step=10 if ev.modifiers()&Qt.ShiftModifier else 1;arrow={Qt.Key_Left:(-1,0),Qt.Key_Right:(1,0),Qt.Key_Up:(0,-1),Qt.Key_Down:(0,1)}.get(k)
        if arrow and self.s.chosen:return self.nudge(arrow[0]*step,arrow[1]*step)
        if k==Qt.Key_Escape:return self.s.fullscreen() if self.s.wide else self.s.select(None)
        if k==Qt.Key_Home:return self.fit()
        if k==Qt.Key_Delete and self.s.chosen:return self.s.delete()
        super().keyPressEvent(ev)
    def event(self,ev):
        if ev.type()==QEvent.ShortcutOverride and (ev.key() in (Qt.Key_Delete,Qt.Key_Home,Qt.Key_Escape) and not ev.modifiers() or self.s.chosen and ev.key() in (Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down) and not ev.modifiers()&~(Qt.ShiftModifier|Qt.KeypadModifier)):ev.accept();return True
        return super().event(ev)
ADD=(('Rectangle','rect((400, 240), 24, position=(cx, cy), fill="#8a4dff")'),('Circle','circle(140, position=(cx, cy), fill="#ff7ac8")'),('Ellipse','ellipse((360, 220), position=(cx, cy), fill="#4fb8ff")'),('Line','line((cx - 250, cy), (cx + 250, cy), stroke="white", stroke_width=8)'),('Star','star(5, 150, position=(cx, cy), fill="gold")'),('Polygon','star(6, 150, inner=1, position=(cx, cy), fill="#37e0c8")'),('Ring part','arc(170, 36, 0, 270, position=(cx, cy), fill="#ff9a5c")'),
    ('Curve','path("M 0 100 C 150 -150 350 350 500 100", position=(cx - 250, cy - 100), stroke="white", stroke_width=10)'),('Text','text("Text", size=120, weight=700, position=(cx, cy), fill="white")'),('Text that comes in','text("Text", size=120, weight=700, position=(cx, cy), fill="white", reveal=ramp({t}, {t} + 1))'),('Number that counts','counter(ramp({t}, {t} + 2, 0, 100), size=160, position=(cx, cy), fill="white")'),('Background','background("#12122a", "#2a1650")'),('Motion blur','motion_blur(180, 6)'))
class Drawing2D(Studio):
    """The 2D workspace. What it shares with the 3D one stays in coding_ui.Studio."""
    KIND='2D Graphic';NEW='New graphic';NONE='No 2D graphic yet';FILTER='Pictures and drawings (*.svg *.png *.jpg *.jpeg *.webp *.bmp)';QUALITY='flat_quality019'
    TEMPLATES=FLAT_TEMPLATES;SCHEMA=flat.SCHEMA;SHAPES=flat.SHAPES;LOOKS={};API=flat.API
    GROUPS=(('Place',('text','value','position','rotation','scale','opacity','size','radius','width')),('Look',('fill','fill2','gradient','angle','stroke','stroke_width','blend','font','weight','align','reveal','by','style')),('Effects',('shadow','shadow_blur','shadow_offset','shadow_opacity','glow','glow_size','blur','mask','mask_mode')))
    def painting(self):return FlatPainter()
    def editor(self):return Text(words={*flat.API,*language.MATH,*language.EASES,*(k for s in flat.SCHEMA.values() for k in s)},name='Text of the 2D graphic')
    def viewport(self):return Canvas(self)
    def adds(self):return ADD
    def files(self):return (('Import an SVG drawing…',self.add_svg),('Add a picture…',self.add_file))
    def tools(self):
        line=btn('Align',lambda:None);line.setToolTip('Move the chosen object to an edge or to the middle of the canvas');m=QMenu(line)
        for name,x,y in (('Left',0,None),('Center',.5,None),('Right',1,None),('Top',None,0),('Middle',None,.5),('Bottom',None,1),('Middle of the canvas',.5,.5)):m.addAction(name,lambda x=x,y=y:self.align(x,y))
        line.setMenu(m);self.fit_=btn('Fit',lambda:self.view.fit());self.fit_.setToolTip('Show the whole canvas   (Home). The wheel zooms, the right mouse button moves the view.')
        show=btn('Guides',lambda:None);m=QMenu(show);self.safe_=m.addAction('Safe areas');self.lines_=m.addAction('Grid');show.setMenu(m);show.setToolTip('Lines that are only shown here and never in the video')
        for a,k in ((self.safe_,'safe'),(self.lines_,'lines')):a.setCheckable(True);a.toggled.connect(lambda on,k=k:(setattr(self.view,k,on),self.view.update()))
        return (line,None,self.fit_,show,None,self.quality,self.full,btn('▶',self.play))
    def counted(self,s):n=sum(len(v.props['copies'][0]) for v in s.things if v.props.get('copies'));return f'{len(s.things)} objects'+(f', {n} copies' if n else '')
    def world(self):return flat_draw.View(self.scene,self.time(),None,sound_of(self.layer()))
    def manual(self):
        from html import escape
        rows=''.join(f'<tr><td style="padding:3px 12px 3px 0"><code>{escape(a)}</code></td><td style="padding:3px 0">{escape(b)}</td></tr>' for a,b in flat.API.values());every=lambda d:', '.join(d)
        return f'<p>Each line makes an object. The canvas is <code>W</code> by <code>H</code> points with 0, 0 at the upper left. Its shorter side is always 1080. <code>cx, cy</code> is the middle, <code>t</code> the time in seconds. A value that uses t moves by itself.</p><p><b>Every object:</b> {every(flat.PLACE)}.</p><p><b>Effects:</b> {every(flat.EFFECTS)}.</p><p><b>Colors and lines of shapes and text:</b> {every(flat.PAINT)}.</p><p><b>Blend:</b> {every(flat.BLENDS)}. <b>Eases:</b> {every(language.EASES)}.</p><table>{rows}</table>'
    def field(self,v,k,f,value):
        what=f['type']
        if what=='pair':return Two(value,f['low'],f['high']) if value is not None else btn('Set',lambda:self.change(k,[0,0] if k=='pivot' else [12,12] if k=='dash' else [400,300]))
        if what=='object':
            mine={v.name};names=[x.name for x in self.scene.things if x.name not in mine and x.parent is None]
            now=value.name if value is not None else '';return Choice(['',*names],now)
        if what=='drawing':return Line(value if type(value)==str else str(value or ''))
        if k=='asset':return Choice([n for n,x in (self.layer().get('assets') or {}).items() if (x['kind']=='drawing')==(v.kind=='svg')],value)
    def edited(self,source,prop,value):
        if prop in ('mask','to','clip') and value=='':value=None
        if prop in ('stop','width') and value==0:value=None
        return super().edited(source,prop,value)
    def append(self,line,note):super().append(line.replace('{t}',f'{self.time():.4g}'),note)
    def align(self,x,y):
        v=self.thing();got=self.view.box()
        if not v or not got:return self.e.notify('Choose an object first.')
        if language.moves(v.props.get('position')) and not self.animated('position'):return self.e.notify('This position comes from a formula. Change it in the text.')
        W,H=self.view.points();xs,ys=zip(*got[0]);d=QPointF(0 if x is None else x*W-(min(xs)+(max(xs)-min(xs))*x),0 if y is None else y*H-(min(ys)+(max(ys)-min(ys))*y));up,_=self.view.parent_(v.name).inverted();e=up.map(d)-up.map(QPointF(0,0));q=self.now('position');self.change('position',[round(q[0]+e.x(),1),round(q[1]+e.y(),1)])
    # Files
    def free_name(self,path):
        from pathlib import Path
        name=re.sub(r'[^\w .-]','',Path(path).stem)[:40] or 'file';used={*(self.layer().get('assets') or {}),*(self.scene.names if self.scene else ())};return next(n for n in (name,*(f'{name} {i}' for i in range(2,999))) if n not in used)
    def add_file(self):
        if not self.layer():return self.e.notify(f'Press {self.NEW} first.')
        path,_=QFileDialog.getOpenFileName(self.code,'Add a picture','','Pictures (*.png *.jpg *.jpeg *.webp *.bmp)')
        if path:self.use_file(path)
    def use_file(self,path,kind='image'):
        """The file and the line that shows it. Text that was not used yet is kept."""
        name=self.free_name(path)
        if self.commit(do='asset',object=name,value=str(path)):
            q=json.dumps(name,ensure_ascii=False);self.append(f'{kind}({q}, '+('width=600' if kind=='svg' else 'size=(800, 450), fit="contain"')+f', position=(cx, cy), name={q})','Added '+name)
    def add_svg(self):
        if not self.layer():return self.e.notify(f'Press {self.NEW} first.')
        path,_=QFileDialog.getOpenFileName(self.code,'Import an SVG drawing','','SVG drawings (*.svg)')
        if not path:return
        q=QMessageBox(self.code);q.setWindowTitle('Import an SVG drawing');q.setText('How should this drawing be used?');q.setInformativeText('Editable parts become lines of text, so each part can be changed and animated. One picture stays short and follows the file.');a=q.addButton('Editable parts',QMessageBox.AcceptRole);b=q.addButton('One picture',QMessageBox.ActionRole);q.addButton(QMessageBox.Cancel);q.exec()
        if q.clickedButton() in (a,b):self.use_svg(path,q.clickedButton() is a)
    def use_svg(self,path,parts):
        try:
            got=flat_shapes.load_svg(path)
            if parts and len(got.shapes)>EDITABLE:self.e.notify(f'This drawing has {len(got.shapes)} parts. It is used as one picture.');parts=False
            if parts:
                W,H=self.view.points();k=min(W*.6/got.width,H*.6/got.height);text=flat_shapes.to_text(got,self.free_name(path),got.width*k,round((W-got.width*k)/2),round((H-got.height*k)/2));self.append(text,'Imported an SVG drawing')
            else:self.use_file(path,'svg')
        except (OSError,ValueError) as exc:return self.say(str(exc),None,True)
        # Shown after the text was worked out, which clears the console.
        self.warned=list(got.warnings);QTimer.singleShot(600,self,lambda:[self.say('SVG: '+w,None,False,False) for w in self.warned])
