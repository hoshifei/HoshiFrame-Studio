"""Build the portable package, move it, and run it without the development folder. Arguments: a folder of an existing package to check instead of building one."""
import json,os,re,subprocess,sys,tempfile,time
from pathlib import Path
import getpass
def commands(home,root,env):
    """The command line and the MCP server of the package, seen from another folder, with a stand-in for a client."""
    from engine.version import VERSION
    exe=str(home/'hoshiframe.exe')
    def run(*a,ok=0,**more):
        r=subprocess.run([exe,*a],env=dict(env,**more),cwd=root,capture_output=True,timeout=60,stdin=subprocess.DEVNULL);out=(r.stdout+r.stderr).decode('utf8','replace');assert r.returncode==ok,(a,r.returncode,out[-600:]);return out
    assert VERSION in run('--version') and '--doctor' in run('--help')
    v=json.loads(run('mcp','status'));assert v['version']==VERSION and v['packaged'] and v['access']=='Off' and all(str(home).lower() in x.lower() for x in v['server'][:2]),v
    for c in ('codex','claude','claude-desktop','vscode','cursor','antigravity','generic'):assert 'agent.py' in run('mcp','config','--client',c) and 'pythonw' not in run('mcp','config','--client',c)
    assert 'codex mcp add' in run('mcp','setup','--client','codex',ok=1)   # Not installed here: explains, changes nothing.
    run('--open','missing.hoshiproject',ok=1)
    # A stand-in client keeps what it is told, so no real configuration is touched.
    fake=root/'fake';fake.mkdir();(fake/'claude.cmd').write_text('@echo off\r\nif "%2"=="get" (if exist "%~dp0known" (exit /b 0) else (exit /b 1))\r\nif "%2"=="remove" (del "%~dp0known" & exit /b 0)\r\necho %* > "%~dp0known"\r\n','ascii');path=str(fake)+';'+env['PATH'];pe='.COM;.EXE;.BAT;.CMD'
    run('mcp','setup','--client','claude',PATH=path,PATHEXT=pe);told=(fake/'known').read_text(errors='replace');assert '--transport stdio --scope user hoshiframe --' in told and 'agent.py' in told,told
    assert 'Nothing was changed' in run('mcp','setup','--client','claude',ok=1,PATH=path,PATHEXT=pe);run('mcp','setup','--client','claude','--force',PATH=path,PATHEXT=pe)
    async def talk():
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        async with stdio_client(StdioServerParameters(command=exe,args=['mcp','serve'],env=env,cwd=str(root))) as (r,w):
            async with ClientSession(r,w) as c:
                await c.initialize();names=[t.name for t in (await c.list_tools()).tools];a=await c.call_tool('get_application_status',{});return names,' '.join(x.text for x in a.content if hasattr(x,'text'))
    import asyncio
    names,answer=asyncio.run(asyncio.wait_for(talk(),60));assert len(names)==56 and 'HoshiFrame' in answer,(len(names),answer)
    assert not [n for n in names if 'record' in n or 'micro' in n],names
    print('commands and MCP server work')
def main(root,ready=None):
    if ready:home=Path(ready).resolve()
    else:
        from tools.package import build
        info=build(root/'made');assert info['bytes']<450_000_000 and not info['packages_without_license_text'];home=root/'Ein Ordner mit ä und Leerzeichen';(root/'made').rename(home)
    names={f.name for f in home.iterdir()};assert {'HoshiFrame Studio.exe','hoshiframe.exe','READ ME FIRST.txt','Check this computer.cmd','Start-with-messages.cmd','app','runtime','licenses'}<=names,names
    # Nothing of this computer, of the tests or of Git is inside.
    user=getpass.getuser().encode();bad=[]
    for f in home.rglob('*'):
        if f.is_file():
            assert f.suffix.lower() not in ('.mp4','.hoshiproject','.log','.key','.onnx','.safetensors','.lnk') and not {'.git','.venv','.ai','tests'}&set(f.relative_to(home/'app').parts if home/'app' in f.parents else ()),f
            if len(user)>3 and user.lower() in f.read_bytes().lower():bad.append(str(f.relative_to(home)))
    assert not bad,bad[:5]
    windir=os.environ['SYSTEMROOT'];env=dict(SYSTEMROOT=windir,WINDIR=windir,COMSPEC=os.environ['COMSPEC'],TEMP=str(root),TMP=str(root),USERPROFILE=str(root),LOCALAPPDATA=str(root/'local'),APPDATA=str(root/'roaming'),PROGRAMDATA=os.environ.get('PROGRAMDATA',''),PATH=windir+'\\System32;'+windir,HOSHI_TEST='1');(root/'local').mkdir()
    where=subprocess.run([str(home/'runtime/python.exe'),'-c','import sys,PySide6,av,numpy;print(all(str(p).lower().startswith(sys.argv[1].lower()) for p in [*sys.path,PySide6.__file__,av.__file__,numpy.__file__]),sys.flags.isolated)',str(home)],env=env,capture_output=True,text=True,timeout=40);assert where.stdout.split()==['True','1'],(where.stdout,where.stderr[-300:])
    r=subprocess.run([str(home/'runtime/python.exe'),str(home/'app/selfcheck.py'),str(root/'report.json')],env=env,capture_output=True,text=True,timeout=80,cwd=root);print(r.stdout);d=json.loads((root/'report.json').read_text('utf8'));assert r.returncode==0 and d['ok'] and next(c for c in d['checks'] if 'agents' in c['name'])['ok'],r.stderr[-500:]
    p=subprocess.Popen([str(home/'HoshiFrame Studio.exe')],env=dict(env,QT_QPA_PLATFORM='offscreen'),cwd=root)
    try:
        stop=time.time()+20;log=root/'local/HoshiFrame'
        while time.time()<stop and not list(log.rglob('*.session')):assert p.poll() is None,'the program ended';time.sleep(.3)
        assert list(log.rglob('*.session')),'the start page did not come up'
    finally:subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)   # Only the process started here, with its child.
    # The libraries that are really in the package, asked by the package itself.
    from tests.codecs import BANNED
    r=subprocess.run([str(home/'runtime/python.exe'),'-c','import av,json;print(json.dumps(sorted(av.codecs_available)))'],env=env,capture_output=True,text=True,timeout=30,cwd=root);have=json.loads(r.stdout);assert not set(BANNED)&set(have) and {'h264_mf','aac_mf','libsvtav1','libvpx-vp9','libopus','ffv1','flac'}<=set(have),set(BANNED)&set(have)
    every=[f.name.lower() for f in home.rglob('*.dll')];assert not [n for n in every if re.search('x264|x265|openh264|fdk|lame|mfplat|msmpeg|mfh264',n)],every;print('codecs of the package are the allowed ones')
    commands(home,root,env)
    print('PASS package')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),sys.argv[1] if len(sys.argv)>1 else None)
