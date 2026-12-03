import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import current_loop_model
import open_divider_motion as motion
import spec


def test_divider_prediction_distinguishes_output_current_from_arm_current():
    data = current_loop_model.open_divider_evidence()
    for key,current,voltage in (('base',1,4),('both_doubled',.5,4),('equal_arms',.625,2.5)):
        case = data[key]
        assert case['load_current_ma'] == 0
        assert case['arm_current_ma'] == current
        assert case['vout_from_ratio_v'] == case['red_b_black_c_v'] == voltage
        assert voltage + case['red_a_black_b_v'] == case['supply_v']


def test_readings_land_on_the_spoken_reveal_and_stay_hidden_on_loaded_diagrams():
    source = json.loads(spec.find_spec(motion.art.SLUG).read_text(encoding='utf-8'))
    beats = {b['id']: b for seg in source['segments'] for b in seg['beats']}
    def state(bid, before_or_after, time):
        events=[{'name':name,'second':i+1.} for i,(name,_) in enumerate(motion.CUES[bid])]
        anchor=next(e['second'] for e in events if e['name']==before_or_after)
        return motion.visible_state({'effect_cues':events,'lesson':beats[bid]},anchor+time)
    assert state('b16','ask',1)[:3] == ('both_doubled','compare','bc')
    assert state('b17','current',-.01)[2] == 'bc'
    assert state('b17','current',0)[2] == 'current'
    assert state('b18','result',-.01)[2] == 'current'
    assert state('b18','result',0)[2] == 'both'
    for bid in ('b21','b22'):
        assert state(bid,'load',.01)[2] == 'none'
