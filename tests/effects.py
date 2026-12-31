from engine.media import *
from engine.project import new,clip,edit
from engine.effects import NAMES,scopes
from PIL import ImageDraw
import threading
with tempfile.TemporaryDirectory() as folder:
    img=Image.new('RGB',(320,180),(210,40,50))
    ImageDraw.Draw(img).rectangle((30,30,150,170),fill='blue')
    path=Path(folder)/'color.png'
    img.save(path)
    p=new(320,180,24)
    p['media']['m']=dict(path=str(path),kind='image',frames=24,audio=False)
    c=clip(p,'m','V1',0)
    p['clips'].append(c)
    render=Render()
    def stack(*names):
        return edit(p,[dict(action='effects',id=c['id'],items=[dict(name=n,amount=60,enabled=True) for n in names])])
    for name in NAMES:
        result=render.picture(stack(name),5)
        assert result.size==img.size
    q=stack('Wipe in','Monochrome','Vignette')
    a=render.picture(q,0)
    b=render.picture(q,20)
    assert a.getbbox() is None and b.getbbox()
    for left,right in zip(scopes(a),scopes(b)):
        assert left.tobytes()!=right.tobytes()
    dest=Path(folder)/'grade.mp4'
    assert export(q,dest,threading.Event(),lambda n:None)
    with av.open(str(dest)) as src:
        frames=list(src.decode(video=0))
        for f in [0,5,20,23]:
            actual=np.asarray(frames[f].to_image(),dtype=float)
            expected=np.asarray(render.picture(q,f))
            assert np.abs(actual-expected).mean()<6
    print('PASS effects, wipe, four scopes and encoded pixels')
