import os,time,tempfile
os.environ['QT_QPA_PLATFORM']='offscreen'
from studio import *
from speech import Speech
import studio
app=start()
with tempfile.TemporaryDirectory() as folder:
    studio.SET=QSettings(folder+'/prefs.ini',QSettings.IniFormat)
    h=Home()
    e=Editor(h,Path(folder)/'test.hoshiproject',new(320,180,24))
    e.show()
    try:
        for voice in [True,False]:
            d=Speech(e)
            d.mode.setCurrentIndex(int(voice))
            d.text.setPlainText('Welcome to the studio. This is a local video editing test.')
            d.lang.setText('en')
            d.show();d.run()
            while d.busy:
                app.processEvents();time.sleep(.04)
            print(d.note.text(),end=' ',flush=True)
            assert d.result()
            if voice:
                print(e.p['clips'][0]['length'],flush=True)
                assert e.p['clips'][0]['track']=='A2'
            else:
                print(e.p['captions'])
                assert 'studio' in e.p['captions'][0]['text'].lower() or 'studio' in str(e.p['captions']).lower()
                e.undo()
                assert not e.p.get('captions')
        print('PASS local neural speech and transcription')
    finally:
        e.dirty=False;e.close()
        for pool in (e.play.pool,e.sp.pool,e.timeline.strips.pool,e.jobs):pool.shutdown()
