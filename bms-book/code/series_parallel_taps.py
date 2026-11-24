#!/usr/bin/env python3
"""For an nS mP pack, voltage taps = n_series (one per cell group); current sense is separate."""
from __future__ import annotations


def voltage_taps(n_series: int) -> int:
    if n_series < 1:
        raise ValueError("n_series must be >= 1")
    return n_series


def main() -> None:
    for ns, np_ in [(4, 2), (12, 1), (16, 4)]:
        print(f"{ns}S{np_}P pack -> {voltage_taps(ns)} voltage taps (one per series cell)")
    assert voltage_taps(4) == 4
    assert voltage_taps(12) == 12


if __name__ == "__main__":
    main()