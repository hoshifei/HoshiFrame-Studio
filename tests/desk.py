"""Whole workflow through the real MCP protocol: agent.py as a separate process, stdio, named pipe, running application."""
from tests.clips import aac,h264,worker
import os,sys,json,asyncio,tempfile,time,threading,wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
if 'HOSHI_LOCAL' not in os.environ:os.environ['LOCALAPPDATA']=os.environ['HOSHI_LOCAL']=tempfile.mkdtemp(prefix='hoshi-test-') # Never the sessions of the user or of another test.
import numpy as np,mcp
from PySide6.QtWidgets import QMessageBox
import studio
from studio import start,Home,Editor,QSettings,new,save
from engine.project import read,end
from engine.media import probe
from bridge.session import STUDIO,arguments,discover,rendezvous

def song(path,seconds=12):
    """Four beats per bar at 120 BPM with a stronger first beat."""
    sr=48000;t=np.arange(sr*seconds)/sr;x=.02*np.sin(2*np.pi*220*t)
    for i in range(seconds*2):
        n=int(i*.5*sr);k=np.arange(6000)/sr;x[n:n+6000]+=(.6 if i%4==0 else .25)*np.sin(2*np.pi*(60 if i%4==0 else 180)*k)*np.exp(-k*40)
    x[-sr:]=0
    with wave.open(str(path),'wb') as w:w.setparams((1,2,sr,0,'NONE',''));w.writeframes((x.clip(-1,1)*32767).astype('<i2').tobytes())
@worker
def film(path,seconds=3):
    from fractions import Fraction
    import av
    with av.open(str(path),'w') as f:
        v=h264(f,30);v.width,v.height,v.pix_fmt=320,180,'yuv420p';a=aac(f);a.layout='stereo'
        for i in range(seconds*30):
            im=np.zeros((180,320,3),'uint8');im[:,:,1]=i*2%255;im[40:90,(i*4)%260:(i*4)%260+50]=230
            fr=av.VideoFrame.from_ndarray(im);fr.pts=i;fr.time_base=Fraction(1,30)
            for q in v.encode(fr):f.mux(q)
        t=np.arange(48000*seconds)/48000;s=(.3*np.sin(2*np.pi*330*t)).astype('f')
        for i in range(0,len(s),1024):
            part=np.stack([s[i:i+1024]]*2);fr=av.AudioFrame.from_ndarray(np.ascontiguousarray(part),'fltp','stereo');fr.sample_rate=48000;fr.pts=i
            for q in a.encode(fr):f.mux(q)
        for s_ in (v,a):
            for q in s_.encode():f.mux(q)

class Agent:
    """A plain MCP client in its own thread. call() blocks the caller, not the application."""
    def __init__(self,project,name='Codex'):
        self.title=name
        self.loop=asyncio.new_event_loop();self.ready=threading.Event();self.stop=None;self.name=name;self.project=project;threading.Thread(target=lambda:self.loop.run_until_complete(self.live()),daemon=True).start()
    async def live(self):
        cmd,*args=arguments(self.project);self.stop=asyncio.Event();env={k:v for k,v in os.environ.items()}
        async with mcp.stdio_client(mcp.StdioServerParameters(command=cmd,args=args,env=env)) as streams:
            async with mcp.ClientSession(*streams,client_info=mcp.types.Implementation(name=self.title,version='1')) as self.session:await self.session.initialize();self.ready.set();await self.stop.wait()
    def raw(self,tool,**kw):
        assert self.ready.wait(25);return asyncio.run_coroutine_threadsafe(self.session.call_tool(tool,kw),self.loop).result(60)
    def call(self,tool,**kw):
        r=self.raw(tool,**kw);text='\n'.join(c.text for c in r.content if c.type=='text')
        if r.is_error if hasattr(r,'is_error') else r.isError:raise ValueError(text)
        got=getattr(r,'structured_content',None) or getattr(r,'structuredContent',None)
        if got is not None:return got['result'] if set(got)=={'result'} else got
        try:got=json.loads(text)
        except ValueError:return text
        return got['result'] if isinstance(got,dict) and set(got)=={'result'} else got
    def refuse(self,part,tool,**kw):
        try:out=self.call(tool,**kw)
        except ValueError as exc:assert part.casefold() in str(exc).casefold(),(part,str(exc));return str(exc)
        raise AssertionError(('should have failed',tool,out))
    def close(self):self.loop.call_soon_threadsafe(self.stop.set)

app=start()
def drive(fn,seconds=110):
    """Run the agent script beside the interface."""
    with ThreadPoolExecutor(1) as pool:
        task=pool.submit(fn);stop=time.monotonic()+seconds
        while not task.done():
            app.processEvents();time.sleep(.004);assert time.monotonic()<stop,'timeout'
        return task.result()
class Answer:
    """The user's reply to every question. Counts them."""
    def __init__(self):self.yes=True;self.asked=[]
    def look(self,live):
        box=live.ask
        if box is not None and box.isVisible():self.asked.append(box.windowTitle());box.done(QMessageBox.Yes if self.yes else QMessageBox.No)
def main(root):
    os.environ['HOSHI_TEST']='1';work=root/'Projects';work.mkdir();media=root/'media';media.mkdir();far=root/'far';far.mkdir();song(media/'Song.wav');film(media/'Clip.mp4');film(far/'Far.mp4',1);(media/'broken.mp4').write_bytes(b'x'*500)
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(work))
    import projects;assert Path(projects.location(studio.SET))==work,projects.location(studio.SET)
    h=Home();first=work/'First.hoshiproject';save(first,new());save(work/'Private.hoshiproject',new());h.open(first);live=h.live;answer=Answer()
    from PySide6.QtCore import QTimer
    t=QTimer();t.timeout.connect(lambda:answer.look(live));t.start(30)
    live.enable('Read');live.review=False;agent=Agent(live.project)
    def on(fn):
        """Do something on the interface thread, as the user would."""
        got=[];QTimer.singleShot(0,h,lambda:got.append(fn()));stop=time.monotonic()+20
        while not got:time.sleep(.01);assert time.monotonic()<stop
        return got[0]
    def permission():
        s=agent.call('get_application_status');assert s['access']=='Read Only'
        agent.refuse('Edit permission','batch_operations',operations=[dict(action='track',mode='add',track='V1')]);token=live.token
        on(lambda:live.grant('Edit with Review'));assert live.token==token
        answer.yes=False;agent.refuse('Not approved','save_project');answer.yes=True;assert agent.call('save_project')['saved']=='First.hoshiproject';assert len(answer.asked)==2,answer.asked
        on(lambda:live.grant('Full Editing Access'));answer.asked.clear();on(live.renew);assert live.token!=token
        assert agent.call('get_application_status')['access']=='Full Editing Access' # Same process, new key.
        on(lambda:live.pause(True));agent.refuse('paused','save_project');agent.call('project_context');on(lambda:live.pause(False));print('PASS one connection through level changes, refusal, pause and a renewed key',flush=True)
    drive(permission)
    def project():
        s=agent.call('create_project',name='Reel',preset='TikTok',fps=30,live_agents=True,record_session=True,task='Build a short reel');assert s['resolution']==[1080,1920] and s['name']=='Reel' and h.live.editor.agents_panel.on.isChecked(),s
        assert not answer.asked,answer.asked
        r=agent.call('project_settings');assert r['aspect']=='9:16' and 'adapt' in r['policies'];assert (work/'Reel'/'Reel.hoshiproject').is_file()
        out=agent.call('import_media',paths=[str(media)]);assert out['count']==2 and len(out['failed'])==1 and not answer.asked,(out,answer.asked)
        ids={m['name']:m['id'] for m in out['imported']};assert not answer.asked;answer.asked.clear()
        copy=agent.call('import_media',paths=[str(far/'Far.mp4')],copy=True)
        assert copy['count']==1 and len(list((work/'Reel'/'Consolidated').glob('*.mp4')))==1
        agent.call('manage_media',action='remove',ids=[copy['imported'][0]['id']])
        model=far/'triangle.obj'
        model.write_text('v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n')
        agent.call('project_context')
        mesh=agent.call('manage_media',action='model',value=str(model))
        assert mesh['created'][0]['kind']=='Model'
        agent.call('undo')
        snd=agent.call('import_media',paths=[str(media/'Clip.mp4')],audio_only=True,place=dict(track='A2',at=0));k=snd['clips'][0];assert k['track']=='A2' and len(snd['clips'])==1,snd
        answer.yes=False;assert agent.call('import_media',paths=[str(far)])['count']==1 and not answer.asked;answer.yes=True;answer.asked.clear()
        agent.refuse('Network','import_media',paths=[r'\\server\share\a.mp4'])
        r=agent.call('manage_media',action='rename',ids=[ids['Song.wav']],value='Theme');assert r[0]['name']=='Theme';agent.call('manage_media',action='bin',ids=[ids['Song.wav']],value='Music');assert agent.call('manage_media',action='inspect',ids=[ids['Song.wav']])[0]['bin']=='Music'
        from PIL import Image
        shots=root/'media'/'render';shots.mkdir();[Image.new('RGBA',(64,36),(i*9,0,0,128)).save(shots/f'x_{i:03}.png') for i in range(10)]
        r=agent.call('manage_media',action='link',value=str(shots),fps=30);assert r['state']=='finished' and r['result']['transparent'] and r['result']['version']==1,r;linked=r['result']['media']
        same=agent.call('manage_media',action='link',value=str(shots/'x_004.png'))
        assert same['result']['media']==linked and same['result']['reused'] and not answer.asked
        tasks=agent.call('manage_media',action='links',value=[str(shots),str(shots/'x_003.png')])
        assert len(tasks['jobs'])==1 and tasks['jobs'][0]['result']['reused']
        Image.new('RGBA',(64,36),(0,255,0,128)).save(shots/'x_010.png');assert agent.call('manage_media',action='link_state')[0]['state']=='changed';r=agent.call('manage_media',action='refresh_link',ids=[linked]);assert r['result']['version']==2,r
        assert agent.call('manage_media',action='link_version',ids=[linked],value='1')['linked']['version']==1;agent.call('manage_media',action='remove',ids=[linked])
        assert agent.call('manage_media',action='duplicates')==[] and agent.call('manage_media',action='merge_duplicates')['merged']==0 and agent.call('manage_media',action='find_missing',value=str(root))=={'relinked':0,'still_missing':[]}
        wav=agent.call('manage_media',action='extract_audio',ids=[ids['Clip.mp4']],wait=20);assert wav['state']=='finished' and Path(wav['result']['path']).is_file(),wav
        print('PASS project, folder import, audio only, bins, extraction and folder rules',flush=True);return ids
    ids=drive(project)
    def edits():
        ctx=agent.call('project_context');rev=ctx['revision']
        ops=[dict(action='append',media=ids['Clip.mp4'],track='V1',at=0,part='video',**{'as':'shot'}),dict(action='append',media=ids['Song.wav'],track='A1',at=0,**{'as':'song'}),dict(action='trim',id='$song',left=0,right=210),
            dict(action='layer',mode='add',kind='Text',at=10,length=60,properties=dict(text='Hello',size=80,width=700),**{'as':'title'}),dict(action='layer',mode='key',id='$title',property='opacity',frame=10,value=0),dict(action='layer',mode='key',id='$title',property='opacity',frame=30,value=87.5)]
        dry=agent.call('preview_edits',operations=ops);assert dry['dry_run'] and len(dry['created'])>=3,dry
        out=agent.call('batch_operations',operations=ops,revision=rev,idempotency_key='same');made=out['created'];assert out['revision']==rev+1 and out['changed_frames'],out
        assert agent.call('batch_operations',operations=ops,revision=rev,idempotency_key='same')==out
        why=agent.refuse('Stale','batch_operations',operations=[dict(action='marker',at=5)],revision=rev);assert 'project_context' in why and 'stale_revision' in why
        why=agent.refuse('operation','batch_operations',operations=[dict(action='marker',at=5),dict(action='trim',id='nope',left=0,right=3)]);assert '"operation": 1' in why,why;agent.call('project_context')
        many=agent.call('batch_operations',operations=[dict(action='marker',at=i) for i in range(1,121)]);assert many['revision']==rev+2
        agent.call('undo');s=agent.call('project_context');assert s['revision']==rev+3;assert not live.editor.p['markers'];agent.call('redo');assert len(live.editor.p['markers'])==120
        title=next(v['id'] for v in live.editor.p['layers']);v=agent.call('inspect_items',ids=[title],fields=['text','size']);assert v[0]['text']=='Hello' and v[0]['size']==80,v
        a=agent.call('project_settings',preset='YouTube 1080p',policy='adapt');assert (a['width'],a['height'])==(1920,1080);agent.call('undo');assert live.editor.p['w']==1080
        agent.call('project_checkpoints',action='create',label='Before cut');n=len(live.editor.p['clips']);agent.call('batch_operations',operations=[dict(action='delete',id=live.editor.p['clips'][0]['id'])]);back=agent.call('project_checkpoints')[0];agent.call('project_checkpoints',action='restore',id=back['id']);assert len(live.editor.p['clips'])==n
        print('PASS batch references, dry run, stale and indexed errors, undo, size change and checkpoints',flush=True)
    drive(edits)
    def sound():
        r=agent.call('analyze_audio',target=ids['Song.wav'],wait=20);x=r['result'];assert abs(x['bpm']-120)<2 and x['silence'] and abs(x['downbeats'][1]-x['downbeats'][0]-60)<=2,x
        assert agent.call('analyze_audio',target=ids['Song.wav'],wait=20)['result']['cached'];agent.refuse('Features','analyze_audio',features=['mood'])
        im=agent.raw('preview_range',kind='strip',start=0,stop=30,count=3,width=120);assert any(c.type=='image' for c in im.content),im
        v=agent.call('preview_range',kind='video',start=0,stop=20,width=180,wait=25)['result'];assert v['frames']==20 and v['width']==180,v
        c=agent.call('check_project',stop=120);assert c['state']=='finished' and isinstance(c['result']['findings'],list);print('PASS sound analysis, picture and video previews, project check',flush=True)
    drive(sound)
    def window():
        assert agent.call('playback',action='seek',frame=33)['frame']==33;assert agent.call('playback',action='play')['playing'];assert not agent.call('playback',action='pause')['playing']
        w=agent.call('workspace',panel='exports',select=[live.editor.p['clips'][0]['id']],follow=True);assert w['follow'] and len(w['selected'])>=1,w;agent.refuse('Panels','workspace',panel='desktop')
        title=live.editor.p['layers'][0]['id'];agent.call('workspace',isolate=title);assert live.editor.alone==title;agent.refuse('isolate','workspace',isolate='nope');agent.call('workspace',isolate='');assert live.editor.alone is None
        r=agent.call('find_scenes',target=ids['Clip.mp4']);assert r['state']=='finished' and r['result']['cuts']==[],r;agent.refuse('video','find_scenes',target=ids['Song.wav']);agent.refuse('sensitivity','find_scenes',target=ids['Clip.mp4'],sensitivity=0)
        agent.refuse('cannot be kept','export_project',name='Copy',codec='copy')
        r=agent.call('live_agents');assert r['recording'],r;print('PASS playback, panels, selection and live recording',flush=True)
    drive(window)
    def directed():
        work=on(lambda:live.editor.director_panel.work);agent.refuse('No production','production',action='step',step=1);agent.refuse('steps','production',action='start',goal='Reel',steps=[])
        s=agent.call('production',action='start',goal='A short reel',steps=['Cut the footage','Add a title']);assert s['state']=='running' and s['limits']['preview_width']==540 and s['limits']['rounds_left']==3,s
        s=agent.call('production',action='step',step=1,to='doing');assert s['steps'][0]['state']=='doing' and live.editor.agents_panel.tasks[s['who']]=='Cut the footage',s
        title=live.editor.p['layers'][0]['id'];agent.call('batch_operations',operations=[dict(action='layer',mode='set',id=title,properties=dict(size=90))]);assert agent.call('production')['measured']['edits']==1
        on(lambda:live.editor.director_panel.mode.setCurrentText('Eco') or live.editor.director_panel.limits());v=agent.call('preview_range',kind='video',start=0,stop=10,width=900,wait=25)['result'];assert v['width']==360,v
        find=[dict(at=12,ids=[title],kind='text',problem='Title too large',fix='Size 80')];agent.refuse('ids','production',action='review',verdict='revise',findings=[dict(at=1,ids=['x'],problem='y')]);agent.refuse('at','production',action='review',verdict='revise',findings=[dict(at=99999,problem='y')]);agent.refuse('finding','production',action='review',verdict='revise',findings=[])
        s=agent.call('production',action='review',verdict='revise',findings=find);assert s['reviews'][0]['findings'][0]['seconds']==.4 and s['limits']['rounds_left']==2,s
        def click():
            d=live.editor.director_panel;d.refresh();i=next(d.plan.item(n) for n in range(d.plan.count()) if d.plan.item(n).data(256));d.jump(i);return live.editor.f
        assert on(click)==12;on(lambda:live.editor.director_panel.rounds.setValue(1));agent.refuse('revision rounds','production',action='review',verdict='revise',findings=find)
        real=work.started;work.started-=3600;agent.refuse('time budget','batch_operations',operations=[dict(action='marker',at=5)]);agent.refuse('time budget','manage_media',action='bin',ids=[ids['Song.wav']],value='X');agent.call('save_project');work.started=real
        agent.call('production',action='review',verdict='accept');assert agent.call('production',action='finish',note='Done')['state']=='finished'
        agent.call('production',action='start',goal='Again',steps=['One']);on(live.editor.director_panel.cancel);assert live.held and work.state=='cancelled';agent.refuse('paused','batch_operations',operations=[dict(action='marker',at=5)]);on(lambda:live.pause(False));print('PASS plan, review, preview limit, rounds, time budget and cancel',flush=True)
    drive(directed)
    def output():
        e=agent.call('export_project',name='Small',stop=20,width=270,height=480,estimate=True);assert e['estimated_seconds']>0
        j=agent.call('export_project',name='Small',stop=20,width=270,height=480,quality='Small file',wait=25);assert j['state']=='finished' and j['result']['frames']==20 and j['encoder'],j
        agent.refuse('already exists','export_project',name='Small',stop=20);agent.refuse('shape','export_project',name='Wide',width=1920,height=1080)
        j=agent.call('export_project',name='Stopped');x=agent.call('background_jobs',action='cancel',job=j['job'],wait=20);assert x['state']=='cancelled' and not (work/'Reel'/'Stopped.mp4').exists() and not list((work/'Reel').glob('Stopped*')),x
        agent.refuse('fps','live_agents',action='video',options=dict(fps=25));v=agent.call('live_agents',action='video',speed=20,options=dict(size='1280x720',last=4,ending=1,fps=24),wait=25);assert v['state']=='finished' and Path(v['result']['path']).name=='Reel session.mp4' and v['result']['steps']==4,v
        agent.call('save_project');r=agent.call('live_agents',action='stop_recording');s=agent.call('live_agents',action='sessions');assert s;agent.call('live_agents',action='replay',speed=20);agent.call('live_agents',action='end_replay')
        print('PASS export, estimate, cancellation, recording and replay',flush=True)
    drive(output)
    def travel():
        # A project that the user never allowed needs a question. One that is allowed already does not.
        answer.asked.clear();answer.yes=False;agent.refuse('Not approved','open_project',project='Private');assert answer.asked==['Open a project'];answer.yes=True
        answer.asked.clear();s=agent.call('open_project',project='First');assert s['name']=='First' and not answer.asked,answer.asked;answer.asked.clear();s=agent.call('open_project',project='Reel');assert s['name']=='Reel' and s['clips']>=3 and not answer.asked,(s,answer.asked)
        s=agent.call('save_project',save_as='Reel two');assert s['name']=='Reel two';agent.refuse('exists','save_project',save_as='Reel two')
        assert agent.call('project_settings',name='Reel three')['name']=='Reel three';agent.call('project_context');print('PASS open, reopen, save as and rename on one connection',flush=True)
    drive(travel)
    # The user allows every project, closes the application and starts it again. The agent process stays the same.
    live.access.remember(live.project,'Full Editing Access',True);live.announce();other=Agent(STUDIO,'Claude');drive(lambda:other.call('get_application_status'))
    old=live.token;live.editor.close();app.processEvents();assert drive(lambda:other.call('get_application_status'))['project'] is None
    drive(lambda:other.refuse('No project is open','inspect_timeline'));live.enable('Off');h.close();app.processEvents()
    drive(lambda:other.refuse('Ask the user to start it','get_application_status'))
    h=Home();live=h.live;live.resume();assert live.token!=old and live.level=='Full Editing Access'
    s=drive(lambda:other.call('open_project',project='Reel three'));assert s['name']=='Reel three',s;print('PASS application restart without restarting the agent',flush=True)
    key=live.token;live.access.forget();live.enable('Off');drive(lambda:other.refuse('not allowed','get_application_status'));assert not rendezvous(STUDIO).exists();agent.close();other.close();t.stop();h.live.editor.close();h.close();app.processEvents()
    print('PASS revocation');print('PASS desk')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:main(Path(folder).resolve())
