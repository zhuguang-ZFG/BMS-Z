#!/usr/bin/env python3
"""Charge current must be derated at low and high temperature."""
from __future__ import annotations


def charge_limit_a(temp_c: float, nominal_a: float) -> float:
    if temp_c < 0:
        return 0.0
    if temp_c < 10:
        return nominal_a * (temp_c / 10.0)
    if temp_c > 45:
        return nominal_a * max(0.0, 1.0 - (temp_c - 45) / 15.0)
    return nominal_a


def main() -> None:
    for t in (-5, 5, 25, 50):
        print(f"T={t:3d} C -> charge limit = {charge_limit_a(t, 2.0):.2f} A")
    assert charge_limit_a(-5, 2.0) == 0.0
    assert charge_limit_a(25, 2.0) == 2.0


if __name__ == "__main__":
    main()