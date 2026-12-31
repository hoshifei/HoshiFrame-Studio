from engine.project import *
from engine.media import mix,Render
import tempfile
p=edit(new(320,180,24),[dict(action='layer',mode='add',kind='Rectangle',at=0,length=48,properties={'color':'#dd5511'}),dict(action='tone',mode='add',properties={})])
q=edit(p,[dict(action='sequence',mode='new',title='Second')])
assert end(q)==0
q=edit(q,[dict(action='layer',mode='add',kind='Sequence',at=10,length=48,properties=dict(sequence='main',width=1000,height=1000))])
assert Render().picture(q,12).getpixel((160,90))[0]==221
assert abs(mix(q,24000,2048)).max()>.01
r=edit(q,[dict(action='sequence',mode='switch',sid='main')])
try:edit(r,[dict(action='layer',mode='add',kind='Sequence',at=0,length=48,properties=dict(sequence=q['sid']))])
except ValueError as ex:assert 'cyclic' in str(ex)
else:raise AssertionError('Accepted circular reference')
r=edit(r,[dict(action='layer',mode='set',id=r['layers'][0]['id'],properties=dict(color='#11dd55')),dict(action='sequence',mode='switch',sid=q['sid'])])
assert Render().picture(r,12).getpixel((160,90))[1]==221
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'nested.hoshiproject'
    save(path,r)
    assert read(path)==r
print('PASS nested video and audio, shared edits, cycle rejection and roundtrip')
