"""Independent physical checks for the continuous-window teaching envelope."""
from dataclasses import replace
import json
import math
from pathlib import Path

import pytest


@pytest.fixture
def model(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "code"))
    import sop_uncertainty
    return sop_uncertainty


def test_soc_limit_matches_independent_ah_balance(model):
    cell = model.Cell(soc=.12)
    result = model.current_limit([cell], 30)
    expected = (.12 - .1) * 3600 * 3 / 30
    assert result["current_a"] == pytest.approx(expected, abs=1e-6)
    assert result["binding"] == ["soc"]
    shifted = model.forecast(replace(cell, soc=.11), result["current_a"], 30)
    assert shifted["end_soc"] == pytest.approx(.09, abs=1e-8)
    assert not shifted["feasible"]


@pytest.mark.parametrize("u0,current", [(0., 8.), (-.08, 8.), (-.3, 0.), (-.3, 8.)])
def test_envelope_contains_independent_small_step_ode(model, u0, current):
    cell = model.Cell(soc=.6, u_rc_v=u0, temperature_c=30)
    horizon, step = 30., .005
    result = model.forecast(cell, current, horizon)
    soc, u, temperature = cell.soc, cell.u_rc_v, cell.temperature_c
    voltages = [3.35 + .8 * soc - current * cell.r0_ohm + u]
    temperatures = [temperature]
    for _ in range(round(horizon / step)):
        heat = current**2 * cell.r0_ohm + u**2 / cell.r1_ohm
        temperature += step * (heat - (temperature - cell.ambient_c) / cell.thermal_resistance_kw) / cell.thermal_capacity_jk
        u += step * (-u / (cell.r1_ohm * cell.c1_f) - current / cell.c1_f)
        soc -= current * step / (3600 * cell.capacity_ah)
        voltages.append(3.35 + .8 * soc - current * cell.r0_ohm + u)
        temperatures.append(temperature)
    assert min(voltages) == pytest.approx(result["min_voltage_v"], abs=2e-5)
    assert max(temperatures) <= result["max_temperature_upper_c"] + 2e-5
    assert soc == pytest.approx(result["end_soc"], abs=1e-10)


def test_steady_rc_gives_exact_lumped_thermal_solution(model):
    current, horizon = 8., 123.45
    cell = model.Cell(u_rc_v=-current * .016)
    result = model.forecast(cell, current, horizon)
    heat = current**2 * (cell.r0_ohm + cell.r1_ohm)
    expected = 25 + heat * (1 - math.exp(-horizon / 120))
    assert result["max_temperature_upper_c"] == pytest.approx(expected)
    assert result["heat_upper_w"] == pytest.approx(heat)


def test_initial_polarization_energy_heats_even_at_zero_current(model):
    result = model.forecast(model.Cell(u_rc_v=-.3), 0, 30)
    assert result["heat_upper_w"] == pytest.approx(.3**2 / .016)
    assert result["max_temperature_upper_c"] > 25


def test_initial_voltage_and_temperature_are_never_skipped(model):
    cold_voltage = model.Cell(soc=.8, u_rc_v=-1.0)
    forecast = model.forecast(cold_voltage, 0, 120)
    assert forecast["min_voltage_v"] == pytest.approx(2.99)
    assert model.current_limit([cold_voltage], 120)["current_a"] is None
    hot = model.Cell(temperature_c=41., ambient_c=20.)
    assert model.forecast(hot, 0, 120)["max_temperature_upper_c"] == 41
    assert not model.current_limit([hot], 120)["feasible"]


def test_soc_is_not_clipped_and_current_cap_is_enforced(model):
    result = model.forecast(model.Cell(soc=.11), 30, 120)
    assert result["end_soc"] < 0
    assert result["margins"]["current"] < 0
    result = model.current_limit([model.Cell(soc=.9, u_rc_v=0)], 1,
                                 model.Limits(current_max_a=2))
    assert result["current_a"] == 2
    assert result["binding"] == ["current"]


def test_more_current_cannot_relax_declared_constraints(model):
    for cell in [model.Cell(), model.Cell(u_rc_v=-.4, temperature_c=39)]:
        previous = model.forecast(cell, 0, 30)["margins"]
        for current in range(1, 16):
            margins = model.forecast(cell, current, 30)["margins"]
            assert all(margins[key] <= previous[key] + 1e-12 for key in margins)
            previous = margins


@pytest.mark.parametrize("field,value", [("soc", -1), ("soc", 1.1), ("soc", True),
    ("u_rc_v", .01), ("capacity_ah", 0), ("r0_ohm", -1), ("r1_ohm", 0),
    ("c1_f", 0), ("thermal_resistance_kw", 0), ("thermal_capacity_jk", 0),
    ("temperature_c", -273.15), ("ambient_c", float("nan")), ("r0_ohm", float("inf"))])
def test_invalid_model_inputs_fail(model, field, value):
    with pytest.raises(ValueError):
        model.forecast(replace(model.Cell(), **{field: value}), 2, 30)


@pytest.mark.parametrize("horizon,current", [(0, 1), (-1, 1), (float("inf"), 1),
    (float("nan"), 1), (30, -1), (30, float("nan")), (30, True)])
def test_invalid_prediction_inputs_fail(model, horizon, current):
    with pytest.raises(ValueError):
        model.forecast(model.Cell(), current, horizon)


def test_empty_set_and_invalid_solver_tolerance_fail(model):
    with pytest.raises(ValueError):
        model.current_limit([], 30)
    for tolerance in (0, -1, float("nan"), True):
        with pytest.raises(ValueError):
            model.current_limit([model.Cell()], 30, tolerance_a=tolerance)


@pytest.mark.parametrize("field,value", [("soc_min", -1), ("soc_min", 1.1),
    ("voltage_min_v", 0), ("temperature_max_c", -273.15),
    ("current_max_a", -1), ("current_max_a", float("nan"))])
def test_invalid_limits_fail(model, field, value):
    with pytest.raises(ValueError):
        model.current_limit([model.Cell()], 30, replace(model.Limits(), **{field: value}))


def test_exact_zero_current_cap_can_be_feasible(model):
    result = model.current_limit([model.Cell()], 30, model.Limits(current_max_a=0))
    assert result["feasible"]
    assert result["current_a"] == 0


def test_report_all_accepted_scenarios_pass_and_nominal_counterexamples_fail(model):
    report = model.build_report()
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert report == model.build_report()
    assert [r["conservative_limit"]["binding"] for r in report["rows"]] == [["soc"], ["voltage"], ["temperature"]]
    for row in report["rows"]:
        assert len(row["scenarios"]) == 32
        assert row["nominal_violation_count"] > 0
        assert all(r["feasible"] for r in row["conservative_limit"]["rows"])
        assert row["conservative_limit"]["current_a"] < row["nominal_limit"]["current_a"]


def test_published_table_and_answer_match_report(model):
    chapter = Path(__file__).resolve().parents[1] / "book/14-SOP与热.md"
    text = chapter.read_text(encoding="utf-8")
    actual = text.split("<!-- evidence:sop:start -->\n", 1)[1].split("\n<!-- evidence:sop:end -->", 1)[0]
    assert actual == model.render_markdown(model.build_report())


def test_exercise_input_edits_recompute_question_formula_and_answer(model):
    inputs = {"estimated_soc": .30, "true_soc": .25, "capacity_ah": 2., "horizon_s": 60.}
    exercise = model.exercise_report(inputs, model.Limits(soc_min=.20))
    # Independent charge balance: 0.2 Ah over one minute is 12 A; the true
    # 0.1 Ah margin only permits 6 A. At 12 A the actual endpoint is 15%.
    assert exercise["nominal_current_a"] == pytest.approx(12)
    assert exercise["soc_only_safe_current_a"] == pytest.approx(6)
    assert exercise["true_end_soc"] == pytest.approx(.15)
    report = model.build_report()
    report["exercise"] = exercise
    rendered = model.render_markdown(report)
    assert '2 Ah 电芯估计为 30%、真实为 25%，下限 20%，放电 60 s' in rendered
    assert '若按估计放行 12 A' in rendered
    assert '25% − 12×60/(3600×2) = **15.0%**' in rendered
    assert '(25%−20%)×3600×2/60 = **6.0 A**' in rendered
    # Doubling capacity changes both current limits, not the SOC error.
    doubled = model.exercise_report(inputs | {"capacity_ah": 4.}, model.Limits(soc_min=.20))
    assert doubled["nominal_current_a"] == pytest.approx(24)
    assert doubled["soc_only_safe_current_a"] == pytest.approx(12)
    assert doubled["true_end_soc"] == pytest.approx(.15)


def test_exercise_rejects_invalid_or_already_depleted_initial_state(model):
    inputs = {"estimated_soc": .12, "true_soc": .11, "capacity_ah": 3., "horizon_s": 30.}
    for change in ({"true_soc": .09}, {"estimated_soc": float("nan")},
                   {"capacity_ah": 0}, {"horizon_s": 0}):
        with pytest.raises(ValueError):
            model.exercise_report(inputs | change)
