#!/usr/bin/env python3
"""dT/dt reacts earlier than absolute temperature: rate threshold vs. level threshold."""
from __future__ import annotations


def alarm_level(temp_c: float, level_c: float, rate_c_per_min: float, rate_threshold: float) -> str:
    if temp_c >= level_c:
        return "level alarm"
    if rate_c_per_min >= rate_threshold:
        return "rate alarm (early)"
    return "no alarm"


def main() -> None:
    cases = [(35.0, 60.0, 2.0, 1.0), (55.0, 60.0, 0.5, 1.0), (40.0, 60.0, 0.2, 1.0)]
    for t, lvl, rate, thr in cases:
        print(f"T={t:4.1f}C  level={lvl}  dT/dt={rate} -> {alarm_level(t, lvl, rate, thr)}")
    assert alarm_level(35.0, 60.0, 2.0, 1.0) == "rate alarm (early)"


if __name__ == "__main__":
    main()