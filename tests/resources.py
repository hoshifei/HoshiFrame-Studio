"""Performance limits, the job gate, automatic proxies and the settings panel."""
from tests.clips import h264
import os,sys,tempfile,time,threading
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
from engine.resources import *
from engine import resources
from engine.proxy import make
from performance import Performance
from PIL import Image
from engine.media import to_video,Render
import av

def movie(path,size=(1280,720),n=60):
    with av.open(str(path),'w') as out:
        v=h264(out,30);v.cctx.width,v.cctx.height=size;v.cctx.pix_fmt='yuv420p'
        for i in range(n):
            im=Image.new('RGB',size,'#203050');im.paste('white',(i*8,100,i*8+200,300))
            for q in v.encode(to_video(im)):out.mux(q)
        for q in v.encode():out.mux(q)

L=Limits();assert L.preview==2560
L.set('Eco');assert (L.preview,L.play,L.cache,L.threads)==(960,960,32,2)
L.set(cache=100,gpu=False);M=Limits();M.read(L.text());assert (M.mode,M.cache,M.gpu,M.play)==('Eco',100,False,960)
M.read('{broken');assert M.mode=='Balanced' and M.cache==64
for bad in (dict(mode='Turbo'),dict(cache=5),dict(threads=99),dict(nope=1)):
    try:L.set(**bad);raise SystemExit('Accepted '+str(bad))
    except ValueError:pass
free,total=memory();assert 0<free<total
order=[];stop=threading.Event()
def work(n):
    with heavy(n):order.append(n+' in');time.sleep(.1);order.append(n+' out')
ts=[threading.Thread(target=work,args=(n,)) for n in 'abc'];[t.start() for t in ts];[t.join() for t in ts]
assert all(order[i][0]==order[i+1][0] for i in (0,2,4)),order
with heavy('x'):
    stop.set()
    try:
        with heavy('y',stop):raise SystemExit('Gate opened twice')
    except Cancelled:pass
try:
    with heavy('Huge',need=10**9):raise SystemExit('Memory check missing')
except ValueError as e:assert 'free memory' in str(e)
assert not limits.heavy.locked()
print('PASS modes, saved settings, turn taking, cancel and memory check')

app=start();QStandardPaths.setTestModeEnabled(True)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp=Path(tmp);src=tmp/'wide.mp4';movie(src)
    # A proxy waits while the timeline plays and continues afterwards.
    limits.playing.set();seen=[];out=tmp/'p'
    t=threading.Thread(target=make,args=(str(src),30,480,'h264_mf',out,threading.Event(),seen.append));t.start();time.sleep(.5);assert not seen
    limits.playing.clear();t.join(20);assert seen[-1]==100
    old=out/'old.mp4';old.write_bytes(bytes(3<<20));os.utime(old,(1,1));keep=[f for f in out.glob('*.mp4') if f!=old]
    trim(out,1,keep);assert not old.exists() and keep[0].exists()
    print('PASS background pause and least recently made cleanup')
    settings=QSettings(str(tmp/'s.ini'),QSettings.IniFormat)
    import studio;studio.SET=settings
    path=tmp/'t.hoshiproject';p=new(1280,720,30);save(path,p)
    home=Home();e=Editor(home,path,p);e.resize(1200,760)
    e.load([str(src)]);k=next(iter(e.p['media']));e.append([k])
    d=Performance(e,settings,e)
    d.mode.setCurrentText('Eco');d.mode.activated.emit(0);assert limits.mode=='Eco' and e.preview_width()<=960 and d.fields['cache'].value()==32
    d.fields['proxy'].setValue(1000);d.auto.setChecked(True)
    def wait(fn,s=25):
        end_=time.monotonic()+s
        while time.monotonic()<end_ and not fn():app.processEvents();time.sleep(.01)
        assert fn()
    wait(lambda:e.proxies and e.proxy_on);assert Path(e.proxies[str(src)]).is_file()
    e.play.pool.submit(lambda:0).result();assert e.play.renderer.proxies==e.proxies
    d.auto.setChecked(False);d.clear();assert not e.proxies and not list(Path(proxies_folder()).glob('*.mp4')) and src.exists()
    d.gpu.setChecked(False);from engine import gpu;assert not gpu.enabled
    settings.sync();limits.set('Performance');from performance import restore;restore(settings);assert limits.mode=='Eco' and not limits.gpu
    d.accept();e.dirty=False;e.close();spin=[app.processEvents() for _ in range(20)]
print('PASS performance panel, automatic proxies and cleanup')
sys.stdout.flush();os._exit(0)
