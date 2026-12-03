"""Numerical contracts for the chapter 15 reconstruction experiment."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def evidence(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "bms-book/code"))
    import ic_sampling_evidence
    return ic_sampling_evidence


def test_nonuniform_samples_reconstruct_linear_charge_at_midpoints(evidence):
    voltage = np.array([3.2, 3.23, 3.31, 3.45, 3.6])
    grid = np.linspace(3.2, 3.6, 9)
    result = evidence.reconstruct_ic(voltage, 2.5 * voltage - 8, grid)
    assert result["voltage_v"] == pytest.approx(np.arange(3.225, 3.6, .05))
    assert result["raw_ah_per_v"] == pytest.approx(np.full(8, 2.5))
    assert result["raw_area_ah"] == pytest.approx(1.0)
    assert result["filtered_area_ah"] == pytest.approx(1.0)


def test_raw_segment_area_matches_only_the_selected_window(evidence):
    v = np.linspace(3.2, 3.9, 141)
    q = (v - 3.2) ** 3 + .0002 * np.sin(np.arange(len(v)))
    grid = np.linspace(3.3, 3.8, 101)
    result = evidence.reconstruct_ic(v, q, grid, smoothing_points=11)
    expected = np.interp(3.8, v, q) - np.interp(3.3, v, q)
    assert result["raw_area_ah"] == pytest.approx(expected, abs=1e-14)
    assert result["input_delta_ah"] == pytest.approx(expected)
    assert result["smoothing_span_v"] == pytest.approx(.05)


def test_filter_matches_independent_local_polynomial_fit(evidence):
    v = np.linspace(3.2, 3.9, 141)
    q = .1 * np.sin(8 * v) + .0003 * np.cos(127 * v)
    result = evidence.reconstruct_ic(v, q, v, smoothing_points=11)
    raw = np.asarray(result["raw_ah_per_v"])
    # Independent least-squares polynomial, not another savgol_filter call.
    x = np.arange(-5, 6, dtype=float)
    design = np.column_stack([x ** power for power in range(4)])
    expected = np.linalg.lstsq(design, raw[45:56], rcond=None)[0][0]
    assert result["filtered_ah_per_v"][50] == pytest.approx(expected, abs=1e-12)


def test_filter_does_not_renormalize_area_or_clip_negative_values(evidence):
    v = np.linspace(3.2, 3.9, 15)
    q = np.zeros(15)
    q[1:] = 1.0
    result = evidence.reconstruct_ic(v, q, v, smoothing_points=7)
    assert result["raw_area_ah"] == pytest.approx(1.0)
    assert result["filtered_area_ah"] != pytest.approx(result["raw_area_ah"], abs=1e-3)
    assert min(result["filtered_ah_per_v"]) < 0


@pytest.mark.parametrize("v,q,grid", [
    ([3.2], [0], [3.2]),
    ([3.2, 3.2], [0, 1], [3.2, 3.3]),
    ([3.3, 3.2], [0, 1], [3.2, 3.3]),
    ([3.2, 3.4, 3.3], [0, 1, 2], [3.2, 3.3]),
    ([3.2, np.nan], [0, 1], [3.2, 3.3]),
    ([3.2, 3.4], [0, np.inf], [3.2, 3.4]),
    ([3.2, 3.4], [0], [3.2, 3.4]),
    ([[3.2, 3.4]], [[0, 1]], [3.2, 3.4]),
    ([3.2, 3.4], [0, 1], [3.1, 3.4]),
    ([3.2, 3.4], [0, 1], [3.2, 3.5]),
    ([3.2, 3.4], [0, 1], [3.2, 3.21, 3.4]),
])
def test_bad_branches_grids_and_extrapolation_are_rejected(evidence, v, q, grid):
    with pytest.raises(ValueError):
        evidence.reconstruct_ic(v, q, grid)


@pytest.mark.parametrize("window", [-1, 2, 4, 3.5, True, 101])
def test_invalid_smoothing_window_is_rejected(evidence, window):
    v = np.linspace(3.2, 3.9, 21)
    with pytest.raises(ValueError):
        evidence.reconstruct_ic(v, v, v, smoothing_points=window)


def test_denominator_sign_risk_uses_distribution_not_linear_scatter(evidence):
    from scipy.stats import norm
    for step in (.002, .005, .010):
        row = evidence.denominator_risk(step, .001)
        assert row["nonpositive_probability"] == pytest.approx(norm.cdf(-step / np.sqrt(2e-6)))
    assert evidence.denominator_risk(.002, .001)["nonpositive_probability"] == pytest.approx(.0786496035)


@pytest.mark.parametrize("step,sigma", [(0, .001), (.002, 0), (-1, .001), (.002, -1),
                                       (np.nan, .001), (.002, np.inf)])
def test_denominator_risk_rejects_invalid_inputs(evidence, step, sigma):
    with pytest.raises(ValueError):
        evidence.denominator_risk(step, sigma)


def test_parabolic_peak_and_boundary_failure(evidence):
    v = np.linspace(3.3, 3.5, 41)
    y = 2 - 100 * (v - 3.407) ** 2
    assert evidence.peak_position(v, y, (3.3, 3.5)) == pytest.approx(3.407)
    with pytest.raises(ValueError, match="boundary"):
        evidence.peak_position(v, v, (3.3, 3.5))


def test_report_pairs_same_noise_and_exposes_smoothing_bias(evidence):
    report = evidence.build_report()
    assert report["synthetic"] is True
    assert report["trials"] == 2000
    rows = report["smoothing"]
    assert [row["window_points"] for row in rows] == [0, 11, 41]
    assert all(row["valid_trials"] + row["rejected_trials"] == 2000 for row in rows)
    assert rows[1]["peak_std_mv"] < rows[0]["peak_std_mv"]
    assert abs(rows[2]["noiseless_height_error_pct"]) > abs(rows[1]["noiseless_height_error_pct"])
    assert report["raw_noise_std_ah_per_v"] == pytest.approx(np.sqrt(2) * .0002 / .005)


def test_cli_writes_reproducible_report(tmp_path):
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "bms-book/code/ic_sampling_evidence.py"),
         "--out", str(tmp_path)], capture_output=True, text=True, encoding="utf-8", check=True,
    )
    report = json.loads((tmp_path / "ic-sampling-report.json").read_text(encoding="utf-8"))
    assert report["seed"] == 1515
    assert "synthetic" in result.stdout
