"""Time-driven experiment context and glyph-traced handwriting for the review cut."""
from __future__ import annotations

import math
import json
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from video.common import font as media_font, font_source

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT/'tmp/srt-whiteboard-animation/scripts/stream_render.py'
FONT, FONT_INDEX = font_source('handwriting')
RC_REPORT = ROOT/'bms-book/assets/evidence/identifiability-report.json'
OPAMP_CONFIG = ROOT/'analog/assets/labs/opamp-limits/config.json'
OPAMP_REPORT = ROOT/'analog/assets/labs/opamp-limits/report.json'
DRAW_TIMING = ROOT/'assets/whiteboard/reference-labs-02/review/polish/drawing-timing.json'
PAPER = (245,235,215)
INK = (47,58,61)
BLUE = (67,115,137)
ORANGE = (184,120,48)
MUTED = (126,126,113)
LIGHT = (216,205,181)
HEADINGS = (
    ('短窗：两条曲线挨得很近','对照：只改变电阻','先锁定，再预测','长窗：拿独立数据验证','调过参数，就另留数据'),
    ('小信号：扫频看变化','频率固定：增大输入','频率固定：降低输入','平顶波形：另查使用条件','把波形线索交给实测'),
)
WORDS = (('短窗难分','电阻翻倍','先锁参数','独立验证','另留数据'),
         ('小信号扫频','增大输入','降低输入','检查摆幅','实测确认'))


@lru_cache(maxsize=256)
def label(text,size=34,color=INK):
    font = media_font('bold',size)
    box = font.getbbox(text)
    im = Image.new('RGBA',(box[2]-box[0]+8,box[3]-box[1]+8))
    ImageDraw.Draw(im).text((4-box[0],4-box[1]),text,font=font,fill=(*color,255))
    return np.array(im)


def stamp(canvas,layer,x,y,opacity=1):
    x,y = round(x),round(y)
    x0,y0 = max(0,x),max(0,y)
    x1,y1 = min(1920,x+layer.shape[1]),min(920,y+layer.shape[0])
    if x1<=x0 or y1<=y0:
        return
    part = layer[y0-y:y1-y,x0-x:x1-x]
    alpha = part[:,:,3:4].astype(np.float32)/255*opacity
    canvas[y0:y1,x0:x1] = (canvas[y0:y1,x0:x1]*(1-alpha)+part[:,:,:3]*alpha).astype(np.uint8)


def text(canvas,s,x,y,size=34,color=INK):
    stamp(canvas,label(s,size,color),x,y)


def line(c,a,b,color=INK,width=3):
    cv2.line(c,tuple(map(round,a)),tuple(map(round,b)),color,width,cv2.LINE_AA)


def box(c,rect,color=LIGHT,fill=None,width=2):
    x0,y0,x1,y1 = rect
    if fill:
        cv2.rectangle(c,(x0,y0),(x1,y1),fill,-1)
    cv2.rectangle(c,(x0,y0),(x1,y1),color,width,cv2.LINE_AA)


def lock(c,x,y,color=BLUE):
    cv2.ellipse(c,(x+20,y+15),(13,15),0,180,360,color,3,cv2.LINE_AA)
    box(c,(x,y+15,x+40,y+49),color,PAPER)
    cv2.circle(c,(x+20,y+30),3,color,-1,cv2.LINE_AA)
    line(c,(x+20,y+30),(x+20,y+38),color,2)


def envelope(c,x,y,color=BLUE):
    box(c,(x,y,x+116,y+70),color)
    line(c,(x,y),(x+58,y+38),color)
    line(c,(x+116,y),(x+58,y+38),color)


@lru_cache(maxsize=2)
def circuit_annotations(scene):
    """Source-coordinate labels; values come from the same book evidence as the curves."""
    rows=json.loads(DRAW_TIMING.read_text(encoding='utf-8'))[scene*5:scene*5+5]
    trace=json.loads((DRAW_TIMING.parent/f"{rows[0]['scene']}-pen-trace.json").read_text(encoding='utf-8'))
    ink_ends=[max(p['frame']/60 for p in trace if p['visible']
                  and row['draw_start_ms']/1000<=p['frame']/60<=row['draw_end_ms']/1000)+2/60
              for row in rows]
    specs=[]
    def add(s,x,y,cue,size=32,color=INK,leader=None,anchor=None):
        specs.append(dict(text=s,x=x,y=y,size=size,color=color,leader=leader,
                          anchor=anchor or (leader[0] if leader else (x,y)),start=ink_ends[cue]))
    if scene==0:
        candidates=json.loads(RC_REPORT.read_text(encoding='utf-8'))['candidates']
        for i,row in enumerate(candidates):
            dy=i*240
            color=(BLUE,ORANGE)[i]
            add(row['label'],710,235+dy,1,40,color)
            add(f"R1 {row['r1_ohm']*1000:g} mΩ",1070,207+dy,1,32,color,
                ((948 if i==0 else 975,225+dy),(1062,225+dy)))
            add(f"C1 {row['c1_f']:g} F",1070,310+dy,1,32,INK,
                ((921,325+dy),(1062,325+dy)))
    else:
        cfg=json.loads(OPAMP_CONFIG.read_text(encoding='utf-8'))
        report=json.loads(OPAMP_REPORT.read_text(encoding='utf-8'))
        if report['config']!=cfg:
            raise ValueError('Opamp diagram parameters differ from waveform evidence')
        low,small,large=report['rows'][0],report['rows'][1],report['rows'][3]
        add('A1 · 放大通道模型',130,34,0,34,BLUE)
        add('vin',78,112,0)
        add('vout',335,112,0)
        add(f"{low['frequency_hz']/1000:g} kHz · 输入峰值 {low['amplitude_v']*1000:g} mV",130,180,0,anchor=(350,285))
        add(f"{small['frequency_hz']/1000:g} kHz · 输入峰值 {small['amplitude_v']*1000:g} mV",130,370,0,anchor=(350,475))
        add(f"{large['frequency_hz']/1000:g} kHz · 输入峰值 {large['amplitude_v']:g} V",775,18,1,32,ORANGE)
        add(f"SR = {cfg['slew_v_s']/1e6:g} V/μs（模型）",775,590,1,30,ORANGE)
        add(f"{small['frequency_hz']/1000:g} kHz · 输入峰值 {small['amplitude_v']*1000:g} mV",1380,18,2,32,BLUE)
        add('中、右面板幅度各自归一化',1380,565,2,28,MUTED)
        add('削顶：独立排查示意',145,625,3,30,ORANGE)
    return tuple(specs)


def annotate_circuits(rgb,scene,t,bounds=(0,0,1920,920)):
    """Annotate completed regions before the camera transform, without covering wires."""
    canvas=rgb.copy()
    for item in circuit_annotations(scene):
        if t<item['start']:
            continue
        layer=label(item['text'],item['size'],item['color'])
        h,w=layer.shape[:2]
        left,top,right,bottom=bounds
        ax,ay=item['anchor']
        if not (left<=item['x'] and item['x']+w<=right and top<=item['y']
                and item['y']+h<=bottom and left<=ax<=right and top<=ay<=bottom):
            continue
        opacity=min(1,(t-item['start'])/.25)
        if item['leader'] and opacity>0:
            color=tuple(round(p+(v-p)*opacity) for p,v in zip(PAPER,item['color'], strict=False))
            a,b=map(np.array,item['leader'])
            length=float(np.linalg.norm(b-a))
            for offset in range(0,math.ceil(length),12):
                line(canvas,a+(b-a)*offset/length,a+(b-a)*min(offset+6,length)/length,color,2)
        stamp(canvas,layer,item['x'],item['y'],opacity)
    return canvas


class Handwriting:
    """Trace each printed glyph's skeleton; do not imply canonical stroke order."""
    def __init__(self,words):
        sys.path.insert(0,str(ENGINE.parent))
        import stream_render as engine
        font = ImageFont.truetype(str(FONT),76,index=FONT_INDEX)
        self.width,self.height = len(words)*78+14,86
        im = Image.new('L',(self.width,self.height))
        points=[]
        for i,char in enumerate(words):
            glyph = Image.new('L',(90,86))
            d=ImageDraw.Draw(glyph)
            d.text((3,1),char,font=font,fill=255,anchor='lt')
            mask=np.array(glyph)
            im.paste(glyph,(i*78,0))
            skel=engine._zhang_suen_skeleton(mask>70)
            paths=engine._order_skeleton_strokes(engine.trace_8connected(skel,min_points=2))
            covered=np.zeros_like(mask)
            for path in paths:
                # A lifted frame separates disconnected strokes; no connecting ink.
                points.append((path[0][0]+i*78,path[0][1],False))
                for x,y in path:
                    points.append((x+i*78,y,True))
                    cv2.circle(covered,(x,y),8,255,-1)
            # Include isolated dots that have no two-point skeleton edge.
            ys,xs=np.where((mask>0)&(covered==0))
            for x,y in zip(xs,ys, strict=False):
                points.append((int(x)+i*78,int(y),True))
        self.mask=np.array(im)
        self.points=points
        reveal=np.zeros_like(self.mask)
        self.frames=[]
        # Precompute a monotonic reveal independently of playback order.
        previous=0
        for step in range(97):
            count=round(len(points)*step/96)
            for x,y,down in points[previous:count]:
                if down:
                    cv2.circle(reveal,(x,y),8,255,-1)
            previous=count
            self.frames.append(np.minimum(reveal,self.mask).copy())
        if not np.array_equal(self.frames[-1],self.mask):
            raise ValueError(f'Incomplete handwriting mask: {words}')

    def paint(self,c,progress,x=182,y=824):
        progress=float(np.clip(progress,0,1))
        alpha=self.frames[round(progress*96)]
        layer=np.empty((*alpha.shape,4),dtype=np.uint8)
        layer[:,:,:3]=BLUE
        layer[:,:,3]=alpha
        stamp(c,layer,x,y)
        if 0<progress<1:
            px,py,down=self.points[min(len(self.points)-1,round(progress*(len(self.points)-1)))]
            if down:
                # Nib points at the revealed glyph, with the pen body above the text.
                px,py=x+px,y+py
                body=np.int32([(px+7,py-8),(px+22,py-7),(px+67,py-77),(px+51,py-85)])
                cv2.fillConvexPoly(c,body,(233,239,235),cv2.LINE_AA)
                cv2.polylines(c,[body],True,INK,2,cv2.LINE_AA)
                nib=np.int32([(px,py),(px+7,py-8),(px+22,py-7)])
                cv2.fillConvexPoly(c,nib,INK,cv2.LINE_AA)
                line(c,(px+14,py-18),(px+52,py-77),BLUE,4)
        if progress>=1:
            line(c,(x+8,y+79),(x+self.width-12,y+77),ORANGE,3)


def candidate_panel(c,cue,t,candidates):
    text(c,'参数对照',1400,164,38)
    text(c,'合成 RC 例',1630,173,25,MUTED)
    for i,row in enumerate(candidates):
        top=230+i*158
        color=(BLUE,ORANGE)[i]
        box(c,(1400,top,1820,top+134),color,(249,242,226))
        text(c,row['label'],1417,top+12,38,color)
        if cue>=1:
            text(c,f"R1 = {row['r1_ohm']*1000:g} mΩ",1480,top+12,35,color)
            text(c,f"C1 = {row['c1_f']:g} F",1480,top+66,32)
        else:
            text(c,'候选参数',1480,top+14,36,color)
            text(c,'响应近乎重合',1480,top+70,29)
        if cue>=2:
            lock(c,1760,top+72,color)
    if cue==0:
        text(c,'重合 ≠ 参数唯一',1400,570,37,BLUE)
        # Two equivalent-looking traces are explicitly a schematic, not extra data.
        for i,color in enumerate((BLUE,ORANGE)):
            pts=np.int32([(1410+j,700-58*(1-math.exp(-j/115))+i*3) for j in range(390)])
            cv2.polylines(c,[pts],False,color,3,cv2.LINE_AA)
        text(c,'看起来像，还要验证',1400,780,31)
    elif cue==1:
        text(c,'保持电容相同',1400,568,36)
        text(c,'电阻 ×2',1400,626,55,ORANGE)
        cv2.arrowedLine(c,(1740,714),(1740,620),ORANGE,5,cv2.LINE_AA,tipLength=.18)
        text(c,'只改变一个条件',1400,788,31)
    elif cue==2:
        lock(c,1410,587,BLUE)
        text(c,'候选已锁定',1480,591,38,BLUE)
        text(c,'再预测长脉冲',1400,687,36)
        line(c,(1410,775),(1460,775),BLUE)
        line(c,(1460,775),(1460,739),BLUE)
        line(c,(1460,739),(1770,739),BLUE)
        line(c,(1770,739),(1770,775),BLUE)
    elif cue==3:
        text(c,'预测 → 独立数据',1400,568,34,BLUE)
        envelope(c,1410,647,BLUE)
        cv2.arrowedLine(c,(1552,682),(1615,682),BLUE,3,cv2.LINE_AA,tipLength=.2)
        for yy in range(3):
            for xx in range(4):
                cv2.circle(c,(1655+xx*39,655+yy*28),5,MUTED,-1,cv2.LINE_AA)
        text(c,'短窗、长窗尺度不同',1400,780,29)
    else:
        text(c,'看过结果又调参？',1400,568,35)
        envelope(c,1410,660,ORANGE)
        lock(c,1450,694,ORANGE)
        text(c,'另留一组',1560,650,38,BLUE)
        text(c,'最终验证数据',1560,710,31)
        text(c,'不要重复使用验证集',1400,802,28)


def signal_panel(c,cue,age):
    if cue<=2:
        text(c,'信号源',1400,164,38)
        text(c,'操作示意',1665,175,25,MUTED)
        box(c,(1400,230,1820,620),INK,(249,242,226))
        text(c,('小信号扫频','频率保持不变','频率保持不变')[cue],1420,252,34,BLUE)
        text(c,('扫频','幅度 ↑','幅度 ↓')[cue],1430,332,52,ORANGE)
        center=(1665,470)
        for angle in range(-130,131,26):
            a=math.radians(angle-90)
            line(c,(center[0]+96*math.cos(a),center[1]+96*math.sin(a)),
                 (center[0]+108*math.cos(a),center[1]+108*math.sin(a)),MUTED,2)
        cv2.circle(c,center,74,INK,3,cv2.LINE_AA)
        u=float(np.clip(age/2.2,0,1))
        u=u*u*(3-2*u)
        angle=math.radians((-115+230*u if cue<2 else 115-230*u)-90)
        line(c,center,(center[0]+61*math.cos(angle),center[1]+61*math.sin(angle)),ORANGE,7)
        cv2.circle(c,center,9,ORANGE,-1,cv2.LINE_AA)
        text(c,('输入幅度小','逐步增大输入','把输入降下来')[cue],1420,565,32)
        text(c,('观察什么？','输出斜率跟得上？','波形恢复正弦')[cue],1400,668,37,BLUE)
        for i,s in enumerate((('增益下降','相位滞后'),('斜率受限','检查变化'),('支持压摆率解释','还需交叉核对'))[cue]):
            line(c,(1405,742+i*62),(1428,742+i*62),ORANGE,4)
            text(c,s,1440,721+i*62,32)
    else:
        text(c,'排查清单',1400,164,38)
        text(c,'还需实测',1665,175,25,MUTED)
        items=('输入范围','输出摆幅','输出斜率','器件条件')
        for i,s in enumerate(items):
            yy=260+i*126
            box(c,(1405,yy+4,1442,yy+41),ORANGE if i<2 and cue==3 else BLUE)
            text(c,s,1470,yy,42)
            line(c,(1472,yy+73),(1800,yy+73),LIGHT,2)
        text(c,'削顶图是排查示意',1400,800,30,ORANGE)


def paint(c,scene,cue,t,age,writing_progress,writer,candidates):
    title=('曲线一样，参数就对了？','波形走样，先查哪一步？')[scene]
    cv2.circle(c,(91,65),34,BLUE,-1,cv2.LINE_AA)
    text(c,f'{scene+1:02}',68,42,35,(255,250,238))
    text(c,title,148,34,48)
    text(c,'小电讲电路',1580,47,36,BLUE)
    line(c,(60,119),(1850,119),LIGHT,2)
    line(c,(60,119),(60+1790*t/30,119),BLUE,4)
    box(c,(58,145,1342,815),LIGHT)
    box(c,(1374,145,1846,909),LIGHT)
    # Tape marks and frame brackets give the experiment panel a paper-workbench context.
    for xx in (65,1285):
        line(c,(xx,140),(xx+49,149),(219,194,147),12)
    text(c,HEADINGS[scene][cue],80,157,36)
    text(c,'示意',1230,165,26,MUTED)
    if scene==0:
        candidate_panel(c,cue,t,candidates)
    else:
        signal_panel(c,cue,age)
    # Two short contextual lines explain how to read the current source drawing.
    # This strip is outside the drawing viewport, so no curve or axis is covered.
    text(c,'记住',80,851,30,MUTED)
    writer.paint(c,writing_progress)
    steps=(('看响应','锁参数','独立验证'),('扫频','改幅度','查条件'))[scene]
    stage=((0,0,1,2,2),(0,1,1,2,2))[scene][cue]
    for i,s in enumerate(steps):
        xx=715+i*192
        color=BLUE if i==stage else MUTED
        cv2.circle(c,(xx,857),7,color,-1,cv2.LINE_AA)
        text(c,s,xx+16,838,28,color)
        if i<2:
            cv2.arrowedLine(c,(xx+149,859),(xx+175,859),LIGHT,2,cv2.LINE_AA,tipLength=.3)
    if scene==0 and cue in (0,3):
        text(c,'蓝：A   橙：B   点：合成观测',713,884,23,MUTED)
    elif scene==1:
        text(c,'虚线：输入   蓝线：输出',713,884,23,MUTED)

