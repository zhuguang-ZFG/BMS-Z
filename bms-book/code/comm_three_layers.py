#!/usr/bin/env python3
"""Communication has three layers: physical, protocol, application."""
from __future__ import annotations

LAYERS = ["physical (wiring/clock)", "protocol (frame/CRC)", "application (semantics)"]


def main() -> None:
    for i, layer in enumerate(LAYERS, 1):
        print(f"{i}. {layer}")
    assert len(LAYERS) == 3


if __name__ == "__main__":
    main()