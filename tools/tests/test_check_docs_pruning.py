"""仓根 tmp/ 是本机 pytest basetemp；文档门必须跳过它。

tmp/ 里的整书 HTML 副本带着指向仓库的 blob 自链。扫进 check_docs 后，
这些链接会被拿到仓库树里逐条验存在，于是本地门报几十条假死链；
CI 的 checkout 没有这个目录，表现为「本地红、CI 绿」。
"""

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CHECK_DOCS_PATH = ROOT / ".github" / "scripts" / "check_docs.py"
SPEC = importlib.util.spec_from_file_location("pruning_check_docs", CHECK_DOCS_PATH)
assert SPEC is not None and SPEC.loader is not None
check_docs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = check_docs
SPEC.loader.exec_module(check_docs)


def test_root_tmp_tree_is_pruned():
    assert check_docs.is_pruned(
        ROOT / "tmp" / "pytest-basetemp" / "book-artifact0" / "bms-book.html"
    )


def test_regular_docs_are_not_pruned():
    assert not check_docs.is_pruned(ROOT / "docs" / "README.md")


def test_markdown_walk_prunes_codex_and_tmp_but_keeps_agent_docs(tmp_path, monkeypatch):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "TMP_ROOT", tmp_path / "tmp")
    monkeypatch.setattr(check_docs, "CODEX_ROOT", tmp_path / ".codex")

    markdown = {
        ".codex/README.md",
        ".codex/skills/example/SKILL.md",
        ".agents/skills/example/SKILL.md",
        ".trellis/spec/frontend/evidence.md",
        ".codex-export/README.md",
        "tmp/pytest-basetemp/book-artifact.md",
        "docs/README.md",
    }
    for relative in markdown:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# fixture\n", encoding="utf-8")

    included = {
        path.relative_to(tmp_path).as_posix()
        for path in check_docs.iter_md(tmp_path)
    }

    assert included == {
        ".agents/skills/example/SKILL.md",
        ".trellis/spec/frontend/evidence.md",
        ".codex-export/README.md",
        "docs/README.md",
    }
