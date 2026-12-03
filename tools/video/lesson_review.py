"""Build the content review, or an audited video review when evidence exists."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import date
from html import escape
from pathlib import Path

import current_loop_model
import loaded_divider_review as loaded
import open_divider_review as divider
import reference_ground_model as ground_model
import reference_ground_review as ground_review
import spec

ROOT=Path(__file__).resolve().parents[2]
LESSONS=ROOT/'tools/video/lessons'
SLUG='I-C00-L01-current-loop'
GROUND_SLUG='I-C00-L05-reference-ground'
CASES={'base':'原回路','swapped':'交换位置','both_doubled':'电阻加倍','open_switch':'断开开关'}
VOLTAGE_SLUG = 'I-C00-L02-series-drop'
VOLTAGE_CASES = {
    'base-ab': ('base', 'AB', '红 A／黑 B'),
    'base-bc': ('base', 'BC', '红 B／黑 C'),
    'base-ac': ('base', 'AC', '红 A／黑 C'),
    'base-ba': ('base', 'BA', '红 B／黑 A'),
    'larger-r2-bc': ('larger_r2', 'BC', 'R2 改为 9 kΩ · 量 B 对 C'),
}
VOLTAGE_VIEWS = {'wiring', 'current', 'r1', 'drops', 'walk', 'probe'}


def validate(source):
    path=ROOT/source['source_book']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=source['source_sha256']:
        raise ValueError('Book source changed; recheck facts before refreshing review')
    ledger=json.loads((ROOT/source['facts_file']).read_text(encoding='utf-8'))
    if ledger['slug']!=source['slug']:
        raise ValueError('Facts belong to a different lesson')
    voltage_lesson = source['slug'] == VOLTAGE_SLUG
    divider_lesson = source['slug'] == divider.SLUG
    loaded_lesson = source['slug'] == loaded.SLUG
    ground_lesson = source['slug'] == GROUND_SLUG
    if (voltage_lesson or divider_lesson or loaded_lesson) and ledger.get('source_sha256', {}).get(source['source_book']) != source['source_sha256']:
        raise ValueError('Fact ledger uses a different book snapshot')
    if loaded_lesson:
        known_cases, calculate = loaded.CASES, current_loop_model.loaded_divider_evidence
    elif divider_lesson:
        known_cases, calculate = divider.CASES, current_loop_model.open_divider_evidence
    elif voltage_lesson:
        known_cases, calculate = {'base', 'larger_r2'}, current_loop_model.voltage_drop_evidence
    elif source['slug'] == SLUG:
        known_cases, calculate = CASES, current_loop_model.evidence
    elif ground_lesson:
        known_cases, calculate = ground_model.cases(), ground_model.evidence
    else:
        raise ValueError('Unknown chapter lesson: ' + source['slug'])
    ids={f['id'] for f in ledger['facts']}
    if len(ids)!=len(ledger['facts']):
        raise ValueError('Duplicate fact IDs')
    used=set()
    for f in ledger['facts']:
        if not f['claim'] or not f['sources']:
            raise ValueError('Empty fact')
        for ref in f['sources']:
            if not ref.get('locator'):
                raise ValueError('Missing source locator')
            if 'path' in ref and not (ROOT/ref['path']).is_file():
                raise ValueError('Missing source: '+ref['path'])
    beats=[b for seg in source['segments'] for b in seg['beats']]
    if len({b['id'] for b in beats})!=len(beats):
        raise ValueError('Duplicate beat IDs')
    for b in beats:
        for fid in b['facts']:
            if fid not in ids:
                raise ValueError('Unknown fact '+fid)
            used.add(fid)
        if not b['vo'] or len(b['vo'])>260:
            raise ValueError('Narration too long/empty')
        if len(b['on_screen'])>2:
            raise ValueError('More than two main text groups')
        if b['model_case'] not in known_cases:
            raise ValueError('Unknown model case')
        if not b['landscape'] or not b['portrait']:
            raise ValueError('Missing aspect direction')
        if voltage_lesson:
            if b.get('view') not in VOLTAGE_VIEWS:
                raise ValueError('Unknown voltage diagram view: ' + b['id'])
            if b['view'] == 'probe':
                for key in ('probe', 'next_probe'):
                    if (key == 'probe' or key in b) and b.get(key) not in current_loop_model.PROBE_PAIRS:
                        raise ValueError('Unknown ordered probe pair: ' + b['id'])
            elif {'probe', 'next_probe', 'hide_probe'} & b.keys():
                raise ValueError('Probe state on a non-probe diagram: ' + b['id'])
        if divider_lesson:
            if b.get('view') not in divider.VIEWS or b.get('readout') not in divider.READOUTS:
                raise ValueError('Unknown divider diagram or readout: ' + b['id'])
            if b['view'] in {'load', 'meter-load'} and b['readout'] != 'none':
                raise ValueError('Open-circuit result on a loaded diagram: ' + b['id'])
        if loaded_lesson:
            if b.get('view') not in loaded.VIEWS or b.get('readout') not in loaded.READOUTS:
                raise ValueError('Unknown load diagram or readout: ' + b['id'])
            if b['model_case'] == 'open' and b['view'] == 'equivalent':
                raise ValueError('The parallel equivalent requires a connected load: ' + b['id'])
        if ground_lesson and b['view'] not in {
            'question', 'assumptions', 'nodes', 'equation', 'positive', 'negative',
            'compare', 'negative_reference', 'positive_reference', 'closed_loop',
            'check_reference', 'exercise', 'return_path', 'drop', 'layout',
            'check_loop', 'adc_question', 'adc_reveal', 'operating_point', 'saturation',
        }:
            raise ValueError('Unknown reference-ground diagram: ' + b['id'])
        if voltage_lesson or divider_lesson or loaded_lesson or ground_lesson:
            pause = b['pause_after_seconds_planned']
            if not isinstance(pause, (int, float)) or not 0 <= pause <= 10:
                raise ValueError('Invalid question hold: ' + b['id'])
    if used!=ids:
        raise ValueError('Unused facts: '+str(ids-used))
    recorded=json.loads((ROOT/source['model_evidence']).read_text(encoding='utf-8'))
    expected = calculate()
    if recorded!=expected:
        raise ValueError('Stale calculations')
    return ledger,beats


def text(x,y,value,size=23,color='#263b3d',anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>'


def circuit_parts(m, left, right, arrow_color='#176b73'):
    r1,r2=m['r1_ohm']/1000,m['r2_ohm']/1000
    lever='M100 80 L150 80' if m['closed'] else 'M100 80 L145 45'
    return [
        '<g fill="none" stroke="#176b73" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">',
        '<path d="M50 130 V80 H100 M150 80 H210 M290 80 H380 M460 80 H550 V240 H50 V190"/>',
        f'<path d="{lever}"/>',
        '<circle cx="100" cy="80" r="4" fill="#fffdf5"/><circle cx="150" cy="80" r="4" fill="#fffdf5"/>',
        '<circle cx="50" cy="160" r="30"/><rect x="210" y="64" width="80" height="32" rx="2"/><rect x="380" y="64" width="80" height="32" rx="2"/>',
        '<path d="M530 240 v15 m-14 0 h28 m-23 8 h18 m-13 8 h8"/>',
        f'<path d="M168 80 l-10 -6 m10 6 l-10 6 M492 240 l10 -6 m-10 6 l10 6" stroke="{arrow_color}"/>',
        '</g>',text(50,154,'+',21,anchor='middle'),text(50,177,'−',21,anchor='middle'),
        text(91,166,f'V1 · {m["supply_v"]:g} V',18),text(118,29,'S1',19),
        text(250,45,f'{left} · {r1:g} kΩ',22,anchor='middle'),text(420,45,f'{right} · {r2:g} kΩ',22,anchor='middle'),
        text(174,65,'A',18),text(332,65,'B',18),text(557,238,'C',18),text(531,301,'0 V参考',17,anchor='middle')]


def circuit(case,*,hide=False,focus='current'):
    m=current_loop_model.evidence()[case]
    left,right=('R2','R1') if case=='swapped' else ('R1','R2')
    current='?' if hide else f'{m["currents_ma"][0]:g} mA'
    vleft='?' if hide else f'{m["drops_v"][0]:g} V'
    vright='?' if hide else f'{m["drops_v"][1]:g} V'
    mid='?' if hide else f'{m["node_voltages_v"][1]:g} V'
    parts=['<svg viewBox="0 0 600 310" role="img" aria-label="带标号和计算读数的理想串联回路">',
        *circuit_parts(m, left, right)]
    for x,y,name in [(175,135,'P'),(340,135,'Q'),(310,220,'T')]:
        parts.append(text(x,y,f'{name}: {current}',22,'#9c5a2e',anchor='middle'))
    if focus in ('voltage','nodes','drops','formula','swap','recap','next'):
        parts += [text(250,181,f'＋ {vleft} −',22,anchor='middle'),text(430,181,f'＋ {vright} −',22,anchor='middle'),
            text(340,286,f'B对C：{mid}',22,anchor='middle')]
    if case=='open_switch':
        parts.append(text(125,110,'两端5 V',17,anchor='middle'))
    parts.append('</svg>')
    return ''.join(parts)


PROBE_NODES = {'A': (187, 80), 'B': (335, 80), 'C': (530, 240)}


def signed_reading(model, pair):
    return f'{model["probe_readings_v"][pair]:+g} V'.replace('-', '−')


def voltmeter(model, pair, hidden):
    paths = {
        'A': 'M187 80 V122 Q172 212 241 225 H{jack} V200',
        'B': 'M335 80 V110 Q436 114 414 174 Q407 214 367 215 H{jack} V200',
        'C': 'M530 240 Q480 229 441 233 H{jack} V200',
    }
    leads, tips = [], []
    for node, label, color, jack in zip(pair, ('红', '黑'), ('#a63836', '#27312f'), (279, 321), strict=False):
        x, y = PROBE_NODES[node]
        route = paths[node].format(jack=jack)
        leads.extend([f'<path d="{route}" fill="none" stroke="#fffdf5" stroke-width="7"/>',
                      f'<path d="{route}" fill="none" stroke="{color}" stroke-width="3.5"/>'])
        tips.extend([
            f'<circle cx="{x}" cy="{y}" r="6" fill="{color}" stroke="#fffdf5" stroke-width="2"/>',
            text(x - 10 if node == 'A' else x + 11, y - 10 if node == 'C' else y + 25,
                 label, 17, color, 'end' if node == 'A' else 'start'),
            f'<circle cx="{jack}" cy="200" r="4.5" fill="{color}"/>',
        ])
    return [
        *leads,
        '<rect x="229" y="119" width="142" height="87" rx="7" fill="#f2f3df" stroke="#176b73" stroke-width="2"/>',
        text(300, 139, '直流 V 档', 15, '#62736b', 'middle'),
        text(300, 168, '? V' if hidden else signed_reading(model, pair), 29, '#176b73', 'middle'),
        text(279, 191, 'V', 14, '#a63836', 'middle'),
        text(321, 191, 'COM', 14, '#27312f', 'middle'),
        *tips,
    ]


def voltage_circuit(model, view, *, pair=None, hidden=False):
    meter = f'；红 {pair[0]}、黑 {pair[1]}，' + ('待读数' if hidden else signed_reading(model, pair)) if pair else ''
    parts = [f'<svg viewBox="0 0 600 310" role="img" aria-label="串联回路，理想模型计算{meter}">',
             *circuit_parts(model, 'R1', 'R2', arrow_color='#b88032')]
    for x, y in PROBE_NODES.values():
        parts.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#176b73"/>')
    if view in {'current', 'r1', 'drops', 'walk', 'probe'} and not hidden:
        parts.append(text(293, 276, f'I = {model["currents_ma"][0]:g} mA', 23, '#8c501b', 'middle'))
    if view in {'r1', 'drops', 'walk'}:
        spans = [(187, 335)] if view == 'r1' else [(187, 335), (335, 530)]
        for (x1, x2), drop in zip(spans, model['drops_v'], strict=False):
            parts += [f'<path d="M{x1} 120 v13 H{x2} v-13" fill="none" stroke="#176b73" stroke-width="2.5"/>',
                      text((x1+x2)/2, 162, f'{drop:g} V', 28, '#176b73', 'middle')]
    if view == 'probe':
        parts += voltmeter(model, pair, hidden)
    return ''.join([*parts, '</svg>'])


def voltage_panel(beat, model):
    parts = []
    for i, line in enumerate(beat['on_screen']):
        for j, item in enumerate(spec.split_captions(line, max_chars=13)):
            parts.append(text(20, 43 + i*73 + j*28, item, 22))
    if beat['view'] == 'walk':
        xs = [43, 122, 202, 281]
        ys = [270 - 18*v for v in model['loop_steps_v']]
        staircase = f'M{xs[0]} {ys[0]:g}' + ''.join(
            f' H{(x0+x1)/2:g} V{y:g} H{x1}' for x0, x1, y in zip(xs, xs[1:], ys[1:], strict=False))
        parts.append(f'<path d="{staircase}" fill="none" stroke="#b88032" stroke-width="3"/>')
        for node, x, y, v in zip('CABC', xs, ys, model['loop_steps_v'], strict=False):
            parts += [f'<circle cx="{x}" cy="{y:g}" r="5" fill="#176b73"/>',
                      text(x, y-14, f'{v:g} V', 18, '#176b73', 'middle'),
                      text(x, 305, node, 18, '#263b3d', 'middle')]
        parts.append(text(165, 337, '沿回路依次比较节点电位', 17, '#62736b', 'middle'))
    else:
        parts.append(text(20, 227, '理想模型计算', 19, '#62736b'))
        if beat.get('pause_after_seconds_planned'):
            parts.append(text(20, 268, f'作答停顿 {beat["pause_after_seconds_planned"]} 秒', 19, '#8c501b'))
    return '<svg viewBox="0 0 330 350">' + ''.join(parts) + '</svg>'


def panel(beat):
    focus=beat['focus']
    lines=beat['on_screen']
    content=[]
    for i,line in enumerate(lines):
        # Break long Chinese lines without compressing the type.
        for j,part in enumerate(spec.split_captions(line,max_chars=12.5)):
            content.append(text(20,40+i*72+j*29,part,23))
    if focus in ('power','energy'):
        unit='mW' if focus=='power' else 'mJ'
        if focus=='energy':
            content.append(text(20,164,'计算窗口：1 s',18,'#62736b'))
        for i,(label,value) in enumerate([('电源',5),('R1',1),('R2',4)]):
            y=200+i*47
            content += [text(20,y,label,20),f'<rect x="78" y="{y-19}" width="{value*26}" height="24" fill="#b88032" rx="3"/>',text(221,y,f'{value} {unit}',17)]
    elif focus=='charge':
        content += [text(20,205,'假设：流入多、流出少',21),text(20,248,'净电荷会积累',25,'#9c5a2e'),text(20,295,'不能一直维持原稳态',21)]
    elif focus=='flow':
        content += [text(20,210,'通过一个截面',23),text(20,257,'1 mC ÷ 1 s',32,'#176b73'),text(20,307,'= 1 mA',32,'#176b73')]
    elif focus=='analogy':
        content += ['<path d="M48 215 H272 V302 H48 Z" fill="none" stroke="#176b73" stroke-width="10"/>',
            '<circle cx="48" cy="258" r="22" fill="#f6f0df" stroke="#176b73" stroke-width="3"/>',
            text(48,264,'泵',18,anchor='middle'),text(140,200,'闭环水路类比',20),
            '<path d="M160 215 l-12 -7 m12 7 l-12 7 M160 302 l12 -7 m-12 7 l12 7" stroke="#9c5a2e" fill="none" stroke-width="3"/>']
    elif focus in ('question','exercise'):
        content += [text(20,220,'先暂停，写下预测',25,'#176b73'),text(20,270,'答案在后续节拍揭晓',20)]
    else:
        m=current_loop_model.evidence()[beat['model_case']]
        params=f'{m["supply_v"]:g} V / {m["r1_ohm"]/1000:g} kΩ / {m["r2_ohm"]/1000:g} kΩ'
        content += [text(20,225,params,22,'#176b73'),text(20,267,'仅当前理想模型',20),text(20,307,'读数为计算，非实测',20)]
    return '<svg viewBox="0 0 330 350">'+''.join(content)+'</svg>'


def frame(beat,aspect,*,slug=SLUG):
    tall=aspect=='9x16'
    w,h=(540,960) if tall else (960,540)
    if slug == loaded.SLUG:
        model = current_loop_model.loaded_divider_evidence()[beat['model_case']]
        inner = loaded.circuit(model, beat['view'], beat['readout'], tall=tall)
        p = loaded.panel(beat, model)
    elif slug == divider.SLUG:
        model = current_loop_model.open_divider_evidence()[beat['model_case']]
        inner = divider.circuit(model, beat['view'], beat['readout'], node_voltages=beat['id']=='b14')
        p = divider.panel(beat, model)
    elif slug == VOLTAGE_SLUG:
        m = current_loop_model.voltage_drop_evidence()[beat['model_case']]
        inner = voltage_circuit(m, beat['view'], pair=beat.get('probe'), hidden=beat.get('hide_probe', False))
        p = voltage_panel(beat, m)
    elif slug == GROUND_SLUG:
        model = ground_model.cases()[beat['model_case']]
        inner = ground_review.circuit(model, beat['view'])
        p = ground_review.panel(beat, model)
    else:
        hide=beat.get('hide_readouts',False) or beat['focus'] in ('question','exercise')
        inner=circuit(beat['model_case'],hide=hide,focus=beat['focus'])
        p=panel(beat)
    if slug == loaded.SLUG and beat['view'] == 'compare':
        box = 'x="64" y="120" width="412" height="700"' if tall else 'x="66" y="106" width="828" height="352"'
        graphic = f'<svg {box}>{inner}</svg>'
    elif tall:
        graphic=f'<svg x="10" y="150" width="520" height="295">{inner}</svg><svg x="35" y="450" width="470" height="355">{p}</svg>'
    else:
        graphic=f'<svg x="8" y="125" width="585" height="330">{inner}</svg><svg x="610" y="115" width="330" height="350">{p}</svg>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{aspect}分镜示意" style="font-family:Microsoft YaHei,sans-serif">'
        f'<rect width="{w}" height="{h}" rx="12" fill="#fffdf5"/>'
        +text(30,45,f'小电讲电路 / 卷一 · 第0章 · 第{int(slug.split("-")[2][1:])}讲',19,'#62736b')
        +text(30,92,beat['title'],27 if tall else 31)
        +graphic+text(30,h-62,'内容审阅 · 示意构图',18,'#62736b')
        +text(30,h-28,'字幕区域：配音确认后按实测时间生成',17,'#62736b')+'</svg>')


def production_status(source,finished=None):
    if finished:
        seconds=finished['seconds']
        if publication := finished.get('publication'):
            status = (f'横版已在 B 站公开，位于「{publication["season_title"]}」'
                      f'合集「{publication["section_title"]}」第 {publication["collection_position"]} 位。')
        elif source.get('delivery', {}).get('publish_package'):
            status = '成片已确认，发布包已就绪。'
        else:
            status = '等待成片审阅。'
        return f'横竖版均通过技术检查，时长{int(seconds)//60}分{round(seconds)%60:02d}秒。{status}'
    if not source.get('approval',{}).get('topic',{}).get('confirmed'):
        return '按课单整理的选题与内容草案待审阅。尚未配音，未生成成片。'
    if not source.get('approval',{}).get('content',{}).get('confirmed'):
        return '选题已确认，内容待确认。尚未配音，未生成成片。'
    if not source.get('approval',{}).get('voice',{}).get('confirmed'):
        return '内容已确认。音色复核中，旧版录音不作为新版交付；未生成成片。'
    voice = source['delivery']['voice']
    if source['delivery'].get('timing') == 'recorded-kokoro-synthesis-alignment':
        seconds = source['delivery']['measured_seconds']
        count = sum(len(segment['beats']) for segment in source['segments'])
        return f'内容已确认，音色复核已确认：{voice}。{count}段新录音和字幕已生成，时间轴{seconds:.1f}秒；动画成片尚未生成。'
    return f'内容已确认，音色复核已确认：{voice}。新版录音与时序制作中，未生成成片。'


def verified_record(source,folder):
    """File existence alone must never promote an unfinished lesson."""
    path=folder/'review-record.json'
    if not path.exists():
        return None
    record=json.loads(path.read_text(encoding='utf-8'))
    if record.get('slug')!=source['slug'] or set(record.get('files',{}))!={'16x9','9x16'}:
        raise ValueError('Finished review requires both audited aspects')
    if record['source_sha256']!=hashlib.sha256((LESSONS/(source['slug']+'.json')).read_bytes()).hexdigest():
        raise ValueError('Finished review is stale: source changed')
    for aspect,item in record['files'].items():
        video=ROOT/item['path']
        digest=hashlib.sha256(video.read_bytes()).hexdigest()
        audit=json.loads((ROOT/item['audit']).read_text(encoding='utf-8'))
        if digest!=item['sha256'] or digest!=audit['video_sha256'] or audit['failures']:
            raise ValueError('Finished review is stale or failed: '+aspect)
    if receipt := source['delivery'].get('publication_receipt'):
        publication = json.loads((ROOT / receipt).read_text(encoding='utf-8'))
        if not publication['anonymous_access'] or publication['video_sha256'] != record['files']['16x9']['sha256']:
            raise ValueError('Publication receipt does not verify the reviewed video')
        record['publication'] = publication
    return record


def video_section(record):
    videos=[]
    for aspect,label in [('16x9','横版 · 1920 × 1080'),('9x16','竖版 · 1080 × 1920')]:
        item=record['files'][aspect]
        videos.append(f'<div><h3>{label}</h3><video id="video-{aspect}" controls playsinline preload="metadata" '
            f'poster="poster-{aspect}.jpg" src="{escape(item["url"],quote=True)}"></video>'
            f'<p><a href="{escape(item["url"],quote=True)}" download>下载{label[:2]} MP4</a></p></div>')
    jumps=''.join(f'<button type="button" data-time="{c["start"]:.3f}">{int(c["start"])//60:02d}:{int(c["start"])%60:02d} · {escape(c["title"])}</button>' for c in record['chapters'])
    loud=record['files']['16x9']['loudness']
    sheets=''.join(f'<a href="{escape(p,quote=True)}">审片格 {i+1}</a> ' for i,p in enumerate(record['contact_sheets']))
    return ('<article id="finished"><h2>完整成片 · 云健男声</h2>'
        '<p>画面中的读数由理想电路模型算出。遇到练习停顿，可以先写下自己的读数，再看推导。</p>'
        '<div class="films">'+''.join(videos)+'</div>'
        '<label for="review-aspect">跳转画幅</label><select id="review-aspect"><option value="16x9">横版</option><option value="9x16">竖版</option></select>'
        '<nav class="chapters" aria-label="章节跳转">'+jumps+'</nav>'
        '<details><summary>技术检查与逐拍抽帧</summary>'
        f'<p>两版均为30 fps，共{record["frames"]}帧；音频48 kHz。全片音画审计通过。'
        f'成片响度{loud["lufs"]:.2f} LUFS，真峰值{loud["true_peak_dbtp"]:.2f} dBTP。</p>'
        f'<p>{sheets}</p><p><a href="review-record.json">检查记录</a> · <a href="episode.srt">SRT字幕</a></p>'
        '<p>自动检查覆盖编码、时序与画面布局；整集听感和讲解节奏仍请以播放审阅为准。</p></details></article>')


def render(source,finished=None):
    ledger,beats=validate(source)
    voltage_lesson = source['slug'] == VOLTAGE_SLUG
    divider_lesson = source['slug'] == divider.SLUG
    loaded_lesson = source['slug'] == loaded.SLUG
    ground_lesson = source['slug'] == GROUND_SLUG
    solved = {}
    if loaded_lesson:
        labels = loaded.CASES
        models, solved, notes = loaded.exercise()
        intro = '目标 7–9 分钟，沿用云健男声、语速 1.0。表笔固定在 B、C，上臂、下臂和负载各记一笔电流。'
        example_title = '只动负载，先猜表头'
        example_intro = '选一种接法，先猜红 B 黑 C 的读数。揭开表头后，按图上的箭头分别算上臂、下臂和负载电流，再对答案。箭头标的是参考方向。'
        boundary = 'V1 为理想 12 V 直流源，R1、R2 各 10 kΩ。C 为 0 V，理想表红 B 黑 C。所有读数取开关动作前后各自的直流稳态。'
    elif divider_lesson:
        labels = divider.CASES
        models, solved, notes = divider.exercise()
        intro = '目标 7–9 分钟，沿用云健男声、语速 1.0。从两支表笔的位置推导空载分压式，然后试着改变阻值。'
        example_title = '先猜两个读数'
        example_intro = '选一对电阻，先写下回路电流和红 B 黑 C 的读数，再揭开表头。'
        boundary = '5 V 理想恒压源、闭合开关与线性电阻，C 为 0 V。数值练习均按输出开路计算。接上负载与真实表的两拍用来认支路。'
    elif voltage_lesson:
        calculated = current_loop_model.voltage_drop_evidence()
        labels = {key: label for key, (_, _, label) in VOLTAGE_CASES.items()}
        models = {key: voltage_circuit(calculated[case], 'probe', pair=pair)
                  for key, (case, pair, _) in VOLTAGE_CASES.items()}
        notes = {key: (f'{label}：{signed_reading(calculated[case], pair)}。'
                       f'回路电流 {calculated[case]["currents_ma"][0]:g} mA。')
                 for key, (case, pair, label) in VOLTAGE_CASES.items()}
        minimum, maximum = source['delivery'].get('target_minutes', [7, 9])
        intro = (f'目标 {minimum}–{maximum} 分钟，沿用云健男声、语速 '
                 f'{source["delivery"].get("voice_rate", "1.0")}。先用同一回路算压降，再跟着表笔核对。')
        example_title = '同一回路，换一个表笔位置'
        example_intro = '比较跨 R1、跨 R2、跨整段和表笔对调，再只改 R2。图中表头显示理想模型计算值。'
        boundary = '理想直流稳态、线性电阻、闭合开关和理想导线。C 为 0 V 参考点，表头不引入额外电流。'
    elif ground_lesson:
        cases = ground_model.cases()
        labels = {
            'battery': '9 V 电池与表笔',
            'return': '回流铜箔压降',
            'adc': '12 位 ADC 刻度',
            'dc': '直流工作点检查',
        }
        views = {
            'battery': 'compare',
            'return': 'return_path',
            'adc': 'adc_question',
            'dc': 'operating_point',
        }
        models = {
            key: ground_review.circuit(cases[key], views[key])
            for key in labels
        }
        solved = {}
        notes = {
            'battery': '电压按红表笔所在点减黑表笔所在点。',
            'return': '0.1 Ω 与 1 A 是教学示意，不是实测板级参数。',
            'adc': '0.1 V 只有进入信号相对 ADC 参考的差值时，才等效为输入偏移。',
            'dc': '电容开路、电感短路只适用于理想直流稳态。',
        }
        minimum, maximum = source['delivery'].get('target_minutes', [9, 11])
        intro = (
            f'目标 {minimum}–{maximum} 分钟，沿用云健男声和语速 '
            f'{source["delivery"].get("voice_rate", "1.0")}。从表笔正负号推到参考地和真实回流路径。'
        )
        example_title = '表笔、参考点和回流路径'
        example_intro = '切换左侧主题查看各组示意图。9 V 和 ADC 数字均为可复算的理想算例，铜箔压降也明确标为教学示意。'
        boundary = (
            '电池、表、ADC 与放大器图形均为教学示意，不代表硬件实测。'
            '回流阻抗取例题值 0.1 Ω、1 A。单点汇接是书稿给出的设计例子，'
            '实际布局按回流路径、频率和器件要求确定，不能仅凭地符号推断。'
        )
    else:
        labels = CASES
        models = {key:circuit(key,focus='drops') for key in CASES}
        notes = {
            'base': '原回路：R1为1 kΩ，R2为4 kΩ；三处电流为1 mA。',
            'swapped': '交换的是元件位置：R2仍为4 kΩ，R1仍为1 kΩ；中点电压变为1 V。',
            'both_doubled': '电阻改为2 kΩ和8 kΩ；电流减半，压降仍为1 V和4 V。',
            'open_switch': '只显示断开后的理想直流稳态：电流为0，开关两端仍有5 V。',
        }
        intro = '目标7–9分钟，按云健录音的实测时长安排节拍。只覆盖回路与电流直觉，第0章其他知识另设连续精讲。'
        example_title = '先自己改一次电路'
        example_intro = '切换同一理想模型的条件，分别观察三处电流、两段压降和中点电压。这里展示计算结果。'
        boundary = '理想电源、导线、开关和线性电阻；直流稳态。粒子只表示约定方向与流量。模型观察窗不冒充仪表实测，功率条不表示温度。'
    first_case = next(iter(labels))
    choices=''.join(f'<button type="button" data-case="{key}">{escape(label)}</button>' for key,label in labels.items())
    options=''.join(f'<option value="{i}">{b["id"]} · {escape(b["title"])}</option>' for i,b in enumerate(beats))
    data=[{**b,'wide':frame(b,'16x9',slug=source['slug']),
           'tall':frame(b,'9x16',slug=source['slug'])} for b in beats]
    fact_rows=''.join(
        f'<li id="{f["id"]}"><strong>{f["id"]}</strong> {escape(f["claim"])}'
        + (f'<br><small>{escape("；".join(ref.get("path", ref.get("url", "")) + " · " + ref["locator"] for ref in f["sources"]))}</small>'
           if voltage_lesson or divider_lesson or loaded_lesson or ground_lesson else '') + '</li>'
        for f in ledger['facts'])
    transcripts=''.join(f'<h3>{escape(s["title"])}</h3>'+''.join(
        f'<p><strong>{b["id"]} · {escape(b["title"])}</strong><br>{escape(b["vo"])}</p>' for b in s['beats']) for s in source['segments'])
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · 小电讲电路内容审阅</title><style>
*{box-sizing:border-box}body{margin:0;background:#ebe6da;color:#263b3d;font:17px/1.85 "Microsoft YaHei",sans-serif}main{max-width:1260px;margin:auto;padding:30px 24px}h1{font-size:34px;line-height:1.4}h2{font-size:24px}h3{font-size:20px}article{background:#fffdf5;border-radius:12px;margin:24px 0;padding:25px}a{color:#176b73}button,select{font:inherit;border:1px solid #b5c2b7;background:#fffdf5;color:#176b73;border-radius:6px;padding:8px 12px;cursor:pointer;margin:3px;max-width:100%}button[aria-pressed=true]{background:#176b73;color:white}#model>svg,.dual>div>svg{width:100%;height:auto;display:block}.dual{display:grid;grid-template-columns:minmax(0,1fr) 28%;gap:16px;align-items:start}.dual>div{min-width:0}#model{max-width:850px}.label{color:#62736b}.voice{font-size:20px;border-left:3px solid #b88032;padding:14px 20px;background:#f3efdf}.directions{display:grid;grid-template-columns:1fr 1fr;gap:20px}details{margin-top:18px}li{margin:14px 0}#facts li{scroll-margin-top:18px;overflow-wrap:anywhere}code{overflow-wrap:anywhere}.review-note{border-bottom:2px solid #176b73;padding-bottom:22px}.links{overflow-wrap:anywhere}@media(max-width:700px){main{padding:16px 12px}h1{font-size:27px}article{padding:16px}.dual,.directions{grid-template-columns:1fr}.dual>div:last-child{width:90%;margin:auto}.voice{font-size:18px;padding:10px}select{width:100%;margin-inline:0}}
</style><main><header class="review-note"><p class="label">小电讲电路 / __LESSON__ / __DATE__</p><h1>__TITLE__</h1><p><strong>__STATUS__</strong>本页包含完整旁白、事实和横竖版构图；图中为构图示意。</p><p>__INTRO__</p><p class="links">__LINKS__</p></header>
<article><h2>__EXAMPLE_TITLE__</h2><p>__EXAMPLE_INTRO__</p><div id="cases">__CASES__</div>__REVEAL_CONTROLS__<div id="model">__MODEL__</div>__METER_OUTPUT__<p id="case-note" aria-live="polite">__CASE_NOTE__</p></article>
<article><h2>逐拍对照旁白与画面</h2><p>这是一组构图示意。笔写、仪表变化、推近和转场按下方导演说明制作，配音确认后再排真实时序。</p><label for="beat">选择节拍</label><select id="beat">__OPTIONS__</select><div><button id="prev" type="button">上一拍</button><button id="next" type="button">下一拍</button></div><div class="dual"><div id="wide">__WIDE__</div><div id="tall">__TALL__</div></div><p id="voice" class="voice">__VOICE__</p><div class="directions"><p><strong>横版动作</strong><br><span id="landscape">__LANDSCAPE__</span></p><p><strong>竖版动作</strong><br><span id="portrait">__PORTRAIT__</span></p></div><p id="refs"></p></article>
<article><h2>完整旁白</h2><details><summary>展开全部__BEAT_COUNT__拍</summary>__TRANSCRIPTS__</details></article>
<article id="facts"><h2>本讲事实与模型边界</h2><p>__BOUNDARY__</p><ol>__FACTS__</ol></article>
<script>
const beats=__DATA__;
const models=__MODELS__;
const notes=__NOTES__;
const firstCase=Object.keys(models)[0];
const sel=document.querySelector('#beat');
function show(){
  const b=beats[+sel.value];
  for(const k of ['wide','tall']) document.getElementById(k).innerHTML=b[k];
  for(const k of ['landscape','portrait']) document.getElementById(k).textContent=b[k];
  document.getElementById('voice').textContent=b.vo;
  const refs=document.getElementById('refs');
  refs.replaceChildren('事实：');
  b.facts.forEach((id,i)=>{
    const a=document.createElement('a');
    a.href='#'+id;
    a.textContent=id;
    refs.append(i?' / ':'',a);
  });
  refs.append('；计划答题停顿：'+b.pause_after_seconds_planned+'秒；构图示意不代表录音时序。');
  document.getElementById('prev').disabled=+sel.value===0;
  document.getElementById('next').disabled=+sel.value===beats.length-1;
}
sel.addEventListener('change',show);
for(const [id,d] of [['prev',-1],['next',1]]) document.getElementById(id).addEventListener('click',()=>{
  sel.value=Math.max(0,Math.min(beats.length-1,+sel.value+d));
  show();
});
const solved=__SOLVED__;
const reveal=document.getElementById('reveal');
const currents=document.getElementById('show-currents');
let activeCase=firstCase, revealed=false, currentsRevealed=false;
const caseButtons=document.querySelectorAll('[data-case]');
function setModel(){
  document.getElementById('model').innerHTML=(revealed?solved:models)[activeCase];
  const showNotes=!reveal || (revealed && (!currents || currentsRevealed));
  const note=document.getElementById('case-note');
  if(currents){
    const meter=document.getElementById('case-voltage');
    meter.textContent=revealed?document.querySelector('#model svg').getAttribute('aria-label'):'';
    note.replaceChildren();
    if(showNotes)for(const branch of notes[activeCase]){
      const item=document.createElement('span');
      item.textContent=branch;
      note.append(item);
    }
  }else{
    note.textContent=showNotes?notes[activeCase]:'';
  }
  if(reveal){
    const target=currents?'表头':'读数';
    reveal.textContent=(revealed?'遮住':'揭开')+target;
    reveal.setAttribute('aria-pressed',String(revealed));
  }
  if(currents){
    currents.hidden=!revealed;
    currents.textContent=currentsRevealed?'遮住电流':'核对三路电流';
    currents.setAttribute('aria-pressed',String(currentsRevealed));
  }
}
if(reveal)reveal.addEventListener('click',()=>{revealed=!revealed;currentsRevealed=false;setModel()});
if(currents)currents.addEventListener('click',()=>{currentsRevealed=!currentsRevealed;setModel()});
caseButtons.forEach(b=>{
  b.setAttribute('aria-pressed',b.dataset.case===firstCase);
  b.addEventListener('click',()=>{
    activeCase=b.dataset.case;revealed=false;currentsRevealed=false;setModel();
    caseButtons.forEach(x=>x.setAttribute('aria-pressed',x===b));
  });
});
show();
</script></main></html>'''
    reveal_controls = ''
    if loaded_lesson:
        reveal_controls = ('<button id="reveal" type="button" aria-pressed="false" aria-controls="model">揭开表头</button>'
                           '<button id="show-currents" type="button" aria-pressed="false" aria-controls="case-note" hidden>核对三路电流</button>')
        html=html.replace('<article><h2>完整旁白',loaded.ink_player()+'<article><h2>完整旁白',1)
        html=html.replace('</style>', '#case-voltage{display:block;color:#176b73;font-weight:600;margin-top:12px}'
                          '#case-voltage:empty,#case-note:empty{margin:0}#case-note{display:flex;flex-wrap:wrap;gap:0 26px}'
                          '#case-note span{white-space:nowrap}#case-note span:nth-child(4){flex-basis:100%;white-space:normal;font-size:.93em}'
                          '@media(max-width:700px){#case-note{display:grid;gap:0}}</style>')
    elif divider_lesson:
        reveal_controls = '<button id="reveal" type="button" aria-pressed="false" aria-controls="model case-note">揭开读数</button>'
        import open_divider_ink
        html=html.replace('<article><h2>完整旁白',open_divider_ink.player()+'<article><h2>完整旁白',1)
    meter_output = '<output id="case-voltage" aria-live="polite"></output>' if loaded_lesson else ''
    values={'CASES':choices,'REVEAL_CONTROLS':reveal_controls,'METER_OUTPUT':meter_output,'MODEL':models[first_case],'CASE_NOTE':'' if solved else escape(notes[first_case]),
        'SOLVED':json.dumps(solved,ensure_ascii=False).replace('<',r'\u003c'),
        'NOTES':json.dumps(notes,ensure_ascii=False).replace('<',r'\u003c'),
        'OPTIONS':options,'WIDE':data[0]['wide'],'TALL':data[0]['tall'],
        'TITLE':escape(source['title']),'LESSON':f'卷一第0章第{source["collection_position"]["lesson"]}讲',
        'DATE':escape(source['delivery'].get('review_date','2026-12-01')),'INTRO':intro,
        'EXAMPLE_TITLE':example_title,'EXAMPLE_INTRO':example_intro,'BOUNDARY':boundary,'BEAT_COUNT':str(len(beats)),
        'VOICE':escape(beats[0]['vo']),'LANDSCAPE':escape(beats[0]['landscape']),'PORTRAIT':escape(beats[0]['portrait']),
        'TRANSCRIPTS':transcripts,'FACTS':fact_rows,'DATA':json.dumps(data,ensure_ascii=False).replace('<','\\u003c'),
        'MODELS':json.dumps(models,ensure_ascii=False).replace('<','\\u003c')}
    for key,value in values.items():
        html=html.replace('__'+key+'__',value)
    html=html.replace('__STATUS__',escape(production_status(source,finished)))
    if voltage_lesson or divider_lesson or loaded_lesson:
        html=html.replace('</style>',
            'main>article{margin:0;padding:22px 0;border-radius:0;background:none;border-top:1px solid #cad4ca}'
            'header+article{border-top:0}#model{background:#fffdf5;border:1px solid #cad4ca;border-radius:8px}</style>')
    if (source.get('approval',{}).get('content',{}).get('confirmed')
            and source.get('delivery',{}).get('timing') == 'recorded-kokoro-synthesis-alignment'):
        voice_label=escape(source['delivery'].get('voice_label',source['delivery']['voice']))
        audio_file=escape(source['delivery'].get('narration_review_file','narration-xiaoxiao.wav'),quote=True)
        html=html.replace('</header>',f'</header><article><h2>{voice_label} · 完整旁白</h2>'
            f'<audio controls preload="metadata" style="width:100%" src="{audio_file}"></audio>'
            '<p>仅旁白，包含作答停顿，方便单独判断听感。<a href="episode.srt">下载新录音字幕</a></p></article>')
    if finished:
        html=html.replace('</header>','</header>'+video_section(finished),1)
        html=html.replace('本页包含完整旁白、事实和横竖版构图；图中为构图示意。','先播放成片；下方保留计算模型、批准的分镜和事实来源，方便逐项核对。')
        seconds = finished['seconds']
        measured = f'本讲约{int(seconds)//60}分{round(seconds)%60:02d}秒，按云健录音的实测时长安排字幕与动作。'
        html=html.replace(intro, measured)
        html=html.replace('这是一组构图示意。笔写、仪表变化、推近和转场按下方导演说明制作，配音确认后再排真实时序。','以下保留批准的构图示意。实际笔绘、仪表变化、推近与转场请以上方成片为准。')
        html=html.replace('字幕区域：配音确认后按实测时间生成','原批准分镜 · 实际字幕见上方视频')
        html=html.replace('小电讲电路内容审阅','小电讲电路 · 云健男声成片审阅')
        html=html.replace('</style>','video{width:100%;max-height:75vh;background:#0d1117;border-radius:8px}.films{display:grid;grid-template-columns:minmax(0,1fr) 27%;gap:22px}.films>div{min-width:0}.chapters{margin:18px 0}.chapters button{text-align:left}@media(max-width:700px){.films{grid-template-columns:1fr}.films video{max-height:70vh}}</style>')
        html=html.replace('</script></main>',"const media=[...document.querySelectorAll('video,audio')];media.forEach(el=>el.addEventListener('play',()=>media.forEach(other=>{if(other!==el)other.pause()})));document.querySelectorAll('[data-time]').forEach(button=>button.addEventListener('click',()=>{const v=document.getElementById('video-'+document.getElementById('review-aspect').value);v.currentTime=Number(button.dataset.time);v.play().catch(()=>{});v.scrollIntoView({block:'center',behavior:'smooth'})}));</script></main>")
    return html.replace('已确认女声','已确认音色')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--slug',default=SLUG)
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    path=LESSONS/(args.slug+'.json')
    source=json.loads(path.read_text(encoding='utf-8'))
    ledger,beats=validate(source)
    finished=None
    if not args.check:
        reviewed = date.fromisoformat(source['delivery'].get('review_date', '2026-12-01'))
        out=ROOT/'media/video/review'/f'{args.slug}-{reviewed:%Y%m%d}'
        out.mkdir(parents=True,exist_ok=True)
        links=[]
        for suffix,label in [('.STORYBOARD.md','旁白与分镜'),('.FACTS.json','事实来源'),('.CALCULATIONS.json','可复算数值'),('.SPEC.md','导演规格')]:
            target=LESSONS/(args.slug+suffix)
            links.append(f'<a href="{os.path.relpath(target,out).replace(chr(92),chr(47))}">{label}</a>')
        if args.slug in {divider.SLUG,loaded.SLUG,GROUND_SLUG}:
            if (out/'audio-checks.json').is_file() and (out/'episode-audio.m4a').is_file():
                links.append('<a href="episode-audio.m4a">听配乐版音频</a>')
            for aspect, label in [('16x9','横版封面'),('9x16','竖版封面')]:
                name=f'cover-{aspect}.jpg'
                if (out/name).is_file():
                    links.append(f'<a href="{name}">{label}</a>')
        if args.slug == loaded.SLUG and (out/'lab/spice-checks.json').is_file():
            for name, label in [('spice-checks.json','ngspice 计算结果'),('divider-open.cir','空载网表'),
                                ('divider-loaded_10k.cir','10 kΩ 网表'),('divider-loaded_100k.cir','100 kΩ 网表')]:
                links.append(f'<a href="lab/{name}">{label}</a>')
        if package := source.get('delivery', {}).get('publish_package'):
            path = ROOT / package
            for target, label in [(path.with_suffix('.zip'), '发布包 ZIP'),
                                  (path / 'cover-16x9.jpg', 'B 站封面')]:
                href = os.path.relpath(target, out).replace('\\', '/')
                links.append(f'<a href="{escape(href, quote=True)}">{label}</a>')
        finished=verified_record(source,out)
        if finished and (publication := finished.get('publication')):
            url = escape(publication['url'], quote=True)
            links.insert(0, f'<a href="{url}">在 B 站观看 {escape(publication["bvid"])}</a>')
        (out/'index.html').write_text(render(source,finished).replace('__LINKS__',' · '.join(links)),encoding='utf-8')
        rows=['# '+source['title'],'',production_status(source,finished),'']
        for seg in source['segments']:
            rows+=['## '+seg['title'],'']
            for b in seg['beats']:
                rows+=['### '+b['id']+' · '+b['title'],'',b['vo'],'',
                    '- 横版：'+b['landscape'],'- 竖版：'+b['portrait'],'- 屏幕：'+'；'.join(b['on_screen']),
                    '- 事实：'+'、'.join(b['facts'])+f'；计划停顿{b["pause_after_seconds_planned"]}秒。','']
        (LESSONS/(args.slug+'.STORYBOARD.md')).write_text('\n'.join(rows)+'\n',encoding='utf-8')
        print(out/'index.html')
    print(json.dumps({'beats':len(beats),'facts':len(ledger['facts']),
        'voice_characters':sum(len(b['vo']) for b in beats),'status':production_status(source,finished)},ensure_ascii=False))


if __name__=='__main__':
    main()
