#!/usr/bin/env python3
"""Over-voltage recovery uses hysteresis: trip at 4.25 V, recover only below 4.10 V."""
from __future__ import annotations


def recovered(v: float, trip: float, recover: float, tripped: bool) -> bool:
    if tripped:
        return v <= recover
    return v >= trip


def main() -> None:
    trip, recover = 4.25, 4.10
    for v in (4.26, 4.20, 4.12, 4.09):
        print(f"V={v:.2f}  tripped? {recovered(v, trip, recover, True)}")
    assert recovered(4.09, trip, recover, True) is True
    assert recovered(4.12, trip, recover, True) is False


if __name__ == "__main__":
    main()