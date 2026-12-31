"""2D graphics: the vocabulary, hostile texts and SVG files, exact pixels, motion, and use on the timeline and in the render process."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(90,exit=True)
home=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);os.environ['LOCALAPPDATA']=home.name
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
app=QApplication(sys.argv[:1])
from engine import flat,flat_draw as D,flat_shapes as F,scenes3d,scene_language as L
from engine.project import new,edit,save,read as load,clone
from engine.media import Render
layer=lambda text,**k:dict(scene=text,length=150,kind='2D Graphic')|k
def scene(text,aspect=16/9,**k):return D.of_layer(layer(text,**k),30,aspect)
def draw(text,t=0,w=1920,h=1080,**k):return np.asarray(D.picture(scene(text,w/h,**k),t,w,h)).astype(int)
def bad(text,*words,line=None):
    try:scene(text)
    except L.SceneError as exc:assert all(w in exc.text for w in words) and (line is None or exc.line==line),(text[:60],exc.line,exc.text);return
    raise SystemExit('accepted: '+text[:80])
def language():
    bad('import os','import',line=1);bad('open("x")','not known');bad('rect((1,2,3))','two numbers');bad('sphere(1)','not known');bad('rect(radius="a")','number');bad('path("M 0 0 L")','number');bad('path("rm -rf")','unknown letter')
    bad('for i in range(5000):\n    rect((9,9))','objects');bad('while True:\n    pass','too much work');bad('c=circle(5)\ncopies(c, grid(200,200,1))','5000');bad('a=group("a")\nwith a:\n    b=circle(9)\nset("a",mask=b)','inside');bad('a=circle(9)\nset(a,mask=a)','itself');bad('image("x")','no file');bad('text("a", weight=5)','100');bad('path("M0 0'+' L1 1'*20001+'")','at most');bad('rect(sise=(1,1))','size')
    s=scene('def chip(x, label):\n    with group(position=(x, 100)):\n        rect((90, 40), 20, fill="gold")\n        text(label, size=20, fill="black")\nfor i, w in enumerate(["a","b","c"]):\n    chip(100+i*100, w)');assert len(s.things)==9 and s.still
    assert set(flat.API)>={*flat.SHAPES,*flat.PICTURES,*flat.SETTINGS,'group'}|set(flat.FUNCTIONS)-{'print','min','max'},set(flat.FUNCTIONS)-set(flat.API)
def pixels():
    a=draw('rect((400,200), position=(960,540), fill="#ff0000")');assert tuple(a[540,960])==(255,0,0,255) and a[540,761,3]==255 and a[540,758,3]==0 and a[441,960,3]==255 and a[438,960,3]==0
    # The same graphic at another size is the same picture, only finer.
    t='background("#101030")\ncircle(200, position=(cx,cy), fill="#ff8800", fill2="#2200ff", gradient="linear", angle=30)\ntext("Sharp", size=160, position=(cx, cy+320))';one=draw(t);four=np.asarray(Image.fromarray(draw(t,w=3840,h=2160).astype('u1')).resize((1920,1080),Image.Resampling.BOX)).astype(int);assert np.abs(one-four).mean()<.4,np.abs(one-four).mean()
    # Order, opacity, blend, groups, clip, masks.
    a=draw('rect((99,99), position=(200,200), fill="red", z=2)\nrect((99,99), position=(200,200), fill="blue")');assert a[200,200,0]>200
    a=draw('background("black")\nwith group("g", opacity=.5):\n    rect((200,200), position=(300,300), fill="white")\n    rect((200,200), position=(300,300), fill="white")');assert abs(a[300,300,0]-128)<=2,'group opacity counts once'
    a=draw('background("#808080")\nrect((200,200), position=(300,300), fill="#808080", blend="multiply")');assert abs(a[300,300,0]-64)<=2
    a=draw('with group("g", clip="M 0 0 L 300 0 L 300 300 L 0 300 Z"):\n    rect((900,900), fill="red", position=(300,300))');assert a[200,200,3]==255 and a[200,320,3]==0
    for mode,inside,outside in (('alpha',255,0),('inverted',0,255)):
        a=draw(f'm=circle(100)\nwith group("g", position=(500,400)):\n    n=circle(100, position=(50,0))\n    rect((600,600), fill="red", mask=n, mask_mode="{mode}")\nset(m, visible=0)');assert abs(a[400,550,3]-inside)<=1 and abs(a[400,300,3]-outside)<=1,(mode,a[400,550],a[400,300])
    # Soft effects stay inside of their picture and keep the middle.
    a=draw('rect((300,300), position=(960,540), fill="white", shadow="black", shadow_offset=(0,100), shadow_blur=20, shadow_opacity=1)');assert tuple(a[540,960])==(255,)*4 and a[760,960,3]>200 and a[760,960,0]<5 and a[300,960,3]==0
    a=draw('rect((300,300), position=(960,540), fill="white", blur=20)');assert abs(a[540,811,3]-128)<9 and a[540,960,3]>=254
    # A mask inside of a blurred group sits at the same place as without the blur.
    q='with group("g", position=(500,400){}):\n    n=circle(100)\n    rect((600,600), fill="red", mask=n)';d=np.abs(draw(q.format(''))-draw(q.format(', blur=0.2')))[...,3];assert (d>90).sum()<900,(d>90).sum()
def motion():
    a='line((100,500), (1100,500), stroke="white", stroke_width=20, cap="butt", trim_end=ramp(0,1,0,1,"linear"))';assert draw(a,.5)[500,590,3]==255 and draw(a,.5)[500,612,3]==0
    a='path("M 0 0 L 200 0 L 200 200 L 0 200 Z", to="M 100 0 L 200 100 L 100 200 L 0 100 Z", morph=ramp(0,1,0,1,"linear"), fill="white", position=(300,300))';areas=[draw(a,t)[...,3].sum()/255 for t in (0,.5,1)];assert abs(areas[0]-40000)<300 and abs(areas[2]-20000)<300 and 20000<areas[1]<40000,areas
    a='circle(20, position=follow("M 100 100 L 1100 100", 0, 1, "linear"))';x=np.nonzero(draw(a,.5)[100,:,3])[0];assert abs(x.mean()-600)<3
    t='text("Letters", size=200, position=(cx,cy), reveal=ramp(0,1,0,1,"linear"), style="{}", by="{}")';full=draw(t.format('rise','letter'),2)[...,3].sum()
    for style in flat.LETTERS['style']['choices']:n=[draw(t.format(style,'letter'),q)[...,3].sum() for q in (.0,.4,2)];assert n[0]==0 and 0<n[1]<full and n[2]==full,(style,n,full)
    assert draw(t.format('type','word'),.99)[...,3].sum()==full
    c='counter(ramp(0,2,0,1234.5,"linear"), digits=1, prefix="$", separator=" ")';s=scene(c);assert D.number_text(D.View(s,2),s.things[0])=='$1 234.5'
    s='c=circle(10, position=ramp(0,1,(0,0),(0,100),"linear"))\ncopies(c, [(100,100),(200,100)], delay=0.5)';a=draw(s,.5)[...,3];assert a[150,100]==255 and a[100,200]==255
    b='motion_blur(360, 8)\nrect((40,40), fill="white", position=ramp(0,1,(100,300),(1300,300),"linear"))';a=draw(b,.5)[300,:,3];assert 0<a[(a>0)].min()<90 and (a>0).sum()>60
    a='circle(10+100*audio("bass"), position=(cx,cy))';sound=dict(rate=30,bands=dict(bass=[0]*15+[255]*60));from engine.scene_gl import sound_of;s=scene(a);f=sound_of(dict(sound=sound));assert np.asarray(D.picture(s,1,960,540,f))[...,3].sum()>50*np.asarray(D.picture(s,.1,960,540,f))[...,3].sum()
SVG='''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 200 100" width="400"><defs><linearGradient id="g"><stop offset="0" stop-color="#f00"/><stop offset="1" style="stop-color:#00f"/></linearGradient></defs>
<style>.a{fill:#0f0}</style><script>alert(1)</script><rect class="a" id="left" width="100" height="100" onclick="x()"/><g transform="translate(100 0) scale(2)"><circle cx="25" cy="25" r="25" fill="url(#g)"/></g>
<image href="http://example.com/a.png"/><use xlink:href="other.svg#x"/><path d="M10,10a5 5 0 0110 0z" fill="none" stroke="red" stroke-width="2"/><text x="20" y="90" font-size="12">it's "ok"</text></svg>'''
def drawings(root):
    s=F.read_svg(SVG);assert (s.width,s.height)==(200,100) and len(s.shapes)==4 and any('Scripts' in w for w in s.warnings) and any('Links' in w for w in s.warnings) and any('Pictures' in w for w in s.warnings),(len(s.shapes),s.warnings)
    for text,word in (('<!DOCTYPE a [<!ENTITY x "y">]><svg>&x;</svg>','entities'),('<!DOCTYPE a [<!ENTITY x SYSTEM "file:///c:/windows/win.ini">]><svg>&x;</svg>','entities'),('<html/>','not an SVG'),('<svg><g>','not a valid'),('<svg>'+'<g>'*70+'</g>'*70+'</svg>','complex'),('<svg>'+'<rect width="1" height="1"/>'*20001+'</svg>','complex'),('<svg viewBox="0 0 9 9"><g id="a"><use href="#a"/></g></svg>','complex')):
        try:F.read_svg(text);raise SystemExit('accepted '+text[:60])
        except ValueError as exc:assert word in str(exc),(text[:50],str(exc))
    f=root/'a.svg';f.write_text(SVG,'utf8');files=dict(logo=dict(path=str(f),kind='drawing'));a=draw('svg("logo", width=1000, position=(cx,cy))',assets=files);assert tuple(a[540,600][:3])==(0,255,0) and a[540,1250,3]==255 and a[540,1000,0]>200 and a[540,1420,2]>200,(a[540,600],a[540,1000],a[540,1420])
    # As text every part can be edited. It is the same picture.
    text=F.to_text(s,'logo',1000,cx-500 if (cx:=960) else 0,540-250);b=draw(text);assert np.abs(a-b)[...,3].mean()<1.2,np.abs(a-b).mean();assert 'name="left"' in text
    try:draw('image("logo")',assets=files);raise SystemExit('image with svg')
    except L.SceneError as exc:assert 'svg()' in exc.text
def timeline(root):
    p=new(1280,720,30);p=edit(p,[dict(action='layer',mode='add',kind='2D Graphic',at=0,length=90)]);v=p['layers'][0];q=edit(p,[dict(action='layer',mode='scene',id=v['id'],do='set',object='title',properties=dict(size=90))]);assert q['layers'][0]['revisions'][-1]['changes'] and 'set("title", size=90)' in q['layers'][0]['scene']
    try:edit(q,[dict(action='layer',mode='scene',id=v['id'],do='append',source='nonsense(')]);raise SystemExit('broken text accepted')
    except ValueError:pass
    q=edit(q,[dict(action='layer',mode='scene',id=v['id'],do='key',object='title',property='opacity',frames=[[0,0],[1,1]])]);save(root/'a.hoshiproject',q);q=load(root/'a.hoshiproject');r=Render();a=np.asarray(r.picture(q,60,1280)).astype(int);b=np.asarray(r.picture(q,0,1280)).astype(int);r.close();assert a.max()>200 and np.abs(a-b).mean()>1
    # Trimmed, moved and drawn over a clip with transparency, in the process of its own.
    q=edit(q,[dict(action='layer',mode='set',id=v['id'],properties=dict(scene='circle(200, position=(cx,cy), fill="#00ff00")'))]);from engine import worker;out=root/'a.mp4'
    import threading;worker.deliver(q,str(out),threading.Event(),lambda *_:None,stop=20);r=Render();import av
    with av.open(str(out)) as c:f=next(c.decode(video=0)).to_ndarray(format='rgb24').astype(int)
    a=np.asarray(r.picture(q,0,1280).convert('RGB')).astype(int);r.close();assert np.abs(a-f).mean()<2 and f[360,640,1]>240,np.abs(a-f).mean();worker.close()
    from engine.typing import sync
    p=edit(q,[dict(action='layer',mode='scene',id=v['id'],do='source',source=flat.START),dict(action='layer',mode='add',kind='Code',at=0,length=90)]);c=p['layers'][-1];p=edit(p,[dict(action='layer',mode='sync',id=c['id'],source='scene',scene=v['id'])]);assert 'code' in p['layers'][-1]
if __name__=='__main__':
    root=Path(home.name)
    for fn in (language,pixels,motion):t=time.time();fn();print(fn.__name__,round(time.time()-t,1),'s')
    drawings(root);timeline(root);print('PASS flat');sys.stdout.flush();os._exit(0)
