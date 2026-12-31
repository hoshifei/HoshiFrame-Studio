"""The Creative Asset Library. Parts: engine, ui (a folder argument keeps screenshots)."""
import io,json,os,sys,tempfile,time,zipfile
from pathlib import Path
part=sys.argv[1] if len(sys.argv)>1 else 'engine'
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');home=tempfile.mkdtemp();os.environ['LOCALAPPDATA']=home
import faulthandler;faulthandler.dump_traceback_later(100,exit=True)
from PIL import Image
from PySide6.QtWidgets import QApplication
def refused(fn,word):
    try:fn()
    except ValueError as exc:t=getattr(exc,'text',None) or str(exc);assert word.lower() in t.lower(),(word,t);return
    raise AssertionError('accepted: '+word)
def engine():
    app=QApplication([])
    from engine import library as L,batch
    from engine.project import new,edit,validate
    root=Path(home);op=lambda p,**k:batch.run(p,[dict(action='asset',**k)])
    # Everything that comes with the application works, and names are unique.
    rows=L.built();names=[a['name'] for a in rows];assert len(rows)>90 and len(set(names))==len(names) and {a['category'] for a in rows}>={c for c in L.CATEGORIES if c!='Other'}
    for a in rows:p,_=L.tried(a);validate(p)
    # A reusable infographic: saved in one project, used in another with other values.
    png=root/'logo.png';Image.new('RGB',(64,64),'#ff0000').save(png)
    p,_=batch.run(new(1280,720,30),[dict(action='layer',mode='add',kind='2D Graphic',at=30,length=90,properties=dict(name='Sales',scene='heading = "Sales"\ngoal = 80\ncolor1 = "#4fe3ff"\ntext(heading, size=80, position=(cx, 200))\nrect((goal * 10, 60), fill=color1)\n'))]);i=p['layers'][0]['id'];p=batch.run(p,[dict(action='layer',mode='scene',id=i,do='asset',object='logo',value=str(png)),dict(action='layer',mode='scene',id=i,do='append',source='picture("logo", size=(100, 100))')])[0]
    a,how=L.keep(L.from_layers(p,[i],'Sales chart',about='Two values',tags=['sales']));assert how is None and a['category']=='2D graphics' and 'revisions' not in a['data']['layers'][0];assert {o['name'] for o in L.options(a)}=={'heading','goal','color1'}
    png.unlink();q,r=op(new(1920,1080,60),name='sales chart',at=100,values=dict(heading='Büro "A"',goal=55));v=q['layers'][0];assert v['at']==100 and v['length']==180 and 'heading = \'Büro "A"\'' in v['scene'] and 'goal = 55' in v['scene'];f=v['assets']['logo']['path'];assert Path(f).is_file() and str(L.folder()) in f;validate(q)
    refused(lambda:op(new(),name='Sales chart',at=0,values=dict(gaol=3)),'goal');refused(lambda:op(new(),name='Sales chart',at=0,values=dict(goal='x')),'value like');refused(lambda:op(new(),name='Sales chrt',at=0),'Sales chart')
    # The same content is found again, another version replaces the old one and keeps its star.
    assert L.keep(L.from_layers(p,[i],'Another name',about='')if (png.parent.mkdir(exist_ok=True),Image.new('RGB',(64,64),'#ff0000').save(png)) else None)[1]=='duplicate';L.star(a['id']);p2=batch.run(p,[dict(action='layer',mode='scene',id=i,do='patch',text='goal = 80',replace='goal = 90')])[0];b,_=L.keep(L.from_layers(p2,[i],'Sales chart'),replace=a['id']);assert b['version']==2 and L.get(a['id'],True) is None and L.search(which='favorites')==[b] and Path(f).is_file()
    # Search
    assert b in L.search('sales') and not L.search('sales nothing') and all(x['category']=='Lighting' for x in L.search(category='Lighting')) and L.search('sunset');L.used(b['id']);assert L.search(which='recent')==[b]
    # Package: out, in on another computer, damaged and hostile ones are refused.
    k=L.export(b['id'],root/'sales');assert k.suffix=='.hoshiasset' and set(zipfile.ZipFile(k).namelist())>={'manifest.json','thumb.png'};assert b'Users' not in zipfile.ZipFile(k).read('manifest.json');L.remove(b['id']);assert not L.search('sales');c,how,lost=L.load(k);assert c['id']==b['id'] and how is None and not lost;assert L.load(k)[1]=='duplicate'
    def pack(change=None,extra=(),name='bad'):
        old=zipfile.ZipFile(k);m=json.loads(old.read('manifest.json'));m=change(m) or m if change else m;out=root/(name+'.hoshiasset')
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('manifest.json',json.dumps(m))
            for n in old.namelist():
                if n.startswith('files/') and n not in dict(extra):z.writestr(n,old.read(n))
            for n,d in extra:z.writestr(n,d)
        return out
    def scene(text):
        def f(m):m['data']['layers'][0]['scene']=text
        return f
    file=next(n for n in zipfile.ZipFile(k).namelist() if n.startswith('files/'));link=zipfile.ZipInfo('files/'+'a'*32+'.png');link.external_attr=0o120777<<16
    for change,extra,word in ((None,[('../evil.py',b'x')],'belong'),(None,[('files/run.exe',b'x')],'belong'),(None,[('C:/x.png',b'x')],'belong'),(None,[(link,b'/etc/passwd')],'link'),(None,[(file,b'not a picture')],'changed'),(None,[('thumb.png',b'\0'*30_000_000)],'suspicious'),(lambda m:m.update(needs=dict(app='9.0')),(),'9.0'),(lambda m:m.update(level=7),(),'needs'),(lambda m:m.update(name=''),(),'name'),(lambda m:m.update(run='x'),(),'unknown'),(lambda m:m['data']['layers'][0].update(kind='Hologram'),(),'Hologram'),(lambda m:m['data']['layers'][0].update(kind='Image'),(),'layer'),
        (scene('import os\nos.system("x")'),(),'import'),(scene('while True:\n    pass'),(),'loop'),(scene('for i in range(99999999):\n    rect((1, 1))'),(),''),(lambda m:m['data']['layers'][0]['assets']['logo'].update(path='C:/Windows/win.ini'),(),'missing in this package'),(lambda m:m['data']['layers'][0]['assets']['logo'].update(path='asset:'+'b'*32+'.png'),(),'missing'),(lambda m:m.update(data=dict(layers=5)),(),'damaged')):refused(lambda:L.load(pack(change,extra)),word)
    refused(lambda:L.load(root/'nothing.hoshiasset'),'not found');(root/'t.hoshiasset').write_bytes(b'PK\3\4 nonsense');refused(lambda:L.load(root/'t.hoshiasset'),'damaged');assert not (root/'evil.py').exists() and len(L.mine())==1
    # A file changed by hand is left out, not trusted.
    f=next((L.folder()/'items').glob('*.json'));m=json.loads(f.read_text('utf8'));m['data']['layers'][0]['scene']='circle(1)';f.write_text(json.dumps(m),'utf8');L.reread();assert not L.mine()
    # Effects, sound, transitions, materials and scene parts go where they belong. Materials and effects can be saved again.
    from engine.project import new,edit as change
    z=change(new(),[dict(action='layer',mode='add',kind='Adjustment',at=0,length=60)]);z,ids=L.apply(z,L.get('Old tape'),id=z['layers'][0]['id']);assert [x['name'] for x in z['layers'][0]['stack']]==['RGB split','Grain','Vignette'] and ids==[z['layers'][0]['id']]
    p,where=L.stage(L.get('Old tape'));q,_=op(p,name='Old tape',**where);c=next(c for c in q['clips'] if c['id']==where['id']);assert [e['name'] for e in c['effects']]==['RGB split','Grain','Vignette'];x,_=L.keep(L.from_clip(q,c['id'],'effects','Tape'));assert x['category']=='Effects';q,_=op(q,name='Clear voice',**where);assert any(c.get('audio_fx') for c in q['clips'] if c['track'][0]=='A');refused(lambda:op(p,name='Old tape',id='zz'),'ID')
    p,where=L.stage(L.get('Lava'));q,_=op(p,name='Lava',**where,values=dict(heat=5));v=q['layers'][0];assert v['shaders']['Lava']['params']['heat']==5 and 'shader="Lava"' in v['scene'];y,_=L.keep(L.from_object(q,v['id'],'sample','Hot'));assert y['data']['shader']['params']['heat']==5;q,_=op(q,name='Studio light',id=v['id']);assert '# Studio light' in q['layers'][0]['scene'];refused(lambda:op(p,name='Lava',id=v['id']),'object');refused(lambda:op(p,name='Gold',at=0),'3D Scene')
    # Pictures and moving previews show something and differ over time.
    for n in ('Kinetic title','Old tape','Ink wipe','Lava','Slow circle','Aurora'):a=L.get(n);x,y=L.frame(a,.7,160),L.frame(a,1.3,160);assert x.size==(160,90) and x.convert('L').getextrema()[1]>40,n;assert n=='Old tape' or x.tobytes()!=y.tobytes(),n
def ui():
    from PySide6.QtCore import QSettings,Qt,QMimeData,QPointF
    from PySide6.QtGui import QDropEvent
    import studio
    from studio import start,Home,save,new
    app=start();shots=sys.argv[2] if len(sys.argv)>2 else None;root=Path(home)
    def spin(s=.1):
        stop=time.monotonic()+s
        while time.monotonic()<stop:app.processEvents();time.sleep(.004)
    def until(fn,seconds=20,what=''):
        stop=time.monotonic()+seconds
        while not fn():assert time.monotonic()<stop,('timeout',what);app.processEvents();time.sleep(.004)
    studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';save(path,new());h=Home();h.open(path);e=h.live.editor;e.showNormal();e.resize(1600,900);spin(.3);a=e.assets;from engine import library as L
    e.nav_actions['Assets'].trigger();spin(.2);assert a.isVisible() and a.list.count()>90;seen=lambda:[a.list.item(i) for i in range(a.list.count()) if a.list.visualItemRect(a.list.item(i)).intersects(a.list.viewport().rect())];until(lambda:len(seen())>2 and all(i.data(Qt.UserRole+1) for i in seen()),what='pictures')
    pick=lambda n:(a.search.setText(n),a.list.setCurrentRow(next(i for i in range(a.list.count()) if a.list.item(i).text()==n)))
    pick('Infographic');until(lambda:a.shots,what='moving preview');shots and e.grab().save(str(Path(shots)/'assets.png'));a.go.click();until(lambda:e.p.get('layers'),what='added');assert e.p['layers'][0]['kind']=='2D Graphic' and L.search(which='recent')[0]['name']=='Infographic';n=len(e.history);e.undo();assert not e.p.get('layers');e.undo(True)
    # Dragging to a time, saving from the timeline, favorites and views.
    pick('Aurora');t=e.timeline;m=a.list.mimeData([a.list.currentItem()]);x=t.x(60) if hasattr(t,'x') else 400;t.dropEvent(QDropEvent(QPointF(420,60),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));until(lambda:len(e.p['layers'])==2,what='dropped');assert e.p['layers'][1]['kind']=='Shader' and e.p['layers'][1]['at']>0
    e.canvas.selected=e.p['layers'][0]['id'];from engine import library;a.saving(lambda:library.keep(library.from_layers(e.p,[e.canvas.selected],'Mine')));until(lambda:any(x['name']=='Mine' for x in L.mine()) or L.mine()==[] and 'already' in e.toast.text() if hasattr(e.toast,'text') else True,what='saved');spin(.3)
    a.which.setCurrentText('All assets');pick('Gold');a.go.click();spin(.1);e.coding.create('Glowing gem');until(lambda:e.coding.scene,what='scene');e.coding.select('gem');pick('Gold');a.go.click();until(lambda:'metallic=1' in e.coding.layer()['scene'].split('# Changes')[-1],what='material');a.favorite();a.which.setCurrentText('Favorites');assert a.list.count()==1
    from library_ui import Values,Describe
    a.which.setCurrentText('All assets');pick('Lower third');d=Values(a,a.current());assert 'name' in {o['name'] for o in L.options(a.current())} and d.findChildren(object);d.show();spin(.1);shots and d.grab().save(str(Path(shots)/'values.png'));d.rows['name']='Jo';n=len(e.p['layers']);a.use(a.current()['id'],values=d.rows);d.close();until(lambda:len(e.p['layers'])>n,what='with values');assert any('"Jo"' in v.get('scene','') or "'Jo'" in v.get('scene','') for v in e.p['layers']);acts=[x.text() for x in a.menu().actions()];assert 'Import a package…' in acts
    k=L.export(L.get('Aurora')['id'],root/'aurora');e.import_files([str(k)]);spin(.5);pick('Clear voice');spin(.2)
    for w,hh in ((1280,720),(1920,1080)):e.resize(w,hh);spin(.2);shots and e.grab().save(str(Path(shots)/f'assets{w}.png'));assert e.width()==w and a.list.height()>=80
    e.dirty=False;e.close();h.close();spin(.2)
dict(engine=engine,ui=ui)[part]();print('PASS assets',part)
