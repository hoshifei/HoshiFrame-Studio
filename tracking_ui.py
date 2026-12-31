from widgets import *
from engine.project import edit
from engine.tracker import follow,key_ops
import threading

def mask(e):
    c=e.current()
    if not c or c['track'][0]!='V':raise ValueError('Select a video clip')
    data=c.get('mask') or dict(shape='Ellipse',x=500,y=500,width=700,height=700,feather=30,invert=False)
    d=QDialog(e);d.setWindowTitle('Clip mask   /   1000 = full dimension')
    form=QFormLayout(d)
    fields={}
    for k,v in data.items():
        if k=='shape':
            s=QComboBox();s.addItems(['Ellipse','Rectangle']);s.setCurrentText(v)
        elif k=='invert':
            s=QCheckBox();s.setChecked(v)
        else:s=QSpinBox(minimum=1 if k in ('width','height') else 0,maximum=1000,value=v)
        fields[k]=s;form.addRow(k.title(),s)
    form.addRow(box(btn('Remove',lambda:d.done(2)),btn('Cancel',d.reject),btn('Apply',d.accept,'primary')))
    result=d.exec()
    if result:
        item={k:(v.currentText() if k=='shape' else v.isChecked() if k=='invert' else v.value()) for k,v in fields.items()}
        e.op('mask',mask=item if result==1 else None)

class Track(QDialog):
    progress=Signal(int)
    def __init__(self,e):
        super().__init__(e)
        self.e=e;self.future=None;self.points=[]
        self.setWindowTitle('Track layer center   /   Translation only')
        l=QVBoxLayout(self)
        l.addWidget(QLabel('Place the selected layer center on a textured detail.\nThe tracker samples underlying footage without Canvas or captions.'))
        self.count=QSpinBox(minimum=2,maximum=360,value=48,suffix=' frames')
        self.bar=QProgressBar()
        self.info=QLabel('Apply replaces existing X/Y keys inside the measured range.')
        self.progress.connect(self.bar.setValue)
        self.start_button=btn('Analyze',self.run)
        self.apply_button=btn('Apply keys',self.apply,'primary');self.apply_button.setEnabled(False)
        for w in (self.count,self.bar,self.info,box(self.start_button,btn('Cancel',self.reject),self.apply_button)):l.addWidget(w)
        self.poll=QTimer(self);self.poll.timeout.connect(self.check)
    def run(self):
        self.e.stop();self.p=self.e.p;self.key=self.e.canvas.selected
        self.abort=threading.Event()
        self.future=self.e.tasks.submit(follow,self.p,self.key,self.e.f,self.count.value(),self.abort,self.progress.emit)
        self.start_button.setEnabled(False);self.apply_button.setEnabled(False);self.poll.start(100)
    def check(self):
        if not self.future.done():return
        self.poll.stop();task,self.future=self.future,None
        self.start_button.setEnabled(True)
        try:
            self.points=task.result()
            if len(self.points)<2:self.info.setText('Lost the point. Try another feature.');return
            self.info.setText(f'{len(self.points)} frames   •   minimum correlation {min(x[3] for x in self.points):.2f}')
            self.apply_button.setEnabled(True)
        except Exception as ex:self.info.setText(str(ex))
    def apply(self):
        if self.e.p is not self.p:raise ValueError('Project changed. Analyze again.')
        self.e.commit(edit(self.p,[key_ops(self.p,self.key,self.points)]));self.accept()
    def reject(self):
        if self.future:self.abort.set()
        super().reject()
