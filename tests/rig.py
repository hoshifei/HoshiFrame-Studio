from engine.geometry import load,draw_mesh
from engine.project import edit,new
from engine.art import at
from engine.rig import deform
from pathlib import Path
import numpy as np
import json,tempfile,base64
with tempfile.TemporaryDirectory() as d:
    verts=np.array([[-.2,0,0],[.2,0,0],[-.2,1,0],[.2,1,0],[-.2,2,0],[.2,2,0]],dtype='<f4')
    joints=np.array([[0,0,0,0]]*4+[[1,0,0,0]]*2,dtype='uint8')
    weights=np.array([[1,0,0,0]]*6,dtype='<f4')
    matrices=np.stack([np.eye(4),np.eye(4)]).astype('<f4')
    matrices[1,3,1]=-1
    ids=np.array([0,1,2,2,1,3,2,3,4,4,3,5],dtype='<u2')
    binary=b'';views=[];accessors=[]
    for a,t,n in [(verts,'VEC3',5126),(joints,'VEC4',5121),(weights,'VEC4',5126),(matrices,'MAT4',5126),(ids,'SCALAR',5123)]:
        views.append(dict(buffer=0,byteOffset=len(binary),byteLength=a.nbytes))
        accessors.append(dict(bufferView=len(views)-1,type=t,componentType=n,count=len(a)))
        binary+=a.tobytes()
    doc=dict(asset={'version':'2.0'},nodes=[dict(name='Base',children=[1]),dict(name='Elbow',translation=[0,1,0]),dict(mesh=0,skin=0)],skins=[dict(joints=[0,1],inverseBindMatrices=3)],meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,JOINTS_0=1,WEIGHTS_0=2),indices=4)])],accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(binary),uri='data:application/octet-stream;base64,'+base64.b64encode(binary).decode())])
    path=Path(d)/'arm.gltf';path.write_text(json.dumps(doc))
    mesh=load(path)
    p=edit(new(),[dict(action='layer',mode='add',kind='Model',at=0,length=90,properties=dict(mesh=mesh))])
    item=p['layers'][0]
    q=edit(p,[dict(action='layer',mode='pose',id=item['id'],joint=1,frame=f,angles=[0,0,f]) for f in (0,89)])
    a,b=[at(q['layers'][0],f,30) for f in (0,89)]
    assert np.allclose(deform(a)[:4],deform(b)[:4])
    assert np.allclose(deform(a),mesh['vertices'])
    assert abs(deform(b)[-1][0]-deform(a)[-1][0])>.7
    assert draw_mesh(a,200,200).tobytes()!=draw_mesh(b,200,200).tobytes()
    assert 'pose' not in item
    print('PASS two-joint skinned glTF, bind matrices, FK pose and rasterization')
