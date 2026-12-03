"""Prepare the selected stock male revision without changing published media."""
from __future__ import annotations

import argparse
import copy
import hashlib

import common
import kokoro_voice
import spec

BASE = 'm04-precharge-gate-enhanced-pen'
SLUG = 'm04-precharge-gate-yunjian'
REV = common.ROOT / 'tools/video/revisions'


def prepare():
    audition = common.load_json(REV / 'stock-male-audition.json')
    if audition['selected_voice'] != 'zm_yunjian' or not audition['voice_approval']['confirmed']:
        raise ValueError('Stock male selection is not confirmed')
    target = REV / f'{SLUG}.json'
    existing = common.load_json(target, {})
    if existing.get('approval', {}).get('finished_video', {}).get('confirmed'):
        raise ValueError('Approved final revision must not be regenerated')
    profile = {
        'id': 'xiaodian-stock-male-yunjian', 'label': '小电讲电路 · 云健',
        'engine': 'kokoro', 'voice': 'zm_yunjian', 'rate': '1.0',
        'offline': True, 'cloning': False,
        'cache_identity': list(kokoro_voice.cache_identity('zm_yunjian')),
        'approval': audition['voice_approval'],
        'audition': 'media/video/review/stock-male-20261201/index.html',
        'video_release_approved': False,
    }
    common.save_json(REV / 'xiaodian-stock-male.json', profile)
    source = copy.deepcopy(spec.load_spec(BASE))
    source.update(slug=SLUG, voice_label='云健男声', rate='1.0', voice_processing='none')
    source['_note'] = '用户选择现成男声 B 云健。保持已确认内容、笔绘和动效；字幕、圈注、音效按男声重排。成片待审阅。'
    source['revision'].update(previous_review_slug=BASE,
        reason='Selected stock Mandarin male narration; retime captions, pen marks and effects',
        voice_profile='tools/video/revisions/xiaodian-stock-male.json')
    source['approval']['voice'] = audition['voice_approval']
    source['approval']['finished_video'] = {'confirmed': False,
        'reason': 'New male narration and retimed final video have not been reviewed'}
    for _, beat, index in spec.beats(source):
        beat.update(voice='zm_yunjian', rate='1.0')
        if index in (6,9):
            beat['voice_gain_db'] = -1.0
        if index in (3, 10):
            phrases = ('K二', 'K一') if index == 3 else ('合预充', '合主闸')
            for mark, name, phrase in zip(beat['pen_drawing']['marks'][:2],
                                          ('pen-k2', 'pen-k1'), phrases, strict=True):
                mark.pop('start', None)
                mark['cue'] = name
                beat['effects'].append({'name': name, 'phrase': phrase,
                    'duration': mark['duration'], 'sound': None, 'quiet': False})
    common.save_json(target, source)
    state = common.load_json(REV / 'm04-replacement-status.json')
    if state['remote_submission_sent']:
        raise ValueError('Publication state already changed; inspect before updating')
    state.update(latest_user_instruction='- B：云健', state='recording-selected-stock-male',
        selected_voice_profile='tools/video/revisions/xiaodian-stock-male.json',
        production_revision=SLUG,
        next_action='Record all 12 beats using selected zm_yunjian at speed 1.0, retime pen/captions/effects, render and audit both formats, then request final-video review.')
    common.save_json(REV / 'm04-replacement-status.json', state)
    print(target)


def retime():
    source = spec.load_spec(SLUG)
    target = REV / f'{SLUG}.json'
    if source['approval']['finished_video']['confirmed']:
        raise ValueError('Cannot retime an approved final revision')
    work = common.EPISODES / SLUG
    durations = common.load_json(work / 'durations.json')
    for seg, beat, index in spec.beats(source):
        if index in (6,9):
            beat['voice_gain_db'] = -1.0
        if beat.get('pen_drawing', {}).get('mode') == 'construct':
            plan = beat['pen_drawing']
            # Keep the full, readable pen construction and a two-second final hold.
            minimum = plan['start'] + plan['duration'] + 2.0
            beat['hold'] = max(beat.get('hold', 0.),
                round(minimum - durations[spec.beat_id(seg, beat, index)] - beat.get('gap', .3), 4))
    common.save_json(target, source)
    tl = spec.timeline(SLUG)
    common.save_json(work / 'timeline.json', tl)
    (work / 'episode.srt').write_text(spec.srt(tl), encoding='utf-8')
    old = spec.load_spec(BASE)
    assert [b['vo'] for _, b, _ in spec.beats(old)] == [b['vo'] for _, b, _ in spec.beats(source)]
    checks = []
    for beat in tl['beats']:
        key = common.voice_cache_key(beat['vo'], beat['voice'], beat['rate'], 'kokoro')
        wav = common.TTS / f'{key}.wav'
        timing = common.load_json(wav.with_suffix('.timing.json'))
        assert timing['voice'] == 'zm_yunjian' and timing['speed'] == 1.0
        assert ''.join(c[2] for c in beat['caption_cues']) == beat['vo']
        checks.append({'beat': beat['id'], 'wav_sha256': hashlib.sha256(wav.read_bytes()).hexdigest(),
                       'seconds': beat['vo_dur'], 'voice': timing['voice']})
    common.save_json(work / 'voice-selection-check.json', {
        'voice': 'zm_yunjian', 'content_unchanged': True, 'cloning': False,
        'seconds': tl['duration'], 'beats': checks})
    print(SLUG, len(checks), 'beats;', tl['duration'], 'seconds')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retime', action='store_true')
    args = parser.parse_args()
    retime() if args.retime else prepare()
