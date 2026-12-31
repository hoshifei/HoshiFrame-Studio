"""Frame size, shape, frame rate, checkpoints and reported batches. No interface needed."""
import json,tempfile,wave
from pathlib import Path
import numpy as np
from PIL import Image
from engine.project import new,clip,validate,edit,end,save,read
from engine import art,batch,checkpoints,format as fmt
from engine.media import Render,probe
from engine.timing import rate
from engine.fx import item

def refused(fn,*a,**k):
    try:fn(*a,**k)
    except ValueError as exc:return exc
    raise AssertionError('accepted')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    d=Path(tmp);Image.new('RGB',(1920,1080),'#c04020').save(d/'a.png')
    with wave.open(str(d/'s.wav'),'wb') as w:w.setparams((1,2,48000,0,'NONE',''));w.writeframes((np.sin(np.arange(48000*6)/20)*8000).astype('<i2').tobytes())
    p=new(1920,1080,30);p['media']={'i':probe(d/'a.png',30),'s':probe(d/'s.wav',30)}
    a=clip(p,'i','V1',0);b=clip(p,'i','V1',150);s=clip(p,'s','A1',7);a.update(length=150,keys={'opacity':{'0':20,'149':100}},ease={'opacity':{'0':'Ease in'}},effects=[item('Vignette')]);b.update(length=100,fadeIn=15);s.update(length=101,start=20)
    box=art.make('Rectangle',30,60,x=250,y=250,width=200,height=300,keys=dict(x={'0':250,'30':750}));bg=art.make('Gradient',0,250);code=art.make('Code',0,100)
    p['clips']=[a,b,s];p['layers']=[bg,box,code,art.make('Text',0,90,size=60)];p['captions']=[dict(at=10,stop=40,text='hi')];p['markers']=[60];p['beats']=[15,30];validate(p);frozen=json.dumps(p)
    # Time stays the same at every rate, touching clips keep touching.
    for fps in (24,25,60,29.97,23.976,120):
        q,notes=fmt.change(p,fps=fps);k=rate(q)/30;assert not notes and abs(end(q)/rate(q)-end(p)/30)<1.01/rate(q)
        A,B,C=q['clips'];assert A['at']+A['length']==B['at'] and abs(B['length']/rate(q)-100/30)<1.01/rate(q) and abs(q['markers'][0]/rate(q)-2)<.03 and abs(C['start']/rate(q)-20/30)<.03,fps
        assert list(q['layers'][1]['keys']['x'])==['0',str(int(30*k+.5))] and q['media']['s']['frames']==round(180*k)
    back,_=fmt.change(fmt.change(p,fps=60)[0],fps=30);assert [(c['at'],c['length'],c['start'],c['keys'] if 'keys' in c else 0) for c in back['clips']]==[(c['at'],c['length'],c['start'],c['keys'] if 'keys' in c else 0) for c in p['clips']]
    q,notes=fmt.change(p,fps=15,keep='frames');assert q['clips'][2]['length']<=90 and notes and q['layers'][1]['at']==30
    # Portrait. Each policy has a measurable result.
    def shape(q,v):return v['width']*q['w']/1000,v['height']*q['h']/1000,(v['x']-500)*q['w']/1000,(v['y']-500)*q['h']/1000
    old=shape(p,box)
    for policy,s in (('preserve',1),('fit',1080/1920),('fill',1920/1080)):
        q,_=fmt.change(p,1080,1920,policy=policy)
        if policy!='fill':assert np.allclose(shape(q,q['layers'][1]),np.array(old)*s,atol=6),(policy,shape(q,q['layers'][1]))
    q,_=fmt.change(p,1080,1920,policy='adapt');v=q['layers'][1];assert (v['x'],v['y'])==(250,250) and abs(shape(q,v)[0]/shape(q,v)[1]-old[0]/old[1])<.02 and q['layers'][0]['width']==1000 and q['clips'][1]['fit']=='fill'
    r=Render();bare=dict(p,layers=[],captions=[]);wide=lambda q:np.asarray(r.picture(dict(q,layers=[],captions=[]),200)).max(axis=2)>30
    assert wide(fmt.change(bare,1080,1920,policy='adapt')[0]).all();fit=wide(fmt.change(bare,1080,1920,policy='fit')[0]);assert .28<fit.mean()<.36
    keep=wide(fmt.change(bare,1080,1920)[0]);assert keep.mean(axis=1).max()==1 and abs((keep.mean(axis=1)>0).sum()-1080)<4
    r.close();assert json.dumps(p)==frozen;refused(fmt.change,p,1081,1920);refused(fmt.change,p,fps=31.5);assert fmt.aspect(1080,1920)=='9:16' and fmt.aspect(2560,1080)=='64:27' or fmt.aspect(2560,1080)=='2.37:1'
    # Batches: references, report, exact errors.
    q,info=batch.run(p,[dict(action='track',mode='add',track='A3'),dict(action='append',media='s',track='A3',at=0,**{'as':'song'}),dict(action='trim',id='$song',left=10,right=100),dict(action='set',id='$song',key='gain',value=62.5),
        dict(action='layer',mode='add',kind='Text',at=0,length=50,properties=dict(text='A',x=333.25),**{'as':'title'}),dict(action='layer',mode='key',id='$title',property='x',frame=10,value=400.5),dict(action='layer',mode='group',ids=['$title'],name='G'),dict(action='marker',at=60,mode='remove')])
    song=next(c for c in q['clips'] if c['id']==info['references']['song']);assert song['gain']==62.5 and song['start']==10 and song['at']==10 and info['changed_frames'][0]==0 and len(info['created'])==3 and q['markers']==[] and not info['removed']
    t=next(v for v in q['layers'] if v['id']==info['references']['title']);assert t['x']==333.25 and t['keys']['x']=={'10':400.5} and t.get('parent')
    one=lambda op,i=0:refused(batch.run,p,[dict(action='marker',at=5)]*i+[op]).detail
    e=one(dict(action='splitt',id=a['id'],at=5),2);assert e['operation']==2 and e['correction']=='Use split.'
    e=one(dict(action='set',id=a['id'],key='opacity',value=140));assert e['received']==140 and '0 to 100' in e['expected']
    e=one(dict(action='move',id=a['id']));assert e['property']=='at'
    e=one(dict(action='layer',mode='add',kind='Text',at=1.5,length=10));assert e['property']=='at' and 'Use 2' in e['correction']
    assert one(dict(action='split',id='nope',at=5))['property']=='id' and one(dict(action='split',id='$x',at=5))['received']=='$x' and 'operation' in one(dict(action='append',media='zz',track='V1',at=0))
    refused(batch.run,p,[dict(action='append',media='i',track='V1',at=10)]);batch.run(p,[dict(action='append',media='i',track='V1',at=10),dict(action='delete',id=a['id']),dict(action='delete',id=b['id'])])
    _,info=batch.run(p,[dict(action='layer',mode='add',kind='Text',at=400,length=5,properties=dict(x=1900,width=100))]);assert {w['code'] for w in info['warnings']}=={'outside_frame','after_end'}
    # Checkpoints
    f=d/'P.hoshiproject';save(f,p);one_=checkpoints.create(f,p,'Before: color?');[checkpoints.create(f,p,limit=3) for _ in range(5)];found=checkpoints.items(f)
    assert len(found)==4 and found[-1]['label']=='Before color' and checkpoints.load(f,one_['id'])==read(f);refused(checkpoints.load,f,'../x')
print('PASS format')
