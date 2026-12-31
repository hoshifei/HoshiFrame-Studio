"""The first minutes with HoshiFrame Studio: what to do first, and where things are. Nothing here needs an account or an AI."""
from widgets import *
from icons import icon

class Card(QPushButton):
    """A way to begin, as one large button."""
    def __init__(self,glyph,title,text,fn):
        super().__init__();self.setObjectName('start');self.setCursor(Qt.PointingHandCursor);self.setAccessibleName(title);self.setAccessibleDescription(text);self.clicked.connect(lambda:fn());self.setFixedHeight(124);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        sign=QLabel();sign.setPixmap(icon(glyph).pixmap(26,26));head=QLabel(title);head.setObjectName('section');body=QLabel(text);body.setObjectName('muted');body.setWordWrap(True);l=QVBoxLayout(self);l.setContentsMargins(14,10,14,10);l.setSpacing(4)
        for w in (sign,head,body):w.setAttribute(Qt.WA_TransparentForMouseEvents);l.addWidget(w)
        l.addStretch(1)
class Begin(QWidget):
    """Shown on the start page while there is no project yet."""
    def __init__(self,home):
        super().__init__();self.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Fixed);l=QHBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(12)
        def make(page=None,then=None):
            def go():
                home.create();e=home.live.editor
                if e and page:e.switch_page(page)
                if e and then:then(e)
            return go
        for c in (Card('media','Edit a video','Import clips, cut them on the timeline, add sound and titles, and export an MP4.',make()),
                  Card('star','Make graphics or 3D','Start with a ready scene, title or chart from the asset library and change it.',make('Creative Coding',lambda e:e.panels.open(e.assets_dock))),
                  Card('book','Look at the first steps','A short guide to the editor, the important keys and working with an AI agent.',lambda:Steps(home).exec())):l.addWidget(c,1)
PAGES=(('Edit a video',(('Bring in media','Drop files into the Media panel, or press <b>Ctrl+I</b>. Your files stay where they are.'),('Place clips','Drag them to the timeline. Two clicks on a clip in the panel open it as a source, where <b>I</b> and <b>O</b> choose a part.'),('Cut','Press <b>C</b> for the blade and click, or press <b>Ctrl+K</b> to cut at the playhead. <b>V</b> returns to the arrow.'),('Tidy up','<b>Delete</b> leaves a gap. <b>Shift+Delete</b> closes it. <b>S</b> turns snapping on and off.'),('Watch','<b>Space</b> plays. <b>J K L</b> play backward, stop and play forward.'),('Export','<b>Ctrl+M</b> makes an MP4. Nothing is uploaded.'))),
 ('Create',(('Asset library','Assets in the bar on top holds graphics, scenes, titles, effects, materials and sounds. Drag one to the timeline, or press Values… to change its text and colors first.'),('Graphics and 3D','The workspace Creative Coding shows the text of a graphic, a scene or a shader beside its live picture. You can also move things with the mouse and never read the text.'),('Keep your work','More → Save the selected layer… puts your own graphic into the library for every project.'))),
 ('Find things',(('Every key','Edit → Keyboard shortcuts… lists all keys and lets you change them.'),('Workspaces','Essential, Professional and the list beside them arrange the panels for a task. Window → Reset workspace layout brings a tidy layout back.'),('Lost files','Right-click a missing file in the Media panel and choose Relink.'),('Take it with you','File → Collect project and files… copies the project with all media and fonts into one folder.'),('Safety','The project saves itself, and File → Checkpoints… keeps earlier versions.'))),
 ('AI agents (optional)',(('What it is','A program such as Claude or Codex on this computer can edit the open project with you. HoshiFrame works completely without it, has no AI account and sends nothing away by itself.'),('Connect','Agent → Assistant Settings… turns the local connection on and shows the line to add to your agent. It does not change the settings of other programs by itself.'),('Stay in control','The same page pauses, limits or ends the access. Every edit of an agent can be undone with <b>Ctrl+Z</b> and appears in the panel Live agents.'))))
class Steps(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle('First steps');self.resize(720,520);tabs=QTabWidget();tabs.setAccessibleName('Topics')
        for title,rows in PAGES:
            page=QWidget();l=QVBoxLayout(page);l.setContentsMargins(18,14,18,14);l.setSpacing(12)
            for n,(head,text) in enumerate(rows,1):
                w=QLabel(f"<span style='font-size:14px'><b>{n}.&nbsp; {head}</b></span><br><span style='color:#b9b7d2'>{text}</span>");w.setWordWrap(True);w.setTextFormat(Qt.RichText);l.addWidget(w)
            l.addStretch(1);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.setWidget(page);tabs.addTab(scroll,title)
        l=QVBoxLayout(self);l.addWidget(tabs);done=btn('Close',self.accept,'primary');done.setDefault(True);l.addWidget(box(None,done));self.tabs=tabs
