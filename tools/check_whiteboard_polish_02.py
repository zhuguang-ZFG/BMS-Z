"""Verify the polished delivery and create a local viewing page with visual evidence."""
from __future__ import annotations

import json
import argparse

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from polish_whiteboard_labs_02 import REVIEW, ROOT, SCRATCH, SCENES, STEM
from voice_whiteboard_labs import RATE, digest, pcm


def frames(path):
    with av.open(str(path)) as container:
        yield from container.decode(video=0)


def source_frames():
    report = json.loads((REVIEW/'validation.json').read_text(encoding='utf-8'))
    for name in report.get('scene_inputs',[f'{scene}-whiteboard.mp4' for scene in SCENES]):
        yield from frames(REVIEW/name)


def visual_checks():
    report = json.loads((REVIEW/'validation.json').read_text(encoding='utf-8'))
    narration = json.loads((REVIEW/'narration-validation.json').read_text(encoding='utf-8'))
    if report['narration_validation_sha256'] != digest(REVIEW/'narration-validation.json'):
        raise ValueError('Delivery was built from a different narration revision')
    for key,path in (('script_sha256',REVIEW/'narration-script.json'),
                     ('timing_sha256',REVIEW/'timing.json'),
                     ('drawing_timing_sha256',REVIEW/'drawing-timing.json'),
                     ('master_sha256',SCRATCH/'voice.wav')):
        if narration[key] != digest(path):
            raise ValueError(f'Stale narration evidence: {path.name}')
    for name, expected in report['sha256'].items():
        if digest(REVIEW/name) != expected:
            raise ValueError(f'Delivery changed after validation: {name}')
    for name in report['scene_inputs']:
        if not name.endswith('-motion.mp4'):
            continue
        meta = json.loads((REVIEW/name.replace('.mp4','.json')).read_text(encoding='utf-8'))
        from motion_whiteboard_labs_02 import composition_dependencies
        if meta.get('composition_dependencies')!=composition_dependencies():
            raise ValueError(f'Stale experiment overlay: {name}')
        for key,path in (('output_sha256',REVIEW/name),
                         ('source_sha256',REVIEW/name.replace('-motion.mp4','-whiteboard.mp4')),
                         ('timing_sha256',REVIEW/'drawing-timing.json'),
                         ('pen_trace_sha256',REVIEW/name.replace('-motion.mp4','-pen-trace.json')),
                         ('script_sha256',ROOT/'tools/motion_whiteboard_labs_02.py')):
            if meta[key] != digest(path):
                raise ValueError(f'Stale camera render: {name}, {key}')
    rows = json.loads((REVIEW/'timing.json').read_text(encoding='utf-8'))
    targets = {round((r['caption_start_ms']+r['caption_end_ms'])*.03):r for r in rows}
    # Include the first/last frame and visible pen examples from each scene.
    picks = set(targets) | {0,60,120,1740,1799,1800,1815,1860,1920,3540,3599,2640}
    handwriting_samples=[]
    for scene in (0,1):
        meta=json.loads((REVIEW/f'{SCENES[scene]}-motion.json').read_text(encoding='utf-8'))
        a,b=meta['handwriting_windows'][1]
        for progress in (.25,.65,1.02):
            index=round((30*scene+a+(b-a)*progress)*60)
            picks.add(index)
            handwriting_samples.append((index,scene,progress))
    soft_frames, fixed_frames = {}, {}
    soft = REVIEW/f'{STEM}.mp4'
    fixed = REVIEW/f'{STEM}-captioned.mp4'
    count = 0
    for count, (frame,source) in enumerate(zip(frames(soft),source_frames(),strict=True),1):
        if abs(float(frame.pts*frame.time_base)-(count-1)/60) > 1e-6:
            raise ValueError(f'Discontinuous video timestamp at {count}')
        if not np.array_equal(frame.to_ndarray(format='yuv420p'),source.to_ndarray(format='yuv420p')):
            raise ValueError(f'Merged frame differs from source at {count}')
        rgb = frame.to_ndarray(format='rgb24')
        lane_error = np.max(np.abs(rgb[920:].astype(np.int16)-np.int16([245,235,215])),axis=2)
        # Two lossy encodes can ring at the clipping edge. Allow a four-row halo only.
        if lane_error[:4].max()>35 or lane_error[4:].max()>12:
            raise ValueError(f'Hand or drawing entered caption lane at frame {count}')
        if count-1 in picks:
            soft_frames[count-1] = rgb
    if count != 3600:
        raise ValueError(f'Wrong frame count: {count}')
    for count, frame in enumerate(frames(fixed),1):
        if abs(float(frame.pts*frame.time_base)-(count-1)/60) > 1e-6:
            raise ValueError(f'Discontinuous captioned timestamp at {count}')
        if count-1 in picks:
            fixed_frames[count-1] = frame.to_ndarray(format='rgb24')
    if count != 3600:
        raise ValueError(f'Wrong captioned frame count: {count}')

    boxes = []
    for frame_index,row in targets.items():
        a,b = soft_frames[frame_index],fixed_frames[frame_index]
        diff = np.max(np.abs(a.astype(np.int16)-b.astype(np.int16)),axis=2)
        if (diff[:920]>35).sum() > 100:
            raise ValueError(f'Caption entered drawing area: cue {row["cue"]}')
        ys,xs = np.where(diff[920:]>45)
        if not len(xs) or xs.min()<70 or xs.max()>1849 or ys.max()+920>1060:
            raise ValueError(f'Caption clipped or absent: cue {row["cue"]}')
        boxes.append(dict(cue=row['cue'],bbox=[int(xs.min()),int(ys.min()+920),int(xs.max()),int(ys.max()+920)]))
    for frame_index in (0,1799,3599):
        if (np.abs(soft_frames[frame_index][920:].astype(np.int16)-fixed_frames[frame_index][920:].astype(np.int16))>35).sum():
            raise ValueError(f'Stale caption on a blank boundary at {frame_index}')
    final_checks = []
    motion = any('-motion.mp4' in name for name in report.get('scene_inputs',[]))
    for scene_index,(scene,index) in enumerate(zip(SCENES,(1740,3540) if motion else (1799,3599), strict=False)):
        source = np.array(Image.open(REVIEW.parent.parent/f'{scene}.png').convert('RGB'))
        actual = soft_frames[index]
        if motion:
            from motion_whiteboard_labs_02 import camera_frame, VIEW
            x0,y0,x1,y1=VIEW
            raw_source = camera_frame(source,scene_index,29)[y0:y1,x0:x1]
            source = camera_frame(source,scene_index,29,annotated=True)[y0:y1,x0:x1]
            actual = actual[y0:y1,x0:x1]
            # Keep a separate artwork check outside annotations, at the original tolerance.
            unchanged = np.all(raw_source==source,axis=2)
            artwork_error=np.abs(raw_source.astype(np.int16)-actual.astype(np.int16))[unchanged]
            if artwork_error.mean()>2 or (artwork_error.max(axis=1)>40).mean()>.005:
                raise ValueError(f'Original drawing changed outside annotations: {scene}')
        diff = np.abs(source.astype(np.int16)-actual.astype(np.int16))
        mae = float(diff.mean())
        if mae>2 or float((diff.max(axis=2)>40).mean())>.005:
            raise ValueError(f'Final drawing incomplete: {scene}')
        final_checks.append(dict(scene=scene,mean_absolute_rgb_error=round(mae,4),
                                 original_artwork_error=round(float(artwork_error.mean()),4) if motion else None))

    master = pcm(SCRATCH/'voice.wav').astype(np.float64)
    correlations = []
    for path in (soft,fixed):
        actual = pcm(path).astype(np.float64)
        if not RATE*60<=len(actual)<=RATE*60+1024:
            raise ValueError(f'Unexpected audio duration: {path.name}')
        for row in rows:
            start,end = row['voice_start_ms']*48,row['voice_end_ms']*48
            correlation = float(np.corrcoef(master[start:end],actual[start:end])[0,1])
            if not np.isfinite(correlation) or correlation<.995:
                raise ValueError(f'Voice drift: {path.name}, cue {row["cue"]}')
            correlations.append(correlation)

    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    writing_sheet=Image.new('RGB',(1560,400),'#f5ebd7')
    for i,(index,_scene,progress) in enumerate(handwriting_samples):
        x,y=i%3*520,i//3*200
        writing_sheet.paste(Image.fromarray(soft_frames[index]).crop((160,760,680,916)),(x,y+40))
        ImageDraw.Draw(writing_sheet).text((x+12,y+5),f'{index/60:.2f} 秒 · '+('写完' if progress>1 else '落笔中'),font=font,fill='#383838')
    writing_sheet.save(REVIEW/'handwriting-contact-sheet.png')
    sheet = Image.new('RGB',(1280,5*390),'#f5ebd7')
    draw = ImageDraw.Draw(sheet)
    for i,(index,row) in enumerate(targets.items()):
        thumb = Image.fromarray(fixed_frames[index]).resize((640,360),Image.Resampling.LANCZOS)
        x,y = (i%2)*640,(i//2)*390
        sheet.paste(thumb,(x,y+30))
        draw.text((x+12,y+2),f'第 {row["cue"]} 句 · {index/60:.2f} 秒',font=font,fill='#383838')
    sheet.save(REVIEW/'caption-contact-sheet.png')
    transition = Image.new('RGB',(1280,3*390),'#f5ebd7')
    for i,index in enumerate((1740,1799,1800,1815,1860,3599)):
        x,y = (i%2)*640,(i//2)*390
        transition.paste(Image.fromarray(fixed_frames[index]).resize((640,360),Image.Resampling.LANCZOS),(x,y+30))
        ImageDraw.Draw(transition).text((x+12,y+2),f'{index/60:.3f} 秒',font=font,fill='#383838')
    transition.save(REVIEW/'motion-transition-contact-sheet.png')
    for scene,index in zip(SCENES,(120,1860), strict=False):
        Image.fromarray(soft_frames[index]).save(REVIEW/f'{scene[:8]}-pen-check.png')
    before = next(f for i,f in enumerate(frames(REVIEW/'before-rich'/f'{STEM}-captioned.mp4')) if i==2640)
    before_image = Image.fromarray(before.to_ndarray(format='rgb24'))
    mobile = Image.new('RGB',(750,242),'#f5ebd7')
    for x,im,label in ((0,before_image,'优化前'),(375,Image.fromarray(fixed_frames[2640]),'优化后')):
        mobile.paste(im.resize((375,211),Image.Resampling.LANCZOS),(x,31))
        ImageDraw.Draw(mobile).text((x+12,3),label,font=font,fill='#383838')
    mobile.save(REVIEW/'caption-mobile-comparison.png')
    output = dict(video_frames_compared=3600,captioned_frames_decoded=3600,
                  caption_safe_frames=3600,caption_boxes=boxes,final_frame_checks=final_checks,
                  minimum_audio_correlation=min(correlations),delivery_hashes=report['sha256'],
                  limitations=['关键帧与像素检查，不是完整人工听审','375 像素缩略图，不是实体手机测试'])
    (REVIEW/'visual-validation.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return rows


def build_page(rows):
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>小电讲电路 · 精修审阅</title>
<style>body{margin:0;background:#f5ebd7;color:#36332c;font-family:system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1120px;margin:auto;padding:24px 16px}h1{font-size:26px;margin:0 0 10px}p{line-height:1.7}
video{display:block;width:100%;background:#f5ebd7}video::cue{font-family:"Microsoft YaHei",sans-serif;font-size:1em}
.controls{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}button,a{font:inherit;color:inherit}button{padding:8px 12px;background:#fff9ed;border:1px solid #a89d87;border-radius:6px;cursor:pointer}
button[aria-pressed=true]{background:#344c5b;color:white}a{overflow-wrap:anywhere}img{max-width:100%;height:auto}details{margin:20px 0}summary{cursor:pointer}small{line-height:1.6}</style>
<main><h1>小电讲电路</h1><p>60 秒 · 参数可辨识性与运放限制 · 普通话女声（AI 合成）</p>
<video id="video" controls playsinline preload="metadata" src="reference-labs-02-polished-captioned.mp4"></video>
<div class="controls" aria-label="视频版本"><button data-edition="current" aria-pressed="true">本轮精修</button><button data-edition="previous" aria-pressed="false">早期版本对照</button><button data-edition="soft" aria-pressed="false">可开关字幕版</button></div>
<div class="controls" aria-label="章节"><button data-time="0">参数可辨识性</button><button data-time="30">运放带宽与压摆率</button><button id="caption-toggle" hidden>关闭字幕</button></div>
<p id="status" role="status">本轮精修：陪你一起看实验的解说；电路旁标出 R1、C1 和数值，波形旁标明频率与输入峰值。保留笔尖写字、旋钮和镜头动效。</p>
<p>读图提示：A、B 是两组候选模型，R1、C1 是各自模型内的元件标号。短窗和长窗的坐标尺度不同，候选参数先锁定，再用独立数据验证。第二幕 A1 是放大通道模型；标出的压摆率属于模型参数。中、右面板频率相同，幅度各自归一化；下方削顶图是独立排查示意。</p>
<p><a href="reference-labs-02-polished-captioned.mp4" download>下载固定字幕版</a> · <a href="reference-labs-02-polished.mp4" download>下载可开关字幕版</a> · <a href="reference-labs-02-polished.srt" download>下载 SRT</a></p>
<details><summary>查看手机宽度字幕对照</summary><img src="caption-mobile-comparison.png" alt="同一时刻，优化前后在375像素宽度下的字幕对照"></details>
<details><summary>查看十句画面</summary><img src="caption-contact-sheet.png" alt="十句字幕对应的代表性画面"></details>
<details><summary>查看笔尖写字过程</summary><img src="handwriting-contact-sheet.png" alt="电阻翻倍、增大输入的落笔和完成画面"></details>
<details><summary>查看转场与结尾</summary><img src="motion-transition-contact-sheet.png" alt="滑动转场前后和最后一帧"></details>
<small>这是本地审阅版，尚未投稿。保留原速女声；已完成帧序、字幕区域与音频对齐检查，未新增完整人工听审。</small>
</main><script>
const rows=__ROWS__,video=document.querySelector('video'),toggle=document.querySelector('#caption-toggle');
const track=video.addTextTrack('subtitles','中文字幕','zh');
for(const row of rows)track.addCue(new VTTCue(row.caption_start_ms/1000,row.caption_end_ms/1000,row.text));
track.mode='disabled';
const editions={current:'reference-labs-02-polished-captioned.mp4',previous:'before-rich/reference-labs-02-polished-captioned.mp4',soft:'reference-labs-02-polished.mp4'};
document.querySelectorAll('[data-edition]').forEach(button=>button.onclick=()=>{
const time=video.currentTime,playing=!video.paused;video.pause();const edition=button.dataset.edition;
video.src=editions[edition];track.mode=edition==='soft'?'showing':'disabled';toggle.hidden=edition!=='soft';toggle.textContent='关闭字幕';
document.querySelectorAll('[data-edition]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
document.querySelector('#status').textContent=button.textContent;
video.addEventListener('loadedmetadata',()=>{video.currentTime=Math.min(time,59.99);if(playing)video.play().catch(()=>{});},{once:true});
});
document.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>{video.currentTime=Number(b.dataset.time)});
toggle.onclick=()=>{track.mode=track.mode==='showing'?'disabled':'showing';toggle.textContent=track.mode==='showing'?'关闭字幕':'开启字幕'};
</script></html>'''
    page = page.replace('__ROWS__',json.dumps(rows,ensure_ascii=False).replace('<','\\u003c'))
    (REVIEW/'index.html').write_text(page,encoding='utf-8')


def browser_checks():
    from playwright.sync_api import sync_playwright
    rows = json.loads((REVIEW/'timing.json').read_text(encoding='utf-8'))
    errors,results = [],[]
    seek = '''(v,t)=>new Promise(resolve=>{if(Math.abs(v.currentTime-t)<.00001){resolve();return;}
    v.addEventListener('seeked',resolve,{once:true});v.currentTime=t;})'''
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge',headless=True)
        for width in (1280,375):
            page = browser.new_page(viewport={'width':width,'height':900})
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto((REVIEW/'index.html').as_uri(),wait_until='load')
            page.wait_for_function('document.querySelector("video").readyState>=2')
            video = page.locator('video')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert video.evaluate('v=>[v.duration,v.videoWidth,v.videoHeight]')==[60,1920,1080]
            video.evaluate(seek,44)
            page.wait_for_function('document.querySelector("video").readyState>=3 && !document.querySelector("video").seeking')
            # Native playback controls can obscure captions in a paused narrow screenshot.
            # Hide them only for the evidence image, then restore normal playback controls.
            video.evaluate('v=>v.controls=false')
            page.wait_for_timeout(250)
            page.screenshot(path=str(REVIEW/f'player-{width}.png'))
            video.evaluate('v=>v.controls=true')
            for edition in ('previous','soft','current','soft'):
                page.locator(f'[data-edition="{edition}"]').click()
                page.wait_for_function('document.querySelector("video").readyState>=2 && Math.abs(document.querySelector("video").currentTime-44)<.01')
                assert video.evaluate('v=>v.getAttribute("src")').endswith('mp4')
                assert page.locator(f'[data-edition="{edition}"]').get_attribute('aria-pressed')=='true'
            assert video.evaluate('v=>Array.from(v.textTracks).filter(t=>t.mode==="showing").length')==1
            for row in rows:
                for seconds,expected in ((row['caption_start_ms']/1000+.02,[row['text']]),
                                         (row['caption_end_ms']/1000+.02,[])):
                    video.evaluate(seek,seconds)
                    actual = video.evaluate('v=>Array.from(v.textTracks[0].activeCues).map(c=>c.text)')
                    assert actual==expected,(width,seconds,actual,expected)
            page.locator('#caption-toggle').click()
            assert video.evaluate('v=>v.textTracks[0].mode')=='disabled'
            page.locator('#caption-toggle').click()
            assert video.evaluate('v=>v.textTracks[0].mode')=='showing'
            for time in (0,30):
                page.locator(f'[data-time="{time}"]').click()
                page.wait_for_function('(t)=>Math.abs(document.querySelector("video").currentTime-t)<.01',arg=time)
            video.evaluate('v=>v.play()')
            page.wait_for_timeout(400)
            assert video.evaluate('v=>v.currentTime')>30
            assert video.evaluate('v=>v.webkitAudioDecodedByteCount')>0
            video.evaluate('v=>v.pause()')
            for href in page.locator('a').evaluate_all('els=>els.map(e=>e.getAttribute("href"))'):
                assert (REVIEW/href).is_file(),href
            results.append(dict(width=width,subtitle_boundary_checks=20,edition_switches=4,
                                caption_toggle=True,chapters=True,audio_playback=True))
            page.close()
        browser.close()
    assert not errors,errors
    (REVIEW/'browser-validation.json').write_text(json.dumps(dict(checks=results,errors=errors,
        page_sha256=digest(REVIEW/'index.html')),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: desktop/narrow playback, 8 edition switches, 40 subtitle boundaries and chapters.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser-only',action='store_true')
    args = parser.parse_args()
    if not args.browser_only:
        build_page(visual_checks())
        print('PASS: 3600 identical merged frames, 3600 caption-safe frames, 10 captions and audio alignment.',flush=True)
    browser_checks()
