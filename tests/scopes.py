"""Scopes against pictures with known values, their speed, and the panel."""
import os,sys,tempfile,time,math
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(50,exit=True)
import numpy as np
from PIL import Image
from PySide6.QtCore import QSettings
from engine import scopes
def full(rgb):return np.broadcast_to(np.array(rgb,'uint8'),(90,160,3)).copy()
def lit(img):return np.argwhere(img.max(-1)>20)
def engine():
    # A flat grey of 128 is one line at 50 % in waveform and parade, one bar in the histogram, one dot in the middle of the vectorscope.
    a=full((128,)*3);rows=set(lit(scopes.draw('Waveform',a))[:,0]);assert rows=={255-128},rows;assert set(lit(scopes.draw('Parade',a))[:,0])=={127}
    assert set(lit(scopes.draw('Histogram',a))[:,1])=={128};dots=lit(scopes.draw('Vectorscope',a));assert len(dots)==1 and abs(dots[0]-128).max()<=1,dots
    # Luma of the primaries as in Rec. 709.
    for rgb,part in (((255,0,0),.2126),((0,255,0),.7152),((0,0,255),.0722),((255,255,255),1),((0,0,0),0)):
        row=lit(scopes.draw('Waveform',full(rgb)))[:,0] if part else [255-np.argmax(scopes.glow(scopes.grid(np.zeros((9,9),int),255-np.zeros((9,9),int)),1).max(1)[::-1])];assert abs((255-np.mean(row))/255-part)<.004,(rgb,np.mean(row))
    # 75 % colour bars land in their boxes. Reference values: Cb and Cr of Rec. 709 for full range RGB.
    known={'R':(-.0859,.3745),'G':(-.2888,-.3402),'B':(.3745,-.0343)}
    for name,rgb in scopes.TARGETS.items():
        y,x=lit(scopes.draw('Vectorscope',full(rgb)))[0];u,v=scopes.point(rgb);assert abs(x/255-u)<.005 and abs(y/255-v)<.005,(name,x,y)
        if name in known:cb,cr=scopes.chroma(np.array(rgb,'f'));assert abs(cb-known[name][0])<.002 and abs(cr-known[name][1])<.002,(name,cb,cr)
    # Parade keeps channels apart: a pure red picture is high in the first third only.
    p=scopes.draw('Parade',full((200,0,0)));assert set(lit(p[:,:85])[:,0])=={55} and set(lit(p[:,90:])[:,0])=={255}
    # A ramp is a straight diagonal, and left stays left.
    ramp=np.repeat(np.tile(np.arange(256,dtype='uint8'),(64,1))[...,None],3,-1);w=lit(scopes.draw('Waveform',ramp));assert all(r==255-c for r,c in w) and len(w)==256
    # Skin of light and dark complexions lies close to the line.
    for rgb in ((241,194,165),(198,134,102),(141,85,56),(84,52,38)):b,r=scopes.chroma(np.array(rgb,'f'));assert abs(math.degrees(math.atan2(r,b))%360-scopes.SKIN)<14,(rgb,math.degrees(math.atan2(r,b)))
    m=scopes.measure(Image.fromarray(np.concatenate([full((255,255,255))[:45],full((0,0,0))[:45]])));assert m['clipped_white_percent']==50 and m['crushed_black_percent']==50 and m['luma_percent']['average']==50 and m['saturation_percent']==0,m
    rng=np.random.default_rng(1);frame=Image.fromarray(rng.integers(0,255,(1080,1920,3),dtype='uint8'));t=time.perf_counter()
    for _ in range(5):
        a=scopes.sample(frame,40000)
        for k in scopes.KINDS:scopes.draw(k,a)
    cost=(time.perf_counter()-t)/5*1000;assert cost<45,cost;print(f'PASS accuracy with known pictures, four scopes in {cost:.0f} ms')
def panel(root,shots):
    import studio
    from studio import start,Home,save,new
    from engine.project import edit
    app=start()
    def spin(s=.25):
        stop=time.monotonic()+s
        while time.monotonic()<stop:app.processEvents();time.sleep(.002)
    x=np.linspace(0,1,640);pic=np.stack([np.tile(255*x,(360,1)),np.tile(120+100*np.sin(x*9),(360,1)),np.tile(255*(1-x),(360,1))],-1).astype('uint8');Image.fromarray(pic).save(root/'a.png')
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);p=new();p['media']['m']=dict(path=str(root/'a.png'),kind='image',width=640,height=360,frames=100,audio=False);p=edit(p,[dict(action='append',media='m',track='V1',at=0)]);path=root/'a.hoshiproject';save(path,p);h=Home();h.open(path);e=h.live.editor;e.resize(1600,900);e.show();spin(.4)
    s=e.scopes;e.switch_page('Scopes');spin(.5);assert s.isVisible() and len(s.shown())==4 and all(s.traces[k].image for k in s.shown());assert 0<s.cost<.2,s.cost
    if shots:e.grab().save(str(shots/'scopes.png'))
    s.focus('Vectorscope');spin();assert s.shown()==('Vectorscope',) and s.traces['Vectorscope'].width()>s.width()*.9 and not s.traces['Parade'].isVisible();s.focus('Vectorscope');spin();assert len(s.shown())==4
    # Freeze keeps the traces, although the picture changes.
    s.freeze.setChecked(True);before=s.traces['Waveform'].image;e.apply([dict(action='set',id=e.p['clips'][0]['id'],key='brightness',value=20)]);spin(.4);assert s.traces['Waveform'].image is before;s.freeze.setChecked(False);s.touch();spin(.3);assert s.traces['Waveform'].image!=before
    # Program and source are separate measurements.
    e.media.setCurrentRow(0);spin(.5);dark=s.traces['Waveform'].image;s.origin.setCurrentIndex(1);spin(.4);assert s.pictures[True] is not None and s.traces['Waveform'].image!=dark
    e.panels.maximize(e.scopes_dock);spin();assert s.columns==4 or s.columns==2;e.panels.restore();spin();e.switch_page('Color');spin();assert s.isVisible() and e.color_dock.isVisible()
    if shots:e.grab().save(str(shots/'color.png'))
    e.switch_page('Essential');spin();s.cost=0;e.seek(3);spin();assert s.cost==0,'hidden scopes must not work';e.save();e.close();h.close();print('PASS scopes panel')
if __name__=='__main__':
    if len(sys.argv)<2 or sys.argv[1]!='panel':engine()
    if len(sys.argv)<2 or sys.argv[1]!='engine':
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:panel(Path(d).resolve(),Path(sys.argv[2]) if len(sys.argv)>2 else None)
