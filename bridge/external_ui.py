"""Assistant Settings page for other MCP servers."""
import json,base64
from widgets import *
from .external import Manager,TRANSPORTS,POLICIES,blank,shown,fingerprint

manager=None
def shared_manager():
    """One manager for the whole app, so connections survive closing the dialog."""
    global manager
    if manager is None:
        manager=Manager(Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))/'MCP');QApplication.instance().aboutToQuit.connect(manager.close)
    return manager
def confirm(parent,s,tool,arguments,who):
    q=QMessageBox(parent);q.setWindowTitle('Run external tool');q.setTextFormat(Qt.PlainText);q.setText(f'{who} wants to run “{tool}” on {s["name"]}.');q.setInformativeText('The arguments below are sent to '+('this local program.' if s['transport']=='stdio' else s['url']));q.setDetailedText(json.dumps(arguments,indent=2,ensure_ascii=False)[:20000])
    q.setStandardButtons(QMessageBox.Yes|QMessageBox.No);q.setDefaultButton(QMessageBox.No);return q

class Edit(QDialog):
    def __init__(self,parent,s=None):
        super().__init__(parent);self.old=s;s=s or blank();self.s=s;self.setWindowTitle('External MCP server');self.resize(560,470);f=self.form=QFormLayout(self)
        self.name=QLineEdit(s['name']);self.kind=QComboBox();[self.kind.addItem(v,k) for k,v in TRANSPORTS.items()];self.kind.setCurrentIndex(list(TRANSPORTS).index(s['transport']))
        self.command=QLineEdit(s['command'],placeholderText='Program that is already installed');self.args=QPlainTextEdit('\n'.join(s['args']));self.args.setPlaceholderText('One argument per line');self.args.setFixedHeight(80);self.cwd=QLineEdit(s['cwd'],placeholderText='Optional');self.url=QLineEdit(s['url'],placeholderText='https://…')
        self.secrets=QTableWidget(0,2);self.secrets.setHorizontalHeaderLabels(['Name','Value']);self.secrets.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.secrets.setFixedHeight(120)
        for n in s['secrets']:self.row(n,True)
        self.about=QLabel();self.about.setWordWrap(True);self.about.setObjectName('muted');self.problem=QLabel();self.problem.setWordWrap(True);self.problem.setStyleSheet('color:#ffb39d')
        for a,b in (('Name',self.name),('Connection',self.kind),('Program',self.command),('Arguments',self.args),('Working folder',self.cwd),('Address',self.url),('Secrets',self.secrets)):f.addRow(a,b)
        f.addRow(box(btn('Add secret',lambda:self.row('')),btn('Remove secret',lambda:self.secrets.removeRow(self.secrets.currentRow())),None));f.addRow(self.about);f.addRow(self.problem);f.addRow(box(None,btn('Cancel',self.reject),btn('Save',self.save,'primary')))
        self.kind.currentIndexChanged.connect(lambda _:self.switch());self.switch()
    def row(self,name,saved=False):
        i=self.secrets.rowCount();self.secrets.insertRow(i);self.secrets.setCellWidget(i,0,QLineEdit(name));v=QLineEdit();v.setEchoMode(QLineEdit.Password);v.setPlaceholderText('Saved, type to replace' if saved else 'Value');self.secrets.setCellWidget(i,1,v)
    def switch(self):
        local=self.kind.currentData()=='stdio'
        for w,on in ((self.command,local),(self.args,local),(self.cwd,local),(self.url,not local)):self.form.setRowVisible(w,on)
        self.about.setText(('Secrets are passed as environment variables. HoshiFrame never installs programs.' if local else 'Secrets are sent as HTTP headers, for example Authorization. Browser sign-in (OAuth) is not supported yet.')+' Values are encrypted for your Windows account.')
    def save(self):
        kind=self.kind.currentData();local=kind=='stdio';pairs=[(self.secrets.cellWidget(i,0).text().strip(),self.secrets.cellWidget(i,1).text()) for i in range(self.secrets.rowCount())];pairs=[p for p in pairs if p[0]]
        s=dict(self.s,name=self.name.text(),transport=kind,command=self.command.text().strip().strip('"') if local else '',args=[a for a in self.args.toPlainText().split('\n') if a.strip()] if local else [],cwd=self.cwd.text().strip() if local else '',url='' if local else self.url.text().strip(),secrets=[n for n,_ in pairs])
        try:self.s=shared_manager().save(s,{n:v for n,v in pairs if v})
        except ValueError as exc:self.problem.setText(str(exc));return
        self.accept()

class External(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e;self.m=shared_manager();self.waiting=[];self.shown=None
        self.list=QListWidget();self.list.setMaximumHeight(130);self.list.currentRowChanged.connect(lambda _:self.show_server())
        self.info=QLabel('Add a server to use its tools here. HoshiFrame works fully without one.');self.info.setWordWrap(True);self.info.setTextFormat(Qt.PlainText)
        self.on=QCheckBox('Enabled');self.on.clicked.connect(lambda v:self.update_(enabled=v));self.share=QCheckBox('Let connected agents use the tools below');self.share.setToolTip('Off by default. Agents still need your approval for every tool set to ask.');self.share.clicked.connect(lambda v:self.update_(share=v))
        self.tools=QTableWidget(0,3);self.tools.setHorizontalHeaderLabels(['Tool','What it says it does','Permission']);self.tools.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.tools.verticalHeader().hide();self.tools.setSelectionBehavior(QAbstractItemView.SelectRows);self.tools.setEditTriggers(QAbstractItemView.NoEditTriggers);self.tools.itemSelectionChanged.connect(self.sample)
        self.args=QPlainTextEdit('{}');self.args.setFixedHeight(66);self.args.setAccessibleName('Tool arguments as JSON');self.result=QPlainTextEdit();self.result.setReadOnly(True);self.result.setPlaceholderText('Results and connection log');self.images=[]
        self.keep=btn('Add picture to project',self.import_image);self.keep.hide()
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0)
        for w in (self.list,box(btn('Add…',lambda:self.edit(None)),btn('Edit…',lambda:self.edit(self.server())),btn('Remove',self.remove),None,btn('Connect',self.connect_,'primary'),btn('Test',lambda:self.connect_(True)),btn('Disconnect',self.disconnect_)),self.info,box(self.on,self.share),self.tools,self.args,box(btn('Run tool',self.run),self.keep,None,btn('Show log',self.log)),self.result):l.addWidget(w)
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(150);self.fill()
    def server(self):i=self.list.currentRow();return self.m.servers[i] if 0<=i<len(self.m.servers) else None
    def fill(self):
        row=max(0,self.list.currentRow());self.list.blockSignals(True);self.list.clear()
        for s in self.m.servers:self.list.addItem(f"{'●' if self.m.state(s['id'])[0]=='Connected' else '○'}  {s['name']}   •   {TRANSPORTS[s['transport']]}   •   {self.m.state(s['id'])[0] if s['enabled'] else 'Disabled'}")
        self.list.setCurrentRow(min(row,self.list.count()-1));self.list.blockSignals(False);self.show_server()
    def show_server(self):
        s=self.server()
        for w in (self.on,self.share,self.tools):w.setEnabled(bool(s))
        self.tools.setRowCount(0)
        if not s:return
        state,error,info=self.m.state(s['id']);self.info.setText(shown(s)+'\n'+(error or info or ('Approved. Not connected.' if s['trusted']==fingerprint(s) else 'Not approved yet. Connect to review it.')));self.on.setChecked(s['enabled']);self.share.setChecked(s['share'])
        for t in self.m.tools(s['id']):
            i=self.tools.rowCount();self.tools.insertRow(i);self.tools.setItem(i,0,QTableWidgetItem(t['name']));about=QTableWidgetItem(t['about'].split('\n')[0]);about.setToolTip(t['about'][:900]);self.tools.setItem(i,1,about)
            c=QComboBox();c.addItems(['Ask','Allow','Block']);c.setCurrentIndex(POLICIES.index(self.m.policy(s['id'],t['name'])));c.activated.connect(lambda n,name=t['name']:self.update_(tools=self.server()['tools']|{name:POLICIES[n]}));self.tools.setCellWidget(i,2,c)
        self.shown=(s['id'],state)
    def update_(self,**changes):
        s=self.server()
        if s:self.m.update(s['id'],**changes);self.fill() if 'enabled' in changes else None
    def edit(self,s):
        d=Edit(self,s)
        if d.exec():self.fill();self.list.setCurrentRow(next(i for i,o in enumerate(self.m.servers) if o['id']==d.s['id']))
    def remove(self):
        s=self.server()
        if s and QMessageBox.question(self,'Remove server',f'Remove {s["name"]} and its saved secrets? The program itself is not touched.')==QMessageBox.Yes:self.m.remove(s['id']);self.fill()
    def trust(self,s):
        if s['trusted']==fingerprint(s):return True
        q=QMessageBox(self);q.setIcon(QMessageBox.Warning);q.setWindowTitle('Approve server');q.setTextFormat(Qt.PlainText);q.setText(('Start this program on your computer?' if s['transport']=='stdio' else 'Connect to this address?')+'\n\n'+shown(s))
        q.setInformativeText('Continue only if you know and trust it. '+('It runs with your Windows account and can read your files.' if s['transport']=='stdio' else 'It receives whatever you or approved agents send to its tools.')+(' It gets these secrets: '+', '.join(s['secrets'])+'.' if s['secrets'] else ''))
        q.setStandardButtons(QMessageBox.Yes|QMessageBox.No);q.setDefaultButton(QMessageBox.No)
        if q.exec()!=QMessageBox.Yes:return False
        self.m.approve(s['id']);return True
    def connect_(self,test=False):
        s=self.server()
        if not s:return
        try:
            if not s['enabled']:raise ValueError('Turn the server on first.')
            if not self.trust(s):return
            was=self.m.state(s['id'])[0]=='Connected';self.result.setPlainText('Connecting to '+s['name']+'…')
            def done(n):
                self.result.setPlainText(f'{s["name"]} answered and offers {n} tools.')
                if test and not was:self.m.disconnect(s['id'])
            self.waiting.append((self.m.connect(s['id']),done))
        except ValueError as exc:self.result.setPlainText(str(exc))
        self.fill()
    def disconnect_(self):
        s=self.server()
        if s:self.m.disconnect(s['id'])
    def tool(self):
        rows=self.tools.selectionModel().selectedRows();i=rows[0].row() if rows else -1;s=self.server();return next((t for t in self.m.tools(s['id']) if self.tools.item(i,0) and t['name']==self.tools.item(i,0).text()),None) if s and i>=0 else None
    def sample(self):
        """Start arguments from the tool's own schema."""
        t=self.tool()
        if t:
            p=(t['schema'] or {}).get('properties',{});need=(t['schema'] or {}).get('required',[]);fill={'string':'','integer':0,'number':0,'boolean':False,'array':[],'object':{}}
            self.args.setPlainText(json.dumps({k:v.get('default',fill.get(v.get('type'),'')) for k,v in p.items() if k in need},indent=1))
    def run(self):
        s,t=self.server(),self.tool()
        if not t:return self.result.setPlainText('Connect, then choose a tool in the table.')
        try:
            arguments=json.loads(self.args.toPlainText() or '{}')
            self.waiting.append((self.m.call(s['id'],t['name'],arguments,'You',lambda *a:confirm(self,*a,'You').exec()==QMessageBox.Yes),self.answer));self.result.setPlainText('Running '+t['name']+'…')
        except json.JSONDecodeError:self.result.setPlainText('Arguments must be valid JSON.')
        except ValueError as exc:self.result.setPlainText(str(exc))
    def answer(self,r):
        self.images=[c for c in r['content'] if c['type']=='image'];text='\n\n'.join(c['text'] if c['type']=='text' else f"[{c['type']} {c.get('mimeType',c.get('mime_type',''))}]" for c in r['content'])
        self.result.setPlainText(('The tool reported an error.\n\n' if r['error'] else '')+(text or 'Done. The tool returned nothing.'));self.keep.setVisible(bool(self.images))
    def import_image(self):
        import io
        from PIL import Image
        raw=base64.b64decode(self.images[0]['data']);im=Image.open(io.BytesIO(raw))
        if im.width*im.height>60_000_000:raise ValueError('This picture is too large')
        folder=self.e.path.parent/'Generated';folder.mkdir(exist_ok=True)
        from engine.project import uid
        f=folder/('External-'+uid()[:10]+'.png');im.convert('RGBA' if 'A' in im.getbands() else 'RGB').save(f);self.e.import_files([str(f)]);self.result.setPlainText('Added '+f.name+' to the media library.')
    def log(self):
        s=self.server();text='\n'.join('  '.join(p for p in row if p) for row in reversed(self.m.log)) or 'Nothing yet.'
        errors=self.m.errors(s['id']) if s and s['transport']=='stdio' else '';self.result.setPlainText(text+('\n\nMessages from '+s['name']+':\n'+errors if errors else ''))
    def poll(self):
        for item in [w for w in self.waiting if w[0].done()]:
            self.waiting.remove(item)
            try:item[1](item[0].result())
            except Exception as exc:self.result.setPlainText('Failed: '+str(exc))
            self.fill()
        s=self.server()
        if s and self.shown and self.shown!=(s['id'],self.m.state(s['id'])[0]):self.fill()
