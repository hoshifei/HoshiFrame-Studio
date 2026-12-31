"""Live agent view, recording and replay. All edits here are real edits made through the MCP request path."""
import os,sys,tempfile,time,json,queue
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from copy import deepcopy
import numpy as np
from engine.project import *
from engine.activity import *
from PIL import Image
SHOTS=Path(sys.argv[1]) if len(sys.argv)>1 else None
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    root=Path(tmp);p=new(640,360,30)
    from engine.media import probe
    for i,c in enumerate(('#884466','#446688')):Image.new('RGB',(64,36),c).save(root/f'{i}.png');p['media'][str(i)]=probe(root/f'{i}.png',30)
    p['clips']=[clip(p,'0','V1',0),clip(p,'1','V1',150)];a,b=[c['id'] for c in p['clips']]
    kinds=lambda x,y:[v['kind'] for v in describe(x,y)]
    steps=[([dict(action='split',id=a,at=60)],'split'),([dict(action='set',id=b,key='brightness',value=40)],'change'),([dict(action='automation',id=b,property='scale',keys={'0':100,'30':150})],'key'),([dict(action='layer',mode='add',id=None,kind='Text',at=0,length=50,properties=dict(text='Hi'))],'create'),([dict(action='caption',at=0,stop=20,text='x')],'project'),([dict(action='delete',id=b)],'delete')]
    rec=Recording(root/'s.hoshisession');states=[p]
    for ops,kind in steps:
        q=edit(states[-1],ops);assert kind in kinds(states[-1],q),(kind,describe(states[-1],q));assert apply(states[-1],delta(states[-1],q))==q;rec.add(states[-1],q,'Tester','Task',True);states.append(q)
    assert describe(p,p)==[] and list(rec.states())==states
    again=Recording.load(root/'s.hoshisession');assert list(again.states())==states and again.steps[0]['who']=='Tester'
    rows=(root/'s.hoshisession').read_text(encoding='utf8').split('\n');(root/'bad.hoshisession').write_text(rows[0]+'\n{"t":1}\n');(root/'worse.hoshisession').write_text('{"format":"x"}\n')
    for f in ('bad','worse'):
        try:Recording.load(root/(f+'.hoshisession'));raise SystemExit('Accepted '+f)
        except ValueError:pass
    assert clean('Evil\n<b>Name</b>\u202e')=='EvilbName/b'
    # Real differences stay cheap on a long project.
    big=deepcopy(p);base=p['clips'][0];big['clips']=[dict(base,id=uid(),at=i*150) for i in range(600)];q=edit(big,[dict(action='set',id=big['clips'][300]['id'],key='brightness',value=9)]);t=time.perf_counter();r=Recording();r.add(big,q,'x');spent=1000*(time.perf_counter()-t);assert spent<60,spent
    print(f'PASS events, exact recordings and damaged files. 600 clips: {spent:.1f} ms per edit')
    from studio import *
    import studio
    app=start();QStandardPaths.setTestModeEnabled(True)
    for f in ('segoeui','segoeuib','seguisym'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f+'.ttf')
    apply_style();studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'P.hoshiproject';save(path,p);home=Home();home.open(path);e=home.editor;e.showNormal();e.resize(1366,768);e.switch_page('AI Director')
    def spin(s):
        stop=time.monotonic()+s
        while time.monotonic()<stop:app.processEvents();time.sleep(.004)
    def until(fn,s=8):
        stop=time.monotonic()+s
        while time.monotonic()<stop and not fn():spin(.01)
        assert fn()
    spin(.3);panel=e.agents_panel;view=panel.view;view.reduced=False;assert not view.timer.isActive() and panel.history.count()==0
    e.live.review=False;e.live.enable('Edit')
    def send(who='Claude Code',client='c1',**r):
        q=queue.Queue();e.live.handle((e.live.token,dict(client=client,agent=who,**r),q,time.monotonic()));v=q.get(timeout=5);assert 'data' in v,v;return v['data']
    # Reading and planning move nothing. Only a committed edit does.
    send(tool='status');send(tool='task',text='Tighten the intro');send(tool='preview',operations=[dict(action='split',id=a,at=30)]);spin(.1);assert not view.timer.isActive() and panel.history.count()==0 and 'Claude Code' in panel.state.text() and 'Tighten' in panel.state.text()
    send(tool='batch',operations=[dict(action='split',id=a,at=60)]);spin(.15);assert view.timer.isActive() and view.isVisible() and panel.history.count()==1;first=dict(view.cursors['Claude Code']);spin(.6)
    send(tool='status',who='Codex',client='c2');send(who='Codex',client='c2',tool='batch',operations=[dict(action='set',id=b,key='brightness',value=40),dict(action='automation',id=b,property='scale',keys={'0':100,'60':150})]);until(lambda:view.cursors['Codex']['x'] and view.now and view.now['v']['kind']=='key' and view.now.get('u',0)>.3);assert view.cursors['Codex']['color']!=view.cursors['Claude Code']['color'] and view.cursors['Codex']['x']>first['x']
    if SHOTS:e.grab().save(str(SHOTS/'agents.png'))
    # Painting is light and stops by itself.
    t=time.perf_counter()
    for _ in range(20):view.grab()
    cost=(time.perf_counter()-t)*50;assert cost<20,cost;spin(6);assert not view.timer.isActive() and not view.isVisible()
    e.select(b);e.op('set',key='brightness',value=10);assert panel.rec.steps[-1]['who']=='You' and not panel.rec.steps[-1]['ai'];spin(.1);assert not view.timer.isActive(),'Own edits must not look like an agent'
    send(tool='status');send(tool='undo');assert 'You' not in panel.rec.steps[-1]['who'];spin(.05)
    # Off means off. Reduced motion still shows what changed, without travel.
    panel.on.setChecked(False);send(tool='status');send(tool='batch',operations=[dict(action='set',id=b,key='brightness',value=77)]);spin(.1);assert not view.timer.isActive();panel.on.setChecked(True);panel.reduced.setChecked(True)
    send(tool='batch',operations=[dict(action='set',id=b,key='brightness',value=70)]) if send(tool='status') else None;spin(.1);x=view.cursors['Claude Code']['x'];spin(.3);assert view.cursors['Claude Code']['x']==x;panel.reduced.setChecked(False);view.clear()
    # Replay shows the recorded states, leaves the project alone and ends with the next edit.
    e.live.enable('Off');now=e.p;hist=len(e.history);n=len(panel.rec.steps);panel.rate.setCurrentIndex(3);panel.toggle();stop=time.monotonic()+15
    while panel.index<n and time.monotonic()<stop:spin(.02)
    assert panel.index==n and e.timeline.draft==now and e.p is now and len(e.history)==hist;panel.jump(0);assert len(e.timeline.draft['clips'])==2 and len(e.p['clips'])==3 and e.draft is e.timeline.draft
    if SHOTS:e.grab().save(str(SHOTS/'replay.png'))
    e.save();assert read(path)==now;e.select(b);e.op('set',key='brightness',value=5);assert panel.replay is None and e.timeline.draft is None and e.p['clips'][-1]['brightness']==5
    panel.load(str(root/'s.hoshisession'));assert panel.replay and e.timeline.draft==states[0];panel.jump(6);assert e.timeline.draft==states[6];panel.stop();assert e.timeline.draft is None and e.draft is None
    panel.keep.setChecked(True);e.op('set',key='brightness',value=6);f=panel.rec.path;assert f.is_file() and list(Recording.load(f).states())[-1]==e.p;panel.keep.setChecked(False);f.unlink()
    e.dirty=False;e.close();print(f'PASS cursors, names, tasks, off switch, reduced motion and replay. Painting {cost:.1f} ms')
sys.stdout.flush();os._exit(0)
