#!/usr/bin/env python3
"""AFE does analog sampling/protection; MCU does logic/communication. Neither alone suffices."""
from __future__ import annotations


def roles() -> dict:
    return {"AFE": ["sample", "protect", "balance"], "MCU": ["logic", "comm", "record"]}


def main() -> None:
    r = roles()
    for k, v in r.items():
        print(f"{k}: {', '.join(v)}")
    assert "sample" in r["AFE"] and "comm" in r["MCU"]


if __name__ == "__main__":
    main()