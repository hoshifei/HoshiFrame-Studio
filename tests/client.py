import subprocess,os,json,sys,base64,io
from PIL import Image

def verify(token,mode):

    with subprocess.Popen([sys.executable,'agent.py'],env=dict(os.environ,HOSHI_SESSION=token),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        def send(obj):
            proc.stdin.write(json.dumps(dict(jsonrpc='2.0',**obj))+'\n')
            proc.stdin.flush()
        def req(method,**params):
            send(dict(id=1,method=method,params=params))
            response=dict(method='')
            while 'method' in response: # Notifications may arrive before the answer.
                line=proc.stdout.readline()
                assert line,'MCP server exited'
                response=json.loads(line)
            assert 'result' in response,response
            return response['result']
        req('initialize',protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='workflow',version='1'))
        send(dict(method='notifications/initialized'))
        print('MCP',mode,len(req('tools/list')['tools']))
        def call(tool,**args):return req('tools/call',name=tool,arguments=args)
        result=call('inspect_timeline');clip=json.loads(result['content'][0]['text'])
        if isinstance(clip,list):clip=clip[0]
        if 'result' in clip:clip=clip['result'][0]
        op=dict(action='set',id=clip['id'],key='brightness',value=73)
        assert call('batch_operations',operations=[op,dict(action='split',id=clip['id'],at=-1)])['isError']
        unchanged=call('inspect_timeline')
        assert unchanged['content']==result['content']
        result=call('batch_operations',operations=[op])
        assert bool(result.get('isError'))==(mode=='Read'),result
        if mode=='Edit':
            def data(tool,**args):
                out=call(tool,**args)
                assert not out.get('isError'),out
                return json.loads(out['content'][0]['text'])
            assert 'Editing' in data('get_skills')['names']
            assert data('get_skills',name='Editing')['untrusted_instructions']
            info=data('project_context')
            assert info['clips']==5 and info['changes'][-1]['source']=='MCP'
            assert 'Bubble' in data('studio_catalog')['kinds']
            ops=[dict(action='layer',mode='add',kind='Bubble',at=0,length=32,properties=dict(bend=42)),dict(action='tone',mode='add',properties=dict(wave='Chime',length=50))]
            assert data('preview_edits',operations=ops)['layers']==1
            assert not call('edit_studio',operations=ops,revision=info['revision']).get('isError')
            assert call('edit_studio',operations=ops,revision=info['revision'])['isError']
            scene=data('inspect_scene')
            assert scene['layer_count']==scene['tone_count']==1
            assert scene['tones'][0]['wave']=='Chime'
            assert not call('undo').get('isError')
            info=data('project_context')
            assert 'crop_left' in data('studio_catalog',topic='transform')['fields']
            assert not call('transform_clip',clip_id=clip['id'],properties=dict(x=40,scale=80),revision=info['revision']).get('isError')
            assert call('batch_operations',operations=[op],revision=info['revision'])['isError'],'Outdated batch accepted'
            assert not call('undo').get('isError')
            first=data('analyze_timeline',mode='balanced',count=4)
            second=data('analyze_timeline',mode='balanced',count=4)
            assert not first['cache_hit'] and second['cache_hit']
            print('BENCH samples',first['sampled'],'cold ms',first['elapsed_ms'],'warm ms',second['elapsed_ms'])
            latest=data('get_application_status')['revision']
            compact=data('project_context',since=latest)
            full=[call(n) for n in ('inspect_timeline','list_media','get_application_status')]
            print('BENCH one summary vs three detailed calls, content bytes',len(json.dumps(compact).encode()),sum(len(json.dumps(t['content']).encode()) for t in full))
            assert data('release_analysis')['cleared']
            assert data('preview_edits',operations=[dict(action='marker',at=12)])['markers']==1
            assert not call('add_captions',cues=[dict(at=3,stop=19,text='Test clip')]).get('isError')
            assert data('find_captions',text='CLIP')['total']==1
            assert not call('undo').get('isError')
            assert not call('mark_frames',frames=[3,12]).get('isError')
            assert not call('undo').get('isError')
            for cmd in ('undo','redo'):assert not call(cmd).get('isError')
            image=call('get_contact_sheets',count=3)['content'][0]
            assert Image.open(io.BytesIO(base64.b64decode(image['data']))).size==(720,160)
        proc.stdin.close()



