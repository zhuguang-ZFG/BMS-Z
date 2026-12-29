#!/usr/bin/env python3
"""两卷装配层：manifest 驱动的站点、单文件 HTML 与公共构建助手。

渲染仍由两卷既有构建器承担；本模块只负责页序/介质调度与产物归位。
PDF 与 EPUB 分别见 book/pdf.py、book/epub.py。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "book"
DIST = BOOK / "dist"
PY = sys.executable

HTML_LIMITS_BYTES = {"I": 24 * 1024 * 1024, "II": 32 * 1024 * 1024}
MAX_PRINT_PAGES = 700

EXPECTED = {
    "I": ["book.html", "book-a4.pdf", "book-16k-1.pdf", "book-16k-2.pdf", "book.epub"],
    "II": ["book.html", "book-a4.pdf", "book-16k-1.pdf", "book.epub"],
}
VOLUME_DIR = {"I": DIST / "volume-1", "II": DIST / "volume-2"}


class BuildError(RuntimeError):
    """构建或审计失败。"""


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd), f"(cwd={cwd.relative_to(ROOT)})")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        raise BuildError(f"命令失败（exit {result.returncode}）：{' '.join(cmd)}")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def is_link(path: Path) -> bool:
    """路径本身是否为符号链接或 Windows junction（重解析点）。"""
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def _make_sibling_dir(parent: Path, prefix: str) -> Path:
    """在同级分配一个继承父目录 Windows ACL 的临时目录。"""
    for _ in range(8):
        candidate = parent / f"{prefix}{uuid4().hex}"
        try:
            candidate.mkdir()
            return candidate
        except FileExistsError:
            continue
    raise BuildError(f"无法在 {parent} 下分配临时目录")


@contextmanager
def report_workspace(report: Path) -> Iterator[Path]:
    """总审计和合集构建互斥写入顶层报告，避免一方覆盖另一方的记录。"""
    parent = report.parent
    if is_link(parent) or (parent.exists() and not parent.is_dir()):
        raise BuildError(f"构建报告目录不能是链接或非目录：{parent}")
    ensure_dir(parent)
    workspace = report.with_name(f".{report.name}.lock")
    try:
        workspace.mkdir()
    except FileExistsError as exc:
        raise BuildError(f"构建报告正在更新：{workspace}") from exc
    try:
        yield workspace / report.name
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


@contextmanager
def staged_directory(destination: Path, *,
                     companion: tuple[Path, Path] | None = None) -> Iterator[Path]:
    """整体替换目录；若另有配套文件，待它也替换成功后才丢弃旧目录。"""
    if is_link(destination) or (destination.exists() and not destination.is_dir()):
        raise BuildError(f"输出路径不是受控目录：{destination}")
    ensure_dir(destination.parent)
    staging = _make_sibling_dir(destination.parent, f".{destination.name}-staging-")
    try:
        yield staging
        backup = None
        with ExitStack() as rollback:
            if destination.exists():
                backup = _make_sibling_dir(destination.parent, f".{destination.name}-backup-")
                backup.rmdir()
                destination.replace(backup)
                rollback.callback(backup.replace, destination)
            staging.replace(destination)
            if companion is not None:
                rollback.callback(destination.replace, staging)
                pending, target = companion
                pending.replace(target)
            rollback.pop_all()
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def copy_artifact(src: Path, dst: Path) -> Path:
    if not src.is_file():
        raise BuildError(f"构建器没有产出预期文件：{src}")
    ensure_dir(dst.parent)
    shutil.copy2(src, dst)
    return dst


def volumes(choice: str) -> list[str]:
    return ["I", "II"] if choice == "all" else [choice]


def copy_site_tree(src: Path, dst: Path) -> list[str]:
    skipped: list[str] = []

    def visit(source: Path, target: Path) -> None:
        target.mkdir(parents=True, exist_ok=True)
        try:
            entries = list(source.iterdir())
        except PermissionError:
            skipped.append(str(source.relative_to(src)))
            return
        for entry in entries:
            try:
                if entry.is_dir():
                    visit(entry, target / entry.name)
                elif entry.is_file():
                    shutil.copy2(entry, target / entry.name)
            except PermissionError:
                skipped.append(str(entry.relative_to(src)))

    visit(src, dst)
    return skipped


def build_site(no_build: bool, *, before_publish: Callable[[Path], None] | None = None) -> None:
    if not no_build:
        npm = shutil.which("npm") or "npm"
        run([npm, "run", "docs:build"], cwd=ROOT)
    src = ROOT / "docs/.vitepress/site-dist"
    if not src.is_dir():
        raise BuildError(f"站点产物不存在：{src}（先跑 python book/build.py site）")
    dst = DIST / "site"
    try:
        with staged_directory(dst) as staging:
            skipped = copy_site_tree(src, staging)
            if skipped:
                raise BuildError(f"站点未替换，以下条目不可读：{', '.join(skipped)}")
            if before_publish is not None:
                before_publish(staging)
            size = sum(path.stat().st_size for path in staging.rglob("*") if path.is_file())
    except OSError as exc:
        raise BuildError(f"站点刷新失败：{exc}") from exc
    print(f"site -> {dst} ({size} bytes)")


def build_html(volume: str, no_build: bool) -> None:
    out = VOLUME_DIR[volume]
    if volume == "I":
        cmd = [PY, "analog-book/build_book.py"]
        if no_build:
            cmd.append("--no-build")
        run(cmd, cwd=ROOT / "analog")
        copy_artifact(ROOT / "analog/analog-book/dist/analog-circuit-book.html",
                      out / "book.html")
        return
    ensure_dir(out)
    run([PY, "bms-book/build_html.py", "--out-dir", str(out)])
    produced = out / "bms-book.html"
    if not produced.is_file():
        raise BuildError(f"构建器没有产出预期文件：{produced}")
    produced.replace(out / "book.html")
