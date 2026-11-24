#!/usr/bin/env python3
"""PCB five disciplines: placement, routing, grounding, EMC, thermal."""
from __future__ import annotations

DISCIPLINES = ["placement", "routing", "grounding", "EMC", "thermal"]


def main() -> None:
    for i, d in enumerate(DISCIPLINES, 1):
        print(f"{i}. {d}")
    assert len(DISCIPLINES) == 5


if __name__ == "__main__":
    main()