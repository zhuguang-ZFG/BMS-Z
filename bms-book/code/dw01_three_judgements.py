#!/usr/bin/env python3
"""DW01 (6-pin) makes three kinds of judgement: over-voltage, under-voltage, over-current."""
from __future__ import annotations

JUDGEMENTS = ["over-voltage (OV)", "under-voltage (UV)", "over-current (OC, charge & discharge)"]


def main() -> None:
    for j in JUDGEMENTS:
        print("- " + j)
    assert len(JUDGEMENTS) == 3


if __name__ == "__main__":
    main()