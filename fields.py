"""Form rows built from a description. Used by effects, templates and Motion Studio."""
from widgets import *

class Slide(QWidget):
    """Number with a slider. live fires while dragging, done fires once per change."""
    live=Signal(object);done=Signal(object)
    def __init__(self,low,high,value,unit='',whole=False,digits=None):
        super().__init__();self.k=1 if whole or high-low>=50 else 100;self.whole=whole;self.digits=digits or 2
        if digits and not whole:self.k=10**digits
        self.box=QDoubleSpinBox(decimals=0 if whole else digits or (2 if self.k==100 else 1),minimum=low,maximum=high,singleStep=1 if self.k==1 else .1 if self.k==100 else 10/self.k);self.box.setKeyboardTracking(False)
        if unit:self.box.setSuffix(' '+unit)
        self.bar=QSlider(Qt.Horizontal);self.bar.setRange(round(low*self.k),round(high*self.k));self.box.setFixedWidth(88)
        l=QHBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(4);l.addWidget(self.bar,1);l.addWidget(self.box)
        self.set(value);self.bar.valueChanged.connect(self.slid);self.bar.sliderReleased.connect(lambda:self.done.emit(self.value()));self.box.valueChanged.connect(lambda _:(self.sync(),self.done.emit(self.value())))
    def value(self):
        v=self.box.value();return int(round(v)) if self.whole or v==int(v) else round(v,self.digits)
    def sync(self):self.bar.blockSignals(True);self.bar.setValue(round(self.box.value()*self.k));self.bar.blockSignals(False)
    def set(self,v):self.box.blockSignals(True);self.box.setValue(v);self.box.blockSignals(False);self.sync()
    def slid(self,n):
        self.box.blockSignals(True);self.box.setValue(n/self.k);self.box.blockSignals(False)
        (self.live if self.bar.isSliderDown() else self.done).emit(self.value())

class Color(QPushButton):
    done=Signal(object)
    def __init__(self,value):super().__init__();self.set(value);self.clicked.connect(self.ask)
    def set(self,v):self.color=v;self.setText(v);self.setStyleSheet('border-left:18px solid '+v)
    def value(self):return self.color
    def ask(self):
        c=QColorDialog.getColor(QColor(self.color),self)
        if c.isValid():self.set(c.name());self.done.emit(self.color)

class Choice(QComboBox):
    done=Signal(object)
    def __init__(self,items,value):super().__init__();self.addItems(items);self.set(value);self.activated.connect(lambda _:self.done.emit(self.currentText()))
    def set(self,v):self.setCurrentText(str(v))
    def value(self):return self.currentText()
class Font(Choice):
    """A font list. New fonts appear in every open list."""
    lists=[]
    def __init__(self,value):
        from engine.motion import FONTS
        super().__init__((*FONTS,self.more),value);Font.lists.append(self);self.destroyed.connect(lambda _=None,key=id(self):Font.lists.__setitem__(slice(None),[w for w in Font.lists if id(w)!=key]));self.last=value;self.activated.disconnect();self.activated.connect(self.picked)
    more='Import a font…'
    def set(self,v):
        v=str(v)
        if self.findText(v)<0 and self.count():self.insertItem(self.count()-1,v)
        self.setCurrentText(v);self.last=v
    def picked(self,_):
        if self.currentText()!=self.more:self.last=self.currentText();self.done.emit(self.last);return
        from PySide6.QtWidgets import QFileDialog,QMessageBox
        from engine import fonts
        self.setCurrentText(self.last);name=QFileDialog.getOpenFileName(self,'Import a font','','Fonts (*.ttf *.otf)')[0]
        if not name:return
        try:new=fonts.add(name)
        except (ValueError,OSError) as exc:QMessageBox.warning(self,'HoshiFrame Studio',str(exc));return
        Font.refresh();self.set(new);self.done.emit(new)
    @classmethod
    def refresh(cls):
        from engine.motion import FONTS
        for w in cls.lists:
            for name in FONTS:
                if w.findText(name)<0:w.insertItem(w.count()-1,name)
class Check(QCheckBox):
    done=Signal(object)
    def __init__(self,value):super().__init__();self.set(value);self.clicked.connect(self.done.emit)
    def set(self,v):self.setChecked(bool(v))
    def value(self):return self.isChecked()
class Line(QLineEdit):
    done=Signal(object)
    def __init__(self,value):super().__init__();self.set(value);self.editingFinished.connect(lambda:self.text()!=self.old and (setattr(self,'old',self.text()),self.done.emit(self.text())))
    def set(self,v):self.old=v;self.setText(v)
    def value(self):return self.text()
class Body(QPlainTextEdit):
    """Multi-line text. Applied when the field loses the focus or with Ctrl+Enter."""
    done=Signal(object)
    def __init__(self,value,height=90):super().__init__();self.set(value);self.setFixedHeight(height);self.setTabChangesFocus(False);self.setLineWrapMode(QPlainTextEdit.NoWrap);self.setFont(QFont('Consolas',10))
    def set(self,v):
        self.old=v
        if self.toPlainText()!=v:self.setPlainText(v)
    def value(self):return self.toPlainText()
    def flush(self):
        if self.value()!=self.old:self.old=self.value();self.done.emit(self.old)
    def focusOutEvent(self,e):super().focusOutEvent(e);self.flush()
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier:return self.flush()
        super().keyPressEvent(e)

def field(value,choices=None,spec=None):
    if spec:return Color(value) if spec.get('color') else Check(bool(value)) if spec.get('switch') else Slide(spec['min'],spec['max'],value,spec.get('unit',''),spec.get('whole',False),spec.get('digits'))
    if choices:return Choice(choices,value)
    if type(value)==bool:return Check(value)
    if type(value) in (int,float):return Slide(1,200,value,whole=True)
    if isinstance(value,str) and len(value)==7 and value[0]=='#':return Color(value)
    return Body(value) if '\n' in value else Line(value)
def fieldrow_(*items):
    row=box(*items);row.layout().setContentsMargins(0,0,0,0);return row
def clear(form):
    while form.rowCount():form.removeRow(0)
