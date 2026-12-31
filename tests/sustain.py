"""Real-time Qt playback of silent fixture, optional bounded wall time."""
from playback import Playback
from engine.media import probe
from engine.project import new,clip,end
from PySide6.QtCore import QCoreApplication,QTimer
import sys,time,statistics,json
from pathlib import Path

app=QCoreApplication([])
path,log,limit=sys.argv[1:4]
p=new(160,90,6)
p['media']['m']=probe(path,6)
p['clips']=[clip(p,'m','V1',0)]
start=time.monotonic()
seen=0;last=-1;errors=[];offsets=[];ticks=[]
def show(im):
    global seen
    seen+=1
    if player.audio_clock:
        offset=time.monotonic()-player.audio_clock[1]-player.active[1]/6
        offsets.append(round(offset*1000,2))
def advance(f):
    global last
    if f!=last:
        last=f
        player.request(p,f,160)
def report():
    wall=time.monotonic()-start
    gap=wall-(ticks[-1] if ticks else 0)
    ticks.append(wall)
    state=dict(gap_seconds=round(gap,2),seconds=round(wall,2),frame=last,shown=seen,missed=max(0,last+1-seen),errors=errors[:3],cache_bytes=player.cache_bytes)
    if offsets:state.update(audio_clock_samples=len(offsets),median_ms=statistics.median(offsets),latest_ms=offsets[-1],max_ms=max(offsets))
    state.update(underflows=player.underflows,starved=player.starved,skips=player.skips)
    if sys.platform=='win32':
        import win32api,win32process
        mem=win32process.GetProcessMemoryInfo(win32api.GetCurrentProcess())
        state.update(rss=mem['WorkingSetSize'],peak_rss=mem['PeakWorkingSetSize'])
    with Path(log).open('a',encoding='utf8') as stream:stream.write(json.dumps(state)+'\n')
    if last>=end(p)-1 and not player.running:state['completed']=True
    if last>=int(limit)*6 or not player.running or (len(ticks)>3 and ticks[-1]-ticks[-3]<12 and state['seconds']>20 and last<1):
        print(state,flush=True);player.stop();app.quit()
player=Playback(show,advance)
player.error.connect(errors.append)
player.play(p,0)
timer=QTimer();timer.timeout.connect(report);timer.start(5000)
app.exec()
player.pool.shutdown()
if last<min(end(p)-1,int(limit)*6):raise SystemExit('Playback incomplete')
print('Completed to frame',last,'measurement gaps over six seconds',sum(b-a>6 for a,b in zip([0]+ticks,ticks)))
