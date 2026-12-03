import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import circuit_pronunciation
import current_loop_model
import loaded_divider_motion as motion
import spec


def test_transfer_problem_conserves_current_before_rounding():
    model = current_loop_model.loaded_divider_evidence()['loaded_100k']
    assert model['vout_v'] == pytest.approx(40/7)
    assert [model[k] for k in ('source_ma','lower_ma','load_ma')] == pytest.approx([22/35,20/35,2/35])
    assert model['source_ma'] == pytest.approx(model['lower_ma']+model['load_ma'])


def test_subtitles_keep_the_approved_designators_while_the_voice_reads_the_nodes():
    line = '穿过 R2 回到 B，R1 在上。in 和 out 是节点。'
    spoken, ipa = circuit_pronunciation.readings(line)
    assert len(spoken) == len(line)
    assert spoken == '穿过 R二 回到 B，R一 在上。in 和 out 是节点。'
    assert ''.join(ipa[i] for i in sorted(ipa)) == 'ˈɪnˈaʊt'
    assert circuit_pronunciation.readings('R12 pin output') == ('R12 pin output', {})


def test_transfer_prediction_does_not_expose_a_meter_value_until_spoken():
    source=json.loads(spec.find_spec(motion.art.SLUG).read_text(encoding='utf-8'))
    beats={b['id']: b for s in source['segments'] for b in s['beats']}
    assert all(s[2]=='guess' for _,s in motion.states(beats['b17']))
    beat={'lesson':beats['b18'], 'effect_cues':[{'name':'meter','second':5.0}]}
    assert motion.visible_state(beat,4.999)[2]=='guess'
    assert motion.visible_state(beat,5.0)[2]=='voltage'
    assert not motion.LEDGER.get('b18')
