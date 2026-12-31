"""Performance settings. Every control changes engine.resources.limits at once."""
from widgets import *
from work import jobs
from engine import gpu
from engine.resources import limits,MODES,memory,usage,trim

NOTES={'Eco':'Small previews, two decoder threads and little memory. For laptops on battery or with many programs open.',
    'Balanced':'Previews follow the monitor size with moderate memory use. A good default.',
    'Performance':'Sharper previews and a larger cache. Needs a computer with free memory.'}
def proxies_folder():return QStandardPaths.writableLocation(QStandardPaths.CacheLocation)+'/proxies'
def restore(settings):
    text=settings.value('performance015')
    if text:limits.read(text)
    gpu.enabled=limits.gpu

class Performance(QDialog):
    def __init__(self,parent,settings,editor=None):
        super().__init__(parent)
        self.settings,self.editor=settings,editor
        self.setWindowTitle('Performance and hardware');self.resize(560,640)
        self.mode=QComboBox();self.mode.addItems(MODES)
        self.note=QLabel();self.note.setWordWrap(True);self.note.setObjectName('muted')
        self.fields={}
        def number(key,low,high,step,suffix,special=''):
            w=QSpinBox(minimum=low,maximum=high,singleStep=step,suffix=suffix);w.setSpecialValueText(special)
            w.valueChanged.connect(lambda v:self.change(**{key:v}));self.fields[key]=w;return w
        form=QFormLayout(self);form.setContentsMargins(22,18,22,18);form.setVerticalSpacing(9)
        form.addRow('Mode',self.mode);form.addRow(self.note)
        form.addRow('Largest paused preview (Auto)',number('preview',320,4096,160,' px'))
        form.addRow('Largest playing preview (Auto)',number('play',320,4096,160,' px'))
        form.addRow('Preview memory',number('cache',16,1024,16,' MB'))
        form.addRow('Threads per video',number('threads',0,32,1,'','Automatic'))
        self.gpu=QCheckBox('Compose pictures and effects on the graphics card')
        self.decode=QCheckBox('Read video with the graphics card during exports');self.encode=QCheckBox('Encode exports on the graphics card')
        self.kind=QComboBox();self.kind.addItems(['Automatic • graphics card with a fallback','Processor only','Custom']);self.device=QComboBox();self.device.addItem('Automatic • fastest graphics card','Auto');self.device.addItem('Power saving • Windows decides','Power saving')
        self.device.setToolTip('Applies to HoshiFrame Studio only, from its next start. Windows settings are not changed.')
        self.kind.activated.connect(self.whole);self.device.activated.connect(lambda _:self.change(device=self.device.currentData()));self.decode.toggled.connect(lambda v:self.change(decode=v));self.encode.toggled.connect(lambda v:self.change(encode=v))
        self.pause=QCheckBox('Pause background work during playback')
        self.auto=QCheckBox('Build preview proxies automatically for video wider than')
        self.gpu.toggled.connect(lambda v:self.change(gpu=v));self.pause.toggled.connect(lambda v:self.change(pause=v));self.auto.toggled.connect(lambda v:self.change(auto_proxy=v))
        hardware=QLabel('Hardware');hardware.setObjectName('section');form.addRow(hardware);form.addRow('Use',self.kind);form.addRow('Graphics card',self.device);form.addRow(self.gpu);form.addRow(self.decode);form.addRow(self.encode);form.addRow('Graphics memory for kept pictures',number('vram',64,4096,64,' MB'));form.addRow(self.pause)
        form.addRow(self.auto,number('proxy',0,8192,320,' px','Any size'))
        form.addRow('Proxy disk limit',number('disk',256,102400,256,' MB'))
        self.state=QLabel();self.state.setWordWrap(True);form.addRow(self.state)
        self.clean=btn('Delete proxies',self.clear);form.addRow(box(self.clean,btn('Clear preview memory',self.flush),None,btn('Done',self.accept,'primary')))
        self.mode.activated.connect(lambda _:self.change(self.mode.currentText()))
        self.timer=QTimer(self);self.timer.timeout.connect(self.status);self.timer.start(1500)
        self.fill()
    def fill(self):
        every=[*self.fields.values(),self.mode,self.gpu,self.pause,self.auto,self.decode,self.encode,self.kind,self.device]
        for w in every:w.blockSignals(True)
        self.mode.setCurrentText(limits.mode);self.note.setText(NOTES[limits.mode])
        for key,w in self.fields.items():w.setValue(getattr(limits,key))
        self.gpu.setChecked(limits.gpu);self.decode.setChecked(limits.decode);self.encode.setChecked(limits.encode);self.device.setCurrentIndex(self.device.findData(limits.device));on=(limits.gpu,limits.decode,limits.encode);self.kind.setCurrentIndex(0 if all(on) else 1 if not any(on) else 2)
        self.pause.setChecked(limits.pause);self.auto.setChecked(limits.auto_proxy)
        for w in every:w.blockSignals(False)
        self.status()
    def change(self,mode=None,**values):
        limits.set(mode,**values);gpu.enabled=limits.gpu
        self.settings.setValue('performance015',limits.text());self.fill()
        if self.editor:self.editor.limits_changed()
    def whole(self,i):
        if i<2:self.change(gpu=i==0,decode=i==0,encode=i==0)
    def status(self):
        free,total=memory();size,files=usage(proxies_folder())
        name=gpu.state['name'] if gpu.state['ready'] else 'Not available'+(' ('+gpu.state['reason']+')' if gpu.state['reason'] else '')
        last=next((j.report for j in reversed(jobs().items.values()) if j.report and j.report.end),None);from exports_ui import encoder_name
        text=f"\nLast export: {last.compositor}, {encoder_name(last.encoder)}, {last.fps():.1f} fps"+''.join('\n   '+n for n in last.notes) if last else '\nLast export: none in this session. Which encoder really works is known after an export or Render → Test and select encoder.'
        self.state.setText(f'Active graphics: {name}{text}\nMemory: {free/1024:.1f} of {total/1024:.1f} GB free\nProxies: {len(files)} files, {size/2**20:.0f} MB'+(f'\nRunning now: {limits.job}' if limits.job else ''))
        self.clean.setEnabled(bool(files))
    def clear(self):
        """Proxies are generated copies. Originals are never touched."""
        if self.editor:
            if self.editor.job:return self.editor.notify('Wait for the current job to finish.')
            self.editor.drop_proxies()
        trim(proxies_folder(),0);self.status()
    def flush(self):
        if self.editor:self.editor.flush()
        self.status()
