"""A long gameplay recording edited by an agent from import to export, with measurements. Parts: edit (default), switch.

    HOSHI_MINUTES=18 python -m tests.longform edit
The recording is ten seconds of H.264 with two sound tracks, repeated as packets, so it is long but quickly made."""
import json,os,sys,tempfile,time,ctypes
from ctypes import wintypes
from pathlib import Path
os.environ['QT_QPA_PLATFORM']=os.environ.get('QT_QPA_PLATFORM','offscreen');os.environ['HOSHI_TEST']='1'
scratch=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);root=Path(scratch.name).resolve();os.environ['LOCALAPPDATA']=str(root/'local');(root/'local').mkdir();os.environ['HOSHI_WAVES']=str(root/'waves')
import av
from PIL import Image,ImageDraw
from tests.desk import studio,app,drive,QSettings,Home,Agent,new,save,song
from bridge.session import STUDIO
MINUTES=float(os.environ.get('HOSHI_MINUTES','16'));SOURCE=Path(os.environ['HOSHI_RECORDINGS'])/'shadowplay-long.mp4'
ROUNDS=int(os.environ.get('HOSHI_ROUNDS',1))
class Memory(ctypes.Structure):_fields_=[('cb',wintypes.DWORD),('f',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in 'a b c d e f2 g h private'.split()]
def mb():
    m=Memory();m.cb=ctypes.sizeof(m);ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1),ctypes.byref(m),m.cb);return round(m.private/2**20)
def recording(path,minutes):
    """Repeat the packets of a short file. Times grow, nothing is encoded again."""
    with av.open(str(SOURCE)) as src:
        kinds=[s for s in src.streams];packets=[p for p in src.demux() if p.dts is not None];span=max(float(s.duration*s.time_base) for s in src.streams.video)
        with av.open(str(path),'w') as out:
            to={s.index:out.add_stream_from_template(s) for s in kinds};times=round(minutes*60/span)
            for n in range(times):
                for p in packets:
                    if n and p.dts<0:continue # The first sound packet lies before zero. It would overlap the round before.
                    q=av.Packet(bytes(p));q.time_base=p.time_base;shift=round(n*span/p.time_base);q.pts=p.pts+shift;q.dts=p.dts+shift;q.duration=p.duration;q.is_keyframe=p.is_keyframe;q.stream=to[p.stream.index];out.mux(q)
def main():
    media=root/'media';media.mkdir();t0=time.monotonic();recording(media/'Gameplay.mp4',MINUTES);song(media/'Music.wav')
    Image.new('RGB',(900,600),'#dd3355').save(media/'meme.png');gif=[Image.new('RGB',(200,200),(40*i,80,160)) for i in range(5)];gif[0].save(media/'react.gif',save_all=True,append_images=gif[1:],duration=120,loop=0)
    print('made',round((media/'Gameplay.mp4').stat().st_size/1e6),'MB in',round(time.monotonic()-t0,1),'s',flush=True)
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));path=root/'Long.hoshiproject';save(path,new(1920,1080,60));h=Home();h.open(path);live=h.live;live.grant('Full Editing Access');a=Agent(STUDIO);e=live.editor;lat={};out={}
    def call(tool,**k):
        t=time.monotonic();r=a.call(tool,**k);lat.setdefault(tool,[]).append(time.monotonic()-t);return r
    memory=[mb()];steady=[]
    def work():
        t=time.monotonic();r=call('import_media',paths=[str(f) for f in sorted(media.iterdir())]);out['import_s']=round(time.monotonic()-t,2);ids={Path(m['name']).stem:m['id'] for m in r['imported']};assert len(ids)==4 and not r['failed'],r
        g=next(m for m in r['imported'] if m['name']=='Gameplay.mp4');assert g['kind']=='video' and g['sounds']==2 and abs(g['seconds']-MINUTES*60)<2,g
        call('project_context');r=call('batch_operations',operations=[dict(action='append',media=ids['Gameplay'],track='V1',at=0),dict(action='track',mode='add',track='A3')]);clip=next(c for c in e.p['clips'] if c['track']=='V1')['id']
        j=call('manage_media',action='extract_audio',ids=[ids['Gameplay']],track=2,clip=clip,wait=25)
        while j['state'] in ('queued','running'):j=call('background_jobs',action='status',job=j['job'],wait=25)
        assert j['state']=='finished' and j['result'].get('clip'),j;out['second_sound_s']=round(sum(lat['manage_media']),1);memory.append(mb())
        # Cut every 20 seconds and take 2 seconds out, on all tracks of the recording.
        total=round(MINUTES*3600);tracks=sorted({c['track'] for c in e.p['clips']});cuts=list(range(1200,total-400,1200))[::-1]
        for k in range(0,len(cuts),12):call('batch_operations',operations=[dict(action='extract',at=f,length=120,targets=tracks) for f in cuts[k:k+12]])
        video=sorted((c for c in e.p['clips'] if c['track']=='V1'),key=lambda c:c['at']);assert len(video)==len(cuts)+1
        for v in video:
            s=[c for c in e.p['clips'] if c['track'][0]=='A' and c['at']==v['at'] and c['start']==v['start'] and c['length']==v['length']];assert len(s)>=2,(v['at'],[(c['track'],c['at'],c['start']) for c in s])
        memory.append(mb())
        # Memes, GIF, zooms, sounds, captions, effects, transitions, music and ducking for every part.
        for k in range(0,len(video),8):
            ops=[]
            for i,v in enumerate(video[k:k+8],k):
                at=v['at'];ops+=[dict(action='overwrite',media=ids['meme'] if i%2 else ids['react'],at=at+200,length=30,targets=['V2'],only=True),dict(action='transform',id=v['id'],at=at+300,key=True,properties=dict(scale_x=100,scale_y=100)),dict(action='transform',id=v['id'],at=at+330,key=True,properties=dict(scale_x=135,scale_y=135)),
                    dict(action='caption',at=at+20,stop=at+110,text=f'Part {i+1}: watch this'),dict(action='layer',mode='add',kind='Text',at=at+400,length=90,properties=dict(text='BOOM',preset='Pop')),dict(action='tone',mode='add',properties=dict(at=at+300,length=12,frequency=660))]
                if i%3==0:ops.append(dict(action='effects',id=v['id'],items=[dict(name='Vignette',amount=30,enabled=True,params={})]))
                if i:ops.append(dict(action='transition',id=v['id'],config=dict(name='Cross Dissolve',frames=10)))
            call('batch_operations',operations=ops)
        call('batch_operations',operations=[dict(action='track',mode='add',track='A4'),dict(action='ducking',rule=dict(sources=['A1'],targets=['A4'],reduction=12,enabled=True)),dict(action='mix',track='A1',volume=90)]);memory.append(mb())
        for turn in range(ROUNDS):
            for i in range(25):
                f=((i+turn*25)*7919)%total//2;call('preview_range',start=f,stop=f+60,count=2) if i%5==0 else call('playback',action='seek',frame=f);call('project_context');v=video[i%len(video)]['id'];call('batch_operations',operations=[dict(action='set',id=v,key='contrast',value=100+i%9)])
            steady.append(mb())
        # The same work again and again must not need more and more memory.
        if ROUNDS>=6:assert steady[-1]-steady[ROUNDS//2-1]<90,steady
        memory.append(mb());out['captions']=len(e.p['captions']);out['clips']=len(e.p['clips']);out['layers']=len(e.p['layers']);r=call('check_project');out['problems']=len(r.get('problems',r.get('issues',[])))
        before=json.dumps(e.p,sort_keys=True);call('save_project');c=call('duplicate_project',name='Long copy');call('batch_operations',operations=[dict(action='set',id=video[0]['id'],key='contrast',value=130)]);call('save_project');call('select_project',project=c['original']['project']);assert json.dumps(live.editor.p,sort_keys=True)==before,'reopened project differs';out['reopen_s']=round(lat['select_project'][0],2);memory.append(mb())
        at=video[1]['at']-60;j=call('export_project',name='Part',start=at,stop=at+300,wait=25)
        while j['state'] in ('queued','running'):j=call('background_jobs',action='status',job=j['job'],wait=25)
        assert j['state']=='finished',j;out['export_s']=j.get('seconds') or j.get('elapsed');memory.append(mb())
    drive(work,900);f=next(root.rglob('Part.mp4'))
    with av.open(str(f)) as v:s=v.streams.video[0];assert (s.width,s.height)==(1920,1080) and v.streams.audio;print('export',f.stat().st_size,'bytes',s.frames,'frames')
    print(json.dumps(out));print('memory MB',memory,'same work repeated',steady);print({k:dict(n=len(v),median_ms=round(sorted(v)[len(v)//2]*1000),worst_ms=round(max(v)*1000)) for k,v in lat.items()})
    a.close();live.editor.dirty=False;live.editor.close();live.enable('Off');h.close();app.processEvents();print('PASS a',MINUTES,'minute gameplay edit through MCP')
if __name__=='__main__':main()
