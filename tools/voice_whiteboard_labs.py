"""Add Mandarin narration and captions to the approved whiteboard videos.

Requires edge-tts, numpy and FFmpeg; speech generation uses Microsoft's online
Edge TTS service. Only the approved narration text is sent. Cached clips are
keyed by text/voice/rate. Original silent renders are never overwritten.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'assets/whiteboard/reference-labs'
WORK = ROOT / 'tmp/whiteboard-voice'
REVIEW = FOLDER / 'review/voice'
SCENES = ('scene-01-probe', 'scene-02-sop', 'scene-03-precharge')
RATE = 48000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ffmpeg(*args, capture=False):
    return subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
                          check=True, capture_output=capture)


def pcm(path, filters=None):
    args = ['-i', path]
    if filters:
        args += ['-af', filters]
    result = ffmpeg(*args, '-ac', '1', '-ar', RATE, '-f', 's16le', '-', capture=True)
    return np.frombuffer(result.stdout, dtype='<i2').copy()


def wav(path, samples):
    with wave.open(str(path), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(samples.astype('<i2').tobytes())


def ass_time(ms):
    return f'{ms//3600000}:{ms//60000%60:02}:{ms//1000%60:02}.{ms//10%100:02}'


def wrap_caption(text, limit=25):
    if len(text) <= limit:
        return text
    middle = len(text) / 2
    breaks = [i+1 for i, c in enumerate(text[:-1]) if c in '，；。：']
    boundary = min(breaks or [round(middle)], key=lambda i: abs(i-middle))
    return text[:boundary] + r'\N' + text[boundary:]


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--voice', default='zh-CN-XiaoxiaoNeural')
    parser.add_argument('--skip-burn', action='store_true')
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    cues = json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))['cues']
    assert len(cues) == 15
    narration = np.zeros(RATE*90, dtype=np.int16)
    clips = []
    for index, cue in enumerate(cues):
        assert cue['startMs'] == index*6000 and cue['endMs'] == (index+1)*6000
        key = hashlib.sha256((args.voice+'|+0%|'+cue['text']).encode()).hexdigest()[:16]
        raw = WORK / f'{index+1:02}-{key}.mp3'
        if not raw.exists():
            partial = raw.with_suffix('.partial.mp3')
            await edge_tts.Communicate(cue['text'], args.voice, rate='+0%').save(str(partial))
            partial.replace(raw)
        samples = pcm(raw)
        # Remove only external near-silence, preserving every internal pause.
        active = np.flatnonzero(np.abs(samples.astype(np.int32)) > 100)
        assert len(active), f'Silent TTS clip {index+1}'
        start = max(0, int(active[0])-int(.055*RATE))
        end = min(len(samples), int(active[-1])+int(.11*RATE))
        trimmed = samples[start:end]
        raw_seconds = len(trimmed)/RATE
        tempo = max(1., raw_seconds/5.65)
        if tempo > 1.5:
            raise ValueError(f'Cue {index+1} requires excessive acceleration: {tempo:.3f}')
        trimmed_path = WORK / f'{index+1:02}-trim.wav'
        wav(trimmed_path, trimmed)
        fitted = pcm(trimmed_path, f'atempo={tempo:.8f},afade=t=in:d=0.008,afade=t=out:st={max(0,raw_seconds/tempo-.015):.6f}:d=0.015')
        assert len(fitted) <= int(5.70*RATE)
        offset = index*6*RATE+int(.12*RATE)
        narration[offset:offset+len(fitted)] = fitted
        clips.append({'cue': index+1, 'text': cue['text'], 'voice': args.voice,
                      'raw_sha256': digest(raw), 'trimmed_seconds': raw_seconds,
                      'tempo': tempo, 'start_seconds': offset/RATE,
                      'end_seconds': (offset+len(fitted))/RATE})
        print(f'Cue {index+1}/15: {raw_seconds:.2f}s -> {len(fitted)/RATE:.2f}s (tempo {tempo:.3f})', flush=True)
    source = WORK / 'narration.wav'
    wav(source, narration)
    mastered = WORK / 'narration-master.wav'
    ffmpeg('-i', source, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', RATE, '-ac', 1, mastered)
    master = pcm(mastered)
    assert len(master) == RATE*90
    assert np.max(np.abs(master.astype(np.int32))) < 32767
    outputs = []
    for index, name in enumerate(SCENES):
        segment = WORK / f'{name}.wav'
        wav(segment, master[index*30*RATE:(index+1)*30*RATE])
        output = FOLDER / f'{name}-narrated.mp4'
        ffmpeg('-i', FOLDER/f'{name}-whiteboard.mp4', '-i', segment,
               '-i', FOLDER/f'{name}-whiteboard.srt', '-map', '0:v:0', '-map', '1:a:0', '-map', '2:0',
               '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-c:s', 'mov_text',
               '-metadata:s:a:0', 'language=zho', '-metadata:s:s:0', 'language=zho',
               '-metadata:s:s:0', 'title=中文字幕', '-t', '30', '-movflags', '+faststart', output)
        outputs.append(output)
    output = FOLDER/'reference-labs-narrated.mp4'
    ffmpeg('-i', FOLDER/'reference-labs-whiteboard.mp4', '-i', mastered,
           '-i', FOLDER/'reference-labs-whiteboard.srt', '-map', '0:v:0', '-map', '1:a:0', '-map', '2:0',
           '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-c:s', 'mov_text',
           '-metadata:s:a:0', 'language=zho', '-metadata:s:s:0', 'language=zho',
           '-metadata:s:s:0', 'title=中文字幕', '-t', '90', '-movflags', '+faststart', output)
    outputs.append(output)
    audio = FOLDER/'reference-labs-narration.m4a'
    ffmpeg('-i', mastered, '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', audio)
    outputs.append(audio)
    ass = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Microsoft YaHei,42,&H00FFFFFF,&H00FFFFFF,&H00202830,&H80202830,0,0,0,0,100,100,0,0,3,9,0,2,90,90,38,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    ass += '\n'.join(f'Dialogue: 0,{ass_time(c["startMs"])},{ass_time(c["endMs"])},Default,,0,0,0,,{wrap_caption(c["text"])}' for c in cues)+'\n'
    (REVIEW/'captions.ass').write_text(ass, encoding='utf-8-sig', newline='\n')
    burned = FOLDER/'reference-labs-narrated-captioned.mp4'
    if not args.skip_burn:
        ffmpeg('-i', output, '-map', '0:v:0', '-map', '0:a:0',
               '-vf', 'ass=assets/whiteboard/reference-labs/review/voice/captions.ass',
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p',
               '-c:a', 'copy', '-movflags', '+faststart', burned)
        outputs.append(burned)
    report = {'voice': args.voice, 'synthetic_voice': True, 'language': 'zh-CN',
              'source_cues_sha256': digest(FOLDER/'parsed-scenes.json'),
              'source_srt_sha256': digest(FOLDER/'reference-labs-whiteboard.srt'),
              'duration_seconds': 90, 'sample_rate': RATE, 'clips': clips,
              'source_videos': {p.name: digest(p) for p in [FOLDER/f'{n}-whiteboard.mp4' for n in SCENES]+[FOLDER/'reference-labs-whiteboard.mp4']},
              'outputs': {p.name: {'bytes': p.stat().st_size, 'sha256': digest(p)} for p in outputs}}
    (REVIEW/'render.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    print('PASS: narration, embedded subtitles and captioned video exported', flush=True)


if __name__ == '__main__':
    asyncio.run(main())
