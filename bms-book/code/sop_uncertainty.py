"""Continuous-window SOP teaching envelope; synthetic data, no hardware claim.

Discharge magnitude d >= 0 corresponds to signed cell current I = -d.
Linear OCV and fixed positive RC parameters make voltage minima occur at an
endpoint. Thermal upper bounds use max RC resistor dissipation, not the false
transient identity I**2*(R0+R1). The supplied finite scenarios are NOT a proof
over a continuous uncertainty box or a calibrated probability distribution.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, replace
import itertools
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class Cell:
    soc: float = .5
    u_rc_v: float = -.04
    capacity_ah: float = 3.0
    r0_ohm: float = .033
    r1_ohm: float = .016
    c1_f: float = 2200.0
    temperature_c: float = 25.0
    ambient_c: float = 25.0
    thermal_resistance_kw: float = 1.0
    thermal_capacity_jk: float = 120.0


@dataclass(frozen=True)
class Limits:
    voltage_min_v: float = 3.0
    soc_min: float = .1
    temperature_max_c: float = 40.0
    current_max_a: float = 15.0


DEFAULT_LIMITS = Limits()


def _finite(value: float, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite and numeric")


def validate(cell: Cell, limits: Limits, horizon_s: float) -> None:
    for name, value in asdict(cell).items():
        _finite(value, name)
    for name, value in asdict(limits).items():
        _finite(value, name)
    _finite(horizon_s, "horizon_s")
    if horizon_s <= 0 or not 0 <= cell.soc <= 1 or not 0 <= limits.soc_min <= 1:
        raise ValueError("positive horizon and physical SOC required")
    if cell.u_rc_v > 0:
        raise ValueError("this monotone discharge envelope requires u_rc_v <= 0")
    for name in ("capacity_ah", "r0_ohm", "r1_ohm", "c1_f",
                 "thermal_resistance_kw", "thermal_capacity_jk"):
        if getattr(cell, name) <= 0:
            raise ValueError(f"{name} must be positive")
    if limits.current_max_a < 0 or limits.voltage_min_v <= 0:
        raise ValueError("nonnegative current cap and positive voltage limit required")
    if min(cell.temperature_c, cell.ambient_c, limits.temperature_max_c) <= -273.15:
        raise ValueError("temperature must exceed absolute zero")


def forecast(cell: Cell, discharge_a: float, horizon_s: float, limits: Limits = DEFAULT_LIMITS) -> dict:
    """Bound every time in [0,horizon], including the instantaneous I*R0 step."""
    validate(cell, limits, horizon_s)
    _finite(discharge_a, "discharge_a")
    if discharge_a < 0:
        raise ValueError("discharge magnitude must be nonnegative")
    soc_end = cell.soc - discharge_a * horizon_s / (3600 * cell.capacity_ah)
    # Never clamp SOC: an infeasible prediction must remain visible.
    a = math.exp(-horizon_s / (cell.r1_ohm * cell.c1_f))
    u_end = -discharge_a * cell.r1_ohm + (cell.u_rc_v + discharge_a * cell.r1_ohm) * a
    v0 = 3.35 + .8 * cell.soc - discharge_a * cell.r0_ohm + cell.u_rc_v
    vend = 3.35 + .8 * soc_end - discharge_a * cell.r0_ohm + u_end
    # u(t) is monotone between endpoints. This constant heat bounds its exact
    # resistor dissipation for the ENTIRE window, including stored RC energy.
    heat_upper = discharge_a**2 * cell.r0_ohm + max(cell.u_rc_v**2, u_end**2) / cell.r1_ohm
    thermal_a = math.exp(-horizon_s / (cell.thermal_resistance_kw * cell.thermal_capacity_jk))
    t_upper_end = cell.ambient_c + (cell.temperature_c - cell.ambient_c) * thermal_a
    t_upper_end += heat_upper * cell.thermal_resistance_kw * (1 - thermal_a)
    metrics = {
        "min_voltage_v": min(v0, vend), "end_soc": soc_end,
        "max_temperature_upper_c": max(cell.temperature_c, t_upper_end),
        "initial_power_w": discharge_a * v0, "end_power_w": discharge_a * vend,
        "end_u_rc_v": u_end, "heat_upper_w": heat_upper,
    }
    margins = {
        "voltage": metrics["min_voltage_v"] - limits.voltage_min_v,
        "soc": soc_end - limits.soc_min,
        "temperature": limits.temperature_max_c - metrics["max_temperature_upper_c"],
        "current": limits.current_max_a - discharge_a,
    }
    return {**metrics, "margins": margins, "feasible": all(v >= 0 for v in margins.values())}


def current_limit(cells: list[Cell], horizon_s: float, limits: Limits = DEFAULT_LIMITS, tolerance_a: float = 1e-6) -> dict:
    """Maximize current for the listed scenarios, not an unstated uncertainty set.

    With u0 <= 0, larger discharge lowers SOC and voltage and increases the
    nonnegative heat envelope. Thus feasible currents form a prefix interval.
    A zero-current failure means NO certified feasible current, not a valid 0 A.
    """
    if not cells:
        raise ValueError("at least one scenario required")
    _finite(tolerance_a, "tolerance_a")
    if tolerance_a <= 0:
        raise ValueError("tolerance_a must be positive")
    for cell in cells:
        validate(cell, limits, horizon_s)

    def feasible(d: float) -> bool:
        return all(forecast(c, d, horizon_s, limits)["feasible"] for c in cells)

    if not feasible(0.0):
        return {"feasible": False, "current_a": None, "binding": ["initial_or_zero_current"], "rows": []}
    lo, hi = 0.0, limits.current_max_a
    if feasible(hi):
        lo = hi
        binding = ["current"]
    else:
        for _ in range(100):
            if hi - lo <= tolerance_a:
                break
            mid = (lo + hi) / 2
            if mid in (lo, hi):
                break
            if feasible(mid):
                lo = mid
            else:
                hi = mid
        # Binding labels come from the rejected bracket, not unlike-unit minima.
        binding = sorted({key for c in cells for key, value in forecast(c, hi, horizon_s, limits)["margins"].items() if value < 0})
    return {"feasible": True, "current_a": lo, "binding": binding,
            "rows": [forecast(c, lo, horizon_s, limits) for c in cells]}


def exercise_report(config: dict, limits: Limits = DEFAULT_LIMITS) -> dict:
    """Derive both SOC-only limits and the answer from one exercise input set."""
    inputs = {key: config[key] for key in ("estimated_soc", "true_soc", "capacity_ah", "horizon_s")}
    for soc_key in ("estimated_soc", "true_soc"):
        validate(Cell(soc=inputs[soc_key], capacity_ah=inputs["capacity_ah"]),
                 limits, inputs["horizon_s"])
        if inputs[soc_key] < limits.soc_min:
            raise ValueError("this exercise requires initial SOC at or above its lower limit")
    amp_per_soc = 3600 * inputs["capacity_ah"] / inputs["horizon_s"]
    nominal_current = (inputs["estimated_soc"] - limits.soc_min) * amp_per_soc
    return {**inputs, "soc_min": limits.soc_min, "nominal_current_a": nominal_current,
            "true_end_soc": inputs["true_soc"] - nominal_current / amp_per_soc,
            "soc_only_safe_current_a": (inputs["true_soc"] - limits.soc_min) * amp_per_soc}


def build_report() -> dict:
    limits = Limits()
    rows = []
    for label, soc, temp, horizon in [("SOC 余量", .12, 25., 30.),
                                      ("电压与负载历史", .35, 25., 30.),
                                      ("热余量", .80, 38., 120.)]:
        nominal = Cell(soc=soc, temperature_c=temp, ambient_c=temp)
        # Two values per dimension: 32 explicitly enumerated corner scenarios.
        cells = [replace(nominal, soc=s, capacity_ah=q, r0_ohm=r,
                         u_rc_v=u, temperature_c=t)
                 for s, q, r, u, t in itertools.product(
                     (soc - .01, soc + .01), (2.7, 3.3), (.030, .036),
                     (-.08, 0.), (temp - 1, temp + 1))]
        nominal_limit = current_limit([nominal], horizon, limits)
        conservative = current_limit(cells, horizon, limits)
        applied = [forecast(c, nominal_limit["current_a"], horizon, limits) for c in cells]
        conservative_power = min(r["initial_power_w"] for r in conservative["rows"])
        rows.append({"label": label, "horizon_s": horizon, "nominal": asdict(nominal),
                     "scenarios": [asdict(c) for c in cells],
                     "nominal_limit": nominal_limit, "conservative_limit": conservative,
                     "nominal_violation_count": sum(not r["feasible"] for r in applied),
                     "nominal_applied": applied,
                     "nominal_min_initial_power_w": min(r["initial_power_w"] for r in applied),
                     "conservative_min_initial_power_w": conservative_power,
                     "current_reduction_percent": 100 * (1 - conservative["current_a"] / nominal_limit["current_a"])})
    return {"schema": 1, "data_kind": "synthetic", "current_sign": "I=-discharge_a",
            "ocv_v": "3.35+0.8*SOC", "limits": asdict(limits), "rows": rows,
            "exercise": exercise_report({"estimated_soc": .12, "true_soc": .11,
                                         "capacity_ah": 3., "horizon_s": 30.}, limits)}


def render_markdown(report: dict) -> str:
    lines = ["**表 14-3**　名义限流与场景交集限流（合成模型）", "", "| 场景 / 窗口 | 名义电流 / A | 32 场景交集 / A | 主导约束 | 名义电流未通过场景数 | 电流收紧 |",
             "|---|---:|---:|---|---:|---:|"]
    labels = {"voltage": "电压", "soc": "SOC", "temperature": "温度上界", "current": "电流帽"}
    for row in report["rows"]:
        a, b = row["nominal_limit"], row["conservative_limit"]
        lines.append(f'| {row["label"]} / {row["horizon_s"]:g} s | {a["current_a"]:.3f} | {b["current_a"]:.3f} | {"、".join(labels[k] for k in b["binding"])} | {row["nominal_violation_count"]}/32 | {row["current_reduction_percent"]:.1f}% |')
    lines.extend(["", "同一批场景的初始端口功率最小值，按名义电流 → 按交集电流分别为：" + "；".join(
        f'{r["label"]} **{r["nominal_min_initial_power_w"]:.2f} → {r["conservative_min_initial_power_w"]:.2f} W**'
        for r in report["rows"]) + "。前一列电流有场景未通过，不能作为可兑现功率。"])
    e = report["exercise"]
    lines.extend(["", f'**先算再核对**：只看 SOC，{e["capacity_ah"]:g} Ah 电芯估计为 {e["estimated_soc"] * 100:g}%、真实为 {e["true_soc"] * 100:g}%，下限 {e["soc_min"] * 100:g}%，放电 {e["horizon_s"]:g} s。若按估计放行 {e["nominal_current_a"]:g} A，真实末端 SOC 是多少？按真实 SOC 重算的电流界是多少？', "",
                  f'**参考答案**：SOC 末端 = {e["true_soc"] * 100:g}% − {e["nominal_current_a"]:g}×{e["horizon_s"]:g}/(3600×{e["capacity_ah"]:g}) = **{e["true_end_soc"] * 100:.1f}%**；SOC 单项电流界 = ({e["true_soc"] * 100:g}%−{e["soc_min"] * 100:g}%)×3600×{e["capacity_ah"]:g}/{e["horizon_s"]:g} = **{e["soc_only_safe_current_a"]:.1f} A**。这还须与电压、热和硬件限制取交集。'])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="write the full deterministic JSON report")
    args = parser.parse_args()
    report = build_report()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
