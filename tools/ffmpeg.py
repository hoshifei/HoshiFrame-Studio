"""Give PyAV the FFmpeg of HoshiFrame Studio, which has no codec of its own for H.264, HEVC and AAC.

    python -m tools.ffmpeg <site-packages> <folder made by packaging/ffmpeg/build.sh>

The wheel of PyAV brings an FFmpeg with x264, x265 and many other codecs. That is fine for development, but packages are made
with the build of packaging/ffmpeg. Both are FFmpeg 9.1, so PyAV itself stays as it is. Only the names of the libraries that it
loads are changed from "avcodec-63-<hash>.dll" to "avcodec-63.dll".
"""
import re,shutil,sys
from pathlib import Path
PYAV='19.1.0'
NAMES=('avcodec-63.dll','avdevice-63.dll','avfilter-12.dll','avformat-63.dll','avutil-61.dll','swresample-7.dll','swscale-10.dll')
def apply(site,build):
    site=Path(site);build=Path(build);libs=site/'av.libs';folder=build/'bin'
    if not (site/f'av-{PYAV}.dist-info').is_dir():raise SystemExit(f'This step belongs to PyAV {PYAV}. Check tools/ffmpeg.py after an update.')
    if [n for n in NAMES if not (folder/n).is_file()]:raise SystemExit(f'{folder} has no finished FFmpeg. Run packaging/ffmpeg/build.sh first, see docs/BUILD.md.')
    extra=[f.name for f in folder.glob('*.dll') if f.name not in NAMES]
    if extra:raise SystemExit('Unexpected libraries in the FFmpeg build: '+', '.join(extra))
    changed=0
    for f in (site/'av').rglob('*.pyd'):
        data=f.read_bytes()
        def rename(m):
            nonlocal changed
            plain=m[1]+b'.dll'
            if plain.decode() not in NAMES:raise SystemExit(f'PyAV wants {plain.decode()}, which is not in this build.')
            changed+=1;return plain.ljust(len(m[0]),b'\0')
        out=re.sub(rb'((?:av|sw)[a-z]+-\d+)-[0-9a-f]{32}\.dll',rename,data)
        if out!=data:f.write_bytes(out)
        else:changed+=len(set(re.findall(rb'(?:av|sw)[a-z]+-\d+\.dll',data))) # Copied from an environment where this ran before.
    if changed<5:raise SystemExit('PyAV does not load FFmpeg in the expected way.')
    shutil.rmtree(libs,ignore_errors=True);libs.mkdir()
    for n in NAMES:shutil.copyfile(folder/n,libs/n)
    (libs/'BUILD.txt').write_text('FFmpeg 9.1 (LGPL-2.1-or-later), built by packaging/ffmpeg/build.sh of HoshiFrame Studio.\nIt has no codec of its own for H.264, HEVC and AAC. Names with _mf call Windows Media Foundation.\n\n'+(build/'configuration.txt').read_text('utf8')+'\n'+(build/'toolchain.txt').read_text('utf8'),'utf8');print(f'FFmpeg of packaging/ffmpeg: {len(NAMES)} libraries, {changed} names')
if __name__=='__main__':apply(sys.argv[1],sys.argv[2])
