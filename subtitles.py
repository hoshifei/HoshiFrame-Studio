from widgets import *
from engine.captions import parse,subtitle
from engine.project import end
from engine.timing import rate

def read_cues(name,fps):
    text=Path(name).read_text(encoding='utf-8-sig')
    if Path(name).suffix.lower()!='.lrc':return parse(text,fps)
    from engine.lyrics import read
    cues=read(text,fps)[1]
    if not cues:raise ValueError('This LRC file has no times.')
    return cues

class Subtitles(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e
        self.search=QLineEdit(placeholderText='Search caption text')
        self.search.textChanged.connect(self.refresh)
        self.cues=QListWidget()
        self.cues.itemClicked.connect(lambda i:e.seek(e.p['captions'][i.data(Qt.UserRole)]['at']))
        self.cues.itemDoubleClicked.connect(lambda _:self.change())
        self.burn=QCheckBox('Burn into video')
        self.burn.clicked.connect(lambda v:e.commit(dict(e.p,burn=v)))
        from fields import Font,Choice,Slide,Color,Check
        from engine.captions import STYLES,STYLE
        from engine.motion import FONTS
        self.look=dict(style=Choice(STYLES,'Classic'),font=Font('Segoe UI Bold'),size=Slide(20,200,60,whole=True),y=Slide(50,1000,900,whole=True),words=Slide(0,12,0,whole=True),color=Color('#ffffff'),accent=Color('#ffd84d'),upper=Check(False))
        self.look['words'].setToolTip('Words shown at once. 0 shows the whole caption.');self.look['style'].setToolTip('Word timing is estimated from word length inside each caption.')
        form=QFormLayout();self.look_form=form
        for k,w in self.look.items():
            w.done.connect(lambda _:self.restyle());form.addRow({'y':'Height','words':'Words at once','upper':'Capitals'}.get(k,k.title()),w)
        l=QVBoxLayout(self)
        for w in [self.search,self.cues,self.burn,box(btn('+ Cue',lambda:self.change(True)),btn('Edit',self.change),btn('−',self.remove)),box(btn('Import',self.load),btn('Save SRT / VTT',self.write))]:l.addWidget(w)
        l.addLayout(form)
    def restyle(self):
        from engine.captions import STYLE
        s={k:w.value() for k,w in self.look.items()};self.e.apply([dict(action='caption_style',style=None if s==STYLE else s)])
    def refresh(self,*args):
        from engine.captions import STYLE
        s=STYLE|self.e.p.get('caption_style',{})
        for k,w in self.look.items():
            w.set(s[k])
            if k!='style':self.look_form.setRowVisible(w,'caption_style' in self.e.p)
        self.cues.clear()
        self.burn.setChecked(self.e.p.get('burn',True))
        for i,c in enumerate(self.e.p.get('captions',[])):
            if self.search.text().casefold() not in c['text'].casefold():continue
            it=QListWidgetItem(tc(c['at'],self.e.p['fps'])+'   '+c['text'],self.cues);it.setData(Qt.UserRole,i)
    def change(self,add=False):
        items=list(self.e.p.get('captions',[]))
        if not add and not self.cues.currentItem():return
        idx=len(items) if add else self.cues.currentItem().data(Qt.UserRole)
        if add:items.append(dict(at=self.e.f,stop=self.e.f+2*self.e.p['fps'],text=''))
        c=items[idx]
        dialog=QDialog(self);dialog.setWindowTitle('Caption')
        form=QFormLayout(dialog)
        a=QSpinBox(maximum=10000000,value=c['at']);b=QSpinBox(maximum=10000000,value=c['stop'])
        body=QPlainTextEdit(c['text'])
        form.addRow('First frame',a);form.addRow('End (exclusive)',b);form.addRow(body);form.addRow(btn('Apply',dialog.accept,'primary'))
        if dialog.exec():
            items[idx]=dict(at=a.value(),stop=b.value(),text=body.toPlainText().strip())
            self.e.commit(dict(self.e.p,captions=items))
    def remove(self):
        if self.cues.currentItem():
            items=list(self.e.p['captions']);items.pop(self.cues.currentItem().data(Qt.UserRole))
            self.e.commit(dict(self.e.p,captions=items))
    def load(self):
        name=QFileDialog.getOpenFileName(self,'Append subtitles','','Subtitles and lyrics (*.srt *.vtt *.lrc)')[0]
        if name:self.e.commit(dict(self.e.p,captions=self.e.p.get('captions',[])+read_cues(name,rate(self.e.p))))
    def write(self):
        path,kind=QFileDialog.getSaveFileName(self,'New subtitle file','','SubRip (*.srt);;WebVTT (*.vtt)')
        if path:
            if not Path(path).suffix:path+='.vtt' if 'vtt' in kind else '.srt'
            with open(path,'x',encoding='utf8') as f:f.write(subtitle(self.e.p.get('captions',[]),rate(self.e.p),path.lower().endswith('.vtt')))
