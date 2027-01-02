"""Files of common recorders, through the real reading, mixing, waveform and refusal code.
Parts: read, sync, ways, convert, agent. The files come from tests.recordings make <folder> (HOSHI_RECORDINGS).
With the packaged FFmpeg the refusals are real. The development FFmpeg decodes more, so those checks say what they skipped."""
import os,sys,tempfile,time
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';os.environ['HOSHI_TEST']='1'
scratch=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);root=Path(scratch.name).resolve();os.environ['LOCALAPPDATA']=str(root/'local');(root/'local').mkdir();os.environ['HOSHI_WAVES']=str(root/'waves')
import av,numpy as np
rec=Path(os.environ['HOSHI_RECORDINGS']);own='libx264' not in av.codecs_available
from engine import diagnose,formats,peaks,streams as S
from engine.media import probe,Decoder,audio_block,RATE
BOTH=['amd-av1-10.mkv','amd1440.mp4','fullrange.mp4','gamebar.mp4','meme.mp4','obs-crash.mkv','obs-hybrid.mp4','obs.mkv','opus.mkv','phone.mp4','screen.avi','screen.webm','shadowplay-av1.mp4','shadowplay.mp4','soundfirst.mp4']
HARD=['high10.mp4','high422.mov','obs444.mkv','prores.mov','dnxhr.mov','odd.mkv']
def read():
    for n in BOTH:
        m=probe(rec/n,30);assert m['kind']=='video' and m['audio'] and 50<=m['frames']<=62,(n,m);d=Decoder(str(rec/n))
        for t in (0,1.,.3,1.7):assert d.frame(t) is not None
        assert audio_block(str(rec/n),0).any(),n
    assert probe(rec/'shadowplay.mp4',30)['rate']==60 and probe(rec/'shadowplay.mp4',30)['sounds']==2
    assert probe(rec/'cover.mp4',30)['kind']=='audio' and probe(rec/'silent.mp4',30)['audio'] is False
    print('PASS',len(BOTH),'recordings keep picture and sound;',av.__version__,'own FFmpeg' if own else 'development FFmpeg')
def sync():
    """The fixtures flash and beep at one second. Sound, waveform and picture must agree on when that is."""
    out={}
    for n in ('obs.mkv','obs-hybrid.mp4','gamebar.mp4','shadowplay.mp4','screen.webm','opus.mkv','soundfirst.mp4'):
        x=np.abs(audio_block(str(rec/n),0)).max(1);a=int(np.argmax(x>.5*x.max()))/RATE;w=peaks.measure(rec/n);lv=w.level[:w.count];b=int(np.argmax(lv>.5*lv.max()))/peaks.HZ;assert abs(a-b)<.012,(n,a,b)
        late=audio_block(str(rec/n),0);out[n]=(round(a,4),round(b,4))
    print('beep (sound, waveform):',out);return out
def ways():
    checked=0
    for n in HARD+['shadowplay-hevc.mp4','phone-hevc.mov']:
        d=diagnose.facts(rec/n);t=diagnose.text(d);assert n not in t and str(rec) not in t and os.environ.get('USERNAME','?').casefold() not in t.casefold()
        if d['usable']=='picture and sound':continue
        checked+=1;assert d['code']=='unsupported_video' and d['usable']=='only the sound' and 'convert' in d['ways'] and 'sound' in d['ways'] and d['video']['codec'] and 'damaged' not in d['problem'],(n,d)
        try:probe(rec/n,30);raise SystemExit('imported '+n)
        except ValueError as exc:assert type(exc) is ValueError and len(str(exc))>40
        assert probe(rec/n,30,picture=False)['kind']=='audio' # The explicit choice still works.
    d=diagnose.facts(rec/'eac3.mp4');cut=root/'cut.mp4';cut.write_bytes(b'\0\0\0\x18ftypmp42\0\0\0\0mp42isom'+b'\0\0\x40\0mdat'+b'x'*9000);c=diagnose.facts(cut);assert c['code']=='unfinished' and c['ways']==['remux'],c
    (root/'bad.mp4').write_bytes(b'x'*500);assert diagnose.facts(root/'bad.mp4')['code']=='damaged' and diagnose.facts(root/'no.mp4')['code']=='missing'
    v=diagnose.facts(rec/'shadowplay.mp4');assert v['video']['variable_rate'] and v['audio_streams']==2 and len(v['warnings'])==2,v
    print('PASS refusals name the reason and a way on:',checked,'of 8 refused here'+('' if own else ' (the development FFmpeg decodes the rest)'));print(diagnose.text(diagnose.facts(rec/'high10.mp4')))
def convert():
    from engine import convert as C
    exe=C.program(os.environ.get('HOSHI_FFMPEG'))
    if not exe:return print('SKIPPED no ffmpeg.exe on this computer')
    for n,kind in (('high10.mp4','lossless'),('obs444.mkv','h264'),('shadowplay-hevc.mp4','h264'),('prores.mov','lossless')):
        before=(rec/n).read_bytes();dest=root/(Path(n).stem+C.KINDS[kind][1]);r=C.make(rec/n,dest,kind,exe);m=probe(dest,30);assert m['kind']=='video' and m['audio'] and (rec/n).read_bytes()==before and not list(root.glob('*.part*')),r
    print('PASS converted copies with',exe)
def agent():
    from tests.desk import studio,app,drive,QSettings,Home,Agent,new,save
    from bridge.session import STUDIO
    from PIL import Image
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));path=root/'A.hoshiproject';save(path,new(1280,720,60));h=Home();h.open(path);live=h.live;live.grant('Full Editing Access');a=Agent(STUDIO)
    tell=lambda *n,**k:drive(lambda:a.call('import_media',paths=[str(rec/x) for x in n],**k));e=live.editor
    for track in ('V1','A1','A2',None):
        r=tell('obs.mkv',place=dict(track=track,at=0) if track else True);got=sorted(c['track'][0] for c in r['clips']);assert got==['A','V'],(track,r);v,s=(next(c for c in e.p['clips'] if c['id']==x['id']) for x in sorted(r['clips'],key=lambda c:c['track'],reverse=True));assert v['link']==s['link'] and v['at']==s['at'] and v['length']==s['length'];e.undo()
    r=tell('obs.mkv',place=dict(track='A1',at=0,part='audio'));assert [c['track'] for c in r['clips']]==['A1']
    k=r['imported'][0]['id'];assert r['imported'][0]['sounds']==2;drive(lambda:a.call('batch_operations',operations=[dict(action='append',media=k,track='V1',at=300)]) if a.call('project_context') else 0);clip=next(c for c in e.p['clips'] if c['track']=='V1')
    j=drive(lambda:a.call('manage_media',action='extract_audio',ids=[k],track=2,clip=clip['id'],wait=25));c=next(c for c in e.p['clips'] if c['id']==j['result']['clip']);assert c['at']==clip['at'] and abs(c['length']-clip['length'])<=2,(j,c);print('PASS pictures, linked sound, and the second sound track of a recording in step',flush=True)
    d=drive(lambda:a.call('manage_media',action='diagnose',ids=[k],value=[str(rec/'high10.mp4')]));assert len(d)==2 and d[0]['usable']=='picture and sound' and str(rec) not in d[1]['report'],d
    if own:
        r=tell('high10.mp4',place=True);assert not r['imported'] and not r['clips'] and r['failed'][0]['code']=='unsupported_video' and 'convert' in r['failed'][0]['ways'],r
    e.commit(dict(e.p,locked=['V1','V2']));r=tell('gamebar.mp4',place=True);assert r['not_placed'] and not r['clips'],r
    e.commit(dict(e.p,locked=[]));frames=[Image.new('RGB',(64,48),(i*40,0,0)) for i in range(6)];frames[0].save(root/'meme.gif',save_all=True,append_images=frames[1:],duration=100,loop=0);r=drive(lambda:a.call('import_media',paths=[str(root/'meme.gif')],place=True));assert r['imported'][0]['kind']=='video',r
    dec=Decoder(str(root/'meme.gif'));reds=[dec.frame(t).to_ndarray(format='rgb24')[20,20,0] for t in (0,.25,.5,.1)];assert reds[0]<reds[1]<reds[2] and reds[3]<reds[2],reds
    a.close();e.dirty=False;e.close();h.close();app.processEvents();print('PASS import by an agent, diagnosis, locked tracks and GIF')
if __name__=='__main__':
    for part in sys.argv[1:] or ['read','sync','ways']:globals()[part]()
    print('PASS media files')
