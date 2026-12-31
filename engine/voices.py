"""Voice catalog and model files. Downloads start only from install(), after a person agreed. No Qt here."""
import hashlib,json,os,shutil,threading,urllib.parse,urllib.request
from pathlib import Path
from .resources import Cancelled

CATALOG=json.loads(Path(__file__).with_name('voices.json').read_text(encoding='utf8'))['engines']
RESERVE=1<<30
def engine(key):
    e=next((e for e in CATALOG if e['id']==key),None)
    if not e:raise ValueError('Unknown voice engine')
    return e
def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urllib.parse.urlsplit(newurl).scheme!='https':raise ValueError('The server redirected to an unsafe address')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

class Models:
    """Files in the chosen folder, or read-only ones that other programs already keep in the Hugging Face cache."""
    def __init__(self,folder,hub=None):self.folder=Path(folder);self.hub=Path(hub) if hub else Path.home()/'.cache/huggingface/hub'
    def own(self,e,f):return self.folder/e['id']/f['path']
    def shared(self,e,f):return self.hub/('models--'+e['repo'].replace('/','--'))/'snapshots'/e['revision']/f['path']
    def find(self,e,f):
        """The existing file, or None. Its checksum is tested before it is used."""
        for path in (self.own(e,f),self.shared(e,f)):
            try:
                if path.stat().st_size==f['size']:return path
            except OSError:pass
    def needed(self,e,voice=None):return e['files']+([e['voices'][voice]['file']] if voice else [])
    def missing(self,e,voice=None):return [f for f in self.needed(e,voice) if not self.find(e,f)]
    def voices(self,e):return [v for v,d in e.get('voices',{}).items() if self.find(e,d['file'])]
    def state(self,e):
        if e['status']!='supported':return 'Not supported yet'
        lost=self.missing(e);return 'Installed' if not lost else 'Incomplete' if len(lost)<len(e['files']) else 'Not installed'
    def verify(self,e,voice=None):
        """Names of damaged files."""
        return [f['path'] for f in self.needed(e,voice) if (p:=self.find(e,f)) and digest(p)!=f['sha256']]
    def size(self,e,voice=None):return sum(f['size'] for f in self.missing(e,voice))
    def url(self,e,f):return f"https://huggingface.co/{e['repo']}/resolve/{e['revision']}/{urllib.parse.quote(f['path'])}"
    def install(self,e,voice=None,progress=None,cancel=None,open_=None):
        """Download what is missing, test every checksum, and only then put a file in place."""
        if e['status']!='supported':raise ValueError(e['name']+' is not supported yet')
        cancel=cancel or threading.Event();todo=self.missing(e,voice);total=sum(f['size'] for f in todo);got=0
        if not todo:return 0
        self.folder.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(self.folder).free<total+RESERVE:raise ValueError(f'Not enough space. This needs {total/1e6:.0f} MB and 1 GB should stay free.')
        open_=open_ or urllib.request.build_opener(Redirect).open
        for f in todo:
            dest=self.own(e,f);dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_name(dest.name+'.part');h=hashlib.sha256();n=0
            try:
                with open_(urllib.request.Request(self.url(e,f),headers={'User-Agent':'HoshiFrame'}),timeout=30) as r,open(part,'wb') as out:
                    while block:=r.read(1<<18):
                        if cancel.is_set():raise Cancelled('Download')
                        n+=len(block)
                        if n>f['size']:raise ValueError('The file is larger than expected')
                        h.update(block);out.write(block)
                        if progress:progress(got+n,total)
                if n!=f['size'] or h.hexdigest()!=f['sha256']:raise ValueError(f['path']+' did not match its checksum and was not installed')
                os.replace(part,dest);got+=n
            finally:part.unlink(missing_ok=True)
        return total
    def remove(self,e,voice=None):
        """Delete files this app installed. The shared cache is never touched. Returns freed bytes."""
        freed=0
        for f in [e['voices'][voice]['file']] if voice else e['files']+[v['file'] for v in e['voices'].values()]:
            p=self.own(e,f)
            if p.is_file():freed+=p.stat().st_size;p.unlink()
        for d in (self.folder/e['id']/'voices',self.folder/e['id']):
            try:d.rmdir()
            except OSError:pass
        return freed
    def relocate(self,folder):
        """Use another folder and take the installed files along."""
        new=Path(folder);moves=[(self.own(e,f),new/e['id']/f['path']) for e in CATALOG if e['status']=='supported' for f in e['files']+[v['file'] for v in e['voices'].values()] if self.own(e,f).is_file()]
        if new.resolve()==self.folder.resolve():return 0
        for a,b in moves:
            b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(a,b)
        for a,_ in moves:a.unlink()
        self.folder=new;return len(moves)
