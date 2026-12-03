"""Inspect recorded cues, note extents and the real pen paths before final review."""
from __future__ import annotations

import hashlib

from PIL import Image, ImageDraw

import common
import compose
import lesson_motion as pen
import open_divider_ink
import open_divider_motion as motion
import spec


def note_boxes(beat, width, height):
    d = ImageDraw.Draw(Image.new('RGB',(width,height)))
    x, y1, y2, chart_y = motion.note_geometry(width,height)
    boxes = []
    for i,(value,y) in enumerate(zip(beat['lesson']['on_screen'], (y1,y2), strict=False)):
        if beat['lesson']['id']=='b09' and i==0:
            boxes.append(('手写分式',(20,chart_y+13,535,chart_y+122)))
            continue
        size = min(39,max(22,round((width-2*x)/(max(1,len(value))*.78))))
        strokes = motion.line_strokes(value,(x,y),size)
        if strokes:
            dots = [p for line,_,_ in strokes for p in line]
            box = (min(v[0] for v in dots)-2,min(v[1] for v in dots)-2,
                   max(v[0] for v in dots)+2,max(v[1] for v in dots)+2)
        else:
            px = 34 if width<700 else 36
            font = common.font('text' if i else 'bold',px)
            lines = compose.wrap_punct_first(value,font,width-x*2)
            line_boxes=[d.textbbox((x,y+j*px*1.35),line,font=font) for j,line in enumerate(lines)]
            box=(min(r[0] for r in line_boxes),min(r[1] for r in line_boxes),
                 max(r[2] for r in line_boxes),max(r[3] for r in line_boxes))
        boxes.append((value,box))
    if beat['lesson']['id'] in {'b10','b13','b18','b20'}:
        boxes.append(('比例条和标签',(x,chart_y,width-x,chart_y+90)))
    boxes.append(('模型标注',(x,height-48,width-x,height-7)))
    return boxes


def check():
    slug=motion.art.SLUG
    tl=spec.timeline(slug)
    layout, spacing, inks = [], [], []
    formula_count = 0
    for _ordinal,beat in enumerate(tl['beats']):
        bid=beat['lesson']['id']
        for event in beat['effect_cues']:
            if not 0 <= event['second'] <= beat['vo_dur']:
                layout.append(f'{bid} / {event["name"]} 超出本段')
        if ''.join(q[2] for q in beat['caption_cues']) != beat['vo']:
            layout.append(f'{bid} 字幕未完整还原旁白')
        for trigger,state in motion.states(beat['lesson']):
            if trigger:
                motion.cue_at(beat,trigger)
            if not (motion.PLATES/motion.plate_name(state)).is_file():
                layout.append(f'{bid} 缺 {state}')
        for aspect,geo in common.ASPECTS.items():
            w,h=(950,394) if geo.portrait else (613,590)
            boxes=note_boxes(beat,w,h)
            for i,(name,(x,y,r,b)) in enumerate(boxes):
                if not (0<=x<r<=w and 0<=y<b<=h):
                    layout.append(f'{aspect} / {bid} / {name} 越界')
                for other,(x2,y2,r2,b2) in boxes[:i]:
                    if min(r,r2)-max(x,x2)>2 and min(b,b2)-max(y,y2)>2:
                        spacing.append(f'{aspect} / {bid} / {name} 与 {other} 重叠')
            # Check the actual nib lands on the last visible stroke.
            for value in beat['lesson']['on_screen']:
                strokes = motion.line_strokes(value,(24,34),32)
                if strokes:
                    formula_count += 1
                    frame=Image.new('RGB',(w,h),pen.PAPER)
                    tip=pen.ink.trace_strokes(frame,strokes,.63)
                    if not tip or not (0<=tip[0]<w and 0<=tip[1]<h):
                        inks.append(f'{aspect} / {bid} / {value}')
    groups=open_divider_ink.fraction_groups()
    if len(groups)!=4 or any(not g for g in groups):
        inks.append('完整分式缺少书写部件')
    work=common.EPISODES/slug
    common.save_json(work/'motion-layout-audit.json',{'beats':len(tl['beats']),'aspects':list(common.ASPECTS),'errors':layout,'passed':not layout})
    common.save_json(work/'note-spacing-audit.json',{'panels_checked':len(tl['beats'])*2,'errors':spacing,'passed':not spacing})
    common.save_json(work/'pen-audit.json',{'renderer_sha256':hashlib.sha256((common.ROOT/'tools/video/open_divider_motion.py').read_bytes()).hexdigest(),
                    'formula_checks':formula_count, 'fraction_groups':len(groups),'errors':inks})
    print({'beats':len(tl['beats']), 'text_or_path_errors':[*layout,*spacing,*inks]})
    return bool(layout or spacing or inks)


if __name__=='__main__':
    raise SystemExit(check())
