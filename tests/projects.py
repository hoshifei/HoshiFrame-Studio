import os,tempfile
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
from PySide6.QtTest import QTest
app=start()
QStandardPaths.setTestModeEnabled(True)
with tempfile.TemporaryDirectory() as root:
    pref=QSettings(root+'/prefs.ini',QSettings.IniFormat)
    pref.setValue('projects',root)
    d=CreateProject(None,pref)
    d.show()
    d.title.setText('Preview')
    assert d.folder.text()==root
    QTest.mouseClick(next(i for i in d.findChildren(QPushButton) if i.text()=='Create'),Qt.LeftButton)
    assert d.result() and d.path.exists() and read(d.path)['match_first']
    duplicate=CreateProject(None,pref);duplicate.title.setText('Preview');duplicate.create()
    assert 'exists' in duplicate.message.text()
    duplicate.title.setText('../bad');duplicate.create()
    assert not duplicate.result()
    print('PASS new project, location, invalid names and duplicate protection')

def locked_cover():
    """A scanner holds the cover of a project. Renaming the project must still work."""
    import os,tempfile;os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from pathlib import Path
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    app=QApplication.instance() or QApplication([]);import studio,win32file
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d=Path(d);studio.SET=QSettings(str(d/'s.ini'),QSettings.IniFormat);old=studio.thumbnail;studio.thumbnail=lambda f:d/(Path(f).stem+'.jpg')
        try:
            for share,copied in ((1,True),(0,False)):
                (d/f'a{share}.jpg').write_bytes(b'x');h=win32file.CreateFile(str(d/f'a{share}.jpg'),0x80000000,share,None,3,0,None)
                try:studio.Home.swap(None,str(d/f'a{share}.hoshiproject'),d/f'b{share}.hoshiproject')
                finally:h.Close()
                assert (d/f'b{share}.jpg').exists()==copied
        finally:studio.thumbnail=old
    print('PASS renaming with a locked cover')
locked_cover()
