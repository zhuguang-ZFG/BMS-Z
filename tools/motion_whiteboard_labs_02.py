"""Add the approved camera moves, emphasis and slide transition to the review cut."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import av
import cv2
import numpy as np
from PIL import Image, ImageDraw
import whiteboard_experiment_overlay as overlay

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT/'assets/whiteboard/reference-labs-02/review/polish'
SCENES = ('scene-01-identifiability','scene-02-opamp-limits')
PAPER = (245,235,215)
INK = (47,58,61)
VIEW = (80,204,1320,798)
EVIDENCE = ROOT/'bms-book/assets/evidence/identifiability-report.json'
# time, magnification, horizontal/vertical anchor in the source viewport
CAMERA = (
    ((0,1.5,0,0),(.7,1.6,0,0),(4.9,1.6,0,0),(6.4,1.55,.5,.25),
     (10.9,1.55,.5,.25),(12.7,1.5,.5,1),(15.9,1.5,1,0),
     (18.3,1.6,1,0),(21.7,1.6,1,0),(23.4,1,.5,.5),
     (24.5,1.5,1,1),(27.6,1.5,1,1),(29,1,.5,.5),(30,1,.5,.5)),
    ((0,1.5,0,0),(.85,1.6,0,0),(5.1,1.6,0,0),(6.4,1.55,.5,0),
     (10.6,1.55,.5,0),(11.8,1.6,1,0),(16.4,1.6,1,0),
     (17.8,1.55,0,1),(22.2,1.55,0,1),(23.7,1.3,.8,1),
     (27.6,1.3,.8,1),(29,1,.5,.5),(30,1,.5,.5)),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def composition_dependencies():
    return {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):digest(p)
            for p in (Path(overlay.__file__),overlay.ENGINE,overlay.FONT,EVIDENCE,
                      overlay.OPAMP_CONFIG,overlay.OPAMP_REPORT)}


def context(scene):
    name=SCENES[scene]
    rows=[r for r in json.loads((REVIEW/'drawing-timing.json').read_text(encoding='utf-8')) if r['scene']==name]
    trace=json.loads((REVIEW/f'{name}-pen-trace.json').read_text(encoding='utf-8'))
    windows=[]
    for i,row in enumerate(rows):
        start,end=row['draw_start_ms']/1000,row['draw_end_ms']/1000
        next_start=rows[i+1]['draw_start_ms']/1000 if i<4 else 29.35
        last=max(r['frame']/60 for r in trace if r['visible'] and start<=r['frame']/60<=end)
        write_start=max(last+2/60,start+(end-start)*.7)
        write_end=min(write_start+1.25,next_start-.15)
        if write_end-write_start<.7:
            raise ValueError(f'No safe handwriting interval: {name}, cue {i}')
        windows.append((write_start,write_end))
    candidates=json.loads(EVIDENCE.read_text(encoding='utf-8'))['candidates']
    return rows,windows,candidates,[overlay.Handwriting(word) for word in overlay.WORDS[scene]]


def compose(rgb,scene,t,ctx):
    rows,windows,candidates,writers=ctx
    canvas=camera_frame(rgb,scene,t,annotated=True)
    cue=max((i for i,r in enumerate(rows) if t>=r['draw_start_ms']/1000),default=0)
    age=t-rows[cue]['draw_start_ms']/1000
    a,b=windows[cue]
    overlay.paint(canvas,scene,cue,t,age,(t-a)/(b-a),writers[cue],candidates)
    # Slide whole compositions; the separately mixed audio/captions keep their timestamps.
    shift=0
    if scene==0 and t>=29.5:
        u=np.clip((t-29.5)/(29/60),0,1)
        shift=-round(1920*u*u*(3-2*u))
    elif scene==1 and t<.5:
        u=t/.5
        shift=round(1920*(1-u*u*(3-2*u)))
    if shift:
        moved=np.full_like(canvas,PAPER)
        if -1920<shift<0:
            moved[:,:1920+shift]=canvas[:,-shift:]
        elif 0<shift<1920:
            moved[:,shift:]=canvas[:,:1920-shift]
        canvas=moved
    if not np.all(canvas[920:]==PAPER):
        raise ValueError('Composition entered the subtitle lane')
    return canvas


def camera(scene,t):
    points = CAMERA[scene]
    for left,right in zip(points,points[1:], strict=False):
        if t<=right[0]:
            u = np.clip((t-left[0])/(right[0]-left[0]),0,1)
            ease = u*u*(3-2*u)
            return tuple(a+(b-a)*ease for a,b in zip(left[1:],right[1:], strict=False))
    return points[-1][1:]


def camera_frame(rgb,scene,t,annotated=False):
    zoom,ax,ay = camera(scene,t)
    if annotated:
        left,top=(1920-1920/zoom)*ax,(920-920/zoom)*ay
        rgb=overlay.annotate_circuits(rgb,scene,t,(left,top,left+1920/zoom,top+920/zoom))
    transform = np.float32([[zoom,0,-(1920-1920/zoom)*ax*zoom],
                           [0,zoom,-(920-920/zoom)*ay*zoom]])
    crop = cv2.warpAffine(rgb[:920],transform,(1920,920),flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT,borderValue=PAPER)
    # Reconcile the H.264-decoded paper with the surrounding title/caption matte.
    background = np.max(np.abs(crop.astype(np.int16)-np.int16(PAPER)),axis=2)<10
    crop[background] = PAPER
    canvas = np.full((1080,1920,3),PAPER,dtype=np.uint8)
    x0,y0,x1,y1 = VIEW
    canvas[y0:y1,x0:x1] = cv2.resize(crop,(x1-x0,y1-y0),interpolation=cv2.INTER_AREA)
    return canvas


def render(scene):
    name = SCENES[scene]
    source = REVIEW/f'{name}-whiteboard.mp4'
    ctx=context(scene)
    target = REVIEW/f'{name}-motion.mp4'
    partial = target.with_suffix('.partial.mp4')
    trace=[]
    with av.open(str(source)) as inp, av.open(str(partial),'w') as out:
        stream = out.add_stream('libx264',rate=60)
        stream.width,stream.height,stream.pix_fmt = 1920,1080,'yuv420p'
        stream.options = {'crf':'18','preset':'fast','threads':'4'}
        for index,frame in enumerate(inp.decode(video=0)):
            t = index/60
            rgb = frame.to_ndarray(format='rgb24')
            canvas = compose(rgb,scene,t,ctx)
            output = av.VideoFrame.from_ndarray(canvas,format='rgb24')
            output.pts=index
            for packet in stream.encode(output):
                out.mux(packet)
            if index%300==0:
                trace.append(dict(frame=index,camera=camera(scene,t)))
                print(f'{name}: {index}/1800',flush=True)
        if index!=1799:
            raise ValueError(f'Unexpected source duration: {index+1}')
        for packet in stream.encode():
            out.mux(packet)
    partial.replace(target)
    metadata=dict(scene=name,source_sha256=digest(source),output_sha256=digest(target),
                  timing_sha256=digest(REVIEW/'drawing-timing.json'),script_sha256=digest(Path(__file__)),
                  frames=1800,camera_keys=CAMERA[scene],camera_samples=trace,
                  labels=overlay.HEADINGS[scene],caption_safe_y=920,
                  drawing_viewport=VIEW,composition_dependencies=composition_dependencies(),
                  pen_trace_sha256=digest(REVIEW/f'{name}-pen-trace.json'),
                  handwriting_windows=ctx[1],handwriting_words=overlay.WORDS[scene],
                  circuit_annotations=overlay.circuit_annotations(scene),
                  transition='0.5 second paper slide at scene boundary; no duration overlap')
    (REVIEW/f'{name}-motion.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'PASS: {target.name}',flush=True)


def preview(scene):
    ctx=context(scene)
    times=[2.5,8.2,14,19.5,26,29]+[round((a+b)/2,3) for a,b in ctx[1]]
    output=REVIEW/'rich-preview'
    output.mkdir(exist_ok=True)
    sheet=Image.new('RGB',(1920,math.ceil(len(times)/3)*380),PAPER)
    for i,t in enumerate(times):
        with av.open(str(REVIEW/f'{SCENES[scene]}-whiteboard.mp4')) as video:
            video.seek(int(t*1e6))
            frame=next(f for f in video.decode(video=0) if f.time>=t)
            rgb=compose(frame.to_ndarray(format='rgb24'),scene,t,ctx)
        Image.fromarray(rgb).save(output/f'scene-{scene+1}-{t:.3f}.png')
        x,y=i%3*640,i//3*380
        sheet.paste(Image.fromarray(rgb).resize((640,360),Image.Resampling.LANCZOS),(x,y+20))
        ImageDraw.Draw(sheet).text((x+8,y+2),f'{t:.3f}s',fill=INK)
    sheet.save(output/f'scene-{scene+1}-contact.png')
    print('PREVIEW:',output,ctx[1])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',type=int,choices=(1,2))
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    (preview if args.preview else render)(args.scene-1)
