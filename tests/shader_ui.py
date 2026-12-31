"""The Shader Studio through its real widgets. A folder argument keeps screenshots."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');home=tempfile.mkdtemp();os.environ['LOCALAPPDATA']=home
from PySide6.QtCore import QSettings,Qt
from PySide6.QtTest import QTest
import studio
from studio import start,Home,save,new
from engine.project import clip
from engine import shaders,worker
from engine.shader_library import EXAMPLES,sample
import faulthandler;faulthandler.dump_traceback_later(80,exit=True)
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.004)
def until(fn,seconds=15,what=''):
    stop=time.monotonic()+seconds
    while not fn():
        assert time.monotonic()<stop,('timeout',what);app.processEvents();time.sleep(.004)
def main(root,shots):
    studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';p=new(1280,720)
    for i in range(2):sample(i).convert('RGB').save(root/f'{i}.png');p['media'][f'm{i}']=dict(path=str(root/f'{i}.png'),kind='image',frames=300,audio=False)
    p['clips']=[clip(p,'m0','V1',0)|{'length':60},clip(p,'m1','V1',60)|{'length':60}];save(path,p);h=Home();h.open(path);e=h.live.editor;e.show();spin();e.resize(1600,900);spin(.3)
    grab=lambda n:shots and (spin(.2),e.grab().save(str(Path(shots)/f'{n}.png')));s=e.shaders;e.switch_page('Creative Coding');e.coding_hub.mode('shader');spin(.3)
    assert s.text.isVisible() and s.view.isVisible() and s.form_box.isVisible() and not e.coding.text.isVisible();until(lambda:s.good and s.view.image,what='first picture');assert not s.adders['clip'].isHidden() and s.adders['transition'].isHidden();grab('shader_background')
    # Errors: the language at once, the driver from the other process. Nothing reaches the project.
    n=len(e.history);s.create(EXAMPLES['Liquid glass']);until(lambda:s.good,what='glass');s.text.replace(EXAMPLES['Liquid glass'].replace('float d = shape(p);','float d = shap(p);'));until(lambda:s.good is False,what='driver error');line=next(i for i,l in enumerate(s.text.toPlainText().split('\n'),1) if 'shap(p)' in l);assert s.text.error==line and 'shap' in s.console.item(0).text(),(s.text.error,line,s.console.item(0).text());grab('shader_error')
    s.text.moveCursor(s.text.textCursor().MoveOperation.End);QTest.keyClicks(s.text,'while');until(lambda:'while' in s.console.item(0).text(),what='language error');assert len(e.history)==n
    # Add to a clip, change a parameter, animate it, change the text: each is one undo step.
    s.create(EXAMPLES['Liquid glass']);until(lambda:s.good);e.select(e.p['clips'][0]['id']);s.use('clip');until(lambda:s.place,what='added');c=lambda:e.p['clips'][0];assert c()['effects'][0]['code']==EXAMPLES['Liquid glass'] and len(e.history)==n+1 and s.uses.count()==2,(len(e.history),n)
    s.rows['bend'][0].box.setValue(1.);assert c()['effects'][0]['params']['bend']==1 and len(e.history)==n+2;e.seek(10);s.key('bend');e.seek(50);s.rows['bend'][0].box.setValue(.2);assert c()['effects'][0]['pkeys']=={'bend':{'10':1.,'50':.2}},c()['effects'][0];spin(.3);grab('shader_effect')
    s.text.replace(s.text.toPlainText().replace('Rim light','Edge light'));until(lambda:s.good);assert 'Edge light' not in c()['effects'][0]['code'];s.run();until(lambda:'Edge light' in c()['effects'][0]['code'],what='run');assert c()['effects'][0]['pkeys'] and c()['effects'][0]['params']['bend']==1 and not s.dirty()
    e.undo();spin();assert s.text.toPlainText()==EXAMPLES['Liquid glass'];e.undo(True);spin();assert 'Edge light' in s.text.toPlainText()
    # The inspector shows the same controls and leads here.
    e.switch_page('Editing');e.select(e.p['clips'][0]['id']);e.inspect.show_page('FX');e.fx.reload(0);assert set(e.fx.params)==set(shaders.read(s.text.toPlainText()).params) and not e.fx.code_btn.isHidden();e.fx.params['size'][0].box.setValue(.5);assert c()['effects'][0]['params']['size']==.5;grab('shader_inspector');e.fx.open_code();spin(.2);assert e.page=='Creative Coding' and s.place['where']=='effect'
    # A transition, a layer and an adjustment layer.
    s.create(EXAMPLES['Glass melt']);until(lambda:s.good);e.select(e.p['clips'][1]['id']);s.use('transition');until(lambda:s.place and s.place['where']=='transition',what='transition');e.seek(60);s.rows['strength'][0].box.setValue(1.);assert e.p['clips'][1]['transition']['params']=={'strength':1};spin(.4);grab('shader_transition')
    s.create(EXAMPLES['Soft light mask']);until(lambda:s.good);s.use('layer');until(lambda:s.place and s.place['where']=='layer',what='layer');s.create(EXAMPLES['Duotone print']);until(lambda:s.good);s.use('all');until(lambda:s.place and s.place['where']=='adjustment',what='adjustment');assert len(shaders.places(e.p))==4 and s.uses.count()==5
    # A text that this computer has not tried, as in a project from elsewhere: the monitor draws it as soon as it may.
    from engine.project import edit;fresh=EXAMPLES['Duotone print'].replace('Ink\n','Ink two\n').replace('Ink\r\n','Ink two\r\n').replace('name: Duotone','name: Fresh duotone');assert shaders.state(fresh) is None;e.commit(edit(e.p,[dict(action='effects',id=e.p['clips'][1]['id'],items=[dict(name='Custom shader',amount=100,enabled=True,code=fresh,params={})])]));e.seek(100);look=lambda:e.program.grab().toImage();until(lambda:shaders.state(fresh),what='background trial');spin(1.2);with_=look();op=dict(e.p['clips'][1]['effects'][0],enabled=False);e.commit(edit(e.p,[dict(action='effects',id=e.p['clips'][1]['id'],items=[op])]));spin(.8);assert look()!=with_,'the monitor still shows the old picture';e.undo();spin(.1);e.undo();spin(.1)
    # The moving view, sizes, and a draft that survives closing.
    s.play_.click();t=s.t;until(lambda:abs(s.t-t)>.1,what='moving view');s.stop();s.create('// name: Later\n'+shaders.strip(EXAMPLES['Aurora']));until(lambda:s.good)
    for w,hh in ((1280,720),(1366,768)):e.resize(w,hh);spin(.3);assert e.width()==w and s.text.height()>70 and s.view.width()>200,(w,s.text.size(),s.view.size());grab(f'shader{w}')
    e.save();e.close();spin(.2);h.open(path);e=h.live.editor;e.show();spin(.4);assert 'Later' in e.shaders.text.toPlainText() and len(shaders.places(e.p))==4;e.dirty=False;e.close();h.close()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d),sys.argv[1] if len(sys.argv)>1 else None)
worker.close();print('PASS shader_ui');sys.stdout.flush();os._exit(0)
