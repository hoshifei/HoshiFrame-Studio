"""Find the scenes of a clip, look at them, then mark or split."""
from widgets import *
import services
from engine import scenes
from engine.project import end
from engine.timing import rate

class Scenes(QDialog):
    def __init__(self,e):
        super().__init__(e);self.e=e;self.data=self.clip=None;self.job=None;self.found=[];self.setWindowTitle('Find scenes');form=QFormLayout(self);form.setContentsMargins(20,16,20,16)
        self.sure=QSlider(Qt.Horizontal);self.sure.setRange(1,100);self.sure.setValue(50);self.sure.setToolTip('Higher finds weaker cuts too');self.least=QDoubleSpinBox(minimum=0,maximum=60,value=.5,singleStep=.1,suffix=' s')
        self.list=QListWidget();self.list.setAccessibleName('Found scenes');self.list.setMinimumSize(340,180);self.list.itemClicked.connect(self.show_cut);self.list.itemActivated.connect(self.show_cut)
        self.note=QLabel('Select one video clip. Hard cuts are found. Slow dissolves are not.');self.note.setWordWrap(True);self.go=btn('Find scenes',self.search,'primary');self.mark=btn('Add markers',self.markers);self.cut=btn('Split the clip',self.split)
        form.addRow('Sensitivity',self.sure);form.addRow('Shortest scene',self.least);form.addRow(self.list);form.addRow(self.note);form.addRow(box(self.go,None,self.mark,self.cut,btn('Close',self.reject)))
        self.sure.valueChanged.connect(self.fill);self.least.valueChanged.connect(self.fill);self.finished.connect(lambda _:self.stop());self.fill()
    def search(self):
        c=self.e.current()
        if not c:return self.note.setText('Select one video clip first.')
        try:self.job=services.start_scenes(self.e,c['id'],done=self.done)
        except ValueError as exc:return self.note.setText(str(exc))
        self.clip=dict(c);self.data=None;self.fill();self.go.setEnabled(False);self.note.setText('Comparing pictures. Progress shows at the bottom of the window.')
    def done(self,job):
        if job is not self.job:return
        self.job=None;self.go.setEnabled(True)
        if job.state=='finished' and job.result:self.data=job.result;self.fill()
        else:self.note.setText(job.error or 'Cancelled.')
    def now(self):
        """The clip as it was when it was searched, or None after a change."""
        c=next((c for c in self.e.p['clips'] if self.clip and c['id']==self.clip['id']),None);return c if c and all(c.get(k)==self.clip.get(k) for k in ('media','start','length','at','timing')) else None
    def fill(self,*_):
        self.found=[];self.list.clear()
        if self.data:
            c=self.now()
            if not c:self.note.setText('The clip changed. Find its scenes again.')
            else:
                self.found=scenes.cuts(self.e.p,c['id'],self.data,self.sure.value(),self.least.value());fps=rate(self.e.p)
                for n,v in enumerate(self.found,2):i=QListWidgetItem(f"Scene {n}   •   {v['at']/fps:.2f} s   •   change {v['change']:.0f}");i.setData(Qt.UserRole,v['at']);self.list.addItem(i)
                self.note.setText(f'{len(self.found)+1} scenes. Click one to see it. The slider changes the result at once.' if self.found else 'No cut was found. Try a higher sensitivity.')
        self.mark.setEnabled(bool(self.found));self.cut.setEnabled(bool(self.found))
    def show_cut(self,item):self.e.seek(item.data(Qt.UserRole));self.e.timeline.reveal(self.e.f)
    def markers(self):
        if self.now() and self.e.apply([dict(action='marker',at=v['at']) for v in self.found if v['at'] not in {m if type(m)==int else m.get('at') for m in self.e.p['markers']}]):self.note.setText(f'{len(self.found)} markers were added.')
    def split(self):
        c=self.now()
        if not c:return self.fill()
        if self.e.apply(scenes.splits(c,self.found)):self.data=None;n=len(self.found);self.fill();self.note.setText(f'The clip was split at {n} cuts. Undo joins it again.')
    def stop(self):
        if self.job:
            from work import jobs
            jobs().stop(self.job);self.job=None
