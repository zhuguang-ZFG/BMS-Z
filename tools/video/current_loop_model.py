"""Ideal DC calculations for volume I, chapter 0; no simulation or hardware claim."""
from __future__ import annotations

import json
import math
from pathlib import Path


def series_loop(voltage_v=5.,r1_ohm=1000.,r2_ohm=4000.,*,closed=True):
    values=(voltage_v,r1_ohm,r2_ohm)
    if not all(math.isfinite(v) for v in values) or min(r1_ohm,r2_ohm)<=0:
        raise ValueError('Finite voltage and positive finite resistances are required')
    current=voltage_v/(r1_ohm+r2_ohm) if closed else 0.
    drops=[current*r1_ohm,current*r2_ohm]
    return {'supply_v':voltage_v,'r1_ohm':r1_ohm,'r2_ohm':r2_ohm,'closed':closed,
        'currents_ma':[current*1000]*3,'drops_v':drops,
        'node_voltages_v':[voltage_v if closed else 0.,drops[1],0.],
        'switch_voltage_v':0. if closed else voltage_v,
        'powers_mw':[current*drop*1000 for drop in drops],
        'source_power_mw':voltage_v*current*1000,
        'charge_per_second_mc':current*1000}


def loaded_divider(voltage_v,r1_ohm,r2_ohm,load_ohm):
    base=series_loop(voltage_v,r1_ohm,r2_ohm)
    if not math.isfinite(load_ohm) or load_ohm<=0:
        raise ValueError('Load resistance must be positive and finite')
    parallel=1/(1/r2_ohm+1/load_ohm)
    loaded=series_loop(voltage_v,r1_ohm,parallel)
    out=loaded['drops_v'][1]
    return {'open_voltage_v':base['drops_v'][1],'loaded_voltage_v':out,
        'open_source_current_ma':base['currents_ma'][0],
        'source_current_ma':loaded['currents_ma'][0],
        'lower_current_ma':out/r2_ohm*1000,'load_current_ma':out/load_ohm*1000}


def evidence():
    return {'kind':'ideal-dc-calculation','assumptions':
        'Ideal DC voltage source, ideal wires/switch and linear resistors; steady state, no parasitic or meter loading.',
        'base':series_loop(),'swapped':series_loop(5,4000,1000),
        'open_switch':series_loop(closed=False),
        'both_doubled':series_loop(5,2000,8000),
        'book_divider':loaded_divider(12,10000,10000,10000)}


PROBE_PAIRS = ('AB', 'BC', 'AC', 'BA')


def voltage_drop_evidence():
    """Compare two ideal series loops and a nonloading voltmeter."""
    def readings(r2_ohm):
        case = series_loop(r2_ohm=r2_ohm)
        nodes = dict(zip('ABC', case['node_voltages_v'], strict=False))
        return {
            **case,
            'total_resistance_ohm': case['r1_ohm'] + case['r2_ohm'],
            'probe_readings_v': {pair: nodes[pair[0]] - nodes[pair[1]] for pair in PROBE_PAIRS},
            'loop_steps_v': [nodes[node] for node in 'CABC'],
            'loop_changes_v': [nodes[end] - nodes[start] for start, end in zip('CAB', 'ABC', strict=False)],
        }

    return {
        'kind': 'ideal-dc-calculation',
        'assumptions': 'Closed ideal switch, 5 V DC source, ideal wires and linear resistors; steady state without branches. Ideal infinite-input-resistance voltmeter reads red node minus black node.',
        'base': readings(4000.),
        'larger_r2': readings(9000.),
    }


def open_divider_evidence():
    """The open output port is B (+), C (return). The resistor loop stays closed."""
    def calculate(r1_ohm, r2_ohm):
        loop = series_loop(r1_ohm=r1_ohm, r2_ohm=r2_ohm)
        total = r1_ohm + r2_ohm
        fraction = r2_ohm / total
        va, vb, vc = loop['node_voltages_v']
        return {
            'supply_v': loop['supply_v'], 'r1_ohm': r1_ohm, 'r2_ohm': r2_ohm,
            'total_ohm': total, 'fraction': fraction,
            'arm_current_ma': loop['currents_ma'][0], 'load_current_ma': 0.,
            'vout_from_ratio_v': loop['supply_v'] * fraction,
            'red_b_black_c_v': vb - vc, 'red_a_black_b_v': va - vb,
        }

    return {
        'kind': 'ideal-dc-calculation',
        'assumptions': 'Ideal 5 V DC source and linear resistors, S1 closed, steady state. Output B to C open or observed with an ideal infinite-resistance voltmeter. C = 0 V.',
        'base': calculate(1000., 4000.),
        'both_doubled': calculate(2000., 8000.),
        'equal_arms': calculate(4000., 4000.),
    }


def loaded_divider_evidence():
    """Solve the three DC operating points for the same B–C port in lesson four."""
    supply = 12.
    r1 = r2 = 10000.
    open_loop = series_loop(supply, r1, r2)
    voc = open_loop['drops_v'][1]
    rout = 1 / (1/r1 + 1/r2)
    data = {
        'kind': 'ideal-dc-calculation',
        'assumptions': 'Ideal DC source, ideal switch on the load branch, linear resistors, infinite meter input resistance. Red probe B, black probe C (0 V). Positive source current leaves the positive terminal.',
    }
    for case, load in [('open', None), ('loaded_10k', 10000.), ('loaded_100k', 100000.)]:
        if load is None:
            lower_eq = r2
            voltage = voc
            input_ma = lower_ma = open_loop['currents_ma'][0]
            load_ma = 0.
        else:
            branch = loaded_divider(supply, r1, r2, load)
            lower_eq = 1 / (1/r2 + 1/load)
            voltage = branch['loaded_voltage_v']
            input_ma = branch['source_current_ma']
            lower_ma = branch['lower_current_ma']
            load_ma = branch['load_current_ma']
        data[case] = {
            'supply_v': supply, 'r1_ohm': r1, 'r2_ohm': r2, 'load_ohm': load,
            'lower_eq_ohm': lower_eq, 'total_ohm': r1 + lower_eq,
            'vout_v': voltage, 'upper_drop_v': supply - voltage,
            'source_ma': input_ma, 'lower_ma': lower_ma, 'load_ma': load_ma,
            'open_v': voc, 'output_ohm': rout, 'sag_pct': 100*(voc-voltage)/voc,
        }
    return data


if __name__=='__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--voltage-drop', action='store_true', help='Export the second lesson cases')
    modes.add_argument('--open-divider', action='store_true', help='Export the open divider lesson cases')
    modes.add_argument('--loaded-divider', action='store_true', help='Export the loaded divider lesson cases')
    parser.add_argument('--output', type=Path, help='Write the JSON snapshot to this path')
    args = parser.parse_args()
    if args.loaded_divider:
        cases = loaded_divider_evidence()
    elif args.open_divider:
        cases = open_divider_evidence()
    elif args.voltage_drop:
        cases = voltage_drop_evidence()
    else:
        cases = evidence()
    encoded = json.dumps(cases, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + '\n', encoding='utf-8')
    else:
        print(encoded)
