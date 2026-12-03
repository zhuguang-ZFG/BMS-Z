"""Generate the two-volume teaching backlog from the book manifests, never completion claims."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'book'))
import references  # noqa: E402 -- repository script path

LEDGER=ROOT/'curriculum/video-collection.json'
OUTLINE=ROOT/'tools/video/COLLECTION.md'


def sections(path,number,volume):
    # Strip fenced code: source examples can themselves contain Markdown headings.
    text=path.read_text(encoding='utf-8')
    clean=re.sub(r'^```[^\n]*\n.*?^```\s*$', '',text,flags=re.M|re.S)
    level='###' if volume=='I' else '##'
    pattern=rf'^{level}\s+({number}\.\d+)(?![\d.])\s+(.+)$'
    return [{'number':n,'title':re.sub(r'<[^>]+>','',t).strip(),
             'source_heading':f'{n} {t.strip()}',
             'status':'source-inventory'} for n,t in re.findall(pattern,clean,re.M)]


def build():
    root=json.loads((ROOT/'book/manifest.json').read_text(encoding='utf-8'))
    chapters=list(references.load_chapters().values())
    result={'schema':1,'title':root['title']+' · 从入门到精通逐章精讲',
            'owner':'小电讲电路','policy':{
                'hierarchy':['volume','chapter','lesson','practice'],
                'progression':['建立直觉','理解机制','手算例题','观察验证','排查反例','独立练习'],
                'lesson_minutes_target':[6,12],
                'derivation_lab_minutes_target':[10,18],
                'duration_policy':'按知识密度拆讲，不压缩配音或省略推导凑时长',
                'completion_policy':'章节全部核心节、例题、实验和练习完成并验收后才记精讲完成',
                'publishing_order':'卷一基础起步，按先修关系连续发布；既有专题作为章节补充',
                'existing_assets':'八集总课、旧动画和微课先标候选，复核后挂接，不自动视为新精讲完成',
                'reuse_gate':['书稿哈希','事实台账','字幕与配音','电路标号参数','音画质量','成片审阅']},
            'volumes':[],'existing_topic_candidates':[]}
    for v in root['volumes']:
        rows=sorted((c for c in chapters if c.volume==v['id'] and c.number.isdigit()),key=lambda c:int(c.number))
        volume={'id':v['id'],'title':v['title'],'manifest':v['manifest'],'chapters':[],'appendices':[]}
        for c in rows:
            slug=f'{c.volume}-C{int(c.number):02d}'
            sec=sections(c.source,c.number,c.volume)
            for entry in sec:
                entry['id']=slug+f'-S{int(entry["number"].split(".")[1]):02d}'
            source=c.source.read_text(encoding='utf-8')
            practice=[re.sub(r'<[^>]+>','',m).strip() for m in re.findall(r'^#{2,3}\s+(.+)$',source,re.M)
                      if any(k in m for k in ('跟做实验','翻车对照','练习','验收清单','自检','动手验证'))]
            volume['chapters'].append({'id':slug,'number':int(c.number),'title':c.short_title,
                'source':c.source.relative_to(ROOT).as_posix(),'source_sha256':hashlib.sha256(c.source.read_bytes()).hexdigest(),
                'previous_chapter':volume['chapters'][-1]['id'] if volume['chapters'] else ('I-C18' if v['id']=='II' else None),
                'status':'outline-pending','sections':sec,'practice_sources':practice,
                'production_stages':['章节导入与先修','按知识节拆分精讲','例题逐步演算','实验与故障对照','章末练习讲评'],
                'completed_lessons':[]})
        seen=set()
        for c in chapters:
            if c.volume==v['id'] and not c.number.isdigit():
                if c.number not in seen:
                    volume['appendices'].append({'id':c.number,'title':c.short_title,'sources':[],'status':'resource-planning'})
                    seen.add(c.number)
                next(a for a in volume['appendices'] if a['id']==c.number)['sources'].append(c.source.relative_to(ROOT).as_posix())
        if v['id']=='I':
            manifest=json.loads((ROOT/v['manifest']).read_text(encoding='utf-8'))
            for a in manifest['appendices']:
                label='附录 '+a['id']
                if label not in seen:
                    volume['appendices'].append({'id':label,'title':a['title'],
                        'sources':[f'analog/{a["data"]}'] if 'data' in a else [],
                        'status':'resource-planning'})
            volume['appendices'].sort(key=lambda a:a['id'])
        result['volumes'].append(volume)
    result['existing_topic_candidates']=[{
        'spec':'tools/video/microcourses/m04-precharge-gate.json','target':'II-C32-S04',
        'also_supports':['II-C32-S07'],'status':'published',
        'publication':{'platform':'bilibili','bvid':'BV1RK1YzjE5o','season_id':9695566,
            'section_id':10874842,'verified_at':'2026-12-01T06:40:57.621673+00:00',
            'receipt':'tools/video/lessons/m04-publication.json'},
        'boundary':'预充专题，仅支持第32章部分内容；不记整章或整卷完成'}]
    for lesson_path in sorted((ROOT/'tools/video/lessons').glob('I*-C*-L*-*.json')):
        if '.' in lesson_path.stem:
            continue
        lesson=json.loads(lesson_path.read_text(encoding='utf-8'))
        if lesson.get('kind') != 'chapter-lesson-authoring':
            continue
        position=lesson['collection_position']
        section=int(position['primary_sections'][0].rsplit('.', 1)[1])
        production={'id':lesson['lesson_id'],'slug':lesson['slug'],
            'title':lesson['title'],'primary_section':position['primary_sections'][0],
            'target':f'{position["volume"]}-C{position["chapter"]:02d}-S{section:02d}',
            'voice':lesson['delivery']['voice'],
            'status':lesson['delivery'].get('review_status','in-production'),
            'review':lesson['delivery'].get('review_path'),
            'package':lesson['delivery'].get('publish_package'),
            'seconds':lesson['delivery'].get('measured_seconds'),
            'finished_video_approved':lesson['approval']['finished_video']['confirmed']}
        if receipt := lesson['delivery'].get('publication_receipt'):
            published = json.loads((ROOT / receipt).read_text(encoding='utf-8'))
            production['publication'] = {**published, 'receipt': receipt}
        result.setdefault('lesson_productions', []).append(production)
    return result


def markdown(data):
    rows=['# '+data['title'],'',
        '账号：小电讲电路。按卷、章、知识点精讲和练习组织大合集。本文由两卷书稿目录生成；“待拆讲”表示已登记素材，不代表视频已经制作。','',
        '## 制作与观看顺序','',
        '先完成卷一基础，再逐步进入器件、拓扑、设计与调试；卷二沿电芯、测量、保护、模型、通信、验证与高压系统深入。每讲先复习必要概念，再解释机制、推导算例、验证变化，最后留可检查的练习。','',
        '常规精讲目标 6–12 分钟；推导与实验可用 10–18 分钟，复杂内容拆为连续多讲。小节数量是覆盖检查依据，不机械等同最终集数。','',
        '先完成“卷一第0章”：0.1水路与回路 → 0.2电压降与欧姆定律 → 0.3带载分压 → 0.4参考地 → 0.5分析习惯 → 0.6恒压/恒流 → 0.7量纲 → 0.8受控源 → 0.9功率能量 → 误区、实验与练习讲评。每讲按正文选取同一贯穿算例，不能只念标题。','',
        '章节完成须同时具备概念精讲、推导例题、验证或故障对照、练习讲评。原有八集概览、20集模拟电路动画和短专题登记为可复用素材，逐条核对后再挂接。','',
        '预充专题已发布：B站 `BV1RK1YzjE5o`，已加入“小电讲电路”合集（ID 9695566）。对应卷二第32章32.4节，兼顾32.7；先修为卷一RC、卷二第5章测量链与第7章保护反馈。只登记专题完成，不计整章精讲完成。','',
        '零基础主线已选定卷一第0章第1讲“电流经过电阻，会变少吗？”，目标7–9分钟，增强动效与横竖两版。最新确认音色为云健男声（`zm_yunjian`），语速1.0；27段录音与字幕已对齐，时间轴约8分31秒。选题与第0章排课见 [I-C00-L01.TOPICS.md](lessons/I-C00-L01.TOPICS.md)。','',
        '发布结构为大合集入口 → 卷内章节 → 各讲。平台能否提供对应层级需在投稿时核实；本地课单用固定编号 `I-C00-S01`，平台标题显示“卷一·第0章·第1讲”。','']
    replacement_path=ROOT/'tools/video/revisions/m04-replacement-status.json'
    if replacement_path.exists():
        replacement=json.loads(replacement_path.read_text(encoding='utf-8'))
        if replacement.get('replacement_live'):
            rows+=['云健版预充专题已完成同稿换源，保留原BV与合集。平台核验回执：`'+replacement['publication_receipt']+'`。','']
    for lesson in data.get('lesson_productions',[]):
        number = int(lesson['id'].rsplit('-L', 1)[1])
        if lesson['status']=='awaiting-content-review':
            rows += [f'第{number}讲《{lesson["title"]}》的算例和[旁白、分镜](lessons/{lesson["slug"]}.STORYBOARD.md)'
                     f'已完成，等待内容审阅。本地审阅页：`{lesson["review"]}`。','']
        elif lesson['status']=='awaiting-topic-and-content-review':
            rows += [f'第{number}讲《{lesson["title"]}》已按课单整理选题、事实、旁白和分镜，'
                     f'等待审阅。本地审阅页：`{lesson["review"]}`。','']
        elif lesson['status']=='narration-ready':
            rows += [f'第{number}讲《{lesson["title"]}》的云健旁白和中文字幕已完成。审阅页：`{lesson["review"]}`。','']
        elif lesson['status']=='awaiting-finished-video-review':
            rows += [f'第{number}讲横竖版成片已完成技术审计，等待整集审阅；尚未投稿。审阅页：`{lesson["review"]}`。','']
        elif lesson['status']=='ready-for-submission':
            rows += [f'第{number}讲成片已确认，B 站发布包已就绪，等待投稿。发布包 `{lesson["package"]}`。','']
        elif lesson['status']=='published':
            published = lesson['publication']
            rows += [f'第{number}讲横版已在 [B 站公开]({published["url"]})，排在「{published["season_title"]}」'
                     f'合集「{published["section_title"]}」第 {published["collection_position"]} 位。'
                     f'本讲对应书稿 {lesson["primary_section"]} 节。','']
    production_status = {'awaiting-topic-and-content-review':'选题与内容待审', 'awaiting-content-review':'内容待审',
                         'narration-ready':'旁白已录', 'awaiting-finished-video-review':'成片待审',
                         'ready-for-submission':'待投稿', 'published':'已发布'}
    section_lessons = {}
    for lesson in data.get('lesson_productions', []):
        status = production_status.get(lesson['status'])
        if status:
            number = int(lesson['id'].rsplit('-L', 1)[1])
            section_lessons.setdefault(lesson['target'], []).append((number, status))
    section_status = {
        target: '、'.join(f'第{number}讲{status}' for number, status in sorted(lessons))
        for target, lessons in section_lessons.items()
    }
    for v in data['volumes']:
        n=sum(len(c['sections']) for c in v['chapters'])
        rows += [f'## 卷{v["id"]} · {v["title"]}', '',f'{len(v["chapters"])} 章，已登记 {n} 个编号知识节；下表为素材清单，单讲制作进度见上方记录，整章尚未完成。','']
        for c in v['chapters']:
            rows += [f'### {c["id"]} · 第{c["number"]}章 {c["title"]}', '',
                     f'书稿：[{c["source"]}](../../{c["source"]}) · 状态：待拆讲。','',
                     '| 课单定位 | 知识节 | 制作状态 |','|---|---|---|']
            rows += [f'| {s["id"]} | {s["number"]} {s["title"].replace("|","／")} | {section_status.get(s["id"],"待拆讲")} |'
                     for s in c['sections']]
            rows += ['', '练习/验证素材：'+('；'.join(c['practice_sources']) or '从本章习题与适用算例补充实验设计')+'。','']
        rows += ['### 附录与专题资源','']
        rows += [f'- {a["id"]}《{a["title"]}》：安排速查、工具或练习讲评，不用朗读目录替代精讲。' for a in v['appendices']]
        rows += ['']
    return '\n'.join(rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    data=build()
    encoded=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    document=markdown(data)
    if args.check:
        if not LEDGER.exists() or LEDGER.read_text(encoding='utf-8')!=encoded:
            raise SystemExit('Collection inventory is stale; regenerate after book changes')
        if not OUTLINE.exists() or OUTLINE.read_text(encoding='utf-8')!=document:
            raise SystemExit('Collection outline is stale')
    else:
        LEDGER.write_text(encoded,encoding='utf-8')
        OUTLINE.write_text(document,encoding='utf-8')
    print(json.dumps({v['id']:{'chapters':len(v['chapters']),'sections':sum(len(c['sections']) for c in v['chapters'])} for v in data['volumes']}))


if __name__=='__main__':
    main()
