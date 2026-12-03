#!/usr/bin/env python3
"""Inside the cell ions move; outside the cell electrons move. Both are needed for power."""
from __future__ import annotations


def energy_wh(capacity_ah: float, nominal_v: float) -> float:
    if capacity_ah <= 0 or nominal_v <= 0:
        raise ValueError("capacity and voltage must be positive")
    return capacity_ah * nominal_v


def main() -> None:
    cap = 3.0  # Ah
    v = 3.7    # V
    e = energy_wh(cap, v)
    print(f"capacity={cap} Ah  voltage={v} V  energy={e:.1f} Wh")
    print("ions carry charge inside the cell; electrons carry it through the load")
    assert abs(e - 11.1) < 1e-9


if __name__ == "__main__":
    main()