#!/usr/bin/env python3
"""Daisy-chain isolation: each node must be galvanically isolated for high voltage."""
from __future__ import annotations


def isolated(n_nodes: int, iso_per_node: bool) -> bool:
    return iso_per_node and n_nodes >= 1


def main() -> None:
    for n in (1, 4, 12):
        print(f"{n} nodes, isolated={isolated(n, True)}")
    assert isolated(12, True)


if __name__ == "__main__":
    main()