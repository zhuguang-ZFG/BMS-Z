#!/usr/bin/env python3
"""Frame structure carries trust: header, payload, CRC, terminator."""
from __future__ import annotations

FIELDS = ["header", "length", "payload", "CRC", "terminator"]


def main() -> None:
    print("frame fields:", " | ".join(FIELDS))
    assert "CRC" in FIELDS


if __name__ == "__main__":
    main()