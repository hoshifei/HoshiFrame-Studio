"""Outlines of 2D graphics: path data, morphs, and a careful SVG reader.

An SVG file is untrusted. It is read as plain data: no scripts, no styles from elsewhere, no links, no entities. Whatever
is not supported is named in a list of warnings."""
import json,math,re
from functools import lru_cache
import numpy as np
from .scene_language import SceneError

LETTERS=dict(M=2,L=2,H=1,V=1,C=6,S=4,Q=4,T=2,A=7,Z=0)
NUMBER=re.compile(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?')
LIMIT=60000;PARTS=20000
def tokens(d):
    """(letter, numbers) of path data. The flags of arcs may stand without spaces."""
    i=0;n=len(d);letter=None;out=[];empty=False # A letter that still waits for its numbers.
    while i<n:
        c=d[i]
        if c in ' ,\t\r\n':i+=1;continue
        if c.isalpha():
            if c.upper() not in LETTERS:raise ValueError(f'The path has an unknown letter “{c}”.')
            if empty:raise ValueError('A number is missing in the path.')
            letter=c;i+=1;empty=c not in 'Zz'
            if letter in 'Zz':out.append((letter,()));letter=None
            continue
        if letter is None:raise ValueError('A path begins with M.')
        need=LETTERS[letter.upper()];v=[]
        for k in range(need):
            while i<n and d[i] in ' ,\t\r\n':i+=1
            if letter in 'Aa' and k in (3,4) and i<n and d[i] in '01':v.append(float(d[i]));i+=1;continue
            m=NUMBER.match(d,i)
            if not m:raise ValueError('A number is missing in the path.')
            x=float(m.group())
            if not abs(x)<=1e6:raise ValueError('A number in the path is too large.')
            v.append(x);i=m.end()
        out.append((letter,tuple(v)));empty=False
        if len(out)>PARTS:raise ValueError(f'A path has at most {PARTS} parts.')
        letter={'M':'L','m':'l'}.get(letter,letter)
    if empty:raise ValueError('A number is missing in the path.')
    return out
def arc(x0,y0,rx,ry,turn,large,sweep,x,y):
    """An SVG arc as cubic curves."""
    rx,ry=abs(rx),abs(ry)
    if rx<1e-9 or ry<1e-9 or (x0,y0)==(x,y):return [(x0,y0,x,y,x,y)]
    p=math.radians(turn);c,s=math.cos(p),math.sin(p);dx,dy=(x0-x)/2,(y0-y)/2;a,b=c*dx+s*dy,-s*dx+c*dy;k=(a/rx)**2+(b/ry)**2
    if k>1:rx*=math.sqrt(k);ry*=math.sqrt(k)
    q=max(0,(rx*rx*ry*ry-rx*rx*b*b-ry*ry*a*a)/max(1e-12,rx*rx*b*b+ry*ry*a*a));q=math.sqrt(q)*(-1 if bool(large)==bool(sweep) else 1);u,v=q*rx*b/ry,-q*ry*a/rx;cx,cy=c*u-s*v+(x0+x)/2,s*u+c*v+(y0+y)/2
    t0=math.atan2((b-v)/ry,(a-u)/rx);dt=math.atan2((-b-v)/ry,(-a-u)/rx)-t0
    if sweep and dt<0:dt+=math.tau
    if not sweep and dt>0:dt-=math.tau
    n=max(1,math.ceil(abs(dt)/(math.pi/2)-1e-9));h=dt/n;f=4/3*math.tan(h/4);out=[];at=lambda t:(cx+rx*math.cos(t)*c-ry*math.sin(t)*s,cy+rx*math.cos(t)*s+ry*math.sin(t)*c);slope=lambda t:(-rx*math.sin(t)*c-ry*math.cos(t)*s,-rx*math.sin(t)*s+ry*math.cos(t)*c)
    for i in range(n):
        t=t0+i*h;p0,p1=at(t),at(t+h);d0,d1=slope(t),slope(t+h);out.append((p0[0]+f*d0[0],p0[1]+f*d0[1],p1[0]-f*d1[0],p1[1]-f*d1[1],*p1))
    return out
@lru_cache(512)
def segments(d):
    """Path data as absolute moves, lines and curves: ('M',x,y) ('L',x,y) ('C',six numbers) ('Z',)."""
    out=[];x=y=sx=sy=0.;last=None;ctrl=None
    for letter,v in tokens(d):
        up=letter.upper();rel=letter.islower()
        if not out and up!='M':raise ValueError('A path begins with M.')
        if up=='M':x,y=(x+v[0],y+v[1]) if rel else v;sx,sy=x,y;out.append(('M',x,y))
        elif up=='Z':out.append(('Z',));x,y=sx,sy
        elif up in 'LHV':
            if up=='L':x,y=(x+v[0],y+v[1]) if rel else v
            elif up=='H':x=x+v[0] if rel else v[0]
            else:y=y+v[0] if rel else v[0]
            out.append(('L',x,y))
        elif up=='A':
            ex,ey=(x+v[5],y+v[6]) if rel else v[5:];out+=[('C',*c) for c in arc(x,y,*v[:5],ex,ey)];x,y=ex,ey
        else:
            w=[n+(x if i%2==0 else y) for i,n in enumerate(v)] if rel else list(v)
            if up in 'ST':
                first=(2*x-ctrl[0],2*y-ctrl[1]) if ctrl and last in (('C','S') if up=='S' else ('Q','T')) else (x,y);w=[*first,*w]
            if up in 'QT':cx,cy,ex,ey=w;out.append(('C',x+2/3*(cx-x),y+2/3*(cy-y),ex+2/3*(cx-ex),ey+2/3*(cy-ey),ex,ey));ctrl=(cx,cy)
            else:out.append(('C',*w));ctrl=(w[2],w[3]);ex,ey=w[4],w[5]
            x,y=ex,ey
        last=up
        if len(out)>PARTS*2:raise ValueError('This path is too long.')
    return tuple(out)
def drawing(v,bad):
    """Check a path of the language: path data or a list of points."""
    if type(v)==str:
        if not 1<=len(v)<=LIMIT:bad(f'use path data of up to {LIMIT} letters.')
        try:segments(v)
        except ValueError as exc:bad(str(exc))
        return v
    if type(v) not in (list,tuple) or not 2<=len(v)<=5000 or any(type(q) not in (list,tuple) or len(q)!=2 or any(type(x) not in (int,float) or not abs(x)<=1e5 for x in q) for q in v):bad('use path data such as "M 0 0 L 100 0 Z", or a list of 2 to 5000 points (x, y).')
    return 'M'+' L'.join(f'{x:.6g} {y:.6g}' for x,y in v)
@lru_cache(256)
def outlines(d,count=128):
    """Each part of a path as evenly spaced points, for morphs and motion along a path."""
    out=[];now=[];close=False
    def end():
        nonlocal now,close
        if len(now)>1:
            p=np.array(now,float)
            if close:p=np.concatenate([p,p[:1]])
            s=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(p,axis=0).T))]);u=np.linspace(0,max(s[-1],1e-9),count);out.append((np.stack([np.interp(u,s,p[:,0]),np.interp(u,s,p[:,1])],1),close,float(s[-1])))
        now=[];close=False
    for s in segments(d):
        if s[0]=='M':end();now=[(s[1],s[2])]
        elif s[0]=='L':now=now or [start];now.append((s[1],s[2]))
        elif s[0]=='C':
            now=now or [start];a=np.array(now[-1]);b,c,e=np.array(s[1:]).reshape(3,2);t=np.linspace(0,1,17)[1:,None];now+=list(map(tuple,(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*e))
        else:
            start=now[0] if now else (0,0);close=True;end()
    end();return tuple(out)
def area(p):return float(np.dot(p[:,0],np.roll(p[:,1],-1))-np.dot(p[:,1],np.roll(p[:,0],-1)))/2
@lru_cache(128)
def pairs(a,b):
    """Matching points of two paths. Parts that one side lacks grow out of a point."""
    x,y=list(outlines(a)),list(outlines(b));n=max(len(x),len(y));out=[]
    for i in range(n):
        p=x[i] if i<len(x) else None;q=y[i] if i<len(y) else None
        if p is None:p=(np.repeat(q[0].mean(0)[None],len(q[0]),0),q[1],0.)
        if q is None:q=(np.repeat(p[0].mean(0)[None],len(p[0]),0),p[1],0.)
        u,v=p[0],q[0]
        if p[1] and q[1]:
            if area(u)*area(v)<0:v=v[::-1]
            # The turn that moves the points least keeps the morph calm.
            c=u-u.mean(0);e=v-v.mean(0);v=np.roll(v,-min(range(0,len(v),4),key=lambda k:float(((c-np.roll(e,-k,0))**2).sum())),0)
        out.append((u,v,p[1] and q[1]))
    return out
def morphed(a,b,k):return [(u+(v-u)*k,shut) for u,v,shut in pairs(a,b)]

# SVG ------------------------------------------------------------------------------
SIZE=5_000_000;NODES=20000
SHAPES={'path','rect','circle','ellipse','line','polyline','polygon','text'}
QUIET={'title','desc','metadata','defs','linearGradient','radialGradient','stop','style','clipPath','symbol','namedview'}
WORDS=dict(white='#ffffff',black='#000000',red='#ff0000',lime='#00ff00',green='#008000',blue='#0000ff',yellow='#ffff00',cyan='#00ffff',aqua='#00ffff',magenta='#ff00ff',gray='#808080',grey='#808080',silver='#c0c0c0',maroon='#800000',navy='#000080',olive='#808000',teal='#008080',purple='#800080',orange='#ffa500',pink='#ffc0cb',gold='#ffd700',brown='#a52a2a',tomato='#ff6347',coral='#ff7f50',indigo='#4b0082',violet='#ee82ee',crimson='#dc143c',salmon='#fa8072',khaki='#f0e68c',skyblue='#87ceeb',steelblue='#4682b4',lightgray='#d3d3d3',lightgrey='#d3d3d3',darkgray='#a9a9a9',whitesmoke='#f5f5f5')
def length(v,full=0.,default=0.):
    m=re.match(r'\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(px|pt|mm|cm|in|em|%)?',str(v or ''),re.I)
    if not m:return default
    n=float(m[1])*dict(px=1,pt=4/3,mm=96/25.4,cm=96/2.54,em=16).get((m[2] or 'px').lower(),96 if (m[2] or '').lower()=='in' else full/100)
    if not abs(n)<=1e6:raise ValueError('A size in this SVG is too large.')
    return n
def paint(v,current='#000000'):
    v=(v or '').strip().lower()
    if v in ('none','transparent',''):return None
    if v=='currentcolor':return current
    if re.fullmatch('#[0-9a-f]{3}',v):return '#'+''.join(c*2 for c in v[1:])
    if re.fullmatch('#[0-9a-f]{6}([0-9a-f]{2})?',v):return v[:7]
    m=re.match(r'rgba?\(([^)]*)\)',v)
    if m:
        try:c=[float(x.strip().rstrip('%'))*(2.55 if '%' in x else 1) for x in re.split(r'[ ,/]+',m[1].strip())[:3]];return '#%02x%02x%02x'%tuple(round(max(0,min(255,x))) for x in c)
        except (ValueError,TypeError):return '#000000'
    return WORDS.get(v,'#000000')
def matrix(text):
    M=np.eye(3)
    for name,args in re.findall(r'(\w+)\s*\(([^)]*)\)',text or '')[:50]:
        v=[float(x) for x in NUMBER.findall(args)];N=np.eye(3)
        if name=='matrix' and len(v)==6:N[:2]=[[v[0],v[2],v[4]],[v[1],v[3],v[5]]]
        elif name=='translate' and v:N[0,2],N[1,2]=v[0],v[1] if len(v)>1 else 0
        elif name=='scale' and v:N[0,0],N[1,1]=v[0],v[1] if len(v)>1 else v[0]
        elif name=='rotate' and v:
            a=math.radians(v[0]);N[:2,:2]=[[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]]
            if len(v)>2:c=np.array(v[1:3]);N[:2,2]=c-N[:2,:2]@c
        elif name=='skewX' and v:N[0,1]=math.tan(math.radians(v[0]))
        elif name=='skewY' and v:N[1,0]=math.tan(math.radians(v[0]))
        M=M@N
    if not np.isfinite(M).all() or np.abs(M).max()>1e7:raise ValueError('A transform in this SVG is not usable.')
    return M
def moved(d,M):
    """Path data after a transform."""
    f=lambda *v:' '.join(f'{x:.6g}' for x in (np.array(v).reshape(-1,2)@M[:2,:2].T+M[:2,2]).ravel())
    return ' '.join(s[0]+(f(*s[1:]) if len(s)>1 else '') for s in segments(d))
class Drawing:
    """The checked content of an SVG file: its size, plain shapes in order, and what was left out."""
    __slots__=('width','height','shapes','warnings')
def read_svg(data):
    """Read an SVG file as data. Nothing in it runs and nothing is loaded from elsewhere."""
    from xml.parsers import expat
    if isinstance(data,str):data=data.encode('utf8')
    if len(data)>SIZE:raise ValueError('This SVG is larger than 5 MB.')
    warn={};note=lambda t:warn.setdefault(t,None);root=[];stack=[];count=0
    p=expat.ParserCreate(namespace_separator='}')
    def refuse(*_):raise ValueError('This SVG defines entities. That is not allowed.')
    p.EntityDeclHandler=refuse;p.ExternalEntityRefHandler=refuse
    def begin(tag,attrs):
        nonlocal count
        count+=1
        if count>NODES or len(stack)>60:raise ValueError(f'This SVG is too complex. At most {NODES} elements and 60 levels.')
        tag=tag.split('}')[-1];node=dict(tag=tag,a={k.split('}')[-1]:v for k,v in attrs.items()},kids=[],text='')
        if any(k.lower().startswith('on') for k in node['a']):note('Scripts were removed.')
        (stack[-1]['kids'] if stack else root).append(node);stack.append(node)
    def finish(_):stack.pop()
    def chars(t):
        if stack and len(stack[-1]['text'])<20000:stack[-1]['text']+=t
    p.StartElementHandler=begin;p.EndElementHandler=finish;p.CharacterDataHandler=chars
    try:p.Parse(data,True)
    except expat.ExpatError as exc:raise ValueError(f'This is not a valid SVG file (line {exc.lineno}).') from None
    if not root or root[0]['tag']!='svg':raise ValueError('This is not an SVG file.')
    top=root[0];box=[float(v) for v in NUMBER.findall(top['a'].get('viewBox',''))];w,h=length(top['a'].get('width'),box[2] if len(box)==4 else 300,0),length(top['a'].get('height'),box[3] if len(box)==4 else 150,0)
    if len(box)!=4 or box[2]<=0 or box[3]<=0:box=[0,0,w or 300,h or 150]
    ids={};rules=[]
    def index(n):
        if n['a'].get('id'):ids[n['a']['id']]=n
        if n['tag']=='style':
            if '@import' in n['text'] or 'url(' in n['text']:note('Styles from other files were left out.')
            for names,body in re.findall(r'([^{}]+)\{([^{}]*)\}',re.sub(r'/\*.*?\*/','',n['text'],flags=re.S))[:2000]:
                for s in names.split(','):
                    s=s.strip()
                    if re.fullmatch(r'[.#]?[\w-]+',s):rules.append((s,styles(body)))
                    elif s:note('Some style rules are not supported.')
        for k in n['kids']:index(k)
    styles=lambda t:{k.strip().lower():v.strip() for k,v in (x.split(':',1) for x in t.split(';') if ':' in x)}
    index(top);out=[];KEEP=('fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','stroke-dasharray','fill-opacity','stroke-opacity','fill-rule','font-size','font-family','font-weight','text-anchor','color')
    def gradient(ref,fill):
        """Two colors of a gradient, its kind and its angle."""
        n=ids.get(ref);seen=0;stops=[];first=n
        while n is not None and seen<6:
            stops=[k for k in n['kids'] if k['tag']=='stop'];seen+=1;link=n['a'].get('href','')
            if stops or not link.startswith('#'):break
            n=ids.get(link[1:])
        if first is None or not stops:note('A fill was not found.');return fill
        look=lambda s:paint(styles(s['a'].get('style','')).get('stop-color',s['a'].get('stop-color','#000')))
        if len(stops)>2:note('Gradients keep their first and last color.')
        a=first['a'];q=[length(a.get(k),1,d) if '%' in str(a.get(k,'')) else length(a.get(k),1,d) for k,d in (('x1',0),('y1',0),('x2',1),('y2',0))];return dict(first=look(stops[0]) or '#000000',last=look(stops[-1]) or '#000000',kind='radial' if first['tag']=='radialGradient' else 'linear',angle=round(math.degrees(math.atan2(q[3]-q[1],q[2]-q[0])),2))
    def walk(n,M,style,opacity,level=0):
        tag,a=n['tag'],n['a']
        if level>60 or len(out)>NODES:raise ValueError('This SVG is too complex.')
        if tag in ('script','foreignObject','animate','animateTransform','animateMotion','set','iframe','audio','video'):note({'script':'Scripts were removed.'}.get(tag,'Animations of the file were left out.' if tag.startswith(('anim','set')) else f'{tag} was left out.'));return
        if tag=='image':note('Pictures inside of the file were left out. Add them as pictures.');return
        if tag in ('filter','mask','pattern','marker'):note(f'{tag} is not supported.');return
        mine={k:a[k] for k in (*KEEP,'opacity','display','visibility') if k in a}
        for s,r in rules:
            if s==tag or s[0]=='.' and s[1:] in a.get('class','').split() or s[0]=='#' and s[1:]==a.get('id'):mine|=r
        mine|=styles(a.get('style',''))
        if mine.get('display')=='none' or mine.get('visibility')=='hidden':return
        for k,t in (('filter','Filters are not supported.'),('mask','Masks are not supported.'),('clip-path','Clip paths are not supported.')):
            if k in a or k in mine:note(t)
        style=style|{k:v for k,v in mine.items() if k in KEEP and v!='inherit'};opacity*=max(0,min(1,length(mine.get('opacity','1'),1,1)));M=M@matrix(a.get('transform'))
        if tag=='use':
            link=a.get('href','')
            if not link.startswith('#'):note('Links to other files were left out.');return
            k=ids.get(link[1:])
            if k is None:return
            N=np.eye(3);N[0,2],N[1,2]=length(a.get('x')),length(a.get('y'))
            for q in (k['kids'] if k['tag']=='symbol' else [k]):walk(q,M@N,style,opacity,level+4)
            return
        if tag in ('g','svg','a','switch'):
            for k in n['kids']:walk(k,M,style,opacity,level+1)
            return
        if tag in QUIET:return
        if tag not in SHAPES:note(f'{tag} is not supported.');return
        g=lambda k,full=0:length(a.get(k),full);d=None;W,H=box[2],box[3]
        if tag=='path':d=a.get('d','').strip()
        elif tag=='rect':
            x,y,w,h=g('x',W),g('y',H),g('width',W),g('height',H);rx,ry=g('rx',W),g('ry',H);rx,ry=min(rx or ry,w/2),min(ry or rx,h/2)
            if w>0 and h>0:d=f'M{x} {y}h{w}v{h}h{-w}z' if not rx else f'M{x+rx} {y}h{w-2*rx}a{rx} {ry} 0 0 1 {rx} {ry}v{h-2*ry}a{rx} {ry} 0 0 1 {-rx} {ry}h{2*rx-w}a{rx} {ry} 0 0 1 {-rx} {-ry}v{2*ry-h}a{rx} {ry} 0 0 1 {rx} {-ry}z'
        elif tag in ('circle','ellipse'):
            x,y=g('cx',W),g('cy',H);rx,ry=(g('r',W),)*2 if tag=='circle' else (g('rx',W),g('ry',H))
            if rx>0 and ry>0:d=f'M{x-rx} {y}a{rx} {ry} 0 1 1 {2*rx} 0a{rx} {ry} 0 1 1 {-2*rx} 0z'
        elif tag=='line':d=f"M{g('x1',W)} {g('y1',H)}L{g('x2',W)} {g('y2',H)}"
        elif tag in ('polyline','polygon'):
            v=NUMBER.findall(a.get('points',''))
            if len(v)>=4:d='M'+' L'.join(f'{v[i]} {v[i+1]}' for i in range(0,len(v)-1,2))+('Z' if tag=='polygon' else '')
        fill=style.get('fill','#000000');ref=re.match(r'\s*url\(\s*["\']?#([^"\')]+)',fill);shape=dict(opacity=round(opacity,4));now=style.get('color','#000000')
        if fill.strip().startswith('url(') and not ref:note('Links to other files were left out.');fill='none'
        if ref:shape['gradient']=gradient(ref[1],None);fill=(shape['gradient'] or {}).get('first')
        else:fill=paint(fill,paint(now) or '#000000')
        shape['fill']=fill;shape['fill_opacity']=max(0,min(1,length(style.get('fill-opacity','1'),1,1)));stroke=style.get('stroke','none')
        if 'url(' in stroke:ref=re.search(r'#([^"\')]+)',stroke);q=gradient(ref[1],None) if ref else None;stroke=q['first'] if q else 'none'
        k=math.sqrt(abs(np.linalg.det(M[:2,:2])));shape['stroke']=paint(stroke,paint(now) or '#000000');shape['stroke_width']=length(style.get('stroke-width','1'),W,1)*k if shape['stroke'] else 0;shape['cap']=style.get('stroke-linecap','butt');shape['join']=style.get('stroke-linejoin','miter');shape['rule']=style.get('fill-rule','nonzero')
        dash=[length(x) for x in re.split(r'[ ,]+',style.get('stroke-dasharray','none').strip()) if NUMBER.match(x)];shape['dash']=tuple([v*k for v in (dash if len(dash)%2==0 else dash*2)][:16])
        if a.get('id'):shape['name']=re.sub(r'[^\w -]','',a['id'])[:40]
        if tag=='text':
            words=''.join([n['text'],*(k['text'] for k in n['kids'] if k['tag']=='tspan')]).strip()
            if words:q=M@np.array([g('x',W),g('y',H),1]);out.append(shape|dict(text=re.sub(r'\s+',' ',words)[:400],x=float(q[0]),y=float(q[1]),size=length(style.get('font-size','16'),16,16)*k,font=style.get('font-family','').split(',')[0].strip(' "\'')[:60],bold=style.get('font-weight','') in ('bold','600','700','800','900'),anchor=style.get('text-anchor','start')));note('Text keeps its words. Its font must be installed.')
            return
        if not d:return
        try:shape['d']=moved(d,M)
        except ValueError as exc:note('A path was left out: '+str(exc));return
        out.append(shape)
    base=np.eye(3);base[0,2],base[1,2]=-box[0],-box[1]
    for k in top['kids']:walk(k,base,dict(),1.)
    r=Drawing();r.width,r.height=box[2],box[3];r.shapes=out;r.warnings=list(warn);return r
@lru_cache(16)
def _load(path,stamp):
    with open(path,'rb') as f:return read_svg(f.read(SIZE+1))
def load_svg(path):
    import os
    st=os.stat(path)
    if st.st_size>SIZE:raise ValueError('This SVG is larger than 5 MB.')
    return _load(path,st.st_mtime_ns)
def to_text(svg,name='drawing',width=None,x=None,y=None):
    """The drawing as lines of the 2D language, so that every part can be edited and animated."""
    k=(width or svg.width)/svg.width;q=lambda t:json.dumps(str(t),ensure_ascii=False);rows=[f'with group({q(name)}, position=({x if x is not None else 0:g}, {y if y is not None else 0:g}), scale={k:.5g}):']
    for s in svg.shapes:
        a=[]
        if 'text' in s:a+=[q(s['text']),f"size={s['size']:.4g}",f"position=({s['x']:.5g}, {s['y']:.5g})",'align='+q(dict(start='left',middle='center',end='right').get(s['anchor'],'left')),'base=True']+([f"font={q(s['font'])}"] if s['font'] else [])+(['weight=700'] if s['bold'] else [])
        else:a.append(q(s['d']))
        if s.get('name'):a.append(f"name={q(s['name'])}")
        a.append(f"fill={q(s['fill'])}" if s['fill'] else 'fill=None');g=s.get('gradient')
        if g:a+=[f"fill2={q(g['last'])}",f"gradient={q(g['kind'])}",f"angle={g['angle']:g}"]
        if s['stroke'] and s['stroke_width']:a+=[f"stroke={q(s['stroke'])}",f"stroke_width={s['stroke_width']:.4g}"]+([f"cap={q(s['cap'])}"] if s['cap'] in ('round','square') else [])+([f"join={q(s['join'])}"] if s['join'] in ('round','bevel') else [])
        o=s['opacity']*(s['fill_opacity'] if s['fill'] else 1)
        if o<1:a.append(f'opacity={o:.3g}')
        rows.append(f"    {'text' if 'text' in s else 'path'}({', '.join(a)})")
    if len(rows)<2:raise ValueError('This SVG has no shapes that can be used.')
    return '\n'.join(rows)
