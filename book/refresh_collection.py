"""Reuse verified, unchanged body editions for a collection-only publication."""

from __future__ import annotations

from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory, mkdtemp
from typing import BinaryIO

from assemble import ROOT, is_link, report_workspace
from build_combined import build_collection
from downloads import COMBINED_DIR, FORMATS, VOLUME_SLUG, build_downloads, volume_download_name

DIST_PATH = Path("book/dist")
DOWNLOADS = Path("downloads")
MANIFEST = DOWNLOADS / "downloads.json"
REPORT = DOWNLOADS / "combined-build-report.json"
# All primary navigation destinations plus routes checked directly by Pages.
SITE_ENTRIES = (
    Path("index.html"), Path("reading.html"), Path("course/index.html"),
    Path("volume-1/index.html"), Path("book/00-前言.html"),
    Path("bms-resources.html"), Path("glossary-merged.html"),
    Path("circuits/README.html"), Path("擂台.html"),
    Path("engineering/engineering-book.html"), Path("engineering/engineering.epub"),
    Path("downloads/index.html"),
)
ALLOWED = {
    ".github/scripts/check_search.mjs",
    ".github/workflows/deploy-pages.yml", "book/refresh_collection.py",
    "book/build_combined.py", "book/combined_epub.py", "book/combined_pdf.py",
    "book/combined_front.py", "book/reading_lab.py", "book/download_page.py",
    "book/assets/download.css", "book/assets/download.js",
    "book/downloads.py", "book/epub_standard.py", "book/check_compatibility.py",
    "book/README.md", "book/REFERENCE_REVIEW.md",
}


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True, encoding="utf-8").strip()


def validate_changes(paths):
    invalid = [p for p in paths if p not in ALLOWED and not p.startswith("book/tests/")]
    if invalid:
        raise ValueError("正文或站点输入变化，必须全量构建：" + ", ".join(invalid))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _require_plain_directory(path: Path) -> None:
    """拒绝仓库根到目标之间已存在的链接、junction 与非目录父级。"""
    try:
        relative = path.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"输出目录必须位于仓库根内：{path}") from exc
    current = ROOT
    for part in relative.parts:
        current = current / part
        if is_link(current) or (current.exists() and not current.is_dir()):
            raise ValueError(f"输出目录不能经过链接、junction 或非目录：{current}")


def _archive_path(name: str) -> Path:
    path = Path(name)
    if (path.anchor or ".." in path.parts or "\\" in name or any(ord(c) < 32 for c in name)
            or (os.name == "nt" and (":" in name or any(
                p.endswith((".", " ")) or PureWindowsPath(p).is_reserved() for p in path.parts
            )))):
        raise ValueError(f"基线制品不是规范的站点相对路径：{name}")
    return path


def _required_member(entries: dict[Path, tarfile.TarInfo], path: Path) -> tarfile.TarInfo:
    entry = entries.get(path)
    # Path equality alone would accept case aliases on Windows, unlike Pages.
    if (entry is None or not entry.isfile() or entry.size <= 0
            or entry.name.removeprefix("./") != path.as_posix()):
        raise ValueError(f"基线制品缺少普通文件、文件为空或路径不规范：{path}")
    return entry


def _open_baseline_file(
    archive: tarfile.TarFile, entries: dict[Path, tarfile.TarInfo], path: Path,
) -> BinaryIO:
    stream = archive.extractfile(_required_member(entries, path))
    if stream is None:
        raise ValueError(f"基线制品缺少普通文件 {path}")
    return stream


def _baseline_inputs(report: dict) -> dict[str, tuple[str, int]]:
    records = report.get("inputs")
    if not isinstance(records, list):
        raise ValueError("基线构建记录缺少分卷输入清单")
    inputs = {}
    for record in records:
        if (not isinstance(record, dict) or not isinstance(record.get("path"), str)
                or not isinstance(record.get("sha256"), str) or type(record.get("bytes")) is not int):
            raise ValueError("基线构建记录的分卷输入无效")
        path = record["path"]
        if path in inputs:
            raise ValueError(f"基线构建记录的分卷输入重复：{path}")
        inputs[path] = (record["sha256"], record["bytes"])
    return inputs


def _preflight_baseline(
    archive: tarfile.TarFile, sha: str,
) -> tuple[dict[Path, tuple[Path, str]], str]:
    entries = {}
    for entry in archive.getmembers():
        path = _archive_path(entry.name)
        if not (entry.isfile() or entry.isdir()):
            raise ValueError(f"基线制品仅允许普通文件和目录：{entry.name}")
        if path in entries:
            raise ValueError(f"基线制品路径重复：{path}")
        if path == Path(".") and not entry.isdir():
            raise ValueError("基线制品的站点根必须是目录")
        if path == DOWNLOADS and not entry.isdir():
            raise ValueError("基线制品的 downloads 必须是目录")
        entries[path] = entry

    for path in SITE_ENTRIES:
        _required_member(entries, path)
    with _open_baseline_file(archive, entries, MANIFEST) as stream:
        manifest = json.loads(stream.read().decode("utf-8"))
    with _open_baseline_file(archive, entries, REPORT) as stream:
        report = stream.read()
    report_sha256 = hashlib.sha256(report).hexdigest()
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("基线下载清单无效")
    record = manifest.get("combined_build_report")
    if not isinstance(record, dict) or record.get("file") != REPORT.name:
        raise ValueError("基线下载清单的报告条目无效")
    if report_sha256 != record.get("sha256"):
        raise ValueError("基线构建记录哈希不匹配")
    baseline = json.loads(report.decode("utf-8"))
    if (not isinstance(baseline, dict) or baseline.get("scope") != "combined"
            or baseline.get("git_commit") != sha or "source_release" in baseline):
        raise ValueError("基线必须是该提交的全量构建，不能串接增量发布")

    inputs = _baseline_inputs(baseline)
    remaining = {(slug, kind): Path(slug) / name
                 for slug in VOLUME_SLUG.values() for kind, name, _, _ in FORMATS}
    volume_files = {}
    for item in manifest["files"]:
        if not isinstance(item, dict):
            raise ValueError("基线下载清单条目无效")
        volume = item.get("volume")
        if volume == "combined":
            continue
        kind, latest = item.get("kind"), item.get("latest")
        if not all(isinstance(value, str) for value in (volume, kind, latest)):
            raise ValueError("基线分卷下载清单无效")
        target = remaining.pop((volume, kind), None)
        path = DOWNLOADS / latest
        if target is None or path in volume_files:
            raise ValueError("基线分卷文件重复或卷号、格式不匹配")
        if latest != volume_download_name(volume, target.name):
            raise ValueError("基线分卷下载路径不匹配")
        with _open_baseline_file(archive, entries, path) as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != item.get("sha256"):
            raise ValueError(f"基线分卷文件哈希不匹配：{path}")
        size = entries[path].size
        if type(item.get("bytes")) is not int or item["bytes"] != size:
            raise ValueError(f"基线分卷文件字节数不匹配：{path}")
        # Only EPUB and PDF are inputs to the combined build. Match the full
        # published path, not the basename shared by both volumes.
        if kind != "html" and inputs.pop((DIST_PATH / target).as_posix(), None) != (checksum, size):
            raise ValueError(f"基线构建记录与分卷输入不匹配：{target}")
        volume_files[path] = (target, checksum)
    if remaining:
        raise ValueError("必须恢复两卷全部六份文件")
    if inputs:
        raise ValueError("基线构建记录包含多余的分卷输入")
    return volume_files, report_sha256


def _extract_baseline_site(
    archive: tarfile.TarFile, site: Path,
    volume_files: dict[Path, tuple[Path, str]], report_sha256: str,
) -> None:
    required = {DOWNLOADS, MANIFEST, REPORT, *volume_files}

    def filter_member(member, destination):
        # Apply the original safety filter even to files that will be rebuilt.
        filtered = tarfile.data_filter(member, destination)
        # Pages artifacts contain ordinary files and directories, not links.
        if not (filtered.isfile() or filtered.isdir()):
            raise ValueError(f"基线制品仅允许普通文件和目录：{member.name}")
        path = Path(member.name)  # Already checked for aliases during preflight.
        if path.is_relative_to(DOWNLOADS) and path not in required:
            return None
        return filtered

    archive.extractall(site, filter=filter_member)
    # Verify the entire on-disk set before using any body as a build input.
    if digest(site / REPORT) != report_sha256:
        raise ValueError("基线构建记录哈希不匹配")
    for path, (_, expected_sha256) in volume_files.items():
        if digest(site / path) != expected_sha256:
            raise ValueError("基线分卷文件哈希不匹配")


def _publish_outputs(staging: Path, dist: Path, paths: tuple[Path, ...]) -> None:
    """Replace only staged outputs, rolling back completed moves on failure."""
    if is_link(dist) or not dist.is_dir():
        raise ValueError(f"正式输出根目录不能是链接或非目录：{dist}")
    if is_link(staging) or not staging.is_dir():
        raise ValueError(f"暂存输出根目录不能是链接或非目录：{staging}")
    prepared = []
    seen = set()
    for path in paths:
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ValueError(f"正式产物路径必须是 dist 下的相对路径：{path}")
        if path in seen:
            raise ValueError(f"正式产物路径重复：{path}")
        seen.add(path)
        source, target = staging / path, dist / path
        parent = target.parent
        current = dist
        for part in parent.relative_to(dist).parts:
            current = current / part
            if is_link(current) or (current.exists() and not current.is_dir()):
                raise ValueError(f"正式产物路径不能经过链接、junction 或非目录：{current}")
        if is_link(target):
            raise ValueError(f"正式产物路径不能是链接或 junction：{target}")
        if is_link(source) or not (source.is_file() or source.is_dir()):
            raise ValueError(f"暂存产物缺失或非普通文件/目录：{path}")
        if target.exists() and (
            (source.is_file() and not target.is_file())
            or (source.is_dir() and not target.is_dir())
        ):
            raise ValueError(f"正式产物类型不匹配：{target}")
        prepared.append((source, target, parent))
    backup = Path(mkdtemp(prefix=".collection-backup-", dir=dist))
    rollback = ExitStack()
    try:
        for source, target, parent in prepared:
            if not parent.is_dir():
                parent.mkdir()
                rollback.callback(parent.rmdir)
            if target.exists():
                previous = backup / target.relative_to(dist)
                previous.parent.mkdir(parents=True, exist_ok=True)
                target.replace(previous)
                rollback.callback(previous.replace, target)
            source.replace(target)
            rollback.callback(target.replace, source)
        rollback.pop_all()
    finally:
        # Keep the backup if the filesystem also refuses a rollback move.
        rollback.close()
        shutil.rmtree(backup, ignore_errors=True)


def main():
    run_id = os.environ.get("COLLECTION_BASE_RUN", "")
    if not run_id.isdecimal():
        raise ValueError("collection_base_run must be a numeric run ID")
    repo = os.environ["GITHUB_REPOSITORY"]
    base = json.loads(run("gh", "api", f"repos/{repo}/actions/runs/{run_id}"))
    if base["conclusion"] != "success" or base["path"] != ".github/workflows/deploy-pages.yml":
        raise ValueError("只接受成功的 deploy-pages 全量发布")
    sha = base["head_sha"]
    # Only this optional reuse path needs commit ancestry. Keep ordinary Pages
    # checkouts shallow and do not fetch release tags for this comparison.
    if run("git", "rev-parse", "--is-shallow-repository") == "true":
        run("git", "fetch", "--no-tags", "--unshallow", "origin")
    run("git", "merge-base", "--is-ancestor", sha, "HEAD")
    # A rename into the allowlist must still count as removing the old path.
    validate_changes(run("git", "diff", "--name-only", "--no-renames", sha, "HEAD").splitlines())
    dist = ROOT / DIST_PATH
    report_path = dist / "build-report.json"
    _require_plain_directory(dist)
    if is_link(report_path) or (report_path.exists() and not report_path.is_file()):
        raise ValueError(f"构建报告路径不能是链接、junction 或非普通文件：{report_path}")
    with ExitStack() as workspace:
        with TemporaryDirectory(prefix=f"collection-base-{run_id}-", dir=os.environ["RUNNER_TEMP"]) as temp:
            run("gh", "run", "download", run_id, "--repo", repo, "--name", "github-pages", "--dir", temp)
            with tarfile.open(Path(temp) / "artifact.tar", errorlevel=2) as archive:
                volume_files, report_sha256 = _preflight_baseline(archive, sha)
                pending = workspace.enter_context(report_workspace(report_path))
                staging = pending.parent / "dist"
                site = staging / "site"
                _extract_baseline_site(archive, site, volume_files, report_sha256)

        restored = tuple(target for target, _ in volume_files.values())
        for source, (target, _) in volume_files.items():
            dest = staging / target
            dest.parent.mkdir(exist_ok=True)
            (site / source).replace(dest)
        if report_path.exists():
            shutil.copyfile(report_path, staging / report_path.name)
        build_collection(dist=staging, source_release={
            "run_id": run_id, "git_commit": sha, "report_sha256": report_sha256,
            "unchanged_volume_files": [(dist / target).relative_to(ROOT).as_posix() for target in restored],
        })
        build_downloads(site, dist=staging)
        # Restore generated source pages for the search audit on a fresh checkout.
        for script in ("prepare-stage0", "prepare-stage2", "prepare-stage3",
                       "prepare-stage4", "prepare-stage5", "prepare-stage6",
                       "prepare-volume-1", "prepare-book"):
            run("node", f"docs/.vitepress/{script}.mjs")
        for path in SITE_ENTRIES:
            entry = site / path
            if is_link(entry) or not entry.is_file() or not entry.stat().st_size:
                raise ValueError(f"暂存站点缺少有效入口：{path}")
        outputs = (*restored, Path(COMBINED_DIR.name), Path(report_path.name), Path(site.name))
        _publish_outputs(staging, dist, outputs)
    print(f"PASS: collection rebuilt; six unchanged body files verified against run {run_id}")


if __name__ == "__main__":
    main()
