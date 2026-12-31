"""Collect a project: the project file with copies of everything it uses, in one new folder that can move to another computer.

Originals are only read. Paths in a project are full paths. When a collected project opens at a new place, files that are
not at their old path are taken from the folders beside the project, and from nowhere else.
"""
import json,os,shutil
from copy import deepcopy
from pathlib import Path
from urllib.parse import unquote
from . import fonts

MEDIA,FILES,FONTS='Media','Files','Fonts'
def holders(p):
    """Every (dict, key, folder) where the project keeps the path of a file."""
    for m in p.get('media',{}).values():
        yield m,'path',MEDIA
        if isinstance(m.get('linked'),dict) and 'path' in m['linked']:yield m['linked'],'path',None
    def walk(v):
        if isinstance(v,dict):
            if isinstance(v.get('assets'),dict):
                for f in v['assets'].values():
                    if isinstance(f,dict) and isinstance(f.get('path'),str):yield f,'path',FILES
            if isinstance(v.get('code'),str) and isinstance(v.get('files'),dict):
                for k in v['files']:yield v['files'],k,FILES
            for k,x in v.items():
                if k not in ('media','assets','code'):yield from walk(x)
        elif isinstance(v,list):
            for x in v:yield from walk(x)
    yield from walk({k:v for k,v in p.items() if k!='media'})
def font_names(p):
    from .library import font_names as find
    return [n for n in find(dict(layers=[v for s in [p,*rows(p)] for v in s.get('layers',[])],captions=p.get('captions',[]),style=p.get('caption_style',{}))) if n.endswith(fonts.MARK)]
def rows(p):
    s=p.get('sequences') or {};return [v for v in (s.values() if isinstance(s,dict) else s) if isinstance(v,dict)]
def beside(path):
    """Files that belong to a glTF model."""
    path=Path(path)
    if path.suffix.lower()!='.gltf':return []
    try:doc=json.loads(path.read_text('utf8'))
    except (OSError,ValueError):return []
    out=[]
    for v in [*doc.get('buffers',[]),*doc.get('images',[])]:
        u=v.get('uri') if isinstance(v,dict) else None
        if isinstance(u,str) and not u.startswith('data:') and '://' not in u:
            f=(path.parent/unquote(u)).resolve()
            if path.parent.resolve() in f.parents and f.is_file():out.append(f)
    return out
def plan(p):
    """What would be copied: files with their size, and what is missing."""
    files={};lost=[]
    for d,k,folder in holders(p):
        if folder is None:continue
        f=Path(d[k])
        if not f.is_file():lost.append(f.name);continue
        files[str(f)]=folder
    names=font_names(p);have=[fonts.fonts()[n][0] for n in names if n in fonts.fonts()];size=sum(Path(f).stat().st_size for f in [*files,*have])+sum(b.stat().st_size for f in files for b in beside(f))
    return dict(files=files,fonts=have,missing=sorted(set(lost)),missing_fonts=[n for n in names if n not in fonts.fonts()],size=size)
def collect(p,name,folder,cancel=None,progress=lambda n:None):
    """Write the folder. Returns facts, or None when it was cancelled. Nothing stays behind after a problem."""
    from .project import save,EXT
    root=Path(folder)/name
    if root.exists():raise ValueError(f'“{name}” is already in that folder. Choose another name or folder.')
    todo=plan(p)
    if shutil.disk_usage(folder).free<todo['size']+(200<<20):raise ValueError(f"This needs {todo['size']/2**30:.1f} GB. There is not enough free space on that drive.")
    root.mkdir();moved={};used=set();done=0
    def copy(src,dest):
        nonlocal done
        dest.parent.mkdir(parents=True,exist_ok=True)
        with open(src,'rb') as a,open(dest,'xb') as b:
            while part:=a.read(4<<20):
                if cancel is not None and cancel.is_set():raise InterruptedError
                b.write(part);done+=len(part);progress(min(99,round(100*done/max(1,todo['size']))))
        shutil.copystat(src,dest)
    try:
        for f,kind in todo['files'].items():
            src=Path(f);more=beside(f);n=1;stem=src.stem
            if more:
                while (kind,f'{stem} {n}'.casefold()) in used:n+=1
                used.add((kind,f'{stem} {n}'.casefold()));home=root/kind/f'{stem} {n}';dest=home/src.name
                for b in more:copy(b,home/b.relative_to(src.parent.resolve()))
            else:
                label=src.name
                while (kind,label.casefold()) in used:n+=1;label=f'{stem} {n}{src.suffix}'
                used.add((kind,label.casefold()));dest=root/kind/label
            copy(src,dest);moved[f]=str(dest.resolve())
        for f in todo['fonts']:copy(f,root/FONTS/Path(f).name)
        q=deepcopy(p)
        for d,k,kind in holders(q):
            if d[k] in moved:d[k]=moved[d[k]]
        for m in q['media'].values():m.pop('proxy',None)
        out=root/(name+EXT);save(out,q);progress(100)
        return dict(path=str(out),files=len(moved),fonts=len(todo['fonts']),bytes=done,missing=todo['missing'],missing_fonts=todo['missing_fonts'])
    except InterruptedError:shutil.rmtree(root,ignore_errors=True);return None
    except BaseException:shutil.rmtree(root,ignore_errors=True);raise        # This folder was made here, a moment ago.
def rehome(p,path):
    """Use files beside a project that moved. Returns (project, number of files found again, font files that are not installed here)."""
    root=Path(path).resolve().parent;found={}
    for d,k,kind in holders(p):
        f=Path(d[k])
        if kind and not f.is_file():
            parts=f.parts;at=max((i for i,x in enumerate(parts[:-1]) if x==kind),default=None);near=root.joinpath(*parts[at:]) if at is not None else root/kind/f.name
            # Only real files inside of these folders, never something a link points to.
            if near.is_file() and near.resolve()==near and root/kind in near.parents:found[d[k]]=str(near)
    if found:
        p=deepcopy(p)
        for d,k,_ in holders(p):
            if d[k] in found:d[k]=found[d[k]]
    letters=[]
    for n in font_names(p):
        if fonts.missing(n):letters+=[str(f) for e in fonts.KINDS if (f:=root/FONTS/(n[:-len(fonts.MARK)]+e)).is_file()][:1]
    return p,len(found),letters
