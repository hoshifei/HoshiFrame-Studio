"""Sample-addressable deterministic generators. No external execution or project code."""
import numpy as np
import uuid
OSC=('Sine','Triangle','Saw','Square','Noise','FM','Kick','Chime','Riser','Whoosh','Bass')
RATE=48000
LIMITS={'at':(0,10000000),'length':(1,1000000),'frequency':(20,8000),'volume':(0,100),'pan':(-100,100),
        'attack':(0,3000),'decay':(0,3000),'sustain':(0,100),'release':(0,5000),'modulation':(0,100)}

def validate(p):
    items=p.get('tones',[])
    if len(items)>128:raise ValueError('At most 128 synth events')
    for tone in items:
        if tone['wave'] not in OSC or set(tone)!=set(LIMITS)|{'id','wave'}:raise ValueError('Invalid oscillator')
        for k,(lo,hi) in LIMITS.items():
            if type(tone[k])!=int or not lo<=tone[k]<=hi:raise ValueError('Invalid '+k)

def modify(p,op):
    events=p.setdefault('tones',[])
    if op['mode']=='add':
        tone=dict(wave='Sine',at=0,length=p['fps'],frequency=440,volume=18,pan=0,attack=12,decay=140,sustain=58,release=300,modulation=35)
        tone.update(op['properties']);tone['id']=uuid.uuid4().hex
        events.append(tone)
    else:
        tone=next((v for v in events if v['id']==op['id']),None)
        if tone is None:raise ValueError('No tone')
        if op['mode']=='remove':events.remove(tone)
        elif op['mode']=='set' and 'id' not in op['properties']:tone.update(op['properties'])
        else:raise ValueError('Unsupported tone command')

def mix_into(data,p,start):
    if p.get('solo'):return
    from .timing import rate
    fps=rate(p)
    for v in p.get('tones',[]):
        begin=round(v['at']*RATE/fps);stop=round((v['at']+v['length'])*RATE/fps)
        a=max(start,begin);b=min(start+len(data),stop)
        if a>=b:continue
        indices=np.arange(a-begin,b-begin,dtype=np.int64)
        seconds=(stop-begin)/RATE
        t=indices/RATE
        phase=t*v['frequency'];w=v['wave'];m=v['modulation']/100
        if w=='Sine':s=np.sin(phase*2*np.pi)
        elif w=='Triangle':s=4*abs(phase%1-.5)-1
        elif w=='Square':s=np.where(phase%1<.5,1.,-1.)
        elif w=='Saw':s=phase%1*2-1
        elif w in ('Noise','Whoosh'):
            seed=(indices*1103515245+12345)&0xffffffff
            seed=((seed^(seed>>16))*2246822519)&0xffffffff
            s=seed/2147483648-1
            if w=='Whoosh':s*=np.sin(np.pi*t/seconds)**3*(.5+.5*np.sin(phase*.05))
        elif w=='Kick':s=np.sin(2*np.pi*(phase+6*(1-np.exp(-42*t))))*np.exp(-8*t)
        elif w=='Chime':s=(np.sin(phase*6.283185)+.36*np.sin(phase*12.61)+.18*np.sin(phase*18.98))*np.exp(-2.9*t)
        elif w=='Riser':s=np.sin(2*np.pi*phase*(1+3*m*t/seconds))*t/seconds
        elif w=='Bass':s=np.tanh(np.sin(phase*2*np.pi)*2+np.sin(phase*4*np.pi)*m)
        else:s=np.sin(phase*2*np.pi+5*m*np.sin(3.02*phase*2*np.pi))
        attack=max(.0001,v['attack']/1000)
        sustain=v['sustain']/100
        env=np.minimum(1,t/attack)*(1-(1-sustain)*np.clip((t-attack)/max(.0001,v['decay']/1000),0,1))
        env*=np.minimum(1,(seconds-t)/max(.0001,v['release']/1000))
        pan=v['pan']/100
        data[a-start:b-start]+=(s*env*v['volume']*p['master']/10000)[:,None]*[min(1,1-pan),min(1,1+pan)]
