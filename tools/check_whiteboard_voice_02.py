"""Validate batch-two narrated scenes, captions and locally cached speech recognition."""
import difflib
import json
import subprocess

import av
import numpy as np
from PIL import Image

from check_whiteboard_voice import packets, clean
from voice_whiteboard_labs_02 import FOLDER, REVIEW, SCENES, WORK, RATE, digest, pcm


def main():
    render = json.loads((REVIEW/'render.json').read_text(encoding='utf-8'))
    cues = json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))['cues']
    assert render['source_cues_sha256'] == digest(FOLDER/'parsed-scenes.json')
    assert render['source_srt_sha256'] == digest(FOLDER/'narration.srt')
    assert len(render['outputs']) == 6
    rows, audio_by_scene = [], {}
    for name, details in render['outputs'].items():
        path = FOLDER/name
        assert digest(path) == details['sha256']
        probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
        assert abs(float(probe['format']['duration'])-30) < .05
        streams = probe['streams']
        audio = next(s for s in streams if s['codec_type']=='audio')
        assert audio['codec_name']=='aac' and audio['sample_rate']=='48000'
        row = {'file':name,'duration_seconds':30,'audio_codec':'aac'}
        if name.endswith('.mp4'):
            video = next(s for s in streams if s['codec_type']=='video')
            assert (video['width'],video['height'],video['r_frame_rate'],int(video['nb_frames'])) == (1920,1080,'60/1',1800)
            if 'captioned' not in name:
                scene = name.removesuffix('-narrated.mp4')
                silent = FOLDER/f'{scene}-whiteboard.mp4'
                assert render['source_videos'][silent.name] == digest(silent)
                assert packets(path) == packets(silent)
                assert next(s for s in streams if s['codec_type']=='subtitle')['codec_name']=='mov_text'
                embedded = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:s:0','-f','srt','-']).decode('utf-8')
                scene_index = SCENES.index(scene)
                for cue in cues[scene_index*5:scene_index*5+5]:
                    assert cue['text'] in embedded
                audio_by_scene[scene] = pcm(path)
                row.update(original_video_packets_identical=True, embedded_subtitle_text_matches=True)
            subprocess.run(['ffmpeg','-v','error','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True,capture_output=True)
        samples = pcm(path)
        row['peak_dbfs'] = float(20*np.log10(np.max(np.abs(samples.astype(np.int32)))/32768))
        assert row['peak_dbfs'] < -.1
        rows.append(row)
    for index, cue in enumerate(render['clips']):
        start = (index%5)*6
        assert start <= cue['scene_start_seconds'] < cue['scene_end_seconds'] <= start+6
        audio = audio_by_scene[cue['scene']][start*RATE:(start+6)*RATE]
        assert np.sqrt(np.mean(audio.astype(float)**2)) > 100

    # Export one frame for every burned-in caption and verify the reserved band.
    caption_checks = []
    for name in SCENES:
        frames = []
        for suffix in ('narrated','narrated-captioned'):
            selected = {}
            with av.open(str(FOLDER/f'{name}-{suffix}.mp4')) as container:
                for index, frame in enumerate(container.decode(video=0)):
                    if index in (240,600,960,1320,1680):
                        selected[index] = frame.to_ndarray(format='rgb24')
            frames.append(selected)
        for index, burned in frames[1].items():
            plain = frames[0][index]
            difference = np.max(np.abs(burned.astype(np.int16)-plain.astype(np.int16)),axis=2)
            assert float(difference[:920].mean()) < 2
            assert np.count_nonzero(difference[920:]>40) > 1000
            file = REVIEW/f'{name}-caption-{index//360+1}.png'
            Image.fromarray(burned).save(file)
            caption_checks.append({'scene':name,'frame':index,'caption_in_reserved_band':True,'image':file.name})

    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    model = WhisperModel('small',device='cpu',compute_type='int8',local_files_only=True,cpu_threads=6)
    asr = []
    for index, cue in enumerate(render['clips']):
        start = (index%5)*6*RATE
        audio = audio_by_scene[cue['scene']][start:start+6*RATE]
        speech = resample_poly(audio.astype(np.float32)/32768,1,3)
        segments, _ = model.transcribe(speech,language='zh',beam_size=5,condition_on_previous_text=False)
        recognized = ''.join(s.text for s in segments)
        similarity = difflib.SequenceMatcher(None,clean(cue['text']),clean(recognized)).ratio()
        asr.append({'cue':index+1,'expected':cue['text'],'recognized':recognized,'character_similarity':similarity})
        print(f'ASR {index+1}: {similarity:.3f} {recognized}',flush=True)
    report = {'voice':render['voice'],'synthetic_voice':True,'merged':False,'files':rows,
              'all_cues_within_original_windows':True,'caption_checks':caption_checks,
              'asr_model':'faster-whisper-small','asr':asr,'asr_is_not_human_listening':True}
    (REVIEW/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: 6 audio/video deliverables, 10 captions, original video packets, cue windows; ASR recorded.',flush=True)


if __name__ == '__main__':
    main()
