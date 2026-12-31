"""Draws 2D graphics with vectors, so they are sharp at every size. Everything happens in main memory with Qt."""
import copy,math,threading
from collections import OrderedDict
from functools import lru_cache
import numpy as np
from PIL import Image,ImageFilter
from PySide6.QtCore import Qt,QPointF,QRectF,QRect
from PySide6.QtGui import QImage,QPainter,QPainterPath,QTransform,QColor,QPen,QBrush,QLinearGradient,QRadialGradient,QConicalGradient,QPolygonF
from .flat import FLAT,SCHEMA,SHAPES,canvas
from .flat_shapes import segments,morphed,load_svg,outlines
from .scene_language import ready,value,moves,SceneError,Expr,back

FORM=QImage.Format_RGBA8888_Premultiplied
MODES=dict(zip(('normal','multiply','screen','overlay','add','darken','lighten','soft light','hard light','difference','dodge','burn'),(QPainter.CompositionMode_SourceOver,QPainter.CompositionMode_Multiply,QPainter.CompositionMode_Screen,QPainter.CompositionMode_Overlay,QPainter.CompositionMode_Plus,QPainter.CompositionMode_Darken,QPainter.CompositionMode_Lighten,QPainter.CompositionMode_SoftLight,QPainter.CompositionMode_HardLight,QPainter.CompositionMode_Difference,QPainter.CompositionMode_ColorDodge,QPainter.CompositionMode_ColorBurn)))
quiet=lambda band,t:0.
class View:
    """One graphic at one time: values of formulas and which objects are on."""
    def __init__(self,scene,t,aspect=None,sound=None):self.scene=scene;self.t=float(t);self.env=dict(t=self.t,audio=sound or quiet);self.sound=sound
    def at(self,t):return View(self.scene,t,None,self.sound)
    def get(self,thing,name):
        s=SCHEMA[thing.kind][name];v=thing.props.get(name,s['default'])
        if v is None or type(v) in (int,float,str,bool):return v
        if s['type'] in ('object','drawing','points','text','choice','bool'):return v
        if moves(v):
            with np.errstate(all='ignore'):v=value(v,self.env)
            if type(v) is tuple:v=tuple([0. if not math.isfinite(x) else float(x) for x in v])
            else:v=float(v) if math.isfinite(v) else 0.
            if s['type']=='number':v=min(max(v if type(v) is float else 0.,s['low']),s['high'])
            elif s['type']=='pair':v=v if type(v) is tuple else (v,v);v=tuple([min(max(x,s['low']),s['high']) for x in (v if len(v)==2 else (*v,0)[:2])])
        return v
    def on(self,thing):
        while thing is not None:
            p=thing.props
            if self.t<p.get('start',0) or p.get('stop') is not None and self.t>=p['stop'] or 'visible' in p and self.get(thing,'visible')<.5:return False
            thing=thing.parent
        return True

# Scenes -------------------------------------------------------------------------
_built=OrderedDict();_lock=threading.Lock()
def of_layer(layer,rate,aspect,cancel=None):
    """The worked out graphic of a layer with its files. Raises SceneError."""
    scene=ready(layer['scene'],layer['length']/rate,aspect,rate,cancel,FLAT);files=layer.get('assets') or {};key=(id(scene),repr(sorted((k,v['path']) for k,v in files.items())))
    with _lock:
        got=_built.get(key)
        if got and got[0] is scene:_built.move_to_end(key);return got[1]
    new=copy.copy(scene);new.files={k:v['path'] for k,v in files.items()};new.warnings=list(scene.warnings);prepare(new)
    with _lock:
        _built[key]=(scene,new)
        while len(_built)>24:_built.popitem(last=False)
    return new
def prepare(scene):
    scene.kids={};scene.masks=set()
    for v in scene.things:
        scene.kids.setdefault(v.parent,[]).append(v);m=v.props.get('mask')
        if m is not None:
            for seen,other in ((v,m),(m,v)):
                while seen is not None:
                    if seen is other:raise SceneError('A mask and its object cannot be inside of each other.',v.line)
                    seen=seen.parent
            if m.props.get('mask') is not None:raise SceneError('A mask cannot have a mask of its own.',v.line)
            scene.masks.add(m)
        if v.kind in ('image','svg'):
            n=v.props.get('asset')
            if not n:raise SceneError(f'{v.kind}() needs the name of a file that was added.',v.line)
            path=scene.files.get(n)
            if not path:raise SceneError(f'There is no file named “{n}”. Add it first.'+(' Added: '+', '.join(scene.files) if scene.files else ''),v.line)
            if (path.lower().endswith('.svg'))!=(v.kind=='svg'):raise SceneError(f'“{n}” is '+('an SVG drawing. Use svg().' if v.kind=='image' else 'a picture. Use image().'),v.line)
            try:got=load_svg(path) if v.kind=='svg' else photo(path)
            except FileNotFoundError:scene.warnings.append(f'The file of “{n}” is missing.');continue
            except (OSError,ValueError) as exc:raise SceneError(f'“{n}” cannot be used: {str(exc)[:160]}',v.line) from None
            if v.kind=='svg':scene.warnings+=[f'{n}: {w}' for w in got.warnings if f'{n}: {w}' not in scene.warnings]
        if v.kind=='path' and not v.props.get('d'):raise SceneError('path() needs path data.',v.line)
        if v.kind=='polygon' and not v.props.get('points'):raise SceneError('polygon() needs points.',v.line)
    for rows in scene.kids.values():rows.sort(key=lambda v:v.props.get('z',0))
    scene.W,scene.H=canvas(scene.aspect)
    scene.still=not any(moves(x) for v in [*scene.things,*scene.settings.values()] for x in v.props.values()) and not any(v.props.get('start') or v.props.get('stop') is not None or 'copies' in v.props and v.props['copies'][4].any() for v in scene.things)
@lru_cache(24)
def _photo(path,stamp):
    im=Image.open(path);im.thumbnail((4096,4096));im=im.convert('RGBA');raw=im.tobytes();return QImage(raw,im.width,im.height,im.width*4,QImage.Format_RGBA8888).convertToFormat(FORM)
def photo(path):
    import os
    return _photo(path,os.stat(path).st_mtime_ns)

# Outlines -------------------------------------------------------------------------
@lru_cache(512)
def outline(d):
    p=QPainterPath()
    for s in segments(d):
        if s[0]=='M':p.moveTo(*s[1:])
        elif s[0]=='L':p.lineTo(*s[1:])
        elif s[0]=='C':p.cubicTo(*s[1:])
        else:p.closeSubpath()
    return p
def polyline(points,closed):
    p=QPainterPath();p.addPolygon(QPolygonF([QPointF(*map(float,q)) for q in points]))
    if closed:p.closeSubpath()
    return p
def shape_of(view,v):
    """The outline of a shape around its own origin."""
    g=lambda k:view.get(v,k);p=QPainterPath();kind=v.kind
    if kind=='rect':
        w,h=g('size');r=min(g('radius'),w/2,h/2);box=QRectF(-w/2,-h/2,w,h);p.addRoundedRect(box,r,r) if r>0 else p.addRect(box)
    elif kind=='circle':r=g('radius');p.addEllipse(QPointF(0,0),r,r)
    elif kind=='ellipse':w,h=g('size');p.addEllipse(QPointF(0,0),w/2,h/2)
    elif kind=='line':p.moveTo(*g('a'));p.lineTo(*g('b'))
    elif kind=='polygon':
        pts=g('points')
        if g('smooth') and len(pts)>2:
            from .scene_language import smoothpath
            pts=smoothpath(pts,g('closed'))(np.linspace(0,1,min(4000,len(pts)*16)))
        p=polyline(pts,g('closed'))
    elif kind=='star':
        n=int(g('points'));r=g('radius');k=g('inner');pts=[(rr*math.sin(a),-rr*math.cos(a)) for i in range(2*n if k<1 else n) for a,rr in ((i*math.pi/n if k<1 else i*math.tau/n,r*k if k<1 and i%2 else r),)];o=g('round')
        if o:
            m=len(pts);mid=lambda a,b,t:(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)
            for i in range(m):
                a,b,c=pts[i-1],pts[i],pts[(i+1)%m];s,e=mid(b,a,o/2),mid(b,c,o/2);(p.lineTo if i else p.moveTo)(*s);p.quadTo(*b,*e)
            p.closeSubpath()
        else:p=polyline(pts,True)
    elif kind=='arc':
        R=g('radius');t=min(g('thickness'),R);r=R-t;a,b=g('begin'),g('end');span=max(-360,min(360,b-a))
        if abs(span)>=359.999:
            p.addEllipse(QPointF(0,0),R,R)
            if r>0:p.addEllipse(QPointF(0,0),r,r)
        elif span:
            big=QRectF(-R,-R,2*R,2*R);small=QRectF(-r,-r,2*r,2*r);p.arcMoveTo(big,90-a);p.arcTo(big,90-a,-span);p.arcTo(small,90-a-span,span) if r>0 else p.lineTo(0,0);p.closeSubpath()
    elif kind=='path':
        d,to,k=v.props['d'],v.props.get('to'),g('morph')
        if to and k>0:
            if k>=1:p=QPainterPath(outline(to))
            else:
                for pts,shut in morphed(d,to,k):p.addPath(polyline(pts,shut))
        else:p=QPainterPath(outline(d))
        p.setFillRule(Qt.OddEvenFill if g('rule')=='evenodd' else Qt.WindingFill)
    return p
def trimmed(p,a,b,shift):
    """The part of every line of an outline between two shares of its length."""
    out=QPainterPath();a,b=max(0,min(a,b)),min(1,max(a,b))
    if b-a<=1e-6:return out
    if b-a>=1-1e-6:return p
    a+=shift;b+=shift;n=math.floor(a);a-=n;b-=n;big=QTransform.fromScale(8,8)
    for poly in p.toSubpathPolygons(big):
        q=np.array([(v.x()/8,v.y()/8) for v in poly]);
        if len(q)<2:continue
        s=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(q,axis=0).T))]);L=s[-1]
        if L<=0:continue
        for u,w in ((a,min(b,1)),(0,b-1)) if b>1 else ((a,b),):
            u*=L;w*=L
            if w-u<=1e-9:continue
            mid=q[(s>u)&(s<w)];end=lambda x:(np.interp(x,s,q[:,0]),np.interp(x,s,q[:,1]));out.addPath(polyline([end(u),*mid,end(w)],False))
    return out

# Letters ----------------------------------------------------------------------------
@lru_cache(256)
def glyphs(text,font,weight,italic,tracking):
    """Lines of (outline, left, right, number of the letter) for a font size of 100 points, and the width of each line."""
    from PySide6.QtGui import QFont,QTextLayout,QGuiApplication,QTextOption
    from .fonts import qt
    if QGuiApplication.instance() is None:raise SceneError('Text needs the running application.')
    f=qt(font,100) or QFont(font);f.setPixelSize(100);f.setHintingPreference(QFont.PreferNoHinting);f.setLetterSpacing(QFont.AbsoluteSpacing,tracking*100);f.setItalic(bool(italic))
    if f.weight()!=weight:f.setWeight(QFont.Weight(int(round(weight/100)*100)))
    out=[]
    for row in text.split('\n'):
        got=[]
        if row.strip():
            lay=QTextLayout(row,f);o=QTextOption();o.setUseDesignMetrics(True);lay.setTextOption(o);lay.beginLayout();line=lay.createLine();line.setLineWidth(1e7);lay.endLayout();top=line.ascent()
            for run in lay.glyphRuns(-1,-1,QTextLayout.RetrieveAll):
                raw=run.rawFont();at=run.positions();index=run.stringIndexes()
                for k,(g,q) in enumerate(zip(run.glyphIndexes(),at)):
                    p=raw.pathForGlyph(g);i=index[k] if k<len(index) else k;x=q.x();w=raw.advancesForGlyphIndexes([g])[0].x() if g else 0;p.translate(x,q.y()-top);got.append((p,x,x+w,i))
            wide=line.naturalTextWidth()-(tracking*100 if len(row)>1 else 0)
        else:wide=0.
        got.sort(key=lambda v:v[3]);out.append((got,wide,row))
    return out
def wrapped(text,limit,size,*look):
    """Break lines at spaces so that they fit."""
    if not limit:return text
    out=[]
    for row in text.split('\n'):
        now=''
        for w in row.split(' '):
            new=(now+' '+w) if now else w
            if now and glyphs(new,*look)[0][1]*size/100>limit:out.append(now);now=w
            else:now=new
        out.append(now)
    return '\n'.join(out)
def number_text(view,v):
    x=view.get(v,'value');n=int(view.get(v,'digits'));s=f'{abs(x):,.{n}f}';s=s.replace(',','\0').replace('.',',' if view.get(v,'separator')=='.' else '.').replace('\0',view.get(v,'separator'));return ('−' if x<0 and float(f'{abs(x):.{n}f}') else '')+view.get(v,'prefix')+s+view.get(v,'suffix')
def letters_of(view,v):
    """Pieces of a text: (outline, opacity). Line boxes are kept for lift."""
    g=lambda k:view.get(v,k);size=g('size');look=(g('font'),g('weight'),g('italic'),round(g('tracking'),4));text=number_text(view,v) if v.kind=='counter' else wrapped(g('text'),g('width'),size,*look)
    lines=glyphs(text,*look);k=size/100;gap=100*(g('line_height') if v.kind=='text' else 1.2);align=g('align');n=len(lines);first=0. if g('base') else -gap*(n-1)/2+35.;items=[]
    along=v.props.get('along') if v.kind=='text' else None;word=0
    for j,(row,wide,raw) in enumerate(lines):
        x0=-wide/2 if align=='center' else -wide if align=='right' else 0.;y=first+j*gap;word+=1
        for p,a,b,i in row:
            if i and raw[i-1:i]==' ' :word+=1
            items.append([p,x0,y,a,b,dict(letter=len(items),word=word,line=j,all=0)[g('by')],j])
    if along:
        track=outlines(along,600);line=np.concatenate([t[0] for t in track]) if track else np.zeros((2,2));s=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(line,axis=0).T))]);wide=lines[0][1]*k;start=dict(left=0,center=(s[-1]-wide)/2,right=s[-1]-wide)[align]+g('shift')*s[-1]
    r=g('reveal');units=sorted({i[5] for i in items});count=len(units);order={u:i for i,u in enumerate(units)};o=g('order')
    if o=='backward':order={u:count-1-i for u,i in order.items()}
    elif o=='center':order={u:abs(i-(count-1)/2)*2*(count-1)/max(1,count) for u,i in order.items()}
    elif o=='random':order=dict(zip(units,np.random.default_rng(count).permutation(count).tolist()))
    step=1-g('overlap');style=g('style');whole=1+(count-1)*step;out=[]
    for p,x0,y,a,b,u,j in items:
        q=1. if r>=1 else min(1.,max(0.,r*whole-order[u]*step));
        if q<=0:continue
        M=QTransform();mid=x0+(a+b)/2;alpha=1.;clip=None;e=1-(1-q)**3
        if q<1:
            alpha=min(1,q*1.6)
            if style=='rise':M.translate(0,(1-e)*55*k)
            elif style=='drop':M.translate(0,-(1-e)*55*k)
            elif style=='slide':M.translate((1-e)*70*k,0)
            elif style=='pop':s=max(.001,float(back(q)));M.translate(mid*k,(y-35)*k);M.scale(s,s);M.translate(-mid*k,-(y-35)*k)
            elif style=='turn':M.translate(mid*k,y*k);M.rotate((1-e)*-70);M.translate(-mid*k,-y*k)
            elif style=='type':alpha=1.
            elif style=='lift':alpha=1.;M.translate(0,(1-e)*120*k);clip=(y-95)*k,(y+28)*k
        if along:
            # Each letter stands on the line at its own middle and turns with it.
            c=start+(a+b)/2*k
            if not 0<=c<=s[-1]:continue
            spot=lambda n:(float(np.interp(n,s,line[:,0])),float(np.interp(n,s,line[:,1])));px,py=spot(c);u0,u1=spot(max(0,c-size*.1)),spot(min(s[-1],c+size*.1));N=QTransform();N.translate(px,py);N.rotate(math.degrees(math.atan2(u1[1]-u0[1],u1[0]-u0[0])));N.scale(k,k);N.translate(-(a+b)/2,0);out.append((N.map(p),alpha));continue
        M2=QTransform.fromScale(k,k)*QTransform.fromTranslate(x0*k,y*k)*M;new=M2.map(p)
        if clip:
            box=QPainterPath();box.addRect(QRectF(-1e6,clip[0],2e6,clip[1]-clip[0]));new=new.intersected(box)
        out.append((new,alpha))
    return out,(min((-l[1]/2 if align=='center' else -l[1] if align=='right' else 0) for l in lines)*k,(first-78)*k,max(l[1] for l in lines)*k,((n-1)*gap+100)*k)

# Painting ------------------------------------------------------------------------------
def ink(c,a=1.):return QColor.fromRgbF(*[min(1.,max(0.,float(x))) for x in c],min(1.,max(0.,a)))
def shaded(kind,a,b,box,angle):
    """A brush with two colors over a box."""
    c=box.center();w,h=box.width(),box.height()
    if kind=='radial':g=QRadialGradient(c,max(.01,math.hypot(w,h)/2))
    elif kind=='conic':g=QConicalGradient(c,-angle)
    else:
        r=math.radians(angle);x,y=math.cos(r),math.sin(r);n=(abs(w*x)+abs(h*y))/2;g=QLinearGradient(c.x()-x*n,c.y()-y*n,c.x()+x*n,c.y()+y*n)
    g.setColorAt(0,a);g.setColorAt(1,b);g.setInterpolationMode(QLinearGradient.ComponentInterpolation if a.alpha()==b.alpha() else QLinearGradient.ColorInterpolation)
    if kind=='conic':g.setColorAt(.5,b);g.setColorAt(1,a)
    return QBrush(g)
class Picture:
    """Draws one moment of a graphic. k is the number of pixels for one point."""
    def __init__(self,scene,view,w,h):self.scene=scene;self.root=view;self.w,self.h=w,h;self.k=w/scene.W;self.base=QTransform.fromScale(w/scene.W,h/scene.H)
    def place(self,view,v,box=None):
        g=lambda n:view.get(v,n);x,y=g('position');M=QTransform();M.translate(x,y);pivot=g('pivot');turn,(sx,sy),skew=g('rotation'),g('scale'),g('skew')
        if turn or sx!=1 or sy!=1 or skew:
            if pivot is None:pivot=(box.center().x(),box.center().y()) if box is not None and v.kind in ('path','polygon','line') else (0,0)
            M.translate(*pivot);M.rotate(turn)
            if skew:M.shear(math.tan(math.radians(skew)),0)
            M.scale(sx,sy);M.translate(-pivot[0],-pivot[1])
        return M
    def children(self,p,view,parent):
        for v in self.scene.kids.get(parent,()):
            if v not in self.scene.masks:self.thing(p,view,v)
    def thing(self,p,view,v):
        copies=v.props.get('copies')
        if not copies:return self.one(p,view,v)
        pts,size,turn,colors,delay=copies
        for i in range(len(pts)):
            p.save();p.translate(*map(float,pts[i]));p.rotate(float(turn[i]));p.scale(float(size[i]),float(size[i]));self.one(p,view.at(view.t-float(delay[i])) if delay[i] else view,v,colors[i] if colors else None);p.restore()
    def one(self,p,view,v,tint=None,plain=False):
        """One object. With an effect it is first drawn on a sheet of its own."""
        if not view.on(v):return
        g=lambda n:view.get(v,n);alpha=g('opacity');blend='normal' if plain else g('blend')
        if alpha<=0:return
        blur=g('blur');shadow=g('shadow');glow=g('glow');mask=None if plain else v.props.get('mask');group=v.kind=='group'
        draw=self.draw_group if group else self.draw_picture if v.kind in ('image','svg') else self.draw_shape
        if not (blur>.05 or shadow is not None or glow>0 or mask is not None or group and (alpha<1 or blend!='normal')):
            p.save();p.setOpacity(p.opacity()*alpha);p.setCompositionMode(MODES[blend]);draw(p,view,v,tint);p.restore();return
        # The object is painted on a sheet that is only as large as its part of the picture.
        world=p.worldTransform();scale=self.k;far=max(blur*2.6,g('shadow_blur')*2.6+max(map(abs,g('shadow_offset'))) if shadow is not None else 0,g('glow_size')*2.6 if glow>0 else 0)*scale+4
        box=self.bounds(view,v);r=world.mapRect(self.place(view,v,box).mapRect(box)).adjusted(-far,-far,far,far).intersected(QRectF(-far,-far,p.device().width()+2*far,p.device().height()+2*far))
        if r.isEmpty():return
        x,y=math.floor(r.x()),math.floor(r.y());w,h=min(8000,math.ceil(r.width())+1),min(8000,math.ceil(r.height())+1);shift=QTransform.fromTranslate(-x,-y);sheet=self.sheet(w,h);q=self.pen(sheet);q.setWorldTransform(world*shift);home=getattr(p,'sheet',None);q.sheet=home*shift if home is not None else shift;draw(q,view,v,tint);q.end()
        if blur<=.05 and mask is None and shadow is None and glow<=0:p.save();p.resetTransform();p.setOpacity(p.opacity()*alpha);p.setCompositionMode(MODES[blend]);p.drawImage(QPointF(x,y),sheet);p.restore();return
        im=self.lift(sheet)
        if blur>.05:im=soft(im,blur*scale)
        if mask is not None:
            other=self.sheet(w,h);q=self.pen(other);q.setWorldTransform(self.home(p)*shift);q.sheet=home*shift if home is not None else shift;self.into(q,view,mask);self.one(q,view,mask,plain=True);q.end();m=np.asarray(self.lift(other),np.uint16);mode=g('mask_mode');m=m[...,3] if mode!='luma' else (m[...,0]*77+m[...,1]*150+m[...,2]*29)>>8
            if mode=='inverted':m=255-m
            im=Image.fromarray((np.asarray(im,np.uint16)*m[...,None]//255).astype('u1'),'RGBA')
        layers=[]
        if shadow is not None:dx,dy=g('shadow_offset');layers.append((*tinted(im,g('shadow_blur')*scale,shadow,g('shadow_opacity')),dx*scale,dy*scale,'normal'))
        if glow>0:layers+=[(*q,0,0,'add') for q in shining(im,g('glow_size')*scale,glow)]
        p.save();p.resetTransform();p.setOpacity(p.opacity()*alpha)
        for pic,k,dx,dy,mode in layers:p.setCompositionMode(MODES[mode if blend=='normal' else blend]);p.drawImage(QRectF(x+dx,y+dy,pic.width()*k,pic.height()*k),pic)
        p.setCompositionMode(MODES[blend]);p.drawImage(QPointF(x,y),self.drop(im));p.restore()
    def home(self,p):
        """Where the whole graphic lies on the sheet that is painted now."""
        return self.base*p.sheet if getattr(p,'sheet',None) is not None else self.base
    def bounds(self,view,v):
        """The box around an object in its own points, before it is moved."""
        kind=v.kind
        if kind in ('text','counter'):
            r=QRectF(*letters_of(view,v)[1]);m=view.get(v,'size')*.35
            if view.get(v,'reveal')<1:m=view.get(v,'size')*1.4
            if v.props.get('along'):r=outline(v.props['along']).boundingRect();m=view.get(v,'size')*1.3
            r=r.adjusted(-m,-m,m,m)
        elif kind=='group':
            r=QRectF()
            for c in self.scene.kids.get(v,()):
                if c in self.scene.masks or not view.on(c):continue
                b=self.bounds(view,c);b=self.place(view,c,b).mapRect(b);many=c.props.get('copies')
                if many:
                    q=many[0];z=float(abs(many[1]).max());far=max(abs(b.left()),abs(b.right()),abs(b.top()),abs(b.bottom()))*z*1.5;b=QRectF(q[:,0].min()-far,q[:,1].min()-far,np.ptp(q[:,0])+2*far,np.ptp(q[:,1])+2*far)
                e=view.get(c,'blur')*2.6+(view.get(c,'shadow_blur')*2.6+max(map(abs,view.get(c,'shadow_offset'))) if view.get(c,'shadow') is not None else 0)+(view.get(c,'glow_size')*2.6 if view.get(c,'glow')>0 else 0);r=r.united(b.adjusted(-e,-e,e,e))
        elif kind=='svg':
            try:s=load_svg(self.scene.files[v.props['asset']]);w=view.get(v,'width') or s.width;r=QRectF(-w/2,-w*s.height/s.width/2,w,w*s.height/s.width)
            except (OSError,ValueError,KeyError):r=QRectF(-50,-50,100,100)
        elif kind=='image':
            size=view.get(v,'size')
            if not size:
                try:q=photo(self.scene.files[v.props['asset']]);size=(q.width(),q.height())
                except (OSError,KeyError):size=(100,100)
            r=QRectF(-size[0]/2,-size[1]/2,*size)
        else:r=shape_of(view,v).boundingRect()
        if kind in SHAPES and (view.get(v,'stroke') is not None or kind=='line'):m=view.get(v,'stroke_width')*(1 if view.get(v,'join')!='miter' else 2);r=r.adjusted(-m,-m,m,m)
        return r
    def into(self,p,view,v):
        """Move into the groups around an object."""
        up=[];n=v.parent
        while n is not None:up.append(n);n=n.parent
        for n in reversed(up):p.setWorldTransform(self.place(view,n),True)
    def sheet(self,w,h):im=QImage(max(1,w),max(1,h),FORM);im.fill(0);return im
    def pen(self,im):p=QPainter(im);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform);p.setPen(Qt.NoPen);return p
    def lift(self,im):return Image.frombuffer('RGBA',(im.width(),im.height()),bytes(im.constBits()),'raw','RGBA',im.bytesPerLine(),1)
    def drop(self,im):raw=im.tobytes();q=QImage(raw,im.width,im.height,im.width*4,FORM);q.raw=raw;return q
    def draw_group(self,p,view,v,tint):
        p.save();p.setWorldTransform(self.place(view,v),True);clip=v.props.get('clip')
        if clip:p.setClipPath(outline(clip),Qt.IntersectClip)
        self.children(p,view,v);p.restore()
    def draw_shape(self,p,view,v,tint=None):
        g=lambda n:view.get(v,n);letters=v.kind in ('text','counter')
        if letters:parts,box=letters_of(view,v);box=QRectF(*box)
        else:outline_=shape_of(view,v);parts=[(outline_,1.)];box=outline_.boundingRect()
        p.save();p.setWorldTransform(self.place(view,v,box),True);fill=tint if tint is not None else g('fill');stroke=g('stroke')
        if fill is None and stroke is None:
            if v.kind=='line':stroke=(1,1,1)
            else:fill=(1,1,1)
        if v.kind=='line':stroke=stroke if stroke is not None else fill;fill=None
        if fill is not None:
            a=ink(fill,g('fill_opacity'));kind=g('gradient');second=g('fill2')
            if second is not None and kind=='none':kind='linear'
            brush=shaded(kind,a,ink(second,g('fill_opacity')),box,g('angle')) if kind!='none' and second is not None else QBrush(a)
            now=p.opacity()
            if letters and all(o==1 for _,o in parts):
                whole=QPainterPath();whole.setFillRule(Qt.WindingFill);[whole.addPath(x) for x,_ in parts];p.fillPath(whole,brush)
            else:
                for x,o in parts:p.setOpacity(now*o);p.fillPath(x,brush)
                p.setOpacity(now)
        width=g('stroke_width')
        if stroke is not None and width>0:
            pen=QPen(QBrush(ink(stroke,g('stroke_opacity'))),width,Qt.SolidLine,dict(round=Qt.RoundCap,butt=Qt.FlatCap,square=Qt.SquareCap)[g('cap')],dict(round=Qt.RoundJoin,miter=Qt.SvgMiterJoin,bevel=Qt.BevelJoin)[g('join')]);dash=g('dash')
            if dash is not None and dash[1]>0:pen.setDashPattern([max(.001,dash[0]/width),dash[1]/width]);pen.setDashOffset(g('dash_offset')/width)
            a,b,c=g('trim_start'),g('trim_end'),g('trim_shift');now=p.opacity()
            for x,o in parts:
                x=trimmed(x,a,b,c) if a>0 or b<1 else x
                if not x.isEmpty():p.setOpacity(now*o);p.strokePath(x,pen)
        p.restore()
    def draw_picture(self,p,view,v,tint=None):
        g=lambda n:view.get(v,n);path=self.scene.files.get(v.props['asset'])
        try:got=load_svg(path) if v.kind=='svg' else photo(path)
        except (OSError,ValueError):return
        p.save();p.setWorldTransform(self.place(view,v),True)
        if v.kind=='svg':
            k=(g('width') or got.width)/got.width;p.scale(k,k);p.translate(-got.width/2,-got.height/2);now=p.opacity()
            for s in got.shapes:
                p.setOpacity(now*s['opacity'])
                if 'text' in s:
                    row,wide,_=glyphs(s['text'],s['font'] or 'Segoe UI',700 if s['bold'] else 400,False,0)[0];q=s['size']/100;x=s['x']-dict(start=0,middle=.5,end=1).get(s['anchor'],0)*wide*q;shape=QPainterPath();[shape.addPath(i[0]) for i in row];shape=(QTransform.fromScale(q,q)*QTransform.fromTranslate(x,s['y'])).map(shape)
                else:shape=QPainterPath(outline(s['d']));shape.setFillRule(Qt.OddEvenFill if s['rule']=='evenodd' else Qt.WindingFill)
                if s['fill']:
                    c=QColor(s['fill']);c.setAlphaF(s['fill_opacity']);m=s.get('gradient');last=QColor(m['last']) if m else c;last.setAlphaF(s['fill_opacity']);p.fillPath(shape,shaded(m['kind'],c,last,shape.boundingRect(),m['angle']) if m else QBrush(c))
                if s['stroke'] and s['stroke_width']>0:
                    pen=QPen(QColor(s['stroke']),s['stroke_width'],Qt.SolidLine,dict(round=Qt.RoundCap,square=Qt.SquareCap).get(s['cap'],Qt.FlatCap),dict(round=Qt.RoundJoin,bevel=Qt.BevelJoin).get(s['join'],Qt.SvgMiterJoin))
                    if s['dash'] and sum(s['dash']):pen.setDashPattern([max(.001,x/s['stroke_width']) for x in s['dash']])
                    p.strokePath(shape,pen)
        else:
            w,h=g('size') or (got.width(),got.height());fit=g('fit');box=QRectF(-w/2,-h/2,w,h);src=QRectF(0,0,got.width(),got.height());r=g('radius')
            if fit=='contain':k=min(w/src.width(),h/src.height());box=QRectF(-src.width()*k/2,-src.height()*k/2,src.width()*k,src.height()*k)
            elif fit=='cover':k=max(w/src.width(),h/src.height());sw,sh=w/k,h/k;src=QRectF((src.width()-sw)/2,(src.height()-sh)/2,sw,sh)
            small=p.worldTransform().mapRect(box).width()/max(1,src.width())
            if small<.6:
                n=max(1,round(got.width()*small));key=got.cacheKey(),n;got2=reduced(key,got,n);k=got2.width()/got.width();src=QRectF(src.x()*k,src.y()*k,src.width()*k,src.height()*k);got=got2
            if r>0:c=QPainterPath();c.addRoundedRect(box,r,r);brush=QBrush(got);M=QTransform();M.translate(box.x(),box.y());M.scale(box.width()/src.width(),box.height()/src.height());M.translate(-src.x(),-src.y());brush.setTransform(M);p.fillPath(c,brush)
            else:p.drawImage(box,got,src)
        p.restore()
    def draw(self):
        im=self.sheet(self.w,self.h);p=self.pen(im);b=self.scene.settings.get('background');view=self.root
        if b is not None:
            g=lambda n:view.get(b,n);box=QRectF(0,0,self.w,self.h);a=ink(g('color'),g('opacity'));second=g('color2');p.fillRect(box,shaded(g('gradient'),a,ink(second,g('opacity')),box,g('angle')) if second is not None else QBrush(a))
        p.setWorldTransform(self.base);self.children(p,view,None);p.end();return im
_small=OrderedDict()
def reduced(key,im,n):
    """A smaller picture for a small place, so that details do not flicker."""
    n=max(8,2**math.ceil(math.log2(n)));key=key[0],n
    if n>=im.width():return im
    if key not in _small:
        _small[key]=im.scaledToWidth(n,Qt.SmoothTransformation)
        while len(_small)>24:_small.popitem(last=False)
    return _small[key]
def soft(im,r):
    """A wide blur works on a smaller picture. The eye cannot see the difference."""
    k=1
    while r/k>8 and min(im.size)//(k*2)>=8:k*=2
    if k==1:return im.filter(ImageFilter.GaussianBlur(r))
    w,h=im.size;small=im.resize((max(1,round(w/k)),max(1,round(h/k))),Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(r/k));return small.resize((w,h),Image.Resampling.BICUBIC)
def spread(im,r):
    """A wide blur on a smaller picture, in floating point: values and how much smaller it is."""
    k=1
    while r/k>5 and min(im.size)//(k*2)>=6:k*=2
    a=np.asarray(im.reduce(k) if k>1 else im,np.float32);a=a[...,None] if a.ndim==2 else a;r=max(.3,r/k);n=max(1,math.ceil(r*2.6));q=np.exp(-np.arange(-n,n+1)**2/(2*r*r)).astype(np.float32);q/=q.sum()
    for axis in (0,1):
        pad=[(0,0)]*3;pad[axis]=(n,n);wide=np.pad(a,pad);out=np.zeros_like(a);m=a.shape[axis]
        for i,c in enumerate(q):out+=c*(wide[i:i+m] if axis==0 else wide[:,i:i+m])
        a=out
    return a,k
def fine(a):
    """16 bits for each color, so that faint light keeps its slope instead of ending in a visible edge."""
    a=np.clip(a*257,0,65535);a[...,3]=np.maximum(a[...,3],a[...,:3].max(-1));a=np.ascontiguousarray(a.astype(np.uint16));h,w=a.shape[:2];raw=a.tobytes();q=QImage(raw,w,h,w*8,QImage.Format_RGBA64_Premultiplied);q.raw=raw;return q
def tinted(im,r,color,strength):a,k=spread(im.getchannel('A'),r);a=a*strength;return fine(np.concatenate([a*float(c) for c in color]+[a],-1)),k
def shining(im,r,power):
    # A tight and a wide part together look like real light.
    a,k=spread(im,r);b,j=spread(im,r*.35)
    return [(fine(a*.75*power),k),(fine(b*.45*power),j)]
_still=OrderedDict()
def picture(scene,t,w,h,sound=None):
    """The graphic at a time as an RGBA picture."""
    w,h=max(1,int(w)),max(1,int(h));blur=scene.settings.get('motion_blur')
    if scene.still:
        key=(id(scene),w,h);got=_still.get(key)
        if got and got[0] is scene:return got[1].copy()
    if blur is None or scene.still:im=Picture(scene,View(scene,t,None,sound),w,h).draw().convertToFormat(QImage.Format_RGBA8888);out=Image.frombuffer('RGBA',(w,h),bytes(im.constBits()),'raw','RGBA',im.bytesPerLine(),1)
    else:
        n=int(blur.props.get('samples',6));span=blur.props.get('angle',180)/360/scene.fps;total=np.zeros((h,w,4),np.float32)
        for i in range(n):q=Picture(scene,View(scene,max(0,t+((i+.5)/n-.5)*span),None,sound),w,h).draw();total+=np.frombuffer(q.constBits(),np.uint8).reshape(h,q.bytesPerLine()//4,4)[:,:w]
        total/=n;a=total[...,3:];total[...,:3]=np.where(a>0,total[...,:3]*255/np.maximum(a,1e-3),0);out=Image.fromarray(np.clip(total+.5,0,255).astype('u1'),'RGBA')
    if scene.still:
        _still[key]=(scene,out.copy())
        while len(_still)>6:_still.popitem(last=False)
    return out
def layer_picture(layer,d,w,h,fps):
    """A 2D Graphic layer at its evaluated time. With stages, its revisions follow each other with a short blend."""
    from .scenes3d import current
    from .scene_gl import sound_of
    out=None;t=max(0.,d['time'])
    for v,k in current(layer,t):new=picture(of_layer(v,fps,round(w/h,3)),t,w,h,sound_of(v));out=new if out is None else Image.blend(out,new,k)
    return out
def boxes(scene,t,sound=None):
    """Where each object is, for the editor: {name: (corners in points, middle)}. Objects that are off are left out."""
    view=View(scene,t,None,sound);pic=Picture(scene,view,round(scene.W),round(scene.H));out={}
    for v in scene.things:
        if not view.on(v):continue
        r=pic.bounds(view,v);M=pic.place(view,v,r);up=v.parent
        while up is not None:M=M*pic.place(view,up);up=up.parent
        out[v.name]=([(q.x(),q.y()) for q in (M.map(x) for x in (r.topLeft(),r.topRight(),r.bottomRight(),r.bottomLeft()))],(lambda q:(q.x(),q.y()))(M.map(r.center())),M)
    return out
