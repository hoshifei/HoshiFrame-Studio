"""Playback of 3D scenes with helper processes: same pictures, a helper that is killed, and nothing left behind."""
import os,sys,time
if '--gpu' not in sys.argv:os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(80,exit=True)
import numpy as np
from PySide6.QtWidgets import QApplication
app=QApplication(sys.argv[:1])
import ahead,playback
from engine import gpu,worker
from engine.project import new,edit
from engine.media import Render
SCENE='background("#102040")\nfor i in range(5):\n    box(position=(i-2, wave(0.5, -1, 1, i*0.2), 0), color=(i/5, 0.5, 1))\ncamera((0,1,7),(0,0,0))'
def spin(until,seconds=30):
    stop=time.monotonic()+seconds
    while not until() and time.monotonic()<stop:app.processEvents();time.sleep(.002)
    return until()
def main():
    gpu.prepare();ahead.count=lambda:2
    p=edit(new(640,360,30),[dict(action='layer',mode='add',kind='3D Scene',at=0,length=240,scene=SCENE,width=100,height=100)]);assert ahead.heavy(p) and not ahead.heavy(new())
    assert ahead.moments(p)==[0]
    shown=[];pl=playback.Playback(lambda im:shown.append((pl.last_shown,im)),lambda f:pl.request(p,f,320));pl.allow=True;errors=[];pl.error.connect(errors.append)
    pl.request(p,0,320);assert spin(lambda:pl.ahead.ready and all(h.warmed for h in pl.ahead.helpers)),(pl.ahead.state,errors)
    pids=[h.w.p.pid for h in pl.ahead.helpers];shown.clear();pl.play(p,0);spin(lambda:len(shown)>=40,15);assert pl.fed and len(shown)>=40,(len(shown),pl.ahead.failed);frames=[f for f,_ in shown if f is not None];assert frames==sorted(frames),frames
    # The same picture as the editor's own renderer.
    r=Render();r.eager=True;f,im=shown[25];own=r.picture(p,f,320).convert('RGB');d=np.abs(np.asarray(own).astype(int)-np.asarray(im));print('frame',f,'largest difference',d.max(),'mean',round(d.mean(),4));assert im.size==own.size and d.mean()<.6
    # One helper dies while playing. Pictures go on, and new helpers come.
    pl.ahead.helpers[0].w.stop();n=len(shown);assert spin(lambda:len(shown)>n+15 or not pl.running,15) and len(shown)>n+15,(n,len(shown));pl.stop();assert not errors,errors
    pl.request(p,5,320);assert spin(lambda:pl.ahead.ready,20) and not {h.w.p.pid for h in pl.ahead.helpers}&set(pids)
    # An edit is played from its new state.
    q=edit(p,[dict(action='layer',mode='set',id=p['layers'][0]['id'],properties=dict(opacity=0))]);pl.advance=lambda f:pl.request(q,f,320);pl.request(q,0,320);spin(lambda:not pl.future and not pl.pending,3);shown.clear();pl.play(q,0);assert spin(lambda:pl.fed and len(shown)>10,15);assert np.asarray(shown[-1][1]).max()<3
    pl.close();helpers=[w for w in worker._pool if w.kind=='preview'];assert spin(lambda:not any(w.alive for w in helpers),10);worker.close()
if __name__=='__main__':main();print('PASS ahead');sys.stdout.flush();os._exit(0)
