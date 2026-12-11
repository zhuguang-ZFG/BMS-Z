"""Regression coverage for the combined EPUB's volume cover navigation."""
import importlib
import sys
from pathlib import Path

from lxml import etree as ET

BOOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOK))
combined_epub = importlib.import_module("combined_epub")


def test_simplified_volume_cover_keeps_its_navigation_anchor():
    header = ET.fromstring(
        f'<header xmlns="{combined_epub.X[1:-1]}" class="cover" '
        'aria-labelledby="book-title"><div><h1 id="book-title">完整封面标题</h1></div></header>'
    )

    combined_epub.simplify_volume_cover(header)

    title = header.find(f".//{combined_epub.X}h1")
    assert header.get("class") == "cover"
    assert header.get("aria-labelledby") == "book-title"
    assert title is not None and title.get("id") == "book-title"
