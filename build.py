"""Which code this process runs. A program that loads files on first use breaks when an update replaces them while it is open."""
import importlib,sys
from pathlib import Path
from engine.version import VERSION
ROOT=Path(__file__).resolve().parent
SEPARATE=('agent','studio','speech_worker','voice_worker','render_worker','selfcheck','cli') # Programs of their own, or already running.
def files():return [f for f in (*ROOT.glob('*.py'),*(ROOT/'engine').glob('*.py'),*(ROOT/'bridge').glob('*.py'))]
def stamp():
    out={}
    for f in files():
        try:s=f.stat();out[f.name if f.parent==ROOT else f'{f.parent.name}/{f.name}']=(s.st_mtime_ns,s.st_size)
        except OSError:pass
    return out
STARTED=stamp()
def load():
    """Import every part of the application now, so that all of it comes from one version."""
    for f in files():
        name=f.stem if f.parent==ROOT else f'{f.parent.name}.{f.stem}'
        if f.stem not in (*SEPARATE,'__init__'):importlib.import_module(name)
def changed():
    """True when the files on disk are no longer the ones this process started with."""
    return stamp()!=STARTED
NOTICE='HoshiFrame Studio was updated while this window was open. It keeps working with the version it started with. Save your work and restart it to use the new version.'
def hold():
    """An installed or portable copy tells the installer that it runs, so an update waits until the work is saved."""
    if sys.platform=='win32' and (ROOT.parent/'package.json').is_file():
        import ctypes
        k=ctypes.WinDLL('kernel32');k.CreateMutexW.restype=ctypes.c_void_p;hold.handle=k.CreateMutexW(None,False,'HoshiFrameStudioRunning')
