#!/usr/bin/env python3
"""Shunt offset drifts with temperature; uncompensated offset integrates into SOC error."""
from __future__ import annotations


def offset_drift_mv(temp_c: float, tempco_uv_per_c: float, ref_temp: float = 25.0) -> float:
    return (temp_c - ref_temp) * tempco_uv_per_c / 1000.0


def main() -> None:
    for t in (0, 25, 60):
        d = offset_drift_mv(t, 5.0)
        print(f"T={t:2d} C -> offset drift = {d:+.3f} mV")
    assert offset_drift_mv(60, 5.0) > 0


if __name__ == "__main__":
    main()