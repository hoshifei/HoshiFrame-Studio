"""Single discoverable catalog. No executable plug-ins or command strings."""
from .effects import NAMES as ONE_AMOUNT
from . import fx
from .shaders import starter
from .visual import GROUPS
from .transitions import NAMES as TRANSITIONS
from .dsp import AUDIO
from .describe import INFO,FILTERS

def describe(name):
    if name in TRANSITIONS:
        return dict(kind='transition',category='Transitions',default=12 if name!='Shader transition' else 24,unit='frames',minimum=2,maximum=600,renderer='RGB pair',keys=False)
    if name in AUDIO:
        return dict(kind='audio_fx',category='Sound',default=55,unit='%',minimum=0,maximum=100,renderer='48 kHz stereo',keys=False)
    entrance=name.endswith(' in')
    category={'Custom shader':'Shaders','Motion blur':'Optics','Color adjust':'Grade','Gradient':'Light','Atmosphere':'Light'}.get(name) or next((k for k,v in GROUPS.items() if name in v),'Entrances' if entrance else 'Essentials')
    return dict(kind='effects',category=category,default=15 if entrance else 65,unit='frames' if entrance else '%',minimum=0,maximum=100,renderer='SDR',keys=not entrance)
VERSION=2
VISUAL=(*ONE_AMOUNT,*fx.NEW)
REGISTRY={n:dict(describe(n),about=INFO.get(n,''),**({'params':fx.SPEC[n],'default':100} if n in fx.SPEC else {})) for n in (*VISUAL,*TRANSITIONS,*AUDIO)}
def is_filter(name):
    return name in FILTERS or REGISTRY[name]['category']=='Grade'
def action(p,clip_id,name):
    meta=REGISTRY[name]
    kind=meta['kind']
    c=next((c for c in p['clips'] if c['id']==clip_id),None)
    if not c:raise ValueError('Select a clip')
    if kind=='transition':
        return dict(action=kind,id=clip_id,config=dict(name=name,frames=meta['default'],align='center',soft=10,ease=True,reverse=False)|starter(name))
    return dict(action=kind,id=clip_id,items=c.get(kind,[])+[fx.item(name) if name in fx.SPEC else dict(name=name,amount=meta['default'],enabled=True)])
