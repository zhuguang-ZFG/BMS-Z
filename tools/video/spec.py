"""分镜（spec）的读、校验、派生。

系统总课放在 `specs/epNN-*.json`，单问题微课放在 `microcourses/*.json`；两者都是流水线
唯一的"编剧"文件：画面上出现哪张动画、旁白念什么、大字写什么，全在这里。时间轴不
由人估秒数——`--timeline` 拿旁白的**实测**时长回灌，compose 与 assemble 只认这份
时间轴，不各数一遍。

用法：
    python3 tools/video/spec.py --check ep02-recognize-bms
    python3 tools/video/spec.py --draft docs/stages/stage-1-认识BMS.md --no 2
    python3 tools/video/spec.py --timeline ep02-recognize-bms
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402
import motion_style  # noqa: E402

SPEC_DIR = Path(__file__).resolve().parent / "specs"
MICRO_SPEC_DIR = Path(__file__).resolve().parent / "microcourses"
LESSON_SPEC_DIR = Path(__file__).resolve().parent / "lessons"
REVISION_SPEC_DIR = Path(__file__).resolve().parent / "revisions"
# 机制动画已切到逐帧手绘序列：正文可能链 assets/<slug>.svg，也可能指向
# handraw/exports/<slug>.webp。两边都认，并统一归一到 "<slug>.svg"，因为分镜的
# beat 仍按动画文件名写（视频出片走 archive/ 里的几何源）。
ANIMATION_RE = re.compile(r"\((?:\.\./)?circuits/(?:assets|handraw/exports)/([^)#\s]+?)\.(?:svg|webp)")
HEAD_RE = re.compile(r"^(#{2,3})\s+(.*?)\s*$", re.M)
KOUJUE_RE = re.compile(r"^> \*\*口诀\*\*\s+(.+?)\s*$", re.M)
CHECK_RE = re.compile(r"^- \[ \]\s+(.+?)\s*$", re.M)

LAYOUTS = {"figure", "split", "card", "number", "checklist", "quiz", "lesson"}
# 与 bgm.py 的 DENSITY / SFX 同名同套：分镜里写错一个名字，混音时才发现就没法看了
BGM_TRACKS = {"tension", "neutral", "outro"}
SFX_NAMES = {"whoosh", "tick", "blip"}
MAX_ON_SCREEN = 4
# 横屏底带 208 px：两行结论加字幕刚好放下，第三行必压字幕（m04 实测帧 48 s）。
# 竖屏底带 590 px 放得下三行，但一条分镜同时出横竖两版，所以按横屏这条线卡。
MAX_ON_SCREEN_FIGURE = 2
MAX_LINES_PER_FIELD = 6
CAPTION_CHARS = 22
FACT_LEVELS = {"T1", "T2", "T3", "project", "demo"}
FACT_ID_RE = re.compile(r"F\d{2,}")
MICRO_VISUAL_SYSTEM = {
    "style_id": "FH-022",
    "style_name": "Notebook Margin Cartoon",
    "palette": ["C-06", "C-27", "C-29"],
}


def char_width(ch: str) -> float:
    """中日韩字算 1 格，ASCII 与标点算半格——按字符数断行会把 "123.8 s" 切成两半。"""
    return 1.0 if ord(ch) > 0x2E80 else 0.55


def is_token_char(ch: str) -> bool:
    """不可切的一个 token 成员：**ASCII** 字母数字，加上把它们粘起来的符号。只判 isalnum 的话
    `123.8 s` 会在小数点后切开，屏幕上出现「…但 123.」和「8 s 这个数…」两条字幕。
    但必须再加 isascii()：Python 的 str.isalnum() 对汉字也返回 True，整段中文会被当成一个
    不可切断的 token，token 保护循环把断点一路左移到第 1 个字符——实测
    `wrap_to_width("主动均衡是拿电感电容…", …, 864)` 折出「主」+「动均衡是…」这种行。
    selftest 的"纯中文长句首行不得短于 600 px"就是守这一条。"""
    return (ch.isascii() and ch.isalnum()) or ch in ".,%+-/"


def text_width(s: str) -> float:
    return sum(char_width(c) for c in s)


def split_captions(text: str, max_chars: float = CAPTION_CHARS) -> list[str]:
    """旁白 → 一条一条的字幕。整段 vo 直接烧在屏幕上是读不完的（一句 60 字很常见），
    所以按标点断、再按宽度合并，每条约 22 格——手机上一眼看完的长度。"""
    parts = re.split(r"(?<=[，。！？；：、,.!?;:])", text.strip())
    chunks: list[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        while text_width(p) > max_chars:
            cut = len(p)
            for i in range(1, len(p) + 1):
                if text_width(p[:i]) > max_chars:
                    cut = i - 1
                    break
            cut = max(cut, 1)
            # 数字串与英文单词不拦腰切。只判 isalnum 的话 `123.8 s` 会切成「123.」+「8 s」，
            # 所以小数点、百分号这类把它们粘起来的符号也算 token
            while 1 < cut < len(p) and is_token_char(p[cut - 1]) and is_token_char(p[cut]):
                cut -= 1
            chunks.append(p[:cut])
            p = p[cut:].lstrip()
        if chunks and text_width(chunks[-1]) + text_width(p) <= max_chars:
            chunks[-1] += p
        else:
            chunks.append(p)
    return chunks


def caption_windows(vo_dur: float, chunks: list[str]) -> list[tuple[float, float, str]]:
    """一条字幕占多长，按它的字数在整句里分摊——念得长的句子在屏上留得久。"""
    if not chunks:
        return []
    weights = [max(text_width(c), 1.0) for c in chunks]
    total = sum(weights)
    out, t = [], 0.0
    for c, wgt in zip(chunks, weights, strict=True):
        span = vo_dur * wgt / total
        out.append((t, t + span, c))
        t += span
    return out


def word_second(words: list[dict], index: int, duration: float) -> float:
    """Character offset to measured SAPI time; interpolate only inside one word."""
    for i, word in enumerate(words):
        start, end = word['index'], word['index'] + word['length']
        if index <= start:
            return float(word['second'])
        if index < end:
            following = words[i+1]['second'] if i+1 < len(words) else duration
            return word['second'] + (following-word['second'])*(index-start)/(end-start)
    return duration


def beat_captions(beat: dict) -> list[tuple[float, float, str]]:
    if 'caption_cues' in beat:
        return [tuple(c) for c in beat['caption_cues']]
    return caption_windows(beat['vo_dur'], split_captions(beat['vo']))


def measured_timing(beat: dict, rate: str, duration: float, engine: str = 'sapi') -> dict:
    key = common.voice_cache_key(beat['vo'], beat.get('voice','teacher'), rate, engine)
    wav = common.TTS / f'{key}.wav'
    data = common.load_json(wav.with_suffix('.timing.json'), {})
    if (not wav.exists() or data.get('text') != beat['vo']
            or data.get('timing_version') != (3 if engine == 'kokoro' else 2)
            or (engine == 'kokoro' and data.get('engine') != engine)
            or data.get('wav_sha256') != hashlib.sha256(wav.read_bytes()).hexdigest()
            or abs(data.get('seconds', -1)-duration) > .001):
        raise ValueError('Missing/stale measured speech timing; run speech_timing.py for this episode')
    words = data['words']
    chunks, starts, cursor = split_captions(beat['vo']), [], 0
    for chunk in chunks:
        index = beat['vo'].index(chunk, cursor)
        starts.append(word_second(words, index, duration))
        cursor = index + len(chunk)
    starts[0] = 0.
    ends = starts[1:] + [duration]
    if any(a >= b for a,b in zip(starts,ends, strict=False)):
        raise ValueError('Non-increasing measured caption times')
    cues = [[0., 0.]]
    for cue in beat.get('animation_cues', []):
        phrase = cue['phrase']
        if beat['vo'].count(phrase) != 1:
            raise ValueError(f'Animation phrase must be unique: {phrase}')
        at = word_second(words, beat['vo'].index(phrase), duration) + cue.get('offset',0.)
        source = float(cue['source_second'])
        if not cues[-1][0] < at < duration or source < cues[-1][1]:
            raise ValueError(f'Non-monotonic animation cue: {cue}')
        cues.append([round(at,6), source])
    if beat.get('animation_seconds'):
        end = float(beat['animation_seconds'])
        if end < cues[-1][1]:
            raise ValueError('Animation ends before last cue')
        cues.append([duration, end])
    effects=[]
    for cue in beat.get('effects', []):
        phrase=cue['phrase']
        if beat['vo'].count(phrase)!=1:
            raise ValueError(f'Effect phrase must be unique: {phrase}')
        at=word_second(words,beat['vo'].index(phrase),duration)+cue.get('offset',0.)
        if not 0 <= at < duration:
            raise ValueError(f'Effect outside narration: {cue}')
        effects.append({**cue,'second':round(at,6)})
    return {'caption_cues':list(zip(starts,ends,chunks, strict=False)),
            'effect_cues':effects,
            'clip_cues':cues if len(cues)>1 else [],
            'timing_source':data.get('timing_source','SAPI word events; reproduced PCM identical')}


def iter_stage_svgs(stage_doc: Path) -> list[str]:
    """该阶段正文引用的动画，按出现顺序去重——系列结构靠它，不手抄图名。"""
    seen: list[str] = []
    for name in ANIMATION_RE.findall(stage_doc.read_text(encoding="utf-8")):
        key = f"{name}.svg"
        if key not in seen:
            seen.append(key)
    return seen


def find_spec(slug: str) -> Path:
    roots = (SPEC_DIR, MICRO_SPEC_DIR, LESSON_SPEC_DIR, REVISION_SPEC_DIR)
    for root in roots:
        exact = root / f"{slug}.json"
        if exact.exists():
            return exact
    specs = sorted(
        p for root in roots for p in root.glob("*.json")
        if not p.name.endswith((".FACTS.json", ".CALCULATIONS.json"))
        and (root != LESSON_SPEC_DIR or p.name.startswith(('I-C', 'II-C')))
    )
    hits = [p for p in specs if p.stem.startswith(slug) or slug in p.stem]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise FileNotFoundError(
            f"找不到分镜：{slug}（总课与微课现有：{[p.stem for p in specs]}）"
        )
    raise ValueError(f"--episode {slug} 命中多个分镜，请写全：{[p.stem for p in hits]}")


def load_spec(slug: str) -> dict:
    source = json.loads(find_spec(slug).read_text(encoding="utf-8"))
    if source.get('kind') == 'chapter-lesson-authoring':
        from lesson_production import adapt
        return adapt(source)
    return source


def awaiting_lesson_content_review(source: dict) -> bool:
    return (source.get("kind") == "chapter-lesson-authoring"
            and not source.get("approval", {}).get("content", {}).get("confirmed"))


def beats(spec: dict):
    """(segment, beat, 全局序号) 的平铺迭代——所有下游模块都按这个顺序数格子。"""
    i = 0
    for seg in spec["segments"]:
        for beat in seg["beats"]:
            yield seg, beat, i
            i += 1


def beat_id(seg: dict, beat: dict, idx: int) -> str:
    return f"{seg['id']}-{idx:03d}"


def beat_layout(beat: dict, seg: dict) -> str:
    return beat.get("layout", seg.get("layout", "figure"))


def on_screen_lines(beat: dict, seg: dict) -> list[dict]:
    raw = beat.get("on_screen", seg.get("on_screen", []))
    out = []
    for item in raw:
        if isinstance(item, str):
            out.append({"t": item, "tone": ""})
        else:
            out.append({"t": item.get("t", ""), "tone": item.get("tone", "")})
    return out


ANIM_RE = re.compile(r"<(animate|animateMotion|animateTransform)\b[^>]*?/?>")


def anim_problems(svg_text: str, name: str) -> tuple[list[str], str]:
    """动效契约：运动/淡入淡出必须交代时间曲线。

    仓库的图全走 SMIL，Chromium 逐帧钉时间轴（`setCurrentTime`）渲染，所以「动画糙不糙」
    只取决于图里写没写缓动：2026-10-18 全库体检时 1600 个 animate 里 **keySplines = 0**，
    1433 个 linear、167 个 discrete——元素在「跳变」而不是「运动」，这就是观感粗糙的根。
    规则：非 discrete 的 animate 要么带 keySplines，要么显式 `data-ease="linear"`
    （时间轴上的匀速是**语义正确**的，例如点沿时间轴扫掠；这种要作者自己声明，不能靠默认）。
    另外给一句提示（不算错）：整张图 ≥6 个 animate 却一个位移/变换都没有＝纯透明度动效。
    """
    # 手帐注记层以 bms-* + aria-hidden 明确标为装饰，并有自己的可访问性、
    # reduced-motion 与结构指纹合同；技术动画门只检查剥掉装饰后的原图。
    svg_text = motion_style.strip_decorations(svg_text)
    bad: list[str] = []
    n_anim = n_ease = n_motion = 0
    for m in ANIM_RE.finditer(svg_text):
        tag = m.group(0)
        n_anim += 1
        attr_name = re.search(r'attributeName="([\w-]+)"', tag)
        is_motion = (tag.startswith("<animateMotion") or tag.startswith("<animateTransform")
                     or (attr_name and attr_name.group(1) in {
                         "transform", "cx", "cy", "x", "y", "x1", "y1", "x2", "y2", "d", "points",
                         "r", "width", "height", "stroke-width", "stroke-dashoffset", "stroke-dasharray"}))
        if is_motion:
            n_motion += 1
        if 'calcMode="discrete"' in tag:
            continue
        if "keySplines=" in tag or 'data-ease="linear"' in tag:
            n_ease += 1
        else:
            who = attr_name.group(1) if attr_name else tag.split()[0].lstrip("<")
            bad.append(f"{name}：<animate {who}> 没交代时间曲线（补 keySplines，或显式 data-ease=\"linear\"）")
    note = ""
    if n_anim >= 6 and n_motion == 0:
        note = f"{name}：{n_anim} 个 animate 全是透明度（没有一个位移/变换）——动效只剩闪进闪出，考虑加运动"
    return bad, note


def facts_problems(spec: dict) -> list[str]:
    """微课事实台账合同：每个 beat 指回一条可复核事实。"""
    if spec.get("kind", "series") not in {"microcourse", "chapter-lesson"}:
        return []

    problems: list[str] = []
    rel = spec.get("facts_file")
    if not isinstance(rel, str) or not rel.strip():
        return ["微课缺 facts_file：数字、边界与外部结论没有事实真源"]

    facts_path = common.ROOT / rel
    if not facts_path.is_file():
        return [f"facts_file 指向的文件不存在：{rel}"]
    try:
        ledger = json.loads(facts_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"事实台账无法读取：{rel}（{exc}）"]

    fact_slug = spec.get('revision', {}).get('base_slug', spec.get('slug'))
    if ledger.get("slug") != fact_slug:
        problems.append(
            f"事实台账 slug 与分镜不一致：{ledger.get('slug')} vs {spec.get('slug')}"
        )
    rows = ledger.get("facts")
    if not isinstance(rows, list) or not rows:
        return problems + [f"事实台账没有 facts：{rel}"]

    ids: set[str] = set()
    for index, fact in enumerate(rows, start=1):
        if not isinstance(fact, dict):
            problems.append(f"事实台账第 {index} 条不是对象")
            continue
        fact_id = fact.get("id")
        if not isinstance(fact_id, str) or not FACT_ID_RE.fullmatch(fact_id):
            problems.append(f"事实台账第 {index} 条 id 非法：{fact_id!r}（应为 F01 这类编号）")
            continue
        if fact_id in ids:
            problems.append(f"事实 ID 重复：{fact_id}")
        ids.add(fact_id)
        if not isinstance(fact.get("claim"), str) or not fact["claim"].strip():
            problems.append(f"{fact_id} 缺 claim")
        if fact.get("level") not in FACT_LEVELS:
            problems.append(f"{fact_id} 的 level 不认识：{fact.get('level')!r}")
        sources = fact.get("sources")
        if not isinstance(sources, list) or not sources:
            problems.append(f"{fact_id} 缺 sources")
            continue
        for source_index, source in enumerate(sources, start=1):
            if not isinstance(source, dict):
                problems.append(f"{fact_id} 的第 {source_index} 个来源不是对象")
                continue
            local = source.get("path")
            url = source.get("url")
            if bool(local) == bool(url):
                problems.append(f"{fact_id} 的第 {source_index} 个来源必须二选一写 path 或 url")
            if local:
                candidate = (common.ROOT / str(local)).resolve()
                if not candidate.is_relative_to(common.ROOT.resolve()):
                    problems.append(f"{fact_id} 的来源越出仓库：{local}")
                elif not candidate.is_file():
                    problems.append(f"{fact_id} 的本地来源不存在：{local}")
            if url and not re.match(r"https?://", str(url)):
                problems.append(f"{fact_id} 的 URL 不是 http(s)：{url}")
            if not str(source.get("locator", "")).strip():
                problems.append(f"{fact_id} 的第 {source_index} 个来源缺 locator")

    used: set[str] = set()
    for seg, beat, idx in beats(spec):
        bid = beat_id(seg, beat, idx)
        refs = beat.get("facts")
        if not isinstance(refs, list) or not refs:
            problems.append(f"{bid} 缺 facts：每个微课 beat 都要指回事实台账")
            continue
        for fact_id in refs:
            if fact_id not in ids:
                problems.append(f"{bid} 引用了不存在的事实：{fact_id}")
            else:
                used.add(fact_id)
    for fact_id in sorted(ids - used):
        problems.append(f"事实 {fact_id} 没有被任何 beat 使用")
    return problems


def visual_system_problems(spec: dict) -> list[str]:
    """微课统一使用已选定的课本边角手绘系统，避免每期换一套皮肤。"""
    if spec.get("kind", "series") not in {"microcourse", "chapter-lesson"}:
        return []
    visual = spec.get("visual_system")
    if not isinstance(visual, dict):
        return ["微课缺 visual_system：画风、主题色与技术语义没有导演真源"]
    problems: list[str] = []
    for key, expected in MICRO_VISUAL_SYSTEM.items():
        if visual.get(key) != expected:
            problems.append(
                f"visual_system.{key} 应为 {expected!r}，实际 {visual.get(key)!r}"
            )
    if not isinstance(visual.get("direction"), str) or not visual["direction"].strip():
        problems.append("visual_system.direction 为空")
    return problems


def band_limit_problems(bid: str, layout: str, n_lines: int) -> list[str]:
    """figure 布局的大字结论行数门：横屏底带三行会压字幕。"""
    if layout == "figure" and n_lines > MAX_ON_SCREEN_FIGURE:
        return [f"{bid} 是 figure 布局但 on_screen 有 {n_lines} 条，最多 {MAX_ON_SCREEN_FIGURE}"
                "（横屏底带三行会压字幕，把结论并成两行）"]
    return []


def learning_target(spec: dict) -> dict | None:
    """Resolve one microcourse's learning promise against the curriculum source."""
    if spec.get("kind", "series") != "microcourse":
        return None
    for field in ("kp_id", "ladder_level", "through_input", "retrieve_task"):
        value = spec.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"微课 {field} 必须是非空字符串")
    curriculum = json.loads((common.ROOT / "curriculum/concepts.json").read_text(encoding="utf-8"))
    concept = next((row for row in curriculum["concepts"] if row["id"] == spec["kp_id"]), None)
    if concept is None or concept["status"] != "active":
        raise ValueError(f"微课 kp_id 不存在或未就绪：{spec['kp_id']}")
    level = spec["ladder_level"]
    if level not in concept.get("ladder", {}) or level > concept["bloom_ceiling"]:
        raise ValueError(f"微课 ladder_level 超出 {concept['id']} 的兑现范围：{level}")
    site_source = (common.ROOT / "docs/.vitepress/base.ts").read_text(encoding="utf-8")
    origin = re.search(r"export const SITE_ORIGIN = '([^']+)'", site_source)
    base = re.search(r"export const BASE = '([^']+)'", site_source)
    if origin is None or base is None:
        raise ValueError("base.ts 缺少 SITE_ORIGIN / BASE 发布地址")
    return {
        "kp_id": concept["id"], "title": concept["title"], "level": level,
        "url": f"{origin[1]}{base[1]}核心问题地图.html#kp-{concept['id']}-{level.lower()}",
        "entry_path": concept["ladder"][level]["entry_path"],
        "through_input": spec["through_input"], "retrieve_task": spec["retrieve_task"],
    }


def check(slug: str) -> list[str]:
    problems: list[str] = []
    path = find_spec(slug)
    source = json.loads(path.read_text(encoding="utf-8"))
    if awaiting_lesson_content_review(source):
        from lesson_review import validate

        if source.get("slug") != path.stem:
            problems.append(f"slug 与文件名不一致：{source.get('slug')} vs {path.stem}")
        try:
            validate(source)
        except (ValueError, OSError, KeyError) as exc:
            problems.append(f"内容审阅校验失败：{exc}")
        return problems + facts_problems({**source, "kind": "chapter-lesson"})
    spec = load_spec(slug)
    kind = spec.get("kind", "series")
    if kind not in {"series", "microcourse", "chapter-lesson"}:
        problems.append(f"kind 不认识：{kind!r}（可选 series / microcourse / chapter-lesson）")
    for key in ("slug", "no", "series", "title", "stage_doc", "segments"):
        if key not in spec:
            problems.append(f"{common.rel(path)} 缺字段 {key}")
    doc = common.ROOT / spec.get("stage_doc", "")
    if not spec.get("stage_doc") or not doc.exists():
        problems.append(f"stage_doc 指向的文件不存在：{spec.get('stage_doc')}")
    if spec.get("slug") != path.stem:
        problems.append(f"slug 与文件名不一致：{spec.get('slug')} vs {path.stem}")
    problems += facts_problems(spec)
    problems += visual_system_problems(spec)
    try:
        learning_target(spec)
    except ValueError as exc:
        problems.append(str(exc))

    used: list[str] = []
    for seg in spec.get("segments", []):
        if not seg.get("id") or not seg.get("title"):
            problems.append(f"段缺 id/title：{seg.get('id') or seg}")
        if not seg.get("beats"):
            problems.append(f"段 {seg.get('id')} 没有 beat")
        for i, beat in enumerate(seg.get("beats", [])):
            bid = f"{seg.get('id')}#{i}"
            vo = beat.get("vo", "")
            if not vo.strip():
                problems.append(f"{bid} 的 vo 为空——全系列旁白驱动，静默 beat 要显式写 silence")
            if len(vo) > 260:
                problems.append(f"{bid} 的 vo 有 {len(vo)} 字，超过一条字幕上限，拆 beat")
            valid_voices = common.VOICE_NAMES
            if spec.get('speech_timing') == 'kokoro':
                import kokoro_voice
                valid_voices = kokoro_voice.VOICES
            if beat.get("voice", "teacher") not in valid_voices:
                problems.append(f"{bid} 的 voice 不认识：{beat.get('voice')}")
            layout = beat_layout(beat, seg)
            if layout not in LAYOUTS:
                problems.append(f"{bid} 的 layout 不认识：{layout}（可选 {sorted(LAYOUTS)}）")
            if layout == 'lesson' and (kind != 'chapter-lesson' or not beat.get('lesson')):
                problems.append(f'{bid} lesson布局缺少逐章分镜数据')
            svg = beat.get("svg", seg.get("svg"))
            if layout in {"figure", "split"}:
                if not svg:
                    problems.append(f"{bid} 用 {layout} 布局但没给 svg")
                else:
                    used.append(svg)
                    try:
                        common.svg_source(svg)
                    except FileNotFoundError:
                        problems.append(
                            f"{bid} 的动画文件不存在：docs/circuits/assets/{svg}"
                            f"（assets/archive/ 也没有）")
            lines = on_screen_lines(beat, seg)
            if len(lines) > MAX_ON_SCREEN:
                problems.append(f"{bid} 的 on_screen 有 {len(lines)} 条，最多 {MAX_ON_SCREEN}")
            problems += band_limit_problems(bid, layout, len(lines))
            for ln in lines:
                if ln["tone"] not in common.TONES:
                    problems.append(f"{bid} 的 tone 不认识：{ln['tone']}")
                if len(ln["t"]) > 46:
                    problems.append(f"{bid} 的大字过长（{len(ln['t'])} 字）：{ln['t'][:24]}…")
            if layout == "number" and not beat.get("big"):
                problems.append(f"{bid} 是 number 布局但没给 big")
            if layout == "quiz":
                if not beat.get("question"):
                    problems.append(f"{bid} 是 quiz 布局但没给 question")
                opts = beat.get("options", [])
                if not 2 <= len(opts) <= 4:
                    problems.append(f"{bid} 的 options 有 {len(opts)} 个，选择题要 2–4 个")
            if layout == "checklist":
                n = int(beat.get("ticks", 0))
                if not 0 <= n <= len(spec.get("checklist", [])):
                    problems.append(f"{bid} 的 ticks={n}，超出验收清单的 {len(spec.get('checklist', []))} 条")
            if beat.get("sfx") and beat["sfx"] not in SFX_NAMES:
                problems.append(f"{bid} 的 sfx 不认识：{beat['sfx']}（可选 {sorted(SFX_NAMES)}）")
            for name in (beat.get("bgm"), seg.get("bgm")):
                if name and name not in BGM_TRACKS:
                    problems.append(f"{bid} 的 bgm 不认识：{name}（可选 {sorted(BGM_TRACKS)}）")
    unknown = [u for u in used if u not in iter_stage_svgs(doc)] if doc.exists() else []
    for u in set(unknown):
        problems.append(f"动画 {u} 不在 {doc.name} 的引用清单里（别从别的阶段串图）")
    for svg in sorted(set(used)):
        try:
            p = common.svg_source(svg)
        except FileNotFoundError:
            continue
        bad_anim, note = anim_problems(p.read_text(encoding="utf-8"), svg)
        problems += bad_anim
        if note:
            print("  … ", note)
    if doc.exists() and kind == "series":
        refs = iter_stage_svgs(doc)
        missing = [r for r in refs if r not in used]
        if missing:
            problems.append(f"该阶段引用的动画有 {len(missing)} 张没进分镜：{missing}")
    if not spec.get("checklist"):
        problems.append("缺 checklist：集尾的真·验收没有内容可打勾")
    return problems


def draft(stage_doc: Path, no: int) -> dict:
    """从阶段文档抽出骨架：图按正文出现顺序排，段标题取 ## / ###，口诀与验收照搬。
    生成的 vo 是占位，必须逐条重写——念文档原句会像念 PPT。"""
    text = stage_doc.read_text(encoding="utf-8")
    heads = [h[1].strip() for h in HEAD_RE.findall(text) if h[1].strip() != "本页目录"]
    svgs = iter_stage_svgs(stage_doc)
    koujue = KOUJUE_RE.findall(text)
    checklist = [c.strip() for c in CHECK_RE.findall(text)]
    segments = []
    for i, svg in enumerate(svgs):
        title = heads[i] if i < len(heads) else f"第 {i + 1} 段"
        segments.append({
            "id": f"s{i + 1:02d}",
            "title": title,
            "svg": svg,
            "layout": "figure",
            "beats": [{
                "vo": f"（占位，待写）讲 {svg.removesuffix('.svg')}：{title}",
                "on_screen": [{"t": title, "tone": "hi"}],
            }],
        })
    if koujue:
        segments.append({
            "id": "sk",
            "title": "本集口诀",
            "layout": "card",
            "beats": [{"vo": f"（占位，待写）念口诀：{k}", "svg": None, "layout": "card",
                       "on_screen": [{"t": k, "tone": "gold"}]} for k in koujue[:4]],
        })
    return {
        "slug": f"ep{no:02d}-draft",
        "no": no,
        "series": "BMS 从入门到精通",
        "title": stage_doc.stem.split("-", 2)[-1],
        "stage_doc": common.rel(stage_doc),
        "bgm": "neutral",
        "segments": segments,
        "checklist": checklist[:5],
        "cta": "每集末尾都有可勾选的验收清单",
        "depth": {
            "one_liner": "",
            "numbers": [],
            "myths": [],
        },
        "_note": "骨架由 spec.py --draft 生成；vo 与 on_screen 必须人工重写后才可出片",
    }


def clip_plan(spec: dict) -> dict[str, dict[str, dict[str, list[int]]]]:
    """这一集需要哪些 clip：`画幅 → 图名 → 布局 → [x, y, w, h]`，也就是按 viewBox 缩进图区后
    居中放置的实际像素位置。位置在这里算一次，是为了 capture 与 compose 不会各自算出两个不同的
    居中坐标——差 2 px 就是图歪。

    键里有布局：同一张图在这一集里既可能铺满（figure）也可能只占半栏（split），两种布局的图区
    不一样大。只按图名收的话，第二个布局会静悄悄复用第一个的帧，竖屏里半张图被拉横。
    只看图、布局与画幅，不碰时长——捕获不必等配音，这两件事各跑各的。"""
    rects: dict[str, dict[str, dict[str, list[int]]]] = {}
    for aspect, g in common.ASPECTS.items():
        by_svg: dict[str, dict[str, list[int]]] = {}
        for seg, beat, _ in beats(spec):
            layout = beat_layout(beat, seg)
            svg = beat.get("svg", seg.get("svg")) if layout in {"figure", "split"} else None
            if svg:
                by_svg.setdefault(svg, {})[layout] = [
                    int(v) for v in g.figure_rect(layout, common.svg_ratio(common.svg_source(svg)))]
        rects[aspect] = by_svg
    return rects


def timeline_series_line(spec: dict) -> str:
    """顶栏系列身份：微课优先使用分镜里的独立系列声明。"""
    explicit = str(spec.get("body_series_line", "")).strip()
    if explicit:
        return explicit.split("；", 1)[0].rstrip("。")
    return f"{spec.get('series', 'BMS 从入门到精通')} · 第 {spec['no']} 集"


def preview_beat(timeline_data: dict, index: int) -> dict:
    """返回 0 起始的预览 beat，越界时给出可操作范围。"""
    count = len(timeline_data["beats"])
    if not 0 <= index < count:
        raise ValueError(
            f"--preview 索引 {index} 越界；本集共 {count} 个 beat，可用范围 0–{count - 1}"
        )
    return timeline_data["beats"][index]


def timeline(slug: str, durations: dict[str, float] | None = None) -> dict:
    """旁白实测时长 → 最终时间轴。缺时长就直接报错，不用估计数把后面全蒙一遍。"""
    spec = load_spec(slug)
    if durations is None:
        p = common.EPISODES / spec["slug"] / "durations.json"
        durations = common.load_json(p)
        if durations is None:
            raise FileNotFoundError(f"还没有旁白时长表：先跑 narrate.py --episode {slug}")
    entries = []
    t = 0.0
    for seg, beat, idx in beats(spec):
        bid = beat_id(seg, beat, idx)
        vo_dur = durations.get(bid)
        if vo_dur is None:
            raise KeyError(f"时间轴缺少 {bid} 的实测时长（narrate 是否漏了这一段？）")
        gap = float(beat.get("gap", 0.30))
        hold = float(beat.get("hold", 0.0))
        dur = round(vo_dur + gap + hold, 4)
        layout = beat_layout(beat, seg)
        svg = beat.get("svg", seg.get("svg")) if layout in {"figure", "split"} else None
        entries.append({
            "id": bid,
            "seg": seg["id"],
            "seg_title": seg["title"],
            "title": beat.get("title", seg["title"]),
            "vo": beat["vo"],
            "voice": beat.get("voice", "teacher"),
            "rate": beat.get("rate", spec.get("rate", "+6%")),
            "bgm": beat.get("bgm", seg.get("bgm", spec.get("bgm", "neutral"))),
            "svg": svg,
            "layout": layout,
            "big": beat.get("big"),
            "ticks": int(beat.get("ticks", 0)),
            "question": beat.get("question", ""),
            "options": list(beat.get("options", [])),
            "sfx": beat.get("sfx"),
            "facts": list(beat.get("facts", [])),
            "on_screen": on_screen_lines(beat, seg),
            "vo_dur": round(vo_dur, 4),
            "gap": gap,
            "hold": hold,
            "start": round(t, 4),
            "end": round(t + dur, 4),
            "dur": dur,
        })
        if beat.get('lesson'):
            entries[-1]['lesson'] = beat['lesson']
        if 'voice_gain_db' in beat:
            entries[-1]['voice_gain_db'] = beat['voice_gain_db']
        if beat.get('pen_drawing'):
            entries[-1]['pen_drawing'] = beat['pen_drawing']
        if spec.get('speech_timing') in {'sapi', 'kokoro'}:
            entries[-1].update(measured_timing(
                beat, beat.get('rate',spec.get('rate','+6%')),vo_dur, spec['speech_timing']))
        t += dur
    out = {
        "slug": spec["slug"],
        "no": spec["no"],
        "series_line": timeline_series_line(spec),
        "title": spec["title"],
        "facts_file": spec.get("facts_file"),
        "visual_system": spec.get("visual_system", {}),
        "motion_profile": spec.get("motion_profile"),
        "sound_design": spec.get("sound_design"),
        "fps": common.FPS,
        "duration": round(t, 4),
        "beats": entries,
        "checklist": spec.get("checklist", []),
        "cta": spec.get("cta", ""),
    }
    plan = clip_plan(spec)
    out["rects_by_aspect"] = plan
    # 每个画幅实际要落几个 clip 文件：同一张图的两个布局可能缩成同一个尺寸，那种共用一份帧
    out["clip_files"] = {
        a: sorted({(svg, r[2], r[3]) for svg,by_layout in rects.items() for r in by_layout.values()})
        for a, rects in plan.items()}
    return out


def srt(tl: dict) -> str:
    def stamp(sec: float) -> str:
        ms = int(round(sec * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    blocks, n = [], 0
    for e in tl["beats"]:
        for a, b, text in beat_captions(e):
            n += 1
            blocks.append(f"{n}\n{stamp(e['start'] + a)} --> {stamp(e['start'] + b)}\n{text}\n")
    return "\n".join(blocks)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    common.ensure_dirs()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", metavar="EPISODE")
    ap.add_argument("--timeline", metavar="EPISODE")
    ap.add_argument("--draft", type=Path)
    ap.add_argument("--no", type=int, default=1)
    ap.add_argument("--write", action="store_true", help="时间轴写入分镜目录旁边（默认只打摘要）")
    a = ap.parse_args()

    if a.draft:
        print(json.dumps(draft(a.draft, a.no), ensure_ascii=False, indent=2))
        return 0
    if a.check:
        problems = check(a.check)
        path = find_spec(a.check)
        source = json.loads(path.read_text(encoding="utf-8"))
        review_only = awaiting_lesson_content_review(source)
        spec = source if review_only else load_spec(a.check)
        nb = sum(len(s["beats"]) for s in spec["segments"])
        print(f"分镜 {common.rel(path)}：{spec.get('kind', 'series')} / "
              f"{len(spec['segments'])} 段 / {nb} 个 beat / "
              f"{len(spec.get('checklist', []))} 条验收")
        if review_only:
            print("  仅检查内容审阅稿，尚未进入出片。")
        for p in problems:
            print(f"  PROBLEM {p}")
        print("ok" if not problems else f"FAIL：{len(problems)} 条")
        return 0 if not problems else 1
    if a.timeline:
        spec = load_spec(a.timeline)
        tl = timeline(a.timeline)
        svgs = len(tl["rects_by_aspect"]["16x9"])
        print(f"时间轴 {spec['slug']}：{len(tl['beats'])} beat / 总长 {tl['duration']:.1f} s "
              f"（{tl['duration'] / 60:.1f} min）/ 用到 {svgs} 张动画")
        frames = sum(int(round(e["dur"] * common.FPS)) for e in tl["beats"] if e["svg"])
        for aspect, files in tl["clip_files"].items():
            print(f"  {aspect}: {len(files)} 个 clip，图帧共约 {frames} 帧要合成")
        if a.write:
            p = common.EPISODES / spec["slug"] / "timeline.json"
            common.save_json(p, tl)
            sp = common.EPISODES / spec["slug"] / "episode.srt"
            sp.write_text(srt(tl), encoding="utf-8")
            print(f"  写入 {common.rel(p)} 与 {common.rel(sp)}")
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
