from widgets import *
from engine.project import new,save,EXT,atomic
from engine.media import Render,end
from pathlib import Path
import io,re,os,json

def location(settings):
    return settings.value('projects',str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))/'HoshiFrame Studio'/'Projects'))

def valid_name(name):
    if not name.strip() or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or name.endswith(('.',' ')) or len(name)>100 or getattr(os.path,'isreserved',lambda n:False)(name):
        raise ValueError('Choose a valid project name without reserved characters.')
    return name

class CreateProject(QDialog):
    def __init__(self,parent,settings):
        super().__init__(parent)
        self.setWindowTitle('New project')
        self.resize(620,440)
        self.title=QLineEdit('Untitled')
        self.folder=QLineEdit(location(settings))
        self.templates=QComboBox()
        self.templates.addItems(['Match first video','HD • 16:9','UHD • 16:9','Portrait • 9:16','Square • 1:1','Portrait • 4:5','Custom'])
        self.w=QSpinBox(minimum=64,maximum=4096,singleStep=2,value=1920)
        self.h=QSpinBox(minimum=64,maximum=4096,singleStep=2,value=1080)
        self.rate=QComboBox();self.rate.setEditable(True);self.rate.addItems(['23.976','24','25','29.97','30','48','50','59.94','60','120']);self.rate.setCurrentText('30')
        self.templates.currentIndexChanged.connect(self.preset)
        self.skip=QCheckBox('Skip import and start with an empty timeline')
        self.skip.setChecked(True)
        self.message=QLabel();self.message.setWordWrap(True)
        self.message.setStyleSheet('color:#ffb39d')
        form=QFormLayout(self);form.setContentsMargins(30,25,30,24);form.setVerticalSpacing(14)
        heading=QLabel('New project');heading.setObjectName('heading')
        form.addRow(heading)
        form.addRow('Project name',self.title)
        form.addRow('Location',box(self.folder,btn('Browse…',self.browse)))
        form.addRow('Sequence template',self.templates)
        form.addRow('Frame size',box(self.w,QLabel('×'),self.h,QLabel('px')))
        form.addRow('Frame rate',self.rate)
        form.addRow(self.skip);form.addRow(self.message)
        create=btn('Create',self.create,'primary');create.setDefault(True)
        form.addRow(box(None,btn('Cancel',self.reject),create))
        self.title.selectAll();self.title.setFocus();self.preset(0)
    def browse(self):
        path=QFileDialog.getExistingDirectory(self,'Project location',self.folder.text())
        if path:self.folder.setText(path)
    def preset(self,i):
        if i<6:
            w,h=[(1920,1080),(1920,1080),(3840,2160),(1080,1920),(1080,1080),(1080,1350)][i]
            self.w.setValue(w);self.h.setValue(h)
        for field in (self.w,self.h):field.setEnabled(i==6)
        self.rate.setEnabled(i!=0)
    def create(self):
        try:
            name=valid_name(self.title.text().strip())
            root=Path(self.folder.text())
            from services import make_project
            first=self.templates.currentIndex()==0
            self.path=make_project(root,name,self.w.value(),self.h.value(),30 if first else self.rate.currentText(),first)
            self.accept()
        except Exception as exc:self.message.setText(str(exc))

def cache_folder():
    return Path(QStandardPaths.writableLocation(QStandardPaths.CacheLocation))

def thumbnail(path):
    from hashlib import sha256
    return cache_folder()/'covers'/(sha256(str(path).encode()).hexdigest()+'.jpg')

def moments(p):
    """Frames worth looking at, most representative first."""
    total=end(p);out=[]
    items=sorted([c for c in p['clips'] if c['track'][0]=='V']+[v for v in p.get('layers',[]) if v['enabled']],key=lambda c:-c['length'])
    for k in (.4,.65,.15):out+=[min(total-1,c['at']+int(c['length']*k)) for c in items[:6]]
    return list(dict.fromkeys(out))[:14]

def cover(p,path,force=False):
    """Cache a small picture of the real rendered sequence. Runs on a worker."""
    from PIL import Image,ImageStat
    target=thumbnail(path)
    if target.exists() and not target.read_bytes().startswith(b'\xff\xd8'):return
    chosen=p.get('cover') if p.get('cover') is not None and p['cover']<end(p) else None
    render=Render();render.gpu=False;best=None
    for f in [chosen] if chosen is not None else moments(p):
        try:im=render.picture(p,f,min(480,p['w'])).convert('RGB')
        except Exception:continue
        stat=ImageStat.Stat(im.convert('L'));score=min(stat.mean[0],90)+2*min(stat.stddev[0],45)
        if best is None or score>best[0]:best=(score,im)
        if score>110:break
    render.decoder.cache_clear()
    if best is None or chosen is None and best[0]<4:
        if not end(p):target.unlink(missing_ok=True)
        return
    im=best[1];im.thumbnail((480,270))
    canvas=Image.new('RGB',(480,270),'#10111a');canvas.paste(im,((480-im.width)//2,(270-im.height)//2))
    buf=io.BytesIO();canvas.save(buf,'JPEG',quality=88)
    target.parent.mkdir(parents=True,exist_ok=True);atomic(target,buf.getvalue())

# Project cards -------------------------------------------------------------
CARDS=None
def _cards():
    global CARDS
    if CARDS is None:
        try:CARDS=json.loads((cache_folder()/'cards.json').read_text(encoding='utf-8'))
        except Exception:CARDS={}
    return CARDS

def stamp(path):
    s=Path(path).stat();return [s.st_mtime_ns,s.st_size]

def describe_project(p):
    from engine.timing import rate
    return dict(w=p['w'],h=p['h'],fps=round(rate(p),3),length=tc(end(p),p['fps']),empty=not end(p),clips=len(p['clips']))

def index_project(p,path):
    """Remember a card so that the home screen does not have to open every project."""
    try:
        _cards()[str(path)]=dict(stamp=stamp(path),info=describe_project(p))
        cache_folder().mkdir(parents=True,exist_ok=True);atomic(cache_folder()/'cards.json',json.dumps(CARDS).encode())
    except OSError:pass

def card(path):
    """Card details from the index, or from the file when it changed. Raises when it cannot be read."""
    known=_cards().get(str(path))
    if known and known['stamp']==stamp(path):return known['info']
    p=json.loads(Path(path).read_bytes())
    if p.get('version')!=1 or not {'w','h','fps','clips'}<=set(p):raise ValueError('Not a HoshiFrame project')
    index_project(p,path);return CARDS.get(str(path),{}).get('info') or describe_project(p)

INFO=Qt.UserRole+1
class CardDelegate(QStyledItemDelegate):
    """Draws project cards. Data stays in the list items."""
    grid=True
    def sizeHint(self,option,index):return QSize(236,214) if self.grid else QSize(300,70)
    def paint(self,p,option,index):
        d=index.data(INFO)
        if not d:return super().paint(p,option,index)
        p.save();p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
        r=option.rect.adjusted(4,4,-4,-4);on=option.state & QStyle.State_Selected;over=option.state & QStyle.State_MouseOver
        p.setPen(QPen(QColor('#a678f0' if on else '#47496a' if over else '#2b2d42'),1.4));p.setBrush(QColor('#25263a' if on or over else '#1c1d2b'));p.drawRoundedRect(QRectF(r),6,6)
        shot=QRect(r.x()+1,r.y()+1,r.width()-2,round((r.width()-2)*9/16)) if self.grid else QRect(r.x()+6,r.y()+5,92,52)
        path=QPainterPath();path.addRoundedRect(QRectF(shot),5,5);p.setClipPath(path)
        if d.get('pixmap'):p.drawPixmap(shot,d['pixmap'])
        else:
            p.fillRect(shot,QColor('#161723'));p.setOpacity(0 if d.get('missing') else .35);from icons import icon
            icon('media').paint(p,QRect(shot.center().x()-15,shot.center().y()-15,30,30));p.setOpacity(1)
        if d.get('missing') and self.grid:p.fillRect(shot,QColor(20,18,28,150));p.setPen(QColor('#ffb39d'));p.drawText(shot,Qt.AlignCenter,'File not found')
        p.setClipping(False)
        text=QRect(r.x()+10,shot.bottom()+8,r.width()-20,r.bottom()-shot.bottom()-10) if self.grid else QRect(shot.right()+14,r.y()+8,r.width()-shot.width()-34,r.height()-12)
        f=p.font();f.setBold(True);p.setFont(f);p.setPen(QColor('#f1effb'));name=('★ ' if d.get('pinned') else '')+d['name']
        p.drawText(text,Qt.AlignTop|Qt.AlignLeft,p.fontMetrics().elidedText(name,Qt.ElideRight,text.width()));f.setBold(False);p.setFont(f)
        p.setPen(QColor('#ffb39d' if d.get('missing') or d.get('recovery') else '#a2a2ba'));line=p.fontMetrics().height()+2
        lines=d.get('lines',[]) if self.grid else ['   •   '.join(d.get('lines',[]))]
        for i,t in enumerate(lines[:2]):p.drawText(text.adjusted(0,line*(i+1),0,0),Qt.AlignTop|Qt.AlignLeft,p.fontMetrics().elidedText(t,Qt.ElideRight,text.width()))
        p.restore()
