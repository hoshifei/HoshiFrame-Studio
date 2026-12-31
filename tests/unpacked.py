"""Prepare a copy of the portable ZIP in which the tests run with the program, Python and libraries of the package.
    python -m tests.unpacked <Portable.zip> <empty folder>
Then: <folder>/<name>/runtime/python.exe -m tests.<name>. Only the tests and QtTest are added, no program part is changed."""
import shutil,sys,zipfile
from pathlib import Path
import PySide6
def main(file,out):
    assert not out.exists() or not any(out.iterdir()),'Choose an empty folder.'
    with zipfile.ZipFile(file) as z:assert z.testzip() is None;z.extractall(out)
    home=next(out.iterdir());shutil.copytree(Path(__file__).parent,home/'app'/'tests',ignore=shutil.ignore_patterns('__pycache__'))
    q=Path(PySide6.__file__).parent;to=home/'runtime/Lib/site-packages/PySide6'
    for n in ('QtTest.pyd','Qt6Test.dll'):shutil.copy2(q/n,to/n)
    print(home/'runtime/python.exe')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
