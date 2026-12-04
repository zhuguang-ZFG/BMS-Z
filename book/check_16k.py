#!/usr/bin/env python3
"""Check that every published 16K PDF has the intended physical page size."""
from __future__ import annotations

import argparse
from pathlib import Path

try:
    import fitz
except ImportError as exc:  # pragma: no cover - CI installs PyMuPDF
    raise SystemExit("16K 门禁需要 PyMuPDF（pip install PyMuPDF）") from exc

ROOT = Path(__file__).resolve().parent
EXPECTED = (
    ROOT / "dist/volume-1/book-16k-1.pdf",
    ROOT / "dist/volume-1/book-16k-2.pdf",
    ROOT / "dist/volume-2/book-16k-1.pdf",
)
WIDTH_MM, HEIGHT_MM = 185.0, 260.0
TOLERANCE_MM = 0.5


def check(path: Path) -> tuple[int, float, float]:
    if not path.is_file():
        raise ValueError(f"缺少 16K PDF：{path}")
    document = fitz.open(path)
    try:
        page_count = document.page_count
        if not page_count:
            raise ValueError(f"16K PDF 没有页面：{path}")
        sizes = {
            (round(page.rect.width * 25.4 / 72, 2), round(page.rect.height * 25.4 / 72, 2))
            for page in document
        }
    finally:
        document.close()
    if len(sizes) != 1:
        raise ValueError(f"页面尺寸不一致：{path} -> {sorted(sizes)}")
    width, height = next(iter(sizes))
    if abs(width - WIDTH_MM) > TOLERANCE_MM or abs(height - HEIGHT_MM) > TOLERANCE_MM:
        raise ValueError(f"不是 185×260 mm：{path} -> {width}×{height} mm")
    return page_count, width, height


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    paths = tuple(args.root / path.relative_to(ROOT / "dist") for path in EXPECTED)
    for path in paths:
        pages, width, height = check(path)
        print(f"PASS: {path} · {pages} 页 · {width}×{height} mm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
