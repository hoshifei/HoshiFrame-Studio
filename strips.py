"""Viewport tiles. No per-frame timeline widgets or whole-source PCM buffers."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QObject,Signal
from PySide6.QtGui import QPixmap,QImage
from engine.media import Render,audio_block,RATE,raster,shown_size
from engine.resources import limits,low_priority
from engine import peaks
import threading
import numpy as np

class Strips(QObject):
    ready=Signal(object,object)
    partly=Signal(str,object)
    def __init__(self,widget):
        super().__init__(widget)
        self.widget=widget
        self.pool=ThreadPoolExecutor(1)
        self.render=Render()
        self.pending=set()
        self.cache=OrderedDict()
        self.ready.connect(self.store)
        self.sound=ThreadPoolExecutor(1,initializer=low_priority);self.stop=threading.Event();self.reading={};self.failed={};self.partly.connect(self.heard)
    def store(self,k,value):
        self.pending.discard(k)
        if isinstance(value,QImage):value=QPixmap.fromImage(value)
        self.cache[k]=value
        if len(self.cache)>280:self.cache.popitem(last=False)
        self.widget.update()
    def waves(self,path):
        """Peaks of a file, perhaps only the first part so far. None while nothing is known, False when it has no readable sound."""
        v=peaks.ready(path)
        if v:return v
        if path in self.failed:return False
        if path not in self.reading:self.reading[path]=None;self.sound.submit(self.listen,path)
        return self.reading[path]
    def listen(self,path):
        def tell(v):
            try:self.partly.emit(path,v)
            except RuntimeError:pass
        try:tell(peaks.get(path,self.stop,tell))
        except InterruptedError:pass
        except Exception as exc:tell(str(exc) or type(exc).__name__)
    def heard(self,path,v):
        if isinstance(v,str):self.failed[path]=v;self.reading.pop(path,None)
        elif v.done:self.reading.pop(path,None)
        else:self.reading[path]=v
        self.widget.update()
    def refresh(self):
        """Files may have changed or come back."""
        self.cache.clear();self.failed.clear();peaks.forget()
    def tile(self,key):
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if key not in self.pending and len(self.pending)<limits.tiles and not (limits.pause and limits.playing.is_set()):
            self.pending.add(key)
            self.pool.submit(self.build,key)
    def build(self,key):
        path,kind,start,stop=key
        try:
            if kind=='audio':
                # Only for a close view, where single samples matter. Everything else comes from engine.peaks.
                data=[]
                for block in range(int(start//2),int(stop//2)+1):
                    raw=audio_block(path,block);a=max(0,round((start-block*2)*RATE));b=min(len(raw),round((stop-block*2)*RATE))
                    if b>a:data.append(raw[a:b])
                flat=np.concatenate(data);cut=np.linspace(0,len(flat),min(128,len(flat)),endpoint=False).astype(int);value=(np.minimum.reduceat(flat,cut),np.maximum.reduceat(flat,cut))
            else:
                if kind=='image':im=self.render.still(path).convert('RGB').copy()
                else:
                    decoder=self.render.decoder(path)
                    frame=decoder.frame(start)
                    fw,fh=shown_size(frame,decoder.v);k=min(160/fw,90/fh)
                    im=raster(frame,max(1,round(fw*k)),max(1,round(fh*k)))
                im.thumbnail((160,90))
                value=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
        except Exception:value=False
        try:self.ready.emit(key,value)
        except RuntimeError:pass
    def close(self):
        self.pool.submit(self.render.decoder.cache_clear)
        self.pool.shutdown(False);self.stop.set();self.sound.shutdown(False,cancel_futures=True)
