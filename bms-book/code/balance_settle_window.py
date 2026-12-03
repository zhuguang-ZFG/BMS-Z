#!/usr/bin/env python3
"""Chapter 9 synthetic charge ledger and single-RC switch-off evidence.

Capacity mismatch alone adds no charge mismatch to an ideal equal-Ah cycle.
The RC example starts with zero polarization before balancing; a long 180 mA
bleed approaches I*R1. Prior pack current, AFE/filter and switching delays are
separate inputs to a real sampling budget, not modeled by this tail.
"""
from __future__ import annotations

import math


def equal_ah_cycles(capacities=(10.0, 9.9), throughput_ah=9.9, cycles=4):
    """Return (after-discharge, after-recharge) states, ideal unity efficiency."""
    if (not capacities or any(not math.isfinite(c) or c <= 0 for c in capacities)
            or not math.isfinite(throughput_ah)
            or throughput_ah < 0 or throughput_ah > min(capacities)):
        raise ValueError("throughput must fit every cell")
    if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 0:
        raise ValueError("cycles must be a nonnegative integer")
    charge = tuple(capacities)
    result = []
    for _ in range(cycles):
        discharged = tuple(q - throughput_ah for q in charge)
        charge = tuple(q + throughput_ah for q in discharged)
        result.append((discharged, charge))
    return result


def daily_balance_demand(throughput_ah, efficiency_difference,
                         self_discharge_difference_a, parasitic_difference_a,
                         initial_mismatch_ah=0.0, recovery_days=1.0):
    """Conservative aligned-sign daily Ah budget, with planned initial recovery.

    throughput_ah is daily charge throughput; efficiency_difference is the
    difference in stored-Ah/input-Ah ratios. Absolute differences are added,
    so cancellation is not assumed. This is not capacity difference * cycles.
    """
    values = (throughput_ah, efficiency_difference, self_discharge_difference_a,
              parasitic_difference_a, initial_mismatch_ah, recovery_days)
    if any(not math.isfinite(v) or v < 0 for v in values) or recovery_days == 0:
        raise ValueError("finite nonnegative inputs and positive recovery_days required")
    if efficiency_difference > 1:
        raise ValueError("efficiency difference must be a fraction")
    return (throughput_ah * efficiency_difference
            + 24 * (self_discharge_difference_a + parasitic_difference_a)
            + initial_mismatch_ah / recovery_days)


def polarization_after_off(elapsed_s, *, current_a=0.180, r1_ohm=0.015,
                           c1_f=3000.0, on_s=math.inf):
    """Magnitude in V; zero initial RC state, constant bleed, then zero current."""
    if (any(not math.isfinite(v) for v in (elapsed_s, current_a, r1_ohm, c1_f))
            or math.isnan(on_s) or elapsed_s < 0 or on_s < 0
            or r1_ohm <= 0 or c1_f <= 0):
        raise ValueError("nonnegative times and positive RC parameters required")
    tau = r1_ohm * c1_f
    amplitude = abs(current_a) * r1_ohm * (-math.expm1(-on_s / tau))
    return amplitude * math.exp(-elapsed_s / tau)


def tail_wait_s(initial_v, tolerance_v, tau_s):
    """Time to <= tolerance in one isolated exponential tail (not AFE settling)."""
    if (any(not math.isfinite(v) for v in (initial_v, tolerance_v, tau_s))
            or initial_v < 0 or tolerance_v <= 0 or tau_s <= 0):
        raise ValueError("nonnegative amplitude and positive tolerance/tau required")
    return max(0.0, tau_s * math.log(initial_v / tolerance_v)) if initial_v else 0.0

def settle_ok(elapsed_s: float, window_s: float) -> bool:
    return elapsed_s >= window_s


def main() -> None:
    for n, (discharged, charged) in enumerate(equal_ah_cycles(), 1):
        print(f"cycle {n}: discharged={discharged}, recharged={charged} Ah")
        assert all(math.isclose(a, b) for a, b in zip(charged, (10, 9.9), strict=False))
    demand = daily_balance_demand(19.8, .001, .001, .0005, .1, 10)
    print(f"daily demand={demand:.4f} Ah; 40mA*2h window=0.0800 Ah")
    print("ohmic drop while ON=18.0 mV; removed immediately in ideal switch-off")
    for t in (0, 45, 90, 135):
        print(f"after OFF {t:3d}s: polarization={1000 * polarization_after_off(t):.3f} mV")
    wait = tail_wait_s(polarization_after_off(0), .002, 45)
    print(f"isolated tail <=2mV at {wait:.2f}s; not a product sampling delay")
    assert math.isclose(demand, .0658)
    assert 13.50 < wait < 13.51


if __name__ == "__main__":
    main()
