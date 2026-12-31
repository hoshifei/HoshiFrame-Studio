"""Build all files of a Windows release from a clean Git state.

    python -m tools.release [output folder] [--iscc path] [--sources folder]

Makes the portable folder and ZIP, the installer, the corresponding-source archive and SHA256SUMS.txt. Uploads nothing.
"""
import argparse,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.version import VERSION
from tools import package,sources
def compiler(text):
    for f in (text,shutil.which('iscc'),*(str(Path(os.environ.get(k,''))/p) for k,p in (('LOCALAPPDATA','Programs/Inno Setup 6/ISCC.exe'),('ProgramFiles(x86)','Inno Setup 6/ISCC.exe'),('ProgramFiles','Inno Setup 6/ISCC.exe')))):
        if f and Path(f).is_file():return str(f)
    raise SystemExit('Inno Setup 6 is missing. Get it from https://jrsoftware.org or name it with --iscc.')
def main():
    a=argparse.ArgumentParser();a.add_argument('out',nargs='?',default=str(ROOT/'dist'));a.add_argument('--iscc');a.add_argument('--sources',default=str(ROOT/'build'/'sources'));a.add_argument('--cache');a.add_argument('--allow-dirty',action='store_true');n=a.parse_args()
    iscc=compiler(n.iscc)
    if not n.allow_dirty and subprocess.run(['git','status','--porcelain'],cwd=ROOT,capture_output=True,text=True).stdout.strip():raise SystemExit('Commit the changes first, or use --allow-dirty for a trial.')
    out=Path(n.out).resolve();out.mkdir(parents=True,exist_ok=True);folder=out/f'HoshiFrame-Studio-{VERSION}-Windows-x64-Portable'
    package.build(folder,True,n.cache)
    subprocess.run([iscc,'/Qp',f'/DVersion={VERSION}',f'/DSource={folder}',f'/O{out}',str(ROOT/'packaging'/'HoshiFrame.iss')],check=True)
    cache=Path(n.sources).resolve();sources.fetch(cache);sources.bundle(cache,out/f'HoshiFrame-Studio-{VERSION}-Corresponding-Source.zip')
    files=[out/f'HoshiFrame-Studio-{VERSION}-{k}' for k in ('Windows-x64-Setup.exe','Windows-x64-Portable.zip','Corresponding-Source.zip')]
    (out/'SHA256SUMS.txt').write_text(''.join(f'{sources.digest(f)}  {f.name}\n' for f in files),'ascii',newline='\n')
    for f in files:print(f.name,f'{f.stat().st_size/1e6:.1f} MB')
if __name__=='__main__':main()
