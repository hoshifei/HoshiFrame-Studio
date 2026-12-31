"""Frame size, shape and frame rate of the project. Opens from the button above the program monitor."""
from widgets import *
import services
from engine import format as shape
from engine.timing import rate

class FormatPanel(QFrame):
    POLICY=[('Adapt',"adapt"),('Keep sizes','preserve'),('Fit all','fit'),('Fill frame','fill')]
    def __init__(self,e):
        super().__init__(e,Qt.Popup);self.e=e;self.setObjectName('page');self.setFrameShape(QFrame.StyledPanel);p=e.p
        self.preset=QComboBox();self.preset.addItems([*shape.PRESETS,'Custom'])
        self.w=QSpinBox(minimum=64,maximum=4096,singleStep=2,value=p['w']);self.h=QSpinBox(minimum=64,maximum=4096,singleStep=2,value=p['h']);self.ratio=QLabel();self.ratio.setMinimumWidth(52)
        self.rate=QComboBox();self.rate.setEditable(True);self.rate.addItems(['23.976','24','25','29.97','30','48','50','59.94','60','120']);self.rate.setCurrentText(f'{rate(p):.5g}')
        self.policy=QComboBox();[self.policy.addItem(n,k) for n,k in self.POLICY];self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted')
        self.time=QComboBox();self.time.addItem('Keep the timing in seconds','time');self.time.addItem('Keep frame numbers','frames')
        self.problem=QLabel();self.problem.setWordWrap(True);self.problem.setStyleSheet('color:#ffb39d');self.swap=btn('⇄',self.turn,'mini');self.swap.setToolTip('Swap width and height')
        f=QFormLayout(self);f.setContentsMargins(16,14,16,14);f.setVerticalSpacing(9);f.addRow('Preset',self.preset);f.addRow('Size',box(self.w,QLabel('×'),self.h,self.swap,self.ratio));f.addRow('Frame rate',self.rate);f.addRow('Existing content',self.policy);f.addRow(self.about);f.addRow('Existing timing',self.time);f.addRow(self.problem)
        self.apply_=btn('Apply',self.apply,'primary');f.addRow(box(None,btn('Cancel',self.close),self.apply_))
        for row in self.findChildren(QWidget):
            if row.layout() and row is not self and isinstance(row.layout(),QHBoxLayout):row.layout().setContentsMargins(0,0,0,0)
        self.preset.activated.connect(self.choose);self.policy.currentIndexChanged.connect(self.sync)
        for s in (self.w,self.h):s.valueChanged.connect(self.sync)
        self.rate.currentTextChanged.connect(self.sync);self.setMinimumWidth(370);self.sync()
    def choose(self,_=None):
        size=shape.PRESETS.get(self.preset.currentText())
        if size:self.w.setValue(size[0]);self.h.setValue(size[1])
    def turn(self):a,b=self.w.value(),self.h.value();self.w.setValue(b);self.h.setValue(a)
    def sync(self,*_):
        size=(self.w.value(),self.h.value());p=self.e.p;self.ratio.setText(shape.aspect(*size));now=self.preset.currentText()
        if shape.PRESETS.get(now)!=size:self.preset.setCurrentText(next((k for k,v in shape.PRESETS.items() if v==size),'Custom'))
        resized=size!=(p['w'],p['h']);self.policy.setEnabled(resized and bool(p['clips'] or p.get('layers')));self.about.setText(shape.POLICIES[self.policy.currentData()]+'.');self.problem.setText('')
        try:retimed=shape.parse_rate(self.rate.currentText())!=(p['fps'],bool(p.get('ntsc')))
        except ValueError as exc:retimed=False;self.problem.setText(str(exc))
        self.time.setEnabled(retimed and bool(p['clips'] or p.get('layers')));self.apply_.setEnabled((resized or retimed) and not self.problem.text())
    def apply(self):
        try:notes=services.change_format(self.e,self.w.value(),self.h.value(),self.rate.currentText(),self.policy.currentData(),self.time.currentData())
        except ValueError as exc:self.problem.setText(str(exc));return
        self.close();self.e.notify('\n'.join(['Project is now '+self.e.format_text()+'. Undo returns to the earlier format.',*notes]))
    def open_at(self,w):
        self.adjustSize();spot=w.mapToGlobal(QPoint(0,w.height()+3));area=w.screen().availableGeometry();self.move(max(area.left(),min(spot.x(),area.right()-self.width())),max(area.top(),min(spot.y(),area.bottom()-self.height())));self.show();self.preset.setFocus()
