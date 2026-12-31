"""Named copies of a project next to its file. Older automatic copies make room, named ones stay."""
import re,time
from pathlib import Path
from .project import save,read,EXT
AUTO='auto'
def folder(path):return Path(str(path)[:-len(EXT)]+'.checkpoints')
def items(path):
    """Newest first."""
    out=[]
    for f in folder(path).glob('*'+EXT) if folder(path).is_dir() else ():
        m=re.fullmatch(r'(\d{8}-\d{6}-\d{3}) (.+)',f.name[:-len(EXT)])
        if m:out.append(dict(id=m[1],label=m[2],bytes=f.stat().st_size,file=f))
    return sorted(out,key=lambda v:v['id'],reverse=True)
def create(path,p,label='',limit=12):
    label=re.sub(r'[^\w .,()&+-]','',label)[:60].strip(' .') or AUTO;where=folder(path);where.mkdir(exist_ok=True)
    while True:
        now=time.time();key=time.strftime('%Y%m%d-%H%M%S',time.localtime(now))+f'-{int(now*1000)%1000:03}'
        if not any(v['id']==key for v in items(path)):break
        time.sleep(.002)
    save(where/(key+' '+label+EXT),p)
    for old in [v for v in items(path) if v['label']==AUTO][limit:]:old['file'].unlink(missing_ok=True)
    return dict(id=key,label=label)
def load(path,key):
    found=next((v for v in items(path) if v['id']==key),None)
    if not found:raise ValueError('Unknown checkpoint. List them first.')
    return read(found['file'])
