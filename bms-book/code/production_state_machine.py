#!/usr/bin/env python3
"""Production state machine: idle -> running -> done, with abort path."""
from __future__ import annotations

STATES = ["IDLE", "RUNNING", "DONE", "ABORTED"]


def main() -> None:
    print(" -> ".join(STATES))
    assert "ABORTED" in STATES


if __name__ == "__main__":
    main()