"""The volume line on sound clips, and volume fields in decibels."""
import math,re
import numpy as np
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *
from engine import volume

class GainBox(QDoubleSpinBox):
    """Holds percent like the project does, but shows and reads decibels."""
    def __init__(self):super().__init__(minimum=0,maximum=volume.MOST,decimals=4)
    def textFromValue(self,v):return volume.text(v)
    def number(self,text):
        s=text.strip().replace('−','-').replace(',','.').lower()
        if s in ('mute','-inf','off'):return 0
        m=re.fullmatch(r'([+-]?\d*\.?\d+)\s*(db|%)?',s)
        if not m:return None
        v=float(m[1]);return min(volume.MOST,max(0,v)) if m[2]=='%' else volume.percent(v)
    def valueFromText(self,text):
        # Leaving the field without a change keeps the exact value.
        if text==self.textFromValue(self.value()):return self.value()
        v=self.number(text);return self.value() if v is None else v
    def validate(self,text,pos):return (QValidator.Acceptable if self.number(text) is not None else QValidator.Intermediate,text,pos)
    def fixup(self,text):return self.textFromValue(self.value())
    def stepBy(self,n):self.setValue(volume.percent(max(volume.LOW,round(volume.decibels(self.value() or .1),1)+n)))
    def stepEnabled(self):return QAbstractSpinBox.StepUpEnabled|QAbstractSpinBox.StepDownEnabled

class VolumeLine:
    """Part of the timeline. The line shows the volume the mixer uses. Drags are validated drafts like all others."""
    def setup_volume(self):s=self.app.settings;self.line=s.value('volume_line',True,type=bool);self.louder=s.value('wave_gain',True,type=bool)
    def flip(self,name,key):setattr(self,name,not getattr(self,name));self.app.settings.setValue(key,getattr(self,name));self.update()
    def line_space(self,c,r):
        """Top and height of the area for the line, or nothing where it would only be in the way."""
        if not self.line or c['track'][0]!='A' or c.get('part')=='video' or r.width()<30:return None
        top=r.y()+17;n=r.bottom()-top
        return (top+2,n-5) if n>=15 else None
    def line_y(self,space,v):
        """0 dB lies at a third. Above are 24 dB, below 60 dB with more room near 0."""
        db=max(volume.LOW,min(volume.HIGH,volume.decibels(v)));return space[0]+space[1]*(.35*(1-db/volume.HIGH) if db>=0 else .35+.65*(db/volume.LOW)**.7)
    def line_keys(self,c,space):
        """Keyframes of the volume: frame on the timeline and place."""
        out=[]
        for k,v in c.get('keys',{}).get('gain',{}).items():
            f=int(k)-c['start']+c['at']
            if c['at']<=f<c['at']+c['length']:out.append((f,QPointF(self.x(f),self.line_y(space,v))))
        return out
    def paint_line(self,p,c,rect,selected,head):
        space=self.line_space(c,rect)
        if not space:return
        left=max(head,rect.x());right=min(self.width(),rect.right());keys=self.line_keys(c,space);moving=bool(c.get('keys',{}).get('gain'))
        if right<=left:return
        p.save();p.setRenderHint(QPainter.Antialiasing);xs=np.unique([*range(left,right,3),right,*(at.x() for _,at in keys if left<=at.x()<=right)]) if moving else np.array([left,right])
        line=QPolygonF([QPointF(float(x),self.line_y(space,float(v))) for x,v in zip(xs,volume.value(c,(xs-rect.x())*self.fps()/self.zoom))]);mute=not moving and c['gain']<=0
        p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor(9,20,26,215),4.2));p.drawPolyline(line);p.setPen(QPen(QColor('#ff7d8d' if mute else '#ffd84d' if selected else '#ffe9a0'),1.9,Qt.DashLine if mute else Qt.SolidLine));p.drawPolyline(line)
        p.setPen(QPen(QColor('#14151f'),1));p.setBrush(QColor('#ffffff' if selected else '#ffe08a'))
        for _,at in keys:p.drawEllipse(at,3.6,3.6)
        if not moving and c['gain']!=100 and rect.width()>90:
            label=volume.text(c['gain']);n=p.fontMetrics().ascent();y=self.line_y(space,c['gain']);y=y-4 if y-4-n>space[0]-4 else y+n+2;x=left+8
            p.setPen(QColor(10,14,20,200));p.drawText(QPointF(x+1,y+1),label);p.setPen(QColor('#fff4cf'));p.drawText(QPointF(x,y),label)
        p.restore()
    def line_at(self,x,y):
        """Clip and keyframe of the volume line below a point. Edges of the clip keep trimming."""
        a=self.app
        if a.razor or a.trim_mode or a.recorder.active:return None
        key,zone=self.hit(x,y);c=next((c for c in a.p['clips'] if c['id']==key),None);space=c and self.line_space(c,self.rects[key])
        if not space or c['track'] in a.p.get('locked',[]):return None
        near=min(((abs(x-at.x())+abs(y-at.y()),f) for f,at in self.line_keys(c,space)),default=None)
        if near and near[0]<=7:return c,near[1]
        return (c,None) if zone=='move' and abs(y-self.line_y(space,volume.value(c,(x-self.rects[key].x())*self.fps()/self.zoom)))<=4 else None
    def loud_text(self,c):
        waves=self.strips.waves(self.app.p['media'][c['media']]['path']);return volume.warning(volume.loudest(self.app.p,c,waves)) if waves else ''
    def line_tip(self,c,point,x):
        now=volume.value(c,(self.frame(x) if point is None else point)-c['at']);more=self.loud_text(c)
        return ('Volume key ' if point is not None else 'Volume ')+volume.text(now)+('. Drag up, down or sideways. Right-click to delete it.' if point is not None else '. Drag up or down, with Shift for fine steps. Alt+click adds a keyframe.')+('\n'+more if more else '')
    def press_line(self,c,point,x,y):
        a=self.app;local=max(0,min(c['length']-1,(self.frame(x) if point is None else point)-c['at']))
        if c['id']!=a.sel:a.select(c['id'],a.selection() if c['id'] in a.selection() else None)
        ids={v['id'] for v in volume.usable(a.p,a.selection())}|{c['id']};now=volume.value(c,local);waves=self.strips.waves(a.p['media'][c['media']]['path'])
        self.drag=dict(kind='volume',id=c['id'],ids=ids,at=c['at']+local,point=point,now=now,db=max(volume.LOW,volume.decibels(now)),sum=0.,turned=False,x=x,y=y,last=y,mouse=(x,y),moved=False,space=self.line_space(c,self.rects[c['id']]),peak=volume.loudest(a.p,c,waves) if waves else None)
    def pull_line(self,d,x,y,mods):
        """Operations for the current place of the mouse."""
        p=self.app.p;c=next(c for c in p['clips'] if c['id']==d['id']);low,high=volume.LOW-1,volume.HIGH # One step below −60 dB is Mute.
        d['turned']|=y!=d['last'];d['sum']+=(d['last']-y)*(.1 if mods & Qt.ShiftModifier else min(.5,high/(.35*d['space'][1])));d['last']=y
        d['sum']=max(low,min(high,d['db']+d['sum']))-d['db'];want=round(d['db']+d['sum'],1) # Turning back at the end answers at once.
        if abs(want)<.3 and not mods & Qt.ShiftModifier:want=0.
        v=volume.percent(want);by=max(volume.LOW,want)-d['db']
        if d['point'] is not None:
            shift=round((x-d['x'])*self.fps()/self.zoom) if abs(x-d['x'])>=4 or d.get('slid') else 0;to=max(c['at'],min(c['at']+c['length']-1,d['at']+shift));d['slid']=bool(shift)
            ops=[dict(action='key_move',id=c['id'],key='gain',at=d['at'],to=to)] if to!=d['at'] else []
            if d['turned']:ops.append(dict(action='keyframe',id=c['id'],key='gain',at=to,value=v))
            self.hint='Volume key   '+volume.text(v if d['turned'] else d['now']);return ops
        ops=[]
        for o in volume.change(p,d['ids'],by):
            if o['id']==c['id']:
                if v<=0:ops+=volume.fixed(p,{c['id']},0);continue
                if 'value' in o:o['value']=v
            ops.append(o)
        self.hint=volume.text(v)+(f'   {by:+.1f} dB on {len(d["ids"])} clips' if len(d['ids'])>1 else '')
        bad=volume.warning(d['peak']*10**(by/20)) if d['peak'] and v>0 else ''
        if bad:self.hint+='   ⚠ '+bad
        return ops
    def add_volume_key(self,c,f):
        f=max(c['at'],min(c['at']+c['length']-1,f));self.app.apply([dict(action='keyframe',id=c['id'],key='gain',at=f,value=round(volume.value(c,f-c['at']),4))])
    def volume_menu(self,menu,c,f):
        """Entries for all selected sound clips."""
        a=self.app;ids=[v['id'] for v in volume.usable(a.p,a.selection())];sub=menu.addMenu('Volume');sub.setEnabled(bool(ids));keyed=[v['id'] for v in volume.usable(a.p,ids) if v.get('keys',{}).get('gain')]
        def ask():
            v,ok=QInputDialog.getDouble(a,'Change volume','Louder or quieter by this many dB'+(f', for {len(ids)} clips' if len(ids)>1 else ''),3,-84,84,1)
            if ok and v:a.apply(volume.change(a.p,ids,v))
        def exact():
            v,ok=QInputDialog.getDouble(a,'Set volume','Volume in dB, from −60 to +24. 0 is the original level.',0,-60,24,1)
            if ok:a.apply(volume.fixed(a.p,ids,volume.percent(v)))
        sub.addAction('Reset to 0 dB',lambda:a.apply(volume.fixed(a.p,ids,100)));sub.addAction('Louder or quieter by…',ask);sub.addAction('Set to an exact value…',exact);sub.addAction('Mute',lambda:a.apply(volume.fixed(a.p,ids,0)));sub.addAction('Lower until nothing is too loud',lambda:self.tame(ids))
        sub.addSeparator();sub.addAction('Add a volume keyframe here',lambda:self.add_volume_key(c,f)).setEnabled(c['id'] in ids and c['at']<=f<c['at']+c['length'])
        sub.addAction('Remove volume keyframes',lambda:a.apply([dict(action='automation',id=k,property='gain',keys={}) for k in keyed])).setEnabled(bool(keyed));return sub
    def tame(self,ids):
        a=self.app;ops=[];wait=0
        for c in volume.usable(a.p,ids):
            waves=self.strips.waves(a.p['media'][c['media']]['path']);top=volume.loudest(a.p,c,waves) if waves else None
            if top is None:wait+=waves is not False
            elif top>1:ops+=volume.change(a.p,{c['id']},-20*math.log10(top)-1)
        if ops:a.apply(ops)
        a.notify('The sound is still being read. Try again in a moment.' if wait else f'Lowered {len(ops)} clip{"s" if len(ops)>1 else ""} to −1 dB at the loudest place.' if ops else 'Nothing is too loud here.')
