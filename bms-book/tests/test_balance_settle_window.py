"""Charge conservation and RC state regressions for chapter 9."""
import importlib.util
import math
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "balance_settle_window", Path(__file__).parents[1] / "code/balance_settle_window.py")
model = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(model)


def test_capacity_mismatch_does_not_accumulate_in_equal_ah_cycles():
    history = model.equal_ah_cycles(cycles=100)
    for discharged, charged in history:
        assert discharged == pytest.approx((.1, 0))
        assert charged == pytest.approx((10, 9.9))
        assert sum(charged) - sum(discharged) == pytest.approx(19.8)


def test_daily_budget_counts_losses_and_initial_recovery_separately():
    assert model.daily_balance_demand(19.8, 0, 0, 0) == 0
    assert model.daily_balance_demand(19.8, .001, .001, .0005, .1, 10) == pytest.approx(.0658)
    assert model.daily_balance_demand(19.8, .001, .001, .0005, .1, 5) == pytest.approx(.0758)


def test_ohmic_step_does_not_become_polarization_initial_state():
    assert model.polarization_after_off(0) == pytest.approx(.0027)
    assert model.polarization_after_off(45) == pytest.approx(.0009932744911628943)
    assert model.tail_wait_s(.0027, .002, 45) == pytest.approx(13.5047066602652)
    # Ideal terminal offset immediately before/after switching differs by IR0.
    before = .180 * .100 + model.polarization_after_off(0)
    after = model.polarization_after_off(0)
    assert before - after == pytest.approx(.018)
    assert .030 - after == pytest.approx(.0273)  # cannot infer 12mV after OFF


def test_finite_bleed_matches_direct_rc_differential_equation():
    r, c, current = .015, 3000, .180
    voltage, dt = 0.0, .001
    for _ in range(10000):
        voltage += dt * (current - voltage / r) / c
    assert model.polarization_after_off(0, on_s=10) == pytest.approx(voltage, abs=1e-8)
    for _ in range(45000):
        voltage -= dt * voltage / (r * c)
    assert model.polarization_after_off(45, on_s=10) == pytest.approx(voltage, abs=1e-8)
    assert voltage < .0027 / math.e


def test_zero_duration_and_already_below_threshold_need_no_tail_wait():
    assert model.polarization_after_off(0, on_s=0) == 0
    assert model.tail_wait_s(.001, .002, 45) == 0
    assert model.tail_wait_s(0, .002, 45) == 0


@pytest.mark.parametrize('bad', [math.nan, math.inf, -math.inf])
def test_nonfinite_editable_parameters_are_rejected(bad):
    with pytest.raises(ValueError):
        model.equal_ah_cycles(capacities=(10, bad))
    with pytest.raises(ValueError):
        model.equal_ah_cycles(throughput_ah=bad)
    with pytest.raises(ValueError):
        model.polarization_after_off(bad)
    for key in ('current_a', 'r1_ohm', 'c1_f'):
        with pytest.raises(ValueError):
            model.polarization_after_off(0, **{key: bad})
    for values in ((bad,.002,45),(.0027,bad,45),(.0027,.002,bad)):
        with pytest.raises(ValueError):
            model.tail_wait_s(*values)
    if bad != math.inf:  # +inf deliberately selects the steady-state limit
        with pytest.raises(ValueError):
            model.polarization_after_off(0, on_s=bad)


@pytest.mark.parametrize('kwargs', [{'cycles':True},{'cycles':-1},{'cycles':1.5},
                                  {'throughput_ah':10},{'capacities':(0,9.9)}])
def test_invalid_cycle_inputs_fail(kwargs):
    with pytest.raises(ValueError):
        model.equal_ah_cycles(**kwargs)
