"""Reproduce the chapter 0 divider exercise from three ngspice operating points."""
from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
from pathlib import Path

import common
from current_loop_model import loaded_divider_evidence


def run(folder: Path) -> dict:
    exe = shutil.which('ngspice_con') or shutil.which('ngspice')
    if not exe:
        raise FileNotFoundError('Install ngspice to rerun the operating points')
    folder.mkdir(parents=True, exist_ok=True)
    banner = subprocess.run([exe, '--version'], capture_output=True, text=True, check=True).stdout
    version = re.search(r'ngspice-\d+(?:\.\d+)*', banner, re.IGNORECASE)
    evidence = loaded_divider_evidence()
    cases = {}
    # These are the book's netlists. Resistances here are independent of the analytic solver.
    for key, load in [('open', None), ('loaded_10k', '10k'), ('loaded_100k', '100k')]:
        elements = ['V1 in 0 12', 'R1 in out 10k', 'R2 out 0 10k']
        if load:
            elements.append(f'RL out 0 {load}')
        vectors = ['v(out)', 'i(v1)', '@r1[i]', '@r2[i]']
        if load:
            vectors.append('@rl[i]')
        netlist = f'divider-{key}.cir'
        deck = ['* Chapter 0, example 0-1', *elements, '.control', 'set numdgt=12',
                'op', 'print ' + ' '.join(vectors), 'quit', '.endc', '.end']
        (folder / netlist).write_text('\n'.join(deck) + '\n', encoding='ascii')
        completed = subprocess.run([exe, '-b', netlist], cwd=folder, capture_output=True,
                                   encoding='utf-8', errors='replace', check=True)
        output = completed.stdout
        (folder / (key + '.log')).write_text(output, encoding='utf-8')

        def read(vector, output=output, key=key):
            line = re.search(r'^\s*' + re.escape(vector) + r'\s*=\s*([-+\d.eE]+)\s*$', output, re.M | re.I)
            if not line:
                raise ValueError(f'{key}: missing ngspice vector {vector}')
            return float(line.group(1))

        # ngspice counts source current into V1's positive terminal; the lesson arrow points out.
        measured = {'vout_v': read('v(out)'), 'source_ma': -1000 * read('i(v1)'),
                    'lower_ma': 1000 * read('@r2[i]'), 'load_ma': 1000 * read('@rl[i]') if load else 0.}
        if not math.isclose(measured['source_ma'], 1000 * read('@r1[i]'), abs_tol=1e-8):
            raise ValueError(f'{key}: source and R1 currents differ')
        for field, value in measured.items():
            if not math.isclose(value, evidence[key][field], rel_tol=1e-7, abs_tol=1e-8):
                raise ValueError(f'{key}: {field} disagrees with the operating point')
        cases[key] = {'netlist': netlist, 'log': key+'.log', 'source_current_into_positive_terminal_a': read('i(v1)'),
                      **measured}
    result = {'engine': version.group() if version else 'ngspice', 'analysis': 'DC operating point',
              'reference': 'analog/docs/p1-01-ch0.md · 例 0-1、跟做实验', 'cases': cases, 'passed': True}
    common.save_json(folder / 'spice-checks.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    print(run(parser.parse_args().out))
