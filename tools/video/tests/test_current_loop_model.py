import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from current_loop_model import series_loop, loaded_divider


def test_three_positions_have_equal_current_while_voltage_drops_differ():
    result=series_loop(5,1000,4000)
    assert result['currents_ma']==pytest.approx([1,1,1])
    assert result['node_voltages_v']==pytest.approx([5,4,0])
    assert result['drops_v']==pytest.approx([1,4])
    assert result['powers_mw']==pytest.approx([1,4])
    assert result['source_power_mw']==pytest.approx(5)
    assert result['charge_per_second_mc']==pytest.approx(1)


def test_exchanging_resistors_preserves_current_and_moves_midpoint_voltage():
    result=series_loop(5,4000,1000)
    assert result['currents_ma']==pytest.approx([1,1,1])
    assert result['node_voltages_v']==pytest.approx([5,1,0])
    assert result['drops_v']==pytest.approx([4,1])


def test_open_switch_retains_supply_voltage_without_steady_current():
    result=series_loop(5,1000,4000,closed=False)
    assert result['currents_ma']==[0,0,0]
    assert result['drops_v']==[0,0]
    assert result['switch_voltage_v']==5


def test_loaded_divider_total_is_sum_of_branches():
    result=loaded_divider(12,10000,10000,10000)
    assert result['open_voltage_v']==pytest.approx(6)
    assert result['loaded_voltage_v']==pytest.approx(4)
    assert result['source_current_ma']==pytest.approx(.8)
    assert result['lower_current_ma']==pytest.approx(.4)
    assert result['load_current_ma']==pytest.approx(.4)
    assert result['open_source_current_ma']==pytest.approx(.6)


@pytest.mark.parametrize('values',[(5,0,4000),(5,-1000,4000),(float('nan'),1000,4000),(5,1000,float('inf'))])
def test_nonphysical_model_inputs_are_rejected(values):
    with pytest.raises(ValueError):
        series_loop(*values)
