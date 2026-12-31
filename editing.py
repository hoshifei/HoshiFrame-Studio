from widgets import *
from engine.tracks import tracks
from engine.project import end
from icons import tool
import json
from monitor import Screen,Fold,QUALITY,ZOOMS

class TrackDialog(QDialog):
    def __init__(self,e):
        super().__init__(e)
        self.e=e
        self.setWindowTitle('Sequence tracks')
        self.resize(660,390)
        self.table=QListWidget()
        self.table.currentRowChanged.connect(self.current)
        self.table.itemDoubleClicked.connect(lambda _:self.rename())
        self.name=QLineEdit()
        self.volume=QSpinBox(minimum=0,maximum=200,suffix=' %')
        main=QVBoxLayout(self)
        main.addWidget(box(btn('+ Video',lambda:self.add('V')),btn('+ Audio',lambda:self.add('A')),None,btn('Move up',lambda:self.do('up')),btn('Move down',lambda:self.do('down')),btn('Remove empty',lambda:self.do('remove'))))
        main.addWidget(self.table)
        main.addWidget(box(self.name,btn('Rename',self.rename),self.volume,btn('Apply volume',self.level)))
        main.addWidget(box(*[btn(text,lambda m=m:self.do(m)) for text,m in [('Mute / hide','mute'),('Solo audio','solo'),('Sync lock','sync_tracks'),('Protect','lock')]],None,btn('Done',self.accept,'primary')))
        self.refresh()
    def refresh(self,target=None):
        p=self.e.p
        self.ids=tracks(p);self.table.clear()
        for t in self.ids:
            flags='    '.join(title for title,key in [('Protected','locked'),('Mute','mute'),('Solo','solo'),('Sync','sync_tracks')] if t in p.get(key,[]))
            self.table.addItem(f"{t}    {p.get('names',{}).get(t,'')}    /    {p['volumes'][t]} %        {flags}")
        self.table.setCurrentRow(self.ids.index(target) if target in self.ids else 0)
    def current(self,i):
        if i<0:return
        self.t=self.ids[i]
        self.name.setText(self.e.p.get('names',{}).get(self.t,self.t))
        self.volume.setValue(self.e.p['volumes'][self.t])
    def rename(self):self.do('rename',name=self.name.text())
    def level(self):
        self.e.volume(self.t,self.volume.value());self.refresh(self.t)
    def do(self,mode,**params):
        if mode=='lock':self.e.lock(self.t)
        else:self.e.op('track',mode=mode,track=self.t,**params)
        self.refresh(self.t)
    def add(self,kind):
        self.t=next(kind+str(n) for n in range(2,1000) if kind+str(n) not in self.ids)
        self.do('add')

def change(e,mode,part=None):
    a,b=e.inpoint,e.outpoint or end(e.p)
    if mode in ('insert','overwrite'):
        if not e.source_project:raise ValueError('Select a source first')
        m=e.p['media'].get(e.source_id)
        if not m:raise ValueError('Select a source first')
        targets=[]
        if part and (part=='audio' and not m['audio'] or part=='video' and m['kind']=='audio'):return e.notify('This file has no '+('sound.' if part=='audio' else 'picture.'))
        if part!='audio' and m['kind']!='audio' and e.video_target.currentText()!='Off':targets.append(e.video_target.currentText())
        if part!='video' and m['audio'] and e.audio_target.currentText()!='Off':targets.append(e.audio_target.currentText())
        if not targets:raise ValueError('Patch a compatible source track')
        e.op(mode,targets=targets,media=e.source_id,start=e.source_in,at=e.f,length=e.source_out-e.source_in,**({'only':True} if part and mode=='overwrite' else {}))
    else:
        targets=[c.currentText() for c in (e.video_target,e.audio_target) if c.currentText()!='Off']
        e.op(mode,at=a,length=b-a,targets=targets)

from timeline import RANGE_MIME
PARTS=(('Picture and sound',None),('Only the picture','video'),('Only the sound','audio'))

def srcmark(e,first):
    if not e.source_project:return
    # Like a new In after the old Out: the other mark moves to the end that is still valid.
    if first:e.source_in=e.sf;e.source_out=e.source_out if e.source_out>e.sf else end(e.source_project)
    else:e.source_out=e.sf+1;e.source_in=e.source_in if e.source_in<=e.sf else 0
    marked(e)
def srcclear(e):
    if e.source_project:e.source_in=0;e.source_out=end(e.source_project);marked(e)
def marked(e):
    """Show the marked range of the source and remember it for this file until the project closes."""
    if not e.source_project:e.source_range.setText('');e.sslider.update();return
    a,b=e.source_in,e.source_out;whole=(a,b)==(0,end(e.source_project));t=lambda n:tc(n,e.p['fps'])
    if whole:e.source_marks.pop(e.source_id,None)
    else:e.source_marks[e.source_id]=(a,b)
    e.source_range.setText(t(b-a));e.source_range.setToolTip(f'In {t(a)}   Out {t(b)}\nLength {t(b-a)}, {b-a} frames'+('\nNothing is marked, so the whole file is used.' if whole else ''));e.sslider.update()

class Range(QSlider):
    """Position slider that shows the marked range."""
    def __init__(self,e):super().__init__(Qt.Horizontal);self.e=e
    def paintEvent(self,ev):
        super().paintEvent(ev);e=self.e
        if not e.source_project or (e.source_in,e.source_out)==(0,end(e.source_project)):return
        n=max(1,self.maximum()+1);w=self.width()-12;x=lambda f:6+w*f/n;p=QPainter(self);p.setPen(Qt.NoPen);p.setBrush(QColor(255,196,92,70));y=self.height()/2
        p.drawRect(QRectF(x(e.source_in),y-6,max(2,x(e.source_out)-x(e.source_in)),12));p.setBrush(QColor('#ffc45c'))
        for f in (e.source_in,e.source_out):p.drawRect(QRectF(x(f)-1,y-8,2,16))

class Grip(QToolButton):
    """Drag the marked range from here to the timeline."""
    def __init__(self,e):
        super().__init__();self.e=e;self.setText('Drag to timeline');self.setCursor(Qt.OpenHandCursor);self.setToolTip('Drag the marked range onto a track. It takes the part chosen beside it and never covers other clips.');self.setAccessibleName('Drag the marked range to the timeline')
    def data(self):
        e=self.e
        if not e.source_project:return None
        m=QMimeData();m.setData(RANGE_MIME,json.dumps(dict(media=e.source_id,start=e.source_in,length=e.source_out-e.source_in,part=e.source_part.currentData())).encode());return m
    def mousePressEvent(self,ev):self.at=ev.position()
    def mouseMoveEvent(self,ev):
        if not ev.buttons()&Qt.LeftButton or (ev.position()-self.at).manhattanLength()<QApplication.startDragDistance():return
        data=self.data()
        if not data:return self.e.notify('Select media first.')
        d=QDrag(self);d.setMimeData(data);shot=self.e.sourceScreen.grab().scaledToWidth(130,Qt.SmoothTransformation);d.setPixmap(shot);d.exec(Qt.CopyAction)

def source_row(e):
    """What leaves the source monitor: length, part, and the three ways to the timeline."""
    e.source_marks={};e.source_range=QLabel();e.source_range.setObjectName('time');e.source_part=QComboBox();e.source_part.setAccessibleName('Part of the source');e.source_part.setToolTip('Take the picture, the sound or both')
    for text,v in PARTS:e.source_part.addItem(text,v)
    e.source_part.setFixedWidth(136);run=lambda mode:lambda:change(e,mode,e.source_part.currentData())
    return Fold((e.source_range,2,''),(e.source_part,1,'Part'),None,(Grip(e),3,''),(tool('insert','Insert at the playhead. Later clips move   (,)',run('insert')),0,'Insert'),(tool('overwrite','Overwrite from the playhead. Nothing moves   (.)',run('overwrite')),0,'Overwrite'))

def monitor_row(e,source,stamp,step,screen,player):
    title=QLabel('Source' if source else 'Program    /    Sequence 01')
    total=QLabel()
    if source:e.source_title=title;e.source_total=total
    else:e.program_total=total;e.program_title=title
    play=tool('play','Play or pause',lambda:e.toggle(source))
    player.ended.connect(lambda:play.setIcon(__import__('icons').icon('play')))
    screen.playback=lambda:e.toggle(source)
    if source:e.splay=play
    else:e.pplay=play
    mark=lambda left:srcmark(e,left) if source else e.mark_range(left)
    zoom=QComboBox();zoom.addItems(ZOOMS);zoom.setFixedWidth(74);zoom.setAccessibleName('Preview zoom');zoom.setToolTip('Size of the picture in this window. 100 % shows one project pixel on one screen pixel.\nCtrl+wheel zooms, wheel or middle button moves the picture.')
    zoom.activated.connect(lambda i:screen.set_zoom(0 if not i else int(ZOOMS[i].split()[0])))
    def followed():
        i=0 if not screen.zoom else zoom.findText(f'{screen.zoom} %')
        if zoom.count()>len(ZOOMS):zoom.removeItem(len(ZOOMS));i=-1 if i==len(ZOOMS) else i
        if i<0:zoom.addItem(f'{screen.zoom} %');i=zoom.count()-1
        zoom.setCurrentIndex(i)
    screen.changed.connect(followed);safe=tool('safe','Safe margins   (Shift+G)',screen.safe,False);screen.changed.connect(lambda:safe.setChecked(screen.guides));big=tool('full','Full screen   (Ctrl+F)',screen.full)
    drops=QLabel();drops.setObjectName('muted');drops.setToolTip('Size of the picture that is really shown, and frames skipped in this playback')
    quality=QComboBox();quality.addItems(QUALITY);quality.setFixedWidth(82);quality.setAccessibleName('Playback resolution')
    quality.setToolTip('Playback resolution. Auto lowers it only while the computer cannot keep up, then raises it again.\nFull never lowers it and counts dropped frames instead.\nPaused pictures are always sharp. Exports are never affected.')
    if source:e.squality=quality;e.sdrops=drops
    else:e.quality=quality;e.drops=drops
    row=Fold(stamp,(zoom,3,'Zoom'),(safe,5,'Safe margins'),None,tool('previous','Previous frame   (Left)',lambda:step(-1)),play,tool('next','Next frame   (Right)',lambda:step(1)),None,(drops,6,''),(quality,2,'Playback resolution'),(big,4,'Full screen'),(total,7,''))
    extra=[]
    if not source:
        e.format_button=btn('',e.format_dialog,'link');e.format_button.setToolTip('Project size, shape and frame rate. Click to change them.');e.format_button.setAccessibleName('Project format');extra=[e.format_button]
    marks=[]
    for glyph,tip,fn in (('mark_in','Mark In   (I)',lambda:mark(True)),('mark_out','Mark Out   (O)',lambda:mark(False)),('mark_clear','Clear In and Out   (X)',lambda:srcclear(e) if source else e.clear_range())):marks.append((tool(glyph,tip,fn),3,tip.split('   ')[0]))
    title.setMaximumWidth(190)
    if not source:e.big_button=tool('maximize','Maximize the program monitor or restore the layout',lambda:e.panels.maximize());grow=[(e.big_button,2,'Maximize')]
    else:grow=[]
    head=Fold((title,1,''),*extra,None,*marks,(tool('loop','Loop playback',lambda:setattr(player,'loop',not player.loop),False),4,'Loop playback'),(tool('camera','Save the shown picture as PNG',screen.capture),5,'Save picture'),*grow)
    return head,row
