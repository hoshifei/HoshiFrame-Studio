"""Run many tests at the same time and report each one.  python -m tools.suite [--jobs 3] [--logs folder] ["name part" ...]

Without names the whole release suite runs. Tests that measure playback run one after the other at the end."""
import argparse,os,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALL=['foundation','projects','timing','dsp','edits','effects','grade','splice','sequences','catalog','automation','clips','motion','rig','procedural','providers','resources','layout','format','fonts','media','monitor','keys','lanes','bulk','source','blade','isolation','ahead','shaders','flat','old_effects','scenes','scrub','collect','recovery',
 'interface edit','interface layout','interface handles','interface home','panels 0/5','panels 1/5','panels 2/5','panels 3/5','panels 4/5','scopes engine','scopes panel','volume numbers','volume line','strip peaks','strip long','strip draw','strip cut','recording engine','recording sync','recording controls','recording script','recording voice','recording mouse_empty','recording mouse_full',
 'rendering','rendering gpu','gpu','rich3d engine','rich3d gpu','rich3d soft','scenes3d engine','scenes3d gpu','assets engine','assets ui','coding','shader_ui','flat_ui','controls','studio16','reach','desk','creative_tools','scene_tool','professional','failures','session_video','linked engine','linked editor','linked gpu','voice','voice_panel','external','agents','codecs read','codecs write','update','sound',
 'connection sessions','connection jobs','connection once','importing drop','importing refuse','media_files read sync ways','media_files convert','media_files agent','tidy','workflow']
LAST=['longform']
def run(name,logs,limit):
    module,*rest=name.split();t=time.monotonic();log=logs/(name.replace(' ','-').replace('/','of')+'.txt')
    with log.open('w',encoding='utf8') as f:
        try:code=subprocess.run([sys.executable,'-W','ignore','-m','tests.'+module,*rest],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=limit,env=os.environ|dict(PYTHONIOENCODING='utf8')).returncode
        except subprocess.TimeoutExpired:code='timeout'
    print(f"{'ok    ' if code==0 else 'FAILED'} {name}  {time.monotonic()-t:.0f} s{'' if code==0 else f'  ({code}) {log}'}",flush=True);return name,code
def main():
    a=argparse.ArgumentParser();a.add_argument('names',nargs='*');a.add_argument('--jobs',type=int,default=3);a.add_argument('--logs');a.add_argument('--limit',type=int,default=420);n=a.parse_args()
    logs=Path(n.logs or tempfile.mkdtemp(prefix='hoshi-suite-'));logs.mkdir(parents=True,exist_ok=True);first=[x for x in n.names or ALL if x not in LAST];last=[x for x in n.names or ALL+LAST if x in LAST]
    with ThreadPoolExecutor(n.jobs) as pool:done=list(pool.map(lambda x:run(x,logs,n.limit),first))
    done+=[run(x,logs,n.limit) for x in last];bad=[x for x,c in done if c!=0];print(f'{len(done)-len(bad)} of {len(done)} passed'+(': failed '+', '.join(bad) if bad else ''));return bool(bad)
if __name__=='__main__':sys.exit(main())
