"""Draw the actual B–C load branch and the two equivalent circuits in lesson four."""
from current_loop_model import loaded_divider_evidence
from open_divider_review import BLUE, GOLD, INK, MUTED, PAPER, RED, dot, label, path

SLUG = 'I-C00-L04-loaded-divider'
CASES = {'open': '断开负载', 'loaded_10k': '接 10 kΩ', 'loaded_100k': '换 100 kΩ'}
VIEWS = {'bench', 'parallel', 'equivalent', 'junction', 'source-zero', 'compare', 'thevenin', 'netlist'}
READOUTS = {'guess', 'voltage', 'source', 'currents'}


def number(value, digits=3):
    return f'{value:.{digits}f}'.rstrip('0').rstrip('.') or '0'


def resistor(x, top, name, *, left=False, focus=False):
    fill = '#f7e2b3' if focus else PAPER
    return (f'<rect x="{x-10}" y="{top}" width="20" height="41" rx="2" '
            f'fill="{fill}" stroke="{BLUE}" stroke-width="3"/>'
            + label(x-17 if left else x+18, top+25, name, 18, BLUE, 'end' if left else 'start'))


def arrow(x, y, color=GOLD, *, right=False):
    line = 'h22 l-7 -5 m7 5 l-7 5' if right else 'v20 l-5 -7 m5 7 l5 -7'
    return path(f'M{x} {y} {line}', color, 2.7)


def meter(value):
    return ''.join(['<rect x="481" y="113" width="106" height="117" rx="10" fill="#edf2e8" stroke="#596f67" stroke-width="2"/>',
                    path('M427 145 C459 145 469 94 489 98 Q498 100 498 113', RED),
                    path('M427 264 Q480 281 537 249 L552 230', INK),
                    dot(427,145,color=RED), dot(427,264,color=INK),
                    label(425,132,'红',15,RED), label(437,289,'黑',15,INK),
                    dot(498,113,3,color=RED), dot(552,230,3,color=INK),
                    label(499,133,'V',13,RED,'middle'),label(552,221,'COM',12,INK,'middle'),
                    label(534,158,'直流 V',18,MUTED,'middle'),
                    label(534,194,value,18 if len(value)>7 else 23,BLUE,'middle')])


def compare_panels(model, tall):
    # B and C stay at the same side of each drawing. Only the source and load change.
    req = number(model['lower_eq_ohm'] / 1000)
    rout = number(model['output_ohm'] / 1000)
    work = ''.join([
        label(12,24,'工作图 · 接入 10 kΩ 负载',19,INK),
        path('M33 76 V48 H119 V60 M33 102 V230 H261 M119 101 V142 H261 M119 142 V157 M119 198 V230 M214 142 V157 M214 198 V230'),
        dot(33,89,13,hollow=True),label(33,89,'+',13,BLUE,'middle'),label(33,100,'−',12,BLUE,'middle'),
        label(53,95,'12 V',16,INK),
        resistor(119,60,'R1'),resistor(119,157,'R2',left=True,focus=True),
        resistor(214,157,'RL',focus=True),dot(119,142),dot(214,142),dot(214,230),
        label(268,147,'B',18,BLUE),label(268,235,'C',18,BLUE),
        label(149,268,f'R2 ∥ RL = {req} kΩ',22,INK,'middle')])
    zero = ''.join([
        label(12,24,'求 Rout · 移去负载',19,INK),
        path('M119 48 H33 V230 H261 M119 48 V60 M119 101 V157 M119 198 V230 M119 142 H261'),
        resistor(119,60,'R1',focus=True),resistor(119,157,'R2',focus=True),
        dot(119,142),dot(119,230),label(34,117,'导线',16,MUTED),
        label(268,147,'B',18,BLUE),label(268,235,'C',18,BLUE),
        label(149,268,f'R1 ∥ R2 = {rout} kΩ',22,INK,'middle')])
    ports = ''.join(dot(261, y, 4, hollow=True) for y in (142, 230))
    size = '300 562' if tall else '610 282'
    offset = '0 282' if tall else '310 0'
    return (f'<svg viewBox="0 0 {size}" role="img" aria-label="左或上为工作图，下臂与负载并联。另一张图移去负载并将电源置零，上下两臂并联。">'
            f'<g>{work}{ports}</g><g transform="translate({offset})">{zero}{ports}</g></svg>')


def circuit(model, view='bench', readout='guess', *, tall=False):
    if view == 'compare':
        return compare_panels(model, tall)
    if view == 'source-zero':
        return ''.join([
            '<svg viewBox="0 0 610 326" role="img" aria-label="求输出电阻的草图，两个独立的 B 到 C 路径经过 R1 和 R2">',
            label(18,23,'求 Rout 的纸上草图',17,MUTED),
            path('M198 42 H48 V264 H427 M198 42 V64 M198 105 V188 M198 229 V264 M198 145 H427'),
            resistor(198,64,'R1 · 10 kΩ',left=True,focus=True),resistor(198,188,'R2 · 10 kΩ',left=True,focus=True),
            dot(198,42),label(210,38,'A',20,BLUE),dot(198,145),label(210,137,'B',20,BLUE),
            dot(198,264),label(210,287,'C',20,BLUE),dot(427,145,5,hollow=True),dot(427,264,5,hollow=True),
            label(58,166,'V1 置零',18,MUTED),label(443,151,'B',18,BLUE),label(443,270,'C',18,BLUE),
            label(341,208,'从端口看进去',18,GOLD),label(52,306,'草图中 A、C 同电位',16,MUTED),'</svg>'])
    opened = model['load_ohm'] is None
    equivalent = view == 'equivalent'
    port_model = view == 'thevenin'
    supply = model['open_v'] if port_model else model['supply_v']
    top_label = 'Rout · 5 kΩ' if port_model else 'R1 · 10 kΩ'
    load_label = 'RL · 10 kΩ' if opened else f'RL · {number(model["load_ohm"]/1000)} kΩ'
    read_voltage = readout in {'voltage','currents'}
    title = {'thevenin':'端口等效 · 盒内 6 V 串 5 kΩ', 'equivalent':'两条并联支路合并后', 'netlist':'in = A　out = B　0 = C'}.get(view,'')
    value = '? V'
    if read_voltage:
        approx = '≈ ' if model['load_ohm'] == 100000 else ''
        value = f'{approx}+{number(model["vout_v"])} V'
    parts = [f'<svg viewBox="0 0 610 326" role="img" aria-label="红 B 黑 C，表头 {value}">',
             label(12,19,title,15,MUTED) if title else '',
             path('M48 114 V42 H198 V64 M198 105 V145 H427 M48 173 V264 H427'),
             dot(48,144,29,hollow=True),label(48,141,'+',22,BLUE,'middle'),label(48,162,'−',22,BLUE,'middle'),
             label(86,151,f'{"Vth" if port_model else "V1"} · {number(supply)} V',17),
             resistor(198,64,top_label,left=True),
             dot(198,145),label(207,135,'B',20,BLUE),dot(198,264),label(215,282,'C',20,BLUE),
             path('M198 265 v22 m-12 0 h24 m-20 6 h16 m-12 6 h8'),label(220,307,'0 V',17,MUTED)]
    if not port_model:
        parts += [dot(198,42),label(208,36,'A',20,BLUE),
                  path('M198 145 V188 M198 229 V264')]
        name = f'Req · {number(model["lower_eq_ohm"]/1000)} kΩ' if equivalent else 'R2 · 10 kΩ'
        parts.append(resistor(198,188,name,left=True,focus=view in {'parallel','equivalent'}))
    if not equivalent:
        # The load switch is in the branch only. The meter stays on the port side of it.
        parts += [dot(321,145),path('M321 145 V154 M321 181 V196 M321 237 V264'),dot(321,264),
                  dot(321,155,2.8,hollow=True),dot(321,180,2.8,hollow=True),
                  path('M321 158 L306 174' if opened else 'M321 158 V177', INK),
                  label(340,178,'Sₗ 断' if opened else 'Sₗ 合',16,MUTED),
                  resistor(321,196,load_label,focus=view=='parallel')]
    if port_model:
        parts += [arrow(254,145,right=True),label(265,133,'IL',17,GOLD,'middle')]
    if view == 'junction':
        parts += [arrow(198,112),label(166,130,'I₁',17,GOLD),
                  arrow(198,156,BLUE),label(166,176,'I₂',17,BLUE),
                  arrow(254,145,INK,right=True),label(265,133,'IL',17,INK,'middle')]
    parts.append(meter(value))
    if readout == 'source':
        parts.append(label(16,309,f'I₁ = {number(model["source_ma"])} mA',18,GOLD))
    parts.append('</svg>')
    return ''.join(parts)


def panel(beat, model):
    items = ['<svg viewBox="0 0 330 300">']
    for i, line in enumerate(beat['on_screen']):
        ems = sum(1 if ord(c)>0x2e80 else .62 for c in line)
        size = min(24, int(296 / max(ems, 1)))
        items.append(label(12,43+i*62,line,size,BLUE if i==0 else INK))
    if beat['readout']=='currents':
        items.extend(ledger(model, y=149))
        if model['load_ohm'] == 100000:
            items.append(label(12, 252, '精确值（mA） 22/35 = 20/35 + 2/35', 16, INK))
    elif beat['pause_after_seconds_planned']:
        items.append(label(12,209,f'留 {beat["pause_after_seconds_planned"]} 秒自己算',17,GOLD))
    items.append(label(12,280,'ngspice 直流工作点' if beat['view']=='netlist' else '理想直流稳态',15,MUTED))
    return ''.join([*items,'</svg>'])


def ledger(model, y):
    mark = '≈ ' if model['load_ohm'] == 100000 else ''
    return [label(12, y+i*37, f'{name}　{mark}{number(model[key])} mA', 19, color)
            for i,(name,key,color) in enumerate([('上臂 I₁','source_ma',GOLD),
                                                  ('下臂 I₂','lower_ma',BLUE),
                                                  ('负载 IL','load_ma',INK)])]


def exercise():
    models = loaded_divider_evidence()
    hidden, solved, notes = {}, {}, {}
    for key in CASES:
        m = models[key]
        hidden[key] = circuit(m, 'junction', 'guess')
        solved[key] = circuit(m, 'junction', 'voltage')
        qualifier = '约 ' if key == 'loaded_100k' else ''
        notes[key] = [f'{label} {qualifier}{number(m[field])} mA' for label, field in
                      [('上臂', 'source_ma'), ('下臂', 'lower_ma'), ('负载', 'load_ma')]]
        if key == 'loaded_100k':
            notes[key].append('精确值（mA） 22/35 = 20/35 + 2/35。三项各自取近似值，末位会差 0.001 mA。')
    return hidden, solved, notes


def ink_player():
    import lesson_motion
    from open_divider_ink import stroke_player
    groups = [lesson_motion.lettering(text, (x,66), 37, color) for text,x,color in
              [('0.8',46,GOLD),('=',169,INK),('0.4',241,BLUE),('+',365,INK),('0.4',438,INK)]]
    guides = ''.join([label(28,32,'电流单位 mA',20,MUTED),
                      label(87,143,'上臂 I₁',23,GOLD,'middle'),
                      label(282,143,'下臂 I₂',23,BLUE,'middle'),
                      label(479,143,'负载 IL',23,INK,'middle')])
    return stroke_player(groups, '在 B 点核对三路电流', '接 10 kΩ 时的节点电流，单位 mA。0.8 等于 0.4 加 0.4。',
                         start=0, guides=guides)
