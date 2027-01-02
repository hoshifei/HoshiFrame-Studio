"""What a connected agent may do, and in which folders. The user decides once and can take it back at any time."""
import base64,json,os,sys
from pathlib import Path
# name: (session mode, review every change, explanation)
LEVELS={'Read Only':('Read',True,'Look at the project, its pictures and its sound measurements. Change nothing.'),
    'Edit with Review':('Edit',True,'Every change waits for your approval.'),
    'Full Editing Access':('Edit',False,'Import, edit, analyze, preview, save, record and export without asking again, including supported local media. External writes still need permission.')}
ALWAYS='Always asks first or stays impossible: deleting or overwriting files, writes outside approved folders, installing voices or software, uploads, paid services, system commands, unlocking tracks and access for other agents.'
KEY='access016'
def level_of(mode,review):return 'Off' if mode=='Off' else 'Read Only' if mode=='Read' else 'Edit with Review' if review else 'Full Editing Access'

def seal(text):
    if sys.platform!='win32':raise ValueError('Access can be remembered on Windows only.')
    import win32crypt
    return base64.b64encode(win32crypt.CryptProtectData(text.encode(),'HoshiFrame',b'access',None,None,1)).decode()
def unseal(text):
    import win32crypt
    return win32crypt.CryptUnprotectData(base64.b64decode(text),b'access',None,None,1)[1].decode()

class Access:
    """Remembered choices, encrypted for this Windows user. A changed or copied entry counts as no permission."""
    def __init__(self,settings):
        self.settings=settings;self.data=dict(everywhere='',projects={},folders=[]);self.session=set();text=settings.value(KEY,'')
        if text:
            try:
                v=json.loads(unseal(text))
                if v['everywhere'] in ('',*LEVELS) and all(k in LEVELS for k in v['projects'].values()) and all(isinstance(f,str) for f in v['folders']):self.data={k:v[k] for k in self.data}
            except Exception:pass
    def save(self):
        if any(self.data.values()):self.settings.setValue(KEY,seal(json.dumps(self.data)))
        else:self.settings.remove(KEY)
    def level(self,project):return self.data['projects'].get(project) or self.data['everywhere']
    def remember(self,project,level,everywhere=False):
        if everywhere:self.data['everywhere']=level;self.data['projects']={}
        else:self.data['everywhere']='';self.data['projects'][project]=level
        self.save()
    def moved(self,old,new,copy=False):
        """A renamed project keeps its permission. After Save As the original keeps it too."""
        held=self.data['projects'].get(old)
        if not held:return
        if not copy:del self.data['projects'][old]
        self.data['projects'][new]=held;self.save()
    def extend(self,source,new):
        """A project that an agent made from or beside a remembered one is covered by the same choice."""
        if self.data['projects'].get(source) and not self.data['projects'].get(new):self.data['projects'][new]=self.data['projects'][source];self.save()
    def forget(self):self.data['everywhere']='';self.data['projects']={};self.save()
    def allow(self,folder,keep=True):
        folder=str(Path(folder).resolve())
        if keep and folder not in self.data['folders']:self.data['folders'].append(folder);self.save()
        self.session.add(folder)
    def disallow(self,folder):
        self.session.discard(folder);self.data['folders']=[f for f in self.data['folders'] if f!=folder];self.save()
    def roots(self,editor,reading):
        """Folders in scope: projects, this project, what the user allowed, and for reading also where its media already is."""
        from projects import location
        out={Path(location(self.settings)),*map(Path,self.data['folders']),*map(Path,self.session)}
        if editor:
            out.add(editor.path.parent)
            if reading:out|={Path(m['path']).parent for m in editor.p['media'].values()}
        return out
    def inside(self,path,editor,reading=True):
        text=str(path)
        if text.startswith(('\\\\','//')):raise ValueError('Network paths are not supported.')
        if not Path(text).is_absolute():raise ValueError('Give a full path, for example C:\\Videos\\clip.mp4.')
        full=Path(os.path.normcase(Path(text).resolve()))
        for root in self.roots(editor,reading):
            root=Path(os.path.normcase(root.resolve()))
            # A whole drive is never in scope by accident, for example because one media file lies in C:\\.
            if root!=Path(root.anchor) and (full==root or root in full.parents):return True
        return False
