#!/usr/bin/env python3
"""EKF gain K: high K trusts measurement, low K trusts model."""
from __future__ import annotations


def update(soc: float, z: float, k: float) -> float:
    return soc + k * (z - soc)


def main() -> None:
    soc, z = 0.5, 0.6
    for k in (0.1, 0.5, 0.9):
        print(f"K={k:.1f}  SOC {soc:.2f} -> {update(soc, z, k):.3f} (z={z})")
    assert update(soc, z, 0.9) > update(soc, z, 0.1)


if __name__ == "__main__":
    main()