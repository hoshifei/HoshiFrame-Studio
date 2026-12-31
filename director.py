"""AI Director. Shows the real assistant connection. It contains no built-in model and makes no edits itself."""
import ast
from widgets import *
from engine.production import Production,MODES

def catalog():
    """Tool names and descriptions read from the MCP server source, so this list cannot drift."""
    from bridge.desk import TOOLS
    tree=ast.parse(Path(__file__).with_name('agent.py').read_text(encoding='utf-8'));out=[]
    for f in tree.body:
        if isinstance(f,ast.FunctionDef) and any('server.tool' in ast.unparse(d) for d in f.decorator_list):
            out.append((f.name,ast.get_docstring(f) or '',any(k in ast.unparse(f) for k in tuple(f"ask('{n}'" for n,v in TOOLS.items() if v[0]=='edit'))))
    return out

class Director(QWidget):
    def __init__(self,e):
        super().__init__();self.e=e;l=QVBoxLayout(self);l.setContentsMargins(10,8,10,8);l.setSpacing(7)
        self.state=QLabel();self.state.setObjectName('section');self.detail=QLabel();self.detail.setWordWrap(True);self.detail.setObjectName('muted')
        about=QLabel('Connect an MCP assistant such as Claude Code or Codex to this project. It reads the timeline and proposes edits through the same checked edit engine you use. HoshiFrame Studio has no built-in AI model.')
        self.about=about;about.setWordWrap(True);about.setObjectName('muted')
        self.stop=btn('End session',lambda:(e.live.enable('Off'),self.refresh()))
        self.undo=btn('Undo last change',e.undo)
        s=e.settings;self.work=Production(s.value('director_mode017','Balanced'),s.value('director_rounds017',3,int),s.value('director_minutes017',30,int))
        self.goal=QLabel();self.goal.setWordWrap(True);self.goal.setTextFormat(Qt.PlainText);self.plan=QListWidget();self.plan.setAccessibleName('Plan and reviews');self.plan.setMinimumHeight(90);self.plan.itemActivated.connect(self.jump);self.plan.itemClicked.connect(self.jump)
        self.mode=QComboBox()
        for k,v in MODES.items():self.mode.addItem(k);self.mode.setItemData(self.mode.count()-1,v['about'],Qt.ToolTipRole)
        self.mode.setCurrentText(self.work.mode);self.mode.setToolTip('Largest preview an assistant may render while it works. The export is never affected.')
        self.rounds=QSpinBox(minimum=0,maximum=10,value=self.work.rounds,suffix=' revisions');self.rounds.setToolTip('How often the assistant may look at its result and change it again');self.minutes=QSpinBox(minimum=1,maximum=240,value=self.work.minutes,suffix=' min');self.minutes.setToolTip('After this time the assistant can no longer edit, only save and export')
        for w in (self.mode,self.rounds,self.minutes):w.setMinimumWidth(60)
        self.mode.activated.connect(lambda _:self.limits());self.rounds.valueChanged.connect(lambda _:self.limits());self.minutes.valueChanged.connect(lambda _:self.limits());self.halt=btn('Cancel this work',self.cancel);self.halt.setToolTip('Stops the plan and pauses the assistant. Everything done so far stays and can be undone.')
        self.activity=QListWidget();self.activity.setAccessibleName('Assistant activity');self.activity.setMinimumHeight(70)
        self.tools=QTreeWidget();self.tools.setHeaderLabels(['Available tool','Access']);self.tools.setRootIsDecorated(False);self.tools.setMinimumHeight(90)
        for name,doc,writes in catalog():
            i=QTreeWidgetItem(self.tools,[name.replace('_',' ').capitalize(),'Edit' if writes else 'Read']);i.setToolTip(0,name+'\n\n'+doc)
        self.tools.setColumnWidth(0,220)
        for w in (self.state,self.detail,btn('Access…',e.permissions,'primary'),self.stop,self.goal,self.plan,self.mode,box(self.rounds,self.minutes),self.halt,about,QLabel('Activity in this session'),self.activity,self.undo,btn('Captions…',e.speech),QLabel('What a connected assistant can do'),self.tools):
            if isinstance(w,QWidget) and w.layout():w.layout().setContentsMargins(0,0,0,0)
            if isinstance(w,QLabel):w.setWordWrap(True)
            l.addWidget(w)
        for w in (self.undo,self.halt,self.stop,self.rounds,self.minutes,self.mode,self.plan,self.activity,self.tools):w.setSizePolicy(QSizePolicy.Ignored,w.sizePolicy().verticalPolicy())
        l.setStretchFactor(self.plan,3);l.setStretchFactor(self.activity,2);l.setStretchFactor(self.tools,3)
        self.timer=QTimer(self);self.timer.timeout.connect(lambda:self.isVisible() and self.refresh());self.timer.start(1000);self.rows=None
    def showEvent(self,ev):self.refresh();super().showEvent(ev)
    def limits(self):
        w=self.work;w.mode=self.mode.currentText();w.rounds=self.rounds.value();w.minutes=self.minutes.value();s=self.e.settings
        for k,v in (('mode',w.mode),('rounds',w.rounds),('minutes',w.minutes)):s.setValue(f'director_{k}017',v)
        self.show_plan()
    def cancel(self):self.work.cancel();self.e.live.pause(True);self.e.notify('The work is cancelled and the assistant is paused. Continue it in the Live agents panel.');self.refresh()
    def jump(self,item):
        f=item.data(Qt.UserRole)
        if f:
            self.e.seek(f['at']);i=next((i for i in f['ids'] if any(c['id']==i for c in self.e.p['clips'])),None)
            if i:self.e.select(i)
            self.e.timeline.reveal(f['at'])
    def show_plan(self):
        w=self.work;run=w.running();rows=[({'open':'○','doing':'▶','done':'✓','skipped':'–'}[s['state']]+'  '+s['text']+(f"   ({s['note']})" if s['note'] else ''),None) for s in w.steps]
        for n,r in enumerate(w.reviews,1):
            rows.append((f"Review {n}, after {r['minute']:g} min: "+('changes needed' if r['verdict']=='revise' else 'accepted')+(f". {r['note']}" if r['note'] else ''),None));rows+=[(f"      {f['seconds']:.2f} s   {f['kind']}: {f['problem']}"+(f"   →   {f['fix']}" if f['fix'] else ''),f) for f in r['findings']]
        head='' if w.state=='none' else f"{w.who}: {w.goal}\n"+{'running':f'Working, {w.used():.0f} of {w.minutes+w.extra} minutes, {w.edits} edits, {w.round()} of {w.rounds} revisions used','finished':f'Finished after {w.used():.0f} minutes and {w.edits} edits','cancelled':'Cancelled by you'}[w.state]
        self.goal.setText(head or 'An assistant can show its plan, its reviews and its progress here. You set the limits below.');self.halt.setEnabled(run);self.plan.setVisible(bool(rows));self.about.setVisible(not rows)
        if rows!=getattr(self,'shown_plan',None):
            self.shown_plan=rows;self.plan.clear()
            for text,f in rows:
                i=QListWidgetItem(text);i.setData(Qt.UserRole,f);self.plan.addItem(i)
                if f:i.setToolTip('Click to go to this frame')
    def refresh(self):
        self.show_plan()
        live=self.e.live;clients=live.active() if live.mode!='Off' else []
        self.state.setText({'Off':'No assistant session','Read':'Read-only session','Edit':'Editing session'}[live.mode]+('   •   paused' if live.held else '')+(f'   •   {len(clients)} connected' if clients else '   •   Waiting for an assistant' if live.mode!='Off' else ''))
        self.detail.setText('Access is off. Press Access to start a session.' if live.mode=='Off' else f'Timeline revision {live.revision}. '+('You approve every edit before it is applied.' if live.review else 'Edits apply without asking. Each one can be undone.'))
        self.stop.setEnabled(live.mode!='Off');self.undo.setEnabled(bool(self.e.history))
        rows=[f"Revision {h['revision']}   {h['source']}   {h['total']} clip(s) changed" for h in live.history if h['source'].startswith('MCP')]+live.log[-60:]
        if rows!=self.rows:
            self.rows=rows;self.activity.clear();self.activity.addItems(rows[::-1] or ['Nothing yet'])
