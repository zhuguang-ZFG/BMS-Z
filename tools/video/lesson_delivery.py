"""Package an approved chapter lesson for a new Bilibili submission."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from datetime import date
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image

import common
import lesson_cover
import lesson_review
import publish
from bilibili_submission import validate_package

SLUG = lesson_review.SLUG
REVIEW = common.MEDIA / 'review' / f'{SLUG}-20261201'
PACKAGE = publish.PUBLISH / f'{REVIEW.name}-bilibili'
ARCHIVE = PACKAGE.with_suffix('.zip')
TARGET = {
    'name': '小电讲电路', 'mid': 409227896, 'season_id': 9695566,
    'section': '正片', 'section_id': 10874842, 'category': '知识 · 科学科普', 'tid': 201,
}


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def verify_archive(archive, manifest, package=PACKAGE):
    with ZipFile(archive) as zipped:
        prefix = package.name + '/'
        expected = {prefix + name for name in (*manifest['files'], 'manifest.json')}
        if set(zipped.namelist()) != expected or len(zipped.namelist()) != len(expected):
            raise ValueError('ZIP has missing or duplicate files')
        if json.loads(zipped.read(prefix + 'manifest.json')) != manifest:
            raise ValueError('ZIP manifest differs from the verified manifest')
        for name, entry in manifest['files'].items():
            with zipped.open(prefix + name) as file:
                if hashlib.file_digest(file, 'sha256').hexdigest() != entry['sha256']:
                    raise ValueError(f'ZIP content differs from the original: {name}')


def build(reply, slug=SLUG):
    source_path = lesson_review.LESSONS / f'{slug}.json'
    source = common.load_json(source_path)
    lesson_review.validate(source)
    review_date = date.fromisoformat(source['delivery'].get('review_date', '2026-12-02'))
    review = common.MEDIA / 'review' / f'{slug}-{review_date:%Y%m%d}'
    package = publish.PUBLISH / f'{review.name}-bilibili'
    archive = package.with_suffix('.zip')
    record = lesson_review.verified_record(source, review)
    if not record:
        raise ValueError('The audited review is missing')
    if package.exists() or archive.exists():
        manifest = validate_package(package)
        verify_archive(archive, manifest, package)
        if not source['approval']['finished_video']['confirmed']:
            raise ValueError('The package exists but the source approval has not been recorded')
        print(package)
        return
    if (package.with_name(package.name + '-submission') / 'upload-attempt.json').exists():
        raise ValueError('A submission attempt already exists; keep the original package')

    settings = publish.spec_mod.load_spec(slug)
    pack = publish.pack(slug)
    bili = pack['platforms']['bilibili']
    if bili['title_trimmed'] or bili['body_trimmed'] or len(set(bili['tags'])) != publish.BILI_TAGS_MAX:
        raise ValueError('Bilibili metadata is truncated or has duplicate tags')
    if pack['chapters'] != [(entry['start'], entry['title']) for entry in record['chapters']]:
        raise ValueError('Publish chapters differ from the audited review')
    if pack['duration'] != record['seconds'] or record['voice'] != 'zm_yunjian':
        raise ValueError('Publish package must match the approved duration and voice')
    srt = review / 'episode.srt'
    if sha(srt) != sha(common.EPISODES / slug / srt.name):
        raise ValueError('Review subtitle differs from the rendered subtitle source')

    video_shas = {key: item['sha256'] for key, item in record['files'].items()}
    approval = source['approval']['finished_video']
    if approval['confirmed']:
        if approval.get('video_sha256') != video_shas:
            raise ValueError('The recorded approval belongs to different videos')
    elif reply and reply.strip():
        approval = {
            'confirmed': True, 'user_reply': reply, 'recorded_at': datetime.now(timezone.utc).isoformat(),
            'scope': 'approved finished video; prepare local publishing package',
            'video_sha256': video_shas,
        }
    else:
        raise ValueError('Provide the user reply that approved this finished lesson')
    chapters = ''.join(f'{publish.ts(time)} {title}\n' for time, title in pack['chapters'])
    lesson_no = int(source['collection_position']['lesson'])
    sections = '、'.join(source['collection_position']['primary_sections'])
    duration = record['seconds']
    next_lesson = settings.get('cta', '继续下一讲。')
    position = {**pack['collection_position'], 'bilibili': TARGET,
                'order': (f'卷一第0章第{lesson_no}讲，排在上一讲之后' if lesson_no > 1
                          else '卷一主线第一讲，排在专题补充之前')}
    stage = publish.PUBLISH / f'.package-{uuid4().hex}'
    stage.mkdir(parents=True)
    # Windows temp directories have a private ACL that can follow a renamed output.
    try:
        folder = stage / package.name
        folder.mkdir()
        audits = {}
        covers = {}
        for aspect, entry in record['files'].items():
            video = common.ROOT / entry['path']
            dst = folder / video.name
            shutil.copy2(video, dst)
            audits[aspect] = common.load_json(common.ROOT / entry['audit'])
            if sha(dst) != approval['video_sha256'][aspect]:
                raise ValueError(f'Packaged {aspect} video differs from the approved version')
            cover, layout = lesson_cover.render(publish.SIZES[aspect], settings)
            if issues := lesson_cover.issues(cover, layout):
                raise ValueError(f'{aspect} cover: {issues}')
            jpg = folder / f'cover-{aspect}.jpg'
            reviewed_cover = review / jpg.name
            if reviewed_cover.is_file():
                shutil.copyfile(reviewed_cover, jpg)
                with Image.open(jpg) as image:
                    if image.format != 'JPEG' or image.size != cover.size:
                        raise ValueError(f'Invalid reviewed {aspect} cover')
                    image.verify()
            else:
                cover.save(jpg, quality=94, optimize=True, progressive=True)
            covers[aspect] = sha(jpg)
        shutil.copy2(srt, folder / srt.name)
        shutil.copy2(common.ROOT / source['facts_file'], folder / 'facts.json')
        common.save_json(folder / 'quality-audit.json', audits)
        common.save_json(folder / 'collection-position.json', position)
        common.save_json(folder / 'approval.json', {**approval, 'cover_sha256': covers})
        for name, content in {
            'title': bili['title'] + '\n', 'description': bili['body'],
            'tags': '，'.join(bili['tags']) + '\n', 'chapters': chapters,
        }.items():
            (folder / f'bilibili-{name}.txt').write_text(content, encoding='utf-8')

        (folder / 'README.md').write_text(
            f"# {bili['title']}\n\n"
            '成片已确认，发布包已备。\n\n'
            '- B 站投稿使用 [横版视频](' + slug + '-16x9.mp4) 和 [横版封面](cover-16x9.jpg)。\n'
            '- [竖版视频](' + slug + '-9x16.mp4) 与 [竖版封面](cover-9x16.jpg) 随包交付。\n'
            f'- 两版约 {int(duration)//60} 分 {round(duration)%60:02d} 秒，均为 30 fps，使用云健普通话男声，含烧录字幕。'
            '[独立 SRT](episode.srt) 可用于外挂字幕。\n'
            '- 投稿表单字段见 [标题](bilibili-title.txt)、[简介](bilibili-description.txt)、'
            f'[标签](bilibili-tags.txt) 和 [{len(pack["chapters"])} 段章节](bilibili-chapters.txt)。\n'
            '- 目标为“小电讲电路”合集的「正片」分组，分区为「知识 · 科学科普」。'
            f'本讲放在卷一主线第 {lesson_no} 讲，对应书稿第 0 章 {sections} 节。\n'
            f'- {next_lesson}\n',
            encoding='utf-8',
        )
        manifest = {'slug': slug, 'status': 'ready-for-submission', 'uploaded': False,
                    'collection_position': position,
                    'files': {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p)}
                              for p in sorted(folder.iterdir())}}
        common.save_json(folder / 'manifest.json', manifest)
        validate_package(folder)
        zip_path = stage / archive.name
        with ZipFile(zip_path, 'w') as zipped:
            for path in sorted(folder.iterdir()):
                zipped.write(path, f'{package.name}/{path.name}')
        verify_archive(zip_path, manifest, package)
        folder.rename(package)
        zip_path.rename(archive)
    finally:
        if not any(stage.iterdir()):
            stage.rmdir()

    source['approval']['finished_video'] = approval
    source['delivery'].update(review_status=manifest['status'],
                              publish_package=package.relative_to(common.ROOT).as_posix())
    common.save_json(source_path, source)
    record.setdefault('reviewed_source_sha256', record['source_sha256'])
    record.update(status=manifest['status'], source_sha256=sha(source_path),
                  finished_video_approval=approval)
    record['subjective_review'] = 'User approved the finished videos for package preparation.'
    common.save_json(review / 'review-record.json', record)
    common.save_json(review / 'delivery.json', {
        'package': common.rel(package), 'archive': common.rel(archive),
        'archive_sha256': sha(archive), 'uploaded': False,
    })
    print(package)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approval', help='The user reply that approved the audited finished lesson')
    parser.add_argument('--slug', default=SLUG)
    args=parser.parse_args()
    build(args.approval,args.slug)
