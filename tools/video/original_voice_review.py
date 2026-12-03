"""Level-matched audition of designed voices and approved Xiaoxiao."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
from pathlib import Path
import shutil

import numpy as np

import assemble
import common
import spec
from voice_design_audition import SOURCE,audition_config


def inspect(path):
    samples,sr=common.read_wav(path)
    if not np.isfinite(samples).all():
        raise ValueError('Invalid audio samples')
    clipping=int(np.count_nonzero(np.abs(samples)>=.999))
    peak=float(np.max(np.abs(samples)))
    if peak<1e-4:
        raise ValueError('Silent audio')
    return {'seconds':len(samples)/sr,'sample_rate':sr,'channels':samples.shape[1],
        'peak':peak,'clipped_samples':clipping,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


def matched(path,key,folder,target_lufs=-23):
    before=inspect(path)
    measured=assemble.measure_output_loudness(path)
    gain=min(target_lufs-measured['lufs'],-3-measured['true_peak_dbtp'])
    target=folder/f'{key}-matched.wav'
    common.ff('-v','error','-i',str(path),'-af',f'volume={gain:.5f}dB',
        '-ar','48000','-ac','1','-c:a','pcm_s16le',str(target))
    after=inspect(target)
    if after['clipped_samples']:
        raise ValueError('Clipped level-matched audition')
    return {'file':target.name,'raw':before,'linear_gain_db':gain,
        'input_loudness':measured,'output':after,'output_loudness':assemble.measure_output_loudness(target)}


def build(source_path=SOURCE,allow_partial=False):
    source,folder=audition_config(source_path)
    tl=spec.timeline('m04-precharge-gate-enhanced-pen')
    beat=tl['beats'][0]
    if beat['vo']!=source['text']:
        raise ValueError('Audition text differs from reference')
    folder.mkdir(parents=True,exist_ok=True)
    old=assemble.voice_path(beat,'kokoro')
    shutil.copy2(old,folder/'xiaoxiao-original.wav')
    candidates=[]
    unavailable=[]
    for row in source['variants']:
        request=common.load_json(folder/f'{row["id"]}-request.json',{})
        path=folder/f'{row["id"]}.wav'
        if request.get('status')!='complete' or not path.exists():
            if allow_partial and request.get('status')=='failed':
                unavailable.append({'id':row['id'],'label':row['label'],
                    'status':'generation_failed','error':request.get('error')})
                continue
            raise ValueError('Missing audition: '+row['id'])
        if request['audio_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('Generated audio hash changed')
        candidates.append((row['id'],row['label'],path))
    if not candidates:
        raise ValueError('No generated voices available for review')
    candidates.append(('xiaoxiao','原版小晓 · 对照',folder/'xiaoxiao-original.wav'))
    results={key:dict(matched(path,key,folder),label=label) for key,label,path in candidates}
    common.save_json(folder/'audio-check.json',{
        'text':source['text'],'model':source['model'],'voice_selection':None,
        'method':'linear level matching only; no music, EQ, compression, pitch or timing changes',
        'subjective_quality':'Naturalness, pronunciation and preferred voice require listening; metrics do not prove human-like speech',
        'samples':results,'unavailable':unavailable})
    cards=''.join(f'''<article><h2>{escape(row['label'])}</h2>
<audio controls preload="metadata" src="{row['file']}"></audio>
<p>{row['output']['seconds']:.2f} 秒 · {row['output_loudness']['lufs']:.1f} LUFS</p>
<a href="{row['file']}">单独打开试听</a></article>''' for row in results.values())
    if unavailable:
        cards+=''.join(f'<p class="hint">{escape(row["label"])}：服务端未返回音频，暂不能试听。</p>'
            for row in unavailable)
    narrator=escape(source.get('narrator_label','原创普通话女声'))
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>小电讲电路 · '''+narrator+'''试听</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f0e5;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}
main{max-width:880px;margin:auto;padding:32px 20px 60px}h1{font-size:29px;line-height:1.5}h2{font-size:22px}
article{background:#fffdf5;border:1px solid #d6d0bf;padding:22px;margin:20px 0;border-radius:12px}
audio{display:block;width:100%}a{color:#176b73}blockquote{margin:20px 0;padding:16px 20px;border-left:4px solid #ad7620;background:#fffdf5}
.hint{color:#65736b;font-size:16px}</style><main>
<p class="hint">小电讲电路 · '''+narrator+''' · 开场试听</p>
<h1>听听讲电路的声音</h1>
<p>新声音按原创音色描述生成。可播放的片段使用完全相同的开场文字，音量已统一为便于比较的水平，以干声试听。</p>
<blockquote>'''+escape(source['text'])+'''</blockquote>
<p>先比较：问句是否自然；“先别急”是否温和；“四十伏”是否清楚；听完是否有持续的电音或机械感。</p>
'''+cards+'''<p>选定新声音后，先验证元件标号、数值和长段落，再把该原创音色保存成参考，供后续合集复用。</p>
<p class="hint">“没有削波”只说明样本幅度正常，不等于自然度达标。以实际听感为准。</p>
<p><a href="audio-check.json">音频检查记录</a> · <a href="voice-design-spec.json">音色描述与来源</a></p>
</main><script>const all=[...document.querySelectorAll('audio')];all.forEach(a=>a.addEventListener('play',()=>all.forEach(b=>{if(a!==b)b.pause()})));</script></html>'''
    (folder/'index.html').write_text(html,encoding='utf-8')
    common.save_json(folder/'voice-design-spec.json',source)
    print(folder/'index.html')
    for key,row in results.items():
        print(key,row['output']['seconds'],row['output_loudness'], 'clipping',row['output']['clipped_samples'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec',type=Path,default=SOURCE)
    parser.add_argument('--allow-partial',action='store_true',
        help='Include available voices and explicitly mark failed generations')
    args=parser.parse_args()
    build(args.spec,args.allow_partial)
