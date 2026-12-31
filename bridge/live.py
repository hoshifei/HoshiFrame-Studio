"""The connection between agents and the running application. Requests arrive on worker threads and run on the interface thread."""
import json,queue,secrets,threading,time
from collections import OrderedDict
from multiprocessing.connection import Client,Listener
from PySide6.QtCore import QObject,Qt,QTimer,Signal,Slot
from PySide6.QtWidgets import QMessageBox
from engine.log import LOG
from .access import Access,level_of,LEVELS
from .context import Cache
from .creative import changes
from .session import STUDIO,identity,presence,publish,revoke

PIPE=r'\\.\pipe\HoshiFrame-'
class Call:
    """One request. It is answered exactly once, now or later."""
    def __init__(self,live,req,q,key,client,who):self.live,self.req,self.qs,self.key,self.client,self.who=live,req,[q],key,client,who;self.done=False;self.fresh=live.seen.get(client)==live.revision
    @property
    def e(self):return self.live.editor
    @property
    def valid(self):return self.live.mode!='Off' and self.key==self.live.token
    def get(self,name,default=None):
        v=self.req.get(name);return default if v is None else v
    def answer(self,out):
        if self.done:return
        self.done=True;rid=self.req.get('rid')
        if self.req.get('keep'):
            if 'error' in out:self.live.keys.pop(self.req['keep'],None) # Nothing happened, so a corrected request may use the key again.
            else:self.live.kept[self.req['keep']]=out
        if rid and not (isinstance(rid,tuple) and 'error' in out):self.live.replies[(self.client,rid)]=out
        while len(self.live.replies)>64:self.live.replies.popitem(last=False)
        self.live.open.pop((self.client,rid),None)
        for q in self.qs:q.put(out)
    def ok(self,data):self.answer({'data':data} if self.valid else {'error':'Access revoked'})
    def fail(self,exc):
        if not isinstance(exc,ValueError):LOG.warning('MCP request failed: %r',exc)
        out={'error':str(exc)[:600]}
        if getattr(exc,'detail',None):out['detail']=exc.detail
        self.answer(out)
    def writes(self):
        if self.live.mode!='Edit':raise ValueError('Read-only session. This needs Edit permission. The user can allow it in Assistant Settings. The connection stays open, so just try again then.')
        if self.live.held:raise ValueError('The user paused agent work. Reading still works. Wait, then check get_application_status.')
    def later(self,fn):
        """Wrap a callback, so a problem in it still answers the request."""
        def run(*args):
            try:
                if not self.valid:raise ValueError('Access revoked')
                fn(*args)
            except Exception as exc:self.fail(exc)
        return run
    def commit(self,p):
        """Commit as this agent. It stays up to date only when it was before."""
        fresh=self.live.seen.get(self.client)==self.live.revision;self.live.who=self.who;self.e.commit(p,'MCP')
        if fresh:self.saw()
    def saw(self):self.live.seen[self.client]=self.live.revision

class Live(QObject):
    """Off, Read or Edit. Changing between Read and Edit keeps the connection. Off ends it for every agent."""
    request=Signal(object);changed_state=Signal()
    def __init__(self,home,settings):
        super().__init__(home if isinstance(home,QObject) else None)
        self.home=home;self.editor=None;self.mode='Off';self.access=Access(settings)
        self.made=set();self.held=False;self.log=[];self.clients={};self.names={};self.who='Agent';self.pending=False;self.review=False;self.ask=None
        self.history=[];self.revision=0;self.seen={};self.keys=OrderedDict();self.kept=OrderedDict();self.replies=OrderedDict();self.open={};self.cache=Cache();self.ids=[];self.project='';self.token=''
        self.timer=QTimer(self);self.timer.timeout.connect(self.cache.expire);self.timer.start(30000);self.request.connect(self.handle)
    # Projects ----------------------------------------------------------------
    def attach(self,editor):
        """The window of a project opened. Connected agents continue there only when an agent or an 'all projects' choice brought them."""
        self.editor=editor;self.project=identity(editor.path);self.history=[];self.cache.clear();self.remembered(editor)
        if self.mode!='Off':self.revision+=1;self.announce()
        level=self.access.level(self.project)
        if level and (self.mode=='Off' or (self.mode=='Edit' and (level=='Read Only' or level=='Edit with Review' and not self.review))):
            try:self.grant(level)
            except Exception as exc:LOG.warning('Agent access could not start: %r',exc)
        self.tell()
    # Retries after a restart. The answers are kept with a fingerprint of the exact saved file, so an answer is
    # only given again when the opened project really contains that edit.
    def notebook(self):
        from projects import cache_folder
        from pathlib import Path
        return Path(cache_folder())/'requests'/(self.project+'.json')
    def written(self,path):
        """The project was saved or a recovery copy was written."""
        rows=[[slot[0],slot[2],self.keys[slot].hex(),out] for slot,out in self.kept.items() if slot[1]==self.project and slot in self.keys]
        if not rows:return
        import hashlib
        from pathlib import Path
        from engine.project import atomic
        try:
            book=self.notebook();mark=hashlib.sha256(Path(path).read_bytes()).hexdigest()
            try:old=json.loads(book.read_text('utf8'))
            except (OSError,ValueError):old={}
            old.pop(mark,None);old[mark]=rows;book.parent.mkdir(parents=True,exist_ok=True);atomic(book,json.dumps(dict(list(old.items())[-3:])).encode())
        except OSError as exc:LOG.warning('Request log: %r',exc)
    def remembered(self,editor):
        for slot in [k for k in self.kept if k[1]==self.project]:del self.kept[slot];self.keys.pop(slot,None)
        import hashlib
        from pathlib import Path
        try:
            source=getattr(self.home,'opened',None) or editor.path;book=json.loads(self.notebook().read_text('utf8'))
            for agent,name,digest,out in book.get(hashlib.sha256(Path(source).read_bytes()).hexdigest(),[]):self.keys[(agent,self.project,name)]=bytes.fromhex(digest);self.kept[(agent,self.project,name)]=out
        except (OSError,ValueError,AttributeError):pass
    def detach(self,editor):
        if self.editor is not editor:return
        if self.mode!='Off' and self.access.data['everywhere']:self.editor=None;self.history=[];self.revision+=1;self.cache.clear()
        else:self.enable('Off');self.editor=None
        self.tell()
    def moved(self):
        """Save As or a rename changed the project's address. Agents keep their connection."""
        old,self.project=self.project,identity(self.editor.path);self.access.moved(old,self.project)
        if self.mode!='Off':self.announce()
        self.tell()
    presence=staticmethod(presence)
    def tell(self):
        """State for a client that cannot connect. Contains no name and no key."""
        from engine.version import VERSION
        presence(version=VERSION,access=self.level,project=self.project if self.editor else '')
    def announce(self):
        for k in (self.project,*([STUDIO] if self.access.data['everywhere'] else [])):
            if k and k not in self.ids:publish(k,self.token);self.ids.append(k)
    def changed(self,old,new,source):
        self.revision+=1
        before={c['id']:c for c in old['clips']};after={c['id']:c for c in new['clips']};changed=[k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)]
        panel=getattr(self.editor,'agents_panel',None)
        if panel:panel.record(old,new,source,self.who)
        self.history=(self.history+[dict(revision=self.revision,source=source,ids=changed[:10],total=len(changed),assets=changes(old,new))])[-64:]
    def active(self):
        self.clients={k:v for k,v in self.clients.items() if time.monotonic()-v<12};return list(self.clients)
    def current(self,client,req):
        """Reject edits based on a timeline the client has not looked at since it changed."""
        given=req.get('revision');known=self.seen.get(client) if given is None else given
        if known!=self.revision:
            error=ValueError(f'Stale revision. The timeline is now at revision {self.revision}. Call project_context, review the change, then retry.')
            error.detail=dict(code='stale_revision',expected=known,current=self.revision,project=self.project,recover='project_context')
            raise error
    # Permission ----------------------------------------------------------------
    @property
    def level(self):return level_of(self.mode,self.review)
    @property
    def full(self):return self.mode=='Edit' and not self.review
    def grant(self,level):
        """Off or one of LEVELS. Connected agents notice at their next request and do not have to reconnect."""
        self.held=False
        if level!='Off':self.review=LEVELS[level][1]
        self.enable('Off' if level=='Off' else LEVELS[level][0]);self.changed_state.emit();self.tell()
    def resume(self):
        """At the start of the application: continue a choice for all projects that the user asked to remember."""
        level=self.access.data['everywhere']
        if level and self.mode=='Off':
            try:self.grant(level)
            except Exception as exc:LOG.warning('Agent access could not start: %r',exc)
    def pause(self,on):self.held=bool(on);self.changed_state.emit()
    def renew(self):
        """New session key. Agents fetch it by themselves."""
        mode=self.mode;self.enable('Off');self.enable(mode)
    def enable(self,mode):
        if self.mode==mode:return
        if mode!='Off' and self.mode!='Off':
            self.mode=mode
            if self.ask:self.ask.reject()
            return
        if self.mode!='Off':
            old=self.token;self.mode='Off';ids,self.ids=self.ids,[]
            for k in ids:revoke(k,old)
            self.clients.clear();self.seen.clear();self.cache.clear();self.replies.clear();self.open.clear()
            if self.ask:self.ask.reject()
            def wake():
                try:Client(PIPE+old[:16],family='AF_PIPE',authkey=bytes.fromhex(old)).close()
                except Exception:pass
            threading.Thread(target=wake,daemon=True).start()
        if mode=='Off':self.made.clear();self.tell();return
        self.token=secrets.token_hex(32);listener=Listener(PIPE+self.token[:16],family='AF_PIPE',authkey=bytes.fromhex(self.token))
        try:self.announce()
        except Exception:listener.close();raise
        self.mode=mode;threading.Thread(target=self.listen,args=(listener,self.token),daemon=True).start();self.tell()
    def listen(self,listener,key):
        slots=threading.BoundedSemaphore(8)
        def serve(conn):
            try:
                with conn:
                    if not conn.poll(4):return
                    req=json.loads(conn.recv_bytes(2_000_000));q=queue.Queue();self.request.emit((key,req,q,time.monotonic()));conn.send_bytes(json.dumps(q.get(timeout=30)).encode())
            except Exception:pass
            finally:slots.release()
        with listener:
            while self.mode!='Off' and key==self.token:
                try:conn=listener.accept()
                except Exception:
                    if self.mode=='Off' or self.token!=key:return
                    time.sleep(.02);continue
                # A request that waits for the user or for a render does not hold up the others.
                slots.acquire();threading.Thread(target=serve,args=(conn,),daemon=True).start()
    def confirm(self,call,title,text,then,detail='',force=False,more=''):
        """Ask the user unless Full Editing Access covers it. The editor stays usable while the question is open."""
        run=call.later(then)
        if not (self.review or force):return run()
        if self.pending:raise ValueError('Another request is waiting for the user. Try again shortly.')
        box=self.ask=QMessageBox(self.editor or self.home);box.setWindowTitle(title);box.setTextFormat(Qt.PlainText);box.setText(text);box.setStandardButtons(QMessageBox.Yes|QMessageBox.No);box.setDefaultButton(QMessageBox.No)
        if more:box.setInformativeText(more)
        if detail:box.setDetailedText(detail)
        self.wait_for(call,box,run)
    def wait_for(self,call,box,run):
        self.pending=True;self.ask=box;late=[];QTimer.singleShot(20000,box,lambda:(late.append(1),box.reject()))
        def ended(r):
            self.pending=False;self.ask=None
            if r==QMessageBox.Yes and call.valid and self.mode=='Edit':run()
            else:call.fail(ValueError(('Nobody answered the question in HoshiFrame Studio within 20 seconds. Ask the user, then send the request again.' if late else 'Not approved by the user') if call.valid else 'Access revoked'))
        box.finished.connect(ended);box.open()
    # Requests ------------------------------------------------------------------
    @Slot(object)
    def handle(self,item):
        key,req,q,sent=item;call=None
        try:
            if time.monotonic()-sent>7:raise ValueError('Expired request')
            if self.mode=='Off' or key!=self.token:raise ValueError('Access revoked')
            from .desk import TOOLS
            action=req['tool'];client=str(req.get('client','unknown'))[:64]
            if action=='disconnect':self.clients.pop(client,None);q.put({'data':True});return
            self.clients[client]=time.monotonic()
            if client not in self.names or req.get('agent'):
                from engine.activity import clean
                if len(self.names)>200:self.names.clear()
                self.names[client]=clean(req.get('agent')) or 'Agent'
            if action=='ping':q.put({'data':True});return
            if action in ('batch','scene_3d','graphics_2d','shaders','assets') and req.get('idempotency_key') is not None:
                import hashlib
                name=req['idempotency_key']
                if not isinstance(name,str) or not 1<=len(name)<=120:raise ValueError('Invalid idempotency key')
                slot=(self.names[client],self.project,name)
                digest=hashlib.sha256(json.dumps(req.get('operations') if action=='batch' else {k:v for k,v in req.items() if k not in ('client','agent','rid','revision')},sort_keys=True).encode()).digest()
                if slot in self.keys and self.keys[slot]!=digest:raise ValueError('Idempotency key used for different operations')
                if slot in self.kept:self.keys.setdefault(slot,digest);q.put(self.kept[slot]);return
                self.keys[slot]=digest;req['keep']=slot
                for box in (self.keys,self.kept):
                    while len(box)>128:box.popitem(last=False)
                req['rid']=('batch',self.project,name,digest)
            # A repeated request after a lost connection gets the first answer. It never runs twice.
            again=self.replies.get((client,req.get('rid'))) if req.get('rid') else None
            if again:q.put(again);return
            if req.get('rid') and (client,req['rid']) in self.open:self.open[(client,req['rid'])].qs.append(q);return
            if action not in TOOLS:raise ValueError('This HoshiFrame Studio window does not know this tool. It was started before an update. Ask the user to save and restart HoshiFrame Studio.')
            need,anywhere,fn=TOOLS[action];call=Call(self,req,q,key,client,self.names[client]);self.who=call.who
            if req.get('rid'):self.open[(client,req['rid'])]=call
            self.log=(self.log+[time.strftime('%H:%M:%S')+'  '+action])[-100:]
            if not self.editor and not anywhere:raise ValueError('No project is open. Use list_projects, open_project or create_project.')
            if need=='edit':call.writes()
            if self.editor:self.editor.statusBar().showMessage('MCP   •   '+action,3000)
            offset=req.get('offset',0)
            if type(offset)!=int or offset<0:raise ValueError('Invalid offset')
            out=fn(call)
            if out is not LATER:call.ok(out)
        except Exception as exc:
            if call:call.fail(exc)
            else:
                if not isinstance(exc,ValueError):LOG.warning('MCP request failed: %r',exc)
                q.put({'error':str(exc)[:600]})
LATER=object()
