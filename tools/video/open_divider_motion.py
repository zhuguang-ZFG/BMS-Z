"""Word cues for the two-arm divider lesson, shared by narration and animation."""
from __future__ import annotations

from functools import lru_cache
import math

from PIL import Image, ImageDraw

import common
import current_loop_model
import lesson_motion as pen
import open_divider_ink
import open_divider_review as art
import precharge_director as ink

CUES = {
    'b01': [('pin', '空着的接线柱'), ('ask', '你会碰哪两个点')],
    'b02': [('upper', '一千欧的上臂'), ('lower', '四千欧的下臂'), ('input', '红笔碰 A'), ('output', '红笔挪到 B')],
    'b03': [('port', '接线柱就到头了'), ('loop', '回线一直通到电源'), ('mark', '电流等于零')],
    'b04': [('arms', '电流从上臂过来'), ('mark', '右边是零'), ('same', '都可以叫 I')],
    'b05': [('upper', '从 A 到 B 降一段'), ('lower', 'B 到 C 又降一段'), ('mark', '用一个大括号')],
    'b06': [('upper', '上臂的压降'), ('lower', '下臂的压降'), ('mark', '把它提到括号外')],
    'b07': [('whole', '两边同时除以总阻值'), ('mark', '电流等于输入电压')],
    'b08': [('port', '黑笔夹回 C'), ('span', '四千欧的下臂'), ('mark', '电流乘下臂阻值')],
    'b09': [('sub', '填进 I 的位置'), ('mark', '把输入电压写在前面'), ('numerator', '上面是下臂'), ('denominator', '下面是两臂相加')],
    'b10': [('cells', '合起来一共五份'), ('mark', '下臂占五份里的四份')],
    'b11': [('port', '把红笔放在 B'), ('mark', '所以分子写 R 二')],
    'b12': [('ask', '读数会靠哪一头')],
    'b13': [('cells', '上臂一格'), ('result', '读正四伏'), ('mark', '留意单位')],
    'b14': [('current', '整圈流一毫安'), ('upper', '降一伏'), ('result', 'B 正好剩四伏')],
    'b15': [('move', '红笔放到 A'), ('result', '恰好就是一伏')],
    'b16': [('change', '上臂从一千欧改成两千欧'), ('ask', '写两行预测')],
    'b17': [('total', '一共一万欧'), ('current', '降到半毫安')],
    'b18': [('result', '得到四伏'), ('ratio', '还是五分之四')],
    'b19': [('change', '上臂四千欧'), ('ask', '先猜 B 的电位')],
    'b20': [('result', '每段两点五伏'), ('mark', '比例正好一半')],
    'b21': [('load', '接一只负载电阻'), ('mark', '电流要分给下臂和负载')],
    'b22': [('ideal', '取用的电流为零'), ('load', '真实电压表有输入电阻'), ('mark', '多了一条并联支路')],
    'b23': [('ask', '你先指出输出端'), ('blank', '接着写两行')],
    'b24': [('port', '红笔在 B'), ('result', '得到四伏'), ('next', '下一讲，书上的电源换成十二伏')],
}


def effects(beat):
    result = []
    for name, phrase in CUES[beat['id']]:
        if beat['vo'].count(phrase) != 1:
            raise ValueError(f"Expected one narration cue in {beat['id']}: {phrase}")
        result.append({'name': name, 'phrase': phrase, 'duration': .8,
                       'sound': 'write' if name in {'mark', 'numerator', 'denominator'} else 'mark',
                       'quiet': name in {'ask', 'blank'}})
    return result


# Between words the physical circuit holds its last state. The node labels on
# b14 are delayed along with the spoken cross-check. Predictions get no digits.
def states(lesson):
    case, view, readout = (lesson[k] for k in ('model_case', 'view', 'readout'))
    final = (case, view, readout, False)
    initial = (case, 'ports', 'none', False)
    masked = (case, view, 'bc', False)
    hold = (case, view, 'none', False)
    moves = {
        'b02': [('input', (case, view, 'ac', False)), ('output', final)],
        'b03': [('mark', final)],
        'b04': [('arms', (case, 'whole', 'none', False)), ('mark', final)],
        'b08': [('port', masked)],
        'b13': [(None, masked), ('result', final)],
        'b14': [(None, hold), ('current', final), ('result', (case, view, readout, True))],
        'b15': [('move', (case, view, 'ab', False)), ('result', final)],
        'b16': [(None, ('base', view, 'bc', False)), ('change', final)],
        'b17': [(None, (case, view, 'bc', False)), ('current', final)],
        'b18': [(None, (case, 'whole', 'current', False)), ('result', final)],
        'b20': [(None, masked), ('result', final)],
        'b21': [('load', final)],
        'b22': [('load', final)],
        'b24': [(None, masked), ('result', final)],
    }
    if lesson['id'] not in moves:
        return [(None, final)]
    sequence = moves[lesson['id']]
    return sequence if sequence[0][0] is None else [(None, initial), *sequence]


def visible_state(beat, seconds):
    cues = {event['name']:event['second'] for event in beat['effect_cues']}
    choices = states(beat['lesson'])
    return next(state for name, state in reversed(choices) if name is None or seconds >= cues[name])


def plate_name(state):
    case, view, reading, nodes = state
    return f'{case}-{view}-{reading}{"-nodes" if nodes else ""}.png'


PLATES = common.EPISODES / art.SLUG / 'divider-plates'


@lru_cache(maxsize=64)
def plate(state):
    from PIL import Image
    with Image.open(PLATES / plate_name(state)) as image:
        return image.convert('RGB')


ROW_CUES = {
    'b01': ('pin', 'ask'), 'b02': ('input', 'output'), 'b03': ('port', 'mark'),
    'b04': ('arms', 'same'), 'b05': ('mark', 'mark'), 'b06': ('upper', 'mark'),
    'b07': ('mark', 'whole'), 'b08': ('mark', 'port'), 'b09': ('mark', 'denominator'),
    'b10': ('mark', 'mark'), 'b11': ('port', 'mark'), 'b12': (None, 'ask'),
    'b13': ('result', 'mark'), 'b14': ('current', 'result'), 'b15': ('result', 'move'),
    'b16': ('change', 'ask'), 'b17': ('current', 'total'), 'b18': ('result', 'ratio'),
    'b19': ('change', 'ask'), 'b20': ('mark', 'result'), 'b21': ('mark', 'mark'),
    'b22': ('load', 'mark'), 'b23': ('ask', 'blank'), 'b24': ('port', 'next'),
}


def cue_at(beat, key):
    if key is None:
        return 0.
    return next(e['second'] for e in beat['effect_cues'] if e['name'] == key)


def advance(seconds, start, duration=1.25):
    return min(1., max(0., (seconds-start)/duration))


def line_strokes(text, xy, size):
    value = text.translate(str.maketrans({'₁':'1', '₂':'2', '　':' ', '−':'−'}))
    if all(c == ' ' or c in pen.EXTRA or c in ink.GLYPHS for c in value):
        return pen.lettering(value, xy, size)
    return None


def pen_trace(image, strokes, progress):
    tip = ink.trace_strokes(image, strokes, progress)
    if tip:
        pen.draw_pen(image, *tip)


def origin_strokes(scale):
    wires = [
        [(60,127),(60,40),(260,40),(260,74)], [(246,74),(274,74),(274,120),(246,120),(246,74)],
        [(260,120),(260,185)], [(246,185),(274,185),(274,231),(246,231),(246,185)],
        [(260,231),(260,263),(60,263),(60,183)],
        [(60+28*math.cos(i*math.tau/48),155+28*math.sin(i*math.tau/48)) for i in range(49)],
        [(260,148),(412,148)], [(260,263),(412,263)],
    ]
    for y in (148,263):
        wires.append([(412+5*math.cos(i*math.tau/24),y+5*math.sin(i*math.tau/24)) for i in range(25)])
    return tuple((tuple((x*scale,y*scale) for x,y in points),pen.BLUE,round(3*scale)) for points in wires)


@lru_cache(maxsize=8)
def opening_ink(width):
    return origin_strokes(width/600)


@lru_cache(maxsize=64)
def sized_plate(state, size):
    return plate(state).resize(size, Image.Resampling.LANCZOS)


def circuit_frame(beat, t, size):
    lesson = beat['lesson']
    state = visible_state(beat, t)
    original = sized_plate(state, size)
    bid = lesson['id']
    scale = size[0]/600
    if bid == 'b01' and t < 4.6:
        page = Image.new('RGB', size, art.PAPER)
        pen_trace(page, opening_ink(size[0]), advance(t, 0, 3.85))
        return Image.blend(page, original, advance(t, 3.85, .75)) if t>3.85 else page
    if bid == 'b24' and t >= cue_at(beat, 'next'):
        page = Image.new('RGB', size, art.PAPER)
        d = ImageDraw.Draw(page)
        pen.txt(d, (size[0]*.13,size[1]*.23), '下一讲的电路', 44, pen.BLUE, bold=True)
        pen.txt(d, (size[0]*.13,size[1]*.44), '12 V 输入  ·  R1 = R2 = 10 kΩ', 39, ink.INK)
        pen.txt(d, (size[0]*.13,size[1]*.66), '先预测空载电压，再接第三只电阻。', 32, pen.MUTED)
        return page
    focus = {'b02':'output','b08':'span','b11':'port','b13':'result','b15':'move',
             'b18':'result','b20':'result','b21':'load','b22':'load'}.get(bid)
    if focus:
        start = cue_at(beat,focus)
        push = ink.ease((t-start)/.8)*(1-ink.ease((t-start-3.)/.9))
        amount = .045*push
        if amount > .0005:
            w,h = size
            return original.resize(size, Image.Resampling.BICUBIC,
                box=(w*amount*.74,h*amount*.63,w*(1-amount*.26),h*(1-amount*.37)))
    if bid in {'b03','b04','b05','b06','b07'} and t < beat['vo_dur']:
        page = original.copy()
        d = ImageDraw.Draw(page)
        loop = ((61,122),(61,40),(260,40),(260,263),(60,263),(60,184))
        for i in range(9):
            x,y = pen.point_on(loop, i/9+(beat['start']+t)*.065)
            if x==260 and (73<y<121 or 184<y<232):
                continue
            x,y = x*scale,y*scale
            d.ellipse((x-3,y-3,x+3,y+3),fill=pen.GOLD)
        return page
    return original


def note_geometry(width, height):
    return (24, 34, 121, 230) if width < 700 else (30, 24, 103, 204)


def notes(beat, t, width, height):
    page = Image.new('RGB', (width,height), ink.PAPER)
    d = ImageDraw.Draw(page)
    lesson, bid = beat['lesson'], beat['lesson']['id']
    x, y1, y2, visual_y = note_geometry(width,height)
    # Only one nib is visible when two clauses share a spoken trigger.
    tips = []
    for index,(label,name,y) in enumerate(zip(lesson['on_screen'],ROW_CUES[bid],(y1,y2), strict=False)):
        start = cue_at(beat,name)
        if index and name == ROW_CUES[bid][0]:
            start += 1.45
        p = advance(t,start,1.3)
        if p <= 0:
            continue
        if bid == 'b09' and index == 0:
            continue
        size = min(39,max(22,round((width-2*x)/(max(1,len(label))*.78))))
        strokes = line_strokes(label,(x,y),size)
        if strokes:
            tip = ink.trace_strokes(page,strokes,p)
            if tip:
                tips.append((start,tip))
        else:
            pen.wrap(d,(x,y),label,width-x*2,34 if width<700 else 36,
                     pen.BLUE if index==0 else ink.INK,bold=index==0)
    if bid == 'b09':
        # The horizontal fraction rule, numerator and denominator have different
        # word cues, so the audience sees the substitution as it is spoken.
        paper = Image.new('RGB',(600,164),ink.PAPER)
        strokes = open_divider_ink.fraction_groups()
        triggers = [(cue_at(beat,'mark'),1.8),(cue_at(beat,'mark')+1.9,.45),
                    (cue_at(beat,'numerator'),1.0),(cue_at(beat,'denominator'),1.15)]
        for group,(start,length) in zip(strokes,triggers, strict=False):
            p = advance(t,start,length)
            if p:
                pen_trace(paper,group,p)
        page.paste(paper,(0,visual_y-22))
    if tips:
        pen.draw_pen(page,*max(tips)[1])
    stages = {'b10':'cells','b13':'result','b18':'ratio','b20':'mark'}
    if bid in stages and t >= cue_at(beat,stages[bid]):
        m = current_loop_model.open_divider_evidence()[lesson['model_case']]
        count = 2 if m['fraction'] == .5 else 10 if lesson['model_case']=='both_doubled' else 5
        upper = round(count*(1-m['fraction']))
        first = cue_at(beat,stages[bid])
        cell = (width-2*x)/count
        for i in range(count):
            left = round(x+cell*i)
            frac = advance(t,first+.07*i,.32)
            if frac:
                d.rounded_rectangle((left,visual_y,left+max(2,round((cell-4)*frac)),visual_y+37),
                                    radius=3,fill='#e2be80' if i<upper else '#8db8ad')
        pen.txt(d,(x,visual_y+56),f'上臂 {m["r1_ohm"]/1000:g} kΩ',25,pen.GOLD)
        pen.txt(d,(width-x,visual_y+56),f'下臂 {m["r2_ohm"]/1000:g} kΩ',25,pen.BLUE,'ra')
    elif bid in {'b01','b12','b16','b19','b23'} and t >= beat['vo_dur']:
        for dy in (0,54):
            d.line((x,visual_y+dy,width-x,visual_y+dy),fill='#b4bab0',width=2)
    pen.txt(d,(x,height-48),'表的输入支路 · 等效示意' if bid=='b22' else '理想直流模型 · 教学示意',24,pen.MUTED)
    return page


def draw(image, geo, beat, t):
    d = ImageDraw.Draw(image)
    if geo.portrait:
        bounds, title = (44,265,1036,1320),(70,283)
        board_xy,board_size = (57,354),(966,541)
        note_xy,note_size = (65,905),(950,394)
    else:
        bounds, title = (54,130,1866,850),(82,146)
        board_xy,board_size = (75,210),(1100,616)
        note_xy,note_size = (1224,217),(613,590)
    d.rounded_rectangle(bounds,radius=22,fill=ink.PAPER)
    pen.txt(d,title,beat['title'],38,pen.BLUE,bold=True)
    image.paste(circuit_frame(beat,t,board_size),board_xy)
    image.paste(notes(beat,t,*note_size),note_xy)
