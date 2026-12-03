"""Audition cached Mandarin male stock voices against approved episode narration."""
from __future__ import annotations

import hashlib
from html import escape
import shutil

import assemble
import common
import kokoro_voice
from original_voice_review import matched
import spec

SOURCE = common.ROOT / 'tools/video/revisions/stock-male-audition.json'


def build():
    source = common.load_json(SOURCE)
    folder = common.MEDIA / 'review' / source['review_folder']
    folder.mkdir(parents=True, exist_ok=True)
    beats = list(spec.beats(spec.load_spec(source['source_episode'])))
    rows = []
    for clip in source['clips']:
        beat = beats[clip['beat_index']][1]
        text = beat['vo']
        samples = []
        for voice in source['voices']:
            key = common.voice_cache_key(text, voice['id'], source['speed'], 'kokoro')
            cached = common.TTS / (key + '.wav')
            cached.parent.mkdir(parents=True, exist_ok=True)
            if not kokoro_voice.cache_valid(cached, text):
                print('Recording', voice['id'], clip['id'], flush=True)
                kokoro_voice.synth(text, voice['id'], source['speed'], cached)
            raw = folder / f'{voice["id"]}-{clip["id"]}-raw.wav'
            shutil.copy2(cached, raw)
            timing = common.load_json(cached.with_suffix('.timing.json'))
            if timing['voice'] != voice['id'] or timing['speed'] != float(source['speed']):
                raise ValueError('Cached voice or speed differs from audition')
            shutil.copy2(cached.with_suffix('.timing.json'), raw.with_suffix('.timing.json'))
            result = matched(raw, f'{voice["id"]}-{clip["id"]}', folder, target_lufs=-27)
            result.update(voice=voice['id'], label=voice['label'], cache_key=key,
                          timing_file=raw.with_suffix('.timing.json').name,
                          voice_sha256=kokoro_voice.cache_identity(voice['id'])[1])
            if result['output']['clipped_samples']:
                raise ValueError('Audition clipping')
            samples.append(result)
            print(voice['id'], clip['id'], round(result['output']['seconds'], 2),
                  result['output_loudness'], flush=True)
        rows.append(dict(clip, text=text, samples=samples))

    # Use the same previous female narrator as a single opening reference.
    old_beat = spec.timeline(source['source_episode'])['beats'][0]
    old = assemble.voice_path(old_beat, 'kokoro')
    old_copy = folder / 'xiaoxiao-opening-raw.wav'
    shutil.copy2(old, old_copy)
    reference = matched(old_copy, 'xiaoxiao-opening', folder, target_lufs=-27)
    reference.update(label='原版小晓 · 开场对照', voice='zf_xiaoxiao')
    report = {
        'source_episode': source['source_episode'], 'source_spec_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'engine': 'kokoro', 'model_revision': kokoro_voice.MODEL_REVISION,
        'model_sha256': kokoro_voice.MODEL_SHA256, 'offline': True, 'cloning': False,
        'processing': 'Linear gain only, target -27 LUFS and true peak <= -3 dBTP; the common target accommodates Yunxi numeric narration crest factor without compression. No music, EQ, pitch shift or time stretch.',
        'voice_selection': source.get('selected_voice'),
        'voice_approval': source.get('voice_approval'), 'clips': rows, 'reference': reference,
        'subjective_quality': 'Naturalness and pronunciation require listening; sample checks alone do not establish them.'
    }
    common.save_json(folder / 'audio-check.json', report)
    common.save_json(folder / 'audition-spec.json', source)

    def player(row):
        return f'''<div class="voice"><h3>{escape(row['label'])}</h3>
<audio controls preload="metadata" src="{row['file']}"></audio>
<p class="small">{row['output']['seconds']:.1f} 秒 · <a href="{row['file']}">单独打开音频</a></p></div>'''

    cards = []
    for row in rows:
        cards.append(f'''<section id="{row['id']}"><h2>{escape(row['label'])}</h2>
<p>{escape(row['listen_for'])}</p><div class="voices">{''.join(player(s) for s in row['samples'])}</div>
<details><summary>查看这段旁白</summary><p>{escape(row['text'])}</p></details></section>''')
    selection = '<p><strong>已选定男声 B · 云健。</strong></p>' if source.get('selected_voice') == 'zm_yunjian' else ''
    ready = (folder.parent/'m04-precharge-gate-yunjian-20261201/review-record.json').is_file()
    production = ('整集审阅版已完成，<a href="../m04-precharge-gate-yunjian-20261201/index.html">打开横竖成片</a>。'
                  if ready else '整集男声尚未重录。')
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>小电讲电路 · 现成男声试听</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f0e5;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}
main{max-width:1050px;margin:auto;padding:30px 20px 60px}h1{font-size:30px;line-height:1.45}h2{font-size:23px}h3{font-size:19px}
section{margin:26px 0;padding:22px;background:#fffdf5;border:1px solid #d6d0bf;border-radius:12px}
.voices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}.voice{min-width:0}audio{width:100%;display:block}
.small{color:#586b63;font-size:15px}a{color:#176b73}details{border-top:1px solid #e4dece;padding-top:14px}summary{cursor:pointer}
@media(max-width:600px){.voices{grid-template-columns:1fr}main{padding:20px 14px 45px}section{padding:16px}h1{font-size:26px}}
</style><main><p class="small">小电讲电路 · 配音试听</p><h1>选一个能耐心讲清电路的男声</h1>
<p>两款现成男声读同一段话，音量已调到相近水平。先听开场，再听元件标号和数值；播放一条时，其他音频会自动暂停。</p>
<p>本次为纯人声试听。选定声音后，再与笔绘、字幕和背景音乐合成。</p>
''' + selection + ''.join(cards) + '<section><h2>与原版比较</h2>' + player(reference) + '''</section>
<p class="small">''' + production + '''自然度和吐字请以实际听感为准。</p>
<p><a href="audio-check.json">音频检查记录</a> · <a href="audition-spec.json">试听配置</a></p></main>
<script>const players=[...document.querySelectorAll('audio')];players.forEach(a=>a.addEventListener('play',()=>players.forEach(b=>{if(a!==b)b.pause()})));</script></html>'''
    (folder / 'index.html').write_text(page, encoding='utf-8')
    print(folder / 'index.html', flush=True)


if __name__ == '__main__':
    build()
