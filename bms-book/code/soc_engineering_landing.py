#!/usr/bin/env python3
"""SOC engineering landing: fuse coulomb counting with OCV anchor and EKF."""
from __future__ import annotations


def fuse(soc_cc: float, soc_ocv: float, weight_ocv: float) -> float:
    if not 0 <= weight_ocv <= 1:
        raise ValueError("weight must be in [0,1]")
    return (1 - weight_ocv) * soc_cc + weight_ocv * soc_ocv


def main() -> None:
    r = fuse(0.55, 0.60, 0.3)
    print(f"fused SOC = {r:.3f}")
    assert 0.55 < r < 0.60


if __name__ == "__main__":
    main()