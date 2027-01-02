import asyncio,shutil,os,sys
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer,Qt
from .session import arguments,config,identity,CLIENTS,STUDIO
from .access import LEVELS,ALWAYS
from widgets import btn,box

async def test_session(project):
    """Through the same registration a client uses."""
    import mcp
    cmd,*args=arguments(STUDIO)
    params=mcp.StdioServerParameters(command=cmd,args=args)
    async with mcp.stdio_client(params) as (reader,writer):
        async with mcp.ClientSession(reader,writer) as session:
            await session.initialize()
            tools=await session.list_tools()
            status=await session.call_tool('get_application_status',{})
            if project not in str(status.content):raise RuntimeError('Project did not answer')
            return len(tools.tools)

def probe(project):
    return asyncio.run(asyncio.wait_for(test_session(project),20))

def detected():
    names={'Codex':'codex','Claude Code':'claude','VS Code':'code','Cursor':'cursor','Antigravity':'antigravity'}
    installed=[name for name,cmd in names.items() if shutil.which(cmd)]
    if (Path(os.getenv('LOCALAPPDATA',''))/'AnthropicClaude'/'Claude.exe').is_file():installed.append('Claude Desktop')
    return ', '.join(installed) or 'No known executables found'

class Settings(QDialog):
    def __init__(self,e):
        super().__init__(e)
        self.setWindowTitle('HoshiFrame   /   Assistant Settings')
        self.resize(850,570)
        self.live=e.live
        self.project=identity(e.path);access=self.live.access
        self.task=None
        self.side=QListWidget()
        self.side.setFixedWidth(170)
        self.pages=QStackedWidget()
        main=QHBoxLayout(self);main.addWidget(self.side);main.addWidget(self.pages)
        def page(name,w):
            self.side.addItem(name)
            self.pages.addWidget(w)
        self.usage=QPlainTextEdit();self.usage.setReadOnly(True)
        page('Usage',self.usage)
        self.status=QLabel()
        self.toggle=QCheckBox('Enable local MCP server')
        self.toggle.setChecked(self.live.mode!='Off' and not self.live.barred)
        self.mode=QComboBox();self.mode.addItems(LEVELS)
        self.mode.setCurrentText(self.live.level if self.toggle.isChecked() else access.level(self.project) or 'Full Editing Access')
        self.keep=QComboBox();self.keep.addItems(['Until this project closes','Always for this project','Always for all projects'])
        self.keep.setCurrentIndex(2 if access.data['everywhere'] else 0 if self.toggle.isChecked() and not access.level(self.project) else 1)
        self.keep.setToolTip('“Always for this project” is enough for all editing, also after a restart. Copies that an agent makes are included.')
        self.toggle.toggled.connect(self.update_access)
        self.mode.activated.connect(self.update_access);self.keep.activated.connect(self.update_access)
        self.client=QComboBox();self.client.addItems(CLIENTS)
        self.client.currentTextChanged.connect(self.render)
        self.config=QPlainTextEdit();self.config.setReadOnly(True)
        self.test=QLabel('No test run')
        self.test.setWordWrap(True)
        self.note=QLabel();self.note.setWordWrap(True)
        self.bound=QCheckBox('Bind this registration to the open project only');self.bound.setToolTip('The agent then refuses every other project, also copies. Leave it off for normal use.');self.bound.toggled.connect(self.render)
        self.setup=btn('Register now',self.register,'primary');self.setup.setToolTip('Runs the client’s own “mcp add” command. Other servers and settings stay as they are.');self.job=None
        page('MCP Servers',box(self.toggle,self.status,
            QLabel('Quick Connect   /   Detected executables: '+detected()),
            box(self.client,self.setup,btn('Test connection',self.run_test)),self.test,
            self.note,self.bound,self.config,box(btn('Copy configuration',lambda:self.copy(0)),
            btn('Copy command',lambda:self.copy(1)),btn('Copy prompt',lambda:self.copy(3))),
            btn('Copy stdio launch command',lambda:self.copy(2)),vertical=True))
        self.level=QLabel();self.level.setWordWrap(True);always=QLabel(ALWAYS);always.setWordWrap(True);always.setObjectName('muted')
        self.folders=QListWidget();self.folders.setMaximumHeight(90);self.folders.setAccessibleName('Allowed folders')
        def fill():self.folders.clear();self.folders.addItems(access.data['folders'])
        def add():
            f=QFileDialog.getExistingDirectory(self,'Folder that agents may import from and export to')
            if f:access.allow(f);fill()
        def drop():
            if self.folders.currentItem():access.disallow(self.folders.currentItem().text());fill()
        fill()
        privacy=QLabel('Only enable this for trusted software. While enabled, processes running as your Windows user can obtain this project’s session key. Read allows filenames, timeline information, mixed audio measurements and images. Clients may forward those to providers. Edit can also change the timeline and undo history. Right-click track names to protect them. Turn access off to end every connection at once. A change between the levels applies immediately, and connected agents stay connected.')
        privacy.setWordWrap(True)
        page('MCP Permissions',box(QLabel('Access level'),self.mode,self.level,QLabel('Remember this choice'),self.keep,QLabel('Additional folders for writing and searching for missing media'),self.folders,box(btn('Add folder…',add),btn('Remove',drop),None,btn('New session key',self.renew),btn('Clear analysis cache',self.live.cache.clear)),always,privacy,None,vertical=True))
        from .skills import Library
        from .providers import Vault,Connectors,models
        page('Skills',Library(e))
        page('Local Models',models(e))
        if sys.platform=='win32':page('API Keys',Vault())
        page('Connectors',Connectors(e))
        from .external_ui import External
        self.external=External(e);page('External servers',self.external)
        diagnostics=QPlainTextEdit()
        diagnostics.setReadOnly(True)
        diagnostics.setPlainText('Runtime   /   '+sys.executable+'\nProject ID   /   '+self.project+'\nPreview   /   '+e.play.renderer.device+'\nExport   /   '+e.codec+'\n\n'+'\n'.join(n+'   /   '+(shutil.which(n) or 'not on PATH') for n in ['codex','claude','cursor','code','antigravity']))
        page('Diagnostics',diagnostics)
        self.side.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.side.setCurrentRow(1)
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(600)
        self.refresh();self.render()
    def render(self):
        name=self.client.currentText()
        alone=self.bound.isChecked();everywhere=not alone;self.setup.setEnabled(name in ('Codex','Claude Code') and not alone and not self.job)
        self.values=(*config(name,self.project if alone else STUDIO,only=alone),'Call get_application_status and project_context on hoshiframe.'+('' if everywhere else ' Verify project '+self.project+'.')+' Use analyze_timeline for a small range. Propose cuts before editing. Never upload media.')
        self.config.setPlainText(self.values[0]+'\n\n'+self.values[1])
        destination={'Codex':'config.toml or run the registration command','Claude Code':'run the registration command or merge .mcp.json','Claude Desktop':'claude_desktop_config.json','VS Code':'classic .vscode/mcp.json (servers format)','Cursor':'mcp.json','Antigravity':'mcp_config.json'}.get(name,'the client’s stdio server list')
        self.note.setText(('Register once. It works for every project you allow, after restarts, for copies and after Save As.' if everywhere else 'Project '+self.project+'   •   '+self.parent().path.name)+'\nUse '+destination+'. Merge only the hoshiframe entry. Back up settings first. Restart the client and call get_application_status. Later changes of access need no restart. No client files are changed here.')
    def register(self):
        import cli
        if self.job:return
        name={v:k for k,v in cli.CLIENTS.items()}[self.client.currentText()]
        if QMessageBox.question(self,'Register HoshiFrame Studio',f'Add HoshiFrame Studio to {self.client.currentText()} with its own “mcp add” command? An older HoshiFrame entry is replaced. Nothing else is changed.')!=QMessageBox.Yes:return
        self.test.setText('Registering…');self.job=self.parent().tasks.submit(cli.register,name);self.setup.setEnabled(False)
    def copy(self,index):
        QApplication.clipboard().setText(self.values[index])
    def update_access(self,*args):
        level=self.mode.currentText();kept=self.keep.currentIndex()
        if not self.toggle.isChecked():self.live.access.forget();self.keep.setCurrentIndex(1);self.live.grant('Off')
        else:
            if kept:self.live.access.remember(self.project,level,kept==2)
            else:self.live.access.forget()
            self.live.grant(level);self.live.announce()
        self.refresh();self.render()
    def renew(self):
        if self.live.mode!='Off':self.live.renew();self.test.setText('New key in use. Agents reconnect by themselves.')
    def run_test(self):
        if not self.toggle.isChecked():self.test.setText('Enable the server first');return
        if self.task:return
        self.task=self.parent().tasks.submit(probe,self.project)
        self.test.setText('Checking stdio…')
    def refresh(self):
        if self.job and self.job.done():
            job,self.job=self.job,None
            try:self.test.setText(job.result()[1])
            except Exception as exc:self.test.setText('Failed   •   '+str(exc)[:200])
            self.render()
        clients=self.live.active();self.level.setText(LEVELS[self.mode.currentText()][2])
        self.status.setText(('Disabled' if self.live.mode=='Off' else 'Listening   /   '+self.live.level+('' if self.live.barred else '  /  this project' if not self.live.access.data['everywhere'] else '  /  all projects'))+'   •   '+str(len(clients))+' connected   '+', '.join(dict.fromkeys(self.live.names.get(k,'Agent') for k in clients[:5])))
        history='Session requests   •   '+str(len(self.live.cache.entries))+' cached results\n'+'\n'.join(reversed(self.live.log))
        if self.usage.toPlainText()!=history:self.usage.setPlainText(history)
        if self.task and self.task.done():
            try:self.test.setText('Verified   •   '+str(self.task.result())+' tools')
            except Exception as exc:self.test.setText('Failed   •   '+str(exc)[:90])
            self.task=None
