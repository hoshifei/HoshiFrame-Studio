"""Every kind of timeline operation through a real MCP client. Each one must change the project as described, survive undo and leave it valid."""
import json,sys,tempfile
from pathlib import Path
from tests.desk import start,Home,QSettings,Agent,Answer,film,song,drive,save,new
from engine.project import validate,KEYABLE
from engine.batch import OPS,LAYER
import studio
done=[]
def main(root):
    work=root/'Projects';work.mkdir();studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(work));film(work/'clip.mp4',4);song(work/'song.wav',6)
    h=Home();path=work/'Reach.hoshiproject';save(path,new(320,180,30));h.open(path);live=h.live;live.enable('Read');live.review=False;live.grant('Full Editing Access');agent=Agent(live.project)
    def go():
        P=lambda:live.editor.p
        call=agent.call
        def run(*ops):
            before=json.dumps(P(),sort_keys=True);call('project_context');out=call('batch_operations',operations=list(ops));validate(P());after=json.dumps(P(),sort_keys=True);assert after!=before,('nothing changed',ops)
            for o in ops:done.append((o['action'],o.get('mode','')))
            return out,before,after
        def check(ops,test,keep=False):
            """Apply, test, undo and compare. keep repeats the edit."""
            _,before,after=run(*ops);assert test(),(ops,P()['clips'])
            call('undo');assert json.dumps(P(),sort_keys=True)==before,('undo',ops);call('redo');assert json.dumps(P(),sort_keys=True)==after,('redo',ops)
            if not keep:call('undo')
        C=lambda i:next(c for c in P()['clips'] if c['id']==i)
        got=call('import_media',paths=[str(work/'clip.mp4'),str(work/'song.wav')]);m={v['name']:v['id'] for v in got['imported']};v,s=m['clip.mp4'],m['song.wav']
        out,_,_=run(*[dict(action='insert',media=v,at=i*60,length=60,start=30,targets=['V1']) for i in range(3)])
        a,b,c=[x['id'] for x in sorted(P()['clips'],key=lambda x:x['at']) if x['track']=='V1'];one=lambda n,**k:dict(action=n,id=b,**k)
        # Trimming and moving
        check([one('roll',delta=5)],lambda:C(b)['length']==65 and C(c)['at']==125)
        check([one('slide',delta=5)],lambda:C(b)['at']==65 and C(a)['length']==65)
        check([one('slip',delta=7)],lambda:C(b)['start']==37 and C(b)['at']==60)
        check([one('ripple_trim',side='right',delta=10)],lambda:C(b)['length']==50 and C(c)['at']==110)
        check([one('trim',left=5,right=5)],lambda:(C(b)['at'],C(b)['length'])==(65,50) and C(c)['at']==120)
        check([one('split',at=80)],lambda:len([x for x in P()['clips'] if x['track']=='V1'])==4)
        check([one('ripple')],lambda:C(c)['at']==60)
        check([one('delete')],lambda:C(c)['at']==120)
        check([one('remove_ranges',ranges=[[10,20]])],lambda:C(c)['at']==110)
        check([one('remove_ranges',ranges=[[10,20]],gaps=True,fade=1)],lambda:C(c)['at']==120 and [x['at'] for x in P()['clips'] if x['track']=='V1'].count(80)==1)
        check([one('move',at=300,track='V2')],lambda:C(b)['track']=='V2')
        check([one('duplicate',at=300)],lambda:len(P()['clips'])==4)
        check([dict(action='shift_group',ids=[b,c],delta=9)],lambda:C(c)['at']==129)
        check([dict(action='delete_group',ids=[a,c])],lambda:len(P()['clips'])==1)
        check([dict(action='lift',at=60,length=30,targets=['V1'])],lambda:C(c)['at']==120)
        check([dict(action='extract',at=60,length=30,targets=['V1'])],lambda:C(c)['at']==90)
        check([dict(action='overwrite',media=v,at=30,length=40,start=0,targets=['V1'])],lambda:max(x['at']+x['length'] for x in P()['clips'])==180)
        check([dict(action='paste',clips=[C(b)],at=400)],lambda:len(P()['clips'])==4)
        # Speed
        check([one('retime',length=30)],lambda:C(b)['timing'][:3]==[30,60,30])
        check([one('retime',length=60,reverse=True)],lambda:C(b)['timing'][3])
        check([one('retime',length=60,freeze=True,at=70)],lambda:C(b)['timing'][4])
        # Picture
        check([one('set',key='brightness',value=120)],lambda:C(b)['brightness']==120)
        check([one('transform',properties=dict(scale=140,x=20,crop_left=10,rotation=12,fit='fill'))],lambda:C(b)['crop_left']==10 and C(b)['fit']=='fill')
        check([one('keyframe',key='scale',at=70,value=150),one('keyframe',key='scale',at=100,value=100),one('ease',property='scale',frame=40,ease='Ease in'),one('key_move',key='scale',at=100,to=95)],lambda:len(C(b)['keys']['scale'])==2 and C(b)['ease']['scale'])
        check([one('mask',mask=MASK)],lambda:C(b)['mask'])
        check([one('effects',items=[dict(name='Vignette',amount=60,enabled=True),dict(name='Gaussian blur',amount=20,enabled=True)])],lambda:len(C(b)['effects'])==2)
        node=call('studio_catalog',topic='grade')['default_node'];check([one('grade',nodes=[dict(node,contrast=20)])],lambda:C(b)['grade'][0]['contrast']==20)
        check([one('transition',config=dict(name='Cross Dissolve',frames=12,align='center'))],lambda:C(b)['transition']['frames']==12)
        check([one('set',key='contrast',value=130),dict(action='attributes',id=a,source=b)],lambda:C(a)['contrast']==130)
        check([dict(action='bulk',ids=[a,b,c],change=dict(do='add',name='Sharpen'))],lambda:all(len(C(k)['effects'])==1 for k in (a,b,c)))
        check([one('label',color='teal')],lambda:C(b)['label'])
        # Sound
        out,_,_=run(dict(action='append',media=s,track='A1',at=0,overlap=True,**{'as':'s1'}),dict(action='append',media=s,track='A1',at=160,overlap=True,**{'as':'s2'}));s1,s2=[x['id'] for x in P()['clips'] if x['track']=='A1']
        check([dict(action='crossfade',id=s2,curve='linear')],lambda:C(s2)['fadeIn']==20)
        check([dict(action='audio_fx',id=s1,items=[dict(name='Compressor',amount=50,enabled=True)])],lambda:C(s1)['audio_fx'])
        check([dict(action='automation',id=s1,property='gain',keys={'0':20,'60':100})],lambda:C(s1)['keys']['gain']['0']==20)
        check([dict(action='mix',track='A1',volume=70),dict(action='master',volume=90)],lambda:P()['volumes']['A1']==70)
        check([dict(action='tone',mode='add',properties=TONE)],lambda:P()['tones'])
        # Linked picture and sound
        out,_,_=run(dict(action='append',media=v,track='V2',at=0,audio_track='A2'));x,y=[i['id'] for i in P()['clips'] if i['track'] in ('V2','A2')]
        check([dict(action='move',id=x,at=20)],lambda:C(x)['at']==C(y)['at']==20)
        check([dict(action='unlink',id=x),dict(action='move',id=x,at=20)],lambda:C(x)['at']==20 and C(y)['at']==0)
        run(dict(action='unlink',id=x));check([dict(action='link',id=x,other=y)],lambda:C(x).get('link') and C(x)['link']==C(y)['link'])
        # Tracks, markers, captions, media
        check([dict(action='track',mode='add',track='V3'),dict(action='track',mode='rename',track='V3',name='Titles'),dict(action='track',mode='down',track='V3'),dict(action='track',mode='mute',track='V3'),dict(action='track',mode='solo',track='A1'),dict(action='track',mode='sync_tracks',track='A1')],lambda:P()['names']['V3']=='Titles' and P()['mute']==['V3'])
        check([dict(action='asset',name='Infographic',at=10)],lambda:any(v.get('name')=='Infographic' for v in P()['layers']))
        check([dict(action='marker',at=12),dict(action='beats',frames=[0,15,30])],lambda:12 in P()['markers'])
        check([dict(action='caption',at=0,stop=30,text='One'),dict(action='caption',mode='set',index=0,at=0,stop=30,text='Two'),dict(action='caption_style',style=dict(style='Karaoke fill',size=50))],lambda:P()['captions'][0]['text']=='Two')
        check([dict(action='captions',cues=[dict(at=0,stop=20,text='A'),dict(at=20,stop=40,text='B')])],lambda:len(P()['captions'])==2)
        check([dict(action='ducking',rule=dict(sources=['A2'],reduction=10))],lambda:P()['ducking']['reduction']==10)
        check([dict(action='cover',frame=9)],lambda:True);check([dict(action='media',media=v,name='Shot',bin='Day 1')],lambda:P()['media'][v]['name']=='Shot')
        check([dict(action='remove_media',media=s,clips=True)],lambda:s not in P()['media']);assert (work/'song.wav').is_file()
        # Layers and templates
        L=lambda n=0:P()['layers'][n]
        out,_,_=run(dict(action='layer',mode='add',kind='Text',at=0,length=60,properties=dict(text='Hi'),**{'as':'t'}),dict(action='layer',mode='add',kind='Rectangle',at=0,length=60));t,r=[i['id'] for i in P()['layers']];lay=lambda mode,**k:dict(action='layer',mode=mode,**k)
        check([lay('set',id=t,properties=dict(size=90))],lambda:next(i for i in P()['layers'] if i['id']==t)['size']==90)
        check([lay('key',id=t,property='x',frame=0,value=100),lay('key',id=t,property='x',frame=30,value=500)],lambda:True)
        check([lay('group',ids=[t,r])],lambda:len(P()['layers'])==3);check([lay('split',id=t,frame=30)],lambda:len(P()['layers'])==3);check([lay('layouts',id=t,stops=[dict(at=0,place='left'),dict(at=10,place='hidden')])],lambda:next(v for v in P()['layers'] if v['id']==t)['x']==262 and max(next(v for v in P()['layers'] if v['id']==t)['keys']['opacity'].values())==100);check([lay('layouts',id=t,stops=[dict(at=0,place='middle')])],lambda:next(v for v in P()['layers'] if v['id']==t)['width']==640);check([lay('pulse',id=t,frames=[0,15,30])],lambda:True);check([lay('remove',id=r)],lambda:len(P()['layers'])==1)
        check([lay('move',id=t,index=1)],lambda:[i['id'] for i in P()['layers']]==[r,t]) if [i['id'] for i in P()['layers']]==[t,r] else check([lay('move',id=t,index=0)],lambda:L()['id']==t)
        names=list(call('studio_catalog',topic='templates')['templates'])
        for n in names:check([lay('insert',at=0,template=n)],lambda:len(P()['layers'])>2)
        n=call('batch_operations',operations=[dict(action='sequence',mode='new',title='Scene 2')]);done.append(('sequence','new'));count=len(P()['clips']);assert P()['title']=='Scene 2' and not count;call('undo');assert P()['clips'] and not P().get('sequences');call('redo');assert P()['title']=='Scene 2';call('undo')
        print('templates',len(names))
    drive(go,150)
    missing=set(OPS)-{a for a,_ in done};print('operations exercised',len({a for a,_ in done}),'of',len(OPS),'not covered',sorted(missing));assert not missing
    live.editor.dirty=False;live.enable('Off');agent.close();live.editor.close();print('PASS every operation through MCP with undo and redo')
MASK=dict(shape='Ellipse',x=500,y=500,width=700,height=700,feather=40,invert=False);TONE=dict(wave='Chime',length=50)
if __name__=='__main__':
    app=start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve())
