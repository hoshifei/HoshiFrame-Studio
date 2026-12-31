"""3D Scene layers: checking, editing by readable lines of text, revisions, files, sound and code animation.

The source text is the only truth. An edit in the viewport, in the properties or by an agent becomes a line such as
set("star", position=(0, 1, 0)) at its end, so undo, revisions and coding videos show the same thing."""
import ast,difflib,json,re,time
from functools import lru_cache
import numpy as np
from . import scene_language as language,gpu
from .scene_language import SceneError,Expr,Thing,SCHEMA,SHAPES,SETTINGS

START='''# A glowing gem and its light. Change a value and press Run.
background("#0b0d1f", "#241a4a")
environment(sky="#8fa2ff", horizon="#ff9ad5", ground="#0a0a18")

gem = crystal(0.8, 2.2, color="#8f7bff", roughness=0.08, metallic=0.35, name="gem")
gem.rotation = (0, t * 40, 0)
gem.position = (0, wave(0.25, 0, 0.18), 0)

ring_ = torus(1.5, 0.02, material=gold, name="ring", rotation=(75, 0, t * 20))
particles((0, 0, 0), rate=30, box=(4, 3, 4), speed=0.15, gravity=0, life=4, size=0.02, color="#cbb8ff", glow=2, name="dust")

sun((-0.5, -1, -0.7), "#ffffff", 3)
point((2, 1, 2), "#ff7ac8", 8)
camera((0, 0.8, 5), "gem", fov=40)
'''.replace('camera((0, 0.8, 5), "gem", fov=40)','camera((0, 0.8, 5), (0, 0, 0), fov=40)')
KINDS=('3D Scene','2D Graphic')   # Layers that hold a text of the scene language.
REVISIONS=80;STORE=400_000;MARK='# Changes'
FILES=dict(model=('.glb','.gltf','.obj'),picture=('.png','.jpg','.jpeg','.webp','.bmp'),drawing=('.svg',))
def need(ok,text):
    if not ok:raise ValueError('Scene text: '+text)
def validate_sound(b):
    need(b is None or isinstance(b,dict) and set(b)=={'rate','bands'} and type(b['rate']) in (int,float) and 1<=b['rate']<=120 and isinstance(b['bands'],dict) and set(b['bands'])<={'level','bass','mid','high','beat'} and all(isinstance(x,list) and len(x)<=40000 and all(type(n)==int and 0<=n<=255 for n in x) for x in b['bands'].values()),'invalid sound')
def dialect(v):
    from .flat import FLAT
    return FLAT if v.get('kind')=='2D Graphic' else language.SPACE
def validate(v):
    """Only the form is checked here. Opening a project never works a scene out."""
    s=v.get('scene');need(isinstance(s,str) and 1<=len(s)<=language.SOURCE,f'use 1 to {language.SOURCE} characters');a=v.get('assets',{})
    need(isinstance(a,dict) and len(a)<=32 and all(isinstance(k,str) and re.fullmatch(r'[\w .-]{1,60}',k) and isinstance(f,dict) and set(f)=={'path','kind'} and f['kind'] in FILES and isinstance(f['path'],str) and 3<len(f['path'])<=1000 and f['path'].lower().endswith(FILES[f['kind']]) and not f['path'].startswith(('\\\\','//')) for k,f in a.items()),'invalid files')
    r=v.get('revisions',[]);need(isinstance(r,list) and len(r)<=REVISIONS,'invalid revisions')
    for x in r:need(isinstance(x,dict) and set(x)<={'n','time','source','note','by','changes','marker'} and type(x.get('n'))==int and type(x.get('time')) in (int,float) and isinstance(x.get('source'),str) and len(x['source'])<=language.SOURCE and all(isinstance(x.get(k,''),str) and len(x.get(k,''))<=200 for k in ('note','by')) and isinstance(x.get('changes',[]),list) and len(x.get('changes',[]))<=12 and all(isinstance(c,str) and len(c)<=120 for c in x.get('changes',[])) and (x.get('marker') is None or type(x['marker']) in (int,float) and 0<=x['marker']<=36000),'invalid revision')
    g=v.get('stages');need(g is None or isinstance(g,list) and 1<=len(g)<=REVISIONS and all(isinstance(x,list) and len(x)==2 and type(x[0]) in (int,float) and 0<=x[0]<=36000 and type(x[1])==int for x in g) and all(a[0]<b[0] for a,b in zip(g,g[1:])) and {x[1] for x in g}<={x['n'] for x in r},'invalid stages')
    validate_sound(v.get('sound'));validate_shaders(v)
def validate_shaders(v):
    from . import shaders;m=v.get('shaders')
    if m is None:return
    need(v['kind']=='3D Scene' and isinstance(m,dict) and len(m)<=12 and all(isinstance(k,str) and re.fullmatch(r'[\w .-]{1,60}',k) and isinstance(d,dict) and {'code'}<=set(d)<={'code','params'} and isinstance(d['code'],str) and len(d['code'])<=shaders.LIMIT['source'] and isinstance(d.get('params',{}),dict) and len(d.get('params',{}))<=48 and all(isinstance(q,str) and (type(x) in (int,float) and abs(x)<1e7 or isinstance(x,str) and re.fullmatch('#[0-9A-Fa-f]{6}',x)) for q,x in d.get('params',{}).items()) for k,d in m.items()),'invalid material shaders')

# Checking --------------------------------------------------------------------
def shape_of(v,p):return round(v['width']*p['w']/max(1e-6,v['height']*p['h']),3)
def worked_out(v,p,cancel=None):
    """The scene of a layer with all shapes built. Raises SceneError."""
    from . import scene_gl,flat_draw;from .timing import rate
    if v.get('kind')=='2D Graphic':return flat_draw.of_layer(v,rate(p),shape_of(v,p),cancel)
    return scene_gl.of_layer(v,rate(p),shape_of(v,p),cancel)
def check(source,v,p,cancel=None):
    """Whether a text would work. Without a running application, letters are not built."""
    try:return worked_out(dict(v,scene=source),p,cancel)
    except SceneError as exc:
        if 'running application' in exc.text:return None
        raise
def problem(exc):return dict(line=exc.line,message=exc.text) if isinstance(exc,SceneError) else dict(line=None,message=str(exc)[:300])
def simple(v,digits=3):
    if type(v) is Expr:return 'changes over time'
    if type(v) is Thing:return v.name
    if type(v)==float:return round(v,digits)
    if type(v) is tuple:return [simple(x,digits) for x in v]
    return v if type(v) in (int,str,bool,type(None)) else None
def hexed(c):return '#%02x%02x%02x'%tuple(round(max(0,min(1,float(x)))*255) for x in c)
def listing(scene,t=0.,which=None,limit=200):
    """Objects with their values at one time, for the editor and for agents."""
    from .scene_gl import View
    SCHEMA=scene.d.SCHEMA;flat=scene.d is not language.SPACE
    if flat:from .flat_draw import View
    view=View(scene,t,scene.aspect);out=[]
    for v in [*scene.things,*scene.settings.values()]:
        if which and v.name not in which:continue
        row=dict(name=v.name,kind=v.kind,line=v.line)
        if v.parent is not None:row['parent']=v.parent.name
        if which:
            vals={};moving=[]
            for k,x in v.props.items():
                if k not in SCHEMA[v.kind]:continue
                if language.moves(x):moving.append(k)
                now=view.get(v,k);kind=SCHEMA[v.kind][k]['type'];vals[k]=f'{len(x)} points' if kind=='points' else hexed(now) if kind=='color' and now is not None else simple(now)
            row.update(properties=vals,animated=moving,visible=view.on(v))
            if 'copies' in v.props:row['copies']=len(v.props['copies'][0])
        out.append(row)
        if len(out)>=limit:break
    return out
def signature(x):
    if type(x) is Expr:return (x.name,*map(signature,x.args),*(str(c.cell_contents)[:200] for c in (x.fn.__closure__ or ()) if not callable(c.cell_contents)))
    if type(x) is Thing:return x.name
    if isinstance(x,(tuple,list)):return tuple(map(signature,x))
    if isinstance(x,np.ndarray):return (x.shape,float(x.sum()))
    return x
def differences(a,b):
    """What changed between two worked out scenes, in words."""
    out=[];x={v.name:v for v in [*a.things,*a.settings.values()]} if a else {};y={v.name:v for v in [*b.things,*b.settings.values()]}
    out+=[f'added {n}' for n in y if n not in x]+[f'removed {n}' for n in x if n not in y]
    for n,v in y.items():
        if n in x:
            u=x[n];ks=[k for k in {*u.props,*v.props} if signature(u.props.get(k))!=signature(v.props.get(k))]
            if u.kind!=v.kind:out.append(f'{n} is now a {v.kind}')
            elif ks:out.append(f'{n}: '+', '.join(sorted(ks)[:4]))
    if len(out)>12:out=out[:11]+[f'and {len(out)-11} more']
    return [s[:120] for s in out]

# Editing ---------------------------------------------------------------------
def written(v):
    """A value as text of the scene language."""
    if isinstance(v,np.generic):v=v.item()
    if type(v)==bool or v is None:return str(v)
    if type(v) in (int,float):s=f'{v:.4f}'.rstrip('0').rstrip('.');return '0' if s in ('-0','') else s
    if type(v)==str:return json.dumps(v,ensure_ascii=False)
    if type(v) in (list,tuple):return '('+', '.join(map(written,v))+(',)' if len(v)==1 else ')')
    raise ValueError('Use numbers, texts, colors or groups of numbers.')
class Code:
    """Marks a formula given as text, for example "sin(t) * 2". It is checked like every other text of a scene."""
    def __init__(self,text):
        if not isinstance(text,str) or len(text)>2000 or '\n' in text or '#' in re.sub(r'"[^"]*"|\'[^\']*\'','',text):raise ValueError('A formula is one line of text.')
        self.text=text
def entries(source):
    """The set and key lines at the end of a source: {(function, object, property or None): (first line, last line, {name: text})}."""
    out={}
    for n in language.parsed(source).body:
        if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id in ('set','key') and n.value.args and isinstance(n.value.args[0],ast.Constant) and isinstance(n.value.args[0].value,str):
            c=n.value;name=c.args[0].value
            if c.func.id=='set' and len(c.args)==1 and all(k.arg for k in c.keywords):out[('set',name,None)]=(n.lineno,n.end_lineno,{k.arg:ast.get_source_segment(source,k.value) for k in c.keywords})
            elif c.func.id=='key' and len(c.args)>=3 and isinstance(c.args[1],ast.Constant):out[('key',name,c.args[1].value)]=(n.lineno,n.end_lineno,c)
    return out
def replace(source,at,text):
    rows=source.rstrip('\n').split('\n')
    if at:rows[at[0]-1:at[1]]=[text] if text else []
    elif text:
        if MARK not in source:rows+=['',MARK]
        rows.append(text)
    while rows and (not rows[-1].strip() or rows[-1].strip()==MARK):rows.pop()
    return '\n'.join(rows)+'\n'
def put(source,name,properties):
    """Change properties of one object. Existing set lines are updated, and keyframes of the same property go away."""
    if not isinstance(properties,dict) or not properties:raise ValueError('Give the properties to change.')
    for prop in properties:
        found=entries(source).get(('key',name,prop))
        if found:source=replace(source,found,'')
    found=entries(source).get(('set',name,None));values=dict(found[2]) if found else {}
    for k,v in properties.items():
        if not re.fullmatch('[a-z_0-9]{1,30}',str(k)):raise ValueError('Unknown property.')
        values[k]=v.text if isinstance(v,Code) else written(v)
    return replace(source,found,f'set({written(name)}, '+', '.join(f'{k}={v}' for k,v in values.items())+')')
def frames_of(source,name,prop):
    """Keyframes that a key line holds, as [[time, value], ...], and its ease."""
    found=entries(source).get(('key',name,prop))
    if not found:return None
    try:
        c=found[2];rows=[[float(a),list(b) if isinstance(b,tuple) else b] for a,b in ast.literal_eval(c.args[2])];ease=ast.literal_eval(c.args[3]) if len(c.args)>3 else next((ast.literal_eval(k.value) for k in c.keywords if k.arg=='ease'),'smooth');return rows,ease
    except (ValueError,TypeError,SyntaxError):return None
def put_keys(source,name,prop,frames,ease='smooth'):
    """Write all keyframes of a property. No frames removes them."""
    if not re.fullmatch('[a-z_0-9]{1,30}',str(prop)):raise ValueError('Unknown property.')
    if ease not in language.EASES:raise ValueError('Eases: '+', '.join(language.EASES))
    found=entries(source).get(('key',name,prop))
    if not frames:return replace(source,found,'') if found else source
    if not isinstance(frames,(list,tuple)) or len(frames)>500 or any(not isinstance(f,(list,tuple)) or len(f)!=2 or type(f[0]) not in (int,float) for f in frames):raise ValueError('Keyframes are [[seconds, value], ...].')
    rows=sorted({round(float(a),4):b for a,b in frames}.items());return replace(source,found,f'key({written(name)}, {written(prop)}, ['+', '.join(f'({written(a)}, {written(b)})' for a,b in rows)+(f'], {written(ease)})'))
def add_key(source,name,prop,t,value,ease='smooth'):
    old=frames_of(source,name,prop);rows=[r for r in (old[0] if old else []) if abs(r[0]-t)>1e-3]+[[round(t,4),value]];return put_keys(source,name,prop,rows,old[1] if old else ease)
def drop(source,name):
    for k in ('set','key'):
        for key,at in sorted(((a,b) for a,b in entries(source).items() if a[0]==k and a[1]==name),key=lambda v:-v[1][0]):source=replace(source,at,'')
    return replace(source,None,f'remove({written(name)})')
def modify(p,v,op):
    """One edit of a scene. The text is worked out before it is accepted, so a layer never holds a broken scene."""
    do=op.get('do');source=v['scene'];old=source;note=str(op.get('note') or '')[:200];label={}
    if do=='source':source=op.get('source')
    elif do=='append':source=source.rstrip('\n')+'\n'+str(op.get('source') or '')
    elif do=='patch':
        a,b=op.get('text'),op.get('replace')
        if not isinstance(a,str) or not a or not isinstance(b,str):raise ValueError('patch needs text and replace.')
        if source.count(a)!=1:raise ValueError(f'That text is in the scene {source.count(a)} times. Give a part that is there exactly once.')
        source=source.replace(a,b)
    elif do=='set':source=put(source,str(op.get('object')),{k:Code(x[1:]) if isinstance(x,str) and x.startswith('=') else x for k,x in (op.get('properties') or {}).items()})
    elif do=='key':source=put_keys(source,str(op.get('object')),op.get('property'),op.get('frames'),op.get('ease') or 'smooth')
    elif do=='delete':source=drop(source,str(op.get('object')))
    elif do=='restore':
        r=revision(v,op.get('revision'));source=r['source'];note=note or f'Back to revision {r["n"]}'
    elif do=='label':
        r=revision(v,op.get('revision'));new=dict(r)
        if op.get('note') is not None:new['note']=note
        if 'value' in op:
            if op['value'] is None:new.pop('marker',None)
            else:new['marker']=op['value']
        v['revisions']=[new if x['n']==r['n'] else x for x in v['revisions']];return
    elif do=='stages':
        v.pop('stages',None)
        if op.get('frames'):v['stages']=[[round(float(a),3),int(b)] for a,b in op['frames']]
        return
    elif do=='sound':
        v.pop('sound',None)
        if op.get('value'):v['sound']=op['value']
        return
    elif do=='asset':
        asset(v,str(op.get('object') or ''),op.get('value'));validate(v);check(source,v,p);return
    elif do=='shader':
        shader(v,str(op.get('object') or ''),op.get('value'),op.get('properties'));validate(v);check(source,v,p);return
    else:raise ValueError('do is source, append, patch, set, key, delete, restore, label, stages, sound, asset or shader.')
    if not isinstance(source,str):raise ValueError('Give the source text.')
    source=source.replace('\r\n','\n').replace('\t','    ')
    if source==old:return
    new=check(source,v,p);v['scene']=source;remember(p,v,old,new,note,str(op.get('by') or 'you'))
def remember(p,v,old,scene,note,by):
    rows=list(v.get('revisions',[]))
    if not rows:rows=[dict(n=1,time=int(time.time()),source=old,note='Start',by=by)]
    try:before=worked_out(dict(v,scene=old),p)
    except (ValueError,RuntimeError):before=None
    rows.append(dict(n=rows[-1]['n']+1,time=int(time.time()),source=v['scene'],note=note,by=by[:60],changes=differences(before,scene) if scene else []))
    kept={x[1] for x in v.get('stages') or []}
    while len(rows)>REVISIONS or sum(len(r['source']) for r in rows)>STORE and len(rows)>2:
        i=next((i for i,r in enumerate(rows[:-1]) if r['n'] not in kept and 'marker' not in r),0)
        if rows[i]['n'] in kept:v.pop('stages',None);kept=set()
        rows.pop(i)
    v['revisions']=rows
def revision(v,n):
    r=next((r for r in v.get('revisions',[]) if r['n']==n),None)
    if not r:raise ValueError('There is no such revision. Kept: '+(', '.join(str(r['n']) for r in v.get('revisions',[])) or 'none'))
    return r
def shader(v,name,code,params=None):
    """Add, change or remove a material shader. Objects use it with shader="name"."""
    from . import shaders
    if v['kind']!='3D Scene':raise ValueError('Only 3D scenes have material shaders.')
    if not re.fullmatch(r'[\w .-]{1,60}',name):raise ValueError('Give the material shader a name of letters and numbers.')
    m=dict(v.get('shaders') or {})
    if code is None and params is None:m.pop(name,None)
    else:
        code=code if code is not None else m.get(name,{}).get('code')
        if code is None:raise ValueError(f'There is no material shader “{name}”.')
        s=shaders.read(code)
        if s.kind!='material':raise ValueError('A material shader has the function vec4 surface(vec3 p, vec3 n, vec2 uv).')
        got=shaders.trial(code)
        if not got['ok']:raise SceneError(got['error'],got.get('line'))
        kept={k:x for k,x in {**m.get(name,{}).get('params',{}),**(params or {})}.items()};wrong=[k for k in params or {} if k not in s.params]
        if wrong:raise ValueError(f'Values of this shader: {", ".join(s.params) or "none"}.')
        m[name]=dict(code=code,params={k:x if s.params[k].get('color') else min(s.params[k]['max'],max(s.params[k]['min'],x)) for k,x in kept.items() if k in s.params})
    if m:v['shaders']=m
    else:v.pop('shaders',None)
def asset(v,name,path,kind=None):
    """Add or remove a file that the scene may use by name. The caller has checked that the path is allowed."""
    files=dict(v.get('assets') or {})
    if path is None:files.pop(name,None)
    else:
        suffix='.'+path.rsplit('.',1)[-1].lower();kind=next((k for k,x in FILES.items() if suffix in x),None)
        if v.get('kind')=='2D Graphic' and kind not in ('picture','drawing'):raise ValueError('Use an SVG drawing, or a PNG, JPEG, WebP or BMP picture.')
        if v.get('kind')!='2D Graphic' and kind not in ('model','picture'):raise ValueError('Use a GLB, glTF or OBJ model, or a PNG, JPEG, WebP or BMP picture.')
        files[name]=dict(path=str(path),kind=kind)
    if files:v['assets']=files
    else:v.pop('assets',None)

# Drawing ---------------------------------------------------------------------
gpu.SHADERS['fx blend scenes']='void main(){o=mix(texture(src,uv),texture(aux,uv),a.x);}'
FADE=.35
def current(layer,t):
    """The layer as it is at a time. With stages, its revisions follow each other with a short blend."""
    g=layer.get('stages')
    if not g:return [(layer,1.)]
    i=max((i for i,x in enumerate(g) if x[0]<=t),default=0);book={r['n']:r['source'] for r in layer['revisions']};now=dict(layer,scene=book[g[i][1]]);k=(t-g[i][0])/FADE
    return [(dict(layer,scene=book[g[i-1][1]]),1.),(now,k*k*(3-2*k))] if i and k<1 else [(now,1.)]
def draft(render):
    from .resources import limits
    return limits.playing.is_set() and not render.upscale
def texture(g,layer,d,w,h,fps,render):
    from . import scene_gl
    out=None;t=max(0.,d['time'])
    for v,k in current(layer,t):
        new=scene_gl.on_target(g,v,t,w,h,fps,draft(render))
        if out is None:out=new
        else:mixed=g.run('fx blend scenes',out,(w,h),aux=new,a=(k,));g.give(out,new);out=mixed
    return out
def picture(layer,d,w,h,fps,render):
    from . import scene_gl
    from PIL import Image
    out=None;t=max(0.,d['time'])
    for v,k in current(layer,t):
        new=scene_gl.picture(scene_gl.of_layer(v,fps,round(w/h,3)),t,w,h,scene_gl.sound_of(v),draft(render));out=new if out is None else Image.blend(out,new,k)
    return out

# Sound -----------------------------------------------------------------------
def loudness(pcm,sr,rate=30):
    """Loudness of a sound in bands, one value per step from 0 to 255."""
    x=np.asarray(pcm,'f4');x=x.mean(1) if x.ndim>1 else x;hop=max(1,round(sr/rate));n=min(40000,len(x)//hop);size=2048;win=np.hanning(size).astype('f4');pad=np.pad(x,(size//2,size));f=np.fft.rfftfreq(size,1/sr);bands=dict(bass=(20,160),mid=(160,2500),high=(2500,14000));got={k:np.zeros(n) for k in ('level',*bands,'beat')};last=None
    for i in range(n):
        m=np.abs(np.fft.rfft(pad[i*hop:i*hop+size]*win));got['level'][i]=np.sqrt(np.mean(pad[i*hop:i*hop+size]**2))
        for k,(a,b) in bands.items():got[k][i]=np.sqrt(np.mean(m[(f>=a)&(f<b)]**2))
        low=np.log1p(m[f<200]);got['beat'][i]=max(0.,float(np.sum(np.maximum(0,low-last)))) if last is not None else 0;last=low
    out={}
    for k,v in got.items():
        top=np.percentile(v,99) if len(v) else 0;v=np.clip(v/top,0,1) if top>1e-6 else v*0
        # Falls slowly, so that pictures pulse instead of flicker.
        fall=.80 if k=='beat' else .72
        for i in range(1,len(v)):v[i]=max(v[i],v[i-1]*fall)
        out[k]=[int(round(float(a)*255)) for a in v]
    return dict(rate=round(sr/hop,4),bands=out)

# Code animation ----------------------------------------------------------------
def statements(source):
    """(first line, last line) of every step that a person would type, comments and empty lines belong to the next one."""
    rows=source.rstrip('\n').split('\n');out=[];at=1
    for n in language.parsed(source).body:
        if n.end_lineno<at:continue
        out.append((at,n.end_lineno));at=n.end_lineno+1
    if at<=len(rows) and any(r.strip() for r in rows[at-1:]):out.append((at,len(rows)))
    return out
def onsets(scene):
    """When each line of the text first shows something: {line: seconds}."""
    out={}
    for v in scene.things:
        t=v.props.get('start',0)
        if t and v.line and v.kind!='camera':out[v.line]=min(out.get(v.line,1e9),t)
    for t,text in scene.markers:
        for i,row in enumerate(scene.source.split('\n'),1):
            if re.match(rf'\s*marker\(\s*{re.escape(f"{t:g}")}\b',row):out[i]=t
    return out
def typing_rows(source,scene,start,stop,speed=30.):
    """Type the text once, so that each part is finished when its object appears. Times are seconds in the scene."""
    scene.source=source;parts=statements(source);when=onsets(scene);rows=source.rstrip('\n').split('\n');marks=[min((t for l,t in when.items() if a<=l<=b),default=None) for a,b in parts];texts=['\n'.join(rows[a-1:b]) for a,b in parts];out=[]
    ends=[None]*len(parts);last=start
    for i,m in enumerate(marks):
        if m is not None and m>last+.05 and m<=stop:ends[i]=m;last=m
    # Parts without a moment of their own share the time around them, by their length.
    i=0;at=start
    while i<len(parts):
        j=i
        while j<len(parts) and ends[j] is None:j+=1
        limit=ends[j] if j<len(parts) else stop;group=texts[i:j+1] if j<len(parts) else texts[i:j];total=sum(len(x)+6 for x in group);room=limit-at;need_=total/speed;begin=max(at,limit-need_) if j<len(parts) else at;run=min(room if j<len(parts) else need_,limit-begin)
        for x in group:length=run*(len(x)+6)/total;out.append((x,begin,begin+length*.94));begin+=length
        at=limit;i=j+1
    return out
def replay_steps(layer,start,stop,which=None,speed=60.,hold=.6):
    """Steps of a coding video that shows how the source grew, and the moments of its revisions."""
    rows=[r for r in layer.get('revisions',[]) if not which or r['n'] in which]
    if not rows:raise ValueError('This scene has no revisions yet. Edit it, or use source scene.')
    work=[];text=''
    for r in rows:
        steps=[];new=r['source'].rstrip('\n')
        if not text:steps.append(('type',new))
        elif new!=text:
            a,b=text.split('\n'),new.split('\n');shift=0
            for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
                if tag=='equal':continue
                add='\n'.join(b[j1:j2]);old='\n'.join(a[i1:i2]);i=i1+shift
                if tag=='insert':steps+=[('move',i,None),('type','\n'+add)] if i else [('move',1,0),('type',add+'\n')]
                elif tag=='replace':steps+=[('move',i+i2-i1,None),('select',len(old)),('type',add)]
                elif i:steps+=[('move',i+i2-i1,None),('select',len(old)+1),('delete',1)]
                else:steps+=[('move',i2-i1+1,0),('select',len(old)+1),('delete',1)] if len(a)>i2 else [('move',i2,None),('select',len(old)),('delete',1)]
                shift+=(j2-j1)-(i2-i1)
        work.append((r,steps,sum(len(s[1])+12 if s[0]=='type' else 10 for s in steps)));text=new
    marks=[r.get('marker') for r,_,_ in work];total=sum(w for *_,w in work) or 1;room=stop-start-hold*len(work);k=min(1/speed,max(.05,room)/total);out=[];stages=[];at=start
    for (r,steps,weight),m in zip(work,marks):
        length=weight*k
        if m is not None and m>at+.1:at=max(at,m-length);length=min(length,m-at)
        now=at
        for s in steps:
            part=length*(len(s[1])+12 if s[0]=='type' else 10)/max(1,weight)
            if s[0]=='type':out.append(dict(do='type',text=s[1],at=round(now,3),until=round(now+part,3)))
            elif s[0]=='move':out.append(dict(do='move',line=max(1,s[1]),at=round(now,3),**({'column':s[2]} if s[2] is not None else {})))
            elif s[0]=='select':out.append(dict(do='select',count=min(20000,max(1,s[1])),at=round(now,3)))
            else:out.append(dict(do='delete',count=s[1],at=round(now,3)))
            now+=part
        at=max(at+length,now);stages.append([round(at if stages else start,3),r['n']]);at+=hold
    if len(out)>300:raise ValueError('These revisions need more than 300 typing steps. Choose fewer with revisions.')
    return out,stages
def code_layer(p,scene_id,op):
    """A Code layer beside a scene that types its text in time with the animation."""
    from . import mockup
    from .timing import rate
    v=next((x for x in p['layers'] if x['id']==scene_id and x['kind'] in KINDS),None)
    if not v:raise ValueError('Choose a 3D Scene or 2D Graphic layer.')
    if v['speed']!=100 or v['keys'].get('speed'):raise ValueError('Set this scene to normal speed first.')
    fps=rate(p);first=v.get('offset',0)/fps;last=first+v['length']/fps;how=op.get('source','scene')
    if how=='revisions':script,stages=replay_steps(v,first,last-.2,op.get('revisions'))
    elif how=='scene':script=[dict(do='type',text=('\n' if i else '')+x,at=round(a,3),until=round(max(b,a+.05),3)) for i,(x,a,b) in enumerate(typing_rows(v['scene'],worked_out(v,p),first,last-.2))];stages=None
    else:raise ValueError('source is scene or revisions.')
    if len(script)>300:raise ValueError('This text has more than 300 parts. Shorten it.')
    return script,stages
