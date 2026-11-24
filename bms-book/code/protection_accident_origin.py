#!/usr/bin/env python3
"""Dropping one protection layer maps to a specific accident mode."""
from __future__ import annotations

MISSING = {
    "no OVP": "overcharge -> thermal runaway",
    "no UVP": "over-discharge -> copper dissolution",
    "no OCP": "sustained overcurrent -> MOS burnout",
    "no SCP": "short circuit -> arc / fire",
    "no OTP": "thermal runaway without cutoff",
}


def main() -> None:
    for k, v in MISSING.items():
        print(f"{k:8s} -> {v}")
    assert "no SCP" in MISSING


if __name__ == "__main__":
    main()