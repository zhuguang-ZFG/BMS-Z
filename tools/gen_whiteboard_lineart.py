"""Original editable technical line art for the approved three-scene strategy.

Only stage-two source artwork. No pixel annotations, reveal preview or video.
SVG is authoritative; PNG is rendered from it for the whiteboard skill.
"""
from pathlib import Path
import math

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/whiteboard/reference-labs'
INK, BLUE, ORANGE = '#414347', '#547f9b', '#c88d4c'


class Drawing:
    def __init__(self, title):
        self.items = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080"><title>{title}</title>',
                      '<rect width="1920" height="1080" fill="#F5EBD7"/>',
                      '<g fill="none" stroke="#414347" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">']

    def path(self, d, color=INK, width=5, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ''
        self.items.append(f'<path d="{d}" stroke="{color}" stroke-width="{width}"{extra}/>')

    def line(self, x1, y1, x2, y2, color=INK, width=5):
        self.path(f'M{x1},{y1} Q{(x1+x2)/2+1.3},{(y1+y2)/2-1.1} {x2},{y2}',color,width)

    def box(self,x,y,w,h,color=INK,r=16):
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" stroke="{color}"/>')

    def circle(self,x,y,r,color=INK,fill='none'):
        self.items.append(f'<circle cx="{x}" cy="{y}" r="{r}" stroke="{color}" fill="{fill}"/>')

    def arrow(self,x1,y1,x2,y2,color=BLUE,dash=None):
        self.path(f'M{x1},{y1} L{x2},{y2}',color,4,dash)
        a=math.atan2(y2-y1,x2-x1)
        for off in (-.48,.48):
            self.line(x2,y2,x2-21*math.cos(a+off),y2-21*math.sin(a+off),color,4)

    def wave(self,x,y,w,h,color=BLUE,cycles=2):
        pts=[(x+w*i/120,y-h*math.sin(i/120*2*math.pi*cycles)) for i in range(121)]
        self.path('M'+' L'.join(f'{a:.2f},{b:.2f}' for a,b in pts),color,5)

    def cell(self,x,y,w=130,h=210):
        self.box(x,y,w,h,r=18)
        self.path(f'M{x+w*.3},{y} v-15 h{w*.4} v15')
        for k in range(3):
            self.line(x+25,y+h-35-k*43,x+w-25,y+h-35-k*43,BLUE,11)

    def switch(self,x,y,closed=False):
        self.circle(x,y,7)
        self.circle(x+95,y,7)
        self.line(x,y,x+95,y if closed else y-42)

    def save(self,name):
        (OUT/f'{name}.svg').write_text('\n'.join(self.items+['</g></svg>'])+'\n',encoding='utf-8')


def probe():
    d=Drawing('探头接入改变节点，补偿匹配只纠正显示关系')
    # Upper circuit: source, source impedance, node and scope input.
    d.circle(180,400,65)
    d.wave(137,400,86,22)
    d.line(245,400,350,400)
    d.box(350,375,120,50,r=3)
    d.line(470,400,730,400)
    d.circle(620,400,7,INK,INK)
    # Physical probe silhouette with clear tip at node.
    d.path('M620,400 L690,330 L735,365 L670,425 Z',BLUE)
    d.path('M715,342 C840,185 1050,235 1160,350',BLUE)
    d.box(1160,250,480,310,r=22)
    d.box(1195,280,360,220,r=8)
    d.wave(1220,390,310,45)
    d.circle(1595,320,15)
    d.circle(1595,390,15)
    d.line(1220,585,1580,585)
    # Source unloaded waveform / loaded node / indicated waveform comparison.
    d.wave(140,785,300,65,INK)
    d.arrow(470,785,570,785)
    d.wave(610,785,300,42,ORANGE)
    d.arrow(945,785,1045,785)
    d.wave(1090,785,300,42,BLUE)
    d.path('M645,480 C650,590 765,595 765,675',ORANGE,4)
    d.path('M1390,590 C1390,635 1240,635 1240,675',BLUE,4)
    # Compensation adjustment is a separate visual object, not load removal.
    d.circle(1600,785,54)
    d.line(1570,810,1630,760,ORANGE,8)
    d.save('scene-01-probe')


def limits():
    d=Drawing('同一电流请求同时满足电量、电压和温度约束')
    d.cell(150,410,145,230)
    # Three distinct condition icons, each connected to the joint decision.
    for x in (650,1020,1390):
        d.box(x-95,235,190,220,r=22)
    d.cell(603,280,95,130)
    # Voltage gauge.
    d.path('M975,390 A65,65 0 0 1 1105,390')
    d.line(1040,390,1085,340,BLUE)
    d.circle(1040,390,8,BLUE)
    # Thermometer, no textual labels.
    d.path('M1385,285 Q1405,265 1425,285 V365 A38,38 0 1 1 1385,365 Z')
    d.line(1405,310,1405,395,ORANGE,10)
    # Uncertainty contours beside each measured condition.
    for x in (650,1020,1390):
        d.path(f'M{x-70},490 Q{x},465 {x+70},490',ORANGE,3,'8 9')
        d.arrow(x,505,x,615,ORANGE)
    d.line(295,540,390,540,BLUE,9)
    d.path('M390,540 C430,540 430,700 500,700',BLUE,9)
    # One shared current path crosses all three gates; no sum of allowances.
    d.arrow(500,700,1610,700,BLUE)
    for x,h in ((650,130),(1020,90),(1390,160)):
        d.path(f'M{x-65},790 V{700-h} Q{x},{675-h} {x+65},{700-h} V790',INK,5)
    d.box(1645,625,125,150,r=12)
    d.path('M1670,700 l25,25 48,-58',BLUE,6)
    # Historical polarization decays; separate from the request path.
    d.path('M165,865 C210,810 235,810 275,860 C330,900 380,915 455,917',ORANGE,4)
    d.save('scene-02-sop')


def precharge():
    d=Drawing('预充支路和主回路分开，命令与独立反馈分开')
    d.cell(130,330,130,210)
    # Closed topology for illustrative power loop; main contact explicitly open.
    d.line(195,315,195,240)
    d.line(195,240,510,240)
    d.line(510,240,510,165)
    d.line(510,165,760,165)
    d.switch(760,165)
    d.line(855,165,1240,165)
    d.line(1240,165,1240,240)
    # Precharge bypass with resistor and its own open contact.
    d.line(510,240,510,365)
    d.line(510,365,620,365)
    d.box(620,338,130,54,r=3)
    d.line(750,365,845,365)
    d.switch(845,365)
    d.line(940,365,1240,365)
    d.line(1240,365,1240,240)
    d.line(1240,240,1550,240)
    d.line(1550,240,1550,385)
    d.line(1500,385,1600,385)
    d.line(1500,415,1600,415)
    d.line(1550,415,1550,575)
    d.line(1550,575,195,575)
    d.line(195,575,195,540)
    for x,y in ((510,240),(1240,240)):
        d.circle(x,y,7,INK,INK)
    # Command and independent auxiliary feedback, deliberately separate paths.
    d.box(620,745,180,130,r=12)
    for y in (770,800,830):
        d.line(643,y,670,y,BLUE,4)
    d.arrow(800,765,1120,765,BLUE)
    d.box(1135,715,170,150,r=12)
    d.switch(1170,795)
    d.arrow(1135,850,820,850,ORANGE,dash='10 9')
    # Adjacent timer and two separated confirmation symbols.
    d.circle(1450,790,65)
    d.line(1450,790,1450,745)
    d.line(1450,790,1485,810)
    d.path('M1605,775 l20,23 40,-52',BLUE,6)
    d.path('M1605,865 l20,23 40,-52',ORANGE,6)
    d.save('scene-03-precharge')


if __name__ == '__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    probe()
    limits()
    precharge()
    print('Three original SVG source drawings generated; no annotations or video.')
