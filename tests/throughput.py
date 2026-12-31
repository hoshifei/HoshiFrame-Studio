"""Short sustained decode and presentation-conversion benchmark. GPU counters are device-wide."""
from tests.clips import h264
import av,time,tempfile,subprocess,statistics,threading
import numpy as np
from pathlib import Path
from engine.media import PreviewDecoder
from fractions import Fraction
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/'test.mp4'
    with av.open(str(src),'w') as dst:
        stream=h264(dst,Fraction(30000,1001))
        stream.cctx.width,stream.cctx.height=1920,1080
        data=np.random.default_rng(32).integers(0,255,(1080,1920,3),dtype='uint8')
        for i in range(180):
            frame=av.VideoFrame.from_ndarray(np.roll(data,i*4,axis=1),format='rgb24')
            for packet in stream.encode(frame):dst.mux(packet)
        for pkt in stream.encode():dst.mux(pkt)
    for device in ('CPU','cuda','d3d11va'):
        gpu=[];halt=threading.Event()
        def sample():
            while not halt.is_set():
                try:
                    s=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,utilization.decoder,memory.used','--format=csv,noheader,nounits'],timeout=4,text=True)
                    gpu.append(list(map(int,s.splitlines()[0].split(','))))
                except Exception:return
                halt.wait(.3)
        th=threading.Thread(target=sample);th.start()
        start=time.perf_counter();cpu=time.process_time()
        dec=PreviewDecoder(str(src),device)
        for i in range(900):
            image=dec.frame((i%180)*1001/30000).reformat(width=800,height=450,format='rgb24').to_image()
        elapsed=time.perf_counter()-start
        print(device,dec.device,round(900/elapsed,1),'fps',round(time.process_time()-cpu,2),'CPU seconds',len(gpu),'gpu samples',np.max(gpu,axis=0).tolist() if gpu else '-',flush=True)
        halt.set();th.join();del dec
