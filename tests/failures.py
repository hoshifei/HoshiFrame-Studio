"""What happens when something goes wrong: exports, links, retries and 3D texts from a stranger."""
import os,sys,tempfile,time,json
from pathlib import Path
from tests.desk import Agent,Answer,drive,film,Home,QSettings,new,save,app
from PIL import Image
import studio,services
from engine import encoders,scene_language,scenes3d,worker
from engine.project import read,edit
from engine.media import Render
def main(root):
    from PySide6.QtCore import QTimer
    os.environ['HOSHI_TEST']='1';studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));film(root/'Clip.mp4',6);path=root/'F.hoshiproject';save(path,new(640,360,30));h=Home();h.open(path);live=h.live;live.enable('Edit')
    if live.level!='Full Editing Access':live.grant('Full Editing Access')
    a=Agent(live.project);answer=Answer();t=QTimer();t.timeout.connect(lambda:answer.look(live));t.start(30);e=live.editor;real=encoders.deliver
    def wait(j):
        while j['state'] in ('queued','running'):j=a.call('background_jobs',job=j['job'],wait=20)
        return j
    def exports():
        a.call('project_context');a.call('import_media',paths=[str(root/'Clip.mp4')],place=True)
        def broken(p,dest,cancel,progress,*x,**k):progress(40);Path(dest).with_name(Path(dest).stem+'.part.mp4');raise OSError('No space left on device')
        worker.enabled=False;encoders.deliver=broken;j=wait(a.call('export_project',name='Full disk'));assert j['state']=='failed' and 'space' in j['error'].lower() and not (root/'Full disk.mp4').exists(),j;encoders.deliver=real;worker.enabled=True
        def slow(p,dest,cancel,progress,*x,**k):
            while not cancel.is_set():time.sleep(.01)
            return real(p,dest,cancel,progress,*x,**k)
        worker.enabled=False;encoders.deliver=slow;j=a.call('export_project',name='Stopped',wait=0);a.call('background_jobs',action='cancel',job=j['job']);j=wait(a.call('background_jobs',job=j['job']));assert j['state']=='cancelled' and not list(root.glob('Stopped*')),(j,list(root.glob('Stopped*')));encoders.deliver=real;worker.enabled=True
        j=wait(a.call('export_project',name='Good'));assert j['state']=='finished' and (root/'Good.mp4').is_file()
    drive(exports);print('PASS a full disk, a cancelled export and the next good export',flush=True)
    folder=root/'render';folder.mkdir();[Image.new('RGB',(64,36),(i*8,0,90)).save(folder/f'f_{i:04}.png') for i in range(12)]
    before=e.p;old=services.validate
    def refuse(p):raise ValueError('Refused for the test')
    done=[];services.validate=refuse;services.start_link(e,str(folder/'f_0001.png'),30,done=done.append);stop=time.monotonic()+20
    while not done and time.monotonic()<stop:app.processEvents();time.sleep(.01)
    services.validate=old;assert done and done[0].state=='failed' and e.p is before;left=[f for f in services.linked_folder(e).rglob('*') if f.is_file() and f.suffix.lower() in ('.mov','.mp4','.mkv','.part')] if services.linked_folder(e).exists() else [];assert not left,left
    done.clear();services.start_link(e,str(folder/'f_0001.png'),30,done=done.append)
    while not done and time.monotonic()<stop:app.processEvents();time.sleep(.01)
    assert done[0].state=='finished' and len(list(folder.iterdir()))==12;print('PASS a refused link leaves no copy, and the same link works afterwards',flush=True)
    # A project from a stranger. Opening it calculates nothing, and drawing it stays inside the limits.
    hostile={'loop':'while True:\n    x = 1','big':'x = [0]\nfor i in range(100000):\n    x = x + x','power':'x = 9\nfor i in range(40):\n    x = x ** 9\nsphere(1)','names':'().__class__.__bases__','import':'__import__("os").system("calc")','file':'open("C:/x")','deep':'def f(n):\n    return f(n + 1)\nf(1)','many':'for i in range(100000):\n    sphere(1)'}
    for name,source in hostile.items():
        n=time.monotonic()
        try:scenes3d.worked_out(dict(scene=source,length=60,width=1000,height=1000),new(640,360,30));raise SystemExit('accepted '+name)
        except scene_language.SceneError as exc:took=time.monotonic()-n;assert took<7.5,(name,took)
    p=edit(new(640,360,30),[dict(action='layer',mode='add',kind='3D Scene',at=0,length=60,properties=dict(scene='sphere(1)'))]);q=json.loads(json.dumps(p));q['layers'][0]['scene']=hostile['loop'];q['layers'][0]['revisions']=[];other=root/'Stranger.hoshiproject';other.write_text(json.dumps(q),encoding='utf8');n=time.monotonic();q=read(other);assert time.monotonic()-n<1,'opening calculated something'
    n=time.monotonic()
    try:im=Render().picture(q,5,320);said='drawn without the layer'
    except ValueError as exc:said=str(exc)
    assert time.monotonic()-n<9,said;print('PASS hostile scenes are stopped. A stranger\'s project opens at once, then:',said[:120],flush=True)
    e.dirty=False;a.close();e.close();h.close();t.stop();print('PASS failures')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
