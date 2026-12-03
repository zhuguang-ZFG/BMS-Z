#!/usr/bin/env python3
"""Common-drain vs. common-source MOS pairing: drive voltage and heat differ."""
from __future__ import annotations

CONFIGS = {
    "common drain": {"drive_v": 10.0, "heat_w": 2.0},
    "common source": {"drive_v": 12.0, "heat_w": 1.5},
}


def main() -> None:
    for name, c in CONFIGS.items():
        print(f"{name:15s} drive={c['drive_v']:.1f} V  heat={c['heat_w']:.1f} W")
    assert CONFIGS["common source"]["heat_w"] < CONFIGS["common drain"]["heat_w"]


if __name__ == "__main__":
    main()