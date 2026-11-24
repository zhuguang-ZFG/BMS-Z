#!/usr/bin/env python3
"""Fault latch: a tripped fault stays latched until an explicit reset."""
from __future__ import annotations


def latch(state: str, fault: bool, reset: bool) -> str:
    if reset:
        return "NORMAL"
    if fault:
        return "LATCHED"
    return state


def main() -> None:
    s = "NORMAL"
    for f, r in [(True, False), (False, False), (False, True)]:
        s = latch(s, f, r)
        print(f"fault={f} reset={r} -> {s}")
    assert s == "NORMAL"


if __name__ == "__main__":
    main()