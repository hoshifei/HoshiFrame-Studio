"""Sound tools: silence, levels, fade handles, clip light."""
import os,sys,tempfile,time,wave
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(55,exit=True)
import numpy as np
from PySide6.QtCore import QSettings,QPointF,Qt,QBuffer,QByteArray
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import QEvent
import studio,sound_ui,workspace
from studio import start,Home,save,new
from engine.media import probe
from engine.project import edit
from tests.desk import film
app=start()
def spin(s=.1,until=None):
    stop=time.monotonic()+s
    while time.monotonic()<stop:
        app.processEvents();time.sleep(.002)
        if until and until():return True
def tone(path,parts):
    x=np.concatenate([a*np.sin(np.arange(round(s*48000))*.0576) for s,a in parts])
    with wave.open(str(path),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes((x*32767).astype('<i2').tobytes())
def main(root,shots=None):
    def never(*a):raise AssertionError('A test must not open a real microphone')
    import PySide6.QtMultimedia as M;M.QAudioSource=never
    film(root/'a.mp4',4);tone(root/'s.wav',[(1,.4),(1,0),(1,.4),(.8,0),(.5,.4)]);tone(root/'q.wav',[(2,.05)]);tone(root/'l.wav',[(2,.7)]);p=new()
    for k,f in (('v','a.mp4'),('s','s.wav'),('q','q.wav'),('l','l.wav')):p['media'][k]=probe(root/f,30)
    p=edit(p,[dict(action='append',media='v',track='V1',at=0),dict(action='append',media='s',track='A2',at=0),dict(action='append',media='q',track='A2',at=200),dict(action='append',media='l',track='A2',at=300)])
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'p.hoshiproject',p);h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.resize(1500,850);e.show();spin(.3);by=lambda m:[c for c in e.p['clips'] if c['media']==m]
    # Silence.
    s=by('s')[0];later=by('q')[0]['at'];e.select(s['id']);e.remove_silence();q=e.strip;assert spin(10,lambda:q.go.isEnabled()),q.note.text();assert len(q.found[s['id']])==2
    e.select(by('v')[0]['id']);a1=next(c for c in e.p['clips'] if c['track']=='A1');assert sound_ui.sounds(e)==[a1['id']] ;q.reject();assert e.strip is None
    # Levels: a quiet and a loud clip end at the same average level, peaks stay below −1 dB.
    ids=[by('q')[0]['id'],by('l')[0]['id']];found=sound_ui.levels(e.p,ids);mono=20*np.log10(.5**.5);assert abs(found[ids[0]][1]-mono-20*np.log10(.05))<.3 and abs(found[ids[1]][0]-mono-20*np.log10(.7/2**.5))<.3,found # A mono file plays 3 dB lower in the stereo mix.
    e.select(ids[0],set(ids));e.match_levels();d=e.loudness;d.target.setValue(-30);d.run();assert spin(10,lambda:'changed' in d.note.text()),d.note.text();g=[next(c for c in e.p['clips'] if c['id']==i)['gain'] for i in ids];got=[found[i][0]+20*np.log10(v/100) for i,v in zip(ids,g)];assert max(got)-min(got)<.3,(g,got);d.close()
    # Dragging the fade handles.
    tl=e.timeline;v=by('v')[0];e.select(v['id']);tl.fit();tl.grab();spin(.2);tl.grab();v=next(c for c in by('v') if c['track']=='V1');e.select(v['id']);tl.grab();dot=tl.dots(v,tl.rects[v['id']])[0];step=lambda kind,x,b:QMouseEvent(kind,QPointF(x,dot.y()),QPointF(x,dot.y()),Qt.LeftButton,b,Qt.NoModifier);far=dot.x()+24*tl.zoom/30
    tl.mousePressEvent(step(QEvent.MouseButtonPress,dot.x(),Qt.LeftButton));assert tl.drag['kind']=='fade',tl.drag;tl.mouseMoveEvent(step(QEvent.MouseMove,far,Qt.LeftButton));tl.mouseReleaseEvent(step(QEvent.MouseButtonRelease,far,Qt.NoButton));now=next(c for c in e.p['clips'] if c['id']==v['id'])
    assert 18<=now['fadeIn']<=30 and now['length']==v['length'] and now['at']==v['at'],(now['fadeIn'],tl.hint,far,dot,tl.zoom);e.undo();assert next(c for c in e.p['clips'] if c['id']==v['id'])['fadeIn']==0
    if shots:spin(.2);tl.grab().save(shots+'/fades.png')
    # The clip light stays on until it is clicked.
    m=workspace.Meters();m.set(1.2,.3);m.set(.1,.1);assert m.over==[True,False];m.mousePressEvent(None);assert m.over==[False,False]
    e.save();e.close();h.close();print('PASS silence, levels, fade handles and clip light')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),*sys.argv[1:])
