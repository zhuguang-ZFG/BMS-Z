"""Narrate the two approved scenes independently; never merge scene videos."""
import argparse
import asyncio
import hashlib
import json

import edge_tts
import numpy as np

from voice_whiteboard_labs import ROOT, RATE, digest, ffmpeg, pcm, wav, ass_time, wrap_caption

FOLDER = ROOT/'assets/whiteboard/reference-labs-02'
WORK = ROOT/'tmp/whiteboard-voice-02'
REVIEW = FOLDER/'review/voice'
SCENES = ('scene-01-identifiability', 'scene-02-opamp-limits')
VOICE = 'zh-CN-XiaoxiaoNeural'
ASS_HEADER = '''[Script Info]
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


def build_review_page():
    page = (FOLDER/'review/video/index.html').read_text(encoding='utf-8')
    page = page.replace('-whiteboard.mp4','-narrated.mp4')
    page = page.replace('本版为无声画面，尚未配音。','普通话女声配音（AI 合成），每幕可独立播放。')
    notes = (
        ('参数可辨识性', '读图说明：短窗和长窗使用不同时间与电压尺度；两组候选参数先冻结，再对照独立数据。电路卡片中的电阻长度只表示取值不同。'),
        ('运放带宽与压摆率', '读图说明：中、右面板频率相同，幅度分别归一化。虚线为输入、蓝线为输出；下方虚线框的削顶波形是独立排查示意，不是本模型的输出。'),
    )
    for name, (title, note) in zip(SCENES, notes, strict=False):
        marker = f'<a href="../../{name}-whiteboard.srt" download>下载字幕</a>'
        page = page.replace(marker, marker+f'<a href="../../{name}-narrated-captioned.mp4" download>下载固定字幕版</a><a href="../../{name}-narration.m4a" download>下载配音</a>')
        page = page.replace(f'{title}</h2>', f'{title}</h2><p>{note}</p>')
    page = page.replace('.links{display:flex;gap:', '.links{display:flex;flex-wrap:wrap;gap:')
    (REVIEW/'index.html').write_text(page,encoding='utf-8', newline='\n')


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--page-only', action='store_true')
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    if args.page_only:
        build_review_page()
        return
    cues = json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))['cues']
    assert len(cues) == 10
    clips, masters = [], []
    for scene_index, name in enumerate(SCENES):
        narration = np.zeros(RATE*30, dtype=np.int16)
        for local_index, cue in enumerate(cues[scene_index*5:scene_index*5+5]):
            index = scene_index*5+local_index
            assert cue['startMs'] == index*6000 and cue['endMs'] == (index+1)*6000
            key = hashlib.sha256((VOICE+'|+0%|'+cue['text']).encode()).hexdigest()[:16]
            raw = WORK/f'{index+1:02}-{key}.mp3'
            if not raw.exists():
                partial = raw.with_suffix('.partial.mp3')
                await edge_tts.Communicate(cue['text'], VOICE, rate='+0%').save(str(partial))
                partial.replace(raw)
            samples = pcm(raw)
            active = np.flatnonzero(np.abs(samples.astype(np.int32)) > 100)
            assert len(active), f'Silent clip {index+1}'
            trimmed = samples[max(0,int(active[0]) - int(.055*RATE)):
                              min(len(samples),int(active[-1]) + int(.11*RATE))]
            raw_seconds = len(trimmed)/RATE
            tempo = max(1., raw_seconds/5.65)
            if tempo > 1.2:
                raise ValueError(f'Cue {index+1} needs timing review: speed {tempo:.3f}')
            trim_path = WORK/f'{index+1:02}-trim.wav'
            wav(trim_path, trimmed)
            fitted = pcm(trim_path, f'atempo={tempo:.8f},afade=t=in:d=0.008,afade=t=out:st={max(0,raw_seconds/tempo-.015):.6f}:d=0.015')
            assert len(fitted) <= int(5.70*RATE)
            offset = local_index*6*RATE+int(.12*RATE)
            narration[offset:offset+len(fitted)] = fitted
            clips.append({'cue':index+1, 'scene':name, 'text':cue['text'], 'voice':VOICE,
                          'raw_sha256':digest(raw), 'trimmed_seconds':raw_seconds, 'tempo':tempo,
                          'scene_start_seconds':offset/RATE, 'scene_end_seconds':(offset+len(fitted))/RATE})
            print(f'Cue {index+1}/10: {raw_seconds:.2f}s -> {len(fitted)/RATE:.2f}s (tempo {tempo:.3f})', flush=True)
        source, mastered = WORK/f'{name}.wav', WORK/f'{name}-master.wav'
        wav(source, narration)
        ffmpeg('-i', source, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', RATE, '-ac', 1, mastered)
        master = pcm(mastered)
        assert len(master) == RATE*30 and np.max(np.abs(master.astype(np.int32))) < 32767
        masters.append(mastered)
    report = {'voice':VOICE, 'synthetic_voice':True, 'merged':False,
              'source_cues_sha256':digest(FOLDER/'parsed-scenes.json'),
              'source_srt_sha256':digest(FOLDER/'narration.srt'),
              'clips':clips, 'sample_rate':RATE}
    (REVIEW/'preparation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    if args.prepare_only:
        print('PREPARED: 10 Mandarin female narration cues; two independent 30-second masters.',flush=True)
        return
    outputs, videos = {}, {}
    for scene_index, (name, mastered) in enumerate(zip(SCENES, masters, strict=False)):
        silent = FOLDER/f'{name}-whiteboard.mp4'
        videos[silent.name] = digest(silent)
        output = FOLDER/f'{name}-narrated.mp4'
        ffmpeg('-i', silent, '-i', mastered, '-i', FOLDER/f'{name}-whiteboard.srt',
               '-map','0:v:0','-map','1:a:0','-map','2:0', '-c:v','copy','-c:a','aac',
               '-b:a','160k','-c:s','mov_text','-metadata:s:a:0','language=zho',
               '-metadata:s:s:0','language=zho','-metadata:s:s:0','title=中文字幕',
               '-t','30','-movflags','+faststart',output)
        audio = FOLDER/f'{name}-narration.m4a'
        ffmpeg('-i',mastered,'-c:a','aac','-b:a','160k','-movflags','+faststart',audio)
        ass = ASS_HEADER + '\n'.join(
            f'Dialogue: 0,{ass_time(c["startMs"]-scene_index*30000)},{ass_time(c["endMs"]-scene_index*30000)},Default,,0,0,0,,{wrap_caption(c["text"])}'
            for c in cues[scene_index*5:scene_index*5+5])+'\n'
        ass_path = REVIEW/f'{name}.ass'
        ass_path.write_text(ass,encoding='utf-8-sig', newline='\n')
        burned = FOLDER/f'{name}-narrated-captioned.mp4'
        ffmpeg('-i',output,'-map','0:v:0','-map','0:a:0',
               '-vf',f'ass={ass_path.relative_to(ROOT).as_posix()}',
               '-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p',
               '-c:a','copy','-movflags','+faststart',burned)
        for path in (output,audio,burned):
            outputs[path.name] = {'bytes':path.stat().st_size,'sha256':digest(path)}
    report.update(source_videos=videos, outputs=outputs)
    (REVIEW/'render.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    build_review_page()
    print('PASS: two narrated scenes, embedded subtitles, captioned editions and review page.',flush=True)


if __name__ == '__main__':
    asyncio.run(main())
