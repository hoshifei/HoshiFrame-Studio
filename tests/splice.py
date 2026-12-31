from engine.project import *
p=new()
p['media']['src']=dict(path=str(Path('src.mp4').resolve()),frames=300,kind='video',audio=True)
p=edit(p,[dict(action='append',at=0,track='V1',media='src')])
for mode,total in [('insert',330),('overwrite',300),('lift',300),('extract',270)]:
    result=edit(p,[dict(action=mode,targets=['V1','A1'],at=120,length=30,start=4,media='src')])
    assert end(result)==total and len(result['clips'])==(6 if mode in ('insert','overwrite') else 4)
    assert all(paired(result,c) for c in result['clips'])
t=edit(p,[dict(action='track',mode=mode,track='A3',name='Music') for mode in ('add','up','rename','solo')])
assert tracks(t)[-2]=='A3' and t['solo']==['A3']
assert 'A3' not in tracks(edit(t,[dict(action='track',mode='remove',track='A3')]))
try:edit(dict(p,locked=['A1']),[dict(action='extract',targets=['V1'],at=120,length=30)])
except ValueError:pass
else:raise AssertionError
print('PASS three-point edits, lift/extract, linked sync, protected edits, track lifecycle')
