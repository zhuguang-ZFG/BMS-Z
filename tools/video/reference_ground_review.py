"""Compact SVG frames for reviewing the reference-ground lesson storyboard."""
from __future__ import annotations

from html import escape


INK = '#263b3d'
BLUE = '#176b73'
GOLD = '#b88032'
RED = '#9c4038'
PAPER = '#fffdf5'


def label(x, y, value, size=20, color=INK, anchor='middle'):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{color}">{escape(str(value))}</text>'
    )


def circuit(model, view):
    background = f'<rect width="600" height="320" rx="12" fill="{PAPER}"/>'
    if view in {
        'question', 'assumptions', 'nodes', 'equation', 'positive', 'negative',
        'compare', 'negative_reference', 'positive_reference', 'closed_loop',
        'check_reference', 'exercise',
    }:
        p_ground = view == 'positive_reference'
        grounded_node = 'P' if p_ground else 'N'
        ground_mark = (
            '<path d="M112 197v34m-14 0h28m-9 7h-10m-7 7h24" '
            f'fill="none" stroke="{INK}" stroke-width="3"/>'
        )
        p_value, n_value = ('0 V', '−9 V') if p_ground else ('+9 V', '0 V')
        readings = {
            'positive': '+9 V',
            'negative': '−9 V',
            'question': '? V',
            'exercise': '? V',
        }
        if view == 'compare':
            display = (
                label(410, 144, '红 P · 黑 N', 20, BLUE)
                + label(410, 184, '+9 V', 30, BLUE)
                + label(410, 223, '红 N · 黑 P', 20, RED)
                + label(410, 263, '−9 V', 30, RED)
            )
        else:
            display = (
                label(414, 172, '直流电压', 17, '#62736b')
                + label(414, 225, readings.get(view, '9 V'), 36, BLUE)
            )
        probe_reversed = view == 'negative'
        red_x, black_x = ((112, 256) if probe_reversed else (256, 112))
        red_node, black_node = (('N', 'P') if probe_reversed else ('P', 'N'))
        p_label = p_value if view in {'positive_reference', 'negative_reference'} else 'P'
        n_label = n_value if view in {'positive_reference', 'negative_reference'} else 'N'
        p_state = label(
            340 if p_ground else 260, 80 if p_ground else 92,
            f'{p_label} · 正极', 20, BLUE,
        )
        n_state = label(112, 202, f'{n_label} · 负极', 20, BLUE)
        probes = ''
        if view in {'question', 'positive', 'negative', 'compare', 'exercise'}:
            probes = (
                f'<path d="M{red_x} 109v44" stroke="{RED}" stroke-width="3"/>'
                f'<path d="M{black_x} 220v-37" stroke="{INK}" stroke-width="3"/>'
                + label(red_x, 104, '红', 16, RED)
                + label(black_x, 249, '黑', 16, INK)
                + label(415, 120, f'红 {red_node} · 黑 {black_node}', 18)
            )
        if view in {'closed_loop', 'negative_reference', 'positive_reference'}:
            probes = (
                '<path d="M112 137h92v-26h50v26h146v90h-288v-20" '
                f'fill="none" stroke="{GOLD}" stroke-width="4" stroke-linejoin="round"/>'
                + label(410, 118, '完整闭合回路', 20, GOLD)
            )
        ground = ground_mark if grounded_node == 'N' else (
            '<path d="M260 91v18m-14 0h28m-9 7h-10m-7 7h24" '
            f'fill="none" stroke="{INK}" stroke-width="3"/>'
        )
        image = (
            background
            + '<circle cx="112" cy="164" r="33" fill="none" stroke="'
            + BLUE + '" stroke-width="4"/>'
            + label(112, 171, '9 V', 19, BLUE)
            + '<path d="M112 131V91H260V131m0 66v30H112v-23" '
            + f'fill="none" stroke="{BLUE}" stroke-width="4"/>'
            + '<path d="M241 132l19 0m-9-8l9 8-9 8m0 57l19 0m-10-8l10 8-10 8" '
            + f'fill="none" stroke="{GOLD}" stroke-width="3"/>'
            + '<rect x="347" y="145" width="135" height="96" rx="8" '
            + f'fill="#f2f3df" stroke="{BLUE}" stroke-width="3"/>'
            + p_state + n_state + probes + ground + display
        )
        if view == 'equation':
            image += label(415, 203, 'V红黑 = V红 − V黑', 19, BLUE)
        if view == 'negative_reference':
            image += label(414, 270, 'N 被选作 0 V', 17, GOLD)
        if view == 'positive_reference':
            image += label(414, 270, 'P 被选作 0 V', 17, GOLD)
        return f'<svg viewBox="0 0 600 320" role="img">{image}</svg>'

    if view in {'return_path', 'drop', 'layout', 'check_loop'}:
        lines = [
            f'<path d="M60 105H240m0 0H420v110H60v-110" fill="none" stroke="{BLUE}" stroke-width="5"/>',
            f'<rect x="208" y="87" width="65" height="36" rx="5" fill="{PAPER}" stroke="{GOLD}" stroke-width="3"/>',
            label(240, 111, 'R回', 18, GOLD),
            f'<path d="M350 215h70v-65h-68" fill="none" stroke="{RED}" stroke-width="4"/>',
            '<path d="M208 95l12 12m0-12l-12 12" stroke="'
            + RED + '" stroke-width="3"/>',
        ]
        lines.extend([
            label(95, 92, '电源', 18, BLUE),
            label(372, 141, '负载', 18, RED),
            label(315, 249, f'{model.get("illustrative_current_a", 1):g} A 回流', 19, GOLD),
        ])
        if view in {'return_path', 'drop'}:
            resistance = model.get('illustrative_resistance_ohm', 0.1)
            lines.append(label(240, 153, f'{resistance:g} Ω', 19, GOLD))
        if view == 'drop':
            lines.append(label(315, 287, f'ΔV = {model.get("voltage_drop_v", 0.1):g} V', 23, RED))
        if view == 'layout':
            lines.extend([
                f'<path d="M60 139H154v54h102v22" fill="none" stroke="{GOLD}" stroke-width="3" stroke-dasharray="8 5"/>',
                label(195, 181, '敏感信号回程', 16, GOLD),
                label(435, 270, '按回流路径决定汇接', 17, BLUE),
            ])
        if view == 'check_loop':
            lines.append(label(310, 287, '从电源出发，再回到电源', 19, GOLD))
        return f'<svg viewBox="0 0 600 320" role="img">{background}{"".join(lines)}</svg>'

    if view in {'adc_question', 'adc_reveal'}:
        bits = model.get('resolution_bits', 12)
        codes = model.get('ideal_codes', 4096)
        lsb_mv = model.get('lsb_v', 0.0008056640625) * 1000
        offset_mv = model.get('offset_v', 0.1) * 1000
        count = model.get('offset_lsb', 124.12121212121212)
        ticks = ''.join(
            f'<path d="M{70 + index * 28} 115v{22 if index % 4 == 0 else 11}" '
            f'stroke="{BLUE}" stroke-width="2"/>'
            for index in range(17)
        )
        image = (
            background
            + f'<path d="M70 115h448" stroke="{BLUE}" stroke-width="4"/>{ticks}'
            + label(70, 83, '0 V', 18, BLUE, 'start')
            + label(518, 83, f'{model.get("reference_v", 3.3):g} VREF', 18, BLUE, 'end')
            + label(294, 180, f'{bits} 位 · {codes} 个量化间隔', 23, INK)
            + label(294, 219, f'{lsb_mv:.3f} mV / LSB', 22, GOLD)
        )
        if view == 'adc_reveal':
            image += label(294, 270, f'{offset_mv:g} mV ≈ {count:.0f} LSB', 25, RED)
        else:
            image += label(294, 270, '100 mV = ? LSB', 25, GOLD)
        return f'<svg viewBox="0 0 600 320" role="img">{image}</svg>'

    if view in {'operating_point', 'saturation'}:
        axes = f'<path d="M78 267V56M78 267H530" stroke="{INK}" stroke-width="2"/>'
        if view == 'operating_point':
            image = (
                background + axes
                + f'<path d="M95 243h90v-58h105v-52h105v-52h100" fill="none" stroke="{BLUE}" stroke-width="4"/>'
                + label(300, 295, '先定直流工作点，再讨论交流', 20, GOLD)
                + label(302, 87, 'C：直流稳态按开路', 17, INK)
                + label(302, 116, 'L：直流稳态按短路', 17, INK)
            )
        else:
            image = (
                background + axes
                + f'<path d="M98 215q30-62 60 0t60 0t60 0t60 0t60 0t60 0" fill="none" stroke="{GOLD}" stroke-width="3"/>'
                + f'<path d="M98 132q30-52 60-4t60-4t60 4v-72h180v78q-40-5-60 0t-60 0t-60 0t-60-2" fill="none" stroke="{RED}" stroke-width="4"/>'
                + label(330, 63, '输出已贴住电源轨', 19, RED)
                + label(300, 295, '线性小信号前提不成立', 19, GOLD)
            )
        return f'<svg viewBox="0 0 600 320" role="img">{image}</svg>'

    raise ValueError(f'Unknown reference-ground storyboard view: {view}')


def panel(beat, model):
    lines = []
    for index, value in enumerate(beat['on_screen']):
        lines.append(
            f'<text x="18" y="{44 + index * 54}" font-size="22" fill="{BLUE}">'
            f'{escape(value)}</text>'
        )
    notes = {
        'battery': '理想 9 V 电池 · 电压按红端减黑端',
        'return': '教学示意 · R回 = 0.1 Ω，I回 = 1 A',
        'adc': '量化算例 · 不代表某块板的实测码值',
        'dc': '分析前提 · 先确认直流稳态和工作点',
    }
    hint = notes.get(beat['model_case'], '')
    lines.append(
        f'<text x="18" y="298" font-size="16" fill="#62736b">{escape(hint)}</text>'
    )
    return '<svg viewBox="0 0 360 330" role="img">' + ''.join(lines) + '</svg>'
