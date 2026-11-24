#!/usr/bin/env python3
"""AI output cannot be evidence; evidence must come first."""
from __future__ import annotations


def allowed(ai_output: bool, evidence_present: bool) -> bool:
    return evidence_present and not ai_output


def main() -> None:
    print("AI-only evidence allowed?", allowed(True, False))
    print("Evidence present allowed?", allowed(False, True))
    assert not allowed(True, False)
    assert allowed(False, True)


if __name__ == "__main__":
    main()