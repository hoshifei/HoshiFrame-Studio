"""Voice Studio: narration sentence by sentence, and the voice model manager."""
import json,threading,uuid
from widgets import *
from engine.voices import CATALOG,Models,engine
from engine.narration import Narrator,split,check,join,length
from engine.resources import Cancelled
from engine.timing import rate
from fields import Slide

narrator=None
def shared(settings):
    """One loaded model for the whole app."""
    global narrator
    if narrator is None:
        data=Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation));narrator=Narrator(Models(settings.value('voice_folder015','') or data/'Voices'),data/'VoiceCache');QApplication.instance().aboutToQuit.connect(narrator.close)
    return narrator

def place(e,script,paths,at,captions=False,replace=None,source='editor'):
    """Join the sentences into one project file and put it on A2 as one undoable edit."""
    from engine.media import probe
    from engine.project import edit
    folder=e.path.parent/'Generated';folder.mkdir(exist_ok=True);dest=folder/('Voice-'+uuid.uuid4().hex[:10]+'.wav');times=join(script,paths,dest)
    # The script beside the audio lets a later session change single sentences.
    dest.with_suffix('.json').write_text(json.dumps(dict(format='hoshi-narration',version=1,script=script),ensure_ascii=False,indent=1),encoding='utf8')
    p=e.p;key=uuid.uuid4().hex;fps=rate(p);project=dict(p,media=p['media']|{key:probe(dest,fps)});old=next((c for c in p['clips'] if c['id']==replace),None);ops=[]
    if old:at=old['at'];ops.append(dict(action='delete',id=old['id']))
    ops.append(dict(action='append',media=key,track=old['track'] if old else 'A2',at=at))
    if captions:ops+=[dict(action='caption',at=at+round(a*fps),stop=max(at+round(a*fps)+1,at+round(b*fps)),text=t) for a,b,t in times]
    q=edit(project,ops)
    if old:
        before={c['id'] for c in p['clips']};new=next(c for c in q['clips'] if c['id'] not in before)
        keep={k:old[k] for k in ('gain','pan','audio_fx') if k in old};q=dict(q,clips=[dict(c,**keep) if c is new else c for c in q['clips']])
    e.commit(q,source);return dest

class VoiceStudio(QDialog):
    event=Signal(object)
    def __init__(self,e,settings):
        super().__init__(e);self.e=e;self.set=settings;self.n=shared(settings);self.items=[];self.done_={};self.future=None;self.cancel_=threading.Event();self.job='';self.after=None;self.replacing=None
        self.setWindowTitle('Voice Studio');self.resize(780,620);self.event.connect(self.on_event);self.tabs=QTabWidget();QVBoxLayout(self).addWidget(self.tabs)
        self.text=QPlainTextEdit(placeholderText='Write or paste the narration. An empty line starts a new paragraph.');self.text.setMaximumHeight(170);self.typing=QTimer(self);self.typing.setSingleShot(True);self.typing.timeout.connect(self.read_text);self.text.textChanged.connect(lambda:self.typing.start(300))
        self.voice=QComboBox();self.voice.currentIndexChanged.connect(lambda _:self.mark());self.speed=Slide(.6,1.6,1.);self.gap=Slide(0,3,.12,' s');self.pause=Slide(0,5,.5,' s')
        for w in (self.speed,self.gap,self.pause):w.done.connect(lambda _:self.mark())
        self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['','Sentence','Speed','Length']);self.table.verticalHeader().hide();self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.setColumnWidth(0,28);self.table.setColumnWidth(2,64);self.table.setColumnWidth(3,64);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.itemChanged.connect(self.edited);self.table.setAccessibleName('Sentences');self.table.setToolTip('Double-click a sentence or its speed to change it. Only changed sentences are generated again.')
        self.bar=QProgressBar();self.bar.setTextVisible(False);self.bar.setFixedHeight(6);self.note=QLabel();self.note.setWordWrap(True);self.note.setObjectName('muted');self.captions=QCheckBox('Add captions')
        self.go=btn('Generate',self.generate,'primary');self.stop=btn('Cancel',lambda:self.cancel_.set());self.stop.setEnabled(False);self.add=btn('Add to timeline',lambda:self.insert());self.swap=btn('Replace selected clip',lambda:self.insert(True));self.swap.setToolTip('Replaces a narration clip that was made here and keeps its position, volume and pan.')
        page=QWidget();l=QVBoxLayout(page);form=QFormLayout();form.addRow('Voice',self.voice);form.addRow('Speed',self.speed);form.addRow('Between sentences',self.gap);form.addRow('Between paragraphs',self.pause)
        l.addWidget(self.text);l.addLayout(form);l.addWidget(self.table,1);l.addWidget(self.bar);l.addWidget(self.note);l.addWidget(box(self.go,self.stop,btn('Record my own voice…',lambda:(self.close(),self.e.record_voice())),btn('Listen',self.listen),btn('Load selected clip',self.load_clip),None,self.captions,self.swap,self.add));self.tabs.addTab(page,'Narration')
        self.models=QTreeWidget();self.models.setHeaderLabels(['Model or voice','Status','Size','License']);self.models.setColumnWidth(0,260);self.models.setColumnWidth(1,150);self.models.itemSelectionChanged.connect(self.explain);self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted');self.about.setMinimumHeight(56);self.about.setAlignment(Qt.AlignTop);self.where=QLabel();self.where.setWordWrap(True)
        self.get=btn('Download…',lambda:self.download(),'primary');self.del_=btn('Remove…',self.remove);self.test=btn('Check files',self.verify);self.halt=btn('Cancel',lambda:self.cancel_.set());self.load_bar=QProgressBar();self.load_bar.hide()
        page=QWidget();l=QVBoxLayout(page)
        for w in (self.models,self.about,self.load_bar,box(self.get,self.halt,self.test,self.del_,None),box(self.where,btn('Change folder…',self.folder))):l.addWidget(w)
        self.tabs.addTab(page,'Models');self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(80);self.fill();self.mark()
    # Narration --------------------------------------------------------------
    def script(self,items=None):return dict(engine='kokoro',voice=self.voice.currentText() or 'am_adam',speed=round(float(self.speed.value()),3),gap=round(float(self.gap.value()),3),pause=round(float(self.pause.value()),3),sentences=items or self.items)
    def read_text(self):
        speeds={i['text']:i['speed'] for i in self.items if 'speed' in i};self.items=[i|({'speed':speeds[i['text']]} if i['text'] in speeds else {}) for i in split(self.text.toPlainText())];self.rows()
    def rows(self):
        t=self.table;t.blockSignals(True);t.setRowCount(len(self.items))
        for r,i in enumerate(self.items):
            for c,v in enumerate(('',i['text'],f"{i.get('speed',self.speed.value()):.2f}",'')):
                w=QTableWidgetItem(v);w.setFlags(Qt.ItemIsEnabled|Qt.ItemIsSelectable|(Qt.ItemIsEditable if c in (1,2) else Qt.NoItemFlags));t.setItem(r,c,w)
        t.blockSignals(False);self.mark()
    def mark(self):
        """Show which sentences already exist as audio."""
        if self.job=='speech':return
        try:s=check(self.script()) if self.items else None
        except ValueError as exc:self.note.setText(str(exc));s=None
        left=0;self.table.blockSignals(True)
        for r,i in enumerate(self.items):
            p=self.n.key(s,i) if s else None;ok=bool(p) and p.is_file();left+=not ok
            if self.table.item(r,0):self.table.item(r,0).setText('●' if ok else '○');self.table.item(r,3).setText(f'{length(p):.1f} s' if ok else '');self.table.item(r,2).setText(f"{i.get('speed',self.speed.value()):.2f}")
        self.table.blockSignals(False);full=bool(s) and not left;self.add.setEnabled(full);self.swap.setEnabled(full);self.go.setEnabled(bool(s) and left>0)
        if s:self.note.setText('Ready. Listen, change single sentences, or add it to the timeline.' if full else f'{left} of {len(self.items)} sentences to generate.')
    def edited(self,w):
        i=self.items[w.row()]
        if w.column()==1:
            if not w.text().strip():w.setText(i['text']);return
            i['text']=' '.join(w.text().split());self.text.blockSignals(True);self.text.setPlainText(''.join(('\n\n' if v.get('paragraph') and n else ' ' if n else '')+v['text'] for n,v in enumerate(self.items)));self.text.blockSignals(False)
        elif w.column()==2:
            try:v=round(float(w.text().replace(',','.')),2)
            except ValueError:v=0
            if .6<=v<=1.6:i['speed']=v
            else:self.note.setText('Speed must be between 0.6 and 1.6.')
        self.mark()
    def start(self,script,after=None):
        """Generate in the background. Sentences can be heard as soon as each one is ready."""
        if self.future:raise ValueError('Voice Studio is busy')
        script=check(script);self.cancel_=threading.Event();self.job='speech';self.after=after;self.count=0;self.bar.setRange(0,len(script['sentences']));self.bar.setValue(0);self.note.setText('Waiting for the model…' if not self.n.workers else 'Generating…');self.go.setEnabled(False);self.stop.setEnabled(True);self.running=script
        self.future=self.e.tasks.submit(self.n.generate,script,lambda n,s,old:self.event.emit(('sentence',n,s)),self.cancel_)
    def generate(self):
        self.typing.stop();self.read_text()
        try:self.start(self.script())
        except ValueError as exc:self.note.setText(str(exc))
    def on_event(self,v):
        if v[0]=='sentence':
            self.count+=1;self.bar.setValue(self.count);self.note.setText(f'{self.count} of {self.bar.maximum()} sentences')
            if not self.after and v[1]<self.table.rowCount():self.table.blockSignals(True);self.table.item(v[1],0).setText('●');self.table.item(v[1],3).setText(f'{v[2]:.1f} s');self.table.blockSignals(False)
        elif v[0]=='bytes':self.load_bar.setValue(round(1000*v[1]/max(1,v[2])));self.load_bar.setFormat(f'{v[1]/1e6:.0f} of {v[2]/1e6:.0f} MB')
    def poll(self):
        if not self.future or not self.future.done():return
        f,self.future=self.future,None;job,self.job=self.job,'';after,self.after=self.after,None;self.stop.setEnabled(False);self.load_bar.hide();problem=''
        try:result=f.result()
        except Cancelled:problem='Cancelled. Finished sentences are kept.' if job=='speech' else 'Cancelled. Nothing was installed.'
        except Exception as exc:problem=str(exc)[:300]
        if job=='speech':
            self.mark();s=self.n.stats
            if not problem and s.get('made'):self.note.setText(f"{s['made']:.0f} s of speech in {s['took']:.0f} s on {'the graphics card' if s['device']=='cuda' else 'the processor'}.")
        else:self.fill();self.mark()
        if after:
            try:after(None if problem else result,problem)
            except Exception as exc:problem=str(exc)[:300]
        if problem:(self.note if job=='speech' else self.about).setText(problem)
        elif job=='check':self.about.setText('Damaged: '+', '.join(result) if result else 'All installed files match their checksums.')
    def listen(self):
        r=self.table.currentRow();s=self.script();play=[self.n.key(s,i) for i in (self.items[r:r+1] if r>=0 else self.items)];play=[p for p in play if p.is_file()]
        if not play:self.note.setText('Generate this sentence first.');return
        import wave
        import numpy as np
        import sounddevice as sd
        def pcm(p):
            with wave.open(str(p),'rb') as w:return np.frombuffer(w.readframes(w.getnframes()),'<i2')
        try:sd.play(np.concatenate([pcm(p) for p in play[:60]]),24000)
        except Exception as exc:self.note.setText('No sound output: '+str(exc)[:100])
    def insert(self,replace=False):
        c=self.e.current()
        if replace and not (c and self.sidecar(c)):self.note.setText('Select a narration clip that was made in Voice Studio.');return
        try:s=check(self.script());place(self.e,s,[self.n.key(s,i) for i in self.items],self.e.f,self.captions.isChecked(),c['id'] if replace else None);self.note.setText('Added to the timeline.' if not replace else 'Clip replaced.')
        except (ValueError,OSError) as exc:self.note.setText(str(exc))
    def sidecar(self,c):
        f=Path(self.e.p['media'][c['media']]['path']).with_suffix('.json');return f if f.is_file() and f.name.startswith('Voice-') else None
    def load_clip(self):
        c=self.e.current();f=self.sidecar(c) if c else None
        if not f:self.note.setText('Select a narration clip that was made in Voice Studio.');return
        try:
            d=json.loads(f.read_text(encoding='utf8'));s=check(d['script'])
            if d['format']!='hoshi-narration':raise ValueError
        except (ValueError,KeyError,OSError):self.note.setText('The saved script is damaged.');return
        self.text.blockSignals(True);self.text.setPlainText(''.join(('\n\n' if v.get('paragraph') and n else ' ' if n else '')+v['text'] for n,v in enumerate(s['sentences'])));self.text.blockSignals(False);self.typing.stop();self.items=[dict(i) for i in s['sentences']]
        if self.voice.findText(s['voice'])>=0:self.voice.setCurrentText(s['voice'])
        for k in ('speed','gap','pause'):getattr(self,k).set(s[k])
        self.rows()
    # Models -----------------------------------------------------------------
    def fill(self):
        m=self.n.models;now=self.voice.currentText();self.voice.blockSignals(True);self.voice.clear();self.voice.addItems(m.voices(engine('kokoro')));self.voice.setCurrentText(now if self.voice.findText(now)>=0 else 'am_adam');self.voice.blockSignals(False);self.models.clear()
        for e in CATALOG:
            size=sum(f['size'] for f in e.get('files',[]));top=QTreeWidgetItem(self.models,[e['name'],m.state(e),f'{size/1e6:.0f} MB' if size else '',e['license']]);top.setData(0,Qt.UserRole,(e['id'],None))
            for v,d in e.get('voices',{}).items():
                p=m.find(e,d['file']);i=QTreeWidgetItem(top,[f"{v[3:].title()}   {d['about']}",'Installed' if p else 'Not installed',f"{d['file']['size']/1e6:.1f} MB",e['license']]);i.setData(0,Qt.UserRole,(e['id'],v))
            if e['status']=='supported':top.setExpanded(True)
            else:top.setForeground(0,QColor('#8d8ca8'))
        self.where.setText('New downloads go to '+str(m.folder));self.explain()
    def picked(self):
        i=self.models.currentItem();key=i.data(0,Qt.UserRole) if i else None;return (engine(key[0]),key[1]) if key else (None,None)
    def explain(self):
        e,v=self.picked();m=self.n.models;busy=bool(self.future);self.halt.setEnabled(busy);ok=bool(e) and e['status']=='supported'
        self.get.setEnabled(ok and not busy and bool(m.missing(e,v)));self.test.setEnabled(ok and not busy);self.del_.setEnabled(ok and not busy and any(m.own(e,f).is_file() for f in ([e['voices'][v]['file']] if v else e['files'])))
        if not e:self.about.setText('Nothing is downloaded until you choose Download and confirm.'+('' if self.n.available() else ' The optional speech runtime is missing. See INSTALLATION.md.'));return
        owner='' if not ok or not any(m.find(e,f) and not m.own(e,f).is_file() for f in ([e['voices'][v]['file']] if v else e['files'])) else ' It is kept in the shared Hugging Face folder, so it can only be removed there.'
        self.about.setText(f"{e['about']} Hardware: {e['hardware']} License: {e['license']}. Commercial use: {e['commercial'].lower()}."+owner+('' if ok else ' HoshiFrame cannot use this engine yet, so there is nothing to install.'))
    def ask(self,e,v,who='You'):
        """The only way to a download. Always a person, always with size, source and license."""
        m=self.n.models;size=m.size(e,v);name=e['name']+(f' with the voice {v}' if v else '');q=QMessageBox(self if self.isVisible() else self.e);q.setWindowTitle('Download voice model');q.setTextFormat(Qt.PlainText);q.setText(('' if who=='You' else who+' asks for this download.\n\n')+f'Download {name}?');q.setInformativeText(f"{size/1e6:.1f} MB from huggingface.co/{e['repo']}\nLicense: {e['license']}   Commercial use: {e['commercial'].lower()}\nFolder: {m.folder}")
        q.setStandardButtons(QMessageBox.Yes|QMessageBox.No);q.setDefaultButton(QMessageBox.No);return q
    def download(self):
        e,v=self.picked()
        if e and self.ask(e,v).exec()==QMessageBox.Yes:self.fetch(e,v)
    def fetch(self,e,v,after=None):
        if self.future:raise ValueError('Voice Studio is busy')
        self.cancel_=threading.Event();self.job='download';self.after=after;self.load_bar.setRange(0,1000);self.load_bar.setValue(0);self.load_bar.show();self.future=self.e.tasks.submit(self.n.models.install,e,v,lambda a,b:self.event.emit(('bytes',a,b)),self.cancel_);self.explain()
    def verify(self):
        e,v=self.picked()
        if e and not self.future:self.job='check';self.future=self.e.tasks.submit(self.n.models.verify,e,v);self.about.setText('Checking files…')
    def remove(self):
        e,v=self.picked()
        if e and QMessageBox.question(self,'Remove voice',f"Remove {v or e['name']+' and its voices'} from {self.n.models.folder}?")==QMessageBox.Yes:self.n.close();freed=self.n.models.remove(e,v);self.fill();self.about.setText(f'Removed {freed/1e6:.1f} MB.')
    def folder(self):
        f=QFileDialog.getExistingDirectory(self,'Folder for voice models',str(self.n.models.folder))
        if not f or self.future:return
        try:self.n.close();n=self.n.models.relocate(Path(f)/'HoshiFrame Voices');self.set.setValue('voice_folder015',str(self.n.models.folder));self.fill();self.about.setText(f'Moved {n} files.' if n else 'New downloads use this folder.')
        except OSError as exc:self.about.setText('The folder cannot be used: '+str(exc)[:160])
    def status(self):
        """Compact facts for agents."""
        m=self.n.models;return dict(runtime=self.n.available(),busy=self.job,progress=f'{self.count}/{self.bar.maximum()}' if self.job=='speech' else '',last=self.n.stats,message=self.note.text(),engines=[dict(id=e['id'],status=m.state(e),license=e['license'],installed=m.voices(e),available=[v for v in e.get('voices',{}) if v not in m.voices(e)]) for e in CATALOG])
    def closing(self):self.cancel_.set();self.timer.stop();self.typing.stop()
