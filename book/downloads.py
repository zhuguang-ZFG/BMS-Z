#!/usr/bin/env python3
"""两卷与合集下载发布：把 book/dist 的成品打成站点 downloads 目录。

《从模拟电路到 BMS》每个卷提供三种介质：单文件 HTML、出版 A4 PDF、EPUB；
另有一本两卷合订的 A4 PDF 与 EPUB（book/dist/combined）。
本模块读取 book/manifest.json 的丛书信息与版本号，把两卷 6 件与合集 2 件
复制成稳定文件名 + 版本化副本，并生成 SHA256SUMS.txt、downloads.json 与着陆页。
全部写入在同级临时目录完成后才整体替换输出目录；任何一件产物缺失都会
在写盘前整体失败，不留半成品。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from assemble import BOOK, DIST, VOLUME_DIR, BuildError, staged_directory
from combined_front import cover_png
from download_page import ASSETS, landing_page

FORMATS = [
    ("html", "book.html", "单文件 HTML", "离线单文件，内嵌目录、公式与交互，双击即开"),
    ("a4", "book-a4.pdf", "出版 PDF（A4）", "A4 出版版式，书签、目录页码与页眉完整"),
    ("epub", "book.epub", "EPUB", "可调字号，随屏幕宽度重排，含章节目录"),
]

COMBINED_FORMATS = [
    ("epub", "from-analog-to-bms.epub", "合集 EPUB", "两卷合一，统一总目录与跨卷跳转，可随字号重排"),
    ("pdf", "from-analog-to-bms.pdf", "合集 PDF（A4）", "两卷按卷序合一，A4 版式、页内链接与两卷书签"),
]

COMBINED_DIR = DIST / "combined"
COMBINED_TITLE = "两卷合集：从模拟电路到 BMS"

VOLUME_SLUG = {"I": "volume-1", "II": "volume-2"}


class DownloadError(BuildError):
    """下载发布失败。"""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _display_size(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MiB"
    if size >= 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size} B"


def load_release(path: Path | None = None) -> dict:
    """成书预检和下载发布共用同一份总清单结构校验。"""
    try:
        manifest = json.loads((path or BOOK / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DownloadError(f"无法读取 book/manifest.json：{exc}") from exc
    if not isinstance(manifest, dict):
        raise DownloadError("book/manifest.json 必须是 JSON 对象")
    volumes = manifest.get("volumes")
    if not isinstance(volumes, list) or not all(isinstance(v, dict) for v in volumes):
        raise DownloadError("book/manifest.json 的 volumes 必须是卷对象数组")
    ids = [volume.get("id") for volume in volumes]
    expected_ids = list(VOLUME_SLUG)
    if ids != expected_ids:
        raise DownloadError(f"book/manifest.json 的卷清单应为 {expected_ids!r}，实际为 {ids!r}")
    for volume in volumes:
        if not isinstance(volume.get("title"), str) or not volume["title"].strip():
            raise DownloadError(f"book/manifest.json 缺卷 {volume['id']} title")
        if not isinstance(volume.get("subtitle", ""), str):
            raise DownloadError(f"book/manifest.json 的卷 {volume['id']} subtitle 必须是字符串")
    title = manifest.get("title")
    version = manifest.get("version")
    if not isinstance(title, str) or not title.strip():
        raise DownloadError("book/manifest.json 缺丛书 title")
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise DownloadError(f"book/manifest.json 的 version 非法：{version!r}")
    return manifest


def volume_download_name(slug: str, artifact: str) -> str:
    """分卷稳定下载名也是选择性刷新时允许恢复的唯一来源。"""
    return f"{slug}{Path(artifact).suffix}"


def collect_files(release: dict, *, combined_dir: Path) -> list[dict]:
    """核对 6 件分卷产物 + 2 件合集产物齐全，缺失时整体失败。"""
    missing: list[str] = []
    files: list[dict] = []
    for volume in release["volumes"]:
        slug = VOLUME_SLUG[volume["id"]]
        volume_dir = combined_dir.parent / VOLUME_DIR[volume["id"]].name
        for kind, artifact, label, description in FORMATS:
            source = volume_dir / artifact
            if not source.is_file():
                missing.append(f"{slug}/{artifact}")
                continue
            latest = volume_download_name(slug, artifact)
            versioned = volume_download_name(f"{slug}-v{release['version']}", artifact)
            files.append({
                "volume": slug, "volume_id": volume["id"],
                "volume_title": volume["title"],
                "kind": kind, "label": label, "description": description,
                "source": source, "latest": latest, "versioned": versioned,
            })
    for kind, artifact, label, description in COMBINED_FORMATS:
        source = combined_dir / artifact
        if not source.is_file():
            missing.append(f"combined/{artifact}")
            continue
        versioned = f"{Path(artifact).stem}-v{release['version']}{Path(artifact).suffix}"
        files.append({
            "volume": "combined", "volume_id": "combined",
            "volume_title": COMBINED_TITLE,
            "kind": kind, "label": label, "description": description,
            "source": source, "latest": artifact, "versioned": versioned,
        })
    if missing:
        raise DownloadError("产物缺失，无法生成下载页：" + "、".join(missing))
    return files


def _check_report(report: dict, files: list[dict]) -> None:
    """按卷目录和文件名核对暂存内容，不能按同名的 book.epub / book-a4.pdf 合并。"""
    if not isinstance(report, dict) or not isinstance(report.get("generated_at"), str):
        raise DownloadError("合集构建记录缺少生成时间")
    expected = {"inputs": {}, "outputs": {}}
    for item in files:
        if item["kind"] == "html":
            continue
        section = "outputs" if item["volume"] == "combined" else "inputs"
        expected[section][f"{item['volume']}/{item['source'].name}"] = item
    for section, remaining in expected.items():
        entries = report.get(section, [])
        if not isinstance(entries, list) or len(entries) != len(remaining):
            raise DownloadError(f"合集构建记录 {section} 与下载文件数量不匹配，请重新构建合集")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                raise DownloadError(f"合集构建记录 {section} 缺少有效路径")
            name = entry["path"].removeprefix("book/dist/")
            item = remaining.pop(name, None)
            if (item is None or entry.get("sha256") != item["sha256"]
                    or ("bytes" in entry and entry["bytes"] != item["bytes"])):
                raise DownloadError(f"合集构建记录 {section} 与 {name} 不匹配，请重新构建合集")


def build_downloads(site_dir: Path, *, dist: Path | None = None) -> dict:
    """把两卷产物发布到 site_dir/downloads，返回机器可读清单。"""
    release = load_release()
    combined_dir = COMBINED_DIR if dist is None else dist / COMBINED_DIR.name
    files = collect_files(release, combined_dir=combined_dir)

    with staged_directory(site_dir / "downloads") as staging_dir:
        report_path = combined_dir / "combined-build-report.json"
        staged_report = staging_dir / report_path.name
        try:
            shutil.copyfile(report_path, staged_report)
            report = json.loads(staged_report.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise DownloadError(f"无法读取合集构建记录，请重新构建合集：{exc}") from exc
        payload = []
        sums = []
        for item in files:
            # 源产物可能被并行构建替换；两个文件名和清单共用同一份暂存内容。
            staged_latest = staging_dir / item["latest"]
            shutil.copyfile(item["source"], staged_latest)
            item["sha256"] = _sha256(staged_latest)
            item["bytes"] = staged_latest.stat().st_size
        _check_report(report, files)
        for item in files:
            shutil.copyfile(staging_dir / item["latest"], staging_dir / item["versioned"])
            digest = item["sha256"]
            payload.append({
                "volume": item["volume"], "volume_title": item["volume_title"],
                "kind": item["kind"], "label": item["label"],
                "latest": item["latest"], "versioned": item["versioned"],
                "bytes": item["bytes"], "sha256": digest,
            })
            sums.append(f"{digest} *{item['versioned']}")

        metadata = {"title": release["title"], "version": release["version"], "files": payload}
        digest = _sha256(staged_report)
        sums.append(f"{digest} *{report_path.name}")
        metadata["combined_build_report"] = {"file": report_path.name, "sha256": digest,
                                             "generated_at": report["generated_at"]}
        (staging_dir / "downloads.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")
        (staging_dir / "SHA256SUMS.txt").write_text(
            "\n".join(sums) + "\n", encoding="utf-8", newline="\n")
        (staging_dir / "index.html").write_text(
            landing_page(release, files), encoding="utf-8", newline="\n")

        for name in ("download.css", "download.js"):
            shutil.copyfile(ASSETS / name, staging_dir / name)
        (staging_dir / "collection-cover.png").write_bytes(cover_png())
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=DIST / "site",
                        help="站点产物根目录（默认 book/dist/site）")
    args = parser.parse_args()
    try:
        result = build_downloads(args.site_dir)
    except (OSError, json.JSONDecodeError, BuildError) as exc:
        parser.error(str(exc))
    print(f"downloads -> {args.site_dir / 'downloads'} "
          f"（{result['title']} v{result['version']}，{len(result['files'])} 件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
