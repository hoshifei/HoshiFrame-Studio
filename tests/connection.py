"""A lasting agent registration, restarts, retries and jobs, through the real agent process. Parts: sessions, jobs."""
import os,sys,tempfile,time,threading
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
def sessions():
    one,two=prepare('One','Two');h=Home();live=h.live
    # The registration names one project, as the user's Codex configuration does. It never changes in this test.
    agent=Agent(identity(one));drive(lambda:agent.refuse('Ask the user to start it','get_application_status'))
    live.tell();drive(lambda:agent.refuse('not allowed','get_application_status'))
    h.open(two);live.access.remember(live.project,FULL);live.grant(FULL);drive(lambda:agent.refuse('for one project only','get_application_status'))
    text=drive(lambda:agent.refuse('registration can stay','get_application_status'));assert 'Two' not in text and str(root) not in text
    live.access.remember(live.project,FULL,True);live.announce();s=drive(lambda:agent.call('get_application_status'))
    assert s['name']=='Two' and s['registration']==dict(project=identity(one),open=False),s;print('PASS a registration for one project reaches the application while another is open',flush=True)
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
    for part in sys.argv[1:] or ['sessions']:dict(sessions=sessions,jobs=works)[part]()
    app.processEvents();print('PASS connection')
