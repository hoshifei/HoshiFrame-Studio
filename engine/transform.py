"""Clip geometry shared by preview, export, on-screen handles and MCP edits.

Every value is optional on a clip, so projects written by older versions keep
their defaults. Positions are sequence pixels measured from the frame center,
scales, crops and anchors are percentages and rotation is clockwise degrees.
"""
import math

FIELDS={'x':(-20000,20000,0),'y':(-20000,20000,0),'scale_x':(1,1000,100),'scale_y':(1,1000,100),
        'anchor_x':(-100,200,50),'anchor_y':(-100,200,50),
        'crop_left':(0,100,0),'crop_right':(0,100,0),'crop_top':(0,100,0),'crop_bottom':(0,100,0)}
SHARED={'scale':(1,1000,100),'rotation':(-3600,3600,0),'opacity':(0,100,100)}
ALL=SHARED|FIELDS
FITS=('fit','fill','original')
KEYABLE=tuple(ALL)
GEOMETRY=tuple(k for k in ALL if k!='opacity')

def number(value,low,high):
    return type(value) in (int,float) and math.isfinite(value) and low<=value<=high

def validate(c):
    for key,(low,high,default) in FIELDS.items():
        if key in c and not number(c[key],low,high):
            raise ValueError(f'{key.replace("_"," ").title()} must be between {low} and {high}.')
    if c.get('fit','fit') not in FITS:raise ValueError('Frame fit must be fit, fill or original.')
    if type(c.get('uniform',True))!=bool:raise ValueError('Uniform scale must be on or off.')
    if c.get('crop_left',0)+c.get('crop_right',0)>=100 or c.get('crop_top',0)+c.get('crop_bottom',0)>=100:
        raise ValueError('Opposite crops must leave some of the picture visible.')

def reset(c):
    for key in (*FIELDS,'fit','uniform'):c.pop(key,None)
    for key,(_,_,default) in SHARED.items():c[key]=default
    for key in KEYABLE:c.get('keys',{}).pop(key,None)

class Placement:
    """Maps normalized picture coordinates to sequence pixels."""
    def __init__(self,p,c,width,height):
        w,h=p['w'],p['h']
        get=lambda k:c.get(k,ALL[k][2])
        mode=c.get('fit','fit')
        ratio=1 if mode=='original' else (max if mode=='fill' else min)(w/width,h/height)
        self.width,self.height=width*ratio,height*ratio
        self.sx=get('scale')*get('scale_x')/10000
        self.sy=get('scale')*get('scale_y')/10000
        self.ax,self.ay=get('anchor_x')/100,get('anchor_y')/100
        self.px=w/2+get('x')+(self.ax-.5)*self.width
        self.py=h/2+get('y')+(self.ay-.5)*self.height
        self.rotation=get('rotation')
        # Opposite animated crops may briefly cross. Keep a sliver instead of failing.
        self.left,self.top=min(.999,get('crop_left')/100),min(.999,get('crop_top')/100)
        self.right=max(self.left+.001,1-get('crop_right')/100)
        self.bottom=max(self.top+.001,1-get('crop_bottom')/100)
        angle=math.radians(self.rotation)
        self.cos,self.sin=math.cos(angle),math.sin(angle)
    def point(self,u,v):
        dx=(u-self.ax)*self.width*self.sx
        dy=(v-self.ay)*self.height*self.sy
        return self.px+self.cos*dx-self.sin*dy,self.py+self.sin*dx+self.cos*dy
    def corners(self):
        return [self.point(u,v) for u,v in ((self.left,self.top),(self.right,self.top),(self.right,self.bottom),(self.left,self.bottom))]
