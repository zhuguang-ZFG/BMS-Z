#!/usr/bin/env python3
"""SMBus vs BLE: wired vs. wireless, different trust boundaries."""
from __future__ import annotations

BOUNDARIES = {
    "SMBus": "wired, on-board, trusted",
    "BLE": "wireless, off-board, must authenticate",
}


def main() -> None:
    for k, v in BOUNDARIES.items():
        print(f"{k:6s} -> {v}")
    assert "BLE" in BOUNDARIES


if __name__ == "__main__":
    main()