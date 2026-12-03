import sys
from pathlib import Path

import pytest
from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common


@pytest.mark.parametrize('kind,name,index', [
    ('text', 'NotoSansCJK-Regular.ttc', 2),
    ('bold', 'NotoSansCJK-Bold.ttc', 2),
    ('title', 'NotoSansCJK-Bold.ttc', 2),
    ('hei', 'NotoSansCJK-Regular.ttc', 2),
    ('handwriting', 'NotoSerifCJK-Regular.ttc', 2),
    ('mono', 'DejaVuSansMono.ttf', 0),
])
def test_linux_fonts_are_selected_without_windows_paths(monkeypatch, kind, name, index):
    common.font.cache_clear()
    monkeypatch.setattr(Path, 'is_file', lambda path: path.name == name)
    monkeypatch.setattr(ImageFont, 'truetype', lambda path, size, index=0: (Path(path).name, size, index))
    try:
        assert common.font(kind, 24) == (name, 24, index)
    finally:
        common.font.cache_clear()


def test_missing_chinese_font_fails_with_installation_hint(monkeypatch):
    common.font.cache_clear()
    monkeypatch.setattr(Path, 'is_file', lambda path: False)
    with pytest.raises(FileNotFoundError, match='fonts-noto-cjk'):
        common.font('text', 24)


@pytest.mark.parametrize('kind,name', [
    ('text', 'msyh.ttc'),
    ('bold', 'msyhbd.ttc'),
    ('title', 'msyhbd.ttc'),
    ('hei', 'simhei.ttf'),
    ('handwriting', 'simkai.ttf'),
    ('mono', 'consola.ttf'),
])
def test_existing_windows_fonts_take_priority(monkeypatch, kind, name):
    common.font.cache_clear()
    monkeypatch.setattr(Path, 'is_file', lambda path: True)
    monkeypatch.setattr(ImageFont, 'truetype', lambda path, size, index=0: (Path(path).name, size, index))
    try:
        assert common.font(kind, 24) == (name, 24, 0)
    finally:
        common.font.cache_clear()
