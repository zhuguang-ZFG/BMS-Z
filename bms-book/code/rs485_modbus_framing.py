#!/usr/bin/env python3
"""Modbus RTU frame: address, function, data, CRC16."""
from __future__ import annotations


def frame_len(data_bytes: int) -> int:
    return 1 + 1 + data_bytes + 2  # addr + func + data + crc


def main() -> None:
    print(f"Modbus RTU frame with 4 data bytes = {frame_len(4)} bytes")
    assert frame_len(4) == 8


if __name__ == "__main__":
    main()