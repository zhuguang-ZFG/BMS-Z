#!/usr/bin/env python3
"""BMS 书稿质量门：结构契约校验 + 清单内 demo 全跑。

用法：python check.py
全部通过 exit 0；任何失败 exit 1 并逐条列出。
"""

from pathlib import Path
import re
import subprocess
import sys
import json
import os

from build_html import PARTS, MANIFEST

ROOT = Path(__file__).resolve().parent
BOOK = ROOT / "book"
ASSETS = ROOT / "assets"

# v0.3 扩写与 v0.4 升级版章节，执行完整契约检查；更早的章节只查普适不变量。
NEW_CHAPTERS = {"03", "04", "06", "08", "09", "11", "15", "16", "19",
                "20", "21", "22", "23", "24", "25", "26", "31", "32"}

EXPECTED_FILES = [name for _, _, _, files in PARTS for name in files]
CHAPTER_NUMBERS = {int(name[:2]) for name in EXPECTED_FILES if name[:2].isdigit() and name[:2] != "00"}
CHAPTER_RE = re.compile(r"^# 第 (\d{1,2}) 章 ")
OPEN_RE = re.compile(r"^::: (story|principle|trap|lab)")
CONTAINER_OPEN_RE = re.compile(r"^::: (?:story|principle|trap|lab|chapter-route)\b")
CLOSE_RE = re.compile(r"^:::\s*$")
CHAPTER_ROUTE_RE = re.compile(r"^::: chapter-route[^\n]*\n(.*?)^:::\s*$", re.M | re.S)
FIG_RE = re.compile(r"<figure\b[^>]*>.*?</figure>", re.S)
FIGCAP_RE = re.compile(r"图 (\d+)-(\d+)")
IMG_SRC_RE = re.compile(r'<img src="\.\./assets/([^"]+)"')
REF_RE = re.compile(r"第\s*([0-9、，,\s–\-]+?)\s*章")
SEC_RE = re.compile(r"§(\d+)\.(\d+)")
# 章号 → 该章 ## N.M 小节号集合，供 § 小节引用校验
SECTION_MAP: dict[int, set[str]] = {}

# 书中引用、demo 输出必须钉死的数字：stdout 必须出现这些子串。
# 实现改了、数字 legitimately 变了，就要同步改这里与正文（书 ↔ demo 不许多头漂移）。
DEMO_ASSERTIONS = {
    "cell_window_replay.py": ["26.7 个百分点", "53.3% 相对误差", "58.4 V"],
    "soc_coulomb_ocv.py": ["51.90%", "46.15%"],
    "ekf_soc.py": ["9.4605%", "0.1382%"],
    "hppc_fit.py": ["0.47%", "17.5%"],
    "frame_parser.py": ["2 1 0 1 5"],
    "can_arbitration_dbc.py": ["0x50", "3E 96 00 A0 0F 4B 00 07", "3E 6A FF A0 0F 4B 00 07"],
    "thermal_lump.py": ["31.117", "2.424"],
    "cccv_charge.py": ["48 min", "29 min"],
    "ic_dv.py": ["SOH 90%"],
    "balancing_energy.py": ["25.0", "0.5"],
    "data_audit.py": ["3/3 defects caught"],
    "insulation_bridge.py": ["11/11 checks"],
    "pybamm_fit.py": ["30.20", "14.32", "19.87"],
    "uds_demo.py": ["67 02", "7F 27 35"],
    "measurement_budget.py": ["4.50 mV", "6.00 percentage points", "8.40 percentage points", "100.0 mV", "3643.50 mV",
                              "difference-channel bound: 2.4 mV", "action line 12.4 mV"],
    "estimator_evidence.py": ["K=1.2308", "K=4.8000", "lag1=0.0324", "lag1=0.9992", "0.0809 Ah", "4.047 pp",
                              "random walk dt=0.5 s", "Q=1.000000e-06", "ratio=2.0x"],
    "nis_window_evidence.py": ["threshold=3.841459", "inclusive=(16, 36)", "96.763925%",
                               "[0.881243, 1.126155]", "mean N_eff=1.141; squares N_eff=1.291",
                               "mean square=0.928019; above threshold=21",
                               "mean square=1.000000; above threshold=24"],
    "engineering_ledger.py": ["25.392 C", "28.097 C", "22.006 A", "0.379 s", "78.200 J", "800.000 W"],
}

failures = []


def fail(msg: str) -> None:
    failures.append(msg)


def check_fileset() -> None:
    actual = sorted(p.name for p in BOOK.glob("*.md"))
    expected = sorted(EXPECTED_FILES)
    for extra in set(actual) - set(expected):
        fail(f"文件集：book/ 中多余文件 {extra}")
    for missing in set(expected) - set(actual):
        fail(f"文件集：book/ 缺少 {missing}")


def check_chapter(name: str, text: str) -> None:
    stem = name.split("-")[0]
    lines = text.splitlines()
    m = CHAPTER_RE.match(lines[0]) if lines else None
    if not m:
        fail(f"{name}：首行不是『# 第 N 章 …』格式：{lines[0] if lines else '(空)'}")
        return
    if int(m.group(1)) != int(stem):
        fail(f"{name}：首行章号 {m.group(1)} 与文件名前缀 {stem} 不一致")

    opens = [m.group(1) for line in lines if (m := OPEN_RE.match(line))]
    container_opens = sum(1 for line in lines if CONTAINER_OPEN_RE.match(line))
    closes = sum(1 for line in lines if CLOSE_RE.match(line))
    if container_opens != closes:
        fail(f"{name}：容器围栏不配对（开 {container_opens} / 闭 {closes}）")
    if "story" not in opens:
        fail(f"{name}：缺少 story 开篇 callout")

    chapter_routes = CHAPTER_ROUTE_RE.findall(text)
    if len(chapter_routes) != 1:
        fail(f"{name}：阅读路径应恰好 1 张，实际 {len(chapter_routes)}")
    else:
        labels = re.findall(r"^- \*\*(第一次主线|第二遍深挖|动手验证)\*\*[：:]", chapter_routes[0], re.M)
        if labels != ["第一次主线", "第二遍深挖", "动手验证"]:
            fail(f"{name}：阅读路径标签或顺序错误：{labels}")

    if stem in NEW_CHAPTERS:
        sections = [line[3:] for line in lines if line.startswith("## ")]
        for k in range(1, 7):
            want = f"{int(stem)}.{k}"
            if not any(s == want or s.startswith(want + " ") for s in sections):
                fail(f"{name}：缺少小节 ## {want}")
        if len(sections) < 8 or sections[-2] != "练习" or sections[-1] != "参考资料":
            fail(f"{name}：小节结构异常（{len(sections)} 个 ##，末两个 {sections[-2:]}）")
        if not 4 <= len(opens) <= 5:
            fail(f"{name}：callout 总数 {len(opens)} 不在 4–5")
        if "$" in text:
            fail(f"{name}：新章不允许出现 $（MathJax 会吞掉）")
        if "![" in text:
            fail(f"{name}：新章不允许 markdown 图片语法，图用 raw HTML figure")
        ex = re.search(r"## 练习\n(.*?)\n## ", text, re.S)
        n_ex = len(re.findall(r"^\d+\. ", ex.group(1), re.M)) if ex else 0
        if n_ex != 3:
            fail(f"{name}：练习 {n_ex} 题，应为 3")
        ref = re.search(r"## 参考资料\n(.*?)$", text, re.S)
        n_ref = len(re.findall(r"^- ", ref.group(1), re.M)) if ref else 0
        if not 2 <= n_ref <= 4:
            fail(f"{name}：参考资料 {n_ref} 条，应为 2–4")


def check_figures(name: str, text: str) -> None:
    stem = int(name.split("-")[0])
    seq = 0
    for fig in FIG_RE.findall(text):
        cap = FIGCAP_RE.search(fig)
        if cap:
            seq += 1
            ch, idx = int(cap.group(1)), int(cap.group(2))
            if ch != stem:
                fail(f"{name}：图号 图 {ch}-{idx} 与章号 {stem} 不符")
            if idx != seq:
                fail(f"{name}：图号 图 {ch}-{idx} 序号应为 {seq}")
        for src in IMG_SRC_RE.findall(fig):
            if not (ASSETS / src).exists():
                fail(f"{name}：引用资产 assets/{src} 不存在")


def check_tables(name: str, text: str) -> None:
    """表格契约：每张 Markdown 表都要有紧邻的「表 X-N」标题，章内连续编号。

    与图号同一套规则：标题吸收口径括注，编号不许跳号、不许串章。表格与标题之间
    隔一个空行；正文段落与标题之间也要空行，否则渲染时标题会被当成表头的一部分。
    """
    if name[:2].isdigit() and name[:2] != "00":
        prefix = str(int(name[:2]))
    elif name.startswith("附录"):
        prefix = name[2]
    else:
        return
    lines = text.splitlines()
    expected = 0
    for idx, line in enumerate(lines):
        if not re.match(r"^\|[-: |]+\|\s*$", line) or idx == 0:
            continue
        if not lines[idx - 1].strip().startswith("|"):
            continue
        expected += 1
        ahead = [item for item in lines[max(0, idx - 4):idx] if item.strip()]
        caption = next((item for item in reversed(ahead) if item.strip().startswith("**表 ")), None)
        if caption is None:
            fail(f"{name}:{idx + 1}：表格缺标题（缺 **表 {prefix}-{expected}**）")
            continue
        if not re.match(rf"^\*\*表 {re.escape(prefix)}-\d+\*\*", caption.strip()):
            fail(f"{name}:{idx + 1}：表格标题前缀应为 表 {prefix}-N，实际 {caption.strip()[:24]!r}")
            continue
        number = int(re.match(rf"^\*\*表 {re.escape(prefix)}-(\d+)\*\*", caption.strip()).group(1))
        if number != expected:
            fail(f"{name}：表 {prefix}-{number} 序号应为 {prefix}-{expected}")


def build_section_map() -> None:
    """收集每章实际存在的 ## N.M 小节号。"""
    for name in EXPECTED_FILES:
        if not name[:2].isdigit() or not (BOOK / name).is_file():
            continue
        text = (BOOK / name).read_text(encoding="utf-8")
        SECTION_MAP[int(name[:2])] = set(re.findall(r"^## \d+\.(\d+)", text, re.M))


def check_refs(name: str, text: str) -> None:
    for m in REF_RE.finditer(text):
        for tok in re.split(r"[、，,\s–\-]+", m.group(1)):
            if not tok:
                continue
            if int(tok) not in CHAPTER_NUMBERS:
                fail(f"{name}：交叉引用『第 {m.group(1).strip()} 章』含越界章号 {tok}")
    for m in SEC_RE.finditer(text):
        # 字母后缀或三级编号（§4.7b、§0.1.6）指向外部仓库文档，不校验
        if re.match(r"[A-Za-z.]", text[m.end():m.end() + 1]):
            continue
        start = text.rfind("\n", 0, m.start()) + 1
        end = text.find("\n", m.end())
        line = text[start:end if end != -1 else None]
        # 阶段 N / stage-N / 协议条款里的 § 是外部文档引用，不校验；
        # 「卷 I / 卷 II 第 N 章 §N.M」是跨卷引用，本节号表只含本卷，同样不校验。
        if re.search(r"阶段|stage-|协议|卷\s*[IV]", line):
            continue
        chnum, sec = int(m.group(1)), m.group(2)
        if sec not in SECTION_MAP.get(chnum, set()):
            fail(f"{name}：小节引用 §{chnum}.{sec} 无对应标题")


def check_assets() -> None:
    # R2 起书图不再只有 SVG：stack-diagram 出的 PNG（fig 20-1 源）一并盘点。
    # IMG_SRC_RE 本就接受任意扩展名，这里把资产清点与存在性检查同步扩展。
    RASTER_SUFFIXES = {".svg", ".png", ".webp", ".jpg", ".jpeg", ".gif"}
    assets = sorted(
        p.relative_to(ASSETS).as_posix()
        for p in ASSETS.rglob("*")
        if p.suffix.lower() in RASTER_SUFFIXES
        # 章徽/篇题由 book_art.py 在构建时按章号内联，不经 .md 引用；
        # 其契约由 build_html.py --strict-emblems 与 tests/test_book_art.py 把守。
        and p.parent != ASSETS / "emblems"
    )
    referenced = set()
    for name in EXPECTED_FILES:
        if not (BOOK / name).is_file():
            continue
        referenced.update(IMG_SRC_RE.findall((BOOK / name).read_text(encoding="utf-8")))
    for orphan in set(assets) - referenced:
        fail(f"资产：assets/{orphan} 未被任何章节引用")
    for missing in referenced - set(assets):
        fail(f"资产：章节引用的 assets/{missing} 不存在")
    for name in EXPECTED_FILES:
        if name[:2].isdigit() and name[:2] != '00':
            text = (BOOK / name).read_text(encoding='utf-8') if (BOOK / name).exists() else ''
            if not FIG_RE.search(text):
                fail(f"{name}：正文缺少图解")
    visuals = json.loads((ROOT / 'visuals.json').read_text(encoding='utf-8'))
    for visual in visuals:
        # 迁到逐帧手绘序列的图，动画源在 handraw/exports，motion 字段为准。
        motion = visual.get('motion')
        # motion 的写法是相对章节文件（bms-book/book/）的，和 <img data-motion-src> 一致。
        path = (BOOK / motion).resolve() if motion else (ROOT.parent / 'docs/circuits/assets' / visual['file'])
        if not path.is_file():
            fail(f"动画：{visual['file']} 缺失")


def check_demos() -> None:
    evidence = subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT.parent / "tools/sync_reference_evidence.py"), "--check"],
        capture_output=True, encoding="utf-8", cwd=ROOT.parent,
    )
    if evidence.returncode:
        fail("数值证据过期或生成失败：" + evidence.stdout + evidence.stderr)
    scripts = sorted((ROOT / "code").glob("*.py"))
    expected = set(MANIFEST["demos"])
    actual = {script.name for script in scripts}
    for missing in sorted(expected - actual):
        fail(f"demo：缺少 {missing}")
    for extra in sorted(actual - expected):
        fail(f"demo：{extra} 未登记到 manifest.json")
    for s in scripts:
        r = subprocess.run(
            [sys.executable, str(s)], capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60,
        )
        if r.returncode != 0:
            fail(f"demo：{s.name} 退出码 {r.returncode}\n{r.stdout[-1200:]}{r.stderr[-1200:]}")
            continue
        out = r.stdout or ""
        for needle in DEMO_ASSERTIONS.get(s.name, []):
            if needle not in out:
                fail(f"demo：{s.name} 输出缺少钉死数字 {needle!r}（书中引用了它，改实现就要一起改）")


def check_sources() -> None:
    """章末参考资料里的每个 URL 都必须被本章来源锚点的登记 URL 覆盖。"""
    sources = MANIFEST.get("sources", {})
    chapter_map = MANIFEST.get("chapter_sources", {})
    url_by_id = {sid: entry.get("url", "") for sid, entry in sources.items()}
    url_re = re.compile(r'https?://[^\s；;，,、）)<>"]+')
    for name in EXPECTED_FILES:
        ids = chapter_map.get(name)
        if not ids or not (BOOK / name).is_file():
            continue
        text = (BOOK / name).read_text(encoding="utf-8")
        m = re.search(r"^## 参考资料\n(.*?)(?=^## |\Z)", text, re.S | re.M)
        if not m:
            fail(f"{name}：登记了来源锚点但缺少 ## 参考资料 小节")
            continue
        for url in url_re.findall(m.group(1)):
            url = url.rstrip(".。")
            covered = any(
                url == entry_url or url.startswith(entry_url)
                for sid in ids
                if (entry_url := url_by_id.get(sid))
            )
            if not covered:
                fail(f"{name}：参考资料 URL 未被来源锚点覆盖：{url}")


def check_version() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    rv = re.search(r"版本：v([\d.]+)", readme)
    if not rv or rv.group(1) != manifest["version"]:
        fail("版本：README 与 manifest.json 不一致")


def main() -> None:
    failures.clear()
    check_fileset()
    build_section_map()
    for name in EXPECTED_FILES:
        if not (BOOK / name).is_file():
            continue
        text = (BOOK / name).read_text(encoding="utf-8")
        if name[:2].isdigit() and name[:2] != "00":
            check_chapter(name, text)
        if name[:2].isdigit():
            check_figures(name, text)
        check_tables(name, text)
        check_refs(name, text)
    check_assets()
    check_demos()
    check_sources()
    check_version()

    if failures:
        print(f"FAIL ({len(failures)}):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print(f"PASS：文件集 / 章结构 / 阅读路径 / 围栏 / 图号 / 表格编号 / 交叉引用/小节引用 / 资产 / {len(MANIFEST['demos'])} demo / 版本 一致")


if __name__ == "__main__":
    main()
