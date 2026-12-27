#!/usr/bin/env python3
"""统一成书入口（设计 §7）。装配调度在 assemble/pdf/epub，本文件只留 CLI 与审计。

子命令：
  site                          VitePress 站点（P3 前只承载卷二现有站点）
  html   --volume I|II|all      单文件 HTML
  pdf    --format a4|16k --volume I|II|all
  epub   --volume I|II|all
  combined                     两卷合集 EPUB + A4 PDF（book/build_combined.py）
  check                         只审计已有产物并写构建报告
  all                           全链路 + 全审计
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, UTC
from pathlib import Path

from assemble import (BOOK, DIST, EXPECTED, HTML_LIMITS_BYTES, MAX_PRINT_PAGES, PY,
                      ROOT, VOLUME_DIR, BuildError, build_html, build_site,
                      ensure_dir, report_workspace, volumes)
from downloads import build_downloads, load_release
from epub import build_epub
from pdf import build_pdf


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def pdf_pages(path: Path) -> int | None:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return None
    with fitz.open(path) as doc:
        return doc.page_count


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def capture_check(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    """Use one encoding for Python audits and their nested Python processes."""
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=env,
    )


def check_manifest() -> list[dict]:
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "status": "ok" if ok else "fail", "detail": detail})

    try:
        root = load_release(BOOK / "manifest.json")
    except BuildError as exc:
        record("总 manifest", False, str(exc))
        return checks

    record("总 manifest schema", root.get("schema") == 3, f"schema={root.get('schema')}")
    ids = [volume["id"] for volume in root["volumes"]]
    record("卷清单", True, f"volumes={ids}")
    for volume in root["volumes"]:
        relative = volume.get("manifest")
        valid = (isinstance(relative, str) and bool(relative.strip()) and "\x00" not in relative
                 and not Path(relative).anchor and ".." not in Path(relative).parts
                 and (ROOT / relative).is_file())
        record(f"卷 {volume['id']} manifest 存在", valid, str(relative))
        spec = volume.get("print")
        if not isinstance(spec, dict):
            record(f"卷 {volume['id']} print", False, "印刷规格必须是对象")
    front = root.get("shared_front_matter")
    if not isinstance(front, list) or not all(
        isinstance(entry, dict) and all(
            isinstance(entry.get(key), str) and entry[key].strip() and "\x00" not in entry[key]
            for key in ("file", "title")
        ) for entry in front
    ):
        record("共享卷首", False, "shared_front_matter 必须是含 file 和 title 的对象数组")
    if any(item["status"] == "fail" for item in checks):
        return checks

    sys.path.insert(0, str(BOOK))
    from manifests.convert_bms import convert, ManifestError

    try:
        converted = convert(print_spec=root["volumes"][1]["print"])
        record("BMS manifest 转换与契约校验", True,
               f"{len(converted['parts'])} parts, {len(converted['index_terms'])} terms")
        out = ensure_dir(DIST / "manifests") / "volume-2.json"
        out.write_text(json.dumps(converted, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    except ManifestError as exc:
        record("BMS manifest 转换与契约校验", False, str(exc))

    from references import ReferenceIndex

    problems = ReferenceIndex().audit()
    record("跨卷引用审计", not problems,
           f"{len(problems)} 个问题" + (f"；首个：{problems[0]}" if problems else ""))

    from build_glossary import OUTPUT as GLOSSARY_OUTPUT, build as build_glossary
    from glossary_lint import lint as glossary_lint_issues

    expected = build_glossary()
    current = (GLOSSARY_OUTPUT.read_text(encoding="utf-8")
               if GLOSSARY_OUTPUT.is_file() else "")
    record("共享术语表同步", current == expected,
           "与源术语表一致" if current == expected else "请运行 python book/build_glossary.py")
    problems = glossary_lint_issues()
    record("术语 lint", not problems,
           f"{len(problems)} 个问题" + (f"；首个：{problems[0]}" if problems else ""))

    from build_shared import check as shared_front_issues

    problems = shared_front_issues()
    record("共享卷首", not problems,
           f"{len(problems)} 个问题" + (f"；首个：{problems[0]}" if problems else ""))
    for name, script in [
        ("参考深化数值证据同步", "tools/sync_reference_evidence.py"),
        ("卷 I 非理想实验数值同步", "analog/scripts/build_nonideal_labs.py"),
    ]:
        result = capture_check([PY, "-X", "utf8", script, "--check"], cwd=ROOT)
        record(name, result.returncode == 0,
               (result.stdout + result.stderr).strip() or f"exit {result.returncode}")
    result = capture_check(
        ["node", "docs/.vitepress/whiteboard-media.mjs", "--check"], cwd=ROOT)
    record("白板视频与静态出版副本同步", result.returncode == 0,
           (result.stdout + result.stderr).strip() or f"exit {result.returncode}")
    # Source edits also change the generated reading copy and required font
    # glyphs. Check these before a full render as well as in the final audit.
    for name, script in [
        ("卷 I 合并书稿同步", "build_readme.py"),
        ("卷 I 图表清单同步", "build_book_data.py"),
        ("卷 I 实验包同步", "build_lab_packages.py"),
        ("卷 I 字体字形覆盖", "subset_fonts.py"),
    ]:
        result = capture_check(
            [PY, "-X", "utf8", f"scripts/{script}", "--check"],
            cwd=ROOT / "analog",
        )
        details = (result.stdout + result.stderr).strip()
        record(name, result.returncode == 0, details or f"exit {result.returncode}")
    return checks


_VOLUME_SOURCE_DIRS = {
    "I": (
        "analog/docs",
        "analog/assets",
        "analog/analog-book/book",
        "analog/analog-book/data",
        "analog/analog-book/styles",
        "analog/analog-book/static",
        "analog/analog-book/cover",
        "analog/analog-book/fonts",
        "analog/build/fonts-src",
        "analog/scripts/site_media",
        "book/shared",
        "bms-book/book",
    ),
    "II": (
        "bms-book/book",
        "bms-book/assets",
        "bms-book/illustrations",
        "bms-book/bridges",
        "bms-book/code",
        "bms-book/diagrams",
        "bms-book/engineering",
        "docs/circuits",
        "book/shared",
        # Cross-volume link labels embed volume I chapter titles.
        "analog/docs",
    ),
}
_VOLUME_SOURCE_FILES = {
    "I": (
        "analog/analog-book/manifest.json",
        "analog/analog-book/manifest-a4.json",
        "analog/analog-book/build_book.py",
        "analog/analog-book/build_print_book.py",
        "analog/scripts/build_epub.py",
        "analog/scripts/build_site.py",
        "analog/scripts/visual_player.py",
        # Rendered fallbacks and player metadata live beside ignored planning notes.
        "analog/docs/superpowers/visual/visual-manifest.yml",
        "book/manifest.json",
        "book/shared_front.py",
        "book/shared_glossary.py",
        "book/glossary.md",
        "book/references.py",
        "bms-book/manifest.json",
    ),
    "II": (
        "bms-book/manifest.json",
        "bms-book/index_terms.json",
        "bms-book/visuals.json",
        "bms-book/build_html.py",
        "bms-book/build_epub.py",
        "bms-book/build_print_book.py",
        "bms-book/book_art.py",
        "bms-book/index_terms.py",
        "bms-book/reader.js",
        "bms-book/balance-lab.css",
        "bms-book/ocv-lab.css",
        "bms-book/render.mjs",
        "book/manifest.json",
        "book/shared_front.py",
        "book/shared_glossary.py",
        "book/glossary.md",
        "docs/public/illustrations/bms-scrapbook.svg",
        "docs/.vitepress/book-sources.mjs",
        "docs/.vitepress/book-reading-split.mjs",
        "docs/.vitepress/cross-volume.mjs",
        "docs/.vitepress/base.ts",
        "analog/analog-book/manifest.json",
    ),
}
_SHARED_BUILD_FILES = ("book/assemble.py", "book/pdf.py", "book/epub.py",
                       "book/assets/editorial.css", "book/assets/epub-reader.css")
_IGNORED_SOURCE_DIRS = {
    ".git", ".local", ".pytest_cache", ".ruff_cache", ".venv", "__pycache__",
    "build", "dist", "node_modules", "superpowers", "tests", "tmp",
}
_SOURCE_EXTENSIONS = {
    ".css", ".gif", ".jpeg", ".jpg", ".js", ".json", ".md", ".mjs", ".png",
    ".py", ".svg", ".ttf", ".txt", ".webp", ".woff2", ".yaml", ".yml",
}


def _volume_source_files(volume: str):
    for relative in (*_VOLUME_SOURCE_DIRS[volume], *_SHARED_BUILD_FILES):
        root = ROOT / relative
        if root.is_file():
            yield root
            continue
        if not root.is_dir():
            continue
        for current, directories, filenames in os.walk(root):
            directories[:] = [
                name for name in directories
                if name not in _IGNORED_SOURCE_DIRS and not name.startswith(".tmp-")
            ]
            for name in filenames:
                path = Path(current) / name
                if path.suffix.lower() not in _SOURCE_EXTENSIONS:
                    continue
                # Chapter Markdown is read from these directories only. This
                # keeps planning notes and READMEs elsewhere out of freshness
                # checks while still tracking non-Markdown render inputs.
                if path.suffix.lower() == ".md":
                    if volume == "I" and Path(current) != root:
                        continue
                    if volume == "II":
                        if relative not in {
                            "bms-book/book", "book/shared", "analog/docs",
                        }:
                            continue
                        # Keep planning notes under analog/docs/superpowers out.
                        if relative == "analog/docs" and Path(current) != root:
                            continue
                yield path
    for relative in _VOLUME_SOURCE_FILES[volume]:
        path = ROOT / relative
        if path.is_file():
            yield path


def _newest_source_mtime(volume: str) -> float:
    return max(path.stat().st_mtime for path in _volume_source_files(volume))


def check_artifacts() -> tuple[list[dict], list[dict]]:
    checks: list[dict] = []
    artifacts: list[dict] = []
    for volume, names in EXPECTED.items():
        newest_source = _newest_source_mtime(volume)
        for name in names:
            path = VOLUME_DIR[volume] / name
            if not path.is_file():
                checks.append({"name": f"产物 {volume}/{name}", "status": "fail",
                               "detail": "缺失"})
                continue
            entry = {"volume": volume, "name": name, "bytes": path.stat().st_size,
                     "sha256": sha256(path)}
            artifacts.append(entry)
            ok = True
            detail = f"{entry['bytes']} bytes"
            if name == "book.html":
                limit = HTML_LIMITS_BYTES[volume]
                ok = entry["bytes"] <= limit
                detail += f"（上限 {limit}）"
            if "16k" in name and name.endswith(".pdf"):
                pages = pdf_pages(path)
                if pages is not None:
                    entry["pages"] = pages
                    ok = ok and pages <= MAX_PRINT_PAGES
                    detail += f"，{pages} 页（上限 {MAX_PRINT_PAGES}）"
                else:
                    detail += "，未装 PyMuPDF，跳过页数"
            if path.stat().st_mtime + 1 < newest_source:
                ok = False
                detail += "；早于源文，需重建"
            checks.append({"name": f"产物 {volume}/{name}", "status": "ok" if ok else "fail",
                           "detail": detail})
    return checks, artifacts


def check_external() -> list[dict]:
    checks: list[dict] = []

    def run_check(name: str, cmd: list[str], cwd: Path, required: Path) -> None:
        if not required.exists():
            checks.append({"name": name, "status": "skip", "detail": f"缺 {required}"})
            return
        result = capture_check(cmd, cwd=cwd)
        ok = result.returncode == 0
        tail = (result.stdout or result.stderr).strip().splitlines()
        checks.append({"name": name, "status": "ok" if ok else "fail",
                       "detail": tail[-1] if tail else f"exit {result.returncode}"})

    analog = ROOT / "analog"
    run_check("卷 I 单文件 HTML 审计",
              [PY, "analog-book/build_book.py", "--check", "--no-build"], analog,
              analog / "analog-book/dist/analog-circuit-book.html")
    run_check("卷 I 16K 审计",
              [PY, "analog-book/build_print_book.py", "--check", "--no-build"], analog,
              analog / "analog-book/dist/print/analog-circuit-book.html")
    run_check("卷 II PDF 审计",
              [PY, "check_pdf.py", str(VOLUME_DIR["II"] / "book-a4.pdf")],
              ROOT / "bms-book", VOLUME_DIR["II"] / "book-a4.pdf")
    return checks


def build_check() -> int:
    checks = check_manifest()
    artifact_checks, artifacts = check_artifacts()
    checks.extend(artifact_checks)
    checks.extend(check_external())
    report = {
        "schema": 3,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "checks": checks,
        "artifacts": artifacts,
    }
    report_path = DIST / "build-report.json"
    with report_workspace(report_path) as pending:
        combined_report = DIST / "combined" / "combined-build-report.json"
        if combined_report.is_file():
            report["combined"] = json.loads(combined_report.read_text(encoding="utf-8"))
        pending.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(report_path)
    failed = [item for item in checks if item["status"] == "fail"]
    for item in checks:
        print(f"[{item['status']}] {item['name']}: {item['detail']}")
    print(f"报告 -> {DIST / 'build-report.json'}（{len(checks)} 项，{len(failed)} 项失败）")
    return 0 if not failed else 1


def _build_editions(site: Path, selection: str, no_build: bool) -> None:
    for volume in volumes(selection):
        build_html(volume, no_build)
        build_pdf(volume, "a4", True)
        build_pdf(volume, "16k", True)
        build_epub(volume, True)
    if selection == "all":
        import build_combined
        if build_combined.main([]) != 0:
            raise BuildError("合集构建失败，站点未替换")
        build_downloads(site)
    if build_check() != 0:
        raise BuildError("最终审计失败，站点未替换")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="两卷统一成书入口")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--no-build", action="store_true",
                        help="复用已有站点/中间产物")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("site", parents=[common], help="站点构建与汇总")
    html = sub.add_parser("html", parents=[common], help="单文件 HTML")
    html.add_argument("--volume", choices=["I", "II", "all"], default="all")
    pdf = sub.add_parser("pdf", parents=[common], help="PDF")
    pdf.add_argument("--format", choices=["a4", "16k"], default="a4")
    pdf.add_argument("--volume", choices=["I", "II", "all"], default="all")
    epub = sub.add_parser("epub", parents=[common], help="EPUB")
    epub.add_argument("--volume", choices=["I", "II", "all"], default="all")
    sub.add_parser("combined", help="两卷合集 EPUB + A4 PDF")
    sub.add_parser("check", help="只审计已有产物")
    downloads = sub.add_parser("downloads", help="两卷与合集下载目录（HTML/PDF/EPUB + 校验）")
    downloads.add_argument("--site-dir", type=Path, default=DIST / "site")
    all_cmd = sub.add_parser("all", parents=[common], help="全链路 + 全审计")
    all_cmd.add_argument("--volume", choices=["I", "II", "all"], default="all")

    args = parser.parse_args(argv)
    try:
        if args.command == "site":
            build_site(args.no_build)
        elif args.command == "html":
            for volume in volumes(args.volume):
                build_html(volume, args.no_build)
        elif args.command == "pdf":
            for volume in volumes(args.volume):
                build_pdf(volume, args.format, args.no_build)
        elif args.command == "epub":
            for volume in volumes(args.volume):
                build_epub(volume, args.no_build)
        elif args.command == "combined":
            import build_combined
            return build_combined.main([])
        elif args.command == "check":
            return build_check()
        elif args.command == "downloads":
            build_downloads(args.site_dir)
        elif args.command == "all":
            failed_sources = [item for item in check_manifest() if item["status"] == "fail"]
            if failed_sources:
                raise BuildError("源文预检失败：" + "; ".join(
                    f"{item['name']}: {item['detail']}" for item in failed_sources
                ))
            build_site(args.no_build, before_publish=lambda site: _build_editions(
                site, args.volume, args.no_build))
    except BuildError as exc:
        print(f"build error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
