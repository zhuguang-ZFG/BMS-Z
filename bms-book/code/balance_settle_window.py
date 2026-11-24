#!/usr/bin/env python3
"""Balance settling window: wait long enough for the pack to equilibrate after balancing."""
from __future__ import annotations


def settle_ok(elapsed_s: float, window_s: float) -> bool:
    return elapsed_s >= window_s


def main() -> None:
    for t in (30, 60, 120):
        print(f"elapsed={t:3d}s  settle={settle_ok(t, 90)}")
    assert settle_ok(120, 90) and not settle_ok(30, 90)


if __name__ == "__main__":
    main()