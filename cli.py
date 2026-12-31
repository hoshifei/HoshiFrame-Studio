"""Command line of HoshiFrame Studio.

    hoshiframe                                   start the editor
    hoshiframe --version                         print the version
    hoshiframe --doctor [report.json]            check this computer, without a window and without internet
    hoshiframe --open <project.hoshiproject>     start the editor with a project
    hoshiframe mcp status                        where the MCP server is, and whether the editor allows agents
    hoshiframe mcp setup --client <name>         register the MCP server: codex or claude
    hoshiframe mcp config --client <name>        only print the settings: codex, claude, claude-desktop, vscode, cursor, antigravity, generic
    hoshiframe mcp serve                         the MCP server itself, over stdin and stdout. Started by a client

No command turns on access for agents. A person does that in the editor: Agent, Assistant Settings.
"""
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from engine.version import VERSION
CLIENTS={'codex':'Codex','claude':'Claude Code','claude-desktop':'Claude Desktop','vscode':'VS Code','cursor':'Cursor','antigravity':'Antigravity','generic':'Generic stdio'}
GRANT='Next: start HoshiFrame Studio, open Agent > Assistant Settings, turn on the MCP server and choose "Always for all projects". Only a person can do this. Then restart the client.'

def package():
    """Facts of an installed or portable package, or nothing in a source folder."""
    try:return json.loads((ROOT.parent/'package.json').read_text('utf8'))
    except (OSError,ValueError):return {}
def runtime(window=False):
    exe=Path(sys.executable);name='pythonw.exe' if window else 'python.exe'
    return str(exe.with_name(name)) if exe.with_name(name).is_file() else str(exe)
def project(text):
    f=Path(text).expanduser().resolve()
    if f.suffix.lower()!='.hoshiproject':raise SystemExit('Choose a .hoshiproject file.')
    if not f.is_file():raise SystemExit(f'{f} was not found.')
    return str(f)
def editor(*args):
    """Start the window and return. It keeps running when the terminal closes."""
    p=subprocess.Popen([runtime(True),str(ROOT/'studio.py'),*args],cwd=ROOT,close_fds=True,creationflags=0x8|0x200,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print(f'HoshiFrame Studio {VERSION} is starting (process {p.pid}).')
def server():return [runtime(),str(ROOT/'agent.py'),'--project',address()]
def address():
    from bridge.session import STUDIO
    return STUDIO
def status():
    from bridge.session import presence
    v=presence();out=dict(version=VERSION,packaged=bool(package()),server=server(),editor_running=bool(v),editor_version=v.get('version'),access=v.get('access','Off'))
    print(json.dumps(out,indent=1));return 0
def settings(name):
    from bridge.session import config
    text,command,_=config(CLIENTS[name],address(),runtime());return text,command
def setup(name,force):
    """Uses the client's own command, so its configuration file is only changed by the client itself."""
    text,command=settings(name);tool=shutil.which(name)
    if not tool:
        print(f'The program "{name}" was not found in PATH. Run this command where it is available:\n\n{command}\n\nOr add this to its configuration:\n\n{text}');return 1
    run=lambda *a:subprocess.run([tool,*a],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=60)
    known=run('mcp','get','hoshiframe').returncode==0
    if known and not force:
        print(f'{CLIENTS[name]} already has an entry named hoshiframe. Nothing was changed. Use --force to replace it.');return 1
    scope=['--scope','user'] if name=='claude' else []
    if known:
        r=run('mcp','remove',*scope,'hoshiframe')
        if r.returncode:print('The old entry could not be removed: '+(r.stderr or r.stdout).strip());return 1
    r=run('mcp','add',*(['--transport','stdio',*scope] if name=='claude' else []),'hoshiframe','--',*server())
    if r.returncode:print(f'{CLIENTS[name]} refused the entry: {(r.stderr or r.stdout).strip()}\n\nBy hand:\n{command}');return 1
    print(f'{CLIENTS[name]} now knows HoshiFrame Studio.\n{GRANT}');return 0

def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    for s in (sys.stdout,sys.stderr):
        if s and hasattr(s,'reconfigure'):s.reconfigure(encoding='utf8',errors='replace')
    if argv[:2]==['mcp','serve']:
        # The server talks over stdin and stdout, so nothing else may be printed here.
        sys.argv=[str(ROOT/'agent.py'),'--project',argv[3] if argv[2:3]==['--project'] and len(argv)>3 else address()]
        import agent;agent.server.run();return 0
    if len(argv)==1 and argv[0].lower().endswith('.hoshiproject'):argv.insert(0,'--open')
    a=argparse.ArgumentParser(prog='hoshiframe',description='Video editor for Windows. Without arguments the editor starts.',epilog='No command gives access to agents. A person turns it on in the editor.')
    a.add_argument('--version',action='store_true',help='print the version');a.add_argument('--doctor',nargs='?',const='',metavar='REPORT.json',help='check this computer');a.add_argument('--open',metavar='PROJECT',help='open a .hoshiproject file')
    sub=a.add_subparsers(dest='part');m=sub.add_parser('mcp',help='connection for AI agents');what=m.add_subparsers(dest='what',required=True)
    what.add_parser('status',help='server, version and access as JSON')
    s=what.add_parser('setup',help='register with a client');s.add_argument('--client',required=True,choices=['codex','claude']);s.add_argument('--force',action='store_true',help='replace an existing entry')
    c=what.add_parser('config',help='print settings, change nothing');c.add_argument('--client',required=True,choices=list(CLIENTS))
    what.add_parser('serve',help='run the MCP server over stdin and stdout')
    n=a.parse_args(argv)
    if n.version:
        info=package();print(f'HoshiFrame Studio {VERSION}'+(f" ({info['commit'][:12]})" if info.get('commit') else ''));return 0
    if n.doctor is not None:
        import selfcheck;print(f'HoshiFrame Studio {VERSION}, '+('package' if package() else 'source folder')+f' in {ROOT.parent if package() else ROOT}');sys.argv=['selfcheck.py'];return selfcheck.main(str(Path(n.doctor).resolve()) if n.doctor else None)
    if n.part=='mcp':
        if n.what=='status':return status()
        if n.what=='setup':return setup(n.client,n.force)
        text,command=settings(n.client);print(text+('\n\nOr run:\n'+command if command!=text and n.client in ('codex','claude') else '')+'\n\n'+GRANT);return 0
    editor(*(['--open',project(n.open)] if n.open else []));return 0
if __name__=='__main__':sys.exit(main())
