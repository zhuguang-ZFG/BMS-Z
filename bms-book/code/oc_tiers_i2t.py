#!/usr/bin/env python3
"""Short-circuit protection uses I^2*t energy, not a software threshold."""
from __future__ import annotations


def i2t(current_a: float, time_s: float) -> float:
    if current_a < 0 or time_s < 0:
        raise ValueError("current and time must be nonnegative")
    return current_a * current_a * time_s


def main() -> None:
    fast_cutoff = i2t(500.0, 10e-6)
    delayed_cutoff = i2t(500.0, 1e-3)
    print(f"short circuit 500 A x 10 us -> I2t = {fast_cutoff:.2f} A^2*s")
    print(f"delayed cutoff 500 A x 1 ms -> I2t = {delayed_cutoff:.2f} A^2*s")
    assert delayed_cutoff == 100 * fast_cutoff


if __name__ == "__main__":
    main()
