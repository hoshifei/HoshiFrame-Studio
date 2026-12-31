"""Progress of exports and other background jobs. Every number is measured by the job itself."""
from widgets import *
from work import jobs
from engine.formats import HARDWARE,ENCODERS,AUDIO_LABELS

def clock(s):s=max(0,round(s));return f'{s//60}:{s%60:02}' if s<3600 else f'{s//3600}:{s//60%60:02}:{s%60:02}'
def encoder_name(k):return ENCODERS[k][3] if k in HARDWARE else {'copy':'none, the original video is copied'}.get(k) or (ENCODERS[k][3] if k in ENCODERS else AUDIO_LABELS.get(k,k or '…'))
def headline(t):
    if t['state']=='queued':return 'Waiting for its turn'
    if t['state']=='failed':return 'Failed: '+(t.get('error') or '')
    if t['state']=='cancelled':return 'Cancelled. No file was kept.'
    if 'frame' not in t:return 'Finished' if t['state']=='finished' else f"{t['percent']} %"
    if t['state']=='finished':return f"Finished in {clock(t['seconds'])}   •   {t['fps']:g} frames per second   •   {t['bytes']/1e6:.1f} MB"
    left=f"   •   about {clock(t['left'])} left" if t.get('left') is not None else ''
    return f"{t['stage']}   •   frame {t['frame']} of {t['total']}   •   {t['fps']:g} fps{left}"
def details(t):
    if 'frame' not in t:return ''
    rows=['Picture: '+(t['compositor'] or '…'),'Encoder: '+encoder_name(t['encoder'])]
    if t['decoder']:rows.append('Video reading: '+t['decoder'])
    return '   •   '.join(rows)+(''.join('\nFallback: '+n for n in t['notes']))

class Row(QFrame):
    def __init__(self,job):
        super().__init__();self.job=job;self.name=QLabel(job.title);self.name.setObjectName('section');self.name.setTextFormat(Qt.PlainText);self.bar=QProgressBar();self.bar.setRange(0,1000);self.bar.setFixedHeight(12);self.bar.setTextVisible(False)
        self.line=QLabel();self.line.setWordWrap(True);self.more=QLabel();self.more.setWordWrap(True);self.more.setObjectName('muted')
        for w in (self.name,self.line,self.more):w.setMinimumWidth(1);w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);w.setTextFormat(Qt.PlainText);w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.hold=btn('Pause',self.pause);self.stop=btn('Cancel',lambda:(jobs().stop(job),self.refresh()));self.show_=btn('Show in folder',self.folder);self.play=btn('Play file',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(job.report.path)))
        l=QVBoxLayout(self);l.setContentsMargins(10,8,10,8);l.setSpacing(5);row=box(self.hold,self.stop,self.play,self.show_,None);row.layout().setContentsMargins(0,0,0,0)
        for w in (self.name,self.bar,self.line,self.more,row):l.addWidget(w)
        self.refresh()
    def pause(self):
        p=self.job.report.paused;p.clear() if p.is_set() else p.set();self.refresh()
    def folder(self):QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.job.report.path).parent)))
    def refresh(self):
        j=self.job;t=j.text();self.bar.setValue(round(1000*t['frame']/max(1,t['total'])) if 'frame' in t and not j.over else 1000 if j.state=='finished' else j.percent*10);self.line.setText(headline(t));text=details(t);self.more.setText(text+(('\n' if text else '')+t['path'] if t.get('path') else ''));self.more.setVisible(bool(self.more.text()))
        self.hold.setVisible(bool(j.report) and not j.over);self.stop.setVisible(not j.over);done=j.kind=='export' and j.state=='finished';self.show_.setVisible(done);self.play.setVisible(done)
        if j.report:self.hold.setText('Continue' if j.report.paused.is_set() else 'Pause')

class ExportPanel(QWidget):
    """List of jobs, newest first, and the small status button at the bottom of the window."""
    def __init__(self,e):
        super().__init__();self.e=e;self.rows={};self.empty=QLabel('Exports and other background work appear here. You can keep editing while they run.');self.empty.setWordWrap(True);self.empty.setObjectName('muted');self.list=QVBoxLayout();self.list.setSpacing(6)
        l=QVBoxLayout(self);l.setContentsMargins(8,8,8,8);l.addWidget(btn('Export video…',e.output,'primary'));l.addWidget(self.empty);l.addLayout(self.list);l.addStretch(1)
        self.chip=btn('',e.show_exports,'link');self.chip.hide();self.timer=QTimer(self);self.timer.setInterval(400);self.timer.timeout.connect(self.refresh);jobs().changed.connect(self.changed)
        for j in jobs().items.values():self.changed(j)
    def changed(self,job):
        if job.id not in self.rows:self.rows[job.id]=r=Row(job);self.list.insertWidget(0,r);self.empty.hide()
        self.rows[job.id].refresh()
        for k in [k for k in self.rows if k not in jobs().items]:self.rows.pop(k).deleteLater()
        self.refresh()
        if jobs().active():self.timer.start()
    def refresh(self):
        running=[j for j in jobs().active() if j.state=='running'] or jobs().active()
        for r in self.rows.values():
            if not r.job.over:r.refresh()
        self.chip.setVisible(bool(running))
        if not running:self.timer.stop();return
        t=running[0].text();self.chip.setText(({'export':'Exporting','proxy':'Building proxy','extract':'Extracting sound'}.get(t['kind'],t['kind'].capitalize()))+f"  {t['percent']:.0f} %"+(f"  •  {t['fps']:g} fps" if t.get('fps') else '')+(f"  •  {clock(t['left'])} left" if t.get('left') is not None else ''))
    def close_(self):
        self.timer.stop()
        try:jobs().changed.disconnect(self.changed)
        except (RuntimeError,TypeError):pass
