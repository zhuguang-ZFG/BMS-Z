#!/usr/bin/env python3
"""Field data must be filtered by operating condition before drawing conclusions."""
from __future__ import annotations


def variance(xs: list[float]) -> float:
    if not xs:
        raise ValueError("empty")
    m = sum(xs) / len(xs)
    return sum((x - m) ** 2 for x in xs) / len(xs)


def main() -> None:
    xs = [1.0, 1.2, 0.9, 1.1]
    print(f"variance = {variance(xs):.4f}")
    assert variance(xs) > 0


if __name__ == "__main__":
    main()