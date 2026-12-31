from engine.project import *
from engine.tools import nearest

p=new()
p['media']['item']=dict(path=str(Path('sample.mp4').absolute()),frames=180,kind='video',audio=False)
for f in [0,30,60]:
    p['clips'].append(dict(clip(p,'item','V1',f),start=20,length=30))
c=p['clips'][1]
def run(action,**params):
    return edit(p,[dict(action=action,id=c['id'],**params)])['clips']
assert run('slip',delta=-7)[1]['start']==13
assert [i['length'] for i in run('roll',delta=3)]==[30,33,27]
assert [i['at'] for i in run('slide',delta=3)]==[0,33,63]
assert run('ripple_trim',side='left',delta=6)[2]['at']==54
assert run('duplicate',at=110)[3]['at']==110
assert nearest(p,c,31,3)==30
assert run('keyframe',at=31,key='gain',value=80)[1]['keys']['gain']=={'21':80}
for ops in [[dict(action='roll',id=c['id'],delta=55)],[dict(action='slip',id=c['id'],delta=-22)]]:
    try:edit(p,ops)
    except ValueError:pass
    else:raise AssertionError('Accepted invalid edit')
p['locked']=['V1']
try:run('delete')
except ValueError:pass
else:raise AssertionError('Edited locked track')
assert p['clips'][1]==c and end(p)==90
from bridge.context import Cache
from bridge.session import config,identity
import tomllib,json,time
project=identity(Path('test.hoshiproject'))
assert tomllib.loads(config('Codex',project)[0])['mcp_servers']['hoshiframe']['args'][-1]==project
assert 'servers' in json.loads(config('VS Code',project)[0])
cache=Cache(ttl=1)
cache.entries['test']=({},time.monotonic()-3,1)
cache.expire()
assert not cache.entries
print('PASS trims, automation, snapping, protection')
