import os,tempfile,subprocess,types
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
import studio
app=start()
with tempfile.TemporaryDirectory() as folder:
    studio.SET=QSettings(folder+'/prefs.ini',QSettings.IniFormat)
    path=Path(folder)/'Previous.hoshiproject'
    old={'__name__':'engine.old','__package__':'engine'}
    exec(subprocess.check_output(['git','show','b0a3351:engine/project.py']),old)
    p=old['new'](1920,1080,30)
    p['markers']=[15,76]
    old['save'](path,p)
    h=Home();h.open(path);e=h.editor
    e.showNormal();e.resize(1366,768);app.processEvents()
    assert e.p==p
    e.save()
    assert read(path)==p
    for name in ['Assembly','Audio','Color','Effects','AI Editing','Captions','Editing']:
        workspace.preset(e,name);app.processEvents()
        assert e.timeline.width()>=450 and e.screen.width()>=150,(name,e.timeline.size(),e.screen.size())
    e.prop.hide()
    e.close();app.processEvents()
    h.open(path);app.processEvents()
    assert h.editor.prop.isHidden()
    print('PASS previous project and layout reopen at scale',app.devicePixelRatio())
    h.editor.close()
