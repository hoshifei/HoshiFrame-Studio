"""External MCP connections against small test servers on this computer. Nothing is downloaded."""
import os,sys,tempfile,time,json,subprocess,textwrap,socket
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from bridge.external import *
SERVER=textwrap.dedent('''
    import os,sys,time
    from mcp.server.mcpserver import MCPServer,Image
    s=MCPServer('Test tools')
    @s.tool()
    def add(a:int,b:int)->int:
        """Add two numbers"""
        return a+b
    @s.tool()
    def secret_length()->int:
        """Length of the secret"""
        return len(os.environ.get('TEST_KEY',''))
    @s.tool()
    def leaked()->bool:
        """Checks that other variables stay private"""
        return 'PRIVATE_THING' in os.environ
    @s.tool()
    def fail()->str:
        """Always fails"""
        raise ValueError('broken on purpose')
    @s.tool()
    def picture()->Image:
        """A small picture"""
        import io;from PIL import Image as P;b=io.BytesIO();P.new('RGB',(64,40),'#8844ff').save(b,'PNG');return Image(data=b.getvalue(),format='png')
    print('hello from the test server',file=sys.stderr,flush=True)
    if len(sys.argv)>1:s.run(transport='streamable-http',host='127.0.0.1',port=int(sys.argv[1]))
    else:s.run()
''')
def refused(fn,*a,**k):
    try:fn(*a,**k)
    except ValueError as exc:return str(exc)
    raise AssertionError('Accepted')
def alive(pid):
    import win32api,win32con,win32process
    try:h=win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION,False,pid)
    except Exception:return False
    return win32process.GetExitCodeProcess(h)==259
def children():
    out=subprocess.run(['powershell','-NoProfile','-Command',f"Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? {{$_.CommandLine -like '*tools_server.py*'}} | % ProcessId"],capture_output=True,text=True).stdout.split();return [int(p) for p in out]

os.environ['PRIVATE_THING']='x'
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    root=Path(tmp);script=root/'tools_server.py';script.write_text(SERVER);m=Manager(root/'cfg');yes=lambda *a:True
    for bad in (dict(name=''),dict(name='x',command=''),dict(name='x',transport='http',url='http://example.com/mcp'),dict(name='x',transport='http',url='https://u:p@example.com'),dict(name='x',command='a',secrets=['bad name']),dict(name='x',transport='shell',command='a')):refused(m.save,blank(**bad))
    s=m.save(blank(name='Tools',command=sys.executable,args=[str(script)],secrets=['TEST_KEY']),{'TEST_KEY':'abc123'});key=s['id']
    assert 'abc123' not in m.file.read_text() and all(b'abc123' not in f.read_bytes() for f in (root/'cfg').rglob('*') if f.is_file())
    # Nothing starts before approval, and any change to the command needs a new one.
    assert 'Approve' in refused(m.connect,key) and not children();m.approve(key);assert m.connect(key).result(30)==5 and m.state(key)[0]=='Connected' and len(children())>=1
    val=lambda r:r['content'][0]['text']
    assert val(m.call(key,'add',dict(a=2,b=3),ask=yes).result(9))=='5' and val(m.call(key,'secret_length',{},ask=yes).result(9))=='6' and val(m.call(key,'leaked',{},ask=yes).result(9)).lower()=='false'
    assert 'Not approved' in refused(m.call,key,'add',dict(a=1,b=1)) and 'no tool' in refused(m.call,key,'rm',{},ask=yes);assert m.call(key,'fail',{},ask=yes).result(9)['error']
    m.update(key,tools={'add':'allow','fail':'block'});assert val(m.call(key,'add',dict(a=1,b=1)).result(9))=='2' and 'blocked' in refused(m.call,key,'fail',{},ask=yes)
    # Agents see nothing until the user shares the server, and never see blocked tools.
    assert m.shared()==[] and 'not shared' in refused(m.agent_call,'Tools','add',{},yes);m.update(key,share=True);names=[t['name'] for t in m.shared()[0]['tools']];assert 'add' in names and 'fail' not in names
    assert 'Not approved' in refused(m.agent_call,'Tools','picture',{},lambda *a:False);assert m.agent_call('Tools','picture',{},yes).result(9)['content'][0]['type']=='image'
    assert 'hello from' in m.errors(key) and 'abc123' not in str(list(m.log)) and any('a, b' in r[3] for r in m.log)
    again=Manager(root/'cfg');assert again.servers==m.servers and again.secrets.load(key)=={'TEST_KEY':'abc123'}
    changed=m.save(dict(m.get(key),args=[str(script),'--x']));assert changed['trusted']=='' and 'Approve' in refused(m.connect,key)
    stop=time.time()+9
    while children() and time.time()<stop:time.sleep(.2)
    assert not children(),'The local server kept running'
    m.save(dict(m.get(key),args=[str(script)]));m.approve(key)
    bad=m.save(blank(name='Missing',command='no-such-program-here'));m.approve(bad['id'])
    try:m.connect(bad['id']).result(20);raise SystemExit('Connected to nothing')
    except ValueError as exc:assert 'not found' in str(exc),exc
    assert m.state(bad['id'])[0]=='Failed';m.update(bad['id'],enabled=False);assert 'off' in refused(m.connect,bad['id']);m.remove(bad['id'])
    print('PASS local servers: approval, secrets, permissions, sharing, errors and shutdown')
    with socket.socket() as k:k.bind(('127.0.0.1',0));port=k.getsockname()[1]
    web=subprocess.Popen([sys.executable,str(script),str(port)],stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    try:
        r=m.save(blank(name='Remote',transport='http',url=f'http://127.0.0.1:{port}/mcp'));m.approve(r['id'])
        for _ in range(40):
            try:n=m.connect(r['id']).result(20);break
            except ValueError:time.sleep(.3)
        assert n==5 and val(m.call(r['id'],'add',dict(a=20,b=3),ask=yes).result(9))=='23';m.disconnect(r['id'])
    finally:web.kill();web.wait()
    print('PASS Streamable HTTP connection')
    import re
    sent=set(re.findall(r"ask\('(\w+)'",Path('agent.py').read_text(encoding='utf8')));from bridge.desk import TOOLS as known;assert sent==set(known),sent^set(known)
    # Settings page and the agent path through the editor.
    from studio import *
    import studio,bridge.external_ui as ui
    from unittest.mock import patch
    app=start();sys.excepthook=sys.__excepthook__;QStandardPaths.setTestModeEnabled(True);studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);ui.manager=m;path=root/'P.hoshiproject';save(path,new(640,360,30));home=Home();e=Editor(home,path,read(path))
    def wait(fn,s=20):
        end_=time.monotonic()+s
        while time.monotonic()<end_ and not fn():app.processEvents();time.sleep(.01)
        assert fn()
    page=ui.External(e);page.list.setCurrentRow(0)
    with patch.object(QMessageBox,'exec',return_value=QMessageBox.Yes):
        page.connect_();wait(lambda:page.tools.rowCount()==5);page.tools.selectRow(0);assert json.loads(page.args.toPlainText())==dict(a=0,b=0);page.args.setPlainText('{"a":4,"b":5}');page.run();wait(lambda:page.result.toPlainText()=='9')
        page.tools.selectRow(4);page.run();wait(lambda:page.images);page.import_image();wait(lambda:len(e.p['media'])==1)
    page.log();assert 'hello from' in page.result.toPlainText()
    import queue
    e.live.enable('Edit');q=queue.Queue();send=lambda **r:(e.live.handle((e.live.token,dict(client='t',**r),q,time.monotonic())))
    send(tool='external');r=q.get(timeout=5);assert 'data' in r,r;assert r['data'][0]['server']=='Tools'
    send(tool='external_call',server='Tools',name='add',arguments=dict(a=7,b=8));wait(lambda:not q.empty());assert q.get()['data']['content'][0]['text']=='15'
    send(tool='external_call',server='Tools',name='secret_length',arguments={});assert e.live.ask.isVisible();e.live.ask.button(QMessageBox.No).click();wait(lambda:not q.empty());assert 'Not approved' in q.get()['error']
    send(tool='external_call',server='Tools',name='secret_length',arguments={});e.live.ask.button(QMessageBox.Yes).click();wait(lambda:not q.empty());assert q.get()['data']['content'][0]['text']=='6'
    send(tool='beats',id='nothing');assert 'Unknown clip' in q.get(timeout=5)['error']
    e.live.enable('Read');send(tool='external_call',server='Tools',name='add',arguments=dict(a=1,b=1));assert 'Edit permission' in q.get(timeout=5)['error']
    d=ui.Edit(page,None);d.name.setText('Tools');d.command.setText('x');d.save();assert 'already' in d.problem.text();m.close();assert not children();e.live.enable('Off');e.dirty=False;e.close()
    print('PASS settings page, picture import and agent approval')
sys.stdout.flush();os._exit(0)
