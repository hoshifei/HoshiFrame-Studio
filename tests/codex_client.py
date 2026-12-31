"""Connect through the installed Codex app server without changing user configuration."""
import os,json,tempfile,subprocess,time,shutil,sys,threading,queue
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import start,Home,Editor,QSettings,new,save
import studio
from bridge.session import config

def client(root,project):
    prefix=Path(shutil.which('codex.cmd')).parent
    binary=next((prefix/'node_modules/@openai/codex').rglob('codex.exe'))
    profile=root/'profile';profile.mkdir()
    env={k:v for k,v in os.environ.items() if k.upper() in ('APPDATA','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','COMSPEC','PATH','TMP','TEMP','PATHEXT','WINDIR','PROGRAMDATA')}
    env['CODEX_HOME']=str(profile)
    # Only the disposable profile, no account or provider credentials.
    (profile/'config.toml').write_text('[analytics]\nenabled = false\n'+config('Codex',project)[0],encoding='utf8')
    child=subprocess.Popen([str(binary),'app-server','--listen','stdio://'],env=env,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8')
    replies=queue.Queue()
    def consume():
        for line in child.stdout:replies.put(json.loads(line))
    threading.Thread(target=consume,daemon=True).start()
    def send(method,params,id=None):
        msg=dict(method=method,params=params)
        if id:msg['id']=id
        child.stdin.write(json.dumps(msg)+'\n');child.stdin.flush()
        if id:
            until=time.monotonic()+35
            while True:
                data=replies.get(timeout=max(.1,until-time.monotonic()))
                if data.get('id')!=id:continue
                if 'error' in data:raise ValueError(str(data['error'])[:400])
                return data['result']
    try:
        send('initialize',dict(clientInfo=dict(name='hoshiframe_check',version='0.1.3'),capabilities=dict(experimentalApi=True)),1)
        send('initialized',{})
        state=send('thread/start',dict(ephemeral=True,cwd=str(root)),2)
        thread=state['thread']['id']
        status=send('mcpServerStatus/list',dict(threadId=thread),3)
        item=next(row for row in status['data'] if row['name']=='hoshiframe')
        print('Codex discovered',len(item['tools']),'tools')
        assert 'get_application_status' in item['tools']
        reply=send('mcpServer/tool/call',dict(threadId=thread,server='hoshiframe',tool='get_application_status',arguments={}),4)
        assert project in str(reply)
        print('PASS actual Codex read-only tool call with project identity')
    finally:
        child.stdin.close()
        try:child.wait(timeout=6)
        except subprocess.TimeoutExpired:child.terminate();child.wait()

app=start()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    root=Path(folder)
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat)
    h=Home();p=new()
    path=root/'Empty.hoshiproject';save(path,p)
    e=Editor(h,path,p);e.live.enable('Read')
    try:
        with ThreadPoolExecutor(1) as pool:
            task=pool.submit(client,root,e.live.project)
            while not task.done():app.processEvents();time.sleep(.01)
            task.result()
    finally:
        e.close();app.processEvents()
