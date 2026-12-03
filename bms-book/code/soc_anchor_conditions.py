#!/usr/bin/env python3
"""SOC OCV anchor is only valid at rest with low current and known temperature."""
from __future__ import annotations


def anchor_valid(current_a: float, rest_s: float, temp_known: bool) -> bool:
    return abs(current_a) < 0.1 and rest_s >= 300 and temp_known


def main() -> None:
    cases = [
        (0.0, 600, True, True),
        (2.0, 600, True, False),
        (0.0, 60, True, False),
        (0.0, 600, False, False),
    ]
    for i, r, temp_known, expected in cases:
        result = anchor_valid(i, r, temp_known)
        print(f"I={i} A rest={r}s temp_known={temp_known} -> anchor_valid={result}")
        assert result is expected


if __name__ == "__main__":
    main()
