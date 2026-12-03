#!/usr/bin/env python3
"""NTC placement: cell surface vs. MOS heatsink reads different temperatures."""
from __future__ import annotations


def alarm(temp_c: float, threshold_c: float) -> bool:
    return temp_c >= threshold_c


def main() -> None:
    cell_t, mos_t, thr = 45.0, 70.0, 60.0
    print(f"cell NTC={cell_t} C -> alarm={alarm(cell_t, thr)}")
    print(f"MOS  NTC={mos_t} C -> alarm={alarm(mos_t, thr)}")
    assert alarm(mos_t, thr) and not alarm(cell_t, thr)


if __name__ == "__main__":
    main()