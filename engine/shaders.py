"""Shaders written by users and agents: a small, checked part of GLSL.

The text holds one function, vec4 shade(vec2 uv). Parameters are uniform lines with a default, a range and a label.
Nothing reaches the graphics driver before the text was checked here, and the editor's own context never sees a shader
that did not first run in a process of its own, small pictures first (engine/worker.py).
"""
import hashlib,json,math,os,re,threading,time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
from . import gpu
from .log import LOG
from .scene_language import SceneError as ShaderError

NAME='Custom shader'
LIMIT=dict(source=20000,params=24,images=3,loop=1024,steps=4096,cost=60000,array=256,side=4096)
SLOW=60.;STOP=400.      # Milliseconds for one Full HD picture: a warning, and the refusal.
KINDS=('effect','generator','transition','material')
BANNED={'main','discard','while','do','goto','switch','layout','buffer','shared','coherent','volatile','restrict','readonly','writeonly','subroutine','invariant','precise','varying','attribute','in_','out_','asm','struct','sampler3D','samplerCube','sampler2DShadow','isampler2D','usampler2D','image2D','imageLoad','imageStore','barrier','textureSize','texelFetch','textureGrad','dFdx','dFdy_','gl_FragColor','uniform','precision','extension','include','pragma','version'}
TYPES={'float','int','bool','vec2','vec3','vec4','mat2','mat3','mat4','ivec2','ivec3','ivec4','bvec2','bvec3','bvec4','uint','uvec2','uvec3','uvec4','void'}
WORD=re.compile(r'[A-Za-z_]\w*|\d+\.?\d*(?:[eE][+-]?\d+)?[uUfF]?|\.\d+(?:[eE][+-]?\d+)?[fF]?|\+\+|--|[+\-*/%&|^]=|<<|>>|&&|\|\||[<>=!]=|\n|[^\s\w]')
PARAM=re.compile(r'^\s*uniform\s+(\w+)\s+([A-Za-z]\w{0,31})\s*(?:=\s*([^;]+?))?\s*;\s*(?://\s*(.*))?$')
RANGE=re.compile(r'(-?\d*\.?\d+)\s*\.\.\s*(-?\d*\.?\d+)')
LIBRARY='''float random(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 random2(vec2 p){return vec2(random(p),random(p+71.7));}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);return mix(mix(random(i),random(i+vec2(1,0)),f.x),mix(random(i+vec2(0,1)),random(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*noise(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return v;}
float cells(vec2 p){vec2 i=floor(p),f=fract(p);float d=8.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),o=random2(i+g);d=min(d,length(g+o-f));}return d;}
float luma(vec3 c){return dot(c,vec3(.299,.587,.114));}
vec3 hsv(float h,float s,float v){return v*mix(vec3(1.),clamp(abs(fract(h+vec3(0.,2./3.,1./3.))*6.-3.)-1.,0.,1.),s);}
vec3 palette(float t,vec3 a,vec3 b,vec3 c,vec3 d){return a+b*cos(6.28318*(c*t+d));}
vec2 rotate(vec2 p,float degrees){float r=radians(degrees);return mat2(cos(r),sin(r),-sin(r),cos(r))*p;}
float box(vec2 p,vec2 b,float r){vec2 q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
float inside(vec2 p){return step(0.,p.x)*step(0.,p.y)*step(p.x,1.)*step(p.y,1.);}
vec4 over(vec4 top,vec4 below){float a=top.a+below.a*(1.-top.a);return a>0.?vec4((top.rgb*top.a+below.rgb*below.a*(1.-top.a))/a,a):vec4(0.);}
'''
WEIGHT=dict(source=4,start=4,target=4,picture=4,noise=8,fbm=45,cells=60)
CALLS={'source':'effect','start':'transition','target':'transition'}
INNER=('uv','src','aux','third')   # Names of the compositor.
GIVEN=('time','frame','duration','progress','resolution','aspect','pixel','level','bass','mid','treble','beat')
HEAD='''#version 330 core
in vec2 uv;out vec4 h_out;uniform sampler2D src;uniform sampler2D aux;
uniform vec4 h_time;uniform vec4 h_sound;uniform vec4 h_more;uniform vec4 h_size;
float time,frame,duration,progress,aspect,level,bass,mid,treble,beat;vec2 resolution,pixel;
'''
BUILT=frozenset('radians degrees sin cos tan asin acos atan sinh cosh tanh pow exp log exp2 log2 sqrt inversesqrt abs sign floor trunc round ceil fract mod modf min max clamp mix step smoothstep isnan isinf length distance dot cross normalize reflect refract faceforward transpose inverse determinant lessThan lessThanEqual greaterThan greaterThanEqual equal notEqual any all not texture textureLod dFdx dFdy fwidth'.split())
SURFACE='''float metallic=0.,roughness=.5,height=0.;vec3 emission=vec3(0.);
'''
def fail(text,line=None):raise ShaderError(text,line)

class Shader:
    """The checked form of a text."""
    __slots__=('source','key','kind','name','about','params','images','body','cost','types')
def number(text,line,integer=False):
    try:v=float(text.strip().rstrip('fF'))
    except ValueError:fail(f'“{text.strip()[:30]}” is not a number.',line)
    return int(v) if integer else v
def strip(source):
    """Remove comments and keep every line break, so that line numbers stay true."""
    return re.sub(r'//[^\n]*|/\*.*?\*/',lambda m:re.sub(r'[^\n]',' ',m.group()),source,flags=re.S)

@lru_cache(256)
def parsed(source):
    try:return parse(source)
    except ShaderError as exc:return exc
def read(source):
    """The checked shader. Raises ShaderError with the line."""
    got=parsed(source) if isinstance(source,str) else ShaderError('A shader is a text.',None)
    if isinstance(got,ShaderError):raise ShaderError(got.text,got.line)
    return got
def parse(source):
    if len(source)>LIMIT['source']:fail(f"A shader has at most {LIMIT['source']:,} characters.")
    if not source.isascii():
        for i,l in enumerate(source.split('\n'),1):
            if not l.split('//')[0].isascii():fail('Only plain letters are allowed outside of comments.',i)
    s=Shader();s.source=source;s.key='fx user '+hashlib.sha256(source.encode()).hexdigest()[:20];s.params={};s.images=[];s.types={};s.name='';s.about='';want=None
    lines=source.split('\n')
    for l in lines[:12]:
        m=re.match(r'\s*//\s*(name|about|kind)\s*:\s*(.+)',l,re.I)
        if m:
            k,v=m.group(1).lower(),m.group(2).strip()
            if k=='name':s.name=v[:60]
            elif k=='about':s.about=v[:300]
            elif v.lower() in KINDS:want=v.lower()
            else:fail('kind is '+', '.join(KINDS)+'.',lines.index(l)+1)
    clean=strip(source).split('\n')
    for i,l in enumerate(lines):
        if '#' in clean[i]:fail('Lines with # are not allowed. Use const values and functions.',i+1)
        if re.match(r'\s*uniform\b',clean[i]):declare(s,l,i+1);clean[i]=''
    code='\n'.join(clean);tokens=[];line=1
    for m in WORD.finditer(code):
        t=m.group()
        if t=='\n':line+=1;continue
        if t in BANNED or t.startswith(('gl_','h_','GL_')) or '__' in t:fail(f'“{t}” is not available in shaders.',line)
        if t in '"\'\\`$@':fail(f'The character {t} is not allowed.',line)
        tokens.append((t,line))
    functions=split(tokens);names=set(functions)
    entry='surface' if 'surface' in names else 'shade'
    if entry not in names:fail('Write the function vec4 shade(vec2 uv). It returns the color of one point.')
    for n in names&{*WEIGHT,*GIVEN,*INNER,'random','random2','luma','hsv','palette','rotate','box','inside','over',*s.params,*s.images}:fail(f'“{n}” exists already. Choose another name for this function.',functions[n]['line'])
    used={t for t,_ in tokens};found={CALLS[t] for t in used&CALLS.keys()}
    if len(found)>1:fail('Use source() for an effect, or start() and target() for a transition, not both.')
    s.kind='material' if entry=='surface' else want or (found.pop() if found else 'generator')
    if s.kind!='effect' and 'source' in used or s.kind!='transition' and used&{'start','target'} and found:fail(f'A {s.kind} cannot read that picture. Remove the kind line or the call.')
    if s.kind=='material' and s.images:fail('Materials take pictures through the texture property of the object.')
    s.cost=measure(functions,entry);s.body=code
    if not s.name:s.name='Untitled shader'
    return s
def declare(s,text,line):
    m=PARAM.match(text)
    if not m:fail('Write parameters like: uniform float amount = 0.5; // 0 .. 1, Amount',line)
    kind,name,given,note=m.groups();note=(note or '').strip()
    if name in (*GIVEN,*INNER) or name in s.types or name in s.params or name in s.images or name in TYPES or name in WEIGHT:fail(f'The name “{name}” is taken.',line)
    if name.startswith(('gl_','h_','u_')) or '__' in name:fail('Choose another name.',line)
    span=RANGE.search(note);words=[w.strip() for w in RANGE.sub('',note).split(',') if w.strip()];label=(words[0] if words else name.replace('_',' ').capitalize())[:40];unit=(words[1] if len(words)>1 else '')[:8]
    if kind=='sampler2D':
        if len(s.images)>=LIMIT['images']:fail(f"At most {LIMIT['images']} pictures.",line)
        s.images.append(name);return
    if len(s.params)>=LIMIT['params']:fail(f"At most {LIMIT['params']} parameters.",line)
    if kind=='bool':
        s.params[name]=dict(label=label,min=0,max=1,default=int((given or 'false').strip()=='true'),unit='',about='0 is off, 1 is on',switch=True)
    elif kind in ('float','int'):
        v=number(given or '0',line,kind=='int');low,high=(float(span[1]),float(span[2])) if span else (min(0,v*2),max(1,v*2))
        if not low<high or not all(map(math.isfinite,(low,high,v))) or max(abs(low),abs(high))>1e6 or not low<=v<=high:fail('The default must lie inside of the range, and the range between -1000000 and 1000000.',line)
        s.params[name]=dict(label=label,min=low,max=high,default=v,unit=unit,about='',whole=kind=='int',digits=3 if high-low<=2 else 2 if high-low<=200 else 1)
    elif kind=='vec2':
        q=re.fullmatch(r'vec2\s*\(([^()]*)\)',(given or 'vec2(0,0)').strip());v=[number(x,line) for x in q[1].split(',')] if q else [];v=v*2 if len(v)==1 else v
        if len(v)!=2:fail('A vec2 default looks like vec2(0.5, 0.5).',line)
        low,high=(float(span[1]),float(span[2])) if span else (min(0,*v),max(1,*v))
        if not low<high or not all(low<=x<=high for x in v):fail('The default must lie inside of the range.',line)
        for x,d in zip('xy',v):s.params[f'{name}.{x}']=dict(label=f'{label} {x.upper()}',min=low,max=high,default=d,unit=unit,about='',digits=3)
    elif kind=='vec3':
        g=(given or 'vec3(1)').strip();q=re.fullmatch(r'vec3\s*\(([^()]*)\)',g);v=[number(x,line) for x in q[1].split(',')] if q else [];v=v*3 if len(v)==1 else v
        if len(v)!=3 or not all(0<=x<=1 for x in v):fail('A color looks like vec3(1.0, 0.5, 0.2), with values from 0 to 1.',line)
        s.params[name]=dict(label=label,color=True,default='#%02x%02x%02x'%tuple(round(x*255) for x in v))
    else:fail('Parameters are float, int, bool, vec2, vec3 for a color, or sampler2D for a picture.',line)
    s.types[name]=kind
def split(tokens):
    """The functions of the text with their bodies. Other statements outside of functions may only be constants."""
    out={};i=0;n=len(tokens)
    while i<n:
        t,line=tokens[i]
        if t==';':i+=1;continue
        if t=='const':
            while i<n and tokens[i][0]!=';':i+=1
            continue
        if t in TYPES and i+2<n and tokens[i+2][0]=='(':
            name=tokens[i+1][0];j=i+3;args=[]
            while j<n and tokens[j][0]!=')':args.append(tokens[j][0]);j+=1
            j+=1
            if j<n and tokens[j][0]==';':i=j;continue
            if j>=n or tokens[j][0]!='{':fail('A { is missing after the head of this function.',line)
            depth=0;k=j
            while k<n:
                depth+={'{':1,'}':-1}.get(tokens[k][0],0)
                if not depth:break
                k+=1
            if k>=n:fail(f'The function {name} has no closing }}.',line)
            if name in out:fail(f'The function {name} exists twice.',line)
            out[name]=dict(body=tokens[j+1:k],line=line,args=args);i=k+1;continue
        fail(f'“{t}” cannot stand here. Outside of functions only constants and functions are allowed.',line)
    return out
def measure(functions,entry):
    """Upper limit of the work for one point. Every loop must count from one constant to another."""
    known={};steps=[0]
    def whole(t,line):
        if not re.fullmatch(r'\d+',t):fail('Loops count with plain whole numbers: for (int i = 0; i < 20; i++).',line)
        return int(t)
    def block(b,trail,name):
        cost=i=0;loops=0
        while i<len(b):
            t,line=b[i]
            if t=='for':
                h=[x for x,_ in b[i:i+20]];end=h.index(')') if ')' in h else 0;q=h[2:end]
                neg=q[3:4]==['-'];q=q[:3]+q[4:] if neg else q
                if h[1:2]!=['('] or len(q)<9 or q[0]!='int' or q[2]!='=' or q[4]!=';' or q[5]!=q[1] or q[6] not in ('<','<=') or q[8]!=';':fail('Loops look like: for (int i = 0; i < 20; i++).',line)
                step=1 if q[9:]in([q[1],'++'],['++',q[1]]) else whole(q[11],line) if len(q)==12 and q[9]==q[1] and q[10]=='+=' else fail('Loops look like: for (int i = 0; i < 20; i++).',line)
                a=whole(q[3],line)*(-1 if neg else 1);times=max(0,math.ceil((whole(q[7],line)-a+(q[6]=='<='))/max(1,step)))
                if times>LIMIT['loop'] or step<1:fail(f"One loop runs at most {LIMIT['loop']} times.",line)
                j=i+end+1
                if j<len(b) and b[j][0]=='{':
                    depth=0;k=j
                    while k<len(b):
                        depth+={'{':1,'}':-1}.get(b[k][0],0)
                        if not depth:break
                        k+=1
                    inner=b[j+1:k];after=k+1
                else:
                    k=j;depth=0
                    while k<len(b):
                        depth+={'(':1,')':-1,'{':1,'}':-1}.get(b[k][0],0)
                        if depth==0 and (b[k][0]==';' or b[k][0]=='}'):break
                        k+=1
                    inner=b[j:k+1];after=k+1
                for m,(x,l) in enumerate(inner):
                    if x==q[1] and (inner[m+1][0] if m+1<len(inner) else '') in ('=','+=','-=','*=','/=','++','--') or x in ('++','--') and m+1<len(inner) and inner[m+1][0]==q[1]:fail('The counter of a loop must not be changed inside of it.',l)
                c,n=block(inner,trail,name);cost+=times*(c+2);loops+=times*max(1,n);i=after;continue
            if t=='[' and i+1<len(b) and re.fullmatch(r'\d+',b[i+1][0]) and int(b[i+1][0])>LIMIT['array']:fail(f"Arrays have at most {LIMIT['array']} entries.",line)
            if i+1<len(b) and b[i+1][0]=='(' and t in functions:
                if t in trail:fail('A function must not call itself.',line)
                c,n=work(t,trail|{t});cost+=c;loops+=n
            elif t in WEIGHT:cost+=WEIGHT[t]
            else:cost+=.25
            i+=1
        return cost,loops
    def work(name,trail):
        if name not in known:known[name]=block(functions[name]['body'],trail,name)
        return known[name]
    cost,loops=work(entry,{entry})
    if loops>LIMIT['steps']:fail(f"All loops together may run {LIMIT['steps']:,} times for one point. This text needs {loops:,}.")
    if cost>LIMIT['cost']:fail(f"This shader is too heavy: about {round(cost):,} steps for one point. The limit is {LIMIT['cost']:,}.")
    return round(cost)

# Text for the driver -----------------------------------------------------------
def register(s):
    """Add the checked shader to the compositor's list and return its name there."""
    if s.key not in gpu.SHADERS:
        decl='';init=''
        for n,kind in s.types.items():
            decl+=f'uniform vec4 u_{n};{kind} {n};';init+=f'{n}='+dict(float='u_%s.x',int='int(floor(u_%s.x+.5))',bool='u_%s.x>.5',vec2='u_%s.xy',vec3='u_%s.xyz')[kind]%n+';'
        for i,n in enumerate(s.images):decl+=f'uniform sampler2D i_{i};vec4 {n}(vec2 p){{return texture(i_{i},p);}}'
        reads=dict(material=SURFACE,effect='vec4 source(vec2 p){return texture(src,p);}\n',transition='vec4 start(vec2 p){return texture(src,p);}vec4 target(vec2 p){return texture(aux,p);}\n').get(s.kind,'\n')
        gpu.HEADS[s.key]=HEAD+LIBRARY+decl+reads+'#line 1\n'
        gpu.SHADERS[s.key]=s.body+f'''
void main(){{time=h_time.x;frame=h_time.y;duration=h_time.z;progress=h_time.w;bass=h_sound.x;mid=h_sound.y;treble=h_sound.z;beat=h_sound.w;level=h_more.x;resolution=h_size.xy;aspect=h_size.x/h_size.y;pixel=vec2(h_more.y)/h_size.xy;{init}
vec4 r={'surface(vec3(uv*2.-1.,.5),normalize(vec3(uv*2.-1.,.6)),uv)+vec4(emission,0.)*.1+(metallic+roughness+height)*.001' if s.kind=='material' else 'shade(uv)'};if(any(isnan(r))||any(isinf(r)))r=vec4(0.);h_out=clamp(r,0.,1.);}}'''
    return s.key
def explain(text):
    """The first message of the driver with its line."""
    for l in str(text).replace('\\n','\n').split('\n'):
        m=re.search(r'(?:ERROR:\s*)?\d+[:(](\d+)\)?\s*:\s*(?:error\s*)?(?:C\d+:\s*)?(.+)',l,re.I)
        if m and 'warning' not in l.lower():return ShaderError(m[2].strip()[:300],int(m[1]))
    return ShaderError(str(text).strip()[:300] or 'The graphics driver refused this shader.',None)
def uniforms(s,values,w,h,time_=0.,frame=0,duration=1.,progress=0.,sound=None,unit=None):
    """Everything the shader reads, as groups of four numbers. unit is the size of one reference pixel."""
    out=dict(h_time=(time_,frame,duration,progress),h_size=(w,h),h_more=((sound or {}).get('level',0.),unit or w/1920),h_sound=tuple((sound or {}).get(k,0.) for k in ('bass','mid','treble','beat')))
    v={k:p['default'] for k,p in s.params.items()}|{k:x for k,x in values.items() if k in s.params}
    for n,kind in s.types.items():
        if kind=='vec2':out['u_'+n]=(v[n+'.x'],v[n+'.y'])
        elif kind=='vec3':out['u_'+n]=tuple(int(v[n][i:i+2],16)/255 for i in (1,3,5))
        else:out['u_'+n]=(v[n],)
    return out

# Checked values ----------------------------------------------------------------
IMAGES={'.png','.jpg','.jpeg','.webp','.bmp'}
def check_files(files,s):
    if not isinstance(files,dict) or set(files)-set(s.images):raise ValueError('Pictures of this shader: '+(', '.join(s.images) or 'none')+'.')
    for f in files.values():
        if not isinstance(f,str) or not Path(f).is_absolute() or Path(f).suffix.lower() not in IMAGES or f.startswith(('\\\\','//')):raise ValueError('A shader picture is a PNG, JPEG, WebP or BMP file on this computer.')
def problem(source):
    """None, or line and message."""
    try:read(source)
    except ShaderError as exc:return dict(line=exc.line,message=exc.text)

# Trials --------------------------------------------------------------------------
INSIDE=False                       # True in a rendering process, which may try shaders itself.
_known={};_waiting={};_lock=threading.Lock();listeners=[];quick=threading.local()
def store():return Path(os.environ.get('LOCALAPPDATA') or Path.home())/'HoshiFrame'/'shaders.json'
def remembered():
    try:
        d=json.loads(store().read_text('utf8'));return {k:v for k,v in d.items() if isinstance(v,dict) and v.get('v')==VERSION and isinstance(v.get('ms'),(int,float))}
    except (OSError,ValueError,AttributeError):return {}
VERSION=1
def remember(key,result):
    with _lock:
        _known[key]=result
        if not result.get('ok') or INSIDE:return
        try:
            d=remembered();d[key]=dict(v=VERSION,ms=result['ms'],gpu=result.get('gpu',''));f=store();f.parent.mkdir(parents=True,exist_ok=True)
            part=f.with_suffix('.part');part.write_text(json.dumps(dict(list(d.items())[-2000:])),'utf8');os.replace(part,f)
        except OSError as exc:LOG.info('Shader list not saved: %s',exc)
def state(source):
    """The result of the trial, or None when there is none yet."""
    s=read(source);got=_known.get(s.key)
    if got is None:
        d=remembered().get(s.key)
        if d:got=_known[s.key]=dict(ok=True,ms=d['ms'],gpu=d['gpu'])
    return got
def trial(source,cancel=None):
    """Run a new shader once in a process of its own. Returns ok, ms for one Full HD picture, or line and error."""
    s=read(source);got=state(source)
    if got:return got
    if INSIDE:got=attempt(source)
    else:
        from . import worker
        try:got=worker.run('shader','shader',retry=False,seconds=25,source=source,cancel=cancel)
        except worker.Crashed as exc:got=dict(ok=False,line=None,error=f'{exc} The shader stays off. Make it simpler and try again.')
        except ValueError as exc:got=dict(ok=False,line=None,error=str(exc))
        if got is None:return dict(ok=False,line=None,error='Cancelled.')
    remember(s.key,got);return got
def allowed(source):
    """Whether the picture may be drawn now. Playback never waits: it shows the unchanged picture until the trial ended."""
    got=state(source)
    if got:return got['ok']
    if INSIDE or not getattr(quick,'on',False):return trial(source)['ok']
    with _lock:
        if source in _waiting:return False
        _waiting[source]=True
    def work():
        try:trial(source)
        finally:
            with _lock:_waiting.pop(source,None)
            for fn in list(listeners):fn()
    threading.Thread(target=work,daemon=True).start();return False
def attempt(source):
    """In the rendering process: compile, then draw larger and larger pictures and stop before one could take too long."""
    s=read(source);g=gpu.current();im=Image.effect_noise((256,256),60).convert('RGBA');t0=time.perf_counter();last=None
    try:
        for w,h,n in ((64,64,1),(256,256,2),(960,540,2),(1920,1080,2)):
            if last and last[0]*(w*h)/last[1]>.7:break
            start=time.perf_counter()
            for i in range(n):picture(s,{},w,h,im,im,time_=1.3+i,frame=40+i,duration=5.,progress=.4,sync=True)
            took=(time.perf_counter()-start)/n
            # The first picture holds the compilation.
            if w>64:last=(took,w*h)
        ms=last[0]*1920*1080/last[1]*1000
        name=g.name if g else 'Software OpenGL'
        if ms>STOP and g:return dict(ok=False,line=None,error=f'One Full HD picture would take about {ms:.0f} ms. The limit is {STOP:.0f} ms. Use fewer loop steps or texture reads.',ms=round(ms,1),gpu=name)
        return dict(ok=True,ms=round(ms,2),compile=round((time.perf_counter()-t0)*1000),gpu=name)
    except RuntimeError as exc:e=explain(str(exc).split('shader: ',1)[-1]);return dict(ok=False,line=e.line,error=e.text)

# Drawing --------------------------------------------------------------------------
_pictures=OrderedDict()
def load(path):
    st=os.stat(path);key=(path,st.st_mtime_ns)
    if key not in _pictures:
        im=Image.open(path);im.thumbnail((LIMIT['side'],)*2);_pictures[key]=im.convert('RGBA')
        while len(_pictures)>8:_pictures.popitem(last=False)
    return _pictures[key]
def images_of(s,files):
    out=[]
    for n in s.images:
        try:out.append(load(files[n]) if n in files else Image.new('RGBA',(2,2)))
        except (OSError,ValueError):out.append(Image.new('RGBA',(2,2)))
    return out
clock=threading.local()      # Frames per second of the project that this thread draws.
def rate():return getattr(clock,'rate',30.)
def key_values(item,frame):
    """Parameters at a frame, with their keyframes."""
    out=dict(item.get('params') or {})
    for k,points in (item.get('pkeys') or {}).items():
        if points:
            pairs=sorted((int(f),v) for f,v in points.items());out[k]=float(np.interp(frame,*zip(*pairs)))
    return out
def check_item(item):
    """Validate code, params, pkeys and files of an effect, layer or transition. Raises ValueError."""
    from . import fx
    try:s=read(item.get('code'))
    except ShaderError as exc:raise ValueError(f'Shader line {exc.line}: {exc.text}' if exc.line else 'Shader: '+exc.text) from None
    params,keys=item.get('params',{}),item.get('pkeys',{})
    if not isinstance(params,dict) or set(params)-set(s.params):raise ValueError('Parameters of this shader: '+(', '.join(s.params) or 'none')+'.')
    for k,v in params.items():
        if not fx.valid(s.params[k],v):raise ValueError(f"{s.params[k]['label']} "+('must be a color such as #ff7038.' if s.params[k].get('color') else f"must be between {s.params[k]['min']:g} and {s.params[k]['max']:g}."))
    if not isinstance(keys,dict):raise ValueError('Invalid parameter keys')
    for k,points in keys.items():
        if k not in s.params or s.params[k].get('color') or not isinstance(points,dict) or len(points)>1000:raise ValueError('This parameter cannot be animated.')
        if any(not str(f).isdigit() or not fx.valid(s.params[k],v) for f,v in points.items()):raise ValueError('Invalid parameter key')
    check_files(item.get('files',{}),s);return s
def carry(item,source):
    """The item with another text. Values and keys of parameters that still exist and still fit are kept."""
    from . import fx
    s=read(source);new={k:v for k,v in item.items() if k not in ('code','params','pkeys','files')}
    new.update(code=source,params={k:v for k,v in item.get('params',{}).items() if k in s.params and fx.valid(s.params[k],v)})
    keys={k:q for k,q in item.get('pkeys',{}).items() if k in s.params and not s.params[k].get('color') and all(fx.valid(s.params[k],v) for v in q.values())}
    files={k:v for k,v in item.get('files',{}).items() if k in s.images}
    if keys:new['pkeys']=keys
    if files:new['files']=files
    return new
def starter(name):
    """What a new effect or transition of this name begins with."""
    from .shader_library import EXAMPLES
    return {} if name not in ('Custom shader','Shader transition') else dict(code=EXAMPLES['Liquid glass' if name=='Custom shader' else 'Ink wipe'],params={})
def places(p):
    """Every place of the open sequence that uses a shader text."""
    out=[];title=lambda i:read(i['code']).name;files=p.get('media',{})
    for c in p['clips']:
        clip=os.path.basename(files.get(c['media'],{}).get('path','clip'))[:28]
        for i,e in enumerate(c.get('effects',[])):
            if 'code' in e:out.append(dict(where='effect',id=c['id'],index=i,label=f'{title(e)} on {clip}',item=e,at=c['at'],length=c['length'],base=c['start']))
        t=c.get('transition')
        if t and 'code' in t:out.append(dict(where='transition',id=c['id'],index=0,label=f'{title(t)} into {clip}',item=t,at=c['at'],length=t['frames'],base=0))
    for v in p.get('layers',[]):
        name=v.get('name') or v['kind']
        if 'shader' in v:out.append(dict(where='layer',id=v['id'],index=0,label=f'{name}: {title(v["shader"])}' if v.get('name') else title(v['shader'])+' layer',item=v['shader'],at=v['at'],length=v['length'],base=0))
        for i,e in enumerate(v.get('stack',[])):
            if 'code' in e:out.append(dict(where='adjustment',id=v['id'],index=i,label=f'{title(e)} on {name}',item=e,at=v['at'],length=v['length'],base=0))
    return out
def put(p,place,item):
    """The edit operation that stores the item at its place."""
    where,key,i=place['where'],place['id'],place['index']
    if where=='effect':c=next(c for c in p['clips'] if c['id']==key);return dict(action='effects',id=key,items=[*c['effects'][:i],item,*c['effects'][i+1:]])
    if where=='transition':return dict(action='transition',id=key,config=item)
    v=next(v for v in p['layers'] if v['id']==key);return dict(action='layer',mode='set',id=key,properties=dict(shader=item) if where=='layer' else dict(stack=[*v['stack'][:i],item,*v['stack'][i+1:]]))
def effect(pic,item,x,c,w):
    """Apply an effect shader to a picture. x counts from the start of the clip, keys count in source frames."""
    s=read(item['code']);amount=item['amount']/100;at=x+c.get('start',0)
    if item.get('keys'):amount=float(np.interp(at,*zip(*sorted((int(f),v) for f,v in item['keys'].items()))))/100
    if amount<=0 or s.kind not in ('effect','generator') or not allowed(item['code']):return pic
    v=key_values(item,at);n=c.get('length') or 1;moment=dict(time_=x/rate(),frame=x,duration=n/rate(),progress=min(1,x/max(1,n-1)),unit=w/1920);size=pic.size
    if pic.g:
        g=pic.g;t=pic.tex();out=run(g,s,v,size,t,files=item.get('files'),**moment)
        if amount<1:mixed=g.run('blend',t,size,aux=out,a=(amount,));g.give(out);out=mixed
        return pic.set(out)
    im=pic.pil();new=picture(s,v,*size,im,files=item.get('files'),**moment)
    if amount<1:new=Image.blend(im.convert('RGBA'),new,amount)
    return pic.set(new if im.mode=='RGBA' else new.convert(im.mode))
def layer_moment(layer,d,sound,unit):
    n=layer['length'];x=round(d['time']*rate());return dict(time_=d['time'],frame=x,duration=n/rate(),progress=min(1,max(0,x/max(1,n-1))),sound=sound,unit=unit)
def layer_run(g,layer,d,w,h,unit):
    """The picture of a Shader layer: a target of the compositor, or an image without one. None when nothing may be drawn."""
    item=layer['shader'];s=read(item['code'])
    if not allowed(item['code']):return None
    from .scene_gl import sound_of
    hear=sound_of(layer);t=d['time'];sound={k:hear('high' if k=='treble' else k,t) for k in ('level','bass','mid','treble','beat')} if hear else None;m=layer_moment(layer,d,sound,unit);v=key_values(item,m['frame'])
    return run(g,s,v,(w,h),files=item.get('files'),**m) if g else picture(s,v,w,h,files=item.get('files'),**m)
def mix_gpu(g,first,last,t,cfg):
    s=read(cfg['code'])
    if not allowed(cfg['code']):return g.run('shift',first.tex(),first.size,aux=last.tex(),a=(t,0,0,0),b=(0,0,0,0))
    n=cfg['frames'];return run(g,s,cfg.get('params',{}),first.size,first.tex(),last.tex(),cfg.get('files'),time_=t*n/rate(),frame=round(t*n),duration=n/rate(),progress=t)
def mix(first,last,t,cfg):
    s=read(cfg['code'])
    if not allowed(cfg['code']):return Image.blend(first,last.convert(first.mode),t)
    n=cfg['frames'];return picture(s,cfg.get('params',{}),*first.size,first,last,cfg.get('files'),time_=t*n/rate(),frame=round(t*n),duration=n/rate(),progress=t).convert(first.mode)
def run(g,s,values,size,first=None,second=None,files=(),**moment):
    """One pass in the compositor. Returns a new target."""
    name=register(s);mine=[k for k in g.programs if k.startswith('fx user ')]
    if len(mine)>40 and name not in g.programs:g.programs.pop(mine[0])
    more={f'i_{i}':g.upload(im) for i,im in enumerate(images_of(s,dict(files or {})))}
    return g.run(name,first,size,aux=second,more=more,**uniforms(s,values,*size,**moment))
def picture(s,values,w,h,first=None,second=None,files=(),sync=False,**moment):
    """Draw into main memory, with the compositor of this thread or a hidden context."""
    g=None if getattr(quick,'hidden',False) else gpu.current()
    if g:
        a,b=(g.upload(im) if im is not None else None for im in (first,second))
        out=run(g,s,values,(w,h),a,b,files,**moment)
        if sync:g.f.glFinish();g.give(out);return None
        im=g.read(out,'RGBA');g.give(out);return im
    from . import scene_gl
    name=register(s);o=scene_gl.own();r=o.draw;gl=o.gl;made=[]
    def texture(im):
        a=np.ascontiguousarray(np.asarray(im.convert('RGBA')));t=r.plain(im.width,im.height,0x8058,0x1401,0x1908,data=a);made.append(t);return t
    try:
        target=r.plain(w,h,0x8058,0x1401);made.append(target);frame=r.buffer(target)
        try:
            gl.glBindFramebuffer(0x8D40,frame);gl.glViewport(0,0,w,h);gl.glDisable(0x0BE2);gl.glDisable(0x0B71);r.use(name,scene_gl.FULL_V,gpu.HEADS[name]+gpu.SHADERS[name]);r.set(src=0,aux=1,**{f'i_{i}':2+i for i in range(len(s.images))},**{k:tuple(float(x) for x in v) for k,v in uniforms(s,values,w,h,**moment).items()})
            # All textures first: making one binds it, which would replace an earlier one.
            ready=[im and texture(im) for im in (first,second,*images_of(s,dict(files or {})))]
            for unit,t in enumerate(ready):
                if t:r.bind(unit,t)
            gl.glBindVertexArray(r.empty);gl.glDrawArrays(4,0,3);gl.glPixelStorei(0x0D05,1);a=np.empty((h,w,4),np.uint8);gl.glReadPixels(0,0,w,h,0x1908,0x1401,a.ctypes.data);return Image.fromarray(a,'RGBA')
        finally:gl.drop('glDeleteFramebuffers',frame)
    finally:
        for t in made:gl.drop('glDeleteTextures',t)
