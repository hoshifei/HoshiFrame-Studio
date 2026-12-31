"""Imported fonts and scrubbing. Nothing is played: the output of the test is a list."""
import os,tempfile,time,shutil,sys
from pathlib import Path
home=tempfile.mkdtemp(prefix='hoshi-fonts-');os.environ['LOCALAPPDATA']=os.environ['HOSHI_LOCAL']=home;os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import numpy as np
from tests.desk import Agent,Answer,drive,song,Home,QSettings,new,save,app
from PySide6.QtTest import QTest
from PySide6.QtCore import QTimer,Qt
import studio
from engine import fonts,motion,scene_shapes
from engine.media import Render,probe
from engine.project import edit
def main(root):
    source=root/'Pretty.ttf';shutil.copy('C:/Windows/Fonts/comicbd.ttf',source);(root/'bad.ttf').write_bytes(b'no font at all');song(root/'Song.wav',4)
    name=fonts.add(source);assert name.endswith(fonts.MARK) and fonts.add(source)==name and len(list(fonts.folder().iterdir()))==1;source.unlink();print('added',name)
    try:fonts.add(root/'bad.ttf');raise SystemExit('bad font accepted')
    except ValueError as exc:assert 'damaged' in str(exc)
    p=new(1280,720,30);draw=lambda font:np.asarray(Render().picture(edit(p,[dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text='Hoshi',font=font))]),10,640).convert('RGB'),'f')
    a,b,c=draw(name),draw('Segoe UI Bold'),draw('Lost'+fonts.MARK);assert abs(a-b).mean()>.3 and abs(b-c).mean()<.01,'a missing font falls back'
    one,two=[scene_shapes.letters('Hoshi',n,0.,'center') for n in (name,'Segoe UI Black')];assert len(one)>4 and any(len(x)!=len(y) for x,y in zip(one,two));from engine.review import check
    q=edit(p,[dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text='Hoshi',font='Lost'+fonts.MARK))]);assert any(f['code']=='missing_font' for f in check(q)['findings'])
    motion.FONTS.pop(name);fonts.find();assert name in motion.FONTS;print('PASS fonts are checked, copied, drawn in 2D and 3D, found again and reported when missing')
    os.environ['HOSHI_TEST']='1';studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));path=root/'Demo.hoshiproject';save(path,new(1280,720,30));h=Home();h.open(path);live=h.live;live.enable('Edit');live.grant('Full Editing Access') if live.level!='Full Editing Access' else None;e=live.editor
    other=root/'Second.ttf';shutil.copy('C:/Windows/Fonts/georgiai.ttf',other);t=QTimer();answer=Answer();t.timeout.connect(lambda:answer.look(live));t.start(30);a=Agent(live.project)
    def agent():
        a.call('project_context');r=a.call('import_media',paths=[str(other),str(root/'Song.wav'),str(root/'bad.ttf')],place=True);assert len(r['fonts'])==1 and r['count']==1 and r['failed'][0]['name']=='bad.ttf',r
        a.refuse('font','batch_operations',operations=[dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text='x',font='Wingdings'))]);a.call('batch_operations',operations=[dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text='x',font=r['fonts'][0]))]);return r['fonts'][0]
    new_name=drive(agent);assert not answer.asked;from fields import Font
    assert Font.lists and all(w.findText(new_name)>=0 for w in Font.lists);print('PASS an agent adds a font without a question')
    from playback import Scrub
    class Out:
        got=[];shut=0
        def write(self,x):Out.got.append(x);time.sleep(.03)
        def stop(self):pass
        def close(self):Out.shut+=1
    s=Scrub(Out)
    for f in range(0,60,2):s.at(e.p,f);time.sleep(.004)
    time.sleep(.3);assert 2<=len(Out.got)<28 and all(x.dtype==np.float32 and abs(x[0]).max()==0 and abs(x[-1]).max()==0 for x in Out.got) and max(abs(x).max() for x in Out.got)>.05;stop=time.monotonic()+3
    while not Out.shut and time.monotonic()<stop:time.sleep(.02)
    assert Out.shut==1 and s.thread is None;n=len(Out.got);s.at(e.p,40);time.sleep(.2);assert len(Out.got)==n+1;s.close();s.at(e.p,10);time.sleep(.1);assert len(Out.got)==n+1
    calls=[];e.scrubber.at=lambda p,f:calls.append(f);del os.environ['HOSHI_TEST'];e.seek(5);e.scrub(6);assert calls==[6];studio.SET.setValue('scrub018',0);e.scrub(9);assert calls==[6] and e.f==9;os.environ['HOSHI_TEST']='1'
    e.dirty=False;a.close();e.close();h.close();t.stop();print('PASS scrubbing plays only the newest place and closes its output')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
    shutil.rmtree(home,ignore_errors=True)
