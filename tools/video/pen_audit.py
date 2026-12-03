"""Measure pen visibility and camera containment using the actual scene renderer."""
from __future__ import annotations

import argparse
import hashlib
from PIL import Image

import common
import compose
import precharge_director as director
import spec

SLUG='m04-precharge-gate-enhanced-pen'


def build(slug=SLUG, hz=10):
    tl=spec.timeline(slug)
    work=common.EPISODES/slug
    results=[]
    failures=[]
    original=director.pen
    calls=[]
    def recorded_pen(img,x,y):
        calls.append((x,y))
        original(img,x,y)
    director.pen=recorded_pen
    try:
        for beat in tl['beats']:
            if not beat.get('pen_drawing'):
                continue
            visible=0
            for i in range(round(beat['dur']*hz)):
                t=i/hz
                source_t=compose.clip_frame_index(beat,round(t*common.FPS))/common.FPS
                calls.clear()
                board=Image.new('RGB',(1000,600),director.PAPER)
                subject=director.subject_of(beat)
                if subject in {'risk','permit'}:
                    director.circuit(board,beat,t,source_t,risk=subject=='risk')
                else:
                    director.curve(board,subject,beat,t,source_t)
                if len(calls)>1:
                    failures.append(f'{beat["id"]}@{t}: multiple pens')
                if calls:
                    visible+=1
                x0,y0,w,h=director.camera_box(subject,source_t,1000,600)
                for x,y in calls:
                    left=x>730
                    asset=director.pen_asset(.9,left)
                    box=asset.getbbox()
                    px,py=round(x-(228 if left else 2)*.9),round(y-57*.9)
                    if not (x0<=px+box[0] and px+box[2]<=x0+w and
                            y0<=py+box[1] and py+box[3]<=y0+h):
                        failures.append(f'{beat["id"]}@{t}: pen cropped by camera')
            results.append({'beat':beat['id'],'start':beat['start'],
                'pen_visible_seconds':round(visible/hz,1),'mode':beat['pen_drawing']['mode']})
        construction=next(r for r in results if r['mode']=='construct')
        if construction['pen_visible_seconds']<10:
            failures.append('circuit construction pen visible for less than ten seconds')
    finally:
        director.pen=original
    report={'slug':slug,'sampling_hz':hz,'beat_results':results,
        'visible_seconds':round(sum(r['pen_visible_seconds'] for r in results),1),
        'brand':'小电讲电路','failures':failures,
        'renderer_sha256':hashlib.sha256((common.ROOT/'tools/video/precharge_director.py').read_bytes()).hexdigest()}
    common.save_json(work/'pen-audit.json',report)
    print(report)
    if failures:
        raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode',default=SLUG)
    parser.add_argument('--hz',type=int,choices=(10,30),default=10)
    args=parser.parse_args()
    build(args.episode,args.hz)
