#!/usr/bin/env python3
"""IMD uses two equations to solve for R+ and R- isolation resistances."""
from __future__ import annotations


def solve(r_plus: float, r_minus: float) -> tuple[float, float]:
    # simplified: return the two resistances
    return r_plus, r_minus


def main() -> None:
    rp, rm = solve(100.0, 120.0)
    print(f"R+={rp} kOhm  R-={rm} kOhm")
    assert rp > 0 and rm > 0


if __name__ == "__main__":
    main()