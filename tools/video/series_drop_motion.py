"""Narration-locked hand-drawn motion for lesson I-C00-L02-series-drop."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

import common
import current_loop_model
import lesson_motion as base
import precharge_director as ink

PAPER, WHITE, BLUE, GOLD, RED, MUTED = (
    base.PAPER, base.WHITE, base.BLUE, base.GOLD, base.RED, base.MUTED)

# Every visual cue is a phrase spoken exactly once in its beat.  The renderer
# resolves these phrases from Kokoro word timings; no guessed wall-clock cuts.
CUES = {
    'b01': [('probe_b', '红笔去 B'), ('probe_c', '黑笔去 C')],
    'b02': [('source', '五伏电源'), ('r1', '左边一千欧'), ('r2', '右边四千欧')],
    'b03': [('a', '这个点叫 A'), ('b', '地方叫 B'), ('c', '线，叫 C')],
    'b04': [('r1', '经过第一只电阻'), ('r2', '经过第二只'), ('same', '共用同一个电流')],
    'b05': [('formula', '欧姆定律在这里写成'), ('box', '先框住其中一只电阻')],
    'b06': [('factor', '把共同的电流提出来'), ('total', '等效于五千欧')],
    'b07': [('conversion', '零点零零一安'), ('current', '也就是一毫安')],
    'b08': [('wrong', '五伏除以一千欧'), ('aligned', '跨了两只电阻')],
    'b09': [('result', '结果是一伏'), ('drop', '低一伏')],
    'b10': [('r2', '四千欧'), ('drop', '这一段降四伏')],
    'b11': [('same', '过的是同一个电流'), ('larger', '右边的阻值更大')],
    'b12': [('start', '从 C 的零伏出发'), ('r1', '下降一伏'), ('r2', '再下降四伏'),
            ('check', '加五减一再减四')],
    'b13': [('rule', '红笔端的电位减黑笔端的电位'), ('meter', '接上它不会分走电流')],
    'b14': [('reading', '表上是正一伏'), ('compare', 'A 比 B 高一伏')],
    'b15': [('move', '红笔去 B，黑笔去 C'), ('reading', '读正四伏'), ('reference', '相对的是 C')],
    'b16': [('five', '先去 A，读五伏'), ('four', '变成四伏')],
    'b17': [('swap', '红笔去 B，黑笔去 A'), ('guess', '需要反过来吗')],
    'b18': [('negative', '负一伏'), ('direction', '电流还沿原来的方向流')],
    'b19': [('change', '改成九千欧'), ('question', '表上会读多少')],
    'b20': [('total', '一千欧加九千欧'), ('current', '整圈是零点五毫安'), ('new', '这个新的零点五毫安')],
    'b21': [('current', '零点五毫安乘一千欧'), ('left', '左边降零点五伏'),
            ('right', '右边降四点五伏'), ('reading', '读正四点五伏')],
    'b22': [('step1', '第一行'), ('step2', '第二行'), ('step3', '第三行')],
    'b23': [('next', '中点的读数'), ('boundary', 'B 没有另外接负载')],
}

FORMULAS = {
    'b03': ('C=0V', 'c'),
    'b05': ('U=IR', 'box'),
    'b06': ('R1+R2=5kΩ', 'total'),
    'b07': ('5V/5kΩ=1mA', 'current'),
    'b09': ('U1=1V', 'result'),
    'b10': ('U2=4V', 'drop'),
    'b12': ('+5V−1V−4V=0V', 'check'),
    'b14': ('VAB=+1V', 'reading'),
    'b15': ('VBC=+4V', 'reading'),
    'b16': ('5V→4V', 'four'),
    'b18': ('4V−5V=−1V', 'negative'),
    'b20': ('5V/10kΩ=0.5mA', 'current'),
    'b21': ('U2=4.5V', 'right'),
    'b22': ('R1+R2', 'step1'),
    'b23': ('VB=?', 'next'),
}


def effects(beat):
    events = []
    for name, phrase in CUES.get(beat['id'], []):
        if beat['vo'].count(phrase) != 1:
            raise ValueError(f'Expected one narration cue: {beat["id"]} / {phrase}')
        sound = 'write' if beat['id'] in {'b03', 'b05', 'b06', 'b07', 'b12', 'b20', 'b22'} else 'mark'
        events.append({'name': name, 'phrase': phrase, 'duration': .8,
                       'sound': sound, 'quiet': False})
    return events


def cue(beat, name, fallback=0.):
    return next((float(event['second']) for event in beat.get('effect_cues', [])
                 if event['name'] == name), fallback)


def progress(beat, name, t, duration=1.6):
    start = cue(beat, name, fallback=99.)
    if start >= 99.:
        return 0.
    following = [float(e['second']) for e in beat.get('effect_cues', [])
                 if float(e['second']) > start]
    if following:
        duration = min(duration, max(.08, min(following) - start - .08))
    return max(0., min(1., (t - start) / duration))


def state(beat, t):
    """Return the electrical truth visible at local beat time t."""
    lesson = beat['lesson']
    bid = lesson['id']
    case_name = lesson['model_case']
    if bid == 'b19' and t < cue(beat, 'change'):
        case_name = 'base'
    case = current_loop_model.voltage_drop_evidence()[case_name]
    reveal_current = int(bid[1:]) >= 7 and bid not in {'b08', 'b19'}
    if bid == 'b07' and t < cue(beat, 'current'):
        reveal_current = False
    if bid == 'b20' and t < cue(beat, 'current'):
        reveal_current = False
    if bid == 'b21' and t < cue(beat, 'current'):
        reveal_current = False
    reveal_meter = bid in {'b14', 'b15', 'b16', 'b18', 'b21'}
    if bid == 'b18' and t < cue(beat, 'negative'):
        reveal_meter = False
    if bid in {'b14', 'b15'} and t < cue(beat, 'reading'):
        reveal_meter = False
    if bid == 'b16' and t < cue(beat, 'five'):
        reveal_meter = False
    if bid == 'b21' and t < cue(beat, 'reading'):
        reveal_meter = False
    pair = {
        'b01': 'AB' if t < cue(beat, 'probe_c') else 'BC',
        'b14': 'AB',
        'b15': 'AB' if t < cue(beat, 'move') else 'BC',
        'b16': ('BC' if t < cue(beat, 'five') else
                'AC' if t < cue(beat, 'four') else 'BC'),
        'b17': 'BA', 'b18': 'BA', 'b21': 'BC',
    }.get(bid)
    if bid == 'b19' and t < cue(beat, 'change'):
        pair = 'BC'
    hidden = bid in {'b01', 'b08', 'b17', 'b19'} or not reveal_meter
    reading = case['probe_readings_v'].get(pair) if pair else None
    if hidden:
        reading = None
    return {
        'case': case_name, 'model': case, 'pair': pair,
        'current_ma': case['currents_ma'][0] if reveal_current else None,
        'reading_v': reading, 'meter_hidden': hidden,
        'moving': bid not in {'b01', 'b08', 'b17', 'b19', 'b23'},
        'answer_visible': not hidden,
    }


LOOP = ((100, 230), (100, 150), (800, 150), (800, 410), (100, 410), (100, 320))


def _point_on(points, p):
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    distance = (p % 1) * sum(lengths)
    for a, b, length in zip(points, points[1:], lengths):
        if distance <= length:
            f = distance / length
            return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        distance -= length
    return points[-1]


def _text(d, xy, value, size=30, color=ink.INK, anchor=None, bold=False):
    base.txt(d, xy, value, size, color, anchor, bold)


def _draw_probe(d, beat, t, pair, reading, hidden):
    nodes = {'A': (285, 150), 'B': (505, 150), 'C': (800, 410)}
    meter = (625, 286, 835, 374)
    routes = {
        'A': ((285, 150), (285, 230), (675, 230), (675, 286)),
        'B': ((505, 150), (505, 248), (755, 248), (755, 286)),
        'C': ((800, 410), (800, 392), (785, 392), (785, 374)),
    }
    if not pair:
        return
    # In the opening, move the black probe from B to C after the spoken cue.
    if beat['lesson']['id'] == 'b01' and t < cue(beat, 'probe_c'):
        pair = 'AB'
    if beat['lesson']['id'] == 'b16':
        pair = ('BC' if t < cue(beat, 'five') else
                'AC' if t < cue(beat, 'four') else 'BC')
    if beat['lesson']['id'] == 'b15' and t < cue(beat, 'move'):
        pair = 'AB'
    for node, color, jack in ((pair[0], RED, pair[0]), (pair[1], ink.INK, pair[1])):
        points = routes[node]
        d.line(points, fill=WHITE, width=9, joint='curve')
        d.line(points, fill=color, width=4, joint='curve')
        x, y = nodes[node]
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=color, outline=WHITE, width=2)
        if node == 'C':
            d.line((800, 410, 800, 392, 785, 392, 785, 374), fill=color, width=4)
    x1, y1, x2, y2 = meter
    d.rounded_rectangle(meter, radius=10, fill=WHITE, outline=BLUE, width=4)
    _text(d, ((x1+x2)//2, y1+18), '直流电压档', 22, MUTED, 'mm')
    label = '?' if hidden or reading is None else f'{reading:+g} V'
    _text(d, ((x1+x2)//2, y1+58), label.replace('-', '−'), 37, BLUE, 'mm', bold=True)
    _text(d, (x1+46, y2-5), '红', 21, RED, 'mm', bold=True)
    _text(d, (x2-46, y2-5), '黑', 21, ink.INK, 'mm', bold=True)


def circuit(beat, t):
    s = state(beat, t)
    model = s['model']
    bid = beat['lesson']['id']
    img = Image.new('RGB', (900, 510), PAPER)
    d = ImageDraw.Draw(img)
    # Closed DC loop, with a real switch gap, three named nodes, and both loads.
    d.line(((100, 230), (100, 150), (174, 150)), fill=BLUE, width=6)
    d.line(((230, 150), (335, 150)), fill=BLUE, width=6)
    d.line(((445, 150), (565, 150)), fill=BLUE, width=6)
    d.line(((675, 150), (800, 150), (800, 410), (100, 410), (100, 320)), fill=BLUE, width=6, joint='curve')
    d.ellipse((54, 230, 146, 322), fill=WHITE, outline=BLUE, width=5)
    _text(d, (100, 247), '+', 36, BLUE, 'mm')
    _text(d, (100, 298), '−', 36, BLUE, 'mm')
    # Switch, open only for emphasis while the loop itself remains unchanged.
    d.ellipse((174, 144, 186, 156), fill=BLUE)
    d.ellipse((224, 144, 236, 156), fill=BLUE)
    d.line(((180, 150), (230, 150)), fill=BLUE, width=5)
    _text(d, (200, 113), 'S1', 27, BLUE, 'mm', bold=True)
    d.rounded_rectangle((335, 126, 445, 174), radius=5, fill=WHITE, outline=BLUE, width=5)
    d.rounded_rectangle((565, 126, 675, 174), radius=5, fill=WHITE, outline=GOLD, width=5)
    r2 = model['r2_ohm'] / 1000
    _text(d, (390, 96), f'R1  {model["r1_ohm"]/1000:g} kΩ', 28, BLUE, 'mm', bold=True)
    _text(d, (620, 96), f'R2  {r2:g} kΩ', 28, GOLD, 'mm', bold=True)
    _text(d, (202, 365), 'V1  5 V', 27, BLUE, 'mm', bold=True)
    for name, (x, y) in {'A': (285, 150), 'B': (505, 150), 'C': (800, 410)}.items():
        d.ellipse((x-8, y-8, x+8, y+8), fill=BLUE, outline=WHITE, width=2)
        _text(d, (x, y-37 if name != 'C' else y+34), name, 27, BLUE, 'mm', bold=True)
    if bid == 'b03' and t < cue(beat, 'a'):
        for name in ('A', 'B', 'C'):
            x, y = {'A': (285, 150), 'B': (505, 150), 'C': (800, 410)}[name]
            d.ellipse((x-16, y-16, x+16, y+16), outline=GOLD, width=3)
    # Animated conventional-current dots; their number is illustrative, the
    # numeric current appears only at the corresponding spoken reveal.
    if s['moving']:
        speed = .035 if model['currents_ma'][0] >= 1 else .022
        for i in range(14):
            x, y = _point_on(LOOP, i/14 + (beat.get('start', 0)+t)*speed)
            if y == 150 and (330 < x < 450 or 560 < x < 680 or 170 < x < 238):
                continue
            d.ellipse((x-4, y-4, x+4, y+4), fill=GOLD)
    ink.arrow(d, (720, 150), (760, 150), GOLD, 4)
    ink.arrow(d, (300, 410), (250, 410), GOLD, 4)
    # Reveal each drop at its spoken cue so later answers do not leak early.
    visible_drops = {
        'b09': [0] if t >= cue(beat, 'result') else [],
        'b10': [1] if t >= cue(beat, 'drop') else [],
        'b11': [0, 1],
        'b12': ([0] if t >= cue(beat, 'r1') else []) + ([1] if t >= cue(beat, 'r2') else []),
        'b14': [0] if t >= cue(beat, 'reading') else [],
        'b15': [1] if t >= cue(beat, 'reading') else [],
        'b16': [0] if t >= cue(beat, 'five') else [],
        'b18': [0] if t >= cue(beat, 'negative') else [],
        'b21': ([0] if t >= cue(beat, 'left') else []) + ([1] if t >= cue(beat, 'right') else []),
        'b22': [0, 1],
    }.get(bid, [])
    for index, (x1, x2, col) in enumerate(((285, 505, BLUE), (505, 800, GOLD))):
        if index not in visible_drops:
            continue
        value = model['drops_v'][index]
        d.line(((x1, 208), (x1, 221), (x2, 221), (x2, 208)), fill=col, width=3)
        _text(d, ((x1+x2)//2, 245), f'{value:g} V', 27, col, 'mm', bold=True)
    if s['current_ma'] is not None:
        _text(d, (748, 332), f'I  {s["current_ma"]:g} mA', 27, BLUE, 'mm', bold=True)
    if bid in {'b01', 'b13', 'b14', 'b15', 'b16', 'b17', 'b18', 'b21'}:
        pair = s['pair'] or 'AB'
        _draw_probe(d, beat, t, pair, s['reading_v'], s['meter_hidden'])
    if bid == 'b08':
        d.rounded_rectangle((235, 278, 565, 339), radius=10, fill=WHITE, outline=RED, width=3)
        _text(d, (400, 309), '5 V 跨 A—C；R1 跨 A—B', 24, RED, 'mm', bold=True)
    if bid == 'b12' and t >= cue(beat, 'check'):
        _text(d, (455, 470), '+5 V − 1 V − 4 V = 0 V', 29, BLUE, 'mm', bold=True)
    if bid == 'b17':
        _text(d, (445, 465), '红 B  ·  黑 A  ·  先猜符号', 25, RED, 'mm', bold=True)
    if bid == 'b19':
        _text(d, (450, 466), 'R2 = 9 kΩ  ·  先独立计算', 27, RED, 'mm', bold=True)
    if bid == 'b23':
        _text(d, (490, 467), '理想表不加载  ·  负载条件另讲', 24, MUTED, 'mm')
    return img


def _formula(d, beat, t, box, portrait=False):
    item = FORMULAS.get(beat['lesson']['id'])
    if not item:
        return
    value, trigger = item
    p = progress(beat, trigger, t, 2.2)
    if p <= 0:
        return
    x, y, size = box
    # Use the same pen nib and traced technical glyphs as the first lesson.
    base.write(d._image, value, (x, y), p, size)


def panel(beat, t, width, height):
    img = Image.new('RGB', (width, height), PAPER)
    d = ImageDraw.Draw(img)
    bid = beat['lesson']['id']
    first = beat['on_screen'][0]
    second = beat['on_screen'][1] if len(beat['on_screen']) > 1 else ''
    first = first.get('t', '') if isinstance(first, dict) else first
    second = second.get('t', '') if isinstance(second, dict) else second
    # Keep the arithmetic open while the viewer follows the probe leads.  The
    # meter and the completed subtraction should land on the spoken reading.
    if bid == 'b14' and t < cue(beat, 'reading'):
        second = '5 V − 4 V = ?'
    size = 37 if width < 700 else 34
    y = 24
    base.wrap(d, (22, y), first, width-44, size, BLUE, bold=True)
    y += 102 if len(first) > 25 else 69
    base.wrap(d, (22, y), second, width-44, max(27, size-4), ink.INK)
    y += 92 if len(second) > 25 else 64
    content_top = max(y+10, 170)
    formula = FORMULAS.get(bid)
    if formula:
        # Formula is first handwritten after the phrase that establishes it.
        _formula(d, beat, t, (25, content_top+12, 34), width < 700)
    if bid == 'b01':
        _text(d, (width//2, content_top+84), 'A—B：? V', 38, RED, 'mm', bold=True)
        _text(d, (width//2, content_top+145), 'B—C：? V', 38, BLUE, 'mm', bold=True)
    elif bid in {'b07', 'b09', 'b10'}:
        s = state(beat, t)
        if s['current_ma'] is not None:
            _text(d, (25, content_top+85), f'I = {s["current_ma"]:g} mA', 38, GOLD, bold=True)
        if bid == 'b09' and t >= cue(beat, 'result'):
            _text(d, (25, content_top+145), 'A  5 V   →   B  4 V', 29, BLUE)
        if bid == 'b10' and t >= cue(beat, 'drop'):
            _text(d, (25, content_top+145), 'B  4 V   →   C  0 V', 29, GOLD)
    elif bid == 'b08':
        _text(d, (25, content_top+86), '5 V ÷ 1 kΩ  ✕', 37, RED, bold=True)
        _text(d, (25, content_top+142), '5 V 实际跨 A—C', 29, BLUE)
    elif bid == 'b11':
        _text(d, (25, content_top+88), '同一个 I × 更大的 R', 31, GOLD, bold=True)
        _text(d, (25, content_top+148), '才会得到更大的压降', 29, ink.INK)
    elif bid == 'b13':
        _text(d, (25, content_top+82), 'V红 − V黑', 43, BLUE, bold=True)
        _text(d, (25, content_top+147), '理想输入阻抗：∞', 29, MUTED)
    elif bid in {'b14', 'b15', 'b16', 'b17', 'b18', 'b21'}:
        s = state(beat, t)
        shown = s['reading_v']
        label = '?' if shown is None else f'{shown:+g} V'.replace('-', '−')
        _text(d, (width//2, content_top+101), label, 47, RED if shown is not None and shown < 0 else GOLD,
              'mm', bold=True)
        _text(d, (25, content_top+165), f'红 {s["pair"][0]}  −  黑 {s["pair"][1]}', 29, BLUE)
    elif bid == 'b19':
        if height < 500:
            for i, text in enumerate(('I = ?', 'U1 = ?', 'U2 = ?', 'VBC = ?')):
                x = 25 if i % 2 == 0 else width//2
                y = content_top+62+(i//2)*78
                _text(d, (x, y), text, 30, MUTED if i else RED, bold=(i == 0))
        else:
            for i, text in enumerate(('I = ?', 'U1 = ?', 'U2 = ?', 'VBC = ?')):
                _text(d, (25, content_top+58+i*48), text, 31, MUTED if i else RED, bold=(i == 0))
    elif bid == 'b20':
        _text(d, (25, content_top+84), 'R总 = 1 kΩ + 9 kΩ = 10 kΩ', 28, BLUE, bold=True)
        if t >= cue(beat, 'current'):
            _text(d, (25, content_top+148), 'I = 5 V ÷ 10 kΩ = 0.5 mA', 29, GOLD, bold=True)
    elif bid == 'b21':
        s = state(beat, t)
        if t >= cue(beat, 'reading'):
            _text(d, (25, content_top+85), f'VBC = {s["reading_v"]:+g} V', 37, GOLD, bold=True)
            _text(d, (25, content_top+145), '0.5 V + 4.5 V = 5 V', 28, BLUE)
    elif bid == 'b22':
        steps = ['1  整圈：I = U / R总', '2  每段：U = I × R', '3  红笔电位 − 黑笔电位']
        compact = height < 500
        step_gap = 32 if compact else 70
        step_size = 22 if compact else 28
        step_start = 58 if compact else 70
        for i, line in enumerate(steps):
            if t >= cue(beat, f'step{i+1}'):
                _text(d, (22, content_top+step_start+i*step_gap), line, step_size, BLUE if i < 2 else RED, bold=(i == 0))
    elif bid == 'b23':
        _text(d, (25, content_top+87), '下一讲：中点电压', 32, BLUE, bold=True)
        _text(d, (25, content_top+148), '当前 B 点没有负载', 28, MUTED)
    return img


def draw(img, geo, beat, t, source_t=None):
    s = state(beat, t)
    board = circuit(beat, t)
    # Controlled push-in holds on the point being explained, then returns to
    # the full diagram before the next idea starts.
    bid = beat['lesson']['id']
    if bid in {'b09', 'b10', 'b14', 'b15', 'b18', 'b21'}:
        focus_names = ['result', 'drop', 'reading', 'negative', 'right']
        focus = next((cue(beat, name) for name in focus_names
                      if any(e['name'] == name for e in beat.get('effect_cues', []))), 0.)
        amount = ink.ease((t-focus-.15)/.55) * (1-ink.ease((t-beat['vo_dur']+2.2)/1.1))
        max_zoom = .025 if bid == 'b21' else .08
        amount = max(0., min(max_zoom, max_zoom*amount))
        if amount:
            crop = (round(900*amount), round(510*amount), round(900*(1-amount)), round(510*(1-amount)))
            board = board.crop(crop).resize((900, 510), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(img)
    if geo.portrait:
        bounds = (44, 268, 1036, 1320)
        d.rounded_rectangle(bounds, radius=22, fill=PAPER)
        base.txt(d, (72, 292), beat['title'], 38, BLUE, bold=True)
        img.paste(board.resize((960, 544), Image.Resampling.LANCZOS), (60, 350))
        panel_img = panel(beat, t, 920, 392)
        img.paste(panel_img, (80, 910))
    else:
        bounds = (56, 132, 1864, 850)
        d.rounded_rectangle(bounds, radius=22, fill=PAPER)
        base.txt(d, (88, 148), beat['title'], 38, BLUE, bold=True)
        img.paste(board.resize((1116, 632), Image.Resampling.LANCZOS), (76, 207))
        panel_img = panel(beat, t, 600, 600)
        img.paste(panel_img, (1235, 220))
    if beat.get('chapter_start') and t < 1.7:
        p = ink.ease(t/.35) * (1-ink.ease((t-1.3)/.4))
        x = round(-350+390*p)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((x, geo.top-54, x+330, geo.top-8), radius=10, fill=GOLD)
        base.txt(d, (x+18, geo.top-47), '欧姆定律 · 探头怎么读', 26, WHITE)
