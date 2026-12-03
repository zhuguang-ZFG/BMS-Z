"""Render and audit the narration-timed contact sheets for chapter lesson 2."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw

import common
import compose
import lesson_motion
import series_drop_motion as motion
import spec

SLUG = 'I-C00-L02-series-drop'
TARGET_BEATS = ['b01', 'b03', 'b05', 'b07', 'b09', 'b12', 'b14', 'b15',
                'b16', 'b18', 'b19', 'b20', 'b21', 'b22', 'b23']


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _panel_boxes(beat, t, width, height):
    boxes = []
    old_text, old_wrap, old_write = motion._text, lesson_motion.wrap, lesson_motion.write

    def track_text(draw, xy, value, size=30, color=lesson_motion.ink.INK,
                   anchor=None, bold=False):
        font = common.font('bold' if bold else 'text', size)
        box = draw.textbbox(xy, str(value), font=font, anchor=anchor)
        boxes.append((str(value), tuple(map(int, box))))
        return old_text(draw, xy, value, size, color, anchor, bold)

    def track_wrap(draw, xy, value, max_width, size=32, color=lesson_motion.ink.INK, bold=False):
        import compose as compose_module
        font = common.font('bold' if bold else 'text', size)
        lines = compose_module.wrap_punct_first(value, font, max_width)
        for i, line in enumerate(lines):
            point = (xy[0], xy[1] + i*size*1.35)
            boxes.append((line, tuple(map(int, draw.textbbox(point, line, font=font)))))
        return old_wrap(draw, xy, value, max_width, size, color, bold)

    def track_write(img, value, xy, p, size=33):
        if p > 0:
            strokes = lesson_motion.lettering(value, xy, size)
            points = [point for line, _, _ in strokes for point in line]
            if points:
                boxes.append((value, (int(min(x for x, _ in points)-2),
                                      int(min(y for _, y in points)-2),
                                      int(max(x for x, _ in points)+2),
                                      int(max(y for _, y in points)+2))))
        return old_write(img, value, xy, p, size)

    motion._text = track_text
    lesson_motion.wrap = track_wrap
    lesson_motion.write = track_write
    try:
        image = motion.panel(beat, t, width, height)
    finally:
        motion._text, lesson_motion.wrap, lesson_motion.write = old_text, old_wrap, old_write
    return boxes, image


def build(slug=SLUG):
    if slug != SLUG:
        raise ValueError('This audit is specific to the series-drop-v1 renderer')
    timeline = spec.timeline(slug)
    by_beat = {beat['lesson']['id']: beat for beat in timeline['beats']}
    folder = common.MEDIA/'review'/f'{slug}-20261202'
    folder.mkdir(parents=True, exist_ok=True)
    layout_errors, spacing_errors, pen_errors = [], [], []
    contact = {aspect: [] for aspect in common.ASPECTS}
    for bid in TARGET_BEATS:
        beat = by_beat[bid]
        events = beat.get('effect_cues', [])
        # Effect cues are declared in authoring order, which can differ from
        # spoken order.  Sample after the latest cue so the contact sheet shows
        # the completed visual state rather than an arbitrary earlier reveal.
        latest_cue = max((float(event['second']) for event in events), default=None)
        preview_t = min(beat['vo_dur']-.12,
                        max(.12, latest_cue+1. if latest_cue is not None
                            else beat['vo_dur']*.55))
        for aspect, geo in common.ASPECTS.items():
            frame = common.video_bg(geo).copy()
            try:
                motion.draw(frame, geo, beat, preview_t)
            except Exception as exc:
                layout_errors.append(f'{aspect}/{bid}: {type(exc).__name__}: {exc}')
                continue
            if frame.size != (geo.w, geo.h):
                layout_errors.append(f'{aspect}/{bid}: wrong canvas size {frame.size}')
            panel_size = (920, 392) if geo.portrait else (600, 600)
            boxes, panel = _panel_boxes(beat, preview_t, *panel_size)
            if panel.size != panel_size:
                layout_errors.append(f'{aspect}/{bid}: wrong note-panel size {panel.size}')
            for text, (x1, y1, x2, y2) in boxes:
                if x1 < 0 or y1 < 0 or x2 > panel_size[0] or y2 > panel_size[1]:
                    layout_errors.append(f'{aspect}/{bid}: panel text outside safe area: {text}')
            for i, (text_a, a) in enumerate(boxes):
                for text_b, b in boxes[i+1:]:
                    overlap_x = min(a[2], b[2])-max(a[0], b[0])
                    overlap_y = min(a[3], b[3])-max(a[1], b[1])
                    if overlap_x > 2 and overlap_y > 2:
                        spacing_errors.append(f'{aspect}/{bid}: {text_a} overlaps {text_b}')
            local = common.ROOT/'.local'/f'preview-{slug}-{aspect}-{bid}.png'
            frame.save(local)
            contact[aspect].append((bid, local))
    for formula, cue_name in motion.FORMULAS.values():
        try:
            lesson_motion.lettering(formula, (10, 10), 30)
        except ValueError as exc:
            pen_errors.append(str(exc))
    renderer_hash = _sha(common.ROOT/'tools/video/series_drop_motion.py')
    for aspect, items in contact.items():
        if not items:
            continue
        if aspect == '16x9':
            thumb, cols, label_h = (480, 270), 3, 24
        else:
            thumb, cols, label_h = (270, 480), 2, 24
        rows = (len(items)+cols-1)//cols
        sheet = Image.new('RGB', (thumb[0]*cols, (thumb[1]+label_h)*rows), 'white')
        draw = ImageDraw.Draw(sheet)
        for i, (bid, path) in enumerate(items):
            x, y = (i%cols)*thumb[0], (i//cols)*(thumb[1]+label_h)
            sheet.paste(Image.open(path).convert('RGB').resize(thumb, Image.Resampling.LANCZOS),
                        (x, y+label_h))
            draw.text((x+8, y+3), bid, font=common.font('bold', 16), fill='#263b3d')
        sheet.save(folder/f'animation-contact-{aspect}.jpg', quality=91, optimize=True)
    common.save_json(common.EPISODES/slug/'motion-layout-audit.json', {
        'beats': len(TARGET_BEATS), 'aspects': list(common.ASPECTS),
        'errors': layout_errors, 'passed': not layout_errors})
    common.save_json(common.EPISODES/slug/'note-spacing-audit.json', {
        'panels_checked': len(TARGET_BEATS)*len(common.ASPECTS),
        'errors': spacing_errors, 'passed': not spacing_errors})
    common.save_json(common.EPISODES/slug/'pen-audit.json', {
        'renderer_sha256': renderer_hash, 'formulas_checked': len(motion.FORMULAS),
        'errors': pen_errors})
    print(f'{len(TARGET_BEATS)} beats × {len(common.ASPECTS)} aspects; '
          f'layout={len(layout_errors)} errors, spacing={len(spacing_errors)}, pen={len(pen_errors)}')
    print(folder/'animation-contact-16x9.jpg')
    print(folder/'animation-contact-9x16.jpg')
    return 0 if not (layout_errors or spacing_errors or pen_errors) else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug', default=SLUG)
    raise SystemExit(build(parser.parse_args().slug))
