"""Editorial signals report reading problems without claiming to detect authorship."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import learning_audit as audit  # noqa: E402


def test_glossary_before_problem_is_reported_but_end_reference_is_not():
    definitions = '<!-- newcomer-defs -->\n**SOC** 剩余电量占当前容量的比例。\n<!-- /newcomer-defs -->'
    scene = '负载接通后，电压读数下降。'
    assert audit.structural_flags(f'# 电池\n\n{definitions}\n\n{scene}')
    assert not audit.structural_flags(f'# 电池\n\n{scene}\n\n<details class="term-reference">\n<summary>术语速查</summary>\n\n{definitions}\n\n</details>')


def test_empty_template_ending_is_reported_without_banning_real_exercises():
    assert audit.structural_flags('你能用上面那句口诀，把这张图讲给别人听。')
    assert not audit.structural_flags('先自己判断：20 A 经过 20 mΩ，压降是多少？')


def test_prose_scope_uses_canonical_manuscripts_not_archives_or_prompts(tmp_path, monkeypatch):
    included = ['README.md', 'docs/course/01.md', 'bms-book/book/01.md',
                'bms-book/engineering/D01.md', 'analog/docs/ch01.md']
    excluded = ['docs/book/01.md', 'docs/volume-1/ch01.md', 'docs/archive/old.md',
                'docs/superpowers/templates/style.md', 'docs/circuits/handraw/prompts/figure.md',
                'docs/核心问题地图.md']
    for name in included + excluded:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('# 示例\n', encoding='utf-8')
    monkeypatch.setattr(audit, 'ROOT', tmp_path)
    monkeypatch.setattr(audit, 'BOOK_DIR', tmp_path / 'bms-book/book')
    paths = {p.relative_to(tmp_path).as_posix() for p in audit.prose_paths()}
    assert paths == set(included)


def test_repeated_prose_is_reported_but_reference_definitions_are_not(tmp_path, monkeypatch):
    paragraph = '验证时须先记录输入条件、设备版本与判断依据，再保存对应输出；没有这些信息，其他人无法复核本次结果，也不能判断同一结论是否适用于另一组条件。'
    definition = '**参考定义** ' + paragraph
    paths = [tmp_path / 'a.md', tmp_path / 'b.md']
    for path in paths:
        path.write_text('# 案例\n\n' + paragraph + '\n\n<!-- newcomer-defs -->\n' + definition + '\n<!-- /newcomer-defs -->\n', encoding='utf-8')
    monkeypatch.setattr(audit, 'ROOT', tmp_path)
    monkeypatch.setattr(audit, 'prose_paths', lambda: paths)
    repeated = audit.audit_prose()['repeated_paragraphs']
    assert [row['text'] for row in repeated] == [paragraph]
