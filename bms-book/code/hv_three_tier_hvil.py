#!/usr/bin/env python3
"""HVIL three tiers: pack-level, contactor-level, manual-disconnect."""
from __future__ import annotations

TIERS = ["pack-level HVIL", "contactor-level HVIL", "manual disconnect loop"]


def main() -> None:
    for t in TIERS:
        print("- " + t)
    assert len(TIERS) == 3


if __name__ == "__main__":
    main()