"""3D scenes and 2D graphics for agents. Texts are worked out on a worker, and every change is an ordinary checked edit of the project."""
import re
from pathlib import Path
from engine import batch,scenes3d,scene_language as language
from engine.project import end
from engine.scene_language import SceneError,SCHEMA,SHAPES,API
from engine.timing import rate
from .desk import tool,LATER,reach,state,apply

EDITS=dict(source='source',append='source',patch='text, replace (text must be there once)',set='object, properties (a value starting with = is a formula, "=sin(t)*20")',key='object, property, frames [[seconds, value], ...], ease',delete='object',restore='revision',label='revision, note?, value? (seconds, a moment for code animation)',stages='frames [[seconds, revision], ...]: shows revisions one after another, empty removes it')
KIND={'scene_3d':'3D Scene','graphics_2d':'2D Graphic'}
def flat_guide(topic=''):
    from engine import flat
    from engine.flat_templates import FLAT_TEMPLATES
    if topic in flat.SCHEMA:return described(topic,flat.API,flat.SCHEMA)
    if topic in FLAT_TEMPLATES:return dict(template=topic,source=FLAT_TEMPLATES[topic])
    if topic=='functions':return dict(functions={k:' : '.join(v) for k,v in flat.API.items()},math=sorted(language.MATH))
    return dict(about='A 2D Graphic layer holds a short text in a safe, Python-like language for vector shapes, letters, charts and motion. It is sharp at every export size, transparent where nothing is drawn, and stays editable. (0, 0) is the top left corner, y points down, W and H are the size of the frame in units (1080 on the short side), cx and cy its middle, t is seconds since the start of the layer, duration its length. Any property that is not fixed takes a formula of t.',
        start='graphics_2d action=check first: it costs nothing and names the line of a mistake. Then create. Later use edit with small changes. Look at preview_range kind frame or strip.',arguments='Only the first arguments in a signature go by position. Everything else needs its name, such as fill="white".',
        shapes=sorted(flat.SCHEMA),templates=list(FLAT_TEMPLATES),eases=list(language.EASES),topics='functions, a template name, or an object kind such as text, path or group',edits=EDITS,limits=flat.LIMITS if hasattr(flat,'LIMITS') else dict(characters=language.SOURCE),files='action=file adds a picture for image("name") or an SVG drawing for svg("name"). Scripts, links and animations in an SVG are left out, and the result says so.',sound='action=listen measures the timeline sound below the layer. Then audio("bass") and the others are 0 to 1.',reuse='asset_library action=save keeps a finished graphic for other projects. Plain values at the top, such as title = "Sales", can then be changed on every use.')
def described(topic,api,schema):
    kind={'number':lambda s:[s['low'],s['high']],'vector':lambda s:'vector','color':lambda s:'color','choice':lambda s:list(s['choices']),'bool':lambda s:'bool'};return dict(kind=topic,signature=api.get(topic,('',''))[0],properties={k:dict(value=kind.get(s['type'],lambda s:s['type'])(s),default=scenes3d.simple(s['default']),**({'fixed':True} if s['still'] else {})) for k,s in schema[topic].items()},note='fixed properties cannot change over time')
def guide(topic=''):
    """Everything an agent needs to write scenes, in parts so that it stays small."""
    from engine.scene_templates import TEMPLATES
    if topic in SCHEMA:
        kind={'number':lambda s:[s['low'],s['high']],'vector':lambda s:'(x, y, z)','color':lambda s:'color','choice':lambda s:list(s['choices']),'bool':lambda s:'bool'};return dict(kind=topic,signature=API.get(topic,('',''))[0],properties={k:dict(value=kind.get(s['type'],lambda s:s['type'])(s),default=scenes3d.simple(s['default']),**({'fixed':True} if s['still'] else {})) for k,s in SCHEMA[topic].items()},note='fixed properties cannot change over time')
    if topic in TEMPLATES:return dict(template=topic,source=TEMPLATES[topic])
    if topic=='functions':return dict(functions={k:' : '.join(v) for k,v in API.items()},math=sorted(language.MATH))
    return dict(about='A 3D Scene layer holds a short text in a safe, Python-like language. It is drawn at the full size of the output with transparency, and it stays editable. y is up, the camera looks along -z, angles are degrees, t is seconds since the start of the layer. Any property that is not fixed takes a formula of t.',
        arguments='Only the first arguments in a signature go by position. Everything else needs its name, such as color="red".',ready='asset_library has materials, lights, cameras and particles to add with one operation. shaders makes surface patterns of your own.',start='scene_3d action=check first: it costs nothing and names the line of a mistake. Then create. Later use edit with small changes instead of sending the whole text again. Look at preview_range kind frame or strip.',
        shapes=sorted(SHAPES),lights=['ambient','sun','point','spot'],settings=sorted(['background','environment','fog','haze','shadows','occlusion','bloom','exposure','focus','shutter','vignette']),others=['camera','particles','land','cloud','group','copies','firework','stars'],materials=sorted(language.LOOKS),patterns=list(language.PATTERNS),eases=list(language.EASES),templates=list(TEMPLATES),
        topics='functions, a template name, or an object kind such as box, particles, camera or bloom',edits=EDITS,
        limits=dict(characters=language.SOURCE,objects=language.THINGS,triangles=12_000_000,particles=1_000_000,lights=8,calculation='6 seconds'),language='Assignments, for, while, if, def, lambda, lists, dicts and list comprehensions. No imports, files, network or classes. random() repeats for the same seed.',
        code_video='Add a Code layer over the same frames, then batch_operations layer sync id=code source=scene (types the text in time with the animation) or source=revisions (shows how it was made), scene=scene layer ID.',sound='action=listen measures the timeline sound below the layer. Then audio("bass") and the others are 0 to 1.',files='action=file adds a GLB, glTF, OBJ or picture by name for model("name") or texture="name".')
def layer(c,p=None):
    kind=KIND[c.req['tool']];key=str(c.get('layer') or '');v=next((v for v in (p or c.e.p).get('layers',[]) if v['id']==key and v['kind']==kind),None)
    if not v:have=[x['id'] for x in c.e.p.get('layers',[]) if x['kind']==kind];raise ValueError(f'layer is the ID of a {kind} layer. '+('This project has: '+', '.join(have) if have else 'There is none yet, use action create.'))
    return v
def summary(scene):return dict(totals=getattr(scene,'totals',None) or dict(objects=len(scene.things)),warnings=scene.warnings,markers=[[round(a,3),b] for a,b in scene.markers],printed=[str(n[1]) if isinstance(n,(tuple,list)) else str(n) for n in scene.notes[:20]])
def study(c,fn,then=None):
    """Work on the project as it is now, away from the interface thread."""
    c.e.background(fn,c.later(then or c.ok),failed=c.fail)
def changed(c,ops,title,extra=None):
    """Work edits out on the worker, then use them when nothing else changed the project."""
    c.live.current(c.client,c.req);p=c.e.p
    def work():
        q,info=batch.run(p,ops);out=info
        for v in q.get('layers',[]):
            if v['kind'] in scenes3d.KINDS and v not in p.get('layers',[]):
                out['scene']=summary(scenes3d.worked_out(v,q))|dict(layer=v['id'],revision=(v.get('revisions') or [dict(n=1)])[-1]['n'],changes=(v.get('revisions') or [{}])[-1].get('changes',[]))
        return q,out
    def use(r):
        if c.e.p is not p:raise ValueError('The timeline changed meanwhile. Read it again.')
        apply(c,r[0],r[1]|(extra or {}),title)
    study(c,work,use);return LATER
WRITES={'create','edit','listen','file'}
@tool('graphics_2d')
def graphics_2d(c):return scene_3d(c)
@tool('scene_3d')
def scene_3d(c):
    act=str(c.get('action','guide'));p=c.e.p;fps=rate(p);kind=KIND[c.req['tool']];flat=kind=='2D Graphic';word='a 2D graphic' if flat else 'a 3D scene'
    if act in WRITES:c.writes()
    if act=='guide':return (flat_guide if flat else guide)(str(c.get('topic') or ''))
    if act=='check':
        source=c.get('source');base=layer(c) if c.get('layer') else dict(kind=kind,length=c.get('length') or round(10*fps),width=1000,height=1000)
        if not isinstance(source,str):raise ValueError('check needs source.')
        def work():
            try:return dict(ok=True)|summary(scenes3d.worked_out(dict(base,scene=source),p))
            except SceneError as exc:return dict(ok=False,error=scenes3d.problem(exc))
        study(c,work);return LATER
    if act=='create':
        source=c.get('source')
        if c.get('template'):
            from engine.scene_templates import TEMPLATES
            from engine.flat_templates import FLAT_TEMPLATES
            TEMPLATES=FLAT_TEMPLATES if flat else TEMPLATES;source=TEMPLATES.get(str(c.get('template')))
            if not source:raise ValueError('Templates: '+', '.join(TEMPLATES))
        if not isinstance(source,str):raise ValueError('create needs source or template.')
        more=c.get('properties') or {}
        if not isinstance(more,dict) or 'scene' in more:raise ValueError('properties are layer properties such as name, x, y, width, height or opacity.')
        at=c.get('at',0);length=c.get('length') or max(1,(end(p)-at) if end(p)>at else round(6*fps));return changed(c,[dict(action='layer',mode='add',kind=kind,at=at,length=length,properties=dict(more,scene=source),**{'as':'scene'})],'Add '+word)
    v=layer(c)
    if act=='read':
        n=c.get('version');out=dict(layer=v['id'],name=v.get('name'),at=v['at'],length=v['length'],source=scenes3d.revision(v,n)['source'] if n else v['scene'],files={k:x['kind'] for k,x in v.get('assets',{}).items()},revisions=[{k:r[k] for k in ('n','note','by','changes','marker') if r.get(k) not in (None,[],'')} for r in v.get('revisions',[])[-25:]],stages=v.get('stages'),sound=bool(v.get('sound')));c.saw();return out
    if act=='objects':
        t=float(c.get('time') or 0);names=c.get('objects')
        def work():s=scenes3d.worked_out(v,p);return dict(time=t,duration=round(v['length']/fps,3),objects=scenes3d.listing(s,t,names or None,40 if names else 200))|summary(s)
        study(c,work,lambda r:(c.saw(),c.ok(r)));return LATER
    if act=='edit':
        edits=c.get('edits')
        if not isinstance(edits,list) or not 1<=len(edits)<=60 or not all(isinstance(x,dict) for x in edits):raise ValueError('edits is a list of 1–60 changes such as {"do":"set","object":"star","properties":{...}}.')
        if any(x.get('do') in ('sound','asset') for x in edits):raise ValueError('Use action listen or file for that.')
        return changed(c,[dict({k:x for k,x in e.items() if k!='by'},action='layer',mode='scene',id=v['id'],by=c.who,note=e.get('note') or c.get('note') or '') for e in edits],'Change '+word)
    if act=='listen':
        c.live.current(c.client,c.req)
        from coding_ui import measured
        def use(sound):
            if c.e.p is not p:raise ValueError('The timeline changed meanwhile. Read it again.')
            q,info=batch.run(p,[dict(action='layer',mode='scene',id=v['id'],do='sound',value=sound)]);apply(c,q,info|dict(bands=list(sound['bands']),peaks={k:round(max(x or [0])/255,2) for k,x in sound['bands'].items()}),'Measure the sound for '+word)
        study(c,lambda:measured(p,v),use);return LATER
    if act=='file':
        name,path=str(c.get('name') or ''),c.get('path')
        if path is None:return changed(c,[dict(action='layer',mode='scene',id=v['id'],do='asset',object=name,value=None)],'Remove a file from '+word)
        from .desk import local_media
        ending=Path(str(path)).suffix.lower();model=ending in scenes3d.FILES['model'];local_media(str(path),model,svg=flat and ending=='.svg');name=name or re.sub(r'[^\w .-]','',Path(path).stem)[:50]
        facts=dict(use=f'model("{name}")' if model else f'svg("{name}")' if ending=='.svg' else f'image("{name}")' if flat else f'texture="{name}"')
        def go():
            if model and ending!='.obj':
                from engine.scene_motion import about
                try:facts.update({k:x for k,x in about(str(path)).items() if x})
                except (SceneError,ValueError,OSError):pass      # The edit itself reports a damaged file.
            if ending=='.svg':
                from engine.flat_shapes import read_svg
                notes=read_svg(Path(path).read_text('utf8',errors='replace')).warnings
                if notes:facts['left_out']=list(notes)
            changed(c,[dict(action='layer',mode='scene',id=v['id'],do='asset',object=name,value=str(path))],'Add a file to '+word,facts)
        reach(c,[str(path)],True,go,'Add a file',f'{c.who} wants to use {Path(path).name} in {word}.');return LATER
    raise ValueError('action is guide, check, create, read, objects, edit, listen or file.')
