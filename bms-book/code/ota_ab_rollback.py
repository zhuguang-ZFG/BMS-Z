#!/usr/bin/env python3
"""OTA A/B rollback: if new image fails health check, revert to previous slot."""
from __future__ import annotations


def boot_slot(new_ok: bool) -> str:
    return "A (new)" if new_ok else "B (rollback)"


def main() -> None:
    print("new image OK ->", boot_slot(True))
    print("new image FAIL ->", boot_slot(False))
    assert boot_slot(False) == "B (rollback)"


if __name__ == "__main__":
    main()