"""Media library: missing files, duplicates and sorting. Engine functions and the real panel."""
import os,sys,tempfile,time,shutil
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(50,exit=True)
from PIL import Image
from PySide6.QtCore import QSettings
import studio,services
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
def main(root):
    old=root/'old';new_=root/'moved'/'deep';old.mkdir();new_.mkdir(parents=True);film(old/'a.mp4',2);film(old/'b.mp4',3);shutil.copy(old/'a.mp4',old/'copy.mp4');Image.new('RGB',(64,36),'red').save(old/'i.png')
    p=new();p['media']={k:probe(old/f,30) for k,f in (('a','a.mp4'),('b','b.mp4'),('c','copy.mp4'),('i','i.png'))};p['media']['a']['bin']='Day 1'
    p=edit(p,[dict(action='append',media=k,track='V1',at=i*100) for i,k in enumerate('abc')])
    assert services.duplicates(p)==[['a','c']]
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'p.hoshiproject',p);h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.resize(1400,800);e.show();spin(.3);b=e.media_browser
    seen=lambda:{b.list.item(i).data(256) for i in range(b.list.count()) if not b.list.item(i).isHidden()}
    b.category('Duplicates');assert spin(5,lambda:seen()=={'a','c'}),seen();before=e.p;b.merge();assert spin(5,lambda:'c' not in e.p['media']) and {c['media'] for c in e.p['clips']}=={'a','b'} and (old/'copy.mp4').is_file();e.undo();assert set(e.p['media'])==set('abci')
    # Files move. One is replaced by a shorter one with the same name, which must not match.
    e.save();e.close();h.close();spin(.5)
    shutil.move(old/'a.mp4',new_/'a.mp4');os.unlink(old/'b.mp4');film(new_/'b.mp4',1)
    h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.show();spin(.3);b=e.media_browser;b.category('Missing');assert seen()=={'a','b'},seen();b.search_in(str(root/'moved'));assert spin(8,lambda:e.p['media']['a']['path']==str(new_/'a.mp4')),e.p['media']['a'];assert not Path(e.p['media']['b']['path']).is_file() and e.p['media']['a']['bin']=='Day 1' and seen()=={'b'},seen()
    b.category('All media')
    for name in ('Type','Newest file','Resolution','Duration'):b.order.setCurrentText(name);b.fill(force=True);assert b.list.count()==4
    e.save();e.close();h.close();print('PASS missing files, duplicates and sorting')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
