import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import series_drop_motion as motion

SOURCE = Path(__file__).resolve().parents[1] / 'lessons/I-C00-L02-series-drop.json'


def source_beats():
    source = json.loads(SOURCE.read_text(encoding='utf-8'))
    return {b['id']: b for segment in source['segments'] for b in segment['beats']}


def beat(bid):
    lesson = copy.deepcopy(source_beats()[bid])
    lesson['_course_slug'] = 'I-C00-L02-series-drop'
    result = {'lesson': lesson, 'vo': lesson['vo'], 'vo_dur': 20., 'dur': 20.3,
              'start': 0., 'id': bid, 'title': lesson['title'],
              'on_screen': lesson['on_screen'], 'effect_cues': []}
    result['effect_cues'] = [
        {**event, 'second': 1. + i * 2.5}
        for i, event in enumerate(motion.effects(lesson))]
    return result


def at(b, name):
    return next(e['second'] for e in b['effect_cues'] if e['name'] == name)


def test_all_motion_cues_are_unique_spoken_phrases():
    for b in source_beats().values():
        motion.effects(b)


def test_probe_reveals_match_red_minus_black_and_do_not_leak_during_questions():
    assert motion.state(beat('b01'), 18)['reading_v'] is None
    assert motion.state(beat('b08'), 18)['reading_v'] is None
    assert motion.state(beat('b17'), 18)['reading_v'] is None
    assert motion.state(beat('b19'), 18)['reading_v'] is None
    assert motion.state(beat('b14'), 18)['reading_v'] == pytest.approx(1.)
    assert motion.state(beat('b15'), 18)['reading_v'] == pytest.approx(4.)
    b16 = beat('b16')
    assert motion.state(b16, at(b16, 'five') + .1)['reading_v'] == pytest.approx(5.)
    assert motion.state(b16, at(b16, 'four') + .1)['reading_v'] == pytest.approx(4.)
    b18 = beat('b18')
    assert motion.state(b18, at(b18, 'negative') - .1)['reading_v'] is None
    assert motion.state(b18, at(b18, 'negative') + .1)['reading_v'] == pytest.approx(-1.)


def test_b14_subtraction_and_meter_reveal_together_on_spoken_reading(monkeypatch):
    b14 = beat('b14')
    # The comparison phrase precedes the meter-reading phrase in the narration.
    for event in b14['effect_cues']:
        event['second'] = {'compare': 8., 'reading': 10.}[event['name']]

    wrapped = []
    monkeypatch.setattr(motion.base, 'wrap', lambda _d, _xy, value, *_a, **_k: wrapped.append(value))
    motion.panel(b14, 9.9, 600, 600)
    assert '5 V − 4 V = ?' in wrapped
    assert motion.state(b14, 9.9)['reading_v'] is None

    wrapped.clear()
    motion.panel(b14, 10., 600, 600)
    assert '5 V − 4 V = +1 V' in wrapped
    assert motion.state(b14, 10.)['reading_v'] == pytest.approx(1.)


def test_changed_resistance_recomputes_current_drops_and_probe_reading():
    b20 = beat('b20')
    b21 = beat('b21')
    s20 = motion.state(b20, 18)
    s21 = motion.state(b21, at(b21, 'reading') + .1)
    assert s20['current_ma'] == pytest.approx(.5)
    assert s20['model']['drops_v'] == pytest.approx([.5, 4.5])
    assert s21['current_ma'] == pytest.approx(.5)
    assert s21['reading_v'] == pytest.approx(4.5)
    assert s21['pair'] == 'BC'


@pytest.mark.parametrize('aspect', ['16x9', '9x16'])
def test_motion_renders_with_pen_and_content_inside_both_canvas_geometries(aspect):
    geo = common.ASPECTS[aspect]
    img = common.video_bg(geo).copy()
    b = beat('b07')
    b.update(vo_dur=20., chapter_start=True,
             on_screen=[{'t': line, 'tone': 'hi'} for line in b['on_screen']])
    motion.draw(img, geo, b, at(b, 'current') + 1.)
    assert img.size == (geo.w, geo.h)
    assert len(set(img.crop((geo.pad, geo.top, geo.w-geo.pad, geo.h-geo.bottom)).get_flattened_data())) > 8


def test_each_animated_formula_has_complete_handwriting_glyph_coverage():
    import lesson_motion

    for formula, _ in motion.FORMULAS.values():
        assert lesson_motion.lettering(formula, (20, 20), 30)
