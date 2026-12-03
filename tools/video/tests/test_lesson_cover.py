import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lesson_cover
import spec


@pytest.mark.parametrize('size', [(1920, 1080), (1080, 1920)])
def test_series_drop_cover_keeps_full_loop_and_c_reference_inside_safe_area(size):
    lesson = spec.load_spec('I-C00-L02-series-drop')
    image, layout = lesson_cover.render(size, lesson)

    assert image.size == size
    assert lesson_cover.CIRCUIT_CROP[2] > 800  # right return wire and C node are at x=800
    assert lesson_cover.CIRCUIT_CROP[3] > 490  # the final KVL line ends below y=470
    assert lesson_cover.issues(image, layout) == []

    x1, _y1, x2, _y2 = layout['boxes']['circuit']
    safe_right = size[0] - max(0, (size[0] - size[1] * 4 / 3) / 2)
    assert safe_right - x2 >= 24
    if size[0] > size[1]:
        assert x1 > 800  # the circuit stays clear of the title column


@pytest.mark.parametrize('size', [(1920, 1080), (1080, 1920)])
def test_reference_ground_cover_uses_probe_reversal_art_and_safe_title_layout(size):
    lesson = spec.load_spec('I-C00-L05-reference-ground')
    image, layout = lesson_cover.render(size, lesson)

    assert image.size == size
    assert {'title-0', 'title-1', 'circuit'} <= set(layout['boxes'])
    if size[0] > size[1]:
        assert 'prompt' in layout['boxes']
    assert lesson_cover.issues(image, layout) == []
