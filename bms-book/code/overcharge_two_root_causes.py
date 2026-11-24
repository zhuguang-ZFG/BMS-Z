#!/usr/bin/env python3
"""Overcharge has two root causes: charger setpoint error and BMS OVP failure."""
from __future__ import annotations

CAUSES = ["charger setpoint too high", "BMS OVP not triggered"]


def main() -> None:
    for c in CAUSES:
        print("- " + c)
    assert len(CAUSES) == 2


if __name__ == "__main__":
    main()