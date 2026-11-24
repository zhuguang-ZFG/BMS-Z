#!/usr/bin/env python3
"""Stacking single-cell protectors does not give multi-cell protection: no common reference."""
from __future__ import annotations


def can_protect_series(n_cells: int, single_cell_protectors: int) -> bool:
    # A single-cell protector has no Kelvin sense of the series stack; stacking
    # them leaves intermediate nodes unprotected and unbalanced.
    return n_cells == 1 and single_cell_protectors == 1


def main() -> None:
    for n in (1, 3, 6):
        ok = can_protect_series(n, n)
        print(f"{n} cells with {n} single-cell protectors -> {'OK' if ok else 'NOT protected as a stack'}")
    assert can_protect_series(1, 1) is True
    assert can_protect_series(3, 3) is False


if __name__ == "__main__":
    main()