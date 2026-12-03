"""Check both composed frames, spoken reveals, note placement and actual pen paths."""
import hashlib

from PIL import Image, ImageDraw

import common
import compose
import lesson_cover
import loaded_divider_motion as motion
import open_divider_motion as board
import spec


def check():
    slug = motion.art.SLUG
    tl = spec.timeline(slug)
    production = spec.load_spec(slug)
    work = common.EPISODES / slug
    folder = (common.ROOT / production['delivery']['review_path']).parent
    layout, spacing, pen_errors = [], [], []
    pen_samples = 0
    sampled = []
    selected = {'b01': (None,2.4), 'b07': ('meter',1.4), 'b09': ('mark',1.6),
                'b13': ('upper',.9), 'b14': ('result',.9), 'b17': ('ask',1.8),
                'b18':('meter',.42), 'b19': ('exact',1.9)}
    for key,geo in common.ASPECTS.items():
        cover,meta = lesson_cover.render((geo.w,geo.h),production)
        layout.extend(f'{key} cover: {problem}' for problem in lesson_cover.issues(cover,meta))
        cover.save(folder/f'cover-{key}.jpg', quality=92)
        shot = Image.new('RGB',(960 if geo.portrait else 1120, 800 if geo.portrait else 640),motion.art.PAPER)
        for beat in tl['beats']:
            lesson=beat['lesson']
            bid=lesson['id']
            if ''.join(c[2] for c in beat['caption_cues']) != beat['vo']:
                layout.append(f'{bid}: missing caption')
            for evt in beat['effect_cues']:
                if not 0 <= evt['second'] < beat['vo_dur']:
                    layout.append(f'{bid}: cue outside narration')
            boxes=[]
            _,_,_,_,_,(w,h)=motion.layout(geo.portrait)
            rows=motion.note_rows(lesson,w,h)
            rows.append((None,'理想直流稳态',h-43,24,False))
            for _,value,y,px,bold in rows:
                px,font=motion.text_item(value,w,px,bold)
                strokes=board.line_strokes(value,(30,y),min(px,int((w-62)/max(1,len(value)*.78))))
                if strokes:
                    points=[p for line,_,_ in strokes for p in line]
                    xs,ys=zip(*points, strict=False)
                    box=(min(xs)-2,min(ys)-2,max(xs)+2,max(ys)+2)
                    canvas=Image.new('RGB',(w,h),motion.art.PAPER)
                    tip=motion.ink.trace_strokes(canvas,strokes,.66)
                    if not tip or not (0<tip[0]<w and 0<tip[1]<h):
                        pen_errors.append(f'{key}/{bid}/{value}')
                    pen_samples+=1
                else:
                    left,top,r,bottom=font.getbbox(value,anchor='lt')
                    box=(30+left,y+top,30+r,y+bottom)
                left,top,r,bottom=box
                if not (0<=left<r<=w and 0<=top<bottom<=h):
                    layout.append(f'{key}/{bid}/{value}: note clipped')
                for name,old in boxes:
                    if min(old[2],r)>max(old[0],left) and min(old[3],bottom)>max(old[1],top):
                        spacing.append(f'{key}/{bid}: {value} / {name}')
                boxes.append((value,box))
            for _event,state in motion.states(lesson):
                if not (motion.PLATES/motion.plate_name(state)).is_file():
                    layout.append(f'{bid}: missing plate {state}')
            if bid in {'b07','b18'}:
                sec=board.cue_at(beat,'meter')
                if motion.visible_state(beat,sec-.01)[2]=='voltage' or motion.visible_state(beat,sec)[2]!='voltage':
                    layout.append(f'{bid}: meter revealed early/late')
            if bid=='b17' and any(state[2]!='guess' for _,state in motion.states(lesson)):
                layout.append('100 kΩ exercise gave the answer early')
            if bid=='b19':
                sample = board.cue_at(beat,'load') - .01
                hidden = motion.note_panel(beat,sample,(w,h))
                last = motion.note_panel(beat,beat['vo_dur'],(w,h))
                # Lower, load and source values occupy their own, successive writing lines.
                for idx,(name,_,y,_,_) in enumerate(rows[2:5]):
                    crop=(25,y-1,w-20,y+36)
                    blank=Image.new('RGB',(crop[2]-crop[0],crop[3]-crop[1]),motion.art.PAPER).tobytes()
                    if (hidden.crop(crop).tobytes()==blank)!=(idx>0) or last.crop(crop).tobytes()==blank:
                        layout.append(f'{bid}: wrong ledger timing {name}')
            if bid in selected:
                evt,delta=selected[bid]
                sec=board.cue_at(beat,evt)+delta
                caption=next((line for start,end,line in beat['caption_cues'] if start<=sec<end),'')
                canvas=compose.beat_base(geo,compose.Layout(geo),tl,beat,caption)
                motion.draw(canvas,geo,beat,sec)
                sampled.append((key,bid))
                i=list(selected).index(bid)
                size=(160,284) if geo.portrait else (275,155)
                pos=((i%4)*240+36,(i//4)*390+18) if geo.portrait else ((i%4)*280,(i//4)*255+26)
                shot.paste(canvas.resize(size,Image.Resampling.LANCZOS),pos)
                ImageDraw.Draw(shot).text((pos[0],pos[1]+size[1]+5),bid,fill=motion.art.INK)
        shot.save(folder/'checks'/f'director-{key}.jpg',quality=91)
    if pen_samples<4:
        pen_errors.append('No sustained formula handwriting')
    common.save_json(work/'motion-layout-audit.json',{'beats':len(tl['beats']),'frames_sampled':sampled,
                     'errors':layout,'passed':not layout})
    common.save_json(work/'note-spacing-audit.json',{'panels_checked':2*len(tl['beats']),'errors':spacing,'passed':not spacing})
    common.save_json(work/'pen-audit.json',{'renderer_sha256':hashlib.sha256((common.ROOT/'tools/video/loaded_divider_motion.py').read_bytes()).hexdigest(),
                     'formula_checks':pen_samples,'errors':pen_errors})
    errors=layout+spacing+pen_errors
    print({'checked_frames':len(sampled),'handwriting_samples':pen_samples,'errors':errors})
    return bool(errors)


if __name__=='__main__':
    raise SystemExit(check())
