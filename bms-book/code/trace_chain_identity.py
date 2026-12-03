#!/usr/bin/env python3
"""Trace chain identity: each sample carries source_id + record_seq + t_ms."""
from __future__ import annotations

import hashlib


def make_id(src: str, seq: int, t_ms: int) -> str:
    return hashlib.sha256(f"{src}|{seq}|{t_ms}".encode()).hexdigest()[:12]


def main() -> None:
    print(make_id("AFE", 1, 1000))
    assert len(make_id("AFE", 1, 1000)) == 12


if __name__ == "__main__":
    main()