"""Apply the selected stock male voice to the approved first lesson."""
from __future__ import annotations
import argparse
import copy
import hashlib
import shutil
from datetime import date

import common
import lesson_review
import spec

SLUG=lesson_review.SLUG


def prepare():
    source_path=lesson_review.LESSONS/f'{SLUG}.json'
    source=common.load_json(source_path)
    lesson_review.validate(source)
    profile=common.load_json(common.ROOT/'tools/video/revisions/xiaodian-stock-male.json')
    if not source['approval']['content']['confirmed'] or not profile['approval']['confirmed']:
        raise ValueError('Existing content and selected voice must be approved')
    if source['approval']['finished_video']['confirmed']:
        raise ValueError('Cannot change an approved finished lesson')
    if source['delivery']['voice']!=profile['voice']:
        history=common.MEDIA/'history'/f'{SLUG}-xiaoxiao-20261201'
        if history.exists():
            raise ValueError('Historical snapshot already exists; inspect before replacing')
        history.mkdir(parents=True)
        shutil.copy2(source_path,history/source_path.name)
        for name,path in [('work',common.EPISODES/SLUG),
                          ('review',common.MEDIA/'review'/f'{SLUG}-20261201')]:
            if path.exists():
                shutil.copytree(path,history/name)
        source['approval']['previous_voice']=copy.deepcopy(source['approval']['voice'])
        source['approval']['voice']=copy.deepcopy(profile['approval'])
        source['delivery'].update(voice=profile['voice'],voice_rate=profile['rate'],voice_label='云健男声',
            voice_engine=profile['engine'],timing='pending-selected-male-recording',render_ready=False,
            narration_status='Selected Yunjian voice; recording pending',cloning=False)
        source['delivery'].pop('measured_seconds',None)
        source['delivery'].pop('narration_path',None)
        for segment in source['segments']:
            for beat in segment['beats']:
                beat['timing_status']='awaiting-yunjian-recording'
        common.save_json(source_path,source)
    print(source_path)


def retime(slug=SLUG):
    source_path=lesson_review.LESSONS/f'{slug}.json'
    source=common.load_json(source_path)
    delivery=source['delivery']
    if (delivery['voice']!='zm_yunjian' or delivery.get('voice_engine')!='kokoro'
            or source['approval']['finished_video']['confirmed']):
        raise ValueError('Expected unapproved Yunjian lesson')
    if not source['approval']['content']['confirmed'] or not source['approval']['voice']['confirmed']:
        raise ValueError('Content and selected voice must both be approved before recording')
    tl=spec.timeline(slug)
    work=common.EPISODES/slug
    rows=[]
    for beat in tl['beats']:
        key=common.voice_cache_key(beat['vo'],beat['voice'],beat['rate'],'kokoro')
        wav=common.TTS/f'{key}.wav'
        timing=common.load_json(wav.with_suffix('.timing.json'))
        if (timing['voice']!='zm_yunjian'
                or timing['speed']!=float(delivery.get('voice_rate','1.0'))):
            raise ValueError('Wrong voice cache')
        if ''.join(c[2] for c in beat['caption_cues'])!=beat['vo']:
            raise ValueError('Caption mismatch')
        rows.append({'beat':beat['id'],'voice':timing['voice'],'seconds':beat['vo_dur'],
            'sha256':hashlib.sha256(wav.read_bytes()).hexdigest()})
    source['delivery'].update(timing='recorded-kokoro-synthesis-alignment',measured_seconds=tl['duration'],
        review_status='narration-ready',
        narration_status=f'{len(rows)} Yunjian beats recorded; animation in production',
        narration_path=common.rel(work/'narrate.json'),narration_review_file='narration-yunjian.wav')
    for segment in source['segments']:
        for beat in segment['beats']:
            beat['timing_status']='kokoro-yunjian-recorded'
    common.save_json(source_path,source)
    common.save_json(work/'timeline.json',tl)
    (work/'episode.srt').write_text(spec.srt(tl),encoding='utf-8')
    common.save_json(work/'voice-selection-check.json',{'voice':'zm_yunjian','cloning':False,
        'content_unchanged':True,'seconds':tl['duration'],'beats':rows})
    import assemble
    voice,_,_=assemble.build_voice(tl,'kokoro')
    gain,_,_=assemble.rms_target_gain(voice)
    import numpy as np
    review_date=date.fromisoformat(delivery.get('review_date','2026-12-02'))
    review=common.MEDIA/'review'/f'{slug}-{review_date:%Y%m%d}'
    common.write_wav(review/'narration-yunjian.wav',np.column_stack([voice*gain,voice*gain]))
    shutil.copy2(work/'episode.srt',review/'episode.srt')
    print(f'{len(rows)} beats; {tl["duration"]:.3f} seconds')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--retime',action='store_true')
    ap.add_argument('--slug',default=SLUG)
    args=ap.parse_args()
    retime(args.slug) if args.retime else prepare()
