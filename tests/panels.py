"""Panel sizes, maximize, collapse, float, remembered and saved layouts in every workspace. Argument part/count splits the work."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
from PySide6.QtCore import QSettings,Qt
from PySide6.QtWidgets import QTabBar
import studio,workspace
from studio import start,Home,save,new
import faulthandler;faulthandler.dump_traceback_later(40,exit=True) # A dialog that waits for an answer must not hang the test.
app=start()
def spin(s=.12):
    # On a busy computer one pass can take longer than s. The layout has to be finished as well.
    stop=time.monotonic()+s;rounds=0
    while time.monotonic()<stop or rounds<6 or PANELS and PANELS[-1].busy:app.processEvents();time.sleep(.002);rounds+=1
PANELS=[]
SIZES=[(1280,720),(1366,768),(1600,900),(1920,1080),(2560,1440),(1536,864),(1093,614)] # The last two are 1920 at 125 % and 1366 at 125 %.
def main(root,part,count):
    studio.SET=QSettings(str(root/f'p{part}.ini'),QSettings.IniFormat);path=root/f'a{part}.hoshiproject';save(path,new());h=Home();h.open(path);e=h.live.editor;e.resize(1366,768);e.show();spin(.3);P=e.panels;PANELS.append(P)
    pages=[n for i,n in enumerate(workspace.LAYOUTS) if i%count==part]
    for page in pages:
        for w,hh in SIZES:
            e.resize(w,hh);spin(.05);e.switch_page(page);spin();where=(page,w,hh)
            assert (e.width(),e.height())==(w,hh),('the window was forced larger',where,(e.width(),e.height()),{d.windowTitle():(d.minimumSizeHint().width(),d.minimumSizeHint().height()) for d in e.docks if not d.isHidden()})
            assert e.program.width()>=min(300,w*.2) and e.program.height()>=(90 if hh<700 else 130),('monitor',where,e.program.size());assert e.timeline.width()>w*.5 and e.timeline.height()>=72,('timeline',where,e.timeline.size())
            bars=[b for b in e.findChildren(QTabBar,options=Qt.FindDirectChildrenOnly) if b.isVisible()]
            for b in bars:assert not b.geometry().intersects(e.centralWidget().geometry().adjusted(3,3,-3,-3)),('a tab bar lies on the monitor',where,[([x.tabText(i) for i in range(x.count())],x.geometry().getRect()) for x in bars],[(d.windowTitle(),d.geometry().getRect()) for d in P.docked()])
            for d in P.docked():assert d.width()>=120 and d.height()>=80,('small panel',where,d.windowTitle(),d.size())
        # Dragging the edge above the timeline works in both directions, in every workspace.
        e.resize(1366,768);spin();e.switch_page(page);spin()
        got=[]
        for want in (190,430):e.resizeDocks([e.seq],[want],Qt.Vertical);spin();got.append(e.seq.height())
        assert abs(got[0]-190)<=45 and got[1]>=395,('timeline does not follow',page,got)
        # The user's sizes are kept when the window changes and when another workspace was open.
        P.remember();a=e.seq.height()/e.height();e.resize(1920,1080);spin();assert abs(e.seq.height()/e.height()-a)<.05,(page,'grow',a,e.seq.height()/e.height());e.resize(1366,768);spin();assert abs(e.seq.height()/e.height()-a)<.05,(page,'shrink')
        other='Essential' if page!='Essential' else 'Professional';e.switch_page(other);spin();e.switch_page(page);spin();assert abs(e.seq.height()/e.height()-a)<.05,(page,'return',a,e.seq.height()/e.height())
        before={d.objectName() for d in P.docked()}
        # Maximize and restore every visible panel and the monitor.
        for d in [None,*P.docked()]:
            P.maximize(d);spin(.06);t=d or e.centralWidget();assert t.width()>e.width()*.9 and t.height()>e.height()*.7,(page,'maximize',d and d.windowTitle(),t.size());P.maximize(d);spin(.08);assert {x.objectName() for x in P.docked()}==before and e.program.isVisible(),(page,'restore',d and d.windowTitle())
        # Collapse and reopen.
        P.sides();spin();assert P.docked()==[e.seq],[d.windowTitle() for d in P.docked()];assert e.program.width()>e.width()*.8;P.sides();spin();assert {x.objectName() for x in P.docked()}=={*before},(page,'collapse',before)
        # Reset returns to the default.
        e.reset_layout();spin();spec=workspace.layout(e,page);assert abs(e.seq.height()/e.height()-spec['seq'])<.08 or e.seq.height()<=e.seq.minimumSizeHint().height()+4,(page,'reset',e.seq.height()/e.height(),spec['seq'])
    if part==0:
        # Close and reopen, float and dock every panel. None can get lost.
        for d in e.docks:
            d.close();spin(.02);e.panels_menu.aboutToShow.emit();act=next(a for a in e.panels_menu.actions() if a.text()==d.windowTitle().split('   ')[0]);assert not act.isChecked();act.trigger();spin(.03);assert e.height()==768,(d.windowTitle(),e.height());assert not d.isHidden(),d.windowTitle();d.setFloating(True);spin(.02);assert d.isFloating() and d.titleBarWidget().isVisible();d.setFloating(False);spin(.02);assert not d.isFloating()
        e.switch_page('Essential');spin();e.reset_layout();spin();e.resizeDocks([e.seq],[400],Qt.Vertical);spin(.3);P.save_as('Mine');e.reset_layout();spin();assert e.seq.height()<370,(e.seq.height(),e.size(),[(d.windowTitle(),d.size().toTuple()) for d in P.docked()]);P.load('Mine');spin();assert abs(e.seq.height()-400)<20,e.seq.height();assert list(P.layouts())==['Mine'];P.drop('Mine');assert not P.layouts()
        # Another window remembers the last sizes.
        e.resizeDocks([e.seq],[420],Qt.Vertical);spin(.3);e.close();h.open(path);e=h.live.editor;PANELS.append(e.panels);e.resize(1366,768);e.show();spin(.3);assert abs(e.seq.height()-420)<25,('restart',e.seq.height())
    e.close();h.close();print('PASS panels',part,', '.join(pages))
if __name__=='__main__':
    part,count=[int(v) for v in (sys.argv[1].split('/') if len(sys.argv)>1 else (0,1))]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),part,count)
