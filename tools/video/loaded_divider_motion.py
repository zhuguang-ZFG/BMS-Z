"""Spoken events and diagrams for the chapter 0 loaded divider."""
from functools import lru_cache
import math

from PIL import Image, ImageDraw

import common
import lesson_motion as pen
import loaded_divider_review as art
import open_divider_motion as board
import precharge_director as ink

# Each trigger must occur exactly once in the approved narration.
CUES = {
    'b01': [('source','十二伏电源'), ('probe','红笔按在中点'), ('ask','你猜它能看出')],
    'b02': [('loop','走通一整圈'), ('source','零点六毫安'), ('meter','正六伏'), ('load','填零')],
    'b03': [('switch','开关合上了'), ('ask','画两支小箭头')],
    'b04': [('upper','过了闭合的开关'), ('lower','沿下端的线往左'), ('both','两只电阻共用同一对端点')],
    'b05': [('fold','盖住 B 到 C 这段'), ('mark','纸片上写五千欧'), ('upper','上面那只十千欧')],
    'b06': [('total','一共十五千欧'), ('source','得零点八毫安'), ('ask','表头还遮着')],
    'b07': [('drop','压降就是八伏'), ('meter','到了 B 点还剩四伏'), ('check','从下往上验一遍')],
    'b08': [('unfold','纸片拿掉'), ('fork','下面一支去'), ('ask','另两支箭头旁留两格')],
    'b09': [('voltage','是四伏'), ('branch','各得零点四毫安'), ('mark','进来零点八')],
    'b10': [('load','多了一支零点四毫安'), ('lower','自己少了零点二'), ('upper','由电源多送出来')],
    'b11': [('drop','答两伏'), ('basis','写在分母'), ('ratio','是三分之一')],
    'b12': [('port','露 B 和 C'), ('meter','表上回到六伏'), ('look','从这两个接线柱往盒子里看')],
    'b13': [('zero','画一段导线'), ('lower','从 B 向下'), ('upper','从 B 向上'), ('result','输出电阻是五千欧')],
    'b14': [('work','通电的工作图'), ('zero','置零那张图'), ('result','碰巧都是五千欧')],
    'b15': [('port','画一个六伏电源'), ('branch','流零点四毫安'), ('meter','端口剩四伏')],
    'b16': [('drop','两次读数相差两伏'), ('branch','除以零点四毫安'), ('result','恰好五千欧')],
    'b17': [('change','换成一百千欧'), ('ask','再猜一句')],
    'b18': [('ratio','六伏乘一百'), ('meter','约五点七一四伏'), ('ask','猜哪支箭头会细得多')],
    'b19': [('lower','下臂约零点五七一毫安'), ('load','负载只有零点零五七毫安'), ('upper','上臂约零点六二九毫安'), ('exact','未舍入的数')],
    'b20': [('port','把 A 写成 in'), ('lower','下臂那行的两端'), ('load','另起一行写负载')],
    'b21': [('meter','接十千欧那份给四伏'), ('sign','负的零点零零零八安'), ('source','电源向外送出的电流')],
    'b22': [('switch','开关断开'), ('meter','表又回到六伏'), ('ask','遮住笔记'), ('next','下一讲把黑表笔')],
}


def effects(beat):
    result = []
    for name, phrase in CUES[beat['id']]:
        if beat['vo'].count(phrase) != 1:
            raise ValueError(f"{beat['id']} needs exactly one spoken cue for {phrase}")
        result.append({'name': name, 'phrase': phrase, 'duration': .75,
                       'sound': 'write' if name in {'mark','total','exact','ratio'} else 'mark',
                       'quiet': name == 'ask'})
    return result


PLATES = common.EPISODES / art.SLUG / 'divider-plates'


def states(lesson):
    case, view, reading = (lesson[k] for k in ('model_case','view','readout'))
    final = (case, view, reading)
    hidden = (case, view, 'guess')
    steps = {
        'b02': [(None, hidden), ('meter', final)],
        'b03': [(None, ('open','bench','voltage')), ('switch', final)],
        'b05': [(None, (case,'parallel','guess')), ('mark', final)],
        'b06': [(None, hidden), ('source', final)],
        'b07': [(None, (case,view,'source')), ('meter', final)],
        'b12': [(None, ('loaded_10k','bench','voltage')), ('meter', final)],
        'b13': [(None, ('open','bench','guess')), ('zero', final)],
        'b14': [(None, (case,'parallel','guess')), ('zero', final)],
        'b15': [(None, hidden), ('meter', final)],
        'b17': [(None, ('loaded_10k','bench','guess')), ('change', final)],
        'b18': [(None, hidden), ('meter', final)],
        'b21': [(None, hidden), ('meter', final)],
        'b22': [(None, ('loaded_10k','bench','voltage')), ('switch', hidden), ('meter',final)],
    }
    return steps.get(lesson['id'], [(None, final)])


def visible_state(beat, seconds):
    cues = {event['name']:event['second'] for event in beat['effect_cues']}
    return next(value for name, value in reversed(states(beat['lesson']))
                if name is None or seconds >= cues[name])


def plate_name(state):
    return '-'.join(state) + '.png'


@lru_cache(maxsize=64)
def plate(state):
    with Image.open(PLATES / plate_name(state)) as image:
        return image.convert('RGB')


@lru_cache(maxsize=96)
def sized_plate(state, size):
    return plate(state).resize(size, Image.Resampling.LANCZOS)


ROW_CUES = {
    'b01':('source','probe'),'b02':('source','load'),'b03':(None,'ask'),
    'b04':('upper','lower'),'b05':('mark','upper'),'b06':('source','ask'),
    'b07':('drop','meter'),'b08':('unfold','fork'),'b09':('voltage','branch'),
    'b10':('upper','lower'),'b11':('drop','ratio'),'b12':('port','meter'),
    'b13':('zero','upper'),'b14':('work','zero'),'b15':('port','branch'),
    'b16':('branch','result'),'b17':('change','ask'),'b18':('ratio','meter'),
    'b19':('load','upper'),'b20':('lower','load'),'b21':('meter','sign'),'b22':('meter','ask'),
}


@lru_cache(maxsize=6)
def drawing_paths(width, name):
    paths = {
        'base': [[(48,115),(48,42),(198,42),(198,64)],[(188,64),(208,64),(208,105),(188,105),(188,64)],
                 [(198,105),(198,188)],[(188,188),(208,188),(208,229),(188,229),(188,188)],
                 [(198,229),(198,264),(48,264),(48,174)],
                 [(48+29*math.cos(i*math.tau/48),144+29*math.sin(i*math.tau/48)) for i in range(49)],
                 [(198,145),(427,145)],[(198,264),(427,264)],[(321,145),(321,155),(306,174)],
                 [(321,180),(321,196)],[(311,196),(331,196),(331,237),(311,237),(311,196)],[(321,237),(321,264)]],
        'upper': [[(321,196),(321,145),(198,145)]],
        'lower': [[(321,237),(321,264),(198,264)]],
        'zero_lower': [[(427,145),(198,145),(198,264),(427,264)]],
        'zero_upper': [[(427,145),(198,145),(198,42),(48,42),(48,264),(427,264)]],
    }
    factor = width / 610
    return tuple((tuple((x*factor,y*factor) for x,y in path),
                  art.BLUE if name=='base' else art.GOLD, max(2, round(2.4*factor)))
                 for path in paths[name])


FOCUS = {'b03':('switch',.55,.48),'b06':('source',.31,.46),'b07':('meter',.84,.48),
         'b08':('fork',.38,.47),'b12':('port',.66,.48),'b15':('meter',.84,.48),
         'b17':('change',.56,.58),'b18':('meter',.84,.48),'b21':('sign',.23,.48)}


def circuit_frame(beat, t, size, *, tall=False):
    bid = beat['lesson']['id']
    state = visible_state(beat,t)
    if tall and state[1]=='compare':
        state = (state[0],'compare-tall',state[2])
    base = sized_plate(state,size)
    if bid=='b01' and t < 5.15:
        page = Image.new('RGB',size,art.PAPER)
        board.pen_trace(page, drawing_paths(size[0],'base'), board.advance(t,0,4.4))
        return Image.blend(page,base,board.advance(t,4.4,.75)) if t>4.4 else page
    traces = {'b04':(('upper','upper'),('lower','lower')), 'b13':(('lower','zero_lower'),('upper','zero_upper'))}
    if bid in traces:
        for event,route in traces[bid]:
            p = board.advance(t,board.cue_at(beat,event),2.15)
            if 0 < p < 1:
                page = base.copy()
                board.pen_trace(page,drawing_paths(size[0],route),p)
                return page
    if bid in FOCUS:
        key,x,y = FOCUS[bid]
        delta=t-board.cue_at(beat,key)
        zoom=.085*ink.ease(delta/.8)*(1-ink.ease((delta-2.7)/.85))
        if zoom>.001:
            w,h=size
            # Both probe sockets and V1 remain in frame during the move.
            left=min(zoom*x, .025)
            right=max(1-zoom*(1-x),.968)
            return base.resize(size, Image.Resampling.BILINEAR,
                               box=(w*left,h*(1-right+left)*y,w*right,h*(1-(1-right+left)*(1-y))))
    return base


LEDGER = {
    'b09': [('mark','电流单位 mA'),('mark','0.8 = 0.4 + 0.4')],
    'b15': [('meter','红 B 黑 C   +4 V')],
    'b19': [('lower','下臂 I₂ ≈ 0.571 mA'),('load','负载 IL ≈ 0.057 mA'),
            ('upper','上臂 I₁ ≈ 0.629 mA'),('exact','精确值（mA） 22/35 = 20/35 + 2/35')],
    'b21': [('source','供出 0.8 mA')],
}


def layout(tall):
    if tall:
        return (44,265,1036,1320), (70,283), (64,350), (952,509), (64,879), (952,420)
    return (54,130,1866,850), (82,145), (75,221), (1086,580), (1203,210), (636,604)


@lru_cache(maxsize=300)
def text_item(value,width,size,bold):
    face = common.font('bold' if bold else 'text',size)
    while face.getlength(value) > width-62 and size>18:
        size-=1
        face=common.font('bold' if bold else 'text',size)
    return size,face


def note_rows(lesson, width, height):
    small=height<500
    bid=lesson['id']
    rows=[]
    for i,(name,txt) in enumerate(zip(ROW_CUES[bid],lesson['on_screen'], strict=False)):
        rows.append((name,txt,62+i*(70 if small else 83),36 if small else 33,i==0))
    for i,(name,txt) in enumerate(LEDGER.get(bid,())):
        rows.append((name,txt,(212 if small else 264)+i*(43 if small else 56),
                     (36 if bid=='b09' and i==1 else 27),False))
    return rows


def note_panel(beat,t,size):
    w,h=size
    lesson=beat['lesson']
    page=Image.new('RGB',size,art.PAPER)
    d=ImageDraw.Draw(page)
    tips=[]
    for idx,(event,text,y,px,bold) in enumerate(note_rows(lesson,w,h)):
        start=board.cue_at(beat,event)
        if lesson['id']=='b09' and idx==3:
            start+=.7
        progress=board.advance(t,start,1.6)
        if progress<=0:
            continue
        px, font=text_item(text,w,px,bold)
        # Keep handwriting in the same column as the typeset lines.
        px_ink=min(px,int((w-62)/max(1,len(text)*.78)))
        strokes=board.line_strokes(text,(30,y),px_ink)
        if strokes:
            tip=ink.trace_strokes(page,strokes,progress)
            if tip:
                tips.append((start,tip))
        else:
            d.text((30,y),text,fill=art.BLUE if bold else art.INK,font=font,anchor='lt')
    if tips:
        pen.draw_pen(page,*max(tips)[1])
    if beat['hold'] and t>=beat['vo_dur'] and lesson['id'] not in LEDGER:
        d.line((30,h-114,w-40,h-114),fill='#b6c1b6',width=2)
        pen.txt(d,(30,h-105),'留给你自己算',24,art.MUTED)
    pen.txt(d,(30,h-43),'理想直流稳态',24,art.MUTED)
    return page


def draw(image,geo,beat,t):
    bounds,title,board_xy,board_size,note_xy,note_size=layout(geo.portrait)
    d=ImageDraw.Draw(image)
    d.rounded_rectangle(bounds,radius=22,fill=art.PAPER)
    pen.txt(d,title,beat['title'],38,art.BLUE,bold=True)
    if visible_state(beat,t)[1]=='compare':
        pos,size=((290,356),(500,937)) if geo.portrait else ((248,213),(1396,626))
        image.paste(circuit_frame(beat,t,size,tall=geo.portrait),pos)
        return
    image.paste(circuit_frame(beat,t,board_size),board_xy)
    image.paste(note_panel(beat,t,note_size),note_xy)
