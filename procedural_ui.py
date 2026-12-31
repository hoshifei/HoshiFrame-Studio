"""Local scene preview. Drafts never change the timeline until Apply."""
import re
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QColor,QSyntaxHighlighter,QFont,QPixmap,QImage
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPlainTextEdit,
    QPushButton,QSlider,QSplitter,QListWidget,QLineEdit,QComboBox)
from engine import procedural,art
from engine.timing import rate

class Syntax(QSyntaxHighlighter):
    def highlightBlock(self,line):
        for i,token in enumerate(re.finditer(r'\S+',line)):
            color=('#bd9cff' if i==1 else token.group() if re.fullmatch('#[a-fA-F0-9]{6}',token.group()) else '#8ae1ff')
            self.setFormat(token.start(),len(token.group()),QColor(color))

class SceneDialog(QDialog):
    def __init__(self,parent,item,p):
        super().__init__(parent)
        self.item=item;self.fps=rate(p)
        self.setWindowTitle('Procedural 3D Studio')
        self.resize(920,540)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel('Seconds    shape    x    y    z    size    spin (°/s)    #RRGGBB'))
        layout.addWidget(QLabel('  ·  '.join(procedural.SHAPES)))
        split=QSplitter()
        self.source=QPlainTextEdit(item['scene'])
        self.source.setFont(QFont('Consolas',11))
        self.source.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.syntax=Syntax(self.source.document())
        self.tree=QListWidget()
        self.tree.itemClicked.connect(self.select)
        self.preview=QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(200,160)
        self.preview.setStyleSheet('background:#101329')
        for part in (self.tree,self.source,self.preview):split.addWidget(part)
        split.setSizes([110,410,360])
        layout.addWidget(split,1)
        search=QHBoxLayout();layout.addLayout(search)
        self.find=QLineEdit();self.find.setPlaceholderText('Find')
        self.replace=QLineEdit();self.replace.setPlaceholderText('Replace with')
        search.addWidget(self.find);search.addWidget(self.replace)
        def button(row,label,fn):
            b=QPushButton(label);b.setAutoDefault(False);b.clicked.connect(fn);row.addWidget(b)
        button(search,'Find next',self.next_match)
        button(search,'Replace all',self.replace_all)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.setRange(0,item['length']-1);layout.addWidget(self.slider)
        self.status=QLabel();layout.addWidget(self.status)
        controls=QHBoxLayout();layout.addLayout(controls)
        self.timer=QTimer(self);self.timer.setInterval(max(1,round(1000/self.fps)))
        self.timer.timeout.connect(self.advance)
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.setInterval(240)
        self.delay.timeout.connect(self.refresh)
        self.source.textChanged.connect(lambda:self.delay.start())
        self.quality=QComboBox();self.quality.addItems(['240','360','540']);controls.addWidget(self.quality)
        self.quality.currentIndexChanged.connect(self.refresh)
        button(controls,'Run',lambda:self.timer.start())
        button(controls,'Stop',self.timer.stop)
        button(controls,'Reset',self.reset)
        button(controls,'Cancel',self.reject)
        button(controls,'Apply',self.apply)
        self.slider.valueChanged.connect(self.refresh)
        self.finished.connect(lambda _: (self.timer.stop(),self.delay.stop()))
        self.last=None;self.refresh()
    def select(self,item):
        cursor=self.source.textCursor()
        cursor.setPosition(self.source.document().findBlockByNumber(self.tree.row(item)).position())
        cursor.select(cursor.SelectionType.LineUnderCursor)
        self.source.setTextCursor(cursor);self.source.setFocus()
    def next_match(self):
        if not self.source.find(self.find.text()):
            cursor=self.source.textCursor();cursor.setPosition(0);self.source.setTextCursor(cursor)
            self.source.find(self.find.text())
    def replace_all(self):
        a=self.find.text();b=self.replace.text();s=self.source.toPlainText()
        if a and len(s)+s.count(a)*(len(b)-len(a))<=4096:self.source.setPlainText(s.replace(a,b))
    def advance(self):
        self.slider.setValue((self.slider.value()+1)%self.item['length'])
    def reset(self):
        self.timer.stop();self.slider.setValue(0);self.refresh()
    def apply(self):
        if self.refresh():self.accept()
    def refresh(self):
        source=self.source.toPlainText()
        try:
            procedural.parse(source)
            if self.last!=source:
                self.tree.clear()
                for i,line in enumerate(source.splitlines(),1):
                    self.tree.addItem(f"{i}   {line.split()[1] if line.strip() else ''}")
                self.last=source
            frame=self.slider.value()
            d=art.at(dict(self.item,scene=source),self.item['at']+frame,self.fps)
            n=int(self.quality.currentText())
            pic=procedural.picture(d,n,n)
            image=QImage(pic.tobytes(),n,n,QImage.Format_RGBA8888).copy()
            self.preview.setPixmap(QPixmap.fromImage(image))
            self.status.setText(f"Frame {frame}    •    {d['time']:.2f} s")
            return True
        except ValueError as error:
            self.timer.stop();self.status.setText(str(error));return False
