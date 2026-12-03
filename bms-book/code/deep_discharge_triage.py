#!/usr/bin/env python3
"""A deeply discharged cell must be triaged by voltage before any activation attempt."""
from __future__ import annotations


def triage(voltage_v: float) -> str:
    if voltage_v < 1.0:
        return "discard: copper dissolution risk"
    if voltage_v < 2.0:
        return "slow-charge with current limit and monitor"
    if voltage_v < 2.5:
        return "normal charge after inspection"
    return "charge normally"


def main() -> None:
    cases = [0.8, 1.2, 2.2, 3.0, 3.3]
    for v in cases:
        print(f"V={v:.2f} V -> {triage(v)}")
    assert triage(1.2) == "slow-charge with current limit and monitor"
    assert triage(0.8) == "discard: copper dissolution risk"


if __name__ == "__main__":
    main()