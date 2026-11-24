#!/usr/bin/env python3
"""AI failure probes: adversarial inputs must be tested before sign-off."""
from __future__ import annotations


def probe_passed(adversarial_ok: bool, edge_ok: bool) -> bool:
    return adversarial_ok and edge_ok


def main() -> None:
    print("probes passed?", probe_passed(True, True))
    assert probe_passed(True, True)
    assert not probe_passed(True, False)


if __name__ == "__main__":
    main()