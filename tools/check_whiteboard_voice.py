"""Verify narrated media, audio timing, original video packets and local ASR."""
import difflib
import hashlib
import json
import re
import subprocess
from pathlib import Path

import av
import numpy as np

from voice_whiteboard_labs import FOLDER, REVIEW, ROOT, SCENES, WORK, pcm


def packets(path):
    with av.open(str(path)) as container:
        return [hashlib.sha256(bytes(p)).hexdigest() for p in container.demux(video=0) if p.size]


def clean(text):
    return re.sub(r'[^\w]', '', text)


def main():
    render = json.loads((REVIEW/'render.json').read_text(encoding='utf-8'))
    rows = []
    for name, details in render['outputs'].items():
        path = FOLDER/name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == details['sha256']
        seconds = 30 if name.startswith('scene-') else 90
        probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
        assert abs(float(probe['format']['duration'])-seconds) < .05
        streams = probe['streams']
        audio = next(s for s in streams if s['codec_type']=='audio')
        assert audio['codec_name']=='aac' and audio['sample_rate']=='48000'
        row = {'file': name, 'duration_seconds': seconds, 'audio_codec': 'aac'}
        if name.endswith('.mp4'):
            video = next(s for s in streams if s['codec_type']=='video')
            assert (video['width'], video['height'], video['r_frame_rate']) == (1920,1080,'60/1')
            assert int(video['nb_frames']) == seconds*60
            if 'captioned' not in name:
                silent = FOLDER/name.replace('-narrated.mp4','-whiteboard.mp4')
                assert packets(path) == packets(silent), name
                assert next(s for s in streams if s['codec_type']=='subtitle')['codec_name']=='mov_text'
                row.update(original_video_packets_identical=True, embedded_subtitles=True)
            subprocess.run(['ffmpeg','-v','error','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True,capture_output=True)
        samples = pcm(path)
        row['peak_dbfs'] = float(20*np.log10(np.max(np.abs(samples.astype(np.int32)))/32768))
        assert row['peak_dbfs'] < -.1
        rows.append(row)
    audio = pcm(FOLDER/'reference-labs-narrated.mp4')
    for index, cue in enumerate(render['clips']):
        assert index*6 <= cue['start_seconds'] < cue['end_seconds'] <= (index+1)*6
        frame = audio[index*6*48000:(index+1)*6*48000]
        assert np.sqrt(np.mean(frame.astype(float)**2)) > 100
    # Independent speech recognition of the mastered audio; report differences
    # for review rather than treating homophone spellings as audio defects.
    from faster_whisper import WhisperModel
    model = WhisperModel('small', device='cpu', compute_type='int8', local_files_only=True, cpu_threads=6)
    asr = []
    for index, cue in enumerate(render['clips']):
        segment = audio[index*6*48000:(index+1)*6*48000]
        from voice_whiteboard_labs import wav
        clip = WORK/f'asr-{index+1:02}.wav'
        wav(clip, segment)
        from scipy.signal import resample_poly
        speech = resample_poly(segment.astype(np.float32)/32768, 1, 3)
        results, _ = model.transcribe(speech, language='zh', beam_size=5, condition_on_previous_text=False)
        recognized = ''.join(item.text for item in results)
        score = difflib.SequenceMatcher(None, clean(cue['text']), clean(recognized)).ratio()
        asr.append({'cue': index+1, 'expected': cue['text'], 'recognized': recognized, 'character_similarity': score})
        print(f'ASR {index+1}: {score:.3f} {recognized}', flush=True)
    report = {'voice': render['voice'], 'synthetic_voice': True, 'files': rows,
              'all_cues_within_original_windows': True, 'asr_model': 'faster-whisper-small',
              'asr': asr, 'asr_is_not_human_listening': True}
    (REVIEW/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: media decoding, timing, original visual streams, audio and subtitle presence; ASR recorded')


if __name__ == '__main__':
    main()
