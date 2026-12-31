"""The installed Codex client, one persistent registration: 3D work, a restart of HoshiFrame, a renewed key and an export.
Codex runs with an empty disposable profile, no account and no model. Its own configuration is never read or changed."""
import os,json,tempfile,subprocess,time,shutil,threading,queue
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
from tests.desk import Home,QSettings,new,save,drive,Answer,app
import studio
from bridge.session import config
class Codex:
    def __init__(self,root,project):
        prefix=Path(shutil.which('codex.cmd')).parent;binary=next((prefix/'node_modules/@openai/codex').rglob('codex.exe'));profile=root/'profile';profile.mkdir()
        env={k:v for k,v in os.environ.items() if k.upper() in ('APPDATA','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','COMSPEC','PATH','TMP','TEMP','PATHEXT','WINDIR','PROGRAMDATA')}|dict(CODEX_HOME=str(profile))
        (profile/'config.toml').write_text('[analytics]\nenabled = false\n'+config('Codex',project)[0],encoding='utf8')
        self.child=subprocess.Popen([str(binary),'app-server','--listen','stdio://'],env=env,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8');self.replies=queue.Queue();self.n=0
        threading.Thread(target=lambda:[self.replies.put(json.loads(l)) for l in self.child.stdout],daemon=True).start()
        self.send('initialize',dict(clientInfo=dict(name='hoshiframe_check',version='0.1.8'),capabilities=dict(experimentalApi=True)));self.send('initialized',{},False);self.thread=self.send('thread/start',dict(ephemeral=True,cwd=str(root)))['thread']['id']
    def send(self,method,params,wait=True,seconds=60):
        self.n+=1;self.child.stdin.write(json.dumps(dict(method=method,params=params)|(dict(id=self.n) if wait else {}))+'\n');self.child.stdin.flush();until=time.monotonic()+seconds
        while wait:
            data=self.replies.get(timeout=max(.1,until-time.monotonic()))
            if data.get('id')==self.n and 'method' not in data:
                if 'error' in data:raise ValueError(str(data['error'])[:400])
                return data['result']
    def tools(self):return next(r for r in self.send('mcpServerStatus/list',dict(threadId=self.thread))['data'] if r['name']=='hoshiframe')['tools']
    def call(self,tool,**k):
        r=self.send('mcpServer/tool/call',dict(threadId=self.thread,server='hoshiframe',tool=tool,arguments=k));text=''.join(c.get('text','') for c in r['content'])
        if r.get('isError'):raise ValueError(text)
        try:got=json.loads(text)
        except ValueError:return text
        return got['result'] if isinstance(got,dict) and set(got)=={'result'} else got
    def close(self):
        self.child.stdin.close()
        try:self.child.wait(timeout=8)
        except subprocess.TimeoutExpired:self.child.terminate();self.child.wait()
def main(root):
    from PySide6.QtCore import QTimer
    os.environ['HOSHI_TEST']='1';studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));path=root/'Codex.hoshiproject';save(path,new(1080,1920,30));h=Home();h.open(path);live=h.live;live.enable('Edit')
    if live.level!='Full Editing Access':live.grant('Full Editing Access')
    live.access.remember(live.project,'Full Editing Access',True);answer=Answer();t=QTimer();t.timeout.connect(lambda:answer.look(live));t.start(30);c=drive(lambda:Codex(root,live.project))
    try:
        def first():
            names=c.tools();assert 'scene_3d' in names;print('Codex sees',len(names),'tools, scene_3d included');assert c.call('get_application_status')['access']=='Full Editing Access';c.call('project_context');bad=c.call('scene_3d',action='check',source='sphere(1)\nbox(sise=2)');assert bad['error']['line']==2
            r=c.call('scene_3d',action='create',source='background("#101030")\nsphere(1, material=gold, name="sun")\nsun((-1, -1, -1), "white", 2)\ncamera((0, 0, 5))',length=60);k=r['scene']['layer'];r=c.call('scene_3d',action='edit',layer=k,edits=[dict(do='key',object='sun',property='position',frames=[[0,[-1,0,0]],[2,[1,0,0]]]),dict(do='set',object='sun',properties=dict(glow=.3))]);assert r['scene']['revision']==3
            assert c.call('scene_3d',action='objects',layer=k,time=1,objects=['sun'])['objects'][0]['properties']['position'][0]==0;c.call('save_project');return k
        k=drive(first);assert not answer.asked,answer.asked;print('PASS 3D through the installed Codex client, no question asked')
        # HoshiFrame closes and starts again with a new key. The registration and the Codex process stay.
        token=live.token;live.editor.close();h.close();app.processEvents()
        def gone():
            try:c.call('get_application_status');raise SystemExit('answered while closed')
            except ValueError as exc:return str(exc)
        text=drive(gone);assert 'HoshiFrame' in text,text;print('closed:',ascii(text[:260]));h=Home();h.open(path);live=h.live
        if live.level!='Full Editing Access' or live.mode=='Off':live.resume()
        assert live.token!=token
        def second():
            s=c.call('get_application_status');assert s['access']=='Full Editing Access';c.call('project_context');assert len(c.call('scene_3d',action='read',layer=k)['revisions'])==3;j=c.call('export_project',name='Codex')
            while j['state'] in ('queued','running'):j=c.call('background_jobs',job=j['job'],wait=20)
            assert j['state']=='finished',j;return j
        drive(second);assert next(root.rglob('Codex*.mp4')).stat().st_size>5000;print('PASS the same registration and process continue after a restart, export reported finished')
        assert not (root/'profile'/'auth.json').exists();live.editor.dirty=False;live.editor.close();h.close();t.stop()
    finally:c.close()
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
