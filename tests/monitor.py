"""Program and source monitor: exact pixels, zoom, playback resolution, folding rows. Argument: folder for pictures."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
from PySide6.QtCore import QSettings,QPointF,QEvent,Qt
from PySide6.QtGui import QImage
import studio
from studio import start,Home,save,new
from engine.project import clip,edit
from engine.media import probe,Render
from tests.desk import film
app=start()
def wait(test,seconds=20):
    stop=time.monotonic()+seconds
    while not test():app.processEvents();time.sleep(.003);assert time.monotonic()<stop,'timeout'
def spin(s):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.002)
def grab(w):im=w.grab().toImage().convertToFormat(QImage.Format_RGB888);return np.frombuffer(im.constBits(),np.uint8).reshape(im.height(),im.bytesPerLine())[:,:im.width()*3].reshape(im.height(),im.width(),3).astype(int)
def main(root,shots):
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);film(root/'c.mp4',4);h=Home()
    for name,w,hh in (('wide',1920,1080),('tall',1080,1920),('square',1080,1080),('uhd',3840,2160)):
        p=new(w,hh,30);p['media']['m']=probe(root/'c.mp4',30);p['clips']=[clip(p,'m','V1',0)]
        p=edit(p,[dict(action='layer',mode='add',kind='Text',at=0,length=120,properties=dict(text='Crisp type',size=70,width=900))]);path=root/f'{name}.hoshiproject';save(path,p);h.open(path);e=h.live.editor;e.resize(1366,768);e.show();spin(.4);s=e.program
        # Paused: the drawn picture has exactly the pixels of the screen.
        e.seek(20);wait(lambda:not e.play.future and not e.play.pending and s.frame and s.frame.width()==min(w,s.need()))
        r=s.shown();assert abs(r.width()/r.height()-w/hh)<.01 and s.frame.height()==round(r.height()*s.devicePixelRatioF()),(name,r,s.frame.size())
        got=grab(s)[int(r.y()):int(r.bottom()),int(r.x()):int(r.right())];want=np.asarray(Render().picture(p,20,s.need()).convert('RGB')).astype(int);keep=slice(12,-12);d=np.abs(got[keep,keep]-want[keep,keep]).mean();assert d<1.5,(name,'picture was scaled again',d)
        # Zoom: 100 % is one project pixel per screen pixel, and the point under the mouse stays.
        s.set_zoom(100);wait(lambda:s.frame.width()==w);assert round(s.shown().width()*s.devicePixelRatioF())==w and e.play.last_size==(w,hh)
        at=QPointF(s.width()*.3,s.height()*.4);q=s.shown();u=(at.x()-q.x())/q.width();s.set_zoom(200,at);q=s.shown();assert abs((at.x()-q.x())/q.width()-u)<.02;before=q.x();s.pan+=QPointF(60,0);assert s.shown().x()>before
        s.set_zoom(0);wait(lambda:not e.play.future and s.frame.width()==min(w,s.need()));print(name,'paused at',e.play.last_size,'zoom',s.percent())
        # Playback resolution. Full never shrinks. Fixed steps are exact.
        for i,(label,n) in enumerate((('Full',w),('Half',round(w/2)),('Quarter',round(w/4)),('Eighth',round(w/8))),1):
            if name=='uhd' and i==1:continue
            e.quality.setCurrentIndex(i);e.seek(0);e.toggle();wait(lambda:e.play.drawn>=4);assert e.play.last_size[0]==n,(label,e.play.last_size);e.stop();e.seek(5)
            wait(lambda:not e.play.future and not e.play.pending and e.play.last_size[0]==min(w,s.need()))
        e.quality.setCurrentIndex(0)
        if shots:s.guides=True;s.information();e.seek(20);spin(.4);e.grab().save(str(shots/f'monitor_{name}.png'));s.guides=False;s.stats=False
        e.dirty=False;e.close();spin(.05)
    # Auto goes down only while pictures take too long, and comes back.
    pl=e.play;pl.level=0;pl.samples=0
    for _ in range(12):pl.learn(60,33)
    assert pl.level==1 and pl.adaptive(1000)==750
    for _ in range(80):pl.learn(5,33)
    assert pl.level==0
    # The row folds instead of forcing a width, and folded controls stay in its menu.
    h.open(path);e=h.live.editor;row=e.quality.parentWidget();row.resize(1200,28);row.arrange();assert not row.folded and row.more.isHidden()
    row.resize(230,28);row.arrange();names=[i[2] for i in row.folded];assert 'Zoom' in names and not row.more.isHidden() and not e.pplay.isHidden();e.dirty=False;e.close();h.close();print('PASS monitor')
if __name__=='__main__':
    shots=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if shots:shots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),shots)
