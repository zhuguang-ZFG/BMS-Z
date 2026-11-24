#!/usr/bin/env python3
"""A protection board has five recognizable part groups."""
from __future__ import annotations

PARTS = ["AFE/monitor IC", "MOSFETs", "sense resistor", "NTC", "passives (R/C)"]


def main() -> None:
    for i, p in enumerate(PARTS, 1):
        print(f"{i}. {p}")
    assert len(PARTS) == 5


if __name__ == "__main__":
    main()