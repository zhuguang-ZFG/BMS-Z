#!/usr/bin/env python3
"""Five protections: each trips a different switch and recovers under a different condition."""
from __future__ import annotations

PROTECTIONS = {
    "OVP": ("charge MOS", "voltage below recovery threshold for N cycles"),
    "UVP": ("discharge MOS", "voltage above recovery threshold"),
    "OCP": ("both MOS", "current returns to normal and timer expires"),
    "SCP": ("both MOS (hardware)", "manual reset or power cycle"),
    "OTP": ("both MOS", "temperature below recovery threshold"),
}


def main() -> None:
    for name, (sw, rec) in PROTECTIONS.items():
        print(f"{name:4s} trips {sw:22s} recovers when {rec}")
    assert "SCP" in PROTECTIONS and PROTECTIONS["SCP"][0].startswith("both")


if __name__ == "__main__":
    main()