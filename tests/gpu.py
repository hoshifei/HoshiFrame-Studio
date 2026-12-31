"""GPU and CPU compositing must agree. Uses an invisible surface, so it needs a desktop session."""
import tempfile,threading,traceback
from copy import deepcopy
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from PySide6.QtGui import QGuiApplication
from engine import gpu,fx
from engine.project import new,clip,edit
from engine.media import Render,probe
from engine.art import make

def picture(path,w=900,h=600):
    y,x=np.mgrid[0:h,0:w].astype('f')
    im=Image.fromarray(np.stack([120+110*np.sin(x/60),120+110*np.sin(y/45),120+110*np.sin((x+y)/80)],2).clip(0,255).astype('u1'))
    d=ImageDraw.Draw(im);d.rectangle((120,90,330,240),fill='white');d.ellipse((500,300,760,520),fill='#d02040');d.text((300,300),'Hoshi',fill='black',font_size=70);im.save(path)

def main():
    with tempfile.TemporaryDirectory() as folder:
        src=Path(folder)/'a.png';picture(src)
        base=new(960,540,30);base['media']['a']=probe(src,30)
        def scene(*items,layers=()):
            p=deepcopy(base)
            for i,item in enumerate(items):
                c=clip(p,'a','V'+str(i+1),0);c.update(deepcopy(item));p['clips'].append(c)
            if layers:p['layers']=[make(k,0,90,**v) for k,v in layers]
            return p
        cases={'rotate':scene({},dict(rotation=17,scale=60,opacity=80)),'zoom':scene(dict(keys={'scale':{'0':80,'40':150}})),'move':scene({},dict(scale=50,x=120,y=-60,anchor_x=20,rotation=-30,crop_left=20)),
            'color':scene(dict(brightness=120,contrast=130,saturation=60)),'blur':scene(dict(blur=14)),'fade':scene({},dict(scale=70,blur=2,fadeIn=30)),
            'glass':scene({},layers=[('Glass panel',dict(width=500,height=400)),('Bubble',dict(x=250,y=300)),('Text',dict(text='Layer'))]),
            'grade and mask':scene(dict(blur=1,mask=dict(shape='Ellipse',x=500,y=500,width=700,height=700,feather=40,invert=False)))}
        for name in fx.SPEC:
            cases[name]=scene({},dict(scale=70,rotation=6,keys={'x':{'0':-200,'30':200}} if name=='Motion blur' else {},effects=[fx.item(name,80,**({'exposure':.5,'contrast':20,'temperature':30,'shadows':25,'saturation':20} if name=='Color adjust' else {'radius':10,'strength':250} if name=='Sharpen' else {}))]))
        for name in fx.SPEC:
            if name!='Color adjust':assert np.abs(np.asarray(Render().picture(cases[name],12,480),float)-np.asarray(Render().picture(scene({},dict(scale=70,rotation=6,keys={'x':{'0':-200,'30':200}} if name=='Motion blur' else {})),12,480),float)).mean()>.15,name+' has no visible effect'
        # Values are keyed at source frames and validated.
        keyed=scene(dict(effects=[dict(fx.item('Gaussian blur'),pkeys={'radius':{'0':0,'30':60}})]));r=Render();r.gpu=False
        assert np.asarray(r.picture(keyed,0),float).std()>np.asarray(r.picture(keyed,30),float).std()+2
        for bad in (dict(radius=-1),dict(nope=1),dict(radius='a')):
            try:edit(base|{'clips':scene({})['clips']},[dict(action='effects',id=scene({})['clips'][0]['id'],items=[dict(name='Gaussian blur',amount=50,enabled=True,params=bad)])]);raise SystemExit('Accepted '+str(bad))
            except (ValueError,StopIteration,KeyError):pass
        print('PASS parameter effects, keys and validation on the CPU')
        for name,p in cases.items():
            for width in (960,480):
                c=Render();c.gpu=False;g=Render();a=np.asarray(c.picture(p,12,width),float);b=np.asarray(g.picture(p,12,width),float)
                assert g.compositor!='CPU',(name,gpu.state)
                diff=np.abs(a-b);print(f'{name:22}{width:5} mean {diff.mean():.2f} p99 {np.percentile(diff,99):.0f}')
                assert diff.mean()<1.6,name
        # A driver error redraws the frame on the CPU.
        g=Render();old=gpu.Gpu.read;gpu.Gpu.read=lambda *a:(_ for _ in ()).throw(RuntimeError('test'))
        c=Render();c.gpu=False
        assert np.array_equal(np.asarray(g.picture(cases['blur'],5)),np.asarray(c.picture(cases['blur'],5))) and not gpu.state['ready'];gpu.Gpu.read=old
        print('PASS GPU and CPU agree, and errors fall back to the CPU on',gpu.state['name'])

if __name__=='__main__':
    app=QGuiApplication([]);result=[]
    if not gpu.prepare():raise SystemExit('No GPU surface: '+gpu.state['reason'])
    def work():
        try:main();result.append(1)
        except BaseException:traceback.print_exc()
        finally:gpu.release()
    t=threading.Thread(target=work);t.start();t.join()
    import os,sys;sys.stdout.flush();sys.stderr.flush();os._exit(0 if result else 1)
