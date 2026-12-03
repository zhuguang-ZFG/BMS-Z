#!/usr/bin/env python3
"""SOH has two indicators: capacity-based and resistance-based."""
from __future__ import annotations


def soh_capacity(q_now: float, q_new: float) -> float:
    if q_new <= 0:
        raise ValueError("q_new must be positive")
    return 100.0 * q_now / q_new


def soh_resistance(r_now: float, r_new: float) -> float:
    if r_new <= 0:
        raise ValueError("r_new must be positive")
    return 100.0 * r_new / r_now


def main() -> None:
    print(f"SOH (capacity)    = {soh_capacity(2.4, 3.0):.1f}%")
    print(f"SOH (resistance)  = {soh_resistance(0.12, 0.10):.1f}%")
    assert soh_capacity(2.4, 3.0) == 80.0


if __name__ == "__main__":
    main()