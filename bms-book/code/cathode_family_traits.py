#!/usr/bin/env python3
"""Cathode families are not interchangeable: voltage window and plateau differ."""
from __future__ import annotations

FAMILIES = {
    "LFP": {"nominal_v": 3.20, "max_v": 3.65, "min_v": 2.50},
    "NCM": {"nominal_v": 3.60, "max_v": 4.20, "min_v": 2.75},
    "LCO": {"nominal_v": 3.70, "max_v": 4.20, "min_v": 2.75},
    "LMO": {"nominal_v": 3.80, "max_v": 4.20, "min_v": 3.00},
}


def window_v(family: str) -> float:
    f = FAMILIES[family]
    return f["max_v"] - f["min_v"]


def main() -> None:
    for name, f in FAMILIES.items():
        print(f"{name:4s} nom={f['nominal_v']:.2f} V  max={f['max_v']:.2f} V  min={f['min_v']:.2f} V  window={window_v(name):.2f} V")
    assert window_v("LFP") < window_v("NCM")


if __name__ == "__main__":
    main()