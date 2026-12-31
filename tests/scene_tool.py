"""3D scenes through the real MCP protocol: write, check, change, look, record and export. A folder argument keeps pictures."""
import os,sys,tempfile,time,json,base64
from pathlib import Path
os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
from tests.desk import Agent,Answer,drive,song,start,Home,QSettings,new,save
import studio
from engine.scene_templates import TEMPLATES
def main(root,shots):
    os.environ['HOSHI_TEST']='1';studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));song(root/'Song.wav',4);path=root/'Demo.hoshiproject';save(path,new(1080,1920,30));(root/'tri.obj').write_text('v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n')
    h=Home();h.open(path);live=h.live;live.enable('Edit');live.grant('Full Editing Access') if live.level!='Full Editing Access' else None;answer=Answer();a=Agent(live.project)
    def work():
        g=a.call('scene_3d');assert 'sphere' in g['shapes'] and len(json.dumps(g))<5200,len(json.dumps(g));assert 'burst' in a.call('scene_3d',topic='particles')['properties'];assert 'HOSHI' in a.call('scene_3d',topic='3D title')['source'] and 'firework' in a.call('scene_3d',topic='functions')['functions']
        a.call('live_agents',action='record')
        bad=a.call('scene_3d',action='check',source='sphere(1)\nbox((1,1,1), colr="red")');assert bad['ok'] is False and bad['error']['line']==2;ok=a.call('scene_3d',action='check',source=TEMPLATES['Fireworks']);assert ok['ok'] and ok['totals']['particles']>1000
        a.call('project_context');a.refuse('Line 1','scene_3d',action='create',source='import os');a.call('import_media',paths=[str(root/'Song.wav')],place=True)
        r=a.call('scene_3d',action='create',template='3D title',at=0,length=120,properties=dict(name='Title'));k=r['scene']['layer'];assert r['scene']['totals']['objects']==2
        objects=a.call('scene_3d',action='objects',layer=k);assert any(o['name']=='title' for o in objects['objects'])
        r=a.call('scene_3d',action='edit',layer=k,note='Blue glow',idempotency_key='one',edits=[dict(do='set',object='title',properties=dict(color='#66aaff',rotation='=(0, sin(t) * 20, 0)')),dict(do='append',source='torus(2, 0.03, material=neon, name="hoop")\nmarker(1.5, "hoop")'),dict(do='key',object='hoop',property='scale',frames=[[1,[0,0,0]],[1.5,[1,1,1]]],ease='back')]);assert r['scene']['revision']==4 and 'hoop' in json.dumps(r['scene']['changes'])
        again=a.call('scene_3d',action='edit',layer=k,note='Blue glow',idempotency_key='one',edits=[dict(do='set',object='title',properties=dict(color='#66aaff',rotation='=(0, sin(t) * 20, 0)')),dict(do='append',source='torus(2, 0.03, material=neon, name="hoop")\nmarker(1.5, "hoop")'),dict(do='key',object='hoop',property='scale',frames=[[1,[0,0,0]],[1.5,[1,1,1]]],ease='back')]);assert again['revision']==r['revision']
        now=a.call('scene_3d',action='objects',layer=k,time=1.5,objects=['hoop'])['objects'][0];assert now['properties']['scale']==[1,1,1] and 'scale' in now['animated']
        # A batch with one mistake changes nothing at all.
        before=a.call('scene_3d',action='read',layer=k);a.refuse('nobody','scene_3d',action='edit',layer=k,edits=[dict(do='set',object='title',properties=dict(color='red')),dict(do='set',object='nobody',properties=dict(color='red'))]);assert a.call('scene_3d',action='read',layer=k)['source']==before['source'];assert before['revisions'][-1]['by']
        a.refuse('scene_3d','batch_operations',operations=[dict(action='layer',mode='scene',id=k,do='asset',object='x',value='C:/Windows/x.obj')]);a.refuse('Private or system','scene_3d',action='file',layer=k,path='C:/Windows/System32/x.obj')
        f=a.call('scene_3d',action='file',layer=k,path=str(root/'tri.obj'));assert f['use']=='model("tri")';a.call('scene_3d',action='edit',layer=k,edits=[dict(do='append',source='model("tri", fit=1, position=(0, 1.4, 0), name="flag")')]);a.refuse('no model','scene_3d',action='file',layer=k,name='tri')
        s=a.call('scene_3d',action='listen',layer=k);assert s['peaks']['bass']>.9
        # A coding video that belongs to the revisions, in one batch with temporary names.
        r=a.call('batch_operations',operations=[{'action':'layer','mode':'add','kind':'Code','at':0,'length':120,'properties':dict(x=0,y=700,width=900,height=380,code=a.call('studio_catalog',topic='code')['defaults']),'as':'code'},dict(action='layer',mode='sync',id='$code',source='revisions',scene=k)]);assert r['created'][0]['kind']=='Code'
        assert a.call('scene_3d',action='read',layer=k)['stages']
        a.call('batch_operations',operations=[dict(action='layer',mode='key',id=k,property='opacity',frame=0,value=0),dict(action='layer',mode='key',id=k,property='opacity',frame=20,value=100)]);a.call('undo');a.call('redo')
        img=a.raw('preview_range',kind='frame',start=70,width=360);data=next(c.data for c in img.content if c.type=='image');assert len(data)>8000
        if shots:(Path(shots)/'tool.jpg').write_bytes(base64.b64decode(data))
        c=a.call('check_project');a.call('save_project');j=a.call('export_project',name='Demo',stop=60);j=a.call('background_jobs',job=j['job'],wait=25);n=0
        while j['state'] not in ('finished','failed') and n<3:j=a.call('background_jobs',job=j['job'],wait=25);n+=1
        assert j['state']=='finished',j;print('export',{k:j.get(k) for k in ('compositor','encoder','fps','seconds')});a.call('live_agents',action='stop_recording');return k
    from PySide6.QtCore import QTimer
    t=QTimer();t.timeout.connect(lambda:answer.look(live));t.start(30);k=drive(work,100);assert not answer.asked,answer.asked
    e=live.editor;out=next(root.rglob('Demo*.mp4'))
    import av
    with av.open(str(out)) as f:v=f.streams.video[0];assert (v.width,v.height)==(1080,1920) and sum(1 for _ in f.decode(v))==60
    from engine.project import read
    v=next(v for v in read(path)['layers'] if v['id']==k);assert len(v['revisions'])>=5 and v['assets'];e.dirty=False;a.close();e.close();h.close();t.stop();print('PASS scene_tool')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),sys.argv[1] if len(sys.argv)>1 else None)
