#!/usr/bin/env python3
"""AI role circles: generator, reviewer, verifier must be distinct."""
from __future__ import annotations

ROLES = ["generator", "reviewer", "verifier"]


def main() -> None:
    print("roles:", ", ".join(ROLES))
    assert len(set(ROLES)) == 3


if __name__ == "__main__":
    main()