"""Render one approved scene with the pinned srt-whiteboard-animation engine.

Run with that skill's .venv Python. Scene art and editor annotations are read-only.
This stage renders individual scenes only; it does not merge them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'assets/whiteboard/reference-labs'
SCENES = ('scene-01-probe', 'scene-02-sop', 'scene-03-precharge')
PIN = '696a7243c0e6ffb6827676e539c2ca5ebae2bf6b'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    global FOLDER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', choices=SCENES+('scene-01-identifiability','scene-02-opamp-limits'))
    parser.add_argument('--skill-dir', type=Path, default=ROOT/'tmp/srt-whiteboard-animation')
    parser.add_argument('--polish-dir', type=Path)
    args = parser.parse_args()
    if args.scene in ('scene-01-identifiability','scene-02-opamp-limits'):
        FOLDER = ROOT / 'assets/whiteboard/reference-labs-02'
    if args.polish_dir is not None and FOLDER.name != 'reference-labs-02':
        parser.error('--polish-dir requires a reference-labs-02 scene')
    skill = args.skill_dir.resolve()
    revision = subprocess.run(['git', '-C', str(skill), 'rev-parse', 'HEAD'],
                              check=True, capture_output=True, text=True).stdout.strip()
    if revision != PIN:
        raise ValueError(f'Expected reviewed skill {PIN}, found {revision}')
    sys.path.insert(0, str(skill/'scripts'))
    import numpy as np
    import render_stream_whiteboard as engine
    import stream_render as sr

    source_path = FOLDER/f'{args.scene}.png'
    annotation_path = FOLDER/f'{args.scene}.annotation.json'
    annotation = json.loads(annotation_path.read_text(encoding='utf-8'))
    if FOLDER.name == 'reference-labs-02':
        approved = json.loads((FOLDER/'review/final/editor-save-validation.json').read_text(encoding='utf-8'))
        saved = next(row for row in approved['scenes'] if row['scene']==args.scene)
        stage4 = json.loads((FOLDER/'review/regions/validation.json').read_text(encoding='utf-8'))
        approved_scene = next(row for row in stage4['technical_checks'] if row['scene']==args.scene)
        approved_scene['sha256'][annotation_path.name] = saved['annotation_sha256']
    else:
        approved = json.loads((FOLDER/'review/final/validation.json').read_text(encoding='utf-8'))
        approved_scene = next(row for row in approved['technical_checks'] if row['scene']==args.scene)
    for path in (source_path, annotation_path):
        if sha256(path) != approved_scene['sha256'][path.name]:
            raise ValueError(f'Approved source changed: {path.name}')
    if args.polish_dir is not None:
        timing_path = args.polish_dir/'drawing-timing.json'
        if not timing_path.exists():
            timing_path = args.polish_dir/'timing.json'
        timing = json.loads(timing_path.read_text(encoding='utf-8'))
        rows = [row for row in timing if row['scene'] == args.scene]
        if args.scene == 'scene-01-identifiability' and len(rows) == 5:
            # Cue 3 draws a lock, then the transition arrow, then the long pulse.
            start = rows[2]['draw_start_ms']
            end = rows[2]['draw_end_ms']
            rows[2:3] = [
                {**rows[2], 'draw_start_ms': a, 'draw_end_ms': b}
                for a,b in ((start,start+1450), (start+1600,start+2450), (start+2600,end))
            ]
            for i in (3,4):
                rows[i]['text'] = '先冻结候选参数，再预测预留的长脉冲。'
        if len(rows) != len(annotation['elements']):
            raise ValueError(f'Unexpected number of drawing windows for {args.scene}')
        previous_end = 0
        for element, row in zip(annotation['elements'], rows, strict=False):
            start, end = row['draw_start_ms'], row['draw_end_ms']
            if (element['subtitle'] != row['text'] or previous_end > start
                    or not 0 <= start < end <= 29500 or start % 50 or end % 50):
                raise ValueError(f'Invalid drawing window: {row}')
            element['reveal'].update(startMs=start, durationMs=end-start)
            previous_end = end
    source = sr._imread_any(source_path)
    if source.shape != (1080, 1920, 3):
        raise ValueError('Expected the approved 1920x1080 source')
    paper = np.median(np.concatenate([source[5:25,5:25].reshape(-1,3),
        source[5:25,-25:-5].reshape(-1,3),source[-25:-5,5:25].reshape(-1,3),
        source[-25:-5,-25:-5].reshape(-1,3)]), axis=0).astype(np.uint8)
    paper_hex = '#'+''.join(f'{int(c):02X}' for c in paper[::-1])
    cfg = sr.Config(fps=60, cap_long_edge=1920, grid_edge=10,
                    ink_path_mode='skeleton', color_fill='contour-wipe',
                    canvas_hex=paper_hex, match_bg=False,
                    target_hand_height=180 if args.polish_dir else 100)
    review = args.polish_dir or FOLDER/'review/video'
    review.mkdir(parents=True, exist_ok=True)
    raw_dir = ROOT/'tmp/reference-implementation-20261130'/('polish-render' if args.polish_dir else 'render')
    raw_dir.mkdir(parents=True, exist_ok=True)
    branded_pen = args.polish_dir/'branded-pen.png' if args.polish_dir else None
    if branded_pen is not None:
        brand = json.loads(branded_pen.with_suffix('.json').read_text(encoding='utf-8'))
        if brand['output_sha256'] != sha256(branded_pen) or brand['brand'] != '小电讲电路':
            raise ValueError('Brand asset differs from the approved channel ID')
        cfg = replace(cfg, tip_anchor_x=brand['tip_anchor_x'], tip_anchor_y=brand['tip_anchor_y'])

    class CheckedRenderer(engine.RegionStreamRenderer):
        """Observe the engine without changing its pen paths or reveal algorithm."""
        def __init__(self):
            # The polish comparison carries the approved channel ID on the marker.
            super().__init__(source, annotation, cfg, branded_pen, False)
            self.region_checks = []
            self.tip_trace = []
            self.completed = np.zeros((1080,1920), dtype=bool)
            self.current_element = None
            self.phase_frame = 0

        def _allowed_mask(self, element, later_elements):
            if self.current_element is not None:
                self.check_canvas('region_end', self.current_element)
            allowed = super()._allowed_mask(element, later_elements)
            self.current_element = element
            self.permitted = self.completed | allowed
            self.current_allowed = allowed
            self.completed |= allowed
            print(f"区域 {element['sequence']}/{len(annotation['elements'])}：{element['label']}", flush=True)
            return allowed

        def check_canvas(self, point, element):
            pixels = self.drawn.astype(np.uint8)
            future = ~self.permitted
            leaks = int(np.count_nonzero(np.any(pixels[future] != paper, axis=1)))
            if leaks:
                raise ValueError(f'Future-region ink leaked: {element["label"]}: {leaks}')
            entry = {'sequence':element['sequence'], 'point':point, 'future_ink_pixels':leaks}
            if point=='region_end':
                mismatch = int(np.count_nonzero(np.any(pixels[self.completed] != self.color_img[self.completed], axis=1)))
                if mismatch:
                    raise ValueError(f'Finished regions incomplete: {mismatch}')
                entry['finished_region_mismatch']=mismatch
            self.region_checks.append(entry)

        def _lay_ink(self, writer, frames, samples, pen_lifts, allowed):
            self.phase = 'ink'
            self.phase_frame = 0
            self.phase_frames = frames
            self.phase_start = round(self.current_element['reveal']['startMs']*cfg.fps/1000)
            self.last_tip = None
            self.lift_remaining = 0
            return super()._lay_ink(writer, frames, samples, pen_lifts, allowed)

        def _wash_contour(self, writer, frames, allowed):
            self.phase = 'color'
            self.phase_frame = 0
            self.phase_frames = frames
            reveal = self.current_element['reveal']
            self.phase_start = round(reveal['startMs']*cfg.fps/1000) + round(reveal['durationMs']*2/3*cfg.fps/1000)
            return super()._wash_contour(writer, frames, allowed)

        def _snapshot_with_tip(self, px, py):
            frame_index = self.phase_start+self.phase_frame
            point = int(px), int(py)
            trace = {'frame':frame_index,'x':point[0],'y':point[1],
                     'sequence':self.current_element['sequence'],'phase':self.phase}
            visible = True
            if args.polish_dir is not None:
                if self.phase == 'ink':
                    if self.last_tip and sum((a-b)**2 for a,b in zip(point,self.last_tip, strict=False)) > 72**2:
                        self.lift_remaining = 3
                    visible = self.lift_remaining == 0
                    self.lift_remaining = max(0, self.lift_remaining-1)
                    self.last_tip = point
                else:
                    visible = False
                trace['visible'] = visible
            self.tip_trace.append(trace)
            if self.phase_frame in (0, self.phase_frames//2, self.phase_frames-1):
                self.check_canvas(f'{self.phase}_{self.phase_frame}', self.current_element)
            self.phase_frame += 1
            if args.polish_dir is not None:
                snap = self.drawn.astype(np.uint8)
                if visible:
                    # The overlay may enter the bottom of the drawing, never the caption lane.
                    self.tip.stamp(snap[:920], px, py)
                return snap
            return super()._snapshot_with_tip(px,py)

    started = time.monotonic()
    renderer = CheckedRenderer()
    if (renderer.out_w, renderer.out_h) != (1920,1080):
        raise ValueError('Renderer did not preserve full HD dimensions')
    marker_label = '频道品牌笔' if args.polish_dir else '无文字程序笔尖'
    print(f'{args.scene}：1920×1080，60 帧/秒，纸色 {paper_hex}，骨架笔迹，{marker_label}', flush=True)
    raw = renderer.render_to(raw_dir/f'{args.scene}-raw.mp4', annotation['sceneDurationMs'])
    renderer.check_canvas('region_end',renderer.current_element)
    output = (args.polish_dir or FOLDER)/f'{args.scene}-whiteboard.mp4'
    final = sr.transcode_h264(raw, output)
    if final != output:
        raise RuntimeError('H.264 delivery failed; raw intermediate is not the deliverable')
    trace_path = review/f'{args.scene}-pen-trace.json'
    trace_path.write_text(json.dumps(renderer.tip_trace,separators=(',',':'))+'\n',encoding='utf-8', newline='\n')
    metadata = {'scene':args.scene,'skill_commit':PIN,'config':asdict(cfg),
        'paper_hex':paper_hex,'pen':'upstream procedural marker; no text or hand image',
        'source_sha256':sha256(source_path),'annotation_sha256':sha256(annotation_path),
        'video_sha256':sha256(final),'bytes':final.stat().st_size,
        'elapsed_seconds':round(time.monotonic()-started,2),
        'checks':renderer.region_checks,'pen_trace':trace_path.name,
        'engine_files':{p.name:sha256(p) for p in [skill/'scripts/render_stream_whiteboard.py',skill/'scripts/stream_render.py']}}
    if args.polish_dir is not None:
        metadata.update(timing_sha256=sha256(timing_path),
                        branded_pen_sha256=sha256(branded_pen),
                        branded_pen_metadata_sha256=sha256(branded_pen.with_suffix('.json')),
                        caption_safe_y=920,
                        pen='channel-branded marker during nearby ink strokes only; hidden during coloring and lifts')
    (review/f'{args.scene}-render.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    print(f'OUTPUT={final}', flush=True)


if __name__=='__main__':
    main()
