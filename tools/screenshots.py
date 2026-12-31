"""Pictures of the real application for the documentation. Works on copies, off screen, with settings of its own.

    python -m tools.screenshots <output folder> name=<project.hoshiproject>@<workspace>@<frame> ...
"""
import os,shutil,sys,tempfile,time
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';os.environ.setdefault('QT_QPA_FONTDIR','C:/Windows/Fonts');os.environ['LOCALAPPDATA']=tempfile.mkdtemp();os.environ['HOSHI_TEST']='1'
from PySide6.QtCore import QSettings
import studio
def main(out,jobs):
    app=studio.start();root=Path(tempfile.mkdtemp());studio.SET=QSettings(str(root/'s.ini'),QSettings.IniFormat);studio.SET.setValue('projects',str(root));out.mkdir(parents=True,exist_ok=True)
    def spin(s):
        stop=time.monotonic()+s
        while time.monotonic()<stop:app.processEvents();time.sleep(.004)
    for job in jobs:
        name,rest=job.split('=',1);source,page,frame=rest.rsplit('@',2);path=root/Path(source).name;shutil.copyfile(source,path)
        h=studio.Home();h.open(path,recover=False);e=h.live.editor;e.show();spin(.3);e.resize(1920,1040);spin(.4);e.switch_page(page);spin(.5);e.seek(int(frame))
        layer=next((v for v in e.p.get('layers',[]) if v.get('kind')=='3D Scene'),None)
        if page=='Creative Coding' and layer:e.coding.load(layer['id']) if hasattr(e.coding,'load') else None
        e.timeline.fit() if hasattr(e.timeline,'fit') else None
        spin(9);picture=e.grab().toImage();picture.save(str(out/(name+'.png')));print(name,picture.width(),picture.height(),flush=True)
        e.dirty=False;e.close();spin(.4)
    os._exit(0)
if __name__=='__main__':main(Path(sys.argv[1]).resolve(),sys.argv[2:])
