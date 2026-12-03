"""Narration-led close-ups, circuit motion and pen strokes for the M04 review cut.

Drawn inside compose's existing content area. Physics and switch states come
from the original book model; presentation time is never an operating limit.
"""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw

import common
import precharge_motion
import precharge_visuals as visuals

PAPER='#f5efdf'
WHITE='#fffdf5'
INK='#293b3a'
BLUE='#176b73'
GOLD='#ad7620'
RED='#b14e43'
MUTED='#67796e'
LINE='#d6d0bf'


def ease(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def camera_box(subject,seconds,width,height):
    # One deliberate move followed by a hold and a return to the whole diagram.
    push=ease((seconds-.5)/1.1)*(1-ease((seconds-7.6)/1.2))
    amount=.16 if subject in {'question','curve','timeout'} else (.10 if subject=='permit' else 0.)
    zoom=1+amount*push
    w,h=width/zoom,height/zoom
    # Centered framing keeps the calibrated axes and component labels visible.
    cx,cy=.5,.5
    x=min(width-w,max(0.,cx*width-w/2))
    y=min(height-h,max(0.,cy*height-h/2))
    return x,y,w,h


def scene_state(subject,source_t):
    state=precharge_motion.state(f'm04-precharge-{subject}.svg',source_t)
    if subject=='curve':
        # Hold the narrated 95% snapshot while explaining its 20 V difference.
        # The dashed reference may extend to .8 s, but the live meter and ink
        # must share the same time. Contactor clocks are deliberately separate.
        state['time']=min(state['time'],visuals.calculated()['t95'])
        state['voltage']=visuals.model.bus_voltage_v(state['time'],400,170,.001)
        state['current']=(400-state['voltage'])/170
    return state


def energy_rows():
    data=visuals.calculated()
    return [(data['source_j'],data['resistor_j'],data['capacitor_j']), (160.,80.,80.)]


def phrase_progress(beat,name,t,duration=.8,default=None):
    cue=next((c for c in beat.get('effect_cues',[]) if c['name']==name),None)
    if cue is None:
        return 1. if default is None else ease((t-default)/duration)
    return ease((t-cue['second'])/cue.get('duration',duration))


def text(d,xy,value,size=30,color=INK,anchor=None,bold=False):
    d.text(xy,str(value),font=common.font('bold' if bold else 'text',size),fill=color,anchor=anchor)


def path(d,points,p=1.,fill=BLUE,width=4):
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:], strict=False)]
    remaining=sum(lengths)*max(0,min(1,p))
    tip=points[0]
    for a,b,length in zip(points,points[1:],lengths, strict=False):
        if remaining<=0:
            break
        f=min(1,remaining/max(length,1e-9))
        end=(a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f)
        d.line([a,end],fill=fill,width=width)
        remaining-=length
        tip=end
    return tip


def arrow(d,a,b,fill=GOLD,width=4):
    d.line([a,b],fill=fill,width=width)
    angle=math.atan2(b[1]-a[1],b[0]-a[0])
    p=[b]+[(b[0]-14*math.cos(angle+off),b[1]-14*math.sin(angle+off)) for off in (-.45,.45)]
    d.polygon(p,fill=fill)


# Simple vector lettering makes the nib follow real ink paths, including pen lifts.
# These are technical annotation strokes, not a claim about Chinese stroke order.
GLYPHS={
 '0':[[(.5,0),(.18,.06),(0,.3),(0,.7),(.18,.94),(.5,1),(.82,.94),(1,.7),(1,.3),(.82,.06),(.5,0)]],
 '1':[[(.2,.2),(.55,0),(.55,1)],[(.15,1),(.9,1)]],
 '2':[[(0,.15),(.2,0),(.8,0),(1,.2),(.9,.4),(0,1),(1,1)]],
 '3':[[(0,0),(1,0),(.5,.5),(1,.65),(1,.9),(.8,1),(0,1)]],
 '4':[[(.8,0),(0,.65),(1,.65)],[(.8,.05),(.8,1)]],
 '5':[[(1,0),(0,0),(0,.5),(.8,.5),(1,.7),(1,.9),(.8,1),(0,1)]],
 '6':[[(1,0),(.2,0),(0,.3),(0,.85),(.2,1),(.8,1),(1,.8),(1,.5),(0,.5)]],
 '7':[[(0,0),(1,0),(.3,1)]],
 '8':[[(.2,0),(.8,0),(1,.2),(.8,.5),(.2,.5),(0,.2),(.2,0)],[(.2,.5),(0,.75),(.2,1),(.8,1),(1,.75),(.8,.5)]],
 '9':[[(1,.5),(.2,.5),(0,.3),(0,.1),(.2,0),(.8,0),(1,.2),(1,1),(0,1)]],
 'K':[[(0,0),(0,1)],[(1,0),(0,.5),(1,1)]],
 'R':[[(0,1),(0,0),(.8,0),(1,.2),(.8,.5),(0,.5)],[(.4,.5),(1,1)]],
 'C':[[(1,.1),(.8,0),(.2,0),(0,.2),(0,.8),(.2,1),(.8,1),(1,.9)]],
 'I':[[(0,0),(1,0)],[(.5,0),(.5,1)],[(0,1),(1,1)]],
 'P':[[(0,1),(0,0),(.8,0),(1,.2),(.8,.5),(0,.5)]],
 'V':[[(0,0),(.5,1),(1,0)]],
 'A':[[(0,1),(.5,0),(1,1)],[(.2,.6),(.8,.6)]],
 'W':[[(0,0),(.2,1),(.5,.5),(.8,1),(1,0)]],
 'F':[[(0,1),(0,0),(1,0)],[(0,.45),(.8,.45)]],
 'm':[[(0,1),(0,.35),(.5,.35),(.5,1)],[(.5,.35),(1,.35),(1,1)]],
 'c':[[(1,.4),(.75,.3),(.2,.3),(0,.5),(0,.8),(.2,1),(.8,1),(1,.9)]],
 'd':[[(1,.5),(.8,.3),(.2,.3),(0,.5),(0,.8),(.2,1),(.8,1),(1,.8)],[(1,0),(1,1)]],
 'p':[[(0,.3),(0,1.2)],[(0,.4),(.25,.3),(.8,.3),(1,.5),(1,.7),(.8,.8),(0,.8)]],
 'r':[[(0,.3),(0,1)],[(0,.5),(.3,.3),(.8,.3),(1,.45)]],
 'e':[[(0,.65),(1,.65),(1,.5),(.8,.3),(.2,.3),(0,.5),(0,.8),(.2,1),(.8,1),(1,.9)]],
 's':[[(1,.4),(.2,.35),(0,.5),(1,.85),(.8,1),(0,.95)]],
 'Ω':[[(0,1),(.3,1),(.1,.7),(0,.4),(.2,.1),(.5,0),(.8,.1),(1,.4),(.9,.7),(.7,1),(1,1)]],
 '=':[[(0,.35),(1,.35)],[(0,.65),(1,.65)]],
 '.':[[(.4,.98),(.5,1)]],
 '+':[[(.5,.15),(.5,.85)],[(0,.5),(1,.5)]],
 '−':[[(0,.5),(1,.5)]],
}


@lru_cache(maxsize=4)
def pen_asset(scale=1.,left=False):
    pen=Image.new('RGBA',(230,70))
    d=ImageDraw.Draw(pen)
    if left:
        d.polygon([(228,57),(201,37),(192,61)],fill=INK)
        d.rounded_rectangle((11,25,203,62),radius=13,fill=BLUE,outline=INK,width=2)
    else:
        d.polygon([(2,57),(29,37),(38,61)],fill=INK)
        d.rounded_rectangle((27,25,219,62),radius=13,fill=BLUE,outline=INK,width=2)
    # Redraw the branding on either pose; never mirror the Chinese lettering.
    text(d,(33 if left else 48,28),'小电讲电路',24,WHITE)
    d.line((35 if left else 51,29,184 if left else 197,29),fill='#74a0a2',width=2)
    if scale!=1:
        pen=pen.resize((round(230*scale),round(70*scale)),Image.Resampling.LANCZOS)
    return pen


def pen(img,x,y):
    scale=.9
    left=x>730
    asset=pen_asset(scale,left)
    nib_x=(228 if left else 2)*scale
    img.paste(asset,(round(x-nib_x),round(y-57*scale)),asset)


@lru_cache(maxsize=256)
def lettering(value,xy,size=31,color=BLUE):
    strokes=[]
    advance=size*.78
    for index,char in enumerate(value):
        if char==' ':
            continue
        if char not in GLYPHS:
            raise ValueError('Missing handwriting glyph '+char)
        for line in GLYPHS[char]:
            points=tuple((xy[0]+index*advance+x*size*.58,xy[1]+y*size) for x,y in line)
            strokes.append((points,color,3))
    return tuple(strokes)


def trace_strokes(img,strokes,p):
    """Reveal actual ink in order; lift/move between strokes without drawing joins."""
    d=ImageDraw.Draw(img)
    lengths=[max(8.,sum(math.dist(a,b) for a,b in zip(s,s[1:], strict=False))) for s,_,_ in strokes]
    lift=20.
    left=(sum(lengths)+lift*max(0,len(strokes)-1))*max(0.,min(1.,p))
    tip=None
    for i,((s,color,width),length) in enumerate(zip(strokes,lengths, strict=False)):
        if left<=0:
            break
        tip=path(d,s,min(1,left/length),color,width)
        left-=length
        if left<=0:
            break
        if i+1<len(strokes):
            if left<lift:
                a,b=s[-1],strokes[i+1][0][0]
                q=ease(left/lift)
                tip=(a[0]+(b[0]-a[0])*q,a[1]+(b[1]-a[1])*q-10*math.sin(math.pi*q))
                break
            left-=lift
    return tip if 0<p<1 else None


def write_label(img,value,xy,p,size=31,color=BLUE):
    tip=trace_strokes(img,lettering(value,xy,size,color),p)
    if tip and 0<p<1:
        pen(img,*tip)


def writing_progress(beat,name,t,duration,default):
    """Visual pacing can start before the spoken result; keep its finished hold."""
    if not beat.get('pen_drawing'):
        return phrase_progress(beat,name,t,default=default)
    cue=next((c for c in beat.get('effect_cues',[]) if c['name']==name),None)
    start=cue['second'] if cue else default
    end=min(start+duration,beat.get('dur',start+duration+.35)-.35)
    start=max(0.,end-duration)
    return max(0.,min(1.,(t-start)/max(.1,end-start)))


def circle_points(x,y,r=7):
    return tuple((x+r*math.cos(i*math.tau/24),y+r*math.sin(i*math.tau/24)) for i in range(25))


@lru_cache(maxsize=4)
def circuit_strokes(k1,k2):
    """Teaching order: source, precharge branch, capacitor, return, main contact."""
    strokes=[]
    def add(points,color=INK,width=5):
        strokes.append((tuple(points),color,width))
    def contact(y,closed):
        add(circle_points(330,y),BLUE,3)
        add([(330,y),(430,y if closed else y-40)],BLUE,6)
        add(circle_points(430,y),BLUE,3)
    add([(115,305),(165,305)],BLUE)
    add([(126,345),(154,345)],BLUE)
    strokes.extend(lettering('+',(94,306),19))
    strokes.extend(lettering('−',(94,345),19))
    strokes.extend(lettering('400 V',(173,302),31))
    add([(140,305),(140,180),(240,180),(240,100),(330,100)])
    contact(100,k2)
    strokes.extend(lettering('K2',(335,38),30))
    add([(430,100),(540,100)])
    add([(540,100),(540,84),(670,84),(670,116),(540,116),(540,100)],GOLD,4)
    strokes.extend(lettering('Rpre = 170 Ω',(520,35),28,GOLD))
    add([(670,100),(760,100),(760,180),(860,180),(860,300)])
    add([(830,300),(890,300)],BLUE)
    add([(830,336),(890,336)],BLUE)
    strokes.extend(lettering('Cdc = 1 mF',(598,352),29))
    add([(860,336),(860,450),(140,450),(140,345)])
    add([(240,180),(330,180)])
    contact(180,k1)
    add([(430,180),(760,180)])
    strokes.extend(lettering('K1',(350,218),31))
    return tuple(strokes)


def orbit(d,xy,t,color=GOLD,radius=21):
    # Two rings settle, without repeated flashing.
    if not 0<=t<1.2:
        return
    rr=radius+12*ease(t/1.2)
    color=tuple(round(a+(b-a)*ease(t/1.2)) for a,b in zip(
        tuple(int(color[i:i+2],16) for i in (1,3,5)),(245,239,223), strict=False))
    d.ellipse((xy[0]-rr,xy[1]-rr,xy[0]+rr,xy[1]+rr),outline=color,width=3)


def curve(img,subject,beat,t,source_t):
    d=ImageDraw.Draw(img)
    x0,x1,y0,y1=150,870,420,120
    def point(sec, v):
        return (x0+(x1-x0)*sec/.8,y0-(y0-y1)*v/400)
    fault=subject in {'question','timeout'}
    state=scene_state(subject,source_t)
    tip=None
    text(d,(100,55),'母线电压 / V',27,MUTED)
    for v in (0,200,400):
        y=point(0,v)[1]
        d.line((x0,y,x1,y),fill=LINE,width=2)
        text(d,(132,y),v,23,MUTED,'rm')
    d.line((x0,y1-10,x0,y0,x1+15,y0),fill=MUTED,width=2)
    for sec in (0,.17,.509,.8):
        x=point(sec,0)[0]
        d.line((x,y0,x,y0+8),fill=MUTED,width=2)
        text(d,(x,y0+14),f'{sec:g}',23,MUTED,'mt')
    text(d,(850,474),'t / s',24,MUTED)
    samples=[(i/200*.8,visuals.model.bus_voltage_v(i/200*.8,400,170,.001)) for i in range(201)]
    if fault:
        for k in range(0,198,8):
            d.line([point(*p) for p in samples[k:k+5]],fill='#aeb8ac',width=3)
        observed=[(0,0),(.045,16),(.1,31),(.17,38),(.3,40),(.5,40),(.8,40)]
        progress=max(0.,min(1.,(t-.35)/2.55)) if beat.get('pen_drawing') else ease(t/2.2)
        end=path(d,[point(*v) for v in observed],progress,GOLD,5)
        if beat.get('pen_drawing') and 0<progress<1:
            tip=end
        p=writing_progress(beat,'plateau',t,1.65,default=3.1)
        if p>0:
            end=trace_strokes(img,lettering('40 V',(610,340),34,GOLD),p)
            if end:
                tip=end
            d=ImageDraw.Draw(img)
            d.line((680,382,*point(.65,40)),fill=GOLD,width=2)
        text(d,(590,180),'理想 RC 对照',27,MUTED)
        text(d,(130,520),'异常曲线示意；不能据此确定根因',29,RED)
    else:
        for k in range(0,198,8):
            d.line([point(*p) for p in samples[k:k+5]],fill='#b8c0b2',width=2)
        text(d,(550,187),'理想 RC 参考',25,MUTED)
        shown=[point(sec,v) for sec,v in samples if sec<=state['time']]
        shown.append(point(state['time'],state['voltage']))
        if len(shown)>1:
            d.line(shown,fill=BLUE,width=5)
        cx,cy=point(state['time'],state['voltage'])
        d.ellipse((cx-7,cy-7,cx+7,cy+7),fill=BLUE,outline=WHITE,width=2)
        if beat.get('pen_drawing') and 0<state['time']<visuals.calculated()['t95']-1e-9:
            tip=(cx,cy)
        for sec,v in ((.17,visuals.calculated()['at_tau']),(.509,380)):
            if state['time']<sec:
                continue
            x,y=point(sec,v)
            for yy in range(round(y),y0,14):
                d.line((x,yy,x,min(yy+7,y0)),fill=GOLD,width=2)
        p=writing_progress(beat,'voltage',t,1.7,default=4)
        if p>0:
            # Include the lifted nib and the pen body in the camera's top margin.
            end=trace_strokes(img,lettering('380 V',(610,90),33),p)
            if end:
                tip=end
        p=writing_progress(beat,'difference',t,2.7,default=8)
        if p>0:
            end=trace_strokes(img,lettering('400 − 380 = 20 V',(220,516),34,GOLD),p)
            if end:
                tip=end
    if tip:
        pen(img,*tip)


def circuit(img,beat,t,source_t,risk=False):
    d=ImageDraw.Draw(img)
    s=scene_state('permit',source_t) if not risk else {'k1':False,'k2':True}
    plan=beat.get('pen_drawing',{})
    constructing=plan.get('mode')=='construct'
    p=max(0.,min(1.,(t-plan.get('start',.4))/plan.get('duration',10.4))) if constructing else 1.
    tip=trace_strokes(img,circuit_strokes(s['k1'],s['k2']),p)
    d=ImageDraw.Draw(img)
    if p==1:
        text(d,(415,215),'主闸',30,BLUE)
    if not risk:
        if s['k2'] and not s['k1']:
            route=[(240,180),(240,100),(760,100),(760,180),(860,180),(860,450),(140,450)]
        else:
            route=[(140,180),(860,180),(860,450),(140,450)]
        lengths=[math.dist(a,b) for a,b in zip(route,route[1:], strict=False)]
        total=sum(lengths)
        for k in range(10):
            distance=((t*.06+k/10)%1)*total
            for a,b,ln in zip(route,route[1:],lengths, strict=False):
                if distance<=ln:
                    x=a[0]+(b[0]-a[0])*distance/ln
                    y=a[1]+(b[1]-a[1])*distance/ln
                    # Do not draw a wire or particles across the capacitor gap.
                    if not (abs(x-860)<1 and 291<y<345):
                        d.ellipse((x-5,y-5,x+5,y+5),fill=GOLD)
                    break
                distance-=ln
        text(d,(120,480),'负极回路已接通，图中省略负极接触器',24,MUTED)
        text(d,(120,522),'方向与顺序示意，不表示真实速度或动作时限',24,MUTED)
    else:
        text(d,(160,473),'负极回路已接通；省略负极接触器',24,MUTED)
        text(d,(160,510),'先走预充支路；主闸须等待完整许可',30,RED)
    # Subsequent views keep the built circuit and underline the narrated contact.
    # These marks never change the source clock or imply an observed closure.
    if plan.get('mode')=='annotate':
        for mark in plan.get('marks',[]):
            at=mark.get('start',0.)
            if 'cue' in mark:
                cue=next((c for c in beat.get('effect_cues',[]) if c['name']==mark['cue']),None)
                if cue is None:
                    raise ValueError('Missing pen cue '+mark['cue'])
                at=cue['second']
            q=max(0.,min(1.,(t-at)/mark.get('duration',1.2)))
            points=mark['points']
            end=path(d,points,q,GOLD,4)
            if 0<q<1:
                tip=end
    if tip:
        pen(img,*tip)


def energy(img,beat,t,source_t):
    d=ImageDraw.Draw(img)
    text(d,(90,35),'同一把能量尺',30,BLUE,bold=True)
    rows=energy_rows()
    for i,(source,heat,stored) in enumerate(rows):
        y=160+i*190
        trigger='energy95' if i==0 else 'steady'
        p=phrase_progress(beat,trigger,t,default=2+i*4)
        text(d,(80,y-58),'到 95%' if i==0 else '理想稳态',31,INK,bold=True)
        text(d,(80,y-13),f'源供 {source:g} J',28,BLUE)
        x=300
        scale=3.25
        d.rounded_rectangle((x,y-35,x+160*scale,y+18),radius=5,fill='#e2ddcb')
        if p>0:
            d.rectangle((x,y-35,x+heat*scale*p,y+18),fill='#e8c576')
            d.rectangle((x+heat*scale*p,y-35,x+(heat+stored)*scale*p,y+18),fill='#9cc2b4')
        text(d,(x,y+44),f'阻热 {heat:g} J   +   容储 {stored:g} J',30,INK)
    text(d,(95,530),'能量去向分开记；脉冲承受还要单独核对',29,GOLD)


def evidence(img,beat,t,source_t):
    d=ImageDraw.Draw(img)
    rows=[('命令请求','发出了，尚未证明动作'),('辅助触点','辅助机构状态'),
          ('主路径观测','电压、电流，还要有效'),('来源与时间','谁采的，何时采的')]
    cues=[c for c in beat.get('effect_cues',[]) if c['name'].startswith('evidence')]
    phase=max([i for i,c in enumerate(cues) if t>=c['second']] or [0]) if cues else min(3,int(source_t/1.4))
    for i,(title,desc) in enumerate(rows):
        y=76+i*112
        d.rounded_rectangle((65,y,925,y+94),radius=15,fill='#e8d8ae' if i==phase else WHITE,
                            outline=GOLD if i==phase else LINE,width=2)
        text(d,(92,y+25),f'{i+1:02d}',34,GOLD,bold=True)
        text(d,(170,y+30),title,31,BLUE,bold=True)
        text(d,(425,y+33),desc,28,INK)
        if i<3:
            arrow(d,(111,y+97),(111,y+109),MUTED,2)
    text(d,(180,548),'有记录 ≠ 已取得合闸许可',32,RED)


def candidates(img,beat,t):
    d=ImageDraw.Draw(img)
    centers=[(265,170),(725,170),(265,380),(725,380)]
    titles=['支路','负载','参数','测量']
    for i,((x,y),title) in enumerate(zip(centers,titles, strict=False)):
        p=phrase_progress(beat,'candidate'+str(i),t,default=1+i)
        d.line((500,275,x,y),fill=LINE,width=3)
        d.rounded_rectangle((x-145,y-53,x+145,y+53),radius=20,fill=WHITE,outline=BLUE if p else LINE,width=3)
        text(d,(x,y),title,38,BLUE if p else MUTED,'mm',True)
    d.ellipse((424,208,576,342),fill='#eadbb5',outline=GOLD,width=3)
    text(d,(500,275),'待排查',30,GOLD,'mm',True)
    text(d,(120,515),'记录现场 → 按故障策略退出 → 独立证据复查',28,INK)


def conclusion(img,beat,t):
    d=ImageDraw.Draw(img)
    labels=[('01','先停下','主闸保持打开'),('02','核对许可','查缺少的证据'),('03','再查原因','独立观测相互核对')]
    for i,(n,title,sub) in enumerate(labels):
        y=65+i*157
        p=ease((t-i*.7)/.6)
        offset=round(42*(1-p))
        d.rounded_rectangle((80+offset,y,915,y+128),radius=18,fill=WHITE,outline=LINE,width=2)
        text(d,(110+offset,y+35),n,40,GOLD,bold=True)
        text(d,(210+offset,y+20),title,34,BLUE,bold=True)
        text(d,(210+offset,y+72),sub,29,INK)
    text(d,(170,560),'多等几秒，不能代替核对',33,RED)


def notes(subject,beat,t,source_t,w,h):
    image=Image.new('RGB',(w,h),WHITE)
    d=ImageDraw.Draw(image)
    tall=h>w
    margin=24
    title='跟着这一步看'
    s=scene_state(subject,source_t)
    if subject=='permit':
        phase=4 if not s['k2'] else (3 if s['k1'] else (2 if s['command'] else (1 if s['permit'] else 0)))
        heads=['许可待核对','全部许可成立','K1 命令已发','主路径动作确认','再断 K2']
        title='合闸与反馈'
        big=heads[phase]
        lines=['K1 命令 ≠ 主触点已闭合','K2 保持到主路径动作确认','顺序示意；不代表动作时限']
    elif subject=='curve':
        title='算例观测 · Ubus'
        big=f"{s['voltage']:.1f} V"
        lines=[f"ΔU = {400-s['voltage']:.1f} V",'400 V · 1 mF · 170 Ω','电压比例不授权合闸']
    elif subject in {'question','timeout'}:
        title='观测停住，先止步'
        big='约 40 V'
        lines=['异常教学示意','K1 保持打开','曲线不能单独确定根因']
    elif subject=='energy':
        title='刚接通的负担'
        big='2.35 A'
        lines=['I0 = 400 V / 170 Ω','P0 ≈ 941 W','还要查脉冲、重复热、电压限制']
    elif subject=='evidence':
        title='每条记录有边界'
        big='相互核对'
        lines=['命令 / 辅助状态','主路径 / 来源与时间','先判断许可，再查原因']
    elif subject=='risk':
        title='空电容直接合闸'
        big='浪涌风险'
        lines=['峰值取决于实际回路阻抗','可能烧蚀、熔焊触点','先限流，再核对许可']
    elif subject=='candidates':
        title='退出后再查'
        big='禁止合 K1'
        lines=['报故障，留证据','仍通流，就仍在发热','重试须核对脉冲与热限制']
    else:
        title='这一讲的落点'
        big='先看证据'
        lines=['预充不是等时间','完整许可成立才合闸','爬不动，主闸别动']
    text(d,(margin,23),title,28,MUTED)
    if tall:
        text(d,(margin,105),big,48,RED if subject in {'timeout','risk','candidates'} else BLUE,bold=True)
        for i,line in enumerate(lines):
            for j,part in enumerate(_wrap(line,18)):
                text(d,(margin,225+i*103+j*37),part,28,INK)
        d.line((margin,h-72,w-margin,h-72),fill=GOLD,width=3)
        text(d,(margin,h-55),'小电讲电路 · 教学示意',24,MUTED)
    else:
        text(d,(margin,78),big,42,BLUE,bold=True)
        for i,line in enumerate(lines):
            text(d,(320,31+i*74),line,28,INK)
    return image


def _wrap(value,n):
    return [value[i:i+n] for i in range(0,len(value),n)]


def subject_of(beat):
    if beat.get('svg'):
        return beat['svg'].split('m04-precharge-')[-1].removesuffix('.svg')
    return {'s01-002':'risk','s03-008':'candidates','s04-011':'conclusion'}[beat['id']]


def draw(img,geo,beat,t,source_t):
    subject=subject_of(beat)
    board=Image.new('RGB',(1000,600),PAPER)
    if subject in {'curve','question','timeout'}:
        curve(board,subject,beat,t,source_t)
    elif subject in {'permit','risk'}:
        circuit(board,beat,t,source_t,risk=subject=='risk')
    elif subject=='energy':
        energy(board,beat,t,source_t)
    elif subject=='evidence':
        evidence(board,beat,t,source_t)
    elif subject=='candidates':
        candidates(board,beat,t)
    else:
        conclusion(board,beat,t)
    x,y,w,h=camera_box(subject,source_t,1000,600)
    # All labels lie within the guaranteed camera-safe inner rectangle.
    board=board.crop((round(x),round(y),round(x+w),round(y+h)))
    d=ImageDraw.Draw(img)
    title={'question':'命令发了，母线为什么停住？','curve':'看爬升，也看主闸两端压差',
           'permit':'许可 → 命令 → 动作确认','energy':'电阻发热，电容储能',
           'evidence':'把四种证据放在一起看','timeout':'已超时且未达条件：主闸别动',
           'risk':'先限流，别让空电容直接上主路','candidates':'一条曲线，给不了唯一根因',
           'conclusion':'预充不是凑够等待时间'}[subject]
    if geo.portrait:
        bounds=(44,268,1036,1308)
        d.rounded_rectangle(bounds,radius=22,fill=PAPER)
        text(d,(76,290),title,34,BLUE,bold=True)
        img.paste(board.resize((960,576),Image.Resampling.LANCZOS),(60,362))
        panel=notes(subject,beat,t,source_t,920,270)
        img.paste(panel,(80,983))
    else:
        bounds=(56,132,1864,850)
        d.rounded_rectangle(bounds,radius=22,fill=PAPER)
        text(d,(88,152),title,35,BLUE,bold=True)
        img.paste(board.resize((1080,648),Image.Resampling.LANCZOS),(80,198))
        panel=notes(subject,beat,t,source_t,600,620)
        img.paste(panel,(1238,210))
    # Chapter slide is a brief margin ribbon; it never covers the diagram/text.
    ribbon=ease(t/.35)*(1-ease((t-1.45)/.35))
    if ribbon>0 and beat.get('chapter_start'):
        d=ImageDraw.Draw(img)
        y=geo.top-55
        x=round(-380+420*ribbon)
        d.rounded_rectangle((x,y,x+322,y+45),radius=12,fill=GOLD)
        text(d,(x+18,y+5),'跟着问题，一步一步看',25,WHITE)
