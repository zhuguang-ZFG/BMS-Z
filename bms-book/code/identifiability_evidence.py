"""Short-pulse practical identifiability, with frozen candidate holdout scoring.

Original synthetic one-RC experiment; no PyBOP dependency or real-cell claims.
Charging current is positive. OCV and R0 are independently known and removed;
the observed quantity here is polarization voltage. The model omits OCV drift,
temperature dependence and additional RC branches on purpose.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

FIGURE_NAME = "identifiability-evidence.svg"


def _canonical_numbers(value):
    """Remove insignificant LAPACK/platform noise from publication artifacts."""
    if isinstance(value, float):
        return float(f"{value:.12g}")
    if isinstance(value, dict):
        return {key: _canonical_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_canonical_numbers(item) for item in value]
    return value


def polarization(time_s, r1_ohm: float, c1_f: float, pulse_s: float,
                 current_a: float = 3.0) -> np.ndarray:
    """Exact response from zero initial polarization, including pulse endpoint."""
    t = np.asarray(time_s, dtype=float)
    scalars = np.asarray([r1_ohm, c1_f, pulse_s, current_a], dtype=float)
    if (t.ndim != 1 or t.size == 0 or not np.all(np.isfinite(t))
            or np.any(t < 0) or np.any(np.diff(t) <= 0)
            or not np.all(np.isfinite(scalars))
            or r1_ohm <= 0 or c1_f <= 0 or pulse_s <= 0):
        raise ValueError("finite increasing nonnegative times and positive R1/C1/pulse required")
    tau = r1_ohm * c1_f
    if not np.isfinite(tau) or tau <= 0:
        raise ValueError("R1*C1 must be finite and positive")
    # Avoid computing exp of a positive argument in the unused branch.
    on_time = np.minimum(t, pulse_s)
    rest_time = np.maximum(t - pulse_s, 0.0)
    return current_a * r1_ohm * (-np.expm1(-on_time / tau)) * np.exp(-rest_time / tau)


def rmse_mv(prediction, observation) -> float:
    a, b = np.asarray(prediction, dtype=float), np.asarray(observation, dtype=float)
    if (a.ndim != 1 or a.size == 0 or a.shape != b.shape
            or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b))):
        raise ValueError("finite equally sized nonempty vectors required")
    return float(np.sqrt(np.mean((a - b) ** 2)) * 1000)


def objective_grid(time_s, observed_v, r_grid, c_grid, pulse_s: float,
                   sigma_v: float) -> np.ndarray:
    """Mean squared residual divided by declared variance, not a confidence region."""
    r, c = np.asarray(r_grid, dtype=float), np.asarray(c_grid, dtype=float)
    if (not np.isfinite(sigma_v) or sigma_v <= 0 or r.ndim != 1 or c.ndim != 1
            or r.size < 2 or c.size < 2 or not np.all(np.isfinite(r))
            or not np.all(np.isfinite(c)) or np.any(r <= 0) or np.any(c <= 0)
            or np.any(np.diff(r) <= 0) or np.any(np.diff(c) <= 0)):
        raise ValueError("positive sigma and increasing positive parameter grids required")
    return np.array([[ (rmse_mv(polarization(time_s, rv, cv, pulse_s), observed_v)
                        / (1000 * sigma_v)) ** 2 for cv in c] for rv in r])


def scaled_sensitivity(time_s, pulse_s: float, r1_ohm: float = .016,
                       c1_f: float = 2200., sigma_v: float = .0002) -> dict:
    """Local Jacobian in log-parameter coordinates; not a global uniqueness test."""
    if not np.isfinite(sigma_v) or sigma_v <= 0:
        raise ValueError("sigma must be finite and positive")
    epsilon = 1e-4
    base = np.array([r1_ohm, c1_f])
    columns = []
    for j in range(2):
        plus, minus = base.copy(), base.copy()
        plus[j] *= np.exp(epsilon)
        minus[j] *= np.exp(-epsilon)
        columns.append((polarization(time_s, *plus, pulse_s)
                        - polarization(time_s, *minus, pulse_s)) / (2 * epsilon * sigma_v))
    jacobian = np.column_stack(columns) / np.sqrt(len(time_s))
    singular = np.linalg.svd(jacobian, compute_uv=False)
    return {"singular_values": singular.tolist(),
            "condition_ratio": float(singular[0] / singular[-1])}


def build_report(seed: int = 1313) -> dict:
    """Freeze two candidates before generating an independent long-pulse holdout."""
    rng = np.random.default_rng(seed)
    sigma_v = .0002
    short_t = np.arange(21, dtype=float) * .1
    long_t = np.arange(301, dtype=float) * .5
    candidate_parameters = [("A", .016, 2200.), ("B", .032, 2200.)]
    short_true = polarization(short_t, .016, 2200., 1.)
    long_true = polarization(long_t, .016, 2200., 30.)
    short_y = short_true + rng.normal(0, sigma_v, short_t.size)
    long_y = long_true + rng.normal(0, sigma_v, long_t.size)
    r_grid = np.linspace(.008, .040, 65)
    c_grid = np.linspace(1800., 2600., 81)
    cost = objective_grid(short_t, short_y, r_grid, c_grid, 1., sigma_v)
    best_c_indices = np.argmin(cost, axis=1)
    best_r_index, best_c_index = np.unravel_index(np.argmin(cost), cost.shape)
    candidates = []
    for label, r1, c1 in candidate_parameters:
        short_pred = polarization(short_t, r1, c1, 1.)
        long_pred = polarization(long_t, r1, c1, 30.)
        candidates.append({"label": label, "r1_ohm": r1, "c1_f": c1,
                           "tau_s": r1 * c1,
                           "train_rmse_mv": rmse_mv(short_pred, short_y),
                           "holdout_rmse_mv": rmse_mv(long_pred, long_y),
                           "holdout_model_error_mv": rmse_mv(long_pred, long_true),
                           "recovery_30s_mv": float(polarization([60.], r1, c1, 30.)[0] * 1000),
                           "short_prediction_v": short_pred.tolist(),
                           "holdout_prediction_v": long_pred.tolist()})
    return _canonical_numbers({
        "schema_version": 1, "kind": "synthetic; not hardware measurements",
        "seed": seed, "numeric_precision": "12 significant digits in publication report",
        "sigma_voltage_v": sigma_v,
        "current_a": 3., "initial_polarization_v": 0.,
        "known_and_removed": ["OCV", "R0"],
        "training": {"pulse_s": 1., "rest_s": 1., "dt_s": .1,
                     "time_s": short_t.tolist(), "observed_v": short_y.tolist()},
        "holdout": {"pulse_s": 30., "rest_s": 120., "dt_s": .5,
                    "time_s": long_t.tolist(), "observed_v": long_y.tolist(),
                    "truth_v": long_true.tolist()},
        "candidates": candidates,
        "profile": {"r1_ohm": r_grid.tolist(), "c1_f": c_grid.tolist(),
                    "r1_relative_to_reference": (r_grid / .016).tolist(),
                    "c1_relative_to_reference": (c_grid / 2200).tolist(),
                    "mean_squared_standardized_residual": cost.tolist(),
                    "best_c1_f": c_grid[best_c_indices].tolist(),
                    "rmse_mv": (np.sqrt(cost[np.arange(len(r_grid)), best_c_indices])
                                * sigma_v * 1000).tolist(),
                    "grid_best": {"r1_ohm": float(r_grid[best_r_index]),
                                  "c1_f": float(c_grid[best_c_index]),
                                  "boundary_hit": bool(best_r_index in (0, len(r_grid)-1)
                                                       or best_c_index in (0, len(c_grid)-1))}},
        "sensitivity": {"short": scaled_sensitivity(short_t, 1.),
                        "long": scaled_sensitivity(long_t, 30.)},
    })


def render_markdown(report: dict) -> str:
    rows = ["**表 13-2**　冻结候选在训练与留出工况中的误差（合成数据）", "",
            "| 候选 | R1 / mΩ | C1 / F | 训练 RMSE / mV | 留出 RMSE / mV | 撤流后极化 / mV |",
            "|---|---:|---:|---:|---:|---:|"]
    for c in report["candidates"]:
        rows.append(f"| {c['label']} | {c['r1_ohm']*1000:.1f} | {c['c1_f']:.0f} | "
                    f"{c['train_rmse_mv']:.3f} | {c['holdout_rmse_mv']:.3f} | {c['recovery_30s_mv']:.3f} |")
    a, b = report["candidates"]
    profile = report["profile"]
    rows += ["", f"训练列使用短脉冲；末列为长脉冲撤流 30 s 后的极化。由 τ=R1×C1，"
             f"候选 A、B 的时间常数分别为 {a['tau_s']:.1f} s、{b['tau_s']:.1f} s。",
             "", "**先自己算**：两组候选的 R1 相差一倍，为什么短脉冲仍难区分？长脉冲撤流 30 s 后，二者的极化预测相差多少？",
             "", "**核对**：短时间有 U_RC≈I·t/C1，最初斜率几乎不含 R1；两组 C1 相同。"
             f"撤流 30 s 的差为 {abs(b['recovery_30s_mv']-a['recovery_30s_mv']):.3f} mV。"
             f"本次训练参数剖面的最小／最大 RMSE 为 {min(profile['rmse_mv']):.6f}／{max(profile['rmse_mv']):.6f} mV；"
             "这不是置信区间，也不能据此宣称两组参数统计上完全等价。",
             "", f"按 log(R1)、log(C1) 和噪声尺度归一化的局部灵敏度奇异值比，短窗为 "
             f"{report['sensitivity']['short']['condition_ratio']:.1f}，长窗为 "
             f"{report['sensitivity']['long']['condition_ratio']:.1f}。比值下降说明该工作点的两种参数影响更易分离；"
             "不证明全局唯一，也不是参数误差的置信度。"]
    return "\n".join(rows)


def render_svg(report: dict) -> str:
    """Compact original plot; every line and numerical label derives from report."""
    profile, candidates = report["profile"], report["candidates"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="460" viewBox="0 0 1000 460" role="img" aria-labelledby="title desc">',
             '<title id="title">短脉冲参数剖面与冻结候选的长脉冲预测</title>',
             '<desc id="desc">左图每个 R1 都仅用短脉冲数据网格选择 C1；右图用预先冻结的候选预测长脉冲，未重新拟合。全部为合成模型。</desc>',
             '<rect width="1000" height="460" fill="#fff"/>',
             '<g font-family="sans-serif" fill="#172f39" font-size="15">',
             '<text x="65" y="32" font-size="21">短脉冲：R1 改变，残差仍接近</text>',
             '<text x="550" y="32" font-size="21">长脉冲：冻结参数后分出差异</text>']
    left_ymax = max(profile["rmse_mv"]) * 1.2
    right_ymax = max(max(c["holdout_prediction_v"]) for c in candidates) * 1000 * 1.15
    def poly(x, y, x0, xmax, ymax, color):
        points = " ".join(f"{x0+360*float(a)/xmax:.2f},{345-260*float(b)/ymax:.2f}" for a,b in zip(x,y,strict=True))
        return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>'
    for x0, xmax, ymax, ylabel, xlabel in [(65, 40., left_ymax, "RMSE / mV", "R1 / mΩ"),
                                           (550, 150., right_ymax, "U_RC / mV", "t / s")]:
        parts.append(f'<path d="M{x0} 75 V345 H{x0+360}" fill="none" stroke="#334d58"/>')
        parts.append(f'<text x="{x0}" y="62">{ylabel}</text><text x="{x0+300}" y="390">{xlabel}</text>')
        for k in range(5):
            xx=x0+360*k/4
            yy=345-260*k/4
            parts.append(f'<text x="{xx}" y="368" text-anchor="middle">{xmax*k/4:g}</text>')
            parts.append(f'<text x="{x0-7}" y="{yy+5}" text-anchor="end">{ymax*k/4:.2f}</text>')
    parts.append(poly(np.array(profile["r1_ohm"])*1000, profile["rmse_mv"],65,40,left_ymax,"#167d8d"))
    for c,color in zip(candidates,["#167d8d","#ba5d29"],strict=True):
        parts.append(poly(report["holdout"]["time_s"],np.array(c["holdout_prediction_v"])*1000,550,150,right_ymax,color))
        parts.append(f'<text x="{570 if c["label"]=="A" else 750}" y="420" fill="{color}">候选 {c["label"]}：R1={c["r1_ohm"]*1000:g} mΩ</text>')
    parts.append('<text x="65" y="420">各 R1 下的 C1 只在训练网格内选择。</text></g></svg>\n')
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="write JSON, table and SVG into this directory")
    args = parser.parse_args()
    report = build_report()
    print(render_markdown(report))
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "identifiability-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n",encoding="utf-8")
        # Runtime provenance is separate from the canonical numeric publication data.
        (args.out / "identifiability-runtime.json").write_text(json.dumps({"numpy_version": np.__version__}, indent=2)+"\n",encoding="utf-8")
        (args.out / "identifiability-table.md").write_text(render_markdown(report)+"\n",encoding="utf-8")
        (args.out / "identifiability-evidence.svg").write_text(render_svg(report),encoding="utf-8")


if __name__ == "__main__":
    main()
