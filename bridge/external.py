"""Connections from HoshiFrame to other MCP servers. No Qt here.

Nothing is installed, and no command starts before a person approves that exact command.
Each tool asks before running unless a person changes it. Agents see nothing by default."""
import asyncio,hashlib,json,os,re,sys,threading,time
from collections import deque
from concurrent.futures import Future
from pathlib import Path
from urllib.parse import urlsplit
from engine.project import atomic,uid

TRANSPORTS={'stdio':'Local program','http':'Remote (Streamable HTTP)','sse':'Remote (older SSE)'}
POLICIES=('ask','allow','block')
FIELDS={'id','name','transport','command','args','cwd','url','secrets','enabled','share','tools','trusted'}
LIMIT=2_000_000

def blank(**changes):return dict(dict(id=uid(),name='',transport='stdio',command='',args=[],cwd='',url='',secrets=[],enabled=True,share=False,tools={},trusted=''),**changes)
def check(s):
    if not isinstance(s,dict) or set(s)!=FIELDS:raise ValueError('Invalid server entry')
    if not re.fullmatch('[0-9a-f]{32}',s['id']):raise ValueError('Invalid server ID')
    if not isinstance(s['name'],str) or not 1<=len(s['name'].strip())<=60:raise ValueError('Give the server a name of up to 60 characters')
    if s['transport'] not in TRANSPORTS:raise ValueError('Unknown transport')
    if not isinstance(s['args'],list) or len(s['args'])>60 or any(not isinstance(a,str) or len(a)>2000 or '\0' in a for a in s['args']):raise ValueError('Invalid arguments')
    if not isinstance(s['secrets'],list) or len(s['secrets'])>30 or any(not re.fullmatch(r'[A-Za-z][\w-]{0,80}',n) for n in s['secrets']):raise ValueError('Secret names use letters, numbers, - and _')
    if any(type(s[k])!=bool for k in ('enabled','share')) or not isinstance(s['tools'],dict) or any(v not in POLICIES for v in s['tools'].values()):raise ValueError('Invalid permissions')
    if s['transport']=='stdio':
        if not isinstance(s['command'],str) or not s['command'].strip() or re.search(r'[\0\r\n]',s['command']):raise ValueError('Enter the program to run')
        if s['cwd'] and not Path(s['cwd']).is_dir():raise ValueError('The working folder does not exist')
    else:
        u=urlsplit(s['url'] if isinstance(s['url'],str) else '')
        if u.username or u.password:raise ValueError('Put credentials in the secret headers, not in the address')
        if not u.hostname or u.scheme not in ('http','https'):raise ValueError('Enter a full https:// address')
        if u.scheme=='http' and u.hostname not in ('localhost','127.0.0.1','::1'):raise ValueError('Remote servers need https. Plain http is only for this computer.')
    return s
def fingerprint(s):
    """Changes whenever what would run, or where data would go, changes."""
    return hashlib.sha256(json.dumps([s['transport'],s['command'],s['args'],s['cwd'],s['url'],sorted(s['secrets'])]).encode()).hexdigest()
def shown(s):
    import subprocess
    return subprocess.list2cmdline([s['command'],*s['args']]) if s['transport']=='stdio' else s['url']

class Secrets:
    """Values are encrypted for this Windows user. They never enter projects, logs or the server list."""
    def __init__(self,folder):self.folder=Path(folder)
    def path(self,key):return self.folder/(key+'.secret')
    def load(self,key):
        if not self.path(key).is_file():return {}
        import win32crypt
        return json.loads(win32crypt.CryptUnprotectData(self.path(key).read_bytes(),key.encode(),None,None,1)[1])
    def save(self,key,values):
        if not values:return self.path(key).unlink(missing_ok=True)
        if sys.platform!='win32':raise ValueError('Secure storage needs Windows')
        import win32crypt
        self.folder.mkdir(parents=True,exist_ok=True);atomic(self.path(key),win32crypt.CryptProtectData(json.dumps(values).encode(),'HoshiFrame MCP',key.encode(),None,None,1))

def explain(exc):
    """The innermost useful message, without long traces."""
    while getattr(exc,'exceptions',None):exc=exc.exceptions[0]
    if isinstance(exc,(asyncio.TimeoutError,TimeoutError)):return 'The server did not answer in time.'
    if isinstance(exc,FileNotFoundError):return 'The program was not found. Check the command, or install it yourself first.'
    if isinstance(exc,PermissionError):return 'Windows refused to start this program.'
    code=getattr(getattr(exc,'response',None),'status_code',None)
    if code in (401,403):return f'The server refused access ({code}). Check the secret headers.'
    if code:return f'The server answered with HTTP {code}.'
    text=str(exc).strip().split('\n')[0][:200];return text or type(exc).__name__

class Link:
    """One open connection, owned by a task on the manager's loop."""
    def __init__(self):self.state='Connecting';self.error='';self.tools=[];self.session=None;self.stop=asyncio.Event();self.ready=asyncio.Event();self.task=None;self.info='';self.calls=0

class Manager:
    def __init__(self,folder):
        self.folder=Path(folder);self.file=self.folder/'mcp_servers.json';self.secrets=Secrets(self.folder/'mcp_secrets');self.links={};self.log=deque(maxlen=300);self.lock=threading.Lock();self.loop=None
        try:self.servers=[check(s) for s in json.loads(self.file.read_text(encoding='utf8'))] if self.file.is_file() else []
        except (ValueError,OSError) as exc:self.servers=[];self.note('','settings','Could not read the server list: '+explain(exc))
    # Settings ---------------------------------------------------------------
    def note(self,server,what,text):self.log.append((time.strftime('%H:%M:%S'),server,what,str(text)[:300]))
    def store(self):self.folder.mkdir(parents=True,exist_ok=True);atomic(self.file,json.dumps(self.servers,indent=1).encode())
    def get(self,key):
        s=next((s for s in self.servers if s['id']==key or s['name']==key),None)
        if not s:raise ValueError('Unknown server')
        return s
    def save(self,s,secrets=None):
        s=dict(s,name=s['name'].strip());known=self.secrets.load(s['id'])
        values={k:v for k,v in (known|(secrets or {})).items() if k in s['secrets'] and v};missing=[k for k in s['secrets'] if k not in values]
        if missing:raise ValueError('Enter a value for '+', '.join(missing))
        check(s)
        if any(o['name'].casefold()==s['name'].casefold() and o['id']!=s['id'] for o in self.servers):raise ValueError('Another server already has this name')
        old=next((o for o in self.servers if o['id']==s['id']),None)
        if old and (fingerprint(old)!=fingerprint(s) or secrets):self.disconnect(s['id'])
        if s['trusted']!=fingerprint(s):s['trusted']=''
        self.secrets.save(s['id'],values);self.servers=[s if o['id']==s['id'] else o for o in self.servers] if old else self.servers+[s];self.store();self.note(s['name'],'settings','Saved');return s
    def update(self,key,**changes):
        """Permission changes. These never touch what the server runs."""
        if set(changes)-{'enabled','share','tools'}:raise ValueError('Use save for connection settings')
        s=check(self.get(key)|changes);self.servers=[s if o['id']==s['id'] else o for o in self.servers];self.store()
        if not s['enabled']:self.disconnect(s['id'])
        return s
    def approve(self,key):s=self.get(key);s['trusted']=fingerprint(s);self.store();self.note(s['name'],'approval','Approved '+shown(s))
    def remove(self,key):s=self.get(key);self.disconnect(s['id']);self.secrets.save(s['id'],{});self.servers=[o for o in self.servers if o['id']!=s['id']];self.store();self.note(s['name'],'settings','Removed')
    # Connections --------------------------------------------------------------
    def run(self,coro):
        with self.lock:
            if not self.loop:
                self.loop=asyncio.new_event_loop();threading.Thread(target=self.loop.run_forever,name='mcp-client',daemon=True).start()
        return asyncio.run_coroutine_threadsafe(coro,self.loop)
    def state(self,key):
        l=self.links.get(self.get(key)['id']);return (l.state,l.error,l.info) if l else ('Off','','')
    def tools(self,key):l=self.links.get(self.get(key)['id']);return l.tools if l and l.state=='Connected' else []
    def connect(self,key):
        """Future with the number of tools. The connection stays open until disconnect."""
        s=self.get(key)
        if not s['enabled']:raise ValueError('This server is turned off')
        if s['trusted']!=fingerprint(s):raise ValueError('Approve this server before connecting')
        return self.run(self.open(s))
    async def open(self,s):
        l=self.links.get(s['id'])
        if l and l.state=='Connected':return len(l.tools)
        if not l or l.state!='Connecting':
            l=self.links[s['id']]=Link();l.task=asyncio.create_task(self.keep(s,l));self.note(s['name'],'connect','Connecting to '+(s['url'] or s['command']))
        await l.ready.wait()
        if l.error:raise ValueError(l.error)
        return len(l.tools)
    async def keep(self,s,l):
        import mcp
        from mcp.client.streamable_http import streamable_http_client,create_mcp_http_client
        from mcp.client.sse import sse_client
        values=self.secrets.load(s['id']);errors=None
        async def talk(streams):
            async with mcp.ClientSession(*streams,read_timeout_seconds=60) as session:
                async with asyncio.timeout(25):
                    hello=await session.initialize();tools=[];cursor=None
                    if hello.capabilities.tools:
                        for _ in range(20):
                            page=await session.list_tools(**({'cursor':cursor} if cursor else {}));tools+=page.tools;cursor=page.next_cursor
                            if not cursor or len(tools)>500:break
                if len({t.name for t in tools})!=len(tools):raise ValueError('External server advertises duplicate tool names.')
                if any(t.input_schema.get('type','object')!='object' for t in tools):raise ValueError('External tools must accept object arguments.')
                l.tools=[dict(name=t.name,about=(t.description or '')[:2000],schema=t.input_schema,reads=bool(t.annotations and t.annotations.read_only_hint)) for t in tools[:500]]
                l.info=f'{hello.server_info.name} {hello.server_info.version} / MCP {hello.protocol_version}'[:120];l.session=session;l.state='Connected';l.ready.set();self.note(s['name'],'connect',f'Connected to {l.info} with {len(l.tools)} tools');await l.stop.wait()
        try:
            if s['transport']=='stdio':
                self.folder.mkdir(parents=True,exist_ok=True);errors=open(self.folder/(s['id']+'.log'),'w',encoding='utf8',errors='replace')
                # The SDK passes a short safe list of Windows variables. Only the named secrets are added.
                async with mcp.stdio_client(mcp.StdioServerParameters(command=s['command'],args=s['args'],env=values or None,cwd=s['cwd'] or None),errlog=errors) as streams:await talk(streams)
            elif s['transport']=='http':
                async with create_mcp_http_client(headers=values) as http:
                    async with streamable_http_client(s['url'],http_client=http) as streams:await talk(streams)
            else:
                async with sse_client(s['url'],headers=values) as streams:await talk(streams)
        except asyncio.CancelledError:pass
        except BaseException as exc:
            if not l.stop.is_set():l.error=explain(exc);self.note(s['name'],'error',l.error)
        finally:
            if errors:errors.close()
            l.session=None;l.state='Failed' if l.error else 'Off';l.ready.set()
    def disconnect(self,key):
        l=self.links.get(key)
        if l and self.loop and l.state in ('Connected','Connecting'):
            self.loop.call_soon_threadsafe(l.stop.set)
            if l.state=='Connecting':self.loop.call_soon_threadsafe(lambda:l.task and l.task.cancel())
            self.note(self.get(key)['name'],'connect','Disconnected')
    def close(self):
        """End every connection and the programs that belong to them."""
        for l in list(self.links.values()):
            if self.loop and l.task:self.loop.call_soon_threadsafe(l.stop.set)
        async def finish():
            tasks=[l.task for l in self.links.values() if l.task and not l.task.done()]
            if tasks:
                _,late=await asyncio.wait(tasks,timeout=6)
                for t in late:t.cancel()
                if late:await asyncio.wait(late,timeout=3)
        if self.loop:
            try:self.run(finish()).result(10)
            except Exception:pass
            self.loop.call_soon_threadsafe(self.loop.stop);self.loop=None
    def errors(self,key):
        f=self.folder/(self.get(key)['id']+'.log')
        return f.read_text(encoding='utf8',errors='replace')[-6000:] if f.is_file() else ''
    # Tools --------------------------------------------------------------------
    def policy(self,key,tool):return self.get(key)['tools'].get(tool,'ask')
    def call(self,key,tool,arguments,who='You',ask=None,timeout=120):
        """Run one tool and return a future. ask(server, tool, arguments) must return True when the policy is ask."""
        s=self.get(key);l=self.links.get(s['id'])
        if not l or l.state!='Connected':raise ValueError('Connect to this server first')
        if not any(t['name']==tool for t in l.tools):raise ValueError('This server has no tool with that name')
        if not isinstance(arguments,dict) or len(json.dumps(arguments))>200000:raise ValueError('Arguments must be a JSON object under 200 KB')
        rule=self.policy(key,tool)
        if rule=='block':self.note(s['name'],tool,who+': blocked');raise ValueError('This tool is blocked in Assistant Settings')
        if rule=='ask' and not (ask and ask(s,tool,arguments)):self.note(s['name'],tool,who+': declined');raise ValueError('Not approved')
        return self.run(self.invoke(s,l,tool,arguments,who,timeout))
    async def invoke(self,s,l,tool,arguments,who,timeout):
        start=time.monotonic();l.calls+=1
        try:
            async with asyncio.timeout(timeout):r=await l.session.call_tool(tool,arguments,read_timeout_seconds=timeout)
        except BaseException as exc:self.note(s['name'],tool,f'{who}: {explain(exc)}');raise ValueError(explain(exc)) from None
        out=[];size=0
        for item in r.content:
            data=item.model_dump(mode='json',exclude_none=True);size+=len(json.dumps(data))
            if size>LIMIT:out.append(dict(type='text',text='The rest of this answer was larger than 2 MB and was dropped.'));break
            out.append(data)
        # Names of arguments help when reading the log. Values may be private and are left out.
        self.note(s['name'],tool,f"{who}: {'error' if r.is_error else 'done'} in {time.monotonic()-start:.1f} s ({', '.join(arguments) or 'no arguments'})")
        return dict(error=bool(r.is_error),content=out)
    # Agents ---------------------------------------------------------------------
    def shared(self):
        """What a connected agent may see: shared, connected servers without blocked tools."""
        return [dict(server=s['name'],tools=[dict(name=t['name'],about=t['about'][:300],schema=t['schema'],permission=self.policy(s['id'],t['name'])) for t in self.tools(s['id']) if self.policy(s['id'],t['name'])!='block'][:100]) for s in self.servers if s['share'] and s['enabled'] and self.state(s['id'])[0]=='Connected']
    def agent_call(self,name,tool,arguments,ask):
        s=next((s for s in self.servers if s['name']==name and s['share'] and s['enabled']),None)
        if not s:raise ValueError('This server is not shared with agents')
        return self.call(s['id'],tool,arguments,'Agent',ask,25)
