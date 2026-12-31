"""Exercise every catalog entry through the same preview and MP4 path."""
import tempfile,threading,wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import av
from engine.project import new,edit,validate,clip,end
from engine.media import Render,probe,mix,export
from engine.shaders import starter
from engine.registry import ONE_AMOUNT as VISUAL,TRANSITIONS,AUDIO
from engine.dsp import run
from engine.effects import apply

def video(path,p,checks):
    assert export(p,path,threading.Event(),lambda _:None,'h264_mf',bitrate=5000000)
    errors=[]
    with av.open(str(path)) as src:
        for i,frame in enumerate(src.decode(video=0)):
            if i in checks:
                ref,name=checks[i]
                diff=float(np.abs(np.asarray(frame.to_image(),dtype='f')-ref).mean())
                assert diff<13,(name,diff)
                errors.append(diff)
    assert len(errors)==len(checks)
    print(path.stem,len(errors),'max preview to encoded MAE',round(max(errors),3))

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    p=new(192,108,24)
    rng=np.random.default_rng(23)
    for k in range(2):
        im=Image.new('RGBA',(192,108),(0,0,0,0))
        brush=ImageDraw.Draw(im)
        brush.rounded_rectangle((17,12,161,91),12,fill=['#38597d','#da6448'][k])
        brush.rectangle((25,20,83,58),fill='lime')
        brush.ellipse((55+k*37,23,119+k*37,87),fill='#fffda4')
        for _ in range(24):
            x,y=map(int,rng.integers([22,15],[165,82]));brush.rectangle((x,y,x+7,y+9),fill=tuple(map(int,rng.integers(14,235,3))))
        file=root/f'{k}.png';im.save(file);p['media'][str(k)]=probe(file,24)
    render=Render()
    checks={};fingerprints={}
    bg=root/'bg.png';Image.new('RGB',(192,108),'#604669').save(bg);p['media']['bg']=probe(bg,24)
    for i,name in enumerate(VISUAL):
        c=dict(clip(p,'0','V2',i*3),length=3)
        under=dict(clip(p,'bg','V1',i*3),length=3)
        solo=dict(p,clips=[under,c])
        before=np.asarray(render.picture(solo,i*3+1),dtype='f')
        c['effects']=[dict(name=name,enabled=True,amount=73)]
        result=np.asarray(render.picture(solo,i*3+1),dtype='f')
        diff=float(abs(before-result).mean())
        assert diff>.004,(name,diff)
        fingerprints.setdefault(result.tobytes(),[]).append(name)
        checks[i*3+1]=(result,name)
        p['clips']+=[under,c]
    print('Visual entries',len(VISUAL),'same probe output',[v for v in fingerprints.values() if len(v)>1])
    video(root/'visual.mp4',p,checks)
    p['clips']=[];checks={};signatures=set()
    for i,name in enumerate(TRANSITIONS):
        a=i*12
        left=dict(clip(p,'0','V1',a),length=6)
        right=dict(clip(p,'1','V1',a+6),length=6,transition=dict(name=name,frames=8,soft=15,ease=True)|starter(name))
        solo=dict(p,clips=[left,right])
        l,r=[np.asarray(render.picture(solo,a+f),dtype='f') for f in [2,9]]
        mid=np.asarray(render.picture(solo,a+5),dtype='f')
        assert abs(mid-l).mean()>.02 and abs(mid-r).mean()>.02,name
        signatures.add(mid.tobytes())
        checks[a+5]=mid,name
        p['clips']+=[left,right]
    assert len(signatures)==len(TRANSITIONS),len(signatures)
    video(root/'cuts.mp4',p,checks)
    # A moving source truncated on both ends, no synthetic repeated edge frames.
    media=probe(root/'visual.mp4',24)
    p['media']['v']=media
    l=dict(clip(p,'v','V1',0),length=20)
    r=dict(clip(p,'v','V1',20),start=45,length=20,transition=dict(name='Cross Dissolve',frames=10))
    pair=dict(p,clips=[l,r]);validate(pair)
    for f in (17,20,22):
        expected=Image.blend(render.picture(dict(p,clips=[dict(l,length=25)]),f),render.picture(dict(p,clips=[dict(r,at=15,start=40,length=25,transition=None)]),f),(f-15)/9)
        assert np.array_equal(render.picture(pair,f),expected)
    for alignment in ('start','center','end'):
        r['transition']['align']=alignment
        validate(pair)
    r['start']=0
    try:validate(pair)
    except ValueError:pass
    else:raise AssertionError('Insufficient handles accepted')
    print('PASS moving handles, alignment and rejection')
    render.decoder.cache_clear()
    p['clips']=[]
    wav=root/'fixture.wav'
    t=np.arange(48000)/48000
    data=np.stack([.48*np.sin(t*6283)+.35*np.sin(t*43000),.43*np.sin(t*1150)],axis=1)
    data[12000:22000]*=.012
    data+=rng.normal(0,.006,data.shape)
    with wave.open(str(wav),'wb') as w:
        w.setparams((2,2,48000,0,'NONE',''));w.writeframes((data*32767).astype('<i2').tobytes())
    p['media']['a']=probe(wav,24)
    refs=[]
    for i,name in enumerate(AUDIO):
        c=clip(p,'a','A1',i*24)
        c['audio_fx']=[dict(name=name,amount=80,enabled=True)]
        p['clips'].append(c)
        ref=mix(p,i*48000,48000)
        assert abs(ref-data).mean()>1e-6,name
        assert np.allclose(ref[3120:5590],mix(p,i*48000+3120,2470))
        refs.append(ref.clip(-1,1))
    dest=root/'mix.mp4'
    assert export(p,dest,threading.Event(),lambda _:None)
    with av.open(str(dest)) as src:audio=np.concatenate([f.to_ndarray().T for f in src.decode(audio=0)])
    errors=[float(abs(audio[i*48000:(i+1)*48000]-ref).mean()) for i,ref in enumerate(refs)]
    assert max(errors)<.04,errors
    print('PASS audio entries',len(errors),'max AAC MAE',round(max(errors),5))
