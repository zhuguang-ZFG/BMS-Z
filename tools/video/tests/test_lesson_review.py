import copy
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import lesson_review

SOURCE=Path(__file__).resolve().parents[1]/'lessons/I-C00-L01-current-loop.json'
GROUND_SOURCE=Path(__file__).resolve().parents[1]/'lessons/I-C00-L05-reference-ground.json'


def test_review_can_show_calculated_states_without_claiming_a_finished_video():
    s=json.loads(SOURCE.read_text(encoding='utf-8'))
    s['approval']['content']['confirmed']=False
    html=lesson_review.render(s)
    assert '内容待确认' in html
    assert '尚未配音' in html
    assert 'data-case="swapped"' in html
    assert 'data-case="open_switch"' in html
    assert 'R2' in html and '1 mA' in html
    assert 'src="episode.mp4"' not in html


def test_approved_content_does_not_keep_asking_for_content_confirmation():
    s=json.loads(SOURCE.read_text(encoding='utf-8'))
    s['approval']['content']['confirmed']=True
    s['approval']['voice']={'confirmed':False}
    html=lesson_review.render(s)
    assert '内容已确认' in html
    assert '内容待确认' not in html
    assert '音色复核' in html


def test_unknown_fact_blocks_the_review():
    s=json.loads(SOURCE.read_text(encoding='utf-8'))
    s['segments'][0]['beats'][0]['facts']=['F999']
    with pytest.raises(ValueError,match='F999'):
        lesson_review.validate(s)


def test_stale_book_snapshot_blocks_the_review():
    s=json.loads(SOURCE.read_text(encoding='utf-8'))
    s['source_sha256']='stale'
    with pytest.raises(ValueError,match='source changed'):
        lesson_review.validate(s)


def test_reference_ground_draft_is_source_backed_and_not_marked_confirmed():
    source=json.loads(GROUND_SOURCE.read_text(encoding='utf-8'))
    source['approval']['topic']['confirmed']=False
    source['approval']['content']['confirmed']=False
    source['approval']['voice']['confirmed']=False
    ledger,beats=lesson_review.validate(source)
    used={fact for beat in beats for fact in beat['facts']}
    assert used=={fact['id'] for fact in ledger['facts']}
    assert not source['approval']['topic']['confirmed']
    assert not source['approval']['content']['confirmed']
    assert '待审阅' in lesson_review.production_status(source)


def test_reference_ground_preview_renders_both_frames_and_qualified_examples():
    source=json.loads(GROUND_SOURCE.read_text(encoding='utf-8'))
    source['approval']['topic']['confirmed']=False
    source['approval']['content']['confirmed']=False
    source['approval']['voice']['confirmed']=False
    html=lesson_review.render(source)
    assert 'V红黑 = V红 − V黑' in html
    assert '0.1 Ω' in html
    assert '100 mV ≈ 124 LSB' in html
    assert '按回流路径、频率和器件要求确定' in html
    assert '尚未配音' in html
    assert 'src="episode.mp4"' not in html
    beats=[beat for segment in source['segments'] for beat in segment['beats']]
    for aspect in ('16x9','9x16'):
        for beat in beats:
            frame=lesson_review.frame(beat,aspect,slug=source['slug'])
            assert '内容审阅 · 示意构图' in frame, (aspect,beat['id'])
            ElementTree.fromstring(frame)


def test_opening_keeps_current_answers_hidden_until_the_reveal():
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    beats=[beat for segment in source['segments'] for beat in segment['beats']]
    for aspect in ('16x9','9x16'):
        for beat in beats[:7]:
            frame=lesson_review.frame(beat,aspect)
            assert 'P: 1 mA' not in frame,beat['id']
            assert 'P: ?' in frame,beat['id']
        assert 'P: 1 mA' in lesson_review.frame(beats[7],aspect)


def test_energy_bars_show_energy_not_energy_per_time():
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    beat=next(b for s in source['segments'] for b in s['beats'] if b['id']=='b19')
    panel=lesson_review.panel(beat)
    assert 'mJ / 1 s' not in panel
    assert '计算窗口：1 s' in panel
    assert '5 mJ</text>' in panel


def test_partial_video_record_cannot_claim_a_finished_review(tmp_path):
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    (tmp_path/'review-record.json').write_text(json.dumps({'slug':source['slug'],'files':{'16x9':{}}}),encoding='utf-8')
    with pytest.raises(ValueError,match='both audited aspects'):
        lesson_review.verified_record(source,tmp_path)


def test_changed_lesson_invalidates_finished_review(tmp_path):
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    record={'slug':source['slug'],'files':{'16x9':{},'9x16':{}},'source_sha256':'stale'}
    (tmp_path/'review-record.json').write_text(json.dumps(record),encoding='utf-8')
    with pytest.raises(ValueError,match='source changed'):
        lesson_review.verified_record(source,tmp_path)
