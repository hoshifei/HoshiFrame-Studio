import math, random
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *
from engine.project import TRACKS,end,tracks
from engine.tools import nearest
from timeline import Timeline,Overview,tc

def pix(im):
    return QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy())

def btn(label,fn,name=''):
    b=QPushButton(label)
    b.setObjectName(name)
    b.clicked.connect(lambda:fn())
    b.setCursor(Qt.PointingHandCursor)
    return b

def box(*items,vertical=False):
    w=QWidget()
    l=(QVBoxLayout if vertical else QHBoxLayout)(w)
    l.setContentsMargins(6,5,6,5)
    for item in items:
        if item is None: l.addStretch()
        else: l.addWidget(item)
    return w

def gradient(a,b):
    return f'qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {a},stop:1 {b})'

def style(accent='#7441cb',size=13):
    c=QColor(accent);light=c.lighter(135).name();dark=c.darker(130).name();soft=f'rgba({c.red()},{c.green()},{c.blue()},70)'
    art=Path(__file__).with_name('assets').as_posix()
    return f"""
    QWidget {{color:#e6e6f2;font-family:'Segoe UI';font-size:{size}px}}
    QMainWindow,QDialog,QMessageBox,#home {{background:#12131c}}
    QDockWidget > QWidget,#page,QTabWidget::pane,QScrollArea,QToolBar {{background:#191a26;border:0}}
    QDockWidget {{titlebar-close-icon:none}}
    QDockWidget::title {{background:#1f2030;padding:6px 9px;border-bottom:1px solid #2b2d40;text-align:left}}
    QMainWindow::separator {{background:#0c0d14;width:7px;height:7px}} QMainWindow::separator:hover {{background:{accent}}}
    #paneltitle {{background:#1f2030;border-bottom:1px solid #2b2d40}} #paneltitle QLabel {{color:#c9c9dd}}
    QMenuBar {{background:#171824;padding:3px 4px;border-bottom:1px solid #262839}} QMenuBar::item {{padding:5px 9px;border-radius:4px;background:transparent}} QMenuBar::item:selected {{background:#2c2e44}}
    QStatusBar {{background:#171824;border-top:1px solid #262839;color:#a2a2ba}} QStatusBar::item {{border:0}}
    QMenu {{background:#20212f;border:1px solid #3a3c55;padding:4px}} QMenu::item {{padding:6px 26px 6px 22px;border-radius:3px}} QMenu::item:selected {{background:{accent};color:white}} QMenu::item:disabled {{color:#6c6d85}} QMenu::separator {{height:1px;background:#34364c;margin:4px 6px}}
    QToolTip {{background:#262839;color:#f2f1fb;border:1px solid #4a4c69;padding:5px}}
    QTabBar::tab {{background:transparent;color:#a9a9c2;padding:6px 11px;border-bottom:2px solid transparent}} QTabBar::tab:hover {{color:#f0eefc}} QTabBar::tab:selected {{color:#ffffff;border-bottom:2px solid {light}}}
    QPushButton,QComboBox {{background:#292b3f;border:1px solid #3a3c55;border-radius:4px;padding:5px 11px;min-height:16px}}
    QPushButton:hover,QComboBox:hover {{background:#34364e;border-color:#55587a}} QPushButton:pressed {{background:#1f2031}}
    QPushButton:focus,QComboBox:focus {{border-color:{light}}}
    QPushButton:disabled,QComboBox:disabled {{color:#6c6d85;background:#20212f;border-color:#2b2d40}}
    QPushButton:checked {{background:{accent};border-color:{light};color:white}}
    QComboBox {{padding-right:4px}} QComboBox::drop-down {{border:0;width:18px}} QComboBox::down-arrow {{image:url("{art}/chevron.svg");width:12px;height:12px}} QComboBox QAbstractItemView {{background:#20212f;border:1px solid #3a3c55;selection-background-color:{accent}}}
    #primary {{background:{accent};border-color:{light};color:white;font-weight:600}} #primary:hover {{background:{c.lighter(115).name()}}} #primary:pressed {{background:{dark}}} #primary:disabled {{background:#2c2840;border-color:#3b3556;color:#8a86a3}}
    #segment {{border-radius:0;padding:5px 12px;margin:0}} #segment:checked {{background:{accent};border-color:{light}}}
    #glyph,#key,#mini,#link {{padding:0;min-height:0;background:transparent;border:1px solid transparent}} #mini {{min-width:20px;padding:2px}}
    #glyph:hover,#key:hover,#mini:hover {{background:#34364e}} #glyph:checked {{background:{soft};border-color:{light}}} #glyph:focus {{border-color:#5b5e80}}
    #key {{color:#8d8ea8}} #key[animated="true"] {{color:#ffe08a}} #link {{color:{c.lighter(170).name()};padding:1px 4px}} #link:hover {{color:white}}
    #nav {{text-align:left;padding:9px 14px;border:0;background:transparent;border-radius:4px;font-size:{size+1}px}} #nav:hover {{background:#26273a}} #nav:checked {{background:{soft};color:white}}
    #rail {{background:#171824;border-right:1px solid #262839}}
    #start {{min-height:120px;padding:0;text-align:left;border:1px solid #34364d;border-radius:8px;background:#1b1d2c}} #start:hover,#start:focus {{border-color:{light};background:#23263a}}
    #hero,#open {{font-size:{size+2}px;font-weight:600;padding:11px 24px}} #hero {{background:{accent};border-color:{light};color:white}} #hero:hover {{background:{c.lighter(115).name()}}}
    #heading {{font-size:{size+5}px;font-weight:600}} #section {{font-weight:600;color:#ffffff}} #muted {{color:#a2a2ba}}
    #scrub {{color:#c3c3d8}} #scrub:hover {{color:{c.lighter(170).name()}}}
    #time {{color:#dcc2ff;font-weight:600}} #screen {{background:#08090e;color:#85859d}} #preview {{background:#101119;color:#85859d;border-radius:4px}}
    #toast {{background:#2a2b40;border:1px solid {light};border-radius:6px;color:#ffffff;padding:6px 14px}}
    QLineEdit,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTextEdit,QTextBrowser {{background:#11121a;border:1px solid #33354b;border-radius:4px;padding:4px 6px;selection-background-color:{accent}}}
    QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,QPlainTextEdit:focus {{border-color:{light}}} QSpinBox:disabled,QDoubleSpinBox:disabled,QLineEdit:disabled,QPlainTextEdit:disabled {{color:#66677e;background:#181924}}
    QSpinBox::up-button,QSpinBox::down-button,QDoubleSpinBox::up-button,QDoubleSpinBox::down-button {{width:0;border:0}}
    QListWidget,QTreeWidget,QTableView {{background:#14151f;border:1px solid #2b2d40;border-radius:4px;outline:0}} #cards {{background:transparent;border:0}}
    QListWidget::item,QTreeWidget::item {{padding:5px;border-radius:3px}} QListWidget::item:hover,QTreeWidget::item:hover {{background:#24263a}} QListWidget::item:selected,QTreeWidget::item:selected {{background:{soft};color:white}}
    QHeaderView::section {{background:#1f2030;color:#b9b9cf;padding:5px;border:0;border-bottom:1px solid #2b2d40}}
    QScrollBar {{background:#14151f;width:11px;height:11px;margin:0}} QScrollBar::handle {{background:#42445c;border-radius:4px;min-height:26px;min-width:26px;margin:2px}} QScrollBar::handle:hover {{background:#5d6080}} QScrollBar::add-line,QScrollBar::sub-line,QScrollBar::add-page,QScrollBar::sub-page {{background:none;border:0;width:0;height:0}}
    QSlider::groove:horizontal {{height:4px;background:#34364c;border-radius:2px}} QSlider::sub-page:horizontal {{background:{light};border-radius:2px}} QSlider::handle:horizontal {{width:12px;margin:-5px 0;background:#efe6ff;border-radius:6px}}
    QSlider::groove:vertical {{width:4px;background:#34364c;border-radius:2px}} QSlider::add-page:vertical {{background:{light};border-radius:2px}} QSlider::handle:vertical {{height:14px;margin:0 -6px;background:#efe6ff;border-radius:3px}}
    QProgressBar {{background:#11121a;border:1px solid #2b2d40;border-radius:3px;text-align:center;font-size:{max(9,size-3)}px}} QProgressBar::chunk {{background:{accent};border-radius:2px}}
    QToolBar {{border-bottom:1px solid #2b2d40;padding:2px 8px;spacing:3px}} QToolButton {{background:transparent;border:0;border-bottom:2px solid transparent;padding:4px 11px;color:#b5b5cc}} QToolButton:hover {{background:#26273a;color:white}} QToolButton:checked {{color:white;border-bottom:2px solid {light}}}
    QCheckBox::indicator {{width:14px;height:14px;border:1px solid #55587a;border-radius:3px;background:#11121a}} QCheckBox::indicator:checked {{background:{light};border-color:{light};image:url("{art}/check.svg")}} QCheckBox::indicator:disabled {{border-color:#34364c}}
    """

class Banner(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(130);self.setMaximumHeight(210);self.picture=None
    def paintEvent(self,e):
        ratio=self.devicePixelRatioF()
        if self.picture is None or self.picture.size()!=self.size()*ratio:
            self.picture=QPixmap(self.size()*ratio);self.picture.setDevicePixelRatio(ratio);self.picture.fill(Qt.transparent)
            q=QPainter(self.picture);self.scene(q);q.end()
        QPainter(self).drawPixmap(0,0,self.picture)
    def scene(self,p):
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        g=QLinearGradient(0,0,0,h)
        for t,c in [(0,'#141937'),(.55,'#53458c'),(.85,'#ffadac'),(1,'#302250')]:g.setColorAt(t,QColor(c))
        p.fillRect(self.rect(),g)
        r=random.Random(19)
        for i in range(160):
            p.setPen(QColor(225,214,255,r.randrange(40,230)))
            p.drawPoint(r.randrange(w),r.randrange(h))
        p.setPen(QPen(QColor('#ddaaff'),1.5))
        p.drawLine(int(w*.58),65,int(w*.69),25)
        p.setPen(Qt.NoPen)
        for j in range(3):
            y=h*(.89+.06*j)
            for i in range(12):
                x=(i+j*.5)*w/11
                a=w*.127
                top=y-h*(.65 if i==8 and j==0 else r.uniform(.1,.43)/(j+1))
                def poly(col,*pts):
                    p.setBrush(QColor(col))
                    p.drawPolygon(QPolygonF([QPointF(*pt) for pt in pts]))
                poly(['#363262','#242143','#14152b'][j],(x-a,h),(x,top),(x+a,h))
                poly(['#635590','#383259','#24203d'][j],(x,top),(x+a,h),(x+.32*a,h),(x+.1*a,top+20))
                if j==0:poly('#cf99c0',(x,top),(x+.3*a,top+.3*(h-top)),(x+.12*a,top+.16*(h-top)))
        g=QLinearGradient(0,0,w*.78,0)
        g.setColorAt(0,QColor('#171824'));g.setColorAt(.45,QColor('#171824'));g.setColorAt(1,QColor(16,17,30,0))
        p.fillRect(self.rect(),g)
        p.setPen(QColor('#faf7ff'))
        y=h//2;p.setFont(QFont('Segoe UI',max(14,min(22,w//40)),600))
        p.drawText(22,y-4,'Welcome to HoshiFrame Studio')
        p.setFont(QFont('Segoe UI',11))
        p.setPen(QColor('#cfcae4'));p.drawText(23,y+22,'Create freely. Edit intelligently.')

class Toast(QLabel):
    """Short message over the editor. Problems stay longer and repeat in the status bar."""
    def __init__(self,parent):
        super().__init__(parent)
        self.setObjectName('toast');self.setWordWrap(True);self.setAlignment(Qt.AlignCenter);self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.hide);self.hide()
    def say(self,text,ms=4500):
        if not text:return
        self.setText(text)
        width=min(560,max(200,self.parent().width()-80));need=self.fontMetrics().boundingRect(QRect(0,0,width-36,1000),Qt.TextWordWrap,text)
        self.setFixedSize(max(180,need.width()+38),need.height()+24)
        self.move((self.parent().width()-self.width())//2,58);self.show();self.raise_();self.timer.start(ms)
