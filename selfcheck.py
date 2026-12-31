"""Check whether this computer can run HoshiFrame Studio. Works only in a temporary folder, opens no window and sends nothing.

python selfcheck.py [report.json]
"""
import json,os,platform,shutil,subprocess,sys,tempfile,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def main(report=None):
    os.environ['QT_QPA_PLATFORM']='offscreen' if '--offscreen' in sys.argv else os.environ.get('QT_QPA_PLATFORM','windows')
    temp=Path(tempfile.mkdtemp(prefix='hoshi-check-'));os.environ['LOCALAPPDATA']=str(temp);rows=[]
    def check(name,fn,needed=True):
        t=time.perf_counter()
        try:text=fn();good=True
        except Exception as exc:text=f'{type(exc).__name__}: {getattr(exc,"text",None) or exc}';good=False
        rows.append(dict(name=name,ok=good,needed=needed,result=text,seconds=round(time.perf_counter()-t,2)));print(('OK      ' if good else 'FAILED  ' if needed else 'missing ')+f'{name}: {text}',flush=True)
    try:
        def parts():
            sys.path.insert(0,str(ROOT)) if str(ROOT) not in sys.path else None
            from PySide6.QtWidgets import QApplication
            main.app=QApplication.instance() or QApplication([]);import build;build.load();return f'version {build.VERSION}, Python {platform.python_version()}, {len(build.files())} files'
        check('Program files',parts)
        def card():
            from engine import gpu
            gpu.prepare(1);g=gpu.current()
            if not g:raise ValueError(gpu.state['reason'])
            return gpu.state['name']
        check('Graphics card (OpenGL 3.3)',card,False)
        def encoders():
            from engine.encoders import probe_encoders
            found=[k for k,v in probe_encoders().items() if (v if isinstance(v,bool) else v[0] if isinstance(v,(tuple,list)) else v)]
            if not found:raise ValueError('No video encoder works.')
            return ', '.join(found)
        check('Video encoders that really ran',encoders)
        out=temp/'check.mp4'
        def film():
            from engine import batch,worker
            from engine.project import new
            p,_=batch.run(new(1280,720,30),[dict(action='asset',name='Glowing gem',at=0,length=60),dict(action='asset',name='Kinetic title',at=0,length=60),dict(action='tone',mode='add',properties=dict(at=0,length=60))])
            r=worker.deliver(p,out,threading.Event(),lambda n:None,first=0,stop=60);import av
            with av.open(str(out)) as f:n=sum(1 for _ in f.decode(video=0));sound=bool(f.streams.audio)
            if n!=60 or not sound:raise ValueError(f'{n} of 60 pictures, sound {sound}.')
            return f'60 pictures with 3D, a title and sound, {out.stat().st_size//1024} KB, made in a process of its own'
        check('Export',film)
        def shader():
            from engine import shaders
            from engine.shader_library import EXAMPLES
            r=shaders.trial(EXAMPLES['Aurora'])
            if not r['ok']:raise ValueError(r['error'])
            return f"tried on {r.get('gpu')}, {r['ms']} ms for one Full HD picture"
        check('Shaders',shader)
        def sound():import sounddevice as sd;d=sd.query_devices(kind='output');return d['name']
        check('Sound output',sound,False)
        def agent():
            r=subprocess.run([sys.executable.replace('pythonw.exe','python.exe'),'-c','import agent;print(len(agent.server._tool_manager.list_tools()))'],cwd=ROOT,capture_output=True,text=True,timeout=40)
            if r.returncode:raise ValueError(r.stderr.strip().split('\n')[-1][:200])
            return r.stdout.strip()+' tools for optional AI agents'
        check('Connection program for agents',agent,False)
        def space():n=shutil.disk_usage(Path.home()).free/2**30;return f'{n:.0f} GB free' if n>5 else (_ for _ in ()).throw(ValueError(f'Only {n:.1f} GB are free.'))
        check('Space on the drive',space,False)
        def memory():from engine.resources import room;n=room()/1024;return f'{n:.1f} GB can still be used'
        check('Memory',memory,False)
    finally:
        try:
            from engine import worker
            worker.close()
        except Exception:pass
        shutil.rmtree(temp,ignore_errors=True)
    good=all(r['ok'] for r in rows if r['needed']);print('\nHoshiFrame Studio can run here.' if good else '\nSomething needed did not work. Please keep this text for a report.')
    if report:Path(report).write_text(json.dumps(dict(ok=good,system=platform.platform(),processor=platform.processor(),checks=rows),indent=1),'utf8')
    return 0 if good else 1
if __name__=='__main__':sys.exit(main(next((a for a in sys.argv[1:] if not a.startswith('--')),None)))
