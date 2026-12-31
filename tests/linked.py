"""Linked renders: transparency on both renderers, versions, refresh, missing frames, markers. 'blender' makes a real render with factory settings in a separate process."""
import os,sys,tempfile,time,json,glob,subprocess
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','windows' if 'gpu' in sys.argv else 'offscreen')
os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(110 if 'blender' in sys.argv else 55,exit=True)
import numpy as np
from PIL import Image,ImageDraw
from PySide6.QtCore import QSettings
import studio,services
from studio import start,Home,save,new
from engine import linked
from engine.media import Render,probe
from engine.project import edit
from tests.desk import film
def spin(s=.1,until=None):
    stop=time.monotonic()+s
    while time.monotonic()<stop:
        app.processEvents();time.sleep(.002)
        if until and until():return True
def shots(folder,n,color=(255,0,0),skip=()):
    folder.mkdir(exist_ok=True)
    for i in range(1,n+1):
        if i in skip:continue
        im=Image.new('RGBA',(320,180),(0,0,0,0));d=ImageDraw.Draw(im);d.rectangle((i*4,40,i*4+80,140),fill=(*color,255));d.rectangle((240,40,300,140),fill=(0,0,255,128));im.save(folder/f'shot_{i:04}.png')
def picture(p,f,card=False):
    r=Render();r.gpu=card;im=np.asarray(r.picture(p,f).convert('RGB'),float);used=r.compositor;r.close();return im,used
def base(root):
    Image.new('RGB',(320,180),(0,200,0)).save(root/'back.png');p=new(320,180,30);p['media']['b']=probe(root/'back.png',30);return p
def engine(root):
    p=base(root);shots(root/'render',24,skip=(5,6));(root/'render'/'hoshi-link.json').write_text(json.dumps(dict(format='hoshi-link',version=1,fps=24,start=1,source='C:/x/scene.blend',markers=[dict(frame=13,name='Hit'),dict(frame=99,name='late'),dict(frame='x')])))
    m=linked.take(root/'render'/'shot_0003.png',30,root/'Linked');v=m['linked'];assert m['frames']==30 and m['alpha'] and v['version']==1 and v['missing']==[5,6] and v['markers']==[15] and v['source']=='C:/x/scene.blend',m
    p['media']['l']=m;p=edit(p,[dict(action='append',media='b',track='V1',at=0),dict(action='trim',id=None,left=0,right=0)][:1]);p=edit(p,[dict(action='append',media='l',track='V2',at=0)])
    im,_=picture(p,15);at=lambda x,y:im[y,x];n=13*4+40;assert np.abs(at(n,90)-(255,0,0)).max()<4 and np.abs(at(5,5)-(0,200,0)).max()<4 and np.abs(at(270,90)-(0,100,128)).max()<5,(at(n,90),at(5,5),at(270,90))
    # Entries from earlier versions have no transparency key and stay opaque.
    q=dict(p,media=dict(p['media'],l={k:v for k,v in m.items() if k!='alpha'}));old,_=picture(q,15);assert np.abs(old[5,5]-(0,0,0)).max()<4
    assert linked.state(m)=='current';time.sleep(.02);shots(root/'render',24,(255,255,0));assert linked.state(m)=='changed'
    for bad,why in (('nothing.png','not there'),('back.png','number')):
        try:linked.find(root/bad);raise SystemExit('accepted '+bad)
        except ValueError as exc:assert why in str(exc),exc
    from engine.proxy import make
    import threading
    try:make(m['path'],30,1280,'h264_mf',root/'px',threading.Event(),lambda n:None);raise SystemExit('proxy lost transparency')
    except ValueError as exc:assert 'transparen' in str(exc)
    film(root/'clip.mp4',1);v=linked.take(root/'clip.mp4',30,root/'Linked');assert v['linked']['base']=='clip' and Path(v['path']).name=='clip v001.mp4' and 'alpha' not in v
    # A file whose name or data tries to do something else is refused or ignored.
    (root/'render'/'hoshi-link.json').write_text('{"format":"other"}')
    try:linked.notes(root/'render');raise SystemExit('accepted')
    except ValueError:pass
    (root/'render'/'hoshi-link.json').unlink();print('PASS transparent sequence, frame rate, gaps, markers and refusal')
def editor(root):
    p=base(root);folder=root/'r2';shots(folder,60);studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'p.hoshiproject',p);h=Home();h.open(root/'p.hoshiproject');e=h.live.editor;e.resize(1400,800);e.show();spin(.3);b=e.media_browser
    done=[];services.start_link(e,str(folder/'shot_0001.png'),30,done=done.append);assert spin(20,lambda:done),'no link';assert done[0].state=='finished',done[0].error;k=done[0].result['media'];assert e.p['media'][k]['bin']=='Linked' and e.p['media'][k]['frames']==60
    e.place([k],'V2',0);c=next(c for c in e.p['clips'] if c['media']==k);first=e.p['media'][k]['path']
    # The render becomes shorter: the clip follows, the look of the clip stays, the old copy stays.
    e.apply([dict(action='set',id=c['id'],key='opacity',value=70)]);[f.unlink() for f in sorted(folder.glob('*.png'))[40:]];shots(folder,40,(255,0,255));b.check_links();assert spin(5,lambda:'newer render' in e.toast.text()),e.toast.text()
    before=e.p;b.take(key=k);assert spin(20,lambda:e.p['media'][k]['linked']['version']==2);c=next(c for c in e.p['clips'] if c['media']==k);assert c['length']==40 and c['opacity']==70 and Path(first).is_file(),(c['length'],c['opacity'],first,[f.name for f in Path(first).parent.iterdir()],e.p['media'][k]);e.undo();assert e.p['media'][k]['linked']['version']==1 and next(c for c in e.p['clips'] if c['media']==k)['length']==60;e.undo(True)
    services.use_version(e,k,1);assert e.p['media'][k]['path']==first and [n for n,_ in linked.versions(e.p['media'][k])]==[1,2];b.menu(b.list.pos()) if False else None
    e.save();e.close();h.close();print('PASS linking, change notice, refresh, undo and versions in the editor')
SCENE='''
import bpy,math,sys
s=bpy.context.scene;out=sys.argv[-1]
s.render.resolution_x,s.render.resolution_y=640,360;s.render.resolution_percentage=100;s.render.film_transparent=True;s.frame_start,s.frame_end=1,12;s.render.fps=24
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.filepath=out+'/cube_'
for n in ('BLENDER_WORKBENCH',):s.render.engine=n
o=bpy.data.objects['Cube'];o.rotation_euler=(0,0,0);o.keyframe_insert('rotation_euler',frame=1);o.rotation_euler=(0,0,1.5);o.keyframe_insert('rotation_euler',frame=12);s.timeline_markers.new('Turn',frame=7)
exec(compile(open(sys.argv[-2],encoding='utf8').read(),'link','exec'))
bpy.ops.render.render(animation=True)
'''
def blender(root):
    exe=sorted(glob.glob('C:/Program Files/Blender Foundation/*/blender.exe'))
    if not exe:print('SKIP Blender is not installed');return
    out=root/'blend';out.mkdir();(root/'scene.py').write_text(SCENE);t=time.time()
    r=subprocess.run([exe[-1],'-b','--factory-startup','--python-exit-code','3','--python',str(root/'scene.py'),'--',str(Path('integrations/blender_link.py').resolve()),str(out)],capture_output=True,text=True,timeout=90,creationflags=0x4000)
    assert r.returncode==0,(r.stdout[-600:],r.stderr[-600:]);made=sorted(f.name for f in out.iterdir());assert len(made)==13,made
    m=linked.take(out,30,root/'Linked');v=m['linked'];assert m['alpha'] and v['fps']==24 and m['frames']==15 and v['markers']==[8],m
    p=base(root);p['w'],p['h']=640,360;p['media']['l']=m;p=edit(p,[dict(action='append',media='b',track='V1',at=0),dict(action='append',media='l',track='V2',at=0)]);im,_=picture(p,5);assert np.abs(im[5,5]-(0,200,0)).max()<4 and np.abs(im[180,320]-(0,200,0)).max()>40
    keep=os.environ.get('SHOTS');keep and Image.fromarray(im.astype('uint8')).save(keep+'/blender.png');print('PASS a real Blender render with transparency and markers',round(time.time()-t,1),'s')
def gpu(root):
    from engine import gpu as G
    G.state['ready'] or G.prepare();assert G.state['ready'],G.state;shots(root/'render',12);m=linked.take(root/'render',30,root/'Linked');p=base(root);p['media']['l']=m;p=edit(p,[dict(action='append',media='b',track='V1',at=0),dict(action='append',media='l',track='V2',at=0)]);c=p['clips'][-1]
    for ops in ([dict(action='set',id=c['id'],key='blur',value=3)],[dict(action='set',id=c['id'],key='rotation',value=20)]):
        q=edit(p,ops);a,_=picture(q,6);b,used=picture(q,6,True);assert used!='CPU' and np.abs(a-b).mean()<1.6,(used,np.abs(a-b).mean())
    print('PASS transparent video on the graphics card')
if __name__=='__main__':
    app=start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        root=Path(d).resolve();what=[f for n,f in (('engine',engine),('editor',editor),('blender',blender),('gpu',gpu)) if n in sys.argv] or [engine,editor]
        for f in what:(root/f.__name__).mkdir();f(root/f.__name__)
