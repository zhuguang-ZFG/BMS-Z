#!/usr/bin/env python3
"""GB/T 27930 handshake: charger and BMS exchange capability before charging."""
from __future__ import annotations

STEPS = ["BHM", "BRM", "BCP", "BRO", "BCL", "BCS", "BST"]


def main() -> None:
    print("GB/T 27930 handshake steps:", " -> ".join(STEPS))
    assert STEPS[0] == "BHM" and STEPS[-1] == "BST"


if __name__ == "__main__":
    main()