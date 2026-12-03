"""Generate/check shared numeric evidence, chapter tables and exercise answers.

Usage: python tools/sync_reference_evidence.py --write (after reviewed changes)
       python tools/sync_reference_evidence.py --check (CI; never overwrites)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ('sop', 'sop_uncertainty', '14-SOP与热.md'),
    ('identifiability', 'identifiability_evidence', '13-HPPC参数辨识.md'),
    ('precharge', 'precharge_replay', '22-开源架构.md'),
)


def load_case(name):
    source = ROOT / 'bms-book/code' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def replace_block(text, case, body):
    start, end = f'<!-- evidence:{case}:start -->', f'<!-- evidence:{case}:end -->'
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f'{case}: expected exactly one pair of evidence markers')
    pattern = re.compile(re.escape(start) + r'.*?' + re.escape(end), re.S)
    if not pattern.search(text):
        raise ValueError(f'{case}: reversed evidence markers')
    return pattern.sub(lambda _: start + '\n' + body.strip() + '\n' + end, text)


def canonical_report(value):
    """Ignore sub-picounit libm noise, not displayed precision or model changes.

    Model calculations retain full precision. JSON/figures/tables use the same
    canonical report so a different OS math library does not stale all assets.
    """
    if isinstance(value, float):
        return round(value, 12)
    if isinstance(value, dict):
        return {key: canonical_report(item) for key, item in value.items()}
    if isinstance(value, list):
        return [canonical_report(item) for item in value]
    return value


def generated_files():
    for case, name, chapter in CASES:
        module = load_case(name)
        report = canonical_report(module.build_report())
        report_text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        yield ROOT / f'bms-book/assets/evidence/{case}-report.json', report_text
        path = ROOT / 'bms-book/book' / chapter
        current = path.read_text(encoding='utf-8')
        yield path, replace_block(current, case, module.render_markdown(report))
        if hasattr(module, 'render_svg'):
            # Each module declares its own asset path; no guessing filename.
            yield ROOT / 'bms-book/assets' / module.FIGURE_NAME, module.render_svg(report)


def same_numeric_report(current, expected):
    """Allow libm/LAPACK roundoff while retaining exact schema and metadata.

    Windows and Linux differ by 3.7e-9 in the finite-difference condition ratio
    (about 87), even after canonical rounding. The relative tolerance is below
    the precision displayed by every generated table/figure; those artifacts
    still require exact text equality. Integers, strings and booleans stay exact.
    """
    if type(current) is not type(expected):
        return False
    if isinstance(current, float):
        return (math.isfinite(current) and math.isfinite(expected)
                and math.isclose(current, expected, rel_tol=1e-10, abs_tol=1e-12))
    if isinstance(current, dict):
        return current.keys() == expected.keys() and all(
            same_numeric_report(current[key], expected[key]) for key in current)
    if isinstance(current, list):
        return len(current) == len(expected) and all(
            same_numeric_report(a, b) for a, b in zip(current, expected, strict=True))
    return current == expected


def synchronize(*, write=False):
    mismatches = []
    # Compute all outputs before mutation, so missing markers cannot half-write.
    outputs = list(generated_files())
    for path, expected in outputs:
        current = path.read_text(encoding='utf-8') if path.exists() else None
        if current != expected and current is not None and path.suffix == '.json':
            try:
                if same_numeric_report(json.loads(current), json.loads(expected)):
                    continue
            except json.JSONDecodeError:
                pass
        if current != expected:
            mismatches.append(str(path.relative_to(ROOT)))
            if write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(expected, encoding='utf-8', newline='\n')
    return mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    mismatches = synchronize(write=args.write)
    if mismatches:
        print(('Updated: ' if args.write else 'STALE: ') + ', '.join(mismatches))
    else:
        print('Reference evidence: reports, chapter tables, answers and figures are synchronized.')
    return int(bool(mismatches) and not args.write)


if __name__ == '__main__':
    raise SystemExit(main())
