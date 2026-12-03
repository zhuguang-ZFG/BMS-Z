"""Freshness gates must reject stale answers and never repair in check mode."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('sync_reference_evidence', Path(__file__).parents[1] / 'sync_reference_evidence.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_block_replaces_only_owned_content_and_preserves_literal_text():
    source = 'before\n<!-- evidence:x:start -->\nold answer\n<!-- evidence:x:end -->\nafter\n'
    result = m.replace_block(source, 'x', r'answer = \1 and $5')
    assert result == 'before\n<!-- evidence:x:start -->\nanswer = \\1 and $5\n<!-- evidence:x:end -->\nafter\n'


@pytest.mark.parametrize('source', ['', '<!-- evidence:x:end --><!-- evidence:x:start -->',
    '<!-- evidence:x:start --><!-- evidence:x:start --><!-- evidence:x:end -->'])
def test_ambiguous_markers_fail_before_writing(source):
    with pytest.raises(ValueError):
        m.replace_block(source, 'x', 'answer')


def test_stale_check_fails_without_mutation_then_write_repairs(monkeypatch, tmp_path):
    path = tmp_path / 'answer.md'
    path.write_text('stale 12', encoding='utf-8')
    monkeypatch.setattr(m, 'ROOT', tmp_path)
    monkeypatch.setattr(m, 'generated_files', lambda: iter([(path, 'correct 11')]))
    assert m.synchronize() == ['answer.md']
    assert path.read_text() == 'stale 12'
    assert m.synchronize(write=True) == ['answer.md']
    assert m.synchronize() == []


def test_late_generation_failure_does_not_partially_overwrite(monkeypatch, tmp_path):
    path = tmp_path / 'answer.md'
    path.write_text('original', encoding='utf-8')
    def broken():
        yield path, 'changed'
        raise ValueError('missing second chapter marker')
    monkeypatch.setattr(m, 'generated_files', broken)
    with pytest.raises(ValueError):
        m.synchronize(write=True)
    assert path.read_text() == 'original'


def test_check_cli_returns_failure_on_stale_output(monkeypatch):
    monkeypatch.setattr(m.sys, 'argv', ['sync_reference_evidence.py', '--check'])
    monkeypatch.setattr(m, 'synchronize', lambda **kwargs: ['chapter.md'])
    assert m.main() == 1


def test_canonical_rounding_keeps_displayed_precision_and_rejects_nonfinite():
    import json
    assert m.canonical_report({'value': 3.141592653589793, 'rows': [1e-16, True]}) == {
        'value': 3.14159265359, 'rows': [0.0, True]}
    with pytest.raises(ValueError):
        json.dumps(m.canonical_report({'bad': float('nan')}), allow_nan=False)
