"""Connect through the installed Codex app server without changing user configuration. No account and no AI model is used:
the calls are fixed, but the client, its registration and its connection are those of Codex."""
import os,json,tempfile,subprocess,time,shutil,sys,threading,queue
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import start,Home,Editor,QSettings,new,save
import studio
from bridge.session import config

def client(root,project,ui):
    prefix=Path(shutil.which('codex.cmd')).parent
    binary=next((prefix/'node_modules/@openai/codex').rglob('codex.exe'))
    profile=root/'profile';profile.mkdir()
    env={k:v for k,v in os.environ.items() if k.upper() in ('APPDATA','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','COMSPEC','PATH','TMP','TEMP','PATHEXT','WINDIR','PROGRAMDATA')}
    env['CODEX_HOME']=str(profile)
    # Only the disposable profile, no account or provider credentials.
    (profile/'config.toml').write_text('[analytics]\nenabled = false\n'+config('Codex')[0],encoding='utf8')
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
        print('PASS actual Codex read-only tool call with project identity',flush=True)
        n=[10]
        def call(tool,bad=False,**args):
            n[0]+=1;out=send('mcpServer/tool/call',dict(threadId=thread,server='hoshiframe',tool=tool,arguments=args),n[0]);text=out['content'][0]['text'];assert bool(out.get('isError'))==bad,(tool,text[:500])
            return text if bad else json.loads(text)
        title=lambda t:call('batch_operations',revision=call('project_context')['revision'],operations=[dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text=t))])
        title('In the original');call('save_project');copy=call('duplicate_project',name='Copy by Codex');assert copy['project']!=project and copy['original']['project']==project,copy
        title('Only in the copy');call('save_project');assert ui(lambda:len(h.live.editor.p['layers']))==2
        ui(lambda:h.open(root/'Other.hoshiproject'));said=call('project_context',bad=True);assert 'project_not_allowed' in said and 'Other' not in said,said
        call('select_project',project=copy['project']);assert call('project_context')['revision'];print('PASS Codex: working copy, edits, another project is refused, back to the copy',flush=True)
        ui(restart);said=call('project_context',bad=True);assert 'no_project' in said,said
        call('select_project',project=copy['project']);title('After the restart');assert ui(lambda:len(h.live.editor.p['layers']))==3
        said=call('select_project',bad=True,project=project);assert 'unsaved_changes' in said,said
        call('save_project');call('select_project',project=project);assert ui(lambda:len(h.live.editor.p['layers']))==1;print('PASS Codex: the same registration and session after HoshiFrame was closed and started again',flush=True)
    finally:
        child.stdin.close()
        try:child.wait(timeout=6)
        except subprocess.TimeoutExpired:child.terminate();child.wait()

app=start()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    root=Path(folder)
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat)
    studio.SET.setValue('projects',str(root));local=root/'local';local.mkdir();os.environ['LOCALAPPDATA']=str(local)
    path=root/'Empty.hoshiproject';save(path,new());save(root/'Other.hoshiproject',new());h=Home();h.open(path);h.live.access.remember(h.live.project,'Full Editing Access');h.live.grant('Full Editing Access')
    asked=queue.Queue()
    def ui(fn):
        box=queue.Queue();asked.put((fn,box));ok,v=box.get(timeout=30)
        if not ok:raise v
        return v
    def restart():
        global h
        h.live.editor.dirty=False;h.live.editor.close();app.processEvents();h.live.enable('Off');h.close();app.processEvents();h=Home();h.live.resume()
    try:
        with ThreadPoolExecutor(1) as pool:
            task=pool.submit(client,root,h.live.project,ui)
            while not task.done():
                app.processEvents();time.sleep(.005)
                while not asked.empty():
                    fn,box=asked.get()
                    try:box.put((True,fn()))
                    except Exception as x:box.put((False,x))
            task.result()
    finally:
        if h.live.editor:h.live.editor.dirty=False;h.live.editor.close()
        h.close();app.processEvents()
