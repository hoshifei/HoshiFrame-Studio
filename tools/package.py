"""Build a portable copy of HoshiFrame Studio for Windows x64.

    .venv\\Scripts\\python.exe -m tools.package [output folder] [--zip]

Uses only what is already installed here: the Python that made .venv, the packages named in requirements.txt and the files
that Git tracks. The FFmpeg libraries come from packaging/ffmpeg/build.sh. Nothing is signed, installed or uploaded. The result starts without .venv and without Python.
"""
import argparse,compileall,hashlib,importlib.metadata as meta,io,json,os,re,shutil,subprocess,sys,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.version import VERSION
from tools import ffmpeg

SKIP_PACKAGES={'pip','setuptools','wheel','pyside6-addons','pyside6-essentials','shiboken6'}
QT=('QtCore','QtGui','QtWidgets','QtOpenGL','QtSvg','QtMultimedia','QtNetwork')
QT_PLUGINS={'platforms':('qwindows','qoffscreen','qminimal'),'styles':None,'imageformats':('qico','qjpeg','qsvg','qgif'),'iconengines':None,'multimedia':('windowsmediaplugin',)}
STDLIB_SKIP={'test','tests','idlelib','tkinter','turtledemo','ensurepip','venv','lib2to3','site-packages','__pycache__','pydoc_data','_pyrepl'}
DLL_SKIP=re.compile(r'(_tkinter|tcl|tk\d|_test|_ctypes_test|xxlimited)',re.I)
APP_SKIP=re.compile(r'^(tests/|tools/|packaging/|scripts/|media/|\.|CLAUDE|CODE_OF_CONDUCT|CONTRIBUTING|MakeShortcut|Launch\.cmd|requirements|.*(ROADMAP|GAP_ANALYSIS|RESEARCH|TEST_REPORT|UPGRADE).*\.md$)')

def copy(src,dest):dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
def tree(src,dest,keep):
    for f in Path(src).rglob('*'):
        if f.is_file() and keep(f.relative_to(src)):copy(f,dest/f.relative_to(src))
def runtime(out):
    base=Path(sys.base_prefix)
    for n in ('python.exe','pythonw.exe','python3.dll',f'python{sys.version_info[0]}{sys.version_info[1]}.dll','vcruntime140.dll','vcruntime140_1.dll'):copy(base/n,out/n)
    copy(base/'LICENSE.txt',out/'LICENSE.txt');tree(base/'DLLs',out/'DLLs',lambda r:not DLL_SKIP.search(r.name));tree(base/'Lib',out/'Lib',lambda r:not STDLIB_SKIP&set(r.parts) and r.suffix!='.pyc')
    # With this file Python reads no registry, no PYTHONPATH and no packages of the user.
    (out/f'python{sys.version_info[0]}{sys.version_info[1]}._pth').write_text('Lib\nDLLs\nLib\\site-packages\n..\\app\nimport site\n','ascii')
def name_of(text):return re.sub(r'[-_.]+','-',text).lower()
def wanted():return [name_of(re.split('[=<>~! ]',l.strip())[0]) for l in (ROOT/'requirements.txt').read_text('utf8').splitlines() if l.strip() and not l.startswith('#')]
def packages(site):
    """Copy the packages of requirements.txt. Returns what goes into the inventory."""
    rows=[];have={name_of(d.name):d for d in meta.distributions()}
    for n in wanted():
        d=have.get(n)
        if not d:raise SystemExit(f'{n} from requirements.txt is not installed.')
        md=d.metadata;texts=[f for f in d.files or [] if f.locate().is_file() and re.search(r'(licen[cs]e|copying|notice|authors)',f.name,re.I) and f.suffix.lower() not in ('.py','.pyc')]
        rows.append(dict(name=d.name,version=d.version,license=(md.get('License-Expression') or md.get('License') or ' / '.join(c.split('::')[-1].strip() for c in md.get_all('Classifier') or [] if c.startswith('License')) or 'see license text').split('\n')[0][:100],home=md.get('Home-page') or next((u.split(',',1)[1].strip() for u in md.get_all('Project-URL') or [] if ',' in u),''),texts=[(f.name,f.locate().read_text('utf8',errors='replace')) for f in texts]))
        if n in SKIP_PACKAGES:continue
        for f in d.files or []:
            p=f.locate()
            if p.is_file() and '..' not in f.parts and '__pycache__' not in f.parts and not {'tests','testing'}&set(f.parts[1:]) and f.suffix not in ('.pyi','.pyx','.pxd','.chm','.h','.lib'):copy(p,site/Path(*f.parts))
    return rows
def imports(path):
    """Names of the DLLs that a program file loads."""
    b=path.read_bytes();u=lambda o,n:int.from_bytes(b[o:o+n],'little')
    pe=u(60,4)
    if b[pe:pe+4]!=b'PE\0\0':return []
    count=u(pe+6,2);size=u(pe+20,2);opt=pe+24;sections=[(u(o+12,4),u(o+16,4),u(o+20,4)) for o in range(opt+size,opt+size+count*40,40)]
    at=lambda rva:next((rva-v+r for v,n,r in sections if v<=rva<v+n),None);out=[]
    for entry,step,field in ((1,20,12),(13,32,4)):
        rva=u(opt+112+entry*8,4);o=at(rva) if rva else None
        while o and u(o+field,4):
            q=at(u(o+field,4))
            if q is None:break
            out.append(b[q:b.index(b'\0',q)].decode('ascii','replace').lower());o+=step
    return out
def qt(site):
    """Only the parts of Qt that the application uses, with everything these load."""
    import PySide6,shiboken6
    src=Path(PySide6.__file__).parent;shi=Path(shiboken6.__file__).parent;have={f.name.lower():f for f in src.glob('*.dll')};todo=[];got=set()
    def take(f,rel):
        if rel in got:return
        got.add(rel);copy(f,site/rel);todo.append(f)
    for f in shi.iterdir():
        if f.suffix.lower() in ('.py','.pyd','.dll'):copy(f,site/'shiboken6'/f.name);todo.append(f)
    for f in src.glob('*.py'):take(f,Path('PySide6')/f.name)
    tree(src/'support',site/'PySide6'/'support',lambda r:r.suffix=='.py')
    for n in QT:take(src/(n+'.pyd'),Path('PySide6')/(n+'.pyd'))
    for k,names in QT_PLUGINS.items():
        for f in (src/'plugins'/k).glob('*.dll'):
            if names is None or f.stem in names:take(f,Path('PySide6')/'plugins'/k/f.name)
    take(have['opengl32sw.dll'],Path('PySide6')/'opengl32sw.dll')
    while todo:
        f=todo.pop()
        if f.suffix.lower() in ('.dll','.pyd'):
            for n in imports(f):
                if n in have:take(have[n],Path('PySide6')/have[n].name)
    return sorted(str(r) for r in got if r.suffix in ('.dll','.pyd'))
def application(app):
    names=subprocess.run(['git','ls-files'],cwd=ROOT,capture_output=True,text=True,check=True).stdout.split('\n')
    dirty=subprocess.run(['git','status','--porcelain'],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    for n in names:
        if n and not APP_SKIP.search(n) and (ROOT/n).is_file():copy(ROOT/n,app/n)
    return subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True).stdout.strip(),bool(dirty)
WINDOW="import os,runpy,sys\nroot=os.path.dirname(os.path.dirname(sys.executable));app=os.path.join(root,'app');sys.argv=[a if a.startswith('-') else os.path.abspath(a) for a in sys.argv];os.chdir(app);sys.argv[0]=os.path.join(app,'studio.py');runpy.run_path(sys.argv[0],run_name='__main__')\n"
CONSOLE="import os,runpy,sys\nsys.argv[0]=os.path.join(os.path.dirname(os.path.dirname(sys.executable)),'app','cli.py');runpy.run_path(sys.argv[0],run_name='__main__')\n"
def launcher(out,name='HoshiFrame Studio.exe',kind='w64.exe',python='pythonw.exe',code=WINDOW):
    """A small program that starts the editor or the command line. It is the script starter that pip brings along, with the icon and version of HoshiFrame."""
    import win32api
    src=next(Path(d.locate_file('')).joinpath('pip/_vendor/distlib',kind) for d in meta.distributions() if d.name=='pip');exe=out/name;shutil.copyfile(src,exe)
    ico=(ROOT/'HoshiFrame.ico').read_bytes();n=int.from_bytes(ico[4:6],'little');h=win32api.BeginUpdateResource(str(exe),False);group=ico[:6]
    for i in range(n):e=ico[6+16*i:22+16*i];size=int.from_bytes(e[8:12],'little');at=int.from_bytes(e[12:16],'little');win32api.UpdateResource(h,3,i+1,ico[at:at+size]);group+=e[:12]+(i+1).to_bytes(2,'little')
    win32api.UpdateResource(h,14,1,group);win32api.UpdateResource(h,16,1,version_info(name));win32api.EndUpdateResource(h,False)
    z=io.BytesIO()
    with zipfile.ZipFile(z,'w') as f:f.writestr(zipfile.ZipInfo('__main__.py',(2027,1,1,0,0,0)),code)
    with open(exe,'ab') as f:f.write(b'#!"<launcher_dir>\\runtime\\'+python.encode()+b'"\r\n'+z.getvalue())
def version_info(name):
    """VS_VERSIONINFO as Windows shows it in the properties of the file."""
    import struct
    pad=lambda b:b+b'\0'*(-len(b)%4);w=lambda s:s.encode('utf-16le')+b'\0\0'
    def node(key,value=b'',kids=(),text=False):
        body=pad(b'\0'*6+w(key))+value;body=pad(body) if kids else body
        for k in kids:body=pad(body)+k
        return struct.pack('<HHH',len(body),len(value)//2 if text else len(value),int(text))+body[6:]
    nums=[int(x) for x in re.findall(r'\d+',VERSION)[:4]]+[0]*3;ms,ls=nums[0]<<16|nums[1],nums[2]<<16|nums[3];fixed=struct.pack('<13I',0xFEEF04BD,0x10000,ms,ls,ms,ls,0x3f,2 if 'dev' in VERSION else 0,0x40004,1,0,0,0)
    texts=dict(CompanyName='Hoshifei (Roberrydev)',FileDescription='HoshiFrame Studio',FileVersion=VERSION,ProductName='HoshiFrame Studio',ProductVersion=VERSION,LegalCopyright='Copyright 2026 Hoshifei (Roberrydev) and contributors. GPL-3.0-only',OriginalFilename=name)
    return node('VS_VERSION_INFO',fixed,[node('StringFileInfo',kids=[node('040904b0',kids=[node(k,w(v),text=True) for k,v in texts.items()],text=True)],text=True),node('VarFileInfo',kids=[node('Translation',struct.pack('<HH',0x409,1200))],text=True)])
def notices(out,rows,libs):
    """License texts of everything in the package, and an inventory."""
    folder=out/'licenses';folder.mkdir();lines=['# Third-party software in this package','','Made from the installed packages by tools/package.py. The full texts are in this folder.','','| Name | Version | License | Home |','|---|---|---|---|',f'| Python | {sys.version.split()[0]} | PSF-2.0 | https://www.python.org |']
    copy(Path(sys.base_prefix)/'LICENSE.txt',folder/'Python.txt');missing=[]
    for r in rows:
        lines.append(f"| {r['name']} | {r['version']} | {r['license']} | {r['home']} |")
        if r['texts']:(folder/(r['name']+'.txt')).write_text('\n\n'.join(f'===== {n} =====\n{t}' for n,t in r['texts']),'utf8')
        else:missing.append(r['name'])
    copy(ROOT/'LICENSE',folder/'GPL-3.0.txt');tree(ROOT/'packaging'/'licenses',folder/'libraries',lambda r:True);copy(ROOT/'packaging'/'SOURCE.md',folder/'SOURCE.md');lines+=['','## Libraries inside of these packages','','PyAV uses the FFmpeg of packaging/ffmpeg (LGPL-2.1-or-later) with SVT-AV1, dav1d, libvpx, libopus and zlib inside. It holds no codec of its own for H.264, HEVC and AAC, and no x264 or x265. Those formats are read and written by Windows Media Foundation, which belongs to Windows and is not part of this package. The texts of all of them are in the folder libraries. SOURCE.md tells where the source is. sounddevice brings PortAudio (MIT). NumPy brings OpenBLAS (BSD-3-Clause) and the GCC runtime.','','Qt is used under LGPL-3.0 / GPL-3.0. Its libraries are separate files in runtime/Lib/site-packages/PySide6 and can be replaced. Qt files here: '+', '.join(Path(x).name for x in libs)+'.','','The starters HoshiFrame Studio.exe and hoshiframe.exe are the script starters of distlib (PSF-2.0), taken from pip.']
    if missing:lines+=['','These packages bring no license text of their own: '+', '.join(missing)+'. Their license is named in the table.']
    (folder/'INVENTORY.md').write_text('\n'.join(lines)+'\n','utf8');return missing
READ='''HoshiFrame Studio {v}  -  portable folder for Windows 11, 64 bit (Windows 10 was not tested)

Start      HoshiFrame Studio.exe. It is not signed, so Windows SmartScreen may show a warning the first time.
Move       Close the program first, then move or copy the whole folder.
Remove     Close the program and delete this folder. Settings, logs, imported fonts and your asset library are in
           %LOCALAPPDATA%\\HoshiFrame and in the registry under HKEY_CURRENT_USER\\Software\\HoshiFrame. Projects are where you saved them.
Terminal   hoshiframe.exe --help. It also connects AI agents, see app\\MCP_SETUP.md.
Problems   Check this computer.cmd tests the program here. Start-with-messages.cmd shows errors in a window.
Speech     Local voices and captions are not included. They need a separate, optional installation, see app\\INSTALLATION.md.
Licenses   HoshiFrame Studio is free software under GPL-3.0-only. See the folder licenses.
'''
def build(out,make_zip=False,cache=None):
    start=time.time();out=Path(out).resolve()
    if out.exists() and not (out/'package.json').is_file():raise SystemExit(f'{out} exists and is not a package of this script. Choose another folder.')
    if out.exists():shutil.rmtree(out)          # Only a folder that this script made.
    out.mkdir(parents=True);(out/'package.json').write_text('{}');runtime(out/'runtime');site=out/'runtime'/'Lib'/'site-packages';rows=packages(site);libs=qt(site);ffmpeg.apply(site,cache or ROOT/'build'/'ffmpeg');commit,dirty=application(out/'app');missing=notices(out,rows,libs);launcher(out);launcher(out,'hoshiframe.exe','t64.exe','python.exe',CONSOLE)
    (out/'READ ME FIRST.txt').write_text(READ.format(v=VERSION),'utf8');(out/'Start-with-messages.cmd').write_text('@echo off\r\ncd /d "%~dp0app"\r\n"%~dp0runtime\\python.exe" studio.py\r\nif errorlevel 1 pause\r\n','ascii')
    (out/'Check this computer.cmd').write_text('@echo off\r\ncd /d "%~dp0app"\r\n"%~dp0runtime\\python.exe" selfcheck.py\r\npause\r\n','ascii')
    compileall.compile_dir(out/'runtime'/'Lib',quiet=2,rx=re.compile(r'[\\/]lib2to3[\\/]|bad_coding|badsyntax|leakTest'),workers=2,stripdir=str(out),invalidation_mode=__import__('py_compile').PycInvalidationMode.UNCHECKED_HASH);compileall.compile_dir(out/'app',quiet=2,stripdir=str(out),invalidation_mode=__import__('py_compile').PycInvalidationMode.CHECKED_HASH)
    files=[f for f in out.rglob('*') if f.is_file() and f.name!='package.json'];size=sum(f.stat().st_size for f in files);info=dict(name='HoshiFrame Studio',version=VERSION,commit=commit,uncommitted_changes=dirty,files=len(files),bytes=size,python=sys.version.split()[0],signed=False,packages_without_license_text=missing);(out/'package.json').write_text(json.dumps(info,indent=1),'utf8')
    if make_zip:
        z=out.with_name(out.name+'.zip')
        with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as f:
            for x in sorted(out.rglob('*')):
                if x.is_file():i=zipfile.ZipInfo(f'{out.name}/{x.relative_to(out).as_posix()}',(2027,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o644<<16;f.writestr(i,x.read_bytes())
        info|=dict(zip=z.name,zip_bytes=z.stat().st_size,sha256=hashlib.file_digest(z.open('rb'),'sha256').hexdigest());z.with_suffix('.zip.sha256').write_text(f"{info['sha256']}  {z.name}\n",'ascii')
    print(json.dumps(info|dict(seconds=round(time.time()-start)),indent=1));return info
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',nargs='?',default=str(ROOT/'dist'/f'HoshiFrame-Studio-{VERSION}-Windows-x64-Portable'));a.add_argument('--zip',action='store_true');a.add_argument('--cache',help='output folder of packaging/ffmpeg/build.sh, default build/ffmpeg');n=a.parse_args();build(n.out,n.zip,n.cache)
