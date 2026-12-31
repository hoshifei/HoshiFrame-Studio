from engine.grading import *
from engine.loudness import measure
from engine.project import new,clip
from engine.media import probe
import tempfile,wave
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'tone.wav'
    with wave.open(str(path),'wb') as f:
        t=np.arange(48000*3)/48000
        f.setparams((2,2,48000,0,'NONE',''))
        f.writeframes(np.stack([np.sin(2*np.pi*1000*t)*3276]*2,axis=1).astype('<i2').tobytes())
    p=new();p['media']['tone']=probe(path,30);p['clips'].append(clip(p,'tone','A1',0))
    result=measure(p)
    print(result)
    assert abs(result['peak']+20)<.2 and abs(result['lufs']+20)<.5
    lut=Path(d)/'test.cube'
    lut.write_text('LUT_3D_SIZE 2\n'+'\n'.join(f'{1-r} {g} {b}' for b in range(2) for g in range(2) for r in range(2)))
    n=import_cube(lut)
    save_cube(n,lut.with_name('copy.cube'))
    im=Image.new('RGB',(24,24),(60,160,100))
    assert grade(im,[n]).getpixel((0,0))==(195,160,100)
    balance=dict(node(),exposure=35,lift=[15,10])
    assert grade(im,[balance,n]).tobytes()!=grade(im,[n,balance]).tobytes()
    print('PASS ordered LUT, wheels and loudness')
