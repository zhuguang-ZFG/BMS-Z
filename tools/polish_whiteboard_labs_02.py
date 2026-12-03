"""Build an offline timing and pen-motion comparison without replacing the release."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import edge_tts

from voice_whiteboard_labs import RATE, ROOT, ass_time, digest, ffmpeg, pcm, wav, wrap_caption
from voice_whiteboard_labs_02 import ASS_HEADER, FOLDER, SCENES

REVIEW = FOLDER/'review/polish'
SCRATCH = ROOT/'tmp/whiteboard-polish-02'
STEM = 'reference-labs-02-polished'
DRAW_TIMING = REVIEW/'drawing-timing.json'
NARRATION_SCRIPT = REVIEW/'narration-script.json'
CAPTION_HEADER = ASS_HEADER.replace('Microsoft YaHei,42,','Microsoft YaHei,62,').replace(
    ',3,9,0,2,90,90,38,1', ',3,6,0,2,90,90,28,1')
DRAW = (
    ((150, 4900), (5750, 10750), (11600, 16050), (17250, 21650), (23550, 28650)),
    ((150, 5200), (5650, 10600), (11000, 16300), (17050, 22150), (23000, 28500)),
)
VOICE_START = ((120, 5750, 11620, 17280, 23550), (120, 5630, 11000, 17070, 22980))


def write_json(name, data):
    (REVIEW/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def timecode(ms):
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'


def subtitles(rows):
    return '\n'.join(
        f'{i}\n{timecode(r["caption_start_ms"])} --> {timecode(r["caption_end_ms"])}\n{r["text"]}\n'
        for i, r in enumerate(rows, 1)
    )


async def prepare():
    baseline = json.loads((FOLDER/'review/voice/preparation.json').read_text(encoding='utf-8'))
    if baseline['source_cues_sha256'] != digest(FOLDER/'parsed-scenes.json'):
        raise ValueError('Approved voice clips and cues no longer match')
    script = json.loads(NARRATION_SCRIPT.read_text(encoding='utf-8'))
    drawings = json.loads(DRAW_TIMING.read_text(encoding='utf-8'))
    if len(script['cues']) != 10 or len(drawings) != 10:
        raise ValueError('Expected ten narration cues and drawing windows')
    if script['voice'] != 'zh-CN-XiaoxiaoNeural' or script['rate'] != '+0%':
        raise ValueError('Keep the selected female voice at original speed')
    cache = SCRATCH/'narration-cache'
    cache.mkdir(parents=True,exist_ok=True)
    rows = []
    track = np.zeros(RATE*60, dtype=np.int16)
    for scene_index, name in enumerate(SCENES):
        starts = VOICE_START[scene_index]
        for i, (start, (draw_start, draw_end)) in enumerate(zip(starts, DRAW[scene_index], strict=False)):
            n = scene_index*5+i
            approved = baseline['clips'][n]
            drawing = drawings[n]
            if (drawing['text'] != approved['text'] or drawing['scene'] != name
                    or (drawing['draw_start_ms'],drawing['draw_end_ms']) != (draw_start,draw_end)):
                raise ValueError(f'Drawing cue changed: {n+1}')
            text, voice = script['cues'][n], script['voice']
            key = hashlib.sha256((voice+'|+0%|'+text).encode()).hexdigest()[:16]
            raw = cache/f'{n+1:02}-{key}.mp3'
            if not raw.exists():
                partial = raw.with_suffix('.partial.mp3')
                await edge_tts.Communicate(text,voice,rate='+0%').save(str(partial))
                partial.replace(raw)
            samples = pcm(raw)
            active = np.flatnonzero(np.abs(samples.astype(np.int32)) > 100)
            if not active.size:
                raise ValueError(f'Silent source: {raw.name}')
            clip = samples[max(0, active[0]-2640):min(len(samples), active[-1]+5280)]
            end = start + (len(clip)+47)//48
            next_start = starts[i+1] if i < 4 else 30000
            if not end+300 <= next_start or abs(start-draw_start) > 30:
                raise ValueError(f'Crowded or misaligned cue {n+1}: {end-start}ms; available {next_start-start-300}ms')
            print(f'Cue {n+1}: {(end-start)/1000:.2f}s, pause {(next_start-end)/1000:.2f}s',flush=True)
            offset = scene_index*30000
            at = (offset+start)*48
            track[at:at+len(clip)] = clip
            tail = 300 if i < 4 else 550
            # ASS requires centiseconds. Use the same endpoints in all subtitle formats.
            caption_start = start-40
            caption_end = min(end+tail, next_start-130)//10*10
            rows.append(dict(cue=n+1, scene=name, text=text, drawing_text=drawing['text'],
                             draw_start_ms=draw_start, draw_end_ms=draw_end,
                             voice_start_ms=offset+start, voice_end_ms=offset+end,
                             pause_after_ms=next_start-end, tempo=1.0,
                             caption_start_ms=offset+caption_start,
                             caption_end_ms=offset+caption_end, raw_sha256=digest(raw)))
    write_json('timing.json', rows)
    wav(SCRATCH/'raw.wav', track)
    ffmpeg('-i', SCRATCH/'raw.wav', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=7',
           '-ar', RATE, '-ac', 1, SCRATCH/'voice.wav')
    write_json('narration-validation.json',dict(script_sha256=digest(NARRATION_SCRIPT),
        drawing_timing_sha256=digest(DRAW_TIMING),timing_sha256=digest(REVIEW/'timing.json'),
        master_sha256=digest(SCRATCH/'voice.wav'),voice=script['voice'],rate=script['rate'],
        synthetic_voice=True,clips=[dict(cue=r['cue'],raw_sha256=r['raw_sha256'],
            duration_ms=r['voice_end_ms']-r['voice_start_ms'],pause_after_ms=r['pause_after_ms']) for r in rows]))


def probe(path):
    cmd = ['ffprobe','-v','error','-count_frames','-show_entries',
           'format=duration:stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames',
           '-of','json',str(path)]
    return json.loads(subprocess.check_output(cmd))


def finish():
    rows = json.loads((REVIEW/'timing.json').read_text(encoding='utf-8'))
    narration = json.loads((REVIEW/'narration-validation.json').read_text(encoding='utf-8'))
    for key,path in (('script_sha256',NARRATION_SCRIPT),('drawing_timing_sha256',DRAW_TIMING),
                     ('timing_sha256',REVIEW/'timing.json'),('master_sha256',SCRATCH/'voice.wav')):
        if narration[key] != digest(path):
            raise ValueError(f'Narration preparation is stale: {path.name}')
    scene_report = []
    inputs = []
    for name in SCENES:
        path = REVIEW/f'{name}-whiteboard.mp4'
        metadata = json.loads((REVIEW/f'{name}-render.json').read_text(encoding='utf-8'))
        if (metadata.get('branded_pen_sha256') != digest(REVIEW/'branded-pen.png')
                or metadata.get('branded_pen_metadata_sha256') != digest(REVIEW/'branded-pen.json')
                or metadata.get('caption_safe_y') != 920):
            raise ValueError(f'Brand asset or caption-safe region changed: {name}; render again')
        video, = probe(path)['streams']
        trace = json.loads((REVIEW/f'{name}-pen-trace.json').read_text(encoding='utf-8'))
        color_frames = [f for f in trace if f['phase'] == 'color']
        lift_frames = [f for f in trace if f['phase'] == 'ink' and not f['visible']]
        if (video['nb_read_frames'] != '1800' or metadata['video_sha256'] != digest(path)
                or metadata['timing_sha256'] != digest(DRAW_TIMING)
                or not color_frames or any(f['visible'] for f in color_frames) or not lift_frames
                or any(c['future_ink_pixels'] or c.get('finished_region_mismatch')
                       for c in metadata['checks'])):
            raise ValueError(f'Failed scene verification: {name}')
        scene_report.append(dict(scene=name, frames=1800, mask_checks=len(metadata['checks']),
                                 color_frames_without_pen=len(color_frames), lift_frames=len(lift_frames),
                                 final_hold_ms=30000-max(r['draw_end_ms'] for r in rows if r['scene']==name)))
        motion_path = REVIEW/f'{name}-motion.mp4'
        if motion_path.exists():
            from motion_whiteboard_labs_02 import composition_dependencies
            motion = json.loads((REVIEW/f'{name}-motion.json').read_text(encoding='utf-8'))
            if (motion['source_sha256']!=digest(path) or motion['output_sha256']!=digest(motion_path)
                    or motion.get('composition_dependencies')!=composition_dependencies()
                    or motion.get('pen_trace_sha256')!=digest(REVIEW/f'{name}-pen-trace.json')
                    or motion['timing_sha256']!=digest(DRAW_TIMING)
                    or motion['script_sha256']!=digest(ROOT/'tools/motion_whiteboard_labs_02.py')):
                raise ValueError(f'Motion layer is stale: {name}')
            inputs.append(motion_path.name)
        else:
            inputs.append(path.name)
    concat = REVIEW/'scene-list.txt'
    if sum('-motion.mp4' in name for name in inputs) not in (0,2):
        raise ValueError('Both scenes must use the same motion edition')
    concat.write_text(''.join(f"file '{name}'\n" for name in inputs), encoding='utf-8')
    srt, vtt = REVIEW/f'{STEM}.srt', REVIEW/f'{STEM}.vtt'
    srt.write_text(subtitles(rows), encoding='utf-8')
    vtt.write_text('WEBVTT\n\n'+'\n'.join(
        f'{timecode(r["caption_start_ms"]).replace(",", ".")} --> '
        f'{timecode(r["caption_end_ms"]).replace(",", ".")}\n{r["text"]}\n' for r in rows
    ), encoding='utf-8')
    soft, fixed = REVIEW/f'{STEM}.mp4', REVIEW/f'{STEM}-captioned.mp4'
    ffmpeg('-f','concat','-safe','1','-i',concat, '-i',SCRATCH/'voice.wav','-i',srt,
           '-map','0:v:0','-map','1:a:0','-map','2:s:0','-c:v','copy','-c:a','aac',
           '-b:a','160k','-c:s','mov_text','-metadata:s:a:0','language=zho',
           '-metadata:s:s:0','language=zho','-movflags','+faststart',soft)
    ass = REVIEW/f'{STEM}.ass'
    ass.write_text(CAPTION_HEADER+'\n'.join(
        f'Dialogue: 0,{ass_time(r["caption_start_ms"])},{ass_time(r["caption_end_ms"])},'
        f'Default,,0,0,0,,{wrap_caption(r["text"])}' for r in rows
    )+'\n', encoding='utf-8-sig')
    ffmpeg('-i',soft,'-map','0:v:0','-map','0:a:0','-vf',f'ass={ass.relative_to(ROOT).as_posix()}',
           '-c:v','libx264','-threads','4','-preset','fast','-crf','20','-pix_fmt','yuv420p',
           '-c:a','copy','-movflags','+faststart',fixed)
    decoded_srt = ffmpeg('-i',soft,'-map','0:s:0','-f','srt','-',capture=True).stdout.decode('utf-8')
    if decoded_srt.replace('\r\n','\n').strip() != subtitles(rows).strip():
        raise ValueError('Embedded subtitle text or endpoints changed')
    peak_dbfs = {}
    for path in (soft,fixed):
        info = probe(path)
        video = info['streams'][0]
        if (abs(float(info['format']['duration'])-60) > .001
                or (video['width'],video['height'],video['avg_frame_rate'],video['nb_read_frames'])
                != (1920,1080,'60/1','3600')):
            raise ValueError(f'Unexpected finished video format: {path.name}')
        audio = pcm(path).astype(np.int32)
        if len(audio) < RATE*60:
            raise ValueError(f'Audio unexpectedly short: {path.name}')
        peak = float(np.max(np.abs(audio)))
        if not 1000 < peak < 32767:
            raise ValueError(f'Silent or clipped audio: {path.name}')
        peak_dbfs[path.name] = round(float(20*np.log10(peak/32768)),2)
        if path == soft:
            for row in rows:
                start, end = row['voice_start_ms']*48, row['voice_end_ms']*48
                pause = audio[end+int(.07*RATE):end+row['pause_after_ms']*48-int(.07*RATE)]
                if not np.max(np.abs(audio[start:end])) > 1000 or np.max(np.abs(pause)) > 40:
                    raise ValueError(f'Unexpected voice or noise around cue {row["cue"]}')
    write_json('validation.json', dict(scenes=scene_report, duration_seconds=60,
                                     embedded_subtitles_verified=len(rows), peaks_dbfs=peak_dbfs,
                                     branded_pen_sha256=digest(REVIEW/'branded-pen.png'),
                                     caption_font_size=62, caption_safe_y=920,
                                     scene_inputs=inputs,
                                     narration_validation_sha256=digest(REVIEW/'narration-validation.json'),
                                     sha256={p.name:digest(p) for p in (soft,fixed,srt,vtt)}))
    print('PASS: two 1800-frame scenes; two 3600-frame editions; ten captions and voice pauses.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('prepare','finish'))
    args = parser.parse_args()
    if Path.cwd() != ROOT:
        parser.error('run from the repository root')
    for folder in (REVIEW,SCRATCH):
        folder.mkdir(parents=True, exist_ok=True)
    if args.stage == 'prepare':
        asyncio.run(prepare())
    else:
        finish()


if __name__ == '__main__':
    main()
