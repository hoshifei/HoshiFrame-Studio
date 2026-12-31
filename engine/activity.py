"""What changed between two real project states, and exact recordings of those changes. No Qt and no AI."""
import json,re,time
from pathlib import Path

SKIP=('id','link','part','keys','ease')
def title(p,v,what):
    if what=='clip':return p['media'].get(v['media'],{}).get('name') or Path(p['media'].get(v['media'],{}).get('path','Clip')).name
    return ((v.get('text') if v.get('kind','Text')=='Text' else '') or v.get('name') or v.get('kind') or what).replace('\n',' ')[:40]
def short(v):
    if isinstance(v,float):return f'{v:g}'
    if isinstance(v,(int,str,bool)):return str(v)[:24]
    if isinstance(v,list) and v and all(isinstance(x,dict) and x.get('name') for x in v):return ', '.join((x.get('label') or x['name']) if x['name']!='Custom shader' else 'own shader' for x in v)[:40]
    return f'{len(v)} items' if isinstance(v,list) else 'updated' if v is not None else 'off'
def spot(v,what):return dict(track=v.get('track'),at=v.get('at',0),length=v.get('length',1),what=what)

def describe(old,new):
    """Events in timeline order. Every event comes from a difference between the two states."""
    out=[]
    for what,key in (('clip','clips'),('layer','layers'),('tone','tones')):
        before={v['id']:v for v in old.get(key,[]) if 'id' in v};after={v['id']:v for v in new.get(key,[]) if 'id' in v}
        for i,v in after.items():
            u=before.get(i);p=new
            if u==v:continue
            event=dict(id=i,what=what,name=title(p,v,what),to=spot(v,what))
            if u is None:
                part=next((o for o in before.values() if what=='clip' and o['media']==v['media'] and o['track']==v['track'] and o['at']<v['at']<o['at']+o['length'] and after.get(o['id'],{}).get('length',0)<o['length']),None)
                out.append(event|dict(kind='split' if part else 'create',text=('Split ' if part else 'Added ')+event['name']));continue
            event['was']=spot(u,what);moved=u.get('track')!=v.get('track') or u.get('at')!=v.get('at');sized=u.get('length')!=v.get('length')
            if moved and not sized:out.append(event|dict(kind='move',text='Moved '+event['name']))
            elif sized:out.append(event|dict(kind='trim',text='Trimmed '+event['name']))
            ka,kb=u.get('keys',{}),v.get('keys',{})
            for prop in kb.keys()|ka.keys():
                if ka.get(prop)==kb.get(prop):continue
                frames=[int(f) for f,n in kb.get(prop,{}).items() if ka.get(prop,{}).get(f)!=n]
                out.append(event|dict(kind='key',frames=[v.get('at',0)+f-(v.get('start',0) if what=='clip' else 0) for f in frames][:40],text=(f'{len(frames)} {prop} keys on ' if frames else f'Removed {prop} keys from ')+event['name']))
            if v.get('scene')!=u.get('scene') and v.get('kind') in ('3D Scene','2D Graphic'):
                last=(v.get('revisions') or [{}])[-1];out.append(event|dict(kind='scene',changes=last.get('changes',[]),revision=last.get('n'),text=event['name']+': '+(', '.join(last.get('changes',[])[:3]) or last.get('note') or 'scene text changed')))
            props=[k for k in v.keys()|u.keys() if k not in SKIP and not (k in ('scene','revisions') and v.get('kind') in ('3D Scene','2D Graphic')) and k not in ('track','at','length','start') and u.get(k)!=v.get(k)]
            if props:out.append(event|dict(kind='change',text=event['name']+': '+', '.join(f'{k} {short(v.get(k))}' for k in sorted(props)[:3])+(f' and {len(props)-3} more' if len(props)>3 else '')))
        for i,u in before.items():
            if i not in after:name=title(old,u,what);out.append(dict(id=i,what=what,name=name,was=spot(u,what),kind='delete',text='Removed '+name))
    for key,text in (('captions','Captions'),('markers','Markers'),('beats','Beat markers'),('media','Media library'),('volumes','Track volumes'),('master','Master volume'),('caption_style','Caption style'),('locked','Track locks'),('mute','Muted tracks')):
        if old.get(key)!=new.get(key):out.append(dict(kind='project',what=key,text=text+' changed'))
    if not out and old!=new:out.append(dict(kind='project',what='project',text='Project settings changed'))
    return out

def shorter(old,new):
    """A 3D scene repeats its revisions in every state. Only the new ones are stored."""
    a,b=(old or {}).get('revisions'),new.get('revisions')
    if not a or not b:return new
    known={r['n']:r for r in a};return new|dict(revisions=dict(have=[r['n'] if known.get(r['n'])==r else r for r in b]))
def longer(old,new):
    b=new.get('revisions')
    if not isinstance(b,dict):return new
    known={r['n']:r for r in old['revisions']};return new|dict(revisions=[known[r] if type(r)==int else r for r in b['have']])
def delta(old,new):
    """Small exact difference. apply(old, delta) gives new again."""
    out={'gone':[k for k in old if k not in new],'set':{},'lists':{}}
    for k,v in new.items():
        u=old.get(k)
        if u is v or u==v:continue
        ids=lambda x:isinstance(x,list) and x and all(isinstance(i,dict) and 'id' in i for i in x)
        if ids(u) and ids(v) and len({i['id'] for i in v})==len(v):
            before={i['id']:i for i in u};out['lists'][k]=dict(order=[i['id'] for i in v],items=[shorter(before.get(i['id']),i) for i in v if before.get(i['id'])!=i])
        else:out['set'][k]=v
    return out
def apply(old,d):
    p={k:v for k,v in old.items() if k not in d['gone']}|d['set']
    for k,v in d['lists'].items():
        known={i['id']:i for i in old[k]};known|={i['id']:longer(known.get(i['id']),i) for i in v['items']};p[k]=[known[i] for i in v['order']]
    return p

def clean(name,limit=40):return re.sub(r'[^\w .,:;!?()&/+\'-]','',str(name or ''))[:limit].strip()

class Recording:
    """One editing session: a first state and exact differences. Optionally written to a local file as it happens."""
    LIMIT=3000
    def __init__(self,path=None):self.base=None;self.steps=[];self.path=Path(path) if path else None;self.last=None
    def write(self,row,mode='a'):
        if not self.path:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with open(self.path,mode,encoding='utf8') as f:f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    def add(self,old,new,who,task='',ai=False,events=None):
        if self.base is None or self.last is not old and self.last!=old or len(self.steps)>=self.LIMIT:
            # A gap would make the replay wrong, so a new recording starts from the present state.
            self.base=old;self.steps=[];self.write(dict(format='hoshi-session',version=1,project=old),'w')
        step=dict(t=round(time.time(),2),who=who,task=task,ai=ai,delta=delta(old,new),events=[dict(kind=e['kind'],text=e['text']) for e in (describe(old,new) if events is None else events)][:60])
        self.steps.append(step);self.last=new;self.write(step);return step
    def states(self):
        p=self.base;yield p
        for s in self.steps:p=apply(p,s['delta']);yield p
    @classmethod
    def load(cls,path):
        from .project import validate
        if Path(path).stat().st_size>200_000_000:raise ValueError('This recording is too large')
        r=cls()
        try:
            with open(path,encoding='utf8') as f:
                head=json.loads(f.readline())
                if head.get('format')!='hoshi-session' or head.get('version')!=1:raise ValueError('This is not a session recording')
                r.base=head['project'];validate(r.base)
                for line in f:
                    s=json.loads(line)
                    if set(s)!={'t','who','task','ai','delta','events'}:raise ValueError('Damaged recording')
                    r.steps.append(s|dict(who=clean(s['who']),task=clean(s['task'],160)))
                    if len(r.steps)>cls.LIMIT:raise ValueError('This recording is too long')
            for p in r.states():validate(p)
        except (KeyError,TypeError,AttributeError,json.JSONDecodeError,UnicodeDecodeError):raise ValueError('Damaged recording') from None
        r.last=p;return r
