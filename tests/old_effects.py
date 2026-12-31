"""The older one-amount effects look the same on the graphics card and the processor. Needs a desktop session."""
import time,sys
import numpy as np
from PIL import Image,ImageDraw
from PySide6.QtGui import QGuiApplication
from engine import gpu,fx,fx_old
from engine.effects import single,apply_to
def main():
    y,x=np.mgrid[0:360,0:640].astype('f');im=Image.fromarray(np.stack([120+110*np.sin(x/60),120+110*np.sin(y/45),120+110*np.sin((x+y)/80)],2).clip(0,255).astype('u1'));d=ImageDraw.Draw(im);d.rectangle((60,50,190,140),fill='white');d.ellipse((400,180,560,320),fill='#d02040');d.text((200,200),'Hoshi',fill='black',font_size=50)
    clear=im.convert('RGBA');clear.putalpha(Image.fromarray(np.clip(x/2,0,255).astype('u1')));g=gpu.current();assert g,'no graphics card context';worst=[]
    for name in sorted(fx_old.CARD):
        for source in (im,clear):
            for value in (35,100):
                c=dict(start=7,length=90,effects=[dict(name=name,amount=value,enabled=True)]);a=single(source,name,value,c,12,640).convert('RGBA');q=fx.Pic(source,g);apply_to(q,c,12,640);b=q.pil().convert('RGBA')
                a,b=[np.asarray(v,'f') for v in (a,b)];seen=a[...,3:]>8;e=(np.abs(a-b)[...,:3]*seen).mean()/max(.05,seen.mean());worst.append((round(float(e),2),name,value,source.mode));assert np.abs(a-b)[...,3].max()<=1,(name,'alpha');q.free()
    worst.sort(reverse=True);print('largest mean differences of 255',worst[:4]);assert worst[0][0]<2.5,worst[:8]
    big=im.resize((1920,1080));times={}
    for label,card in (('processor',None),('graphics card',g)):
        c=dict(start=0,length=90,effects=[dict(name=n,amount=60,enabled=True) for n in ('Glow','Vignette','Grain')]);n=3 if card is None else 12;t=time.perf_counter()
        for i in range(n):q=fx.Pic(big,card);apply_to(q,c,i,1920);q.pil();q.free()
        times[label]=round((time.perf_counter()-t)/n*1000,1)
    print('PASS old effects',len(fx_old.CARD),'effects, ms per 1080p frame with upload and read back',times)
if __name__=='__main__':
    app=QGuiApplication(sys.argv);gpu.prepare();main()
