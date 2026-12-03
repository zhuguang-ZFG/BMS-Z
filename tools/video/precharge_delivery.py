"""Bundle the approved precharge episode locally, with checksums; never upload."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import common
import publish
import spec

SLUG='m04-precharge-gate'
REVIEW=common.MEDIA/'review'/f'{SLUG}-20261201'
PACKAGE=publish.PUBLISH/f'{SLUG}-20261201'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approval',required=True,help='Exact user approval already received in this session')
    args=parser.parse_args()
    if (PACKAGE.with_name(PACKAGE.name+'-submission')/'upload-attempt.json').exists():
        raise RuntimeError('A submission attempt already exists; preserve the approved package and refresh precharge_review.py --finished instead')
    review=common.load_json(REVIEW/'finished-review.json')
    if not review or not args.approval.strip():
        raise RuntimeError('Reviewed video and explicit user approval are required')
    pack=publish.pack(SLUG)
    plate=pack['platforms']['bilibili']
    if plate['title_trimmed'] or plate['body_trimmed']:
        raise RuntimeError('Bilibili copy must fit without truncation')
    PACKAGE.mkdir(parents=True,exist_ok=True)
    approved={}
    for aspect in ('16x9','9x16'):
        source=common.OUT/f'{SLUG}-{aspect}.mp4'
        audit=review['audits'][aspect]
        if audit['failures'] or sha(source)!=audit['video_sha256']:
            raise RuntimeError(f'{aspect}: approved and audited video changed')
        approved[aspect]=sha(source)
        shutil.copy2(source,PACKAGE/source.name)
    covers={}
    for aspect in ('16x9','3x4'):
        source=REVIEW/f'cover-{aspect}.jpg'
        covers[aspect]=sha(source)
        shutil.copy2(source,PACKAGE/source.name)
    for name in ('episode.srt','episode.vtt','episode-huihui.mp3'):
        shutil.copy2(REVIEW/name,PACKAGE/name)
    (PACKAGE/'bilibili-title.txt').write_text(plate['title']+'\n',encoding='utf-8')
    (PACKAGE/'bilibili-description.txt').write_text(plate['body'],encoding='utf-8')
    (PACKAGE/'bilibili-tags.txt').write_text('，'.join(plate['tags'])+'\n',encoding='utf-8')
    (PACKAGE/'bilibili-chapters.txt').write_text(
        ''.join(f'{publish.ts(t)} {title}\n' for t,title in pack['chapters']),encoding='utf-8')
    common.save_json(PACKAGE/'collection-position.json',pack['collection_position'])
    common.save_json(PACKAGE/'quality-audit.json',review['audits'])
    shutil.copy2(common.ROOT/spec.load_spec(SLUG)['facts_file'],PACKAGE/'facts.json')
    approval={'confirmed_at':datetime.now(timezone.utc).isoformat(),'user_confirmation':args.approval,
        'video_sha256':approved,'cover_sha256':covers,'scope':'prepare-local-publishing-package',
        'uploaded':False}
    common.save_json(REVIEW/'approval.json',approval)
    common.save_json(PACKAGE/'approval.json',approval)
    (PACKAGE/'README.md').write_text(f'''# 小电讲电路 · 预充专题发布包

用户已确认成片与封面并同意准备发布包。此目录为本地交付，尚无本版投稿回执。

- B站横版：`{SLUG}-16x9.mp4`，1920×1080 / 30 fps / 190.1667秒。
- 竖版：`{SLUG}-9x16.mp4`，1080×1920 / 30 fps / 190.1667秒。
- 已审阅封面：`cover-16x9.jpg`、`cover-3x4.jpg`。
- 字幕：`episode.srt`、`episode.vtt`；视频内已烧录中文字幕。
- 女声试听：`episode-huihui.mp3`，与成片来自同一音轨。
- 投稿字段：`bilibili-title.txt`、`bilibili-description.txt`、`bilibili-tags.txt`、`bilibili-chapters.txt`。
- 合集：从模拟电路到BMS；卷二第32章预充专题，覆盖32.4并兼顾32.7。平台合集ID与分区在正式投稿时核实。
- 先修：卷一RC、卷二测量链及保护反馈。零基础主线仍从卷一第0章开始。
- 两卷51章、507个编号知识节是覆盖规划，不代表已经制成507集。
- 两画幅全片审计通过，均5705帧、−16.96 LUFS、−1.28 dBTP；详情见`quality-audit.json`。
- `approval.json`记录用户确认及对应成片、封面哈希；`manifest.json`记录本包文件校验值。

教学算例限定理想恒压源、空电容、无并联负载；400 V / 1 mF / 170 Ω。95%不等于单独合闸许可，40 V异常曲线不是产品阈值。
''',encoding='utf-8')
    files={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(PACKAGE.iterdir())
           if p.is_file() and p.name!='manifest.json'}
    common.save_json(PACKAGE/'manifest.json',{'slug':SLUG,'status':'ready-for-submission','uploaded':False,
        'collection_position':pack['collection_position'],'files':files})
    archive=PACKAGE.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for file in sorted(PACKAGE.iterdir()):
            if file.is_file():
                z.write(file,arcname=f'{PACKAGE.name}/{file.name}')
    with zipfile.ZipFile(archive) as z:
        if z.testzip():
            raise RuntimeError('Archive checksum failed')
        for name,record in files.items():
            if hashlib.sha256(z.read(f'{PACKAGE.name}/{name}')).hexdigest()!=record['sha256']:
                raise RuntimeError(f'Archive content changed: {name}')
    common.save_json(REVIEW/'delivery.json',{'package':common.rel(PACKAGE),'archive':common.rel(archive),
        'archive_sha256':sha(archive),'files':len(files)+1,'bytes':archive.stat().st_size,'uploaded':False})
    print(json.dumps({'package':str(PACKAGE),'archive':str(archive),'files':len(files)+1,
        'megabytes':round(archive.stat().st_size/1e6,1)},ensure_ascii=False))


if __name__=='__main__':
    main()
