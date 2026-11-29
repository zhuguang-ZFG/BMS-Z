#!/usr/bin/env python3
"""Bring-up ladder: detect open wire by checking each tap's voltage against expected."""
from __future__ import annotations


def open_wire(tap_v: float, expected_v: float, tol: float) -> bool:
    return abs(tap_v - expected_v) > tol


def main() -> None:
    expected = [0.0, 3.7, 7.4, 11.1]
    measured = [0.0, 3.7, 0.0, 11.1]
    for e, m in zip(expected, measured, strict=True):
        print(f"expected={e:.1f} V measured={m:.1f} V -> {'OPEN WIRE' if open_wire(m, e, 0.5) else 'ok'}")
    assert open_wire(0.0, 7.4, 0.5)


if __name__ == "__main__":
    main()