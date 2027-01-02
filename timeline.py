"""Timeline view. Drags build a real validated draft, so what moves on screen is what gets committed."""
import json,math
import numpy as np
from copy import deepcopy
from pathlib import Path
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *
from engine.project import edit,end,tracks,paired,uid,LABELS,KEYABLE,LIMITS
from engine.timing import source,rate
from engine import motion,transform
from engine.tools import free_start,overlaps,snap_edges,snap_offset
from icons import icon,tool
from engine import volume
from volume_ui import VolumeLine

MEDIA_MIME='application/x-hoshiframe-media'
EFFECT_MIME='application/x-hoshiframe-effect'
RANGE_MIME='application/x-hoshiframe-range'
ASSET_MIME='application/x-hoshiframe-asset'
HEAD=152      # Track header width
RULER=30
LANE=20       # One canvas or synth row
KEYS=20       # One keyframe lane below an opened track
TALLEST=240
COLORS=dict(red='#a34552',orange='#a8643a',yellow='#8d7a2e',green='#3f7f4b',teal='#24797b',blue='#345f9e',pink='#96497f',gray='#565a6c')

def tc(f,fps):
    s,fr=divmod(int(f),fps)
    return f"{s//3600:02}:{s//60%60:02}:{s%60:02}:{fr:02}"

def room(p,items,at):
    """First frame at or after `at` where every (track, offset, length) fits."""
    at=max(0,at)
    busy={}
    for c in p['clips']:busy.setdefault(c['track'],[]).append((c['at'],c['at']+c['length']))
    while True:
        hits=[b-off for t,off,n in items for a,b in busy.get(t,[]) if a<at+off+n and b>at+off]
        if not hits:return at
        at=max(hits)

def landing(p,media,track,at,length=None,part=None):
    """Track pair and start for dropped media, or None when it cannot go there."""
    m=p['media'][media];ids=tracks(p);n=length or m['frames']
    if part=='audio' and not m['audio'] or part=='video' and m['kind']=='audio':return None
    if part=='audio' and track not in ids:track='A1'
    if part=='audio' and track[0]=='V':track='A'+track[1:] if 'A'+track[1:] in ids else 'A1'
    if part!='video' and m['kind']=='video' and m['audio'] and track in ids and track[0]=='A':
        locked=p.get('locked',[])
        if part=='audio':return None if track in locked else (track,None,room(p,[(track,0,n)],at))
        # The place chooses the sound track. The picture always comes along, on the matching track or the first free one.
        above=[t for t in ids if t[0]=='V' and t not in locked];same='V'+track[1:]
        if track in locked or not above:return None
        order=[same]*(same in above)+sorted((t for t in above if t!=same),key=lambda t:int(t[1:]));free=[t for t in order if room(p,[(t,0,n),(track,0,n)],at)==at];up=(free or order)[0]
        return up,track,room(p,[(up,0,n),(track,0,n)],at)
    kind='A' if m['kind']=='audio' else 'V'
    if track not in ids or track[0]!=kind:track=kind+track[1:] if kind+track[1:] in ids else kind+'1'
    items=[(track,0,n)];sound=None
    if m['kind']=='video' and m['audio'] and part!='video':
        sound='A'+track[1:] if 'A'+track[1:] in ids else 'A1'
        items.append((sound,0,n))
    if {t for t,_,_ in items}&set(p.get('locked',[])):return None
    return track,sound,room(p,items,at)

class Timeline(VolumeLine,QWidget):
    field=None # Inline title editor.
    def __init__(self,app):
        super().__init__()
        self.app=app
        from strips import Strips
        self.strips=Strips(self);self.decibels=app.settings.value('wave_db',True,type=bool)
        self.setAcceptDrops(True);self.setMouseTracking(True)
        self.setMinimumSize(200,72);self.setup_volume()
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.setAccessibleName('Timeline')
        self.zoom=50.;self.row=46;self.heights={};self.open=set();self.points=[];self.edge=None
        self.drag=None;self.draft=None;self.hint='';self.marquee=None;self.guide=None;self.target=None;self.incoming=[];self.knife=None
        self.rects={};self.assets=[];self.origin=RULER
        self.buffer=None;self.dirty=True
        self.bar=Overview(self);self.bar.valueChanged.connect(self.update)
        self.vbar=QScrollBar(Qt.Vertical);self.vbar.valueChanged.connect(self.update)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,1000)
        self.slider.setToolTip('Timeline zoom (Ctrl+wheel)');self.slider.setAccessibleName('Timeline zoom')
        self.slider.valueChanged.connect(self.slide)
        self.tall=QSlider(Qt.Horizontal);self.tall.setRange(28,TALLEST);self.tall.setToolTip('Height of all tracks (Alt+wheel, Alt+Up, Alt+Down)');self.tall.setAccessibleName('Track height');self.tall.valueChanged.connect(self.set_height)
    # Coordinates -------------------------------------------------------
    @property
    def project(self):return self.draft or self.app.p
    def fps(self):return self.app.p['fps']
    def draft_active(self):return self.draft is not None and self.draft is not self.app.p
    def view(self):return max(1,self.width()-HEAD-2)
    def x(self,f):return HEAD+round(f*self.zoom/self.fps())-self.bar.value()
    def frame(self,x):return max(0,round((x-HEAD+self.bar.value())*self.fps()/self.zoom))
    def height_of(self,t):return max(28,min(TALLEST,self.heights.get(t,self.row)))
    def rows(self):
        """Visible top and height of each track."""
        y=self.origin-self.vbar.value();out={}
        for t in tracks(self.app.p):
            out[t]=(y,self.height_of(t));y+=self.height_of(t)+KEYS*len(self.keyed(t))
        return out
    def keyed(self,t):
        """Properties with keyframe lanes under a track. An opened track without keys has one empty lane."""
        if t not in self.open:return []
        used={k for c in self.app.p['clips'] if c['track']==t for k,v in c.get('keys',{}).items() if v}
        return [k for k in KEYABLE if k in used] or ['']
    def show_keys(self,t=None):
        """Open or close keyframe lanes of one track, or of all tracks."""
        every=set(tracks(self.app.p));self.open=self.open^{t} if t else set() if self.open&every else every;self.sync()
    def track_at(self,y,kind=None):
        rows=[(t,a,h+KEYS*len(self.keyed(t))) for t,(a,h) in self.rows().items() if not kind or t[0]==kind]
        return next((t for t,a,h in rows if a<=y<a+h),(rows[0][0] if y<rows[0][1] else rows[-1][0]) if rows else None)
    def lanes(self):
        p=self.app.p;layers=p.get('layers',[])
        return min(len(layers),8),1 if p.get('tones') else 0
    def content(self):
        n,m=self.lanes()
        return RULER+LANE*(n+m)+sum(self.height_of(t)+KEYS*len(self.keyed(t)) for t in tracks(self.app.p))
    def update(self,*args):
        self.dirty=True
        super().update()
    def playhead(self,old,new):
        """Repaint only the moved playhead. Clips stay in the cached layer."""
        for f in (old,new):QWidget.update(self,self.x(f)-7,0,16,self.height())
    def sync(self):
        n,m=self.lanes();self.origin=RULER+LANE*(n+m)
        self.vbar.setPageStep(max(1,self.height()));self.vbar.setSingleStep(24)
        self.vbar.setRange(0,max(0,self.content()-self.height()))
        self.bar.setPageStep(self.view());self.bar.setSingleStep(60)
        # Half a screen of free space after the last clip leaves room to drop material.
        self.ranges()
        self.tall.blockSignals(True);self.tall.setValue(self.row);self.tall.blockSignals(False)
        self.slider.blockSignals(True);self.slider.setValue(round(1000*self.position()));self.slider.blockSignals(False)
        self.update();self.bar.update()
    def grown(self):
        """End of the timeline, together with a recording that is still growing."""
        r=getattr(self.app,'recorder',None);return max(end(self.app.p),r.view.last() if r and r.active and r.take else 0)
    def ranges(self):
        self.bar.setRange(0,max(0,round(max(self.grown(),end(self.project))*self.zoom/self.fps())-self.view()//(2 if self.zoom>self.fit_zoom()*1.05 else 1)+1))
    def zoom_to(self,z):
        """Another zoom with the start of the view kept."""
        f=self.bar.value()/self.zoom;self.zoom=min(self.bounds()[1],max(.0001,z));self.sync();self.bar.setValue(round(f*self.zoom))
    def resizeEvent(self,e):self.sync()
    # Zoom ---------------------------------------------------------------
    def fit_zoom(self):return max(.0001,(self.width()-HEAD-4)*self.fps()/max(1,self.grown(),self.fps()))
    def bounds(self):
        high=self.fps()*24.
        return min(self.fit_zoom()*.5,high/4),high
    def position(self):
        low,high=self.bounds()
        return min(1,max(0,math.log(max(self.zoom,low)/low)/math.log(high/low)))
    def slide(self,v):
        low,high=self.bounds()
        self.setzoom(low*(high/low)**(v/1000))
    def setzoom(self,z,x=None):
        """Keep the mouse position fixed, else the playhead if visible, else the view center."""
        anchor=self.x(self.app.f) if x is None else x
        if not HEAD<=anchor<=self.width():anchor=(self.width()+HEAD)//2
        f=(anchor-HEAD+self.bar.value())*self.fps()/self.zoom
        self.zoom=min(self.bounds()[1],max(.0001,z))
        self.sync()
        self.bar.setValue(round(f*self.zoom/self.fps()-anchor+HEAD))
    def fit(self,selected=False):
        a=self.app;items=[]
        if selected:
            layer=a.canvas.current() if a.layer_active else None;items=[layer] if layer else a.chosen() or ([a.current()] if a.current() else [])
            if not items:return a.notify('Select a clip or title first.')
        if items:return self.show_range(min(v['at'] for v in items),max(v['at']+v['length'] for v in items))
        self.zoom=self.fit_zoom();self.sync();self.bar.setValue(0)
    def show_range(self,start,stop):
        """Zoom so that these frames fill the view, with a little room on both sides."""
        room=max(1,round((stop-start)*.04));n=stop-start+2*room
        self.zoom=min(self.bounds()[1],max(.0001,self.view()*self.fps()/n));self.sync();self.bar.setValue(round((start-room)*self.zoom/self.fps()))
    def reveal(self,f):
        """Page forward during playback."""
        x=self.x(f)
        if x>self.width()-8 or x<HEAD:self.bar.setValue(round(f*self.zoom/self.fps())-40)
    def wheelEvent(self,e):
        delta=e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier:self.setzoom(self.zoom*1.25**max(-3,min(3,delta/120)),e.position().x())
        elif e.modifiers() & Qt.AltModifier:self.set_height(self.row+(4 if delta>0 else -4))
        elif e.modifiers() & Qt.ShiftModifier or e.position().x()<HEAD:self.vbar.setValue(self.vbar.value()-delta//2)
        else:self.bar.setValue(self.bar.value()-delta)
        e.accept()
    def set_height(self,n,track=None):
        n=max(28,min(TALLEST,n))
        if track:self.heights[track]=n
        else:self.row=n;self.heights={}
        self.sync()
    # Painting -----------------------------------------------------------
    def paintEvent(self,e):
        ratio=self.devicePixelRatioF()
        size=self.size()*ratio
        if self.dirty or self.buffer is None or self.buffer.size()!=size:
            self.buffer=QPixmap(size);self.buffer.setDevicePixelRatio(ratio)
            q=QPainter(self.buffer);q.setFont(self.font());self.paint(q);q.end()
            self.dirty=False
        p=QPainter(self);p.drawPixmap(0,0,self.buffer)
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipRect(HEAD,0,self.width()-HEAD,self.height())
        for t,at,n in self.incoming:
            y,h=self.rows()[t]
            r=QRectF(self.x(at),y+2,max(4,n*self.zoom/self.fps()),h-4)
            p.setPen(QPen(QColor('#d9b8ff'),1.5,Qt.DashLine));p.setBrush(QColor(160,110,255,70));p.drawRoundedRect(r,4,4)
        if self.guide is not None:
            p.setPen(QPen(QColor('#ffe08a'),1));p.drawLine(self.x(self.guide),RULER-6,self.x(self.guide),self.height())
        p.save();p.setClipRect(HEAD,RULER,self.width()-HEAD,self.height());self.app.recorder.paint(p,self,HEAD);self.app.strip and self.app.strip.paint(p,self);p.restore();x=self.x(self.app.f)
        p.setPen(QPen(QColor('#e6c9ff'),1.5));p.drawLine(QPointF(x+.5,14),QPointF(x+.5,self.height()))
        p.setPen(Qt.NoPen);p.setBrush(QColor('#c892ff'))
        p.drawPolygon(QPolygonF([QPointF(x-5,8),QPointF(x+6,8),QPointF(x+6,15),QPointF(x+.5,22),QPointF(x-5,15)]))
        if self.knife and self.app.razor:
            k=self.knife;cx=self.x(k['at'])+.5;rows=self.rows();own=k['item']
            spans=[(rows[c['track']][0]+1,rows[c['track']][0]+rows[c['track']][1]-2,c) for c in k['clips'] if c['track'] in rows]
            spans+=[(r.top(),r.bottom()+1,None) for r,kind,_,v in self.assets if kind=='layer' and v is k['layer']]
            for top,low,c in spans:
                p.setPen(QPen(QColor('#0c0d14'),3.5));p.drawLine(QPointF(cx,top),QPointF(cx,low));p.setPen(QPen(QColor('#ffdf7a'),1.5));p.drawLine(QPointF(cx,top),QPointF(cx,low))
            p.setPen(Qt.NoPen);p.setBrush(QColor('#ffdf7a' if not k['why'] else '#ff8a9c'));p.drawPolygon(QPolygonF([QPointF(cx-4,RULER-7),QPointF(cx+4,RULER-7),QPointF(cx,RULER-1)]))
            text=k['why'] or tc(k['at'],self.fps())+(f"   {k['at']-own['at']} + {own['at']+own['length']-k['at']} frames" if own else '')+(f"   {len(k['clips'])} clips" if len(k['clips'])>1 else '')
            r=p.fontMetrics().boundingRect(text).adjusted(-7,-4,7,4);r.moveTo(int(max(HEAD+4,min(self.width()-r.width()-4,cx+9))),RULER+3)
            p.setPen(QColor('#6d5a94'));p.setBrush(QColor('#23223a'));p.drawRoundedRect(r,4,4);p.setPen(QColor('#fff4cf' if not k['why'] else '#ffb9c4'));p.drawText(r,Qt.AlignCenter,text)
        if self.marquee:
            p.setPen(QPen(QColor('#c79bff'),1));p.setBrush(QColor(160,110,255,45));p.drawRect(QRectF(*self.marquee).normalized())
        if self.hint and self.drag:
            r=p.fontMetrics().boundingRect(self.hint).adjusted(-7,-4,7,4)
            r.moveTo(min(self.width()-r.width()-4,max(HEAD+4,int(self.drag['mouse'][0])+14)),max(RULER,int(self.drag['mouse'][1])-30))
            p.setPen(QColor('#6d5a94'));p.setBrush(QColor('#23223a'));p.drawRoundedRect(r,4,4)
            p.setPen(QColor('#f2ecff'));p.drawText(r,Qt.AlignCenter,self.hint)
    def paint(self,p):
        a=self.app;data=self.project;fps=self.fps();w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor('#12131d'));p.setRenderHint(QPainter.Antialiasing)
        rows=self.rows();locked=data.get('locked',[])
        for i,(t,(y,n)) in enumerate(rows.items()):
            p.fillRect(HEAD,y,w,n-1,QColor('#1a1b28' if i%2 else '#1d1e2d'))
        p.save();p.setClipRect(HEAD,RULER,w-HEAD,h-RULER)
        step=self.tick()
        first=self.frame(HEAD)//step*step
        p.setPen(QColor('#282a3c'))
        for f in range(first,self.frame(w)+step,step):p.drawLine(self.x(f),RULER,self.x(f),h)
        self.paint_lanes(p,data);self.paint_keys(p,data,rows)
        chosen=a.selection();active=a.current() or {};self.place(data,rows)
        clash=set().union(*overlaps(data)) if data['clips'] else set()
        for c in data['clips']:
            rect=self.rects.get(c['id'])
            if rect is None:continue
            linked=c.get('link') and c.get('link')==active.get('link')
            self.paint_clip(p,data,c,rect,c['id'] in chosen,linked,c['track'] in locked or c['track'] in data['mute'],c['id'] in clash)
        if not data['clips'] and not data.get('layers') and not self.incoming:
            p.setPen(QColor('#8d8ca8'));p.drawText(QRect(HEAD,RULER,w-HEAD,h-RULER),Qt.AlignCenter,'Drag media here, or select it in the media library and choose Add to timeline')
        p.restore()
        # Ruler
        p.fillRect(0,0,w,RULER-1,QColor('#191a28'));p.setPen(QColor('#34364d'));p.drawLine(0,RULER-1,w,RULER-1)
        p.save();p.setClipRect(HEAD,0,w-HEAD,RULER)
        lo,hi=a.inpoint,a.outpoint or end(data)
        if a.inpoint or a.outpoint:p.fillRect(self.x(lo),RULER-5,self.x(hi)-self.x(lo),4,QColor('#8b5cf0'))
        for f in range(first,self.frame(w)+step,step):
            x=self.x(f)
            p.setPen(QColor('#55586f'));p.drawLine(x,18,x,RULER-2)
            p.setPen(QColor('#b4b4ca'));p.drawText(x+4,14,tc(f,fps))
            p.setPen(QColor('#3c3f55'))
            for i in range(1,5):p.drawLine(x+round(step*self.zoom*i/(fps*5)),24,x+round(step*self.zoom*i/(fps*5)),RULER-2)
        for f in data.get('beats',[]):
            x=self.x(f)
            if HEAD<=x<=w:p.fillRect(x,RULER-9,2,8,QColor('#43dedb'))
        for f in data['markers']:
            x=self.x(f);p.setPen(Qt.NoPen);p.setBrush(QColor('#ffa262'))
            p.drawPolygon(QPolygonF([QPointF(x-4,16),QPointF(x+5,16),QPointF(x+5,23),QPointF(x+.5,28),QPointF(x-4,23)]))
        p.restore()
        self.paint_heads(p,data,rows)
        p.setPen(QColor('#a9a8c0'));p.drawText(10,19,'Tracks')
    def tick(self):
        fps=self.fps()
        return next((i for i in [1,2,5,10,15]+[fps*n for n in (1,2,5,10,15,30,60,120,300,600,900,1800,3600,7200,14400,28800,86400)] if i*self.zoom/fps>=104),fps*86400)
    def buttons(self,t,y,n):
        """Header controls, right aligned: lock, mute, solo, microphone."""
        size=18;top=y+max(2,(n-size)//2) if n<44 else y+n-size-5
        names=['lock','mute']+(['solo','record'] if t[0]=='A' else [])
        return {k:QRect(HEAD-24-22*i,top,size,size) for i,k in enumerate(names)}
    def paint_heads(self,p,data,rows):
        p.save();p.setClipRect(0,RULER,HEAD,self.height())
        p.fillRect(0,RULER,HEAD-1,self.height(),QColor('#1b1c2a'))
        n,m=self.lanes();y=RULER-self.vbar.value()
        if n:
            p.setPen(QColor('#cdb3f5'));p.drawText(QRect(10,y,HEAD-14,LANE),Qt.AlignVCenter,'Titles & layers')
        if m:p.setPen(QColor('#8fd3cd'));p.drawText(QRect(10,y+n*LANE,HEAD-14,LANE),Qt.AlignVCenter,'Synth')
        for t,(y,n) in rows.items():
            video=t[0]=='V'
            names=self.keyed(t)
            for i,k in enumerate(names):
                p.fillRect(0,y+n+i*KEYS,HEAD-1,KEYS-1,QColor('#191a27'));p.setPen(QColor('#b7a7e6'));p.drawText(QRect(20,y+n+i*KEYS,HEAD-24,KEYS-1),Qt.AlignVCenter,k.replace('_',' ').capitalize() or 'No keyframes yet')
            p.fillRect(0,y,HEAD-1,n-1,QColor('#222335'));p.fillRect(0,y,3,n-1,QColor('#7a5bd6' if video else '#2fa294'))
            name=data.get('names',{}).get(t,'')
            if t==(self.app.video_target if video else self.app.audio_target).currentText():p.setPen(Qt.NoPen);p.setBrush(QColor('#6d45c9' if video else '#23796f'));p.drawRoundedRect(QRect(7,y+3,24,17),4,4)
            p.setPen(Qt.NoPen);p.setBrush(QColor('#d8d4ee' if t in self.open else '#8886a3'));mx,my=40,y+12
            p.drawPolygon(QPolygonF([QPointF(mx-4,my-2.5),QPointF(mx+4,my-2.5),QPointF(mx,my+3)] if t in self.open else [QPointF(mx-2.5,my-4),QPointF(mx+3,my),QPointF(mx-2.5,my+4)]))
            if self.edge==t:p.fillRect(0,y+n-3,HEAD-1,3,QColor('#a98be0'))
            p.setPen(QColor('#ecebfa'))
            f=p.font();f.setBold(True);p.setFont(f);p.drawText(QRect(10,y+3,30,18),Qt.AlignVCenter,t);f.setBold(False);p.setFont(f)
            if name:p.setPen(QColor('#a9a8c0'));p.drawText(QRect(50,y+3,HEAD-54,18),Qt.AlignVCenter,p.fontMetrics().elidedText(name,Qt.ElideRight,HEAD-56 if n>=44 else HEAD-118 if video else 8))
            state=dict(lock=t in data.get('locked',[]),mute=t in data['mute'],solo=t in data.get('solo',[]),record=self.app.recorder.active and self.app.recorder.job['track']==t)
            for key,r in self.buttons(t,y,n).items():
                on=state[key]
                if on:p.setPen(Qt.NoPen);p.setBrush(QColor({'lock':'#8a6430','mute':'#8f3f55','solo':'#8a7a2c','record':'#d02945'}[key]));p.drawRoundedRect(r,4,4)
                glyph={'lock':'lock' if on else 'unlock','mute':('eye_off' if on else 'eye') if video else ('speaker_off' if on else 'speaker'),'solo':'solo','record':'mic'}[key]
                p.setOpacity(1 if on else .62);icon(glyph).paint(p,r.adjusted(2,2,-2,-2));p.setOpacity(1)
        p.restore()
        p.setPen(QColor('#34364d'));p.drawLine(HEAD-1,0,HEAD-1,self.height())
    def paint_lanes(self,p,data):
        self.assets=[];n,m=self.lanes();layers=data.get('layers',[]);base=RULER-self.vbar.value()
        for j,v in enumerate(layers):
            slot=len(layers)-1-j
            if slot>=n:slot=n-1
            left=max(HEAD-8,self.x(v['at']));right=min(self.width()+8,self.x(v['at']+v['length']))
            if right<=left:continue
            rect=QRect(left,base+slot*LANE+1,max(3,right-left-1),LANE-2)
            chosen=v['id']==getattr(getattr(self.app,'canvas',None),'selected',None)
            p.setPen(QPen(QColor('#f0dcff'),1.5) if chosen else Qt.NoPen)
            p.setBrush(QColor('#8a55c9' if v['kind']=='Text' else '#5c4a9c') if v['enabled'] else QColor('#3c3b52'));p.drawRoundedRect(rect,3,3)
            p.setPen(QColor('#f5effd'));p.drawText(rect.adjusted(6,0,-4,0),Qt.AlignVCenter,p.fontMetrics().elidedText(('T  '+v['text'].replace('\n',' ')) if v['kind']=='Text' else v.get('name') or (v['code']['title'] if v['kind']=='Code' else '') or v['kind'],Qt.ElideRight,max(0,rect.width()-10)))
            for keys in v['keys'].values():
                for frame in keys:p.fillRect(self.x(v['at']+int(frame)),rect.bottom()-3,3,3,QColor('#fff3a0'))
            self.assets.append((rect,'layer',j,v))
        tones=data.get('tones',[])
        if tones:
            lo=min(v['frequency'] for v in tones);hi=max(v['frequency'] for v in tones)
            for j,v in enumerate(tones):
                left=max(HEAD-8,self.x(v['at']));right=min(self.width()+8,self.x(v['at']+v['length']))
                if right<=left:continue
                rect=QRect(left,base+n*LANE+2+round((LANE-9)*(hi-v['frequency'])/max(1,hi-lo)),max(2,right-left-2),5)
                p.fillRect(rect,QColor('#ffcb87' if self.app.lab.events.currentIndex()==j else '#38b5ae'))
                self.assets.append((rect,'tone',j,v))
    def paint_keys(self,p,data,rows):
        """Keyframe lanes: one row for each animated property, with a line that follows the values."""
        self.points=[]
        for t,(y,n) in rows.items():
            for i,name in enumerate(self.keyed(t)):
                top=y+n+i*KEYS;p.fillRect(HEAD,top,self.width(),KEYS-1,QColor('#15161f'))
                if top>self.height() or top+KEYS<RULER or not name:continue
                for c in data['clips']:
                    if c['track']!=t:continue
                    a,b=self.x(c['at']),self.x(c['at']+c['length'])
                    if b<HEAD or a>self.width():continue
                    p.fillRect(a,top+1,b-a,KEYS-3,QColor('#211f35'));keys=c.get('keys',{}).get(name,{})
                    if not keys:continue
                    pts=sorted((int(f)-c['start']+c['at'],v) for f,v in keys.items());lo,hi=min(v for _,v in pts),max(v for _,v in pts)
                    at=[(f,QPointF(self.x(f),top+KEYS/2-1 if hi==lo else top+4+(KEYS-10)*(hi-v)/(hi-lo))) for f,v in pts]
                    p.save();p.setClipRect(QRect(a,top,b-a,KEYS),Qt.IntersectClip);p.setPen(QPen(QColor('#8c76d8'),1.3));p.setBrush(Qt.NoBrush)
                    p.drawPolyline(QPolygonF([QPointF(a,at[0][1].y())]+[q for _,q in at]+[QPointF(b,at[-1][1].y())]));p.setPen(Qt.NoPen);p.setBrush(QColor('#ffe08a'))
                    for f,q in at:
                        if not c['at']<=f<c['at']+c['length']:continue
                        p.drawPolygon(QPolygonF([q+QPointF(0,-4.5),q+QPointF(4.5,0),q+QPointF(0,4.5),q+QPointF(-4.5,0)]));self.points.append((QRect(round(q.x())-6,top,12,KEYS),c['id'],name,f))
                    p.restore()
    def lane_at(self,x,y):
        """Clip, property and frame below a point in a keyframe lane."""
        for t,(top,n) in self.rows().items():
            names=self.keyed(t);i=(y-top-n)//KEYS
            if y>=top+n and 0<=i<len(names):
                f=self.frame(x);c=next((c for c in self.app.p['clips'] if c['track']==t and c['at']<=f<c['at']+c['length']),None);return (c,names[int(i)],f)
        return None
    def loudness_of(self,v):
        """Height of a sample value, 0 to 1. In decibels quiet speech stays visible: the middle is −60 dB, the edge 0 dB."""
        v=np.asarray(v,'f8')
        return np.clip(1+np.log10(np.maximum(np.abs(v),1e-9))/3,0,1)*np.sign(v) if self.decibels else np.clip(v,-1,1)
    def paint_wave(self,p,c,rect,body,path,seconds):
        """Lowest and highest measured sample for every pixel. What was not read yet stays empty."""
        waves=self.strips.waves(path);fps=self.fps();w=self.width();empty=False
        if waves:
            lanes=[[0],[1]] if waves.channels==2 and body.height()>=44 else [list(range(waves.channels))];tall=body.height()/len(lanes);points=c.get('keys',{}).get('gain');keys=sorted(map(int,points)) if points else ()
            p.setPen(Qt.NoPen);p.setBrush(QColor('#7fe3d0'))
            for tx in range(rect.x()+max(0,(HEAD-rect.x())//128)*128,min(w,rect.right()),128):
                stop=min(tx+128,rect.right()+1);n=stop-tx;local=(np.arange(tx,stop+1)-rect.x())*fps/self.zoom
                a,b=(source(c,min(c['length'],max(0,float(v))))/seconds for v in (local[0],local[-1]));turned=b<a;a,b=min(a,b),max(a,b);b=max(b,a+.0001)
                low,high,known=waves.columns(np.linspace(a,b,n+1))
                if not known.any():empty=True;continue
                if self.zoom>200:
                    near=self.strips.tile((path,'audio',a,b))
                    if near:low,high=near;known=np.ones(len(low),bool);k=2**.5 if waves.channels==1 else 1;low,high=low*k,high*k # The mixer plays mono 3 dB lower. The picture shows the file.
                if turned:low,high,known=low[::-1],high[::-1],known[::-1]
                xs=tx+(np.arange(len(low))+.5)*n/len(low)
                gain=(np.interp(np.interp(xs,np.arange(tx,stop+1),local)+c['start'],keys,[points[str(k)] for k in keys]) if keys else np.full(len(low),c['gain']))/100;hot=xs[known&(np.maximum(np.abs(low),np.abs(high)).max(1)*gain*volume.output(self.project,c['track'],waves)>1.0005)]
                if not self.louder:gain=np.ones(len(low))
                for i,lane in enumerate(lanes):
                    mid=body.y()+tall*(i+.5);half=(tall-3)/2;up=np.maximum(.6,self.loudness_of(high[:,lane].max(1)*gain)*half)[known];down=np.maximum(.6,-self.loudness_of(low[:,lane].min(1)*gain)*half)[known];q=xs[known]
                    q[0]=tx if known[0] else q[0];q[-1]=stop if known[-1] else q[-1]
                    p.drawPolygon(QPolygonF([QPointF(x,mid-v) for x,v in zip(q,up)]+[QPointF(x,mid+v) for x,v in zip(q[::-1],down[::-1])]))
                for x in hot:p.fillRect(QRectF(x-.5,body.bottom()-6,max(1,n/len(low)),4),QColor('#ff3b4f')) # Here the clip alone passes 0 dB and distorts.
        if waves is None or waves is False or empty and not waves.done:
            p.setPen(QColor('#a9d9cf'));left=max(HEAD,rect.x())+6;room=min(w,rect.right())-left-4
            if room>30:p.drawText(QRect(left,body.y(),room,body.height()),Qt.AlignVCenter,p.fontMetrics().elidedText('The sound of this file cannot be read' if waves is False else 'Reading the sound…',Qt.ElideRight,room))
    def paint_clip(self,p,data,c,rect,selected,linked,dim,clash):
        fps=self.fps();t=c['track'];video=t[0]=='V';w=self.width()
        r=rect.intersected(QRect(HEAD-6,rect.y(),w-HEAD+12,rect.height()))
        base=QColor(COLORS[c['label']] if c.get('label') else '#4a4296' if video else '#1f6b65')
        p.save()
        if dim:p.setOpacity(.45)
        p.setPen(QPen(QColor('#ff6b7c') if clash else QColor('#f3e4ff') if selected else QColor('#a88bdc') if linked else base.lighter(135),2 if selected or clash else 1))
        p.setBrush(base);p.drawRoundedRect(QRectF(r).adjusted(1,.5,-1,-.5),4,4)
        p.setClipRect(r.adjusted(2,2,-2,-2),Qt.IntersectClip)
        m=data['media'][c['media']];path=m['path'];seconds=rate(data)
        bar=min(17,r.height());body=QRect(r.x(),r.y()+bar,r.width(),r.height()-bar)
        if video and self.app.thumbs and body.height()>12 and r.width()>24:
            p.fillRect(body,base.darker(170))
            ratio=(m.get('width') or 16)/(m.get('height') or 9);tw=max(14,round(body.height()*ratio))
            for i in range(max(0,(HEAD-rect.x())//tw),(min(w,rect.right())-rect.x())//tw+1):
                local=min(c['length']-1,round(i*tw*fps/self.zoom))
                # Whole half seconds let nearby zoom levels share decoded pictures.
                stamp=0 if m['kind']=='image' else round(source(c,local)/seconds*2)/2
                thumb=self.strips.tile((path,m['kind'],min(stamp,max(0,(m['frames']-1)/seconds)),0))
                if thumb:p.drawPixmap(QRect(rect.x()+i*tw,body.y(),tw,body.height()),thumb)
        elif not video and self.app.waves and body.height()>8:
            self.paint_wave(p,c,rect,body,path,seconds)
        p.fillRect(QRect(r.x(),r.y(),r.width(),bar),base)
        marks=''.join(s for ok,s in ((c.get('link'),'🔗 '),(c.get('timing'),f"{c['timing'][1]/c['timing'][2]*100:.0f}% " if c.get('timing') and not c['timing'][4] else 'Hold '),(c.get('effects') or c.get('audio_fx') or c.get('grade'),'fx ')) if ok)
        p.setPen(QColor('#ffffff'))
        room_=max(0,r.width()-12)
        if room_>14:p.drawText(QRect(r.x()+6,r.y(),room_,bar),Qt.AlignVCenter,p.fontMetrics().elidedText(marks+Path(path).name,Qt.ElideRight,room_))
        self.paint_line(p,c,rect,selected,HEAD);p.setRenderHint(QPainter.Antialiasing);p.setPen(QPen(QColor(255,255,255,170),1.2))
        if c['fadeIn']:p.drawLine(QPointF(rect.x(),rect.bottom()),QPointF(self.x(c['at']+c['fadeIn']),rect.y()+bar))
        if c['fadeOut']:p.drawLine(QPointF(self.x(c['at']+c['length']-c['fadeOut']),rect.y()+bar),QPointF(rect.right(),rect.bottom()))
        if c['id'] in self.app.selection() and rect.width()>60:
            p.setBrush(QColor('#ffffff'))
            for dot in self.dots(c,rect):p.drawEllipse(dot,3.5,3.5)
            p.setBrush(Qt.NoBrush)
        if c.get('transition'):
            n=min(rect.width(),max(8,round(c['transition']['frames']*self.zoom/fps)))
            p.fillRect(QRect(rect.x(),rect.y()+bar,n,rect.height()-bar),QColor(240,214,255,95));p.drawLine(rect.x(),rect.bottom(),rect.x()+n,rect.y()+bar)
        frames=sorted({int(f)-c['start'] for k,points in c.get('keys',{}).items() if k!='gain' or not self.line_space(c,rect) for f in points})
        p.setPen(Qt.NoPen);p.setBrush(QColor('#ffe08a'))
        for local in frames:
            if 0<=local<c['length']:
                x,y=self.x(c['at']+local),rect.bottom()-5
                p.drawPolygon(QPolygonF([QPointF(x,y-3.5),QPointF(x+3.5,y),QPointF(x,y+3.5),QPointF(x-3.5,y)]))
        p.restore()
    # Mouse --------------------------------------------------------------
    def dots(self,c,r):
        """Handles of the fades, below the title bar of a selected clip. They stay clear of the edges, which trim."""
        y=r.y()+min(20,max(12,r.height()//2));return [QPointF(min(r.right()-14,max(r.x()+14,self.x(c['at']+c['fadeIn']))),y),QPointF(max(r.x()+14,min(r.right()-14,self.x(c['at']+c['length']-c['fadeOut']))),y)]
    def place(self,data,rows):
        """Where each visible clip is drawn. Clicks use the same places, also before the next painting."""
        self.rects={};w,h=self.width(),self.height()
        for c in data['clips']:
            if c['track'] not in rows:continue
            y,n=rows[c['track']];start,stop=self.x(c['at']),self.x(c['at']+c['length'])
            if stop<HEAD or start>w or y+n<RULER or y>h:continue
            self.rects[c['id']]=QRect(start,y+2,max(3,stop-start-1),n-5)
    def fade_at(self,x,y):
        """Selected clip and fade below a point."""
        for key in self.app.selection():
            r=self.rects.get(key);c=next((c for c in self.app.p['clips'] if c['id']==key),None)
            if r and c and r.width()>60 and not self.app.razor and not self.app.trim_mode:
                for name,dot in zip(('fadeIn','fadeOut'),self.dots(c,r)):
                    if abs(x-dot.x())<=5 and abs(y-dot.y())<=5:return c,name
        return None
    def hit(self,x,y):
        """Clip and zone (left, right or move) below a point."""
        if x<HEAD or y<RULER:return None,None
        if self.dirty:self.place(self.project,self.rows())
        order=self.app.selection();best=None
        for key,r in self.rects.items():
            if not r.top()<=y<=r.bottom():continue
            # A clip of a few pixels can still be clicked from two pixels beside it. The clip really below the mouse wins.
            away=max(r.left()-x,x-r.right()-1,0)
            if away>(2 if r.width()<10 else 0):continue
            rank=(away,key not in order,r.width())
            if best is None or rank<best[0]:best=(rank,key,r)
        if not best:return None,None
        _,key,r=best;grip=min(8,r.width()//4)
        return key,'left' if x-r.left()<grip else 'right' if r.right()-x<grip else 'move'
    def cutting(self,x,y,mods):
        """What the blade would cut here: frame, clips, layer, and the reason when nothing can be cut. The frame is always inside the clip below the mouse, so short clips can be cut at every zoom."""
        a=self.app;p=a.p;raw=self.frame(x);every=bool(mods & Qt.ShiftModifier);clip=layer=None
        if x<HEAD or y<RULER:return None
        key,_=self.hit(x,y);clip=next((c for c in p['clips'] if c['id']==key),None)
        if not clip:layer=next((v for r,kind,_,v in reversed(self.assets) if kind=='layer' and r.contains(int(x),int(y))),None)
        item=clip or layer
        if not item and not every:return None
        free=[c for c in p['clips'] if c['track'] not in p.get('locked',[])]
        lo,hi=(item['at'],item['at']+item['length']) if item else (0,10**9)
        if item and item['length']<2:return dict(at=lo,clips=[],layer=None,item=item,why='This clip is one frame long. It cannot be cut.')
        if clip and clip not in free:return dict(at=raw,clips=[],layer=None,item=item,why=clip['track']+' is locked. Unlock the track to cut it.')
        if layer and layer['kind']=='Group':return dict(at=raw,clips=[],layer=None,item=item,why='Ungroup this layer before cutting it.')
        at=min(hi-1,max(lo+1,raw))
        if a.snap and not mods & Qt.ControlModifier:
            # Only places inside the clip attract the blade, never its own edges.
            inner={e for e in snap_edges(p,(),(a.f,)) if lo<e<hi};shift,_=snap_offset(inner,(at,),min(self.reach(),max(0,(hi-lo)//4)));at+=shift
        inside=lambda c:c['at']<at<c['at']+c['length'];group=a.selection()
        clips=[c for c in free if inside(c)] if every else [c for c in free if c['id'] in group and inside(c)] if clip and clip['id'] in group else [clip] if clip else []
        return dict(at=at,clips=clips,layer=layer,item=item,why='' if clips or layer else 'No unlocked clip lies here.')
    def reach(self):
        """Snapping distance in frames, from the adjustable distance in pixels."""
        return self.app.snap_distance*self.fps()/self.zoom
    def aim(self,x,y,mods):
        """Move the cut line of the blade."""
        new=self.cutting(x,y,mods) if self.app.razor else None
        if new!=self.knife:self.knife=new;QWidget.update(self)
    def cut(self,x,y,mods):
        k=self.cutting(x,y,mods);a=self.app
        if not k:return a.notify('Click a clip to cut it. Hold Shift to cut all unlocked tracks here.')
        if k['why']:return a.notify(k['why'])
        ops=[dict(action='layer',mode='split',id=k['layer']['id'],frame=k['at'])] if k['layer'] else []
        a.split(k['clips'],k['at'],ops);self.aim(x,y,mods)
    def leaveEvent(self,e):
        if self.knife:self.knife=None;QWidget.update(self)
    def mousePressEvent(self,e):
        a=self.app;a.setFocus()
        x,y=e.position().toTuple();mods=e.modifiers()
        if e.button()==Qt.MiddleButton or (a.trim_mode=='hand' and e.button()==Qt.LeftButton):
            self.drag=dict(kind='pan',x=x,value=self.bar.value(),mouse=(x,y));return
        if e.button()!=Qt.LeftButton:return
        if x<HEAD:return self.press_head(x,y)
        if y<RULER:
            self.drag=dict(kind='seek',mouse=(x,y));a.scrub(self.frame(x));return
        if a.trim_mode=='zoom':self.setzoom(self.zoom*(.5 if mods & Qt.ShiftModifier else 2),x);return
        if a.razor:return self.cut(x,y,mods)
        for r,key,name,f in self.points:
            if r.contains(int(x),int(y)):
                a.select(key);self.drag=dict(kind='key',id=key,name=name,at=f,x=x,mouse=(x,y),moved=False);return
        spot=self.lane_at(x,y)
        if spot:
            if spot[0]:a.select(spot[0]['id'])
            self.drag=dict(kind='seek',mouse=(x,y));a.scrub(self.frame(x));return
        for r,kind,i,item in reversed(self.assets):
            if r.contains(int(x),int(y)):
                if kind=='layer':a.canvas.selected=item['id'];a.canvas.refresh();a.pick_layer()
                else:a.lab.pick(i)
                zone='left' if x-r.left()<6 else 'right' if r.right()-x<6 else 'move'
                self.drag=dict(kind='asset',type=kind,item=item,zone=zone if r.width()>18 else 'move',x=x,mouse=(x,y),moved=False);self.update();return
        fade=self.fade_at(x,y)
        if fade and not mods:self.drag=dict(kind='fade',id=fade[0]['id'],name=fade[1],x=x,mouse=(x,y),moved=False);return
        spot=self.line_at(x,y)
        if spot and not mods & (Qt.ControlModifier|Qt.ShiftModifier):return self.press_line(*spot,x,y)
        key,zone=self.hit(x,y)
        if not key:
            self.drag=dict(kind='marquee',x=x,y=y,mouse=(x,y),moved=False,keep=a.selection() if mods & (Qt.ControlModifier|Qt.ShiftModifier) else set());return
        c=next(v for v in a.p['clips'] if v['id']==key)
        if a.trim_mode in ('forward','backward'):
            a.select(key,{i['id'] for i in a.p['clips'] if i['track']==c['track'] and (i['at']>=c['at'] if a.trim_mode=='forward' else i['at']<=c['at'])});zone='move'
        elif mods & Qt.ControlModifier:
            group=a.selection()^{key}
            a.select(key if key in group else next(iter(group),None),group);return
        elif mods & Qt.ShiftModifier and a.current():
            b=a.current();lo,hi=sorted((b['at'],c['at']));names=list(tracks(a.p));i,j=sorted((names.index(b['track']),names.index(c['track'])))
            a.select(b['id'],{v['id'] for v in a.p['clips'] if lo<=v['at']<=hi and i<=names.index(v['track'])<=j});return
        elif key not in a.selection():a.select(key)
        elif key!=a.sel:a.select(key,a.selection())
        self.drag=dict(kind='clip',id=key,zone=zone,x=x,y=y,mouse=(x,y),moved=False,base=a.p)
    def press_head(self,x,y):
        a=self.app
        for t,(top,n) in self.rows().items():
            if abs(y-(top+n))<5:
                self.drag=dict(kind='height',track=t,y=y,size=n,mouse=(x,y));return
        for t,(top,n) in self.rows().items():
            if top<=y<top+n and y>=RULER:
                if y<top+21 and 32<=x<49:return self.show_keys(t)
                if y<top+21 and x<32:
                    target=a.video_target if t[0]=='V' else a.audio_target;target.setCurrentText(t);self.update();return
                for key,r in self.buttons(t,top,n).items():
                    if r.contains(int(x),int(y)):
                        return a.recorder.toggle(t) if key=='record' else a.lock(t) if key=='lock' else a.mute(t) if key=='mute' else a.op('track',track=t,mode='solo')
    def snapped(self,f,ignore,extra=True):
        a=self.app
        if not a.snap:return f
        shift,_=snap_offset(snap_edges(a.p,ignore,(a.f,) if extra else ()),(f,),self.reach())
        return f+shift
    def mouseMoveEvent(self,e):
        x,y=e.position().toTuple();d=self.drag
        if not d:
            key,zone=self.hit(x,y);self.aim(x,y,e.modifiers())
            edge=next((t for t,(top,n) in self.rows().items() if x<HEAD and abs(y-(top+n))<5),None);head=edge is not None
            if edge!=self.edge:self.edge=edge;self.update()
            cursor=Qt.SizeVerCursor if head else Qt.PointingHandCursor if self.fade_at(x,y) else Qt.SizeVerCursor if self.line_at(x,y) else Qt.SizeHorCursor if key and zone!='move' and not self.app.razor else None
            if cursor:self.setCursor(cursor)
            else:self.app.tool_cursor()
            self.setToolTip(self.tip(x,y,key));return
        d['mouse']=(x,y);kind=d['kind']
        if kind=='pan':self.bar.setValue(int(d['value']+d['x']-x));return
        if kind=='height':self.set_height(int(d['size']+y-d['y']),None if e.modifiers() & Qt.ShiftModifier else d['track']);return
        if kind!='seek' and not d.get('moved') and abs(x-d['x'])+abs(y-d.get('y',y))<4:return
        # Reach material beyond the visible edge.
        if x>self.width()-14:self.bar.setValue(self.bar.value()+18);d['x']=d.get('x',x)-18
        elif HEAD-30<x<HEAD+8 and self.bar.value():n=min(18,self.bar.value());self.bar.setValue(self.bar.value()-n);d['x']=d.get('x',x)+n
        if kind=='seek':self.app.scrub(self.snapped(self.frame(x),set(),False) if e.modifiers() & Qt.ShiftModifier else self.frame(x));return
        d['moved']=True
        if kind=='marquee':
            self.marquee=(d['x'],d['y'],x-d['x'],y-d['y'])
            area=QRectF(*self.marquee).normalized().toRect()
            found={k for k,r in self.rects.items() if r.intersects(area)}|d['keep']
            if found!=self.app.selection():self.app.select(next(iter(found),None),found)
            QWidget.update(self);return
        if kind=='volume' and d['point'] is None and not d.get('sure') and abs(x-d['x'])>abs(y-d['y']):d.update(kind='clip',zone='move') # Sideways moves the clip as before.
        d['sure']=True;self.propose(d,x,y,e.modifiers())
    def tip(self,x,y,key):
        if x<HEAD:
            for t,(top,n) in self.rows().items():
                for name,r in self.buttons(t,top,n).items():
                    if r.contains(int(x),int(y)):return {'lock':'Lock or unlock '+t,'mute':('Hide or show ' if t[0]=='V' else 'Mute or unmute ')+t,'solo':'Solo '+t,'record':('Stop recording on ' if self.app.recorder.active and self.app.recorder.job['track']==t else 'Record your voice on ')+t}[name]
            for t,(top,n) in self.rows().items():
                if top<=y<top+21 and x<49:return ('Show or hide keyframe lanes of '+t) if x>=32 else f'Use {t} as the target for insert, overwrite, lift and extract'
            return 'Right-click for track options. Drag a lower edge to resize, with Shift for all tracks.' if y>RULER else ''
        if any(r.contains(int(x),int(y)) for r,*_ in self.points):return 'Drag to move this keyframe. Right-click for easing or to delete it.'
        fade=self.fade_at(x,y)
        if fade:return ('Fade in' if fade[1]=='fadeIn' else 'Fade out')+f': {fade[0][fade[1]]} frames. Drag to change it.'
        spot=self.line_at(x,y)
        if spot:return self.line_tip(*spot,x)
        if self.lane_at(x,y):return 'Double-click to add a keyframe with the value at this time.'
        c=next((v for v in self.app.p['clips'] if v['id']==key),None)
        if not c:return ''
        return f"{Path(self.app.p['media'][c['media']]['path']).name}\n{tc(c['at'],self.fps())} → {tc(c['at']+c['length'],self.fps())}   ({tc(c['length'],self.fps())})"
    def propose(self,d,x,y,mods):
        """Build the edit for the current mouse position and show it as a validated draft."""
        a=self.app;p=a.p;fps=self.fps()
        delta=round((x-d['x'])*fps/self.zoom);reach=self.reach();self.guide=None
        snapping=a.snap and not mods & Qt.ControlModifier
        if d['kind']=='key':
            to=d['at']+delta
            if snapping:s,self.guide=snap_offset(snap_edges(p,(),(a.f,)),(to,),reach);to+=s
            ops=[dict(action='key_move',id=d['id'],key=d['name'],at=d['at'],to=to)] if to!=d['at'] else [];self.hint=tc(max(0,to),fps)
        elif d['kind']=='volume':ops=self.pull_line(d,x,y,mods)
        elif d['kind']=='fade':
            c=next(v for v in p['clips'] if v['id']==d['id']);first=d['name']=='fadeIn';other=c['fadeOut' if first else 'fadeIn'];n=max(0,min(LIMITS['fadeIn'][1],c['length']-other,c[d['name']]+(delta if first else -delta)))
            ops=[dict(action='set',id=c['id'],key=d['name'],value=n)] if n!=c[d['name']] else [];self.hint=f"Fade {'in' if first else 'out'} {n} frames"
        elif d['kind']=='asset':
            v=d['item'];zone=d['zone'];edges=snap_edges(p,(),(a.f,))
            points={'left':(v['at']+delta,),'right':(v['at']+v['length']+delta,),'move':(v['at']+delta,v['at']+delta+v['length'])}[zone]
            if snapping:s,self.guide=snap_offset(edges,points,reach);delta+=s
            if zone=='left':delta=max(-v['at'],min(v['length']-1,delta));props=dict(at=v['at']+delta,length=v['length']-delta)
            elif zone=='right':props=dict(length=max(1,v['length']+delta))
            else:props=dict(at=max(0,v['at']+delta))
            ops=[dict(action=d['type'],id=v['id'],mode='set',properties=props)];self.hint=tc(props.get('at',v['at']+props.get('length',0)),fps)
        else:
            c=next(v for v in p['clips'] if v['id']==d['id']);mode=a.trim_mode;zone=d['zone']
            if a.magnetic and zone!='move' and not mode:mode='ripple_trim'
            mate=paired(p,c);own={c['id']}|({mate['id']} if mate else set())
            if mode in ('slip','slide','roll'):ops=[dict(action=mode,id=c['id'],delta=-delta if mode=='slip' else delta)];self.hint=f'{mode.title()} {delta:+} frames'
            elif mode=='rate':
                n=max(1,c['length']+delta);t=c.get('timing',[0,0,0,False,False,False])
                ops=[dict(action='retime',id=c['id'],length=n,reverse=t[3],pitch=t[5])];self.hint=f"Duration {tc(n,fps)}"
            elif zone!='move' or mode=='ripple_trim':
                left=zone=='left';edge=c['at'] if left else c['at']+c['length']
                if snapping:s,self.guide=snap_offset(snap_edges(p,own,(a.f,)),(edge+delta,),reach);delta+=s
                delta=self.limit(p,c,mate,left,delta,own,mode=='ripple_trim')
                if mode=='ripple_trim':ops=[dict(action=mode,id=c['id'],side='left' if left else 'right',delta=delta if left else -delta)]
                else:ops=[dict(action='trim',id=c['id'],left=delta if left else 0,right=0 if left else -delta)]
                self.hint=f'{delta:+} frames   •   {tc(c["length"]+(-delta if left else delta),fps)}'
            else:ops=self.moving(d,c,mate,own,delta,y,mods,snapping,reach)
        try:self.draft=edit(p,ops) if ops else None;d['ok']=True
        except ValueError as exc:self.hint=str(exc);d['ok']=False
        self.sync()
        if self.draft and d.get('zone') in ('left','right') and d['kind']=='clip' and not a.play.running:
            # Show the frame at the edge being trimmed.
            v=next((v for v in self.draft['clips'] if v['id']==d['id']),None)
            if v:a.play.request(self.draft,v['at'] if d['zone']=='left' else v['at']+v['length']-1,640)
    def limit(self,p,c,mate,left,delta,own,ripple):
        """Clamp a trim to source handles and neighboring clips."""
        still=p['media'][c['media']]['kind']=='image';timing=c.get('timing')
        first=timing[0] if timing else 0;last=first+timing[2] if timing else p['media'][c['media']]['frames']
        if left:
            low=-c['at'] if not ripple else -10**7
            if not still:low=max(low,first-c['start'])
            if not ripple:
                for v in (c,mate):
                    if v:low=max(low,max((o['at']+o['length'] for o in p['clips'] if o['track']==v['track'] and o['id'] not in own and o['at']+o['length']<=v['at']),default=0)-v['at'])
            return max(low,min(c['length']-1,delta))
        high=10**7 if still else last-c['start']-c['length']
        if not ripple:
            for v in (c,mate):
                if v:high=min(high,min((o['at'] for o in p['clips'] if o['track']==v['track'] and o['id'] not in own and o['at']>=v['at']+v['length']),default=10**9)-v['at']-v['length'])
        return max(1-c['length'],min(high,delta))
    def moving(self,d,c,mate,own,delta,y,mods,snapping,reach):
        a=self.app;p=a.p;chosen=a.selection()
        links={v['link'] for v in p['clips'] if v['id'] in chosen and v.get('link')}
        group=[v for v in p['clips'] if v['id'] in chosen or v.get('link') in links]
        ids={v['id'] for v in group};low=min(v['at'] for v in group)
        delta=max(-low,delta)
        if snapping:
            s,self.guide=snap_offset(snap_edges(p,ids,(a.f,)),[n for v in group for n in (v['at']+delta,v['at']+v['length']+delta)],reach)
            delta=max(-low,delta+s)
        overlay=bool(mods & Qt.AltModifier) and all(v['track'][0]=='A' for v in group)
        self.hint=f"{tc(c['at']+delta,self.fps())}   {delta:+}"
        if ids-own:return [dict(action='shift_group',ids=list(ids),delta=delta,overlap=overlay)] if delta else None
        t=self.track_at(y,c['track'][0]);at=c['at']+delta
        if t in p.get('locked',[]):t=c['track']
        if not overlay:
            # Slide to the closest gap that holds the clip and its linked sound.
            from engine.project import counterpart
            for _ in range(4):
                place=free_start(p,t,at,c['length'],own);other=place
                if mate and t==c['track']:other=free_start(p,mate['track'],place,mate['length'],own)
                elif mate:
                    q=counterpart(p,mate,t,place,mate['length'],own);other=free_start(p,q,place,mate['length'],own)
                at=other
                if place==other:break
            if at!=c['at']+delta:self.guide=None
        self.hint=f'{t}   {tc(at,self.fps())}'
        return [dict(action='move',id=c['id'],track=t,at=at,overlap=overlay)] if at!=c['at'] or t!=c['track'] else None
    def cancel(self):
        if not self.drag and not self.incoming:return False
        self.drag=self.draft=self.guide=self.marquee=None;self.incoming=[];self.hint='';self.update()
        self.app.display(self.app.f);return True
    def mouseReleaseEvent(self,e):
        d,draft=self.drag,self.draft
        self.drag=self.draft=self.guide=self.marquee=None;hint,self.hint=self.hint,''
        if not d:return
        if d['kind']=='marquee' and not d['moved']:
            self.app.select(None);self.app.seek(self.frame(d['x']))
        elif d['kind'] in ('clip','asset','key','fade','volume') and d['moved']:
            if draft and d.get('ok') and draft!=self.app.p:self.app.commit(draft)
            else:
                if d.get('ok') is False:self.app.notify(hint)
                self.app.display(self.app.f)
        elif d['kind']=='volume' and e.modifiers() & Qt.AltModifier and d['point'] is None:self.add_volume_key(next(c for c in self.app.p['clips'] if c['id']==d['id']),d['at'])
        elif d['kind'] in ('clip','volume') and len(self.app.selection())>1 and not e.modifiers() & (Qt.ControlModifier|Qt.ShiftModifier) and not self.app.trim_mode:self.app.select(d['id'])
        self.update()
    def mouseDoubleClickEvent(self,e):
        x,y=e.position().toTuple()
        spot=self.lane_at(x,y) if x>=HEAD else None
        if spot:
            c,name,f=spot;self.cancel()
            if not c:return
            if not name:return self.app.notify('Set a first keyframe with the diamond beside a value in Properties.')
            self.app.select(c['id']);self.app.seek(f)
            if not any(k==c['id'] and n==name and g==f for _,k,n,g in self.points):self.app.keyframe(name)
            return
        for r,kind,_,item in reversed(self.assets):
            if kind=='layer' and r.contains(int(x),int(y)):
                self.cancel()
                if item['kind']=='Text':self.edit_title(item,r)
                else:self.app.panels.open(self.app.prop)
                return
        key,_=self.hit(x,y)
        if key:self.app.panels.open(self.app.prop)
    def edit_title(self,item,r):
        """Type directly on the title bar. Enter or leaving the field applies the text."""
        field=self.field=QLineEdit(item['text'].replace('\n',' / '),self)
        left=max(HEAD,r.left());field.setGeometry(left,r.top()-3,max(160,min(420,r.right()-left)),LANE+6);field.show();field.setFocus();field.selectAll()
        def finish(keep):
            if self.field is not field:return
            self.field=None;text=field.text().replace(' / ','\n');field.hide();field.deleteLater()
            if keep and text and text!=item['text']:self.app.apply([dict(action='layer',mode='set',id=item['id'],properties=dict(text=text))])
            self.app.setFocus()
        field.editingFinished.connect(lambda:finish(True))
        QShortcut(QKeySequence(Qt.Key_Escape),field,lambda:finish(False),context=Qt.WidgetShortcut)
    def layer_menu(self,item):
        a=self.app;menu=QMenu(self);inside=item['at']<a.f<item['at']+item['length']
        if item['kind']=='Text':menu.addAction('Edit text…',lambda:self.edit_title(item,next(r for r,k,_,v in self.assets if k=='layer' and v['id']==item['id'])))
        menu.addAction('Split at playhead',a.split).setEnabled(inside)
        menu.addAction('Hide' if item['enabled'] else 'Show',a.canvas.toggle);menu.addAction('Bring forward',lambda:a.canvas.move(1));menu.addAction('Send backward',lambda:a.canvas.move(-1))
        menu.addAction('Show all layers' if a.alone==item['id'] else 'Show only this layer',lambda:a.isolate(None if a.alone==item['id'] else item['id']))
        
        if item['kind'] not in ('Group','Camera','Adjustment'):
            from engine.art import PLACES
            move=menu.addMenu('Move here at the playhead');move.setEnabled(item['at']<=a.f<item['at']+item['length'])
            for place in PLACES:move.addAction(place.capitalize(),lambda place=place:a.apply([dict(action='layer',mode='layouts',id=item['id'],stops=[dict(at=a.f,place=place)],keep=True)]))
        menu.addAction('Save as an asset…',a.assets.save_layer);menu.addSeparator();menu.addAction('Delete',a.delete);return menu
    def contextMenuEvent(self,e):
        self.cancel();x,y=e.pos().toTuple();a=self.app
        if x<HEAD and y>=RULER:return self.track_menu(self.track_at(y),e.globalPos())
        for r,key,name,f in self.points:
            if r.contains(x,y):a.select(key);return self.key_menu(key,name,f).exec(e.globalPos())
        for r,kind,_,item in reversed(self.assets):
            if kind=='layer' and r.contains(x,y):
                a.canvas.selected=item['id'];a.canvas.refresh();a.pick_layer();return self.layer_menu(item).exec(e.globalPos())
        spot=self.line_at(x,y)
        if spot and spot[1] is not None:a.select(spot[0]['id']);return self.key_menu(spot[0]['id'],'gain',spot[1]).exec(e.globalPos())
        key,_=self.hit(x,y)
        if key and key not in a.selection():a.select(key)
        self.clip_menu(key,self.frame(x),self.track_at(y)).exec(e.globalPos())
    def key_menu(self,key,name,f):
        a=self.app;menu=QMenu(self);c=next(c for c in a.p['clips'] if c['id']==key);at=f-c['at']+c['start'];now=c.get('ease',{}).get(name,{}).get(str(at),'Linear')
        menu.addAction('Go to this keyframe',lambda:a.seek(f));menu.addAction('Delete keyframe',lambda:a.apply([dict(action='keyframe',id=key,key=name,at=f,value=None)]))
        if name in transform.KEYABLE:
            curves=menu.addMenu('Easing')
            for ease in motion.EASES:
                act=curves.addAction(ease,lambda ease=ease:a.apply([dict(action='ease',id=key,property=name,frame=at,ease=ease)]));act.setCheckable(True);act.setChecked(ease==now)
        return menu
    def clip_menu(self,key,f,track=None):
        a=self.app;menu=QMenu(self);c=a.current() if key else None
        def add(text,fn,on=True,short=''):
            act=menu.addAction(text+('\t'+short if short else ''));act.setEnabled(bool(on));act.triggered.connect(lambda *_:fn());return act
        if c:
            video=c['track'][0]=='V'
            add('Cut',a.cut,short='Ctrl+X');add('Copy',a.copy,short='Ctrl+C')
        add('Paste at playhead',a.paste,a.clipboard,'Ctrl+V')
        if not c:
            add('Paste here',lambda:a.paste(f),a.clipboard)
            hole=a.gap_at(self.track_at(self.mapFromGlobal(self.cursor().pos()).y()) if track is None else track,f);add('Close this gap',lambda:a.close_gap(hole),hole);add('Close all gaps',a.close_gaps,a.p['clips'])
            menu.addSeparator();add('Add title here',lambda:(a.seek(f),a.texts_panel.add('Title')));add('Add marker here',lambda:(a.seek(f),a.marker()));add('Add video track',lambda:a.add_track('V'));add('Add audio track',lambda:a.add_track('A'))
            menu.addSeparator();add('Select all',a.select_all,a.p['clips'],'Ctrl+A');add('Fit sequence',self.fit,short='\\');return menu
        add('Duplicate',a.duplicate,short='Ctrl+D');menu.addSeparator()
        inside=c['at']<a.f<c['at']+c['length']
        add('Split at playhead',a.split,inside,'Ctrl+K')
        add('Delete',a.delete,short='Delete');add('Ripple delete',lambda:a.op('ripple'),len(a.selection())<2 or bool(c.get('link')),'Shift+Delete')
        menu.addSeparator()
        if t_audio:=(c['track'][0]=='V' and a.p['media'][c['media']]['audio']):add('Separate audio',lambda:(a.select(key),a.separate_audio()))
        if a.p['media'][c['media']]['audio'] and (c['track'][0]=='A' or c.get('link')):add('Strip Silence…',a.remove_silence)
        add('Unlink video and audio' if c.get('link') else 'Link matching video and audio',a.link,short='Ctrl+L')
        add('Speed and duration…',a.speed_dialog,a.p['media'][c['media']]['kind']!='image','Ctrl+R')
        if video:
            add('Freeze frame at playhead',lambda:a.op('retime',length=c['length'],freeze=True,at=a.f),inside and a.p['media'][c['media']]['kind']=='video')
            fit=menu.addMenu('Frame fit')
            for name,mode in (('Fit inside frame','fit'),('Fill frame','fill'),('Original size','original')):fit.addAction(name,lambda m=mode:a.bulk(do='set',properties=dict(fit=m)))
            add('Reset transform',lambda:a.bulk(do='reset',parts=['transform']))
        menu.addSeparator()
        add('Copy attributes',a.copy_look,short='Ctrl+Alt+C');add('Paste attributes',a.paste_look,a.copied,'Ctrl+Alt+V');add('Paste selected attributes…',lambda:a.paste_look(True),a.copied)
        n=len(a.selection());effects=menu.addMenu('Effects on '+(f'{n} clips' if n>1 else 'this clip'))
        effects.addAction('Turn off all',lambda:a.bulk(do='enable',enabled=False));effects.addAction('Turn on all',lambda:a.bulk(do='enable',enabled=True));effects.addAction('Remove all',lambda:a.bulk(do='remove'))
        effects.addAction('Copy',a.copy_look);act=effects.addAction('Paste',lambda:a.paste_look(parts=['effects','color','sound']));act.setEnabled(bool(a.copied))
        effects.addSeparator();effects.addAction('Save as preset…',lambda:a.save_look())
        presets=effects.addMenu('Apply preset');names=a.look_presets();presets.setEnabled(bool(names));gone=effects.addMenu('Delete preset');gone.setEnabled(bool(names))
        for name in names:presets.addAction(name,lambda name=name:a.apply_look(name));gone.addAction(name,lambda name=name:a.drop_look(name))
        cuts=menu.addMenu('Transition at the start of '+(f'{n} clips' if n>1 else 'this clip'))
        from engine.transitions import NAMES
        for name in NAMES:cuts.addAction(name,lambda name=name:a.bulk(do='add',name=name))
        cuts.addSeparator();cuts.addAction('Remove',lambda:a.bulk(do='remove',parts=['transition']))
        if any(v['track'][0]=='A' for v in a.chosen()):self.volume_menu(menu,c,f)
        label=menu.addMenu('Color label');label.addAction('Default',lambda:a.label(None))
        for name in LABELS:
            chip=QPixmap(12,12);chip.fill(QColor(COLORS[name]));label.addAction(QIcon(chip),name.title(),lambda n=name:a.label(n))
        add('Show in media library',a.match)
        return menu
    def scale_waves(self):self.decibels=not self.decibels;self.app.settings.setValue('wave_db',self.decibels);self.update()
    def track_menu(self,t,pos):
        a=self.app;menu=QMenu(self);p=a.p
        def flag(text,on,fn):
            act=menu.addAction(text);act.setCheckable(True);act.setChecked(on);act.triggered.connect(lambda *_:fn())
        flag('Lock '+t,t in p.get('locked',[]),lambda:a.lock(t))
        flag('Hide track' if t[0]=='V' else 'Mute track',t in p['mute'],lambda:a.mute(t))
        if t[0]=='A':flag('Solo track',t in p.get('solo',[]),lambda:a.op('track',track=t,mode='solo'))
        if t[0]=='A':menu.addAction('Record voice-over here',lambda:a.recorder.begin(t))
        menu.addSeparator()
        menu.addAction('Rename…',lambda:a.rename_track(t));menu.addAction('Add video track',lambda:a.add_track('V'));menu.addAction('Add audio track',lambda:a.add_track('A'))
        menu.addAction('Move up',lambda:a.op('track',track=t,mode='up'));menu.addAction('Move down',lambda:a.op('track',track=t,mode='down'))
        remove=menu.addAction('Remove empty track',lambda:a.op('track',track=t,mode='remove'));remove.setEnabled(t not in ('V1','A1') and not any(c['track']==t for c in p['clips']))
        flag('Show keyframe lanes',t in self.open,lambda:self.show_keys(t))
        if t[0]=='A':flag('Waveforms in decibels',self.decibels,self.scale_waves);flag('Waveforms follow the clip volume',self.louder,lambda:self.flip('louder','wave_gain'));flag('Volume line on clips',self.line,lambda:self.flip('line','volume_line'))
        size=menu.addMenu('Track height')
        for name,n in (('Small',32),('Medium',46),('Large',84)):size.addAction(name,lambda n=n:self.set_height(n,t));
        size.addAction('Medium for all tracks',lambda:self.set_height(46))
        menu.exec(pos)
    # Drops --------------------------------------------------------------
    def dragEnterEvent(self,e):
        m=e.mimeData()
        if m.hasFormat(ASSET_MIME) or m.hasFormat(EFFECT_MIME) or m.hasFormat(MEDIA_MIME) or m.hasFormat(RANGE_MIME) or m.hasUrls():e.acceptProposedAction()
    def dragMoveEvent(self,e):
        x,y=e.position().toTuple();a=self.app;m=e.mimeData()
        self.incoming=[]
        if m.hasFormat(RANGE_MIME) and x>=HEAD:
            v=json.loads(bytes(m.data(RANGE_MIME)));spot=landing(a.p,v['media'],self.track_at(y),self.snapped(self.frame(x),set()),v['length'],v.get('part') or self.wanted(e)) if v['media'] in a.p['media'] else None
            if spot:self.incoming=[(t,spot[2],v['length']) for t in spot[:2] if t]
        if m.hasFormat(MEDIA_MIME) and x>=HEAD:
            draft=a.p
            for key in json.loads(bytes(m.data(MEDIA_MIME))):
                if key not in a.p['media']:continue
                at=self.incoming[-1][1]+self.incoming[-1][2] if self.incoming else self.snapped(self.frame(x),set())
                spot=landing(draft,key,self.track_at(y),at,part=self.wanted(e) if draft['media'][key]['audio'] else None)
                if not spot:continue
                n=a.p['media'][key]['frames']
                self.incoming+=[(t,spot[2],n) for t in spot[:2] if t]
        QWidget.update(self);e.acceptProposedAction()
    def wanted(self,e):
        """Alt while dropping means: only the sound."""
        return 'audio' if e.modifiers()&Qt.AltModifier else None
    def dragLeaveEvent(self,e):self.incoming=[];QWidget.update(self)
    def dropEvent(self,e):
        a=self.app;m=e.mimeData();x,y=e.position().toTuple();self.incoming=[]
        if m.hasFormat(MEDIA_MIME):
            a.place([k for k in json.loads(bytes(m.data(MEDIA_MIME)))],self.track_at(y),self.snapped(self.frame(x),set()),part=self.wanted(e));e.acceptProposedAction()
        elif m.hasFormat(RANGE_MIME):v=json.loads(bytes(m.data(RANGE_MIME)));a.place_range(v|dict(part=v.get('part') or self.wanted(e)),self.track_at(y),self.snapped(self.frame(x),set()));e.acceptProposedAction()
        elif m.hasUrls():
            a.import_files([u.toLocalFile() for u in m.urls() if u.isLocalFile()],(self.track_at(y),self.snapped(self.frame(x),set())));e.acceptProposedAction()
        elif m.hasFormat(EFFECT_MIME):
            key,_=self.hit(x,y)
            if key:a.effects_browser.add(bytes(m.data(EFFECT_MIME)).decode(),key);e.acceptProposedAction()
            else:a.notify('Drop an effect on a clip.')
        elif m.hasFormat(ASSET_MIME):
            key,_=self.hit(x,y);a.assets.use(bytes(m.data(ASSET_MIME)).decode(),at=self.snapped(self.frame(x),set()),clip=key);e.acceptProposedAction()
        self.update()

class Overview(QScrollBar):
    """Horizontal scrollbar that maps the whole sequence. Drag an end to zoom."""
    def __init__(self,timeline):
        super().__init__(Qt.Horizontal)
        self.timeline=timeline;self.grip=None
        self.setFixedHeight(20);self.setMinimumWidth(120);self.setMouseTracking(True)
        self.setAccessibleName('Timeline overview and scrollbar')
        self.setToolTip('Drag to scroll, drag an end to zoom, double-click to fit the sequence')
    def span(self):
        total=self.maximum()+self.pageStep()
        length=max(28,min(self.width(),round(self.width()*self.pageStep()/max(total,1))))
        start=round((self.width()-length)*self.value()/max(1,self.maximum()))
        return start,start+length
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        left,right=self.span();t=self.timeline;data=t.app.p
        p.fillRect(self.rect(),QColor('#161723'))
        total=max(1,(self.maximum()+self.pageStep())*t.fps()/t.zoom);k=self.width()/total
        ids=tracks(data);line=max(1,(self.height()-6)/max(1,len(ids)))
        for c in data['clips']:
            p.fillRect(QRectF(c['at']*k,3+ids.index(c['track'])*line,max(1,c['length']*k),max(1,line-.5)),QColor('#6a57c4' if c['track'][0]=='V' else '#2c8a80'))
        r=t.app.recorder
        if r.active and r.take and r.job['track'] in ids:p.fillRect(QRectF(r.job['at']*k,3+ids.index(r.job['track'])*line,max(1,(r.frame()-r.job['at'])*k),max(1,line-.5)),QColor('#d83a57'))
        p.fillRect(QRectF(t.app.f*k,0,1.5,self.height()),QColor('#e6c9ff'))
        p.setBrush(QColor(190,160,255,50));p.setPen(QPen(QColor('#a98be0'),1.2));p.drawRoundedRect(QRectF(left+.5,1,right-left-1,self.height()-2),4,4)
        p.setPen(QPen(QColor('#d8c4ff'),1.4))
        for j in (left+5,left+8,right-6,right-9):p.drawLine(j,6,j,self.height()-7)
    def mousePressEvent(self,e):
        x=e.position().x();a,b=self.span()
        if x<a or x>b:
            self.setValue(round(self.maximum()*(x-(b-a)/2)/max(1,self.width()-(b-a))));a,b=self.span()
            self.grip=('pan',x,self.value(),a,b,self.timeline.zoom);return
        self.grip=('left' if x-a<12 else 'right' if b-x<12 else 'pan',x,self.value(),a,b,self.timeline.zoom)
    def mouseMoveEvent(self,e):
        x=e.position().x();a,b=self.span()
        if self.grip is None:
            self.setCursor(Qt.SizeHorCursor if abs(x-a)<12 or abs(x-b)<12 else Qt.OpenHandCursor);return
        side,x0,pos,a,b,z=self.grip
        if side=='pan':
            self.setValue(pos+round((x-x0)*self.maximum()/max(1,self.width()-(b-a))));return
        delta=(x-x0)*(1 if side=='left' else -1)
        factor=math.exp(min(12,max(-12,delta*3/max(60,b-a))))
        t=self.timeline
        t.zoom=min(t.bounds()[1],max(t.fit_zoom(),z*factor));t.sync()
        edge=t.view() if side=='left' else 0
        self.setValue(round((pos+edge)*t.zoom/z-edge));self.update()
    def mouseReleaseEvent(self,e):self.grip=None
    def mouseDoubleClickEvent(self,e):self.timeline.fit()
