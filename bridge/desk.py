"""Requests that agents can make. Each one uses the same function as the matching button in the application.
Add the tool in agent.py and its request here together. LATER means the answer comes when work or a question ends."""
import json,time
from pathlib import Path
from PySide6.QtCore import QTimer
import services
from work import jobs
from engine import batch,checkpoints,format as shape
from engine.activity import describe
from engine.project import EXT,end,edit,tracks,save,read
from engine.resources import low_priority
from engine.timing import rate
from engine.version import VERSION
from .context import summary
from .creative import catalog,compact_clip,scene
from .live import LATER
from .problems import Problem
from timeline import HEAD,TALLEST
from .session import identity
TOOLS={}
def tool(name,need='read',anywhere=False):
    def add(fn):TOOLS[name]=(need,anywhere,fn);return fn
    return add
def seen(fn):
    def run(c):out=fn(c);c.saw();return out
    return run
# Paths -------------------------------------------------------------------------
def local_media(path,model=False,font=False,svg=False):
    import ctypes,os
    from engine.project import MEDIA
    p=Path(path)
    if not p.is_absolute() or str(p.drive).startswith('\\') or ':' in str(p)[2:] or p.is_reserved():
        raise ValueError('Network, device and relative paths are not supported.')
    if os.name=='nt' and ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3,5,6):
        raise ValueError('Network drives are not supported.')
    if any(x.startswith('.') or x.lower() in ('windows','programdata') for x in p.parts[1:]):
        raise ValueError('Private or system path.')
    from projects import cache_folder
    # Previews that HoshiFrame made for this agent are its own work, not private data.
    if 'appdata' in (x.lower() for x in p.parts) and Path(os.environ['TEMP']) not in p.parents and Path(cache_folder()).resolve()/'previews' not in p.resolve().parents:
        raise ValueError('Private application path.')
    if any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (*reversed(p.parents),p)):
        raise ValueError('Use the original local path.')
    if not p.exists():raise ValueError('Missing or inaccessible media.')
    if p.is_dir():
        if p==Path(p.anchor):raise ValueError('Choose a media folder.')
    elif not p.is_file() or p.suffix.lower() not in ({'.glb','.gltf','.obj'} if model else MEDIA) and not (font and p.suffix.lower() in ('.ttf','.otf')) and not (svg and p.suffix.lower()=='.svg'):raise ValueError('Unsupported media file.')
def open_folder(path):
    """An ordinary local folder, where Full Editing Access may put new files without a question. Existing files are never replaced there."""
    import ctypes,os
    p=Path(path)
    try:
        if not p.is_absolute() or str(p.drive).startswith('\\') or ':' in str(p)[2:] or p.is_reserved() or not p.is_dir() or p==Path(p.anchor):return False
        if os.name=='nt' and ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3):return False
        real=p.resolve()
    except (OSError,ValueError):return False
    parts=[x.lower() for x in real.parts[1:]]
    return real==p and not any(x.startswith('.') or x in ('windows','programdata','program files','program files (x86)','appdata','system volume information','$recycle.bin') for x in parts)
def reach(c,paths,reading,then,title,text,detail='',force=False):
    """Continue when the user's choice covers these paths. Unknown folders are asked once and then remembered for the session."""
    live=c.live
    if not reading and live.full and c.req['tool'] in ('create','duplicate','export') and all(open_folder(p) for p in paths):return then()
    if reading and live.full and (c.req['tool'] in ('import','scene_3d','graphics_2d') or c.get('action') in ('link','links','refresh_link','relink','find_missing','model')):
        for path in paths:local_media(path,c.get('action') in ('model','file') and Path(path).suffix.lower() in ('.glb','.gltf','.obj'),c.req['tool']=='import',c.req['tool']=='graphics_2d')
        return then()
    new=list(dict.fromkeys(str((Path(p) if Path(p).is_dir() else Path(p).parent)) for p in paths if not live.access.inside(p,c.e,reading)))
    if new and live.full:
        def yes():
            for f in new:live.access.allow(f,keep=False)
            then()
        return live.confirm(c,'Allow a folder',f"{c.who} wants to {'read media from' if reading else 'write files to'}:\n\n"+'\n'.join(new[:6]),yes,force=True,more='Allowed until HoshiFrame Studio closes. Add it in Assistant Settings to allow it always.')
    live.confirm(c,title,text,then,detail,force)
def permissions(live):
    """Plain facts about access, so an agent need not guess or ask for more than it needs."""
    full=live.full;edit=live.mode=='Edit' and not live.barred;everywhere=bool(live.access.data['everywhere'])
    out=dict(access=live.level,scope='all projects' if everywhere else 'this project, projects you create or copy from it, and others the user allowed',read=not live.barred and live.mode!='Off',edit=edit and not live.held,asks_before_each_change=edit and live.review,paused=live.held)
    if full:out['note']='Editing, importing, saving and exporting in this project need no further approval. Access for all projects is not needed.'
    elif live.barred:out['note']='Agents are not allowed in the open project. The user can allow it in Agent → Assistant Settings.'
    elif edit:out['note']='Each change waits for the user. Full Editing Access removes the questions.'
    elif live.editor:out['note']='Only reading is allowed. The user can choose Full Editing Access in Agent → Assistant Settings.'
    out['always_ask']=['write into a folder outside the project folders','open a project the user has not allowed','voice downloads','first start of an external server'];out['never']=['delete or overwrite files','unlock tracks','change access','start a microphone']
    return out
def state(c):
    live=c.live;e=None if c.live.barred else c.e;out=dict(version=VERSION,project=live.project if e else None,name=e.path.stem if e else None,revision=live.revision,permission=live.mode,access=live.level,paused=live.held)
    if e:out|=dict(frames=end(e.p),fps=e.p['fps'],rate=round(rate(e.p),3),resolution=[e.p['w'],e.p['h']],playhead=e.f,clips=len(e.p['clips']),dirty=e.dirty)
    out['jobs']=[dict(job=j.id,kind=j.kind,percent=j.percent) for j in jobs().active()]
    return out
@tool('status',anywhere=True)
@seen
def status(c):
    import build
    from engine.gpu import state as graphics
    live=c.live
    if c.e and not live.barred and not live.bound.get(c.client) and not c.req.get('aimed'):live.bound[c.client]=live.project
    want=live.bound.get(c.client) or c.req.get('aimed');more=dict(permissions=permissions(live))
    if want and want!=live.project or want and not c.e:more['working_in']=dict(project=want,open=False,note='Another project or none is open. Use select_project with the project you mean.')
    return state(c)|more|dict(graphics=dict(preference=graphics['prefer'],last_context=graphics['name'],reason=graphics['reason']),update_pending=build.changed(),handlers=len(TOOLS),connection='authenticated local pipe')
# Projects ------------------------------------------------------------------------
def known(c):
    import studio
    from projects import location
    root=Path(location(studio.SET));names=list(studio.recent());have={n.casefold() for n in names}
    if root.is_dir():names+=[str(f) for depth in ('*','*/*') for f in root.glob(depth+EXT) if str(f).casefold() not in have]
    return [n for n in names if Path(n).is_file()]
@tool('projects',anywhere=True)
def projects(c):
    from projects import card
    q=str(c.get('text','')).casefold();rows=[]
    for n in known(c):
        if q not in Path(n).stem.casefold():continue
        row=dict(project=identity(n),name=Path(n).stem,open=bool(c.e and c.e.path==Path(n)),allowed=bool(c.live.allowed(identity(n))))
        try:info=card(n);row|=dict(length=info['length'],resolution=[info['w'],info['h']],fps=info['fps'])
        except Exception:row['problem']='This file cannot be read.'
        if Path(n+'.recovery').exists():row['recovery']=True
        rows.append(row)
        if len(rows)==40:break
    return dict(projects=rows,presets=shape.PRESETS)
def switch(c,path,then,recover=None):
    """Move the window to another project. Unsaved work is never lost silently."""
    live=c.live;home=live.home;e=c.e;path=Path(path)
    if e and e.path==path:c.bind();return then()
    if Path(str(path)+'.recovery').exists() and recover is None:raise ValueError('This project has unsaved work from an earlier session. Pass recover=true to open it, or false for the last saved version.')
    read(Path(str(path)+'.recovery') if recover else path) # A damaged file must not close the open project.
    if e and e.dirty:
        choice=c.get('unsaved','')
        if choice=='save':
            if not e.save():raise ValueError('The open project could not be saved.')
        elif choice=='discard':checkpoints.create(e.path,e.p,'Unsaved before switch');e.clear_recovery();e.dirty=False
        else:raise ValueError(f'{e.path.stem} has unsaved changes. Pass unsaved="save" or unsaved="discard". Discard keeps a checkpoint.')
    if e:
        if not live.barred:live.session.setdefault(live.project,live.level) # The agent may come back to it.
        e.handover=True;e.close()
    home.open(path,recover=bool(recover));c.bind();then()
def dress(c):
    """Choices for a new environment."""
    panel=c.e.agents_panel
    if c.req.get('live_agents') is not None:panel.on.setChecked(bool(c.req['live_agents']))
    if c.get('live_agents'):c.e.panels.open(c.e.agents_dock)
    if c.get('record'):panel.keep.setChecked(True)
    if c.get('task'):panel.task(c.who,c.req['task'])
def outside(c):
    """Opening and creating also work while no allowed project is open. Then the user is asked, unless the target is allowed."""
    c.loose=not c.e or c.live.barred
    if not c.loose:c.writes()
    elif c.live.held:raise Problem('The user paused agent work.','paused','permission')
    if c.req.get('only'):raise Problem('This connection is registered for one project only, so it cannot create, copy or open others. The user can register HoshiFrame Studio once for all projects with: hoshiframe mcp setup','bound_to_one_project','permission')
@tool('create',anywhere=True)
def create(c):
    outside(c)
    import studio
    from projects import location
    w,h=services.size_of(c.get('preset'),c.get('width'),c.get('height'),(1920,1080));fps=c.get('fps',30);root=c.get('folder') or location(studio.SET);name=str(c.req['name'])
    if c.e and c.e.dirty and c.get('unsaved') not in ('save','discard'):raise ValueError(f'{c.e.path.stem} has unsaved changes. Pass unsaved="save" or unsaved="discard".')
    def go():
        level=c.live.best();before=c.live.project;path=services.make_project(root,name,w,h,fps);adopt(c,path,level,before)
        def ready():dress(c);c.ok(state(c)|dict(folder=str(path.parent)))
        switch(c,path,ready)
    Path(root).is_dir() or root==location(studio.SET) or (_ for _ in ()).throw(ValueError('That folder does not exist.'))
    text=f'{c.who} wants to create the project “{name}” with {w} × {h} at {fps} fps.'
    if c.loose and not c.live.access.data['everywhere']:c.live.confirm(c,'Create a project',text,go,force=True)
    else:reach(c,[root],False,go,'Create a project',text)
    return LATER
def adopt(c,path,level,source=''):
    """A project made by an agent needs no setup by hand: it has the access of the project it came from."""
    k=identity(path);c.live.made.add(k);c.live.session[k]=level;c.live.access.extend(source,k)
@tool('select',anywhere=True)
def select(c):
    """Work in this project from now on. The open one needs only reading. Another one is opened."""
    want=str(c.req['project'])
    if c.e and not c.live.barred and want in (c.live.project,c.e.path.stem,str(c.e.path)):
        if c.req.get('only') and c.req.get('registered')!=c.live.project:outside(c)
        c.bind();return state(c)|dict(permissions=permissions(c.live))
    return open_(c)
@tool('open',anywhere=True)
def open_(c):
    if c.req.get('only') and str(c.req['project'])==c.req.get('registered'):c.req['only']=None
    outside(c)
    want=str(c.req['project']);found=[n for n in known(c) if want in (identity(n),Path(n).stem,n)]
    if not found and Path(want).suffix==EXT and Path(want).is_file():found=[want]
    if not found:raise ValueError('No project with this name or ID. Use list_projects.')
    if len({identity(n) for n in found})>1:raise ValueError('Several projects have this name. Use the project ID from list_projects.')
    def go():
        if not c.live.allowed(identity(found[0])):c.live.session[identity(found[0])]=c.live.best()
        switch(c,found[0],lambda:c.ok(state(c)|dict(permissions=permissions(c.live))),c.req.get('recover'))
    listed=found[0]!=want
    # Full access to one project is not a permission for the user's other projects.
    mine=c.live.allowed(identity(found[0]))
    if mine and c.loose:c.later(go)() # No allowed project is open. The user has already allowed this one, and opening changes nothing.
    elif listed or not mine:c.live.confirm(c,'Open a project',f'{c.who} wants to open and work in “{Path(found[0]).stem}”.',go,force=not mine)
    else:reach(c,found,True,go,'Open a project',f'{c.who} wants to open “{Path(found[0]).stem}”.')
    return LATER
@tool('duplicate',anywhere=False)
def duplicate(c):
    """A working copy. The original file stays exactly as it was saved."""
    import studio
    from projects import location,valid_name
    e=c.e;outside(c);name=valid_name(str(c.get('name') or e.path.stem+' working copy').strip());root=Path(c.get('folder') or location(studio.SET));folder=root/name;dest=folder/(name+EXT)
    if not root.is_dir():raise Problem('That folder does not exist.','unknown_folder','invalid_reference')
    if folder.exists():raise Problem(f'“{name}” is already in that folder. Choose another name. Nothing was replaced.','name_taken','invalid_request')
    stay=c.get('open',True) is False
    def go():
        live=c.live;old=dict(project=live.project,name=e.path.stem,path=str(e.path),revision=live.revision,unsaved=e.dirty,unchanged=True);level=live.level;source=live.project
        folder.mkdir()
        try:
            if stay:save(dest,e.p)
            else:
                if e.dirty:checkpoints.create(e.path,e.p,'Before working copy')
                e.save(path=dest)
        except Exception:
            if folder.is_dir() and not any(folder.iterdir()):folder.rmdir()
            raise
        if stay:studio.remember(dest)
        adopt(c,dest,level,source)
        if not stay:c.bind()
        c.ok(dict(project=identity(dest),name=name,path=str(dest),folder=str(folder),revision=live.revision,selected=not stay,original=old,note='You now work in the copy. Undo history and media are kept. The original file was not changed.'+(' Its unsaved edits are in the copy and in a checkpoint of the original.' if old['unsaved'] else '') if not stay else 'The copy is saved and allowed. Call select_project with its project ID to work in it.'))
    reach(c,[str(root)],False,go,'Make a working copy',f'{c.who} wants to copy “{e.path.stem}” to “{name}”'+('.' if stay else ' and continue in the copy.'));return LATER
def settings_text(e):
    p=e.p;import_=e.autotimer.interval()//1000
    return dict(name=e.path.stem,width=p['w'],height=p['h'],aspect=shape.aspect(p['w'],p['h']),fps=round(rate(p),3),frames=end(p),seconds=round(end(p)/rate(p),3),folder=str(e.path.parent),autosave_seconds=import_,dirty=e.dirty,policies=shape.POLICIES,timing=shape.TIMINGS,presets=list(shape.PRESETS))
@tool('settings')
def settings(c):
    e=c.e;keys=[k for k in ('preset','width','height','fps','name','autosave_seconds') if c.req.get(k) is not None]
    if not keys:return settings_text(e)
    c.writes()
    w,h=services.size_of(c.get('preset'),c.get('width'),c.get('height'),(e.p['w'],e.p['h']));fps=c.get('fps');resize=(w,h)!=(e.p['w'],e.p['h']) or fps is not None
    if resize:c.live.current(c.client,c.req);shape.change(e.p,w,h,fps,c.get('policy','preserve'),c.get('timing','time'))
    seconds=c.get('autosave_seconds')
    if seconds is not None and (type(seconds)!=int or not 5<=seconds<=600):raise ValueError('Autosave is every 5 to 600 seconds.')
    p=e.p
    def go():
        notes=[]
        if resize:
            if e.p is not p:raise ValueError('The timeline changed. Read it again.')
            c.live.who=c.who;fresh=c.live.seen.get(c.client)==c.live.revision;notes=services.change_format(e,w,h,fps,c.get('policy','preserve'),c.get('timing','time'),'MCP')
            if fresh or c.req.get('revision') is not None:c.saw()
        if c.get('name'):services.rename_project(e,c.req['name'])
        if seconds is not None:
            import studio
            studio.SET.setValue('seconds',seconds);e.autotimer.start(seconds*1000)
        c.ok(settings_text(e)|dict(revision=c.live.revision,notes=notes,project=c.live.project))
    c.live.confirm(c,'Change project settings',f'{c.who} wants to change: '+', '.join(f'{k} {c.req[k]}' for k in keys),go);return LATER
@tool('save','edit')
def save_(c):
    e=c.e;name=c.get('save_as')
    if c.get('collect'):
        from projects import valid_name
        name=valid_name(str(name or e.path.stem+' collected'));folder=Path(c.get('folder') or e.path.parent)
        if not folder.is_dir():raise ValueError('That folder does not exist.')
        if (folder/name).exists():raise ValueError(f'“{name}” is already in that folder. Nothing was replaced.')
        def begin():reply_job(c,services.start_collect(e,name,str(folder),who=c.who))
        if c.live.full and open_folder(folder):begin()
        else:reach(c,[str(folder)],False,begin,'Collect a project',f'{c.who} wants to copy this project and its files to {folder/name}.')
        return LATER
    old=c.live.project
    def go():
        if name:
            from projects import valid_name
            folder=Path(c.get('folder') or e.path.parent);dest=folder/(valid_name(str(name).removesuffix(EXT))+EXT)
            if dest.exists():raise ValueError('A project with that name already exists. Projects are never overwritten.')
            if not folder.is_dir():raise ValueError('That folder does not exist.')
            e.save(path=dest)
        else:e.save()
        if name:adopt(c,e.path,c.live.level,old);c.bind()
        c.ok(state(c)|dict(saved=e.path.name)|(dict(original=old,note='You now work in the new file. The original file was not changed.') if name else {}))
    if name and c.get('folder'):reach(c,[c.req['folder']],False,go,'Save the project',f'{c.who} wants to save a copy as “{name}”.')
    else:c.live.confirm(c,'Save the project',f'{c.who} wants to save “{name or e.path.stem}”.',go)
    return LATER
@tool('checkpoints')
def checkpoint(c):
    e=c.e;action=c.get('action','list');show=lambda:[dict(id=v['id'],label=v['label'],bytes=v['bytes']) for v in checkpoints.items(e.path)][:30]
    if action=='list':return show()
    c.writes()
    if action=='create':return checkpoints.create(e.path,e.p,str(c.get('label','')))
    if action!='restore':raise ValueError('Use list, create or restore.')
    checkpoints.load(e.path,str(c.req['id']))
    def go():
        c.live.who=c.who;services.restore_checkpoint(e,str(c.req['id']),'MCP');c.saw();c.ok(state(c))
    c.live.confirm(c,'Restore a checkpoint',f'{c.who} wants to return to an earlier checkpoint. The present state is kept as a new checkpoint.',go);return LATER
# Media ---------------------------------------------------------------------------
def media_row(e,k,full=False):
    m=e.p['media'][k];out=dict(id=k,name=services.name_of(m),kind=m['kind'],frames=m['frames'],seconds=round(m['frames']/rate(e.p),3) if m['kind']!='image' else None,audio=m['audio'])
    for f in ('width','height','rate','variable','codec','bin','alpha','rotation','sounds'):
        if f in m:out[f]=m[f]
    if m.get('linked'):out['linked']={f:m['linked'][f] for f in ('version','fps','missing','markers')}
    if full:
        there=Path(m['path']).is_file();out|=dict(path=m['path'],missing=not there,bytes=Path(m['path']).stat().st_size if there else None,proxy=m['path'] in e.proxies,used_by=[c['id'] for c in e.p['clips'] if c['media']==k][:50])
    return out
@tool('media')
def media(c):
    o=c.get('offset',0);return [dict(m,id=k,path=Path(m['path']).name) for k,m in list(c.e.p['media'].items())[o:o+50]]
def own(c):
    """The result of a job an agent started is its own change. It does not make the agent's view of the timeline old."""
    def done(job):
        if job.state=='finished' and c.live.seen.get(c.client)==c.live.revision-1:c.saw()
    return done
def refusal(b):
    """A file that did not come in, or came in without its sound, with the ways on."""
    from engine import diagnose
    out=dict(name=b[0],reason=b[1]);path=getattr(b,'path',None)
    if path and Path(path).is_file():
        d=diagnose.facts(path);out|=dict(path=path,imported=getattr(b,'kept',False),code=d.get('code'),usable=d['usable'],ways={w:diagnose.WAYS[w] for w in d['ways']})
    return out
@tool('import','edit')
def import_(c):
    e=c.e;given=c.req['paths']
    if not isinstance(given,list) or not 1<=len(given)<=200 or not all(isinstance(p,str) for p in given):raise ValueError('Give 1–200 full file or folder paths.')
    audio=bool(c.get('audio_only'));bin_=str(c.get('bin',''));place=c.get('place');fps=rate(e.p)
    def go():
        # Full access accepts individual local files and one level of a media folder.
        paths=[]
        for name in given:
            local_media(name,font=True)
            f=Path(name)
            if f.is_dir():
                from engine.project import MEDIA
                for item in f.iterdir():
                    if item.suffix.lower() in MEDIA:paths.append(str(item))
                    if len(paths)>500:raise ValueError('Choose a smaller folder or use manage_media link for sequences.')
            else:paths.append(name)
        paths=list(dict.fromkeys(paths))
        for path in paths:local_media(path,font=True)
        letters=[n for n in paths if Path(n).suffix.lower() in ('.ttf','.otf')];paths=[n for n in paths if n not in letters]
        if not paths and not letters:raise ValueError('No supported media files were found there.')
        def done(r):
            c.writes()
            if c.e is not e or rate(e.p)!=fps:raise ValueError('Project changed during import.')
            good,bad=r;silent=[m for m in good if audio and not m['audio']];good=[m for m in good if m not in silent];bad=bad+[(Path(m['path']).name,'This file has no sound.') for m in silent]
            was=c.live.seen.get(c.client)==c.live.revision;c.live.who=c.who;ids=e.imported(good,[],None,fps,audio,bin_,'MCP');rows=[media_row(e,k) for k in ids];clips=[];why=None
            if ids and place:
                spot=place if isinstance(place,dict) else {};old={v['id'] for v in e.p['clips']};why=e.place(ids,spot.get('track'),spot.get('at',end(e.p)),'MCP',part=spot.get('part'));clips=[dict(id=v['id'],track=v['track'],at=v['at'],length=v['length']) for v in e.p['clips'] if v['id'] not in old]
            if was:c.saw()
            if known:
                from fields import Font
                Font.refresh()
            c.ok((dict(fonts=known) if known else {})|dict(imported=rows[:60],count=len(rows),clips=clips[:60],failed=[refusal(b) for b in bad][:30],**({'not_placed':why,'note':'The media is in the library, but nothing was put on the timeline.'} if why else {}),revision=c.live.revision))
        root=e.path.parent;made=[];known=[]
        def undo(exc):
            for f in made:f.unlink(missing_ok=True)
            c.fail(exc)
        def gather():
            good,bad=e.gather(paths,fps,audio)
            from engine import fonts
            for n in letters:
                try:known.append(fonts.add(n))
                except (ValueError,OSError) as exc:bad.append((Path(n).name,str(exc)))
            if c.get('copy'):
                good,new=services.consolidate(good,root);made.extend(new)
            return good,bad
        def take(r):
            try:
                if not c.valid:raise ValueError('Access revoked')
                done(r)
            except Exception as exc:
                if any(str(f)==m['path'] for f in made for m in e.p['media'].values()):made.clear()
                undo(exc)
        e.background(gather,take,failed=undo)
    reach(c,given,True,go,'Import media',f'{c.who} wants to import {len(given)} item(s) into the library.','\n'.join(given[:200]));return LATER
@tool('manage_media')
def manage(c):
    e=c.e;action=c.req['action'];ids=c.get('ids',[]);keys=[k for k in ids if k in e.p['media']]
    if action=='inspect':
        if len(keys)!=len(ids) or not keys:raise ValueError('Unknown media ID. Use list_media.')
        return [media_row(e,k,c.live.full) for k in keys[:20]]
    if action=='diagnose':
        given=c.get('value',[]);given=[given] if isinstance(given,str) else given;paths=[e.p['media'][k]['path'] for k in keys]+[str(f) for f in given]
        if not 1<=len(paths)<=10:raise ValueError('Diagnose 1–10 media IDs, or file paths as value.')
        from engine import diagnose
        for f in given:local_media(f)
        def look():
            out=[]
            for f in paths:d=diagnose.facts(f);out.append(d|dict(ways={w:diagnose.WAYS[w] for w in d['ways']},report=diagnose.text(d)))
            return out
        def go():e.background(look,c.later(c.ok),failed=c.fail)
        reach(c,[str(f) for f in given],True,go,'Read media files',f'{c.who} wants to read details of {len(given)} file(s).') if given else go()
        return LATER
    if action=='convert':
        from engine import convert
        c.writes();path=e.p['media'][keys[0]]['path'] if keys else str(c.req['value']);kind=c.get('kind','lossless');local_media(path)
        if kind not in convert.KINDS:raise ValueError('kind is '+' or '.join(convert.KINDS)+'.')
        exe=convert.program(e.settings.value('ffmpeg021') or None) or convert.program()
        if not exe:raise Problem('No ffmpeg.exe was found on this computer. HoshiFrame Studio does not include or download one. The user can convert the file with another program, or choose an ffmpeg.exe in the window that appears after a refused import.','no_converter','unsupported')
        def go():
            job=services.start_convert(e,path,kind,exe,c.who,own(c));jobs().wait(job,min(25,float(c.get('wait',0))),c.later(c.ok))
        # It starts a program of the user, so a person agrees each time, also with Full Editing Access.
        c.live.confirm(c,'Convert a copy',f'{c.who} wants to convert a copy of “{Path(path).name}” with your FFmpeg. The original stays as it is.',go,force=True,more=convert.KINDS[kind][0]+': '+convert.KINDS[kind][2]+'\n'+exe);return LATER
    if action=='duplicates':
        p=e.p;e.background(lambda:services.duplicates(p),c.later(lambda g:c.ok([[media_row(e,k) for k in v] for v in g[:20] if all(k in e.p['media'] for k in v)])),failed=c.fail);return LATER
    if action=='link_state':
        from engine import linked
        rows=[(k,m) for k,m in e.p['media'].items() if m.get('linked') and (not ids or k in ids)];e.background(lambda:[dict(id=k,name=services.name_of(m),state=linked.state(m),version=m['linked']['version'],versions=[n for n,_ in linked.versions(m)]) for k,m in rows],c.later(c.ok),failed=c.fail);return LATER
    c.writes()
    if action=='model':
        from engine.geometry import load
        path=c.req['value']
        if not isinstance(path,str):raise ValueError('Give one model path.')
        local_media(path,True)
        c.live.current(c.client,c.req)
        def loaded(mesh):
            c.writes()
            if c.e is not e:raise ValueError('Project changed during import.')
            c.live.current(c.client,c.req)
            p,info=batch.run(e.p,[dict(action='layer',mode='add',kind='Model',at=e.f,length=e.p['fps']*5,properties=dict(mesh=mesh))])
            apply(c,p,info,'Insert model')
        e.background(lambda:load(path),c.later(loaded),failed=c.fail)
        return LATER
    if action=='links':
        paths=c.req['value']
        if not isinstance(paths,list) or not 1<=len(paths)<=16 or not all(isinstance(p,str) for p in paths):raise ValueError('Use 1–16 render paths.')
        def begin():
            from engine.linked import identity
            for path in paths:local_media(path)
            unique={identity(path):path for path in paths}
            c.ok(dict(jobs=[services.start_link(e,path,c.get('fps'),who=c.who,permit=lambda:c.valid and c.live.mode=='Edit' and not c.live.held and c.e is e).text() for path in unique.values()]))
        reach(c,paths,True,begin,'Link renders',f'{c.who} wants to link {len(paths)} renders.',detail='\\n'.join(paths))
        return LATER
    if action in ('link','refresh_link'):
        if action=='refresh_link' and (len(keys)!=1 or not e.p['media'][keys[0]].get('linked')):raise ValueError('Give the ID of one linked render.')
        path=str(c.req['value']) if action=='link' else e.p['media'][keys[0]]['linked']['path']
        def go():
            local_media(path)
            before=c.live.revision
            job=services.start_link(e,path,c.get('fps'),keys[0] if action=='refresh_link' else None,c.who,permit=lambda:c.valid and c.live.mode=='Edit' and not c.live.held and c.e is e)
            def report(data):
                if c.e is not e:raise ValueError('Project changed while linking.')
                if c.fresh and job.state=='finished' and not job.result.get('reused') and c.live.revision==before+1:c.saw()
                c.ok(data|dict(revision=c.live.revision))
            jobs().wait(job,min(25,float(c.get('wait',0)) or 20),c.later(report))
        reach(c,[path],True,go,'Linked render',f'{c.who} wants to copy the current render {Path(path).name} beside the project.');return LATER
    if action=='link_version':
        if len(keys)!=1:raise ValueError('Give the ID of one linked render.')
        def go():n=services.use_version(e,keys[0],int(c.req['value']),'MCP');c.ok(media_row(e,keys[0])|dict(shortened_clips=n))
        c.live.confirm(c,'Linked render',f'{c.who} wants to use version {c.req["value"]} of a linked render.',go);return LATER
    if action=='link_markers':
        clip=str(c.req['clip'])
        def go():c.live.who=c.who;c.ok(dict(markers=services.link_markers(e,clip,'MCP')))
        c.live.confirm(c,'Event markers',f'{c.who} wants to add the event markers of a linked render to the timeline.',go);return LATER
    if action=='merge_duplicates':
        def go():
            p=e.p
            def done(groups):
                if e.p is not p:raise ValueError('The project changed meanwhile. Try again.')
                n=services.merge_duplicates(e,groups,'MCP') if groups else 0;c.ok(dict(merged=n,note='Files on disk were not touched. Undo restores the entries.'))
            c.live.who=c.who;e.background(lambda:services.duplicates(p),c.later(done),failed=c.fail)
        c.live.confirm(c,'Merge duplicate media',f'{c.who} wants to use one library entry for files with the same content.',go);return LATER
    if action=='find_missing':
        folder=str(c.req['value'])
        def go():
            p=e.p
            def done(r):
                found,lost=r
                if e.p['media'] is not p['media']:raise ValueError('The media changed meanwhile. Try again.')
                if found:services.relink_found(e,found,'MCP')
                c.ok(dict(relinked=len(found),still_missing=[services.name_of(e.p['media'][k]) for k in lost[:30]]))
            c.live.who=c.who;e.background(lambda:services.find_missing(p,folder),c.later(done),failed=c.fail)
        reach(c,[folder],True,go,'Find missing media',f'{c.who} wants to look for missing media files in {folder}.');return LATER
    if action=='separate_audio':
        clip=str(c.req['clip'])
        def go():c.live.who=c.who;was=c.live.seen.get(c.client)==c.live.revision;k=services.separate(e,clip,'MCP');was and c.saw();c.ok(dict(audio_clip=k,video_clip=clip,revision=c.live.revision))
        c.live.confirm(c,'Separate audio',f'{c.who} wants to separate the sound of one clip.',go);return LATER
    if not keys or len(keys)!=len(ids):raise ValueError('Unknown media ID. Use list_media.')
    if action in ('rename','bin'):
        field='name' if action=='rename' else 'bin';p=edit(e.p,[{'action':'media','media':k,field:str(c.get('value',''))} for k in keys])
        def go():c.commit(p);c.ok([media_row(e,k) for k in keys[:20]])
        c.live.confirm(c,'Organize media',f'{c.who} wants to change {len(keys)} library entries.',go);return LATER
    if action=='remove':
        used=sum(v['media'] in keys for b in (e.p,*e.p.get('sequences',{}).values()) for v in b['clips']);p=edit(e.p,[dict(action='remove_media',media=k,clips=True) for k in keys])
        if used and not c.get('with_clips'):raise ValueError(f'{used} timeline clip(s) use this media. Pass with_clips=true to remove them too.')
        def go():c.commit(p);c.ok(dict(removed=len(keys),clips=used,revision=c.live.revision,note='The files on disk were not touched. Undo restores the entries.'))
        c.live.confirm(c,'Remove from project',f'{c.who} wants to remove {len(keys)} library entries and {used} clip(s). Files on disk stay.',go);return LATER
    if action=='relink':
        path=str(c.req['value'])
        def go():c.live.who=c.who;services.relink_media(e,keys[0],path,'MCP');c.ok(media_row(e,keys[0]))
        reach(c,[path],True,go,'Relink media',f'{c.who} wants to connect a library entry to {Path(path).name}.');return LATER
    if action in ('proxy','extract_audio'):
        def go():
            job=services.start_proxy(e,keys[0],c.get('width',1280),c.who) if action=='proxy' else services.start_extract(e,keys[0],c.who,own(c),track=c.get('track',1),under=c.get('clip'));jobs().wait(job,min(25,float(c.get('wait',0))),c.later(c.ok))
        c.live.confirm(c,'Create a media file',f'{c.who} wants to '+('build a preview proxy.' if action=='proxy' else 'write the sound of one file into the project folder.'),go);return LATER
    raise ValueError('Use inspect, diagnose, convert, link, link_state, refresh_link, link_version, link_markers, duplicates, merge_duplicates, rename, bin, relink, find_missing, proxy, separate_audio, extract_audio or remove.')
# Timeline --------------------------------------------------------------------------
@tool('timeline')
@seen
def timeline(c):
    o=c.get('offset',0);return [compact_clip(v) for v in c.e.p['clips'][o:o+50]]
@tool('context')
@seen
def context(c):return summary(c.e.p,c.live.revision,c.live.history,c.get('since',0))
@tool('scene')
@seen
def scene_(c):return scene(c.e.p,c.get('offset',0))
@tool('items')
def items(c):
    """Exact values of a few items. Only the asked fields, when given."""
    ids=c.req['ids'];fields=c.get('fields');every=batch.by_id(c.e.p);missing=[k for k in ids if k not in every]
    if not 1<=len(ids)<=40:raise ValueError('Ask for 1–40 IDs.')
    if missing:raise ValueError('Unknown ID: '+', '.join(map(str,missing[:5])))
    def row(k):
        kind,v=every[k];v=compact_clip(v)
        return dict(id=k,type=kind[:-1])|({f:v[f] for f in fields if f in v} if fields else v)
    return [row(k) for k in ids]
@tool('registry',anywhere=True)
def registry(c):return catalog(c.req['topic'])
@tool('find')
def find(c):
    q=c.req['text'].casefold();o=c.get('offset',0);m=[dict(index=i,**v) for i,v in enumerate(c.e.p.get('captions',[])) if q in v['text'].casefold()];return dict(total=len(m),cues=m[o:o+20])
def forbidden(c,ops):
    if not isinstance(ops,list) or not ops:raise ValueError('Expected 1–300 edits')
    for i,op in enumerate(ops):
        if isinstance(op,dict) and op.get('action') in ('remove_media','sequence') and not c.live.full:raise batch.BatchError(i,op,'This needs Full Editing Access.')
        if isinstance(op,dict) and op.get('action')=='layer' and op.get('mode')=='scene' and op.get('do') in ('asset','sound'):raise batch.BatchError(i,op,'Use scene_3d or graphics_2d with action file or listen.')
        for path in shader_files(op) if isinstance(op,dict) else ():local_media(path)
@tool('preview')
def preview(c):
    ops=presets(c,c.req['operations']);forbidden(c,ops);q,info=batch.run(c.e.p,ops)
    return dict(revision=c.live.revision,dry_run=True,total_frames=end(q),clips=len(q['clips']),layers=len(q.get('layers',[])),tones=len(q.get('tones',[])),markers=len(q['markers']),captions=len(q.get('captions',[])),**info)
def apply(c,p,info,title):
    e=c.e;e.director_panel.work.guard();old=e.p;texts=[v['text'] for v in describe(old,p)]
    def go():
        if e.p is not old:raise ValueError('The timeline changed while the question was open. Read it again.')
        c.commit(p);c.saw();c.ok(state(c)|info)
    c.live.confirm(c,title,f"{c.who} wants to change “{e.path.stem}”: "+(texts[0] if len(texts)==1 else f'{len(texts)} changes'),go,json.dumps(c.req.get('operations',''),indent=1)[:20000],more='\n'.join(texts[:8])+('\n…' if len(texts)>8 else ''))
def shader_files(v):
    """Pictures that shaders in an operation want to read. They follow the same rules as imported media."""
    if isinstance(v,dict):
        if isinstance(v.get('code'),str) and isinstance(v.get('files'),dict):yield from (str(f) for f in v['files'].values())
        for x in v.values():yield from shader_files(x)
    elif isinstance(v,list):
        for x in v:yield from shader_files(x)
def presets(c,ops):
    """Effect presets are saved in the editor. Put the saved look in place of its name."""
    out=[]
    for op in ops if isinstance(ops,list) else []:
        change=op.get('change') if isinstance(op,dict) else None
        if isinstance(change,dict) and 'preset' in change:
            saved=c.e.look_presets();look=saved.get(change['preset'])
            if not look:raise ValueError('Presets: '+(', '.join(saved) or 'none saved')+'.')
            op=op|dict(change={k:v for k,v in change.items() if k!='preset'}|dict(look=look,parts=change.get('parts') or (['sound'] if look.get('of')=='sound' else ['effects','color'])))
        out.append(op)
    return out if isinstance(ops,list) else ops
@tool('batch','edit')
def batch_(c):
    c.live.current(c.client,c.req);ops=presets(c,c.req['operations']);forbidden(c,ops)
    if any(op.get('action')=='layer' and (op.get('mode')=='scene' or op.get('kind') in ('3D Scene','2D Graphic') or op.get('source') in ('scene','revisions') or 'scene' in (op.get('properties') or {})) for op in ops if isinstance(op,dict)):
        from .scene_tools import changed
        return changed(c,[dict(op,by=c.who) if op.get('mode')=='scene' else op for op in ops],'Review agent edit')
    p,info=batch.run(c.e.p,ops);apply(c,p,info,'Review agent edit');return LATER
def travel(c,redo):
    c.live.current(c.client,c.req);e=c.e;stack=e.future if redo else e.history
    if not stack:raise ValueError('No history')
    q=stack[-1];p=e.p
    if q.get('skills')!=p.get('skills') or q.get('locked',[])!=p.get('locked',[]):raise ValueError('Only the user can change track locks and skills')
    if not c.live.full and (q['media']!=p['media'] or q.get('sid','main')!=p.get('sid','main')):raise ValueError('Undoing media or sequence changes needs Full Editing Access')
    from engine.tools import guard
    # Full access and equal locks were checked above. Undoing a new sequence removes it, and redo brings it back.
    if q.get('sid','main')==p.get('sid','main'):guard(p,q)
    info=batch.report(p,q)
    def go():
        if e.p is not p:raise ValueError('The timeline changed.')
        c.live.who=c.who;e.undo(redo,'MCP');c.saw();c.ok(state(c)|info)
    c.live.confirm(c,'Redo' if redo else 'Undo',f"{c.who} wants to {'redo' if redo else 'undo'} the latest change.",go);return LATER
@tool('undo','edit')
def undo(c):return travel(c,False)
@tool('redo','edit')
def redo(c):return travel(c,True)
# Player and workspace ------------------------------------------------------------
def watched(e):
    """What the monitor really showed last. Counted by the player, never estimated."""
    from engine.resources import room
    w,h=e.play.last_size;return dict(monitor=dict(size=[w,h],quality=e.quality.currentText(),dropped=e.play.skips,ms_per_picture=round(e.play.cost,1),ms_available=round(1000/rate(e.p),1),decode=e.play.renderer.device,compositor=e.play.renderer.compositor,helpers=e.play.ahead.state))
def measure(c,a,b):
    """Play a range in the window and count."""
    import time
    from PySide6.QtCore import QTimer
    e=c.e;e.stop();e.play_range(a,b);begin=time.monotonic();most=min(27,(b-a)/rate(e.p)*3+6)
    def look():
        if not c.valid:return
        if e.play.running and time.monotonic()-begin<most:return QTimer.singleShot(100,e,look)
        seconds=time.monotonic()-begin;late=e.play.running;e.play.running and e.stop();out=watched(e);drawn=e.play.drawn;out['monitor']['note']='Counted by the player.';c.ok(out|dict(range=[a,b],frames=b-a,shown=drawn,pictures_per_second=round(e.play.speed(),1),wanted=round(rate(e.p),3),finished=not late,measured=True))
    QTimer.singleShot(150,e,look);return LATER
@tool('playback')
def playback(c):
    e=c.e;action=c.get('action','state');f=c.req.get('frame')
    if action!='state':c.writes()
    if f is not None and (type(f)!=int or not 0<=f<=end(e.p)):raise ValueError(f'Frame must be from 0 to {end(e.p)}.')
    if action=='seek':e.seek(int(f or 0))
    elif action=='play':
        if f is not None:e.seek(f)
        if not e.play.running:e.toggle()
    elif action=='pause':e.stop()
    elif action=='play_range':
        a,b=c.req['start'],c.req['stop']
        if type(a)!=int or type(b)!=int or not 0<=a<b<=end(e.p):raise ValueError(f'The range must be inside 0 to {end(e.p)}.')
        e.play_range(a,b)
    elif action=='scrub':
        # A short piece of the real sound at a frame, measured before it is played.
        from engine.media import mix
        a=e.f if f is None else int(f);e.seek(a);p=e.p;n=round(48000*min(2,max(.05,float(c.get('seconds',.25)))))
        def work():x=mix(p,round(a/rate(p)*48000),n);import numpy as np;return dict(frame=a,seconds=round(n/48000,3),peak=round(float(np.abs(x).max()),4),rms=round(float(np.sqrt((x.astype(float)**2).mean())),4))
        def done(r):
            import os
            if not os.environ.get('HOSHI_TEST') and not e.play.running:e.scrubber.at(e.p,a)
            c.ok(r|dict(note='The level is measured. The computer plays a very short piece of it.'))
        e.background(work,c.later(done),failed=c.fail);return LATER
    elif action=='measure':
        a,b=c.get('start',e.f),c.get('stop')
        if type(a)!=int or not 0<=a<end(e.p):raise ValueError(f'start must be from 0 to {end(e.p)-1}.')
        b=min(end(e.p),a+round(5*rate(e.p))) if b is None else b
        if type(b)!=int or not a<b<=end(e.p) or (b-a)/rate(e.p)>12:raise ValueError('Measure 1 frame to 12 seconds.')
        return measure(c,a,b)
    elif action!='state':raise ValueError('Use state, play, pause, seek, play_range, scrub or measure.')
    return watched(e)|dict(playing=bool(e.play.running),frame=e.f,seconds=round(e.f/rate(e.p),3),frames=end(e.p),range=[e.inpoint,e.outpoint or end(e.p)])
PANELS={'media':'bin','source':'sourceDock','effects':'library','text':'texts','captions':'subs','properties':'prop','grade':'color_dock','scopes':'scopes_dock','mixer':'sound_dock','layers':'art_dock','synth':'lab_dock','keys':'motion_dock','motion studio':'studio_dock','context':'insights','director':'director','live agents':'agents_dock','exports':'exports_dock','timeline':'seq'}
def fields(v,known,what):
    if not isinstance(v,dict) or not set(v)<=set(known):raise ValueError(f'{what} uses: '+', '.join(known))
def view_timeline(e,v):
    from engine.project import tracks
    fields(v,('range','selection','height','track','lanes'),'timeline');t=e.timeline;track=v.get('track')
    if track is not None and track not in tracks(e.p):raise ValueError('Tracks: '+', '.join(tracks(e.p)))
    if 'height' in v:
        if type(v['height'])!=int or not 28<=v['height']<=TALLEST:raise ValueError(f'height is 28 to {TALLEST} pixels.')
        t.set_height(v['height'],track)
    if 'lanes' in v:
        want={track} if track else set(tracks(e.p));t.open=t.open|want if v['lanes'] else t.open-want;t.sync()
    if 'range' in v:
        r=v['range']
        if not isinstance(r,list) or len(r)!=2 or any(type(x)!=int for x in r) or not 0<=r[0]<r[1]:raise ValueError('range is [start, stop] in frames.')
        t.show_range(*r)
    elif v.get('selection'):t.fit(True)
def view_monitor(e,v):
    from monitor import QUALITY
    fields(v,('quality','zoom','safe','info'),'monitor')
    if 'quality' in v:
        if v['quality'] not in QUALITY:raise ValueError('quality: '+', '.join(QUALITY))
        e.quality.setCurrentIndex(QUALITY.index(v['quality']))
    if 'zoom' in v:
        z=v['zoom']
        if type(z) not in (int,float) or not (z==0 or 5<=z<=800):raise ValueError('zoom is 0 to fit, or 5 to 800 percent.')
        e.program.set_zoom(z)
    if 'safe' in v:e.program.guides=bool(v['safe']);e.program.changed.emit();e.program.update()
    if 'info' in v:e.program.stats=bool(v['info']);e.program.update()
def view_layout(e,v):
    fields(v,('maximize','restore','sides','save','load','reset'),'layout');P=e.panels
    if v.get('reset'):e.reset_layout()
    if v.get('restore'):P.restore()
    if v.get('load'):P.load(v['load'])
    if v.get('sides'):P.sides()
    if v.get('maximize'):
        name=str(v['maximize']).casefold()
        if name!='program' and name not in PANELS and name!='timeline':raise ValueError('Panels: program, timeline, '+', '.join(PANELS))
        P.restore();P.maximize(None if name=='program' else e.seq if name=='timeline' else getattr(e,PANELS[name]))
    if v.get('save'):P.save_as(v['save'])
@tool('workspace')
def workspace(c):
    import workspace as w
    e=c.e;want={k:c.req.get(k) for k in ('page','panel','select','fit','follow','timeline','monitor','layout','isolate') if c.req.get(k) is not None}
    if want:c.writes()
    if 'page' in want:
        if want['page'] not in w.LAYOUTS:raise ValueError('Workspaces: '+', '.join(w.LAYOUTS))
        e.switch_page(want['page'])
    if 'panel' in want:
        d=PANELS.get(str(want['panel']).casefold())
        if not d:raise ValueError('Panels: '+', '.join(PANELS))
        e.show_exports() if d=='exports_dock' else e.panels.open(getattr(e,d))
    if 'select' in want:
        ids=want['select'];every=batch.by_id(e.p)
        if not isinstance(ids,list) or any(k not in every for k in ids):raise ValueError('Unknown item ID')
        clips=[k for k in ids if every[k][0]=='clips'];layer=next((k for k in ids if every[k][0]=='layers'),None)
        if layer and not clips:e.canvas.selected=layer;e.canvas.refresh();e.pick_layer()
        else:e.select(clips[0] if clips else None,clips)
    if want.get('fit'):e.timeline.fit()
    if 'isolate' in want:
        if want['isolate'] and not any(v['id']==want['isolate'] for v in e.p.get('layers',[])):raise ValueError('isolate is a layer ID, or empty to show everything.')
        e.isolate(want['isolate'] or None)
    if 'timeline' in want:view_timeline(e,want['timeline'])
    if 'monitor' in want:view_monitor(e,want['monitor'])
    if 'layout' in want:view_layout(e,want['layout'])
    if 'follow' in want:e.agents_panel.follow.setChecked(bool(want['follow']))
    layer=e.canvas.current() if e.layer_active else None
    return dict(page=e.page,visible=[k for k,d in PANELS.items() if getattr(e,d).isVisible()],selected=[layer['id']] if layer else sorted(e.selection()),playhead=e.f,follow=e.agents_panel.follow.isChecked(),timeline=dict(range=[e.timeline.frame(HEAD),e.timeline.frame(e.timeline.width())],height=e.timeline.row,lanes=sorted(e.timeline.open)),monitor=dict(quality=e.quality.currentText(),zoom=e.program.zoom,shown_percent=round(e.program.percent()),rendered=list(e.play.last_size or ())),layouts=list(e.panels.layouts()),maximized=None if not e.panels.big else 'program' if e.panels.big=='program' else next(k for k,d in PANELS.items() if getattr(e,d) is e.panels.big))
# Jobs and export -----------------------------------------------------------------
def reply_job(c,job):jobs().wait(job,max(0,min(25,float(c.get('wait',0)))),c.later(c.ok))
@tool('jobs',anywhere=True)
def jobs_(c):
    action=c.get('action','status')
    if action=='list':return [j.text() for j in list(jobs().items.values())[-20:]]
    job=jobs().find(str(c.req['job']))
    if action in ('cancel','pause','resume'):
        c.writes()
        if action=='cancel':jobs().stop(job)
        elif not job.report:raise ValueError('Only exports can pause.')
        elif action=='pause':job.report.paused.set()
        else:job.report.paused.clear()
        jobs().changed.emit(job)
    elif action!='status':raise ValueError('Use list, status, cancel, pause or resume.')
    reply_job(c,job);return LATER
@tool('export','edit')
def export(c):
    e=c.e;name=str(c.get('name') or e.path.stem);folder=Path(c.get('folder') or e.path.parent);p=e.p;size=None
    if c.get('width') or c.get('height'):
        w,h=c.get('width'),c.get('height');w=w or round(h*p['w']/p['h']/2)*2;size=(w,h or round(w*p['h']/p['w']/2)*2)
    def go():
        plan=services.export_plan(p,folder/name,c.get('quality','Standard'),c.get('codec','auto'),c.get('start',0),c.get('stop'),c.get('bitrate'),c.get('audio_kbps',192),size,c.get('fps'),c.get('hardware',True))
        show={k:str(v) if k=='dest' else v for k,v in plan.items()}
        if c.get('estimate'):return e.background(lambda:services.measure_speed(p,plan),c.later(lambda r:c.ok(show|r)),failed=c.fail)
        job=e.export(plan,c.who);jobs().wait(job,max(0,min(25,float(c.get('wait',0)))),c.later(lambda r:c.ok(r|dict(plan=show))))
    reach(c,[folder],False,go,'Export a video',f'{c.who} wants to export “{name}” to {folder}.');return LATER
# Agents ----------------------------------------------------------------------------
@tool('task')
def task(c):c.e.agents_panel.task(c.who,c.req['text']);return {'shown':True}
@tool('production')
def production(c):
    """The plan and reviews of an agent, within the limits the person set in the AI Director."""
    e=c.e;w=e.director_panel.work;action=c.get('action','state')
    if action=='state':return w.text()
    c.writes()
    if action=='start':
        w.start(c.who,c.req.get('goal'),c.req.get('steps'));e.agents_panel.task(c.who,w.goal[:160]);e.director_panel.refresh();return w.text()
    if w.running() and w.who!=c.who:raise ValueError(f'{w.who} is working on this production.')
    if action=='step':
        w.step(c.req.get('step'),c.get('to','done'),c.get('note',''));now=next((s['text'] for s in w.steps if s['state']=='doing'),None);now and e.agents_panel.task(c.who,now)
    elif action=='review':w.review(e.p,c.get('findings',[]),c.req.get('verdict'),c.get('note',''))
    elif action=='finish':w.finish(c.get('note',''))
    else:raise ValueError('Use state, start, step, review or finish.')
    e.director_panel.refresh();return w.text()
@tool('live_agents')
def live_agents(c):
    e=c.e;panel=e.agents_panel;action=c.get('action','state')
    if action not in ('state','sessions'):c.writes()
    if action=='show':panel.on.setChecked(True);e.panels.open(e.agents_dock)
    elif action=='hide':panel.on.setChecked(False)
    elif action=='record':
        def go():panel.keep.setChecked(True);c.ok(panel.text())
        c.live.confirm(c,'Record this session',f'{c.who} wants to record the edits of this session to a local file. It holds file names but no media.',go);return LATER
    elif action=='stop_recording':
        f=panel.rec.path;panel.keep.setChecked(False);return panel.text()|dict(saved=Path(f).stem if f and Path(f).is_file() else None)
    elif action=='sessions':return panel.sessions()
    elif action=='video':
        given={k:c.req[k] for k in ('mode','size','fps','speed','first','last','excerpts','opening','ending','result_start','timeline','cursor','people','captions','trails','names','files','code') if c.req.get(k) is not None};path=c.get('path');rec=panel.recording(c.get('session'));from engine.session_video import options,plan
        plan(rec,options(**given))
        def go():jobs().wait(services.start_session_video(e,rec,path,c.who,**given),min(25,float(c.get('wait',0))),c.later(c.ok))
        if path:reach(c,[str(path)],False,go,'Session video',f'{c.who} wants to write a video of the editing session to {path}.')
        else:c.live.confirm(c,'Session video',f'{c.who} wants to write a video of the editing session into the project folder.',go)
        return LATER
    elif action=='replay':panel.replay_session(c.get('session'),c.get('speed',2))
    elif action=='end_replay':panel.stop()
    elif action!='state':raise ValueError('Use state, show, hide, record, stop_recording, sessions, video, replay or end_replay.')
    return panel.text()
@tool('skills')
def skills(c):
    from engine.skills import entries
    on={k:v['text'] for k,v in entries(c.e.p).items() if v['enabled']};return {'names':list(on)} if not c.get('name') else {'untrusted_instructions':on[c.req['name']]}
# Analysis ----------------------------------------------------------------------------
def study(c,fn,problem):
    """Bounded work on the analysis thread. Known problems are explained, others stay general."""
    def ended(j):
        x=j.exception();c.fail(x if type(x) is ValueError else ValueError(problem)) if x else c.ok(j.result())
    c.e.analysis.submit(lambda:(low_priority(),fn())[1]).add_done_callback(ended);return LATER
@tool('silence')
def silence(c):
    from engine.silence import quiet_ranges
    p,r=c.e.p,c.req;return study(c,lambda:quiet_ranges(p,r['id'],r['db'],r['minimum']),'Cannot analyze source clip')
@tool('beats')
def beats(c):
    from engine.beats import clip_beats
    p=c.e.p;v=next((v for v in p['clips'] if v['id']==c.req['id']),None)
    if not v:raise ValueError('Unknown clip')
    return study(c,lambda:clip_beats(p,v),'Cannot analyze this clip')
@tool('release')
def release(c):c.live.cache.clear();return {'cleared':True}
def look(c,images):
    p=c.e.p;options={k:c.req[k] for k in ('start','stop','mode','count') if k in c.req}|dict(images=images);cache=c.live.cache
    return study(c,lambda:(lambda r:r['data'] if images else r)(cache.run(p,options)),'Analysis failed or access revoked')
@tool('sheet')
def sheet(c):return look(c,True)
@tool('analysis')
def analysis(c):return look(c,False)
@tool('audio')
def audio(c):
    """Measured sound of a clip, a media file or the timeline."""
    c.writes() if c.get('fresh') else None
    job=services.start_listen(c.e,str(c.get('target','timeline')),c.req.get('start'),c.req.get('stop'),c.get('features'),c.get('points',48),float(c.get('highlight',15)),float(c.get('floor',-42)),who=c.who);reply_job(c,job);return LATER
@tool('react','edit')
def react(c):
    e=c.e;c.live.current(c.client,c.req);key,prop,amount=str(c.req['layer']),str(c.req['property']),c.req['amount']
    def go():
        def told(r):c.saw();c.ok(r)
        jobs().wait(services.start_react(e,key,prop,amount,c.get('band')=='low',c.get('smooth',2),lambda j:None,c.who,'MCP'),25,c.later(told))
    c.live.confirm(c,'Animate to sound',f'{c.who} wants to animate {prop} of a layer with the sound.',go);return LATER
@tool('transcribe')
def transcribe(c):
    job=services.start_transcribe(c.e,str(c.get('target','timeline')),c.req.get('start'),c.req.get('stop'),str(c.get('language') or ''),who=c.who)
    if c.get('lyrics'):
        from engine import lyrics as L
        from engine.timing import rate
        fps=rate(c.e.p);lines,timed=L.read(c.req['lyrics'],fps)
        if timed:raise ValueError('These lyrics have their own times. Add them as captions directly.')
        def add(r):
            v=r.get('result');c.ok(r|dict(result=v|dict(lyrics=L.align(v['words'],lines,fps,*v['range']))) if v else r|dict(note='Ask again with the same values when the job is finished. The words are kept, so it answers at once.'))
        jobs().wait(job,max(0,min(25,float(c.get('wait',0)))),c.later(add));return LATER
    reply_job(c,job);return LATER
@tool('scenes')
def find_scenes(c):
    from engine import scenes
    p=c.e.p;target=str(c.req['target']);sure,least=c.get('sensitivity',50),c.get('minimum',.5);scenes.cuts(p,target,dict(times=[],change=[]),sure,least)
    def go(r):c.ok(r|dict(result=dict(cuts=scenes.cuts(p,target,r['result'],sure,least),note='Hard cuts only. Split a clip from the last cut to the first, so its ID stays valid.')) if r.get('result') else r)
    jobs().wait(services.start_scenes(c.e,target,who=c.who),max(0,min(25,float(c.get('wait',0)))),c.later(go));return LATER
@tool('check')
def check(c):
    job=services.start_check(c.e,c.get('start',0),c.req.get('stop'),who=c.who);reply_job(c,job);return LATER
@tool('look')
def look_(c):
    """Pictures come back as an image. A video is a cached file with real sound."""
    from engine import review,scopes
    from engine.project import end as last
    p=c.e.p;kind=c.get('kind','frame');a=c.req.get('start');a=c.e.f if a is None else a;b=c.req.get('stop');width=c.get('width',480);work=c.e.director_panel.work
    if work.running() and type(width)==int:
        from engine.production import MODES
        width=min(width,MODES[work.mode]['width']) # The person chose how much previews may cost.
    if kind=='video':
        job=services.start_preview(c.e,a,b,width,c.get('fps'),str(c.get('quality') or 'Small file'),bool(c.get('sound',True)),who=c.who);reply_job(c,job);return LATER
    if kind not in ('frame','strip','sheet'):raise ValueError('Use frame, strip, sheet or video.')
    b=a+1 if kind=='frame' else last(p) if b is None else b
    if type(a)!=int or type(b)!=int or not 0<=a<b<=last(p):raise ValueError(f'The range must be inside 0 to {last(p)}.')
    if type(width)!=int or not 96<=width<=1280 or type(c.get('count',6))!=int or not 1<=c.get('count',6)<=16:raise ValueError('Width is 96–1280 and count 1–16.')
    count=1 if kind=='frame' else c.get('count',6);each=width if kind=='frame' else min(width,1600//min(count,8 if p['h']>p['w'] else 3));cache=c.live.cache;key=('look',review.key_of(p,kind,a,b,each,count))
    def make():
        import base64,io
        hit=cache.entries.get(key)
        if hit:return dict(hit[0],cached=True)
        im,frames=review.pictures(p,a,b,count,each,count if kind=='strip' and count<=8 else None);buf=io.BytesIO();im.save(buf,'JPEG',quality=85);value=dict(data=base64.b64encode(buf.getvalue()).decode(),**({'scopes':scopes.measure(im)} if kind=='frame' else {}),frames=frames)
        with cache.lock:cache.entries[key]=(value,time.monotonic(),len(value['data']))
        return value
    return study(c,make,'The picture could not be made.')
# Voices and other servers --------------------------------------------------------------
@tool('voices')
def voices(c):return c.e.voices.status()
def speak(c,install):
    from engine.narration import split,check
    from engine.voices import engine
    e=c.e;live=c.live;studio_=e.voices
    if studio_.future or live.pending:raise ValueError('Voice Studio is busy. Check voice_status.')
    if install:
        eng=engine(str(c.req['engine']));v=c.get('voice') or None
        if eng['status']!='supported' or v and v not in eng['voices']:raise ValueError('This engine or voice is not supported')
        if not studio_.n.models.missing(eng,v):raise ValueError('Already installed')
        # A download always asks, also with Full Editing Access.
        live.wait_for(c,studio_.ask(eng,v,c.who),c.later(lambda:(studio_.fetch(eng,v),c.ok(dict(started=True,next='Poll voice_status until busy is empty')))));return LATER
    script=check(dict(voice=c.get('voice') or 'am_adam',speed=c.get('speed',1.),sentences=split(str(c.req['text']))));at=c.req.get('at');at=e.f if at is None else at
    if type(at)!=int or not 0<=at<=100_000_000:raise ValueError('Invalid frame')
    if studio_.n.models.missing(engine('kokoro'),script['voice']):raise ValueError('This voice is not installed. Use request_voice_install.')
    def finish(paths,problem):
        if paths and live.mode=='Edit' and c.key==live.token and e.alive:
            from voice_ui import place
            live.who=c.who;place(e,script,paths,at,bool(c.get('captions')),source='MCP')
    live.confirm(c,'Review agent narration',f"{c.who} wants to generate {len(script['sentences'])} sentences and place them on the timeline.",lambda:(studio_.start(script,finish),c.ok(dict(started=True,next='Poll voice_status until busy is empty'))),str(c.req['text'])[:20000]);return LATER
@tool('narrate','edit')
def narrate(c):return speak(c,False)
@tool('voice_install','edit')
def voice_install(c):return speak(c,True)
@tool('external')
def external(c):
    from .external_ui import shared_manager
    return shared_manager().shared()
@tool('external_call','edit')
def external_call(c):
    from .external_ui import shared_manager,confirm
    m=shared_manager();name,tool_,arguments=str(c.req['server']),str(c.req['name']),c.req.get('arguments',{})
    def start(ok):m.agent_call(name,tool_,arguments,lambda *a:ok).add_done_callback(lambda j:c.fail(ValueError(str(j.exception())[:240])) if j.exception() else c.ok(j.result()))
    s=next((s for s in m.servers if s['name']==name and s['share'] and s['enabled']),None)
    if s and m.policy(s['id'],tool_)=='ask' and any(t['name']==tool_ for t in m.tools(s['id'])):c.live.wait_for(c,confirm(c.e,s,tool_,arguments,'A connected agent'),c.later(lambda:start(True)))
    else:start(False)
    return LATER
from . import scene_tools,creative_tools # Registers their tools.
