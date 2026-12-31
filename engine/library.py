"""The Creative Asset Library: reusable shaders, effects, graphics, scenes, materials, lights, cameras and sounds.

Everything is data and stays on this computer. An asset is one JSON description. Pictures, drawings and models it uses are
copies named after their content, so projects keep working when the asset is changed or removed.
A package (.hoshiasset) is a ZIP file with manifest.json, thumb.png and a folder "files". docs/ASSET_PACKAGES.md describes it.
"""
import ast,hashlib,io,json,os,re,threading,time,zipfile
from copy import deepcopy
from pathlib import Path
from PIL import Image
from . import fonts,motion,scene_language as language,scenes3d,shaders
from .log import LOG
from .registry import REGISTRY
from .version import VERSION

FORMAT='hoshi-asset';LEVEL=1;NEEDS=(0,1,9)
# type: what the data holds.  layers: a composition.  effects, sound: a stack.  transition: one.  material: values and shader.  part: scene text.
TYPES=('layers','effects','sound','transition','material','part')
CATEGORIES=('2D graphics','3D scenes','Titles','Motion graphics','Code themes','Shader backgrounds','Effects','Transitions','Materials','Lighting','Cameras','Particles','Audio presets','Other')
FILES={'.png':'picture','.jpg':'picture','.jpeg':'picture','.webp':'picture','.bmp':'picture','.svg':'drawing','.glb':'model','.obj':'model'}
LIMIT=dict(package=200<<20,total=300<<20,file=150<<20,entries=40,manifest=6<<20,assets=2000)
EXTRA=('assets','shaders')   # Layer fields that only the library and the scene operations may set.
SUFFIX='.hoshiasset'
lock=threading.RLock();listeners=[]

def folder():return Path(os.environ.get('LOCALAPPDATA') or Path.home())/'HoshiFrame'/'Library'
def part(name):f=folder()/name;f.mkdir(parents=True,exist_ok=True);return f
def write(path,data):
    from .project import atomic
    atomic(path,data if isinstance(data,bytes) else data.encode('utf8'))
def digest(data):return hashlib.sha256(data).hexdigest()
def key_of(a):return digest(json.dumps([a['type'],{k:v for k,v in a['data'].items() if k!='name'}],sort_keys=True,separators=(',',':')).encode())[:24]
def rebased(rows):
    """Plain IDs, so that the same content is always the same asset."""
    book={v['id']:str(i) for i,v in enumerate(rows)};out=[]
    for v in rows:
        v=deepcopy(v);v['id']=book[v['id']]
        if v.get('parent'):v['parent']=book[v['parent']]
        if v.get('target'):v['target']['layer']=book[v['target']['layer']]
        out.append(v)
    return out
def need(ok,text):
    if not ok:raise ValueError(text)

# Values that can be changed when an asset is used ---------------------------------
def literal(n):
    try:v=ast.literal_eval(n)
    except (ValueError,TypeError,SyntaxError,MemoryError):return None
    if type(v) in (int,float,str,bool):return v
    if type(v) in (tuple,list) and 1<=len(v)<=60 and all(type(x) in (int,float,str) or type(x) in (tuple,list) and len(x)<=6 and all(type(y) in (int,float,str) for y in x) for x in v):return v
def variables(source):
    """Names at the top of a scene that hold a plain value: name -> (value, place of the value in the text)."""
    try:body=ast.parse(source).body
    except (SyntaxError,ValueError,RecursionError,MemoryError):return {}
    out={};twice=set()
    for n in body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            k=n.targets[0].id;v=literal(n.value)
            if k in out:twice.add(k)
            elif v is not None:out[k]=(v,(n.value.lineno,n.value.col_offset,n.value.end_lineno,n.value.end_col_offset))
    return {k:v for k,v in list(out.items())[:24] if k not in twice}
def like(old,new):return isinstance(new,str) if isinstance(old,str) else type(new)==bool if type(old)==bool else type(new) in (int,float) if type(old) in (int,float) else type(new) in (list,tuple) and 1<=len(new)<=60
def written(source,values):
    """The text with other values for some of its names."""
    known=variables(source);lines=[l.encode('utf8') for l in source.split('\n')]
    for k,(old,(a,b,c,d)) in sorted(known.items(),key=lambda q:q[1][1],reverse=True):
        if k in values:
            need(like(old,values[k]),f'{k} needs a value like {old!r}.');new=values[k];text=repr(tuple(new) if isinstance(new,list) and isinstance(old,tuple) else new).encode('utf8')
            lines[a-1:c]=[lines[a-1][:b]+text+lines[c-1][d:]]
    return b'\n'.join(lines).decode('utf8')
def labelled(k):return k.replace('_',' ').capitalize()
def options(a):
    """What can be set when the asset is used: a list with name, label, kind and the normal value."""
    out=[];seen=set();d=a['data']
    def add(k,**v):
        if k not in seen:seen.add(k);out.append(dict(name=k,**v))
    def shader(item):
        for k,x in shaders.read(item['code']).params.items():
            v=item.get('params',{}).get(k,x['default']);add(k,label=x['label'],kind='color' if x.get('color') else 'number',value=v,**({} if x.get('color') else dict(min=x['min'],max=x['max'],whole=bool(x.get('whole') or x.get('switch')))))
    def scene(source):
        for k,(v,_) in variables(source).items():add(k,label=labelled(k),kind='text' if isinstance(v,str) and not re.fullmatch('#[0-9A-Fa-f]{6}',v) else 'color' if isinstance(v,str) else 'switch' if type(v)==bool else 'number' if type(v) in (int,float) else 'list',value=v)
    try:
        if a['type']=='layers':
            for v in d['layers']:
                if 'scene' in v and v['kind'] in scenes3d.KINDS:scene(v['scene'])
                if 'shader' in v:shader(v['shader'])
                if v['kind']=='Text':add('text' if 'text' not in seen else f"text {sum(k.startswith('text') for k in seen)+1}",label='Text' if 'text' not in seen else f"Text {sum(k.startswith('text') for k in seen)+1}",kind='text',value=v.get('text',''))
        elif a['type']=='transition' and 'code' in d['config']:shader(d['config'])
        elif a['type']=='effects':[shader(i) for i in d['items'] if 'code' in i]
        elif a['type']=='material' and d.get('shader'):shader(d['shader'])
        elif a['type']=='part':scene(d['text'])
    except language.SceneError:pass
    return out[:60]
def changed(a,values):
    """The data with chosen values."""
    d=deepcopy(a['data'])
    if not values:return d
    need(isinstance(values,dict),'values is an object of names and values.');known={o['name']:o for o in options(a)};wrong=set(values)-set(known)
    need(not wrong,f"“{a['name']}” has these values: {', '.join(known) or 'none'}. Unknown: {', '.join(sorted(map(str,wrong)))}.")
    def shader(item):
        s=shaders.read(item['code']);item['params']=dict(item.get('params',{}),**{k:v for k,v in values.items() if k in s.params})
    if a['type']=='layers':
        n=0
        for v in d['layers']:
            if 'scene' in v and v['kind'] in scenes3d.KINDS:v['scene']=written(v['scene'],values)
            if 'shader' in v:shader(v['shader'])
            if v['kind']=='Text':
                n+=1;k='text' if n==1 else f'text {n}'
                if k in values:v['text']=str(values[k])[:1000]
    elif a['type']=='transition' and 'code' in d['config']:shader(d['config'])
    elif a['type']=='effects':[shader(i) for i in d['items'] if 'code' in i]
    elif a['type']=='material' and d.get('shader'):shader(d['shader'])
    elif a['type']=='part':d['text']=written(d['text'],values)
    return d

# Files ------------------------------------------------------------------------------
def places(data):
    """Every (holder, key) in the data where the path of a file stands."""
    for v in data.get('layers',[]):
        for f in (v.get('assets') or {}).values():yield f,'path'
        for k in (v.get('shader') or {}).get('files',{}):yield v['shader']['files'],k
        for i in v.get('stack',[]):
            for k in i.get('files',{}):yield i['files'],k
    for i in data.get('items',[]):
        for k in i.get('files',{}):yield i['files'],k
    for k in (data.get('config') or {}).get('files',{}):yield data['config']['files'],k
def looked(name,raw):
    """Whether a file really is what its name says. Only our own readers open it, nothing in it runs."""
    kind=FILES.get(Path(name).suffix.lower());need(kind,f'{Path(name).name}: this kind of file cannot be in an asset. Allowed: '+', '.join(FILES))
    need(0<len(raw)<=LIMIT['file'],f'{Path(name).name}: the file is empty or too large.')
    try:
        if kind=='picture':
            from .scene_shapes import picture
            picture(raw)
        elif kind=='drawing':
            from .flat_shapes import read_svg
            read_svg(raw.decode('utf8'))
        elif Path(name).suffix.lower()=='.glb':need(raw[:4]==b'glTF' and int.from_bytes(raw[8:12],'little')<=len(raw),'not a GLB file')
        else:need(b'\0' not in raw[:4096] and re.search(rb'(?m)^\s*v\s',raw[:1<<20]),'not an OBJ file')
    except language.SceneError as exc:raise ValueError(f'{Path(name).name}: {exc.text}') from None
    except (OSError,ValueError,SyntaxError,UnicodeDecodeError) as exc:raise ValueError(f'{Path(name).name}: the file is damaged or not supported ({str(exc)[:80]}).') from None
def stored(name,raw):
    """Keep one copy of a file under the name of its content."""
    looked(name,raw);label=digest(raw)[:32]+Path(name).suffix.lower();f=part('files')/label
    if not f.is_file() or f.stat().st_size!=len(raw):write(f,raw)
    return label
def real(data):
    """The data with full paths instead of names of stored files."""
    d=deepcopy(data);root=part('files')
    for holder,k in places(d):
        v=str(holder[k]);need(re.fullmatch(r'asset:[0-9a-f]{32}\.\w{3,4}',v),'This asset refers to a file outside of the library.');f=root/v[6:];need(f.is_file(),f'A file of this asset is missing: {f.name}. Import the package again.');holder[k]=str(f)
    return d
def own(data):
    """The data with copies of its files in the library."""
    d=deepcopy(data)
    for holder,k in places(d):
        f=Path(holder[k]);need(f.suffix.lower()!='.gltf','A glTF file with separate parts cannot be saved in an asset. Export the model as one GLB file.');need(f.is_file(),f'This file is missing: {f.name}');need(f.stat().st_size<=LIMIT['file'],f'{f.name} is too large for an asset.');holder[k]='asset:'+stored(f.name,f.read_bytes())
    return d

# Reading and checking ----------------------------------------------------------------
TEXTS=dict(name=80,about=600,category=40,author=120,license=2000)
def kinds_used(data):
    from .art import KINDS
    names=[v.get('kind') for v in data.get('layers',[]) if isinstance(v,dict)];items=[*data.get('items',[]),*([data['config']] if isinstance(data.get('config'),dict) else [])]
    for v in data.get('layers',[]):items+=v.get('stack',[]) or []
    return [k for k in names if k not in KINDS],[i.get('name') for i in items if isinstance(i,dict) and i.get('name') not in REGISTRY]
def font_names(data):
    found=set()
    def walk(v,k=None):
        if isinstance(v,dict):[walk(x,n) for n,x in v.items()]
        elif isinstance(v,list):[walk(x,k) for x in v]
        elif isinstance(v,str):
            if k=='font':found.add(v)
            elif k in ('scene','text') and 'font' in v:found.update(re.findall(r'font\s*=\s*["\']([^"\'\n]{1,70})',v))
    walk(data);return sorted(found)
def missing(a):
    """Fonts that this computer does not have. The asset works, but looks different."""
    return [f for f in a.get('needs',{}).get('fonts',[]) if fonts.missing(f) or (f.endswith(fonts.MARK) is False and f+fonts.MARK in a.get('needs',{}).get('fonts',[]) and fonts.missing(f+fonts.MARK))]
def check(a):
    """The form of a description from outside. Raises ValueError with one plain sentence."""
    need(isinstance(a,dict) and a.get('format')==FORMAT,'This is not a HoshiFrame asset.');need(type(a.get('level'))==int and a['level']>=1,'This asset has no format level.')
    asks=a.get('needs',{});need(isinstance(asks,dict) and set(asks)<={'app','fonts'},'Invalid dependencies.');app=asks.get('app','0');need(isinstance(app,str) and re.fullmatch(r'\d{1,3}(\.\d{1,3}){0,2}',app),'Invalid version of the application.')
    mine=tuple(map(int,re.findall(r'\d+',VERSION)[:3]));need(a['level']<=LEVEL and tuple(map(int,app.split('.')))<=mine,f'This asset needs HoshiFrame Studio {app} or newer. This is {VERSION}.')
    need(set(a)<={'format','level','id','type','data','needs','tags','version','made','builtin',*TEXTS},'This asset has unknown fields.');need(a.get('type') in TYPES and isinstance(a.get('data'),dict),'Unknown type of asset.')
    for k,n in TEXTS.items():need(isinstance(a.get(k,''),str) and len(a.get(k,''))<=n and (k in ('license','about') or a.get(k,'').isprintable()),f'The field {k} is too long or not a text.')
    need(a.get('name','').strip(),'The asset has no name.');need(a.get('category','Other') in CATEGORIES,'Unknown category.');need(isinstance(a.get('tags',[]),list) and len(a.get('tags',[]))<=20 and all(isinstance(t,str) and 0<len(t)<=30 and t.isprintable() for t in a.get('tags',[])),'Use up to 20 short tags.')
    need(type(a.get('version',1))==int and 1<=a.get('version',1)<=100000,'Invalid version.');need(isinstance(asks.get('fonts',[]),list) and len(asks.get('fonts',[]))<=40 and all(isinstance(f,str) and len(f)<=80 for f in asks.get('fonts',[])),'Invalid list of fonts.')
    d=a['data'];fields=dict(layers={'format','version','name','fps','layers'},effects={'items'},sound={'items'},transition={'config'},material={'props','shader'},part={'text','kind'})[a['type']];need(set(d)<=fields,'This asset has unknown data.')
    need(isinstance(d.get('layers',[]),list) and all(isinstance(v,dict) for v in d.get('layers',[])) and isinstance(d.get('items',[]),list) and all(isinstance(v,dict) for v in d.get('items',[])),'This asset is damaged.')
    kinds,effects=kinds_used(d);need(not kinds and not effects,'This asset needs parts that this version does not have: '+', '.join(map(str,(kinds+effects)[:6]))+'.')
    return a
def tried(a):
    """Use the asset once in an empty project. What does not work there is refused."""
    p,where=stage(a);return apply(p,a,**where)
def stage(a):
    """A small project in which an asset can be used, and where."""
    from .project import new,edit
    p=new(1280,720,30)
    if a['type'] in ('effects','transition','sound'):
        m=dict(path=str(folder()/'sample.mp4'),kind='video',frames=900,width=1280,height=720,audio=True,rate=30.);p['media']={'m':m};p=edit(p,[dict(action='append',media='m',track='V1',at=0)]);from .bulk import DO
        ids=[c['id'] for c in p['clips'] if c['track'][0]==('A' if a['type']=='sound' else 'V')]
        if a['type']=='transition':
            c=next(c for c in p['clips'] if c['id']==ids[0]);p=edit(p,[dict(action='split',id=ids[0],at=150)]);ids=[c['id'] for c in p['clips'] if c['track'][0]=='V' and c['at']==150]
        return p,dict(id=ids[0])
    if a['type'] in ('material','part'):
        from .art import make
        kind=a['data'].get('kind','3D Scene');v=make(kind,0,150,scene=BASE['material'] if a['type']=='material' else BASE.get(a.get('category'),BASE['Lighting']) if kind=='3D Scene' else 'circle(200)\n',width=1000,height=1000);p['layers']=[v];return p,dict(id=v['id'],object='sample')
    return p,dict(at=0)
BASE={'material':'background("#10121f", "#2a2d4a")\nenvironment(softbox=1.4)\nshadows(1, 1.5)\nplane((14, 14), rotation=(-90, 0, 0), color="#30344f", roughness=0.7)\nbox((9, 1.6, 0.2), position=(0, 1, -2.2), pattern="checker", color="#565c86", color2="#232743", pattern_scale=2)\nsphere(1, position=(0, 1, 0), detail=64, name="sample")\nsun((-0.6, -1, -0.7), "#ffffff", 3)\ncamera((0, 1.7, 4.6), (0, 0.95, 0), fov=38)\n',
    'Lighting':'background("#0a0b14")\nenvironment(strength=0.25, softbox=0.2)\nplane((14, 14), rotation=(-90, 0, 0), color="#7b7f95", roughness=0.7)\nsphere(0.8, position=(-0.9, 0.8, 0), color="#d9dbe6", roughness=0.35)\nbox((1.1, 1.1, 1.1), bevel=0.06, position=(1.1, 0.55, 0.1), rotation=(0, 30, 0), color="#d9dbe6", roughness=0.6)\ncamera((0, 2, 5.6), (0, 0.7, 0), fov=38)\n',
    'Cameras':'background("#141a33", "#3a3160")\nplane((40, 40), rotation=(-90, 0, 0), color="#39415c", pattern="checker", color2="#2b3149", pattern_scale=0.5)\nbox((1, 2, 1), position=(0, 1, 0), color="#ffb04a", bevel=0.05)\nsphere(0.6, position=(-2, 0.6, 1), color="#8f7bff")\ncylinder(0.4, 1.4, position=(2, 0.7, -1), color="#43dedb")\nsun((-0.6, -1, -0.5), "#fff0dc", 3)\n',
    'Particles':'background("#070914")\nenvironment(strength=0.4)\nplane((14, 14), rotation=(-90, 0, 0), position=(0, -1, 0), color="#14172a", roughness=0.4)\ncamera((0, 0.6, 6), (0, 0.4, 0), fov=45)\n'}

# Using --------------------------------------------------------------------------------
def apply(p,a,at=0,length=None,id=None,object=None,values=None):
    """Put an asset into a project that may be changed. Returns the new project and the IDs of new or changed parts."""
    from .project import edit
    from .timing import rate
    d=real(changed(a,values));kind=a['type'];layers=p.get('layers',[])
    if kind=='layers':
        rows=d['layers'];extra=[{k:v.pop(k) for k in EXTRA if k in v} for v in rows];made=motion.place(d,at,rate(p),length);tail=made[len(made)-len(rows):]
        for v,x in zip(tail,extra):v.update(x)
        if len(rows)==1 and not tail[0].get('name'):tail[0]['name']=a['name']
        p=dict(p,layers=[*layers,*made])
        for v in tail:
            if v['kind'] in scenes3d.KINDS:scenes3d.check(v['scene'],v,p)
        return p,[v['id'] for v in made]
    look=next((v for v in layers if v['id']==id and v['kind']=='Adjustment'),None) if kind=='effects' else None
    if look:return edit(p,[dict(action='layer',mode='set',id=id,properties=dict(stack=[*look['stack'],*d['items']]))]),[id]
    if kind in ('effects','sound','transition'):
        c=next((c for c in p['clips'] if c['id']==id),None);need(c,f"“{a['name']}” goes onto a clip"+(' or an adjustment layer' if kind=='effects' else '')+'. Select one, or give its id.')
        if kind=='transition':
            q=edit(p,[dict(action='transition',id=id,config=d['config'])]);return q,[id]
        field='audio_fx' if kind=='sound' else 'effects'
        if kind=='sound' and c['track'][0]!='A':
            from .project import paired
            c=paired(p,c);need(c,'This preset goes onto a clip with sound.')
        need(c['track'][0]==('A' if kind=='sound' else 'V'),'Effects go onto a video or picture clip.');return edit(p,[dict(action=field,id=c['id'],items=[*c.get(field,[]),*d['items']])]),[c['id']]
    v=next((v for v in layers if v['id']==id),None);want=d.get('kind','3D Scene') if kind=='part' else '3D Scene';need(v and v['kind']==want,f"“{a['name']}” goes into a {want} layer. Select one, or give its id.")
    ops=[]
    if kind=='part':ops.append(dict(do='append',source='\n# '+a['name']+'\n'+d['text'].strip()+'\n',note=a['name']))
    else:
        need(object,'Choose the object that gets this material.')
        props=dict(d['props'])
        if d.get('shader'):name=re.sub(r'[^\w .-]','',a['name'])[:60] or 'Material';ops.append(dict(do='shader',object=name,value=d['shader']['code'],properties=d['shader'].get('params',{})));props['shader']=name
        ops.append(dict(do='set',object=object,properties=props,note=f"{object}: {a['name']}"))
    for op in ops:p=edit(p,[dict(action='layer',mode='scene',id=id,**op)])
    return p,[id]
def operation(p,op):
    """The edit operation "asset"."""
    a=get(op['name']);q,ids=apply(p,a,**{k:op[k] for k in ('at','length','id','object','values') if op.get(k) is not None});return q

# Saving ---------------------------------------------------------------------------------
def describe(type,data,name,category=None,about='',tags=(),author='',license=''):
    category=category or guess(type,data);a=dict(format=FORMAT,level=LEVEL,type=type,name=str(name).strip()[:80],about=about.strip(),category=category,tags=[t.strip()[:30] for t in tags if t.strip()],author=author.strip(),license=license.strip(),version=1,made=VERSION,needs=dict(app='.'.join(map(str,NEEDS)),fonts=font_names(data)),data=data);check(a);a['id']=key_of(a);return a
def guess(type,data):
    if type!='layers':return dict(effects='Effects',sound='Audio presets',transition='Transitions',material='Materials',part='Particles')[type]
    kinds=[v['kind'] for v in data['layers'] if v['kind']!='Group'];one=kinds[0] if len(set(kinds))==1 else ''
    return {'2D Graphic':'2D graphics','3D Scene':'3D scenes','Procedural 3D':'3D scenes','Text':'Titles','Code':'Code themes','Shader':'Shader backgrounds'}.get(one,'Motion graphics')
def from_layers(p,ids,name,**about):
    """An asset from layers of a project. Their history and measured sound stay in the project."""
    d=motion.pack(p,ids,name)
    for v in d['layers']:
        for k in ('revisions','stages','sound'):v.pop(k,None)
    d['layers']=rebased(d['layers'])
    return describe('layers',own(d),name,**about)
def from_clip(p,id,what,name,**about):
    """An asset from the effects, the sound effects or the transition of a clip."""
    c=next((c for c in p['clips'] if c['id']==id),None);need(c,'Select a clip.')
    if what=='transition':need(c.get('transition'),'This clip has no transition.');return describe('transition',own(dict(config=deepcopy(c['transition']))),name,**about)
    if what=='sound' and c['track'][0]!='A':
        from .project import paired
        c=paired(p,c) or c
    items=deepcopy(c.get('audio_fx' if what=='sound' else 'effects',[]));need(items,'This clip has no effects of this kind.')
    for i in items:i.pop('keys',None);i.pop('pkeys',None)
    return describe(what,own(dict(items=items)),name,**about)
def from_object(p,id,object,name,**about):
    """A material from an object of a 3D scene."""
    v=next((v for v in p.get('layers',[]) if v['id']==id and v['kind']=='3D Scene'),None);need(v,'Select a 3D Scene layer.');from .scene_gl import View
    scene=scenes3d.worked_out(v,p);thing=next((t for t in scene.things if t.name==object),None);need(thing and thing.kind in language.SHAPES,'Choose an object with a surface.');world=View(scene,0,scene.aspect);props={}
    for k in language.MATERIAL:
        if k in thing.props and k not in ('texture','normal_map','reveal','shader',*[m for m in language.MATERIAL if m.endswith('_map')]):x=world.get(thing,k);props[k]=scenes3d.hexed(x) if language.MATERIAL[k]['type']=='color' else scenes3d.simple(x,5)
    s=(v.get('shaders') or {}).get(thing.props.get('shader'));need(props or s,'This object has no material values of its own.');return describe('material',dict(props=props,shader=deepcopy(s) if s else None),name,**about)
def from_text(text,name,category='Particles',kind='3D Scene',**about):return describe('part',dict(text=text,kind=kind),name,category=category,**about)
def keep(a,replace=None):
    """Store an asset. Returns (asset, None) or (the same one that was there already, 'duplicate')."""
    with lock:
        same=get(a['id'],quiet=True)
        if same and not replace:return same,'duplicate'
        need(len(mine())<LIMIT['assets'],'The library is full.');tried(a);old=get(replace,quiet=True) if replace else None
        if old and not old.get('builtin'):a=dict(a,version=old.get('version',1)+1)
        else:
            names={v['name'] for v in everything()};n=2;base=a['name']
            while a['name'] in names:a=dict(a,name=f'{base[:74]} {n}');n+=1
        write(part('items')/(a['id']+'.json'),json.dumps(a,ensure_ascii=False,indent=1))
        if old and not old.get('builtin') and old['id']!=a['id']:
            (part('items')/(old['id']+'.json')).unlink(missing_ok=True);s=state()
            if old['id'] in s['favorites']:s['favorites']=[a['id'] if k==old['id'] else k for k in s['favorites']];save_state(s)
        reread();return a,None
def rename(id,**new):
    """Change name, about, category, tags, author or license."""
    with lock:
        a=get(id);need(not a.get('builtin'),'Built-in assets cannot be changed. Save a copy of your own.');need(set(new)<={*TEXTS,'tags'},'Only the description can be changed.');a=check(dict(a,**new));write(part('items')/(a['id']+'.json'),json.dumps(a,ensure_ascii=False,indent=1));reread();return a
def remove(id):
    """Take an asset out of the library. Its pictures and models stay, because projects may use them."""
    with lock:
        a=get(id);need(not a.get('builtin'),'Built-in assets stay.');(part('items')/(a['id']+'.json')).unlink(missing_ok=True);(part('thumbs')/(a['id']+'.png')).unlink(missing_ok=True);s=state();s['favorites']=[k for k in s['favorites'] if k!=a['id']];save_state(s);reread()

# The list ---------------------------------------------------------------------------------
_mine=None;_built=None
def reread():
    global _mine
    _mine=None
    for fn in list(listeners):fn()
def mine():
    global _mine
    with lock:
        if _mine is None:
            out=[]
            for f in sorted(part('items').glob('*.json'),key=lambda f:-f.stat().st_mtime)[:LIMIT['assets']]:
                try:
                    need(f.stat().st_size<=LIMIT['manifest'],'too large');a=check(json.loads(f.read_text('utf8')));need(a.get('id')==f.stem==key_of(a),'changed outside of HoshiFrame');a.pop('builtin',None);out.append(a)
                except (OSError,ValueError) as exc:LOG.warning('Asset %s was left out: %s',f.name,exc)
            _mine=out
        return _mine
def built():
    global _built
    if _built is None:
        from .library_items import make
        _built=[]
        for a in make():a['builtin']=True;_built.append(a)
    return _built
def everything():return [*mine(),*built()]
def get(name,quiet=False):
    """By ID, or by its exact name."""
    rows=everything();a=next((a for a in rows if a['id']==name),None) or next((a for a in rows if a['name'].casefold()==str(name).casefold()),None)
    if a or quiet:return a
    import difflib
    close=difflib.get_close_matches(str(name),[a['name'] for a in rows],3);raise ValueError(f'There is no asset “{str(name)[:80]}” in the library.'+(' Similar: '+', '.join(close)+'.' if close else ''))
def state():
    try:s=json.loads((folder()/'state.json').read_text('utf8'));return dict(favorites=[k for k in s.get('favorites',[]) if isinstance(k,str)][:2000],recent=[k for k in s.get('recent',[]) if isinstance(k,str)][:30])
    except (OSError,ValueError,AttributeError,TypeError):return dict(favorites=[],recent=[])
def save_state(s):folder().mkdir(parents=True,exist_ok=True);write(folder()/'state.json',json.dumps(s))
def star(id,on=None):
    with lock:
        a=get(id);s=state();now=a['id'] in s['favorites'];on=not now if on is None else on;s['favorites']=[k for k in s['favorites'] if k!=a['id']]+([a['id']] if on else []);save_state(s);return on
def used(id):
    with lock:s=state();s['recent']=[id,*[k for k in s['recent'] if k!=id]][:30];save_state(s)
def search(text='',category=None,which='all'):
    """Assets whose name, description, tags or category hold every word. which: all, favorites, mine, recent."""
    s=state();rows=mine() if which=='mine' else everything()
    if which=='favorites':rows=[a for a in rows if a['id'] in s['favorites']]
    if which=='recent':book={a['id']:a for a in rows};rows=[book[k] for k in s['recent'] if k in book]
    words=str(text or '').casefold().split();full=lambda a:' '.join((a['name'],a.get('about',''),a.get('category',''),*a.get('tags',[]))).casefold()
    return [a for a in rows if (not category or a.get('category')==category) and all(w in full(a) for w in words)]
def brief(a,more=False):
    out=dict(id=a['id'],name=a['name'],category=a.get('category'),about=a.get('about',''),type=a['type'],tags=a.get('tags',[]))
    if a['id'] in state()['favorites']:out['favorite']=True
    if not a.get('builtin'):out['mine']=True
    if more:out.update(version=a.get('version',1),values=options(a),author=a.get('author',''),license=a.get('license',''),fonts=a.get('needs',{}).get('fonts',[]),missing_fonts=missing(a),goes_onto=dict(layers='the timeline: at',effects='a video or picture clip: id',sound='a clip with sound: id',transition='the second of two touching clips: id',material='an object of a 3D scene: id and object',part=f"a {a['data'].get('kind','3D Scene')} layer: id")[a['type']])
    return out

# Packages -----------------------------------------------------------------------------------
def export(id,path):
    a=get(id);path=Path(path);path=path if path.suffix.lower()==SUFFIX else path.with_name(path.name+SUFFIX);clean={k:v for k,v in a.items() if k!='builtin'};files=sorted({str(h[k])[6:] for h,k in places(clean['data'])});thumb=picture(a)
    part_=path.with_name(path.name+'.part')
    try:
        with zipfile.ZipFile(part_,'w',zipfile.ZIP_DEFLATED) as z:
            def put(name,data):i=zipfile.ZipInfo(name,(2027,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,data)
            put('manifest.json',json.dumps(clean,ensure_ascii=False,indent=1))
            if thumb:b=io.BytesIO();thumb.convert('RGB').save(b,'PNG');put('thumb.png',b.getvalue())
            for f in files:put('files/'+f,(part('files')/f).read_bytes())
        os.replace(part_,path)
    finally:part_.unlink(missing_ok=True)
    return path
def opened(path):
    """Read a package without trusting it. Nothing is unpacked to a path that the package chose."""
    path=Path(path);need(path.is_file(),'The file was not found.');need(path.stat().st_size<=LIMIT['package'],'This package is too large.')
    try:
        with zipfile.ZipFile(path) as z:
            rows=z.infolist();need(1<=len(rows)<=LIMIT['entries'],'This package has too many files.');names=[i.filename for i in rows];need(len(set(names))==len(names),'This package has the same file twice.');need(sum(i.file_size for i in rows)<=LIMIT['total'],'The contents of this package are too large.')
            for i in rows:
                need(i.filename in ('manifest.json','thumb.png') or re.fullmatch(r'files/[0-9a-f]{32}\.[a-z]{3,4}',i.filename),f'This package has a file that does not belong there: {i.filename[:60]}');need(not i.flag_bits&1,'This package is encrypted.');need((i.external_attr>>16)&0o170000 in (0,0o100000),'This package has a link instead of a file.');need(i.file_size<=1<<20 or i.file_size<=i.compress_size*400,'This package is packed in a suspicious way.')
            need('manifest.json' in names,'This package has no description.')
            def take(name,most):
                with z.open(name) as f:data=f.read(most+1)
                need(len(data)<=most,'A file in this package is too large.');return data
            a=check(json.loads(take('manifest.json',LIMIT['manifest'])));files={n[6:]:take(n,LIMIT['file']) for n in names if n.startswith('files/')}
    except (zipfile.BadZipFile,zipfile.LargeZipFile,NotImplementedError,EOFError,OSError,UnicodeDecodeError,RecursionError,json.JSONDecodeError) as exc:raise ValueError('This package is damaged or not a HoshiFrame asset.') from None
    except Exception as exc:
        if type(exc) is ValueError:raise
        raise ValueError('This package is damaged.') from None
    a.pop('builtin',None)
    for h,k in places(a['data']):
        n=str(h[k])[6:];need(str(h[k]).startswith('asset:') and n in files,f'A file is missing in this package: {n[:60]}')
    for n,raw in files.items():need(digest(raw)[:32]==n[:32],'A file in this package was changed or is damaged.');looked(n,raw)
    a['needs']=dict(a.get('needs',{}),fonts=font_names(a['data']));return a,files
def load(path):
    """Import a package. Returns (asset, 'duplicate' or None, missing fonts)."""
    a,files=opened(path)
    for n,raw in files.items():stored(n,raw)
    a=dict(a,id=key_of(a));a,how=keep(a);return a,how,missing(a)

# Pictures -------------------------------------------------------------------------------------
def sample(n,size):
    from .shader_library import sample as scene
    return scene(n,*size).convert('RGB')
def frame(a,t,width=320,render=None):
    """One picture of the asset at a second, or None for sounds."""
    w,h=width,round(width*9/16);kind=a['type']
    if kind=='sound':return None
    if kind=='effects':
        from .effects import apply as run
        im=sample(0,(w,h));out=run(im,dict(effects=real(changed(a,None))['items'],start=0,length=150),round(t*30),w);base=Image.new('RGB',(w,h),'#151620');out=out.resize((w,h)) if out.size!=(w,h) else out;base.paste(out,(0,0),out if out.mode=='RGBA' else None);return base
    if kind=='transition':
        from .transitions import combine
        c=dict(real(changed(a,None))['config']);n=max(2,c.get('frames',12));return combine(sample(0,(w,h)),sample(1,(w,h)),min(1,max(0,(t%2)/1.6-.1)),c).convert('RGB')
    p,where=stage(a);p,_=apply(p,a,**where);made=render is None
    if made:
        from .media import Render
        render=Render();render.gpu=False;render.eager=True
    try:return render.picture(p,round(t*30),w).convert('RGB')
    finally:
        if made:render.close()
def seconds(a):
    """How long a preview of the asset runs."""
    return min(6.,max(1.,max((v['at']+v['length'] for v in a['data']['layers']),default=60)/a['data'].get('fps',30))) if a['type']=='layers' else 2. if a['type']=='transition' else 4.
def picture(a,make=True):
    """The small picture of an asset, kept on disk."""
    f=part('thumbs')/(a['id']+'.png')
    try:
        if f.is_file():
            with Image.open(f) as im:im.load();return im
    except OSError:pass
    if not make or a['type']=='sound':return None
    im=frame(a,dict(transition=.9).get(a['type'],min(2.4,seconds(a)*.6)));b=io.BytesIO();im.save(b,'PNG');write(f,b.getvalue());return im
