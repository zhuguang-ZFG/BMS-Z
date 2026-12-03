"""Validate the approved three-scene merge and create its local review page."""
import hashlib
import html
import json
import re
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from check_whiteboard_videos import timestamp

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'assets/whiteboard/reference-labs'
REVIEW = FOLDER/'review/merged'
NAMES = ('scene-01-probe','scene-02-sop','scene-03-precharge')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def packet_hashes(path):
    with av.open(str(path)) as container:
        return [hashlib.sha256(bytes(packet)).hexdigest()
                for packet in container.demux(video=0) if packet.size]


def decoded_source_frames():
    for name in NAMES:
        with av.open(str(FOLDER/f'{name}-whiteboard.mp4')) as container:
            yield from container.decode(video=0)


def main():
    REVIEW.mkdir(parents=True,exist_ok=True)
    source_report=json.loads((FOLDER/'review/video/video-validation.json').read_text(encoding='utf-8'))
    expected_packets=[]
    sources=[]
    selected={}
    sample_local=(0,17,18,900,1740,1799)
    for scene_index,name in enumerate(NAMES):
        path=FOLDER/f'{name}-whiteboard.mp4'
        checksum=digest(path)
        assert checksum==source_report['videos'][scene_index]['video_sha256']
        expected_packets.extend(packet_hashes(path))
        sources.append({'scene':name,'sha256':checksum,'start_seconds':scene_index*30})
        with av.open(str(path)) as container:
            for index,frame in enumerate(container.decode(video=0)):
                if index in sample_local:
                    selected[scene_index*1800+index]=frame.to_ndarray(format='rgb24')
    output=FOLDER/'reference-labs-whiteboard.mp4'
    actual_packets=packet_hashes(output)
    # FFmpeg concat inserts SPS/PPS at keyframes. Packet bytes may therefore
    # differ without re-encoding; compare every decoded YUV pixel instead.
    changed_packets=[i for i,(a,b) in enumerate(zip(expected_packets,actual_packets, strict=False)) if a!=b]
    assert len(actual_packets)==5400
    checks=[]
    with av.open(str(output)) as container:
        stream=container.streams.video[0]
        assert len(container.streams.video)==1 and not container.streams.audio
        assert (stream.width,stream.height)==(1920,1080)
        assert stream.average_rate==60 and stream.codec_context.name=='h264'
        assert stream.codec_context.format.name=='yuv420p'
        assert abs(float(stream.duration*stream.time_base)-90)<.001
        count=0
        source_frames=decoded_source_frames()
        for index,frame in enumerate(container.decode(video=0)):
            assert abs(float(frame.time)-index/60)<.001,(index,frame.time)
            original=next(source_frames)
            assert np.array_equal(frame.to_ndarray(format='yuv420p'),original.to_ndarray(format='yuv420p')),('Decoded frame differs',index)
            if index in selected:
                pixels=frame.to_ndarray(format='rgb24')
                assert np.array_equal(pixels,selected[index]),index
                Image.fromarray(pixels).save(REVIEW/f'frame-{index:04}.png')
                checks.append({'frame':index,'seconds':round(index/60,6),'source_pixels_identical':True})
            count+=1
        assert count==5400
        assert next(source_frames,None) is None
    cues=json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))['cues']
    assert len(cues)==15 and cues[0]['startMs']==0 and cues[-1]['endMs']==90000
    for index,cue in enumerate(cues):
        assert cue['startMs']==index*6000 and cue['endMs']==(index+1)*6000
    vtt='WEBVTT\n\n'+'\n\n'.join(f'{timestamp(c["startMs"])} --> {timestamp(c["endMs"])}\n{c["text"]}' for c in cues)+'\n'
    srt='\n\n'.join(f'{i}\n{timestamp(c["startMs"],True)} --> {timestamp(c["endMs"],True)}\n{c["text"]}' for i,c in enumerate(cues,1))+'\n'
    (FOLDER/'reference-labs-whiteboard.vtt').write_text(vtt,encoding='utf-8', newline='\n')
    (FOLDER/'reference-labs-whiteboard.srt').write_text(srt,encoding='utf-8', newline='\n')
    sheet=Image.new('RGB',(1440,636),'#F5EBD7')
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    for i,(frame_index,label) in enumerate(((1799,'第一幕结束 · 29.98 秒'),(1800,'第二幕开始 · 30 秒'),
            (1818,'第二幕起笔 · 30.3 秒'),(3599,'第二幕结束 · 59.98 秒'),
            (3600,'第三幕开始 · 60 秒'),(3618,'第三幕起笔 · 60.3 秒'))):
        x,y=(i%3)*480,(i//3)*318
        draw.text((x+10,y+10),label,font=font,fill='#414347')
        sheet.paste(Image.fromarray(selected[frame_index]).resize((480,270),Image.Resampling.LANCZOS),(x,y+48))
    sheet.save(REVIEW/'transition-contact-sheet.png')
    old_page=(FOLDER/'review/video/index.html').read_text(encoding='utf-8')
    style=re.search(r'<style>(.*?)</style>',old_page,re.S).group(1)
    transcript=''.join(f'<li><time>{c["startMs"]//1000:02}–{c["endMs"]//1000:02} 秒</time>{html.escape(c["text"])}</li>' for c in cues)
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>书籍白板动画 · 90 秒完整版</title><style>{style}
.chapters{{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}}button{{font:inherit;padding:8px 13px;border:1px solid #b9a789;border-radius:6px;background:#fff9ec;color:#285d83;cursor:pointer}}button:focus-visible{{outline:3px solid #285d83}}
</style><main><header><h1>书籍白板动画 · 90 秒完整版</h1><p>探头加载 → SOP 联合约束 → 预充命令与反馈</p>
<p>1920 × 1080 · 60 帧/秒 · 中文字幕可开关 · 尚未配音</p></header>
<section><video controls playsinline preload="metadata" poster="../../scene-01-probe.png" aria-label="90 秒书籍白板动画">
<source src="../../reference-labs-whiteboard.mp4" type="video/mp4"><track kind="subtitles" srclang="zh" label="中文字幕" default>
<a href="../../reference-labs-whiteboard.mp4">下载完整版视频</a></video>
<script type="text/plain" id="captions">{html.escape(vtt)}</script>
<nav class="chapters" aria-label="章节跳转"><button data-time="0">00:00 探头加载</button><button data-time="30">00:30 SOP 联合约束</button><button data-time="60">01:00 预充反馈</button></nav>
<p class="links"><a href="../../reference-labs-whiteboard.mp4" download>下载 MP4</a><a href="../../reference-labs-whiteboard.srt" download>下载 SRT 字幕</a><a href="../video/index.html">查看单幕</a></p>
<details><summary>完整文字讲解</summary><ol>{transcript}</ol></details></section></main>
<script>const video=document.querySelector('video'),track=video.querySelector('track');
const decoded=document.createElement('textarea');decoded.innerHTML=document.querySelector('#captions').textContent;
track.src=URL.createObjectURL(new Blob([decoded.value],{{type:'text/vtt'}}));
document.querySelectorAll('[data-time]').forEach(button=>button.addEventListener('click',()=>{{video.currentTime=Number(button.dataset.time);video.focus();}}));
</script></html>'''
    (REVIEW/'index.html').write_text(page,encoding='utf-8', newline='\n')
    report={'stage':7,'merged':True,'inputs':sources,'file':output.name,'sha256':digest(output),
        'bytes':output.stat().st_size,'width':1920,'height':1080,'fps':60,'frames':count,
        'seconds':90,'codec':'h264','pixel_format':'yuv420p','audio_tracks':0,
        'decoded_frames_identical_and_ordered':True,'decoded_frames_compared':count,
        'packets_checked':len(actual_packets),'remux_packet_changes':changed_packets,
        'frame_checks':checks,'subtitle_cues':15,'cuts_seconds':[30,60],
        'subtitles_sha256':{'srt':digest(FOLDER/'reference-labs-whiteboard.srt'),'vtt':digest(FOLDER/'reference-labs-whiteboard.vtt')}}
    (REVIEW/'merge-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    print('PASS: 90s, all 5400 decoded YUV frames identical to approved scenes in order, 18 RGB spot checks, 15 subtitle cues.')


if __name__=='__main__':
    main()
