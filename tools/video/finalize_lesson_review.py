"""Prepare a locally audited lesson review without approving or publishing it."""
from __future__ import annotations

import hashlib
import os
import shutil
from datetime import datetime
from datetime import date, UTC
import argparse

import common
import lesson_review
import spec

SLUG=lesson_review.SLUG


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(slug=SLUG):
    source_path=lesson_review.LESSONS/f'{slug}.json'
    source=common.load_json(source_path)
    lesson_review.validate(source)
    tl=spec.timeline(slug)
    review_date=date.fromisoformat(source['delivery'].get('review_date','2026-12-02'))
    folder=common.MEDIA/'review'/f'{slug}-{review_date:%Y%m%d}'
    work=common.EPISODES/slug
    voice=common.load_json(work/'voice-selection-check.json')
    layout=common.load_json(work/'motion-layout-audit.json')
    spacing=common.load_json(work/'note-spacing-audit.json')
    pen=common.load_json(work/'pen-audit.json')
    expected_beats=sum(len(segment['beats']) for segment in source['segments'])
    if voice['voice']!='zm_yunjian' or len(voice['beats'])!=expected_beats or not voice['content_unchanged']:
        raise ValueError('Wrong or unverified narration')
    renderer={'current-loop':'lesson_motion.py','series-drop-v1':'series_drop_motion.py',
              'open-divider-v1':'open_divider_motion.py', 'loaded-divider-v1':'loaded_divider_motion.py',
              'reference-ground-v1':'reference_ground_motion.py'}[tl['motion_profile']]
    if not layout['passed'] or not spacing['passed'] or pen['errors'] or pen['renderer_sha256']!=digest(common.ROOT/'tools/video'/renderer):
        raise ValueError('Layout or pen check failed/stale')
    files={}
    sheets=[]
    for aspect in common.ASPECTS:
        video=common.OUT/f'{slug}-{aspect}.mp4'
        audit_path=work/f'{slug}-{aspect}-audit.json'
        report=common.load_json(audit_path)
        render=common.load_json(work/f'{slug}-{aspect}-render.json')
        if report['failures'] or report['video_sha256']!=digest(video):
            raise ValueError('Video audit failed or stale: '+aspect)
        if render['frames']!=round(tl['duration']*common.FPS):
            raise ValueError('Video duration does not match current narration')
        files[aspect]={'path':video.relative_to(common.ROOT).as_posix(),
            'url':os.path.relpath(video,folder).replace('\\','/'),
            'sha256':digest(video),'audit':audit_path.relative_to(common.ROOT).as_posix(),
            'loudness':report['output_loudness']}
        common.ff('-loglevel','error','-ss',str(min(150,max(0,tl['duration']-2))),'-i',str(video),'-frames:v','1',
                  '-q:v','2',str(folder/f'poster-{aspect}.jpg'))
        pages=sorted((common.ROOT/'.local').glob(f'contact-{slug}-{aspect}-p*.png'))
        if not pages:
            raise ValueError('Actual video contact sheets missing: '+aspect)
        for page in pages:
            name=page.name.replace('contact-'+slug+'-','contact-')
            shutil.copy2(page,folder/name)
            sheets.append(name)
    chapters=[]
    previous=None
    for b in tl['beats']:
        if b['seg']!=previous:
            chapters.append({'title':b['seg_title'],'start':b['start']})
            previous=b['seg']
    source['delivery'].update(render_ready=True,review_status='awaiting-finished-video-review',
        narration_status=f'{expected_beats} Yunjian beats recorded; both videos audited',
        review_path=folder.joinpath('index.html').relative_to(common.ROOT).as_posix())
    common.save_json(source_path,source)
    common.save_json(work/'timeline.json',tl)
    shutil.copy2(work/'episode.srt',folder/'episode.srt')
    record={'slug':slug,'checked_at':datetime.now(UTC).isoformat(),
        'status':'awaiting-finished-video-review','source_sha256':digest(source_path),
        'voice':'zm_yunjian','cloning':False,'seconds':tl['duration'],
        'frames':round(tl['duration']*common.FPS),'files':files,'chapters':chapters,
        'contact_sheets':sheets,'pen_audit':pen,'layout_audit':layout,'note_spacing_audit':spacing,
        'sound_design':common.load_json(work/f'{slug}-mix.json')['sound_design'],
        'subjective_review':'Full listening and teaching rhythm await user review.'}
    common.save_json(folder/'review-record.json',record)
    print(folder/'review-record.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug',default=SLUG)
    build(parser.parse_args().slug)
