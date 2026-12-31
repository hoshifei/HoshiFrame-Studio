"""Ordered, non-destructive RGB processing in display-referred SDR."""
from functools import lru_cache
import math
from PIL import Image,ImageFilter
import numpy as np

FIELDS=('exposure','contrast','temperature','tint','saturation','shadows','highlights','curve','red','green','blue')
WHEELS=('lift','gamma','gain','offset')

def node(kind='Balance'):
    return dict(enabled=True,name=kind,amount=100,**dict.fromkeys(FIELDS,0),**{k:[0,0] for k in WHEELS})

def check(items):
    if type(items)!=list or len(items)>12:raise ValueError('Up to 12 serial corrections')
    for n in items:
        if set(n)-set(node())-{'size','table'} or type(n['enabled'])!=bool or type(n['name'])!=str or len(n['name'])>60:
            raise ValueError('Invalid correction')
        for field in FIELDS+('amount',):
            if type(n[field])!=int or not (-100 if field!='amount' else 0)<=n[field]<=100:raise ValueError('Correction value out of range')
        for w in WHEELS:
            if len(n[w])!=2 or any(type(i)!=int or abs(i)>100 for i in n[w]):raise ValueError('Invalid color wheel')
        if 'table' in n:
            if type(n['size'])!=int or not 2<=n['size']<=33 or len(n['table'])!=3*n['size']**3 or not all(math.isfinite(i) and 0<=i<=1 for i in n['table']):raise ValueError('Invalid 3D cube')

def import_cube(path):
    if path.stat().st_size>6000000:raise ValueError('Cube exceeds size limit')
    n=node(path.stem[:60]);n['table']=[]
    for row in path.read_text(encoding='utf-8-sig').splitlines():
        parts=row.split('#')[0].split()
        if not parts or parts[0]=='TITLE':continue
        if parts[0]=='LUT_3D_SIZE':n['size']=int(parts[1])
        elif parts[0] in ('DOMAIN_MIN','DOMAIN_MAX'):
            if list(map(float,parts[1:]))!=[int(parts[0]=='DOMAIN_MAX')]*3:raise ValueError('Only normalized SDR domains supported')
        elif len(parts)==3:n['table'].extend(map(float,parts))
        else:raise ValueError('Expected a 3D .cube')
    check([n])
    return n

def save_cube(n,path):
    if 'table' not in n:raise ValueError('Select an imported cube')
    with path.open('x',encoding='utf8') as f:
        f.write('LUT_3D_SIZE '+str(n['size'])+'\n')
        for i in range(0,len(n['table']),3):f.write(' '.join(map(str,n['table'][i:i+3]))+'\n')

@lru_cache(12)
def channels(values,points):
    d=dict(zip(FIELDS,values))
    level=np.linspace(0,1,256)
    def hue(pair):
        x,y=pair
        return np.array([x*.85+y*.25,-x*.65+y*.6,-x*.2-y*.85])*.003
    lift,gamma,gain,offset=map(hue,points)
    result=[]
    for i,k in enumerate(('red','green','blue')):
        v=level*2**(d['exposure']/50)
        v=(v-.5)*(1+d['contrast']/100)+.5
        v+=d['temperature']*.0016*[1,0,-1][i]+d['tint']*.0014*[.5,-1,.5][i]
        v+=d['shadows']*.003*(1-level)**3+d['highlights']*.003*level**3
        v=(np.maximum(0,v+(1-level)*lift[i])**(2**(-gamma[i])))*(1+gain[i])+offset[i]
        v+=(3*level**2-2*level**3-level)*(d['curve']+d[k])/100
        result.extend(np.clip(np.rint(v*255),0,255).astype(int).tolist())
    return result

def grade(im,nodes):
    for n in nodes:
        if not n['enabled'] or not n['amount']:continue
        rgb=im.convert('RGB')
        if 'table' in n:out=rgb.filter(ImageFilter.Color3DLUT(n['size'],n['table']))
        else:
            out=rgb.point(channels(tuple(n[k] for k in FIELDS),tuple(tuple(n[w]) for w in WHEELS)))
            if n['saturation']:
                from PIL.ImageEnhance import Color
                out=Color(out).enhance(1+n['saturation']/100)
        if n['amount']<100:out=Image.blend(rgb,out,n['amount']/100)
        if im.mode=='RGBA':out.putalpha(im.getchannel('A'))
        im=out
    return im
