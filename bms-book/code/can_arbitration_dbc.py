#!/usr/bin/env python3
"""CAN arbitration: lower ID wins; DBC maps signals to frames."""
from __future__ import annotations


def winner(ids: list[int]) -> int:
    if not ids:
        raise ValueError("empty id list")
    return min(ids)


def main() -> None:
    print(f"arbitration winner among [0x100,0x200,0x50] = 0x{winner([0x100,0x200,0x50]):X}")
    assert winner([0x100, 0x200, 0x50]) == 0x50


if __name__ == "__main__":
    main()