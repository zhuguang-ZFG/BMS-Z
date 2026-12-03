"""Merge approved batch-two scenes, preserving video and rebuilding one audio timeline."""
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from check_whiteboard_videos import timestamp
from voice_whiteboard_labs import ffmpeg, pcm, wav, RATE

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'assets/whiteboard/reference-labs-02'
REVIEW = FOLDER/'review/merged'
WORK = ROOT/'tmp/whiteboard-merge-02'
SKILL = ROOT/'tmp/srt-whiteboard-animation'
PIN = '696a7243c0e6ffb6827676e539c2ca5ebae2bf6b'
NAMES = ('scene-01-identifiability', 'scene-02-opamp-limits')
BASE = 'reference-labs-02'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def merge(inputs, output):
    subprocess.run([str(SKILL/'.venv/Scripts/python.exe'), '-X', 'utf8',
                    str(SKILL/'scripts/merge_scenes.py'), '--inputs', *map(str,inputs),
                    '--output', str(output)], check=True)


def source_frames(suffix):
    for name in NAMES:
        with av.open(str(FOLDER/f'{name}-{suffix}.mp4')) as container:
            yield from container.decode(video=0)


def build_page(cues, vtt):
    old = (FOLDER/'review/voice/index.html').read_text(encoding='utf-8')
    style = re.search(r'<style>(.*?)</style>',old,re.S).group(1)
    transcript = ''.join(f'<li><time>{c["startMs"]//1000:02}–{c["endMs"]//1000:02} 秒</time>{html.escape(c["text"])}</li>' for c in cues)
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>书籍白板动画 · 第二批 60 秒完整版</title><style>{style}
.chapters{{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}}button{{font:inherit;padding:8px 13px;border:1px solid #b9a789;border-radius:6px;background:#fff9ec;color:#285d83;cursor:pointer}}button:focus-visible{{outline:3px solid #285d83}}
</style><main><header><h1>书籍白板动画 · 60 秒完整版</h1><p>参数可辨识性 → 运放带宽与压摆率</p>
<p>1920 × 1080 · 60 帧/秒 · 普通话女声（AI 合成） · 中文字幕可开关</p></header>
<section><video controls playsinline preload="metadata" poster="../../scene-01-identifiability.png" aria-label="60 秒书籍白板动画">
<source src="../../{BASE}-narrated.mp4" type="video/mp4"><track kind="subtitles" srclang="zh" label="中文字幕" default>
<a href="../../{BASE}-narrated.mp4">下载完整版视频</a></video>
<script type="text/plain" id="captions">{html.escape(vtt)}</script>
<nav class="chapters" aria-label="章节跳转"><button data-time="0">00:00 参数可辨识性</button><button data-time="30">00:30 运放限制</button></nav>
<p class="links"><a href="../../{BASE}-narrated.mp4" download>下载 MP4</a><a href="../../{BASE}-narrated-captioned.mp4" download>下载固定字幕版</a><a href="../../{BASE}-whiteboard.srt" download>下载 SRT 字幕</a><a href="../../{BASE}-narration.m4a" download>下载配音</a><a href="../voice/index.html">查看单幕</a></p>
<details><summary>读图说明</summary><p>参数幕的短窗与长窗使用不同时间和电压尺度；候选参数先冻结，再对照独立数据。电阻长度只表示取值不同。</p><p>运放幕中、右面板频率相同，幅度分别归一化。虚线为输入、蓝线为输出；下方虚线框的削顶波形是独立排查示意，不是本模型的输出。</p></details>
<details><summary>完整文字讲解</summary><ol>{transcript}</ol></details></section></main>
<script>const video=document.querySelector('video'),track=video.querySelector('track');
const decoded=document.createElement('textarea');decoded.innerHTML=document.querySelector('#captions').textContent;
track.src=URL.createObjectURL(new Blob([decoded.value],{{type:'text/vtt'}}));
document.querySelectorAll('[data-time]').forEach(button=>button.addEventListener('click',()=>{{video.currentTime=Number(button.dataset.time);video.focus();}}));
</script></html>'''
    (REVIEW/'index.html').write_text(page,encoding='utf-8', newline='\n')


def main():
    REVIEW.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output(['git','-C',str(SKILL),'rev-parse','HEAD'],text=True).strip()==PIN
    merge_script = SKILL/'scripts/merge_scenes.py'
    original = subprocess.check_output(['git','-C',str(SKILL),'show',f'{PIN}:scripts/merge_scenes.py']).decode('utf-8')
    assert merge_script.read_text(encoding='utf-8') == original.replace('\r\n','\n')
    approved = json.loads((FOLDER/'review/voice/render.json').read_text(encoding='utf-8'))
    sources = {**approved['source_videos'], **{n:i['sha256'] for n,i in approved['outputs'].items()}}
    for name,checksum in sources.items():
        assert digest(FOLDER/name)==checksum, name
    assert digest(FOLDER/'parsed-scenes.json')==approved['source_cues_sha256']
    cues = json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))['cues']
    assert len(cues)==10
    for i,c in enumerate(cues):
        assert (c['startMs'],c['endMs'])==(i*6000,(i+1)*6000)
    # Edge can retain both cues when paused at a shared endpoint. A 1 ms
    # separation avoids that overlap while preserving every cue's onset.
    caption_cues = [{**c, 'endMs':c['endMs']-(1 if i<len(cues)-1 else 0)} for i,c in enumerate(cues)]
    vtt = 'WEBVTT\n\n'+'\n\n'.join(f'{timestamp(c["startMs"])} --> {timestamp(c["endMs"])}\n{c["text"]}' for c in caption_cues)+'\n'
    srt = '\n\n'.join(f'{i}\n{timestamp(c["startMs"],True)} --> {timestamp(c["endMs"],True)}\n{c["text"]}' for i,c in enumerate(caption_cues,1))+'\n'
    vtt_path, srt_path = FOLDER/f'{BASE}-whiteboard.vtt', FOLDER/f'{BASE}-whiteboard.srt'
    vtt_path.write_text(vtt,encoding='utf-8', newline='\n')
    srt_path.write_text(srt,encoding='utf-8', newline='\n')
    silent = FOLDER/f'{BASE}-whiteboard.mp4'
    merge([FOLDER/f'{n}-whiteboard.mp4' for n in NAMES],silent)
    # Assemble exactly 30 seconds per approved audio file. This removes codec
    # padding between scenes; encode a single AAC timeline before remuxing.
    audio_parts = [pcm(FOLDER/f'{n}-narration.m4a')[:RATE*30] for n in NAMES]
    assert all(len(a)==RATE*30 for a in audio_parts)
    expected_audio = np.concatenate(audio_parts)
    master = WORK/'merged-approved-audio.wav'
    wav(master,expected_audio)
    audio = FOLDER/f'{BASE}-narration.m4a'
    ffmpeg('-i',master,'-c:a','aac','-b:a','160k','-t','60','-movflags','+faststart',audio)
    narrated = FOLDER/f'{BASE}-narrated.mp4'
    ffmpeg('-i',silent,'-i',audio,'-i',srt_path,'-map','0:v:0','-map','1:a:0','-map','2:0',
           '-c:v','copy','-c:a','copy','-c:s','mov_text','-metadata:s:a:0','language=zho',
           '-metadata:s:s:0','language=zho','-metadata:s:s:0','title=中文字幕',
           '-t','60','-movflags','+faststart',narrated)
    fixed_parts = []
    for name in NAMES:
        path = WORK/f'{name}-captioned-video.mp4'
        ffmpeg('-i',FOLDER/f'{name}-narrated-captioned.mp4','-map','0:v:0','-an','-c:v','copy',path)
        fixed_parts.append(path)
    fixed_silent = WORK/'merged-captioned-video.mp4'
    merge(fixed_parts,fixed_silent)
    captioned = FOLDER/f'{BASE}-narrated-captioned.mp4'
    ffmpeg('-i',fixed_silent,'-i',audio,'-map','0:v:0','-map','1:a:0','-c','copy',
           '-metadata:s:a:0','language=zho','-t','60','-movflags','+faststart',captioned)

    # All decoded frames must match the approved scene frames in order.
    video_checks, selected = [], {}
    for output,suffix in ((silent,'whiteboard'),(narrated,'narrated'),(captioned,'narrated-captioned')):
        count = 0
        originals = source_frames(suffix)
        with av.open(str(output)) as container:
            stream = container.streams.video[0]
            assert (stream.width,stream.height,stream.average_rate)==(1920,1080,60)
            assert stream.codec_context.name=='h264' and stream.codec_context.format.name=='yuv420p'
            assert abs(float(stream.duration*stream.time_base)-60)<.001
            for index,frame in enumerate(container.decode(video=0)):
                assert abs(float(frame.time)-index/60)<.001
                source = next(originals)
                assert np.array_equal(frame.to_ndarray(format='yuv420p'),source.to_ndarray(format='yuv420p')),(output.name,index)
                if output==captioned and index in (1740,1799,1800,1818,1920,3599):
                    pixels = frame.to_ndarray(format='rgb24')
                    selected[index]=pixels
                    Image.fromarray(pixels).save(REVIEW/f'frame-{index:04}.png')
                count+=1
            assert count==3600 and next(originals,None) is None
        video_checks.append({'file':output.name,'frames_compared':count,'decoded_frames_identical_and_ordered':True})
        print(f'PASS: {output.name}: 3600 decoded frames identical to approved scenes.',flush=True)
    audio_checks=[]
    for path in (audio,narrated,captioned):
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
        assert abs(float(probe['format']['duration'])-60)<.05
        stream=next(s for s in probe['streams'] if s['codec_type']=='audio')
        assert stream['codec_name']=='aac' and stream['sample_rate']=='48000'
        samples=pcm(path)[:60*RATE]
        assert len(samples)==len(expected_audio)
        peak=float(20*np.log10(np.max(np.abs(samples.astype(np.int32)))/32768))
        assert peak<-.1
        correlations=[]
        for i in range(10):
            sl=slice(i*6*RATE,(i+1)*6*RATE)
            corr=float(np.corrcoef(samples[sl],expected_audio[sl])[0,1])
            assert corr>.99,(path.name,i,corr)
            correlations.append(corr)
        subprocess.run(['ffmpeg','-v','error','-i',str(path),'-f','null','-'],check=True,capture_output=True)
        audio_checks.append({'file':path.name,'peak_dbfs':peak,'cue_waveform_correlations':correlations})
    embedded=subprocess.check_output(['ffmpeg','-v','error','-i',str(narrated),'-map','0:s:0','-f','srt','-']).decode('utf-8')
    assert embedded.strip()==srt.strip()
    sheet=Image.new('RGB',(1440,636),'#F5EBD7')
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    for i,(index,label) in enumerate(((1740,'第一幕完整图 · 29 秒'),(1799,'第一幕结束 · 29.98 秒'),
                                    (1800,'第二幕开始 · 30 秒'),(1818,'第二幕起笔 · 30.3 秒'),
                                    (1920,'第二幕绘制 · 32 秒'),(3599,'完整视频结束 · 59.98 秒'))):
        x,y=(i%3)*480,(i//3)*318
        draw.text((x+10,y+10),label,font=font,fill='#34383C')
        sheet.paste(Image.fromarray(selected[index]).resize((480,270),Image.Resampling.LANCZOS),(x,y+48))
    sheet.save(REVIEW/'transition-contact-sheet.png')
    build_page(cues,vtt)
    for name,checksum in sources.items():
        assert digest(FOLDER/name)==checksum
    outputs={p.name:{'sha256':digest(p),'bytes':p.stat().st_size} for p in (silent,narrated,captioned,audio,srt_path,vtt_path)}
    receipt={'stage':7,'skill_commit':PIN,'merge_script_sha256':digest(merge_script),
             'merged':True,'scene_order':list(NAMES),'seconds':60,'cut_seconds':30,
             'input_sha256':sources,'inputs_unchanged':True,'outputs':outputs,
             'video_checks':video_checks,'audio_checks':audio_checks,'subtitle_cues':10,
             'embedded_subtitle_times_and_text_match':True,
             'subtitle_boundary_gap_ms':1,'subtitle_onsets_unchanged':True,
             'audio_method':'Decode approved AAC; keep exactly 30 seconds per scene; concatenate PCM; encode AAC once.',
             'page_sha256':digest(REVIEW/'index.html')}
    (REVIEW/'merge-validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    print('PASS: 60-second merge, three video editions, one audio timeline, 10 correctly offset subtitles.',flush=True)


if __name__=='__main__':
    main()
