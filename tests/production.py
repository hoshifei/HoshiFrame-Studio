"""One complete production made only with MCP tools: python -m tests.production [song.wav] [folder for results]
With a song it also uses the installed speech model. Runs on the normal Qt platform, so exports use the graphics card. Windows stay hidden."""
import os,sys,tempfile,time,shutil,json,traceback
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','windows')
from tests.desk import *
from PySide6.QtCore import Qt
def main(root,music,keep):
    first=Editor.__init__
    def hidden(self,*a,**k):first(self,*a,**k);self.setAttribute(Qt.WA_DontShowOnScreen)
    Editor.__init__=hidden;work=root/'Projects';work.mkdir();media=root/'media';media.mkdir();tune=media/'Tune.wav';shutil.copyfile(music,tune) if music else song(tune,20)
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(work));QStandardPaths=studio.QStandardPaths;QStandardPaths.setTestModeEnabled(True)
    h=Home();live=h.live;live.access.remember('', 'Full Editing Access',True);live.access.allow(media);live.resume();agent=Agent(STUDIO,'Codex');done=[];began=time.monotonic();calls=[0]
    def call(tool,**kw):calls[0]+=1;return agent.call(tool,**kw)
    def note(text):done.append(text);print(f'{len(done):2} {time.monotonic()-began:5.1f} s  {text}',flush=True)
    def finish(job):
        while job['state'] in ('queued','running'):job=call('background_jobs',job=job['job'],wait=25)
        assert job['state']=='finished',job;return job
    def make():
        assert call('get_application_status')['access']=='Full Editing Access';assert 'workflow' in call('studio_catalog',topic='capabilities');note('connected')
        s=call('create_project',name='Night drive',width=1080,height=1920,fps=30,live_agents=True,record_session=True,task='Make a synced code video');assert s['resolution']==[1080,1920] and s['fps']==30;note('project created and set to 1080 × 1920, 30 fps, with a recorded session')
        q=call('production',action='start',goal='A synced code video from one song',steps=['Study the song','Compose','Inspect and revise','Save and export']);assert q['limits']['rounds_left']>0;call('production',action='step',step=1,to='doing')
        m=call('import_media',paths=[str(tune)])['imported'][0];note('media imported');length=min(450,m['frames'])
        a=finish(call('analyze_audio',target=m['id'],highlight_seconds=length/30,wait=25))['result'];best=a['highlights'][0]['start'] if a['highlights'] else 0;best=min(best,m['frames']-length);note(f"song analyzed, {a['bpm']} BPM, range from frame {best}")
        r=call('batch_operations',operations=[dict(action='append',media=m['id'],track='A1',at=0,**{'as':'song'}),dict(action='trim',id='$song',left=best,right=m['frames']-best-length),dict(action='move',id='$song',at=0)]);clip=r['references']['song'];s=call('inspect_items',ids=[clip])[0];assert s['at']==0 and s['length']==length,s
        beat=finish(call('analyze_audio',target=clip,wait=25))['result'];words=[]
        if music:
            t=finish(call('transcribe_audio',target=clip,language='en',wait=25))['result'];words=[p for p in t['phrases'] if p['stop']-p['at']>8];note(f"lyrics transcribed on this computer, {len(t['words'])} words in {len(words)} lines")
        lines=[dict(text='sing("'+p['text'].strip()[:34].replace('"','')+'")',at=max(20,p['at']),stop=p['stop']) for p in words][:7] or [dict(text=f'light[{i}].pulse(beat={i})',at=20+i*60,stop=66+i*60) for i in range(6)]
        for x,y in zip(lines,lines[1:]):
            if y['at']<=x['at']:y['at']=x['at']+20
            x['stop']=min(x['stop'],y['at'])
        ops=[dict(action='beats',frames=beat['beats']),dict(action='layer',mode='add',kind='Gradient',at=0,length=length,properties=dict(color='#0b0d20',accent='#4a1f6e',name='Sky')),dict(action='layer',mode='add',kind='Particles',at=0,length=length,properties=dict(color='#c9b6ff',opacity=60)),
            dict(action='layer',mode='add',kind='Code',at=0,length=length,properties=dict(x=500,y=520,width=900,height=560,glow=30,glow_color='#7c5cff'),**{'as':'code'}),dict(action='layer',mode='sync',id='$code',lines=lines,snap=3),
            dict(action='layer',mode='add',kind='Camera',at=0,length=length,properties=dict(target=dict(layer='$code',follow='line',zoom=135,text=3.2,smooth=.7,speed=60))),
            dict(action='layer',mode='add',kind='Adjustment',at=0,length=length,properties=dict(stack=[dict(name='Bloom',amount=100,enabled=True,params=dict(intensity=60)),dict(name='Vignette',amount=100,enabled=True,params={})])),
            dict(action='layer',mode='add',kind='Text',at=6,length=length-6,properties=dict(text='NIGHT DRIVE',size=110,y=130,width=1300,height=130,font='Bahnschrift'),**{'as':'title'})]
        call('production',action='step',step=1);call('production',action='step',step=2,to='doing');dry=call('preview_edits',operations=ops);r=call('batch_operations',operations=ops);code,title=r['references']['code'],r['references']['title'];note(f"composition with {len(lines)} typed lines synced to the sound, camera and effects, in one batch of {len(ops)}, {len(r['warnings'])} warnings")
        k=call('animate_to_sound',layer=code,property='scale',amount=6,band='low',smooth=2);assert k['result']['keys']>50,k;note('window reacts to the bass')
        v=finish(call('preview_range',kind='video',start=0,stop=min(120,length),width=360,wait=25))['result'];assert v['frames']==min(120,length) and v.get('audio',True);strip=agent.raw('preview_range',kind='strip',start=0,stop=length,count=5,width=200);im=next(c for c in strip.content if c.type=='image');note(f"audiovisual preview made, {v['bytes']//1000} kB")
        if keep:
            import base64
            (keep/'strip.jpg').write_bytes(base64.b64decode(im.data))
        c=finish(call('check_project',wait=25))['result'];hit=[f for f in c['findings'] if f.get('id')==title];assert hit and hit[0]['code']=='text_outside',c;note(f"inspection found: {hit[0]['message']}")
        q=call('production',action='review',verdict='revise',findings=[dict(at=hit[0].get('at',6),ids=[title],kind='text',problem=hit[0]['message'][:200],fix='Smaller title')]);assert q['reviews'][0]['findings'][0]['ids']==[title]
        call('batch_operations',operations=[dict(action='layer',mode='set',id=title,properties=dict(size=44,width=900))]);c=finish(call('check_project',wait=25))['result'];assert not [f for f in c['findings'] if f.get('id')==title] and not c['errors'],c['findings'];note('one targeted fix, inspected again without errors')
        q=call('production',action='review',verdict='accept',note='No findings left');note(f"one revision, reviewed with time and item, {q['measured']['edits']} edits counted");call('save_project');note('project saved');t=time.monotonic();j=finish(call('export_project',name='Night drive',quality='Standard',wait=25));x=j['result'];assert x['frames']==length and (x['width'],x['height'])==(1080,1920) and x['readable'],x;note(f"exported {x['frames']} frames in {time.monotonic()-t:.1f} s, {j['fps']} fps, picture {j['compositor']}, encoder {j['encoder']}")
        s=call('live_agents',action='stop_recording');assert s['saved'];z=call('live_agents',action='replay',session=s['saved'],speed=20);assert z['replaying'];time.sleep(.6);z=call('live_agents');assert z['replay_step']>0,z;call('live_agents',action='end_replay');note(f"session stopped and replayed, {z['steps']} steps")
        call('live_agents',action='end_replay');v=finish(call('live_agents',action='video',session=z.get('session') or s['saved'],speed=5,options=dict(size='1920x1080',ending=3),wait=25))['result'];note(f"session video of {v['steps']} steps, {v['seconds']} s, {v['compositor'][:22]}, {v['encoder']}");q=call('production',action='finish',note='Exported');assert q['state']=='finished'
        if keep:shutil.copyfile(v['path'],keep/'Session.mp4')
        call('create_project',name='Another');s=call('open_project',project='Night drive');assert s['layers' if 'layers' in s else 'clips']>=1 and s['frames']==length;p=call('inspect_scene');assert p['layer_count']==6,p['layer_count'];note('saved project reopened with every layer');return x['path']
    try:
        path=drive(make,240);import av
        with av.open(path) as f:
            sound=np.concatenate([a.to_ndarray().reshape(-1) for a in f.decode(audio=0)]);assert np.abs(sound).max()>.05
        if keep:shutil.copyfile(path,keep/'Production.mp4')
        print('PASS production',calls[0],'tool calls,',round(time.monotonic()-began,1),'s')
    finally:
        if sys.exc_info()[0]:traceback.print_exc()
        if live.editor:live.editor.dirty=False
        live.enable('Off');agent.close();h.live.editor and h.live.editor.close();h.close();app.processEvents()
if __name__=='__main__':
    keep=Path(sys.argv[2]) if len(sys.argv)>2 else None
    if keep:keep.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),Path(sys.argv[1]) if len(sys.argv)>1 else None,keep)
