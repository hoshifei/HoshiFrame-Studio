"""The assets that come with HoshiFrame Studio. All of them are original and use its licence."""
import re
from . import scene_language as language,shaders,templates
from .art import make as layer
from .flat_templates import FLAT_TEMPLATES
from .fx import item
from .mockup import THEMES
from .motion import FORMAT
from .registry import REGISTRY
from .scene_templates import TEMPLATES
from .shader_library import EXAMPLES

ABOUT={'Glowing gem':'A crystal with dust, a good first scene','3D title':'A metal title that turns in','Perfume bottle':'A glass bottle on a mirror floor with soft light','Mountain valley':'Land with snow, clouds and air','Stage lights':'Three visible beams on a word','Nebula and star':'Glowing clouds in space','Glass and gems':'Clear and frosted glass, a diamond and glazed clay'}
EFFECTS={
'Dreamy glow':('Soft light for romantic or quiet pictures',[('Glow',dict()),('Bloom',dict()),('Color adjust',dict(exposure=.15,contrast=-8,temperature=8))],'soft wedding'),
'Old tape':('Shifted colors, noise and dark corners',[('RGB split',dict()),('Grain',dict()),('Vignette',dict())],'retro vhs'),
'Cinema night':('Cool, dark and grainy',[('Color adjust',dict(exposure=-.35,contrast=18,temperature=-22)),('Halation',dict()),('Grain',dict()),('Vignette',dict())],'film dark blue'),
'Warm afternoon':('Golden light from the side',[('Color adjust',dict(exposure=.1,contrast=8,temperature=28)),('Light leak',dict())],'summer sun'),
'Crisp product':('Clear colors and sharp edges',[('Color adjust',dict(contrast=14)),('Sharpen',dict())],'commercial clean')}
SOUNDS={
'Clear voice':('Removes rumble and sharp S sounds, then evens the level',[('High-pass',22),('De-esser',45),('Compressor',45)],'speech podcast narration'),
'Phone call':('Thin sound, as if from a telephone',[('High-pass',80),('Low-pass',75),('Distortion',12)],'radio telephone'),
'Large hall':('A wide room around the sound',[('Room reverb',55),('Stereo width',60)],'space echo'),
'Quiet background':('Darker sound that stays behind a voice',[('Low-pass',45),('Compressor',35)],'music bed ducking'),
'Safe and loud':('More level without clipping',[('Compressor',55),('Limiter',60)],'master loudness')}
PARTS={'Lighting':{
'Studio light':('A main light, a fill light and a rim light','shadows(3, softness=1.5)\nspot((-3.5, 4.5, 4), (0, 0.7, 0), "#fff1dd", 90, angle=34, width=0.7)\nspot((4, 3, 3), (0, 0.7, 0), "#b9ccff", 30, angle=40, width=1)\nspot((1.5, 4, -4), (0, 0.8, 0), "#ffffff", 70, angle=32)','portrait product three point'),
'Evening sun':('Low, warm light with long shadows','shadows(1, softness=1)\nsun((-1, -0.32, -0.35), "#ff9a55", 4)\nsun((0.6, -0.6, 0.4), "#5a6cff", 0.7, shadow=False)','sunset golden hour'),
'Neon pair':('Pink and blue light from both sides','shadows(2, softness=0.6)\nspot((-4, 2.5, 2), (0, 0.6, 0), "#ff3aa8", 90, angle=36)\nspot((4, 2.5, 2), (0, 0.6, 0), "#2f8bff", 90, angle=36)','cyber night club'),
'Moonlight':('Cold, quiet light from behind','shadows(1, softness=2)\nsun((0.5, -0.8, 0.7), "#9db8ff", 2)\nsun((-0.4, -0.7, -0.6), "#4a5a9a", 0.4, shadow=False)','night blue'),
'Light in the air':('Two visible beams from above','shadows(2, softness=1)\nspot((-3, 6, 0), (-0.6, 0, 0), "#fff0d8", 150, angle=16)\nspot((3, 6, 0), (0.8, 0, 0), "#c8dcff", 120, angle=16)\nhaze(density=0.05, noise=0.7, light=1.4, reach=20)','beam fog volumetric')},
'Cameras':{
'Slow circle':('Goes around the middle','camera(orbit((0, 1, 0), radius=6, speed=0.04, height=1.2), (0, 0.9, 0), fov=40)','orbit turn'),
'Push in':('Moves closer and slows down','camera(ramp(0, 5, (0, 2, 9), (0, 1.2, 4.5), "smooth"), (0, 0.9, 0), fov=40)','dolly zoom'),
'Hand held':('Small movements, as if someone held it','camera((0.4, 1.4, 5.5), (0, 0.9, 0), fov=42, shake=0.35)','documentary shake'),
'Crane up':('Rises and looks down','camera(ramp(0, 5, (0, 0.5, 6), (0, 6, 6.5), "smooth"), (0, 0.8, 0), fov=42)','boom'),
'Two views':('Glides from the front to the side','camera((0, 1.2, 6), (0, 0.9, 0), fov=40)\ncamera((5, 2.2, 2.5), (0, 0.9, 0), fov=40, start=2, blend=1.5)','switch glide')},
'Particles':{
'Gold dust':('Slow shining points','particles((0, 0.8, 0), rate=70, life=5, speed=0.12, spread=180, box=(7, 3.5, 4), gravity=0, size=0.025, colors=["#ffd98a", "#fff3d0", "#ffb14a"], brightness_vary=0.7, glow=3)','sparkle luxury'),
'Snowfall':('Soft flakes that sway','particles((0, 3.2, 0), rate=160, life=6, speed=0.9, direction=(0, -1, 0), spread=25, box=(12, 0.5, 8), gravity=0, turbulence=0.5, size=0.045, color="white", brightness_vary=0.5)','winter christmas'),
'Fireflies':('Few warm lights that wander','particles((0, 0.6, 0), rate=8, life=6, speed=0.25, spread=180, box=(7, 1.6, 4), gravity=0, turbulence=1.2, size=0.05, colors=["#d8ff7a", "#ffe07a"], glow=6)','night forest'),
'Fountain of sparks':('Bright sparks that fall back','particles((0, -0.9, 0), rate=260, life=1.6, speed=4.2, spread=16, gravity=-5, size=0.03, colors=["#fff1b8", "#ffb14a", "#ff6a3a"], glow=5)','fire new year'),
'Confetti':('Colored pieces from above','particles((0, 3.2, 0), rate=140, life=4.5, speed=1.2, direction=(0, -1, 0), spread=30, box=(9, 0.4, 5), gravity=-0.2, turbulence=0.8, size=0.07, colors=["#ff5a8a", "#ffd24a", "#4ad8ff", "#8f7bff", "#5affa0"])','party birthday'),
'Vortex':('Points that spin around the middle','particles((0, 0.6, 0), rate=320, life=3, speed=1.1, spread=180, gravity=0, vortex=4, size=0.03, colors=["#7af0ff", "#8f7bff", "#ff7ad0"], glow=4)','swirl magic portal')}}
LAVA='''// name: Lava
// about: Dark rock with glowing cracks
uniform float heat = 3.0; // 0 .. 10, Heat
uniform vec3 hot = vec3(1.0, 0.35, 0.05); // Hot color
vec4 surface(vec3 p, vec3 n, vec2 uv) {
    vec2 q = vec2(atan(p.x, p.z) * 2.0, p.y * 3.0);
    float c = cells(q * 2.0 + time * 0.1);
    float k = smoothstep(0.2, 0.02, abs(c - 0.55));
    height = c * 0.8; roughness = 0.85; emission = hot * k * heat;
    return vec4(vec3(0.05), 1.0);
}
'''
PEARL='''// name: Pearl
// about: Colors that change with the direction of view
uniform vec3 base = vec3(0.92, 0.88, 0.95); // Base color
uniform float shimmer = 0.55; // 0 .. 1, Shimmer
vec4 surface(vec3 p, vec3 n, vec2 uv) {
    float k = n.y * 0.6 + n.x * 0.4 + 0.08 * noise(p.xy * 6.0);
    vec3 c = palette(k, vec3(0.6), vec3(0.35), vec3(1.0), vec3(0.0, 0.33, 0.67));
    roughness = 0.22; metallic = 0.15;
    return vec4(mix(base, c, shimmer), 1.0);
}
'''
CIRCUIT='''// name: Circuit
// about: Glowing lines on a dark plate, with pulses that run along them
uniform vec3 glow = vec3(0.2, 0.9, 1.0); // Glow color
uniform float size = 6.0; // 1 .. 20, Lines
uniform float power = 2.5; // 0 .. 10, Brightness
vec4 surface(vec3 p, vec3 n, vec2 uv) {
    vec2 q = uv * vec2(2.0, 1.0) * size, i = floor(q), f = fract(q) - 0.5;
    float r = random(i), line = r < 0.5 ? abs(f.x) : abs(f.y), along = r < 0.5 ? q.y : q.x;
    float k = smoothstep(0.07, 0.03, line), dot_ = smoothstep(0.16, 0.12, length(f));
    float pulse = 0.35 + pow(fract(along * 0.5 - time * 0.4 + random(i.yx)), 6.0);
    emission = glow * max(k * pulse, dot_ * 0.8) * power; roughness = 0.45; metallic = 0.6; height = max(k, dot_) * 0.3;
    return vec4(vec3(0.03, 0.04, 0.07), 1.0);
}
'''
def composition(name,layers,fps=30):
    for i,v in enumerate(layers):v['id']=f'{i}'
    return dict(format=FORMAT,version=1,name=name,fps=fps,layers=layers)
def note(source):
    m=re.match(r'\s*#\s*([^.\n]{3,120})\.?',source);return m[1].strip() if m else ''
def make():
    from .library import describe,rebased
    out=[]
    def add(type,data,name,category,about='',tags=''):a=describe(type,data,name,category,about,tags.split(),'HoshiFrame Studio','Part of HoshiFrame Studio');out.append(a)
    for name,source in FLAT_TEMPLATES.items():name!='Empty' and add('layers',composition(name,[layer('2D Graphic',0,180,scene=source,name=name)]),name,'2D graphics',note(source),'motion graphic')
    for name,source in TEMPLATES.items():name!='Empty' and add('layers',composition(name,[layer('3D Scene',0,180,scene=source,name=name)]),name+(' 3D' if name in FLAT_TEMPLATES else ''),'3D scenes',ABOUT.get(name) or note(source),'scene')
    for name,source in EXAMPLES.items():
        s=shaders.read(source);code=dict(code=source,params={})
        if s.kind=='generator':add('layers',composition(name,[layer('Shader',0,180,shader=code,name=name)]),name,'Shader backgrounds',s.about,'shader background')
        elif s.kind=='effect':add('effects',dict(items=[dict(name='Custom shader',amount=100,enabled=True,**code)]),name,'Effects',s.about,'shader')
        elif s.kind=='transition':add('transition',dict(config=dict(name='Shader transition',frames=20,align='center',**code)),name,'Transitions',s.about,'shader')
    for name,(about,items,tags) in EFFECTS.items():add('effects',dict(items=[item(n,**v) for n,v in items]),name,'Effects',about,'look '+tags)
    for name,(about,items,tags) in SOUNDS.items():add('sound',dict(items=[dict(name=n,amount=v,enabled=True) for n,v in items]),name,'Audio presets',about,tags)
    from .scenes3d import hexed
    for name,props in language.LOOKS.items():add('material',dict(props={k:hexed(v) if k=='color' else v for k,v in props.items()},shader=None),name.capitalize(),'Materials','Material for 3D objects','surface')
    for source in (LAVA,PEARL,CIRCUIT):s=shaders.read(source);add('material',dict(props={},shader=dict(code=source,params={})),s.name,'Materials',s.about,'shader surface')
    for category,rows in PARTS.items():
        for name,(about,text,tags) in rows.items():add('part',dict(text=text,kind='3D Scene'),name,category,about,tags)
    for name,(about,_) in templates.TEMPLATES.items():
        if name in ('Terminal','Browser','Chat','Dashboard','Phone','Kinetic title','Lower third'):
            v=templates.build(name,{},30,180);add('layers',composition(name,rebased(v['layers'] if isinstance(v,dict) else v)),name if name!='Lower third' else 'Name and role','Titles' if name in ('Kinetic title','Lower third') else 'Motion graphics',about,'template')
    for theme in THEMES:v=templates.build('Code editor',dict(theme=theme),30,180);add('layers',composition(theme,rebased(v['layers'] if isinstance(v,dict) else v)),'Code: '+theme,'Code themes',f'A code window in the colors of {theme}','editor typing')
    return out
