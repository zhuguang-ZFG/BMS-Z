import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import spec

SOURCE = Path(__file__).resolve().parents[1] / 'lessons/I-C00-L01-current-loop.json'
VOLTAGE_SOURCE = Path(__file__).resolve().parents[1] / 'lessons/I-C00-L02-series-drop.json'
GROUND_SOURCE = Path(__file__).resolve().parents[1] / 'lessons/I-C00-L05-reference-ground.json'


def test_chapter_lessons_are_discoverable_in_the_existing_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(spec, 'LESSON_SPEC_DIR', tmp_path, raising=False)
    path = tmp_path / 'I-C00-L01-current-loop.json'
    path.write_text('{"slug":"I-C00-L01-current-loop"}', encoding='utf-8')
    assert spec.find_spec('I-C00-L01-current-loop') == path


def test_production_adapter_keeps_approved_voice_and_question_pauses():
    import lesson_production
    source = json.loads(SOURCE.read_text(encoding='utf-8'))
    source['approval']['content'] = {'confirmed': True, 'user_reply': '同意继续'}
    source['delivery'].pop('voice_engine', None)
    result = lesson_production.adapt(source)
    original = [b for s in source['segments'] for b in s['beats']]
    produced = [b for _, b, _ in spec.beats(result)]
    assert [b['vo'] for b in produced] == [b['vo'] for b in original]
    assert [b['hold'] for b in produced] == [b['pause_after_seconds_planned'] for b in original]
    assert result['kind'] == 'chapter-lesson'
    assert result['speech_timing'] == 'sapi'
    assert result['motion_profile'] == 'current-loop'
    assert produced[1]['lesson']['hide_readouts'] is True


def test_production_adapter_requires_content_approval():
    import lesson_production
    source = json.loads(SOURCE.read_text(encoding='utf-8'))
    source['approval']['content']['confirmed'] = False
    with pytest.raises(ValueError, match='content approval'):
        lesson_production.adapt(source)


def test_series_drop_has_its_own_motion_profile_and_bilibili_metadata():
    import lesson_production
    source = json.loads(VOLTAGE_SOURCE.read_text(encoding='utf-8'))
    source['approval']['content'] = {'confirmed': True, 'user_reply': '继续发布'}
    result = lesson_production.adapt(source)
    produced = [b for _, b, _ in spec.beats(result)]
    assert result['motion_profile'] == 'series-drop-v1'
    assert result['master_gain_db'] == pytest.approx(-0.9)
    assert result['no'] == 2
    assert result['speech_timing'] == 'kokoro'
    assert len(produced) == 23
    assert all(b['lesson']['_course_slug'] == source['slug'] for b in produced)
    assert all(b['effects'] for b in produced)
    assert len(result['bilibili_tags']) == 10
    assert result['bilibili_title'].endswith('小电讲电路')


def test_reference_ground_lesson_is_registered_with_its_own_motion_and_delivery_metadata():
    import lesson_production
    source = json.loads(GROUND_SOURCE.read_text(encoding='utf-8'))
    result = lesson_production.adapt(source)
    produced = [b for _, b, _ in spec.beats(result)]

    assert result['no'] == 5
    assert result['motion_profile'] == 'reference-ground-v1'
    assert result['speech_timing'] == 'kokoro'
    assert result['sound_design'] == 'warm-notebook-v1'
    assert len(produced) == 20
    assert all(b['lesson']['_course_slug'] == source['slug'] for b in produced)
    assert all(b['effects'] for b in produced)
    assert result['bilibili_title'].endswith('小电讲电路')


def test_unimplemented_chapter_animation_cannot_render_an_empty_video(monkeypatch):
    import compose
    monkeypatch.setattr(spec, 'timeline', lambda _: {'beats':[{'layout':'lesson'}]})
    with pytest.raises(NotImplementedError, match='lesson'):
        compose.render('I-C00-L01-current-loop', '16x9')
