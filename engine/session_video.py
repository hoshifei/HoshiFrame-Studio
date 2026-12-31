"""A video of a recorded editing session. Everything is drawn from the recorded project states: the real picture of
each state, its timeline and the cursor of whoever made the change. The screen is never captured."""
import math,os
from fractions import Fraction
from pathlib import Path
import av
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QColor,QFont,QImage,QLinearGradient,QPainter,QPen,QPolygonF
from .activity import describe,clean
from .project import end,tracks
from .timing import rate

SIZES={'1280x720':(1280,720),'1920x1080':(1920,1080),'720x1280':(720,1280),'1080x1920':(1080,1920),'1080x1080':(1080,1080)};SPEEDS=(1,2,5,20);LONGEST=600
COLORS=['#ff8fc7','#58d8d0','#ffc061','#8fb4ff','#a4e06a','#ff9b7a','#d79bff'];TRAVEL,ACT=.45,.55
OPENING=2.6
def options(**given):
    """Checked settings. Showcase explains each step, clean shows only picture, timeline and cursor."""
    o=dict(mode='showcase',size='1920x1080',fps=30,speed=2,first=1,last=None,ending=4,people=True)|{k:v for k,v in given.items() if v is not None}
    if set(o)-{'mode','size','fps','speed','first','last','excerpts','opening','ending','result_start','timeline','cursor','people','captions','trails','names','files','code'}:raise ValueError('Unknown setting for a session video.')
    show=o['mode']=='showcase'
    o.setdefault('timeline',True);o.setdefault('cursor',True)
    if 'result_start' in o and (type(o['result_start']) not in (int,float) or not 0<=o['result_start']<=1e7):raise ValueError('Use a nonnegative result_start in seconds.')
    for k in ('captions','trails','names','files','code'):o.setdefault(k,show)
    if o['mode'] not in ('clean','showcase'):raise ValueError('mode is clean or showcase.')
    if o['size'] not in SIZES:raise ValueError('size is '+', '.join(SIZES)+'.')
    if o['fps'] not in (24,30,60):raise ValueError('fps is 24, 30 or 60.')
    if type(o.setdefault('opening',''))!=str or len(o['opening'])>80 or not o['opening'].isprintable():raise ValueError('opening is a title of up to 80 letters.')
    x=o.setdefault('excerpts',None)
    if x is not None and (not isinstance(x,list) or not 1<=len(x)<=20 or not all(isinstance(q,(list,tuple)) and len(q)==2 and all(type(n)==int for n in q) and 1<=q[0]<=q[1] for q in x) or any(a[1]>=b[0] for a,b in zip(x,x[1:]))):raise ValueError('excerpts is a list of [first, last] steps in order, such as [[1, 8], [40, 55]].')
    if o['speed'] not in SPEEDS:raise ValueError('speed is 1, 2, 5 or 20.')
    if type(o['ending']) not in (int,float) or not 0<=o['ending']<=60:raise ValueError('ending is 0 to 60 seconds of the finished result.')
    if any(type(o[k])!=bool for k in ('people','captions','trails','names','files','code','timeline','cursor')):raise ValueError('people, captions, trails, names and files are true or false.')
    return o
def plan(rec,o):
    """Steps with their start and length in seconds. Pauses are shortened, never invented."""
    n=len(rec.steps);parts=o.get('excerpts');first=parts[0][0] if parts else o['first'];last=parts[-1][1] if parts else o['last'] or n
    if not n:raise ValueError('Nothing was recorded in this session yet.')
    if type(first)!=int or type(last)!=int or not 1<=first<=last<=n:raise ValueError(f'Choose steps between 1 and {n}.')
    out=[];t=.8+(OPENING if o.get('opening') else 0)
    for i in range(first,last+1):
        s=rec.steps[i-1]
        if parts and not any(a<=i<=b for a,b in parts):continue
        if not o['people'] and not s['ai']:continue
        gap=rec.steps[i]['t']-s['t'] if i<n else 2;seconds=max(TRAVEL+ACT+.15 if o['speed']<5 else .5 if o['speed']==5 else .2,min(4.,max(1.2,gap))/o['speed']);out.append((i,t,seconds));t+=seconds
    if not out:raise ValueError('These steps contain no change of an agent.')
    if t+o['ending']>LONGEST:raise ValueError('This video would be longer than ten minutes. Choose fewer steps or a higher speed.')
    return out,t+.6
def ease(u):u=min(1.,max(0.,u));return u*u*(3-2*u)

class Scene:
    def __init__(self,rec,o):
        from .media import Render
        self.o=o;self.w,self.h=SIZES[o['size']];self.steps,self.edits=plan(rec,o);self.last_state=self.steps[-1][0];self.states={};want={i for i,*_ in self.steps}|{i-1 for i,*_ in self.steps}
        for i,p in enumerate(rec.states()):
            if i in want:self.states[i]=p
            if i>=self.last_state:break
        self.rec=rec;self.render=Render();self.render.eager=True;self.k=min(self.w,self.h)/720;self.shots={};self.at=None;self.trail=[]
        self.events={i:[v for v in describe(self.states[i-1],self.states[i])] for i,*_ in self.steps};self.span=max(1,max(end(p)/rate(p) for p in self.states.values()));self.rows=[]
        for p in self.states.values():
            for t in tracks(p):
                if t not in self.rows and any(c['track']==t for c in p['clips']):self.rows.append(t)
        self.rows=[t for t in sorted(self.rows,key=lambda t:(t[0]=='A',-int(t[1:]) if t[0]=='V' else int(t[1:])))][:8];self.lanes={};self.layers=self.pack()
        self.people=[];[self.people.append(rec.steps[i-1]['who']) for i,*_ in self.steps if rec.steps[i-1]['who'] not in self.people]
        k=self.k;pad=24*k;self.timeline=QRectF(pad,self.h*(.7 if self.w>=self.h else .68),self.w-2*pad,self.h*(.22 if o['captions'] else .26));top=pad+(34*k if o['captions'] else 0);self.stage=QRectF(pad,top,self.w-2*pad,self.timeline.top()-top-14*k)
        final=self.states[self.last_state]
        length=end(final)/rate(final)
        self.result_start=o.get('result_start',max(0,length-o['ending']))
        if self.result_start>length:raise ValueError('Result start is past the end.')
        if not o['timeline']:self.stage.setBottom(self.h-pad)
        self.total=self.edits+o['ending']
    def pack(self,most=6):
        """Rows for the layers, so those shown at the same time do not hide each other. Returns the number of rows."""
        room={}
        for p in self.states.values():
            for v in p.get('layers',[]):a,b=room.get(v['id'],(v['at'],v['at']+v['length']));room[v['id']]=(min(a,v['at']),max(b,v['at']+v['length']))
        rows=[]
        for k,(a,b) in room.items():
            n=next((i for i,r in enumerate(rows) if all(b<=c or a>=d for c,d in r)),None)
            if n is None:n=len(rows) if len(rows)<most else len(self.lanes)%most
            if n==len(rows):rows.append([])
            rows[n].append((a,b));self.lanes[k]=n
        return len(rows)
    def person(self,who):
        n=self.people.index(who);return (who if self.o['names'] else 'You' if who=='You' else f'Agent {n+1}'),QColor(COLORS[n%len(COLORS)])
    def picture(self,i,f):
        """The real frame of a state. Only a few stay in memory."""
        p=self.states[i];f=max(0,min(f,end(p)-1));key=(i,f)
        if key not in self.shots:
            a=p['w']/p['h'];w=min(self.stage.width(),self.stage.height()*a);im=self.render.picture(p,f,max(16,round(w/2)*2)).convert('RGBA');data=im.tobytes()
            if len(self.shots)>8:self.shots.pop(next(iter(self.shots)))
            self.shots[key]=(QImage(data,im.width,im.height,im.width*4,QImage.Format_RGBA8888),data)
        return self.shots[key][0]
    def area(self,v,p):
        """Rectangle of a clip or layer on the drawn timeline."""
        r=self.timeline;n=len(self.rows)+self.layers;h=r.height()/max(1,n);x=lambda f:r.x()+r.width()*f/rate(p)/self.span
        if v['what']=='clip':
            if v.get('track') not in self.rows:return None
            y=(self.rows.index(v['track'])+self.layers)*h
        elif v['what']=='layer':y=(self.layers-1-self.lanes.get(v.get('id'),0))*h # The front layer is on top.
        else:return None
        return QRectF(x(v['at']),r.y()+y+2,max(4,x(v['at']+v['length'])-x(v['at'])-1),h-4)
    def draw_timeline(self,g,p,f):
        k=self.k;r=self.timeline;g.setPen(Qt.NoPen);g.setBrush(QColor('#191a26'));g.drawRoundedRect(r.adjusted(-8*k,-8*k,8*k,8*k),8*k,8*k);font=QFont('Segoe UI');font.setPixelSize(round(12*k));g.setFont(font)
        for what,items in (('layer',p.get('layers',[])),('clip',p['clips'])):
            for c in items:
                q=self.area(dict(track=c.get('track'),at=c['at'],length=c['length'],what=what,id=c['id']),p)
                if not q:continue
                g.setBrush(QColor('#8a5fd0' if what=='layer' else '#4a4296' if c['track'][0]=='V' else '#1f6b65'));g.setPen(Qt.NoPen);g.drawRoundedRect(q,3*k,3*k)
                if self.o['files'] and q.width()>50*k and q.height()>14*k:
                    name=((c.get('text') if c.get('kind')=='Text' else '') or c.get('name') or c.get('kind') or '') if what=='layer' else p['media'][c['media']].get('name') or Path(p['media'][c['media']]['path']).stem
                    g.setPen(QColor('#e9e6ff'));g.drawText(q.adjusted(5*k,0,-3*k,0),Qt.AlignVCenter|Qt.AlignLeft,g.fontMetrics().elidedText(str(name).replace('\n',' '),Qt.ElideRight,int(q.width()-8*k)))
        x=r.x()+r.width()*f/rate(p)/self.span;g.setPen(QPen(QColor('#c79bff'),2*k));g.drawLine(QPointF(x,r.y()-6*k),QPointF(x,r.bottom()+6*k))
    def draw(self,t):
        """One finished frame at t seconds, as an RGB array. Call with rising times."""
        k=self.k;im=QImage(self.w,self.h,QImage.Format_RGB888);g=QPainter(im);g.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform|QPainter.TextAntialiasing)
        back=QLinearGradient(0,0,0,self.h);back.setColorAt(0,QColor('#15151f'));back.setColorAt(1,QColor('#0e0e16'));g.fillRect(0,0,self.w,self.h,back)
        now=next((s for s in reversed(self.steps) if s[1]<=t),None);over=t>=self.edits;mark=None;caption='';who=None
        if over:state=self.last_state;p=self.states[state];f=min(max(0,end(p)-1),round((self.result_start+t-self.edits)*rate(p)))
        elif not now:state=self.steps[0][0]-1;p=self.states[state];f=0
        else:
            i,a,n=now;row=self.rec.steps[i-1];who=row['who'];seen=[v for v in self.events[i] if v['kind']!='project' and (v.get('to') or v.get('was'))][:6];quick=n/(TRAVEL+ACT+.15) if n<TRAVEL+ACT+.15 else 1;travel,act=TRAVEL*quick,ACT*quick
            u=t-a;done=u>=travel+act*.5 or not seen;state=i if done else i-1;p=self.states[state];spot=next((v['to'] for v in seen if v.get('to')),None);f=min(max(0,end(p)-1),spot['at']+(round(spot['length']*.62) if any(v['kind']=='scene' for v in seen) else min(5,spot['length']-1))) if spot else 0
            texts=[v['text'] for v in self.events[i]];caption=(texts[0] if texts else 'Changed')+(f'   and {len(texts)-1} more' if len(texts)>1 else '');mark=(seen,u,travel,act,i)
        shot=self.picture(state,f);w=min(self.stage.width(),self.stage.height()*shot.width()/shot.height());h=w*shot.height()/shot.width();box=QRectF(self.stage.center().x()-w/2,self.stage.center().y()-h/2,w,h);g.drawImage(box,shot);g.setPen(QPen(QColor('#34354a'),1.5*k));g.setBrush(Qt.NoBrush);g.drawRect(box)
        if self.o['timeline']:self.draw_timeline(g,p,f)
        if mark and self.o['cursor'] and self.o['timeline']:self.draw_mark(g,mark,who)
        if mark and self.o['code']:self.draw_code(g,mark,who)
        if self.o['captions']:self.draw_words(g,caption,who,now,over)
        if self.o['opening'] and t<OPENING:self.draw_opening(g,t)
        g.end();v=np.frombuffer(im.constBits(),np.uint8).reshape(self.h,im.bytesPerLine())[:,:self.w*3].reshape(self.h,self.w,3).copy();return v
    def draw_code(self,g,mark,who):
        """The lines of a 3D scene that this step changed. They come from the recorded texts and appear one by one."""
        seen,u,travel,act,i=mark;v=next((v for v in seen if v['kind']=='scene' or v['what']=='layer' and v['kind']=='create'),None)
        if not v:return
        text=lambda p:next((x['scene'] for x in p.get('layers',[]) if x['id']==v['id'] and x['kind'] in ('3D Scene','2D Graphic')),'')
        import difflib
        a,b=text(self.states[i-1]).split('\n'),text(self.states[i]).split('\n');rows=[]
        if b==['']:return
        for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
            if tag=='equal':continue
            rows+=[('-',i+1,r) for i,r in enumerate(a[i1:i2],i1) if r.strip()]+[('+',j+1,r) for j,r in enumerate(b[j1:j2],j1) if r.strip()]
        k=self.k;limit=max(3,min(9,int(self.stage.height()*.42/(21*k))));more=len(rows)-limit;rows=rows[:limit]
        if not rows:return
        w=min(self.stage.width()*.94,760*k);h=(len(rows)*21+16+(18 if more>0 else 0))*k;box=QRectF(self.stage.x()+(self.stage.width()-w)/2,self.stage.bottom()-h-6*k,w,h);g.setPen(QPen(self.person(who)[1],1.2*k));g.setBrush(QColor(16,17,34,235));g.drawRoundedRect(box,8*k,8*k);font=QFont('Consolas');font.setPixelSize(round(14*k));g.setFont(font);m=g.fontMetrics();done=max(0,min(1,(u-travel*.4)/max(.05,act)))*len(rows)
        for n,(sign,line,r) in enumerate(rows):
            part=min(1,max(0,done-n))
            if part<=0:break
            y=box.y()+(8+n*21)*k;color=QColor('#7ee2a8' if sign=='+' else '#ff8fa3');c=QColor(color);c.setAlpha(34);g.fillRect(QRectF(box.x()+4*k,y,w-8*k,20*k),c);g.setPen(QColor('#6f7196'));g.drawText(QRectF(box.x()+6*k,y,34*k,20*k),Qt.AlignRight|Qt.AlignVCenter,str(line));g.setPen(color);shown=m.elidedText(r,Qt.ElideRight,int(w-70*k));g.drawText(QRectF(box.x()+46*k,y,w-54*k,20*k),Qt.AlignLeft|Qt.AlignVCenter,sign+' '+shown[:max(1,round(len(shown)*part))])
        if more>0:g.setPen(QColor('#a8a7c0'));g.drawText(QRectF(box.x()+46*k,box.bottom()-22*k,w,18*k),Qt.AlignLeft|Qt.AlignVCenter,f'and {more} more lines')
    def draw_mark(self,g,mark,who):
        k=self.k;seen,u,travel,act,i=mark;name,color=self.person(who);r=self.timeline
        if not seen:return
        part=ease((u-travel)/act);goal=None
        for v in seen:
            a=self.area(v['was']|dict(id=v['id']),self.states[i-1]) if v.get('was') else None;b=self.area(v['to']|dict(id=v['id']),self.states[i]) if v.get('to') else None;q=b or a
            if not q:continue
            if a and b:q=QRectF(*[m+(n-m)*part for m,n in zip(a.getRect(),b.getRect())])
            goal=goal or q;fade=1-part if v['kind']=='delete' else min(1,max(0,(u-travel*.6)/(travel*.4+1e-6)))
            fill=QColor(color);fill.setAlpha(int(80*fade));line=QColor(color);line.setAlpha(int(255*fade));g.setPen(QPen(line,2*k,Qt.DashLine if v['kind']=='delete' else Qt.SolidLine));g.setBrush(fill)
            if v['kind']=='create':q=QRectF(q.x(),q.y(),max(4,q.width()*part),q.height())
            g.drawRoundedRect(q,4*k,4*k)
        if not goal:return
        to=(min(r.right()-14*k,max(r.x()+8*k,goal.center().x())),goal.center().y())
        if self.at is None:self.at=(r.center().x(),r.y()-30*k)
        if getattr(self,'step',None)!=i:self.step=i;self.start=self.at
        e=ease(u/travel);self.at=tuple(a+(b-a)*e for a,b in zip(self.start,to));x,y=self.at
        if self.o['trails']:
            self.trail=[*self.trail,(x,y)][-14:]
            for j,(a,b) in enumerate(zip(self.trail,self.trail[1:])):c=QColor(color);c.setAlpha(12*j);g.setPen(QPen(c,(1+j*.35)*k,Qt.SolidLine,Qt.RoundCap));g.drawLine(QPointF(*a),QPointF(*b))
        g.setPen(QPen(QColor('#14141c'),1.4*k));g.setBrush(color);g.drawPolygon(QPolygonF([QPointF(x+a*1.5*k,y+b*1.5*k) for a,b in ((0,0),(0,15),(4,11.5),(10.5,11))]))
        if self.o['captions'] or self.o['names']:
            font=QFont('Segoe UI');font.setPixelSize(round(13*k));font.setBold(True);g.setFont(font);w=g.fontMetrics().horizontalAdvance(name)+16*k;q=QRectF(min(x+16*k,self.w-w-8*k),min(y+20*k,self.h-30*k),w,22*k);g.setPen(Qt.NoPen);g.drawRoundedRect(q,6*k,6*k);g.setPen(QColor('#14141c'));g.drawText(q,Qt.AlignCenter,name)
    def draw_opening(self,g,t):
        """The title the person chose, over the first picture."""
        k=self.k;show=min(1,t/.35)*min(1,max(0,(OPENING-t)/.45));cover=QColor('#0e0e16');cover.setAlpha(int(255*min(1,(OPENING-t)/.45)));g.fillRect(0,0,self.w,self.h,cover)
        font=QFont('Segoe UI');font.setPixelSize(round(46*k));font.setBold(True);g.setFont(font);ink=QColor('#ffffff');ink.setAlpha(int(255*show));g.setPen(ink);room=QRectF(self.w*.08,self.h*.3,self.w*.84,self.h*.4);g.drawText(room.translated(0,(1-ease(min(1,t/.6)))*18*k),Qt.AlignCenter|Qt.TextWordWrap,self.o['opening'])
        line=QColor('#9671ff');line.setAlpha(ink.alpha());wide=self.w*.12*ease(min(1,t/.8));g.fillRect(QRectF(self.w/2-wide/2,self.h*.5+font.pixelSize()*1.5,wide,4*k),line)
    def draw_words(self,g,caption,who,now,over):
        k=self.k;font=QFont('Segoe UI');font.setPixelSize(round(17*k));font.setBold(True);g.setFont(font);pad=24*k;line=QRectF(pad,14*k,self.w-2*pad,28*k)
        if over:g.setPen(QColor('#ffffff'));g.drawText(line,Qt.AlignVCenter|Qt.AlignLeft,'The result');return
        if not now:g.setPen(QColor('#ffffff'));g.drawText(line,Qt.AlignVCenter|Qt.AlignLeft,'Editing session');return
        name,color=self.person(who);row=self.rec.steps[now[0]-1];count=f'{[s[0] for s in self.steps].index(now[0])+1} / {len(self.steps)}';g.setPen(QColor('#8d8ca8'));g.drawText(line,Qt.AlignVCenter|Qt.AlignRight,count)
        g.setPen(color);room=line.width()-g.fontMetrics().horizontalAdvance(count)-16*k;text=name+(f"   •   {row['task']}" if row['task'] else '');g.drawText(line,Qt.AlignVCenter|Qt.AlignLeft,g.fontMetrics().elidedText(text,Qt.ElideRight,int(room)))
        font.setPixelSize(round(19*k));g.setFont(font);g.setPen(QColor('#ffffff'));g.drawText(QRectF(pad,self.timeline.bottom()+12*k,self.w-2*pad,34*k),Qt.AlignCenter,g.fontMetrics().elidedText(caption,Qt.ElideRight,int(self.w-2*pad)))
    def sound(self,n,fps):
        """Silence while editing is shown, then the real sound of the result."""
        size=48000//fps;t=n/fps
        if t<self.edits:return np.zeros((size,2),np.float32)
        from .media import mix
        p=self.states[self.last_state];first=math.ceil(self.edits*fps-1e-9);pos=round(self.result_start*48000)+(n-first)*size
        return mix(p,pos,size).clip(-1,1).astype(np.float32)

def write(rec,dest,cancel=None,progress=lambda n:None,**given):
    """Render the video. Returns facts about it, or None when cancelled. An existing file is replaced only by a complete one."""
    from .encoders import order_of
    from .formats import missing
    from .exporting import bitrate_for,video_stream,sound_stream
    from .media import to_video
    from .resources import heavy,low_priority,Cancelled
    o=options(**given);dest=Path(dest)
    if dest.suffix.lower()!='.mp4':raise ValueError('A session video is an MP4 file.')
    dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_name(dest.stem+'.part.mp4');scene=None
    try:
        with heavy('Session video',cancel):
            low_priority();scene=Scene(rec,o);fps=o['fps'];total=max(1,round(scene.total*fps));first=to_video(Image.fromarray(scene.draw(0)));used=None
            for name in dict.fromkeys(order_of('auto')):
                out=None
                try:
                    out=av.open(str(part),'w');v=video_stream(out,name,fps,(scene.w,scene.h),bitrate_for(scene.w,scene.h));a=sound_stream(out,'aac_mf',48000,160000);used=name;break
                except Exception:
                    try:out and out.close()
                    except Exception:pass
            if not used:raise ValueError('No MP4 video encoder could start. '+missing('mp4'))
            with out:
                for n in range(total):
                    if cancel is not None and cancel.is_set():raise Cancelled('Session video')
                    frame=first if n==0 else to_video(Image.fromarray(scene.draw(n/fps)));frame.pts=n;frame.time_base=Fraction(1,fps)
                    for packet in v.encode(frame):out.mux(packet)
                    pcm=av.AudioFrame.from_ndarray(np.ascontiguousarray(scene.sound(n,fps).T),format='fltp',layout='stereo');pcm.sample_rate=48000;pcm.pts=n*(48000//fps);pcm.time_base=Fraction(1,48000)
                    for packet in a.encode(pcm):out.mux(packet)
                    if n%5==0:progress(round(100*n/total))
                for s in (v,a):
                    for packet in s.encode():out.mux(packet)
        os.replace(part,dest);progress(100);return dict(path=str(dest),seconds=round(total/fps,2),frames=total,steps=len(scene.steps),agents=[scene.person(w)[0] for w in scene.people],encoder=used,compositor=scene.render.compositor,size=o['size'],fps=fps)
    except Cancelled:return None
    finally:
        if scene:scene.render.close()
        part.unlink(missing_ok=True)
