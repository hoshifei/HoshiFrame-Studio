"""Optional local regression: python -m tests.newyear <production directory>."""
import tempfile,sys,time
from pathlib import Path
from .desk import Agent,drive,studio,start,app,QSettings,Home,song
from engine.project import read,end
from engine import linked

def run(root,fixture):
    projects=root/'Projects'
    projects.mkdir()
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat)
    studio.SET.setValue('projects',str(projects))
    home=Home()
    live=home.live
    live.enable('Edit')
    assert live.full
    sound=root/'tone.wav'
    song(sound,1)
    frames=fixture/'Frames'
    video=next(fixture.glob('Coding*.mp4'))
    def produce():
        ask=client.call
        assert ask('get_application_status')['access']=='Full Editing Access'
        ask('create_project',name='Fixture',preset='TikTok',fps=30)
        paths=[str(video),str(sound)]
        a=ask('import_media',paths=paths)
        assert a['count']==2 and ask('import_media',paths=paths)['imported']==a['imported']
        client.refuse('Unsupported','import_media',paths=[str(fixture/'Production.md')])
        client.refuse('Network','import_media',paths=[r'\\\\server\\share\\asset.mp4'])
        t=time.monotonic()
        job=ask('manage_media',action='link',value=str(frames),wait=.1)
        same=ask('manage_media',action='link',value=str(linked.files(linked.find(frames))[0]),wait=.1)
        assert same['job']==job['job'] or same.get('result',{}).get('reused')
        while job['state'] in ('running','queued'):
            job=ask('background_jobs',action='status',job=job['job'],wait=20)
        print(job,flush=True)
        assert job['state']=='finished' and len(job['result']['markers'])==13
        again=ask('manage_media',action='link',value=str(frames))
        assert again['result']['reused'] and len(ask('list_media'))==3
        print('Link seconds',round(time.monotonic()-t,2),flush=True)
        s=ask('project_context')
        ask('batch_operations',revision=s['revision'],operations=[dict(action='append',track='V1',media=job['result']['media'],at=0)])
        ask('save_project')
        result=ask('export_project',name='Proof',stop=12,width=270,height=480,wait=25)
        assert result['state']=='finished',result
        print('PASS NewYear',result,flush=True)
    from bridge.session import STUDIO
    live.access.remember(live.project,'Full Editing Access',True)
    live.announce()
    client=Agent(STUDIO)
    try:drive(produce,240)
    finally:
        client.close()
        live.enable('Off')
        if live.editor:live.editor.dirty=False;live.editor.close()
        home.close()
        app.processEvents()

if __name__=='__main__':
    import os
    assert os.environ.get('HOSHI_TEST')=='1' and not (Path(os.environ['LOCALAPPDATA'])/'HoshiFrame'/'sessions').exists(), 'Use an empty isolated LOCALAPPDATA'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:run(Path(folder),Path(sys.argv[1]))
