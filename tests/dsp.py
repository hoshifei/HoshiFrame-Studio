from engine.dsp import *
rng=np.random.default_rng(19)
t=np.arange(48000)/48000
raw=np.stack([.48*np.sin(t*6283)+.35*np.sin(t*43000),.43*np.sin(t*1150)],axis=1)
raw[12000:22000]*=.012
raw+=rng.normal(0,.006,raw.shape)
raw=raw.astype('f')
for name in AUDIO:
    a=run(raw,[(name,80)])
    diff=float(abs(a-raw).mean())
    print(name,round(diff,6))
    assert a.shape==raw.shape and diff>1e-6
    if name=='Limiter':assert abs(a).max()<.41
    if name=='Noise gate':assert abs(a[16000:21000]).mean()<abs(raw[16000:21000]).mean()
print('PASS',len(AUDIO))
