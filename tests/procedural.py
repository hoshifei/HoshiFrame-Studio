"""Finite-language, timeline, replay and editor checks."""
from engine import procedural as scene,batch,art
from engine.project import new,save,read
from engine.media import Render
from pathlib import Path
import tempfile,time

SOURCE="""1 crystal 0 0 0 .48 42 #69ecff
2.5 torus 0 0 0 .92 21 #bf81ff
4 stars 0 0 0 1.4 9 #f5efff
5.5 sphere .64 .36 0 .15 36 #ffae60
7 burst -.5 .35 0 .86 25 #ff84b8
8.5 burst .5 -.25 0 .95 30 #82ffed"""

def layer(kind,**kwargs):
    return dict(action='layer',mode='add',kind=kind,at=0,length=240,properties=kwargs)

def example():
    from engine.mockup import default
    sky=layer('Gradient',color='#080b20',accent='#251447')
    orbit=layer('Procedural 3D',scene=SOURCE,width=980,height=540,y=344,tilt=24,glow=32,glow_size=12)
    code=layer('Code',y=792,width=906,height=294,code=default(title='orbit.hoshi',language='Plain text',size=32,typing=dict(sound=32,speed=29)))
    return [sky,layer('Text',text='O R B I T    /    0 1',y=56,height=46,width=650,size=36,color='#cdbeff'),
            orbit|{'as':'orbit'},code|{'as':'code'},
            dict(action='layer',mode='sync',id='$code',source='scene',scene='$orbit'),
            dict(action='layer',mode='key',id='$orbit',property='yaw',frame=0,value=-38),
            dict(action='layer',mode='key',id='$orbit',property='yaw',frame=239,value=55)]

def test(folder):
    from studio import start
    app=start()
    from procedural_ui import SceneDialog
    for bad in ['while True: pass','open(file)','fetch(url)','0 texture 0 0 0 1 0 #ffffff','0 cube nan 0 0 1 0 #ffffff',
                ('0 torus 0 0 0 1 0 #ffffff\\n'*4),('0 stars 0 0 0 1 0 #ffffff\\n'*9)]:
        try:scene.parse(bad)
        except ValueError:continue
        raise AssertionError(bad)
    for kind in scene.SHAPES:
        d=art.at(art.make('Procedural 3D',0,24,scene=f'0 {kind} 0 0 0 .7 35 #ffaaee'),7,24)
        assert scene.picture(d,128,128).getbbox(),kind
    p,_=batch.run(new(1080,1920,24),example())
    path=folder/'test.hoshiproject';save(path,p);q=read(path)
    assert q['layers'][-1]['code']['script'][-1]['until']==8.5
    dlg=SceneDialog(None,q['layers'][2],q)
    dlg.slider.setValue(120);assert dlg.refresh()
    dlg.source.setPlainText('while True');assert not dlg.refresh()
    dlg.source.setPlainText(SOURCE);dlg.advance();dlg.reset();assert dlg.refresh();dlg.close()
    r=Render();t=time.perf_counter()
    frames=[r.picture(project,n,360).convert('RGB') for project,n in ((p,215),(p,42),(q,215))]
    assert frames[0].tobytes()==frames[-1].tobytes()!=frames[1].tobytes()
    frames[0].save(folder/'preview.png')
    print('PASS procedural, three 360px pictures',round(time.perf_counter()-t,3))
if __name__=='__main__':
    import sys
    with tempfile.TemporaryDirectory() as folder:test(Path(sys.argv[1]) if len(sys.argv)>1 else Path(folder))
