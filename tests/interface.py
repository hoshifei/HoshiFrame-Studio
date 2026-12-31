"""v0.1.4 interface regressions. Synthetic media, isolated settings and real Qt events.
Arguments: parts to run (edit, layout, handles, home; default all) and a folder for screenshots.
Run the parts in parallel to save time."""
from tests.clips import aac,h264,missing
import os,sys,tempfile,time,wave,shutil
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
import studio,workspace
from PySide6.QtTest import QTest
from unittest.mock import patch
from PIL import Image
import numpy as np
from engine.media import Render,to_video,RATE
from timeline import HEAD,RULER,MEDIA_MIME
import av

app=start();problems=[]
sys.excepthook=lambda typ,value,tb:(problems.append(repr(value)),sys.__excepthook__(typ,value,tb))
QStandardPaths.setTestModeEnabled(True)
for face in ('segoeui','segoeuib','seguisym'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+face+'.ttf')
apply_style()
PARTS=[a for a in sys.argv[1:] if a in ('edit','layout','handles','home','tools','params')]
SHOTS=next((Path(a) for a in sys.argv[1:] if a not in PARTS),None)
def part(name):return not PARTS or name in PARTS

def spin(seconds=.2,until=None):
    stop=time.monotonic()+seconds
    while time.monotonic()<stop:
        app.processEvents();time.sleep(.005)
        if until and until():return True
    return not until
def shot(w,name):
    if SHOTS:w.grab().save(str(SHOTS/(name+'.png')))
def mouse(w,kind,pos,button=Qt.LeftButton,mods=Qt.NoModifier):
    types=dict(press=QEvent.MouseButtonPress,move=QEvent.MouseMove,release=QEvent.MouseButtonRelease)
    held=button if kind!='release' else Qt.NoButton
    ev=QMouseEvent(types[kind],QPointF(*pos),QPointF(w.mapToGlobal(QPoint(*map(int,pos)))),Qt.NoButton if kind=='move' else button,held,mods);app.sendEvent(w,ev)
def drag(w,a,b,mods=Qt.NoModifier,release=True):
    spin(.03)
    mouse(w,'press',a,mods=mods)
    for i in (1,2,3,4):mouse(w,'move',(a[0]+(b[0]-a[0])*i/4,a[1]+(b[1]-a[1])*i/4),mods=mods)
    if release:mouse(w,'release',b,mods=mods)
def movie(path,color,size=(640,360),seconds=4,sound=True):
    with av.open(str(path),'w') as out:
        v=h264(out,30);v.cctx.width,v.cctx.height=size;v.cctx.pix_fmt='yuv420p'
        if sound:a=aac(out);a.cctx.layout='stereo'
        for i in range(30*seconds):
            im=Image.new('RGB',size,color);im.paste('white',(20+i*3,40,90+i*3,110))
            for pkt in v.encode(to_video(im)):out.mux(pkt)
            if sound:
                s=(.4*np.sin(np.arange(i*1600,(i+1)*1600)*.05)*(1+np.sin(i/9))/2).astype('f');f=av.AudioFrame.from_ndarray(np.stack([s,s]),format='fltp',layout='stereo');f.sample_rate=RATE;f.pts=i*1600
                for pkt in a.encode(f):out.mux(pkt)
        for st in ([v,a] if sound else [v]):
            for pkt in st.encode():out.mux(pkt)

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    root=Path(folder);studio.SET=QSettings(str(root/'settings.ini'),QSettings.IniFormat)
    movie(root/'Harbor.mp4','#2f6f9f');movie(root/'Market.mp4','#b5653a');Image.new('RGB',(800,600),'#6a4fb0').save(root/'Poster.png')
    with wave.open(str(root/'Theme.wav'),'wb') as w:w.setparams((1,2,RATE,0,'NONE',''));w.writeframes((9000*np.sin(np.arange(RATE*3)*.06)).astype('<i2').tobytes())
    (root/'broken.mp4').write_bytes(b'not a movie')
    path=root/'Coast.hoshiproject';save(path,new(1280,720,30))
    home=Home();home.open(path);e=home.editor;e.showNormal();e.resize(1366,768);spin(.3)
    t=e.timeline
    # Import continues past a bad file and explains it.
    e.import_files([str(root/n) for n in ('Harbor.mp4','broken.mp4','Market.mp4','Poster.png','Theme.wav','missing.mp4')])
    assert spin(8,lambda:len(e.p['media'])==4) and 'broken.mp4' in e.toast.text() and 'missing.mp4' in e.toast.text(),e.toast.text()
    ids={Path(m['path']).stem:k for k,m in e.p['media'].items()}
    e.place([ids['Harbor'],ids['Market']],None,0)
    assert [(c['track'],c['at'],c['length']) for c in e.p['clips']]==[('V1',0,120),('A1',0,120),('V1',120,120),('A1',120,120)]
    # Drop from the library onto a track.
    data=QMimeData();data.setData(MEDIA_MIME,json.dumps([ids['Poster']]).encode())
    t.fit();y=lambda track:t.rows()[track][0]+t.rows()[track][1]/2
    ev=QDropEvent(QPointF(t.x(60),y('V2')),Qt.CopyAction,data,Qt.LeftButton,Qt.NoModifier);t.dropEvent(ev)
    assert abs(next(c for c in e.p['clips'] if c['track']=='V2')['at']-60)<=1
    e.op('trim',left=0,right=100)
    first,second=[c for c in e.p['clips'] if c['track']=='V1'];e.select(None);spin(.05)
    print('PASS import, partial failure and drop on a track')
    if part('params'):
        from engine.captions import STYLES
        from engine.transitions import combine
        # Each parameter has a real control, live preview, reset and its own keys.
        start_p=e.p;e.select(first['id']);e.seek(20);fx_=e.fx;e.switch_page('VFX');spin(.2)
        e.effects_browser.add('Glow');item=lambda:e.current()['effects'][-1];assert item()['params']['radius']==24 and fx_.param_box.isVisible() and len(fx_.params)==4
        frame=lambda f=20:np.asarray(Render().picture(e.p,f,320),float)
        a=frame();fx_.params['radius'][0].box.setValue(90);assert item()['params']['radius']==90 and np.abs(frame()-a).mean()>.05;fx_.params['color'][0].set('#ff0000');fx_.params['color'][0].done.emit('#ff0000');assert item()['params']['color']=='#ff0000'
        fx_.set_param('intensity',10,True);assert e.draft and item()['params']['intensity']!=10;e.preview(None)
        fx_.set_param('intensity',None);e.seek(60);fx_.params['intensity'][0].box.setValue(300);assert item()['pkeys']['intensity']=={'20':100,'60':300};e.seek(40);assert fx_.params['intensity'][0].value()==200 and fx_.params['intensity'][1].text()=='◇'
        e.seek(60);assert fx_.params['intensity'][1].text()=='◆';fx_.set_param('intensity',None);assert '60' not in item()['pkeys']['intensity'];fx_.change('reset');assert 'pkeys' not in item() and item()['params']['radius']==24;spin(.3);shot(e,'params')
        # An older one-amount item keeps its look until the user converts it.
        e.op('effects',items=[dict(name='Vignette',amount=60,enabled=True)]);fx_.reload(0);assert fx_.upgrade.isVisible() and not fx_.param_box.isVisible();old=frame();fx_.change('params');assert 'params' in item() and np.abs(frame()-old).mean()<25
        for name in ('Motion blur','Color adjust','Drop shadow'):
            e.effects_browser.add(name);assert item()['name']==name
        e.save();assert read(path)==e.p;
        while e.p!=start_p:e.undo()
        # Smooth Zoom starts and ends exactly on the clips and never jumps.
        x=Image.open(root/'Poster.png').convert('RGB').resize((320,180));x.paste('white',(100,60,220,120));y_=Image.new('RGB',(320,180),'#204020');cfg=dict(name='Smooth Zoom',frames=20)
        seq=[np.asarray(combine(x,y_,i/40,cfg),float) for i in range(41)];assert np.array_equal(seq[0],np.asarray(x)) and np.array_equal(seq[-1],np.asarray(y_)) and max(np.abs(p1-p0).mean() for p0,p1 in zip(seq,seq[1:]))<22
        # Caption styles draw real, different animation. Without a style nothing changes.
        q=edit(new(640,360,30),[dict(action='caption',at=0,stop=60,text='Every frame tells a story')]);plain=Render().picture(q,30);looks={}
        for name in STYLES:
            r=edit(q,[dict(action='caption_style',style=dict(style=name))]);f1,f2=[np.asarray(Render().picture(r,f)) for f in (3,50)];assert f2.max()>200;looks[f2.tobytes()]=name;assert name in ('Classic','Box') or not np.array_equal(f1,f2),name
            if SHOTS:Image.fromarray(f2).save(SHOTS/f'caption {name}.png')
        assert len(looks)>=6;assert np.array_equal(plain,Render().picture(edit(r,[dict(action='caption_style',style=None)]),30))
        e.apply([dict(action='caption',at=0,stop=60,text='Hello there')]);e.subs.show();e.subs.raise_();e.subtitles.look['style'].set('Pop words');e.subtitles.restyle();assert e.p['caption_style']['style']=='Pop words';e.undo();e.undo();assert 'caption_style' not in e.p
        e.select(None);print('PASS effect parameters, parameter keys, smooth zoom and caption styles')
    if part('tools'):
        from bindings import validate_keys,Bindings
        start_p=e.p
        # Titles are edited, split and trimmed directly on the timeline.
        e.seek(30);e.texts_panel.add('Title');layer=e.p['layers'][-1]
        e.apply([dict(action='layer',mode='key',id=layer['id'],property='x',frame=layer['at']+f,value=v) for f,v in ((0,100),(100,900))])
        t.grab();r=next(r for r,k,_,v in t.assets if k=='layer');at=(r.center().x(),r.center().y())
        ev=QMouseEvent(QEvent.MouseButtonDblClick,QPointF(*at),QPointF(t.mapToGlobal(QPoint(*at))),Qt.LeftButton,Qt.LeftButton,Qt.NoModifier);app.sendEvent(t,ev)
        assert t.field.text()=='Your title';shot(e,'title_edit');t.field.setText('Harbor / Morning');t.field.editingFinished.emit();assert e.p['layers'][-1]['text']=='Harbor\nMorning' and t.field is None
        before=np.asarray(Render().picture(e.p,90,320),int);n=len(e.p['clips']);e.canvas.selected=layer['id'];e.pick_layer();e.seek(80);e.split()
        a,b=e.p['layers'][-2:];assert len(e.p['clips'])==n and (a['at'],a['length'],b['at'],b['length'],b['offset'])==(30,50,80,70,50) and a['keys']['x']['50']==b['keys']['x']['0']==500
        assert np.abs(np.asarray(Render().picture(e.p,90,320),int)-before).max()<=2,'Splitting changed the title'
        menu=t.layer_menu(b);assert {'Edit text…','Split at playhead','Delete'}<=set(x.text() for x in menu.actions())
        e.undo();e.undo();e.undo();e.undo();assert e.p==start_p
        # Marks can be set in any order and cleared.
        e.seek(50);QTest.keyClick(e,Qt.Key_O);e.seek(90);QTest.keyClick(e,Qt.Key_I);assert e.inpoint==90 and e.outpoint is None
        e.seek(100);QTest.keyClick(e,Qt.Key_O);assert (e.inpoint,e.outpoint)==(90,101);e.commands['Markers / Clear In and Out'].trigger();assert (e.inpoint,e.outpoint)==(0,None)
        e.media.setCurrentRow(0);e.sseek(5);editing.srcmark(e,True);assert e.source_in==5;editing.srcclear(e);assert e.source_in==0
        # Magnetic editing closes gaps after deletes and trims.
        QTest.keyClick(e,Qt.Key_M);assert e.magnetic and e.magnet_button.isChecked()
        t.fit();e.select(first['id']);t.grab();drag(t,(t.x(120)-3,y('V1')),(t.x(90)-3,y('V1')))
        row=[c for c in e.p['clips'] if c['track']=='V1'];assert row[0]['at']+row[0]['length']==row[1]['at']<100,row
        e.select(first['id']);QTest.keyClick(e,Qt.Key_Delete);row=[c for c in e.p['clips'] if c['track'] in ('V1','A1')];assert len(row)==2 and all(c['at']==0 for c in row)
        e.undo();e.undo();QTest.keyClick(e,Qt.Key_M);assert e.p==start_p and not e.magnetic
        # Plain keys can be changed, conflicts are refused and presets from older versions still load.
        keys=dict(e.default_keys);keys['Timeline / Razor tool']='F';validate_keys(keys,e.default_keys);studio.SET.setValue('keys012',json.dumps(keys));bindings.apply(e,studio.SET)
        QTest.keyClick(e,Qt.Key_F);assert e.razor;QTest.keyClick(e,Qt.Key_V);QTest.keyClick(e,Qt.Key_C);assert not e.razor
        for name,key in (('Timeline / Razor tool','V'),('File / Save','F')):
            try:validate_keys(e.default_keys|{name:key},e.default_keys);raise SystemExit('Accepted '+key)
            except ValueError:pass
        assert Bindings(e,studio.SET) and all(k in e.commands for k in e.default_keys);studio.SET.remove('keys012');bindings.apply(e,studio.SET)
        e.seek(60);QTest.keyClick(e,Qt.Key_Right,Qt.ShiftModifier);assert e.f==90;QTest.keyClick(e,Qt.Key_Left);assert e.f==89
        # A marked range exports exactly.
        from engine.media import export;assert export(e.p,root/'Range.mp4',threading.Event(),lambda n:None,first=10,stop=25)
        with av.open(str(root/'Range.mp4')) as src_:assert src_.streams.video[0].frames==15
        # Subtitles survive a round trip.
        from engine.captions import parse,subtitle
        for vtt in (False,True):assert parse(subtitle([dict(at=15,stop=60,text='Hello\nthere')],30,vtt),30)==[dict(at=15,stop=60,text='Hello\nthere')]
        e.select(None);print('PASS title editing and splitting, marks, magnetic mode, custom keys, range export and subtitles')
    if part('edit'):
        # Moving shows a validated draft, snaps, avoids overlap and is one undo step.
        depth=0
        depth=len(e.history);x0=t.x(first['at']+60)
        drag(t,(x0,y('V1')),(x0+t.x(300)-t.x(0),y('V1')),release=False)
        assert t.draft and next(c for c in t.draft['clips'] if c['id']==first['id'])['at']>=240 and e.p['clips'][0]['at']==0
        shot(e,'drag')
        mouse(t,'release',(x0+t.x(300)-t.x(0),y('V1')))
        moved=next(c for c in e.p['clips'] if c['id']==first['id']);assert moved['at']>=240 and len(e.history)==depth+1 and paired(e.p,moved)['at']==moved['at']
        e.undo();assert next(c for c in e.p['clips'] if c['id']==first['id'])['at']==0
        x0=t.x(second['at']+60);drag(t,(x0,y('V1')),(x0-(t.x(50)-t.x(0)),y('V1')))
        assert next(c for c in e.p['clips'] if c['id']==second['id'])['at']==120,'Clip was allowed to cover its neighbor'
        # Trim snaps to the playhead and stops at source limits.
        e.seek(100);edge=t.x(120)-3;drag(t,(edge,y('V1')),(t.x(100)+3,y('V1')))
        assert next(c for c in e.p['clips'] if c['id']==first['id'])['length']==100
        drag(t,(t.x(100)-3,y('V1')),(t.x(140),y('V1')));assert next(c for c in e.p['clips'] if c['id']==first['id'])['length']==120
        e.undo();e.undo()
        # Escape cancels a drag without an edit.
        p=e.p;drag(t,(t.x(60),y('V1')),(t.x(200),y('V1')),release=False);QTest.keyClick(e,Qt.Key_Escape);mouse(t,'release',(t.x(200),y('V1')));assert e.p is p
        # Marquee, modifier selection, clipboard, labels and group delete.
        e.select(None);drag(t,(t.width()-4,t.rows()['A2'][0]+20),(t.x(130),y('V1')));assert second['id'] in e.selection() and first['id'] not in e.selection(),e.selection()
        e.select(first['id']);mouse(t,'press',(t.x(180),y('V1')),mods=Qt.ControlModifier);mouse(t,'release',(t.x(180),y('V1')),mods=Qt.ControlModifier);assert {first['id'],second['id']}<=e.selection()
        n=len(e.p['clips']);QTest.keyClick(e,Qt.Key_C,Qt.ControlModifier);e.seek(0);e.paste();assert len(e.p['clips'])==n+4 and not overlaps(e.p)
        e.label('teal');assert sum(c.get('label')=='teal' for c in e.p['clips'])>=2
        e.undo();QTest.keyClick(e,Qt.Key_Delete);assert len(e.p['clips'])==n;e.undo();e.undo();assert e.p==p
        e.select(first['id']);e.duplicate();assert len(e.p['clips'])==n+2 and not overlaps(e.p);e.undo()
        e.lock('V1');q=e.p;drag(t,(t.x(60),y('V1')),(t.x(290),y('V1')));assert e.p is q;e.undo()
        for track in ('V1','A1'):
            labels=[a.text() for a in t.clip_menu(next(c['id'] for c in e.p['clips'] if c['track']==track),10).actions()];assert any(l.startswith('Split') for l in labels) and any(l.startswith('Copy') for l in labels)
        # Split through the interface keeps outer fades only.
        e.select(first['id']);e.op('set',key='fadeIn',value=8);e.op('set',key='fadeOut',value=9);e.seek(50);e.split()
        a,b=[c for c in e.p['clips'] if c['track']=='V1'][:2];assert (a['fadeIn'],a['fadeOut'],b['fadeIn'],b['fadeOut'])==(8,0,0,9)
        e.undo();e.undo();e.undo()
        print('PASS live move and trim, snapping, limits, marquee, clipboard, locks and menus')
    if part('layout'):
        # Zoom around the mouse, vertical scrolling and track heights.
        x=t.x(90);t.setzoom(t.zoom*4,x);assert abs(t.x(90)-x)<=3 and t.bar.maximum()>0
        for i in range(5):e.add_track('V')
        assert t.vbar.maximum()>0;t.vbar.setValue(t.vbar.maximum());spin(.05);last=list(t.rows().values())[-1];assert last[0]+last[1]<=t.height()+1
        t.set_height(90,'V1');assert t.rows()['V1'][1]==90;t.set_height(46);t.vbar.setValue(0)
        for i in range(5):e.undo()
        t.fit();assert t.x(end(e.p))<=t.width()
        # Controls stay visible and inside the window in every workspace and size.
        def visible(name):
            area=QRect(QPoint(0,0),e.size())
            for label,w in (('scrollbar',t.bar),('zoom',t.slider),('tracks',t),('tools',e.toolrow),('timecode',e.entry),('export',e.corner),('monitor',e.screen)):
                r=QRect(w.mapTo(e,QPoint(0,0)),w.size());assert w.isVisible() and area.contains(r) and min(r.width(),r.height())>=14,(name,e.size(),label,r)
        for bar in e.findChildren(QTabBar,options=Qt.FindDirectChildrenOnly):
            if bar.isVisible():assert any({bar.tabText(i) for i in range(bar.count())}<={d.windowTitle()}|{o.windowTitle() for o in e.tabifiedDockWidgets(d)} for d in e.docks if d.isVisible()),(name,'stale tabs')
            assert t.height()>=72 and t.width()>=200,(name,t.size())
            for w in e.toolrow.items:
                if w is not None and not w.isHidden():assert e.toolrow.rect().contains(w.geometry()),(name,w.toolTip(),w.geometry(),e.toolrow.rect())
        for size in ((1366,768),(1093,614),(1920,1040),(1280,680)):
            e.resize(*size);spin(.05)
            for name in workspace.PRIMARY+workspace.PAGES+['Essential','Sound','Essential','Canvas','Professional','AI Director','Essential']:
                e.switch_page(name);spin(.04);assert (e.width(),e.height())==size,(name,e.size(),size,e.minimumSizeHint());visible(name)
        e.resize(1366,768);spin(.1)
        for name in workspace.PRIMARY:
            e.switch_page(name);e.select(second['id']);e.seek(150);spin(.5);shot(e,name.replace(' ',''))
        for name in ('Color','Sound','Effects','Canvas'):
            if SHOTS:e.switch_page(name);spin(.4);shot(e,name)
        e.switch_page('Essential')
        for name in e.nav_actions:
            e.nav_actions[name].trigger();spin(.05);assert sum(getattr(e,d).isVisible() for d in ('bin','library','assets_dock','texts','subs'))==1,name
            if name in ('Text','Effects'):
                if name=='Effects':e.effects_browser.list.setCurrentItem(e.effects_browser.list.topLevelItem(0).child(1));spin(.6);assert not e.effects_browser.picture.pixmap().isNull()
                shot(e,'Essential'+name)
        e.reset_layout();spin(.1);visible('reset');assert e.bin.isVisible() and e.prop.isVisible()
        print('PASS navigation, repeated workspace switching, four window sizes and reset')
    if part('handles'):
        # On-screen handles use the same geometry as the renderer.
        e.select(second['id']);e.seek(150);spin(.5);h=e.handles;kind,c,_,place=h.target()
        center=h.to_screen((500,250)).toTuple();drag(e.program,center,(center[0]+40,center[1]+22),mods=Qt.ControlModifier|Qt.ShiftModifier)
        c=e.current();assert c['x']>20 and c.get('y',0)==0,(c.get('x'),c.get('y'));e.undo();e.seek(150)
        pts=h.points(h.target()[3]);corner=pts['br'].toTuple();mid=pts['anchor'].toTuple()
        drag(e.program,corner,((corner[0]+mid[0])/2,(corner[1]+mid[1])/2));assert abs(e.current()['scale']-50)<1.5,e.current()['scale']
        e.seek(150);pts=h.points(h.target()[3]);r=pts['rotate'].toTuple();mid=pts['anchor'].toTuple()
        drag(e.program,r,(mid[0]+(mid[1]-r[1]),mid[1]));assert abs(e.current()['rotation']-90)<2,e.current()['rotation']
        im=Render().picture(e.p,150);corners=h.target()[3].corners();cx,cy=[sum(q[i] for q in corners)/4 for i in (0,1)]
        assert im.getpixel((round(cx)-60,round(cy)))[0]>150 and max(im.getpixel((60,60)))<8
        spin(.3);shot(e,'handles')
        e.seek(130);e.controls['x'].setValue(0);e.keyframe('x');e.seek(170);e.controls['x'].setValue(200);assert len(e.current()['keys']['x'])==2
        e.seek(150);assert abs(e.controls['x'].value()-100)<.2;QTest.mouseClick(e.inspect.keys['x'],Qt.LeftButton);assert len(e.current()['keys']['x'])==3
        QTest.mouseClick(e.inspect.keys['x'],Qt.LeftButton);assert len(e.current()['keys']['x'])==2,'Second press removes the key'
        e.controls['crop_left'].setValue(30);assert e.current()['crop_left']==30
        e.op('transform',reset=True);assert e.current()['scale']==100 and not e.current()['keys'].get('x')
        e.nav_actions['Text'].trigger();e.texts_panel.add('Title');assert e.layer_active and e.p['layers'][-1]['kind']=='Text'
        spin(.4);v=e.canvas.current();c0=h.to_screen((v['x']*1.28,v['y']*.72)).toTuple();drag(e.program,c0,(c0[0]-50,c0[1]+30),mods=Qt.ControlModifier)
        assert e.canvas.current()['x']<v['x'] and e.canvas.current()['y']>v['y'];spin(.4);shot(e,'title')
        print('PASS preview handles, inspector, keys and titles')
    if part('home'):
        # Effects apply from the browser with readable failures.
        e.select(second['id']);e.effects_browser.add('Glow');assert e.current()['effects'][0]['name']=='Glow'
        e.effects_browser.add('Room reverb');assert e.current()['track']=='A1'
        e.select(None);e.effects_browser.add('Glow');assert 'Select a clip' in e.toast.text()
        # Media removal keeps the file.
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):e.remove_media([ids['Poster']])
        assert ids['Poster'] not in e.p['media'] and (root/'Poster.png').exists();e.undo();assert ids['Poster'] in e.p['media']
        # Slow work on one worker does not hold back another.
        gate=threading.Event();e.jobs.submit(gate.wait,5);done=[];e.background(lambda:42,done.append);assert spin(2,lambda:done==[42]);gate.set()
        # Export through the dialog, with an encoder that cannot start.
        from delivery import Delivery
        missing('h264_missing');from engine import worker;worker.enabled=False # The list of encoders belongs to this process.
        def accept(d):d.codec.addItem('Missing','h264_missing');d.codec.setCurrentIndex(d.codec.count()-1);d.folder.setText(str(root));d.name.setText('Final');d.b.setValue(30);d.submit();return d.result()
        with patch.object(Delivery,'exec',accept):
            e.output();assert spin(20,lambda:not e.job);worker.enabled=True
        assert (root/'Final.mp4').exists() and 'could not start' in e.toast.text(),e.toast.text()
        with av.open(str(root/'Final.mp4')) as src:assert src.streams.video[0].codec_context.codec.canonical_name=='h264' and sum(1 for _ in src.decode(video=0))==30
        # Save creates a real cover, and layer-only projects get one too.
        e.save();assert spin(8,lambda:thumbnail(path).exists());im=Image.open(thumbnail(path));assert np.asarray(im.convert('L')).std()>8;im.close()
        only=root/'Titles.hoshiproject';q=edit(new(640,360,30),[dict(action='layer',mode='add',kind='Text',at=0,length=60,properties=dict(text='Hoshi'))]);save(only,q);cover(q,only);assert thumbnail(only).exists()
        e.marker();e.auto();assert read(str(path)+'.recovery')==e.p;e.save();assert not Path(str(path)+'.recovery').exists()
        pools=(e.timeline.strips.pool,e.play.pool,e.sp.pool,e.jobs,e.tasks,e.analysis);e.close();spin(.2)
        for pool in pools:pool.shutdown()
        print('PASS effects, media removal, independent workers, covers and recovery')
        # Home screen.
        empty=root/'Empty.hoshiproject';save(empty,new());gone=root/'Gone.hoshiproject'
        for f in (gone,empty,only,path):studio.remember(f)
        home.resize(1366,768);home.show();home.refresh();assert spin(5,lambda:all('Reading' not in i.data(INFO)['lines'][0] for i in home.items.values()));spin(.4)
        assert home.items[str(gone)].data(INFO)['missing'] and home.items[str(path)].data(INFO).get('pixmap');shot(home,'home')
        home.go('projects');home.search.setText('coa');spin(.05);assert not home.banner.isVisible(),'Search brought the banner back'
        assert [n for n,i in home.items.items() if not i.isHidden()]==[str(path)]
        home.go('home');assert home.banner.isVisible();home.search.setText('');home.view(False);spin(.2);shot(home,'homelist');home.view(True)
        with patch.object(QInputDialog,'getText',return_value=('Seaside',True)):home.rename(str(path))
        moved=root/'Seaside.hoshiproject';assert moved.exists() and not path.exists() and str(moved) in studio.recent() and thumbnail(moved).exists()
        home.duplicate(str(moved));copy_=root/'Seaside copy.hoshiproject';assert read(copy_)==read(moved)
        home.forget(str(copy_));assert copy_.exists() and str(copy_) not in studio.recent()
        home.pin(str(only));assert next(iter(home.items))==str(only)
        shutil.copy(empty,root/'Found.hoshiproject')
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(root/'Found.hoshiproject'),'')):home.relink(str(gone))
        assert str(root/'Found.hoshiproject') in studio.recent() and str(gone) not in studio.recent()
        names=[a.text() for a in home.menu(str(moved)).actions()];assert {'Open','Rename…','Duplicate','Pin to top','Show project files','Remove from recent projects','Delete project…'}<=set(names)
        assert not any('Glow' in n for n in home.items);home.close();home.pool.shutdown();spin(.1)
        for f in (path,moved,only,copy_,empty):thumbnail(f).unlink(missing_ok=True)
        print('PASS home cards, search, rename, duplicate, relink, pin and remove')
assert not problems,problems
sys.stdout.flush();os._exit(0)
