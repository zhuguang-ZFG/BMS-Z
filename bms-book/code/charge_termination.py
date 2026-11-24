#!/usr/bin/env python3
"""Charging does not end when voltage hits the top; CV tail current must fall below threshold."""
from __future__ import annotations


def cv_tail_current(i0_a: float, t_min: float, tau_min: float) -> float:
    """Exponential tail: I(t)=I0*exp(-t/tau)."""
    import math
    if tau_min <= 0:
        raise ValueError("tau must be positive")
    return i0_a * math.exp(-t_min / tau_min)


def main() -> None:
    i0 = 2.0
    tau = 10.0
    threshold = 0.05 * 10.0  # 5% of 10 Ah
    for t in (0, 10, 20, 30, 40):
        i = cv_tail_current(i0, t, tau)
        done = i <= threshold
        print(f"t={t:2d} min  I={i:.3f} A  {'DONE' if done else 'charging'}")
    assert cv_tail_current(i0, 30, tau) <= threshold


if __name__ == "__main__":
    main()