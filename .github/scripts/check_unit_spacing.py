"""数值与单位之间是否留空格（约定见 analog/docs/p0-11-conventions.md:18）。

    「物理量符号用斜体，单位符号用正体，数值与单位之间留一个空格：$5.0\\ \\mathrm{V}$。」

统计只覆盖散文：围栏代码、行内代码、行间与行内公式、HTML 标签先切成非散文片段，
那些位置的紧凑写法是代码或标记的一部分。`--write` 同样只改散文片段，非散文片段
逐字保留——所以脚本不会动到公式与代码。

用法：
  python .github/scripts/check_unit_spacing.py                       # 报告
  python .github/scripts/check_unit_spacing.py --gate                # 有违例返回 1
  python .github/scripts/check_unit_spacing.py --write --page p1-01-ch0.md
                                                                    # 只规范化指定页
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "analog" / "docs"
UNITS = (
    "nF|µF|uF|pF|kΩ|MΩ|Ω|GHz|MHz|kHz|Hz|mA|µA|nA|mV|µV|kV|V|A|W|mW|µW|kW"
    "|ms|µs|ns|ps|ppm|dB|Wh|mAh|Ah|mH|µH|nH|°C"
)
# 数字紧跟单位；左边不能是标识符的一部分，右边不能紧跟字母数字（避免误伤 5V2 之类代号）。
TIGHT = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(" + UNITS + r")(?![\w])")
# 非散文片段：围栏代码、行间公式、行内公式、行内代码、HTML 标签。
# 标签必须形如 <img …>：散文里的裸 `<`（如「<5%」）不能吞掉后文。
# 行内公式不跨行：一个孤立的 `$` 不该把整段表格当成公式。
NON_PROSE = re.compile(
    r"```.*?```|\$\$.*?\$\$|\$[^$\n]*\$|`[^`\n]*`|</?[a-zA-Z][^>]*>", re.S
)


def segments(text: str) -> Iterator[tuple[bool, str, int]]:
    """切成 (是否散文, 片段, 片段在原文的起始偏移)；拼接后与原文逐字相同。"""
    pos = 0
    for match in NON_PROSE.finditer(text):
        if match.start() > pos:
            yield True, text[pos:match.start()], pos
        yield False, match.group(0), match.start()
        pos = match.end()
    if pos < len(text):
        yield True, text[pos:], pos


def scan(path: Path) -> list[tuple[int, str, str]]:
    """返回 [(行号, 原文词形, 规范词形)]，只统计散文片段。"""
    text = path.read_text(encoding="utf-8")
    found = []
    for is_prose, chunk, offset in segments(text):
        if not is_prose:
            continue
        for match in TIGHT.finditer(chunk):
            line = text.count("\n", 0, offset + match.start()) + 1
            found.append((line, match.group(0), f"{match.group(1)} {match.group(2)}"))
    return found


def normalize(text: str) -> str:
    """只替换散文片段里的紧凑词形；非散文片段原样保留。"""
    parts = []
    for is_prose, chunk, *_ in segments(text):
        if is_prose:
            chunk = TIGHT.sub(lambda m: f"{m.group(1)} {m.group(2)}", chunk)
        parts.append(chunk)
    return "".join(parts)


def main(argv: list[str]) -> int:
    gate = "--gate" in argv
    write = "--write" in argv
    pattern = argv[argv.index("--page") + 1] if "--page" in argv else "p*.md"
    total = 0
    worst = []
    for path in sorted(DOCS.glob(pattern)):
        before = scan(path)
        if write:
            text = path.read_text(encoding="utf-8")
            updated = normalize(text)
            if updated != text:
                path.write_text(updated, encoding="utf-8", newline="\n")
            print(f"{path.name}: {len(before)} → {len(scan(path))}")
            continue
        if not before:
            continue
        total += len(before)
        worst.append((len(before), path.name, before))
        print(f"{path.name}: {len(before)} 处")
        for number, raw, fixed in before[:5]:
            print(f"    {number:>5}  {raw} → {fixed}")
        if len(before) > 5:
            print(f"    …… 另有 {len(before) - 5} 处")
    if write:
        return 0
    if not total:
        print("数值与单位之间都留了空格")
        return 0
    worst.sort(reverse=True)
    print(f"\n合计 {total} 处；最密集的页：{worst[0][1]}（{worst[0][0]} 处）")
    print("约定：analog/docs/p0-11-conventions.md:18「数值与单位之间留一个空格」")
    return 1 if gate else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
