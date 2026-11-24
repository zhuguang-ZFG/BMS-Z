#!/usr/bin/env python3
"""Bus live shape diagnosis: compare measured vs. expected waveform."""
from __future__ import annotations


def diagnose(measured: float, expected: float, tol: float) -> str:
    return "OK" if abs(measured - expected) <= tol else "ANOMALY"


def main() -> None:
    print(diagnose(12.0, 12.0, 0.5))
    print(diagnose(11.0, 12.0, 0.5))
    assert diagnose(11.0, 12.0, 0.5) == "ANOMALY"


if __name__ == "__main__":
    main()