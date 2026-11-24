#!/usr/bin/env python3
"""Write access to BMS parameters must be locked down by authentication."""
from __future__ import annotations


def write_allowed(authenticated: bool, in_service_mode: bool) -> bool:
    return authenticated and in_service_mode


def main() -> None:
    cases = [(True, True), (True, False), (False, True), (False, False)]
    for a, s in cases:
        print(f"auth={a} service={s} -> write_allowed={write_allowed(a, s)}")
    assert write_allowed(True, True) and not write_allowed(False, True)


if __name__ == "__main__":
    main()