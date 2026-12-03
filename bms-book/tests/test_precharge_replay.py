"""Independent boundary and sequence contracts for the teaching controller."""
import importlib.util
from pathlib import Path
import sys

import pytest

spec = importlib.util.spec_from_file_location('precharge_replay', Path(__file__).parents[1] / 'code/precharge_replay.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def started():
    c = m.Controller()
    c.tick(0, m.Sample(0))
    c.tick(20, m.Sample(20, bus_v=20, current_a=1, precharge_closed=True))
    return c


@pytest.mark.parametrize('bus,current,expected', [(43, .4, 'PRECHARGE'), (43.01, .4, 'CLOSING'),
                                                (44, .5, 'PRECHARGE'), (44, -.5, 'PRECHARGE'),
                                                (44, -.49, 'CLOSING')])
def test_joint_gate_strict_boundaries(bus, current, expected):
    c = started()
    c.tick(100, m.Sample(100, bus_v=bus, current_a=current, precharge_closed=True))
    assert c.state == expected
    assert c.main_on == (expected == 'CLOSING')


@pytest.mark.parametrize('t,state', [(499, 'CLOSING'), (500, 'FAULT'), (501, 'FAULT')])
def test_timeout_has_priority_over_voltage_gate(t, state):
    c = started()
    c.tick(t, m.Sample(t, bus_v=47, precharge_closed=True))
    assert c.state == state


@pytest.mark.parametrize('age,state', [(99, 'PRECHARGE'), (100, 'FAULT'), (101, 'FAULT')])
def test_age_uses_sample_clock_not_poll_clock(age, state):
    c = started()
    c.tick(120, m.Sample(120-age, bus_v=20, precharge_closed=True))
    assert c.state == state


@pytest.mark.parametrize('fields,reason', [({'valid':False}, 'invalid_measurement'),
    ({'pack_v':float('nan')}, 'invalid_measurement'), ({'bus_v':49}, 'voltage_plausibility'),
    ({'open_wire':True}, 'open_wire'), ({'protection_ok':False}, 'protection'),
    ({'at_ms':200}, 'invalid_timestamp'), ({'valid':1}, 'invalid_flags')])
def test_bad_data_cuts_commands_and_freezes_first_snapshot(fields, reason):
    c = started()
    kw = {'at_ms':100, 'bus_v':47, 'precharge_closed':True} | fields
    c.tick(100, m.Sample(**kw))
    assert not c.main_on and not c.precharge_on
    assert c.snapshot['reason'] == reason
    first = c.snapshot.copy()
    c.tick(110, m.Sample(110, open_wire=True))
    assert c.snapshot == first


def test_normal_feedback_order_and_overlap_from_confirmation():
    c = started()
    c.tick(100, m.Sample(100, bus_v=44, current_a=.4, precharge_closed=True))
    assert c.main_on and c.precharge_on and c.state == 'CLOSING'
    c.tick(130, m.Sample(130, bus_v=48, main_closed=True, precharge_closed=True))
    c.tick(149, m.Sample(149, bus_v=48, main_closed=True, precharge_closed=True))
    assert c.precharge_on
    c.tick(150, m.Sample(150, bus_v=48, main_closed=True, precharge_closed=True))
    assert c.state == 'OPENING' and c.main_on and not c.precharge_on
    c.tick(151, m.Sample(151, bus_v=48, main_closed=True))
    assert c.state == 'READY'


def test_missing_feedback_and_explicit_reset():
    c = started()
    c.tick(100, m.Sample(100, bus_v=44, current_a=.4, precharge_closed=True))
    c.tick(150, m.Sample(150, bus_v=47, precharge_closed=True))
    assert c.snapshot['reason'] == 'main_close_feedback_timeout'
    c.tick(160, m.Sample(160), reset=True)
    assert c.state == 'FAULT'  # request is still on
    c.tick(170, m.Sample(170, main_closed=True), reset=True, request=False)
    assert c.state == 'FAULT'
    c.tick(180, m.Sample(180), reset=True, request=False)
    assert c.state == 'IDLE'
    c.tick(190, m.Sample(190))
    assert c.state == 'PRECHARGE'


def test_transfer_condition_lost_after_command_cancels_both():
    c = started()
    c.tick(100, m.Sample(100, bus_v=44, current_a=.4, precharge_closed=True))
    c.tick(110, m.Sample(110, bus_v=42, precharge_closed=True))
    assert c.snapshot['reason'] == 'transfer_condition_lost'
    assert not c.main_on and not c.precharge_on


def test_live_bus_is_not_diagnosed_as_weld():
    c = m.Controller()
    c.tick(0, m.Sample(0, bus_v=47))
    assert c.snapshot['reason'] == 'initial_live_bus'
    assert not c.main_on


def test_clock_and_config_validation():
    c = started()
    with pytest.raises(ValueError):
        c.tick(20, m.Sample(20))
    for kw in ({'age_ms':0}, {'overlap_ms':-1}, {'delta_v':float('nan')}, {'feedback_ms':1.5}):
        with pytest.raises(ValueError):
            m.Config(**kw)


def test_all_published_sequences_and_fault_command_invariant():
    expected = {'normal':'READY', 'voltage_equal':'PRECHARGE', 'voltage_above_delta':'PRECHARGE',
                'current_equal':'PRECHARGE', 'current_above':'PRECHARGE', 'invalid':'FAULT',
                'stale':'FAULT', 'before_timeout':'CLOSING', 'at_timeout':'FAULT', 'open_wire':'FAULT',
                'main_no_feedback':'FAULT', 'precharge_stuck':'FAULT', 'reset_retry':'PRECHARGE'}
    report = m.build_report()
    assert {r['scenario']:r['final']['state'] for r in report['rows']} == expected
    for row in report['rows']:
        for event in row['trace']:
            if event['state'] == 'FAULT':
                assert not event['main_on'] and not event['precharge_on']


@pytest.mark.parametrize('field', ['pack_v', 'bus_v', 'current_a'])
@pytest.mark.parametrize('value', ['48.0', None, True, False, 10**400])
def test_malformed_numeric_sample_faults_instead_of_leaving_commands_on(field, value):
    c = started()
    fields = {'at_ms': 30, 'bus_v': 47, 'precharge_closed': True, field: value}
    result = c.tick(30, m.Sample(**fields))
    assert result['state'] == 'FAULT'
    assert result['reason'] == 'invalid_measurement'
    assert not result['main_on'] and not result['precharge_on']


@pytest.mark.parametrize('at_ms,expected', [(49, 'CLOSING'), (50, 'FAULT'), (51, 'FAULT')])
def test_first_precharge_feedback_must_arrive_before_deadline(at_ms, expected):
    c = m.Controller()
    c.tick(0, m.Sample(0))
    result = c.tick(at_ms, m.Sample(at_ms, bus_v=47, precharge_closed=True))
    assert result['state'] == expected
    if expected == 'FAULT':
        assert result['reason'] == 'precharge_close_feedback_timeout'
        assert not result['precharge_on']


def test_confirmed_precharge_feedback_loss_is_immediate():
    c = started()
    result = c.tick(30, m.Sample(30, bus_v=25, precharge_closed=False))
    assert result['reason'] == 'precharge_feedback_lost'
    assert not result['main_on'] and not result['precharge_on']


def test_precommand_snapshot_cannot_confirm_any_contactor_action():
    c = m.Controller()
    c.tick(100, m.Sample(100))
    result = c.tick(110, m.Sample(99, bus_v=47, precharge_closed=True))
    assert result['state'] == 'PRECHARGE'
    assert c.precharge_confirmed_ms is None
    c.tick(120, m.Sample(120, bus_v=47, precharge_closed=True))
    result = c.tick(130, m.Sample(119, bus_v=47, precharge_closed=True, main_closed=True))
    assert result['state'] == 'CLOSING'
    assert c.confirmed_ms is None
    c.tick(140, m.Sample(140, bus_v=47, precharge_closed=True, main_closed=True))
    result = c.tick(160, m.Sample(160, bus_v=47, precharge_closed=True, main_closed=True))
    assert result['state'] == 'OPENING'
    result = c.tick(170, m.Sample(159, bus_v=47, precharge_closed=False, main_closed=True))
    assert result['state'] == 'OPENING'
    result = c.tick(180, m.Sample(180, bus_v=47, precharge_closed=False, main_closed=True))
    assert result['state'] == 'READY'


def test_prefault_snapshot_cannot_clear_latch():
    c = started()
    c.tick(30, m.Sample(30, open_wire=True))
    assert c.tick(40, m.Sample(10), request=False, reset=True)['state'] == 'FAULT'
    assert c.tick(50, m.Sample(30), request=False, reset=True)['state'] == 'FAULT'
    assert c.tick(60, m.Sample(60), request=False, reset=True)['state'] == 'IDLE'


@pytest.mark.parametrize('fields', [{'bus_v': 42}, {'current_a': .5}])
def test_transfer_gate_remains_required_until_open_feedback_confirms_ready(fields):
    c = m.Controller()
    for t, sample, flags in m.scenarios()['normal'][:-1]:
        c.tick(t, sample, **flags)
    assert c.state == 'OPENING'
    result = c.tick(140, m.Sample(**({'at_ms': 140, 'bus_v': 48,
                                     'main_closed': True} | fields)))
    assert result['state'] == 'FAULT'
    assert result['reason'] == 'transfer_condition_lost'
    assert not result['main_on'] and not result['precharge_on']


@pytest.mark.parametrize('fields', [{'delta_v': True}, {'current_a': '0.5'},
                                   {'minimum_rise_v': None}, {'initial_bus_fraction': '.1'}])
def test_malformed_config_numbers_are_rejected(fields):
    with pytest.raises(ValueError):
        m.Config(**fields)
