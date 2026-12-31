from widgets import *
from engine.effects import NAMES,scopes

class Effects(QWidget):
    def __init__(self,e):
        super().__init__()
        self.e=e
        self.list=QListWidget()
        self.list.setMaximumHeight(130)
        self.search=QLineEdit(placeholderText='Find an effect or transition')
        self.available=QComboBox()
        self.available.addItems(NAMES)
        self.search.textChanged.connect(self.filter)
        self.amount=QSpinBox(minimum=0,maximum=100)
        self.amount.setKeyboardTracking(False)
        self.amount.valueChanged.connect(lambda v:self.change('amount',v))
        self.list.currentRowChanged.connect(self.select)
        self.unit=QLabel('Amount %')
        l=QVBoxLayout(self)
        for w in [self.search,box(self.available,btn('+',self.add)),self.list,box(self.unit,self.amount),box(btn('↑',lambda:self.change('move',-1)),btn('↓',lambda:self.change('move',1)),btn('On/off',lambda:self.change('toggle')),btn('−',lambda:self.change('delete')))]:l.addWidget(w)
    def filter(self,q):
        self.available.clear()
        self.available.addItems([n for n in NAMES if q.lower() in n.lower()])
    def items(self):
        import copy
        return copy.deepcopy((self.e.current() or {}).get('effects',[]))
    def reload(self,row=0):
        self.list.clear()
        for item in self.items():
            self.list.addItem(('●  ' if item['enabled'] else '○  ')+item['name']+'   '+str(item['amount']))
        self.list.setCurrentRow(row)
        self.select(self.list.currentRow())
    def select(self,i):
        items=self.items()
        active=0<=i<len(items)
        self.amount.setEnabled(active)
        if active:
            self.amount.blockSignals(True);self.amount.setValue(items[i]['amount']);self.amount.blockSignals(False)
            self.unit.setText('Frames' if items[i]['name'].endswith(' in') else 'Amount %')
    def add(self):
        name=self.available.currentText()
        if not name:return
        items=self.items()+[dict(name=name,amount=15 if name.endswith(' in') else 65,enabled=True)]
        self.e.op('effects',items=items);self.reload(len(items)-1)
    def change(self,action,n=0):
        items=self.items()
        i=self.list.currentRow()
        if not 0<=i<len(items):return
        if action=='delete':items.pop(i);i=max(0,i-1)
        elif action=='move':
            if not 0<=i+n<len(items):return
            items.insert(i+n,items.pop(i));i+=n
        elif action=='toggle':items[i]['enabled']=not items[i]['enabled']
        else:items[i]['amount']=n
        self.e.op('effects',items=items);self.reload(i)

