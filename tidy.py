"""Give back what a closed project held, and keep the garbage collector on the interface thread."""
import gc
from PySide6.QtCore import QObject,QTimer
from shiboken6 import isValid

class Collector(QObject):
    """Python may start its garbage collector on any thread. Interface objects that it finds on a worker thread would be
    destroyed there, which Qt does not allow and which can damage memory. So it runs only here, on the interface thread."""
    def __init__(self,parent,busy=lambda:False):
        super().__init__(parent);self.busy=busy;gc.disable();gc.freeze();self.full=0
        self.timer=QTimer(self);self.timer.timeout.connect(self.look);self.timer.start(500)
    def look(self):
        a,b,_=gc.get_count();limit=gc.get_threshold()[0] or 2000
        if a<=limit:return
        self.full+=1
        # A complete run takes longer, so it waits for the end of a playback.
        if self.full>=40 and not self.busy():self.full=0;gc.collect()
        else:gc.collect(1 if b>8 else 0)
    def stop(self):self.timer.stop();gc.enable()

LEFT=[]
def ours():
    """Living interface objects of our own classes. Nothing in Qt is asked about them: a text document or another part that Qt
    removed by itself can look alive to Python, and any call to it, even findChildren of a window, ends the program."""
    return [o for o in gc.get_objects() if issubclass(type(o),QObject) and type(o).__module__.split('.')[0] not in ('PySide6','shiboken6') and isValid(o)]
def release(window,keep):
    """After a window is destroyed: drop what its Python side still holds. Signals connected to small functions keep such
    objects alive, and with them every picture, decoder and undo step of the project."""
    parts=[o for o in ours() if o is not window]
    def empty():
        for o in parts:
            if isValid(o):continue # It belongs to another window.
            # The way to the window stays, so that late answers of a worker can still ask whether it is open.
            try:known={k:v for k,v in o.__dict__.items() if v is window};o.__dict__.clear();o.__dict__.update(known)
            except (AttributeError,RuntimeError):pass
        window.__dict__.clear();window.__dict__.update(keep);parts.clear();LEFT.remove(empty)
        QTimer.singleShot(0,gc.collect)
    LEFT.append(empty);window.destroyed.connect(lambda *_:QTimer.singleShot(0,empty))
