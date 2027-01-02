"""Clip volume: numbers, the line on the timeline with a real mouse, and what is heard and exported."""
import os,sys,time,tempfile,math
os.environ.setdefault('HOSHI_TEST','1')
from pathlib import Path
import numpy as np
from tests.recording import *
import tests.recording as T
from engine import volume
from tests.desk import film
from engine.project import LIMITS

def numbers(root):
    for db in (-60,-23.4,-6,0,3.5,24):assert abs(volume.decibels(volume.percent(db))-db)<.02
    assert volume.percent(-61)==0 and volume.percent(0)==100 and 0<=LIMITS['gain'][1]-volume.percent(99)<1 and volume.text(100)=='0.0 dB' and volume.text(0)=='Mute' and volume.text(volume.percent(-6.5))=='-6.5 dB' and volume.shifted(0,9)==0 and volume.shifted(100,99)==volume.percent(24)
    film(root/'a.mp4',3);p=new(320,180,30);p['media']['v']=probe(root/'a.mp4',30);p=edit(p,[dict(action='append',media='v',track='V1',audio_track='A1',at=0)]);c=next(c for c in p['clips'] if c['track']=='A1');base=mix(p,0,R)
    for db in (-60,-12,6,24):
        q=edit(p,volume.change(p,{c['id']},db));assert abs(20*math.log10(np.abs(mix(q,0,R)).max()/np.abs(base).max())-db)<.05
    q=edit(p,[dict(action='keyframe',id=c['id'],key='gain',at=10,value=100),dict(action='keyframe',id=c['id'],key='gain',at=60,value=25)]);r=edit(q,volume.change(q,{c['id']},6));assert np.allclose(mix(r,0,3*R),mix(q,0,3*R)*10**.3,atol=1e-4)
    k=next(v for v in r['clips'] if v['id']==c['id']);assert abs(volume.value(k,35)-62.5*10**.3)<.01;z=edit(r,volume.fixed(r,{c['id']},100));assert np.allclose(mix(z,0,R),base)
    from engine import peaks
    w=peaks.get(str(root/'a.mp4'));assert w.done;top=volume.loudest(p,c,w);assert abs(20*math.log10(top/np.abs(mix(p,0,3*R)).max()))<.3,top
    for bad in (1586,-1):
        try:edit(p,[dict(action='set',id=c['id'],key='gain',value=bad)]);raise SystemExit('accepted')
        except ValueError:pass
    print('PASS decibels, keyframes, limits and measured peaks')

def line(root,shots=None):
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QInputDialog
    r=T.studio_(root,8);e,spin=T.e,T.spin;tl=e.timeline;L,N,S,A,C=Qt.LeftButton,Qt.NoModifier,Qt.ShiftModifier,Qt.AltModifier,Qt.ControlModifier
    e.resize(1366,768);spin(.2);tl.set_height(90);e.razor and e.choose('select');v=next(c['id'] for c in e.p['clips'] if c['track']=='A1');e.apply([dict(action='unlink',id=v)] if next(c for c in e.p['clips'] if c['id']==v).get('link') else [dict(action='label',id=v,color=None)]);e.apply([dict(action='split',id=v,at=120)]);tl.fit();spin(.3);e.activateWindow()
    clips=lambda:sorted((c for c in e.p['clips'] if c['track']=='A1'),key=lambda c:c['at']);gain=lambda i:clips()[i]['gain'];db=lambda i:volume.decibels(gain(i));assert spin(9,lambda:tl.strips.waves(e.p['media'][clips()[0]['media']]['path']) and tl.strips.waves(e.p['media'][clips()[0]['media']]['path']).done)
    def at(i,part=.5):
        tl.grab();c=clips()[i]
        if c['id'] not in tl.rects:tl.vbar.setValue(tl.vbar.maximum());return at(i,part)
        q=tl.rects[c['id']];x=q.x()+q.width()*part;y=tl.line_y(tl.line_space(c,q),volume.value(c,(x-q.x())*30/tl.zoom))
        if q.bottom()>tl.height():tl.vbar.setValue(tl.vbar.value()+q.bottom()-tl.height()+8);return at(i,part)
        return QPoint(round(x),round(y))
    def drag(p,dy,dx=0,mods=N,keep=False):
        QTest.mouseMove(tl,p);spin(.02);QTest.mousePress(tl,L,mods,p)
        for j in range(1,11):QTest.mouseMove(tl,QPoint(p.x()+dx*j//10,p.y()+dy*j//10));tl_move(p.x()+dx*j//10,p.y()+dy*j//10,mods)
        hint=tl.hint
        if shots and keep:tl.grab().save(f'{shots}/{keep}.png')
        QTest.mouseRelease(tl,L,mods,p+QPoint(dx,dy));spin(.03);return hint
    def tl_move(x,y,mods):
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent,QPointF
        q=QPointF(x,y);T.app.sendEvent(tl,QMouseEvent(QEvent.MouseMove,q,tl.mapToGlobal(q),L,L,mods))
    # Pointing shows the arrow and the value. Down is quieter, and the hint says the exact dB while dragging.
    p=at(0);QTest.mouseMove(tl,p);tl_free=tl.tip(p.x(),p.y(),clips()[0]['id']);assert tl_free.startswith('Volume 0.0 dB'),tl_free;e.select(None);before=len(e.history)
    hint=drag(p,20,keep='volume_drag');assert -14<db(0)<-5 and hint.startswith(volume.text(gain(0))) and gain(1)==100 and len(e.history)==before+1,(db(0),hint);low=gain(0)
    e.undo();assert gain(0)==100;e.undo(True);assert gain(0)==low;e.undo()
    fine=drag(at(0),20,mods=N);e.undo();QTest.mousePress(tl,L,N,at(0));a=at(0);[tl_move(a.x(),a.y()-j,S) for j in range(1,11)];QTest.mouseRelease(tl,L,S,a-QPoint(0,10));assert abs(db(0)-1)<.05,db(0);e.undo()
    # Both ends: +24 dB with a warning, and silence.
    e.select(None);hint=drag(at(0),-200);assert gain(0)==volume.percent(24) and 'Too loud' in hint,(gain(0),hint);e.select(clips()[0]['id']);spin(.05);assert 'Too loud' in e.inspect.loud.text(),e.inspect.loud.text();im=tl.grab().toImage();q=tl.rects[clips()[0]['id']];k=im.width()/tl.width();shots and im.save(f'{shots}/volume_loud.png');red=sum(im.pixelColor(round((q.x()+j)*k),round((q.bottom()-5)*k)).red()>150>im.pixelColor(round((q.x()+j)*k),round((q.bottom()-5)*k)).green()+80 for j in range(30,200));assert red>100,red
    tl.tame([clips()[0]['id']]);w=tl.strips.waves(e.p['media'][clips()[0]['media']]['path']);assert abs(20*math.log10(volume.loudest(e.p,clips()[0],w))+1)<.05;e.undo();e.undo();e.select(None);drag(at(0),300);assert gain(0)==0;assert np.abs(mix(e.p,0,R)).max()==0;hint=drag(at(0),-60);assert gain(0)>0;e.undo();e.undo();assert gain(0)==100
    # Several clips keep their difference. Undo is one step.
    e.apply([dict(action='set',id=clips()[1]['id'],key='gain',value=50)]);e.select(clips()[0]['id'],{c['id'] for c in clips()});hint=drag(at(0),16);assert abs(db(0)-db(1)-6.02)<.1 and db(0)<-3 and '2 clips' in hint,(db(0),db(1),hint);e.undo();assert (gain(0),gain(1))==(100,50)
    # Sideways moves the clip as before, and Ctrl still selects.
    e.select(None);n=clips()[1]['at'];drag(at(1),2,60);assert clips()[1]['at']>n and gain(1)==50;e.undo();e.select(clips()[0]['id']);QTest.mouseClick(tl,L,C,at(1));assert len(e.selection())==2;e.select(None)
    # Keyframes: Alt+click adds, a dot moves in both directions, the line moves all, right-click offers to delete.
    e.apply([dict(action='set',id=clips()[1]['id'],key='gain',value=100)]);QTest.mouseClick(tl,L,A,at(0,.25));QTest.mouseClick(tl,L,A,at(0,.75));keys=lambda:clips()[0].get('keys',{}).get('gain',{});assert len(keys())==2 and set(keys().values())=={100},keys()
    f=sorted(map(int,keys()));drag(at(0,.75),25,0);assert keys()[str(f[0])]==100 and keys()[str(f[1])]<70,keys();one=dict(keys());c=clips()[0];q=tl.rects[c['id']];tl.grab();dot=next(v for g,v in tl.line_keys(c,tl.line_space(c,tl.rects[c['id']])) if g-c['at']+c['start']==f[1]).toPoint();drag(dot,0,-40);assert str(f[1]) not in keys() and len(keys())==2 and min(keys().values())==one[str(f[1])],keys()
    shots and tl.grab().save(f'{shots}/volume_keys.png');was=dict(keys());drag(at(0,.45),12);assert all(abs(volume.decibels(keys()[k]/was[k]*100)-volume.decibels(keys()[str(f[0])]))<.05 for k in was) and keys()[str(f[0])]<100
    x=mix(e.p,0,4*R);k=clips()[0];env=np.abs(x[:,0]).reshape(-1,R//10).max(1);ref=np.abs(mix(edit(e.p,volume.fixed(e.p,{k['id']},100)),0,4*R)[:,0]).reshape(-1,R//10).max(1);want=volume.value(k,(np.arange(40)+.5)*3)/100;good=ref>.05;assert np.abs(env[good]/ref[good]-want[good]).max()<.04
    c=clips()[0];g=int(sorted(keys(),key=int)[0])-c['start']+c['at'];e.apply([dict(action='keyframe',id=c['id'],key='gain',at=g,value=None)]);assert len(keys())==1
    # Reset from the menu, numbers in the inspector, a locked track.
    e.select(clips()[0]['id'],{c['id'] for c in clips()});menu=tl.clip_menu(clips()[0]['id'],10);sub=next(a.menu() for a in menu.actions() if a.text()=='Volume');act=lambda t:next(a for a in sub.actions() if a.text().startswith(t)).trigger();QInputDialog.getDouble=staticmethod(lambda *a,**k:(-4.5,True));act('Reset');assert not keys() and gain(0)==gain(1)==100;act('Louder');assert abs(db(0)+4.5)<.01 and abs(db(1)+4.5)<.01;act('Mute');assert gain(0)==gain(1)==0;act('Reset')
    box=e.inspect.controls['gain'];e.panels.open(e.prop);e.inspect.show_page('Audio');spin(.1);assert box.text()=='0.0 dB'
    for typed,want in (('-7.5',-7.5),('+12 dB',12),('Mute',None),('3,5',3.5)):
        box.setFocus();box.lineEdit().selectAll();QTest.keyClicks(box.lineEdit(),typed);QTest.keyClick(box,Qt.Key_Return);spin(.02);assert (gain(0)==0 if want is None else abs(db(0)-want)<.01) and gain(0)==gain(1),(typed,gain(0),box.text())
    n=e.p;QTest.keyClick(box,Qt.Key_Return);tl.setFocus();spin(.02);assert e.p is n;box.stepBy(1);assert abs(db(0)-4.5)<.01;shots and e.grab().save(f'{shots}/inspector.png')
    e.apply(volume.fixed(e.p,{c['id'] for c in clips()},100));e.lock('A1');spin(.02);drag(at(0),20);assert gain(0)==100;e.lock('A1')
    # What plays and what is exported are this mix.
    e.apply(volume.change(e.p,{clips()[0]['id']},-9));e.save();q=read(e.path);assert next(c for c in q['clips'] if c['id']==clips()[0]['id'])['gain']==gain(0)
    loud=e.play.pcm(e.p,R//2,R) if hasattr(e.play,'pcm') else mix(e.p,R//2,R)
    from engine.media import export
    from tests.clips import worker;worker(export)(e.p,str(root/'out.mp4'),threading.Event(),lambda *a:None);out=probe(root/'out.mp4',30);from engine import peaks
    w=peaks.get(str(root/'out.mp4'));lvl=lambda a,b:float(np.mean(w.decibels(a,b)));raw=edit(e.p,volume.fixed(e.p,{c['id'] for c in clips()},100));r1=lambda q,a,b:10*math.log10((mix(q,int(a*R),int((b-a)*R))**2).mean())
    # AAC leaves out the top of white noise, about 1 dB, in both parts alike.
    print('export',round(lvl(1,3),2),round(lvl(5,7),2),'mix',round(r1(e.p,1,3),2),round(r1(e.p,5,7),2),'before',round(r1(raw,1,3),2));full=lambda a,b:10*math.log10(np.mean(10**(w.decibels(a,b)/10)));assert abs((full(5,7)-full(1,3))-(r1(e.p,5,7)-r1(e.p,1,3)))<.15 and abs(full(5,7)-r1(e.p,5,7))<1.3 and abs(r1(raw,1,3)-r1(e.p,1,3)-9)<.05
    assert not T.ERRORS,T.ERRORS;e.dirty=False;e.close();T.h.close();print('PASS volume line, inspector, menu, playback mix and export')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:globals()[sys.argv[1]](Path(d).resolve(),*sys.argv[2:])
    if T.ERRORS:raise SystemExit('Errors inside Qt events: '+'; '.join(T.ERRORS))
