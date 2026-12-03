"""Chapter-lesson covers, drawn with each lesson's own circuit."""
from __future__ import annotations

from PIL import Image, ImageDraw

import common
import lesson_motion

CIRCUIT_CROP = (47, 66, 858, 500)


def render(size: tuple[int, int], lesson: dict) -> tuple[Image.Image, dict]:
    width, height = size
    wide = width > height
    paper, blue, gold = lesson_motion.PAPER, lesson_motion.BLUE, lesson_motion.GOLD
    ink = '#213c3d'
    image = Image.new('RGB', size, paper)
    draw = ImageDraw.Draw(image)
    margin = 244 if wide else 86
    top = 140 if wide else (height - 1080) // 2 + 87
    boxes = {}

    def label(name, text, y, font_size, color, *, bold=False):
        point = (margin, y)
        font = common.font('bold' if bold else 'text', font_size)
        draw.text(point, text, font=font, fill=color, anchor='lt')
        boxes[name] = draw.textbbox(point, text, font=font, anchor='lt')

    position = lesson['collection_position']
    volume = {'I': '一', 'II': '二'}[position['volume']]
    label('owner', lesson['owner'], top, 55 if wide else 47, blue, bold=True)
    label('position', f"卷{volume} · 第{position['chapter']}章 · 第{position['lesson']}讲",
          top + 81 if wide else top + 66, 39 if wide else 33, ink)

    divider = lesson.get('motion_profile') == 'open-divider-v1'
    loaded = lesson.get('motion_profile') == 'loaded-divider-v1'
    ground = lesson.get('motion_profile') == 'reference-ground-v1'
    title = (['挪动黑表笔', '重新认识参考地'] if ground else
             ['接上负载', '6 V 变 4 V？'] if loaded else
             ['空载分压', '公式怎么来'] if divider else lesson['title'].split('，', 1))
    if len(title) == 1:
        raw = title[0]
        if '与' in raw:
            split = raw.index('与') + 1
            title = [raw[:split], raw[split:]]
        else:
            midpoint = max(1, len(raw) // 2)
            title = [raw[:midpoint], raw[midpoint:]]
    title_size = (78 if wide else 94) if ground else (84 if wide else 100) if loaded else 111 if wide else 116
    y = top + (208 if wide else 169)
    for i, line in enumerate(title):
        label(f'title-{i}', line, y + i * (title_size + 32), title_size,
              ink if i == 0 else blue, bold=True)

    left, _, right, bottom = boxes[f'title-{len(title)-1}']
    draw.line([(left + 6, bottom + 23), (left + (right - left) * .50, bottom + 19),
               (right - 28, bottom + 21)], fill=gold, width=8)

    opening = lesson['segments'][0]['beats'][0]
    if loaded:
        import loaded_divider_motion
        circuit = loaded_divider_motion.plate(('loaded_10k','junction','voltage'))
    elif ground:
        import reference_ground_motion
        circuit = reference_ground_motion.cover_circuit()
    elif divider:
        import open_divider_motion
        circuit = open_divider_motion.plate(('base','ports','bc',False))
    elif lesson.get('motion_profile') == 'series-drop-v1':
        import series_drop_motion
        drop_beat = next(b for s in lesson['segments'] for b in s['beats'] if b['id'] == 'b12')
        circuit = series_drop_motion.circuit(drop_beat, 10).crop(CIRCUIT_CROP)
    else:
        circuit = lesson_motion.base_circuit(opening, 0).crop(CIRCUIT_CROP)
    circuit_width = 790 if wide else 894
    if (divider or loaded) and width == height:
        circuit_width = 842
    circuit_height = round(circuit.height * circuit_width / circuit.width)
    x = 858 if wide else (width - circuit_width) // 2
    y = 377 if wide else top + 494
    image.paste(circuit.resize((circuit_width, circuit_height), Image.Resampling.LANCZOS), (x, y))
    boxes['circuit'] = (x, y, x + circuit_width, y + circuit_height)

    if wide:
        prompt = ('换了表笔，电池正负会跟着变吗？' if ground else
                  '表笔一直没动，电流去了哪里？' if loaded else '输出端空着，表上会读零吗？'
                  if divider else '串联回路，先猜三个位置的电流')
        label('prompt', prompt, 835, 37, ink)
    return image, {'boxes': boxes}


def issues(image: Image.Image, meta: dict) -> list[str]:
    """Check text and diagram placement in the artwork and its 4:3 center crop."""
    width, height = image.size
    safe_left = max(0, (width - height * 4 / 3) / 2)
    safe_right = width - safe_left
    boxes = meta['boxes']
    errors = []
    for name, (x1, y1, x2, y2) in boxes.items():
        if not (safe_left <= x1 < x2 <= safe_right and 0 <= y1 < y2 <= height):
            errors.append(f'{name} 越出封面安全区')
        for other, (u1, v1, u2, v2) in boxes.items():
            if other < name and max(x1, u1) < min(x2, u2) and max(y1, v1) < min(y2, v2):
                errors.append(f'{name} 与 {other} 重叠')
    low, high = image.convert('L').getextrema()
    if high - low < 120:
        errors.append('封面对比度不足')
    return errors
