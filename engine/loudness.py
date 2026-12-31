"""Read the installed libavfilter EBU R128 summary from a streamed mix."""
import av,re,gc,threading
from fractions import Fraction
import numpy as np
from .media import mix,samples,RATE
from .project import end
lock=threading.Lock()

def measure(p,abort=None):
    with lock:
        old=av.logging.get_level()
        av.logging.set_level(av.logging.INFO)
        try:
            with av.logging.Capture(local=True) as logs:
                graph=av.filter.Graph()
                src=graph.add_abuffer(sample_rate=RATE,format='fltp',layout='stereo',time_base=Fraction(1,RATE))
                scan=graph.add('ebur128','peak=true:framelog=verbose')
                sink=graph.add('abuffersink')
                graph.link_nodes(src,scan,sink);graph.configure()
                total=samples(p,end(p))
                def drain():
                    try:
                        while sink.pull():pass
                    except (av.error.BlockingIOError,av.error.EOFError):pass
                for i in range(0,total,RATE):
                    if abort and abort.is_set():return None
                    pcm=mix(p,i,min(RATE,total-i))
                    f=av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm.T),format='fltp',layout='stereo')
                    f.sample_rate=RATE;f.pts=i;f.time_base=Fraction(1,RATE)
                    src.push(f);drain()
                src.push(None);drain()
                del src,scan,sink,graph
                gc.collect()
            raw=''.join(x[2] for x in logs if x[1]=='ebur128')
            def read(pattern):
                m=re.search(pattern,raw)
                if not m:raise ValueError('No loudness data')
                return float(m.group(1))
            return dict(lufs=read(r'I:\s+(\S+) LUFS'),peak=read(r'Peak:\s+(\S+) dBFS'),lra=read(r'LRA:\s+(\S+) LU'))
        finally:av.logging.set_level(old)
