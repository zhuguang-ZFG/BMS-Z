"""Check graph coordinates and publication copies, not only caption numbers."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import gen_balance_settle_storyboard as generator  # noqa: E402 -- repository script path

STORY = ROOT / 'docs/circuits/handraw/storyboard/balance-settle-window'
EXPORT = ROOT / 'docs/circuits/handraw/exports'
NS = '{http://www.w3.org/2000/svg}'


def test_five_sources_are_reproducible_and_have_accessible_explanation():
    for number in range(1, 6):
        source = generator.panel(number)
        assert (STORY / f'frame-{number:02d}.svg').read_text(encoding='utf-8') == source
        root = ET.fromstring(source)
        assert root.find(NS + 'title').text
        assert '13.50' in root.find(NS + 'desc').text


def test_tail_geometry_uses_polarization_not_ohmic_amplitude():
    root = ET.fromstring(generator.panel(5))
    curve = next(node for node in root.iter(NS+'path')
                 if node.get('id') == 'polarization-tail')
    points = [(float(x),float(y)) for x,y in re.findall(r'([\d.]+),([\d.]+)',curve.get('d'))]
    assert len(points) == 136
    # Independent fixed samples; x=500+t*400/135, y=370-70*V_mV.
    assert points[0] == pytest.approx((500,181), abs=.0005)
    assert points[45] == pytest.approx((633.333333333,300.470785619), abs=.0005)
    assert points[135] == pytest.approx((900,360.590244078), abs=.0005)
    assert all(a[1] < b[1] for a,b in zip(points,points[1:], strict=False))


def test_animation_has_five_frames_and_print_uses_complete_last_panel():
    with Image.open(EXPORT / 'balance-settle-window.webp') as animation:
        assert animation.n_frames == 5
        assert animation.size == (960,560)
    assert (ROOT/'bms-book/assets/print/balance-settle-window.webp').read_bytes() == (
        EXPORT/'balance-settle-window-end.webp').read_bytes()
