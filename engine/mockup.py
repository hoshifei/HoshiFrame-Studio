"""Animated code editors and terminals. The text is a picture and is never executed."""
import re,math,hashlib
from bisect import bisect_right
from functools import lru_cache
import json
import numpy as np
from PIL import Image,ImageDraw,ImageColor
from .motion import face,FONTS
from . import fonts

THEMES={
 'Hoshi Night':dict(back='#171826',bar='#20213a',text='#e6e4f5',dim='#6f7196',keyword='#c792ff',string='#a5e88f',number='#ffb86b',comment='#6f7a9c',name='#7fd4ff',mark='#2a2c4a',select='#4b4691',cursor='#f5abdc'),
 'Graphite':dict(back='#1e1e1e',bar='#2b2b2b',text='#d6d6d6',dim='#7a7a7a',keyword='#5ab0f2',string='#d69a7a',number='#b8d7a3',comment='#6fa05c',name='#e4dda8',mark='#2c2c2c',select='#264f78',cursor='#ffffff'),
 'Ocean':dict(back='#0f1c2e',bar='#16273f',text='#cfe3f7',dim='#577394',keyword='#7ab8ff',string='#8fe3c0',number='#ffc78a',comment='#56718f',name='#ffe08a',mark='#17304d',select='#23548a',cursor='#7ff0ff'),
 'Sunset':dict(back='#2a1a2e',bar='#3b2340',text='#ffe9dc',dim='#9a7490',keyword='#ff8fa3',string='#ffd08a',number='#ffaf6b',comment='#8f7090',name='#c9b0ff',mark='#40284a',select='#713f6e',cursor='#ffd08a'),
 'Paper':dict(back='#fbfaf6',bar='#ebe8df',text='#2c2b33',dim='#a09d94',keyword='#7a3fc4',string='#2f7d43',number='#b3591c',comment='#8e8b83',name='#1f66b0',mark='#f0ede2',select='#cfe0f7',cursor='#2c2b33'),
 'Matrix':dict(back='#050b07',bar='#0c1a10',text='#7dff9b',dim='#2f7a45',keyword='#c5ffd2',string='#4fe07a',number='#aaffbd',comment='#2f7a45',name='#e5ffeb',mark='#0c2413',select='#1c5a30',cursor='#c5ffd2'),
}
WORDS={
 'Python':'and as assert async await break class continue def del elif else except finally for from global if import in is lambda None nonlocal not or pass raise return True False try while with yield self match case',
 'JavaScript':'async await break case catch class const continue default delete do else export extends false finally for from function if import in instanceof let new null of return static super switch this throw true try typeof undefined var void while yield interface type implements',
 'HTML':'','CSS':'','JSON':'true false null',
 'C-like':'auto bool break case char class const continue default delete do double else enum extern false float for if include int long namespace new null nullptr private protected public return short signed static struct switch template this throw true try typedef union unsigned using virtual void while let fn mut impl pub use match func package import var',
 'Lua':'and break do else elseif end false for function goto if in local nil not or repeat return then true until while self',
 'Shell':'if then else elif fi for while do done case esac function in echo cd export sudo npm npx pip python git node docker cargo',
 'SQL':'select from where insert into values update set delete create table join left right inner on group by order limit and or not null as distinct having primary key',
 'Plain text':''}
COMMENT={'Python':'#','Shell':'#','Lua':'--','SQL':'--','JavaScript':'//','C-like':'//'}
DEFAULT=dict(style='editor',text='print("Hello, HoshiFrame")',language='Python',theme='Hoshi Night',title='main.py',tabs=[],chrome='mac',font='Consolas',size=26,numbers=True,wrap=False,cursor='bar',
    active_line=True,highlight=[],typing=dict(by='character',speed=18,pauses=40,start=0.,indent=True,scroll=True,sound=0,seed=1),script=[],colors={},prompt='$ ')
# Optional looks. A layer without them keeps the earlier picture exactly.
LOOKS={'line_height':(1,3,1.5),'spacing':(-4,30,0),'pad_x':(0,300,0),'pad_y':(0,300,0),'gutter':(0,200,0),'ui_size':(8,60,19)}
FLAGS=('guides','brackets','status','glide')
BRACKETS=('#ffd866','#d58cff','#5cc8ff')
def look(c,k):return c.get(k,LOOKS[k][2])
STEPS={'type':'text','output':'text','command':'text','delete':'count','select':'count','pause':'seconds','theme':'name','move':'line','highlight':'lines'}

def default(**changes):
    d=json.loads(json.dumps(DEFAULT));d['typing'].update(changes.pop('typing',{}));d.update(changes);return d
def need(ok,message):
    if not ok:raise ValueError('Code layer: '+message)
def check(c):
    need(isinstance(c,dict) and set(DEFAULT)<=set(c)<=set(DEFAULT)|set(LOOKS)|set(FLAGS),'expected '+', '.join(DEFAULT)+'. Optional: '+', '.join((*LOOKS,*FLAGS)))
    for k,(low,high,_) in LOOKS.items():need(k not in c or type(c[k]) in (int,float) and math.isfinite(c[k]) and low<=c[k]<=high,f'{k} is {low}–{high}')
    need(all(type(c.get(k,False))==bool for k in FLAGS),', '.join(FLAGS)+' are true or false')
    word=lambda k,n:need(isinstance(c[k],str) and len(c[k])<=n,f'{k} is too long')
    for k,n in (('text',20000),('title',120),('prompt',40)):word(k,n)
    need(c['style'] in ('editor','terminal') and c['language'] in WORDS and c['theme'] in THEMES and c['chrome'] in ('mac','windows','none') and c['cursor'] in ('bar','block','line','none') and fonts.ok(c['font']),'unknown style, language, theme, window bar, cursor or font')
    need(type(c['size'])==int and 8<=c['size']<=120 and all(type(c[k])==bool for k in ('numbers','wrap','active_line')),'size is 8–120')
    need(isinstance(c['tabs'],list) and len(c['tabs'])<=8 and all(isinstance(t,str) and len(t)<=60 for t in c['tabs']),'use up to eight tab names')
    need(isinstance(c['highlight'],list) and len(c['highlight'])<=200 and all(type(n)==int and 1<=n<=10000 for n in c['highlight']),'highlighted lines are line numbers')
    need(isinstance(c['colors'],dict) and set(c['colors'])<=set(THEMES['Paper']) and all(re.fullmatch('#[0-9A-Fa-f]{6}',str(v)) for v in c['colors'].values()),'custom colors are RGB hex by theme role')
    t=c['typing'];need(isinstance(t,dict) and set(t)==set(DEFAULT['typing']) and t['by'] in ('none','character','word','line'),'invalid typing settings')
    real=lambda v,a,b:type(v) in (int,float) and math.isfinite(v) and a<=v<=b
    need(real(t['speed'],.5,400) and real(t['pauses'],0,100) and real(t['start'],0,3600) and real(t['sound'],0,100) and type(t['seed'])==int and all(type(t[k])==bool for k in ('indent','scroll')),'typing speed is 0.5–400 per second, pauses and sound are 0–100')
    need(isinstance(c['script'],list) and len(c['script'])<=300,'use up to 300 script steps');total=len(c['text'])
    for s in c['script']:
        need(isinstance(s,dict) and s.get('do') in STEPS and not set(s)-{'do','at',STEPS[s['do']],'column',*(('until','typo','emphasis') if s['do']=='type' else ())},'steps are '+', '.join(STEPS))
        v=s.get(STEPS[s['do']]);kind=s['do']
        need('at' not in s or real(s['at'],0,36000),'at is a time in seconds')
        if kind=='type':
            need('until' not in s or real(s['until'],0,36000),'until is a time in seconds');need('typo' not in s or isinstance(s['typo'],str) and 1<=len(s['typo'])<=40 and '\n' not in s['typo'],'typo is a short wrong text that is corrected');need('emphasis' not in s or real(s['emphasis'],.1,600),'emphasis is how many seconds the line stays highlighted')
        if kind in ('type','output','command'):need(isinstance(v,str) and len(v)<=20000,kind+' needs text');total+=len(v)
        elif kind in ('delete','select'):need(type(v)==int and 1<=v<=20000,kind+' needs a character count')
        elif kind=='pause':need(real(v,0,600),'pause needs seconds')
        elif kind=='theme':need(v in THEMES,'choose a listed theme')
        elif kind=='move':need(type(v)==int and 1<=v<=10000 and (type(s.get('column',0))==int and 0<=s.get('column',0)<=2000),'move needs a line')
        else:need(isinstance(v,list) and len(v)<=200 and all(type(n)==int and 1<=n<=10000 for n in v),'highlight needs line numbers')
    need(total<=60000,'too much text')

# Typing timeline -----------------------------------------------------------
def pieces(text,by,indent):
    if by=='line':return re.findall(r'[^\n]*\n|[^\n]+',text)
    if by=='word':return re.findall(r'\s*\S+|\s+$',text)
    # Editors add indentation after Enter at once.
    return re.findall(r'\n[ \t]*|[^\n]' if indent else r'[\s\S]',text)
def waits(parts,t):
    base=1/t['speed'];amount=t['pauses']/100
    noise=np.random.default_rng(t['seed']+len(parts)).random(len(parts)+1);out=[]
    for i,part in enumerate(parts):
        k=1+(noise[i]-.5)*1.1*amount
        if i and parts[i-1][-1:] in '.,;:!?({[':k+=2.2*amount*noise[i]
        if part[:1]=='\n':k+=3.5*amount*noise[i]
        elif part==' ':k+=.6*amount*noise[i]
        out.append(base*max(.15,k))
    return out
def timed(s,index,t,now,out):
    """One typed text with an exact end, an optional corrected mistake and emphasis afterwards."""
    start=max(now,s.get('at',now));text=s['text'];by='character' if t['by']=='none' else t['by'];segments=[('type',text)]
    if s.get('typo'):
        cut=text.rfind(' ',0,max(1,int(len(text)*.75)))+1 or max(1,len(text)//2);segments=[('type',text[:cut]),('type',s['typo']),('delete',len(s['typo'])),('type',text[cut:])]
    plan=[]
    for kind,what in segments:
        if kind=='delete':plan.append((kind,what,[.22]+[1/max(20,t['speed']*1.6)]*(what-1)))
        elif what:parts=pieces(what,by,t['indent']);plan.append((kind,parts,waits(parts,t)))
    total=sum(sum(g) for *_,g in plan)
    # The end is exact. A late start is caught up here, so small errors cannot add up over a song.
    k=max(.05,s['until']-start)/total if 'until' in s else 1;stop=start+total*k
    for n,(kind,what,gaps) in enumerate(plan):
        first=out[-1]['times'][-1] if n else start;times=list(first+np.cumsum(gaps)*k);more=dict(index=index,part=n,whole=text,finish=stop,pace=len(text)/max(.05,stop-start),start=first,times=times)
        out.append(dict(do='type',parts=what,**more,**{x:s[x] for x in ('at','until') if x in s}) if kind=='type' else dict(do='delete',count=what,**more))
    if s.get('emphasis'):out.append(dict(do='emphasis',start=stop,stop=stop+s['emphasis'],count=len(text.lstrip('\n'))))
    return stop
@lru_cache(64)
def compile(source):
    """Steps with start times and, for typing, the time of each piece."""
    c=json.loads(source);t=c['typing'];now=t['start'];out=[]
    script=c['script'] or [dict(do='type',text=c['text'])]
    if c['script'] and c['text']:out.append(dict(do='output',start=0,times=[0],parts=[c['text']]))
    for index,s in enumerate(script):
        if s['do']=='type' and ('until' in s or 'typo' in s or 'emphasis' in s):now=timed(s,index,t,now,out);continue
        kind=s['do'];now=max(now,s['at']) if 'at' in s else now;step=dict(s,start=now)
        if kind=='pause':now+=s['seconds']
        elif kind in ('type','command'):
            parts=pieces(s['text'],'line' if t['by']=='none' else t['by'],t['indent'])
            gaps=[0]*len(parts) if t['by']=='none' else waits(parts,t);step.update(parts=parts,times=list(now+np.cumsum(gaps)));now=step['times'][-1] if parts else now
            step.update(index=index,whole=s['text'],finish=now,pace=len(s['text'])/max(.05,now-step['start']))
            if kind=='command':now+=.25
        elif kind=='output':step.update(parts=[s['text']],times=[now]);now+=.12
        elif kind=='delete':step['times']=list(now+np.arange(1,s['count']+1)/max(20,t['speed']*1.6));now=step['times'][-1]
        elif kind=='select':step['times']=[now,now+min(1.2,.15+s['count']/90)];now=step['times'][-1]+.15
        out.append(step)
    return out,now
def text_of(c):return json.dumps(c,sort_keys=True)
def duration(c):return compile(text_of(c))[1]
def state(c,now):
    """Text, cursor, selection, theme and highlighted lines at a time in seconds."""
    return moved(text_of(c),now)
@lru_cache(256)
def moved(source,now):
    c=opened(source)
    text='';pos=0;pick=None;theme=c['theme'];marks=c['highlight'];busy=False
    for s in compile(source)[0]:
        if now<s['start']:break
        kind=s['do']
        if kind in ('type','output','command'):
            n=bisect_right(s['times'],now+1e-9);add=''.join(s['parts'][:n])
            if kind=='command':add=c['prompt']+add+('\n' if now>=s['times'][-1]+.2 else '') if s['parts'] else c['prompt']
            if pick and n:text=text[:pick[0]]+text[pick[1]:];pos=pick[0];pick=None
            text=text[:pos]+add+text[pos:];pos+=len(add);busy=0<n<len(s['parts']) 
        elif kind=='delete':
            n=bisect_right(s['times'],now+1e-9)
            if n and pick:text=text[:pick[0]]+text[pick[1]:];pos=pick[0];pick=None;n-=1
            n=min(n,pos);text=text[:pos-n]+text[pos:];pos-=n
        elif kind=='select':
            a,b=s['times'];u=min(1,(now-a)/max(.01,b-a));pick=(max(0,pos-round(s['count']*u)),pos)
        elif kind=='emphasis':
            if now<s['stop']:n=text.count('\n',0,pos)+1;marks=list(range(text.count('\n',0,max(0,pos-s['count']))+1,n+1))
        elif kind=='theme':theme=s['name']
        elif kind=='highlight':marks=s['lines']
        elif kind=='move':
            pick=None;rows=text.split('\n');line=min(s['line'],len(rows))-1;pos=sum(len(r)+1 for r in rows[:line])+min(len(rows[line]),s.get('column',len(rows[line])))
    return text,pos,pick,theme,marks,busy
@lru_cache(16)
def opened(source):return json.loads(source)
@lru_cache(16)
def settings(source):
    """Short stand-in for the settings in a picture cache key."""
    return hashlib.sha1(source.encode()).hexdigest()
def layout(c,h,k):
    """Font size, line height, first text line and visible lines."""
    size=max(5,round(c['size']*k));lh=round(size*look(c,'line_height'));bar=round(max(46,look(c,'ui_size')*2.42)*k) if c['chrome']!='none' else 0;top=bar+round((14+look(c,'pad_y'))*k)
    return size,lh,bar,top,max(1,(h-top-round((8+look(c,'pad_y'))*k)-foot(c,k))//lh)
def foot(c,k):return round(look(c,'ui_size')*1.7*k) if c.get('status') else 0
def columns(c,size,k,rows):
    """Width of one letter and where the text starts."""
    cw=face(c['font'],size).getlength('M')+look(c,'spacing')*k
    return cw,round(cw*(max(2,len(str(rows)))+2)+look(c,'gutter')*k) if c['numbers'] and c['style']!='terminal' else round((18+look(c,'pad_x'))*k)
def caret(c,source,now):
    """Line and column of the cursor. With glide it moves smoothly along a line."""
    def place(t):
        text,pos=moved(source,max(0,t))[:2];start=text.rfind('\n',0,pos)+1;return text.count('\n',0,pos),len(text[start:pos].replace('\t','    '))
    line,column=place(now)
    if c.get('glide'):
        near=[place(now-.02*i) for i in range(6)];near=[x for l,x in near if l==line];column=sum(near)/len(near)
    return line,column
def spot(c,now,w,h,k,what='line'):
    """Box of the active line, the cursor or the highlighted lines, cursor x and letter height, in window pixels."""
    source=text_of(c);now=max(0,now);text,pos,pick,theme,marks,busy=moved(source,now);size,lh,bar,top,room=layout(c,h,k);rows=text.split('\n');cw,left=columns(c,size,k,len(rows));line,column=caret(c,source,now);shift=scrolled(c,source,now,room);cx=left+column*cw;first=last=line
    if what=='highlight' and marks:first,last=min(marks)-1,max(marks)-1
    wide=max((len(r.replace('\t','    ')) for r in rows[first:last+1]),default=0);low=lambda v:max(0,min(h,v));area=(left,low(top+(first-shift)*lh),min(w,max(left+wide*cw,left+8*cw)),low(top+(last+1-shift)*lh))
    if what=='cursor':area=(cx-cw,area[1],cx+cw,area[3])
    return area,min(w,cx),size
def scrolled(c,source,now,room):
    if not c['typing']['scroll'] or moved(source,now)[0].count('\n')+1<=room-3:return 0.
    # A short moving average makes scrolling smooth without any stored state.
    def target(t):
        v=moved(source,max(0,t));n=v[0].count('\n',0,v[1]);return max(0,n-room+min(3,room//3)+1)
    return sum(target(now-.04*i) for i in range(6))/6
def moment(source,now,h,k):
    """Everything that changes in the picture over time. Equal moments give equal pictures."""
    now=max(0,now);c=opened(source);text,pos,pick,theme,marks,busy=moved(source,now)
    return text,pos,pick,theme,tuple(marks),c['cursor']!='none' and (busy or now%1.06<.6),scrolled(c,source,now,layout(c,h,k)[4]),caret(c,source,now)[1] if c.get('glide') else 0
def clicks(c):
    return [t for s in compile(text_of(c))[0] if s['do'] in ('type','command','delete') for t in s['times']] if c['typing']['by']!='none' else []

# Highlighting --------------------------------------------------------------
@lru_cache(256)
def tokens(text,language):
    """(role, text) runs. A small lexer that covers strings, comments, numbers and keywords."""
    if language=='Plain text':return (('text',text),)
    if language=='HTML':rule=r'(?P<comment><!--[\s\S]*?(?:-->|$))|(?P<keyword></?[\w-]+|/?>)|(?P<string>"[^"\n]*"?|\'[^\'\n]*\'?)|(?P<name>[\w-]+(?==))'
    elif language=='CSS':rule=r'(?P<comment>/\*[\s\S]*?(?:\*/|$))|(?P<string>"[^"\n]*"?)|(?P<number>#[0-9a-fA-F]{3,8}\b|-?\d[\d.]*(?:px|em|rem|%|s|ms|vh|vw|deg)?)|(?P<name>[\w-]+(?=\s*:))|(?P<keyword>[.#@][\w-]+)'
    else:
        mark=COMMENT.get(language);comment=re.escape(mark)+r'[^\n]*' if mark else r'(?!)'
        if language in ('JavaScript','C-like'):comment+=r'|/\*[\s\S]*?(?:\*/|$)'
        triple=r'"""[\s\S]*?(?:"""|$)|' if language=='Python' else ''
        words='|'.join(WORDS[language].split()) or r'(?!)'
        rule=rf'(?P<comment>{comment})|(?P<string>{triple}[fr]?"(?:\\.|[^"\\\n])*"?|[fr]?\'(?:\\.|[^\'\\\n])*\'?|`[^`]*`?)|(?P<number>\b\d[\w.]*)|(?P<keyword>\b(?:{words})\b)|(?P<name>\b[A-Za-z_]\w*(?=\s*\())'
    out=[];last=0
    for m in re.finditer(rule,text,re.I if language=='SQL' else 0):
        if m.start()>last:out.append(('text',text[last:m.start()]))
        if m.end()>m.start():out.append((m.lastgroup,m.group()))
        last=max(last,m.end())
    if last<len(text):out.append(('text',text[last:]))
    return tuple(out)

@lru_cache(8)
def window(w,h,r):
    """Rounded shape of the window."""
    shape=Image.new('L',(w,h));ImageDraw.Draw(shape).rounded_rectangle((0,0,w-1,h-1),r,fill=255);return shape
@lru_cache(8)
def titlebar(source,theme,w,bar,k):
    """Buttons and tabs. They never change while typing."""
    c=opened(source);q=THEMES[theme]|c['colors'];im=Image.new('RGB',(w,bar),q['bar']);d=ImageDraw.Draw(im);ui=face('Segoe UI',max(5,round(look(c,'ui_size')*k)));x=round(20*k);r=7*k
    if c['chrome']=='mac':
        for color in ('#ff5f57','#febc2e','#28c840'):d.ellipse((x,bar/2-r,x+2*r,bar/2+r),fill=color);x+=round(24*k)
        x+=round(10*k)
    else:
        line=max(1,round(1.6*k));s=round(6*k)
        for i,mark in enumerate(('x','box','min')):
            cx=w-round((26+44*i)*k);cy=bar//2
            if mark=='x':d.line((cx-s,cy-s,cx+s,cy+s),fill=q['dim'],width=line);d.line((cx-s,cy+s,cx+s,cy-s),fill=q['dim'],width=line)
            elif mark=='box':d.rectangle((cx-s,cy-s,cx+s,cy+s),outline=q['dim'],width=line)
            else:d.line((cx-s,cy,cx+s,cy),fill=q['dim'],width=line)
    names=c['tabs'] or [c['title']];limit=w-round((150 if c['chrome']=='windows' else 10)*k)
    for i,name in enumerate(names):
        n=round(ui.getlength(name)+36*k)
        if x+n>limit:break
        on=name==c['title'] or len(names)==1
        if on:d.rounded_rectangle((x,round(8*k),x+n,bar+16*k),8*k,fill=q['back'])
        d.text((x+n/2,bar/2+3*k),name,font=ui,fill=q['text'] if on else q['dim'],anchor='mm');x+=n+round(4*k)
    return im

def paint(c,now,w,h,k,radius=16):
    """Draw the window at w × h. k is output pixels per 1080 lines."""
    source=text_of(c);now=max(0,now);text,pos,pick,theme,marks,busy=moved(source,now)
    q=THEMES[theme]|c['colors'];terminal=c['style']=='terminal';im=Image.new('RGB',(w,h),q['back']);a=ImageDraw.Draw(im)
    size,lh,bar,top,room=layout(c,h,k);f=face(c['font'],size);space=look(c,'spacing')*k
    def over(color,alpha):return tuple(round(m*alpha/255+n*(1-alpha/255)) for m,n in zip(ImageColor.getrgb(color),ImageColor.getrgb(q['back'])))
    rows=text.split('\n');line=text.count('\n',0,pos);column=pos-(text.rfind('\n',0,pos)+1)
    cw,gutter=columns(c,size,k,len(rows))
    shift=scrolled(c,source,now,room);y0=top-shift*lh
    first=max(0,int(shift)-1);last=min(len(rows),int(shift)+room+2)
    for i in range(first,last):
        if i+1 in marks:a.rectangle((0,y0+i*lh,w,y0+(i+1)*lh),fill=over(q['select'],110));a.rectangle((0,y0+i*lh,4*k,y0+(i+1)*lh),fill=q['cursor'])
        elif c['active_line'] and i==line and not terminal:a.rectangle((0,y0+i*lh,w,y0+(i+1)*lh),fill=q['mark'])
    if pick and pick[1]>pick[0]:
        at=0
        for i,row in enumerate(rows):
            lo,hi=max(pick[0],at),min(pick[1],at+len(row)+1)
            if hi>lo:a.rectangle((gutter+(lo-at)*cw,y0+i*lh,gutter+(hi-at)*cw,y0+(i+1)*lh),fill=q['select'])
            at+=len(row)+1
    if c.get('guides') and not terminal:
        for i in range(first,last):
            row=rows[i].replace('\t','    ');n=len(row)-len(row.lstrip()) if row.strip() else 0
            for col in range(0,n,4):a.line((gutter+col*cw,y0+i*lh,gutter+col*cw,y0+(i+1)*lh),fill=over(q['dim'],90),width=max(1,round(k)))
    def write(x,y,part,color):
        if not space:a.text((x,y),part,font=f,fill=color,anchor='lm')
        else:
            for n,letter in enumerate(part):a.text((x+n*cw,y),letter,font=f,fill=color,anchor='lm')
    i=0;x=gutter;deep=0
    for role,run in tokens(text,'Shell' if terminal and c['language']=='Plain text' else c['language']):
        for n,part in enumerate(run.split('\n')):
            if n:i+=1;x=gutter
            if i>=last:break
            if part:
                part=part.replace('\t','    ')
                if c.get('brackets') and role not in ('string','comment') and re.search(r'[()\[\]{}]',part):
                    for piece in re.finditer(r'[()\[\]{}]|[^()\[\]{}]+',part):
                        word=piece.group();color=q[role]
                        if word in '([{':color=BRACKETS[deep%3];deep+=1
                        elif word in ')]}':deep=max(0,deep-1);color=BRACKETS[deep%3]
                        if i>=first and x<w and not word.isspace():write(x+piece.start()*cw,y0+i*lh+lh/2,word,color)
                elif i>=first and x<w and not part.isspace():write(x,y0+i*lh+lh/2,part,q[role])
                x+=cw*len(part)
    if gutter>40*k and c['numbers'] and not terminal:
        for i in range(first,last):a.text((gutter-cw*1.1,y0+i*lh+lh/2),str(i+1),font=f,fill=q['text'] if i==line else q['dim'],anchor='rm')
    if c['cursor']!='none' and (busy or now%1.06<.6):
        cx=gutter+cw*(caret(c,source,now)[1] if c.get('glide') else len(rows[line][:column].replace('\t','    ')));cy=y0+line*lh
        box={'bar':(cx,cy+lh*.15,cx+max(1,2.4*k),cy+lh*.85),'block':(cx,cy+lh*.12,cx+cw,cy+lh*.88),'line':(cx,cy+lh*.8,cx+cw,cy+lh*.88)}[c['cursor']]
        a.rectangle(box,fill=over(q['cursor'],150) if c['cursor']=='block' else q['cursor'])
    low=foot(c,k)
    if low:
        a.rectangle((0,h-low,w,h),fill=q['bar']);ui=face('Segoe UI',max(5,round(look(c,'ui_size')*.8*k)));y=h-low/2;edge=18*k
        a.text((edge,y),c['language'],font=ui,fill=q['dim'],anchor='lm');a.text((w-edge,y),f'Ln {line+1}, Col {column+1}',font=ui,fill=q['dim'],anchor='rm')
    if bar:im.paste(titlebar(source,theme,w,bar,k),(0,0))
    im.putalpha(window(w,h,radius*k));return im

def sound(c,rate):
    """Short deterministic key clicks, made here. Returns (sample index, pcm) pairs."""
    level=c['typing']['sound']/100
    if not level:return []
    return [(round(t*rate),click(i%5,rate)*level*.35) for i,t in enumerate(clicks(c))]
@lru_cache(8)
def click(n,rate):
    rng=np.random.default_rng(40+n);x=np.arange(int(rate*.045))/rate
    return ((rng.normal(size=len(x))*np.exp(-x*420)+.6*np.sin(2*np.pi*(190+22*n)*x)*np.exp(-x*110))*.6).astype(np.float32)
