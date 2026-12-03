"""Reader-visible contracts for the chapter 11 CC-CV parameter experiments."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "code"


def load():
    name = "_cccv_charge_under_test"
    spec = importlib.util.spec_from_file_location(name, ROOT / "cccv_charge.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_main(module, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = module.main(**kwargs)
    return status, output.getvalue()


def test_default_demo_keeps_published_values():
    module = load()
    status, output = run_main(module)

    assert status == 0
    assert "48 min" in output
    assert "29 min" in output
    assert "SOC 才到 0.80" in output
    assert "触发时物理 SOC 真值 0.95" in output
    assert "按协议把显示 SOC 锚到 100%" in output
    assert "不是把物理 SOC 改成 1" in output
    assert "BMS 才把 SOC 校准到 100%" not in output
    assert output.count("[PASS]") == 12
    assert "[FAIL]" not in output


@pytest.mark.parametrize(
    ("attribute", "value", "expected"),
    [
        ("R0", 0.100, ("39 min", "51 min", "SOC 才到 0.66")),
        ("I_CUT", 0.20, ("截止 0.20 A（0.10C）", "22 min")),
        ("I_CC", 0.40, ("CC 段 0.4 A（0.2C）", "截止 0.10 A（0.05C）")),
    ],
)
def test_edited_parameter_demo_reports_current_case_and_passes(attribute, value, expected):
    module = load()
    setattr(module, attribute, value)

    status, output = run_main(module)

    assert status == 0
    assert output.count("[PASS]") == 12
    assert "[FAIL]" not in output
    for text in expected:
        assert text in output


def test_short_horizon_does_not_report_a_fake_cv_transition():
    module = load()

    result = module.simulate_cccv(t_max_s=1.0)

    assert result["t_sw_s"] == 1.0
    assert result["switched"] is False
    assert result["completed"] is False


def test_unreachable_voltage_limit_fails_without_claiming_a_transition():
    module = load()
    attribute = "I_CC"
    setattr(module, attribute, 0.0)

    status, output = run_main(module)

    assert status == 1
    assert "不能把仿真上限当作转恒压时刻" in output
    assert "120 min 内未到 4.20 V" in output
    assert "[E2 恒压段]" not in output
    assert "[FAIL] 事件完整" in output


def test_parameter_mutation_does_not_replace_shared_demo_module():
    shared = sys.modules.get("cccv_charge")
    module = load()
    attribute = "I_CC"
    setattr(module, attribute, 0.0)

    assert sys.modules.get("cccv_charge") is shared


def test_cv_timeout_does_not_claim_cutoff_or_soc_calibration():
    module = load()

    status, output = run_main(module, t_max_s=3000.0)

    assert status == 1
    assert "尚未截止" in output
    assert "CV 段尚未达到截止电流" in output
    assert "当前物理 SOC" in output
    assert "不能按协议把显示 SOC 锚到 100%" in output
    assert "触发时真值" not in output
    assert "BMS 才把 SOC 校准到 100%" not in output


@pytest.mark.parametrize("horizon", [0.5, 1.25])
def test_fractional_cc_horizon_preserves_time_and_charge(horizon):
    module = load()

    result = module.simulate_cccv(horizon)

    assert result["t_cut_s"] == horizon
    assert result["t_sw_s"] == horizon
    assert result["ah_cc"] == pytest.approx(module.I_CC * horizon / 3600.0)
    assert result["s_sw"] == pytest.approx(result["ah_cc"] / module.Q_AH)
    assert result["ah_cv"] == 0.0
    assert result["switched"] is False
    assert result["completed"] is False


def test_fractional_cv_horizon_integrates_only_remaining_time():
    module = load()
    start = module.simulate_cccv(3000.0)
    following = module.simulate_cccv(3001.0)

    halfway = module.simulate_cccv(3000.5)

    assert halfway["t_cut_s"] == 3000.5
    assert halfway["s_cut"] == pytest.approx((start["s_cut"] + following["s_cut"]) / 2)
    assert halfway["ah_cv"] == pytest.approx((start["ah_cv"] + following["ah_cv"]) / 2)
    assert halfway["switched"] is True
    assert halfway["completed"] is False


def test_voltage_transition_is_detected_at_horizon():
    module = load()

    before = module.simulate_cccv(2879.0)
    at_event = module.simulate_cccv(2880.0)

    assert before["switched"] is False
    assert at_event["switched"] is True
    assert at_event["completed"] is False
    assert at_event["t_sw_s"] == at_event["t_cut_s"] == 2880.0
    assert at_event["ah_cv"] == 0.0


def test_cutoff_at_horizon_matches_longer_observation():
    module = load()
    full = module.simulate_cccv()

    before = module.simulate_cccv(full["t_cut_s"] - module.DT)
    at_event = module.simulate_cccv(full["t_cut_s"])

    assert before["completed"] is False
    assert before["i_cut"] > module.I_CUT
    assert at_event == full
    status, output = run_main(module, t_max_s=full["t_cut_s"])
    assert status == 0
    assert "触发时物理 SOC 真值 0.95" in output


def test_timeout_current_describes_the_returned_endpoint():
    module = load()
    # In one second of CV, the Euler charge increment uses the current at
    # the start of that interval. It independently exposes the preceding
    # endpoint's current, without copying the RC update equations here.
    start = module.simulate_cccv(3000.0)
    following = module.simulate_cccv(3001.0)

    assert start["i_cut"] == pytest.approx(
        (following["ah_cv"] - start["ah_cv"]) * 3600.0, abs=1e-9,
    )


def test_zero_horizon_reports_incomplete_without_crashing():
    module = load()

    result = module.simulate_cccv(0.0)
    status, output = run_main(module, t_max_s=0.0)

    assert result["t_cut_s"] == 0.0
    assert result["ah_cc"] == result["ah_cv"] == 0.0
    assert result["switched"] is result["completed"] is False
    assert status == 1
    assert "0 min 内未到 4.20 V" in output
    assert "[E2 恒压段]" not in output
    assert "[FAIL] 事件完整" in output


@pytest.mark.parametrize("horizon", [-1.0, float("nan"), float("inf"), -float("inf")])
def test_invalid_horizon_is_rejected(horizon):
    module = load()

    with pytest.raises(ValueError, match="t_max_s"):
        module.simulate_cccv(horizon)


@pytest.mark.parametrize("step", [0.0, -1.0, float("nan"), float("inf"), -float("inf")])
def test_invalid_step_is_rejected_before_simulation(step):
    module = load()
    module.DT = step

    # No elapsed time keeps a missing guard from hanging the test itself.
    with pytest.raises(ValueError, match="DT"):
        module.simulate_cccv(0.0)

