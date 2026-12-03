"""Render the approved male opening with existing pen visuals and a fresh sound mix."""
from __future__ import annotations

import copy
import hashlib
import shutil
import subprocess

import numpy as np

import assemble
import common
from pen_review_sample import frame
import sound_design
import spec
from qwen_clone import BASE,reference

OUT=common.MEDIA/'review'/'m04-male-opening-20261201'
TIMED_REFERENCE='4d50d29024112713f46eeafbe0f8e0f8eaa6fcf9e6a50c3e2810dbe5d24b8109'


def build():
    profile,original=reference()
    if profile['reference_sha256']!=TIMED_REFERENCE:
        raise ValueError('Opening cue times belong to a different recording; realign first')
    OUT.mkdir(parents=True,exist_ok=True)
    asr_source=original.parent/'opening-asr.json'
    shutil.copy2(asr_source,OUT/'opening-asr.json')
    tl=copy.deepcopy(spec.timeline(BASE))
    beat=tl['beats'][0]
    duration=common.wav_duration(original)
    beat.update(voice=profile['id'],vo_dur=duration,dur=duration+.3,end=duration+.3,
        caption_cues=[[0.,3.06,'你看，预充命令已经发出，'],
            [3.06,7.02,'母线却停在四十伏附近。等到超时了，'],
            [7.02,11.04,'还能再等几秒，把主闸合上吗？先别急，'],
            [11.04,duration,'我们顺着这条曲线看看。']],
        clip_cues=[[0.,0.],[duration,9.966667]],
        timing_source='Whisper small word timestamps from approved male audio; editorial caption grouping')
    beat['effect_cues'][0]['second']=4.02
    tl.update(slug='m04-male-opening',duration=beat['dur'],beats=[beat])
    frames=round(tl['duration']*common.FPS)
    tl['duration']=frames/common.FPS
    beat['end']=beat['dur']=tl['duration']
    common.save_json(OUT/'timeline.json',tl)
    (OUT/'episode.srt').write_text(spec.srt(tl),encoding='utf-8')
    common.ff('-v','error','-i',str(original),'-ar','48000','-ac','1',
        '-c:a','pcm_s16le',str(OUT/'male-raw-48k.wav'))
    measured=assemble.measure_output_loudness(OUT/'male-raw-48k.wav')
    gain_db=min(-20-measured['lufs'],-4-measured['true_peak_dbtp'])
    raw,sr=common.read_wav(OUT/'male-raw-48k.wav')
    voice=np.zeros(round(tl['duration']*sr))
    voice[:len(raw)]=raw[:,0]*10**(gain_db/20)
    music,effects,sound=sound_design.build(tl,voice)
    mixed=voice+music+effects
    mix_gain=min(1.,10**(-3/20)/max(float(np.abs(mixed).max()),1e-9))
    mixed*=mix_gain
    common.write_wav(OUT/'voice-only.wav',voice*mix_gain)
    common.write_wav(OUT/'mix.wav',mixed)
    report={'scope':'13-second opening only; full male episode not generated',
        'voice_approval':profile['approval'],'reference_sha256':profile['reference_sha256'],
        'voice_gain_db':gain_db,'mix_gain':mix_gain,'sound_design':sound,
        'asr_sha256':hashlib.sha256(asr_source.read_bytes()).hexdigest(),
        'clipped_samples':int(np.count_nonzero(np.abs(mixed)>=.999)),
        'timing_source':beat['timing_source'],'recognition_limit':
            'ASR uses homophones for 预充/伏; source captions retain approved spelling; not a human listening check',
        'files':{}}
    for aspect in common.ASPECTS:
        geo=common.ASPECTS[aspect]
        output=OUT/f'opening-{aspect}.mp4'
        log_path=OUT/f'encoder-{aspect}.log'
        with log_path.open('wb') as log:
            process=subprocess.Popen([common.ffmpeg_exe(),'-y','-v','error','-f','rawvideo',
                '-pix_fmt','rgb24','-s',f'{geo.w}x{geo.h}','-r',str(common.FPS),'-i','-',
                '-i',str(OUT/'mix.wav'),'-map','0:v:0','-map','1:a:0','-c:v','libx264',
                '-preset','fast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
                '-movflags','+faststart',str(output)],stdin=subprocess.PIPE,stderr=log)
            try:
                for i in range(frames):
                    image=frame(tl,beat,aspect,i/common.FPS)
                    if i in (30,135,240,342):
                        image.save(OUT/f'frame-{aspect}-{i}.png')
                    process.stdin.write(image.tobytes())
                process.stdin.close()
                if process.wait()!=0:
                    raise RuntimeError(f'Encoder failed; see {log_path}')
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
        common.ff('-v','error','-i',str(output),'-f','null','-')
        loud=assemble.measure_output_loudness(output)
        if loud['true_peak_dbtp']>=-1:
            raise ValueError('Encoded peak too high')
        report['files'][aspect]={'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
            'frames':frames,'seconds':frames/common.FPS,'output_loudness':loud}
        print(aspect,frames,'frames',loud,flush=True)
    common.save_json(OUT/'review-record.json',report)
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>小电讲电路 · 男声开场样片</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f0e5;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}
main{max-width:1050px;margin:auto;padding:28px 20px 60px}h1{font-size:28px;line-height:1.5}h2{font-size:22px}
article{background:#fffdf5;border:1px solid #d6d0bf;border-radius:12px;padding:20px;margin:24px 0}
video,audio{width:100%;display:block}video{background:#0d1117}.portrait{max-width:340px;margin:auto}a{color:#176b73}.hint{font-size:16px;color:#65736b}
</style><main><p class="hint">小电讲电路 · 已确认男声 A</p><h1>男声配上笔绘，听听整体感觉</h1>
<p>这段约 13 秒，使用你确认的温暖沉稳男声，加入曲线笔绘、数字标注和轻配乐。字幕与“40 V”的出现时间已按男声重新编排。</p>
<article><h2>横版开场</h2><video controls preload="metadata" src="opening-16x9.mp4"></video>
<p><a href="opening-16x9.mp4">打开横版视频</a></p></article>
<article><h2>竖版开场</h2><video class="portrait" controls preload="metadata" src="opening-9x16.mp4"></video>
<p><a href="opening-9x16.mp4">打开竖版视频</a></p></article>
<article><h2>单独听男声</h2><audio controls preload="metadata" src="voice-only.wav"></audio>
<p>可与视频比较，重点听配乐是否抢话、句尾是否清楚。</p></article>
<p class="hint">本页是开场样片。整集男声录制仍待完成：在线合成配额已耗尽，本地模型尚在准备。当前没有提交 B 站换源。</p>
<p><a href="episode.srt">字幕</a> · <a href="review-record.json">检查记录</a></p></main>
<script>const all=[...document.querySelectorAll('video,audio')];all.forEach(a=>a.addEventListener('play',()=>all.forEach(b=>{if(a!==b)b.pause()})));</script></html>'''
    (OUT/'index.html').write_text(html,encoding='utf-8')
    print(OUT/'index.html',flush=True)


if __name__=='__main__':
    build()
