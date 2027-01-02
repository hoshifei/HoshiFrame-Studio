"""A lasting agent registration, restarts, retries and jobs, through the real agent process. Parts: sessions, jobs."""
import json,os,sys,tempfile,time,threading
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';os.environ['HOSHI_TEST']='1'
scratch=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);root=Path(scratch.name).resolve();os.environ['LOCALAPPDATA']=str(root/'local');(root/'local').mkdir()
from tests.desk import studio,app,drive,QSettings,Home,Agent,new,save,film
from bridge.session import STUDIO,identity,presence,publish,rendezvous,sweep,discover
from work import jobs
from engine.project import read
FULL='Full Editing Access'
def prepare(*names):
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat);work=root/'Projects';work.mkdir();studio.SET.setValue('projects',str(work));out=[]
    for n in names:out.append(work/(n+'.hoshiproject'));save(out[-1],new(320,180,30))
    return out
def ops(text):return [dict(action='layer',mode='add',kind='Text',at=0,length=30,properties=dict(text=text))]
def plain(r):
    """The answer as a simple client reads it, without unpacking anything."""
    import json
    return getattr(r,'structured_content',None) or json.loads(r.content[0].text)
def names():
    """No tool may use the name of a field that every request carries."""
    import ast
    from pathlib import Path
    taken={'tool','client','agent','rid','aimed','only','registered'};found=0
    for n in ast.walk(ast.parse((Path(__file__).resolve().parents[1]/'agent.py').read_text('utf8'))):
        if isinstance(n,ast.Call) and getattr(n.func,'id','') in ('ask','send'):
            found+=1;given=[k for k in n.keywords]+[k for d in n.keywords if d.arg is None and isinstance(d.value,ast.Call) for k in d.value.keywords]
            assert not taken&{k.arg for k in given},(n.lineno,taken&{k.arg for k in given})
    assert found>40,found
def sessions():
    names()
    one,two=prepare('One','Two');h=Home();live=h.live
    # The registration names one project, as the user's Codex configuration does. It never changes in this test.
    agent=Agent(identity(one));drive(lambda:agent.refuse('Ask the user to start it','get_application_status'))
    live.tell();drive(lambda:agent.refuse('not allowed','get_application_status'))
    h.open(two);live.access.remember(live.project,FULL);live.grant(FULL);s=drive(lambda:agent.call('get_application_status'))
    assert s['name']=='Two' and s['registration']['open'] is False and s['working_in']['project']==identity(one) and s['permissions']['edit'],s
    # An old registration for one project reaches the application, but never edits another project without asking for it.
    drive(lambda:agent.refuse('other_project','project_context'));s=drive(lambda:agent.call('select_project',project=identity(two)));assert s['project']==identity(two);drive(lambda:agent.call('project_context'));print('PASS a registration for one project reaches the application while another is open',flush=True)
    live.access.remember(live.project,FULL,True)
    s=drive(lambda:agent.call('open_project',project='One'));assert s['name']=='One';assert drive(lambda:agent.call('get_application_status'))['registration']['open'];drive(lambda:agent.call('open_project',project='Two'))
    # A session file that a crash left behind does not block the good one.
    publish(identity(one),'ab'*32);live.renew();assert drive(lambda:agent.call('get_application_status'))['name']=='Two';publish('1'*24,'cd'*32);assert sweep()>=1 and not rendezvous('1'*24).exists() and discover(STUDIO)==live.token
    live.grant('Read Only');drive(lambda:agent.refuse('Edit permission','save_project'));live.grant(FULL);print('PASS project switching, crash leftovers, renewed key and changed permission',flush=True)
    # Two clients. The second one's edit makes the first one's revision old.
    other=Agent(STUDIO,'Claude');r=drive(lambda:agent.call('project_context'));drive(lambda:other.call('project_context'));drive(lambda:other.call('batch_operations',operations=ops('B')))
    drive(lambda:agent.refuse('stale_revision','batch_operations',operations=ops('A')));drive(lambda:agent.call('project_context'))
    call=lambda who,text='A':who.call('batch_operations',operations=ops(text),idempotency_key='title')
    first=drive(lambda:call(agent));assert drive(lambda:call(agent))==first;drive(lambda:agent.call('save_project'));e=live.editor;assert len(e.p['layers'])==2
    # Client and application both restart. The same request still runs only once.
    agent.close();e.close();app.processEvents();live.enable('Off');h.close();h=Home();live=h.live;live.resume();again=Agent(identity(one))
    s=drive(lambda:again.call('open_project',project='Two'));drive(lambda:again.call('project_context'));assert drive(lambda:call(again))==first and len(live.editor.p['layers'])==2
    drive(lambda:again.refuse('different operations','batch_operations',operations=ops('C'),idempotency_key='title'))
    # The project as it was before that edit does not know the answer, so the request runs.
    live.editor.dirty=False;live.editor.close();app.processEvents();q=read(two);q['layers']=q['layers'][:1];save(two,q)
    drive(lambda:again.call('open_project',project='Two'));drive(lambda:again.call('project_context'));drive(lambda:call(again));assert len(live.editor.p['layers'])==2
    print('PASS stale revisions between clients and safe repetition after a restart of both sides',flush=True)
    live.editor.close();app.processEvents();again.close();other.close();live.enable('Off');h.close();assert Path(str(two)+'.recovery').exists()
def once():
    """One registration for the application, access to one project only, through everything that used to break it."""
    from bridge.access import Access
    one,two,three=prepare('One','Two','Three');film(root/'Clip.mp4',4);h=Home();live=h.live;h.open(one);live.access.remember(live.project,FULL);live.grant(FULL);agent=Agent(STUDIO)
    assert not live.access.data['everywhere'] and discover(STUDIO)==live.token
    s=drive(lambda:agent.call('get_application_status'));assert s['permissions']['edit'] and not s['permissions']['asks_before_each_change'] and 'not needed' in s['permissions']['note'],s
    drive(lambda:agent.call('import_media',paths=[str(root/'Clip.mp4')],place=True));assert sorted(c['track'] for c in live.editor.p['clips'])==['A1','V1'];edit=lambda t,**k:agent.call('batch_operations',operations=ops(t),**k);drive(lambda:edit('a'));drive(lambda:agent.call('save_project'))
    print('PASS access to the open project is enough to import, edit and save',flush=True)
    # The person opens a project that is not allowed. The agent is told so, sees nothing of it, and can return.
    e=live.editor;e.close();app.processEvents();h.open(two);app.processEvents();assert live.barred and live.mode=='Read'
    s=drive(lambda:agent.call('get_application_status'));assert s['name'] is None and 'clips' not in s and not s['permissions']['read'],s
    why=drive(lambda:agent.refuse('project_not_allowed','project_context'));assert 'permission' in why and 'this one project is enough' in why
    drive(lambda:agent.refuse('Edit permission' if False else 'project_not_allowed','save_project'));answer=live.ask
    rows={r['name']:r for r in drive(lambda:agent.call('list_projects'))['projects']};assert rows['One']['allowed'] and not rows['Two']['allowed']
    s=drive(lambda:agent.call('select_project',project=rows['One']['project']));assert s['name']=='One' and live.level==FULL;drive(lambda:edit('b'))
    print('PASS a project that is not allowed stays closed, the way back needs no person',flush=True)
    # A project that is not allowed is opened only when a person agrees.
    def no():
        if live.ask and live.ask.isVisible():live.ask.done(65536)
    from PySide6.QtCore import QTimer
    t=QTimer();t.timeout.connect(no);t.start(30);live.editor.save();drive(lambda:agent.refuse('Not approved','open_project',project='Three'));t.stop();assert live.editor.path==one
    # A working copy: new ID, allowed, chosen, original untouched, undo and media kept.
    before=one.read_bytes();drive(lambda:edit('unsaved'));n=len(live.editor.history);c=drive(lambda:agent.call('duplicate_project',name='One copy'))
    assert c['project']==live.project!=identity(one) and c['original']['project']==identity(one) and c['revision']==live.revision and Path(c['path']).is_file() and one.read_bytes()==before and len(live.editor.history)==n,c
    drive(lambda:edit('in the copy'));drive(lambda:agent.call('undo'));drive(lambda:agent.call('redo'));drive(lambda:agent.call('save_project'));assert one.read_bytes()==before and len(read(c['path'])['layers'])==4 and len(read(one)['layers'])==2
    assert live.access.level(c['project'])==FULL and live.access.level(identity(one))==FULL
    s=drive(lambda:agent.call('save_project',save_as='Third name'));assert s['original']==c['project'];drive(lambda:edit('after save as'));drive(lambda:agent.call('project_settings',name='Renamed'));drive(lambda:edit('after rename'));drive(lambda:agent.call('save_project'))
    last=live.project;side=drive(lambda:agent.call('duplicate_project',name='Later',open=False));assert not side['selected'] and live.project==last;s=drive(lambda:agent.call('select_project',project=side['project']));assert s['project']==side['project'];drive(lambda:agent.call('select_project',project=last));print('PASS working copies, Save As and renaming',flush=True)
    # The person moves the window to another allowed project in the middle of a task. Nothing is edited there.
    live.access.data['projects'][identity(three)]=FULL;live.access.save();live.editor.close();app.processEvents();h.open(three);assert not live.barred
    why=drive(lambda:agent.refuse('other_project','batch_operations',operations=ops('wrong place')));assert last in why and live.project in why and not live.editor.p.get('layers');drive(lambda:agent.refuse('other_project','project_context'))
    other=Agent(STUDIO,'Claude');drive(lambda:other.call('project_context'));drive(lambda:other.call('batch_operations',operations=ops('right place')));drive(lambda:agent.refuse('other_project','undo'))
    drive(lambda:agent.call('select_project',project=last,unsaved='save'));drive(lambda:edit('c'));drive(lambda:other.refuse('other_project','project_context'));print('PASS an edit never lands in a project the agent did not choose',flush=True)
    # A restart of HoshiFrame, with the clients left running. At the start no project is open.
    live.editor.save();live.editor.close();app.processEvents();live.enable('Off');h.close();h=Home();live=h.live;assert live.mode=='Off';live.resume();assert live.mode!='Off'
    s=drive(lambda:agent.call('get_application_status'));assert s['project'] is None and s['working_in']['project']==last;drive(lambda:agent.refuse('no_project','project_context'));drive(lambda:agent.call('select_project',project=last));drive(lambda:edit('after restart'))
    # A crash leaves its address behind. The next window replaces it. A second window that closes does not take the address away.
    publish(STUDIO,'ab'*32);live.present();assert discover(STUDIO)==live.token;rendezvous(STUDIO).unlink();live.present();assert discover(STUDIO)==live.token;drive(lambda:edit('after crash'))
    live.access.forget();live.grant('Off');drive(lambda:agent.refuse('access_off','project_context'));assert not rendezvous(STUDIO).exists()
    assert drive(lambda:agent.refuse('access_off','select_project',project='One'));print('PASS restart, crash leftovers and revocation',flush=True)
    # A registration bound to one project refuses every other one.
    live.grant(FULL);live.access.remember(live.project,FULL);mine=live.project
    class Only(Agent):pass
    import tests.desk as desk
    plain_=desk.arguments;desk.arguments=lambda k:plain_(k,only=True)
    b=Agent(mine);drive(lambda:b.call('project_context'));drive(lambda:b.refuse('bound_to_one_project','open_project',project='One'));drive(lambda:b.refuse('bound_to_one_project','duplicate_project',name='No'));desk.arguments=plain_
    live.editor.save();live.editor.close();app.processEvents();live.access.data['projects'][identity(one)]=FULL;h.open(one);drive(lambda:b.refuse('other_project','project_context'));drive(lambda:b.refuse('bound_to_one_project','select_project',project='One'));drive(lambda:b.call('select_project',project=mine));print('PASS a registration for one project only',flush=True)
    # Errors say what kind they are.
    why=lambda *a,**k:json.loads(drive(lambda:agent.refuse(*a,**k)).rsplit('\n',1)[1])
    drive(lambda:agent.call('select_project',project=mine));assert why('','manage_media',action='inspect',ids=['nothing'])['code']=='unknown_id'
    drive(lambda:agent.call('project_context'));live.editor.commit(dict(live.editor.p,locked=['V1']));drive(lambda:agent.call('project_context'));k=live.editor.p['clips'][0]['id']
    assert why('','batch_operations',operations=[dict(action='delete',id=k)])['code']=='locked_track'
    live.pause(True);assert why('','batch_operations',operations=ops('x'))['kind']=='permission';live.pause(False)
    for a in (agent,other,b):a.close()
    live.editor.dirty=False;live.editor.close();app.processEvents();live.enable('Off');h.close()
def works():
    one,=prepare('One');film(root/'Clip.mp4',20);h=Home();live=h.live;live.access.remember('x',FULL,True);h.open(one);agent=Agent(STUDIO)
    out=drive(lambda:agent.call('import_media',paths=[str(root/'Clip.mp4')],place=True));assert out['count']==1
    def flow():
        j=agent.call('export_project',name='A',stop=60,wait=0);assert j['state'] in ('queued','running','finished')
        v=plain(agent.raw('background_jobs',action='status',job=j['job'],wait=25));assert v['state']=='finished' and v['job']==j['job'],v # Same shape as export_project.
        v=plain(agent.raw('background_jobs',action='list'));assert v['result'][-1]['job']==j['job']
        (one.parent/'A.mp4').stat();agent.refuse('already exists','export_project',name='A',stop=60)
    drive(flow)
    def video():
        agent.call('live_agents',action='record');agent.call('batch_operations',operations=ops('one'));agent.call('batch_operations',operations=ops('two'));s=agent.call('live_agents',action='stop_recording');assert s['saved']
        v=agent.call('live_agents',action='video',speed=20,options=dict(size='1280x720',ending=1,fps=24),wait=25);assert v['state']=='finished',v
    drive(lambda:agent.call('project_context'));drive(video)
    # The client goes away during an export. A new one finds the result.
    started=drive(lambda:agent.call('export_project',name='B',width=640,height=360))['job'];agent.close();second=Agent(STUDIO)
    assert drive(lambda:second.call('background_jobs',job=started,wait=25))['state']=='finished' and (one.parent/'B.mp4').is_file()
    print('PASS one job shape, a client that leaves during an export, and a new client that finds its result',flush=True)
    # The situation that stopped the test run in December: a window that nobody sees closes during an export with unsaved edits.
    drive(lambda:second.call('project_context'));drive(lambda:second.call('batch_operations',operations=ops('unsaved')))
    j=drive(lambda:second.call('export_project',name='C',width=1920,height=1080));job=jobs().find(j['job']);assert not job.over
    a=time.monotonic();done=threading.Event();threading.Thread(target=lambda:done.wait(20) or os._exit(9),daemon=True).start()
    live.editor.close();h.close();done.set();assert job.state=='cancelled' and not (one.parent/'C.mp4').exists() and not list(one.parent.glob('*.part*')) and Path(str(one)+'.recovery').exists(),(job.state,list(one.parent.iterdir()))
    second.close();print('PASS closing during an export takes',round(time.monotonic()-a,2),'s, leaves no half file and keeps a recovery copy')
if __name__=='__main__':
    for part in sys.argv[1:] or ['sessions']:dict(sessions=sessions,jobs=works,once=once)[part]()
    app.processEvents();print('PASS connection')
