"""Install, start, repair, update and remove the program with the finished Setup file.
    python -m tests.installer <Setup.exe>
Uses a folder of its own. It writes the Start menu entry, the file type and PATH of this Windows account and checks that all are gone afterwards. It stops if HoshiFrame Studio is already installed."""
import json,os,subprocess,sys,tempfile,time,winreg
from pathlib import Path
KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{7D0C6E0B-5C0E-4C39-9E63-3B2B0B9B7A51}_is1'
def read(key,name=''):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:return winreg.QueryValueEx(k,name)[0]
    except OSError:return None
def tree(p):return subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)
def main(setup,root):
    from engine.version import VERSION
    from studio import SET
    assert read(KEY,'DisplayName') is None,'HoshiFrame Studio is installed. This test would remove it.'
    link=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/HoshiFrame Studio.lnk';assert not link.exists() and read(r'Software\Classes\.hoshiproject') is None
    before=read('Environment','Path');home=root/'Programme ä'/'HoshiFrame Studio';work=root/'Projects';work.mkdir();times={}
    def install(ok=0):
        s=time.time();r=subprocess.run([str(setup),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CURRENTUSER',f'/DIR={home}','/TASKS=fileassoc,addtopath',f'/LOG={root/"setup.log"}'],timeout=280);assert (r.returncode==0)==(ok==0),(r.returncode,(root/'setup.log').read_text('utf8','replace')[-1500:]);return round(time.time()-s,1)
    try:
        times['install']=install();exe=home/'HoshiFrame Studio.exe'
        size=sum(f.stat().st_size for f in home.rglob('*') if f.is_file());print('installed',size/1e6,'MB')
        assert exe.is_file() and link.is_file() and read(KEY,'DisplayVersion')==VERSION and str(home).lower() in read('Environment','Path').lower()
        assert read(r'Software\Classes\.hoshiproject')=='HoshiFrame.Project';command=read(r'Software\Classes\HoshiFrame.Project\shell\open\command');assert command==f'"{exe}" "%1"',command
        shell=subprocess.run(['powershell','-NoProfile','-Command','[Console]::OutputEncoding=[Text.Encoding]::UTF8;$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LINK);$s.TargetPath+"|"+$s.WorkingDirectory'],env=dict(os.environ,LINK=str(link)),capture_output=True,timeout=40).stdout.decode('utf8','replace').strip();assert shell.split('|')[0].lower()==str(exe).lower(),shell
        r=subprocess.run([str(home/'hoshiframe.exe'),'--version'],capture_output=True,text=True,timeout=40);assert VERSION in r.stdout
        # Open a project the way the Explorer does, off screen and with data folders of its own.
        from engine.project import new,save
        film=work/'Mein Film ä.hoshiproject';save(film,new());data=film.read_bytes();local=root/'local';local.mkdir()
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',LOCALAPPDATA=str(local),HOSHI_TEST='1');p=subprocess.Popen(command.replace('%1',str(film)),env=env,cwd=root)
        try:
            stop=time.time()+30
            while time.time()<stop and str(film) not in SET.value('recent',[],type=list):SET.sync();time.sleep(.3);assert p.poll() is None,'the program ended'
            assert str(film) in SET.value('recent',[],type=list),'the project did not open'
            times['refused while running']=install(ok=1);assert exe.is_file() and p.poll() is None
        finally:tree(p);time.sleep(1)
        # Update: old program files go, files of the user stay.
        (home/'app'/'old_part.py').write_text('old');mine=home/'My notes.txt';mine.write_text('mine');times['update']=install()
        assert not (home/'app'/'old_part.py').exists() and mine.is_file() and film.read_bytes()==data and subprocess.run([str(home/'hoshiframe.exe'),'--version'],capture_output=True,text=True,timeout=40).stdout.startswith('HoshiFrame Studio '+VERSION)
        assert read('Environment','Path').lower().count(str(home).lower())==1
    finally:
        if (home/'unins000.exe').is_file():
            s=time.time();subprocess.run([str(home/'unins000.exe'),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],timeout=120);stop=time.time()+40
            while (home/'unins000.exe').exists() and time.time()<stop:time.sleep(.3)
            times['remove']=round(time.time()-s,1)
        SET.sync();SET.setValue('recent',[v for v in SET.value('recent',[],type=list) if str(root) not in v]);SET.sync()
    left=[str(f.relative_to(home)) for f in home.rglob('*') if f.is_file()] if home.exists() else []
    print(times,'left:',left[:8],len(left))
    assert not link.exists() and read(KEY,'DisplayName') is None and read(r'Software\Classes\.hoshiproject') is None and read(r'Software\Classes\HoshiFrame.Project') is None
    assert read('Environment','Path')==before,'PATH changed'
    assert film.read_bytes()==data and mine.read_text()=='mine' and left==['My notes.txt'],left[:8]
    print('PASS installer')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(sys.argv[1]).resolve(),Path(d).resolve())
