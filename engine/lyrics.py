"""Known lyrics put on the times of recognised words. The text is always the given one. Lines that recognition did not
confirm get an estimated time and say so."""
import difflib,re
from .timing import rate

def read(text,fps):
    """Lines of a song. LRC time stamps are used when the text has them. Returns (lines, cues or None)."""
    if not isinstance(text,str) or not text.strip() or len(text)>100000:raise ValueError('Paste the lyrics first.')
    lines=[];timed=[];shift=re.search(r'^\[offset:([+-]?\d+)\]',text,re.M|re.I);shift=int(shift[1])/1000 if shift else 0
    for row in text.replace('\r','').split('\n'):
        stamps=re.findall(r'\[(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)\]',row);words=re.sub(r'\[[^\]]*\]|<\d[^>]*>','',row).strip()
        if not words:continue
        lines.append(words[:300]);timed+=[(max(0,int(m)*60+float(s.replace(':','.'))-shift),words[:300]) for m,s in stamps]
    if not lines or len(lines)>2000:raise ValueError('Paste 1 to 2000 lines of lyrics.')
    if not timed:return lines,None
    timed.sort();out=[]
    for i,(t,w) in enumerate(timed):
        stop=min(timed[i+1][0] if i+1<len(timed) else t+4,t+8);a=round(t*fps);out.append(dict(at=a,stop=max(a+1,round(stop*fps)),text=w))
    return lines,out
def plain(w):return re.sub(r"[^\w]",'',w.casefold())
def align(words,lines,fps,start,stop):
    """cues with at, stop, text, matched (share of recognised words) and estimated."""
    tokens=[(plain(w),i) for i,l in enumerate(lines) for w in l.split() if plain(w)];heard=[plain(w['text']) for w in words]
    if not tokens:raise ValueError('Paste the lyrics first.')
    hit={}
    for block in difflib.SequenceMatcher(None,[t for t,_ in tokens],heard,autojunk=False).get_matching_blocks():
        for k in range(block.size):hit[block.a+k]=block.b+k
    # A near spelling between two sure neighbours counts too.
    for i,(t,_) in enumerate(tokens):
        if i in hit:continue
        lo=max((hit[j] for j in hit if j<i),default=-1);hi=min((hit[j] for j in hit if j>i),default=len(heard))
        best=max(((difflib.SequenceMatcher(None,t,heard[k]).ratio(),k) for k in range(lo+1,min(hi,lo+6))),default=(0,0))
        if best[0]>=.7:hit[i]=best[1]
    rows=[]
    for i,text in enumerate(lines):
        mine=[k for k,(_,l) in enumerate(tokens) if l==i];found=[k for k in mine if k in hit];share=len(found)/max(1,len(mine));rows.append(dict(text=text,matched=round(share,2),n=max(1,len(mine)),found=found,first=mine[0] if mine else 0))
    for r in rows:
        good=r['found'] and r['matched']>=.34
        if good:
            each=.3*fps;a=words[hit[r['found'][0]]]['at']-(r['found'][0]-r['first'])*each;b=words[hit[r['found'][-1]]]['stop']+(r['first']+r['n']-1-r['found'][-1])*each;r['at'],r['stop']=a,max(a+1,b)
        r['estimated']=not good
    # Unconfirmed lines share the gap between their confirmed neighbours by their number of words.
    i=0
    while i<len(rows):
        if not rows[i]['estimated']:i+=1;continue
        j=i
        while j<len(rows) and rows[j]['estimated']:j+=1
        a=rows[i-1]['stop'] if i else start;b=rows[j]['at'] if j<len(rows) else stop;b=max(b,a+(j-i));total=sum(r['n'] for r in rows[i:j]);t=a
        for r in rows[i:j]:step=min((b-a)*r['n']/total,r['n']*.8*fps+fps);r['at'],r['stop']=t,t+step;t+=(b-a)*r['n']/total
        i=j
    out=[];last=start
    for r in rows:
        a=max(last,min(stop-1,round(r['at'])));b=max(a+1,min(stop,round(r['stop'])))
        if a>=stop:break
        out.append(dict(at=a,stop=b,text=r['text'],matched=r['matched'],estimated=r['estimated']));last=b
    return dict(cues=out,confirmed=sum(not r['estimated'] for r in out),estimated=sum(r['estimated'] for r in out),lines=len(lines))
