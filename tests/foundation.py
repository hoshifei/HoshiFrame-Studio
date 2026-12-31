"""v0.1.4 engine regressions: cuts, spacing, geometry, orientation and color."""
import tempfile,threading,struct
from pathlib import Path
import av,numpy as np
from PIL import Image
from engine.project import new,clip,edit,end,save,read,validate
from engine.media import Render,probe,to_video
from engine.encoders import deliver
from tests.clips import missing
from engine.tools import overlaps,free_start
from engine import transform

def rejects(p,ops,text=''):
    try:edit(p,ops)
    except ValueError as exc:assert text in str(exc),str(exc)
    else:raise AssertionError('Accepted '+str(ops))

def close(pixel,color,tolerance=6):
    assert all(abs(a-b)<=tolerance for a,b in zip(pixel,color)),(pixel,color)

def turn_phone(path,degrees):
    """Write a display matrix like phone cameras do."""
    data=bytearray(path.read_bytes());at=data.index(b'tkhd')
    a,b,c,d={90:(0,1,-1,0),180:(-1,0,0,-1),270:(0,-1,1,0)}[degrees]
    struct.pack_into('>9i',data,at+4+40,a<<16,b<<16,0,c<<16,d<<16,0,0,0,1<<30)
    path.write_bytes(data)

def movie(path,image,frames=6,codec='h264_mf',tagged=True):
    with av.open(str(path),'w') as out:
        v=out.add_stream(codec,rate=30)
        v.cctx.width,v.cctx.height=image.size;v.cctx.pix_fmt='yuv420p';v.cctx.bit_rate=8000000
        for i in range(frames):
            f=to_video(image) if tagged else av.VideoFrame.from_image(image).reformat(format='yuv420p',dst_colorspace=1)
            if not tagged:f.colorspace=2
            f.pts=i
            for pkt in v.encode(f):out.mux(pkt)
        for pkt in v.encode():out.mux(pkt)

def main():
    # Cuts keep outer fades only and own independent keys.
    p=new(320,180,30)
    p['media']['m']=dict(path=str(Path('a.mp4').absolute()),frames=500,kind='video',audio=True)
    p=edit(p,[dict(action='append',media='m',track='V1',at=0)])
    vid=p['clips'][0]['id']
    p=edit(p,[dict(action='trim',id=vid,left=0,right=400),dict(action='set',id=vid,key='fadeIn',value=9),dict(action='set',id=vid,key='fadeOut',value=11),
              dict(action='keyframe',id=vid,key='opacity',at=10,value=50),dict(action='effects',id=vid,items=[dict(name='Wipe in',amount=9,enabled=True)])])
    q=edit(p,[dict(action='split',id=vid,at=40)])
    left,right=[c for c in q['clips'] if c['track']=='V1']
    assert (left['fadeIn'],left['fadeOut'],right['fadeIn'],right['fadeOut'])==(9,0,0,11)
    assert left['effects'] and not right['effects']
    r=edit(q,[dict(action='keyframe',id=vid,key='opacity',at=5,value=0)])
    assert '5' not in next(c for c in r['clips'] if c['id']==right['id'])['keys']['opacity']
    rejects(p,[dict(action='split',id=vid,at=300)],'playhead')
    # Linked moves across extra tracks.
    r=edit(p,[dict(action='track',mode='add',track='V3'),dict(action='move',id=vid,track='V3',at=30)])
    assert {c['track'] for c in r['clips']}=={'V3','A1'} and all(c['at']==30 for c in r['clips'])
    r=edit(p,[dict(action='move',id=vid,track='V2',at=5)])
    assert {c['track'] for c in r['clips']}=={'V2','A2'}
    # Overlap protection, gaps, swaps and old projects.
    two=edit(p,[dict(action='duplicate',id=vid,at=200)])
    rejects(two,[dict(action='move',id=vid,at=150)],'overlap')
    assert free_start(two,'V1',150,100,{vid})==100 and free_start(two,'V1',260,100,{vid})==300
    old=dict(two,clips=[dict(c,at=0) for c in two['clips']])
    assert overlaps(validate(old)) and edit(old,[dict(action='set',id=vid,key='scale',value=50)])
    copied=edit(two,[dict(action='paste',at=400,clips=[c for c in two['clips'] if c['at']==200])])
    assert len(copied['clips'])==6 and len({c['link'] for c in copied['clips']})==3
    assert len(edit(two,[dict(action='delete_group',ids=[vid])])['clips'])==2
    rejects(two,[dict(action='remove_media',media='m')],'used by')
    assert not edit(two,[dict(action='remove_media',media='m',clips=True)])['clips']
    rejects(p,[dict(action='transform',id=vid,properties=dict(crop_left=60,crop_right=40))],'crop')
    rejects(p,[dict(action='transform',id=vid,properties=dict(x=float('nan')))])
    print('PASS cuts, linked tracks, spacing, paste and media removal')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);red,blue=(200,40,40),(30,60,210)
        still=root/'half.png'
        im=Image.new('RGB',(320,180),red);im.paste(blue,(160,0,320,180));im.save(still)
        p=new(320,180,30);p['media']['i']=probe(still,30)
        c=clip(p,'i','V1',0);p['clips'].append(c)
        render=Render()
        def shot(at=0,width=None,**props):
            return render.picture(edit(p,[dict(action='transform',id=c['id'],properties=props)]),at,width)
        close(shot().getpixel((100,90)),red,1);close(shot().getpixel((220,90)),blue,1)
        moved=shot(scale=50,x=80,y=-45)
        close(moved.getpixel((200,45)),red,2);close(moved.getpixel((280,45)),blue,2);close(moved.getpixel((60,120)),(0,0,0),1)
        assert np.abs(np.asarray(shot(width=160,scale=50,x=80,y=-45),float)-np.asarray(moved.resize((160,90)),float)).mean()<3
        flipped=shot(rotation=180);close(flipped.getpixel((60,90)),blue,2);close(flipped.getpixel((260,90)),red,2)
        # Clockwise quarter turn puts the left half on top.
        quarter=shot(rotation=90);close(quarter.getpixel((160,40)),red,2);close(quarter.getpixel((160,140)),blue,2)
        cropped=shot(crop_left=25,crop_bottom=50);close(cropped.getpixel((40,40)),(0,0,0),1);close(cropped.getpixel((120,40)),red,2);close(cropped.getpixel((120,140)),(0,0,0),1)
        wide=shot(scale_x=50);close(wide.getpixel((40,90)),(0,0,0),1);close(wide.getpixel((160-30,5)),red,2)
        pinned=shot(anchor_x=0,anchor_y=0,scale=50);close(pinned.getpixel((20,20)),red,2);close(pinned.getpixel((200,120)),(0,0,0),1)
        tall=root/'tall.png';Image.new('RGB',(90,180),red).save(tall)
        t=dict(p,media={'i':probe(tall,30)})
        def fit(mode):return render.picture(edit(t,[dict(action='transform',id=c['id'],properties=dict(fit=mode))]),0)
        close(fit('fit').getpixel((20,90)),(0,0,0),1);close(fit('fill').getpixel((5,90)),red,2)
        # Handles use the same mapping as the renderer.
        place=transform.Placement(p,dict(c,scale=50,x=80,y=-45),320,180)
        assert [tuple(map(round,q)) for q in place.corners()]==[(160,0),(320,0),(320,90),(160,90)]
        # Sub-pixel motion changes every frame.
        k=edit(p,[dict(action='transform',id=c['id'],properties=dict(x=0),at=0,key=True),dict(action='transform',id=c['id'],properties=dict(x=6),at=60,key=True)])
        steps=[np.asarray(render.picture(k,f),float) for f in range(0,12)]
        assert all(np.abs(a-b).sum()>0 for a,b in zip(steps,steps[1:]))
        # Clips from 0.1.3 keep square pixels when rotation and animated scale are combined.
        old=edit(k,[dict(action='set',id=c['id'],key='rotation',value=20)]);item=old['clips'][0];item.pop('xform',None);item['keys']={}
        item['scale']=90;fixed=np.asarray(render.picture(old,item['at']+5),float)
        item['keys']={'scale':{'0':90,'10':90}};keyed=np.asarray(render.picture(old,item['at']+5),float);assert np.abs(fixed-keyed).max()==0
        item['keys']={};item['scale']=130;large=np.asarray(render.picture(old,item['at']+5),float)
        item['xform']=1;assert np.abs(large-np.asarray(render.picture(old,item['at']+5),float)).mean()<3
        # A still can grow to the left and keeps its keys on the same timeline frames.
        late=edit(k,[dict(action='move',id=c['id'],at=50)]);grown=edit(late,[dict(action='trim',id=c['id'],left=-20,right=0)])
        assert grown['clips'][0]['at']==30 and np.array_equal(np.asarray(render.picture(late,80)),np.asarray(render.picture(grown,80)))
        path=root/'t.hoshiproject';save(path,k);assert read(path)==k
        # Legacy clips have no transform marker and must open unchanged.
        legacy=dict(p,clips=[{n:v for n,v in c.items() if n!='xform'}]);save(root/'old.hoshiproject',legacy)
        assert np.array_equal(np.asarray(render.picture(read(root/'old.hoshiproject'),0)),np.asarray(shot()))
        print('PASS position, scale, crop, anchor, rotation, fit, handles and smooth keys')
        # Phone orientation: the recorded frame is landscape, the upright picture is portrait.
        upright=Image.new('RGB',(180,320),red);upright.paste(blue,(0,160,180,320))
        for degrees,back in ((90,Image.Transpose.ROTATE_90),(180,Image.Transpose.ROTATE_180),(270,Image.Transpose.ROTATE_270)):
            phone=root/f'phone{degrees}.mp4';movie(phone,upright.transpose(back));turn_phone(phone,degrees)
            m=probe(phone,30);assert (m['width'],m['height'])==((180,320) if degrees!=180 or True else 0),(degrees,m)
            q=new(180,320,30);q['media']['v']=m;q['clips'].append(clip(q,'v','V1',0))
            pic=Render().picture(q,2);close(pic.getpixel((90,40)),red,8);close(pic.getpixel((90,280)),blue,8)
        from engine.proxy import make
        proxied=Render();proxied.proxies={m['path']:make(m['path'],30,480,'h264_mf',root/'proxy',threading.Event(),lambda n:None)}
        close(proxied.picture(q,2).getpixel((90,40)),red,10)
        proxied.decoder.cache_clear()
        exif=Image.Exif();exif[274]=6
        photo=root/'photo.jpg';upright.transpose(Image.Transpose.ROTATE_90).save(photo,exif=exif,quality=95)
        m=probe(photo,30);assert (m['width'],m['height'])==(180,320)
        q['media']['v']=m;pic=Render().picture(q,2);close(pic.getpixel((90,40)),red,8);close(pic.getpixel((90,280)),blue,8)
        print('PASS phone video, proxy and photo orientation')
        # Color survives a round trip and carries tags. Untagged HD footage reads as BT.709.
        for size,code in (((1280,720),1),((320,180),6)):
            card=root/f'card{code}.png';Image.new('RGB',size,red).save(card)
            q=new(*size,30);q['media']['i']=dict(probe(card,30),frames=6);q['clips'].append(clip(q,'i','V1',0))
            used=[];dest=root/f'out{code}.mp4'
            assert deliver(q,dest,threading.Event(),lambda n:None,'h264_mf',used=used) and used==['h264_mf']
            with av.open(str(dest)) as src:
                f=next(src.decode(video=0));ctx=src.streams.video[0].codec_context
                assert ctx.codec.canonical_name=='h264' and int(f.colorspace)==code and int(f.color_range)==1 and int(f.color_primaries)==code,(f.colorspace,f.color_range,f.color_primaries)
            q['media']['i']=probe(dest,30);close(Render().picture(q,1).getpixel((50,50)),red,4)
        plain=root/'plain.mp4';movie(plain,Image.new('RGB',(1280,720),red),tagged=False)
        q=new(1280,720,30);q['media']['v']=probe(plain,30);q['clips'].append(clip(q,'v','V1',0))
        close(Render().picture(q,1).getpixel((50,50)),red,4)
        used=[];assert deliver(q,root/'fallback.mp4',threading.Event(),lambda n:None,missing('missing_encoder'),used=used) and used==['h264_mf']
        print('PASS H.264 delivery, fallback, BT.709 and BT.601 tags')

if __name__=='__main__':main()
