"""Independent physical and data-separation checks for the short-pulse example."""
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def evidence():
    import importlib.util
    spec = importlib.util.spec_from_file_location("identifiability_evidence", ROOT / "bms-book/code/identifiability_evidence.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def report(evidence):
    return evidence.build_report()


def test_exact_one_time_constant_and_recovery(evidence):
    # At tau, the RC reaches 1-exp(-1) of I*R; another tau without current
    # retains exp(-1) of that value. Independent scalar circuit calculation.
    tau = .016 * 2200
    result = evidence.polarization([0, tau, 2*tau], .016, 2200, tau)
    amplitude = 3 * .016 * (1 - math.exp(-1))
    assert result == pytest.approx([0, amplitude, amplitude / math.e], abs=1e-14)
    assert evidence.polarization([0, tau], .016, 2200, tau, -3) == pytest.approx(-result[:2])


def test_short_time_slope_does_not_identify_resistance(evidence):
    for r in [.008, .016, .032, .04]:
        t = 1e-5
        derivative = evidence.polarization([0, t], r, 2200., 1.)[1] / t
        assert derivative == pytest.approx(3/2200, rel=1e-6)


def test_candidates_fit_short_but_separate_on_untouched_long_pulse(report):
    a, b = report["candidates"]
    assert b["r1_ohm"] == 2*a["r1_ohm"]
    assert b["c1_f"] == a["c1_f"]
    assert abs(a["train_rmse_mv"]-b["train_rmse_mv"]) < .01
    assert a["holdout_rmse_mv"] < .3
    assert b["holdout_rmse_mv"] > 7
    assert b["recovery_30s_mv"]-a["recovery_30s_mv"] > 10


def test_parameters_and_predictions_do_not_follow_measurement_noise(evidence, report):
    changed = evidence.build_report(seed=999)
    assert changed["training"]["observed_v"] != report["training"]["observed_v"]
    assert changed["holdout"]["observed_v"] != report["holdout"]["observed_v"]
    for original, noisy in zip(report["candidates"], changed["candidates"], strict=True):
        for key in ["r1_ohm", "c1_f", "short_prediction_v", "holdout_prediction_v"]:
            assert noisy[key] == original[key]
        assert noisy["holdout_rmse_mv"] != original["holdout_rmse_mv"]


def test_training_grid_contains_true_noiseless_minimum(evidence):
    t = np.arange(21)*.1
    y = evidence.polarization(t, .016, 2200, 1)
    cost = evidence.objective_grid(t, y, [.008,.016,.032], [2000,2200,2400], 1, .0002)
    assert cost[1,1] == 0
    assert np.count_nonzero(cost == 0) == 1
    assert np.all(cost >= 0)


def test_scaled_sensitivity_matches_analytic_derivatives(evidence):
    t = np.arange(301)*.5
    r, c, pulse, sigma = .016, 2200., 30., .0002
    x = np.minimum(t, pulse)/(r*c)
    y = np.maximum(t-pulse, 0)/(r*c)
    ex = np.exp(-x)
    common = 3*r*np.exp(-y)
    dr = common*((1-ex)*(1+y)-x*ex)
    dc = common*((1-ex)*y-x*ex)
    expected = np.linalg.svd(np.column_stack([dr, dc])/sigma/math.sqrt(len(t)), compute_uv=False)
    actual = evidence.scaled_sensitivity(t, pulse)
    assert actual["singular_values"] == pytest.approx(expected, rel=2e-8)


@pytest.mark.parametrize("times,r,c,pulse", [
    ([],.016,2200,1), ([1,0],.016,2200,1), ([0,0],.016,2200,1),
    ([-1,0],.016,2200,1), ([0,float('nan')],.016,2200,1),
    ([0,1],0,2200,1), ([0,1],.016,-1,1), ([0,1],.016,2200,0),
    ([0,1],float('inf'),2200,1), ([[0,1]],.016,2200,1),
])
def test_invalid_physical_inputs_fail(evidence, times, r, c, pulse):
    with pytest.raises(ValueError):
        evidence.polarization(times,r,c,pulse)


@pytest.mark.parametrize("observation,rs,cs,sigma", [
    ([0],[.01,.02],[1000,2000],.001),
    ([0,np.nan],[.01,.02],[1000,2000],.001),
    ([0,0],[.02,.01],[1000,2000],.001),
    ([0,0],[.01,.02],[1000],.001),
    ([0,0],[.01,.02],[1000,2000],0),
    ([0,0],[.01,np.inf],[1000,2000],.001),
])
def test_invalid_objective_inputs_fail(evidence,observation,rs,cs,sigma):
    with pytest.raises(ValueError):
        evidence.objective_grid([0,1],observation,rs,cs,1,sigma)


def test_exports_and_published_values_share_report(evidence,report):
    json.dumps(report, allow_nan=False)
    svg = evidence.render_svg(report)
    assert ET.fromstring(svg).tag.endswith('svg')
    assert svg == (ROOT/'bms-book/assets/identifiability-evidence.svg').read_text(encoding='utf-8')
    text = (ROOT/'bms-book/book/13-HPPC参数辨识.md').read_text(encoding='utf-8')
    published = text.split('<!-- evidence:identifiability:start -->\n',1)[1].split('\n<!-- evidence:identifiability:end -->',1)[0]
    assert published == evidence.render_markdown(report)
