"""Changes to many clips at once: effects, transitions, attributes, presets and values, as one undo step. Engine and real editor."""
import os,sys,tempfile,time,json
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(50,exit=True)
from PySide6.QtCore import QSettings,QPointF,QMimeData,Qt
from PySide6.QtGui import QDropEvent
import studio
from studio import start,Home,save,new
from engine.project import edit,validate
from engine import batch,bulk
from timeline import EFFECT_MIME
from tests.desk import film
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.002)
def main(root):
    film(root/'c.mp4',4);from engine.media import probe
    from PIL import Image
    Image.new('RGB',(640,360),'#aa5522').save(root/'i.png');p=new()
    p['media']['v']=probe(root/'c.mp4',p['fps']);n=p['media']['v']['frames'];assert n>=100,n
    ops=[dict(action='insert',media='v',at=i*40,length=40,start=30,targets=['V1','A1']) for i in range(4)];p=edit(p,ops);V=lambda p:sorted((c for c in p['clips'] if c['track']=='V1'),key=lambda c:c['at']);A=lambda p:sorted((c for c in p['clips'] if c['track']=='A1'),key=lambda c:c['at'])
    ids=[c['id'] for c in V(p)];sounds=[c['id'] for c in A(p)];every=ids+sounds;run=lambda p,ids,**k:batch.run(p,[dict(action='bulk',ids=ids,change=k)])
    # One effect on all pictures. Their linked sound in the selection is no error.
    q,info=run(p,every,do='add',name='Sharpen',amount=30);assert all(c['effects'][0]['amount']==30 for c in V(q)) and not any(c.get('effects') for c in A(q)) and 'skipped' not in info,info
    q,info=run(q,every,do='add',name='Compressor');assert all(len(c['audio_fx'])==1 for c in A(q)),info
    # Transitions go to every cut. The first clip has none, and says so.
    q,info=run(q,ids,do='add',name='Cross Dissolve',frames=10);assert [bool(c.get('transition')) for c in V(q)]==[False,True,True,True] and len(info['skipped'])==1 and 'touches' in info['skipped'][0]['reason'],info
    # A transition that is too long for the clips is explained, not half applied.
    try:run(p,ids,do='add',name='Cross Dissolve',frames=100);raise SystemExit('accepted')
    except ValueError as exc:assert 'skipped' in str(exc),exc
    # Handles are missing on one side only: that cut stays, the others get it.
    t=edit(p,[dict(action='slip',id=ids[1],delta=-30)]);t2,info=run(t,ids,do='add',name='Cross Dissolve',frames=10);assert [bool(c.get('transition')) for c in V(t2)]==[False,False,True,True] and any('handles' in v['reason'] for v in info['skipped']),info
    # With hold the edge frame repeats: before the cut the incoming clip shows its first source frame.
    t3,info=run(t,ids[1:2],do='add',name='Push',frames=10,hold=True,vertical=True,blur=50,ease='out')
    from engine.media import Render
    import numpy as np
    r=Render();r.gpu=False;late=dict(t3,clips=[dict(c,transition=dict(c['transition'],name='Slide',align='end',vertical=False,blur=0)) if c['id']==ids[1] else c for c in t3['clips']])
    a=np.asarray(r.picture(late,38,320),float);b=np.asarray(r.picture(late,39,320),float);one=next(c for c in V(late) if c['id']==ids[1]);assert one['start']==0
    first=np.asarray(r.picture(dict(late,clips=[{k:v for k,v in one.items() if k!='transition'}|{'at':0}]),0,320),float);assert abs(b-first).mean()<6,abs(b-first).mean();assert abs(a-b).mean()>1
    for bad in (dict(blur=101),dict(ease='x'),dict(hold=1)):
        try:edit(t3,[dict(action='transition',id=ids[1],config=dict(name='Push',frames=10)|bad)]);raise SystemExit(f'accepted {bad}')
        except ValueError:pass
    q,_=run(q,ids,do='edit',name='Sharpen',amount=80,enabled=False);assert all((c['effects'][0]['amount'],c['effects'][0]['enabled'])==(80,False) for c in V(q))
    q,_=run(q,ids,do='enable',enabled=True);assert all(c['effects'][0]['enabled'] for c in V(q));q,_=run(q,every,do='remove');assert not any(c.get('effects') or c.get('audio_fx') for c in q['clips'])
    # Values: absolute, relative with limits, and only where they belong.
    q,info=run(p,every,do='set',properties=dict(scale=150));assert all(c['scale']==150 for c in V(q)) and len(info['skipped'])==4,info
    q,_=run(edit(p,[dict(action='set',id=sounds[0],key='gain',value=1580)]),sounds,do='set',properties=dict(gain=20),relative=True);assert [c['gain'] for c in A(q)]==[1585,120,120,120]
    # Pasting takes keyframes with it, counted from the start of the clip.
    k=edit(p,[dict(action='keyframe',id=ids[0],key='scale',at=5,value=100),dict(action='keyframe',id=ids[0],key='scale',at=20,value=170),dict(action='slip',id=ids[2],delta=12)]);q,_=run(k,ids[1:],do='paste',source=ids[0],parts=['transform'])
    for c in V(q)[1:]:assert {int(f)-c['start']:v for f,v in c['keys']['scale'].items()}=={5:100,20:170},c
    q=edit(q,[dict(action='bulk',ids=ids,change=dict(do='reset',parts=['transform']))]);assert not any((c.get('keys') or {}).get('scale') for c in q['clips'])
    q=edit(p,[dict(action='grade',id=ids[0],nodes=[]),dict(action='set',id=ids[0],key='contrast',value=140),dict(action='set',id=ids[0],key='opacity',value=60)]);q,_=run(q,ids,do='paste',source=ids[0],parts=['color']);assert all(c['contrast']==140 for c in V(q)) and [c['opacity'] for c in V(q)]==[60,100,100,100]
    lock=edit(p,[]);lock['locked']=['A1'];_,info=run(lock,every,do='label',color='teal');assert len(info['skipped'])==4 and 'locked' in info['skipped'][0]['reason'];validate(q)
    t=time.perf_counter();big=new();big['media']['v']=p['media']['v'];big=edit(big,[dict(action='append',media='v',at=i*n,track='V1',audio_track='A1') for i in range(150)]);t=time.perf_counter();r,_=run(big,[c['id'] for c in big['clips']],do='add',name='Sharpen');assert sum(bool(c.get('effects')) for c in r['clips'])==150 and time.perf_counter()-t<3,time.perf_counter()-t
    print('PASS effects, transitions, values, pasting and reasons for skipped clips')
    # The real editor.
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';save(path,p);h=Home();h.open(path);e=h.live.editor;e.resize(1600,900);e.show();spin(.3);tl=e.timeline
    def undone(what,before):
        assert e.p!=before,what;e.undo();assert {k:v for k,v in e.p.items() if k!='rev'}=={k:v for k,v in before.items() if k!='rev'},what+': more than one undo step';e.undo(True);assert e.p!=before
    e.select(ids[0],every);before=e.p;m=QMimeData();m.setData(EFFECT_MIME,b'Sharpen');spin(.4);tl.fit();tl.vbar.setValue(0);e.grab();assert ids[2] in tl.rects,(tl.rects,tl.size(),tl.zoom,tl.rows());r=tl.rects[ids[2]];tl.dropEvent(QDropEvent(QPointF(r.center()),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));assert all(len(c.get('effects',[]))==1 for c in V(e.p)),'drop on a group';assert e.selection()==set(every);undone('drop',before)
    # Outside of the selection only the clip below the mouse gets it.
    e.select(ids[0],ids[:2]);r=tl.rects[ids[3]];tl.dropEvent(QDropEvent(QPointF(r.center()),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));assert [len(c['effects']) for c in V(e.p)]==[1,1,1,2]
    # Controls in the effect list and in Properties change the whole group.
    e.select(ids[0],ids);before=e.p;e.fx.kind.setCurrentIndex(0);e.fx.reload(0);e.fx.amount.setValue(22);assert all(c['effects'][0]['amount']==22 for c in V(e.p));undone('amount',before);e.fx.change('toggle');assert not any(c['effects'][0]['enabled'] for c in V(e.p))
    before=e.p;e.inspect.controls['scale'].setValue(125);assert all(c['scale']==125 for c in V(e.p)),[c['scale'] for c in V(e.p)];undone('scale',before)
    assert '4 clips selected' in e.inspect.none.text(),e.inspect.none.text()
    # Browser button: several effects one after another, then a transition.
    e.effects_browser.add('Vignette');assert all(any(i['name']=='Vignette' for i in c['effects']) for c in V(e.p));before=e.p;e.effects_browser.add('Cross Dissolve');assert sum(bool(c.get('transition')) for c in V(e.p))==3;undone('transition',before);assert 'skipped' in e.toast.text() if hasattr(e.toast,'text') else True
    # A cut without spare frames gets a still edge, with a message. The transition controls change every selected cut.
    e.apply([dict(action='transition',id=ids[i],config=None) for i in (1,2,3)]);e.apply([dict(action='slip',id=ids[1],delta=-30)]);e.select(ids[1]);e.bulk(do='add',name='Push',frames=10);t=lambda i:next(c for c in e.p['clips'] if c['id']==ids[i]).get('transition');assert t(1)['hold'] is True and 'stands still' in e.toast.text(),e.toast.text()
    e.fx.kind.setCurrentIndex(2);e.fx.reload();assert e.fx.hold.isChecked() and e.fx.way.isEnabled();e.fx.way.setCurrentIndex(3);e.fx.way.activated.emit(3);assert t(1)['vertical'] and t(1)['reverse'];e.fx.smear.setValue(40);assert t(1)['blur']==40
    e.select(ids[1],ids[1:]);e.bulk(do='add',name='Push',frames=8);e.fx.kind.setCurrentIndex(2);e.fx.reload();e.fx.ease.setCurrentIndex(2);e.fx.ease.activated.emit(2);assert [t(i)['ease'] for i in (1,2,3)]==['in']*3,[t(i) for i in (1,2,3)];e.fx.kind.setCurrentIndex(0);e.apply([dict(action='transition',id=ids[i],config=None) for i in (1,2,3)]);e.apply([dict(action='slip',id=ids[1],delta=30)])
    # Copy, paste, presets.
    e.select(ids[3]);e.copy_look();e.bulk(ids[:3],do='remove');e.select(ids[0],ids[:3]);before=e.p;e.paste_look(parts=['effects']);assert all([i['name'] for i in c['effects']]==[i['name'] for i in V(e.p)[3]['effects']] for c in V(e.p));undone('paste',before)
    e.select(ids[3]);e.save_look('Mine');e.select(ids[0],ids[:2]);e.bulk(do='remove');e.apply_look('Mine');assert all(c['effects'] for c in V(e.p));from bridge.desk import presets;c=type('C',(),{'e':e})();op=presets(c,[dict(action='bulk',ids=ids,change=dict(do='paste',preset='Mine'))])[0];assert batch.run(e.p,[op])[0] is not None and op['change']['look']['effects']
    tl.clip_menu(ids[0],10);e.save();e.close();h.close();print('PASS groups in the editor, one undo step each')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
