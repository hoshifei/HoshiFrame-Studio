"""Per-project Windows user profile discovery. No token in client config."""
import os,re,hashlib,sys,json,subprocess
from pathlib import Path
from engine.project import atomic

def identity(path):
    return hashlib.sha256(os.path.normcase(str(Path(path).resolve())).encode()).hexdigest()[:24]

# Address of the application itself, used when the user allows agents in all projects.
STUDIO=hashlib.sha256(b'HoshiFrame Studio').hexdigest()[:24]

def rendezvous(project):
    if not re.fullmatch('[0-9a-f]{24}',project):raise ValueError('Invalid project identifier')
    return Path(os.environ['LOCALAPPDATA'])/'HoshiFrame'/'sessions'/(project+'.session')

def publish(project,key):
    import win32crypt
    path=rendezvous(project)
    path.parent.mkdir(parents=True,exist_ok=True)
    atomic(path,win32crypt.CryptProtectData(key.encode(),'HoshiFrame',project.encode(),None,None,1))

def discover(project):
    import win32crypt
    return win32crypt.CryptUnprotectData(rendezvous(project).read_bytes(),project.encode(),None,None,1)[1].decode()

def presence(**facts):
    """What a client may learn without permission: that the application runs, its version and whether agents are allowed.
    No names, no paths, no key. It only makes the explanation of a failed connection precise."""
    path=rendezvous('0'*24).with_name(f'running-{os.getpid()}.json')
    if not facts:
        found=[]
        for f in path.parent.glob('running-*.json'):
            try:
                v=json.loads(f.read_text('utf8'))
                if alive(v['pid']):found.append(v)
                else:f.unlink()
            except (OSError,ValueError,KeyError,TypeError):pass
        return max(found,key=lambda v:v.get('access')!='Off',default={})
    try:
        if facts.get('gone'):return path.unlink(missing_ok=True)
        path.parent.mkdir(parents=True,exist_ok=True);atomic(path,json.dumps(dict(pid=os.getpid(),**facts)).encode())
    except OSError:pass
def alive(pid):
    if type(pid)!=int or pid<=0:return False
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32');k.OpenProcess.restype=wintypes.HANDLE;h=k.OpenProcess(0x1000,False,pid)
    if not h:return False
    code=wintypes.DWORD();k.GetExitCodeProcess(wintypes.HANDLE(h),ctypes.byref(code));k.CloseHandle(wintypes.HANDLE(h));return code.value==259
def sweep():
    """Remove session files whose application no longer listens, for example after a crash. Only this program writes here."""
    try:pipes=set(os.listdir(r'\\.\pipe'))
    except OSError:return 0
    gone=0
    for f in rendezvous('0'*24).parent.glob('*.session'):
        try:
            if 'HoshiFrame-'+discover(f.stem)[:16] not in pipes:f.unlink();gone+=1
        except Exception:pass # Written at this moment, or by another Windows user.
    return gone

def revoke(project,key):
    try:
        if discover(project)==key:rendezvous(project).unlink()
    except FileNotFoundError:pass

def arguments(project,exe=None):
    # A client talks to the server over stdin and stdout, so it gets the console program, also when the editor runs without one.
    if not exe:exe=Path(sys.executable);exe=str(exe.with_name('python.exe') if exe.name.lower()=='pythonw.exe' and exe.with_name('python.exe').is_file() else exe)
    return [exe,str(Path(__file__).resolve().parents[1]/'agent.py'),'--project',project]

CLIENTS=['Codex','Claude Code','Claude Desktop','VS Code','Cursor','Antigravity','Generic stdio']
def config(client,project,exe=None):
    cmd,*args=arguments(project,exe)
    spec=dict(command=cmd,args=args)
    if client=='VS Code':spec['type']='stdio'
    root='servers' if client=='VS Code' else 'mcpServers'
    js=json.dumps({root:{'hoshiframe':spec}},indent=2)
    toml='[mcp_servers.hoshiframe]\ncommand = '+json.dumps(cmd)+'\nargs = '+json.dumps(args)
    launch=subprocess.list2cmdline([cmd,*args])
    prefix={'Codex':'codex mcp add hoshiframe -- ','Claude Code':'claude mcp add --transport stdio --scope user hoshiframe -- '}.get(client,'')
    return (toml if client=='Codex' else js),prefix+launch,launch
