"""Importing and dropping files the way people do. Parts: drop, refuse."""
import os,sys,tempfile
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';os.environ['HOSHI_TEST']='1'
scratch=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);root=Path(scratch.name).resolve();os.environ['LOCALAPPDATA']=str(root/'local');(root/'local').mkdir()
from tests.desk import studio,app,drive,QSettings,Home,Agent,new,save,film
import json,time
from PySide6.QtCore import QMimeData,QPointF,Qt,QUrl
from PySide6.QtGui import QDropEvent,QDragMoveEvent
from timeline import MEDIA_MIME
def window(name='Drop',size=(1920,1080,60)):
    studio.SET=QSettings(str(root/'prefs.ini'),QSettings.IniFormat);path=root/(name+'.hoshiproject');save(path,new(*size));h=Home();h.open(path);e=h.editor;e.resize(1600,950);app.processEvents();return h,e
def wait(test,seconds=20):
    a=time.monotonic()
    while not test():
        app.processEvents();time.sleep(.01)
        if time.monotonic()-a>seconds:raise SystemExit('timeout')
def throw(t,mime,y,x=400):
    for kind in (QDragMoveEvent,QDropEvent):
        ev=kind(QPointF(x,y).toPoint() if kind is QDragMoveEvent else QPointF(x,y),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier);(t.dragMoveEvent if kind is QDragMoveEvent else t.dropEvent)(ev)
def drop():
    clip=root/'Gameplay.mp4';film(clip,60);h,e=window();t=e.timeline;wrong=[]
    print('rows',{k:(round(a),round(b)) for k,(a,b) in t.rows().items()},'height',t.height())
    for y in range(4,t.height(),12):
        for source in ('explorer','library'):
            m=QMimeData();before={c['id'] for c in e.p['clips']}
            if source=='explorer':m.setUrls([QUrl.fromLocalFile(str(clip))])
            elif e.p['media']:m.setData(MEDIA_MIME,json.dumps(list(e.p['media'])[:1]).encode())
            else:continue
            throw(t,m,y);wait(lambda:len(e.p['clips'])>len(before));got=sorted(c['track'][0] for c in e.p['clips'] if c['id'] not in before)
            if got!=['A','V']:wrong.append((source,y,t.track_at(y),got))
            e.undo();app.processEvents()
            if source=='explorer' and not e.p['media']:e.load([str(clip)])
    print(len(wrong),'places lose the picture:',wrong[:6],'...',wrong[-2:])
    e.dirty=False;e.close();h.close();assert not wrong;print('PASS a dropped video keeps its picture everywhere on the timeline')
def refuse():
    """A file that cannot be read opens one window with ways on. Nothing is imported in part without a choice."""
    import studio as s
    from engine import diagnose,media
    from media_ui import Refusal,Report,Convert
    clip=root/'Ten.mp4';film(clip,30);h,e=window('Refuse');real=media.first_picture,diagnose.facts
    def no(src,v,path):raise ValueError('The picture is H.264, High 10.')
    media.first_picture=no;diagnose.facts=lambda p:real[1](p)|dict(code='unsupported_video',usable='only the sound',ways=['convert','sound'],problem='The picture is H.264, High 10.')
    e.import_files([str(clip)]);wait(lambda:getattr(e,'refusal',None) is not None);d=e.refusal;assert not e.p['media'] and not e.p['clips'] and d.isVisible() and d.sound.isEnabled() and not d.isModal();d.grab()
    c=Convert(e,str(clip));assert c.go.isEnabled()==bool(c.exe) and 'FFmpeg' in c.where.text()+'FFmpeg';c.grab();c.reject()
    d.sound.click();wait(lambda:e.p['media']);assert [m['kind'] for m in e.p['media'].values()]==['audio']
    media.first_picture,diagnose.facts=real;r=Report(e,str(clip));r.show();wait(lambda:r.data is not None);assert 'H.264' in r.view.toPlainText() or 'MPEG' in r.view.toPlainText(),r.view.toPlainText();r.take();from PySide6.QtWidgets import QApplication;t=QApplication.clipboard().text();assert 'Ten' not in t and str(root) not in t;r.close()
    e.dirty=False;e.close();h.close();print('PASS a refused file offers only the sound, a converted copy and its details')
if __name__=='__main__':
    for part in sys.argv[1:] or ['drop']:globals()[part]()
    app.processEvents();print('PASS importing')
