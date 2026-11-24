#!/usr/bin/env python3
"""Watchdog: if loop slack (period - execution) goes negative, trigger reset."""
from __future__ import annotations


def watchdog_ok(period_ms: float, exec_ms: float) -> bool:
    return exec_ms < period_ms


def main() -> None:
    for ex in (5.0, 9.5, 10.5):
        print(f"exec={ex} ms  period=10 ms  ok={watchdog_ok(10.0, ex)}")
    assert watchdog_ok(10.0, 9.5) and not watchdog_ok(10.0, 10.5)


if __name__ == "__main__":
    main()