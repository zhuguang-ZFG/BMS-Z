"""Prepare a versioned replacement package after actual finished-video approval."""
import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import shutil

import common
import spec
import publish


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(slug, reply):
    source=spec.load_spec(slug)
    review=common.MEDIA/'review'/f'{slug}-20261201'
    record=common.load_json(review/'review-record.json')
    if not record or not reply.strip():
        raise ValueError('Reviewed file and explicit approval required')
    original=publish.PUBLISH/f"{source['revision']['base_slug']}-20261201"
    package=publish.PUBLISH/f'{slug}-20261201'
    if package.exists():
        raise RuntimeError('Versioned package already exists; verify it instead of overwriting approval')
    package.mkdir(parents=True,exist_ok=True)
    for aspect in common.ASPECTS:
        video=common.OUT/f'{slug}-{aspect}.mp4'
        if record['files'][aspect]['sha256']!=sha(video) or record['files'][aspect]['failures']:
            raise ValueError('Reviewed final video changed')
        shutil.copy2(video,package/video.name)
    for name in ('cover-16x9.jpg','cover-3x4.jpg','bilibili-title.txt','bilibili-tags.txt','collection-position.json','facts.json'):
        shutil.copy2(original/name,package/name)
    for name in ('episode.srt','final-audio.m4a'):
        shutil.copy2(review/name,package/name)
    tl=spec.timeline(slug)
    chapters=publish.chapters(tl)
    desc=(original/'bilibili-description.txt').read_text(encoding='utf-8')
    total=round(tl['duration'])
    desc,n=re.subn(r'本集 \d+ 分 \d+ 秒，5 段，按章节跳转：',
                   f'本集 {total//60} 分 {total%60} 秒，5 段，按章节跳转：',desc)
    if n!=1: raise ValueError('Expected one duration line')
    for seconds,title in chapters:
        desc,n=re.subn(r'(?m)^\d{2}:\d{2} '+re.escape(title)+r'$',publish.ts(seconds)+' '+title,desc)
        if n!=1: raise ValueError(f'Expected chapter: {title}')
    (package/'bilibili-description.txt').write_text(desc,encoding='utf-8')
    (package/'bilibili-chapters.txt').write_text(''.join(f'{publish.ts(t)} {name}\n' for t,name in chapters),encoding='utf-8')
    approval={'confirmed':True,'confirmed_at':datetime.now(timezone.utc).isoformat(),
        'user_reply':reply,'scope':'approved revised audio/video; prepare same-archive replacement',
        'video_sha256':{a:record['files'][a]['sha256'] for a in common.ASPECTS},
        'cover_sha256':{'16x9':sha(package/'cover-16x9.jpg'),'3x4':sha(package/'cover-3x4.jpg')},
        'original_bvid':source['revision']['bvid'],'original_aid':source['revision']['aid'],
        'original_cid':source['revision']['cid']}
    common.save_json(package/'approval.json',approval)
    source['approval']['finished_video']=approval
    common.save_json(spec.find_spec(slug),source)
    record['finished_video_approved']=True
    record['finished_video_approval']=approval
    record['review_status']='approved-for-replacement'
    record['subjective_quality']='User approved the reviewed complete episode; retain objective audio diagnostics.'
    common.save_json(review/'review-record.json',record)
    common.save_json(package/'review-record.json',record)
    (package/'README.md').write_text(f"{source['voice_label']}换声修订包。使用已确认原封面，简介只调整时长与章节时间。\n"
        f"目标同稿 {source['revision']['bvid']}；禁止用新稿投稿或追加分P代替换源。\n"
        f'实际换源是否成功以 ../{package.name}-replacement/result.json 和平台回读为准。\n',encoding='utf-8')
    common.save_json(package/'manifest.json',{'slug':slug,'status':'approved-for-replacement',
        'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in package.iterdir()
                 if p.is_file() and p.name!='manifest.json'}})
    print(package)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--episode',required=True)
    ap.add_argument('--approval',required=True)
    args=ap.parse_args()
    build(args.episode,args.approval)
