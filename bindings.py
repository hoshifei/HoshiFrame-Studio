"""One registry for editor menu actions and timeline tools: keys, search, conflicts, presets and button help."""
import json
from html import escape
from widgets import *

PLAIN='Timeline / '
RENAMED={'Sequence / Fit current clip':PLAIN+'Zoom to selection'}
class Tool:
    """A timeline command. Its key works while no text field has the focus."""
    def __init__(self,key,fn):self.fn=fn;self.setShortcut(QKeySequence(key))
    def setShortcut(self,key):self.key=QKeySequence(key)
    def shortcut(self):return self.key
    def trigger(self):self.fn()
def add_tools(e,items):
    for name,(key,fn) in items.items():e.commands[PLAIN+name]=Tool(key,fn);e.default_keys[PLAIN+name]=key
def pressed(e,event):
    """The timeline command for a key press, or None."""
    combo=QKeySequence(event.keyCombination()).toString().replace('Num+','')
    return next((act for name,act in e.commands.items() if name.startswith(PLAIN) and combo and act.key.toString()==combo),None)

def norm(value):return QKeySequence(value).toString() if value else ''
def problem(name,value,defaults):
    """Why this key cannot be used for this command, or an empty string."""
    if not value:return ''
    key=QKeySequence(value);text=key.toString()
    if not text or key.count()!=1:return 'One key combination per action'
    if not (name.startswith(PLAIN) or 'Ctrl+' in text or 'Alt+' in text or text.startswith('F') and text[1:].isdigit() or text in {norm(v) for v in defaults.values()}):
        return 'Use Ctrl, Alt or a function key for menu commands. Plain keys belong to timeline commands.'
    return ''
def validate_keys(keys,defaults):
    if set(keys)!=set(defaults):raise ValueError('Preset commands must match this build')
    seen={}
    for name,value in keys.items():
        why=problem(name,value,defaults)
        if why:raise ValueError(why)
        text=norm(value)
        if text and text in seen:raise ValueError(f'{text} conflicts with {seen[text]}')
        seen[text]=name

def merge(saved,defaults):
    """Saved keys always win. When a new version adds a command whose key is already used, that command stays without a key."""
    own={}
    for name,value in (saved.items() if isinstance(saved,dict) else ()):
        name=RENAMED.get(name,name)
        if name in defaults and isinstance(value,str) and norm(value)!=norm(defaults[name]) and not problem(name,value,defaults) and (not value or norm(value) not in map(norm,own.values())):own[name]=value
    taken={norm(v) for v in own.values() if v}
    return {k:own[k] if k in own else '' if norm(v) in taken else v for k,v in defaults.items()}
def load_keys(settings,defaults):
    try:return merge(json.loads(settings.value('keys012','{}')),defaults)
    except (TypeError,ValueError):return dict(defaults)
def save_keys(settings,keys,defaults):
    validate_keys(keys,defaults);settings.setValue('keys012',json.dumps({k:v for k,v in keys.items() if norm(v)!=norm(defaults[k])}))
def apply(e,settings):
    keys=load_keys(settings,e.default_keys)
    for name,act in e.commands.items():act.setShortcut(QKeySequence(keys[name]))
    for b in getattr(e,'helped',[]):refresh_help(e,b)

def explain(e,button,name,command,about,short=None):
    """Name, present key and one sentence on a tool button. The key follows changes in the shortcut editor."""
    button.help=(name,command,about,short or name);button.setAccessibleName(name);button.setAccessibleDescription(about);e.helped.append(button);refresh_help(e,button);return button
def refresh_help(e,button):
    name,command,about,_=button.help;act=e.commands.get(command) if command and hasattr(e,'commands') else None;key=act.shortcut().toString(QKeySequence.NativeText) if act else ''
    button.setToolTip(f'<p style="white-space:pre"><b>{escape(name)}</b>'+(f'   <span style="color:#c6a8ff">{escape(key)}</span>' if key else '')+f'<br>{escape(about)}</p>')

class Bindings(QDialog):
    """Search by name or key, change, clear, and restore. A conflict is shown at once and nothing is saved until it is solved."""
    def __init__(self,e,settings):
        super().__init__(e);self.e=e;self.settings=settings;self.setWindowTitle('Keyboard shortcuts');self.resize(720,620)
        self.search=QLineEdit(placeholderText='Search a command or a key, such as razor or Ctrl+K');self.search.setClearButtonEnabled(True);self.search.textChanged.connect(self.filter)
        self.only=QCheckBox('Changed only');self.only.toggled.connect(self.filter)
        self.table=QTableWidget(len(e.commands),4);self.table.setHorizontalHeaderLabels(['Command','Shortcut','','Note']);self.table.verticalHeader().hide();self.table.setSelectionMode(QAbstractItemView.NoSelection);self.table.setShowGrid(False)
        head=self.table.horizontalHeader();head.setSectionResizeMode(0,QHeaderView.Stretch);head.setSectionResizeMode(3,QHeaderView.Stretch);self.table.setColumnWidth(1,170);self.table.setColumnWidth(2,74)
        self.fields={};self.notes={}
        for row,(name,act) in enumerate(e.commands.items()):
            title=QTableWidgetItem(name.removeprefix(PLAIN));title.setFlags(Qt.ItemIsEnabled);title.setToolTip('Works while the timeline or preview has the focus' if name.startswith(PLAIN) else 'Works everywhere in the editor');self.table.setItem(row,0,title)
            field=QKeySequenceEdit(act.shortcut());field.setMaximumSequenceLength(1);field.setClearButtonEnabled(True);field.setAccessibleName('Shortcut for '+name);self.fields[name]=field;self.table.setCellWidget(row,1,field)
            back=btn('Default',lambda name=name:self.fields[name].setKeySequence(QKeySequence(e.default_keys[name])));back.setToolTip('Default: '+(norm(e.default_keys[name]) or 'none'));self.table.setCellWidget(row,2,back)
            note=QTableWidgetItem();note.setFlags(Qt.ItemIsEnabled);self.table.setItem(row,3,note);self.notes[name]=note;field.keySequenceChanged.connect(lambda _,name=name:self.check(name))
        self.state=QLabel();self.state.setWordWrap(True);self.solve=btn('Use here, clear the others',self.take);self.ok=btn('Apply',self.save,'primary')
        l=QVBoxLayout(self);l.addWidget(box(self.search,self.only));l.addWidget(self.table,1);l.addWidget(box(self.state,self.solve));l.addWidget(box(btn('Restore all defaults',lambda:self.fill(e.default_keys)),btn('Import…',self.load),btn('Export…',self.write),None,btn('Cancel',self.reject),self.ok))
        self.last=None;self.check()
    def values(self):return {k:f.keySequence().toString() for k,f in self.fields.items()}
    def fill(self,keys):
        for k,f in self.fields.items():f.blockSignals(True);f.setKeySequence(QKeySequence(keys[k]));f.blockSignals(False)
        self.last=None;self.check()
    def check(self,changed=None):
        keys=self.values();d=self.e.default_keys;who={}
        self.last=changed or self.last
        for k,v in keys.items():
            if v:who.setdefault(v,[]).append(k)
        self.clash={k:[o for o in who[v] if o!=k] for k,v in keys.items() if v and len(who[v])>1};bad={k:problem(k,v,d) for k,v in keys.items()}
        for k,note in self.notes.items():
            text='Also used by '+', '.join(o.removeprefix(PLAIN) for o in self.clash[k]) if k in self.clash else bad[k] or ('Changed' if keys[k]!=norm(d[k]) else '')
            if note.text()!=text:note.setText(text)
            note.setForeground(QColor('#ff8e9c' if k in self.clash or bad[k] else '#a9a8c0'))
        wrong=len(self.clash)+sum(map(bool,bad.values()));self.ok.setEnabled(not wrong);self.solve.setVisible(self.last in self.clash)
        self.state.setText(f'{keys[self.last]} is already used by '+', '.join(o.removeprefix(PLAIN) for o in self.clash[self.last])+'.' if self.last in self.clash else 'Some shortcuts conflict. They are marked in the list.' if wrong else '')
        self.filter()
    def take(self):
        for k in self.clash.get(self.last,[]):f=self.fields[k];f.blockSignals(True);f.clear();f.blockSignals(False)
        self.check()
    def filter(self,*_):
        q=self.search.text().casefold().strip();keys=self.values()
        for i,k in enumerate(self.fields):self.table.setRowHidden(i,q not in k.casefold() and q not in keys[k].casefold() or self.only.isChecked() and keys[k]==norm(self.e.default_keys[k]))
    def save(self):
        try:save_keys(self.settings,self.values(),self.e.default_keys)
        except ValueError as exc:return self.state.setText(str(exc))
        apply(self.e,self.settings);self.accept()
    def load(self):
        path=QFileDialog.getOpenFileName(self,'Shortcut preset','','JSON (*.json)')[0]
        if not path:return
        try:self.fill(merge(json.loads(Path(path).read_text('utf8')),self.e.default_keys))
        except (OSError,ValueError):self.state.setText('This file is not a shortcut preset.')
    def write(self):
        path=QFileDialog.getSaveFileName(self,'New preset','','JSON (*.json)')[0]
        if path:
            with open(path,'w',encoding='utf8') as f:json.dump(self.values(),f,indent=2)
