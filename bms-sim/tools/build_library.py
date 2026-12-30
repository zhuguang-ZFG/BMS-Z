"""Build bms-sim/data/library.json and copy embedded course illustrations.

The desktop app embeds this generated JSON at compile time so its in-app
reader works offline. Run from anywhere:

    python bms-sim/tools/build_library.py
"""

from __future__ import annotations

import html
import json
import posixpath
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = Path(__file__).resolve().parents[1]
OUT_JSON = APP / "data" / "library.json"
COURSE_ASSET_ROOT = ROOT / "docs" / "course" / "assets"
COURSE_ASSET_OUT = APP / "ui" / "book-assets" / "course"

ALL_SCENARIOS = [
    "nominal", "spike", "undervoltage", "stale", "feedback", "timeout", "transfer"
]

COURSE_SCENARIOS = {
    "01": ["nominal"],
    "02": ["nominal"],
    "03": ["nominal"],
    "04": ["nominal"],
    "05": ["stale"],
    "06": ["stale"],
    "07": ["undervoltage", "spike"],
    "08": ["undervoltage", "spike"],
    "09": ["feedback", "undervoltage"],
    "10": ["nominal"],
    "11": ["nominal"],
    "12": ["nominal"],
    "13": ["nominal"],
    "14": ["undervoltage"],
    "15": ["undervoltage"],
    "16": ["timeout"],
    "17": ["timeout", "stale"],
    "18": ["timeout"],
    "19": ALL_SCENARIOS,
    "20": ["spike", "undervoltage", "stale", "feedback", "timeout", "transfer"],
    "21": ["transfer"],
    "22": [],
    "23": [],
    "24": [],
}

BMS_SCENARIOS = {
    "00": ["nominal"],
    "01": ["nominal"],
    "02": ["nominal"],
    "03": ["undervoltage"],
    "04": ["undervoltage", "feedback"],
    "05": ["stale"],
    "06": ["stale"],
    "07": ["undervoltage", "spike", "feedback"],
    "08": ["feedback", "stale"],
    "09": ["undervoltage"],
    "10": ["nominal"],
    "11": ["nominal"],
    "12": ["nominal"],
    "13": ["nominal"],
    "14": ["nominal"],
    "15": ["undervoltage"],
    "16": ["undervoltage"],
    "17": ["nominal", "stale"],
    "18": ["timeout", "stale"],
    "19": ["timeout"],
    "20": ["stale"],
    "21": ["stale"],
    "22": ["nominal"],
    "23": ["nominal"],
    "24": ["nominal"],
    "25": ["undervoltage", "feedback", "timeout"],
    "26": ["undervoltage", "feedback", "timeout"],
    "27": ["nominal"],
    "28": ["nominal"],
    "29": ["timeout", "stale"],
    "30": ["nominal"],
    "31": ["timeout"],
    "32": ["undervoltage", "feedback"],
}

PLACEHOLDER = "\x00{}\x02"
TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*?)?/?>")


def clean_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_tags(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"</(?:p|div|li|tr|h[1-6]|section|aside|figure|figcaption)>",
                      "\n", fragment, flags=re.I)
    fragment = re.sub(r"<li\b[^>]*>", "- ", fragment, flags=re.I)
    fragment = TAG_RE.sub("", fragment)
    return html.unescape(fragment)


def inline_html_to_md(fragment: str) -> str:
    fragment = re.sub(r"<(?:strong|b)>(.*?)</(?:strong|b)>",
                      lambda m: f"**{m.group(1)}**", fragment, flags=re.I | re.S)
    fragment = re.sub(r"<(?:em|i)>(.*?)</(?:em|i)>",
                      lambda m: f"*{m.group(1)}*", fragment, flags=re.I | re.S)
    fragment = re.sub(r"<code[^>]*>(.*?)</code>",
                      lambda m: f"`{m.group(1)}`", fragment, flags=re.I | re.S)
    fragment = re.sub(
        r"<a\b[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>",
        lambda m: f"[{clean_space(strip_tags(m.group(2)))}]({m.group(1)})"
        if m.group(1) and m.group(2).strip() else "",
        fragment, flags=re.I | re.S,
    )
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = TAG_RE.sub("", fragment)
    return html.unescape(fragment)


def html_block_to_md(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<li\b[^>]*>", "\n- ", fragment, flags=re.I)
    fragment = re.sub(r"</(?:p|div|li|tr|h[1-6])>", "\n", fragment, flags=re.I)
    fragment = inline_html_to_md(fragment)
    lines = [line.rstrip() for line in fragment.splitlines()]
    out: list[str] = []
    for line in lines:
        line = re.sub(r"[ \t]+", " ", line)
        if line.strip():
            out.append(line.strip())
        elif out and out[-1] != "":
            out.append("")
    return "\n".join(out).strip()


def heading_title(text: str, fallback: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("<a "):
            continue
        if stripped.startswith("#"):
            title = re.sub(r"^#+\s*", "", stripped).strip()
            title = strip_tags(title)
            title = TAG_RE.sub("", title).strip()
            if title:
                return clean_space(title)
    return fallback


def extract_meta_blocks(text: str) -> str:
    """Pull the chapter compass metadata out of raw markdown for display."""
    return text


def build_chapters() -> tuple[list[dict], list[dict]]:
    chapters: list[dict] = []
    categories: list[dict] = []

    # ---------- Course ----------
    course_manifest = json.loads((ROOT / "docs/course/manifest.json").read_text(encoding="utf-8"))
    module_titles = {m["id"]: m["title"] for m in course_manifest["modules"]}
    categories.append({
        "id": "course",
        "title": "BMS 连续课程",
        "subtitle": "零基础 · 24 课",
        "description": "用同一个虚拟 4S 电池包，从单位、串联、采样一路学到保护、估算与通信。",
    })
    chapters.append({
        "id": "course-index",
        "category": "course",
        "group": "课程导览",
        "order": 0,
        "title": "BMS 连续课程：从读懂电池到交付验证",
        "short_title": "课程总览与学习路线",
        "source": "docs/course/index.md",
        "scenarios": ["nominal"],
        "question": "",
        "deliverable": "",
        "boundary": "",
    })
    for index, lesson in enumerate(course_manifest["lessons"], start=1):
        file_name = lesson["file"]
        title = f"第 {lesson['id']} 课 · {lesson['title']}"
        chapters.append({
            "id": f"course-{lesson['id']}",
            "category": "course",
            "group": module_titles.get(lesson["module"], "连续课程"),
            "order": index,
            "title": title,
            "short_title": f"{lesson['id']} · {lesson['title']}",
            "source": f"docs/course/{file_name}",
            "scenarios": COURSE_SCENARIOS.get(lesson["id"], []),
            "question": "",
            "deliverable": f"本课练习：{lesson['exercise']}",
            "boundary": "",
        })
    chapters.append({
        "id": "course-project",
        "category": "course",
        "group": "贯穿项目",
        "order": 25,
        "title": "贯穿项目：虚拟 4S 电池包",
        "short_title": "项目说明：怎么运行与交付",
        "source": "docs/course/project.md",
        "scenarios": ALL_SCENARIOS,
        "question": "",
        "deliverable": "用参考或自己的实现回放内置场景，保留输入、轨迹与报告。",
        "boundary": "本应用不执行学员 Python 作业，只演示参考模型的 Rust 版本。",
    })
    chapters.append({
        "id": "course-practice",
        "category": "course",
        "group": "贯穿项目",
        "order": 26,
        "title": "四组对照实验：只改一个条件，先猜再跑",
        "short_title": "对照实验：先猜再跑",
        "source": "docs/course/practice.md",
        "scenarios": ["nominal", "undervoltage", "spike"],
        "question": "",
        "deliverable": "",
        "boundary": "",
    })

    # ---------- BMS book ----------
    bms_manifest = json.loads((ROOT / "bms-book/manifest.json").read_text(encoding="utf-8"))
    guides = bms_manifest.get("chapter_guides", {})
    categories.append({
        "id": "bms",
        "title": "BMS 实战：从一颗电芯到一套证据链",
        "subtitle": "深读本 · 32 章 + 附录",
        "description": "把 BMS 的为什么讲透：从掉压直觉、测量链、保护与估算，到通信、工程和高压安全。",
    })
    bms_order = 0
    appendix_letters = ["A", "B", "C", "D", "E"]
    for part in bms_manifest["parts"]:
        part_title = part["title"]
        description = part.get("description", "")
        if part["id"] == "p0":
            group = f"导读 · {description}" if description else "导读"
        elif part["id"] == "p8":
            group = f"附录 · {description}" if description else "附录"
        else:
            group = f"{part_title} · {description}" if description else part_title
        for file_name in part["files"]:
            # Prefix 00-前言 belongs to guide; appendices get letter ids.
            if file_name.startswith("附录"):
                letter = file_name[len("附录")] if len(file_name) > 2 else "?"
                chapter_id = f"bms-appendix-{letter.lower()}"
                group_name = f"附录 · {description}" if description else "附录"
                bms_order += 1
                order = 100 + appendix_letters.index(letter) if letter in appendix_letters else 100 + bms_order
                scenarios = ALL_SCENARIOS if letter in ("A", "C") else []
            else:
                number = file_name.split("-", 1)[0]
                chapter_id = f"bms-{number}"
                group_name = group
                order = bms_order
                bms_order += 1
                scenarios = BMS_SCENARIOS.get(number, [])
            source_rel = f"bms-book/book/{file_name}"
            raw = (ROOT / source_rel).read_text(encoding="utf-8")
            title = heading_title(raw, file_name[:-3])
            guide = guides.get(file_name, {})
            chapters.append({
                "id": chapter_id,
                "category": "bms",
                "group": group_name,
                "order": order,
                "title": title,
                "short_title": title,
                "source": source_rel,
                "scenarios": scenarios,
                "question": guide.get("question", ""),
                "deliverable": guide.get("deliverable", ""),
                "boundary": guide.get("boundary", ""),
            })

    # ---------- Analog book ----------
    analog_dir = ROOT / "analog/docs"
    categories.append({
        "id": "analog",
        "title": "通往模拟电路之路",
        "subtitle": "卷一 · 19 章 + 速查",
        "description": "从欧姆定律、RC、二极管、BJT/MOSFET 到运放、基准、PCB 与排故。",
    })
    part_groups: dict[str, str] = {}
    for part_file in sorted(analog_dir.glob("p?-00-part*.md")):
        prefix = part_file.name.split("-", 1)[0]
        raw = part_file.read_text(encoding="utf-8")
        part_groups[prefix] = heading_title(raw, "分部导读")
    part_groups["p0"] = "导读与速查"
    part_groups["p6"] = "实物与器件速查"
    part_groups["p8"] = "工程路线与书单"
    part_groups["p9"] = "习题、术语与许可"
    analog_files = sorted(analog_dir.glob("p*.md"))
    for index, path in enumerate(analog_files, start=1):
        raw = path.read_text(encoding="utf-8")
        prefix = path.name.split("-", 1)[0]
        title = heading_title(raw, path.stem)
        if path.name.endswith("-00-part1.md") or re.search(r"-00-part\d+\.md$", path.name):
            continue  # part intro pages are short and duplicate the group heading
        chapter_id = f"analog-{path.stem}"
        chapters.append({
            "id": chapter_id,
            "category": "analog",
            "group": part_groups.get(prefix, "模拟电路"),
            "order": index,
            "title": title,
            "short_title": title,
            "source": f"analog/docs/{path.name}",
            "scenarios": [],
            "question": "",
            "deliverable": "",
            "boundary": "",
        })
    return categories, chapters


def protect_fences(text: str) -> tuple[str, list[str]]:
    saved: list[str] = []

    def save(fragment: str) -> str:
        token = PLACEHOLDER.format(len(saved))
        saved.append(fragment)
        return token

    # Fenced code blocks first (they may contain math or inline backticks).
    text = re.sub(r"```[^\n]*\n.*?```", lambda m: save(m.group(0)), text, flags=re.S)
    # Display math and inline code/math.
    text = re.sub(r"\\\[.*?\\\]", lambda m: save(m.group(0)), text, flags=re.S)
    text = re.sub(r"\$\$.*?\$\$", lambda m: save(m.group(0)), text, flags=re.S)
    text = re.sub(r"\\\(.*?\\\)", lambda m: save(m.group(0)), text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", lambda m: save(m.group(0)), text)
    text = re.sub(r"\$[^$\n]+\$", lambda m: save(m.group(0)), text)
    return text, saved


def restore_fences(text: str, saved: list[str]) -> str:
    for index, value in enumerate(saved):
        text = text.replace(PLACEHOLDER.format(index), value)
    return text


def make_blurb(content: str) -> str:
    for block in content.split("\n\n"):
        text = block.strip()
        if not text or text.startswith(("#", ":::", "|", "[[IMG", "```", ">", "---")):
            continue
        if re.match(r"^(?:[-*]|\d+[.)])\s+", text):
            continue
        text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        text = re.sub(r"[*_`>#]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) >= 24:
            return text[:100] + ("…" if len(text) > 100 else "")
    return ""


def preprocess_markdown(raw: str, source_rel: str, path_to_id: dict[str, str]) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    source_dir = posixpath.dirname(source_rel)
    text, saved = protect_fences(text)

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<(script|style|button|figure-lab)\b[^>]*>.*?</\1>",
                  "", text, flags=re.I | re.S)

    # Interactive labs are applets, not prose; drop them entirely.
    text = re.sub(r"<section\b[^>]*>.*?</section>", "\n\n", text, flags=re.I | re.S)

    def figure_replacement(match: re.Match[str]) -> str:
        inner = match.group(1)
        caption = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", inner, flags=re.I | re.S)
        alt = re.search(r"<img\b[^>]*\balt=\"([^\"]*)\"", inner, flags=re.I | re.S)
        chosen = ""
        if caption:
            chosen = clean_space(strip_tags(caption.group(1)))
        elif alt:
            chosen = clean_space(html.unescape(alt.group(1)))
        if not chosen:
            return "\n\n"
        return f"\n\n::: figure {chosen}\n:::\n\n"

    text = re.sub(r"<figure\b[^>]*>(.*?)</figure>", figure_replacement, text, flags=re.I | re.S)

    def aside_replacement(match: re.Match[str]) -> str:
        inner = match.group(1)
        body = html_block_to_md(inner)
        if not body:
            return "\n\n"
        return f"\n\n::: question 先自己判断\n{body}\n:::\n\n"

    text = re.sub(r"<aside\b[^>]*>(.*?)</aside>", aside_replacement, text, flags=re.I | re.S)

    def details_replacement(match: re.Match[str]) -> str:
        title = clean_space(strip_tags(match.group(1)))
        body = html_block_to_md(match.group(2))
        return f"\n\n::: details {title or '展开查看'}\n{body}\n:::\n\n"

    text = re.sub(
        r"<details\b[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>",
        details_replacement, text, flags=re.I | re.S,
    )

    # Remaining inline HTML (bold, links, code, breaks, anchors).
    text = inline_html_to_md(text)
    # Strip any stray real HTML tags (protected math/code and plain "< 3 V"
    # comparisons must survive).
    text = TAG_RE.sub("", text)

    # Linked images: keep the image, drop the outer link to avoid nested markdown.
    text = re.sub(r"\[!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)\]\([^)]+\)", r"![\1](\2)", text)

    def image_replacement(match: re.Match[str]) -> str:
        alt = clean_space(html.unescape(match.group(1)))
        target = match.group(2).strip()
        resolved = posixpath.normpath(posixpath.join(source_dir, target.split("#", 1)[0]))
        if resolved.startswith("docs/course/assets/"):
            source_path = ROOT / resolved
            if source_path.is_file() and source_path.suffix.lower() in {
                ".webp", ".png", ".svg", ".jpg", ".jpeg", ".gif"
            }:
                rel_inside = resolved[len("docs/course/assets/"):]
                dest = COURSE_ASSET_OUT / rel_inside
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists() or dest.stat().st_size != source_path.stat().st_size:
                    shutil.copyfile(source_path, dest)
                payload = json.dumps(
                    {"src": f"book-assets/course/{rel_inside}", "alt": alt},
                    ensure_ascii=False,
                )
                return f"\n\n[[IMG:{payload}]]\n\n"
        # Non-embedded image (large book assets): keep its descriptive alt text.
        if alt:
            return f"\n\n::: figure {alt}\n:::\n\n"
        return "\n\n"

    text = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
        image_replacement, text,
    )

    def link_replacement(match: re.Match[str]) -> str:
        label = match.group(1)
        target = match.group(2).strip()
        if target.startswith(("http://", "https://", "mailto:")):
            return f"[{label}]({target})"
        if target.startswith("#"):
            return label
        path_part = target.split("#", 1)[0]
        if not path_part:
            return label
        if not path_part.endswith(".md"):
            if path_part.endswith((".png", ".svg", ".webp", ".jpg", ".jpeg")):
                return label
            return label
        resolved = posixpath.normpath(posixpath.join(source_dir, path_part))
        chapter_id = path_to_id.get(resolved)
        if chapter_id:
            return f"[{label}](chapter:{chapter_id})"
        return label

    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
        link_replacement, text,
    )

    text = restore_fences(text, saved)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def main() -> None:
    categories, specs = build_chapters()
    path_to_id = {spec["source"]: spec["id"] for spec in specs}
    if len(path_to_id) != len(specs):
        raise SystemExit("duplicate chapter source path")

    records = []
    for spec in specs:
        source_rel = spec["source"]
        raw = (ROOT / source_rel).read_text(encoding="utf-8")
        content = preprocess_markdown(raw, source_rel, path_to_id)
        record = dict(spec)
        record["content"] = content
        record["char_count"] = len(content)
        record["blurb"] = make_blurb(content)
        records.append(record)

    # Keep category order and per-category ordering stable.
    category_rank = {item["id"]: rank for rank, item in enumerate(categories)}
    records.sort(key=lambda r: (category_rank[r["category"]], r["order"], r["id"]))

    data = {
        "schema": "bms-z-library-v1",
        "generated_from": "bms-book/book + docs/course + analog/docs",
        "categories": categories,
        "chapters": records,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    sizes = {}
    for record in records:
        sizes[record["category"]] = sizes.get(record["category"], 0) + 1
    print(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1024:.1f} KiB), {len(records)} chapters: {sizes}")


if __name__ == "__main__":
    main()
