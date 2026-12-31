"""Voice Studio window with a stand-in speech program. No model is loaded and nothing is downloaded."""
import sys,tempfile,time,json,queue
from pathlib import Path
from unittest.mock import patch
def run(shots):
    import studio,voice_ui
    from studio import start,apply_style,Home,save,new,read,QSettings,QStandardPaths,QFontDatabase,QMessageBox,end
    from engine.narration import Narrator
    from engine.voices import Models,engine
    from tests import voice
    app=start();sys.excepthook=sys.__excepthook__;QStandardPaths.setTestModeEnabled(True)
    for f in ('segoeui','segoeuib','seguisym'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f+'.ttf')
    apply_style()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);fake=root/'fake.py';fake.write_text(voice.FAKE);studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);path=root/'P.hoshiproject';save(path,new(640,360,30));voice_ui.narrator=n=Narrator(Models(root/'models'),root/'cache',sys.executable,fake);home=Home();home.open(path);e=home.editor;e.show()
        def until(fn,s=12):
            stop=time.monotonic()+s
            while time.monotonic()<stop and not fn():app.processEvents();time.sleep(.005)
            assert fn()
        assert not getattr(e,'voice_studio',None);e.voice();v=e.voices;assert v.voice.currentText()=='am_adam'
        v.text.setPlainText('Hello there. This is the second sentence.\n\nA new paragraph.');v.generate();until(lambda:not v.future);assert v.table.rowCount()==3 and v.add.isEnabled() and all(v.table.item(i,0).text()=='●' for i in range(3)),v.note.text()
        v.table.item(1,1).setText('A changed second sentence.');v.table.item(1,2).setText('1.3');assert v.items[1]['speed']==1.3 and 'changed second' in v.text.toPlainText() and v.go.isEnabled() and not v.add.isEnabled() and v.table.item(0,0).text()=='●';v.generate();until(lambda:not v.future);assert n.stats['reused']==2 and v.items[1]['speed']==1.3
        depth=len(e.history);v.captions.setChecked(True);v.insert();c=e.p['clips'][0];assert c['track']=='A2' and len(e.history)==depth+1 and [x['text'] for x in e.p['captions']]==[i['text'] for i in v.items];assert e.p['captions'][-1]['stop']<=c['at']+c['length']+1
        if shots:e.grab();v.grab().save(str(shots/'voice.png'))
        # Reopen the script of a clip, change one sentence and replace the clip in place.
        e.select(c['id']);e.op('set',key='gain',value=60);v.captions.setChecked(False);v.text.clear();v.read_text();v.load_clip();assert len(v.items)==3 and v.items[1]['speed']==1.3;v.table.item(2,1).setText('Another, much longer final paragraph for the end.');v.generate();until(lambda:not v.future);v.insert(True);d=e.p['clips'];assert len(d)==1 and d[0]['at']==c['at'] and d[0]['length']>c['length'] and d[0]['gain']==60,(v.note.text(),d)
        # Models: planned engines cannot be installed, and No means no download.
        v.tabs.setCurrentIndex(1);tree=v.models;tree.setCurrentItem(tree.topLevelItem(1));assert not v.get.isEnabled() and 'cannot use' in v.about.text();item=next(tree.topLevelItem(0).child(i) for i in range(28) if 'Heart' in tree.topLevelItem(0).child(i).text(0));tree.setCurrentItem(item);assert v.get.isEnabled()
        with patch.object(QMessageBox,'exec',return_value=QMessageBox.No):v.download()
        assert not v.future
        if shots:v.grab().save(str(shots/'models.png'))
        with patch.object(QMessageBox,'exec',return_value=QMessageBox.Yes):v.download()
        until(lambda:not v.future);assert 'tried to download' in v.about.text() and not v.n.models.own(engine('kokoro'),engine('kokoro')['voices']['af_heart']['file']).exists()
        # Agents: review by default, a download always asks, and the result is one undoable edit.
        e.live.enable('Edit');e.live.grant('Edit with Review');q=queue.Queue();send=lambda **r:e.live.handle((e.live.token,dict(client='t',agent='Claude Code',**r),q,time.monotonic()))
        send(tool='voices');s=q.get(timeout=3)['data'];assert 'am_adam' in s['engines'][0]['installed'] and s['busy']=='' and len(json.dumps(s))<4000
        send(tool='narrate',text='Made by an agent.',at=300);assert e.live.ask.isVisible() and q.empty();e.live.ask.button(QMessageBox.No).click();until(lambda:not q.empty());assert 'Not approved' in q.get()['error']
        depth=len(e.history);send(tool='narrate',text='Made by an agent.',at=300);e.live.ask.button(QMessageBox.Yes).click();until(lambda:not q.empty());assert q.get()['data']['started'];until(lambda:len(e.p['clips'])==2);assert e.p['clips'][-1]['at']==300 and len(e.history)==depth+1 and e.agents_panel.rec.steps[-1]['who']=='Claude Code'
        e.live.review=False;send(tool='voice_install',engine='kokoro',voice='af_heart');assert e.live.ask.isVisible() and 'Claude Code' in e.live.ask.text();e.live.ask.button(QMessageBox.No).click();until(lambda:not q.empty());assert 'error' in q.get()
        for bad in (dict(tool='voice_install',engine='f5-tts'),dict(tool='narrate',text='x',voice='af_heart'),dict(tool='narrate',text='')):send(**bad);assert 'error' in q.get(timeout=3)
        n.close();e.live.enable('Off');e.dirty=False;e.close()
    print('PASS Voice Studio window, single sentences, captions, replacing, models and agent approval')
