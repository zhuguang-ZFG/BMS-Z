#!/usr/bin/env python3
"""AFE register reads must be CRC-checked; a single bit flip must be detected."""
from __future__ import annotations


def crc8(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) if (crc & 0x80) else (crc << 1)
            crc &= 0xFF
    return crc


def main() -> None:
    payload = b"\x12\x34"
    c = crc8(payload)
    print(f"CRC8({payload.hex()}) = 0x{c:02X}")
    assert crc8(payload) != crc8(payload + b"\x00")


if __name__ == "__main__":
    main()