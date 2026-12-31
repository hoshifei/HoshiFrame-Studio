"""Local diagnostics. Nothing here is uploaded."""
import faulthandler,logging,os,sys,tempfile,threading,time
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG=logging.getLogger('hoshiframe')
_crash=None

def folder():
    root=os.environ.get('HOSHI_LOGS')
    return Path(root) if root else Path(os.environ.get('LOCALAPPDATA') or tempfile.gettempdir())/'HoshiFrame'/'logs'

def setup(version=''):
    """Write errors to a rotating log and native crashes to crash.log."""
    global _crash
    if LOG.handlers:return folder()
    LOG.setLevel(logging.INFO)
    try:
        folder().mkdir(parents=True,exist_ok=True)
        handler=RotatingFileHandler(folder()/'studio.log',maxBytes=1_000_000,backupCount=3,encoding='utf-8')
        _crash=open(folder()/'crash.log','a',encoding='utf-8')
        faulthandler.enable(_crash)
    except OSError:
        handler=logging.StreamHandler() if sys.stderr else logging.NullHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(threadName)s %(message)s'))
    LOG.addHandler(handler)
    LOG.info('Started HoshiFrame Studio %s on Python %s',version,sys.version.split()[0])
    threading.excepthook=lambda a:LOG.error('Background thread failed',exc_info=(a.exc_type,a.exc_value,a.exc_traceback))
    return folder()

def quiet():
    """A helper process adds only warnings to the shared log."""
    LOG.setLevel(logging.WARNING)

def record(exc,context='Unexpected error'):
    LOG.error('%s',context,exc_info=(type(exc),exc,exc.__traceback__))

def explain(exc):
    """A sentence a person can act on."""
    text=str(exc).strip()
    if isinstance(exc,FileNotFoundError):return 'A file is missing: '+str(exc.filename or text)+'. Restore it or relink the media.'
    if isinstance(exc,PermissionError):return 'Windows denied access to '+str(exc.filename or 'a file')+'. Close other programs using it or choose another folder.'
    if isinstance(exc,OSError) and getattr(exc,'winerror',0)==112:return 'The disk is full. Free some space and try again.'
    if isinstance(exc,MemoryError):return 'Not enough memory. Close other programs, or use a smaller size or a simpler scene.'
    if isinstance(exc,ValueError) and text:return text
    if isinstance(exc,(LookupError,AttributeError,TypeError,ArithmeticError,AssertionError,NameError)):
        # The text of these errors is a word from the source and helps nobody.
        tb=exc.__traceback__
        while tb and tb.tb_next:tb=tb.tb_next
        place=f' in {Path(tb.tb_frame.f_code.co_filename).name}, line {tb.tb_lineno}' if tb else ''
        return f'This action hit a fault inside HoshiFrame ({type(exc).__name__}{place}). Save your project and try again. If it returns, send the log from Help → Open log folder.'
    return 'Something went wrong ('+(text or type(exc).__name__)[:200]+'). Details were saved to the log. Open it from Help → Open log folder.'
