from tests.clips import h264
import tempfile, wave, os
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
from engine.media import *
from PySide6.QtTest import QTest
import traceback
def fail(*args):
    print(traceback.format_exception(*args),flush=True);traceback.print_exception(*args);sys.stderr.flush();os._exit(2)
sys.excepthook=fail
app=start()
for font in ('segoeui','segoeuib','seguisym'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font+'.ttf')
apply_style()
with tempfile.TemporaryDirectory() as folder:
    import studio
    studio.SET=QSettings(folder+'/test.ini',QSettings.IniFormat)
    root=Path(folder)
    def footage(name,color):
        with av.open(str(root/name),'w') as out:
            v=h264(out,24)
            v.cctx.width,v.cctx.height=320,180
            for f in range(48):
                im=Image.new('RGB',(320,180),color)
                im.paste('white',(f*4,30,f*4+10,50))
                for packet in v.encode(av.VideoFrame.from_image(im)):out.mux(packet)
            for packet in v.encode():out.mux(packet)
    footage('blue.mp4','royalblue');footage('red.mp4','tomato')
    for freq in (330,440):
        with wave.open(str(root/f'{freq}.wav'),'wb') as w:
            w.setparams((1,2,RATE,0,'NONE',''))
            w.writeframes((12000*np.sin(np.arange(RATE*3)*freq*2*np.pi/RATE)).astype('<i2').tobytes())
    from engine.silence import quiet_ranges
    sound=root/'gap.wav'
    with wave.open(str(sound),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE',''))
        w.writeframes(np.concatenate([np.full(RATE,4000),np.zeros(RATE),np.full(RATE,4000)]).astype('<i2').tobytes())
    demo=new(320,180,24)
    demo['media']['a']=probe(sound,24)
    ca=clip(demo,'a','A1',0);demo['clips'].append(ca)
    ranges=quiet_ranges(demo,ca['id'])['relative_frame_ranges']
    assert ranges==[[24,48]]
    cuts=edit(demo,[dict(action='remove_ranges',id=ca['id'],ranges=ranges)])
    assert end(cuts)==48 and len(cuts['clips'])==2 and end(demo)==72
    home=Home()
    path=root/'Demo.hoshiproject'
    save(path,new(320,180,24))
    e=Editor(home,path,read(path))
    e.show()
    e.load([root/n for n in ['blue.mp4','red.mp4','330.wav','440.wav']])
    for i in range(4):e.media.setCurrentRow(i);e.add()
    e.op('move',track='A2',at=12)
    e.op('set',key='gain',value=65)
    e.select(e.p['clips'][0]['id'])
    e.seek(24)
    e.activateWindow();e.setFocus();app.processEvents()
    QTest.keyClick(e,Qt.Key_K,Qt.ControlModifier)
    assert len(e.p['clips'])==5
    e.undo();assert len(e.p['clips'])==4
    e.undo(True)
    e.op('trim',left=2,right=2)
    e.op('set',key='fadeIn',value=6)
    e.op('set',key='blur',value=2)
    e.op('set',key='brightness',value=90)
    e.seek(4)
    e.controls['opacity'].setValue(20)
    e.keyframe('opacity')
    e.seek(12)
    e.controls['opacity'].setValue(100)
    e.keyframe('opacity')
    assert animated(e.current(),6)['opacity']==60
    assert Render().picture(e.p,8).getpixel((130,90))[2] in range(115,130)
    QTest.keyClick(e,Qt.Key_Right)
    assert e.f==13
    e.auto();assert read(str(path)+'.recovery')==e.p
    e.save();assert read(path)==e.p and read(str(path)+'.bak')==new(320,180,24)
    for size in (1366,1920):
        for name,widget in [('home',home),('edit',e)]:
            widget.resize(size,768 if size==1366 else 1080)
            widget.show()
            e.seek(14);e.seek(13)
            for _ in range(10):QTest.qWait(25)
            print(name,widget.size(),e.corner.geometry(),e.corner.isVisible())
            widget.grab().scaledToWidth(880).save(str(root/(name+str(size)+'.png')))
    from unittest.mock import patch
    with patch.object(QFileDialog,'getOpenFileName',return_value=('plugins/Silver.hoshiplugin','')):
        e.plugin()
    assert e.current()['saturation']==0
    e.undo()
    print('plugin ok');e.toggle()
    deadline=time.monotonic()+3
    while e.f<=13 and time.monotonic()<deadline:
        app.processEvents();time.sleep(.015)
    print('Playback first advance ms',round(1000*(time.monotonic()-deadline+3)), 'audio clock',bool(e.play.audio_clock))
    assert e.f>13
    deadline=time.monotonic()+2
    while not e.play.audio_clock and time.monotonic()<deadline:
        app.processEvents();time.sleep(.02)
    print('Playback audio clock engaged',bool(e.play.audio_clock),'meter',e.meter.value())
    e.stop()
    dest=root/'out.mp4'
    cancel=threading.Event()
    assert export(e.p,dest,cancel,lambda n:None)
    with av.open(str(dest)) as src:
        print(src.duration,src.streams.video[0],src.streams.audio[0])
        frames=list(src.decode(video=0))
        assert len(frames)==96 and frames[0].width==320 and frames[0].height==180
        assert frames[13].to_image().getpixel((130,90))[2]>160
        assert frames[65].to_image().getpixel((130,90))[0]>210
    assert abs(audio_block(str(dest),0)).max()>.1
    cancel.set()
    assert not export(e.p,root/'abort.mp4',cancel,lambda n:None)
    assert not (root/'abort.mp4').exists()
    from tests.client import verify
    # Exercise a separate stdio client against the live window.
    with ThreadPoolExecutor(1) as pool:
        def invoke(mode):
            e.live.enable(mode)
            fut=pool.submit(verify,e.live.token,mode)
            while not fut.done():app.processEvents();time.sleep(.01)
            fut.result()
        e.live.review=False
        invoke('Read')
        from bridge.settings import Settings,probe
        dialog=Settings(e)
        dialog.resize(820,550);dialog.show();app.processEvents()
        fut=pool.submit(probe,e.live.project)
        while not fut.done():app.processEvents();time.sleep(.01)
        print('SDK verified',fut.result())
        dialog.close()
        invoke('Edit')
        assert e.p['clips'][0]['brightness']==73 and e.controls['brightness'].value()==73
        e.op('set',key='brightness',value=85)
        assert e.current()['brightness']==85
        e.undo()
        assert e.current()['brightness']==73
        from bridge.session import rendezvous
        e.live.enable('Off')
        assert not rendezvous(e.live.project).exists() and not e.live.active()
    print('PASS workflow')
    e.dirty=False;e.close();app.processEvents()
    for player in (e.sp,e.play):player.pool.shutdown(True)










