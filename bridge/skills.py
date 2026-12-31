"""Instruction text only. Never evaluate skill contents."""
from PySide6.QtWidgets import *
from pathlib import Path
from widgets import box,btn

from engine.skills import entries,validate_skills

class Library(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e
        self.name=QComboBox();self.name.setEditable(True)
        self.name.addItems(entries(e.p))
        self.body=QPlainTextEdit()
        self.enabled=QCheckBox('Available to connected agents for this project')
        self.name.currentTextChanged.connect(self.select)
        self.select(self.name.currentText())
        l=QVBoxLayout(self)
        for w in (QLabel('Project instructions   •   Review untrusted text before enabling.'),self.name,self.body,self.enabled,
                  box(btn('New',lambda:self.name.setEditText('')),btn('Import text',self.load),btn('Export text',self.write),btn('Save to project',self.save,'primary'))):l.addWidget(w)
    def select(self,name):
        item=entries(self.e.p).get(name,dict(text='',enabled=False))
        self.body.setPlainText(item['text']);self.enabled.setChecked(item['enabled'])
    def save(self):
        name=self.name.currentText().strip()
        data=self.e.p.get('skills',{})|{name:dict(text=self.body.toPlainText(),enabled=self.enabled.isChecked())}
        validate_skills(data)
        self.e.commit(dict(self.e.p,skills=data))
        if self.name.findText(name)<0:self.name.addItem(name)
    def load(self):
        path=QFileDialog.getOpenFileName(self,'Import untrusted instructions','','Text (*.txt *.md)')[0]
        if path:
            if Path(path).stat().st_size>24000:raise ValueError('Use up to 6000 characters')
            self.name.setEditText(Path(path).stem)
            self.body.setPlainText(Path(path).read_text(encoding='utf-8'))
            self.enabled.setChecked(False)
    def write(self):
        path=QFileDialog.getSaveFileName(self,'New text file','','Text (*.txt)')[0]
        if path:
            with open(path,'x',encoding='utf-8') as f:f.write(self.body.toPlainText())
