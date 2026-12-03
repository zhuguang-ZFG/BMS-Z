"""Original, standard-library teaching models; no vendor model or measured data.

Copied unchanged into both downloadable labs as simulate.py. The local
config.json selects an experiment. Python 3.10+; no extra packages needed.
"""
from __future__ import annotations

import argparse
import cmath
import csv
import io
import json
import math
from pathlib import Path


def positive(value: float, name: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be finite and positive')
    return value


def probe_transfer(frequency_hz, source_ohm, scope_ohm, scope_farad,
                   tip_ohm=0.0, tip_farad=0.0):
    """Return actual node/source and scope/source complex voltage ratios.

    Source -- Rs -- node -- (Rtip || Ctip) -- scope (Rin || Cin) -- ground.
    Rtip=0 means a direct connection, not an open circuit.
    """
    for name, value in [('frequency', frequency_hz), ('source', source_ohm),
                        ('scope resistance', scope_ohm), ('scope capacitance', scope_farad)]:
        positive(value, name)
    if not all(math.isfinite(x) and x >= 0 for x in (tip_ohm, tip_farad)):
        raise ValueError('tip R and C must be finite and nonnegative')
    if tip_ohm == 0 and tip_farad != 0:
        raise ValueError('direct connection must use zero tip capacitance')
    omega = 2 * math.pi * frequency_hz
    zscope = 1 / (1 / scope_ohm + 1j * omega * scope_farad)
    ztip = 0 if tip_ohm == 0 else 1 / (1 / tip_ohm + 1j * omega * tip_farad)
    total = source_ohm + ztip + zscope
    return (ztip + zscope) / total, zscope / total


def opamp_trace(frequency_hz, amplitude_v, pole_hz, slew_v_s, *, resolution=1000):
    """RK4 solution of dy/dt=clip(2*pi*fc*(x-y), -SR, SR).

    Signals are deviations around a separately stated bias. No rail clipping,
    offset, noise, input common-mode limits or output load dependence is modeled.
    Integrate at least 32 cycles and 24 pole time constants of warmup;
    only the last two cycles are evaluated and exported. Reject unclosed final
    cycles rather than interpreting startup transients as steady-state gain.
    """
    for name, value in [('frequency', frequency_hz), ('amplitude', amplitude_v),
                        ('pole', pole_hz), ('slew', slew_v_s)]:
        positive(value, name)
    if not isinstance(resolution, int) or isinstance(resolution, bool) or resolution < 100:
        raise ValueError('resolution must be an integer >= 100')
    per_cycle = max(resolution, math.ceil(2 * math.pi * pole_hz * 50 / frequency_hz))
    cycles = max(32, math.ceil(24 * frequency_hz / (2 * math.pi * pole_hz)) + 2)
    if per_cycle * cycles > 2_000_000:
        raise ValueError('frequency/pole ratio or resolution exceeds the teaching integration budget')
    dt = 1 / (frequency_hz * per_cycle)
    omega = 2 * math.pi * frequency_hz

    def derivative(t, y):
        requested = 2 * math.pi * pole_hz * (amplitude_v * math.sin(omega * t) - y)
        return max(-slew_v_s, min(slew_v_s, requested))

    y = 0.0
    peak, trough, max_slope = -math.inf, math.inf, 0.0
    waveform = []
    boundary_values = []
    stride = max(1, per_cycle // 200)
    for i in range(cycles * per_cycle + 1):
        t = i * dt
        if i >= (cycles - 2) * per_cycle:
            if i % per_cycle == 0:
                boundary_values.append(y)
            peak, trough = max(peak, y), min(trough, y)
            max_slope = max(max_slope, abs(derivative(t, y)))
            if i % stride == 0:
                waveform.append([t, amplitude_v * math.sin(omega * t), y])
        k1 = derivative(t, y)
        k2 = derivative(t + dt / 2, y + dt * k1 / 2)
        k3 = derivative(t + dt / 2, y + dt * k2 / 2)
        k4 = derivative(t + dt, y + dt * k3)
        y += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    cycle_mismatch = max(abs(boundary_values[i+1] - boundary_values[i]) for i in range(2))
    if cycle_mismatch > max(1e-12, amplitude_v * 1e-7):
        raise ValueError('final cycles have not settled; this configuration needs a longer simulation')
    linear_gain = 1 / math.sqrt(1 + (frequency_hz / pole_hz) ** 2)
    return dict(frequency_hz=frequency_hz, amplitude_v=amplitude_v,
                linear_gain=linear_gain, output_peak_v=(peak - trough) / 2,
                gain=(peak - trough) / (2 * amplitude_v),
                linear_output_slope_v_s=omega * amplitude_v * linear_gain,
                max_slope_v_s=max_slope, dt_s=dt, simulated_cycles=cycles,
                final_cycle_boundary_mismatch_v=cycle_mismatch, waveform=waveform)


def canonical_numbers(value, *, source_config=False):
    """Round outputs, preserving tiny physical capacitances in source configs."""
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError('report values must be finite')
        if source_config:
            return value
        rounded = round(value, 12)
        return 0.0 if rounded == 0 else float(f'{rounded:.12g}')
    if isinstance(value, dict):
        return {key: canonical_numbers(item, source_config=source_config or key == 'config')
                for key, item in value.items()}
    if isinstance(value, list):
        return [canonical_numbers(item, source_config=source_config) for item in value]
    return value


def build_report(config):
    if config['kind'] == 'probe-loading':
        rows = []
        for case in config['cases']:
            positive(case['display_factor'], 'display factor')
            for frequency in config['frequencies_hz']:
                node, scope = probe_transfer(frequency, config['source_ohm'], config['scope_ohm'],
                    config['scope_farad'], case['tip_ohm'], case['tip_farad'])
                rows.append(dict(case=case['name'], frequency_hz=frequency,
                    node_gain=abs(node), indicated_gain=abs(scope) * case['display_factor'],
                    indication_error_percent=100 * (abs(scope) * case['display_factor'] / abs(node) - 1),
                    phase_deg=math.degrees(cmath.phase(scope))))
        return canonical_numbers(dict(kind=config['kind'], evidence='synthetic linear RC model',
                                      numeric_precision='outputs: 12 decimal places then 12 significant digits; source config preserved', config=config, rows=rows))
    if config['kind'] == 'opamp-limits':
        if not math.isfinite(config['bias_v']):
            raise ValueError('bias must be finite')
        rows = []
        for case in config['cases']:
            rows.append(opamp_trace(case['frequency_hz'], case['amplitude_v'],
                                    config['pole_hz'], config['slew_v_s']))
        return canonical_numbers(dict(kind=config['kind'], evidence='synthetic limited-slope single-pole model',
                    numeric_precision='outputs: 12 decimal places then 12 significant digits; source config preserved', config=config, rows=rows))
    raise ValueError('unknown experiment kind')


def reference_csv(report):
    fields = (["case", "frequency_hz", "node_gain", "indicated_gain", "indication_error_percent", "phase_deg"]
              if report['kind'] == 'probe-loading' else
              ["frequency_hz", "amplitude_v", "linear_gain", "output_peak_v", "gain", "linear_output_slope_v_s", "max_slope_v_s", "dt_s"])
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    writer.writerows(report['rows'])
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path('config.json'))
    parser.add_argument('--out', type=Path, default=Path('results'))
    args = parser.parse_args()
    report = build_report(json.loads(args.config.read_text(encoding='utf-8')))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (args.out / 'reference.csv').write_text(reference_csv(report), encoding='utf-8')
    if report['kind'] == 'opamp-limits':
        with (args.out / 'waveform.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(['case_index', 'time_s', 'input_deviation_V', 'output_deviation_V'])
            for i, row in enumerate(report['rows']):
                writer.writerows([i, *point] for point in row['waveform'])
    print(f"{report['kind']}: {len(report['rows'])} synthetic cases -> {args.out}")


if __name__ == '__main__':
    main()
