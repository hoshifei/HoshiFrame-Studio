"""Collected projects that move to another place, and the first steps. A folder argument keeps screenshots."""
import json,os,shutil,sys,tempfile,threading,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');home=tempfile.mkdtemp();os.environ['LOCALAPPDATA']=home;os.environ['HOSHI_TEST']='1'
import faulthandler;faulthandler.dump_traceback_later(55,exit=True)
from PIL import Image
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox,QLabel
import studio
from studio import start,Home,save,new
from engine import collect as C,fonts,batch
from engine.project import read
from engine.media import probe
from firststeps import Steps,Card
app=start();root=Path(home).resolve();shots=sys.argv[1] if len(sys.argv)>1 else None
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.004)
def until(fn,seconds=15,what=''):
    stop=time.monotonic()+seconds
    while not fn():assert time.monotonic()<stop,('timeout',what);app.processEvents();time.sleep(.004)
def refused(fn,word):
    try:fn()
    except ValueError as exc:assert word in str(exc),exc;return
    raise AssertionError(word)
# A project with two pictures of the same name, a texture, a drawing in another sequence, a shader picture and an imported font.
a,b=root/'a',root/'b';a.mkdir();b.mkdir()
for f,c in ((a/'one.png','red'),(b/'one.png','blue'),(a/'skin.png','green'),(a/'logo.png','white')):Image.new('RGB',(64,64),c).save(f)
(a/'mark.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M0 0H9V9Z"/></svg>');font=fonts.add('C:/Windows/Fonts/georgia.ttf');p=new(640,360,30);p['media']={'m':probe(str(a/'one.png'),30),'n':probe(str(b/'one.png'),30)}
LOGO='uniform sampler2D logo; // Logo\nvec4 shade(vec2 uv) { return picture(logo, uv); }'
p,_=batch.run(p,[dict(action='append',media='m',track='V1',at=0),dict(action='layer',mode='add',kind='3D Scene',at=0,length=60,properties=dict(scene='box((1, 1, 1), name="b")'),**{'as':'s'}),dict(action='layer',mode='scene',id='$s',do='asset',object='skin',value=str(a/'skin.png')),dict(action='layer',mode='add',kind='Shader',at=0,length=60,properties=dict(shader=dict(code=LOGO,params={},files=dict(logo=str(a/'logo.png'))))),dict(action='layer',mode='add',kind='Text',at=0,length=60,properties=dict(text='Hi',font=font))])
g,_=batch.run(new(640,360,30),[dict(action='layer',mode='add',kind='2D Graphic',at=0,length=60,properties=dict(scene='circle(9)'),**{'as':'g'}),dict(action='layer',mode='scene',id='$g',do='asset',object='mark',value=str(a/'mark.svg'))]);n=len(list(C.holders(p)));assert n==4,n
todo=C.plan(p);assert len(todo['files'])==4 and len(todo['fonts'])==1 and not todo['missing'] and todo['size']>0,todo;assert len(list(C.holders(dict(p,sequences={'x':dict(layers=g['layers'])}))))==5
r=C.collect(p,'Trip',root);out=Path(r['path']);assert r['files']==4 and r['fonts']==1 and sorted(f.name for f in (out.parent/'Media').iterdir())==['one 2.png','one.png'];q=read(out);assert all(str(out.parent) in d[k] for d,k,_ in C.holders(q)) and (a/'one.png').is_file();refused(lambda:C.collect(p,'Trip',root),'already')
stop=threading.Event();stop.set();assert C.collect(p,'Stopped',root,stop) is None and not (root/'Stopped').exists()
# The folder moves and the originals are gone.
moved=root/'other computer'/'Trip';moved.parent.mkdir();shutil.move(out.parent,moved);[shutil.rmtree(x) for x in (a,b)];file=next(n for n in fonts.folder().iterdir());file.unlink();fonts.fonts().pop(font)
q,found,letters=C.rehome(read(moved/'Trip.hoshiproject'),moved/'Trip.hoshiproject');assert found==4 and len(letters)==1 and all(Path(d[k]).is_file() for d,k,_ in C.holders(q)),(found,letters);assert {Image.open(m['path']).getpixel((0,0)) for m in q['media'].values()}=={(255,0,0),(0,0,255)}
# A path in the project can never lead out of these folders.
bad=json.loads(json.dumps(q));next(iter(bad['media'].values()))['path']=str(root/'gone'/'Media'/'..'/'..'/'secret.png');(moved.parent/'secret.png').write_bytes(b'x');assert C.rehome(bad,moved/'Trip.hoshiproject')[1]==0
# Through the window: the font is offered, never taken silently.
studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));h=Home();h.showNormal();h.resize(1280,720);spin(.3);assert h.begin.isVisible() and all(c.height()>=110 and all(c.rect().contains(w.geometry()) for w in c.findChildren(QLabel)) for c in h.begin.findChildren(Card)) and not h.bar.isVisible();shots and h.grab().save(str(Path(shots)/'begin.png'))
s=Steps(h);s.show();spin();shots and s.grab().save(str(Path(shots)/'steps.png'));assert s.tabs.count()==4;s.close();assert len(h.begin.findChildren(Card))==3
h.open(moved/'Trip.hoshiproject');e=h.live.editor;e.showNormal();e.resize(1366,768);spin(.3);assert e.dirty and all(Path(m['path']).is_file() for m in e.p['media'].values());ask=next(b for b in e.findChildren(QMessageBox) if b.isVisible());assert fonts.missing(font);ask.button(QMessageBox.Yes).click();spin();assert not fonts.missing(font)
import services
done=[];services.start_collect(e,'Again',str(root),done=done.append);until(lambda:done,what='job');assert done[0].state=='finished' and Path(done[0].result['path']).is_file()
e.dirty=False;e.close();h.refresh();spin();assert not h.begin.isVisible() and h.bar.isVisible();h.close();print('PASS collect')
