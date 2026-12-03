from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOTS = (
    ROOT / "bms-book" / "book",
    ROOT / "bms-book" / "engineering",
    ROOT / "docs" / "book",
    ROOT / "docs" / "stages",
)
PLACEHOLDER = "该量"
GENERIC_SCENE = "现场：本页讨论的现象在实车上会出现读数异常或触发误动作，需要追到根因。"
OPEN_MARKER = "<!-- newcomer-defs -->"
CLOSE_MARKER = "<!-- /newcomer-defs -->"
FORBIDDEN_DEFINITION_LABELS = {
    "07-保护tick48.md": {"先自己判断"},
    "08-硬件失效与二次保护.md": {"释放 78.2 J"},
    "12-SOC三条路.md": {"2.4 个百分点", "最大误差 5.07 pp", "先自己判断", "对照", "预测"},
    "13-HPPC参数辨识.md": {"24.7%", "37 mΩ", "先自己判断"},
    "14-SOP与热.md": {"先自己判断"},
    "15-SOH的两张脸.md": {"1.80 Ah"},
    "17-无真值诊断.md": {"0.087"},
    "18-通信帧状态机.md": {"3", "先自己判断", "边界与反例"},
    "21-数据准备.md": {"写进数据卡", "判据", "给 AI", "给程序", "能", "行尾"},
    "24-BMS与AI.md": {"先自己判断"},
    "27-EKF的六个矩阵.md": {"56 拍"},
    "28-HPPC曲线解剖.md": {"17.5%", "先自己判断"},
    "29-帧状态机边界.md": {"3 次重同步", "先自己判断"},
    "30-热的一阶账本.md": {"先自己判断"},
    "32-高压安全与绝缘检测.md": {"先自己判断", "边界与反例"},
    "D02-动态等效模型.md": {"1.25 pp"},
    "D04-测量与误差传播.md": {"8.138 mV"},
    "D05-AFE与动态采样.md": {"14.73746 ms", "3.280 V"},
    "D20-实时固件与数据所有权.md": {"1.970 ms"},
}


def test_learning_sources_have_no_placeholder_or_duplicate_definition_blocks():
    failures = []
    for source_root in SOURCE_ROOTS:
        for path in sorted(source_root.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            opens = text.count(OPEN_MARKER)
            closes = text.count(CLOSE_MARKER)
            if PLACEHOLDER in text:
                failures.append(f"{path.relative_to(ROOT)}: unresolved {PLACEHOLDER!r}")
            if GENERIC_SCENE in text:
                failures.append(f"{path.relative_to(ROOT)}: unresolved generic scene template")
            if opens != closes or opens > 1:
                failures.append(
                    f"{path.relative_to(ROOT)}: definition blocks open={opens}, close={closes}"
                )
            blocks = re.findall(r"<!-- newcomer-defs -->\n(.*?)<!-- /newcomer-defs -->", text, re.S)
            for block in blocks:
                malformed = [
                    line.strip() for line in block.splitlines()
                    if line.strip() and not re.fullmatch(r"\*\*.+?\*\*(?:\s*[:：]\s*|\s+)\S.*", line.strip())
                ]
                if malformed:
                    failures.append(f"{path.relative_to(ROOT)}: malformed definition rows {malformed}")
                labels = re.findall(r"^\*\*(.*?)\*\*", block, re.M)
                duplicates = sorted({label for label in labels if labels.count(label) > 1})
                if duplicates:
                    failures.append(f"{path.relative_to(ROOT)}: duplicate definition labels {duplicates}")
                forbidden = FORBIDDEN_DEFINITION_LABELS.get(path.name, set())
                polluted = sorted(forbidden.intersection(labels))
                if polluted:
                    failures.append(f"{path.relative_to(ROOT)}: non-definition fragments {polluted}")
    assert not failures, "\n".join(failures)


def test_site_definition_blocks_match_canonical_book_sources():
    pattern = re.compile(r"<!-- newcomer-defs -->\n.*?\n<!-- /newcomer-defs -->", re.S)
    source_root = ROOT / "bms-book" / "book"
    site_root = ROOT / "docs" / "book"
    failures = []
    for source in sorted(source_root.glob("*.md")):
        site = site_root / source.name
        if not site.is_file():
            continue
        source_blocks = pattern.findall(source.read_text(encoding="utf-8"))
        site_blocks = pattern.findall(site.read_text(encoding="utf-8"))
        if source_blocks != site_blocks:
            failures.append(f"definition block differs: {source.name}")
    assert not failures, "\n".join(failures)
