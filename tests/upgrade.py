"""Update a real older version while an agent is connected, under a test name and ID. Your own installation is not touched.
    python -m tests.upgrade <old portable folder> <old version> <new portable folder>"""
import os,shutil,subprocess,sys,tempfile,time,winreg
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];NAME='HoshiFrame Upgrade Test';ID='{0E7B0B60-3B0E-4D5E-8C3E-7F2B6C0E5A11}'
ISCC=shutil.which('iscc') or str(Path(os.environ['LOCALAPPDATA'])/'Programs/Inno Setup 6/ISCC.exe')
def state():
    """What belongs to a real installation: its entry, its shortcuts and PATH."""
    out=[]
    for k,n in ((r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{7D0C6E0B-5C0E-4C39-9E63-3B2B0B9B7A51}_is1','DisplayVersion'),(r'Software\Classes\HoshiFrame.Project\shell\open\command',''),('Environment','Path')):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,k) as h:out.append(winreg.QueryValueEx(h,n)[0])
        except OSError:out.append(None)
    f=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/HoshiFrame Studio.lnk';return out+[f.read_bytes() if f.exists() else None]
def main(old,was,new,root):
    from engine.version import VERSION
    from engine.project import new as empty,save
    mine=state();home=root/'Programs ä'/NAME;setups=[]
    for folder,v in ((old,was),(new,VERSION)):
        subprocess.run([ISCC,'/Qp',f'/DVersion={v}',f'/DSource={folder}',f'/DName={NAME}',f'/DId={ID}','/DPack=zip/1',f'/DSetupName=test-{v}',f'/O{root}',str(ROOT/'packaging'/'HoshiFrame.iss')],check=True);setups.append(root/f'test-{v}.exe')
    def install(f):return subprocess.run([str(f),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CURRENTUSER',f'/DIR={home}','/TASKS=',f'/LOG={root/"setup.log"}'],timeout=200).returncode
    says=lambda:subprocess.run([str(home/'hoshiframe.exe'),'--version'],capture_output=True,text=True,timeout=40).stdout
    film=root/'Film.hoshiproject';save(film,empty());data=film.read_bytes();agents=[]
    def connect():
        for _ in range(2):agents.append(subprocess.Popen([str(home/'runtime'/'python.exe'),str(home/'app'/'agent.py'),'--project','0'*24],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        time.sleep(3);assert all(a.poll() is None for a in agents[-2:])
    try:
        assert install(setups[0])==0 and was in says(),says();(home/'My notes.txt').write_text('mine');connect()
        code=install(setups[1]);log=(root/'setup.log').read_text('utf8',errors='replace');assert code==0 and VERSION in says(),(code,log[-1500:])
        assert all(a.wait(5) is not None for a in agents) and log.count('Closing the connection program')>=2
        names=lambda f:{str(x.relative_to(f)) for x in f.rglob('*') if x.is_file() and '__pycache__' not in x.parts};left=names(home)-names(new);assert not names(new)-names(home) and all(x=='My notes.txt' or x.startswith('unins') for x in left),sorted(left)[:9]
        print('PASS update from',was,'with two connected agents: every file is new, notes and project stay')
        # Another program holds the runtime: Setup refuses before it deletes anything.
        other=subprocess.Popen([str(home/'runtime'/'python.exe'),'-c','import time;time.sleep(60)']);time.sleep(1);before=names(home)
        try:code=install(setups[1]);assert code!=0 and names(home)==before and other.poll() is None,code
        finally:other.kill();other.wait()
        assert VERSION in says();print('PASS a runtime in use stops Setup before any change');connect()
    finally:
        if (home/'unins000.exe').is_file():
            subprocess.run([str(home/'unins000.exe'),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],timeout=120);stop=time.time()+40
            while (home/'unins000.exe').exists() and time.time()<stop:time.sleep(.3)
        for a in agents:
            if a.poll() is None:a.kill()
    left=[x.name for x in home.rglob('*') if x.is_file()] if home.exists() else [];assert left==['My notes.txt'],left[:9]
    assert film.read_bytes()==data and state()==mine,'the real installation changed';print('PASS removed with connected agents, the real installation is unchanged')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve(),Path(d).resolve())
