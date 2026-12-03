import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import precharge_motion as motion


def test_instrument_voltage_follows_same_physical_clock_as_rc_curve():
    source='m04-precharge-curve.svg'
    assert motion.state(source,0)['voltage']==0
    t95=motion.visuals.calculated()['t95']
    presentation=.8+5.2*t95/.8
    s=motion.state(source,presentation)
    assert s['voltage']==pytest.approx(380)
    assert s['current']==pytest.approx(20/170)


def test_transfer_instruments_do_not_equate_command_with_observation():
    s=motion.state('m04-precharge-permit.svg',5)
    assert s['permit'] and s['command']
    assert not s['k1'] and s['k2']
    overlap=motion.state('m04-precharge-permit.svg',7)
    assert overlap['k1'] and overlap['k2']
    transferred=motion.state('m04-precharge-permit.svg',9)
    assert transferred['k1'] and not transferred['k2']
