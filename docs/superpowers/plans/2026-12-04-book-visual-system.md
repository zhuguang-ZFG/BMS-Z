---
search: false
---

# Book Visual System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Apply the approved paper engineering textbook design to both volumes, website, standalone HTML, A4/16K PDF, EPUB and the combined edition.

**Architecture:** Preserve existing content assemblers. Introduce a shared, scoped editorial stylesheet with screen and print adaptations; package it directly in each offline artifact. Retain separate EPUB reflow rules and existing print geometry.

**Tech Stack:** Existing VitePress/Vue, Python book assemblers, Chromium PDF, EPUB ZIP/XHTML/CSS, PyMuPDF.

**Spec:** `docs/superpowers/specs/2026-12-04-book-visual-system-design.md` (approved A).

## Global Constraints

- Paper `#fffdf5`, ink `#293b3a`, muted `#626d65`, surface `#f7f2e5`, rule `#cfc6b2`; volume I accent `#925f16`, volume II `#176b73`.
- Preserve the existing technical illustration colors, source content, numeric evidence, IDs, anchors, learning prompts and cross-volume links.
- Screen prose 18 px / 1.85; narrow screens 17 px; retain reader font scale, keyboard navigation, offline behavior and reduced motion.
- Body and secondary text contrast >= 4.5:1; meaningful focus and controls >= 3:1; controls >= 44 × 44 px.
- A4/16K retain existing page geometry, body point sizes and pagination contracts. Each 16K fascicle remains <= 700 pages.
- No new framework, remote font or runtime skill dependency. Existing HTML caps remain I 24 MiB, II 32 MiB; search remains <= 1200 KiB gzip.
- Styles must not alter unrelated website pages. Native EPUB reader fonts/themes must remain overridable.
- Use apply_patch. Do not add code comments or one-letter variables. Work on `feat/book-visual-system`; do not push until checks and review finish.

## Task 1: Shared editorial styles and screen reading

**Ownership:** `book/assets/editorial.css` (new); `docs/.vitepress/theme/index.ts`, `custom.css`, `volume-1.css`, `prepare-volume-1.mjs` or its actual frontmatter hook; `analog/analog-book/build_book.py`, `book/assemble.py`, `styles/book.css`; `bms-book/build_html.py`; `book/build.py`; focused tests for these integrations. Here `analog/analog-book/book/assemble.py` is the volume I print assembler; top-level `book/assemble.py` should need no change.

**Consumes:** Existing palette and render structures from the spec. Actual class names must be checked before changing selectors.

**Produces:** `book/assets/editorial.css`, a locally embedded stylesheet with semantic `--edition-*` typography, spacing and palette variables. HTML roots use explicit `data-book-volume="I"` / `"II"` and `data-book-format="html"` / `"16k"` as necessary. Website book wrappers use existing book-reading class and a volume class; site rules are scoped. Print integration must retain the separate 16K stylesheet's final priority.

- [ ] Inspect actual generated markup and preserve source transforms. Capture relevant baseline pages if not already recorded in `tmp/book-visual-baseline`.
- [ ] Add shared typography, quiet headings, figure/caption treatment, table/code/callout hierarchy and responsive controls. Use CSS properties following this shape, deriving palette values from the existing source where possible:

```css
.book-reading,
html[data-book-volume] {
  --edition-serif: "Book Serif", "Noto Serif SC", "Source Han Serif SC", "Songti SC", SimSun, serif;
  --edition-sans: "Book Sans", "Noto Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", system-ui, sans-serif;
  --edition-body-size: 18px;
  --edition-leading: 1.85;
}
```

- [ ] Inject CSS locally at final screen priority for both HTML builds, with no remote requests:

```python
editorial_css = (repository_root / "book/assets/editorial.css").read_text(encoding="utf-8")
```

Use existing repository-root constants instead of introducing inconsistent roots. Import the same file in the VitePress theme. Explicitly scope media rules so screen font-size and spacing never inflate PDF pagination.

- [ ] Add the shared asset to `_SHARED_BUILD_FILES` in `book/build.py`, so artifact freshness tracks it for both volumes.
- [ ] Add focused behavior checks for integration, not raw stylesheet snapshots: computed prose/heading families for both volumes, unstyled unrelated pages, print body size unchanged, narrow viewport controls not covering content, and scale preferences still effective. Existing browser testing patterns may be extended.
- [ ] Run related node tests and Python builder/unit tests. Render selected real pages at 390/1440 px, light/dark; review screenshots and measured overflow.
- [ ] Commit only this task's files, using `feat(book): 统一两卷屏幕阅读视觉` after showing the file list and message in progress commentary; session already authorizes committing.

## Task 2: EPUB, covers and print consistency

**Ownership:** `book/assets/epub-reader.css`, `analog/scripts/build_epub.py`, `bms-book/build_epub.py`, `analog/analog-book/styles/print.css`, `analog/analog-book/cover/cover.css`, `analog/analog-book/book/cover.py` if necessary, `book/combined_front.py`, `book/combined_epub.py`, related tests. After Task 1 review, this task also owns necessary print-only rules in `book/assets/editorial.css` or `analog/analog-book/styles/book.css`, and print/cover presentation in `bms-book/build_html.py`; preserve the reviewed screen behavior.

**Consumes:** Approved palette and shared editorial conventions from Task 1. Actual body sizes and print geometry stay format-specific.

**Produces:** Reflow-friendly consistent EPUB styling embedded in both volumes and inherited by the collection; aligned volume covers and print presentation without changing page geometry or teaching content.

- [ ] Apply EPUB typography hierarchy, readable captions, non-clipping tables/code, and overridable light/dark styling. Append the common EPUB sheet in both packaging paths; keep the volume I existing font declarations and equation resources.
- [ ] Update the standalone EPUB cover and existing paper covers to the approved volume distinction, using the current title/art/metadata. Align combined front matter palette while preserving its geometry and source facts.
- [ ] Limit 16K changes to color, heading family, caption alignment and low-cost decoration. Retain font sizes, line heights, margins and required chapter-opener measurements. Avoid rules that place a whole long table on one page.
- [ ] Test EPUB packaging from small existing fixtures, including offline CSS placement, navigation, dark/reader overrides and long content wrapping. Run the existing combined edition tests and print unit checks related to changed files.
- [ ] Inspect actual A4/16K and EPUB representative outputs. Report visual review separately from structural validation.
- [ ] Commit this task as `feat(book): 统一电子书与印刷视觉` after reporting its file list and validation.

## Task 3: Full publication validation, review and delivery

**Ownership:** Controller owns integration, `book/tests` additions only where a real gap remains, design/plan status, build outputs and review evidence under ignored `tmp`. The controller also completes firmware PR #144 and tracks main's exact merge SHA.

**Consumes:** Both reviewed implementation commits and existing build/test workflows.

**Produces:** Validated two-volume artifacts, concrete screenshots/report, a reviewed visual PR, green checks, merged main and successful deployment.

- [ ] Review combined diff for scope, CSS cascade, source preservation, offline requests, EPUB compatibility and print dimensions.
- [ ] Build full output with `python -X utf8 book/build.py all`. Capture exit status and log under `tmp/book-visual-build.log`. If a failure appears, debug that failure and rerun only affected steps before the final freshness audit.
- [ ] Run browser checks for reader preferences, keyboard and reduced motion, desktop/mobile light/dark, 320 px reflow and 200% text. Verify both website and standalone HTML using real representative chapters.
- [ ] Inspect PDF cover/chapter/formula/table/caption samples and EPUB reflow. Record page counts, output sizes, missing glyphs or clipping findings. Check collection navigation and page labels.
- [ ] Perform independent code review; resolve consequential findings and document actual validation limitations.
- [ ] Update design and plan status, commit remaining intentional changes, push the branch, open a PR, verify checks on its exact HEAD, squash merge with head protection, and monitor main tests/deploy at the merge SHA.

## Execution record

- User approved the complete A design on 2026-12-04.
- Baseline desktop/mobile HTML and A4 samples captured in `tmp/book-visual-baseline`; these are existing pre-refactor outputs, not final validation.
- Firmware PR #144 is tracked independently; the visual branch currently descends from its head. Once #144 merges, transplant visual commits onto updated main without dropping their patches.
- The user supplied `dmoshehun-prog/learn-from-materials` and confirmed its use as a book-learning-experience reference. The approved A design remains the visual specification.
