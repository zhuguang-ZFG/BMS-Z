#!/usr/bin/env python3
"""Protection is a state machine: trip requires N consecutive over-limit samples."""
from __future__ import annotations


def state_step(state: str, over: bool, counter: int, n: int) -> tuple[str, int]:
    if state == "NORMAL":
        if over:
            counter += 1
            if counter >= n:
                return "TRIPPED", counter
        else:
            counter = 0
        return "NORMAL", counter
    # TRIPPED: requires recovery condition (handled outside)
    return "TRIPPED", counter


def main() -> None:
    state, c = "NORMAL", 0
    samples = [False, True, True, True, False]
    for i, over in enumerate(samples):
        state, c = state_step(state, over, c, 3)
        print(f"sample {i}: over={over} -> state={state} counter={c}")
    assert state == "TRIPPED"


if __name__ == "__main__":
    main()