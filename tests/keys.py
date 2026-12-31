"""Tool buttons and keyboard shortcuts: names, keys, explanations, cursors, labels, conflicts and kept preferences."""
import os,sys,tempfile,time,json
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts')
import faulthandler;faulthandler.dump_traceback_later(40,exit=True)
from PySide6.QtTest import QTest
from PySide6.QtCore import QSettings,Qt
from PySide6.QtGui import QKeySequence
import studio,bindings,icons
from bindings import merge,save_keys,load_keys,norm,PLAIN
from studio import start,Home,save,new
app=start()
def spin(s=.1):
    stop=time.monotonic()+s
    while time.monotonic()<stop:app.processEvents();time.sleep(.002)
def main(root,shots):
    # Keys of the user stay when a later version brings a default that uses the same key.
    d={'Save':'Ctrl+S','New thing':'Ctrl+F',PLAIN+'Razor tool':'C',PLAIN+'Zoom to selection':'Shift+F'}
    got=merge({'Save':'Ctrl+F',PLAIN+'Razor tool':'X','Gone':'F9'},d);assert got=={'Save':'Ctrl+F','New thing':'',PLAIN+'Razor tool':'X',PLAIN+'Zoom to selection':'Shift+F'},got
    assert merge({'Sequence / Fit current clip':'Shift+J'},d)[PLAIN+'Zoom to selection']=='Shift+J';assert merge({'Save':5,'New thing':'nonsense++'},d)==d and merge([],d)==d
    assert merge({PLAIN+'Razor tool':''},d)[PLAIN+'Razor tool']=='','a cleared key stays cleared'
    studio.SET=QSettings(str(root/'p.ini'),QSettings.IniFormat);path=root/'a.hoshiproject';save(path,new());h=Home();h.open(path);e=h.live.editor;e.resize(1366,768);e.show();spin(.3)
    # No two commands share a default key, and every drawing is different.
    used=[norm(v) for v in e.default_keys.values() if v];assert len(used)==len(set(used)),[v for v in used if used.count(v)>1]
    assert len(set(icons.PATHS.values()))==len(icons.PATHS),'two icons look the same'
    for b in e.helped:
        name,command,about,_=b.help;assert command is None or command in e.commands,command;tip=b.toolTip();assert name in tip and len(about)>15 and b.accessibleName()==name and b.accessibleDescription()==about
        key=e.commands[command].shortcut().toString() if command else '';assert not key or key.replace('&','&amp;').replace('<','&lt;') in tip,(name,tip)
    # Buttons show the active tool, and the pointer changes with it.
    seen=set()
    for mode,b in e.buttons.items():
        QTest.mouseClick(b,Qt.LeftButton);assert b.isChecked() and sum(x.isChecked() for x in e.buttons.values())==1,mode
        c=e.timeline.cursor();seen.add(c.pixmap().cacheKey() if c.shape()==Qt.BitmapCursor else c.shape())
    assert len(seen)==len(e.buttons),'tools share a pointer';QTest.keyClick(e,Qt.Key_V);assert e.buttons['select'].isChecked()
    if shots:e.grab().save(str(shots/'tools.png'))
    e.show_labels(True);spin();assert e.buttons['razor'].text()=='Razor' and all(e.toolrow.rect().contains(b.geometry()) for b in e.helped)
    if shots:e.grab().save(str(shots/'tools_named.png'))
    e.show_labels(False);assert e.buttons['razor'].text()=='' and e.buttons['razor'].width()==27
    # The editor: search by name and key, conflict, take over, save, use.
    dlg=bindings.Bindings(e,studio.SET);rows=lambda:[k for i,k in enumerate(dlg.fields) if not dlg.table.isRowHidden(i)]
    dlg.search.setText('razor');assert rows()==[PLAIN+'Razor tool'];dlg.search.setText('ctrl+k');assert 'Clip / Split' in rows();dlg.search.clear()
    razor=dlg.fields[PLAIN+'Razor tool'];razor.setKeySequence(QKeySequence('V'));assert not dlg.ok.isEnabled() and 'Select tool' in dlg.state.text() and not dlg.solve.isHidden(),dlg.state.text()
    if shots:dlg.show();spin();dlg.grab().save(str(shots/'keys.png'))
    dlg.take();assert dlg.ok.isEnabled() and dlg.values()[PLAIN+'Select tool']=='';dlg.only.setChecked(True);assert len(rows())==2;dlg.save()
    assert set(json.loads(studio.SET.value('keys012')))=={PLAIN+'Razor tool',PLAIN+'Select tool'};QTest.keyClick(e,Qt.Key_V);assert e.razor;assert '>V<' in e.buttons['razor'].toolTip() and '#c6a8ff' not in e.buttons['select'].toolTip()
    dlg=bindings.Bindings(e,studio.SET);dlg.fields['File / Save'].setKeySequence(QKeySequence('G'));assert not dlg.ok.isEnabled();dlg.fill(e.default_keys);assert dlg.ok.isEnabled();dlg.save();QTest.keyClick(e,Qt.Key_V);assert not e.razor and json.loads(studio.SET.value('keys012'))=={}
    e.close();h.close();print('PASS tool help, pointers, labels and shortcut editor')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:main(Path(d).resolve(),Path(sys.argv[1]) if len(sys.argv)>1 else None)
