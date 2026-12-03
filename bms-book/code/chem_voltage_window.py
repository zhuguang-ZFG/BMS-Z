#!/usr/bin/env python3
"""Charge termination voltage depends on cathode chemistry; serial count alone is not enough."""
from __future__ import annotations

# Typical full-charge (CV) termination voltages per cell (V)
CHEMISTRY = {
    "LFP": 3.65,
    "LCO": 4.20,
    "NCM": 4.20,
    "NCA": 4.20,
    "LMO": 4.20,
}


def pack_voltage(n_series: int, chemistry: str) -> float:
    if chemistry not in CHEMISTRY:
        raise ValueError(f"unknown chemistry: {chemistry}")
    if n_series < 1:
        raise ValueError("n_series must be >= 1")
    return n_series * CHEMISTRY[chemistry]


def main() -> None:
    for chem, v in CHEMISTRY.items():
        print(f"{chem:4s} single-cell CV = {v:.2f} V")
    # A 4S pack: LFP vs NCM differ by ~2.2 V
    lfp4 = pack_voltage(4, "LFP")
    ncm4 = pack_voltage(4, "NCM")
    print(f"4S LFP pack = {lfp4:.2f} V ; 4S NCM pack = {ncm4:.2f} V ; delta = {ncm4-lfp4:.2f} V")
    assert abs((ncm4 - lfp4) - 2.20) < 1e-9


if __name__ == "__main__":
    main()