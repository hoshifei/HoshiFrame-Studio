"""Rendering in a process of its own. If a graphics driver, a decoder or a shader ends it, the editor and the open project stay.
Started by engine/worker.py only. One JSON request per line on standard input, answers per line on standard output."""
import json,os,queue,sys,threading,time

def main():
    out=os.fdopen(os.dup(1),'w',encoding='utf8',buffering=1);os.dup2(2,1)   # Libraries that print cannot break the protocol.
    from engine import worker
    gate=threading.Lock();jobs=queue.Queue();running={}
    # A waiting read blocks every library that touches the same handle on Windows, so requests get a private one.
    asked=os.fdopen(os.dup(0),encoding='utf8');null=os.open(os.devnull,os.O_RDONLY);os.dup2(null,0)
    def say(**k):
        with gate:
            try:out.write(json.dumps(k,default=str)+'\n')
            except (OSError,ValueError):os._exit(3)   # The editor is gone.
    def listen():
        for line in asked:
            try:m=json.loads(line)
            except ValueError:continue
            if m['do']=='epoch':worker._seen['epoch']=m['epoch'];continue
            if m['do'] in worker.QUIET:jobs.put(m);continue
            if m['do'] in ('cancel','pause','go') and m['id'] in running:
                job=running[m['id']]
                if m['do']=='cancel':job['cancel'].set();job['paused'].clear()
                else:(job['paused'].set if m['do']=='pause' else job['paused'].clear)()
            elif m['do'] not in ('cancel','pause','go'):
                running[m['id']]=dict(cancel=threading.Event(),paused=threading.Event());jobs.put(m)
        os._exit(0)
    threading.Thread(target=listen,daemon=True).start()
    from engine import log
    log.setup('render worker');log.quiet()
    from PySide6.QtWidgets import QApplication
    app=QApplication(sys.argv[:1])
    from engine import gpu,shaders
    shaders.INSIDE=True
    from engine.resources import limits,full_speed
    full_speed()
    limits.read(json.dumps(json.loads(sys.argv[1]))) if len(sys.argv)>1 else None
    gpu.prepare(3);say(ready=os.getpid(),gpu=gpu.state['ready'])
    while True:
        try:m=jobs.get(timeout=.5)
        except queue.Empty:app.processEvents();continue
        if m['do'] in worker.QUIET:
            worker.TASKS[m['do']](m,None,lambda **k:say(id=m['id'],**k));continue
        job=running[m['id']]
        try:
            if 'limits' in m:limits.read(m['limits'])
            result=worker.TASKS[m['do']](m,job,lambda **k:say(id=m['id'],**k));say(id=m['id'],result=result,gpu=gpu.state['name'] or 'CPU')
        except BaseException as exc:
            if type(exc) is not ValueError:log.record(exc,'Render worker task failed')
            say(id=m['id'],error=log.explain(exc),kind=type(exc).__name__)
        running.pop(m['id'],None)
if __name__=='__main__':main()
