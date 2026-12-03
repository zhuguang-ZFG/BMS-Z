#!/usr/bin/env python3
"""AI sign-off chain: human must sign off after AI draft."""
from __future__ import annotations


def signed_off(human_approved: bool, ai_drafted: bool) -> bool:
    return ai_drafted and human_approved


def main() -> None:
    print("signed off?", signed_off(True, True))
    assert signed_off(True, True)
    assert not signed_off(False, True)


if __name__ == "__main__":
    main()