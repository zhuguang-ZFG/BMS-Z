#!/usr/bin/env python3
"""One data frame travels through five modules; timing budget is the sum of their latencies."""
from __future__ import annotations


def total_latency_ms(*stages_ms: float) -> float:
    if any(s < 0 for s in stages_ms):
        raise ValueError("latencies must be nonnegative")
    return sum(stages_ms)


def main() -> None:
    stages = {"sample": 2.0, "filter": 1.0, "estimate": 3.0, "decide": 1.0, "drive": 2.0}
    t = total_latency_ms(*stages.values())
    print("stage latencies (ms):", stages)
    print(f"total loop latency = {t:.1f} ms")
    assert abs(t - 9.0) < 1e-9


if __name__ == "__main__":
    main()