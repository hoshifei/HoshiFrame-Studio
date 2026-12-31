"""Starting compositions. Each builds ordinary layers that stay fully editable."""
import re
from .motion import FORMAT,EASES
from .mockup import default,THEMES,WORDS,duration

SAMPLE='def shade(frame, amount):\n    """Blend toward violet."""\n    for y in range(frame.height):\n        for x in range(frame.width):\n            r, g, b = frame[x, y]\n            frame[x, y] = (r + amount, g, b + amount)\n    return frame\n\nprint(shade(load("sky.png"), 12))'
# name: (description, default options). A list holds choices, its first item is the default.
TEMPLATES={
 'Code editor':('Typed code with highlighting, tabs and line numbers',dict(text=SAMPLE,title='shade.py',language=['Python',*[w for w in WORDS if w!='Python']],theme=list(THEMES),speed=22,background=True)),
 'Terminal':('Typed commands with output',dict(commands='python -m studio render\nLoading project\nRendering 240 frames\nDone in 3.2 s\n\necho "Finished"\nFinished',title='Terminal',theme=['Graphite',*[t for t in THEMES if t!='Graphite']],speed=16,background=True)),
 'Browser':('Page with an address bar, heading and button',dict(address='example.com',heading='Make something bright',text='A short line that explains the idea.',button='Get started',color='#7c5cff')),
 'Chat':('Messages that arrive one after another',dict(title='Studio chat',messages='> Is the cut ready?\n< Almost. Two shots left.\n> Send it when it feels right.\n< On its way',color='#7c5cff')),
 'Dashboard':('Counters and a bar chart',dict(title='Weekly report',values='Views 48\nLikes 72\nShares 35\nSaves 90\nReplies 58',color='#43dedb')),
 'Phone':('Phone with a simple app screen',dict(title='Today',items='Morning run\nEdit the trailer\nCall Hana\nPublish',color='#ff7eb6')),
 'Kinetic title':('Words that rise in one by one',dict(text='Every frame tells a story',font=['Segoe UI Bold','Impact','Georgia Bold','Bahnschrift'],by=['word','letter','line'],style=['Rise','Pop','Drop','Slide','Fade','Wave'],color='#ffffff',accent='#c792ff')),
 'Lower third':('Name and role with a sliding bar',dict(name='Hoshi',role='Editor',color='#9671ff')),
}
def defaults(name):return {k:v[0] if isinstance(v,list) else v for k,v in TEMPLATES[name][1].items()}

def build(name,options,fps,length=None):
    if name not in TEMPLATES:raise ValueError('Choose a template: '+', '.join(TEMPLATES))
    o=defaults(name);full=TEMPLATES[name][1]
    if not isinstance(options,dict) or set(options)-set(o):raise ValueError('Options for '+name+': '+', '.join(o))
    for k,v in options.items():
        if type(v)!=type(o[k]) and not (type(v) in (int,float) and type(o[k]) in (int,float)):raise ValueError(k+' has the wrong type')
        if isinstance(full[k],list) and v not in full[k]:raise ValueError(k+' must be one of '+', '.join(full[k]))
        if k in ('color','accent') and not re.fullmatch('#[0-9A-Fa-f]{6}',v):raise ValueError(k+' must be an RGB hex color')
        if isinstance(v,str) and len(v)>20000:raise ValueError(k+' is too long')
    o|=options;sec=lambda t:round(t*fps);n=length or sec(6);items=[]
    def add(kind,x,y,w,h,at=0,**v):
        items.append(dict(id=str(len(items)),kind=kind,x=round(x),y=round(y),width=round(w),height=round(h),at=at,length=max(1,n-at),**v));return items[-1]
    def ink(text,x,y,w,size,color='#ffffff',align='left',at=0,**v):return add('Text',x,y,w,size*1.7,at,text=text or ' ',size=round(size),align=align,color=color,**{'font':'Segoe UI'}|v)
    def enter(v,rise=40,time=.45):
        """Fade and rise with easing, written as normal keys."""
        e=sec(time);v['keys']={'opacity':{'0':0,str(e):v.get('opacity',100)},'y':{'0':v['y']+rise,str(e):v['y']}};v['ease']={k:{'0':'Ease out'} for k in v['keys']};return v
    def rows(text,limit):return [r for r in text.split('\n') if r.strip()][:limit]
    if name in ('Code editor','Terminal'):
        if name=='Code editor':code=default(size=32,text=o['text'],title=o['title'],language=o['language'],theme=o['theme'],typing=dict(speed=o['speed'],start=.6))
        else:
            script=[]
            for block in re.split(r'\n\s*\n',o['commands']):
                head,_,rest=block.partition('\n');script.append(dict(do='command',text=head))
                if rest:script.append(dict(do='pause',seconds=.35));script.append(dict(do='output',text=rest+'\n'))
                script.append(dict(do='pause',seconds=.5))
            code=default(size=32,style='terminal',text='',title=o['title'],language='Shell',theme=o['theme'],numbers=False,cursor='block',chrome='windows',script=script,typing=dict(speed=o['speed'],start=.6))
        if not length:n=max(n,sec(duration(code)+2))
        if o['background']:add('Gradient',500,500,1000,1000,color='#191433',accent='#5b3a99')
        add('Code',500,505,700,740,code=code,shadow=65,shadow_blur=90,shadow_y=30,scale=100,color='#ffffff',keys={'scale':{'0':92,str(sec(.7)):100},'opacity':{'0':0,str(sec(.4)):100}},ease={'scale':{'0':'Ease out'}})
    elif name=='Browser':
        enter(add('Rectangle',500,500,720,760,color='#ffffff',radius=5,shadow=50,shadow_blur=80))
        add('Rectangle',500,155,720,70,color='#e9e7f1',radius=30);add('Rectangle',500,175,720,34,color='#e9e7f1',radius=0)
        for i,c in enumerate(('#ff5f57','#febc2e','#28c840')):add('Ellipse',164+i*18,155,9,16,color=c)
        add('Rectangle',520,155,430,38,color='#ffffff',radius=100);ink(o['address'],530,155,390,17,'#5b586b')
        enter(ink(o['heading'],500,400,640,62,'#1c1930','center',sec(.35),font='Segoe UI Bold'));enter(ink(o['text'],500,510,560,26,'#6b6780','center',sec(.6)))
        b=enter(add('Rectangle',500,640,190,84,sec(.85),color=o['color'],radius=60,shadow=40,shadow_blur=40));t=enter(ink(o['button'],500,640,180,26,'#ffffff','center',sec(.85),font='Segoe UI Bold'))
    elif name=='Chat':
        messages=rows(o['messages'],8);add('Rectangle',500,500,400,880,color='#171826',radius=12,shadow=60,shadow_blur=80,border=2,border_color='#34365c')
        ink(o['title'],500,110,340,30,'#ffffff','center',font='Segoe UI Bold');y=190;step=min(150,700/max(1,len(messages)))
        for i,m in enumerate(messages):
            mine=m.lstrip().startswith('>');text=m.lstrip('<> ');w=min(300,40+len(text)*8.6);x=680-w/2 if mine else 320+w/2;at=sec(.5+i*.9);y+=step*.5
            enter(add('Rectangle',x,y,w,step*.62,at,color=o['color'] if mine else '#2c2e4b',radius=60),30,.3);enter(ink(text,x,y,w-26,20,'#ffffff','left',at),30,.3);y+=step*.5
        if not length:n=max(n,sec(2+len(messages)*.9))
        for v in items:v['length']=n-v['at']
    elif name=='Dashboard':
        add('Rectangle',500,500,820,820,color='#151727',radius=6,shadow=60,shadow_blur=80,border=2,border_color='#2f3256');ink(o['title'],340,160,440,38,font='Segoe UI Bold')
        data=[]
        for r in rows(o['values'],8):
            m=re.fullmatch(r'(.+?)\s+(-?\d+(?:\.\d+)?)',r.strip())
            if not m:raise ValueError('Write one "Label number" per line')
            data.append((m[1],float(m[2])))
        if not data:raise ValueError('Write one "Label number" per line')
        top=max(max(v for _,v in data),1);gap=720/len(data)
        for i,(label,v) in enumerate(data):
            x=140+gap*(i+.5);h=max(4,round(480*max(0,v)/top));at=sec(.3+i*.12);e=sec(.6);bar=add('Rectangle',x,800-h/2,gap*.55,h,at,color=o['color'],radius=12,fill='gradient',accent='#7c5cff',angle=90)
            bar['keys']={'height':{'0':2,str(e):h},'y':{'0':800,str(e):bar['y']}};bar['ease']={k:{'0':'Ease out'} for k in bar['keys']}
            ink(label,x,840,gap,20,'#a5a7c9','center',at);ink(f'{v:g}',x,775-h,gap,26,'#ffffff','center',at+e,font='Segoe UI Bold')
    elif name=='Phone':
        add('Rectangle',500,500,250,920,color='#0c0d16',radius=30,shadow=70,shadow_blur=90,border=3,border_color='#474a6b');add('Rectangle',500,500,234,890,color='#1b1d31',radius=28);add('Rectangle',500,85,70,24,color='#0c0d16',radius=100)
        ink(o['title'],500,190,200,44,font='Segoe UI Bold')
        for i,r in enumerate(rows(o['items'],7)):
            y=310+i*92;at=sec(.4+i*.18);enter(add('Rectangle',500,y,206,76,at,color='#292c48',radius=40));enter(add('Ellipse',418,y,14,25,at,color=o['color']));enter(ink(r,520,y,160,21,at=at))
    elif name=='Kinetic title':
        add('Text',500,500,860,420,text=o['text'],size=130,font=o['font'],color=o['color'],accent=o['accent'],align='center',shadow=45,reveal=dict(by=o['by'],style=o['style'],each={'letter':45,'word':150,'line':350}[o['by']],duration=420,out=True))
    else:
        e=sec(.5);bar=add('Rectangle',80,815,8,150,color=o['color'],radius=20);bar['keys']={'height':{'0':1,str(e):150}};bar['ease']={'height':{'0':'Ease out'}}
        for text,y,size,face,at,c in ((o['name'],780,56,'Segoe UI Bold',.2,'#ffffff'),(o['role'],855,30,'Segoe UI',.35,'#d9d2ee')):
            v=ink(text,295,y,390,size,c,at=sec(at),font=face,shadow=50,shadow_blur=16,shadow_y=3);v['keys']={'x':{'0':245,str(e):295},'opacity':{'0':0,str(e):100}};v['ease']={k:{'0':'Ease out'} for k in v['keys']}
    for v in items:v['length']=max(1,n-v['at'])
    return dict(format=FORMAT,version=1,name=name,fps=fps,layers=items)
