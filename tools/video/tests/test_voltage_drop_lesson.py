import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import current_loop_model
import spec

SLUG = 'I-C00-L02-series-drop'


def test_reversing_probes_changes_sign_without_changing_the_circuit():
    base = current_loop_model.voltage_drop_evidence()['base']
    assert base['probe_readings_v'] == {'AB': 1, 'BA': -1, 'BC': 4, 'AC': 5}
    assert base['loop_steps_v'] == [0, 5, 4, 0]


def test_raising_only_r2_reduces_current_but_increases_its_drop():
    evidence = current_loop_model.voltage_drop_evidence()
    base, changed = evidence['base'], evidence['larger_r2']
    assert changed['r1_ohm'] == base['r1_ohm']
    assert changed['supply_v'] == base['supply_v']
    assert changed['r2_ohm'] == 9000
    assert changed['currents_ma'] == [0.5] * 3
    assert changed['drops_v'] == [0.5, 4.5]
    assert changed['probe_readings_v']['BC'] == 4.5


def test_content_can_be_checked_without_opening_the_production_gate(tmp_path, monkeypatch):
    source = json.loads(spec.find_spec(SLUG).read_text(encoding='utf-8'))
    source['approval']['content']['confirmed'] = False
    (tmp_path / f'{SLUG}.json').write_text(json.dumps(source), encoding='utf-8')
    monkeypatch.setattr(spec, 'LESSON_SPEC_DIR', tmp_path)
    assert spec.check(SLUG) == []
    with pytest.raises(ValueError, match='content approval'):
        spec.load_spec(SLUG)
