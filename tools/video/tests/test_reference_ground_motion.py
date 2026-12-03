import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import reference_ground_motion as motion

SOURCE = Path(__file__).resolve().parents[1] / 'lessons/I-C00-L05-reference-ground.json'


def source_beats():
    source = json.loads(SOURCE.read_text(encoding='utf-8'))
    return [beat for segment in source['segments'] for beat in segment['beats']]


def active_beat(lesson):
    events = motion.effects(lesson)
    return {
        'lesson': lesson,
        'title': lesson['title'],
        'vo': lesson['vo'],
        'start': 0,
        'effect_cues': [{**event, 'second': 1.0 + index * 2.0}
                        for index, event in enumerate(events)],
    }


def test_all_animation_triggers_are_unique_phrases_from_the_approved_narration():
    beats = source_beats()
    assert len(beats) == 20
    assert all(motion.effects(beat) for beat in beats)
    for beat in beats:
        for event in motion.effects(beat):
            assert beat['vo'].count(event['phrase']) == 1


def test_voltage_readings_change_with_probe_order_but_battery_polarity_does_not():
    by_id = {beat['id']: beat for beat in source_beats()}
    positive = motion.state(active_beat(by_id['b05']), 10)
    negative = motion.state(active_beat(by_id['b06']), 10)
    assert positive['readout'] == '+9 V'
    assert negative['readout'] == '−9 V'
    assert positive['battery_v'] == negative['battery_v'] == 9.0


def test_reference_node_moves_without_changing_the_voltage_difference():
    by_id = {beat['id']: beat for beat in source_beats()}
    negative_reference = motion.state(active_beat(by_id['b08']), 10)
    positive_reference = motion.state(active_beat(by_id['b09']), 10)
    assert negative_reference['ground_node'] == 'N'
    assert negative_reference['node_labels'] == {'P': '+9 V', 'N': '0 V'}
    assert positive_reference['ground_node'] == 'P'
    assert positive_reference['node_labels'] == {'P': '0 V', 'N': '−9 V'}
    assert positive_reference['difference_v'] == negative_reference['difference_v'] == 9.0


def test_adc_question_stays_hidden_until_the_reveal_cue():
    by_id = {beat['id']: beat for beat in source_beats()}
    question = active_beat(by_id['b13'])
    reveal = active_beat(by_id['b14'])
    assert motion.state(question, 0)['offset_lsb'] is None
    assert motion.state(reveal, 0)['offset_lsb'] is None
    assert motion.state(reveal, 10)['offset_lsb'] == 124
    assert motion.state(reveal, 10)['lsb_mv'] == 0.806


def test_motion_draws_both_aspects_and_keeps_handwritten_cue_in_the_frame():
    lesson = next(beat for beat in source_beats() if beat['id'] == 'b12')
    beat = active_beat(lesson)
    for aspect in ('16x9', '9x16'):
        geo = common.ASPECTS[aspect]
        image = Image.new('RGB', (geo.w, geo.h), '#ffffff')
        motion.draw(image, geo, beat, 3.0)
        assert ImageChops.difference(image, Image.new('RGB', image.size, '#ffffff')).getbbox()


def test_note_rows_remain_inside_the_panel_without_colliding():
    for lesson in source_beats():
        beat = active_beat(lesson)
        for size in ((613, 590), (950, 394)):
            boxes = motion.note_boxes(beat, size)
            for _, (left, top, right, bottom) in boxes:
                assert 0 <= left < right <= size[0]
                assert 0 <= top < bottom <= size[1]
            for index, (name, a) in enumerate(boxes):
                for other, b in boxes[index + 1:]:
                    assert min(a[2], b[2]) - max(a[0], b[0]) <= 2 or \
                           min(a[3], b[3]) - max(a[1], b[1]) <= 2, (lesson['id'], name, other)


def test_close_handwriting_cues_show_only_one_pen(monkeypatch):
    lesson = next(beat for beat in source_beats() if beat['id'] == 'b12')
    beat = active_beat(lesson)
    for index, event in enumerate(beat['effect_cues']):
        event['second'] = 1.0 + index * .1
    visible = []
    monkeypatch.setattr(motion, 'lesson_motion_draw_pen', lambda *args: visible.append(args))

    motion._note_frame(beat, 1.3, (613, 590))

    assert len(visible) <= 1

