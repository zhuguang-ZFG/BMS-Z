#!/usr/bin/env python3
"""Four negative terminals (B-, P-, C-, D-) have distinct roles; swapping them is dangerous."""
from __future__ import annotations

PORTS = {
    "B-": "battery negative (cell side)",
    "P-": "pack/load negative",
    "C-": "charge negative",
    "D-": "discharge negative",
}


def main() -> None:
    for k, v in PORTS.items():
        print(f"{k:3s} -> {v}")
    assert len(PORTS) == 4


if __name__ == "__main__":
    main()