import re,math
from functools import lru_cache
from PIL import ImageFont,ImageDraw
from pathlib import Path

def valid(items):
    if type(items)!=list or len(items)>20000:raise ValueError('Invalid caption list')
    for c in items:
        if not isinstance(c['text'],str) or not 0<len(c['text'])<=2000 or not all(type(c[k])==int for k in ('at','stop')) or not 0<=c['at']<c['stop']<=10000000:
            raise ValueError('Use text and increasing caption times')

def parse(text,fps):
    def frame(t):
        parts=t.replace(',','.').split(':')
        return round(sum(float(v)*60**i for i,v in enumerate(reversed(parts)))*fps)
    result=[]
    for block in re.split(r'\n\s*\n',text.strip().replace('\r','')):
        lines=block.splitlines()
        for i,row in enumerate(lines):
            if '-->' in row:
                start,stop=row.split('-->')
                result.append(dict(at=frame(start.strip()),stop=frame(stop.split()[0]),text='\n'.join(lines[i+1:]).strip()))
                break
    if not result:raise ValueError('No timed cues found')
    valid(result)
    return result

def subtitle(items,fps,vtt=False):
    def stamp(f):
        seconds,ms=divmod(round(f*1000/fps),1000)
        return f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}'+('.' if vtt else ',')+f'{ms:03}'
    return ('WEBVTT\n\n' if vtt else '')+''.join(f"{i}\n{stamp(c['at'])} --> {stamp(c['stop'])}\n{c['text']}\n\n" for i,c in enumerate(sorted(items,key=lambda c:c['at']),1))

@lru_cache(12)
def font(size):
    for name in ('segoeuib.ttf','DejaVuSans.ttf'):
        try:return ImageFont.truetype(name,size)
        except OSError:pass
    return ImageFont.load_default(size)

STYLES=('Classic','Box','Word highlight','Word box','Pop words','Karaoke fill','Rise')
STYLE=dict(style='Classic',font='Segoe UI Bold',size=60,y=900,color='#ffffff',accent='#ffd84d',words=0,upper=False)
def valid_style(s):
    from . import fonts
    ok=isinstance(s,dict) and not set(s)-set(STYLE) and s.get('style','Classic') in STYLES and fonts.ok(s.get('font','Segoe UI Bold')) and type(s.get('upper',False))==bool
    ok=ok and all(type(s.get(k,STYLE[k]))==int and a<=s.get(k,STYLE[k])<=b for k,a,b in (('size',20,200),('y',50,1000),('words',0,12))) and all(re.fullmatch('#[0-9A-Fa-f]{6}',str(s.get(k,'#ffffff'))) for k in ('color','accent'))
    if not ok:raise ValueError('Caption style: '+', '.join(STYLES)+'. size 20–200, y 50–1000, words 0–12, RGB hex colors')

def timed(c):
    """Words with start and end frames. Length decides how a cue is shared, because cues hold no word times."""
    words=c['text'].split();weight=[len(w)+2 for w in words];total=sum(weight);out=[];at=c['at']
    for w,n in zip(words,weight):b=at+(c['stop']-c['at'])*n/total;out.append((w,at,b));at=b
    return out

def animated(size,p,f,s):
    from .motion import face
    from .timing import rate
    w,h=size;size=max(8,round(min(h,w*.75)*s['size']/1000));full=None;style=s['style'];fps=rate(p);im=None
    from PIL import Image,ImageColor
    for c in p.get('captions',[]):
        if not c['at']<=f<c['stop']:continue
        words=timed(c)
        if s['words']:
            now=next((i for i,(_,a,b) in enumerate(words) if f<b),len(words)-1);first=now//s['words']*s['words'];words=words[first:first+s['words']]
        if not words:continue
        ink=face(s['font'],size);rows=[[]];x=0;gap=ink.getlength(' ')
        for word,a,b in words:
            word=word.upper() if s['upper'] else word;n=ink.getlength(word)
            if rows[-1] and x+n>w*.86:rows.append([]);x=0
            rows[-1].append((word,a,b,x,n));x+=n+gap
        im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im);step=size*1.28;top=h*s['y']/1000-step*(len(rows)-1);line=max(1,size//14);start=words[0][1];enter=min(1,(f-start)/fps/.22) if style=='Rise' else 1
        for j,row in enumerate(rows):
            wide=row[-1][3]+row[-1][4];left=(w-wide)/2;y=top+j*step
            if style=='Box':d.rounded_rectangle((left-size*.35,y-size*.68,left+wide+size*.35,y+size*.68),size*.2,fill=(10,10,16,205))
            for word,a,b,x,n in row:
                on=a<=f<b;color=s['color'];use=ink;age=(f-a)/fps
                if style=='Pop words':
                    if f<a:continue
                    u=min(1,age/.2);zoom=1-(1-u)**2*.45+(.14*(1-abs(2*min(1,age/.24)-1)) if age<.24 else 0);use=face(s['font'],max(6,round(size*zoom)));color=s['accent'] if on else color
                elif style in ('Word highlight','Word box') and on:color=s['accent'] if style=='Word highlight' else color
                if style=='Word box' and on:d.rounded_rectangle((left+x-size*.14,y-size*.62,left+x+n+size*.14,y+size*.62),size*.16,fill=s['accent']);color='#14141c' if sum(ImageColor.getrgb(s['accent']))>380 else '#ffffff'
                dy=(1-enter)**3*size;alpha=round(255*enter)
                d.text((left+x+n/2,y+dy),word,font=use,fill=(*ImageColor.getrgb(color),alpha),anchor='mm',stroke_width=0 if style in ('Box',) or style=='Word box' and on else line,stroke_fill=(0,0,0,alpha))
                if style=='Karaoke fill' and f>=a:
                    part=min(1,(f-a+1)/max(1,b-a));cell=Image.new('RGBA',(math.ceil(n)+2*line+4,round(size*1.7)));ImageDraw.Draw(cell).text((n/2+line+2,cell.height/2),word,font=ink,fill=s['accent'],anchor='mm',stroke_width=line,stroke_fill='black')
                    cell=cell.crop((0,0,max(1,round(cell.width*part)),cell.height));im.alpha_composite(cell,(max(0,round(left+x-line-2)),max(0,round(y-size*.85))))
        if full:full.alpha_composite(im)
        else:full=im
    return full

def overlay(size,p,f):
    """Captions alone on a transparent picture, with a key that is equal for equal pictures."""
    active=[c for c in p.get('captions',[]) if c['at']<=f<c['stop']]
    if not p.get('burn',True) or not active:return None,None
    style=p.get('caption_style');key=('captions',size,repr([(c['text'],c['at'],c['stop']) for c in active]),repr(style),f if style else 0)
    def draw():
        if style:return animated(size,p,f,STYLE|style)
        from PIL import Image
        im=Image.new('RGBA',size);paint(im,p,f);return im
    return key,draw
def paint(canvas,p,f):
    if not p.get('burn',True):return
    style=p.get('caption_style')
    if style:
        im=animated(canvas.size,p,f,STYLE|style)
        if im:canvas.paste(im,(0,0),im)
        return
    active=[c['text'] for c in p.get('captions',[]) if c['at']<=f<c['stop']]
    if not active:return
    draw=ImageDraw.Draw(canvas)
    w,h=canvas.size
    size=max(8,round(min(h,w*.75)*.06))
    lines=[]
    for row in '\n'.join(active).splitlines():
        acc=''
        for word in row.split():
            trial=(acc+' '+word).strip()
            if acc and draw.textlength(trial,font=font(size))>w*.9:
                lines.append(acc);acc=word
            else:acc=trial
        lines.append(acc)
    draw.multiline_text((w//2,int(h*.9)),'\n'.join(lines[-5:]),font=font(size),fill='white',anchor='md',align='center',stroke_width=max(1,size//16),stroke_fill='black')
