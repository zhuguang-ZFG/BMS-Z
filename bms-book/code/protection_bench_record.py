#!/usr/bin/env python3
"""Bench verification: inject faults without a real cell and record pass/fail."""
from __future__ import annotations


def verdict(measured: float, limit: float, sense: str) -> str:
    if sense == "over":
        return "PASS" if measured >= limit else "FAIL"
    return "PASS" if measured <= limit else "FAIL"


def main() -> None:
    cases = [("OVP", 4.26, 4.20, "over"), ("UVP", 2.40, 2.50, "under"), ("OCP", 12.0, 10.0, "over")]
    for name, m, lim, sense in cases:
        print(f"{name}: measured={m} limit={lim} -> {verdict(m, lim, sense)}")
    assert verdict(4.26, 4.20, "over") == "PASS"


if __name__ == "__main__":
    main()