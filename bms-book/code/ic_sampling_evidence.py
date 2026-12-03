"""第 15 章：差分坐标、噪声与平滑的合成对照，非真实电芯精度。

借鉴 cellpy 固定提交的半循环/中点/处理配方分工，未复制其完整管线。
本实验直接复用 SciPy Savitzky–Golay 滤波器；来源与适用边界见
docs/research/2026-11-29-ic-sampling.md。
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import scipy
from scipy.signal import savgol_filter

from ic_dv import A1, MU1, V_HI, V_LO, ic_charge, ic_fresh


def _vector(values, name):
    array = np.asarray(values, dtype=float)
    if array.ndim != 1 or len(array) < 2 or not np.isfinite(array).all():
        raise ValueError(f"{name}: need at least two finite one-dimensional samples")
    return array


def reconstruct_ic(voltage_v, charge_ah, grid_v, *, smoothing_points=0):
    """单调充电片段 → 均匀电压网格 → 中点段均值 → 可选三阶 SG。

    调用方先按充电方向/工步分段；不排序、不外推、不截负值、不重归一。
    容量读数允许有噪声；电压重复或回头时应另行审查，不能强制反函数。
    """
    voltage = _vector(voltage_v, "voltage")
    charge = _vector(charge_ah, "charge")
    grid = _vector(grid_v, "grid")
    if voltage.shape != charge.shape or np.any(np.diff(voltage) <= 0):
        raise ValueError("voltage/charge must match and voltage must strictly increase")
    steps = np.diff(grid)
    step = float(steps[0])
    if step <= 0 or not np.allclose(steps, step, rtol=1e-10, atol=1e-14):
        raise ValueError("grid must be strictly increasing and uniform")
    if grid[0] < voltage[0] or grid[-1] > voltage[-1]:
        raise ValueError("grid must stay inside measured voltage coverage")
    if (isinstance(smoothing_points, bool) or not isinstance(smoothing_points, int)
            or (smoothing_points != 0 and
                (smoothing_points < 5 or smoothing_points % 2 == 0
                 or smoothing_points > len(grid) - 1))):
        raise ValueError("smoothing_points must be 0 or an odd integer >= 5 within the curve")
    interpolated = np.interp(grid, voltage, charge)
    raw = np.diff(interpolated) / steps
    filtered = (savgol_filter(raw, smoothing_points, 3, mode="interp")
                if smoothing_points else raw.copy())
    return {
        "voltage_v": ((grid[1:] + grid[:-1]) / 2).tolist(),
        "raw_ah_per_v": raw.tolist(), "filtered_ah_per_v": filtered.tolist(),
        "input_delta_ah": float(interpolated[-1] - interpolated[0]),
        "raw_area_ah": float(np.dot(raw, steps)),
        "filtered_area_ah": float(np.dot(filtered, steps)),
        "grid_step_v": step,
        "smoothing_span_v": (smoothing_points - 1) * step if smoothing_points else 0.0,
    }


def denominator_risk(step_v, sigma_v):
    """两个独立高斯电压端点的差值：线性化指标与分母非正概率分开报。"""
    if not all(math.isfinite(x) and x > 0 for x in (step_v, sigma_v)):
        raise ValueError("step_v and sigma_v must be finite and positive")
    return {
        "step_mv": step_v * 1000,
        "linear_relative_scale": math.sqrt(2) * sigma_v / step_v,
        "nonpositive_probability": .5 * math.erfc(step_v / (2 * sigma_v)),
    }


def peak_position(voltage_v, values, search_window):
    """预定窗口内取最大值，再在三个相邻点上作抛物线插值；边界峰拒绝。"""
    voltage, curve = _vector(voltage_v, "voltage"), _vector(values, "values")
    if voltage.shape != curve.shape:
        raise ValueError("voltage/values must match")
    steps = np.diff(voltage)
    if steps[0] <= 0 or not np.allclose(steps, steps[0], rtol=1e-10, atol=1e-14):
        raise ValueError("peak grid must be uniform and increasing")
    selected = np.flatnonzero((voltage >= search_window[0]) & (voltage <= search_window[1]))
    if len(selected) < 3:
        raise ValueError("search window needs at least three samples")
    i = int(selected[np.argmax(curve[selected])])
    if i == selected[0] or i == selected[-1]:
        raise ValueError("peak at search boundary: expand or review the window")
    curvature = curve[i-1] - 2 * curve[i] + curve[i+1]
    if curvature >= 0:
        raise ValueError("peak is flat or not concave")
    offset = .5 * (curve[i-1] - curve[i+1]) / curvature
    return float(voltage[i] + offset * steps[0])


def build_report():
    step, sigma_q, seed, trials = .005, .0002, 1515, 2000
    grid = np.linspace(V_LO, V_HI, 141)
    charge = np.array([ic_charge(v) for v in grid])
    midpoint = (grid[1:] + grid[:-1]) / 2
    raw = np.diff(charge) / np.diff(grid)
    # One shared noise matrix makes the processing comparisons paired.
    noise = np.random.default_rng(seed).normal(0, sigma_q, (trials, len(grid)))
    noisy = np.diff(charge + noise, axis=1) / np.diff(grid)
    search = (3.30, 3.50)
    selected = (midpoint >= search[0]) & (midpoint <= search[1])
    rows, curves = [], {}
    for window in (0, 11, 41):
        clean = savgol_filter(raw, window, 3, mode="interp") if window else raw.copy()
        sampled = savgol_filter(noisy, window, 3, axis=1, mode="interp") if window else noisy
        positions = []
        for curve in sampled:
            try:
                positions.append(peak_position(midpoint, curve, search))
            except ValueError:
                # Reject explicitly; never turn a boundary maximum into a valid peak.
                continue
        errors_mv = (np.asarray(positions) - MU1) * 1000
        rows.append({
            "window_points": window, "span_mv": (window-1)*step*1000 if window else 0,
            "valid_trials": len(positions), "rejected_trials": trials-len(positions),
            "peak_bias_mv": float(np.mean(errors_mv)),
            "peak_std_mv": float(np.std(errors_mv, ddof=1)),
            "peak_rmse_mv": float(np.sqrt(np.mean(errors_mv**2))),
            "noiseless_height_error_pct": float((np.max(clean[selected])/A1-1)*100),
            "noiseless_area_error_ah": float(np.dot(clean, np.diff(grid)) - (charge[-1]-charge[0])),
        })
        curves[str(window)] = {"clean": clean.tolist(), "noisy": sampled[0].tolist()}
    return {
        "schema": 1, "synthetic": True, "seed": seed, "trials": trials,
        "numpy_version": np.__version__, "scipy_version": scipy.__version__,
        "grid_step_mv": step*1000, "capacity_noise_std_ah": sigma_q,
        "noise_model": "iid additive capacity error at exact voltage knots; paired trials",
        "raw_noise_std_ah_per_v": math.sqrt(2)*sigma_q/step,
        "search_window_v": list(search), "nominal_peak_v": MU1,
        "recipe": {"polyorder": 3, "mode": "interp", "normalization": False,
                   "peak_method": "argmax then three-point parabola; reject boundary peaks"},
        "denominator_risk": [denominator_risk(h, .001) for h in (.002, .005, .010)],
        "smoothing": rows, "voltage_v": midpoint.tolist(),
        "point_truth_ah_per_v": [ic_fresh(v) for v in midpoint], "curves": curves,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="保存可用于重绘的 JSON 报告")
    args = parser.parse_args()
    report = build_report()
    print("== IC sampling evidence (synthetic; not cell accuracy) ==")
    for row in report["denominator_risk"]:
        print(f"{row['step_mv']:g} mV: linear scale {row['linear_relative_scale']:.4f}; "
              f"P(delta V <= 0) = {100*row['nonpositive_probability']:.6g}%")
    for row in report["smoothing"]:
        print(f"SG {row['window_points']:2d} points / {row['span_mv']:g} mV: "
              f"peak bias/std/RMSE = {row['peak_bias_mv']:.3f}/"
              f"{row['peak_std_mv']:.3f}/{row['peak_rmse_mv']:.3f} mV; "
              f"clean height error {row['noiseless_height_error_pct']:.3f}%; "
              f"valid {row['valid_trials']}/{report['trials']}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "ic-sampling-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
