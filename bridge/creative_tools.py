"""Shaders and the Creative Asset Library for agents. Everything ends in an ordinary checked edit of the project."""
import base64,io
from pathlib import Path
from engine import batch,library,shaders
from engine.scene_language import SceneError
from engine.timing import rate
from engine.project import end
from .desk import tool,LATER,reach,local_media,apply
from .scene_tools import study,changed

GUIDE=dict(about='A shader is one GLSL function, vec4 shade(vec2 uv). uv is (0, 0) at the top left and (1, 1) at the bottom right. It returns color and opacity from 0 to 1, not premultiplied. Every text is checked, then runs once in a process of its own before the editor draws it.',
    kinds=dict(effect='reads the picture with source(uv). For a clip or an Adjustment layer.',generator='does not read a picture. Makes a Shader layer.',transition='reads start(uv) and target(uv), progress runs from 0 to 1.',material='vec4 surface(vec3 p, vec3 n, vec2 uv) instead of shade: colors an object of a 3D scene. May set metallic, roughness, height (relief) and emission (vec3).'),
    parameters='uniform float amount = 0.5; // 0 .. 1, Label      uniform vec3 tone = vec3(1.0, 0.4, 0.2); // Label (a color)      uniform bool on = true; // Label      uniform int count = 5; // 1 .. 12, Label. Not in materials: uniform sampler2D logo; // Label, read with picture(logo, uv)',
    given=dict(time='seconds',frame='',duration='seconds',progress='0 to 1',resolution='pixels',aspect='',pixel='size of one pixel in uv',level='0 to 1, sound. Also bass, mid, treble and beat'),
    helpers='random(vec2) noise(vec2) fbm(vec2) cells(vec2) luma(vec3) hsv(h,s,v) palette(t,a,b,c,d) rotate(vec2,degrees) box(p,half,radius) inside(uv) over(top,below)',
    rules='Loops need the form for (int i = 0; i < 20; i++) with a fixed end. No while, discard, #include, extensions or buffers. A Full HD picture may take at most 400 ms.',
    limits=shaders.LIMIT,use='check source first. Then apply with one of: id of a clip (effect or transition), id of an Adjustment layer, id of a Shader layer (replaces its text), at and length (new Shader layer), id of a 3D Scene with name and object (material). Later apply again with index from action=list to change that place; values of parameters that still exist are kept.')
def tested(source):
    """The result of check and trial in one description."""
    try:s=shaders.read(source)
    except SceneError as exc:return dict(ok=False,error=dict(line=exc.line,message=exc.text))
    got=shaders.trial(source)
    if not got['ok']:return dict(ok=False,kind=s.kind,error=dict(line=got.get('line'),message=got['error']))
    return dict(ok=True,kind=s.kind,name=s.name,about=s.about,parameters={k:{a:b for a,b in p.items() if a in ('label','default','min','max','color','switch')} for k,p in s.params.items()},pictures=s.images,ms_full_hd=got['ms'],tried_on=got.get('gpu',''),**({'warning':'This is slow. Playback will drop pictures.'} if got['ms']>shaders.SLOW else {}))
def brief(q):return {k:v for k,v in q.items() if k in ('where','id','index','label','at','length')}
def spots(p):
    return [brief(q)|dict(kind=shaders.read(q['item']['code']).kind) for q in shaders.places(p)]+[dict(where='material',id=v['id'],name=k,at=v['at'],length=v['length'],kind='material') for v in p.get('layers',[]) for k in v.get('shaders',{})]
def place_of(p,c):
    key=str(c.get('id') or '');n=c.req.get('index');rows=[q for q in shaders.places(p) if q['id']==key and (n is None or q['index']==n)]
    return rows[0] if rows and (n is not None or len(rows)==1) else None
def animated(keys,at,base,length):
    """Keys from frames of the sequence to frames of the item."""
    if not isinstance(keys,dict) or not all(isinstance(q,dict) for q in keys.values()):raise ValueError('keys is {"parameter": {"frame of the sequence": value}}.')
    out={}
    for k,q in keys.items():
        for f,v in q.items():
            if not str(f).isdigit() or not at<=int(f)<=at+length:raise ValueError(f'Keys of {k} must be frames from {at} to {at+length}.')
            out.setdefault(k,{})[str(int(f)-at+base)]=v
    return out
def operations(p,c,source,s):
    """Edits that put a checked shader where the agent wants it."""
    key=c.get('id');values=c.get('values') or {};keys=c.get('keys') or {};layer=next((v for v in p.get('layers',[]) if v['id']==key),None);clip=next((v for v in p['clips'] if v['id']==key),None);here=place_of(p,c)
    if key and not layer and not clip:raise ValueError('id is the ID of a clip or a layer.')
    def item(old,at,base,length):
        new=shaders.carry(old,source);new['params']=new.get('params',{})|values
        files=c.get('files') or {}
        if not isinstance(files,dict):raise ValueError('files is {"name": "full path of a picture"}.')
        for f in files.values():local_media(str(f))
        if files:new['files']=new.get('files',{})|files
        if keys:new['pkeys']=new.get('pkeys',{})|animated(keys,at,base,length)
        return new
    if s.kind=='material':
        if not layer or layer['kind']!='3D Scene':raise ValueError('A material needs id of a 3D Scene layer.')
        name=str(c.get('name') or s.name)[:60];ops=[dict(action='layer',mode='scene',id=key,do='shader',object=name,value=source,properties=values)]
        for o in ([c.req['object']] if isinstance(c.get('object'),str) else c.get('object') or []):ops.append(dict(action='layer',mode='scene',id=key,do='set',object=o,properties=dict(shader=name)))
        return ops
    if s.kind=='generator':
        if layer:
            if layer['kind']!='Shader':raise ValueError('A generator needs a Shader layer, or at and length for a new one.')
            return [dict(action='layer',mode='set',id=key,properties=dict(shader=item(layer['shader'],layer['at'],0,layer['length'])))]
        if clip:raise ValueError('This shader makes a picture of its own. Use at and length instead of a clip.')
        at=c.get('at',0);length=c.get('length') or max(1,(end(p)-at) if end(p)>at else round(6*rate(p)));return [dict(action='layer',mode='add',kind='Shader',at=at,length=length,properties=dict(name=s.name,width=1000,height=1000,shader=item({},at,0,length)),**{'as':'shader'})]
    if s.kind=='transition':
        if not clip:raise ValueError('A transition needs id of the second of two touching clips.')
        old=clip.get('transition') or {};frames=c.get('frames') or old.get('frames') or max(2,round(rate(p)*.6));base=old if 'code' in old else dict(name='Shader transition',align='center');return [dict(action='transition',id=key,config=item(base,clip['at'],0,frames)|dict(frames=frames))]
    field='effects' if clip else 'stack'
    if not clip and (not layer or layer['kind']!='Adjustment'):raise ValueError('An effect needs id of a clip or of an Adjustment layer.')
    if clip and clip['track'][0]!='V':raise ValueError('An effect needs a video or picture clip.')
    owner=clip or layer;rows=list(owner.get(field,[]));old=here['item'] if here and here['where'] in ('effect','adjustment') and c.req.get('index') is not None else dict(name=shaders.NAME,amount=c.get('amount',100),enabled=True);new=item(old,owner['at'],clip['start'] if clip else 0,owner['length'])
    if c.req.get('index') is not None:
        if not here:raise ValueError('There is no shader at this index. Use action list.')
        rows[here['index']]=new
    else:rows.append(new)
    return [dict(action='effects',id=key,items=rows) if clip else dict(action='layer',mode='set',id=key,properties=dict(stack=rows))]
@tool('shaders')
def shaders_(c):
    from engine.shader_library import EXAMPLES
    act=c.get('action','guide');p=c.e.p
    if act=='guide':
        name=c.get('name')
        if name:
            from engine.library_items import LAVA,PEARL,CIRCUIT
            all_={**EXAMPLES,'Lava':LAVA,'Pearl':PEARL,'Circuit':CIRCUIT};text=all_.get(str(name))
            if not text:raise ValueError('Examples: '+', '.join(all_))
            return dict(name=name,source=text)
        return GUIDE|dict(examples=[*EXAMPLES,'Lava','Pearl','Circuit'],example='action=guide with name shows the text of an example')
    if act=='list':return dict(shaders=spots(p))
    if act=='read':
        q=place_of(p,c)
        if q:return brief(q)|dict(source=q['item']['code'],values=q['item'].get('params',{}),keys={k:{str(int(f)-q['base']+q['at']):v for f,v in x.items()} for k,x in q['item'].get('pkeys',{}).items()})
        v=next((v for v in p.get('layers',[]) if v['id']==c.get('id')),{});s=v.get('shaders',{}).get(c.get('name'))
        if s:return dict(id=v['id'],name=c.get('name'),source=s['code'],values=s.get('params',{}))
        raise ValueError('Use id, and index or name, as action list shows them.')
    source=c.get('source')
    if act=='check':
        if not isinstance(source,str):raise ValueError('check needs source.')
        study(c,lambda:tested(source));return LATER
    if act=='apply':
        c.writes();c.live.current(c.client,c.req)
        if not isinstance(source,str):
            q=place_of(p,c)
            if not q:raise ValueError('apply needs source. Without it, id and index must name a shader that is already there.')
            source=q['item']['code']
        def work():
            got=tested(source)
            if not got['ok']:e=got['error'];raise ValueError((f"Line {e['line']}: " if e.get('line') else '')+e['message']+' Nothing was changed.')
            ops=operations(p,c,source,shaders.read(source));q,info=batch.run(p,ops);return q,info|dict(shader={k:got[k] for k in ('kind','name','ms_full_hd','warning') if k in got})
        def use(r):
            if c.e.p is not p:raise ValueError('The timeline changed meanwhile. Read it again.')
            apply(c,r[0],r[1]|dict(shaders=[q for q in spots(r[0]) if q['id'] in {c.get('id'),*(x['id'] for x in r[1].get('created',[]))}]),'Use a shader')
        study(c,work,use);return LATER
    raise ValueError('action is guide, check, apply, list or read.')

# The library --------------------------------------------------------------------------------
@tool('assets')
def assets(c):
    act=c.get('action','search');p=c.e.p
    if act=='search':
        which=c.get('which','all')
        if which not in ('all','favorites','mine','recent'):raise ValueError('which is all, favorites, mine or recent.')
        category=c.get('category')
        if category and category not in library.CATEGORIES:raise ValueError('Categories: '+', '.join(library.CATEGORIES))
        rows=library.search(c.get('text',''),category,which);n=max(0,int(c.get('offset',0)));return dict(total=len(rows),assets=[{k:v for k,v in library.brief(a).items() if k in ('id','name','category','about','favorite','mine')} for a in rows[n:n+30]],**({'next':n+30} if len(rows)>n+30 else {}),categories=list(library.CATEGORIES))
    if act=='inspect':
        a=library.get(c.req['name']);out=library.brief(a,True)
        if a['type']=='part':out['source']=a['data']['text']
        return out|dict(use='batch_operations {"action":"asset","name":…} or action=use here')
    if act=='look':
        a=library.get(c.req['name'])
        if a['type']=='sound':raise ValueError('This asset is a sound preset. There is no picture.')
        width=max(160,min(960,int(c.get('width',480))));at=c.get('time')
        def work():
            im=library.picture(a) if at is None and width<=320 else library.frame(a,float(library.seconds(a)*.6 if at is None else at),width);b=io.BytesIO();im.convert('RGB').save(b,'JPEG',quality=85);return dict(data=base64.b64encode(b.getvalue()).decode(),name=a['name'])
        study(c,work);return LATER
    if act=='use':
        c.writes();op={k:c.req[k] for k in ('name','at','length','id','object','values') if c.req.get(k) is not None};a=library.get(op.get('name'))
        if a['type']=='layers':op.setdefault('at',c.e.f)
        library.used(a['id']);return changed(c,[dict(action='asset',**op)],f"Use the asset {a['name']}")
    if act=='save':
        c.writes();what=c.get('what','layer');key=c.get('id');name=str(c.get('name') or '').strip()
        if not name:raise ValueError('save needs name.')
        more={k:c.req[k] for k in ('category','about','tags') if c.req.get(k) is not None};old=library.get(c.req['replace'])['id'] if c.get('replace') else None
        if not isinstance(more.get('tags',[]),list):raise ValueError('tags is a list of words.')
        def work():
            if what=='layer':a=library.from_layers(p,key if isinstance(key,list) else [key],name,**more)
            elif what in ('effects','sound','transition'):a=library.from_clip(p,key,what,name,**more)
            elif what=='material':a=library.from_object(p,key,c.get('object'),name,**more)
            elif what=='text':a=library.from_text(str(c.get('source') or ''),name,**({'category':'Particles'}|more))
            else:raise ValueError('what is layer, effects, sound, transition, material or text.')
            a,how=library.keep(a,old);return library.brief(a,True)|({'already_there':True} if how else {})
        c.live.confirm(c,'Save an asset',f'{c.who} wants to save “{name}” in your asset library.',lambda:study(c,work));return LATER
    if act=='favorite':c.writes();return dict(name=c.req['name'],favorite=library.star(c.req['name'],c.get('on',True)))
    if act=='export':
        c.writes();a=library.get(c.req['name']);folder=Path(c.get('folder') or c.e.path.parent);import re
        path=folder/(re.sub(r'[<>:"/\\|?*]','',a['name']).strip('. ')+library.SUFFIX)
        if path.exists():raise ValueError(f'{path.name} is already there. Nothing was replaced.')
        reach(c,[str(folder)],False,lambda:study(c,lambda:dict(path=str(library.export(a['id'],path)))),'Export an asset',f"{c.who} wants to write {path.name} to {folder}.");return LATER
    if act=='import':
        c.writes();path=str(c.get('path') or '')
        if Path(path).suffix.lower()!=library.SUFFIX:raise ValueError('path is a .hoshiasset file.')
        def work():a,how,lost=library.load(path);return library.brief(a,True)|({'already_there':True} if how else {})|({'missing_fonts':lost} if lost else {})
        reach(c,[path],True,lambda:study(c,work),'Import an asset',f'{c.who} wants to import {Path(path).name} into your asset library.');return LATER
    raise ValueError('action is search, inspect, look, use, save, favorite, export or import.')
