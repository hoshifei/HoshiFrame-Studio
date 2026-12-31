"""Fetch the exact source of the GPL and LGPL libraries in the Windows package and collect their license texts.

    python -m tools.sources fetch  <cache>          download and verify what packaging/sources.json names
    python -m tools.sources texts  <cache>          write packaging/licenses from those archives
    python -m tools.sources page   <cache>          write packaging/SOURCE.md
    python -m tools.sources bundle <cache> <zip>    corresponding-source archive for a release

The list belongs to requirements.txt and to the packages of MSYS2 that packaging/ffmpeg/build.sh used, which BUILD.txt names.
"""
import concurrent.futures,hashlib,json,re,sys,tarfile,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LIST=ROOT/'packaging'/'sources.json';TEXTS=ROOT/'packaging'/'licenses'
WANTED=re.compile(r'^(licen[cs]es?|copying|copyright|patents|notice|authors|ftl|gplv?\d?)([-._].*)?$',re.I)
def rows():return json.loads(LIST.read_text('utf8'))
def digest(f):
    with open(f,'rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def one(r,cache):
    f=cache/r['file']
    if not f.is_file() or r.get('sha256') and digest(f)!=r['sha256']:
        part=f.with_suffix(f.suffix+'.part')
        with urllib.request.urlopen(urllib.request.Request(r['url'],headers={'User-Agent':'source-fetch'}),timeout=60) as s,open(part,'wb') as out:
            while b:=s.read(1<<20):out.write(b)
        part.replace(f)
    got=digest(f)
    if r.get('sha256') and got!=r['sha256']:raise SystemExit(f"{r['file']}: SHA-256 {got} is not the expected {r['sha256']}")
    return r|dict(sha256=got,bytes=f.stat().st_size)
def fetch(cache):
    cache.mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:done=list(pool.map(lambda r:one(r,cache),rows()))
    LIST.write_text(json.dumps(done,indent=1)+'\n','utf8');print(f"{len(done)} archives, {sum(r['bytes'] for r in done)/1e6:.0f} MB, all verified")
def texts(cache):
    TEXTS.mkdir(parents=True,exist_ok=True)
    for r in rows():
        if r.get('texts') is False:continue
        out=[]
        with tarfile.open(cache/r['file']) as t:
            for m in t:
                p=m.name.split('/')
                deep=3 if p[-2:-1] and p[-2].upper() in ('LICENSES','DOCS') else 2
                if m.isfile() and len(p)<=deep and m.size<200_000 and (WANTED.match(p[-1]) or p[-2].upper()=='LICENSES'):out.append(('/'.join(p[1:]),t.extractfile(m).read().decode('utf8','replace')))
        if not out: # Header packages carry their license at the top of each file.
            with tarfile.open(cache/r['file']) as t:
                for m in t:
                    top=re.search(r'/\*.*?\*/|(?://[^\n]*\n)+',t.extractfile(m).read().decode('utf8','replace'),re.S) if m.isfile() and m.name.endswith('.h') else None
                    if top and 'permission' in top[0].lower():out=[('/'.join(m.name.split('/')[1:]),top[0])];break
        if not out:raise SystemExit(f"No license text found in {r['file']}")
        (TEXTS/(r['name']+'.txt')).write_text(f"{r['name']}\n{r['license']}\n{r['url']}\n\n"+'\n\n'.join(f'===== {n} =====\n{x}' for n,x in sorted(out)),'utf8');print(r['name'],[n for n,_ in out])
def table():return '| Part | License | SHA-256 | Origin |\n|---|---|---|---|\n'+''.join(f"| {r['file']} | {r['license']} | {r['sha256']} | {r['url']} |\n" for r in rows())
def bundle(cache,dest):
    """Unchanged archives. From a project without a license only the patches are taken, which belong to the libraries they change."""
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_STORED) as z:
        z.writestr('SOURCE.md',(ROOT/'packaging'/'SOURCE.md').read_text('utf8'))
        for f in sorted((ROOT/'packaging'/'ffmpeg').iterdir()):z.write(f,'sources/ffmpeg-build/'+f.name)
        for r in rows():
            one(r,cache)
            if not r.get('only'):z.write(cache/r['file'],'sources/'+r['file']);continue
            with tarfile.open(cache/r['file']) as t:
                for m in t:
                    n=m.name.partition('/')[2]
                    if m.isfile() and n.startswith(r['only']):z.writestr(f"sources/{r['name']}/{n}",t.extractfile(m).read())
    print(dest,Path(dest).stat().st_size,digest(dest))
def page():
    from engine.version import VERSION
    (ROOT/'packaging'/'SOURCE.md').write_text(f"""# Source code of HoshiFrame Studio {VERSION} and its libraries

The Windows packages hold programs under the GPL and LGPL. Their source is offered at the same place as the packages, without charge:

- **HoshiFrame Studio**: [the repository](https://github.com/hoshifei/HoshiFrame-Studio) at the tag `v{VERSION}`, also as *Source code* on the release page.
- **Libraries**: `HoshiFrame-Studio-{VERSION}-Corresponding-Source.zip` on the release page. It holds the unchanged archives of this table.

FFmpeg 9.1 was built for HoshiFrame Studio with `packaging/ffmpeg/build.sh`, which is also in the archive as `sources/ffmpeg-build`, together with `windows-codecs.patch` and `mfdec.c`. These are all changes. FFmpeg is under the **LGPL-2.1-or-later** in this configuration. SVT-AV1, dav1d, libvpx, libopus and zlib are part of `avcodec-63.dll`. The build was made in [MSYS2](https://www.msys2.org) with its packages of these libraries, whose recipes are at [MINGW-packages](https://github.com/msys2/MINGW-packages). `BUILD.txt` beside the libraries names the configuration and every version.

It has no codec of its own for H.264, HEVC and AAC, see `docs/MEDIA.md`. Qt and PySide6 are unchanged files of The Qt Company. The compiler runtime (libgcc, libstdc++, winpthreads) is used under its runtime exception and the MIT license. All libraries are separate files in `runtime/Lib/site-packages` and can be replaced by your own builds.

{table()}""",'utf8',newline='\n')
if __name__=='__main__':
    sys.path.insert(0,str(ROOT));what,cache=sys.argv[1],Path(sys.argv[2]).resolve()
    {'fetch':lambda:fetch(cache),'texts':lambda:texts(cache),'page':page,'bundle':lambda:bundle(cache,Path(sys.argv[3]).resolve())}[what]()
