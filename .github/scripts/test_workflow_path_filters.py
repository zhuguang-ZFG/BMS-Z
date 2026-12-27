"""Workflow path filters must trigger checks for every source they consume."""

from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def _matches_github_path(path: str, pattern: str) -> bool:
    path_parts = path.split("/")
    pattern_parts = pattern.split("/")

    @cache
    def match(path_index: int, pattern_index: int) -> bool:
        if pattern_index == len(pattern_parts):
            return path_index == len(path_parts)
        token = pattern_parts[pattern_index]
        if token == "**":
            return match(path_index, pattern_index + 1) or (
                path_index < len(path_parts) and match(path_index + 1, pattern_index)
            )
        return (
            path_index < len(path_parts)
            and fnmatchcase(path_parts[path_index], token)
            and match(path_index + 1, pattern_index + 1)
        )

    return match(0, 0)


def _paths(workflow: str, event: str) -> list[str]:
    data = yaml.load((WORKFLOWS / workflow).read_text(encoding="utf-8"),
                     Loader=yaml.BaseLoader)
    return data["on"][event]["paths"]


class WhiteboardPathFilterTests(unittest.TestCase):
    changed_paths = (
        "assets/whiteboard/reference-labs/reference-labs-whiteboard.mp4",
        "assets/whiteboard/reference-labs-02/reference-labs-02-whiteboard.mp4",
    )

    def test_whiteboard_assets_trigger_tests_on_push_and_pull_request(self):
        for event in ("push", "pull_request"):
            patterns = _paths("tests.yml", event)
            for changed in self.changed_paths:
                self.assertTrue(
                    any(_matches_github_path(changed, pattern) for pattern in patterns),
                    f"{event} tests workflow ignores {changed}; site build would fail open",
                )

    def test_whiteboard_assets_trigger_deploy_pages(self):
        patterns = _paths("deploy-pages.yml", "push")
        for changed in self.changed_paths:
            self.assertTrue(
                any(_matches_github_path(changed, pattern) for pattern in patterns),
                f"deploy-pages ignores {changed}; published whiteboard media would go stale",
            )

    def test_check_docs_inputs_trigger_tests(self):
        """The docs-consistency job must run when its own inputs change."""
        changed_paths = (
            "scripts/local-gates.sh",
            "CHANGELOG.md",
            ".github/DISCUSSION_TEMPLATE/打卡.yml",
            ".github/workflows/deploy-pages.yml",
        )
        for event in ("push", "pull_request"):
            patterns = _paths("tests.yml", event)
            for changed in changed_paths:
                self.assertTrue(
                    any(_matches_github_path(changed, pattern) for pattern in patterns),
                    f"{event} tests workflow ignores {changed}; check_docs can drift",
                )

    def test_deploy_gate_inputs_trigger_deploy_pages(self):
        patterns = _paths("deploy-pages.yml", "push")
        for changed in (
            "tools/check_site_bundle.mjs",
            ".github/scripts/search-report.mjs",
        ):
            self.assertTrue(
                any(_matches_github_path(changed, pattern) for pattern in patterns),
                f"deploy-pages ignores {changed}; its build gate would not be re-run",
            )

    def test_book_workflow_tracks_book_list(self):
        for event in ("push", "pull_request"):
            patterns = _paths("book.yml", event)
            for changed in ("BMS书籍清单.md", "BMS学习路径.html"):
                self.assertTrue(
                    any(_matches_github_path(changed, pattern) for pattern in patterns),
                    f"{event} book workflow ignores {changed}; site/book build input changed",
                )

    def test_npm_config_triggers_install_workflows(self):
        for workflow in ("tests.yml", "book.yml", "book-print.yml", "deploy-pages.yml"):
            patterns = _paths(workflow, "push")
            self.assertTrue(
                any(_matches_github_path(".npmrc", pattern) for pattern in patterns),
                f"{workflow} ignores .npmrc; npm ci policy can drift",
            )


if __name__ == "__main__":
    unittest.main()
