#!/usr/bin/env python3
"""C-rate: current scales with capacity; the same 10 A means different stress for different cells."""
from __future__ import annotations


def c_rate_current(capacity_ah: float, c_rate: float) -> float:
    if capacity_ah <= 0 or c_rate <= 0:
        raise ValueError("capacity and c_rate must be positive")
    return capacity_ah * c_rate


def time_to_full_hours(c_rate: float) -> float:
    if c_rate <= 0:
        raise ValueError("c_rate must be positive")
    return 1.0 / c_rate


def main() -> None:
    cases = [(10.0, 0.2), (10.0, 1.0), (100.0, 0.2), (100.0, 1.0)]
    for cap, c in cases:
        i = c_rate_current(cap, c)
        t = time_to_full_hours(c)
        print(f"cap={cap:6.1f} Ah  C={c:.1f}  I={i:6.1f} A  full in ~{t:.2f} h")
    # 10 A is 1C for a 10 Ah cell but only 0.1C for a 100 Ah cell
    assert abs(c_rate_current(10.0, 1.0) - 10.0) < 1e-9
    assert abs(c_rate_current(100.0, 0.1) - 10.0) < 1e-9


if __name__ == "__main__":
    main()