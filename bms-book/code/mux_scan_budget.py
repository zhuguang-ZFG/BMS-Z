#!/usr/bin/env python3
"""Multiplexer scan budget: total conversion time must fit within the loop period."""
from __future__ import annotations


def scan_time_ms(n_channels: int, conv_us: float) -> float:
    if n_channels < 1 or conv_us <= 0:
        raise ValueError("invalid inputs")
    return n_channels * conv_us / 1000.0


def main() -> None:
    t = scan_time_ms(16, 100)
    print(f"16 channels x 100 us = {t:.2f} ms")
    assert t < 5.0


if __name__ == "__main__":
    main()