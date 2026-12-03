"""Numerical and state-order invariants of the m04 review diagrams."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import precharge_visuals as visuals


def test_chart_coordinates_encode_the_book_rc_model():
    p=visuals.example()
    for t,x,y in visuals.curve_samples():
        recovered_t=(x-visuals.X0)/(visuals.X1-visuals.X0)*visuals.TMAX
        recovered_v=(visuals.Y0-y)/(visuals.Y0-visuals.Y1)*p['pack_v']
        assert recovered_t == pytest.approx(t)
        assert recovered_v == pytest.approx(visuals.model.bus_voltage_v(
            t,p['pack_v'],p['resistance_ohm'],p['capacitance_f']))
    c=visuals.calculated()
    assert c['tau']==pytest.approx(.17)
    assert c['t90']==pytest.approx(.3914394658)
    assert c['t95']==pytest.approx(.5092744865)
    assert c['source_j']==pytest.approx(152)
    assert c['resistor_j']==pytest.approx(79.8)
    assert c['capacitor_j']==pytest.approx(72.2)
    assert c['source_j']==pytest.approx(c['resistor_j']+c['capacitor_j'])


def test_handoff_requires_permission_then_command_then_observation():
    states=visuals.PERMIT_STATES
    assert all(not command or permit for _,permit,command,_,_ in states)
    assert all(not observed or command for _,_,command,observed,_ in states)
    assert all(k2 or observed for _,_,_,observed,k2 in states)
    permit_at=next(t for t,p,_,_,_ in states if p)
    command_at=next(t for t,_,c,_,_ in states if c)
    confirm_at=next(t for t,_,_,o,_ in states if o)
    release_at=next(t for t,_,_,_,k2 in states if not k2)
    assert permit_at<command_at<confirm_at<release_at


def test_diagrams_are_single_pass_and_static_copies_have_unique_ids():
    for name,source in visuals.sources().items():
        root=ET.fromstring(source)
        ids=[el.get('id') for el in root.iter() if el.get('id')]
        assert len(ids)==len(set(ids)),name
        for el in root.iter():
            if el.tag.split('}')[-1].startswith('animate'):
                assert el.get('repeatCount')=='1',name
                assert el.get('fill')=='freeze',name
        assert 'prefers-reduced-motion' in source
        assert (visuals.ASSETS/name).read_text(encoding='utf-8')==source
