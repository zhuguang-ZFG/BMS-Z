#!/usr/bin/env python3
"""SOC depends on which capacity is the denominator: original vs. aged."""
from __future__ import annotations


def soc_percent(remaining_ah: float, capacity_ah: float) -> float:
    if capacity_ah <= 0:
        raise ValueError("capacity must be positive")
    return 100.0 * remaining_ah / capacity_ah


def main() -> None:
    remaining = 2.0  # Ah left
    cap_new = 3.0
    cap_aged = 2.5
    print(f"remaining={remaining} Ah  new cap={cap_new} Ah  aged cap={cap_aged} Ah")
    print(f"SOC (new denom)  = {soc_percent(remaining, cap_new):.1f}%")
    print(f"SOC (aged denom) = {soc_percent(remaining, cap_aged):.1f}%")
    assert soc_percent(remaining, cap_aged) > soc_percent(remaining, cap_new)


if __name__ == "__main__":
    main()