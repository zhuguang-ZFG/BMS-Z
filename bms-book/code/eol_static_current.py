#!/usr/bin/env python3
"""EOL static current: measure quiescent current against limit."""
from __future__ import annotations


def pass_fail(measured_ma: float, limit_ma: float) -> str:
    return "PASS" if measured_ma <= limit_ma else "FAIL"


def main() -> None:
    print(pass_fail(0.8, 1.0))
    print(pass_fail(1.5, 1.0))
    assert pass_fail(0.8, 1.0) == "PASS"
    assert pass_fail(1.5, 1.0) == "FAIL"


if __name__ == "__main__":
    main()