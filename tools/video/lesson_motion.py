"""Narration-aligned circuit lessons, drawn inside the existing compositor."""
from __future__ import annotations

from functools import lru_cache
import math

from PIL import Image, ImageDraw

import common
import current_loop_model
import precharge_director as ink

PAPER,WHITE,BLUE,GOLD,RED,MUTED=ink.PAPER,ink.WHITE,ink.BLUE,ink.GOLD,ink.RED,ink.MUTED

# Unique approved phrases; spec.measured_timing resolves actual synthesis events.
CUES={
 'b01':[('p','电阻前面'),('q','中间'),('r','回来的那段线')],
 'b03':[('v1','左边是五伏电源'),('s1','上方的小缺口'),('r1','R一是一千欧'),('r2','R二是四千欧')],
 'b04':[('trace','沿黄色箭头'),('return','下面这根线')],
 'b05':[('unit','一毫安表示')],
 'b06':[('pump','水泵让水循环'),('narrow','窄管让水更难流过')],
 'b08':[('p','前面一毫安'),('q','中间一毫安'),('r','回线上也是一毫安')],
 'b09':[('hypothesis','假设')],
 'b12':[('nodes','记作C')],
 'b13':[('a','红表笔放到A'),('b','移到B'),('c','再到C')],
 'b14':[('r1','R一两端'),('r2','R二从四伏')],
 'b15':[('sum','合起来五千欧'),('formula','五伏除以五千欧'),('result','也就是一毫安')],
 'b16':[('r1','一毫安乘一千欧'),('r2','乘四千欧')],
 'b18':[('r1','R一是一伏'),('r2','R二得四毫瓦'),('source','加起来五毫瓦')],
 'b19':[('window','保持一秒钟'),('energy','电源给出五毫焦能量')],
 'b20':[('swap','让四千欧的R二在前')],
 'b21':[('answer','电流仍是一毫安'),('mid','从四伏变成一伏')],
 'b22':[('double','变成两千欧和八千欧'),('half','三处电流一起变成')],
 'b23':[('open','等变化过程过去'),('voltage','开关两端却仍有五伏')],
 'b24':[('branch','中间接出支路')],
 'b26':[('p','三处都是一毫安'),('r1','R一降一伏'),('r2','R二降四伏')],
}


def effects(beat):
    events=[]
    for name,phrase in CUES.get(beat['id'],[]):
        if beat['vo'].count(phrase)!=1:
            raise ValueError(f'Expected one narration cue: {beat["id"]} / {phrase}')
        sound='write' if beat['id'] in {'b03','b04','b12','b15','b16','b26'} else 'mark'
        events.append({'name':name,'phrase':phrase,'duration':.8,'sound':sound,'quiet':False})
    return events


def cue(beat,name,fallback=0.):
    return next((e['second'] for e in beat.get('effect_cues',[]) if e['name']==name),fallback)


def progress(beat,name,t,duration=.8):
    start=cue(beat,name)
    following=[e['second'] for e in beat.get('effect_cues',[]) if e['second']>start]
    # Finish the current gesture before the next spoken object needs the pen.
    if following:
        duration=min(duration,max(.05,min(following)-start-.08))
    return max(0.,min(1.,(t-start)/duration))


def state(beat,t):
    lesson=beat['lesson']
    bid=lesson['id']
    case=lesson['model_case']
    if bid=='b20':
        case='swapped' if t>=cue(beat,'swap')+1.4 else 'base'
    if bid=='b22':
        case='both_doubled' if t>=cue(beat,'double') else 'base'
    if bid=='b23':
        case='open_switch' if t>=cue(beat,'open') else 'base'
    model=current_loop_model.evidence()[case]
    hidden=lesson.get('hide_readouts',False) or bid in {'b01','b20','b25'}
    readings=[None if hidden else v for v in model['currents_ma']]
    if bid=='b08':
        readings=[v if t>=cue(beat,k) else None for k,v in zip(('p','q','r'),model['currents_ma'], strict=False)]
    if bid=='b26' and t<cue(beat,'p'):
        readings=[None]*3
    moving=model['closed'] and bid not in {'b01','b03','b07','b20','b25'}
    return {'case':case,'model':model,'readings':readings,
        'moving':moving,'hidden':hidden,'bid':bid,'number':int(bid[1:]),
        'identities':['R2','R1'] if case=='swapped' else ['R1','R2']}


def txt(d,xy,value,size=32,color=ink.INK,anchor=None,bold=False):
    ink.text(d,xy,value,size,color,anchor,bold)


def wrap(d,xy,value,width,size=32,color=ink.INK,bold=False):
    import compose
    font=common.font('bold' if bold else 'text',size)
    lines=compose.wrap_punct_first(value,font,width)
    for i,line in enumerate(lines):
        txt(d,(xy[0],xy[1]+i*size*1.35),line,size,color,bold=bold)
    return len(lines)*size*1.35


def point_on(points,p):
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:], strict=False)]
    distance=(p%1)*sum(lengths)
    for a,b,length in zip(points,points[1:],lengths, strict=False):
        if distance<=length:
            f=distance/length
            return a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f
        distance-=length
    return points[-1]


LOOP=((100,230),(100,150),(800,150),(800,410),(100,410),(100,320))
OBS=((300,150),(520,150),(470,410))
EXTRA={
 'i':[[(.48,.08),(.52,.08)],[(.5,.38),(.5,1)]],
 'n':[[(0,.33),(0,1)],[(0,.55),(.23,.34),(.62,.3),(.89,.48),(.89,1)]],
 'o':[[(.5,.3),(.16,.36),(0,.58),(0,.8),(.15,.96),(.48,1),(.8,.95),(.94,.72),(.91,.5),(.74,.35),(.5,.3)]],
 'u':[[(0,.32),(0,.82),(.12,.96),(.38,1),(.68,.92),(.9,.68)],[(.9,.32),(.9,1)]],
 't':[[(.38,.04),(.38,.8),(.48,.98),(.8,.96)],[(.05,.36),(.81,.36)]],
 '×':[[(.14,.18),(.86,.84)],[(.86,.18),(.14,.84)]],
 '(':[[(.74,0),(.43,.21),(.28,.48),(.39,.75),(.74,1)]],
 ')':[[(.25,0),(.58,.23),(.7,.5),(.57,.78),(.25,1)]],
 'S':[[(1,.1),(.8,0),(.2,0),(0,.2),(0,.4),(1,.6),(1,.8),(.8,1),(.2,1),(0,.9)]],
 'B':[[(0,1),(0,0),(.75,0),(1,.25),(.75,.5),(0,.5)],[(.75,.5),(1,.75),(.75,1),(0,1)]],
 'k':[[(0,0),(0,1)],[(1,.3),(0,.65),(1,1)]],
 'T':[[(0,0),(1,0)],[(.5,0),(.5,1)]],
 'Q':[[(.2,0),(.8,0),(1,.2),(1,.8),(.8,1),(.2,1),(0,.8),(0,.2),(.2,0)],[(.6,.7),(1.1,1.1)]],
 'J':[[(0,0),(1,0)],[(.7,0),(.7,.8),(.5,1),(.2,1),(0,.8)]],
 'U':[[(0,0),(0,.72),(.08,.92),(.25,1),(.75,1),(.92,.92),(1,.72),(1,0)]],
 '→':[[(0,.5),(1,.5)],[(.68,.18),(1,.5),(.68,.82)]],
 '?':[[(.15,.24),(.2,.08),(.38,0),(.7,.04),(.9,.2),(.84,.42),(.55,.58),(.52,.76)],[(.5,.98),(.54,.98)]],
 '÷':[[(0,.5),(1,.5)],[(.45,.12),(.55,.12)],[(.45,.88),(.55,.88)]],
 ':':[[(.45,.25),(.55,.25)],[(.45,.8),(.55,.8)]],
 '/':[[(0,1),(1,0)]],
}


@lru_cache(maxsize=256)
def lettering(value,xy,size=33,color=BLUE):
    strokes=[]
    for i,char in enumerate(value):
        if char==' ':
            continue
        glyph=EXTRA.get(char,ink.GLYPHS.get(char))
        if glyph is None:
            raise ValueError('No technical handwriting glyph '+char)
        for line in glyph:
            strokes.append((tuple((xy[0]+i*size*.78+x*size*.58,xy[1]+y*size) for x,y in line),color,3))
    return tuple(strokes)


def write(img,value,xy,p,size=33):
    tip=ink.trace_strokes(img,lettering(value,xy,size),p)
    if tip:
        draw_pen(img,*tip)
    return tip


def draw_pen(img,x,y):
    scale=.9
    left=x>img.width-215
    asset=ink.pen_asset(scale,left)
    nib_x=(228 if left else 2)*scale
    img.paste(asset,(round(x-nib_x),round(y-57*scale)),asset)


def circle(img,center,radius,p):
    points=tuple((center[0]+radius*math.cos(i*math.tau/80),center[1]+radius*math.sin(i*math.tau/80)) for i in range(81))
    tip=ink.trace_strokes(img,((points,GOLD,4),),p)
    if tip:
        draw_pen(img,*tip)


def base_circuit(beat,t):
    s=state(beat,t)
    m=s['model']
    bid=s['bid']
    img=Image.new('RGB',(900,510),PAPER)
    d=ImageDraw.Draw(img)
    d.line(LOOP,fill=BLUE,width=6,joint='curve')
    d.ellipse((54,230,146,322),fill=WHITE,outline=BLUE,width=5)
    txt(d,(100,247),'+',36,BLUE,anchor='mm')
    txt(d,(100,298),'−',36,BLUE,anchor='mm')
    if bid!='b03':
        txt(d,(175,355),'V1  5 V',36,BLUE)
    d.rectangle((175,139,236,161),fill=PAPER)
    for x in (180,230):
        d.ellipse((x-5,145,x+5,155),fill=BLUE)
    d.line(((180,150),(230,150 if m['closed'] else 112)),fill=BLUE,width=5)
    if bid!='b03':
        txt(d,(202,92),'S1',32,BLUE,anchor='mm')
    swap=ink.ease((t-cue(beat,'swap'))/1.4) if bid=='b20' else (1. if s['case']=='swapped' else 0.)
    for identity,x0,x1,res in [('R1',390,630,1),('R2',630,390,4)]:
        x=x0+(x1-x0)*swap
        y=150+(-52 if identity=='R1' else 52)*math.sin(math.pi*swap) if bid=='b20' else 150
        color=BLUE if identity=='R1' else GOLD
        d.rounded_rectangle((x-55,y-24,x+55,y+24),radius=4,fill=WHITE,outline=color,width=5)
        value=res*(2 if s['case']=='both_doubled' else 1)
        if bid!='b03':
            txt(d,(x,y-60),f'{identity}  {value:g} kΩ',36,color,anchor='mm',bold=True)
    if bid=='b03':
        for label,xy,name in [('V1=5 V',(175,335),'v1'),('S1',(170,70),'s1'),
                              ('R1=1 kΩ',(300,70),'r1'),('R2=4 kΩ',(550,70),'r2')]:
            write(img,label,xy,progress(beat,name,t,2.1),31)
    if s['moving']:
        speed=m['currents_ma'][0]*.045
        for i in range(22):
            x,y=point_on(LOOP,i/22+(beat.get('start',0)+t)*speed)
            # Symbols remain readable; points indicate current outside device bodies.
            if y==150 and (335<x<445 or 575<x<685 or 175<x<235):
                continue
            d.ellipse((x-5,y-5,x+5,y+5),fill=GOLD)
    if bid=='b04':
        tip=ink.path(d,((100,150),(800,150),(800,410),(100,410)),progress(beat,'trace',t,8),GOLD,6)
        if 0<progress(beat,'trace',t,8)<1:
            draw_pen(img,*tip)
    if bid not in {'b20','b25'}:
        ink.arrow(d,(705,150),(755,150))
        ink.arrow(d,(335,410),(280,410))
    for i,((label,x,y),value) in enumerate(zip((('P',300,230),('Q',560,230),('T',560,330)),s['readings'], strict=False)):
        color=BLUE if value is not None else MUTED
        d.rounded_rectangle((x-98,y-28,x+98,y+35),radius=12,fill=WHITE,outline=color,width=2)
        txt(d,(x,y),f'{label}: '+('?' if value is None else f'{value:g} mA'),35,color,anchor='mm',bold=True)
        ox,oy=OBS[i]
        d.line(((x,y-28 if i<2 else y+35),(ox,oy)),fill=ink.LINE,width=2)
        d.ellipse((ox-6,oy-6,ox+6,oy+6),fill=BLUE)
    if bid=='b01':
        for k,(x,y) in zip(('p','q','r'),((300,230),(560,230),(560,330)), strict=False):
            p=progress(beat,k,t,1.1)
            if p>0:
                circle(img,(x,y),54,p)
    if s['number']>=12:
        for label,x,y in [('A',285,150),('B',510,150),('C',800,410)]:
            d.ellipse((x-6,y-6,x+6,y+6),fill=BLUE)
            txt(d,(x,y-36 if label!='C' else y+32),label,32,BLUE,anchor='mm',bold=True)
        if bid=='b12' and t>=cue(beat,'nodes')+2.5:
            txt(d,(690,455),'C = 0 V',29,BLUE)
    if bid in {'b13','b14','b21','b23'}:
        probe=None
        if bid=='b13':
            index=2 if t>=cue(beat,'c') else 1 if t>=cue(beat,'b') else 0
            probe=([(285,150),(510,150),(800,410)][index],(800,410),m['node_voltages_v'][index])
        elif bid=='b14':
            index=1 if t>=cue(beat,'r2') else 0
            probe=([(285,150),(510,150)][index],[(510,150),(800,410)][index],m['drops_v'][index])
        elif bid=='b21':
            probe=((510,150),(800,410),m['node_voltages_v'][1])
        elif bid=='b23' and t>=cue(beat,'voltage'):
            probe=((180,150),(230,150),5.)
        if probe:
            a,b,value=probe
            d.line((a,(a[0],185),(720,185),(720,255)),fill=RED,width=3)
            d.line((b,(840,b[1]),(840,300),(780,300)),fill=ink.INK,width=3)
            d.rounded_rectangle((685,255,835,315),radius=8,fill=WHITE,outline=BLUE,width=3)
            txt(d,(760,283),f'{value:g} V',38,BLUE,anchor='mm',bold=True)
            for (x,y),mark,color in [(a,'+',RED),(b,'−',ink.INK)]:
                offset=-10 if a==b and mark=='+' else 0
                d.ellipse((x-7+offset,y-7,x+7+offset,y+7),fill=color)
                txt(d,(x-36 if a==b and mark=='+' else x+13,y+12),mark,26,color)
    if bid=='b20':
        txt(d,(260,455),'重接示意 · 移动期间不通电',28,RED)
    elif bid=='b23':
        txt(d,(240,455),'只看断开后的直流稳态',28,RED)
    else:
        txt(d,(240,455),'计算观察窗 · 非实测',28,MUTED)
    return img


def water_panel(d,box,t):
    x,y,w,h=box
    points=((x+30,y+h/2),(x+30,y+20),(x+w-30,y+20),(x+w-30,y+h-20),(x+30,y+h-20),(x+30,y+h/2))
    d.line(points,fill='#70a7b4',width=16,joint='curve')
    d.ellipse((x+3,y+h/2-27,x+57,y+h/2+27),fill=WHITE,outline=BLUE,width=3)
    txt(d,(x+30,y+h/2),'泵',25,BLUE,anchor='mm')
    d.line(((x+w*.4,y+20),(x+w*.7,y+20)),fill=GOLD,width=7)
    for i in range(10):
        px,py=point_on(points,i/10+t*.045)
        d.ellipse((px-4,py-4,px+4,py+4),fill=BLUE)
    txt(d,(x+w*.52,y+65),'窄管',28,GOLD,anchor='mm')


def notes(beat,t,w,h):
    img=Image.new('RGB',(w,h),PAPER)
    d=ImageDraw.Draw(img)
    s=state(beat,t)
    n=s['number']
    m=s['model']
    wide=w>700
    size=38 if wide else 32
    y=18
    headlines={3:['跟着笔，认标号和参数'],8:['逐个揭开三处读数'],13:['黑表笔固定在 C'],
        14:['表笔跨在哪两个点？'],15:['先合总阻值，再算电流'],16:['电压要属于同一只电阻'],
        18:['功率账 · 共用同一刻度'],19:['功率 × 时间 = 能量'],21:['交换后，核对两件事'],
        22:['电源不动，两只电阻加倍'],23:['断开后：电流与电压分开看'],26:['一起核对电荷与能量']}
    for i,line in enumerate(headlines.get(n,beat['lesson']['on_screen'])):
        y+=wrap(d,(18,y),line,w-36,size,BLUE if i==0 else ink.INK,bold=i==0)+10
    top=max(145,y+12)
    if n in (1,2,3):
        if n==1:
            txt(d,(w/2,top+55),'P  ?  Q  ?  T',46,GOLD,anchor='mm',bold=True)
            txt(d,(w/2,top+130),'先猜，再揭晓',34,MUTED,anchor='mm')
        else:
            for i,(label,role) in enumerate([('V1','提供电压'),('R1 + R2','限制整圈电流'),('S1','接通 / 断开')]):
                yy=top+i*65
                txt(d,(24,yy),label,32,BLUE,bold=True)
                txt(d,(220 if wide else 175,yy),role,29)
    elif n in (4,5):
        if n==4:
            ink.arrow(d,(55,top+50),(w-70,top+50))
            ink.arrow(d,(w-70,top+125),(55,top+125))
            txt(d,(w/2,top+85),'去程 + 回程',34,BLUE,anchor='mm')
        else:
            write(img,'1 mA = 1 mC/s',(25,top+30),progress(beat,'unit',t,3),31)
            txt(d,(25,top+110),'每秒通过多少电荷',32,MUTED)
    elif n==6:
        water_panel(d,(15,top,w-30,min(230,h-top-55)),t)
        txt(d,(25,h-35),'类比：仅比较压差与流量',27,MUTED)
    elif n==7:
        ink.arrow(d,(60,top+35),(w-50,top+35),GOLD)
        txt(d,(60,top+60),'约定电流方向',31,GOLD)
        ink.arrow(d,(w-50,top+140),(60,top+140),BLUE)
        txt(d,(60,top+160),'金属电子漂移方向',31,BLUE)
    elif n in (8,10,26):
        for i,(name,value) in enumerate(zip(('P','Q','T'),s['readings'], strict=False)):
            xx=30+i*(w-60)/3 if n==26 and wide else 30
            yy=top+20 if n==26 and wide else top+20+i*62
            txt(d,(xx,yy),name,38,BLUE,bold=True)
            txt(d,(xx+80,yy),'?' if value is None else f'{value:g} mA',40,GOLD,bold=True)
        if n==26:
            write(img,'1 V + 4 V = 5 V',(25,top+120 if wide else min(h-65,top+230)),progress(beat,'r2',t,2.4),29)
    elif n==9:
        txt(d,(25,top),'假设小窗',30,RED,bold=True)
        yy=top+80
        ink.arrow(d,(25,yy),(115,yy),BLUE)
        d.rounded_rectangle((125,yy-30,w-125,yy+60),radius=12,outline=RED,width=3)
        ink.arrow(d,(w-115,yy),(w-25,yy),BLUE,width=2)
        count=min(12,int(max(0,t-cue(beat,'hypothesis'))*1.2))
        for i in range(count):
            x=145+(i%5)*28
            py=yy-10+(i//5)*22
            d.ellipse((x,py,x+10,py+10),fill=GOLD)
        txt(d,(25,yy+80 if wide else yy+95),'进多出少 → 电荷积累',30,RED)
        txt(d,(25,min(h-38,yy+140)),'这不符合直流稳态',30,BLUE)
    elif n==11:
        for i,(label,mode) in enumerate([('A','串联'),('V','两点间')]):
            yy=top+25+i*100
            if i==0:
                d.line((30,yy,w-30,yy),fill=BLUE,width=4)
            else:
                d.line([(30,yy+45),(100,yy+45),(100,yy),(w-100,yy),(w-100,yy+45),(w-30,yy+45)],fill=BLUE,width=3)
                d.line((30,yy+45,w-30,yy+45),fill=BLUE,width=3)
                d.rectangle((w/2-40,yy+33,w/2+40,yy+57),fill=WHITE,outline=GOLD,width=3)
            d.ellipse((w/2-30,yy-30,w/2+30,yy+30),fill=WHITE,outline=BLUE,width=3)
            txt(d,(w/2,yy),label,35,BLUE,anchor='mm')
            txt(d,(30,yy+65),mode,29)
    elif n in (12,13,14):
        if n==12:
            txt(d,(30,top+20),'先定两点，再报电压',33,BLUE)
            write(img,'C = 0 V',(30,top+95),progress(beat,'nodes',t,2.5),38)
        elif n==13:
            active=2 if t>=cue(beat,'c') else 1 if t>=cue(beat,'b') else 0
            for i,(label,value) in enumerate(zip(('A','B','C'),(5,4,0), strict=False)):
                if i>active:
                    continue
                txt(d,(30,top+i*68),f'{label} − C',34,BLUE)
                txt(d,(230,top+i*68),f'{value} V',38,GOLD,bold=True)
        else:
            write(img,'5 − 4 = 1 V',(25,top+25),progress(beat,'r1',t,2.8),34)
            write(img,'4 − 0 = 4 V',(25,top+125),progress(beat,'r2',t,2.8),34)
    elif n in (15,16):
        if n==15:
            write(img,'1 kΩ + 4 kΩ = 5 kΩ',(20,top+10),progress(beat,'sum',t,2),26)
            write(img,'I = 5 V ÷ 5 kΩ',(20,top+82),progress(beat,'formula',t,2.5),30)
            write(img,'I = 1 mA',(20,top+166),progress(beat,'result',t,1.9),36)
        else:
            write(img,'R1: 1 V',(25,top+35),progress(beat,'r1',t,2),36)
            write(img,'R2: 4 V',(25,top+130),progress(beat,'r2',t,2),36)
    elif n in (17,18,19):
        if n==17:
            txt(d,(25,top),'电源',34,BLUE)
            ink.arrow(d,(130,top+18),(w-130,top+18),GOLD)
            txt(d,(w-115,top),'电阻',34,GOLD)
            txt(d,(25,top+85),'电能 → 热',46,GOLD,bold=True)
            txt(d,(25,top+165),'电荷流量仍连续',32,BLUE)
        else:
            unit='mW' if n==18 else 'mJ'
            for i,(label,value,name) in enumerate([('电源',5,'source'),('R1',1,'r1'),('R2',4,'r2')]):
                yy=top+i*65
                q=progress(beat,name,t,.8) if n==18 else progress(beat,'energy',t,1.)
                txt(d,(15,yy),label,28,BLUE)
                x=100
                length=(w-240)*value/5*q
                d.rounded_rectangle((x,yy+5,x+max(1,length),yy+30),radius=7,fill=GOLD if i else BLUE)
                if q>=1:
                    txt(d,(w-125,yy),f'{value} {unit}',29)
            txt(d,(18,min(h-38,top+215)),'共用刻度 · 非温度' if n==18 else '计算窗口：1 s',28,MUTED)
    elif n in (20,21,22,23):
        if n==20:
            txt(d,(25,top+15),'总电流：?',40,GOLD)
            txt(d,(25,top+100),'B点电压：?',40,GOLD)
        elif n==21:
            txt(d,(25,top+10),'总电流 1 mA',40,BLUE)
            if t>=cue(beat,'mid'):
                txt(d,(25,top+90),'B：4 V → 1 V',42,GOLD,bold=True)
                txt(d,(25,top+175),'R1、R2的压降各自不变',29,MUTED)
        elif n==22:
            txt(d,(25,top+15),f'整圈：{m["currents_ma"][0]:g} mA',46,GOLD,bold=True)
            txt(d,(25,top+100),'压降：1 V + 4 V',38,BLUE)
            txt(d,(25,top+180),'电源仍为 5 V',31,MUTED)
        else:
            txt(d,(25,top+15),f'I = {m["currents_ma"][0]:g} mA',44,BLUE)
            if t>=cue(beat,'voltage'):
                txt(d,(25,top+100),'开关：5 V',44,GOLD,bold=True)
    elif n==24:
        cy=top+120
        cx=w/2
        ink.arrow(d,(cx,cy+55),(cx,cy),BLUE)
        ink.arrow(d,(cx,cy),(75,cy-65),GOLD)
        ink.arrow(d,(cx,cy),(w-75,cy-65),GOLD)
        txt(d,(75,cy-104),'I左',29,GOLD,anchor='mm')
        txt(d,(w-75,cy-104),'I右',29,GOLD,anchor='mm')
        txt(d,(cx+25,cy+20),'I总',29,BLUE)
        txt(d,(25,min(h-42,cy+120)),'I总 = I左 + I右',34,BLUE)
    elif n==25:
        txt(d,(25,top+10),'P ___  Q ___  T ___',34,GOLD)
        txt(d,(25,top+90),'R1 ___ V  R2 ___ V',34,BLUE)
        txt(d,(25,top+170),'按暂停，自己讲一遍',31,MUTED)
    else:
        txt(d,(25,top+15),'卷一 · 第0章 · 第2讲',34,BLUE)
        write(img,'V = I R',(25,top+100),max(0,min(1,(t-2)/3)),46)
    return img


def draw(img,geo,beat,t,source_t=None):
    board=base_circuit(beat,t)
    s=state(beat,t)
    if s['bid'] in {'b13','b14'}:
        # Push toward the two probe endpoints, then restore the complete loop.
        amount=ink.ease((t-.5)/1.2)*(1-ink.ease((t-beat['vo_dur']+2.4)/1.4))
        original=board
        crop=(170*amount,40*amount,900,510-56*amount)
        board=original.crop(tuple(round(v) for v in crop)).resize((900,510),Image.Resampling.LANCZOS)
        if amount>.1:
            overview=original.resize((243,138),Image.Resampling.LANCZOS)
            board.paste(overview,(12,350))
    d=ImageDraw.Draw(img)
    if geo.portrait:
        bounds=(44,268,1036,1320)
        d.rounded_rectangle(bounds,radius=22,fill=PAPER)
        txt(d,(72,292),beat['title'],38,BLUE,bold=True)
        img.paste(board.resize((960,544),Image.Resampling.LANCZOS),(60,350))
        panel=notes(beat,t,920,392)
        img.paste(panel,(80,910))
    else:
        bounds=(56,132,1864,850)
        d.rounded_rectangle(bounds,radius=22,fill=PAPER)
        txt(d,(88,148),beat['title'],38,BLUE,bold=True)
        img.paste(board.resize((1116,632),Image.Resampling.LANCZOS),(76,207))
        panel=notes(beat,t,600,600)
        img.paste(panel,(1235,220))
    # Whole-scene labels and parameters stay inside the camera-safe layout.
    if s['bid']=='b23':
        d=ImageDraw.Draw(img)
        alpha=ink.ease((t-.5)/.9)*(1-ink.ease((t-beat['vo_dur']+2)/1.1))
        if alpha>0:
            box=(geo.w-340,geo.top+70,geo.w-80,geo.top+125)
            d.rounded_rectangle(box,radius=12,fill=BLUE)
            txt(d,(box[0]+18,box[1]+10),'先看表笔接在哪',27,WHITE)
    if beat.get('chapter_start') and t<1.7:
        p=ink.ease(t/.35)*(1-ink.ease((t-1.3)/.4))
        x=round(-350+390*p)
        d=ImageDraw.Draw(img)
        d.rounded_rectangle((x,geo.top-54,x+330,geo.top-8),radius=10,fill=GOLD)
        txt(d,(x+18,geo.top-47),'看一个变化，算一笔账',26,WHITE)
