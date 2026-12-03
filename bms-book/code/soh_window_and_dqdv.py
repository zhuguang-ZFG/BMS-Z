#!/usr/bin/env python3
"""SOH from dQ/dV: peak position shifts as the cell ages."""
from __future__ import annotations


def peak_shift(peaks_v: list[float]) -> float:
    if len(peaks_v) < 2:
        raise ValueError("need at least two peaks")
    return peaks_v[-1] - peaks_v[0]


def main() -> None:
    peaks = [3.62, 3.58, 3.51]
    print(f"peak positions (V): {peaks}  shift = {peak_shift(peaks):.2f} V")
    assert peak_shift(peaks) < 0


if __name__ == "__main__":
    main()