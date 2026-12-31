"""Export settings. The dialog only prepares a checked plan. The work itself runs in the background."""
import threading
from widgets import *
import services
from engine.project import end
from engine.timing import rate
from engine.media import Render
from engine.exporting import QUALITY,bitrate_for
from engine import formats as F
from engine.resources import limits

class Delivery(QDialog):
    FORMATS={'Project size':None,'2160p':2160,'1440p':1440,'1080p':1080,'720p':720,'540p • small review file':540}
    ready=Signal(int,object)
    def __init__(self,e):
        super().__init__(e)
        self.setWindowTitle('Export   /   HoshiFrame Studio');self.resize(860,560);self.e=e;p=e.p;self.turn=0;self.stopper=threading.Event();self.per=None;self.plan=None
        self.ending='.mp4';self.name=QLineEdit(self.free(e.path.stem));self.folder=QLineEdit(str(e.path.parent));last=e.settings.value('export_folder016','')
        if last and Path(last).is_dir():self.folder.setText(last);self.name.setText(self.free(e.path.stem))
        self.format=QComboBox();self.format.addItems(self.FORMATS)
        self.speed=QComboBox();self.speed.addItem(f'Project   •   {rate(p):.5g} fps',None);[self.speed.addItem(f'{n:g} fps',n) for n in (24,25,30,50,60) if abs(n-rate(p))>.001]
        self.codec=QComboBox();gone=[]
        for k,f in F.FORMATS.items():
            why=F.missing(k)
            if why:gone.append(f"{f[0].split(' — ')[0]} is not offered. {why}");continue
            self.codec.addItem(f[0],k);self.codec.setItemData(self.codec.count()-1,f[5],Qt.ToolTipRole)
        self.codec.setCurrentIndex(max(0,self.codec.findData(e.codec)));self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted');self.gone=' '.join(dict.fromkeys(gone))
        self.hard=QCheckBox('Encode on the graphics card when it works');self.hard.setChecked(limits.encode);self.hard.setToolTip('When the graphics card cannot start, the processor encodes and the result says so.')
        self.quality=QComboBox();self.quality.addItems([*QUALITY,'Custom']);self.quality.setCurrentText('Standard')
        self.bitrate=QSpinBox(minimum=1,maximum=400,suffix=' Mbit/s',value=8);self.audio=QComboBox();self.audio.addItems(['128','192','256','320']);self.audio.setCurrentIndex(1);self.sound=QLabel()
        self.a=QSpinBox(maximum=end(p)-1,value=e.inpoint);self.b=QSpinBox(minimum=1,maximum=end(p),value=e.outpoint or end(p))
        self.size=QLabel();self.eta=QLabel();self.eta.setWordWrap(True);self.eta.setObjectName('muted');self.warning=QLabel();self.warning.setWordWrap(True);self.warning.setStyleSheet('color:#ffb4ac')
        self.preview=QLabel(alignment=Qt.AlignCenter);self.preview.setFixedSize(340,300)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.refresh);self.a.valueChanged.connect(lambda _:self.timer.start(150))
        main=QHBoxLayout(self);main.addWidget(box(QLabel('First frame of the range'),self.preview,self.size,self.eta,None,vertical=True));form=QFormLayout();form.setVerticalSpacing(9);main.addLayout(form,1)
        form.addRow('Format',self.codec);form.addRow(self.about);form.addRow('File name',self.name);form.addRow('Folder',box(self.folder,btn('…',self.browse)));form.addRow('Resolution',self.format);form.addRow('Frame rate',self.speed);form.addRow('Quality',box(self.quality,self.bitrate));form.addRow(self.hard);form.addRow(self.sound,self.audio)
        form.addRow('Range in frames',box(self.a,QLabel('to'),self.b,btn('All',self.all)));form.addRow(self.warning);self.go=btn('Export',self.submit,'primary');form.addRow(box(None,btn('Hardware…',self.hardware),btn('Cancel',self.reject),self.go))
        for w in self.findChildren(QWidget):
            if isinstance(w.layout(),QHBoxLayout) and w is not self:w.layout().setContentsMargins(0,0,0,0)
        self.quality.currentTextChanged.connect(self.estimate);self.format.currentTextChanged.connect(self.estimate);self.speed.currentTextChanged.connect(self.estimate);self.codec.currentIndexChanged.connect(self.chosen);self.hard.toggled.connect(self.estimate)
        for f in (self.a,self.b):f.valueChanged.connect(self.estimate)
        self.bitrate.valueChanged.connect(self.typed);self.audio.currentTextChanged.connect(self.estimate);self.name.textChanged.connect(self.estimate);self.folder.textChanged.connect(self.estimate)
        self.ready.connect(self.measured);self.probe=QTimer(self);self.probe.setSingleShot(True);self.probe.timeout.connect(self.measure);self.refresh();self.chosen()
    def free(self,stem):
        folder=Path(self.folder.text()) if hasattr(self,'folder') else self.e.path.parent;n=1
        while (folder/f'{stem}{"" if n==1 else " "+str(n)}{self.ending}').exists():n+=1
        return f'{stem}{"" if n==1 else " "+str(n)}{self.ending}'
    def chosen(self,*_):
        """Another format: its usual ending, its sound and only the settings that matter for it."""
        k=self.codec.currentData() or 'mp4';f=F.FORMATS.get(k,F.FORMATS['mp4']);only=k in F.SOUND_ONLY;self.about.setText((f[5]+' '+self.gone).strip())
        text=self.name.text().strip();old=Path(text).suffix.lower()
        if old in F.ENDINGS and old not in f[1]:self.ending=f[1][0];self.name.setText(self.free(text[:-len(old)]))
        rates=F.RATES.get(f[3]);now=self.audio.currentText();self.audio.blockSignals(True);self.audio.clear();self.audio.addItems([str(n) for n in rates or (192,)]);self.audio.setCurrentText(now if rates and now in map(str,rates) else '192');self.audio.blockSignals(False)
        self.audio.setEnabled(bool(rates));self.sound.setText('Sound • '+F.AUDIO_LABELS[f[3]]+(' kbit/s' if rates else ''))
        for w in (self.format,self.speed):w.setEnabled(not only)
        for w in (self.quality,self.bitrate):w.setEnabled(not only and k not in ('lossless','copy'))
        self.hard.setEnabled(any(c in F.HARDWARE and c in F.built() for c in f[2]));self.estimate()
    def refresh(self):
        try:self.preview.setPixmap(pix(Render().picture(self.e.p,self.a.value(),360)).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        except Exception as exc:self.preview.setText(str(exc))
    def browse(self):
        folder=QFileDialog.getExistingDirectory(self,'Output location',self.folder.text())
        if folder:self.folder.setText(folder)
    def hardware(self):self.e.performance();self.hard.setChecked(limits.encode);self.per=None;self.estimate()
    def all(self):self.a.setValue(0);self.b.setValue(end(self.e.p))
    def pixels(self):
        p=self.e.p;short=self.FORMATS[self.format.currentText()];k=1 if short is None else short/min(p['w'],p['h']);return tuple(max(64,round(p[n]*k/2)*2) for n in ('w','h'))
    def typed(self):self.quality.blockSignals(True);self.quality.setCurrentText('Custom');self.quality.blockSignals(False);self.estimate()
    def check(self):
        text=self.name.text().strip()
        if not text:raise ValueError('Type a file name.')
        size=self.pixels();return services.export_plan(self.e.p,Path(self.folder.text())/text,'Standard',self.codec.currentData(),self.a.value(),self.b.value(),None if self.kind() in ('lossless','copy',*F.SOUND_ONLY) else self.bitrate.value()*1_000_000,int(self.audio.currentText()),size,self.speed.currentData(),self.hard.isChecked())
    def kind(self):return self.codec.currentData() if self.codec.currentData() in F.FORMATS else 'mp4'
    def estimate(self,*_):
        if self.quality.currentText()!='Custom':self.bitrate.blockSignals(True);self.bitrate.setValue(min(400,max(1,round(bitrate_for(*self.pixels(),self.quality.currentText(),self.kind())/1e6))));self.bitrate.blockSignals(False)
        try:plan=self.check()
        except ValueError as exc:self.size.setText('');self.warning.setText(str(exc));self.go.setEnabled(False);return
        self.go.setEnabled(True);w,h=plan['size'];self.warning.setText('\n'.join(plan['warnings']));self.size.setText(('Only sound' if plan['format'] in F.SOUND_ONLY else f"{w} × {h}")+f"   •   {plan['seconds']:.2f} s   •   about {plan['bytes']/1e6:.1f} MB");self.turn+=1;self.eta.setText('Measuring the speed on a few frames…');self.probe.start(500)
    def measure(self):
        try:plan=self.check()
        except ValueError:return
        turn,p,stop=self.turn,self.e.p,self.stopper
        if limits.job:self.eta.setText('The time is measured when '+limits.job.lower()+' is finished.');return
        def work():
            try:r=services.measure_speed(p,plan,stop)
            except Exception:r=None
            try:self.ready.emit(turn,r)
            except RuntimeError:pass
        self.e.analysis.submit(work)
    def measured(self,turn,r):
        if turn!=self.turn:return
        from exports_ui import clock
        self.eta.setText(f"About {clock(r['estimated_seconds'])} on this computer, estimated from a few frames. Picture: {r['compositor']}." if r else 'The export time could not be estimated.')
    def submit(self):
        try:self.plan=self.check()
        except ValueError as exc:self.warning.setText(str(exc));return
        self.dest=self.plan['dest'];self.e.settings.setValue('export_folder016',str(self.dest.parent));self.accept()
    def done(self,r):self.stopper.set();super().done(r)
