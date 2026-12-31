"""Explicit local model discovery. No model requests or credentials in MCP."""
from pathlib import Path
import http.client,json,os
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer,Qt
from widgets import btn,box
from engine.project import atomic

# Reserved namespaces. No feature in this version reads these keys.
PROVIDERS=('OpenAI','Anthropic','Gemini','OpenRouter','LM Studio','ElevenLabs','Pexels','Pixabay','Freesound')
LOCAL={'Ollama':(11434,'/api/tags'),'LM Studio':(1234,'/api/v1/models')}

def location(provider):
    if provider not in PROVIDERS:raise ValueError('Unsupported key namespace')
    return Path(os.environ['LOCALAPPDATA'])/'HoshiFrame'/'Keys'/(provider+'.dpapi')

def protect(provider,token):
    import win32crypt
    if not token.strip() or len(token)>4096:raise ValueError('Invalid key length')
    value=win32crypt.CryptProtectData(token.encode(),'HoshiFrame sealed token',provider.encode(),None,None,1)
    path=location(provider)
    path.parent.mkdir(exist_ok=True,parents=True)
    atomic(path,value)

class Vault(QWidget):
    def __init__(self):
        super().__init__()
        self.account=QComboBox();self.account.addItems(PROVIDERS)
        self.secret=QLineEdit();self.secret.setEchoMode(QLineEdit.Password);self.secret.setMaxLength(4096)
        self.secret.setPlaceholderText('New key')
        self.status=QLabel()
        self.account.currentIndexChanged.connect(self.refresh)
        note=QLabel('Not used by any feature yet. Optional storage only. No key is needed to use MCP. These entries are encrypted using your Windows account. Other processes under your login may decrypt them. This build does not send keys or call hosted APIs.')
        note.setWordWrap(True)
        l=QVBoxLayout(self)
        for w in [note,self.account,self.secret,self.status,box(btn('Remove stored key',self.remove),None,btn('Store locally',self.save,'primary'))]:l.addWidget(w)
        l.addStretch();self.refresh()
    def refresh(self):
        self.secret.clear()
        self.status.setText('Stored on this account' if location(self.account.currentText()).exists() else 'No local entry')
    def save(self):
        provider=self.account.currentText()
        if location(provider).exists() and QMessageBox.question(self,'Replace key','Replace the stored key for '+provider+'?')!=QMessageBox.Yes:return
        try:protect(provider,self.secret.text())
        finally:self.refresh()
    def remove(self):
        provider=self.account.currentText()
        if location(provider).exists() and QMessageBox.question(self,'Remove key','Remove this local HoshiFrame key for '+provider+'?')==QMessageBox.Yes:
            location(provider).unlink()
        self.refresh()

def describe(payload):
    if type(payload.get('models'))!=list:raise ValueError('No model list')
    def yes(value):return 'yes' if value is True else 'no' if value is False else '?'
    result=[]
    for m in payload['models'][:100]:
        caps=m.get('capabilities') or {}
        name=str(m.get('key') or m.get('name') or m.get('display_name') or 'Unnamed')[:100]
        if type(caps)!=dict:caps={}
        result.append(name+'   •   Image '+yes(caps.get('vision'))+'   Tools '+yes(caps.get('trained_for_tool_use'))+'   Audio ?   Video ?')
    return '\n'.join(result) or 'No models returned'

def discover(provider):
    port,url=LOCAL[provider]
    connection=http.client.HTTPConnection('127.0.0.1',port,timeout=4)
    try:
        connection.request('GET',url,headers={'Accept':'application/json'})
        response=connection.getresponse()
        if response.status!=200:raise ValueError('Local service returned '+str(response.status))
        data=response.read(1048577)
        if len(data)>1048576:raise ValueError('Response too large')
        return describe(json.loads(data))
    finally:connection.close()

class Connectors(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e;self.future=None;self.choice=QComboBox();self.choice.addItems(LOCAL)
        self.results=QPlainTextEdit();self.results.setReadOnly(True)
        self.results.setPlainText('List installed models on a local service. No prompts, keys, media or project data are sent. Discovery does not run a model. A question mark means support is unverified. Do not rely on unverified models to see images or hear audio.')
        l=QVBoxLayout(self);l.addWidget(box(self.choice,btn('List local models',self.start,'primary')));l.addWidget(self.results)
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll)
    def start(self):
        if not self.future:
            self.future=self.e.tasks.submit(discover,self.choice.currentText())
            self.results.setPlainText('Checking loopback…');self.timer.start(200)
    def poll(self):
        if self.future.done():
            self.timer.stop();f,self.future=self.future,None
            try:self.results.setPlainText(f.result())
            except Exception as ex:self.results.setPlainText('Check that the selected service is running locally. '+str(ex)[:200])

def models(e):
    from speech_worker import kokoro,whisper
    files=[('Kokoro',kokoro/'kokoro-v1_0.pth'),('Adam',kokoro/'voices/am_adam.pt'),('Whisper Base',whisper/'model.safetensors')]
    lines=['Local CPU speech   /   Agent → Local speech and captions','Presence only. Checksums are verified at inference.','']
    for name,path in files:
        lines.append(name+'   •   '+(f'{path.stat().st_size/1000000:.2f} MB' if path.is_file() else 'Missing'))
        lines.append(str(path.parent))
    lines.append('Worker runtime   •   '+('present' if (Path(__file__).resolve().parents[1]/'.ai/Scripts/python.exe').is_file() else 'missing'))
    w=QPlainTextEdit();w.setReadOnly(True);w.setPlainText('\n'.join(lines));return w
