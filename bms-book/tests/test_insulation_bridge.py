"""Reader-facing parameter edits for the chapter 32 insulation demo."""
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
from pathlib import Path
import sys
import math

import pytest

DEMO = Path(__file__).resolve().parents[1] / "code" / "insulation_bridge.py"


def run_demo(**overrides):
    spec = importlib.util.spec_from_file_location("insulation_bridge", DEMO)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for name, value in overrides.items():
        setattr(module, name, value)
    if "U" in overrides:
        # Editing the source constant also re-evaluates this derived constant.
        module.__dict__["U_HALF"] = module.__dict__["U"] / 2.0
    output = StringIO()
    with redirect_stdout(output):
        exit_code = module.main()
    return exit_code, output.getvalue()


def test_default_output_keeps_the_published_reference_numbers():
    exit_code, output = run_demo()

    assert exit_code == 0
    assert "U = 400 V, Rb = 100 kohm" in output
    assert "40 kohm (100 ohm/V), C_Y = 1.0 uF" in output
    assert "largest case-specific 5*tau: 0.416667 s" in output
    assert "healthy-limit wait budget per measurement: 0.500000 s" in output
    assert "[PASS] 11/11 checks" in output


def test_halving_bridge_resistance_recomputes_the_wait_gate():
    exit_code, output = run_demo(RB=50e3)

    assert exit_code == 0
    assert "Rb = 50 kohm" in output
    assert "largest case-specific 5*tau: 0.227273 s" in output
    assert "healthy-limit wait budget per measurement: 0.250000 s" in output
    assert "[PASS] 11/11 checks" in output


def test_larger_total_y_capacitance_scales_case_wait_and_limit_budget():
    exit_code, output = run_demo(C_Y=10e-6)

    assert exit_code == 0
    assert "C_Y = 10.0 uF" in output
    assert "largest case-specific 5*tau: 4.166667 s" in output
    assert "healthy-limit wait budget per measurement: 5.000000 s" in output
    assert "[PASS] 11/11 checks" in output


@pytest.mark.parametrize("rp,rm,req,wait", [
    (500e3, math.inf, 83333.33333333333, .4166666666666667),
    (40e3, math.inf, 28571.428571428572, .14285714285714285),
    (100e3, 100e3, 33333.33333333333, .16666666666666666),
    (500e3, 500e3, 71428.57142857143, .35714285714285715),
    (math.inf, math.inf, 100000.0, .5),
])
def test_parallel_resistance_against_fixed_independent_values(rp, rm, req, wait):
    run_demo()
    result = sys.modules["insulation_bridge"].tau_wait(rp, rm)
    assert result == pytest.approx((req, wait / 5, wait), rel=1e-12)


def test_tau_matches_two_capacitor_kcl_transient_after_rail_source_is_zeroed():
    run_demo()
    module = sys.modules["insulation_bridge"]
    # Direct KCL: both rails share one voltage after source deactivation.
    # Split the TOTAL 1uF asymmetrically; the two capacitor currents add.
    cp, cm = .3e-6, .7e-6
    tau = module.tau_wait(500e3, 200e3)[1]
    voltage = 1.0
    dt = tau / 10000
    for _ in range(10000):
        currents = (voltage / 100e3, voltage / 500e3, voltage / 200e3)
        voltage -= dt * sum(currents) / (cp + cm)
    assert voltage == pytest.approx(math.exp(-1), abs=2e-5)


def test_changing_fault_threshold_changes_the_case_b_verdict():
    exit_code, output = run_demo(R_FAULT=15e3)

    assert exit_code == 0
    assert "fault threshold min(R+, R-) <= 15 kohm" in output
    case_b = output.split("case B 40kohm", 1)[1].split("case C symmetric", 1)[0]
    assert "-> NORMAL" in case_b
    assert "[PASS] 11/11 checks" in output


def test_changing_pack_voltage_reports_the_actual_ohms_per_volt():
    exit_code, output = run_demo(U=800.0)

    assert exit_code == 0
    assert "U = 800 V" in output
    assert "40 kohm (50 ohm/V)" in output
    assert "[PASS] 11/11 checks" in output
