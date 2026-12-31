"""Original 24-unit SVG line drawings; no fonts or external references."""
from PySide6.QtCore import Qt,QSize,QByteArray
from PySide6.QtGui import QIcon,QPixmap,QPainter,QCursor
from PySide6.QtWidgets import QPushButton
from PySide6.QtSvg import QSvgRenderer
from functools import lru_cache

PATHS={
'select':'M5 3L20 13L13 14L17 21L14 22L10 15L5 20Z',
'razor':'M9.2 6A3.1 3.1 0 1 0 3 6A3.1 3.1 0 1 0 9.2 6 M9.2 18A3.1 3.1 0 1 0 3 18A3.1 3.1 0 1 0 9.2 18 M8.4 8.2L21 19 M8.4 15.8L21 5',
'ripple_trim':'M14 3H11V21H14 M22 12H15 M18 9L15 12L18 15|M2 8H8.5V16H2Z',
'roll':'M12 2V22 M8 6H3 M5.5 3.5L3 6L5.5 8.5 M16 6H21 M18.5 3.5L21 6L18.5 8.5|M2 12H10V20H2Z M14 12H22V20H14Z',
'slip':'M4 4H1.5V20H4 M20 4H22.5V20H20 M7 12H17 M9.5 9.5L7 12L9.5 14.5 M14.5 9.5L17 12L14.5 14.5',
'slide':'M6 12H1 M3.5 9.5L1 12L3.5 14.5 M18 12H23 M20.5 9.5L23 12L20.5 14.5|M8 5H16V19H8Z',
'hand':'M6 13V7Q8 4 9 7V11V4Q11 1 12 4V11V3Q15 1 15 4V11V6Q18 4 18 7V12L20 9Q23 8 22 12L17 21H9L2 13Q2 10 6 13Z',
'zoom':'M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L22 22M7 10H13M10 7V13',
'forward':'M3 5L11 12L3 19 M11 5L19 12L11 19 M22 4V20',
'backward':'M21 5L13 12L21 19 M13 5L5 12L13 19 M2 4V20',
'rate':'M20 14A8 8 0 1 0 4 14A8 8 0 1 0 20 14 M12 14L15.5 10.5 M12 6V3 M9 2.5H15',
'snap':'M4 4V14A8 8 0 0 0 20 14V4H15V14A3 3 0 0 1 9 14V4Z M4 9H9 M15 9H20|M4 4H9V9H4Z M15 4H20V9H15Z',
'magnet':'M2 6H9 M6.5 3.5L9 6L6.5 8.5 M22 6H15 M17.5 3.5L15 6L17.5 8.5|M2 12H11V20H2Z M13 12H22V20H13Z',
'marker':'M6 3H18V14L12 21L6 14Z',
'fit':'M3 4V20M21 4V20 M6 12H18 M10 8L6 12L10 16 M14 8L18 12L14 16',
'minus':'M5 12H19','plus':'M5 12H19M12 5V19',
'previous':'M5 5V19M18 5L8 12L18 19Z',
'next':'M19 5V19M6 5L16 12L6 19Z',
'play':'M5 4L18 12L5 20Z','pause':'M8 5V19M16 5V19',
'wave':'M2 10V14 M6 7V17 M10 3V21 M14 6V18 M18 9V15 M22 11V13',
'image':'M3 5H21V19H3Z M4 17L10 10L14 14L17 11L21 15 M16 8H17',
'link':'M10 14L14 10M8 11L5 14Q1 20 8 21L13 16M16 13L20 9Q24 3 16 3L11 8',
'mark_in':'M15 4H9V20H15 M13 8L17 12L13 16Z','mark_out':'M9 4H15V20H9 M11 8L7 12L11 16Z','mark_clear':'M8 4H4V20H8 M16 4H20V20H16 M9 9L15 15 M15 9L9 15',
'safe':'M3 4H21V20H3Z M7 8H17V16H7Z',
'full':'M3 9V4H9M15 4H21V9 M3 15V20H9M15 20H21V15',
'loop':'M5 8H19L15 4 M19 8L15 12 M19 16H5L9 12M5 16L9 20',
'insert':'M12 2V20 M8.5 16.5L12 20L15.5 16.5|M1.5 10H7V20H1.5Z M17 10H22.5V20H17Z',
'overwrite':'M12 2V11 M8.5 7.5L12 11L15.5 7.5|M1.5 14H22.5V21H1.5Z',
'pen':'M5 19L8 9L17 3L21 7L15 16Z M8 16L13 11 M14 6L18 10',
'text':'M4 7V4H20V7 M12 4V20 M8 20H16',
'box':'M3 5H21V19H3Z','ellipse':'M21 12A9 7 0 1 0 3 12A9 7 0 1 0 21 12',
'cube':'M12 2L21 7V17L12 22L3 17V7Z M3 7L12 12L21 7M12 12V22',
'refresh':'M20 10A8 8 0 1 0 20 16 M20 4V10H14',
'camera':'M3 7H8L10 4H14L16 7H21V20H3Z M16 13A4 4 0 1 0 8 13A4 4 0 1 0 16 13',
'lock':'M6 11H18V21H6Z M8 11V7A4 4 0 0 1 16 7V11',
'unlock':'M6 11H18V21H6Z M8 11V7A4 4 0 0 1 15.5 5',
'eye':'M2 12Q12 1 22 12Q12 23 2 12Z M15 12A3 3 0 1 0 9 12A3 3 0 1 0 15 12',
'eye_off':'M2 12Q12 1 22 12Q12 23 2 12Z M4 21L20 3',
'mic':'M9 5A3 3 0 0 1 15 5V11A3 3 0 0 1 9 11Z M5 10V11A7 7 0 0 0 19 11V10 M12 18V22 M8 22H16|M9 5A3 3 0 0 1 15 5V11A3 3 0 0 1 9 11Z',
'speaker':'M3 9H7L12 4V20L7 15H3Z M16 8Q19 12 16 16 M19 5Q24 12 19 19',
'speaker_off':'M3 9H7L12 4V20L7 15H3Z M16 9L22 15 M22 9L16 15',
'solo':'M17 6Q15 3 11 3Q6 4 7 8Q8 11 12 12Q17 13 17 17Q15 21 11 21Q7 21 6 18',
'trash':'M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17',
'razor_all':'M12 2V22|M2 7H9.5V17H2Z M14.5 7H22V17H14.5Z',
'ripple_delete':'M3 7L10 17 M10 7L3 17 M22 12H14 M17 9L14 12L17 15',
'media':'M3 4H21V20H3Z M8 4V20 M16 4V20 M3 9H8 M3 15H8 M16 9H21 M16 15H21',
'music':'M9 18V5L20 3V16 M9 18A3 3 0 1 1 3 18A3 3 0 1 1 9 18 M20 16A3 3 0 1 1 14 16A3 3 0 1 1 20 16',
'captions':'M3 5H21V19H3Z M10 10Q6 8 6 12Q6 16 10 14 M18 10Q14 8 14 12Q14 16 18 14',
'transition':'M3 5H14V19H3Z M10 5H21V19H10Z',
'filters':'M15 9A5.5 5.5 0 1 1 4 9A5.5 5.5 0 1 1 15 9 M20 9A5.5 5.5 0 1 1 9 9 M17.5 15A5.5 5.5 0 1 1 6.5 15',
'grid':'M4 4H10V10H4Z M14 4H20V10H14Z M4 14H10V20H4Z M14 14H20V20H14Z',
'list':'M4 6H20 M4 12H20 M4 18H20',
'home':'M3 11L12 3L21 11 M6 9V21H18V9',
'folder':'M3 6H10L12 9H21V20H3Z',
'gear':'M16 12A4 4 0 1 0 8 12A4 4 0 1 0 16 12 M12 2V6 M12 18V22 M2 12H6 M18 12H22 M5 5L8 8 M16 16L19 19 M19 5L16 8 M8 16L5 19',
'book':'M12 6Q8 3 3 4V19Q8 18 12 21Q16 18 21 19V4Q16 3 12 6Z M12 6V21',
'undo':'M4 9H15A5 5 0 0 1 15 19H9 M8 5L4 9L8 13','redo':'M20 9H9A5 5 0 0 0 9 19H15 M16 5L20 9L16 13',
'fit_clip':'M3 5V19 M21 5V19 M7 9H17V15H7Z','rows':'M4 5H20 M4 12H20 M4 19H20 M8 3L10 5L8 7L6 5Z M15 10L17 12L15 14L13 12Z','maximize':'M4 10V4H10 M20 14V20H14 M4 4L10 10 M20 20L14 14','restore':'M10 4V10H4 M14 20V14H20 M10 10L4 4 M14 14L20 20','collapse':'M4 5V19 M20 12H9 M13 7L8 12L13 17','float':'M4 8H15V20H4Z M9 8V4H20V15H15','close':'M6 6L18 18 M18 6L6 18',
'more':'M4 11V13 M12 11V13 M20 11V13',
'star':'M12 2L15 9L22 12L15 15L12 22L9 15L2 12L9 9Z',
}

@lru_cache(None)

def drawing(name,line='#e2def6',fill='#9d7cf0',width=1.75):
    """The part after | is a filled shape. It stands for clips."""
    strokes,_,solid=PATHS[name].partition('|')
    body=(f'<path d="{solid}" fill="{fill}" stroke="{line if width<3 else fill}" stroke-linejoin="round" stroke-width="{1.2 if width<3 else width}"/>' if solid else '')
    return body+f'<path d="{strokes}" fill="none" stroke="{line}" stroke-linecap="round" stroke-linejoin="round" stroke-width="{width}"/>'
def picture(body,size):
    pm=QPixmap(size,size);pm.fill(Qt.transparent);painter=QPainter(pm)
    QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'.encode())).render(painter);painter.end();return pm
@lru_cache(None)
def icon(name):return QIcon(picture(drawing(name),56))
@lru_cache(None)
def cursor(name):
    """The tool itself as the mouse pointer, with a dark edge so it shows on every clip colour."""
    return QCursor(picture(drawing(name,'#0c0d14','#0c0d14',4.2)+drawing(name,'#ffffff'),26),13,13)

def tool(name,title,fn,checked=None):
    b=QPushButton()
    b.setObjectName('glyph')
    b.setToolTip(title);b.setAccessibleName(title)
    b.setCursor(Qt.PointingHandCursor);b.setFixedSize(27,25)
    b.setIcon(icon(name));b.setIconSize(QSize(18,18))
    if checked is not None:b.setCheckable(True);b.setChecked(checked)
    b.clicked.connect(lambda:fn())
    return b
