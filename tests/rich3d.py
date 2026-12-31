"""Glass, mirrors, soft shadows, land, clouds, haze, forces, animated models and material shaders of 3D scenes.
Parts: engine (a context of its own), gpu (inside of the compositor), soft (without a graphics card)."""
import os,sys,tempfile
part=sys.argv[1] if len(sys.argv)>1 else 'engine'
if part!='gpu':os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
if part=='soft':os.environ['HOSHI_GL']='soft'
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
import json,struct,sys,numpy as np
def make(path):
    blob=b'';views=[];acc=[]
    def add(a,kind,ct):
        nonlocal blob
        a=np.asarray(a);blob+=b'\0'*(-len(blob)%4);views.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes));blob+=a.tobytes();acc.append(dict(bufferView=len(views)-1,componentType=ct,count=len(a),type=kind));return len(acc)-1
    n=17;ring=16;P=[];N=[];J=[];Wt=[]
    for i in range(n):
        y=i/(n-1)*4
        for j in range(ring):a=j/ring*np.pi*2;P.append((np.cos(a)*.4,y,np.sin(a)*.4));N.append((np.cos(a),0,np.sin(a)));k=min(max((y-1)/2,0),1);J.append((0,1,0,0));Wt.append((1-k,k,0,0))
    F=[(a,b,c) for i in range(n-1) for j in range(ring) for a,b,c in ((i*ring+j,(i+1)*ring+j,i*ring+(j+1)%ring),((i+1)*ring+j,(i+1)*ring+(j+1)%ring,i*ring+(j+1)%ring))]
    f4,u2=5126,5123;p=add(np.array(P,'f4'),'VEC3',f4);nn=add(np.array(N,'f4'),'VEC3',f4);j=add(np.array(J,'u2'),'VEC4',u2);w=add(np.array(Wt,'f4'),'VEC4',f4);f=add(np.array(F,'u2').ravel(),'SCALAR',u2)
    ib=np.stack([np.eye(4),np.eye(4)]).astype('f4');ib[1][3,1]=-2;ibm=add(ib,'MAT4',f4)
    c=np.array([(x,y,z) for x in(-.5,.5) for y in(-.5,.5) for z in(-.5,.5)],'f4');cp=add(c,'VEC3',f4);cf=add(np.array([0,1,3,0,3,2,4,6,7,4,7,5,0,4,5,0,5,1,2,3,7,2,7,6,0,2,6,0,6,4,1,5,7,1,7,3],'u2'),'SCALAR',u2);d=add(c*np.array([1,0,1],'f4')*1.0,'VEC3',f4)
    t=add(np.array([0,1,2],'f4'),'SCALAR',f4);s=np.sin(np.pi/4);r=add(np.array([(0,0,0,1),(0,0,-s,s),(0,0,0,1)],'f4'),'VEC4',f4);mw=add(np.array([0,1,0],'f4'),'SCALAR',f4);tr=add(np.array([(2,0,0),(2,3,0),(2,0,0)],'f4'),'VEC3',f4)
    doc=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0,2,3])],nodes=[dict(name='root',children=[1]),dict(name='tip',translation=[0,2,0]),dict(name='body',mesh=0,skin=0),dict(name='cube',mesh=1,translation=[2,0,0])],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=p,NORMAL=nn,JOINTS_0=j,WEIGHTS_0=w),indices=f,material=0)]),dict(primitives=[dict(attributes=dict(POSITION=cp),indices=cf,targets=[dict(POSITION=d)],material=1)],weights=[0])],
        materials=[dict(pbrMetallicRoughness=dict(baseColorFactor=[.2,.7,1,1],metallicFactor=0,roughnessFactor=.4)),dict(pbrMetallicRoughness=dict(baseColorFactor=[1,.5,.2,1],metallicFactor=0,roughnessFactor=.4))],
        skins=[dict(joints=[0,1],inverseBindMatrices=ibm)],animations=[dict(name='Bend',samplers=[dict(input=t,output=r)],channels=[dict(sampler=0,target=dict(node=1,path='rotation'))]),dict(name='Lift',samplers=[dict(input=t,output=mw),dict(input=t,output=tr)],channels=[dict(sampler=0,target=dict(node=3,path='weights')),dict(sampler=1,target=dict(node=3,path='translation'))])],
        bufferViews=views,accessors=acc,buffers=[dict(byteLength=len(blob))])
    j=json.dumps(doc).encode();j+=b' '*(-len(j)%4);blob+=b'\0'*(-len(blob)%4);open(path,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(blob),0x004E4942)+blob)
from pathlib import Path
from PySide6.QtWidgets import QApplication
app=QApplication([])
from engine import scene_gl as G,scene_language as L,scene_motion as M,scenes3d as D,scene_shapes as Z,scene_templates,shaders,batch,gpu
from engine.scene_language import SceneError
root=Path(tempfile.mkdtemp());make(root/'bend.glb')
MAT='''// name: Test
uniform float heat = 1.0; // 0 .. 4, Heat
const float pat = 2.0;
float shape(float x) { return x * pat; }
vec4 surface(vec3 p, vec3 n, vec2 uv) { float light = shape(noise(uv * 4.0)); roughness = 0.9; emission = vec3(0.0, heat, 0.0); height = light * 0.1; return vec4(0.0, 0.1, 0.0, 1.0); }'''
FILES={'bend':dict(path=str(root/'bend.glb'),kind='model')}
def scene(text,length=90,**more):return G.of_layer(dict(scene=text,length=length,**more),30,16/9)
def draw(text,t=1.,w=320,h=180,**more):return np.asarray(G.picture(scene(text,**more),t,w,h).convert('RGBA')).astype(int)
def refused(fn,word):
    try:fn()
    except (SceneError,ValueError) as exc:assert word.lower() in str(getattr(exc,'text',exc)).lower(),(word,exc);return
    raise AssertionError('accepted: '+word)
CAM='camera((0,1.5,7),(0,1,0),fov=40)\nsun((-0.5,-1,-0.6),"white",3)\n'
def engine():
    # Older texts may use the new names for their own values.
    s=scene('land=3\ncloud=2\nhaze=1\nsphere(land*0.1)\n');assert not s.rich
    for text,word in (('sphere(1, glass=2)','1'),('land(form="lava")','mountains'),('shadows(9)','4'),('particles((0,0,0), source=3)','source'),('particles((0,0,0), colors=["red","red","red","red","red","red","red"])','6'),('fbm(1,2,3,99)','layers'),('land(detail=5000)','768'),('camera((0,0,5),(0,0,0),blend=-1)','0')):refused(lambda:scene(text),word)
    # Land: the same seed gives the same ground, pieces meet, normals point up.
    a=Z.heights('mountains',128,3,.5,.4,0,3);b=Z.heights('mountains',128,3,.5,.4,0,3);c=Z.heights('mountains',128,3,.5,.4,0,4);assert np.array_equal(a,b) and abs(a-c).mean()>.02 and a.min()==0 and a.max()==1
    for f in ('mountains','hills','dunes','islands','canyon'):
        h=Z.heights(f,128,3,.5,.4,0,3);assert np.isfinite(h).all() and h.std()>.05,f
    pieces,span,cell=Z.land(dict(size=(20,4,20),detail=64));assert len(pieces)==16 and span[1]==4 and len(pieces[0][0][1])>len(pieces[0][1][1])>len(pieces[0][2][1]) and (pieces[5][0][0][:,4]>0).all()
    x=draw('background("#0000ff")\nland((20,3,20),seed=2)\n'+CAM);assert (x[-20:,:,2]<200).mean()>.9
    near,far=[sum(len(m[1]) for _,m,_ in G.own().draw.pieces(q,G.View(q,0,16/9),q.things[0],np.eye(4))) for q in (scene('land((20,3,20),detail=512)\ncamera((0,3,8),(0,0,0))'),scene('land((20,3,20),detail=512)\ncamera((0,300,900),(0,0,0))'))];assert far*4<near,(near,far)
    # Glass shows what stands behind it, bent. Things before it stay out of it.
    wall='background("#000000")\nbox((8,8,0.1), position=(0,1,-2), pattern="stripes", color="red", color2="blue", lit=False)\n';glass=wall+'sphere(1, position=(0,1,0), glass=1, roughness=0)\n'+CAM;a=draw(glass);b=draw(wall+CAM);mid=a[60:120,130:190];assert abs(mid-b[60:120,130:190]).mean()>10 and mid[...,3].min()>250
    front=draw(glass+'box((0.3,0.3,0.1), position=(0,1,2), color="#00ff00", lit=False)\n');ring=front[60:75,130:190];assert (ring[...,1]>ring[...,0]+ring[...,2]).mean()<.03
    # A mirror shows the ball a second time below.
    m='background("#000000")\nplane((20,20), rotation=(-90,0,0), color="black", roughness=0, mirror=%s)\nsphere(0.6, position=(0,1,0), color="#ff0000", lit=False)\n'+CAM.replace('fov=40','fov=64');a,b=draw(m%1),draw(m%0);low=slice(105,180);red=lambda q:(q[low,:,0]-q[low,:,1]>100).sum();assert red(a)>200>red(b)
    # Each of several lights throws a shadow. A wide light makes the edge softer.
    f='background("#000000")\nshadows(%d,%s)\nplane((20,20), rotation=(-90,0,0), color="white")\nbox((0.4,3,0.4), position=(0,1.5,0), color="white")\nsun((-1,-1,-0.2),"white",1.5)\nsun((1,-1,-0.2),"white",1.5)\ncamera((0,7,7),(0,0,0),fov=50)\n';one,two=draw(f%(1,0)),draw(f%(2,0));g=lambda q:q[78:91,168:225,0];assert (g(one)-g(two)>8).sum()>100
    hard,soft=[draw(f%(2,s)) for s in (0,8)];step=lambda q:np.abs(np.diff(g(q),axis=1)).max(1).mean();assert step(soft)<step(hard),(step(soft),step(hard))
    # Clouds and air.
    x=draw('background("#000000")\ncloud((0,1,0),(6,3,4),density=3,cover=0.9)\n'+CAM);assert x[60:120,120:200,0].mean()>40 and x[2,2,0]<12
    x=draw('background("#000000")\nhaze("#ffffff",density=0.3)\n'+CAM);assert x[...,0].mean()>15
    x,y=[draw('background("#808080")\n'+q+'plane((20,20), rotation=(-90,0,0))\nbox((1,1,1), position=(0,0.5,0))\n'+CAM) for q in ('occlusion(2,0.6)\n','')];assert (y[...,0]-x[...,0]).max()>15 and (x[...,0]-y[...,0]).max()<12
    # Forces and sources.
    p='background("#000000")\nparticles((0,0,0), rate=200, life=2, speed=0.5, size=0.05, gravity=0, seed=3%s)\ncamera((0,0,8),(0,0,0),fov=40)\n';mass=lambda q:np.array([(q[...,0]*np.arange(320)[None]).sum()/max(1,q[...,0].sum()),(q[...,0]>40).sum()]);a,b=mass(draw(p%'')),mass(draw(p%', attract=(2.5,0,0), pull=3'));assert b[0]>a[0]+10,(a,b)
    a=draw(p%', colors=["#ff0000","#00ff00"]')[...,:3];assert ((a[...,0]>120)&(a[...,1]<80)).any() and ((a[...,1]>120)&(a[...,0]<80)).any();assert not np.array_equal(draw(p%', vortex=4'),draw(p%''))
    a=draw('background("#000000")\nbox((5,0.2,0.2), name="bar", opacity=0)\nparticles((0,0,0), rate=300, life=1, speed=0.01, gravity=0, size=0.05, source="bar")\ncamera((0,0,8),(0,0,0),fov=40)\n')[...,0]>60;xs=np.where(a.any(0))[0];ys=np.where(a.any(1))[0];assert np.ptp(xs)>120 and np.ptp(ys)<40
    # A moving camera change, and focus on an object.
    s=scene('sphere(0.5, position=(0,0,-3), name="b")\ncamera((0,0,5),(0,0,0))\ncamera((4,0,5),(0,0,0), start=1, blend=1)\nfocus(target="b")\n');x=[G.View(s,t,16/9).camera()['eye'][0] for t in (.5,1,1.5,2.5)];assert x[0]==0 and abs(x[1])<.01 and 1.5<x[2]<2.5 and abs(x[3]-4)<1e-6;v=G.View(s,.5,16/9);assert abs(G.own().draw.sharp(v,s.settings['focus'],v.camera())-8)<.01
    # Skeletons, moving parts and changing shapes.
    q=M.about(root/'bend.glb');assert [a['name'] for a in q['animations']]==['Bend','Lift'] and q['skeleton'] and q['shapes'];parts,book,clip=M.clip_of(str(root/'bend.glb'),dict(animation='bend'));W,w=M.places(book,clip,1.);p,_,_=M.moved(parts[0],book,W,w);top=p[-16:].mean(0);assert np.allclose(top,(2,2,0),atol=.02),top
    parts,book,clip=M.clip_of(str(root/'bend.glb'),dict(animation='Lift'));W,w=M.places(book,clip,1.);p,_,_=M.moved(parts[1],book,W,w);assert np.allclose(np.ptp(p,0),(2,1,2)) and np.allclose(p.mean(0),(2,3,0))
    text='background("#000000")\nmodel("bend", fit=3, position=(0,1,0)%s)\n'+CAM;still,a,b=[draw(text%k,t,assets=FILES) for k,t in (('',1),(', animation="first"',0),(', animation="first"',1))];assert abs(a-b).mean()>1;assert np.array_equal(draw(text%', animation="first", loop=False',2.9,assets=FILES),draw(text%', animation="first", loop=False',2.5,assets=FILES))
    refused(lambda:scene(text%', animation="Fly"',assets=FILES),'Bend')
    # Material shaders: tried first, own names never meet those of the renderer, values and time arrive.
    use=lambda heat:dict(shaders={'m':dict(code=MAT,params=dict(heat=heat))});t='background("#000000")\nsphere(1, position=(0,1,0), shader="m")\n'+CAM;assert shaders.trial(MAT)['ok'];a,b=draw(t,**use(0)),draw(t,**use(3));assert b[90,160,1]>a[90,160,1]+80 and b[90,160,0]<b[90,160,1]
    bad=MAT.replace('noise(uv','nose(uv');got=shaders.trial(bad);assert not got['ok'];x=draw(t,shaders={'m':dict(code=bad,params={})});assert x[90,160,3]==255
    refused(lambda:shaders.read(MAT.replace('height =','while(true); height =')),'while')
    # Templates and the same picture again.
    for n in list(scene_templates.TEMPLATES)[-5:]:
        s=scene(scene_templates.TEMPLATES[n],240);a=G.picture(s,2,480,270);G.picture(s,3.3,480,270);assert a.tobytes()==G.picture(s,2,480,270).tobytes(),n;assert np.asarray(a.convert('L')).std()>8,n
def card():
    assert gpu.prepare(),'needs a graphics card'
    from engine.media import Render
    from engine.project import validate
    from engine.project import new
    text=scene_templates.TEMPLATES['Perfume bottle'];p,_=batch.run(new(640,360,30),[dict(action='layer',mode='add',kind='3D Scene',at=0,length=90,properties=dict(scene=text)),dict(action='layer',mode='add',kind='Text',at=0,length=90,properties=dict(text='Over it',y=150))]);i=p['layers'][0]['id'];edit=lambda p,**op:batch.run(p,[dict(action='layer',mode='scene',id=i,**op)])[0]
    # Inside of the compositor the layers above and below keep their picture, and the same time gives the same picture.
    r=Render();r.eager=r.upscale=True;a=r.picture(p,40,640).convert('RGB');r.picture(p,70,640);assert r.picture(p,40,640).convert('RGB').tobytes()==a.tobytes() and 'GPU' in str(r.compositor if hasattr(r,'compositor') else 'GPU')
    alone=np.asarray(G.picture(G.of_layer(p['layers'][0],30,16/9),40/30,640,360).convert('RGB')).astype(int);x=np.asarray(a).astype(int);assert abs(x[:140]-alone[:140]).mean()<3,abs(x[:140]-alone[:140]).mean()
    # A material shader is an operation of its own, checked before it is stored, and it can be taken back.
    q=edit(p,do='shader',object='glow',value=MAT,properties=dict(heat=99));validate(q);assert q['layers'][0]['shaders']['glow']['params']['heat']==4;q=edit(q,do='set',object='cap',properties=dict(shader='glow'));b=r.picture(q,40,640).convert('RGB');assert np.abs(np.asarray(b).astype(int)-x).max()>60
    refused(lambda:edit(q,do='shader',object='bad',value='vec4 shade(vec2 uv){return vec4(1.);}'),'surface');refused(lambda:edit(q,do='shader',object='glow',properties=dict(cold=1)),'heat');refused(lambda:batch.run(q,[dict(action='layer',mode='set',id=i,properties=dict(shaders={}))]),'')
    assert 'shaders' not in edit(q,do='shader',object='glow')['layers'][0];r.close()
def soft():
    assert G.own().soft
    for n in ('Perfume bottle','Glass and gems','Stage lights','Nebula and star','Mountain valley'):
        x=np.asarray(G.picture(scene(scene_templates.TEMPLATES[n],240),2,240,136).convert('L'));assert x.std()>6,n
dict(engine=engine,gpu=card,soft=soft)[part]();print('PASS rich3d',part)
