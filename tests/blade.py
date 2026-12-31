"""Cutting with the real blade tool: Qt mouse events on the real timeline, short clips, zoom, snapping, links, tracks and undo."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(100,exit=True)
from PySide6.QtTest import QTest
from PySide6.QtCore import QSettings,Qt,QPoint,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
import studio
from studio import start,Home,save,new
from engine.project import edit,clip
app=start()
def spin(s=.02):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.001)
def hover(t,x,y,mods=Qt.NoModifier):
    p=QPointF(x,y);app.sendEvent(t,QMouseEvent(QEvent.MouseMove,p,t.mapToGlobal(p),Qt.NoButton,Qt.NoButton,mods))
def click(t,x,y,mods=Qt.NoModifier):QTest.mouseClick(t,Qt.LeftButton,mods,QPoint(round(x),round(y)))
def main(root,part,shots):
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';p=new();fps=p['fps']
    p['media']['m']=dict(path=str(root/'none.mp4'),kind='video',frames=3000,duration=100.,width=1920,height=1080,audio=True,fps=float(fps))
    p['media']['s']=dict(p['media']['m'],kind='audio',width=0,height=0)
    save(path,p);h=Home();h.open(path);e=h.live.editor;e.resize(1366,768);e.show();spin(.3);t=e.timeline;base=e.p
    def lay(*rows):
        """Clips as (track, start, length, link)."""
        q=dict(base,clips=[dict(clip(base,'m' if track[0]=='V' or link else 's',track,at),start=20,length=n,**({'part':'video' if track[0]=='V' else 'audio'} if link else {}),**({'link':link} if link else {})) for track,at,n,link in rows]);e.commit(q);e.select(None);spin();return [c['id'] for c in e.p['clips']]
    def pieces(track='V1'):return sorted((c['at'],c['length'],c['start']) for c in e.p['clips'] if c['track']==track)
    def middle(track):top,n=t.rows()[track];return top+n//2
    failed=[];count=0
    e.mode(True)
    for snap in dict(on=(True,),off=(False,),tools=()).get(part,(True,False)):
        e.snap=snap
        for n in (2,3,5,10,30):
            # From a whole view to single frames of more than 20 pixels.
            for zoom in (12,40,150,700):
                for k in range(1,n):
                    lay(('V1',60,n,None),*([('V1',60+n,n,None)] if zoom/fps>=2 else []));e.seek(60);t.setzoom(zoom,None);t.bar.setValue(round(60*zoom/fps)-200);spin(0)
                    t.repaint();x=min(t.x(60)+k*zoom/fps,max(r.right() for r in t.rects.values() if r.left()==t.x(60)));click(t,x,middle('V1'));got=pieces();count+=1
                    exact=zoom/fps>=2.;good=len(got)==2+exact and got[0][0]==60 and got[0][1]+got[1][1]==n and got[1][0]==60+got[0][1] and got[1][2]==20+got[0][1] and (not exact or got[0][1]==k)
                    if not good:failed.append((snap,n,zoom,k,got))
    print('cuts',count,'failed',len(failed),failed[:3]);assert not failed
    if part in ('on','off'):return
    def at(f):return t.x(f)
    def view(zoom,f=60):t.setzoom(zoom);t.bar.setValue(round(f*zoom/fps)-200);spin(0)
    # The preview shows the same frame that the click cuts, and leaves with the mouse.
    e.snap=True;lay(('V1',60,10,None));view(300);x=at(63);hover(t,x,middle('V1'));assert t.knife['at']==63 and [c['id'] for c in t.knife['clips']]==[e.p['clips'][0]['id']];t.repaint()
    if shots:e.grab().save(str(shots/'blade.png'))
    click(t,x,middle('V1'));assert pieces()==[(60,3,20),(63,7,23)];app.sendEvent(t,QEvent(QEvent.Leave));assert t.knife is None
    assert t.cursor().pixmap().isNull() is False,'the blade is the pointer'
    # The outermost pixels cut the first and last possible frame. The playhead inside the clip attracts, unless Ctrl is held.
    for x,n in ((at(60),1),(at(70)-2,9)):lay(('V1',60,10,None));click(t,x,middle('V1'));assert pieces()[0][1]==n,(n,pieces())
    lay(('V1',60,30,None));view(90);e.seek(75);x=at(77);click(t,x,middle('V1'));assert pieces()[0][1]==15,pieces()
    lay(('V1',60,30,None));click(t,x,middle('V1'),Qt.ControlModifier);assert pieces()[0][1]==17,pieces()
    # One frame, a locked track and an empty place change nothing and say why.
    lay(('V1',60,1,None));p=e.p;view(300);click(t,at(60)+3,middle('V1'));assert e.p is p and 'one frame' in e.statusBar().currentMessage();e.seek(60);e.split();assert e.p is p and 'one frame' in e.statusBar().currentMessage()
    lay(('V1',60,10,None));e.lock('V1');p=e.p;click(t,at(65),middle('V1'));assert e.p is p and 'locked' in e.statusBar().currentMessage();e.lock('V1');p=e.p
    click(t,at(90),middle('V1'));assert e.p is p;e.split([p['clips'][0]],60);assert e.p is p,'an edge is not a cut'
    # Picture and sound stay linked in pairs, one undo returns them, and redo cuts again.
    lay(('V1',60,5,'L'),('A1',60,5,'L'));before=e.p;view(300);click(t,at(62),middle('V1'));assert pieces()==[(60,2,20),(62,3,22)]==pieces('A1'),(pieces(),pieces('A1'),e.statusBar().currentMessage());links=[c['link'] for c in e.p['clips']];assert len(set(links))==2 and all(links.count(v)==2 for v in links);after=e.p
    e.undo();assert e.p==before;e.undo(True);assert e.p==after;click(t,at(63)+6,middle('A1'));assert len(pieces())==3 and pieces()==pieces('A1')
    # Shift cuts every unlocked track, a selection cuts its own clips, and Ctrl+Shift+K does it at the playhead.
    ids=lay(('V1',60,30,None),('V2',60,30,None),('A1',60,30,None));view(90);click(t,at(70),middle('V1'),Qt.ShiftModifier);assert [len(pieces(k)) for k in ('V1','V2','A1')]==[2,2,2]
    ids=lay(('V1',60,30,None),('V2',60,30,None),('A1',60,30,None));e.select(ids[0],{ids[0],ids[1]});click(t,at(70),middle('V2'));assert [len(pieces(k)) for k in ('V1','V2','A1')]==[2,2,1]
    lay(('V1',60,30,None),('V2',60,30,None));e.seek(80);e.setFocus();QTest.keyClick(e,Qt.Key_K,Qt.ControlModifier|Qt.ShiftModifier);spin();assert [len(pieces(k)) for k in ('V1','V2')]==[2,2]
    # A title is cut by the blade too.
    lay(('V1',0,30,None));e.apply([dict(action='layer',mode='add',kind='Text',at=60,length=20,text='Hi')]);view(90);spin(.1);t.repaint();r=next(r for r,k,_,v in t.assets if k=='layer');click(t,at(70),r.center().y());assert [(v['at'],v['length']) for v in e.p['layers']]==[(60,10),(70,10)],e.p['layers']
    e.commit(dict(e.p,layers=[]))
    # Tiny clips: each one can be selected from its own pixels and moved without catching a trim edge.
    e.mode(False);ids=lay(*[('V1',60+3*i,3,None) for i in range(12)]);view(80)
    for i,key in enumerate(ids):click(t,at(60+3*i)+4,middle('V1'));assert e.sel==key,(i,e.sel)
    lay(('V1',60,1,None));view(5);click(t,at(60)+1,middle('V1'));assert e.sel==e.p['clips'][0]['id'];assert t.hit(at(60)+1,middle('V1'))[1]=='move'
    # Gaps: one on a track, or all that are empty everywhere. Linked sound follows.
    lay(('V1',10,10,'L'),('A1',10,10,'L'),('V1',50,10,None));gap=e.gap_at('V1',30);assert gap==('V1',20,30);e.close_gap(gap);assert pieces()==[(10,10,20),(20,10,20)];e.close_gaps();assert pieces()[0][0]==0==pieces('A1')[0][0] and pieces()[1][0]==10
    # The point below the mouse stays while zooming with the wheel, also in small steps.
    from PySide6.QtGui import QWheelEvent
    lay(('V1',0,2900,None));view(60,900);x=600
    for turn in (120,30,-60,-120,240):
        f=(x-t.x(0))*fps/t.zoom;q=QPointF(x,60);app.sendEvent(t,QWheelEvent(q,t.mapToGlobal(q),QPoint(),QPoint(0,turn),Qt.NoButton,Qt.ControlModifier,Qt.NoScrollPhase,False));assert abs((x-t.x(0))*fps/t.zoom-f)*t.zoom/fps<1.6,(turn,f)
    # Snapping distance is adjustable.
    e.snap_distance=3;assert abs(t.reach()*t.zoom/fps-3)<1e-6
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d),(sys.argv+['all'])[1],Path(sys.argv[2]) if len(sys.argv)>2 else None)
    print('PASS blade');sys.stdout.flush();os._exit(0)
