"""Typing that follows sound. Lines of text get start and end times, and the typing speed follows from them."""
import bisect
from . import mockup
from .timing import rate

FASTEST=30 # Characters per second that still look like typing and can be followed.
SOURCES=('scene','revisions','lines','beats','bars','markers','captions')
def seconds(v,f,fps):
    """Typing time of a layer at a sequence frame, and back."""
    return (f-v['at']+v.get('offset',0))/fps*v['speed']/100
def frame(v,t,fps):return round(v['at']-v.get('offset',0)+t*fps*100/v['speed'])
def split(text):return [r for r in text.split('\n') if r.strip()]
def written(c):
    """Lines that a code layer types, also when it already has timed steps."""
    typed=[s['text'].lstrip('\n') for s in c['script'] if s['do']=='type'];return typed or split(c['text'])
def events(p,v,source,every=1):
    a,b=v['at'],v['at']+v['length'];beats=p.get('beats',[]);found={'beats':beats[::max(1,every)],'bars':beats[::4*max(1,every)],'markers':p['markers'][::max(1,every)]}[source];return [f for f in found if a<=f<b]
def sync(p,v,op):
    """Write timed steps into a code layer. Times in op are sequence frames."""
    if v['kind']!='Code':raise ValueError('Synced typing needs a Code layer.')
    if not v['speed']:raise ValueError('This layer has speed 0. Set its speed first.')
    fps=rate(p);end=v['at']+v['length'];source=op.get('source','lines');c=mockup.default(**mockup.opened(mockup.text_of(v['code'])))
    if source not in SOURCES:raise ValueError('source is '+', '.join(SOURCES)+'.')
    chosen=next((x for x in p['layers'] if x['id']==op.get('scene')),None)
    if source=='revisions' or source=='scene' and chosen and chosen['kind'] in ('3D Scene','2D Graphic'):return follow(p,v,op,chosen,c,fps)
    if source=='scene':
        from .procedural import typing_lines
        scene=next((x for x in p['layers'] if x['id']==op.get('scene') and x['kind']=='Procedural 3D'),None)
        if not scene or scene['speed']!=100 or scene.get('offset') or scene['keys'].get('speed'):raise ValueError('Use an untrimmed Procedural 3D layer at normal speed.')
        if v['keys'].get('speed') or op.get('snap'):raise ValueError('Disable speed keys and beat snapping for exact sync.')
        rows=typing_lines(scene['scene'],scene['at'],fps,c['typing']['speed'])
        if rows[-1]['stop']>min(end,scene['at']+scene['length']):raise ValueError('Extend the scene and code layers to cover the last event.')
    elif source=='lines':rows=op.get('lines')
    elif source=='captions':rows=[dict(text=op.get('format','{text}').replace('{text}',cue['text']),at=cue['at'],stop=cue['stop']) for cue in p.get('captions',[]) if v['at']<=cue['at']<end]
    else:
        texts=written(c);marks=events(p,v,source,op.get('every',1))
        if len(marks)<len(texts):raise ValueError(f'The layer has {len(texts)} lines but only {len(marks)} {source} lie inside it. Use fewer lines, a smaller every or a longer layer.')
        marks=marks[:len(texts)+1]+[end];rows=[dict(text=t,at=marks[i],stop=marks[i+1]) for i,t in enumerate(texts)]
    if not isinstance(rows,list) or not 1<=len(rows)<=250:raise ValueError('Give 1–250 lines with text and at.' if source=='lines' else 'There is nothing to follow inside this layer.')
    near=op.get('snap',0);beats=p.get('beats',[])
    if type(near)!=int or not 0<=near<=60:raise ValueError('snap is 0–60 frames.')
    def snapped(f):
        i=bisect.bisect_left(beats,f);best=min(beats[max(0,i-1):i+1],key=lambda b:abs(b-f),default=f);return best if abs(best-f)<=near else f
    script=[];rows=[dict(r) if isinstance(r,dict) else {} for r in rows]
    for r in rows:
        if set(r)-{'text','at','stop','typo','emphasis','indent'} or not isinstance(r.get('text'),str) or not r['text'] or type(r.get('at'))!=int or r.get('stop') is not None and type(r['stop'])!=int:raise ValueError('A line has text, at and optional stop, typo, emphasis and indent. at and stop are whole sequence frames.')
        if type(r.get('indent',0))!=int or not 0<=r.get('indent',0)<=40:raise ValueError('indent is 0–40 spaces.')
        r['at']=snapped(r['at']) if near else r['at']
    rows.sort(key=lambda r:r['at'])
    for i,r in enumerate(rows):
        after=rows[i+1]['at'] if i+1<len(rows) else end
        if not v['at']<=r['at']<end:raise ValueError(f"Line {i} starts at frame {r['at']}. The layer covers {v['at']} to {end-1}.")
        if r['at']==after:raise ValueError(f"Lines {i} and {i+1} start on the same frame {after}.")
        natural=max(2,round(len(r['text'])/c['typing']['speed']*fps*100/v['speed']));stop=min(r['stop'] if r.get('stop') is not None else r['at']+natural,after)
        if stop<=r['at']:raise ValueError(f'Line {i} ends before it starts.')
        step=dict(do='type',text=('\n' if i or c['text'] and op.get('keep') else '')+' '*r.get('indent',0)+r['text'],at=round(max(0,seconds(v,r['at'],fps)),3),until=round(max(0,seconds(v,stop,fps)),3))
        for k in ('typo','emphasis'):
            if r.get(k):step[k]=r[k]
        script.append(step)
    c['script']=script;c['text']=c['text'] if op.get('keep') else '';c['typing']['start']=0.
    if c['typing']['by']=='none':c['typing']['by']='character'
    mockup.check(c);v['code']=c
def follow(p,v,op,scene,c,fps):
    """Type the text of a 3D scene in time with it, or show how its revisions came about."""
    from .scenes3d import code_layer
    if not scene:raise ValueError('Choose a 3D Scene or 2D Graphic layer.')
    if v['keys'].get('speed') or op.get('snap') or op.get('keep'):raise ValueError('Exact sync works without speed keys, snap and keep.')
    script,stages=code_layer(p,scene['id'],op);when=lambda t:round(max(0,seconds(v,scene['at']-scene.get('offset',0)+t*fps,fps)),3)
    last=max(s.get('until',s.get('at',0)) for s in script)
    if scene['at']-scene.get('offset',0)+last*fps>v['at']+v['length']+1 or v['at']>scene['at']+1:raise ValueError('The Code layer must cover the time of the scene.')
    for s in script:
        for k in ('at','until'):
            if k in s:s[k]=when(s[k])
    c.update(script=script,text='',language='Python');c['typing']['start']=0.
    if c['typing']['by']=='none':c['typing']['by']='character'
    mockup.check(c);v['code']=c;scene.pop('stages',None)
    if stages:scene['stages']=stages
def lane(v,fps):
    """What the typing row shows: (start, stop, text, characters per second, index in the script)."""
    out=[]
    for s in mockup.compile(mockup.text_of(v['code']))[0]:
        if s['do'] in ('type','command') and s.get('parts') and 'part' not in s or s.get('part')==0:out.append((frame(v,s['start'],fps),max(frame(v,s['start'],fps)+1,frame(v,s['finish'],fps)),s['whole'].strip('\n'),s['pace'],s['index']))
    return out
def notes(v):
    """Warnings about lines that cannot be typed in their time."""
    out=[]
    for s in mockup.compile(mockup.text_of(v['code']))[0]:
        if s['do']!='type' or s.get('part',0) or 'until' not in s:continue
        t=s['whole'].strip()[:30]
        if s['pace']>FASTEST:out.append(dict(code='typing_too_fast',id=v['id'],message=f"“{t}” needs {s['pace']:.0f} characters per second. About {FASTEST} still looks like typing. Shorten it or give it more time."))
        if s['start']>s.get('at',s['start'])+.08:out.append(dict(code='typing_late',id=v['id'],message=f"“{t}” starts {s['start']-s['at']:.1f} s late, because the line before it is still typed."))
    return out
