"""Independent circuit identities, numerical convergence and runnable ZIP checks."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from build_nonideal_labs import IDS, ROOT, expected_artifacts
from nonideal_lab_model import build_report, opamp_trace, probe_transfer


class NonidealLabTests(unittest.TestCase):
    def test_dc_loading_is_resistor_divider(self):
        node, indicated = probe_transfer(1e-8, 1e5, 1e6, 20e-12)
        self.assertAlmostEqual(abs(node), 10 / 11, places=12)
        self.assertEqual(node, indicated)

    def test_compensation_identity_and_remaining_loading(self):
        for f in (10, 1000, 1e5, 1e6):
            node, scope = probe_transfer(f, 1e5, 1e6, 20e-12, 9e6, 20e-12 / 9)
            self.assertAlmostEqual(abs(scope / node), .1, places=12)
            self.assertAlmostEqual((scope / node).imag, 0, places=12)
            self.assertLess(abs(node), 1)
        under, scope = probe_transfer(1e5, 1e5, 1e6, 20e-12, 9e6, 1e-12)
        self.assertLess(abs(scope) * 10, abs(under))
        over, scope = probe_transfer(1e5, 1e5, 1e6, 20e-12, 9e6, 4e-12)
        self.assertGreater(abs(scope) * 10, abs(over))

    def test_unlimited_waveform_matches_independent_complex_pole_solution(self):
        f, fc, amplitude = 10000, 20000, .05
        result = opamp_trace(f, amplitude, fc, 50000)
        gain = 1 / math.hypot(1, f / fc)
        phase = -math.atan(f / fc)
        for t, _, output in result['waveform']:
            expected = amplitude * gain * math.sin(2 * math.pi * f * t + phase)
            self.assertAlmostEqual(expected, output, delta=2e-9)
        self.assertAlmostEqual(result['gain'], gain, delta=5e-6)

    def test_slew_limited_waveform_has_bounded_secants_and_converges(self):
        baseline = opamp_trace(10000, 2, 20000, 50000)
        refined = opamp_trace(10000, 2, 20000, 50000, resolution=2000)
        self.assertLess(baseline['gain'], baseline['linear_gain'] * .8)
        self.assertAlmostEqual(baseline['gain'], refined['gain'], delta=2e-5)
        self.assertEqual(baseline['max_slope_v_s'], 50000)
        for first, second in zip(baseline['waveform'], baseline['waveform'][1:]):
            self.assertLessEqual(abs((second[2] - first[2]) / (second[0] - first[0])), 50000.0001)

    def test_high_frequency_warmup_reaches_analytic_steady_state(self):
        frequency, amplitude, pole = 1e6, .05, 20000
        result = opamp_trace(frequency, amplitude, pole, 50000)
        gain = 1 / math.hypot(1, frequency / pole)
        phase = -math.atan(frequency / pole)
        self.assertGreater(result['simulated_cycles'], 8)
        self.assertAlmostEqual(result['gain'], gain, delta=2e-7)
        for t, _, output in result['waveform']:
            expected = amplitude * gain * math.sin(2 * math.pi * frequency * t + phase)
            self.assertAlmostEqual(output, expected, delta=1e-10)

    def test_impractical_simulation_and_invalid_display_factors_fail(self):
        with self.assertRaises(ValueError):
            opamp_trace(1e-6, .1, 20000, 50000)
        for factor in (0, -1, float('nan'), float('inf')):
            config = dict(kind='probe-loading', source_ohm=1e5, scope_ohm=1e6,
                          scope_farad=20e-12, frequencies_hz=[100],
                          cases=[dict(name='direct', tip_ohm=0, tip_farad=0, display_factor=factor)])
            with self.assertRaises(ValueError):
                build_report(config)

    def test_invalid_physical_inputs_are_rejected(self):
        for value in (0, -1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                opamp_trace(value, .1, 20000, 50000)
            with self.assertRaises(ValueError):
                probe_transfer(100, value, 1e6, 20e-12)
        with self.assertRaises(ValueError):
            opamp_trace(100, .1, 20000, 50000, resolution=True)
        with self.assertRaises(ValueError):
            probe_transfer(100, 1e5, 1e6, 20e-12, 0, 1e-12)

    def test_reports_answers_and_references_are_current(self):
        for path, content in expected_artifacts():
            self.assertEqual(path.read_text(encoding='utf-8'), content, str(path))

    def test_downloads_run_without_repository_or_third_party_packages(self):
        for lab in IDS:
            with self.subTest(lab=lab), tempfile.TemporaryDirectory() as folder:
                work = Path(folder)
                with zipfile.ZipFile(ROOT / 'assets/labs' / f'{lab}-lab.zip') as archive:
                    archive.extractall(work)
                result = subprocess.run([sys.executable, '-I', 'simulate.py'], cwd=work,
                                        capture_output=True, text=True, encoding='utf-8', timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((work / 'reference.csv').read_text(encoding='utf-8'),
                                 (work / 'results/reference.csv').read_text(encoding='utf-8'))
                self.assertEqual(json.loads((work / 'report.json').read_text(encoding='utf-8')),
                                 json.loads((work / 'results/report.json').read_text(encoding='utf-8')))


if __name__ == '__main__':
    unittest.main()
