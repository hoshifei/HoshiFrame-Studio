"""Fonts that the user adds. Each is a checked copy in the application folder, so projects do not depend on a download folder."""
import os,re,threading,shutil
from pathlib import Path
from PIL import ImageFont
MARK=' (imported)';KINDS=('.ttf','.otf');LIMIT=40*2**20;lock=threading.Lock();loaded={}
def folder():return Path(os.environ.get('LOCALAPPDATA') or Path.home())/'HoshiFrame'/'Fonts'
def fonts():
    from .motion import FONTS
    return FONTS
def ok(name):
    """A listed font, or one that was imported on some computer. A missing one is drawn with the standard font and reported."""
    return isinstance(name,str) and (name in fonts() or name.endswith(MARK) and 0<len(name)-len(MARK)<=60 and name.isprintable())
def missing(name):return isinstance(name,str) and name.endswith(MARK) and name not in fonts()
def title(path):
    """Read a font file and give its name. Damaged files are refused."""
    path=Path(path)
    if path.suffix.lower() not in KINDS:raise ValueError('Fonts are TTF or OTF files.')
    if not path.is_file():raise ValueError('The font was not found.')
    if path.stat().st_size>LIMIT:raise ValueError('This font is larger than 40 MB.')
    try:
        f=ImageFont.truetype(str(path),40);f.getmask('Hoshi 2027');family,style=f.getname()
        if f.getlength('Hoshi')<=0:raise ValueError
    except Exception:raise ValueError('This font is damaged or has no letters.') from None
    name=re.sub(r'[^\w .+-]','',f'{family or path.stem}'+(f' {style}' if style and style!='Regular' else '')).strip()[:60]
    if not name:raise ValueError('This font has no usable name.')
    return name
def find():
    """Fonts from earlier sessions. Their name is the file name, so nothing is opened at the start."""
    f=folder()
    if f.is_dir():
        for p in sorted(f.iterdir())[:500]:
            if p.suffix.lower() in KINDS:fonts()[p.stem+MARK]=(str(p),)
def add(path):
    """Import one font and return the name it has in every font list."""
    from .motion import face
    name=title(path);root=folder();root.mkdir(parents=True,exist_ok=True)
    with lock:
        dest=next((root/(name+k) for k in KINDS if (root/(name+k)).is_file()),root/(name+Path(path).suffix.lower()))
        if not dest.exists():
            part=dest.with_name(dest.name+'.part')
            try:shutil.copyfile(path,part);os.replace(part,dest)
            finally:part.unlink(missing_ok=True)
        fonts()[name+MARK]=(str(dest),);face.cache_clear()
    return name+MARK
def qt(name,size):
    """The same font for 3D letters, or None when it is not an imported one."""
    from PySide6.QtGui import QFontDatabase,QRawFont
    key=name if name.endswith(MARK) else name+MARK;files=fonts().get(key)
    if not files:return None
    if key not in loaded:
        n=QFontDatabase.addApplicationFont(files[0]);family=(QFontDatabase.applicationFontFamilies(n) or [None])[0] if n>=0 else None;loaded[key]=family and (family,QRawFont(files[0],20).styleName())
    if not loaded[key]:return None
    f=QFontDatabase.font(*loaded[key],12);f.setPixelSize(size);return f
