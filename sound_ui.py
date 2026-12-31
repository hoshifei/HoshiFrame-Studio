"""Sound tools for people: level meter, removing silence and matching levels. Recording is in record_ui."""
import json,threading
import numpy as np
from widgets import *
from engine.media import probe
from engine.project import edit,paired
from engine.timing import rate
from engine.tools import free_start

RATE_=48000
class Level(QWidget):
    def __init__(self):super().__init__();self.v=0.;self.hold=0.;self.over=False;self.setFixedHeight(16)
    def feed(self,v):self.v=max(v,self.v*.8);self.hold=max(v,self.hold*.985);self.over|=v>=.999;self.update()
    def paintEvent(self,_):
        p=QPainter(self);w=self.width()-14;p.fillRect(0,3,w,10,QColor('#0c0d14'));at=lambda v:round(w*min(1,max(0,1+20*math.log10(max(.001,v))/60)));g=QLinearGradient(0,0,w,0)
        for x,c in ((0,'#148773'),(.75,'#55e6aa'),(.9,'#f5df54'),(1,'#fd6271')):g.setColorAt(x,QColor(c))
        p.fillRect(0,3,at(self.v),10,g);p.fillRect(at(self.hold),3,2,10,QColor('#ffffff'));p.fillRect(w+4,3,10,10,QColor('#ff4254' if self.over else '#33313f'))

def levels(p,ids,cancel=None,fx=None):
    """Average and peak level of clips in dB, without their own gain, effects or track volume."""
    from engine.media import mix,samples
    out={}
    for key in ids:
        c=next(c for c in p['clips'] if c['id']==key);raw={k:v for k,v in c.items() if k not in ('keys','audio_fx','link','transition','fadeIn','fadeOut')}|dict(at=0,gain=100,pan=0,fadeIn=0,fadeOut=0)|(dict(audio_fx=fx[key]) if fx and fx.get(key) else {});q=dict(p,clips=[raw],tones=[],mute=[],solo=[],master=100,volumes={t:100 for t in tracks(p)});total=samples(p,c['length']);blocks=[];peak=0.
        for a in range(0,total,RATE_):
            if cancel and cancel.is_set():return None
            x=mix(q,a,min(RATE_,total-a));peak=max(peak,float(np.abs(x).max(initial=0)));n=len(x)//4800
            if n:blocks+=list((x[:n*4800].reshape(n,-1)**2).mean(1))
        loud=[b for b in blocks if b>1e-6] # Pauses do not count.
        if loud:gate=np.mean(loud)*.1;out[key]=(10*float(np.log10(np.mean([b for b in loud if b>=gate]))),20*float(np.log10(max(peak,1e-6))))
    return out
def noise_of(p,keys,cancel=None):
    """Level of the background in the pauses of clips, in dB, or None for perfect silence."""
    from engine.media import mix,samples
    quiet=[]
    for key in keys[:12]:
        c=next(c for c in p['clips'] if c['id']==key);raw={k:v for k,v in c.items() if k not in ('keys','audio_fx','link','transition')}|dict(at=0,gain=100,pan=0,fadeIn=0,fadeOut=0);q=dict(p,clips=[raw],tones=[],layers=[],mute=[],solo=[],master=100,volumes=dict(p['volumes'],**{c['track']:100}));total=samples(p,c['length'])
        for a in np.linspace(0,max(0,total-RATE_*2),min(40,1+total//(RATE_*2))).astype(int):
            if cancel and cancel.is_set():return None
            x=mix(q,int(a),min(RATE_*2,total));n=len(x)//4800;quiet+=list((x[:n*4800].reshape(n,-1)**2).mean(1)) if n else []
    quiet=[v for v in quiet if v>1e-9];return 10*float(np.log10(np.percentile(quiet,8))) if quiet else None
def match(found,target,most):
    """Gain values in percent that bring clips to one average level and never above −1 dB peak."""
    return {k:max(0,min(most,round(100*10**(min(target-mean,-1-peak)/20)))) for k,(mean,peak) in found.items()}
def sounds(e):
    """Selected clips with sound. A linked picture stands for its sound."""
    out=[]
    for c in e.p['clips']:
        if c['id'] not in e.selection():continue
        v=c if c['track'][0]=='A' or not c.get('link') else paired(e.p,c)
        if v and e.p['media'][v['media']]['audio'] and v.get('part')!='video' and v['id'] not in out:out.append(v['id'])
    return out

class Loudness(QDialog):
    def __init__(self,e):
        super().__init__(e);self.e=e;self.setWindowTitle('Match clip levels');form=QFormLayout(self);form.setContentsMargins(20,16,20,16);self.target=QSpinBox(minimum=-40,maximum=-9,value=-18,suffix=' dB');self.cancel_=threading.Event()
        self.note=QLabel('Sets the volume of every selected clip so that speech or music has the same average level. Peaks stay below −1 dB. The source files do not change.');self.note.setWordWrap(True);self.note.setMinimumWidth(330)
        self.go=btn('Match levels',self.run,'primary');form.addRow(self.note);form.addRow('Average level',self.target);form.addRow(box(None,btn('Close',self.reject),self.go))
    def run(self):
        ids=sounds(self.e);p=self.e.p
        if not ids:return self.note.setText('Select one or more clips with sound first.')
        self.go.setEnabled(False);self.note.setText('Measuring…');self.e.background(lambda:levels(p,ids,self.cancel_),lambda r:self.apply(p,ids,r),failed=lambda x:(self.go.setEnabled(True),self.note.setText(str(x))))
    def apply(self,p,ids,found):
        self.go.setEnabled(True)
        if found is None:return
        if self.e.p is not p:return self.note.setText('The project changed meanwhile. Try again.')
        from engine.project import LIMITS
        gains=match(found,self.target.value(),LIMITS['gain'][1])
        if not gains:return self.note.setText('These clips are silent.')
        self.e.apply([dict(action='set',id=k,key='gain',value=v) for k,v in gains.items()]);low=[k for k in gains if found[k][0]+20*math.log10(max(gains[k],1)/100)<self.target.value()-1]
        self.note.setText(f'{len(gains)} clips changed.'+(f' {len(low)} stay quieter, because their peaks or the volume limit leave no more room.' if low else '')+(f' {len(ids)-len(gains)} are silent.' if len(ids)>len(gains) else ''))
    def done(self,r):self.cancel_.set();super().done(r)

class Strip(QDialog):
    """Strip Silence: shows the pauses of the selected clips on the timeline and cuts them out. The files do not change."""
    FIELDS=(('silence','Shortest pause',.05,'Shorter pauses stay, so speech keeps its rhythm.'),('speech','Shortest speech',.05,'Shorter sounds between two pauses, like a click, are cut too.'),('before','Keep before speech',.02,'Room for a breath and a soft first letter.'),('after','Keep after speech',.02,'Room for the end of a word.'))
    def __init__(self,e):
        from engine import silence
        super().__init__(e);self.e=e;self.engine=silence;self.found={};self.levels={};self.key=None;self.loading=False;self.cancel_=threading.Event();self.setWindowTitle('Strip Silence');self.setAttribute(Qt.WA_DeleteOnClose)
        form=QFormLayout(self);form.setContentsMargins(16,12,16,12);form.setVerticalSpacing(6)
        self.preset=QComboBox();self.preset.addItems([*silence.PRESETS,'Own settings']);self.preset.activated.connect(self.choose)
        self.auto=QCheckBox('Automatic');self.auto.setToolTip('Measures the background and the voice of every clip.');self.db=QSpinBox(minimum=silence.RANGES['db'][0],maximum=silence.RANGES['db'][1],value=-45,suffix=' dB');self.db.setToolTip('Quieter than this is silence. Lower it when quiet words turn red.');self.auto.toggled.connect(self.touch);self.db.valueChanged.connect(self.touch)
        form.addRow('Preset',self.preset);form.addRow('Silence is below',self.row(self.db,self.auto));self.boxes={}
        for k,name,step,tip in self.FIELDS:
            low,high=silence.RANGES[k];b=self.boxes[k]=QDoubleSpinBox(minimum=low,maximum=high,singleStep=step,decimals=2,suffix=' s');b.setToolTip(tip);b.valueChanged.connect(self.touch);form.addRow(name,b)
        self.fades=QCheckBox('Short fades at the cuts');self.fades.setToolTip('Prevents clicks.');self.close_=QCheckBox('Close gaps');self.close_.setToolTip('On: the speech moves together. Off: every part stays at its original time.');self.ripple=QCheckBox('Also move later clips on this track');self.ripple.setToolTip('Off: only the selected clips move.')
        for b in (self.fades,self.close_,self.ripple):b.toggled.connect(self.touch);form.addRow(b)
        self.note=QLabel();self.note.setWordWrap(True);self.note.setMinimumWidth(310);self.note.setMinimumHeight(64);self.note.setAlignment(Qt.AlignTop);form.addRow(self.note)
        self.drop=btn('Cancel',self.reject);self.go=btn('Apply',self.run,'primary');self.go.setEnabled(False);form.addRow(box(None,self.drop,self.go))
        self.wait=QTimer(self,singleShot=True,interval=90);self.wait.timeout.connect(self.detect);self.watch=QTimer(self,interval=200);self.watch.timeout.connect(self.follow)
        try:kept=json.loads(e.settings.value('strip','') or '{}')
        except ValueError:kept={}
        v=silence.PRESETS['Movie Review']|{k:x for k,x in kept.items() if k in silence.RANGES and (x is None and k=='db' or isinstance(x,(int,float)))};self.fill(v);self.fades.setChecked(kept.get('fades',True) is not False);self.close_.setChecked(kept.get('close',True) is not False);self.ripple.setChecked(False)
        self.watch.start();self.follow()
    @staticmethod
    def row(*items):
        w=box(*items,None);w.layout().setContentsMargins(0,0,0,0);return w
    def values(self):return dict(db=None if self.auto.isChecked() else self.db.value(),**{k:round(b.value(),2) for k,b in self.boxes.items()})
    def fill(self,v):
        self.loading=True;self.auto.setChecked(v['db'] is None)
        if v['db'] is not None:self.db.setValue(int(v['db']))
        for k,b in self.boxes.items():b.setValue(v[k])
        self.loading=False;self.touch()
    def choose(self,_):
        v=self.engine.PRESETS.get(self.preset.currentText())
        if v:self.fill(v)
    def touch(self,*_):
        if self.loading:return
        v=self.values();self.preset.setCurrentText(next((k for k,x in self.engine.PRESETS.items() if x==v),'Own settings'));self.db.setEnabled(not self.auto.isChecked());self.ripple.setEnabled(self.close_.isChecked());self.wait.start()
    def follow(self):
        """The selection or the project changed."""
        e=self.e;key=(e.p,frozenset(e.selection()))
        if self.key and self.key[0] is key[0] and self.key[1]==key[1]:return
        self.key=key;p=e.p;self.show_found({});self.go.setEnabled(False);ids=sounds(e);items=[c for c in p['clips'] if c['id'] in ids];self.skipped=[]
        for why,test in (('on a locked track',lambda c:c['track'] in p.get('locked',[]) or bool(c.get('link')) and paired(p,c)['track'] in p.get('locked',[])),('with changed speed',lambda c:bool(c.get('timing')))):
            n=[c for c in items if test(c)];items=[c for c in items if c not in n];self.skipped+=[f'{len(n)} {why}'] if n else []
        self.items=items
        if not items:self.levels={};self.note.setText('Select one or more clips with sound on the timeline.'+self.left_out());return
        self.note.setText('Reading the sound…');files=sorted({p['media'][c['media']]['path'] for c in items});self.cancel_.set();stop=self.cancel_=threading.Event()
        def read():
            from engine import peaks
            data={f:peaks.get(f,stop) for f in files};k=rate(p);return {c['id']:data[p['media'][c['media']]['path']].decibels(c['start']/k,(c['start']+c['length'])/k) for c in items}
        def got(v):
            if not stop.is_set():self.levels=v;self.detect()
        def failed(x):
            if not stop.is_set():self.levels={};self.note.setText('The sound cannot be read. '+str(x))
        e.background(read,got,True,failed)
    def left_out(self):return ' Not used: '+', '.join(self.skipped)+'.' if self.skipped else ''
    def detect(self):
        from engine import peaks
        if not self.levels or self.key[0] is not self.e.p:return
        p=self.e.p;k=rate(p);v=self.values();out={c['id']:self.engine.detect(self.levels[c['id']],k,c['length'],peaks.HZ,**v) for c in self.items};self.show_found({i:r['ranges'] for i,r in out.items()})
        n=sum(len(r) for r in self.found.values());gone=sum(b-a for r in self.found.values() for a,b in r)/k;total=sum(c['length'] for c in self.items)/k;parts=sum(len(self.pieces(c)) for c in self.items);mute=sum(r['silent'] for r in out.values());used=sorted({r['db'] for r in out.values()})
        if self.auto.isChecked():self.db.blockSignals(True);self.db.setValue(used[len(used)//2]);self.db.blockSignals(False)
        self.go.setEnabled(n>0);self.note.setText((f'<b>{n} silent section{"s" if n!=1 else ""}</b>, {parts} speech clip{"s" if parts!=1 else ""} afterwards.<br>{clock(total)} now, <b>{clock(total-gone)}</b> of speech ({clock(gone)} removed).' if n else 'No pause with these settings.')+(f'<br>{mute} clip{"s are" if mute!=1 else " is"} silent everywhere and stay{"" if mute!=1 else "s"} as before.' if mute else '')+self.left_out()+('' if self.close_.isChecked() or not n else '<br>Speech stays at its original time.')+('<br>Linked pictures are cut in the same places.' if any(c.get('link') for c in self.items) else ''))
    def pieces(self,c):
        at=0;out=[]
        for a,b in [*self.found.get(c['id'],[]),[c['length']]*2]:
            if a>at:out.append((at,a))
            at=b
        return out
    def show_found(self,found):self.found=found;QWidget.update(self.e.timeline)
    def paint(self,p,tl):
        """Red over every part that Apply removes, on the waveform."""
        if self.key[0] is not self.e.p or tl.draft_active():return
        rows=tl.rows();fps=tl.fps()
        for c in self.items:
            if c['track'] not in rows:continue
            y,n=rows[c['track']];top=y+min(19,n//2);low=y+n-3
            for a,b in self.found.get(c['id'],()):
                x,w=tl.x(c['at']+a),max(1,round((b-a)*tl.zoom/fps))
                if x>tl.width() or x+w<0:continue
                p.fillRect(QRect(x,top,w,low-top),QColor(255,70,95,105));p.fillRect(QRect(x,top,1,low-top),QColor('#ff8a9c'));p.fillRect(QRect(x+w-1,top,1,low-top),QColor('#ff8a9c'))
    def run(self):
        self.wait.stop();self.detect();p=self.e.p
        if self.key[0] is not p or not any(self.found.values()):return
        k=rate(p);ops=self.engine.plan(p,self.found,self.close_.isChecked(),self.ripple.isChecked() and self.close_.isChecked(),max(1,round(.02*k)) if self.fades.isChecked() else 0);old={c['id'] for c in p['clips']};ids=set(self.found);tracks_={c['track'] for c in self.items};n=sum(map(len,self.found.values()))
        if not self.e.apply(ops):return self.note.setText('Nothing was changed. '+self.e.statusBar().currentMessage())
        self.e.settings.setValue('strip',json.dumps(self.values()|dict(fades=self.fades.isChecked(),close=self.close_.isChecked())));mine=[c['id'] for c in self.e.p['clips'] if (c['id'] in ids or c['id'] not in old) and c['track'] in tracks_]
        self.e.select(mine[0],set(mine));self.e.notify(f'{n} silent sections removed. {len(mine)} clips, all selected. Undo brings everything back.',6000);self.accept()
    def done(self,r):
        self.watch.stop();self.wait.stop();self.cancel_.set();self.show_found({});self.e.strip=None;super().done(r)
def clock(s):return f'{int(s//60)}:{s%60:04.1f}'
