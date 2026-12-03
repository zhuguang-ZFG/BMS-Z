#!/usr/bin/env python3
"""DTC snapshot freeze: capture freeze-frame data at the moment of fault."""
from __future__ import annotations


def freeze(fault: bool, frame: dict) -> dict | None:
    return dict(frame) if fault else None


def main() -> None:
    f = freeze(True, {"soc": 0.5, "v": 3.7})
    print("frozen frame:", f)
    assert f is not None and f["soc"] == 0.5


if __name__ == "__main__":
    main()