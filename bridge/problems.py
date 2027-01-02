"""Errors an agent can act on. Every one has a code, a kind, whether the same request may simply be sent again, and what to do next."""
import re
# temporary: wait and repeat. permission: only the user can change it. unsupported: another way is needed. invalid_reference: an ID or project
# is not there (any more). conflict: read again, then repeat. invalid_request: the request itself is wrong. bug: a fault in HoshiFrame Studio.
KINDS=('temporary','permission','unsupported','invalid_reference','conflict','invalid_request','bug')
class Problem(ValueError):
    def __init__(self,text,code,kind,recover='',retry=None,**more):
        super().__init__(text);assert kind in KINDS
        self.detail=dict(code=code,kind=kind,retry=kind=='temporary' if retry is None else retry,**({'recover':recover} if recover else {}),**more)
# Older checks raise plain texts. Only texts with a clear meaning get a code. The others are an invalid request and say what is wrong.
KNOWN=((r'^Access revoked','access_revoked','temporary','get_application_status'),
    (r'^Expired request|waiting for the user|did not answer|is busy|within 20 seconds','busy','temporary','Repeat the request after a short wait.'),
    (r'^Not approved by the user','declined','permission','Ask the user before you try it again.'),
    (r'paused agent work','paused','permission','Reading still works. Wait until the user continues, then try again.'),
    (r'Network, device and relative paths','invalid_path','invalid_request','Use a full path on a drive of this computer.'),
    (r'Edit permission|needs Full Editing|outside approved|not allowed','not_permitted','permission','get_application_status shows the access and who can change it.'),
    (r'\blocked\b|\b[Uu]nlock\b','locked_track','permission','Use another track, or ask the user to unlock it.'),
    (r'source file is missing|media.*missing|was not found|is not there','missing_media','invalid_reference','manage_media find_missing or relink'),
    (r'does not include|not a supported|not supported|could not be decoded|cannot be read|missing on this computer|reads H\.264 only','unsupported_media','unsupported','manage_media diagnose'),
    (r'^Unknown|[Uu]nknown (clip|media|layer|job)|No project with this|no longer exists|does not exist','unknown_id','invalid_reference','Read the current IDs with project_context, inspect_timeline, list_media or list_projects.'),
    (r'timeline changed|Project changed|[Ss]tale','stale_revision','conflict','project_context'),
    (r'[Uu]nsaved','unsaved_changes','conflict','Repeat with unsaved="save" or unsaved="discard".'),
    (r'already (exists|in that folder)','name_taken','invalid_request','Choose another name. Nothing was replaced.'),
    (r'free space','disk_full','temporary','Ask the user to make room on that drive.'))
def describe(exc):
    """The detail of an error for an agent. None for an ordinary mistake in a request, whose text says everything."""
    given=getattr(exc,'detail',None)
    if given and given.get('code'):return {'kind':'conflict','retry':False}|given
    if not isinstance(exc,ValueError):
        if isinstance(exc,(FileNotFoundError,)):return dict(code='missing_file',kind='invalid_reference',retry=False)
        if isinstance(exc,(TimeoutError,MemoryError)):return dict(code='resources',kind='temporary',retry=True)
        return dict(code='internal',kind='bug',retry=False,error=type(exc).__name__,recover='The project was not changed by this request. Tell the user. Agent → Assistant Settings → Diagnostics and the log folder help to report it.')
    text=str(exc)
    for pattern,code,kind,recover in KNOWN:
        if re.search(pattern,text):return dict(code=code,kind=kind,retry=kind=='temporary',recover=recover)|(given or {})
    return given and dict(code='invalid_operation',kind='invalid_request',retry=False)|given
