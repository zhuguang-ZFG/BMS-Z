"""Build a review page for a voice revision, requiring audits of exact final files."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import os
from pathlib import Path
import shutil

import numpy as np

import assemble
import common
import spec


def build(slug):
    source = spec.load_spec(slug)
    tl = spec.timeline(slug)
    work = common.EPISODES/slug
    out = common.MEDIA/'review'/f'{slug}-20261201'
    out.mkdir(parents=True, exist_ok=True)
    reports = {}
    for aspect in common.ASPECTS:
        path = common.OUT/f'{slug}-{aspect}.mp4'
        report = common.load_json(work/f'{slug}-{aspect}-audit.json', {})
        if report.get('failures') or not report or report.get('video_sha256') != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f'{aspect}: audit missing, failed or stale')
        reports[aspect] = report
        shutil.copy2(common.ROOT/'.local'/f'contact-{slug}-{aspect}-p1.png',out/f'contact-{aspect}.png')
    (out/'episode.srt').write_text(spec.srt(tl), encoding='utf-8')
    # Separate listening copy contains narration only, at one constant gain.
    voice, _, _ = assemble.build_voice(tl, 'kokoro')
    gain, _, _ = assemble.rms_target_gain(voice)
    common.write_wav(out/'voice-only.wav', voice*gain)
    common.ff('-v','error','-i',str(common.OUT/f'{slug}-16x9.mp4'),'-vn',
              '-c:a','copy',str(out/'final-audio.m4a'))
    links = lambda path: escape(os.path.relpath(path,out).replace('\\','/'),quote=True)
    old = common.OUT/f"{source['revision']['base_slug']}-16x9.mp4"
    videos = ''.join(f'''<article><h2>{label}</h2><video class="{aspect}" controls preload="metadata"
      src="{links(common.OUT/f'{slug}-{aspect}.mp4')}"></video>
      <p><a href="{links(common.OUT/f'{slug}-{aspect}.mp4')}">打开 MP4</a> ·
      <a href="contact-{aspect}.png">实际抽帧</a> · <a href="episode.srt">字幕 SRT</a></p></article>'''
      for aspect,label in [('16x9','横版'),('9x16','竖版')])
    timings = []
    for beat in tl['beats']:
        if beat['id'] in ('s00-001','s01-003','s02-005','s02-006'):
            timings.append(f'<li><button data-time="{beat["start"]}">{beat["start"]:.1f} 秒 · {escape(beat["vo"][:24])}…</button></li>')
    loudness = reports['16x9']['output_loudness']
    audit = reports['16x9']['audio_stats']
    approval = source.get('approval', {}).get('finished_video', {})
    approved = bool(approval.get('confirmed') and all(
        approval.get('video_sha256', {}).get(a) == r['video_sha256']
        for a, r in reports.items()))
    status = '成片声音已确认，正在准备同稿换源。' if approved else '本页供整集听感确认。'
    voice_label = source.get('voice_label', '小晓')
    voice_name = tl['beats'][0]['voice']
    voice_rate = tl['beats'][0]['rate']
    pen_check = common.load_json(work/'pen-audit.json', {})
    if any(b.get('pen_drawing') for b in tl['beats']) and (
            not pen_check or pen_check.get('failures') or pen_check.get('renderer_sha256') !=
            hashlib.sha256((common.ROOT/'tools/video/precharge_director.py').read_bytes()).hexdigest()):
        raise ValueError('Pen audit missing, failed or stale')
    if pen_check:
        timings.insert(0, f'<li><button data-time="{tl["beats"][2]["start"]}">{tl["beats"][2]["start"]:.1f} 秒 · 逐笔画电路、标号与参数</button></li>')
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>小电讲电路 · {escape(voice_label)}配音修订版</title><style>
*{{box-sizing:border-box}}body{{max-width:1080px;margin:30px auto;padding:0 20px;background:#f4f0e5;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}}
article{{background:#fffdf5;padding:22px;margin:22px 0;border-radius:12px}}h1{{font-size:29px}}h2{{font-size:23px}}a,button{{color:#176b73}}video,audio,img{{width:100%;max-width:100%}}video[class="9x16"]{{max-width:360px;display:block;margin:auto}}button{{font:inherit;border:0;background:transparent;text-align:left;cursor:pointer}}summary{{cursor:pointer}}
</style><h1>预充专题 · {escape(voice_label)}配音修订版</h1>
<p>已采用您选定的{escape(voice_label)}，保持试听语速 {escape(voice_rate)}。新版 {tl['duration']:.1f} 秒，横竖版均为30 fps；字幕和关键动作随新录音重新排时。</p>
{('<p>保留“小电讲电路”笔杆、逐笔电路和参数标注，配上镜头推近、动作提示和轻配乐。下方可跳到笔绘段检查。</p>' if pen_check else '')}
<p>{status}平台换源状态请以发布回执为准。原稿编号：{source['revision']['bvid']}。</p>
{videos}<article><h2>重点听这几处</h2><p>请关注是否仍发闷、有电音感，以及数字、K1/K2、句尾是否清楚。自动转写对部分技术词和字母有疑似误识别，不能替代实际听感判断。</p><ul>{''.join(timings)}</ul>
<p>点击跳转横版。新版没有使用旧版语音压缩、变调或时间拉伸；使用固定音量平衡与配乐混合。</p>
<audio controls preload="none" src="voice-only.wav"></audio><p>纯人声，无音乐 · <a href="voice-only.wav">WAV</a></p>
<audio controls preload="none" src="final-audio.m4a"></audio><p>成片实际音轨 · <a href="final-audio.m4a">M4A</a></p></article>
<article><h2>旧版对照</h2><details><summary>展开旧版已投稿视频</summary><video controls preload="none" src="{links(old)}"></video></details></article>
<article><h2>检查结果</h2><p>新成片：{loudness['lufs']:.2f} LUFS，真峰值 {loudness['true_peak_dbtp']:.2f} dBTP，削波样本 {int(audit['clipped'])}。横竖版文件均通过音画审计。指标用于检查编码、响度与同步，不代表已证明音色自然。</p>
<p>字幕采用新合成的音素时长，并与对应 WAV 指纹绑定；它是合成对齐结果，不是人工逐字听校。</p><p><a href="review-record.json">检查记录</a> · <a href="speech-asr-check.json">自动转写参考</a></p></article>
<script>const players=[...document.querySelectorAll('audio,video')];players.forEach(a=>a.addEventListener('play',()=>players.forEach(b=>{{if(a!==b)b.pause()}})));document.querySelectorAll('[data-time]').forEach(b=>b.addEventListener('click',()=>{{const v=document.querySelector('video');v.currentTime=+b.dataset.time;v.scrollIntoView({{behavior:'smooth',block:'center'}});v.play().catch(e=>{{if(e.name!=='AbortError')console.error(e)}})}}));</script></html>'''
    (out/'index.html').write_text(html,encoding='utf-8')
    common.save_json(out/'review-record.json',{'slug':slug,'duration':tl['duration'],
        'voice_approval':source['approval']['voice'],'finished_video_approved':approved,
        'voice':voice_name,'rate':voice_rate,'pen_audit':pen_check,
        'finished_video_approval':approval if approved else None,
        'publication_replaced':False,'original_bvid':source['revision']['bvid'],
        'output_loudness':loudness,'audio_stats':audit,
        'files':{a:{'sha256':r['video_sha256'],'failures':r['failures']} for a,r in reports.items()}})
    print(out/'index.html')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode',required=True)
    build(parser.parse_args().episode)
