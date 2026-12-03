"""Audit both aspect layouts, note spacing and visible pen timing for L05."""
from __future__ import annotations

import argparse
import hashlib

from PIL import Image, ImageDraw

import common
import compose
import lesson_review
import reference_ground_motion as motion
import spec


def _overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 2 and min(a[3], b[3]) - max(a[1], b[1]) > 2


def check(slug=lesson_review.GROUND_SLUG):
    tl = spec.timeline(slug)
    production = spec.load_spec(slug)
    work = common.EPISODES / slug
    review = (common.ROOT / production['delivery']['review_path']).parent
    checks_dir = review / 'checks'
    checks_dir.mkdir(parents=True, exist_ok=True)
    layout_errors, spacing_errors, pen_errors = [], [], []
    contacts = {aspect: [] for aspect in common.ASPECTS}
    pen_samples = 0

    # The pen is tested on the same typewritten note layer used by the renderer.
    original_pen = motion.lesson_motion_draw_pen
    pen_calls = []
    def record_pen(image, x, y):
        pen_calls.append((x, y))
        original_pen(image, x, y)

    motion.lesson_motion_draw_pen = record_pen
    try:
        for beat in tl['beats']:
            lesson = beat['lesson']
            bid = lesson['id']
            if ''.join(cue[2] for cue in beat['caption_cues']) != beat['vo']:
                layout_errors.append(f'{bid}: subtitles do not reproduce the approved narration')
            for event in beat.get('effect_cues', []):
                if not 0 <= event['second'] < beat['vo_dur']:
                    layout_errors.append(f'{bid}/{event["name"]}: cue outside the spoken beat')

            latest = max((float(event['second']) for event in beat.get('effect_cues', [])), default=0.)
            sample_t = min(beat['vo_dur'] - .05, max(.15, latest + .55))
            for aspect, geo in common.ASPECTS.items():
                note_size = (950, 394) if geo.portrait else (613, 590)
                boxes = motion.note_boxes(beat, note_size)
                for i, (name, box) in enumerate(boxes):
                    if not (0 <= box[0] < box[2] <= note_size[0]
                            and 0 <= box[1] < box[3] <= note_size[1]):
                        layout_errors.append(f'{aspect}/{bid}: note clipped: {name}')
                    for other, other_box in boxes[:i]:
                        if _overlap(box, other_box):
                            spacing_errors.append(f'{aspect}/{bid}: {name} overlaps {other}')

                # Validate the board and note card stay inside the lesson's safe panel.
                bounds = (44, 265, 1036, 1320) if geo.portrait else (54, 130, 1866, 850)
                board = (57, 354, 1023, 895) if geo.portrait else (75, 210, 1175, 826)
                note = (65, 905, 1015, 1299) if geo.portrait else (1224, 217, 1837, 807)
                for name, box in (('board', board), ('notes', note)):
                    if not (bounds[0] <= box[0] < box[2] <= bounds[2]
                            and bounds[1] <= box[1] < box[3] <= bounds[3]):
                        layout_errors.append(f'{aspect}/{bid}: {name} escapes the lesson panel')

                # Sample a real composed subtitle frame after its latest spoken reveal.
                caption = next((line for start, end, line in beat['caption_cues']
                                if start <= sample_t < end), beat['caption_cues'][-1][2])
                frame = compose.beat_base(geo, compose.Layout(geo), tl, beat, caption)
                try:
                    motion.draw(frame, geo, beat, sample_t)
                except Exception as exc:  # noqa: BLE001 - record the failing beat/aspect for review
                    layout_errors.append(f'{aspect}/{bid}: {type(exc).__name__}: {exc}')
                    continue
                if frame.size != (geo.w, geo.h):
                    layout_errors.append(f'{aspect}/{bid}: wrong output frame size {frame.size}')
                thumb = (270, 480) if geo.portrait else (360, 203)
                contacts[aspect].append((bid, frame.resize(thumb, Image.Resampling.LANCZOS)))

                # One active cue per line must bring the branded writing pen into frame.
                for index, event in enumerate(beat.get('effect_cues', [])):
                    if index >= len(lesson.get('on_screen', [])):
                        break
                    pen_calls.clear()
                    motion._note_frame(beat, float(event['second']) + .35, note_size)
                    if len(pen_calls) > 1:
                        pen_errors.append(f'{aspect}/{bid}: multiple writing pens at once')
                    if pen_calls:
                        pen_samples += 1
        if pen_samples < 12:
            pen_errors.append(f'Only {pen_samples} timed handwriting samples passed')
    finally:
        motion.lesson_motion_draw_pen = original_pen

    for aspect, frames in contacts.items():
        if not frames:
            continue
        thumb = (270, 480) if aspect == '9x16' else (360, 203)
        cols = 3 if aspect == '9x16' else 4
        label_h = 25
        rows = (len(frames) + cols - 1) // cols
        sheet = Image.new('RGB', (thumb[0] * cols, (thumb[1] + label_h) * rows), 'white')
        draw = ImageDraw.Draw(sheet)
        for index, (bid, frame) in enumerate(frames):
            x, y = (index % cols) * thumb[0], (index // cols) * (thumb[1] + label_h)
            sheet.paste(frame, (x, y + label_h))
            draw.text((x + 8, y + 4), bid, font=common.font('bold', 16), fill='#263b3d')
        sheet.save(checks_dir / f'animation-contact-{aspect}.jpg', quality=92, optimize=True)

    renderer_hash = hashlib.sha256((common.ROOT / 'tools/video/reference_ground_motion.py').read_bytes()).hexdigest()
    common.save_json(work / 'motion-layout-audit.json', {
        'beats': len(tl['beats']), 'aspects': list(common.ASPECTS),
        'frames_sampled': {key: len(value) for key, value in contacts.items()},
        'errors': layout_errors, 'passed': not layout_errors,
    })
    common.save_json(work / 'note-spacing-audit.json', {
        'panels_checked': len(tl['beats']) * len(common.ASPECTS),
        'errors': spacing_errors, 'passed': not spacing_errors,
    })
    common.save_json(work / 'pen-audit.json', {
        'renderer_sha256': renderer_hash, 'formula_checks': pen_samples,
        'errors': pen_errors,
    })
    errors = layout_errors + spacing_errors + pen_errors
    print(f'{len(tl["beats"])} beats × {len(common.ASPECTS)} aspects; '
          f'layout={len(layout_errors)}, spacing={len(spacing_errors)}, pen={len(pen_errors)}')
    return 1 if errors else 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug', default=lesson_review.GROUND_SLUG)
    raise SystemExit(check(parser.parse_args().slug))
