"""Change frame size, shape and frame rate of a project without losing edits."""
import math
from pathlib import Path
from . import timing
from .project import clone,validate,end
from .transform import KEYABLE

PRESETS={'YouTube 1080p':(1920,1080),'YouTube 4K':(3840,2160),'Instagram Reels':(1080,1920),'TikTok':(1080,1920),'YouTube Shorts':(1080,1920),
    'Portrait 4:5':(1080,1350),'Square':(1080,1080),'Cinematic widescreen':(2560,1080)}
POLICIES={'preserve':'Keep every size in pixels and the distance from the center','fit':'Scale the whole picture until it fits inside the new frame','fill':'Scale the whole picture until it covers the new frame','adapt':'Backgrounds cover the new frame, other items keep their relative place'}
TIMINGS={'time':'Everything stays at the same second','frames':'Everything stays at the same frame number'}
RATES={'23.976':(24,True),'29.97':(30,True),'59.94':(60,True),'119.88':(120,True)}

def parse_rate(v):
    """Frame rate as shown to people. Returns the whole rate and the 1000/1001 flag."""
    text=f'{float(v):.6g}'
    if text in RATES:return RATES[text]
    if abs(float(v)-24000/1001)<.002:return 24,True
    if not float(v).is_integer() or not 1<=float(v)<=120:raise ValueError('Frame rate must be a whole number from 1 to 120, or 23.976, 29.97, 59.94.')
    return int(float(v)),False
def aspect(w,h):
    names={(16,9):'16:9',(9,16):'9:16',(1,1):'1:1',(4,5):'4:5',(4,3):'4:3',(3,4):'3:4'};g=math.gcd(w,h);a,b=w//g,h//g
    return names.get((a,b)) or (f'{a}:{b}' if max(a,b)<=32 else f'{w/h:.2f}:1' if w>h else f'1:{h/w:.2f}')

def tidy(v,low,high):
    """Whole numbers stay whole. Everything stays inside the field limits."""
    v=min(high,max(low,v));r=round(v,2);return int(r) if float(r).is_integer() else r

def resize_layers(p,W,H,w,h,policy):
    from .art import FIELDS
    from .motion import EXTRA
    s=1. if policy=='preserve' else max(w/W,h/H) if policy=='fill' else min(w/W,h/H)
    short=s*min(W,H)/min(w,h);tall=s*H/h
    ids={v['id'] for v in p.get('layers',[])}
    for v in p.get('layers',[]):
        cover=policy=='adapt' and not v.get('parent') and v['width']>=960 and v['height']>=960 and v['kind'] not in ('Camera','Adjustment')
        own=policy=='adapt' and v.get('parent') not in ids
        across=lambda n,k:500+(n-500)*k
        maps=dict(x=(lambda n:n) if own else lambda n:across(n,s*W/w),y=(lambda n:n) if own else lambda n:across(n,s*H/h))
        if v['kind']=='Camera':maps={k:maps[k] for k in ('x','y')}
        elif v['kind']!='Group':
            if not cover:maps.update(width=lambda n:n*s*W/w,height=lambda n:n*s*H/h)
            maps.update(size=lambda n:n*tall,**{k:(lambda n:n*short) for k in ('shadow_blur','shadow_x','shadow_y','glow_size','border')})
        for k,fn in maps.items():
            low,high=(FIELDS|EXTRA)[k][:2]
            if k in v:v[k]=tidy(fn(v[k]),low,high)
            if v['keys'].get(k):v['keys'][k]={f:tidy(fn(n),low,high) for f,n in v['keys'][k].items()}
        if v['kind']=='Code':v['code']=dict(v['code'],size=max(8,min(120,round(v['code']['size']*short))))

def resize_clips(p,W,H,w,h,policy):
    for c in p['clips']:
        m=p['media'][c['media']];mw,mh=m.get('width'),m.get('height')
        if c['track'][0]!='V' or not mw or not mh:continue
        mode=c.get('fit','fit');pick=max if mode=='fill' else min
        old=1 if mode=='original' else pick(W/mw,H/mh);new=1 if mode=='original' else pick(w/mw,h/mh)
        covers=mw*old*c['scale']/100>=W-2 and mh*old*c['scale']/100>=H-2
        if policy=='adapt' and covers and not c.get('keys'):c['fit']='fill';c['xform']=1;continue
        s=1. if policy=='preserve' else max(w/W,h/H) if policy=='fill' else min(w/W,h/H);k=s*old/new;move=(w/W,h/H) if policy=='adapt' else (s,s)
        for name,factor in (('scale',k),('x',move[0]),('y',move[1])):
            low,high={'scale':(1,1000)}.get(name,(-20000,20000));fn=lambda n:tidy(n*factor,low,high)
            if name in c and abs(factor-1)>1e-9:c[name]=fn(c[name]);c['xform']=1
            if c.get('keys',{}).get(name):c['keys'][name]={f:fn(n) for f,n in c['keys'][name].items()}

def retime_body(b,k,media):
    """Move one sequence to another frame grid. Neighbors stay neighbors, because edges are rounded, not lengths."""
    r=lambda n:int(math.floor(n*k+.5))
    def span(v):a,z=r(v['at']),r(v['at']+v['length']);v['at'],v['length']=a,max(1,z-a)
    def keyed(items):return {str(r(int(f))):n for f,n in items.items()}
    for c in b['clips']:
        start=c['start'];span(c);limit=media[c['media']]['frames'];still=media[c['media']]['kind']=='image'
        c['start']=r(start)
        if c.get('timing'):
            a,n,m,*flags=c['timing'];a=min(r(a),limit-1);n=max(1,min(r(n),limit-a));c['start']=max(a,c['start']);c['timing']=[a,n,max(r(m),c['start']-a+c['length']),*flags]
        elif not still:c['start']=max(0,min(c['start'],limit-c['length']));c['length']=min(c['length'],limit)
        top=max(limit,c['start']+c['length'])-1
        for f in ('fadeIn','fadeOut'):c[f]=min(600,r(c[f]))
        if c.get('keys'):c['keys']={n:{str(min(top,int(f))):v for f,v in keyed(q).items()} for n,q in c['keys'].items()}
        if c.get('ease'):c['ease']={n:{f:e for f,e in keyed(q).items() if f in c['keys'].get(n,{})} for n,q in c['ease'].items()}
        for e in c.get('effects',[]):
            if e.get('keys'):e['keys']=keyed(e['keys'])
            if e.get('pkeys'):e['pkeys']={n:keyed(q) for n,q in e['pkeys'].items()}
            if e['name'].endswith(' in'):e['amount']=max(1,min(100,r(e['amount'])))
        if c.get('transition'):c['transition']['frames']=max(2,min(600,r(c['transition']['frames'])))
    for v in b.get('layers',[]):
        span(v)
        if v.get('offset'):v['offset']=r(v['offset'])
        v['keys']={n:keyed(q) for n,q in v['keys'].items()}
        if v.get('ease'):v['ease']={n:keyed(q) for n,q in v['ease'].items()}
        if v.get('shader',{}).get('pkeys'):v['shader']['pkeys']={n:keyed(q) for n,q in v['shader']['pkeys'].items()}
        if v.get('pose'):v['pose']={j:keyed(q) for j,q in v['pose'].items()}
    for v in b.get('tones',[]):span(v)
    for v in b.get('captions',[]):a,z=r(v['at']),r(v['stop']);v['at'],v['stop']=a,max(a+1,z)
    for name in ('markers','beats'):
        if b.get(name):b[name]=sorted({r(f) for f in b[name]})
    if b.get('cover') is not None:b['cover']=r(b['cover'])

def change(project,w=None,h=None,fps=None,policy='preserve',keep='time'):
    """A new validated project. The given one is not touched. Returns it with notes about anything that had to give."""
    if policy not in POLICIES or keep not in TIMINGS:raise ValueError('Choose '+', '.join(POLICIES)+' and time or frames.')
    p=clone(project);W,H=p['w'],p['h'];w,h=w or W,h or H;notes=[]
    if any(type(n)!=int or n%2 or not 64<=n<=4096 for n in (w,h)):raise ValueError('Width and height must be even whole numbers from 64 to 4096.')
    if (w,h)!=(W,H):
        resize_layers(p,W,H,w,h,policy);resize_clips(p,W,H,w,h,policy);p['w'],p['h']=w,h
    old=timing.rate(p);number,ntsc=parse_rate(fps) if fps else (p['fps'],bool(p.get('ntsc')))
    if (number,ntsc)!=(p['fps'],bool(p.get('ntsc'))):
        p['fps']=number;p['ntsc']=ntsc
        if not ntsc:p.pop('ntsc')
        k=timing.rate(p)/old;before=[(c['id'],c['length']) for c in p['clips']]
        for m in p['media'].values():m['frames']=max(1,round(m['frames']*k)) if m['kind']!='image' else round(5*timing.rate(p))
        for body in (p,*p.get('sequences',{}).values()):retime_body(body,k if keep=='time' else 1,p['media'])
        if keep=='frames':
            short=sum(c['length']<n for (_,n),c in zip(before,p['clips']))
            if short:notes.append(f'{short} clip(s) became shorter, because their files have fewer frames at this rate.')
    p['match_first']=False
    return validate(p),notes
