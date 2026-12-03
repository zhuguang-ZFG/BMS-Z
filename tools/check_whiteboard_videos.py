"""Check stage-six MP4s and build a local Chinese review page; no merging."""
from __future__ import annotations

import hashlib
import argparse
import html
import json
from pathlib import Path

import av
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'assets/whiteboard/reference-labs'
REVIEW = FOLDER/'review/video'
SCENES = [('scene-01-probe','探头加载与显示'),('scene-02-sop','SOP 联合约束'),
          ('scene-03-precharge','预充命令与反馈')]


def timestamp(ms, comma=False):
    hours, rem = divmod(ms,3600000)
    minutes, rem = divmod(rem,60000)
    seconds, millis = divmod(rem,1000)
    return f'{hours:02}:{minutes:02}:{seconds:02}{"," if comma else "."}{millis:03}'


def main():
    global FOLDER, REVIEW, SCENES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', choices=('1','2'), default='1')
    args = parser.parse_args()
    if args.batch == '2':
        FOLDER = ROOT/'assets/whiteboard/reference-labs-02'
        REVIEW = FOLDER/'review/video'
        SCENES = [('scene-01-identifiability','参数可辨识性'),('scene-02-opamp-limits','运放带宽与压摆率')]
    frames_dir = REVIEW/'frames'
    frames_dir.mkdir(parents=True,exist_ok=True)
    parsed=json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))
    rows=[]
    cards=[]
    sheet=Image.new('RGB',(1440,318*len(SCENES)),'#F5EBD7')
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    for scene_index,(name,title) in enumerate(SCENES):
        path=FOLDER/f'{name}-whiteboard.mp4'
        metadata=json.loads((REVIEW/f'{name}-render.json').read_text(encoding='utf-8'))
        assert metadata['video_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
        ann_path=FOLDER/f'{name}.annotation.json'
        assert metadata['annotation_sha256']==hashlib.sha256(ann_path.read_bytes()).hexdigest()
        annotation=json.loads(ann_path.read_text(encoding='utf-8'))
        elements=annotation['elements']
        source=np.asarray(Image.open(FOLDER/f'{name}.png').convert('RGB'))
        paper=np.array([245,235,215],dtype=np.int16)
        trace=json.loads((REVIEW/metadata['pen_trace']).read_text(encoding='utf-8'))
        tips={point['frame']:point for point in trace}
        samples={0,120,900,1739,1740,1770,1799}
        for element in elements:
            r=element['reveal']
            samples.add(round((r['startMs']+r['durationMs']/2)*.06))
        selected={}
        with av.open(str(path)) as container:
            stream=container.streams.video[0]
            assert len(container.streams.video)==1 and not container.streams.audio
            assert stream.codec_context.name=='h264'
            assert (stream.width,stream.height)==(1920,1080)
            assert stream.average_rate==60
            assert stream.codec_context.format.name=='yuv420p'
            count=0
            for index,frame in enumerate(container.decode(video=0)):
                assert abs(float(frame.time)-index/60)<.001,(name,index,frame.time)
                if index in samples:
                    selected[index]=frame.to_ndarray(format='rgb24')
                count+=1
            assert count==1800,(name,count)
        first_error=int(np.max(np.abs(selected[0].astype(np.int16)-paper)))
        assert first_error<=6,(name,'Opening is not clean paper',first_error)
        foreground=np.max(np.abs(source.astype(np.int16)-paper),axis=2)>40
        final_errors=[]
        for index in (1740,1770,1799):
            error=np.abs(selected[index].astype(np.int16)-source.astype(np.int16))
            mae=float(error.mean())
            ink_mae=float(error[foreground].mean())
            assert mae<4 and ink_mae<18,(name,index,mae,ink_mae)
            final_errors.append({'frame':index,'whole_frame_mae':round(mae,4),
                                 'foreground_mae':round(ink_mae,4)})
        sample_checks=[]
        for index,pixels in sorted(selected.items()):
            time_ms=index/60*1000
            allowed=np.zeros((1080,1920),dtype=np.uint8)
            for element in elements:
                if time_ms>=element['reveal']['startMs']:
                    r=element['region']
                    allowed[r['y']:r['y']+r['height'],r['x']:r['x']+r['width']]=1
            # Later rectangles override ownership, including when not yet started.
            for element in elements:
                if time_ms<element['reveal']['startMs']:
                    r=element['region']
                    allowed[r['y']:r['y']+r['height'],r['x']:r['x']+r['width']]=0
            safe=cv2.dilate(allowed,np.ones((11,11),np.uint8))>0
            if index in tips:
                point=tips[index]
                # Procedural pen: 100 px high, 34 px wide, anchor (0.5, 0.7).
                # Exclude its moving overlay from the content-leak check.
                x,y=point['x'],point['y']
                safe[max(0,y-76):min(1080,y+38),max(0,x-24):min(1920,x+25)]=True
            delta=np.max(np.abs(pixels.astype(np.int16)-paper),axis=2)
            unexpected=int(np.count_nonzero((delta>24)&~safe))
            assert unexpected==0,(name,index,'Unexpected future ink',unexpected)
            filename=f'{name}-{index:04}f.png'
            Image.fromarray(pixels).save(frames_dir/filename)
            sample_checks.append({'frame':index,'seconds':round(index/60,4),
                                  'unexpected_future_pixels':unexpected,'image':f'frames/{filename}'})
        for col,(index,label) in enumerate(((0,'开场'),(900,'15 秒'),(1770,'29.5 秒'))):
            x,y=col*480,scene_index*318
            draw.text((x+12,y+10),f'{title} · {label}',font=font,fill='#414347')
            sheet.paste(Image.fromarray(selected[index]).resize((480,270),Image.Resampling.LANCZOS),(x,y+48))
        cues=parsed['cues'][scene_index*5:scene_index*5+5]
        offset=scene_index*30000
        blocks=[]
        srt=[]
        transcript=[]
        for i,cue in enumerate(cues,1):
            start,end=cue['startMs']-offset,cue['endMs']-offset
            blocks.append(f'{timestamp(start)} --> {timestamp(end)}\n{cue["text"]}')
            srt.append(f'{i}\n{timestamp(start,True)} --> {timestamp(end,True)}\n{cue["text"]}')
            transcript.append(f'<li><time>{start//1000:02}–{end//1000:02} 秒</time>{html.escape(cue["text"])}</li>')
        vtt='WEBVTT\n\n'+'\n\n'.join(blocks)+'\n'
        (FOLDER/f'{name}-whiteboard.vtt').write_text(vtt,encoding='utf-8', newline='\n')
        (FOLDER/f'{name}-whiteboard.srt').write_text('\n\n'.join(srt)+'\n',encoding='utf-8', newline='\n')
        cards.append(f'''<section aria-labelledby="{name}-title"><h2 id="{name}-title">{scene_index+1}. {title}</h2>
<video controls playsinline preload="metadata" poster="../../{name}.png" aria-label="{title}，30 秒白板动画">
<source src="../../{name}-whiteboard.mp4" type="video/mp4"><track kind="subtitles" srclang="zh" label="中文字幕" default>
<a href="../../{name}-whiteboard.mp4">下载视频</a></video>
<script type="text/plain" class="captions">{html.escape(vtt)}</script>
<p class="links"><a href="../../{name}-whiteboard.mp4" download>下载 MP4</a><a href="../../{name}-whiteboard.srt" download>下载字幕</a></p>
<details><summary>文字讲解</summary><ol>{''.join(transcript)}</ol></details></section>''')
        rows.append({'scene':name,'title':title,'width':1920,'height':1080,'fps':60,
                     'frames':count,'seconds':count/60,'codec':'h264','pixel_format':'yuv420p',
                     'audio_tracks':0,'opening_max_rgb_error':first_error,'final_hold_seconds':1,
                     'end_frame_checks':final_errors,'sample_checks':sample_checks,
                     'video_sha256':metadata['video_sha256'],'bytes':path.stat().st_size})
    sheet.save(REVIEW/'video-contact-sheet.png')
    (REVIEW/'video-validation.json').write_text(json.dumps({'stage':6,'merged':False,'videos':rows},
         ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>书籍白板动画 · 三幕审阅</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5ebd7;color:#34383c;font:17px/1.7 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1100px;padding:32px 20px 72px;margin:auto}h1{font-size:30px;margin:0 0 8px}h2{font-size:23px;margin:0 0 14px}
header{margin-bottom:36px}header p{margin:5px 0}section{margin:0 0 38px;padding:22px;background:#fff9ec;border:1px solid #dbc9aa;border-radius:12px}
video{display:block;width:100%;aspect-ratio:16/9;background:#f5ebd7;border-radius:6px}video::cue{font:24px sans-serif;background:#34383ce8;color:white}
a{color:#285d83;text-underline-offset:3px}a:focus-visible,summary:focus-visible{outline:3px solid #285d83;outline-offset:3px}
.links{display:flex;gap:24px;margin:12px 0}summary{cursor:pointer}ol{padding-left:24px}li{margin:8px 0}time{display:inline-block;min-width:90px;color:#775c3d}
@media(max-width:600px){main{padding:22px 12px}section{padding:14px}h1{font-size:25px}h2{font-size:20px}video::cue{font-size:16px}}
</style><main><header><h1>书籍白板动画 · 三幕审阅</h1><p>每幕 30 秒 · 1920 × 1080 · 60 帧/秒</p>
<p>中文字幕可在播放器中开关。本版为无声画面，尚未配音。</p></header>'''+''.join(cards)+'''<p>请核对概念表达、绘制节奏与字幕；三幕通过后再合并。</p></main>
<script>
document.querySelectorAll('section').forEach(section=>{
 const video=section.querySelector('video'),track=video.querySelector('track');
 const raw=section.querySelector('.captions').textContent;
 const decoded=document.createElement('textarea');decoded.innerHTML=raw;
 track.src=URL.createObjectURL(new Blob([decoded.value],{type:'text/vtt'}));
 video.addEventListener('play',()=>document.querySelectorAll('video').forEach(other=>{if(other!==video)other.pause()}));
});
</script></html>'''
    if args.batch == '2':
        page=page.replace('三幕','两幕')
    (REVIEW/'index.html').write_text(page,encoding='utf-8', newline='\n')
    print(f'PASS: {len(SCENES)} H.264 videos, 1800 frames each, 1080p60, total {30*len(SCENES)}s; {sum(len(r["sample_checks"]) for r in rows)} decoded-frame checks.')


if __name__=='__main__':
    main()
