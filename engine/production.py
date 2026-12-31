"""The working plan of one agent: goal, steps, reviews and the limits the person has set. It holds only what the agent
reported and what the app measured. There are no scores, and nothing is filled in on behalf of the agent."""
import time
from .activity import clean

MODES={'Eco':dict(width=360,about='Small previews. Easiest on battery and heat.'),'Balanced':dict(width=540,about='Previews at medium size.'),'Quality':dict(width=1280,about='Large previews for details. Slower.')}
STATES=('open','doing','done','skipped');KINDS=('framing','timing','text','sound','color','motion','continuity','other')
def words(v,n,what):
    v=clean(v,n) if isinstance(v,str) else ''
    if not v:raise ValueError(what+' is missing.')
    return v
class Production:
    def __init__(self,mode='Balanced',rounds=3,minutes=30):
        self.mode=mode if mode in MODES else 'Balanced';self.rounds=max(0,min(10,int(rounds)));self.minutes=max(1,min(240,int(minutes)));self.clear()
    def clear(self):self.state='none';self.goal=self.who='';self.steps=[];self.reviews=[];self.started=self.ended=None;self.edits=0;self.extra=0
    def running(self):return self.state=='running'
    def used(self):return 0. if self.started is None else ((self.ended or time.time())-self.started)/60
    def left(self):return max(0.,self.minutes+self.extra-self.used())
    def round(self):return sum(r['verdict']=='revise' for r in self.reviews)
    def start(self,who,goal,steps):
        if self.running():raise ValueError(f'{self.who} is already working on: {self.goal}. Finish it first.')
        if not isinstance(steps,list) or not 1<=len(steps)<=30:raise ValueError('Give a plan of 1 to 30 steps, each one short sentence.')
        goal=words(goal,300,'The goal');steps=[dict(text=words(s,160,'A step'),state='open',note='') for s in steps];self.clear();self.who,self.goal,self.steps=who,goal,steps;self.state='running';self.started=time.time()
    def need(self):
        if not self.running():raise ValueError('No production is running. Use action start with a goal and steps.')
    def step(self,n,state,note=''):
        self.need()
        if type(n)!=int or not 1<=n<=len(self.steps):raise ValueError(f'Steps go from 1 to {len(self.steps)}.')
        if state not in STATES:raise ValueError('A step is '+', '.join(STATES)+'.')
        if state=='doing':
            for s in self.steps:
                if s['state']=='doing':s['state']='open'
        self.steps[n-1]|=dict(state=state,note=clean(note,160))
    def guard(self):
        """Edits stop at the limit of the person. Saving and exporting still work."""
        if self.running() and not self.left():raise ValueError(f'The time budget of {self.minutes+self.extra} minutes is used up. Save or export what is there and finish, or ask the user for more time in the AI Director.')
    def review(self,p,findings,verdict,note=''):
        """One look at the result. Every finding names its frame, and the items it is about when there are any."""
        from .project import end
        from .timing import rate
        self.need()
        if verdict not in ('revise','accept'):raise ValueError('verdict is revise or accept.')
        if not isinstance(findings,list) or len(findings)>40:raise ValueError('Give up to 40 findings.')
        known={v['id'] for k in ('clips','layers','tones') for v in p.get(k,[]) if 'id' in v};rows=[]
        for f in findings:
            if not isinstance(f,dict) or set(f)-{'at','ids','kind','problem','fix'}:raise ValueError('A finding has at (frame), ids, kind, problem and fix.')
            if type(f.get('at'))!=int or not 0<=f['at']<=max(0,end(p)):raise ValueError(f'at is a frame from 0 to {end(p)}.')
            ids=f.get('ids',[])
            if not isinstance(ids,list) or not all(isinstance(i,str) and i in known for i in ids):raise ValueError('ids must be clips, layers or tones of this project.')
            if f.get('kind','other') not in KINDS:raise ValueError('kind is '+', '.join(KINDS)+'.')
            rows.append(dict(at=f['at'],seconds=round(f['at']/rate(p),2),ids=ids[:20],kind=f.get('kind','other'),problem=words(f.get('problem'),240,'problem'),fix=clean(f.get('fix',''),240)))
        if verdict=='revise':
            if not rows:raise ValueError('Name at least one finding to revise.')
            if self.round()>=self.rounds:raise ValueError(f'The user allows {self.rounds} revision rounds, and they are used. Accept the result with the open findings, save it and finish.')
        self.reviews.append(dict(minute=round(self.used(),1),findings=rows,verdict=verdict,note=clean(note,300)))
    def finish(self,note=''):self.need();self.state='finished';self.ended=time.time();self.note=clean(note,300)
    def cancel(self):
        if self.running():self.state='cancelled';self.ended=time.time()
    def text(self):
        return dict(state=self.state,goal=self.goal,who=self.who,steps=self.steps,reviews=self.reviews,limits=dict(mode=self.mode,preview_width=MODES[self.mode]['width'],revision_rounds=self.rounds,rounds_left=max(0,self.rounds-self.round()),minutes=self.minutes+self.extra,minutes_left=round(self.left(),1)),measured=dict(minutes=round(self.used(),1),edits=self.edits))
