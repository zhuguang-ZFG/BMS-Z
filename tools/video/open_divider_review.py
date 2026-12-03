"""Storyboard drawings for the B–C output port in chapter zero, lesson three."""
from __future__ import annotations

from html import escape

import current_loop_model

SLUG = 'I-C00-L03-open-divider'
CASES = {'base': '1 kΩ 和 4 kΩ', 'both_doubled': '两只同时翻倍', 'equal_arms': '两只都用 4 kΩ'}
VIEWS = {'ports', 'open', 'flow', 'whole', 'lower', 'ratio', 'upper', 'compare', 'load', 'meter-load', 'recall'}
READOUTS = {'none', 'bc', 'bc-value', 'ab-value', 'current', 'both'}
BLUE, GOLD, RED, INK, MUTED, PAPER = '#176b73', '#9a6026', '#a43e3e', '#263b3d', '#536961', '#fffdf5'


def label(x, y, value, size=20, color=INK, anchor='start'):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
            f'font-size="{size}">{escape(str(value))}</text>')


def path(route, color=BLUE, width=3):
    return (f'<path d="{route}" fill="none" stroke="{color}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round"/>')


def dot(x, y, radius=4, *, hollow=False, color=BLUE):
    return f'<circle cx="{x}" cy="{y}" r="{radius}" stroke="{color}" stroke-width="2.5" fill="{PAPER if hollow else color}"/>'


def meter(model, readout):
    red_a = readout in {'ac', 'ab', 'ab-value'}
    black_b = readout in {'ab', 'ab-value'}
    positive = (260, 40) if red_a else (412, 148)
    negative = (412, 148) if black_b else (412, 263)
    red = 'M260 40 Q300 9 360 32 L480 78 Q510 94 510 116' if red_a else 'M412 148 Q461 132 510 116'
    black = 'M412 148 Q460 255 501 255 Q555 255 556 214' if black_b else 'M412 263 Q539 293 556 214'
    result = model['red_a_black_b_v'] if black_b else model['red_b_black_c_v']
    number = '? V' if readout in {'ac', 'ab', 'bc'} else f'{result:+g} V'
    return [
        path(red, RED), path(black, INK), dot(*positive, color=RED), dot(*negative, color=INK),
        label(238, 28, '红', 16, RED, 'end') if red_a else label(positive[0]+7, positive[1]-11, '红', 16, RED),
        label(negative[0]+9, negative[1]+22, '黑', 16, INK),
        '<rect x="478" y="116" width="112" height="98" rx="12" fill="#eff1e3" stroke="#526e65" stroke-width="2"/>',
        label(534, 153, '直流 V', 17, MUTED, 'middle'), label(534, 183, number, 28, BLUE, 'middle'),
        dot(510, 116, 3, color=RED), dot(556, 214, 3, color=INK),
        label(510, 133, 'V', 12, RED, 'middle'), label(556, 206, 'COM', 12, INK, 'middle'),
    ]


def circuit(model, view, readout, *, node_voltages=False):
    r1, r2 = model['r1_ohm']/1000, model['r2_ohm']/1000
    loaded = view in {'load', 'meter-load'}
    parts = [
        '<svg viewBox="0 0 600 336" role="img" aria-label="有标号的分压电路，C 为零伏参考">',
        path('M60 127 V40 H260 V74 M260 120 V185 M260 231 V263 H60 V183'),
        path('M260 148 H412 M260 263 H412'), dot(128, 40, 3, hollow=True), dot(157, 40, 3, hollow=True),
        path('M131 40 H154', INK), label(142, 24, 'S1 合', 17, MUTED, 'middle'),
        dot(60, 155, 28, hollow=True), label(60, 151, '+', 21, BLUE, 'middle'),
        label(60, 172, '−', 21, BLUE, 'middle'), label(77, 199, f'V1 · {model["supply_v"]:g} V', 18),
        path('M260 263 V288 M245 288 H275 M250 295 H270 M255 302 H265'),
        label(282, 301, '0 V', 17, MUTED),
    ]
    for name, resistance, y, highlighted in [('R1', r1, 74, view == 'upper'),
                                              ('R2', r2, 185, view in {'lower', 'ratio'})]:
        fill = '#f6e2b8' if highlighted else PAPER
        parts += [f'<rect x="246" y="{y}" width="28" height="46" rx="2" stroke="{BLUE}" stroke-width="3" fill="{fill}"/>',
                  label(232, y+30, f'{name} · {resistance:g} kΩ', 20, BLUE, 'end')]
    for node, y in [('A', 40), ('B', 148), ('C', 263)]:
        value = {'A': model['supply_v'], 'B': model['red_b_black_c_v'], 'C': 0.}[node]
        name = f'{node} · {value:g} V' if node_voltages else node
        baseline = y+22 if node == 'A' and readout in {'ac', 'ab', 'ab-value'} else y-7
        parts += [dot(260, y), label(276, baseline, name, 20, BLUE)]
    parts += [dot(412, 148, 5, hollow=not loaded), dot(412, 263, 5, hollow=not loaded)]
    if view in {'open', 'flow'}:
        parts.append(label(404, 132, 'Iout = 0', 18, GOLD, 'middle'))
    if view in {'flow', 'load'}:
        parts += [path('M260 53 v15 l-5 -7 m5 7 l5 -7', GOLD),
                  path('M260 159 v17 l-5 -7 m5 7 l5 -7', GOLD),
                  label(225, 65, 'I₁', 17, GOLD), label(225, 174, 'I₂', 17, GOLD)]
    if view in {'whole', 'upper', 'lower', 'ratio'}:
        start = 148 if view in {'lower', 'ratio'} else 40
        end = 148 if view == 'upper' else 263
        # Leave clear space between the voltage bracket and the actual conductors.
        parts.append(path(f'M302 {start+9} h9 V{end-9} h-9', GOLD, 2))
    if loaded:
        parts += [path('M412 148 V181 M412 229 V263'),
                  f'<rect x="398" y="181" width="28" height="48" rx="2" stroke="{BLUE}" stroke-width="3" fill="{PAPER}"/>',
                  label(443, 212, 'RL' if view == 'load' else 'Rin（表）', 22, BLUE)]
        if view == 'load':
            parts += [path('M344 148 h30 l-8 -5 m8 5 l-8 5', GOLD), label(356, 134, 'Iout', 17, GOLD, 'middle')]
    elif readout in {'ac', 'ab', 'bc', 'bc-value', 'ab-value', 'both'}:
        parts += meter(model, readout)
    if readout in {'both', 'current'}:
        parts.append(label(47, 305, f'I = {model["arm_current_ma"]:g} mA', 22, GOLD))
    parts.append('</svg>')
    return ''.join(parts)


def ratio_strip(model):
    r1, r2 = model['r1_ohm']/1000, model['r2_ohm']/1000
    count = 2 if r1 == r2 else int(r1+r2)
    upper_cells = round(count*(1-model['fraction']))
    parts = []
    for i in range(count):
        x, cell = 16 + 294*i/count, 294/count
        fill = '#e2be80' if i < upper_cells else '#8db8ad'
        parts.append(f'<rect x="{x:g}" y="175" width="{cell-2:g}" height="27" rx="2" fill="{fill}"/>')
    parts += [label(16, 231, f'上臂 {r1:g} kΩ', 18, GOLD), label(310, 231, f'下臂 {r2:g} kΩ', 18, BLUE, 'end')]
    return parts


def panel(beat, model):
    parts = ['<svg viewBox="0 0 330 300">']
    for i, line in enumerate(beat['on_screen']):
        y = 49 + i*77
        if line == 'Vout = Vin × R2 / (R1 + R2)':
            parts += [label(12, y+7, 'Vout = Vin ×', 23, BLUE),
                      label(235, y-8, 'R2', 22, BLUE, 'middle'), path(f'M177 {y} H293', BLUE, 2),
                      label(235, y+25, 'R1 + R2', 20, BLUE, 'middle')]
        else:
            # Fit technical expressions without breaking units, subscripts or fractions.
            units = sum(1 if ord(c) > 0x2e80 else .65 for c in line)
            size = min(23, int(297/max(1, units)))
            parts.append(label(16, y, line, size, BLUE if i == 0 else INK))
    if beat['id'] in {'b10', 'b13', 'b18', 'b20'}:
        parts.extend(ratio_strip(model))
    elif beat['id'] == 'b24':
        parts += [label(16, 199, '下一题的条件', 17, MUTED),
                  label(16, 232, '12 V · R1 = R2 = 10 kΩ', 20, BLUE)]
    elif beat['pause_after_seconds_planned']:
        parts.append(label(16, 216, f'留 {beat["pause_after_seconds_planned"]} 秒自己算', 18, GOLD))
    parts.append(label(16, 276, '理想直流模型 · 教学示意' if beat['view'] != 'meter-load' else '电压表直流输入等效示意', 16, MUTED))
    return ''.join([*parts, '</svg>'])


def exercise():
    scenarios = current_loop_model.open_divider_evidence()
    hidden, solved, notes = {}, {}, {}
    for key in CASES:
        model = scenarios[key]
        hidden[key] = circuit(model, 'ports', 'bc')
        solved[key] = circuit(model, 'lower', 'both')
        notes[key] = (f'回路电流 {model["arm_current_ma"]:g} mA，红 B 黑 C 读 '
                      f'{model["red_b_black_c_v"]:+g} V。外部负载电流为 0 A。')
    return hidden, solved, notes
