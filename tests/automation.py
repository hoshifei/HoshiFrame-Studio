import tempfile,wave
from engine.project import *
from engine.automation import duck
from engine.media import mix,probe
import numpy as np
with tempfile.TemporaryDirectory() as d:
    p=new(320,180,24)
    for t in ('A1','A2'):
        path=Path(d)/(t+'.wav')
        with wave.open(str(path),'wb') as w:
            sig=np.sin(2*np.pi*1000*np.arange(48000*4)/48000)*12000
            if t=='A1':sig[:48000]=0;sig[96000:]=0
            w.setparams((1,2,48000,0,'NONE',''));w.writeframes(sig.astype('<i2').tobytes())
        p['media'][t]=probe(path,24)
        p['clips'].append(clip(p,t,t,0))
    q=edit(p,duck(p,'A1','A2'));q['mute']=['A1']
    assert abs(mix(q,72000,2048)).max()<.6*abs(mix(q,125000,2048)).max()
    c=p['clips'][1]
    q=edit(p,[dict(action='automation',id=c['id'],property='pan',keys={'0':-100,'95':100})])
    assert abs(mix(q,0,2048)[:,1]).max()<.01
    q=edit(p,[dict(action='duplicate',id=c['id'],at=72,overlap=True)])
    right=q['clips'][-1]
    r=edit(q,[dict(action='crossfade',curve='power',id=right['id'])])
    assert r['clips'][1]['fadeOut']==r['clips'][2]['fadeIn']==24
    assert abs(mix(r,168000,2048)).max()<abs(mix(q,168000,2048)).max()
    print('PASS dialogue ducking, stereo automation, power crossfade')
