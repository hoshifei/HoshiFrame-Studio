"""Small descriptions without source paths, model blobs or embedded LUT values."""
from engine.registry import REGISTRY,VERSION
from engine import art,synth,motion
from engine.grading import node
from engine.tracks import tracks
from engine.project import end

def catalog(topic):
    result=dict(version=VERSION)
    if topic=='capabilities':
        return result|dict(workflow=['get_application_status','create_project or open_project','import_media','analyze_audio, transcribe_audio','production start','batch_operations','preview_range, check_project','production review','save_project','export_project, background_jobs'],
            areas={'project':'create_project open_project list_projects project_settings save_project project_checkpoints','media':'import_media list_media manage_media','read':'project_context inspect_timeline inspect_scene inspect_items find_captions','create':'asset_library first (ready graphics, scenes, titles, code windows, effects, materials, lights, cameras, particles), graphics_2d (vector graphics, charts, titles from code), scene_3d (3D scenes from code), shaders (own effects, backgrounds, transitions, materials)','edit':'batch_operations (all timeline, layer, effect, keyframe, caption, track and mixer edits) preview_edits undo redo','sound':'analyze_audio transcribe_audio detect_beats detect_silence generate_narration','scenes':'find_scenes','look':'preview_range get_contact_sheets analyze_timeline check_project','window':'playback (also measures shown and dropped pictures) workspace live_agents set_current_task production','output':'export_project background_jobs'},
            units='Times are whole sequence frames unless named seconds. Layers use 0–1000 of the frame for position and size. Clip x and y are pixels from the center. Fractions are allowed except for frames.',
            never='Deleting or overwriting files, publishing, installing, unlocking tracks. Folders outside the allowed ones ask the user once.')
    if topic=='operations':
        from engine.batch import OPS,LAYER
        return result|dict(operations={k:' | '.join(x for x in ('needs '+a,b and 'optional '+b,c) if x) for k,(a,b,c) in OPS.items()},layer_modes=LAYER,references='"as":"title" names a new object, "$title" uses it later in the same batch. "$name.audio" is the linked sound of an appended video.')
    if topic=='analysis':
        from engine.listen import FEATURES
        return result|dict(features=list(FEATURES),targets='clip ID, media ID or timeline',range='up to 30 minutes',confidence='0–1. Tempo, bars and voice are estimates. Bars assume four beats.',words='Whisper Base on this computer. Weak on songs with loud music.',missing=['separating voice from music','recognizing speakers','chords'])
    if topic=='preview':return result|dict(kinds={'frame':'one frame','strip':'evenly spaced frames in one row, good for motion','sheet':'overview of a range','video':'MP4 with sound, up to 60 s, any fps, quality as in export'},advice='Use check_project first. It costs no image tokens.')
    if topic=='projects':
        from engine.format import PRESETS,POLICIES,TIMINGS,RATES
        return result|dict(presets=PRESETS,policies=POLICIES,timing=TIMINGS,size='even, 64–4096',fps=['1–120',*RATES])
    if topic=='export':
        from engine.exporting import QUALITY
        from engine import formats
        return result|dict(quality=list(QUALITY),formats=formats.describe(),hardware=formats.HARDWARE,audio_kbps=dict(AAC=[128,160,192],Opus=[128,192,256,320]),notes='codec is a format or one encoder. auto is mp4, or the format of the ending in the name. Width and height must keep the shape of the project. A format starts with the graphics card, falls back to the processor and says so in notes. It never changes to another format. Existing files are never overwritten.')
    if topic=='3d':
        from .scene_tools import guide
        return result|guide()
    if topic=='layers':
        from engine import aim,fx
        result['camera_target']=dict(about='On a Camera layer: properties.target follows another layer. Layers above the camera are not moved.',follow=aim.FOLLOW,fields={k:dict(min=a,max=b,default=d) for k,(a,b,d) in aim.SPEC.items()},bounds='true keeps the picture over the whole frame',example=dict(layer='$code',follow='line',zoom=160,text=4))
        result['adjustment']=dict(about='Kind Adjustment: properties.stack is a list of effects for everything below. opacity is the strength.',item=fx.item('Bloom'),effects=[n for n in fx.SPEC if n not in fx.LAYER],parameters='studio_catalog topic effects')
        result['frames']='mode key and sync use sequence frames. Stored keys count from the start of the layer.'
        result.update(kinds=art.KINDS,motion=art.PRESETS,fields=art.FIELDS,units='Frames and normalized 0–1000 geometry. Angles in degrees.')
        result['optional']=dict(numbers=motion.EXTRA,colors=motion.COLORS,font=list(motion.FONTS),align=['left','center','right'],fill=['solid','gradient'],easing=list(motion.EASES),custom_easing='[x1,y1,x2,y2]',reveal=dict(by=motion.REVEALS,style=motion.REVEAL_STYLES,each='ms',duration='ms',out='bool'))
        result['modes']={'add':'kind,at,length,properties','set':'id,properties','key':'id,property,frame,value,ease','ease':'id,ease,property?,frame?','group':'ids,name','ungroup':'id','split':'id,frame','move':'id,index','remove':'id','insert':'at + template,options or composition','layouts':'id,stops [{at, place or x y width height, zoom, seconds, ease}], seconds, keep: places are full middle left right top bottom, top left … bottom right, hidden','pulse':'id,frames,property,amount,decay'}
        result['notes']='Group moves its children. Camera (x,y,scale,rotation,rx,ry) moves everything below it.'
    elif topic=='templates':
        from engine.templates import TEMPLATES
        result.update(templates={k:dict(about=v[0],options={n:({'choices':x} if isinstance(x,list) else x if len(str(x))<60 else str(x)[:40]+'…') for n,x in v[1].items()}) for k,v in TEMPLATES.items()},use='action=layer,mode=insert,at,template,options. The result is ordinary editable layers.')
    elif topic=='code':
        from engine import mockup
        result.update(defaults=mockup.DEFAULT,themes=list(mockup.THEMES),languages=list(mockup.WORDS),steps=mockup.STEPS,notes='Layer kind Code with properties.code holding every default key. script steps are {do,...} with optional at in seconds. Displayed only, never executed.',
            looks=mockup.LOOKS,flags=list(mockup.FLAGS),timed_type=dict(text='typed text',at='start in seconds',until='exact end in seconds',typo='wrong text that is corrected',emphasis='seconds the line stays highlighted'),
            sync="Easiest: {action:'layer',mode:'sync',id,lines:[{text,at,stop,typo?,emphasis?,indent?}],snap?:frames to the nearest beat} with sequence frames. Or source: beats, bars, markers (existing lines, every n) or captions (format '{text}'). Warnings name lines that need more than 30 characters per second.")
    elif topic=='transform':
        from engine.transform import ALL,FITS
        result.update(fields=ALL,fit=FITS,units='x/y sequence pixels from center, rotation clockwise degrees, others percent. All fields accept keyframes.')
    elif topic=='audio':
        result.update(oscillators=synth.OSC,limits=synth.LIMITS)
    elif topic=='captions':
        from engine.captions import STYLES,STYLE
        result.update(styles=STYLES,defaults=STYLE,use='action=caption adds at,stop,text. action=caption_style sets style={...}, or null for the plain look.')
    elif topic=='grade':result.update(default_node=node())
    elif topic in ('effects','transition','audio_fx'):
        result.update(operations={k:v for k,v in REGISTRY.items() if v['kind']==topic})
    else:raise ValueError('Choose capabilities, operations, 3d, projects, analysis, preview, export, transform, layers, templates, code, captions, audio, grade, effects, transition or audio_fx')
    return result

def scene(p,offset):
    def describe(v):
        return {k:v[k] for k in ['id','at','length','kind','enabled','preset','x','y','width','height','color','opacity']}|dict(animated=list(v['keys']),text=v['text'][:100] if v['kind']=='Text' else '',**{k:v[k] for k in ('name','parent') if v.get(k)})
    return dict(tracks=[dict(id=t,name=p.get('names',{}).get(t,t),volume=p['volumes'][t],locked=t in p.get('locked',[]),mute=t in p['mute']) for t in tracks(p)],
                layers=[describe(v) for v in p.get('layers',[])[offset:offset+12]],tones=p.get('tones',[])[offset:offset+12],
                layer_count=len(p.get('layers',[])),tone_count=len(p.get('tones',[])),frames=end(p))

def compact_clip(c):
    if 'grade' not in c:return c
    return dict(c,grade=[{k:v for k,v in n.items() if k!='table'} for n in c['grade']])

def changes(old,new):
    before={v['id']:v for key in ('layers','tones') for v in old.get(key,[])}
    after={v['id']:v for key in ('layers','tones') for v in new.get(key,[])}
    return [k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)][:10]
