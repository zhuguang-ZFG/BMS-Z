"""Narration-locked, hand-drawn motion for the reference-ground lesson."""
from __future__ import annotations

import math
from collections import OrderedDict

from PIL import Image, ImageDraw

import common
import precharge_director as ink
import reference_ground_model

PAPER, WHITE, BLUE, GOLD, RED, MUTED = (
    ink.PAPER, ink.WHITE, ink.BLUE, ink.GOLD, ink.RED, ink.MUTED,
)
INK = ink.INK
LINE = '#c9d0c5'
GRID = '#ece8d8'
MODEL = reference_ground_model.evidence()
RETURN_VIEWS = {'return_path', 'drop', 'layout', 'check_loop', 'closed_loop'}
_BOARDS = OrderedDict()
_NOTES = OrderedDict()

# Each drawn change is anchored to a phrase from the approved voice track.
CUES = {
    'b01': [('swap', '把两支笔对调'), ('question', '先在心里押一个答案')],
    'b02': [('model', '理想九伏电池的教学算例'), ('meter', '红色 V 插孔')],
    'b03': [('p', '电池正极叫 P'), ('n', '负极叫 N'), ('swap', '再把两支笔换过来')],
    'b04': [('formula', 'V_P 减 V_N')],
    'b05': [('reference', '选作零伏参考'), ('answer', '读数为正九伏')],
    'b06': [('swap', '现在只交换表笔'), ('answer', '得到负九伏')],
    'b07': [('compare', '互为相反数'), ('origin', '参考点就像刻度尺的起点')],
    'b08': [('ground_n', '把地符号放在 N 上'), ('meaning', '地符号是图纸上给节点的名字')],
    'b09': [('ground_p', '把 P 改选为零伏参考'), ('difference', '仍然相差九伏')],
    'b10': [('closed', '回路闭合了'), ('ground', '不是地符号把电流吸走')],
    'b11': [('copper', '板子上则是一段有宽度、有长度的铜'), ('current', '一安培电流')],
    'b12': [('multiply', '一安培乘零点一欧姆'), ('drop', '零点一伏，也就是一百毫伏')],
    'b13': [('scale', '每个 LSB 约零点八零六毫伏'), ('question', '一百毫伏大约跨过多少个 LSB')],
    'b14': [('divide', '一百毫伏除以零点八零六毫伏'), ('answer', '约为一百二十四个 LSB')],
    'b15': [('layout', '大电流回程和敏感信号的参考路径'), ('avoid', '别把某一张分地示意图')],
    'b16': [('probes', '标红、黑表笔各碰哪个节点'), ('equation', 'V红减 V黑')],
    'b17': [('outbound', '从电源正端跟一条路'), ('return', '回到电源负端')],
    'b18': [('operating_point', '第三步先核对直流稳态和工作点')],
    'b19': [('rail', '输出已经贴在电源轨上'), ('small_signal', '不能直接套用线性工作区附近的小信号增益')],
    'b20': [('answer', '答案是负九伏'), ('next', '下一讲我们用同样的习惯')],
}


def effects(beat: dict) -> list[dict]:
    events = []
    for name, phrase in CUES.get(beat['id'], []):
        if beat['vo'].count(phrase) != 1:
            raise ValueError(f'Expected one narration cue: {beat["id"]} / {phrase}')
        writing = name in {'formula', 'answer', 'multiply', 'drop', 'scale', 'divide', 'equation'}
        events.append({
            'name': name, 'phrase': phrase, 'duration': 0.85,
            'sound': 'write' if writing else 'mark', 'quiet': False,
        })
    return events


def cue(beat: dict, name: str, fallback: float = 0.) -> float:
    return next((float(event['second']) for event in beat.get('effect_cues', [])
                 if event['name'] == name), fallback)


def progress(beat: dict, name: str, t: float, duration: float = 1.1) -> float:
    start = cue(beat, name)
    following = [float(event['second']) for event in beat.get('effect_cues', [])
                 if float(event['second']) > start]
    if following:
        duration = min(duration, max(.05, min(following) - start - .08))
    return max(0., min(1., (t - start) / duration))


def state(beat: dict, t: float) -> dict:
    lesson = beat.get('lesson', beat)
    bid = lesson['id']
    view = lesson.get('view', '')
    reading = {
        'positive': '+9 V', 'negative': '−9 V',
        'question': '? V', 'exercise': '? V',
    }.get(view, '9 V')
    probes = ('P', 'N')
    if bid == 'b01' and t < cue(beat, 'swap'):
        reading = '+9 V'
    if bid == 'b01' and t >= cue(beat, 'swap'):
        probes = ('N', 'P')
    if (view == 'negative' and t >= cue(beat, 'swap')) or bid == 'b20':
        probes = ('N', 'P')
    if view == 'negative' and t < cue(beat, 'swap'):
        reading = '+9 V'
    elif view in {'positive', 'negative'} and t < cue(beat, 'answer'):
        reading = '? V'
    elif bid == 'b20' and t >= cue(beat, 'answer'):
        reading = '−9 V'
    ground_node = 'P' if view == 'positive_reference' and t >= cue(beat, 'ground_p') else 'N'
    node_labels = {'P': '0 V', 'N': '−9 V'} if ground_node == 'P' else {'P': '+9 V', 'N': '0 V'}
    if bid == 'b03' and t >= cue(beat, 'swap'):
        probes, reading = ('N', 'P'), '−9 V'
    if view == 'adc_question':
        offset_lsb = None
    elif view == 'adc_reveal' and t < cue(beat, 'answer'):
        offset_lsb = None
    elif view == 'adc_reveal':
        offset_lsb = round(MODEL['adc_scale']['offset_lsb'])
    else:
        offset_lsb = None
    return {
        'id': bid, 'view': view, 'readout': reading,
        'battery_v': 9.0, 'probes': probes,
        'ground_node': ground_node, 'node_labels': node_labels,
        'difference_v': 9.0, 'offset_lsb': offset_lsb,
        'lsb_mv': round(MODEL['adc_scale']['lsb_v'] * 1000, 3),
    }


def _text(draw: ImageDraw.ImageDraw, xy, value, size=30, color=INK, *, anchor='lt', bold=False):
    draw.text(xy, str(value), font=common.font('bold' if bold else 'text', size),
              fill=color, anchor=anchor)


def _wire(draw, points, color=BLUE, width=7):
    draw.line(points, fill=color, width=width, joint='curve')


def _node(draw, point, label, color=BLUE, offset=(0, -34)):
    x, y = point
    draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill=color, outline=WHITE, width=2)
    _text(draw, (x + offset[0], y + offset[1]), label, 26, color, anchor='mm', bold=True)


def _ground(draw, x, y, label):
    draw.line(((x, y), (x, y + 24)), fill=INK, width=4)
    for index, width in enumerate((40, 27, 14)):
        yy = y + 24 + index * 8
        draw.line(((x - width // 2, yy), (x + width // 2, yy)), fill=INK, width=3)
    _text(draw, (x + 31, y + 36), f'{label}=0 V 参考', 21, INK, anchor='lm')


def _resistor_vertical(draw, x, top, bottom, label, value, *, color=GOLD):
    points = [(x, top), (x - 14, top + 16), (x + 14, top + 34),
              (x - 14, top + 52), (x + 14, top + 70), (x - 14, top + 88),
              (x, bottom)]
    draw.line(points, fill=color, width=5, joint='curve')
    _text(draw, (x + 26, (top + bottom) / 2), f'{label}  {value}', 23, color, anchor='lm')


def _battery_scene(beat, t, s):
    image = Image.new('RGB', (960, 540), PAPER)
    d = ImageDraw.Draw(image)
    # The voltage example has just the battery and ideal voltmeter.
    _wire(d, ((154, 130), (392, 130)))
    _wire(d, ((154, 410), (392, 410)))
    _wire(d, ((154, 130), (154, 217)))
    d.ellipse((105, 217, 203, 315), fill=WHITE, outline=BLUE, width=6)
    _text(d, (154, 244), '+', 34, BLUE, anchor='mm', bold=True)
    _text(d, (154, 287), '−', 34, BLUE, anchor='mm', bold=True)
    _wire(d, ((154, 315), (154, 410)))
    _node(d, (154, 130), f"P · {s['node_labels']['P'] if beat['lesson'].get('view') in {'negative_reference','positive_reference'} else '正极'}")
    _node(d, (154, 410), f"N · {s['node_labels']['N'] if beat['lesson'].get('view') in {'negative_reference','positive_reference'} else '负极'}", offset=(70, -32))
    _text(d, (230, 185), 'V1  9 V 理想电池', 25, BLUE, bold=True)

    # Meter and two separately colored probe paths make polarity visible.
    d.rounded_rectangle((682, 164, 913, 371), radius=22, fill='#edf1dc', outline=BLUE, width=5)
    d.rounded_rectangle((707, 192, 889, 260), radius=8, fill='#f8f8ea', outline=LINE, width=2)
    view = beat['lesson'].get('view')
    bid = beat['lesson']['id']
    reading = s['readout']
    _text(d, (798, 226), reading, 31 if len(reading) < 10 else 22,
          RED if reading.startswith('−') else BLUE, anchor='mm', bold=True)
    _text(d, (740, 289), 'COM', 20, INK, anchor='mm', bold=True)
    _text(d, (853, 289), 'V Ω', 20, RED, anchor='mm', bold=True)
    d.ellipse((727, 318, 753, 344), fill=INK)
    d.ellipse((840, 318, 866, 344), fill=RED)
    _text(d, (798, 397), '直流电压档', 21, MUTED, anchor='mm')

    red_node = (154, 130) if s['probes'][0] == 'P' else (154, 410)
    black_node = (154, 410) if s['probes'][1] == 'N' else (154, 130)
    reference_view = view in {'negative_reference', 'positive_reference'}
    red_y, black_y = (467, 490) if reference_view else (440, 470)
    red_path = ((853, 331), (640, red_y), (68, red_y), (68, red_node[1]), red_node)
    black_path = ((740, 331), (621, black_y), (42, black_y), (42, black_node[1]), black_node)
    d.line(red_path, fill=RED, width=5, joint='curve')
    d.line(black_path, fill=INK, width=5, joint='curve')
    d.ellipse((red_node[0] - 10, red_node[1] - 10, red_node[0] + 10, red_node[1] + 10), fill=RED)
    d.ellipse((black_node[0] - 10, black_node[1] - 10, black_node[0] + 10, black_node[1] + 10), fill=INK)
    _text(d, (250, 516 if reference_view else 505),
          f"红 → {s['probes'][0]}   黑 → {s['probes'][1]}", 25, INK, anchor='mm', bold=True)

    if bid == 'b07':
        for y, label, color in ((245, 'V_PN = +9 V', BLUE), (315, 'V_NP = −9 V', RED)):
            d.rounded_rectangle((306, y - 24, 590, y + 24), radius=10, fill=WHITE, outline=LINE, width=2)
            _text(d, (448, y), label, 25, color, anchor='mm', bold=True)

    if reference_view:
        ground_x = 392
        ground_y = 130 if s['ground_node'] == 'P' else 410
        _ground(d, ground_x, ground_y, s['ground_node'])
        _text(d, (338, 75), f"P {s['node_labels']['P']}    N {s['node_labels']['N']}", 25, GOLD, anchor='mm', bold=True)
    if ((view == 'equation' and t >= cue(beat, 'formula'))
            or (bid == 'b16' and t >= cue(beat, 'equation'))):
        _text(d, (355, 64), 'V红黑 = V红 − V黑', 29, RED, anchor='mm', bold=True)
    return image


def _return_scene(beat, t):
    image = Image.new('RGB', (960, 540), PAPER)
    d = ImageDraw.Draw(image)
    view = beat['lesson'].get('view')
    d.rounded_rectangle((57, 93, 900, 439), radius=24, fill='#fffef8', outline=GRID, width=3)
    # Power path and a separate, dashed measurement reference path.
    _wire(d, ((155, 213), (155, 160), (760, 160), (760, 207)), BLUE, 8)
    _wire(d, ((760, 319), (760, 362), (155, 362), (155, 299)), BLUE, 8)
    d.ellipse((112, 213, 198, 299), fill=WHITE, outline=BLUE, width=5)
    _text(d, (155, 255), 'V_S', 22, BLUE, anchor='mm', bold=True)
    _resistor_vertical(d, 760, 207, 319, 'LOAD', '负载', color=RED)
    if view in {'return_path', 'drop', 'layout'}:
        d.rounded_rectangle((335, 334, 530, 390), radius=8, fill='#fff5df', outline=GOLD, width=4)
        _text(d, (432, 362), 'R回流 = 0.1 Ω', 22, GOLD, anchor='mm', bold=True)
        _text(d, (215, 411), '教学示意 · 非板级实测', 20, MUTED)
        if view in {'return_path', 'drop'}:
            _text(d, (424, 279), '1 A', 27, GOLD, anchor='mm', bold=True)
        if view == 'drop' and t >= cue(beat, 'drop'):
            _text(d, (430, 465), 'ΔV回流 = I × R = 0.1 V = 100 mV', 26, RED, anchor='mm', bold=True)
    if view == 'layout' or beat['lesson']['id'] in {'b15', 'b17'}:
        d.line(((180, 208), (180, 250), (420, 250), (420, 314)), fill=RED, width=5)
        for start in range(180, 710, 27):
            # Dashed path is an illustrative sensitive reference route, not a universal split-ground rule.
            d.line(((start, 216), (start + 13, 216)), fill=RED, width=3)
        _text(d, (454, 236), '敏感参考路径（按布局核对）', 20, RED, anchor='mm')
        _text(d, (754, 402), 'GND 是参考标注，不是回流铜线', 20, INK, anchor='rm')
    bid = beat['lesson']['id']
    if view == 'closed_loop':
        _ground(d, 155, 362, 'N')
    if ((view == 'closed_loop' and t >= cue(beat, 'closed'))
            or (view == 'check_loop' and t >= cue(beat, 'outbound'))
            or (view == 'return_path' and t >= cue(beat, 'current'))
            or view == 'drop'):
        path = ((155, 160), (760, 160), (760, 362), (155, 362), (155, 160))
        for index in range(10):
            p = (index / 10 + t * .12) % 1
            if view == 'check_loop' and t < cue(beat, 'return') and p > .43:
                continue
            lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
            distance = p * sum(lengths)
            for a, b, length in zip(path, path[1:], lengths):
                if distance <= length:
                    f = distance / length
                    x, y = a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])
                    if not ((x == 155 and 210 < y < 301) or (x == 760 and 203 < y < 321)
                            or (view in {'return_path', 'drop'} and y == 362 and 330 < x < 535)):
                        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=GOLD)
                    break
                distance -= length
    return image


def _adc_scene(beat, t, s):
    image = Image.new('RGB', (960, 540), PAPER)
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((72, 104, 890, 420), radius=25, fill='#fffef8', outline=GRID, width=3)
    x0, x1, y = 152, 810, 212
    d.line(((x0, y), (x1, y)), fill=BLUE, width=5)
    for index in range(33):
        x = x0 + (x1 - x0) * index / 32
        height = 30 if index % 4 == 0 else 14
        d.line(((x, y - height / 2), (x, y + height / 2)), fill=BLUE, width=3)
    _text(d, (x0, 156), '0 V', 24, BLUE, anchor='mm', bold=True)
    _text(d, (x1, 156), 'VREF = 3.3 V', 24, BLUE, anchor='mm', bold=True)
    _text(d, (480, 278), '12 位理想 ADC · 4096 个量化间隔', 27, INK, anchor='mm', bold=True)
    _text(d, (480, 328), 'LSB = 3.3 V ÷ 4096 ≈ 0.806 mV', 25, GOLD, anchor='mm', bold=True)
    answer = s['offset_lsb'] is not None
    _text(d, (480, 378), '100 mV ≈ 124 LSB' if answer else '100 mV ≈ ？ LSB',
          31, RED if answer else GOLD, anchor='mm', bold=True)
    if answer:
        adc = MODEL['adc_scale']
        span_end = x0 + (x1 - x0) * adc['offset_v'] / adc['reference_v']
        d.line(((x0, 235), (span_end, 235)), fill=RED, width=7)
        d.line(((x0, 224), (x0, 245)), fill=RED, width=4)
        d.line(((span_end, 224), (span_end, 245)), fill=RED, width=4)
    note = '仅当这段差值进入信号源地与 ADC 参考地之间' if answer else '理想刻度算例 · 非板级实测'
    _text(d, (480, 465), note, 21, MUTED, anchor='mm')
    return image


def _dc_scene(beat, t):
    image = Image.new('RGB', (960, 540), PAPER)
    d = ImageDraw.Draw(image)
    view = beat['lesson'].get('view')
    d.line(((120, 425), (120, 118)), fill=INK, width=3)
    d.line(((120, 425), (846, 425)), fill=INK, width=3)
    if view == 'saturation':
        pts = []
        for i in range(101):
            x = 160 + i * 6.3
            raw = 270 - 95 * math.sin(i / 100 * math.tau * 2)
            y = max(157, min(375, raw))
            pts.append((x, y))
        d.line(pts, fill=GOLD, width=5, joint='curve')
        d.line(((160, 183), (300, 183), (355, 169), (420, 183), (505, 183), (555, 158),
                (610, 158), (625, 183), (850, 183)), fill=RED, width=7, joint='curve')
        _text(d, (620, 115), '输出贴住电源轨 · 已饱和', 27, RED, anchor='mm', bold=True)
        _text(d, (475, 472), '小信号线性模型前提不成立', 26, INK, anchor='mm', bold=True)
    else:
        _wire(d, ((165, 315), (820, 315)), BLUE, 5)
        d.ellipse((480, 305, 500, 325), fill=GOLD)
        _text(d, (490, 349), 'Q · 直流工作点', 24, BLUE, anchor='mm', bold=True)
        d.line([(490 + 3 * i, 315 - 27 * math.sin(i / 45 * math.tau)) for i in range(111)],
               fill=GOLD, width=4)
        _text(d, (691, 240), '围绕 Q 的小变化', 22, GOLD, anchor='mm')
        _text(d, (300, 154), 'C：理想稳态开路', 24, BLUE, anchor='mm')
        _text(d, (656, 154), 'L：理想稳态短路', 24, BLUE, anchor='mm')
        _text(d, (505, 472), '先定工作点，再讨论小信号', 27, BLUE, anchor='mm', bold=True)
    return image


def scene(beat, t):
    lesson = beat.get('lesson', beat)
    s = state(beat, t)
    view = lesson.get('view', '')
    if view in RETURN_VIEWS:
        return _return_scene(beat, t)
    if view in {'adc_question', 'adc_reveal'}:
        return _adc_scene(beat, t, s)
    if view in {'operating_point', 'saturation'}:
        return _dc_scene(beat, t)
    return _battery_scene(beat, t, s)


def _note_frame(beat, t, size):
    width, height = size
    page = Image.new('RGB', size, '#fffef8')
    d = ImageDraw.Draw(page)
    lesson = beat.get('lesson', beat)
    d.rounded_rectangle((3, 3, width - 4, height - 4), radius=20, fill='#fffef8', outline=GRID, width=3)
    _text(d, (26, 25), '跟着这一步看', 30 if width > 700 else 25, BLUE, bold=True)
    d.line(((25, 74), (width - 25, 74)), fill=GOLD, width=4)
    lines = lesson.get('on_screen', [])
    if isinstance(lines, str):
        lines = [lines]
    font_size = 29 if width > 700 else 25
    y = 100
    tips = []
    import compose
    for index, item in enumerate(lines[:4]):
        text = item if isinstance(item, str) else item.get('t', '')
        if not text:
            continue
        event = beat.get('effect_cues', [])
        if event:
            cue_index = min(index, len(event) - 1)
            start = float(event[cue_index]['second'])
            p = max(0., min(1., (t - start) / .85))
        else:
            p = max(0., min(1., (t + .5) / 1.5))
        if p <= 0:
            continue
        color = RED if any(token in text for token in ('−', '100 mV', '0.1 V', '饱和')) else INK
        dot_y = y + 13
        d.ellipse((27, dot_y - 8, dot_y + 8, dot_y + 8), fill=GOLD if index else BLUE)
        font = common.font('bold' if index == 0 else 'text', font_size)
        wrapped = compose.wrap_punct_first(text, font, width - 87)
        for row, value in enumerate(wrapped):
            layer = Image.new('RGB', size, '#fffef8')
            ld = ImageDraw.Draw(layer)
            box = ld.textbbox((58, y + row * font_size * 1.42), value, font=font, anchor='lt')
            ld.text((58, y + row * font_size * 1.42), value, font=font, fill=color, anchor='lt')
            mask = Image.new('L', size, 0)
            md = ImageDraw.Draw(mask)
            reveal_right = box[0] + max(1, int((box[2] - box[0]) * p))
            md.rectangle((box[0], box[1] - 2, reveal_right, box[3] + 2), fill=255)
            page.paste(layer, (0, 0), mask)
            if 0 < p < 1:
                tips.append((start, reveal_right, box[3]))
        y += max(1, len(wrapped)) * font_size * 1.42 + 25
        if y > height - 60:
            break
    if tips:
        _, x, pen_y = max(tips)
        lesson_motion_draw_pen(page, x, pen_y)
    d = ImageDraw.Draw(page)
    _text(d, (width - 25, height - 27), '示意 · 依前提读图', 18 if width < 700 else 20,
          MUTED, anchor='rs')
    return page


def note_boxes(beat, size):
    """Return note text groups and their occupied bounds for spacing audits."""
    width, height = size
    lesson = beat.get('lesson', beat)
    font_size = 29 if width > 700 else 25
    y = 100
    boxes = []
    import compose
    for index, item in enumerate(lesson.get('on_screen', [])[:4]):
        value = item if isinstance(item, str) else item.get('t', '')
        if not value:
            continue
        font = common.font('bold' if index == 0 else 'text', font_size)
        wrapped = compose.wrap_punct_first(value, font, width - 87)
        line_boxes = [ImageDraw.Draw(Image.new('RGB', size)).textbbox(
            (58, y + row * font_size * 1.42), line, font=font, anchor='lt')
            for row, line in enumerate(wrapped)]
        box = (27, min(y, *(row[1] for row in line_boxes)),
               max(row[2] for row in line_boxes), max(row[3] for row in line_boxes))
        boxes.append((value, box))
        y += max(1, len(wrapped)) * font_size * 1.42 + 25
        if y > height - 60:
            break
    boxes.append(('model note', (width - 250, height - 43, width - 25, height - 10)))
    return boxes


def lesson_motion_draw_pen(image, x, y):
    import lesson_motion
    lesson_motion.draw_pen(image, min(x, image.width - 30), min(y, image.height - 25))


def _cached(cache, key, draw):
    if key not in cache:
        cache[key] = draw()
    cache.move_to_end(key)
    if len(cache) > 12:
        cache.popitem(last=False)
    return cache[key]


def draw(image, geo, beat, t):
    d = ImageDraw.Draw(image)
    if geo.portrait:
        bounds, title = (44, 265, 1036, 1320), (70, 283)
        board_xy, board_size = (57, 354), (966, 541)
        note_xy, note_size = (65, 905), (950, 394)
    else:
        bounds, title = (54, 130, 1866, 850), (82, 146)
        board_xy, board_size = (75, 210), (1100, 616)
        note_xy, note_size = (1224, 217), (613, 590)
    d.rounded_rectangle(bounds, radius=22, fill=PAPER)
    d.rounded_rectangle((bounds[0] + 13, bounds[1] + 77, bounds[2] - 13, bounds[3] - 16),
                        radius=18, outline=GRID, width=3)
    lesson = beat.get('lesson', beat)
    events = tuple(float(event['second']) for event in beat.get('effect_cues', []))
    reached = tuple(t >= start for start in events)
    scene_id = (lesson['id'], lesson['view'], tuple(lesson['on_screen']), events)
    title_text = '100 mV 跨过多少个 LSB？' if lesson['id'] == 'b14' and t < cue(beat, 'answer') else lesson['title']
    ink.text(d, title, title_text, 38, BLUE, bold=True)
    if lesson['view'] in RETURN_VIEWS - {'layout'}:
        board = scene(beat, t).resize(board_size, Image.Resampling.BILINEAR)
    else:
        board = _cached(_BOARDS, (board_size, scene_id, reached),
                        lambda: scene(beat, t).resize(board_size, Image.Resampling.LANCZOS))
    image.paste(board, board_xy)
    if any(start <= t < start + .85 for start in events) or not events:
        notes = _note_frame(beat, t, note_size)
    else:
        notes = _cached(_NOTES, (note_size, scene_id, reached), lambda: _note_frame(beat, t, note_size))
    image.paste(notes, note_xy)
    footer_y = bounds[3] - 27
    footer = '9 V 理想电池 · 直流电压测量' if lesson.get('view') in {
        'question', 'positive', 'negative', 'compare', 'exercise', 'negative_reference', 'positive_reference'
    } else '教学示意 · 以回流路径和实际工作点为准'
    ink.text(d, (bounds[0] + 25, footer_y), footer, 20, MUTED)


def cover_circuit():
    """Static, legible first-frame circuit used by the chapter cover."""
    image = Image.new('RGB', (900, 510), PAPER)
    d = ImageDraw.Draw(image)
    _wire(d, ((166, 123), (352, 123)))
    _wire(d, ((166, 390), (352, 390)))
    _wire(d, ((166, 123), (166, 210)))
    d.ellipse((119, 210, 213, 304), fill=WHITE, outline=BLUE, width=5)
    _text(d, (166, 235), '+', 32, BLUE, anchor='mm', bold=True)
    _text(d, (166, 278), '−', 32, BLUE, anchor='mm', bold=True)
    _wire(d, ((166, 304), (166, 390)))
    _node(d, (166, 123), 'P · +9 V')
    _node(d, (166, 390), 'N · 0 V', offset=(68, -33))
    d.rounded_rectangle((640, 151, 847, 342), radius=20, fill='#edf1dc', outline=BLUE, width=5)
    d.rounded_rectangle((663, 177, 824, 242), radius=8, fill='#fffef8', outline=LINE, width=2)
    _text(d, (743, 209), '−9 V?', 34, RED, anchor='mm', bold=True)
    d.line(((735, 321), (604, 430), (73, 430), (73, 123), (166, 123)), fill=INK, width=5)
    d.line(((788, 321), (620, 449), (50, 449), (50, 390), (166, 390)), fill=RED, width=5)
    for x, label, color in ((735, 'COM', INK), (788, 'V', RED)):
        d.ellipse((x - 8, 313, x + 8, 329), fill=color)
        _text(d, (x, 285), label, 20, color, anchor='mm', bold=True)
    _text(d, (443, 484), '只动表笔 · 电池方向不变', 24, INK, anchor='mm', bold=True)
    return image
