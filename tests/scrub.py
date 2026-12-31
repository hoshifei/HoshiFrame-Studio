"""Generated long GOP seeks. Use identical parameters on the baseline checkout."""
from tests.clips import h264
import os,time,tempfile,statistics,sys
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication
from engine.media import *
from engine.project import new,clip
from playback import Playback

def run():
    app=QApplication([])
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'scrub.mp4'
        with av.open(str(path),'w') as out:
            stream=h264(out,30)
            stream.cctx.width,stream.cctx.height=1280,720
            for i in range(240):
                image=Image.new('RGB',(1280,720),(i,60,130))
                image.paste('white',(4*i,40,4*i+40,160))
                for packet in stream.encode(av.VideoFrame.from_image(image)):out.mux(packet)
            for packet in stream.encode():out.mux(packet)
        p=new(1280,720,30)
        p['media']['v']=probe(path,30)
        p['clips'].append(clip(p,'v','V1',0))
        shown=[]
        player=Playback(lambda im:shown.append((time.perf_counter(),im.getpixel((5,5))[0])),lambda f:None)
        player.timer.start(12)
        player.pool.submit(lambda:None).result()
        t=time.perf_counter()
        def pump(limit):
            while time.perf_counter()<limit:
                app.processEvents()
                time.sleep(.002)
        for i in range(80):
            player.request(p,(i*13)%240,800)
            pump(t+.008*(i+1))
        active=len(shown)
        last=time.perf_counter()
        while (player.pending or player.future) and time.perf_counter()-last<5:pump(time.perf_counter()+.002)
        print('80 seeks, visible during drag',active,'presented',len(shown),'first ms',round((shown[0][0]-t)*1000),'settle ms',max(0,round((shown[-1][0]-last)*1000)),'last red',shown[-1][1])
        assert abs(shown[-1][1]-(79*13)%240)<6
        player.pool.shutdown()
        player.renderer.decoder.cache_clear()
if __name__=='__main__':run()
