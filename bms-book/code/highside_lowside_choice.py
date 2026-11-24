#!/usr/bin/env python3
"""High-side vs. low-side current sensing: common-mode range drives the choice."""
from __future__ import annotations


def recommend(common_mode_v: float) -> str:
    if common_mode_v > 30:
        return "high-side (isolated amplifier)"
    return "low-side (direct shunt)"


def main() -> None:
    for v in (5, 48, 400):
        print(f"common-mode={v:3d} V -> {recommend(v)}")
    assert recommend(400).startswith("high-side")


if __name__ == "__main__":
    main()