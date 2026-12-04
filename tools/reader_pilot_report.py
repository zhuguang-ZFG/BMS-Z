#!/usr/bin/env python3
"""Validate and summarize anonymized novice reader trial records.

The repository ships an empty collection template. This command deliberately
does not synthesize participants or pass results when the collection is empty.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "docs" / "陌生读者试读原始记录.json"
STATUSES = {"独立完成", "提示后完成", "未完成", "待采集"}


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1:
        raise ValueError("试读记录 schema 必须为 1")
    readers = data.get("readers")
    if not isinstance(readers, list):
        raise ValueError("readers 必须是数组")
    ids: set[str] = set()
    for reader in readers:
        rid = reader.get("reader_id")
        if not isinstance(rid, str) or not rid or rid in ids:
            raise ValueError("reader_id 必须唯一且非空")
        ids.add(rid)
        for task in reader.get("tasks", []):
            if task.get("status") not in STATUSES:
                raise ValueError(f"{rid} 含未知任务状态")
    return data


def summary(data: dict) -> dict:
    readers = data["readers"]
    tasks = [task for reader in readers for task in reader.get("tasks", [])]
    counts = {status: sum(task.get("status") == status for task in tasks)
              for status in sorted(STATUSES)}
    return {
        "status": "待采集" if not readers else "已录入",
        "readers": len(readers),
        "tasks": len(tasks),
        "task_status_counts": counts,
        "independent_completion_rate": (
            counts["独立完成"] / len(tasks) if tasks else None
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        data = load(args.path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    result = summary(data)
    if args.check:
        print(f"PASS: reader pilot records ({result['status']}, {result['readers']} readers)")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
