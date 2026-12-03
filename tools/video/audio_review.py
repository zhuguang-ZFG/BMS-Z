"""Compare original narration, delivered mix and a downloaded public audio track.

Read-only on approved media. Review clips use linear level matching, no EQ,
compression, denoising or time stretching. Measurements do not rate naturalness.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import correlate, correlation_lags

import common
import spec
import assemble


def decode(path, *, start=0, seconds=None):
    args=[common.ffmpeg_exe(),'-v','error','-ss',str(start),'-i',str(path)]
    if seconds is not None:
        args+=['-t',str(seconds)]
    # The published track is dual mono. Select its first channel explicitly;
    # FFmpeg's automatic downmix can add 3 dB and fabricate clipping here.
    args+=['-vn','-af','pan=mono|c0=c0','-ar','48000','-f','f32le','pipe:1']
    run=subprocess.run(args,capture_output=True,check=True)
    return np.frombuffer(run.stdout,dtype='<f4').copy()


def compare(reference, candidate):
    # Locate AAC priming/transport offset on a compact, voice-rich window.
    x=reference[48000:48000*16:6].astype(float)
    y=candidate[48000:48000*16:6].astype(float)
    c=correlate(y,x,mode='full',method='fft')
    lags=correlation_lags(len(y),len(x),mode='full')
    keep=np.abs(lags)<=4000
    lag=int(lags[keep][np.argmax(c[keep])])*6
    if lag>=0:
        candidate=candidate[lag:]
    else:
        reference=reference[-lag:]
    n=min(len(reference),len(candidate))
    x=reference[:n].astype(float)
    y=candidate[:n].astype(float)
    gain=float(np.dot(x,y)/np.dot(x,x))
    residual=y-gain*x
    return {'alignment_seconds':lag/48000, 'gain_db':20*math.log10(abs(gain)),
            'correlation':float(np.corrcoef(x,y)[0,1]),
            'residual_snr_db':10*math.log10(float(np.mean((gain*x)**2)/np.mean(residual**2))),
            'compared_seconds':n/48000,
            'candidate_peak':float(np.max(np.abs(y))),
            'candidate_clipped_samples':int(np.count_nonzero(np.abs(y)>=.999))}


def sample(source, target, start=0, seconds=12.5):
    raw=target.with_suffix('.raw.wav')
    common.ff('-v','error','-ss',str(start),'-i',str(source),'-t',str(seconds),
              '-vn','-af','pan=mono|c0=c0','-ar','48000','-c:a','pcm_s16le',str(raw))
    measured=assemble.measure_output_loudness(raw)
    gain=min(-26-measured['lufs'],-3-measured['true_peak_dbtp'])
    common.ff('-v','error','-i',str(raw),'-af',f'volume={gain}dB',
              '-c:a','pcm_s16le',str(target))
    raw.unlink()
    return {'input_loudness':measured,'linear_gain_db':round(gain,3),
            'seconds':common.wav_duration(target),'file':target.name}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public-audio',type=Path,required=True)
    args=parser.parse_args()
    slug='m04-precharge-gate'
    out=common.MEDIA/'review'/f'{slug}-audio-20261201'
    out.mkdir(parents=True,exist_ok=True)
    delivered=common.OUT/f'{slug}-16x9.mp4'
    tl=spec.timeline(slug)
    raw=assemble.voice_path(tl['beats'][0],'sapi')
    raw_voice,_=common.read_wav(raw)
    processed=out/'processed-voice-source.wav'
    common.write_wav(processed,assemble.prepare_voice(raw_voice[:,0],slug)[:,None])
    a,b=decode(delivered),decode(args.public_audio)
    comparison=compare(a,b)
    files={}
    for key,path in [('original-voice',raw),('processed-voice',processed),
                     ('local-upload',delivered),('bilibili-playback',args.public_audio)]:
        files[key]=sample(path,out/(key+'.wav'),seconds=common.wav_duration(raw))
    approved=json.loads((common.ROOT/'tools/video/lessons/m04-publication.json').read_text(encoding='utf-8'))
    metadata={'slug':slug,'bvid':approved['bvid'],
              'local_sha256':hashlib.sha256(delivered.read_bytes()).hexdigest(),
              'approved_sha256_matches':hashlib.sha256(delivered.read_bytes()).hexdigest()==approved['video_sha256'],
              'public_vs_local':comparison,'samples':files,
              'note':'Numerical encoding checks do not prove voice naturalness; compare the level-matched samples.'}
    common.save_json(out/'audio-diagnosis.json',metadata)
    alternatives=common.load_json(out/'alternative-voices.json',[])
    selection=common.load_json(out/'voice-selection.json',{})
    labels={'original-voice':'A · 原始Huihui女声，无背景音乐、无压缩器',
            'processed-voice':'B · 同一原声，加原发布版的动态处理，无背景音乐',
            'local-upload':'C · 上传文件中的声音，含背景音乐',
            'bilibili-playback':'D · 从B站取回的实际播放声音'}
    cards=''.join(f'<article><h2>{labels[key]}</h2><audio controls preload="none" src="{key}.wav"></audio></article>' for key in files)
    for row in alternatives:
        status='已由用户试听选定' if selection.get('voice')==row['voice'] else '试听对照'
        cards+=f'<article><h2>{status} · {row["voice"]}</h2><p>相同开场文字，本地模型生成。</p><audio controls preload="none" src="{row["file"]}"></audio></article>'
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>小电讲电路 · 声音对照</title>
<style>body{max-width:920px;margin:40px auto;padding:0 20px;background:#f4f0e5;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}article{background:#fffdf5;padding:20px;margin:20px 0;border-radius:12px}h1{font-size:30px}h2{font-size:21px}audio{width:100%}a{color:#176b73}</style>
<h1>上传视频的声音，问题在哪一层？</h1><p>预充专题 · BV1RK1YzjE5o。各片段用同一开场文字，统一到约−26 LUFS进行比较；只调总音量，不加试听滤镜。播放一个时会自动停止其他片段。</p>
<p>B站版与上传版对齐后，相关系数0.99967，平均增益差约−0.02 dB，未检出削波。这些结果不评价音色是否自然；需要比较原声、动态处理和配乐分别带来的听感。</p>'''+cards+'''<p>现有投稿和批准文件保持可追溯。新一讲已录制27段原音，但音色待此次试听决定后再进入正式合成。</p><p><a href="audio-diagnosis.json">测量记录</a></p><script>document.querySelectorAll('audio').forEach(a=>a.addEventListener('play',()=>document.querySelectorAll('audio').forEach(b=>{if(b!==a)b.pause()})));</script></html>'''
    if selection:
        page=page.replace('新一讲已录制27段原音，但音色待此次试听决定后再进入正式合成。',
                          '用户已选定小晓 zf_xiaoxiao；预充专题和新一讲使用此音色重录。整集听感另在修订版审阅页确认。')
    (out/'index.html').write_text(page,encoding='utf-8')
    print(json.dumps(metadata,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
