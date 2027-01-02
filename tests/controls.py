"""Everyday controls as a person uses them: size, shape, frame rate, import, sound, save and export. Offscreen."""
import os,sys,tempfile,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt,QTimer,QMimeData,QUrl,QPoint
from PySide6.QtWidgets import QApplication,QDialog
import studio
from studio import *
from tests.desk import film,song
def spin(until=lambda:False,seconds=20):
    stop=time.monotonic()+seconds
    while not until():
        app.processEvents();time.sleep(.005)
        if time.monotonic()>stop:return False
    return True
app=studio.start()
def main(root,shots=None):
    for face in ('segoeui','segoeuib','seguisym'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+face+'.ttf')
    apply_style();studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat);film(root/'Clip.mp4');song(root/'Song.wav');folder=root/'more';folder.mkdir();film(folder/'Two.mp4',1)
    path=root/'Cut.hoshiproject';save(path,new());h=Home();e=Editor(h,path,new());e.resize(1366,768);e.show();spin(seconds=.4)
    def shot(name,w=None):
        if shots:spin(seconds=.25);(w or e).grab().save(str(shots/(name+'.png')))
    # The size button is on screen in the main window and shows the present values.
    b=e.format_button;assert b.isVisible() and '1920' in b.text() and '30' in b.text(),b.text();shot('main');QTest.mouseClick(b,Qt.LeftButton);spin(seconds=.2);panel=next((w for w in e.findChildren(QFrame) if type(w).__name__=='FormatPanel'),None);assert panel and panel.isVisible();shot('format',panel)
    panel.preset.setCurrentText('Instagram Reels');panel.choose();assert (panel.w.value(),panel.h.value())==(1080,1920);panel.swap.click();assert (panel.w.value(),panel.h.value())==(1920,1080);panel.swap.click();panel.rate.setCurrentText('24');panel.apply_.click();spin(seconds=.3);assert (e.p['w'],e.p['h'],e.p['fps'])==(1080,1920,24) and '9:16' in e.format_button.text(),(e.p['w'],e.p['h'],e.p['fps'],e.format_button.text());shot('portrait');e.undo();assert e.p['w']==1920 and e.p['fps']==30
    # Import a folder, then drop a video on a sound track.
    e.import_files([str(root/'Clip.mp4'),str(folder)]);assert spin(lambda:len(e.p['media'])==2),e.p['media'];k=next(k for k,m in e.p['media'].items() if m['path'].endswith('Clip.mp4'));before=len(e.p['clips']);e.place([k],'A1',0,part='audio');assert [(c['track'],c.get('part')) for c in e.p['clips'][before:]]==[('A1','audio')];e.undo();e.place([k],'A1',0);assert sorted(c['track'] for c in e.p['clips'][before:])==['A1','V1'];e.undo();e.place([k],'A1',0,part='audio');e.place([k],'V1',100)
    video=next(c for c in e.p['clips'] if c['track'][0]=='V');n=len(e.p['clips']);e.select(video['id'],[video['id']])
    if n==2:e.separate_audio();n=len(e.p['clips'])
    sounds=[c for c in e.p['clips'] if c['track'][0]=='A'];assert len(sounds)==2 and n==3,[(c['track'],c.get('part')) for c in e.p['clips']]
    # Trim, move, add an animated layer, undo and redo.
    e.select(video['id'],[video['id']]);e.op('trim',left=5,right=5);e.apply([dict(action='layer',mode='add',kind='Text',at=100,length=40)]);layer=e.p['layers'][-1];e.apply([dict(action='layer',mode='key',id=layer['id'],property='x',frame=100,value=300)]);e.apply([dict(action='layer',mode='key',id=layer['id'],property='x',frame=130,value=700)]);assert len(e.p['layers'][0]['keys']['x'])==2;e.undo();e.undo(True);assert len(e.p['layers'][0]['keys']['x'])==2;shot('timeline')
    e.save();assert not e.dirty and read(path)['layers']
    # Export dialog: warnings, estimates and a real background export.
    from delivery import Delivery
    d=Delivery(e);d.show();spin(seconds=.3);assert d.codec.findText('Maximum Compatibility',Qt.MatchContains)>=0;d.name.setText('Out');shot('export',d);d.submit();assert d.result()==QDialog.Accepted,d.warning.text();job=e.export(d.plan);e.show_exports();spin(lambda:job.percent>5 or job.over,30);e.seek(3);assert e.f==3;shot('exporting');assert spin(lambda:job.over,60) and job.state=='finished',(job.state,job.error);spin(seconds=.2);assert job.report.text()['encoder'];shot('exported');assert (d.dest).is_file()
    from performance import Performance
    q=Performance(e,studio.SET,e);q.show();spin(seconds=.3);shot('hardware',q);q.close()
    e.close();spin(seconds=.2);h.close();print('Export used',job.report.text());print('PASS controls')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        out=Path(sys.argv[1]) if len(sys.argv)>1 else None
        if out:out.mkdir(parents=True,exist_ok=True)
        main(Path(d).resolve(),out)
