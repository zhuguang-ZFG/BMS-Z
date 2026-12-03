#!/usr/bin/env python3
"""Balance current is small (mA scale); it cannot fix a large capacity gap quickly."""
from __future__ import annotations


def rebalance_hours(gap_ah: float, balance_a: float) -> float:
    if balance_a <= 0:
        raise ValueError("balance current must be positive")
    return gap_ah / balance_a


def main() -> None:
    gap = 0.5  # Ah
    for ib in (0.05, 0.2, 1.0):
        h = rebalance_hours(gap, ib)
        print(f"gap={gap} Ah  balance={ib} A  -> {h:.1f} h to rebalance")
    assert rebalance_hours(0.5, 0.05) == 10.0


if __name__ == "__main__":
    main()