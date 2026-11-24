#!/usr/bin/env python3
"""Protection board vs. smart BMS vs. distributed BMS: capability ladder."""
from __future__ import annotations

FORMS = {
    "protection board": {"soc": False, "balance": False, "comm": False, "data": False},
    "smart BMS": {"soc": True, "balance": True, "comm": True, "data": True},
    "distributed BMS": {"soc": True, "balance": True, "comm": True, "data": True},
}


def main() -> None:
    for name, caps in FORMS.items():
        on = [k for k, v in caps.items() if v]
        print(f"{name:18s} -> {', '.join(on) if on else 'none'}")
    assert FORMS["protection board"]["soc"] is False
    assert FORMS["smart BMS"]["comm"] is True


if __name__ == "__main__":
    main()