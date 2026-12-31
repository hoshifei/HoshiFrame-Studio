"""Analyze Audio and Transcribe windows. They show measured values and add markers or captions on request."""
from PySide6.QtCore import Qt,QPointF
from PySide6.QtGui import QColor,QPainter,QPolygonF
from PySide6.QtWidgets import QCheckBox,QComboBox,QDialog,QFormLayout,QLabel,QPlainTextEdit,QVBoxLayout,QWidget
import services
from engine import listen
from engine.timing import rate
from widgets import box,btn

class Level(QWidget):
    """Loudness over the range with voice, beats and the strongest parts."""
    def __init__(self,r):super().__init__();self.r=r;self.setMinimumSize(560,110)
    def paintEvent(self,event):
        q=QPainter(self);q.setRenderHint(QPainter.Antialiasing);w,h=self.width(),self.height();r=self.r;a,b=r['range'];x=lambda f:(f-a)*w/max(1,b-a);q.fillRect(self.rect(),QColor('#141523'))
        for f in r.get('highlights',[])[:1]:q.fillRect(int(x(f['start'])),0,int(x(f['stop'])-x(f['start'])),h,QColor(150,113,255,46))
        for lo,hi in r.get('voice',{}).get('ranges',[]):q.fillRect(int(x(lo)),h-8,max(1,int(x(hi)-x(lo))),8,QColor('#f5abdc'))
        q.setPen(QColor(120,220,220,80))
        for f in r.get('beats',[]):q.drawLine(int(x(f)),h-20,int(x(f)),h-10)
        db=r['envelope']['db'];pts=[QPointF(0,h-20)]+[QPointF((i+.5)*w/len(db),h-20-(max(-60,v)+60)/60*(h-28)) for i,v in enumerate(db)]+[QPointF(w,h-20)];q.setPen(Qt.NoPen);q.setBrush(QColor('#7a8bff'));q.drawPolygon(QPolygonF(pts));q.end()
def show_analysis(e,key,r):
    d=QDialog(e);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('Audio analysis');lay=QVBoxLayout(d);lay.setContentsMargins(20,16,20,16);lay.addWidget(Level(r));form=QFormLayout();lay.addLayout(form);sure=lambda n:'high' if n>.5 else 'medium' if n>.25 else 'low'
    fps=r['fps'];rows=[('Length',f"{r['seconds']:.1f} s"),('Tempo',f"{r['bpm']:.1f} BPM, {len(r['beats'])} beats, {sure(r['beat_confidence'])} confidence" if len(r['beats'])>2 else 'No steady beat'),('Bars',f"{len(r['downbeats'])}, {sure(r['downbeat_confidence'])} confidence. Assumes four beats per bar"),
        ('Voice',f"{r['voice']['share']*100:.0f} % of the range, {sure(r['voice']['confidence'])} confidence"),('Level',f"peak {r['peak_db']} dB, average {r['mean_db']} dB"),('Quiet parts',str(len(r['silence']))),('Strongest part',f"{r['highlights'][0]['start']/fps:.1f} to {r['highlights'][0]['stop']/fps:.1f} s" if r['highlights'] else 'None')]
    for a,b in rows:form.addRow(a,QLabel(b))
    note=QLabel('Beats, bars and voice are estimates. Pink marks voice, violet the strongest part.');note.setObjectName('muted');note.setWordWrap(True);lay.addWidget(note);clip=next((c for c in e.p['clips'] if c['id']==key),None);d.where=clip and dict(clip)
    def same():
        now=next((c for c in e.p['clips'] if c['id']==key),None);return now and all(now.get(k)==d.where.get(k) for k in ('at','start','length','timing'))
    def beats():
        if not same():return e.notify('The clip changed. Analyze it again.')
        keep=[f for f in e.p.get('beats',[]) if not r['range'][0]<=f<r['range'][1]];e.apply([dict(action='beats',frames=sorted({*keep,*r['beats']}))]);e.notify('Beats show on the ruler, and items snap to them.')
    def marks():
        if not same():return e.notify('The clip changed. Analyze it again.')
        have={*e.p['markers']};ops=[dict(action='marker',at=f) for f in sorted({*(a for a,_ in r['voice']['ranges']),*(h['start'] for h in r['highlights'][:1])}-have)][:300]
        if ops:e.apply(ops);e.notify('Markers were added where voices and the strongest part begin.')
    if clip:lay.addWidget(box(None,btn('Show beats on the ruler',beats,'primary'),btn('Add voice markers',marks),btn('Close',d.accept)))
    else:lay.addWidget(box(None,btn('Close',d.accept)))
    e.analysis_window=d;d.show();return d
def analyze(e,key=None):
    c=e.current();key=key or (c and c['id'])
    if not key:return e.notify('Select a clip or a media file with sound first.')
    def done(job):
        if job.state=='finished' and e.alive:show_analysis(e,key,job.result)
        elif job.state=='failed':e.notify(job.error)
    try:services.start_listen(e,key,done=done);e.notify('Listening…')
    except ValueError as exc:e.notify(str(exc))
def transcribe(e,key=None):
    c=e.current();key=key or (c and c['id'])
    if not key:return e.notify('Select a clip or a media file with sound first.')
    d=QDialog(e);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('Transcribe');lay=QVBoxLayout(d);lay.setContentsMargins(20,16,20,16);language=QComboBox()
    for name,code in (('Automatic',''),('English','en'),('Japanese','ja'),('Spanish','es'),('German','de'),('French','fr'),('Russian','ru'),('Turkish','tr')):language.addItem(name,code)
    text=QPlainTextEdit(readOnly=True);text.setPlaceholderText('The words appear here. Recognition runs on this computer with Whisper Base. Songs and noise lower its accuracy.');text.setMinimumSize(520,220);state=QLabel('');state.setObjectName('muted');top=QFormLayout();top.addRow('Language',language);lay.addLayout(top);lay.addWidget(text);lay.addWidget(state);clip=next((c for c in e.p['clips'] if c['id']==key),None);clip=clip and dict(clip);d.job=d.result_=None
    def done(job):
        if d.job is not job:return
        d.job=None;start.setEnabled(True)
        if job.state=='finished':
            d.result_=r=job.result;fps=rate(e.p);text.setPlainText('\n'.join(f"{v['at']/fps:7.2f}  {v['text']}" for v in r['phrases']) or 'No words were found.');low=sum(v.get('confidence',1)<.5 for v in r['words']);state.setText(f"{len(r['words'])} words, {low} uncertain.");fit.setEnabled(bool(r['words']));add.setEnabled(bool(clip and r['phrases']))
        else:state.setText(job.error or 'Cancelled.')
    def go():
        try:d.job=services.start_transcribe(e,key,language=language.currentData(),done=done);start.setEnabled(False);state.setText('Transcribing. Progress shows at the bottom of the window.')
        except ValueError as exc:state.setText(str(exc))
    def place():
        now=next((c for c in e.p['clips'] if c['id']==key),None)
        if not now or any(now.get(k)!=clip.get(k) for k in ('at','start','length','timing')):return state.setText('The clip changed. Transcribe it again.')
        e.apply([dict(action='caption',at=v['at'],stop=v['stop'],text=v['text']) for v in d.result_['phrases']][:300]);e.notify('Captions were added.');d.accept()
    lyrics=QPlainTextEdit();lyrics.setPlaceholderText('Optional: paste the correct lyrics or script here, one line per caption. Match puts these exact lines on the recognised times.');lyrics.setFixedHeight(90);lay.addWidget(lyrics)
    def matched():
        from engine import lyrics as L
        r=d.result_;fps=rate(e.p)
        try:lines,timed=L.read(lyrics.toPlainText(),fps);r['phrases']=timed or (a:=L.align(r['words'],lines,fps,*r['range']))['cues']
        except ValueError as exc:return state.setText(str(exc))
        text.setPlainText('\n'.join(f"{v['at']/fps:7.2f}  {v['text']}"+('   (time estimated)' if v.get('estimated') else '') for v in r['phrases']));state.setText('Times come from the lyrics file.' if timed else f"{a['confirmed']} lines confirmed by recognised words, {a['estimated']} with an estimated time. Check those before you use them.")
    fit=btn('Match lyrics',matched);fit.setEnabled(False);d.lyrics,d.fit,d.shown=lyrics,fit,text
    start=btn('Transcribe',go,'primary');add=btn('Add as captions',place);add.setEnabled(False);lay.addWidget(box(None,start,fit,add,btn('Close',d.accept)))
    def leave(_):
        if d.job:
            from work import jobs
            jobs().stop(d.job);d.job=None
    d.finished.connect(leave);e.transcribe_window=d;d.show();return d
