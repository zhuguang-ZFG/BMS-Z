#!/usr/bin/env python3
"""Four things that corrupt SOC: current offset, capacity fade, temperature, self-discharge."""
from __future__ import annotations

TROUBLE = ["current offset", "capacity fade", "temperature", "self-discharge"]


def main() -> None:
    for t in TROUBLE:
        print("- " + t)
    assert len(TROUBLE) == 4


if __name__ == "__main__":
    main()