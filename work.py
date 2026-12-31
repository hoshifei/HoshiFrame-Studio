"""Background jobs of the whole application. Exports, analysis and proxies keep running while the project is edited."""
import secrets,threading,time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QObject,QTimer,Signal
from engine import log
from engine.resources import Cancelled

class Job:
    def __init__(self,kind,title,who,report):
        self.id=secrets.token_hex(4);self.kind,self.title,self.who,self.report=kind,title,who,report;self.state='queued';self.percent=0;self.result=self.error=None;self.cancel=threading.Event();self.made=time.time();self.note=''
    @property
    def over(self):return self.state in ('finished','failed','cancelled')
    def text(self):
        """Measured state only. Export details come from the encoder itself."""
        out=dict(job=self.id,kind=self.kind,title=self.title,state=self.state,percent=self.percent)
        if self.report and self.report.start is not None:out|=self.report.text()
        if self.note:out['note']=self.note
        if self.result is not None:out['result']=self.result
        if self.error:out['error']=self.error
        return out

class Jobs(QObject):
    changed=Signal(object);ended=Signal(object)
    KEEP=40
    def __init__(self):
        super().__init__();self.items=OrderedDict();self.waiting=[];self.after={}
        # Two exports never run together. Smaller jobs have their own line, so an export does not hold them back.
        self.pools={k:ThreadPoolExecutor(1,k) for k in ('export','work')};self.ended.connect(self.settle)
    def run(self,kind,title,fn,done=None,who='You',pool='work',report=None):
        """fn(job) runs on a worker. done(job) runs on the interface thread before anyone who waits is told."""
        job=Job(kind,title,who,report);self.items[job.id]=job;self.after[job.id]=done
        for k in [k for k,v in self.items.items() if v.over][:max(0,len(self.items)-self.KEEP)]:del self.items[k]
        self.pools[pool].submit(self.work,job,fn);self.changed.emit(job);return job
    def work(self,job,fn):
        try:
            if job.cancel.is_set():raise Cancelled(job.kind)
            job.state='running';job.result=fn(job);state='cancelled' if job.cancel.is_set() and not job.result else 'finished'
        except Cancelled:state='cancelled'
        except Exception as exc:
            state='failed';job.error=log.explain(exc)
            if type(exc) is not ValueError:log.record(exc,'Background job failed')
        job.final=state
        try:self.ended.emit(job)
        except RuntimeError:pass # The application closed.
    def settle(self,job):
        job.state=job.final
        if job.state=='finished':job.percent=100
        done=self.after.pop(job.id,None)
        if done:
            try:done(job)
            except Exception as exc:job.state='failed';job.error=log.explain(exc);log.record(exc,'Background job result failed')
        for item in [w for w in self.waiting if w[0] is job]:self.waiting.remove(item);item[1](job.text())
        self.changed.emit(job)
    def wait(self,job,seconds,reply):
        """Answer when the job ends, or with its present state after the given time."""
        if job.over or seconds<=0:return reply(job.text())
        item=(job,reply);self.waiting.append(item)
        def late():
            if item in self.waiting:self.waiting.remove(item);reply(job.text())
        QTimer.singleShot(int(seconds*1000),self,late)
    def find(self,key):
        if key not in self.items:raise ValueError('Unknown job. Finished jobs are kept for a while only.')
        return self.items[key]
    def stop(self,job):
        job.cancel.set()
        if job.report:job.report.paused.clear()
    def drain(self,seconds=8):
        """Before the application ends: cancel what still runs and let it finish cleanly, so no half file or thread stays."""
        from PySide6.QtCore import QCoreApplication
        for j in self.active():self.stop(j)
        stop=time.monotonic()+seconds
        while self.active() and time.monotonic()<stop:QCoreApplication.processEvents();time.sleep(.01)
        return not self.active()
    def active(self,kind=None):return [j for j in self.items.values() if not j.over and kind in (None,j.kind)]
_jobs=None
def jobs():
    global _jobs
    if _jobs is None:_jobs=Jobs()
    return _jobs
