"""Audited review page for effects/music changes; does not create a publish package."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
import os
import shutil

import assemble
import common
import spec


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(slug):
    source=spec.load_spec(slug)
    pen_revision=bool(source['revision'].get('previous_effects_slug'))
    tl=spec.timeline(slug)
    work=common.EPISODES/slug
    out=common.MEDIA/'review'/f'{slug}-20261201'
    out.mkdir(parents=True,exist_ok=True)
    reports={}
    for aspect in common.ASPECTS:
        video=common.OUT/f'{slug}-{aspect}.mp4'
        report=common.load_json(work/f'{slug}-{aspect}-audit.json',{})
        if not report or report.get('failures') or report.get('video_sha256')!=sha(video):
            raise ValueError(f'Missing, failed or stale final audit: {aspect}')
        reports[aspect]=report
        shutil.copy2(common.ROOT/'.local'/f'contact-{slug}-{aspect}-p1.png',out/f'contact-{aspect}.png')
    mix=common.load_json(work/f'{slug}-mix.json')
    voice,_,_=assemble.build_voice(tl,'kokoro')
    gain,_,_=assemble.rms_target_gain(voice)
    voice*=gain
    import sound_design
    music,effects,sound=sound_design.build(tl,voice)
    common.write_wav(out/'music-only.wav',music)
    common.write_wav(out/'effects-only.wav',effects)
    # The previous approved review already has the identical pure narration.
    previous=source['revision']['previous_review_slug']
    voice_path=common.MEDIA/'review'/f'{previous}-20261201'/'voice-only.wav'
    common.ff('-v','error','-i',str(common.OUT/f'{slug}-16x9.mp4'),'-vn','-c:a','copy',str(out/'final-audio.m4a'))
    (out/'episode.srt').write_text(spec.srt(tl),encoding='utf-8')
    def link(p):
        return escape(os.path.relpath(p,out).replace('\\','/'),quote=True)
    compared=source['revision'].get('previous_effects_slug',previous)
    old=link(common.OUT/f'{compared}-16x9.mp4')
    new=link(common.OUT/f'{slug}-16x9.mp4')
    portrait=link(common.OUT/f'{slug}-9x16.mp4')
    jumps=[]
    labels={'s00-000':'开场 · 曲线与40 V笔迹','s01-003':'电路 · 许可与动作确认',
            's02-005':'数字 · 电流、功率与能量','s03-008':'排查 · 四种候选',
            's04-011':'收尾 · 三步核对'}
    if pen_revision:
        labels['s01-002']='32秒 · 逐笔画电路与参数'
    for beat in tl['beats']:
        if beat['id'] in labels:
            jumps.append(f'<button data-time="{beat["start"]}">{escape(labels[beat["id"]])}</button>')
    loudness=reports['16x9']['output_loudness']
    approval=source.get('approval',{}).get('finished_video',{})
    approved=bool(approval.get('confirmed') and all(
        approval.get('video_sha256',{}).get(a)==r['video_sha256'] for a,r in reports.items()))
    record={'slug':slug,'status':'approved' if approved else ('awaiting-pen-correction-review' if pen_revision else 'awaiting-enhanced-video-review'),'seconds':tl['duration'],
        'finished_video_approved':approved,'finished_video_approval':approval if approved else None,'publication_replaced':False,
        'authorization':'预充也增强，审阅后再换源','original_bvid':source['revision']['bvid'],
        'voice_reuse':common.load_json(work/'voice-reuse.json'),
        'voice_identity_check':common.load_json(work/'voice-identity-check.json'),'sound_design':sound,
        'pen_correction_request':source.get('approval',{}).get('pen_correction'),
        'pen_audit':common.load_json(work/'pen-audit.json'),
        'files':{a:{'sha256':reports[a]['video_sha256'],'failures':reports[a]['failures'],
                    'output_loudness':reports[a]['output_loudness']} for a in reports}}
    common.save_json(out/'review-record.json',record)
    common.save_json(out/'mix-report.json',mix)
    heading='预充专题：逐笔画回路，写出标号与参数' if pen_revision else '预充专题：画面更丰富，声音仍以讲解为主'
    old_label='上版增强视频 · 修复前' if pen_revision else '已确认小晓版 · 原效果'
    pen_section='''<article><h2>先看14秒笔绘片段</h2>
<p>从电源开始，逐笔画出预充支路、电阻、电容和主闸，笔杆保留“小电讲电路”。约32–43秒可看完整构图过程，后续保留曲线描绘、圈注和镜头动效。</p>
<video controls preload="metadata" src="pen-sample.mp4"></video>
<p><a href="pen-contact-16x9.png">横版笔绘过程</a> · <a href="pen-contact-9x16.png">竖版笔绘过程</a></p></article>''' if pen_revision else ''
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>预充专题 · 动效配乐增强版审阅</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3eddf;color:#293b3a;font:17px/1.8 "Microsoft YaHei",sans-serif}}
main{{max-width:1120px;margin:auto;padding:32px 24px 70px}}h1{{font-size:30px;line-height:1.4}}h2{{font-size:23px}}
.tag{{color:#176b73;font-weight:700}}article{{background:#fffdf5;border:1px solid #d6d0bf;padding:24px;margin:24px 0;border-radius:16px}}
video{{display:block;width:100%;background:#0d1117;border-radius:8px}}audio{{width:100%}}.portrait{{max-width:350px;margin:auto}}
.actions{{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}}button{{border:1px solid #176b73;background:#fffdf5;color:#176b73;border-radius:7px;padding:9px 12px;font:inherit;cursor:pointer}}
button.active{{background:#176b73;color:#fff}}a{{color:#176b73}}img{{max-width:100%}}details{{margin:16px 0}}summary{{cursor:pointer}}.hint{{color:#67796e}}
@media(max-width:600px){{main{{padding:20px 12px}}article{{padding:14px}}h1{{font-size:24px}}}}
</style><main><p class="tag">小电讲电路 · 卷二第32章 · 待审阅</p>
<h1>{heading}</h1>
<p>约3分02秒，横竖两版均为30 fps。沿用已确认的小晓人声与语速，重排电路、曲线和证据面板，加入镜头推近、参数笔迹、动作提示音与章节配乐。</p>
<p><strong>本页是新增效果的审阅版，尚未替换 B 站原稿。</strong>原稿 {source['revision']['bvid']}。</p>
{pen_section}
<article><h2>横版：同一时刻切换比较</h2>
<div class="actions"><button id="new" class="active">当前修订版</button><button id="old">{old_label}</button></div>
<video id="main-video" controls preload="metadata" src="{new}"></video>
<p id="playing" class="hint">当前：增强版</p><div class="actions">{''.join(jumps)}</div>
<p><a href="{new}">打开增强版 MP4</a> · <a href="contact-16x9.png">实际抽帧</a> · <a href="episode.srt">字幕</a></p></article>
<article><h2>竖版</h2><video class="portrait" controls preload="metadata" src="{portrait}"></video>
<p><a href="{portrait}">打开竖版 MP4</a> · <a href="contact-9x16.png">实际抽帧</a></p></article>
<article><h2>重点听音乐是否抢话</h2><p>配乐用本地合成的轻音色：开场稍有节奏，推导时减少音符，收尾回到完整和声。人声开始前自动降低，关键数字再降低一档。没有更换录音，没有对人声做变调、压缩或时间拉伸。</p>
<p>成片实际音轨</p><audio controls preload="none" src="final-audio.m4a"></audio>
<details><summary>单独听背景音乐与动作音效</summary><p>配乐单轨，保留成片实际低音量</p><audio controls preload="none" src="music-only.wav"></audio>
<p>笔写与动作音效单轨</p><audio controls preload="none" src="effects-only.wav"></audio>
<p>已确认的纯人声</p><audio controls preload="none" src="{link(voice_path)}"></audio></details></article>
<article><h2>检查结果与来源</h2><p>最终音轨 {loudness['lufs']:.2f} LUFS，真峰值 {loudness['true_peak_dbtp']:.2f} dBTP；横竖版均通过音画审计。人声活动段与配乐的 RMS 差为 {sound['speech_music_margin_db']:.1f} dB。指标用于检查混音与编码，实际听感请以播放为准。</p>
<p>GitHub 工作流参考已记录到项目说明：旁白事件触发动作、图形来自同一计算模型、按时间轴设置音量。继续使用现有渲染管线。</p>
<p><a href="{link(common.ROOT/'tools/video/revisions'/f'{slug}.SPEC.md')}">本轮修改与来源</a> · <a href="review-record.json">审阅记录</a> · <a href="mix-report.json">混音记录</a></p></article>
</main><script>
const v=document.querySelector('#main-video');let generation=0;
const sources={{new:{json.dumps(new)},old:{json.dumps(old)}}};
Object.keys(sources).forEach(key=>document.getElementById(key).addEventListener('click',()=>{{
const t=v.currentTime,play=!v.paused,token=++generation;v.pause();v.src=sources[key];
document.querySelectorAll('#new,#old').forEach(b=>b.classList.toggle('active',b.id===key));
document.getElementById('playing').textContent=key==='new'?'当前：修订版':{json.dumps('当前：'+old_label,ensure_ascii=False)};
v.addEventListener('loadedmetadata',()=>{{if(token!==generation)return;v.currentTime=Math.min(t,v.duration-.05);if(play)v.play().catch(()=>{{}})}},{{once:true}});v.load();}}));
document.querySelectorAll('[data-time]').forEach(b=>b.addEventListener('click',()=>{{v.currentTime=+b.dataset.time;v.play().catch(()=>{{}});v.scrollIntoView({{block:'center',behavior:'smooth'}})}}));
const media=[...document.querySelectorAll('video,audio')];media.forEach(a=>a.addEventListener('play',()=>media.forEach(b=>{{if(a!==b)b.pause()}})));
</script></html>'''
    (out/'index.html').write_text(html,encoding='utf-8')
    print(out/'index.html')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--episode',default='m04-precharge-gate-enhanced')
    build(ap.parse_args().episode)
