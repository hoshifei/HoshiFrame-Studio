"""Exports in their own process: same file as before, crash, hang, memory limit, cancel, pause, restart and no leftovers."""
import os,sys,tempfile,threading,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(100,exit=True)
import av,numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
from engine import worker,encoders
from engine.exporting import Progress
from engine.project import new,clip,edit
def pictures(path):
    with av.open(str(path)) as f:return [v.to_ndarray(format='gray') for v in f.decode(video=0)]
def film(root,n=60):
    path=root/'a.png';Image.effect_noise((640,360),80).convert('RGB').save(path);p=new(640,360,30);p['media']['m']=dict(path=str(path),kind='image',frames=n,audio=False);p['clips'].append(clip(p,'m','V1',0))
    return edit(p,[dict(action='layer',mode='add',kind='Text',at=0,length=n,text='Hello 123')])
def main(root):
    app=QApplication(sys.argv[:1]);p=film(root);go=threading.Event();go.clear();no=threading.Event();q=lambda n:None
    encoders.deliver(p,root/'here.mp4',no,q,'h264_mf');r=Progress();t=time.time();seen=[]
    assert worker.deliver(p,root/'there.mp4',no,seen.append,'h264_mf',report=r);print('first export with start of the process',round(time.time()-t,2),'s')
    a,b=pictures(root/'here.mp4'),pictures(root/'there.mp4');assert len(a)==len(b)==60 and max(int(np.abs(x.astype(int)-y).max()) for x,y in zip(a,b))<=1,'other pictures'
    assert r.stage=='Finished' and r.frame==r.total==60 and r.encoder=='h264_mf' and r.size and r.text()['frame']==60 and seen[-1]==100,r.text()
    t=time.time();assert worker.deliver(p,root/'second.mp4',no,q,'h264_mf');print('second',round(time.time()-t,2),'s')
    # An existing file is refused with the usual words and the process stays.
    pid=worker._pool[0].p.pid
    try:worker.deliver(p,root/'second.mp4',no,q,'h264_mf');raise SystemExit('overwrote')
    except ValueError as exc:assert 'already exists' in str(exc)
    assert worker._pool[0].p.pid==pid
    # Crash, hang and memory: a clear error each time, and the next task works in a new process.
    for how,words,kw in (('end','ended unexpectedly',{}),('hang','more than 2 seconds',dict(seconds=2))):
        try:worker.run('export','test',retry=False,how=how,**kw);raise SystemExit('no error')
        except worker.Crashed as exc:assert words in str(exc),exc
        assert worker.run('export','test',how='')['pid']!=pid
    try:worker.run('shader','test',retry=False,how='memory',seconds=30);raise SystemExit('no limit')
    except (worker.Crashed,ValueError) as exc:print('memory:',exc)
    # The process is killed in the middle: one restart finishes the film, and no part file stays.
    long=film(root,1500);r=Progress();ended=[]
    threading.Thread(target=lambda:ended.append(worker.deliver(long,root/'killed.mp4',no,q,'h264_mf',report=r)),daemon=True).start()
    while r.frame<20:time.sleep(.01)
    first=next(w for w in worker._pool if w.busy);first.p.kill();stop=time.time()+40
    while not ended and time.time()<stop:time.sleep(.05)
    assert ended==[True] and any('Started again' in n for n in r.notes) and len(pictures(root/'killed.mp4'))==1500,(ended,r.text())
    # Pause holds, cancel ends without a file.
    r=Progress();ended=[];c=threading.Event();threading.Thread(target=lambda:ended.append(worker.deliver(long,root/'no.mp4',c,q,'h264_mf',report=r)),daemon=True).start()
    while r.frame<20:time.sleep(.01)
    r.paused.set();time.sleep(.8);n=r.frame;time.sleep(.6);assert r.frame==n,'did not pause';c.set();stop=time.time()+15
    while not ended and time.time()<stop:time.sleep(.05)
    assert ended==[False] and r.stage=='Cancelled';left=sorted(f.name for f in root.glob('*.mp4'));assert left==['here.mp4','killed.mp4','second.mp4','there.mp4'],left
    worker.close();assert not worker._pool
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d))
    print('PASS isolation');sys.stdout.flush();os._exit(0)
