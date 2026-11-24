#!/usr/bin/env python3
"""Capstone rubric: evidence must be traceable to source."""
from __future__ import annotations

CRITERIA = ["traceable evidence", "reproducible measurement", "written rationale"]


def main() -> None:
    for c in CRITERIA:
        print("- " + c)
    assert len(CRITERIA) == 3


if __name__ == "__main__":
    main()