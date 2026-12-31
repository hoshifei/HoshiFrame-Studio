"""Voice engine without downloads. part engine uses a tiny stand-in, part kokoro the model already on this computer."""
import os,sys,tempfile,time,json,hashlib,threading,io,wave
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from copy import deepcopy
from engine import voices,narration
from engine.voices import *
from engine.narration import *
from engine.resources import limits
PARTS=[a for a in sys.argv[1:] if a in ('engine','kokoro','panel')];SHOTS=next((Path(a) for a in sys.argv[1:] if a not in PARTS),None)
def part(n):return not PARTS or n in PARTS
def refused(fn,*a,**k):
    try:fn(*a,**k)
    except ValueError as exc:return str(exc)
    raise AssertionError('Accepted')
def nothing(*a,**k):raise AssertionError('A test tried to download something')
voices.urllib.request.build_opener=nothing
REAL=list(voices.CATALOG)
FAKE='''
import sys,json,wave,time,os
s=json.loads(sys.stdin.readline());print(json.dumps(dict(ready=True,device='cpu',load=0)),flush=True)
for line in sys.stdin:
    j=json.loads(line);open(sys.argv[0]+'.log','a').write(j['text']+chr(10))
    if 'crash' in j['text']:os._exit(4)
    if 'slow' in j['text']:time.sleep(20)
    n=int(2400*len(j['text'])/j['speed']/10)
    with wave.open(j['out'],'wb') as w:w.setparams((1,2,24000,0,'NONE',''));w.writeframes(bytes([1,0])*n)
    print(json.dumps(dict(id=j['id'],seconds=n/24000,took=0)),flush=True)
'''
if part('engine'):
    text='Dr. Smith met J. Doe at 3.5 km. "Really?" she asked! Yes…  It works, e.g. here.\nNew line here.\n\n'+'word, '*150+'end.'
    parts=split(text);assert [p['text'] for p in parts[:6]]==['Dr. Smith met J. Doe at 3.5 km.','"Really?"','she asked!','Yes…','It works, e.g. here.','New line here.'] and parts[5]['paragraph'] and not parts[1]['paragraph'];assert ''.join(''.join(p['text'].split()) for p in parts)==''.join(text.split()) and max(len(p['text']) for p in parts)<=380
    for bad in (dict(voice='x'),dict(speed=3),dict(sentences=[]),dict(sentences=[dict(text='...')]),dict(engine='piper'),dict(run=1)):refused(check,dict(sentences=[dict(text='a')])|bad)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);data={'config.json':b'{}','kokoro-v1_0.pth':b'm'*600000,'voices/am_adam.pt':b'v'*100};e=deepcopy(engine('kokoro'));e['voices']={'am_adam':e['voices']['am_adam']}
        for f in e['files']+[e['voices']['am_adam']['file']]:f.update(size=len(data[f['path']]),sha256=hashlib.sha256(data[f['path']]).hexdigest())
        voices.CATALOG[:]=[e]+[v for v in voices.CATALOG if v['id']!='kokoro']
        # Install: checksum, size, cancel, disk space. A bad download leaves nothing behind.
        m=Models(root/'models',root/'hub');asked=[]
        def web(req,timeout):asked.append(req.full_url);return io.BytesIO(data[req.full_url.split(e['revision']+'/')[1]])
        assert m.state(e)=='Not installed' and m.size(e,'am_adam')==600102;seen=[];m.install(e,'am_adam',lambda a,b:seen.append((a,b)),open_=web);assert seen[-1]==(600102,600102) and m.state(e)=='Installed' and m.voices(e)==['am_adam'] and not m.verify(e,'am_adam') and all(u.startswith('https://huggingface.co/hexgrad/') for u in asked)
        m.install(e,'am_adam',open_=nothing);p=m.own(e,e['files'][1]);p.write_bytes(b'x'*600000);assert m.verify(e)==['kokoro-v1_0.pth'];assert m.remove(e)==600102 and not (root/'models/kokoro').exists()
        assert 'checksum' in refused(m.install,e,open_=lambda r,timeout:io.BytesIO(b'z'*len(data[r.full_url.split(e['revision']+'/')[1]])));assert 'larger' in refused(m.install,e,open_=lambda r,timeout:io.BytesIO(b'z'*900000))
        stop=threading.Event()
        try:m.install(e,progress=lambda a,b:stop.set(),cancel=stop,open_=web);raise SystemExit('Not cancelled')
        except Cancelled:pass
        assert not list((root/'models').rglob('*.part'));keep,voices.RESERVE=voices.RESERVE,1<<60;assert 'space' in refused(m.install,e,open_=web);voices.RESERVE=keep
        assert 'not supported' in refused(m.install,engine('f5-tts'),open_=nothing)
        # Files of other programs are used but never removed, and moving keeps everything.
        for f in e['files']:q=m.shared(e,f);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data[f['path']])
        m.remove(e);assert m.state(e)=='Installed' and m.remove(e)==0 and m.shared(e,e['files'][0]).is_file();m.install(e,'am_adam',open_=web);assert m.relocate(root/'other')>=1 and m.voices(e)==['am_adam'] and (root/'other/kokoro/voices/am_adam.pt').is_file()
        print('PASS catalog, install, checksums, cancel, removal and moving')
        fake=root/'fake.py';fake.write_text(FAKE);log=Path(str(fake)+'.log');n=Narrator(m,root/'cache',sys.executable,fake);spoken=lambda:log.read_text().split('\n')[:-1] if log.is_file() else []
        script=dict(sentences=[dict(text='First one.',paragraph=True),dict(text='Second sentence.'),dict(text='First one.'),dict(text='New part.',paragraph=True)],gap=.1,pause=.4);got=[]
        paths=n.generate(script,lambda *a:got.append(a));w=n.workers[0];assert sorted(g[0] for g in got)==[0,1,2,3] and spoken()==['First one.','Second sentence.','New part.'],'A repeated sentence was made twice'
        times=join(script,paths,root/'all.wav');assert abs(length(root/'all.wav')-(sum(map(length,paths))+.6))<.001 and abs(times[3][0]-times[2][1]-.4)<.001
        script['sentences'][1]=dict(text='Second, changed.',speed=1.2);n.generate(script);assert spoken()[3:]==['Second, changed.'] and n.workers[0] is w and n.stats['reused']==3,'Only the changed sentence is made again'
        # Crash, cancel and the shared limit for heavy work.
        assert 'stopped' in refused(n.generate,dict(sentences=[dict(text='crash')]));assert not n.workers;n.generate(dict(sentences=[dict(text='fine again')]))
        stop=threading.Event();threading.Timer(.5,stop.set).start();t=time.monotonic()
        try:n.generate(dict(sentences=[dict(text='slow')]),cancel=stop);raise SystemExit('Not cancelled')
        except Cancelled:assert time.monotonic()-t<3 and not limits.heavy.locked()
        assert limits.heavy.acquire(timeout=1);stop=threading.Event();threading.Timer(.3,stop.set).start()
        try:n.generate(dict(sentences=[dict(text='waits')]),cancel=stop);raise SystemExit('Did not wait')
        except Cancelled:limits.heavy.release()
        narration.memory=lambda:(9000,16000);limits.set('Performance');n.generate(dict(sentences=[dict(text=f'Number {i}.') for i in range(9)]));assert len(n.workers)==2;limits.set('Balanced');pid=n.workers[0].process
        narration.IDLE=.2;n.generate(dict(sentences=[dict(text='Last.')]));time.sleep(.8);assert not n.workers and pid.poll() is not None,'Idle workers keep their memory'
    print('PASS splitting, cache, single sentences, crash, cancel, limits and idle unloading')
if part('kokoro'):
    voices.CATALOG[:]=REAL
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        n=Narrator(Models(Path(tmp)/'none'),Path(tmp)/'cache');e=engine('kokoro');assert n.models.state(e)=='Installed' and 'am_adam' in n.models.voices(e);S=split('The harbor wakes slowly, and the first boats leave before sunrise. By noon the market is loud with voices, music and the smell of bread. In the evening we cut those hours into ninety seconds.')
        t=time.monotonic();first=[];paths=n.generate(dict(sentences=S),lambda *a:first.append(time.monotonic()-t));cold=dict(n.stats);w=n.workers[0];raw=paths[0].read_bytes();rms=__import__('numpy').frombuffer(raw[44:],'<i2').astype('f').std();assert rms>300,rms
        S[1]['text']='By noon the market is loud.';n.generate(dict(sentences=S));warm=dict(n.stats);assert n.workers[0] is w and warm['reused']==2;paths[0].unlink();n.generate(dict(sentences=S));assert paths[0].read_bytes()==raw,'The same sentence sounds different';n.close()
        print(f"PASS Kokoro on {cold['device']}: load {w.load} s, first sentence after {first[0]:.1f} s, {cold['made']} s audio in {cold['took']} s, one changed sentence {warm['took']} s")
if part('panel'):
    from tests.voice_panel import run;run(SHOTS)
sys.stdout.flush();os._exit(0)
