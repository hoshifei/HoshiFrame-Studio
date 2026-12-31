"""On-screen transform handles for the program monitor. Geometry comes from the renderer's own mapping."""
import math
from widgets import *
from engine import art
from engine.project import edit,tracks
from engine.transform import Placement
from engine.media import animated
from inspector import neat

class Box:
    """Selected layer geometry in sequence pixels, shaped like a clip Placement."""
    def __init__(self,p,d):
        self.width,self.height=d['width']*p['w']/1000,d['height']*p['h']/1000
        self.px,self.py=d['x']*p['w']/1000,d['y']*p['h']/1000
        self.sx=self.sy=d.get('scale',100)/100;self.ax=self.ay=.5;self.left=self.top=0;self.right=self.bottom=1
        self.rotation=d['rotation'];a=math.radians(self.rotation);self.cos,self.sin=math.cos(a),math.sin(a)
    point=Placement.point
    corners=Placement.corners

class Handles(QObject):
    def __init__(self,e,screen):
        super().__init__(screen);self.e=e;self.screen=screen;self.drag=None;self.guides=();self.sizes={}
        screen.handles=self;screen.setMouseTracking(True);screen.installEventFilter(self)
    # Geometry -------------------------------------------------------------
    def natural(self,p,c):
        """True upright source size. Older projects may have stored the unrotated one."""
        m=p['media'][c['media']];path=m['path']
        if path not in self.sizes:
            self.sizes[path]=(m['width'],m['height']) if m.get('width') and m.get('height') else None
            def measure(path=path,kind=m['kind']):
                from engine.media import Decoder,open_still,shown_size
                if kind=='image':return open_still(path).size
                d=Decoder(path);return shown_size(d.frame(0),d.v)
            def done(size):self.sizes[path]=size;self.screen.update()
            self.e.background(measure,done,quiet=True)
        return self.sizes[path]
    def target(self):
        """Current item, its drawn values and placement, or None."""
        e=self.e;p=e.draft or e.p
        if e.layer_active:
            v=next((v for v in p.get('layers',[]) if v['id']==e.canvas.selected),None)
            if not v or not v['enabled'] or not v['at']<=e.f<v['at']+v['length']:return None
            if v['kind'] in ('Camera','Adjustment'):return None
            from engine.motion import world,shown
            from engine.timing import rate
            ids={n['id']:n for n in p['layers']};d=art.at(v,e.f,rate(p))
            if not shown(v,e.f,ids):return None
            return 'layer',v,d,Box(p,world(v,d.copy(),e.f,rate(p),ids,p['w']/p['h']) if v.get('parent') else d)
        c=next((c for c in p['clips'] if c['id']==e.sel),None)
        if not c or c['track'][0]!='V' or c['track'] in p['mute'] or not c['at']<=e.f<c['at']+c['length']:return None
        size=self.natural(p,c)
        if not size:return None
        d=animated(c,e.f-c['at']);return 'clip',c,d,Placement(p,d,*size)
    def scale(self):return self.screen.shown().width()/self.e.p['w']
    def to_screen(self,q):
        r=self.screen.shown();k=self.scale();return QPointF(r.x()+q[0]*k,r.y()+q[1]*k)
    def to_frame(self,pos):
        r=self.screen.shown();k=self.scale();return (pos.x()-r.x())/k,(pos.y()-r.y())/k
    def points(self,b):
        """Handle positions on screen."""
        q=[self.to_screen(v) for v in b.corners()]
        mid=lambda i,j:(q[i]+q[j])/2
        out={'tl':q[0],'tr':q[1],'br':q[2],'bl':q[3],'top':mid(0,1),'right':mid(1,2),'bottom':mid(2,3),'left':mid(3,0)}
        up=out['top']-mid(2,3);n=math.hypot(up.x(),up.y()) or 1
        spin=out['top']+up*(24/n)
        # Keep the rotation grip reachable when the picture fills the monitor.
        if not QRectF(self.screen.rect()).adjusted(6,6,-6,-6).contains(spin):spin=out['top']-up*(24/n)
        out['rotate']=spin;out['anchor']=self.to_screen((b.px,b.py))
        return out
    def hit(self,pos,mods=Qt.NoModifier):
        t=self.target()
        if not t or not self.screen.frame:return None
        pts=self.points(t[3]);order=(['anchor'] if mods & Qt.ControlModifier and t[0]=='clip' else [])+['rotate','tl','tr','br','bl','top','right','bottom','left']
        for name in order:
            if math.hypot(pts[name].x()-pos.x(),pts[name].y()-pos.y())<9:return name
        poly=QPolygonF([self.to_screen(q) for q in t[3].corners()])
        return 'move' if poly.containsPoint(pos,Qt.OddEvenFill) else None
    def pick(self,pos):
        """Select the topmost item under the pointer."""
        e=self.e;p=e.p;canvas=e.canvas.isVisible()
        for v in reversed(p.get('layers',[])):
            if not v['enabled'] or not v['at']<=e.f<v['at']+v['length']:continue
            d=art.at(v,e.f,p['fps'])
            if not canvas and d['width']>=990 and d['height']>=990:continue # Backgrounds would swallow every click.
            if QPolygonF([self.to_screen(q) for q in Box(p,d).corners()]).containsPoint(pos,Qt.OddEvenFill):
                e.canvas.selected=v['id'];e.canvas.refresh();e.pick_layer();return True
        for t in tracks(p):
            if t[0]!='V' or t in p['mute']:continue
            for c in p['clips']:
                if c['track']!=t or not c['at']<=e.f<c['at']+c['length']:continue
                size=self.natural(p,c)
                if size and QPolygonF([self.to_screen(q) for q in Placement(p,animated(c,e.f-c['at']),*size).corners()]).containsPoint(pos,Qt.OddEvenFill):
                    e.select(c['id']);return True
        return False
    # Interaction ------------------------------------------------------------
    def eventFilter(self,obj,ev):
        kind=ev.type()
        if kind not in (QEvent.MouseButtonPress,QEvent.MouseMove,QEvent.MouseButtonRelease,QEvent.MouseButtonDblClick) or not self.screen.frame or self.e.canvas.mode!='Select':return False
        pos=ev.position()
        if kind==QEvent.MouseButtonPress and ev.button()==Qt.LeftButton:
            self.e.stop();self.e.setFocus()
            zone=self.hit(pos,ev.modifiers())
            if zone is None:
                if not self.pick(pos):self.e.select(None);self.screen.update();return True
                zone='move'
            t=self.target()
            if not t:return True
            locked=t[0]=='clip' and t[1]['track'] in self.e.p.get('locked',[])
            if locked:self.e.notify(f"Track {t[1]['track']} is locked.");return True
            self.drag=dict(zone=zone,start=self.to_frame(pos),press=pos,kind=t[0],item=t[1],values=t[2],box=t[3],moved=False)
            return True
        if kind==QEvent.MouseMove:
            if not self.drag:self.cursor(self.hit(pos,ev.modifiers()));return False
            if not self.drag['moved'] and (pos-self.drag['press']).manhattanLength()<4:return True
            self.drag['moved']=True;self.move(self.to_frame(pos),ev.modifiers());return True
        if kind==QEvent.MouseButtonRelease and self.drag:
            self.drag=None;self.guides=();draft=self.e.draft;self.e.preview(None)
            if draft and draft!=self.e.p:self.e.commit(draft)
            self.screen.update();return True
        return False
    def cancel(self):
        if not self.drag:return False
        self.drag=None;self.guides=();self.e.preview(None);return True
    def cursor(self,zone):
        self.screen.setCursor({'move':Qt.SizeAllCursor,'rotate':Qt.PointingHandCursor,'anchor':Qt.CrossCursor,'tl':Qt.SizeFDiagCursor,'br':Qt.SizeFDiagCursor,'tr':Qt.SizeBDiagCursor,'bl':Qt.SizeBDiagCursor,'left':Qt.SizeHorCursor,'right':Qt.SizeHorCursor,'top':Qt.SizeVerCursor,'bottom':Qt.SizeVerCursor}.get(zone,Qt.ArrowCursor))
    def change(self,q,mods):
        """Property changes for the pointer position."""
        d=self.drag;b=d['box'];v=d['values'];zone=d['zone'];p=self.e.p;q0=d['start'];clip=d['kind']=='clip'
        self.guides=();near=7/self.scale()
        if zone=='move':
            dx,dy=q[0]-q0[0],q[1]-q0[1]
            if mods & Qt.ShiftModifier:dx,dy=(dx,0) if abs(dx)>abs(dy) else (0,dy)
            cs=b.corners();cx=sum(c[0] for c in cs)/4+dx;cy=sum(c[1] for c in cs)/4+dy;guides=[]
            if self.e.snap and not mods & Qt.ControlModifier:
                if abs(cx-p['w']/2)<near:dx+=p['w']/2-cx;guides.append('x')
                if abs(cy-p['h']/2)<near:dy+=p['h']/2-cy;guides.append('y')
            self.guides=tuple(guides)
            if clip:return dict(x=v.get('x',0)+dx,y=v.get('y',0)+dy)
            # Inside a group, undo the group's turn and size.
            a=math.radians(b.rotation-v['rotation']);k=b.sx/max(.01,v.get('scale',100)/100)
            dx,dy=(math.cos(a)*dx+math.sin(a)*dy)/k,(math.cos(a)*dy-math.sin(a)*dx)/k
            return dict(x=v['x']+dx*1000/p['w'],y=v['y']+dy*1000/p['h'])
        rel=lambda n:(n[0]-b.px,n[1]-b.py)
        local=lambda n:(b.cos*rel(n)[0]+b.sin*rel(n)[1],-b.sin*rel(n)[0]+b.cos*rel(n)[1])
        if zone=='rotate':
            turn=math.degrees(math.atan2(*reversed(rel(q)))-math.atan2(*reversed(rel(q0))))
            angle=v['rotation']+(turn+180)%360-180
            if mods & Qt.ShiftModifier:angle=round(angle/15)*15
            elif abs(angle-round(angle/90)*90)<1.5:angle=round(angle/90)*90
            return dict(rotation=angle)
        if zone=='anchor':
            lx,ly=local(q);ax=min(2,max(-1,b.ax+lx/(b.width*b.sx)));ay=min(2,max(-1,b.ay+ly/(b.height*b.sy)));at=b.point(ax,ay)
            return dict(anchor_x=ax*100,anchor_y=ay*100,x=at[0]-p['w']/2-(ax-.5)*b.width,y=at[1]-p['h']/2-(ay-.5)*b.height)
        axis=0 if zone in ('left','right') else 1
        if zone in ('left','right','top','bottom'):
            now,then=local(q)[axis],local(q0)[axis]
            if clip and mods & Qt.AltModifier:
                n=(b.ax+now/(b.width*b.sx) if axis==0 else b.ay+now/(b.height*b.sy))*100
                if zone in ('right','bottom'):n=100-n
                other={'left':'right','right':'left','top':'bottom','bottom':'top'}[zone]
                return {'crop_'+zone:min(99-v.get('crop_'+other,0),max(0,n))}
            if abs(then)<1:return {}
            ratio=max(.01,now/then)
            if clip:
                k='scale_'+'xy'[axis];return {k:min(1000,max(1,v.get(k,100)*ratio)),'uniform':False}
            if d['item']['kind']=='Group':return dict(scale=v.get('scale',100)*ratio)
            k=('width','height')[axis];return {k:v[k]*ratio}
        size=math.hypot(*rel(q0))
        if size<1:return {}
        ratio=max(.01,math.hypot(*rel(q))/size)
        if clip:return dict(scale=min(1000,max(1,v['scale']*ratio)))
        if d['item']['kind']=='Group':return dict(scale=v.get('scale',100)*ratio)
        return dict(width=v['width']*ratio,height=v['height']*ratio)
    def move(self,q,mods):
        d=self.drag;props=self.change(q,mods);item=d['item']
        if not props:return
        if d['kind']=='clip':
            props={k:n if type(n)==bool else neat(round(n,1)) for k,n in props.items()}
            ops=[dict(action='transform',id=item['id'],properties=props,at=self.e.f)]
        else:
            props={k:min(art.ANIMATED[k][1],max(art.ANIMATED[k][0],round(n))) for k,n in props.items()}
            ops=[];fixed={}
            for k,n in props.items():
                if item['keys'].get(k):ops.append(dict(action='layer',mode='key',id=item['id'],property=k,frame=self.e.f,value=n))
                else:fixed[k]=n
            if fixed:ops.append(dict(action='layer',mode='set',id=item['id'],properties=fixed))
        try:self.e.preview(edit(self.e.p,ops))
        except ValueError as exc:self.e.notify(str(exc))
    def paint(self,painter):
        if self.e.play.running or not self.screen.frame:return
        t=self.target()
        if not t:return
        p=painter;p.setRenderHint(QPainter.Antialiasing);r=self.screen.shown()
        p.setPen(QPen(QColor('#ffe08a'),1,Qt.DashLine))
        if 'x' in self.guides:p.drawLine(QPointF(r.center().x(),r.top()),QPointF(r.center().x(),r.bottom()))
        if 'y' in self.guides:p.drawLine(QPointF(r.left(),r.center().y()),QPointF(r.right(),r.center().y()))
        poly=QPolygonF([self.to_screen(q) for q in t[3].corners()]);pts=self.points(t[3])
        for pen in (QPen(QColor(0,0,0,150),3),QPen(QColor('#c79bff'),1.4)):p.setPen(pen);p.setBrush(Qt.NoBrush);p.drawPolygon(poly)
        p.drawLine(pts['top'],pts['rotate'])
        p.setPen(QPen(QColor('#4b2a86'),1));p.setBrush(QColor('#ffffff'))
        for name in ('tl','tr','br','bl'):p.drawRect(QRectF(pts[name].x()-4,pts[name].y()-4,8,8))
        for name in ('top','bottom'):p.drawRoundedRect(QRectF(pts[name].x()-7,pts[name].y()-2.5,14,5),2,2)
        for name in ('left','right'):p.drawRoundedRect(QRectF(pts[name].x()-2.5,pts[name].y()-7,5,14),2,2)
        p.setBrush(QColor('#c79bff'));p.drawEllipse(pts['rotate'],5,5)
        if t[0]=='clip':
            a=pts['anchor'];p.setBrush(Qt.NoBrush)
            for pen in (QPen(QColor(0,0,0,160),3),QPen(QColor('#ffffff'),1.2)):
                p.setPen(pen);p.drawEllipse(a,4,4);p.drawLine(a+QPointF(-8,0),a+QPointF(8,0));p.drawLine(a+QPointF(0,-8),a+QPointF(0,8))
