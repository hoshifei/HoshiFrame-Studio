import tempfile,threading,wave,json,shutil,uuid
from widgets import *
from engine.media import mix,samples,RATE
from engine.timing import rate
from engine.resources import limits
from engine.project import end,edit

def prepare(p,folder,abort):
    total=samples(p,end(p))
    with wave.open(str(folder/'input.wav'),'wb') as w:
        w.setparams((1,2,16000,0,'NONE',''))
        for i in range(0,total,RATE):
            if abort.is_set():return
            pcm=mix(p,i,min(RATE,total-i))
            out=pcm[:len(pcm)//3*3].reshape(-1,6).mean(axis=1)
            w.writeframes((out.clip(-1,1)*32767).astype('<i2').tobytes())

def cues(folder,p):
    result=[]
    for a,b,text in json.loads((folder/'cues.json').read_text(encoding='utf8')):
        start=round(a*rate(p));stop=min(end(p),round(b*rate(p)))
        if stop>start:result.append(dict(at=start,stop=stop,text=text))
    if not result:raise ValueError('No usable speech intervals')
    return result

class Speech(QDialog):
    def __init__(self,e):
        super().__init__(e)
        self.e=e
        self.setWindowTitle('Local speech   /   CPU')
        self.resize(540,380)
        self.mode=QComboBox();self.mode.addItems(['Whisper Base   •   Caption timeline mix','Kokoro   •   am_adam   /   US English'])
        self.text=QPlainTextEdit(placeholderText='Enter narration…')
        self.lang=QLineEdit(placeholderText='Automatic language, or ISO code such as en')
        self.speed=QDoubleSpinBox(minimum=.6,maximum=1.6,value=1,singleStep=.1)
        self.note=QLabel('Runs offline. Review generated speech and captions before use.')
        self.note.setWordWrap(True)
        self.start_button=btn('Generate',self.run,'primary')
        self.cancel=btn('Close',self.reject)
        l=QVBoxLayout(self)
        for w in (self.mode,self.lang,self.text,self.speed,self.note,box(None,self.cancel,self.start_button)):l.addWidget(w)
        self.mode.currentIndexChanged.connect(self.switch)
        self.switch(0)
        self.busy=self.held=False
        self.timer=QTimer(self);self.timer.timeout.connect(self.check)
    def switch(self,i):
        self.text.setVisible(bool(i));self.speed.setVisible(bool(i));self.lang.setVisible(not i)
    def run(self):
        folder=Path(__file__).parent
        self.python=folder/'.ai/Scripts/python.exe'
        if not self.python.exists():self.note.setText('Missing optional .ai environment. See INSTALLATION.md.');return
        self.voice=bool(self.mode.currentIndex())
        self.p=self.e.p
        if (self.voice and not self.text.toPlainText().strip()) or (not self.voice and not end(self.p)):
            self.note.setText('Enter narration or add media first.');return
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        options=dict(task='voice' if self.voice else 'caption',text=self.text.toPlainText(),speed=self.speed.value(),language=self.lang.text().strip())
        (self.folder/'job.json').write_text(json.dumps(options),encoding='utf8')
        self.busy=True;self.start_button.setEnabled(False);self.mode.setEnabled(False);self.cancel.setText('Cancel')
        self.abort=threading.Event()
        self.process=None
        self.future=None if self.voice else self.e.tasks.submit(prepare,self.p,self.folder,self.abort)
        self.note.setText('Preparing audio…')
        self.timer.start(150)
    def reject(self):
        if not self.busy:return super().reject()
        self.abort.set()
        if self.process:self.process.kill()
    def check(self):
        if self.future and not self.future.done():return
        if self.process and self.process.state()!=QProcess.NotRunning:return
        try:
            if self.abort.is_set():return self.finish('Cancelled')
            if self.future:self.future.result()
            if self.process is None:
                if not limits.heavy.acquire(blocking=False):self.note.setText('Waiting for '+(limits.job or 'another job')+' to finish…');return
                self.held=True;limits.job='Speech'
                self.process=QProcess(self)
                self.process.readyReadStandardOutput.connect(self.progress)
                self.note.setText('Loading local model…')
                self.process.start(str(self.python),['-I',str(Path(__file__).with_name('speech_worker.py')),str(self.folder/'job.json')])
                return
            if self.process.exitCode() or self.process.error()==QProcess.FailedToStart:
                raise ValueError(bytes(self.process.readAllStandardError()).decode(errors='replace')[-350:] or self.process.errorString())
            if self.e.p is not self.p:raise ValueError('Timeline changed. Run again on the current revision.')
            if self.voice:
                directory=self.e.path.parent/'Generated';directory.mkdir(exist_ok=True)
                dest=directory/('Voice-'+uuid.uuid4().hex[:10]+'.wav')
                with dest.open('xb') as f, (self.folder/'voice.wav').open('rb') as source:shutil.copyfileobj(source,f)
                from engine.media import probe
                key=uuid.uuid4().hex
                project=dict(self.p,media=self.p['media']|{key:probe(dest,rate(self.p))})
                self.e.commit(edit(project,[dict(action='append',media=key,track='A2',at=self.e.f)]))
            else:
                self.e.commit(dict(self.p,captions=self.p.get('captions',[])+cues(self.folder,self.p)))
                self.e.panels.open(self.e.subs)
            self.finish('Done')
            self.accept()
        except Exception as exc:self.finish(str(exc))
    def progress(self):
        self.note.setText(bytes(self.process.readAllStandardOutput()).decode(errors='replace')[-180:])
    def finish(self,msg):
        self.busy=False;self.timer.stop()
        if self.held:self.held=False;limits.job='';limits.heavy.release()
        self.cancel.setText('Close');self.start_button.setEnabled(True);self.mode.setEnabled(True)
        self.note.setText(msg)
        self.tmp.cleanup()
