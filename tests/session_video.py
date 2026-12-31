"""Videos of recorded sessions: exact pictures, options, ranges, cancel and sound."""
import json,os,sys,tempfile,threading,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(80,exit=True)
import numpy as np,av
from PIL import Image
from PySide6.QtGui import QGuiApplication
from engine.project import new,edit,end
from engine.media import probe,Render
from engine.activity import Recording
from engine import session_video as V
def session(root,portrait=False):
    from tests.desk import film
    film(root/'Street.mp4',4);Image.new('RGB',(640,360),'#c05a2a').save(root/'Sunset.png');p=new(*((1080,1920) if portrait else (1280,720)),30);p['media']={'v':probe(root/'Street.mp4',30),'i':probe(root/'Sunset.png',30)}
    r=Recording();clock=[1000.]
    import engine.activity as A
    A.time.time=lambda:clock[0]
    def do(who,task,*ops,ai=True):
        nonlocal p
        q=edit(p,list(ops));r.add(p,q,who,task,ai);p=q;clock[0]+=1.5
    do('Claude','Rough cut',dict(action='append',media='v',track='V1',at=0));c=lambda i:sorted((c for c in p['clips'] if c['track'][0]=='V'),key=lambda c:c['at'])[i]['id'];do('Claude','Rough cut',dict(action='append',media='i',track='V2',at=30))
    do('Codex','Titles',dict(action='layer',mode='add',kind='Text',at=10,length=60,properties=dict(text='Hoshi')));do('You','',dict(action='trim',id=c(1),left=0,right=90),ai=False);do('Codex','Look',dict(action='set',id=c(0),key='saturation',value=0));do('Claude','Clean up',dict(action='delete',id=c(1)));return r,p
def look(path,t):
    with av.open(str(path)) as f:
        for frame in f.decode(video=0):
            if frame.time>=t-1e-3:return frame.to_ndarray(format='rgb24').astype(float)
def main(root,shots=None):
    r,p=session(root);done=[];t=time.perf_counter();o=dict(size='1280x720',speed=2,ending=2);info=V.write(r,root/'show.mp4',progress=done.append,**o);took=time.perf_counter()-t
    assert info['steps']==6 and info['agents']==['Claude','Codex','You'] and done[-1]==100 and not (root/'show.part.mp4').exists(),info
    with av.open(str(root/'show.mp4')) as f:assert f.streams.video[0].frames==info['frames'] and abs(f.duration/1e6-info['seconds'])<.1 and f.streams.audio
    # The result at the end is the real picture of the last state, at the place of the preview.
    s=V.Scene(r,V.options(**o));at=s.edits+.5;im=look(root/'show.mp4',at);assert s.result_start==max(0,end(p)/30-2);f=round((s.result_start+.5)*30);real=np.asarray(Render().picture(p,f,900).convert('RGB').resize((64,36)),float);w=min(s.stage.width(),s.stage.height()*16/9);h=w*9/16;x,y=s.stage.center().x()-w/2,s.stage.center().y()-h/2
    got=np.asarray(Image.fromarray(im.astype('uint8')).crop((round(x),round(y),round(x+w),round(y+h))).resize((64,36)),float);assert np.abs(got[2:-2,2:-2]-real[2:-2,2:-2]).mean()<9,np.abs(got-real).mean()
    if shots:
        for i,b in enumerate((1.4,3.0,at)):Image.fromarray(look(root/'show.mp4',b).astype('uint8')).save(f'{shots}/session{i}.png')
    # Sound only in the ending, and clean mode without words.
    with av.open(str(root/'show.mp4')) as f:pcm=np.concatenate([a.to_ndarray().T for a in f.decode(audio=0)]);n=int(s.edits*48000);assert np.abs(pcm[:n-4800]).max()<.01 and np.abs(pcm[n+4800:]).max()>.02
    two=edit(p,[dict(action='layer',mode='add',kind='Rectangle',at=0,length=90)]);r2=Recording();r2.add(p,two,'Codex','',True);z=V.Scene(r2,V.options());boxes=[z.area(dict(what='layer',id=v['id'],at=v['at'],length=v['length']),two) for v in two['layers']];assert z.layers==2 and not boxes[0].intersects(boxes[1]),boxes
    clean=V.Scene(r,V.options(mode='clean',size='1280x720',speed=2));full=V.Scene(r,V.options(size='1280x720',speed=2));a,b=clean.draw(1.5),full.draw(1.5);assert not (a[:30]>90).any() and (b[:44]>150).any()
    hidden=V.options(names=False);z=V.Scene(r,hidden);assert [z.person(w)[0] for w in z.people]==['Agent 1','Agent 2','You']
    # Ranges, agents only, and refusals.
    assert [i for i,*_ in V.plan(r,V.options(excerpts=[[1,2],[5,5]]))[0]]==[1,2,5]
    z=V.Scene(r,V.options(size='1280x720',speed=2,opening='How it was made'));plain=V.Scene(r,V.options(size='1280x720',speed=2));x=z.draw(1.2);assert (x[300:420]>200).sum()>3000 and abs(z.edits-plain.edits-V.OPENING)<1e-6 and np.array_equal(z.draw(V.OPENING+.1),plain.draw(.1))
    assert [i for i,*_ in V.plan(r,V.options(first=2,last=5,people=False))[0]]==[2,3,5];assert V.plan(r,V.options(speed=1))[1]>V.plan(r,V.options(speed=5))[1]
    for bad in (dict(first=0),dict(last=99),dict(fps=25),dict(size='9x9'),dict(mode='x'),dict(speed=3),dict(ending=99),dict(nope=1),dict(opening='x'*81),dict(excerpts=[[3,1]]),dict(excerpts=[[1,3],[2,4]]),dict(excerpts=[[1,99]])):
        try:V.plan(r,V.options(**bad));raise SystemExit(f'accepted {bad}')
        except ValueError:pass
    stop=threading.Event();(root/'keep.mp4').write_bytes(b'old');assert V.write(r,root/'keep.mp4',stop,lambda n:n>5 and stop.set(),**o) is None and (root/'keep.mp4').read_bytes()==b'old' and not list(root.glob('*.part*'))
    print('PASS session video',info['encoder'],info['compositor'],f"{info['frames']/took:.0f} fps")
def code(root,shots=None):
    """A recorded change of a 3D scene is shown with its real lines, and states come back exactly."""
    from engine import activity as A
    p=new(1280,720,30);r=Recording()
    def do(*ops):
        nonlocal p
        q=edit(p,list(ops));assert A.apply(p,json.loads(json.dumps(A.delta(p,q))))==q;r.add(p,q,'Codex','Title',True);p=q
    do(dict(action='layer',mode='add',kind='3D Scene',at=0,length=60,properties=dict(name='Star',scene='extrude("star", name="star", material=gold)\ncamera((0,0,4))')));k=p['layers'][0]['id']
    do(dict(action='layer',mode='scene',id=k,do='append',source='torus(1.2, 0.03, material=neon, name="ring")'));do(dict(action='layer',mode='scene',id=k,do='set',object='star',properties=dict(rotation=[0,30,0])));size=len(json.dumps(A.delta(p,edit(p,[dict(action='layer',mode='scene',id=k,do='set',object='star',properties=dict(glow=1))]))));assert size<2600,size
    seen=A.describe(p,edit(p,[dict(action='layer',mode='scene',id=k,do='delete',object='ring')]));assert [v['kind'] for v in seen]==['scene'] and 'removed ring' in seen[0]['text'],seen
    s=V.Scene(r,V.options(size='1280x720'));t=s.steps[1][1]+.95;s.draw(s.steps[1][1]);a=s.draw(t);s=V.Scene(r,V.options(size='1280x720',code=False));s.draw(s.steps[1][1]);b=s.draw(t);assert (a!=b).any(2).mean()>.02
    if shots:Image.fromarray(a).save(shots+'/session_code.png')
    print('PASS recorded 3D code')
def window(root,shots=None):
    """The dialog, the plan and its limits, in a real editor window."""
    import studio,agents
    from PySide6.QtCore import QSettings
    from studio import Home,save
    r,p=session(root);studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);save(root/'Demo.hoshiproject',p);h=Home();h.open(root/'Demo.hoshiproject');e=h.live.editor;e.resize(1400,860);e.show()
    def spin(s,until=lambda:False):
        stop=time.monotonic()+s
        while time.monotonic()<stop and not until():app.processEvents();time.sleep(.003)
        return until()
    d=agents.VideoDialog(e,r);d.parts.setText('1-2, 4');assert '3 steps' in d.note.text(),d.note.text();d.parts.setText('x');assert not d.go.isEnabled();d.parts.clear();d.opening.setText('Made here');assert d.given()['opening']=='Made here';d.opening.clear();assert d.captions.isChecked() and '6 steps' in d.note.text() and d.go.isEnabled(),d.note.text()
    d.mode.setCurrentIndex(1);assert not d.captions.isChecked() and not d.names.isChecked();d.first.setValue(5);d.last.setValue(2);assert not d.go.isEnabled();d.first.setValue(1);assert d.go.isEnabled()
    d.size.setCurrentIndex(2);d.fps.setCurrentIndex(0);d.speed.setCurrentIndex(3);d.ending.setValue(1);d.show();spin(.2);shots and d.grab().save(shots+'/dialog.png')
    out=root/'made.mp4';agents.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:(str(out),''));d.run();assert spin(40,out.exists)
    with av.open(str(out)) as f:v=f.streams.video[0];assert (v.width,v.height,v.average_rate)==(720,1280,24)
    n=e.director_panel;w=n.work;c=e.p['clips'][0];w.start('Claude','A calm street film with a title',['Cut the footage','Add a title','Check and export']);w.step(1,'done');w.step(2,'doing');w.review(e.p,[dict(at=20,ids=[c['id']],kind='timing',problem='The first shot starts too late',fix='Trim 10 frames')],'revise')
    e.panels.open(next(q for q in e.findChildren(studio.QDockWidget) if q.isAncestorOf(n)));n.refresh();spin(.3);assert n.minimumSizeHint().width()<=170,n.minimumSizeHint();assert '1 of 3 revisions' in n.goal.text();shots and e.grab().save(shots+'/director.png')
    n.jump(next(n.plan.item(i) for i in range(n.plan.count()) if n.plan.item(i).data(256)));assert e.f==20 and e.sel==c['id'],(e.f,e.sel);n.halt.click();assert w.state=='cancelled' and e.live.held and not n.halt.isEnabled()
    n.minutes.setValue(12);assert studio.SET.value('director_minutes017',0,int)==12;e.dirty=False;e.close();h.close();print('PASS video dialog, plan, finding, limits and cancel in the window')
if __name__=='__main__':
    from studio import start
    app=start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        root=Path(d).resolve();a=sys.argv[1:];part=a.pop(0) if a and a[0] in ('video','window','code') else None
        for f in ({'video':main,'window':window,'code':code}[part],) if part else (main,code,window):(root/f.__name__).mkdir();f(root/f.__name__,*a)
