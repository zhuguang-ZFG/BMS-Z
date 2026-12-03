#!/usr/bin/env python3
"""Sampling error budget: RSS of ADC, shunt, and gain errors."""
from __future__ import annotations
import math


def rss(*errs: float) -> float:
    return math.sqrt(sum(e * e for e in errs))


def main() -> None:
    e = rss(0.5, 0.3, 0.2)
    print(f"RSS error = {e:.3f} (mV or %)")
    assert e < 1.0


if __name__ == "__main__":
    main()