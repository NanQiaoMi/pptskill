#!/usr/bin/env python3
"""Stage ②b content analysis: build and check ``content_map.json``.

The content map records *what kind of content* the source material contains
before anyone decides pages, layouts or styles:

* every semantic unit (sentence, list, table, quote) with its exact source
  line range and a verbatim excerpt;
* its content **shape** (quantity / trend / comparison / sequence / parallel /
  quote / causal / definition / claim ...), **weight** (core / support /
  detail) and **emotion**;
* every number with its original spelling, so later stages can trace facts;
* which ``brief.must_keep`` items each unit carries.

Subcommands
-----------
``prepass <deck>``   deterministic draft from ``sources/*.md`` (status=draft)
``validate <deck>``  schema + verbatim excerpt/number checks + outline references
``summary <deck>``   Markdown digest shown next to outline.md at Gate G1

The prepass is rule-based and intentionally conservative; the agent reviews
shape / weight / emotion / thesis / tone, then sets ``status`` to ``reviewed``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

CONTENT_MAP_NAME = "content_map.json"
SUMMARY_NAME = "content_map.md"
THESIS_MAX_UNITS = 30

# --------------------------------------------------------------------- numbers

_UNITS = (
    "个百分点", "万平方米", "平方米", "万元", "亿元", "万人", "万单", "小时", "分钟", "分贝", "个月",
    "%", "％", "倍", "万", "亿", "元", "秒", "天", "周", "月", "年", "家", "人", "名", "次", "单",
    "件", "杯", "条", "座", "款", "克", "项", "个", "分", "层", "步", "点",
)
_UNIT_RE = "|".join(re.escape(u) for u in _UNITS)
_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(?P<sign>[+\-−]?)(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<frac>\d+))?"
    r"(?:\s?(?P<unit>" + _UNIT_RE + r"))?"
)
_CJK_RUN_RE = re.compile(r"[㐀-䶿一-鿿]+")
_CJK_RE = re.compile(r"[㐀-䶿一-鿿]")


def normalize_value(integer: str, fraction: str | None, sign: str = "") -> str:
    integer = integer.replace(",", "").lstrip("0") or "0"
    fraction = (fraction or "").rstrip("0")
    value = f"{integer}.{fraction}" if fraction else integer
    return f"-{value}" if sign in ("-", "−") and value != "0" else value


def extract_numbers(text: str) -> list[dict[str, str]]:
    """Return significant numbers with their raw spelling, value, unit and clause."""
    found: list[dict[str, str]] = []
    for match in _NUMBER_RE.finditer(text):
        integer, frac, unit = match.group("int"), match.group("frac"), match.group("unit") or ""
        digits = integer.replace(",", "")
        if not frac and not unit:
            if len(digits) == 2 and digits.startswith("0"):
                continue  # zero-padded ordinal (01, 02)
            if len(digits) == 1:
                continue  # bare single digit: list index or prose
        start, end = match.span()
        if not frac and text[:start].rstrip().endswith("第"):
            continue  # ordinal: 第 3 步 / 第 2 季度
        clause_start = max(text.rfind(ch, 0, start) for ch in "，。；;、\n") + 1
        clause_ends = [i for i in (text.find(ch, end) for ch in "，。；;、\n") if i != -1]
        clause_end = min(clause_ends) if clause_ends else len(text)
        context = text[clause_start:clause_end].strip()
        found.append(
            {
                "raw": match.group(0).strip(),
                "value": normalize_value(integer, frac, match.group("sign")),
                "unit": unit,
                "context": context[:40],
            }
        )
    return found


# ------------------------------------------------------------------ text utils


def strip_markdown(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return text.strip()


def _squash(text: str) -> str:
    """Normalize for verbatim containment checks (markdown, pipes, whitespace)."""
    text = strip_markdown(text)
    text = re.sub(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-*:?\s*$", "", text, flags=re.MULTILINE)  # table rule rows
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)、]|>)\s+", "", text, flags=re.MULTILINE)
    return re.sub(r"[\s|]+", "", text)


def bigrams(text: str) -> set[str]:
    grams: set[str] = set()
    for run in _CJK_RUN_RE.findall(text):
        grams.update(a + b for a, b in zip(run, run[1:]))
    grams.update(w.lower() for w in re.findall(r"[A-Za-z]{2,}", text))
    return grams


def cjk_units(text: str) -> float:
    cjk = len(_CJK_RE.findall(text))
    rest = _CJK_RE.sub(" ", text)
    latin = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9.,%'’\-]*", rest))
    return cjk + 1.5 * latin


# ----------------------------------------------------------------- classifiers

_QUOTE_RE = re.compile(r"[“\"「]([^”\"」]{8,})[”\"」]")
_SPEECH_RE = re.compile(r"(说|回忆|表示|提到|指出|写道|问)[：:，,]?\s*[“\"「]|[：:]\s*[“\"「]")
_TREND_RE = re.compile(r"(从|由)[^，。；]{0,24}(降到|降至|升到|升至|提升到|提升至|增长到|增至|跌到|涨到|变成|拉回)|→|->")
_COMPARE_RE = re.compile(
    r"相比|对比|比[^，。；]{0,10}(高|低|多|少|轻|重|快|慢|长|短)|高于|低于|多于|少于|不到[^，。；]{0,16}一半"
    r"|改造前|改造后|之前|之后|而不是|vs|VS|胜过|优于|不如|[^然]而[^且已]"
)
_CAUSAL_RE = re.compile(r"因为|由于|导致|原因|源于|所以|因此|得益于|带动|造成|引起|根源|理由")
_DEFINITION_RE = re.compile(r"^[^，。,：:]{1,16}(?<!不)(是|指|即|就是)[^否]")
_ORDINAL_RE = re.compile(r"^(第[一二三四五六七八九十]+[，、：:,]|首先|其次|再次|然后[，,]|最后[，,]|[一二三四五六七八九十]、)")
_PROCESS_HINT_RE = re.compile(r"步|流程|方法|路径|阶段|节奏|怎么做|如何|操作")
_PARALLEL_HINT_RE = re.compile(r"特征|特点|原因|根源|方面|问题|支柱|能力|红线|错误|行动|原则")

_WARNING_RE = re.compile(r"低于|下降|下滑|亏损|事故|投诉|错误|最低|流失|风险|红线|回滚|终止|掉了|腰斩|不足|偏低|失血|返工|消耗")
_TENSION_RE = re.compile(r"问题|痛|难|救火|断档|打断|噪声|吵|怀疑|消灭|过头|代价|敌人")
_RELIEF_RE = re.compile(r"解决|改善|降到|降至|缩短|续约|反而|节省|减亏|上岗|下降了")
_ASPIRATION_RE = re.compile(r"目标|计划|将|希望|愿|下一步|未来|开始|建议|应该|可以")
_CORE_SECTION_RE = re.compile(r"结论|摘要|总结|核心|主张|结果|一个数字|一句话")


def classify_shape(text: str) -> str:
    plain = strip_markdown(text)
    numbers = extract_numbers(plain)
    if _QUOTE_RE.search(plain) and (_SPEECH_RE.search(plain) or plain.lstrip().startswith(("“", '"', "「"))):
        return "quote"
    if _TREND_RE.search(plain) and len(numbers) >= 2:
        return "trend"
    if _COMPARE_RE.search(plain) and (numbers or len(plain) < 80):
        return "comparison"
    if _CAUSAL_RE.search(plain):
        return "causal"
    if numbers:
        return "quantity"
    if _DEFINITION_RE.search(plain):
        return "definition"
    return "claim"


def classify_emotion(text: str) -> str:
    plain = strip_markdown(text)
    if _WARNING_RE.search(plain):
        return "warning"
    if _TENSION_RE.search(plain):
        return "tension"
    if _RELIEF_RE.search(plain):
        return "relief"
    if _ASPIRATION_RE.search(plain):
        return "aspiration"
    return "neutral"


# --------------------------------------------------------------------- parsing


@dataclass
class Block:
    kind: str  # sentence | list | table | quote-block
    start: int
    end: int
    text: str
    section: str
    items: list[str] = field(default_factory=list)
    ordered: bool = False
    lead: str = ""


_LIST_RE = re.compile(r"^(?P<indent>\s*)(?P<marker>[-*+]|\d+[.)、])\s+(?P<body>.+)$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_SENTENCE_RE = re.compile(r"[^。！？!?]+[。！？!?”\"」]*")


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE_RE.findall(text) if p.strip()]
    merged: list[str] = []
    for part in parts:
        if merged and (cjk_units(merged[-1]) < 12 or re.match(r"^[”\"」]", part)):
            merged[-1] = merged[-1] + part
        else:
            merged.append(part)
    return merged


def parse_blocks(text: str) -> list[Block]:
    lines = text.splitlines()
    blocks: list[Block] = []
    headings: dict[int, str] = {}
    i = 0

    def section() -> str:
        return " / ".join(headings[k] for k in sorted(headings))

    previous_text = ""
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            for key in [k for k in headings if k >= level]:
                del headings[key]
            headings[level] = strip_markdown(heading.group(2))
            previous_text = headings[level]
            i += 1
            continue
        if line.startswith("|"):
            start = i
            rows: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(" | ".join(strip_markdown(c) for c in cells))
                i += 1
            blocks.append(Block("table", start + 1, i, "\n".join(rows), section(), items=rows, lead=previous_text))
            continue
        if line.startswith(">"):
            start = i
            parts = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                parts.append(lines[i].strip().lstrip(">").strip())
                i += 1
            body = " ".join(p for p in parts if p)
            if body:
                blocks.append(Block("quote-block", start + 1, i, body, section()))
            continue
        list_match = _LIST_RE.match(raw)
        if list_match:
            base_indent = len(list_match.group("indent"))
            groups: dict[int, list[tuple[int, str, bool]]] = {}
            order: list[int] = []
            lead = previous_text
            while i < len(lines):
                match = _LIST_RE.match(lines[i])
                if not match:
                    if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) > base_indent and groups:
                        # continuation line of the previous item
                        indent = max(groups)
                        line_no, body, ordered = groups[indent][-1]
                        groups[indent][-1] = (line_no, body + lines[i].strip(), ordered)
                        i += 1
                        continue
                    break
                indent = len(match.group("indent"))
                if indent not in groups:
                    groups[indent] = []
                    order.append(indent)
                groups[indent].append((i + 1, match.group("body").strip(), match.group("marker")[0].isdigit()))
                i += 1
            for indent in order:
                items = groups[indent]
                bodies = [strip_markdown(b) for _, b, _ in items]
                ordered = any(o for _, _, o in items)
                avg = sum(cjk_units(b) for b in bodies) / len(bodies)
                start, end = items[0][0], items[-1][0]
                group_lead = lead if indent == base_indent else _nearest_parent(groups, order, indent, items[0][0]) or lead
                if 2 <= len(items) <= 6 and avg <= 80:
                    blocks.append(
                        Block("list", start, end, "\n".join(bodies), section(), items=bodies, ordered=ordered, lead=group_lead)
                    )
                else:
                    for line_no, body, _ in items:
                        blocks.append(Block("sentence", line_no, line_no, strip_markdown(body), section()))
            continue
        # paragraph
        start = i
        para: list[str] = []
        while i < len(lines) and lines[i].strip() and not (
            _HEADING_RE.match(lines[i].strip())
            or lines[i].strip().startswith(("|", ">"))
            or _LIST_RE.match(lines[i])
        ):
            para.append(lines[i].strip())
            i += 1
        paragraph = " ".join(para)
        if _ORDINAL_RE.match(paragraph):
            # an enumerated paragraph ("第一，…") stays whole so it can join its siblings
            blocks.append(Block("sentence", start + 1, i, paragraph, section(), lead=previous_text))
        else:
            for sentence in _split_sentences(paragraph):
                blocks.append(Block("sentence", start + 1, i, sentence, section()))
        previous_text = paragraph
    return _merge_ordinal_paragraphs(blocks)


def _nearest_parent(groups: dict[int, list[tuple[int, str, bool]]], order: list[int], indent: int, line_no: int) -> str:
    parents = [ind for ind in order if ind < indent]
    best = ""
    for ind in parents:
        for ln, body, _ in groups[ind]:
            if ln < line_no:
                best = strip_markdown(body)
    return best


def _merge_ordinal_paragraphs(blocks: list[Block]) -> list[Block]:
    """Merge '第一，… / 第二，… / 第三，…' paragraphs into one list block."""
    merged: list[Block] = []
    i = 0
    while i < len(blocks):
        block = blocks[i]
        if block.kind == "sentence" and _ORDINAL_RE.match(block.text):
            run = [block]
            j = i + 1
            while j < len(blocks) and blocks[j].kind == "sentence" and _ORDINAL_RE.match(blocks[j].text) and blocks[j].section == block.section:
                run.append(blocks[j])
                j += 1
            if len(run) >= 2:
                lead = merged[-1].text if merged else block.lead
                merged.append(
                    Block("list", run[0].start, run[-1].end, "\n".join(b.text for b in run), block.section,
                          items=[b.text for b in run], ordered=True, lead=lead)
                )
                i = j
                continue
        merged.append(block)
        i += 1
    return merged


def _block_shape(block: Block) -> str:
    if block.kind == "table":
        header = block.items[0] if block.items else ""
        if re.search(r"前|后|对比|vs|VS|before|after", header, re.I):
            return "comparison"
        return "hierarchy"
    if block.kind == "list":
        context = f"{block.section} {block.lead}"
        if block.ordered or any(_ORDINAL_RE.match(item) for item in block.items):
            if _PARALLEL_HINT_RE.search(context) and not _PROCESS_HINT_RE.search(context):
                return "parallel"
            return "process" if _PROCESS_HINT_RE.search(context) else "sequence"
        return "parallel"
    if block.kind == "quote-block":
        return "quote" if _QUOTE_RE.search(block.text) else "claim"
    return classify_shape(block.text)


def _block_weight(block: Block, raw_lines: list[str]) -> str:
    raw = "\n".join(raw_lines[block.start - 1 : block.end])
    if "**" in raw or _CORE_SECTION_RE.search(block.section):
        return "core"
    if block.kind == "quote-block":
        return "detail"
    if block.kind in ("table", "list"):
        return "support"
    if cjk_units(block.text) < 15 or re.match(r"^[^，。：:]{1,8}[：:]", block.text):
        return "detail"
    return "support"


# ----------------------------------------------------------------- must_keep


def map_must_keep(units: list[dict[str, Any]], must_keep: list[str]) -> dict[int, list[str]]:
    """Attach brief.must_keep indexes to the units that carry them."""
    mapping: dict[int, list[str]] = {}
    for index, item in enumerate(must_keep):
        # "核心观点：…" / "四项待办及负责人：…" — the label is ours, not the source's
        item = re.sub(r"^[^：:，。]{1,10}[：:]\s*", "", item)
        item_numbers = {n["value"] for n in extract_numbers(item)}
        item_grams = bigrams(item)
        scored: list[tuple[float, dict[str, Any]]] = []
        for unit in units:
            text = " ".join([unit.get("_lead", ""), unit["excerpt"], *unit.get("items", [])])
            unit_numbers = {n["value"] for n in unit["numbers"]}
            gram_overlap = len(item_grams & bigrams(text)) / len(item_grams) if item_grams else 0.0
            number_overlap = len(item_numbers & unit_numbers) / len(item_numbers) if item_numbers else 0.0
            score = gram_overlap + number_overlap
            # long paraphrased items share fewer exact bigrams with the source
            text_threshold = 0.4 if len(item_grams) >= 15 else 0.45
            if (item_numbers and number_overlap > 0 and gram_overlap >= 0.12) or gram_overlap >= text_threshold:
                scored.append((score, unit))
        if not scored:
            continue
        best = max(score for score, _ in scored)
        for score, unit in scored:
            if score >= best * 0.5:
                if index not in unit["must_keep"]:
                    unit["must_keep"].append(index)
                mapping.setdefault(index, []).append(unit["id"])
    return mapping


# ------------------------------------------------------------------- prepass


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def source_files(deck: Path) -> list[Path]:
    return sorted(p for p in (deck / "sources").glob("*.md") if p.is_file())


def build_content_map(deck: Path, brief: dict[str, Any] | None = None) -> dict[str, Any]:
    deck = deck.resolve()
    sources = source_files(deck)
    if not sources:
        raise FileNotFoundError(f"no sources/*.md in {deck}; run `engine.py ingest` first")
    brief = brief if brief is not None else (_read_json(deck / "brief.json") if (deck / "brief.json").is_file() else {})

    units: list[dict[str, Any]] = []
    source_entries = []
    total_chars = 0
    has_images = False
    for s_index, path in enumerate(sources, 1):
        sid = f"s{s_index}"
        text = path.read_text(encoding="utf-8")
        total_chars += len(_CJK_RE.findall(text)) + len(re.findall(r"[A-Za-z0-9]", text))
        has_images = has_images or bool(re.search(r"!\[[^\]]*\]\(", text))
        source_entries.append(
            {"id": sid, "path": path.relative_to(deck).as_posix(), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
        )
        raw_lines = text.splitlines()
        for block in parse_blocks(text):
            excerpt = block.text if block.kind != "table" else block.text
            numbers = extract_numbers(excerpt if block.kind != "list" else "\n".join(block.items))
            unit: dict[str, Any] = {
                "id": f"u{len(units) + 1:02d}",
                "source": sid,
                "lines": [block.start, block.end],
                "section": block.section,
                "excerpt": excerpt,
                "shape": _block_shape(block),
                "weight": _block_weight(block, raw_lines),
                "emotion": classify_emotion(excerpt),
                "numbers": numbers,
                "must_keep": [],
            }
            if block.items:
                unit["items"] = block.items
            if block.lead:
                unit["_lead"] = block.lead
            units.append(unit)

    must_keep = [str(item) for item in (brief.get("must_keep") or [])]
    map_must_keep(units, must_keep)
    for unit in units:
        unit.pop("_lead", None)
        unit["must_keep"].sort()
        if unit["must_keep"]:
            unit["weight"] = "core"

    number_count = sum(len(u["numbers"]) for u in units)
    quotes = sum(1 for u in units if u["shape"] == "quote")
    return {
        "version": 1,
        "status": "draft",
        "sources": source_entries,
        "deck": {
            "thesis": "",
            "tone": [],
            "data_density": round(number_count / max(total_chars, 1) * 1000, 2),
            "quote_ratio": round(quotes / len(units), 3) if units else 0.0,
            "image_availability": "source-images" if has_images else "none",
        },
        "units": units,
    }


# ------------------------------------------------------------------ validate

_OUTLINE_PAGE_RE = re.compile(r"^##\s+(\d+)\s+(.+?)(?:\s*[｜|]\s*(anchor|breathing|dense))?\s*$")
_OUTLINE_UNITS_RE = re.compile(r"^[-*]\s*内容单元\s*[:：]\s*(.*)$")
_OUTLINE_ROLE_RE = re.compile(r"^[-*]\s*角色\s*[:：]\s*(\w+)")
_UNIT_ID_RE = re.compile(r"\bu\d{2,3}\b")


def parse_outline_refs(text: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    for line in text.splitlines():
        stripped = line.strip()
        page = _OUTLINE_PAGE_RE.match(stripped)
        if page:
            pages.append({"index": page.group(1), "title": page.group(2).strip(), "role": None, "units": None})
            continue
        if not pages:
            continue
        role = _OUTLINE_ROLE_RE.match(stripped)
        if role:
            pages[-1]["role"] = role.group(1)
        refs = _OUTLINE_UNITS_RE.match(stripped)
        if refs:
            pages[-1]["units"] = _UNIT_ID_RE.findall(refs.group(1))
    return pages


@dataclass
class CheckResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "errors": self.errors, "warnings": self.warnings}


def check_content_map(deck: Path, *, final: bool = False) -> CheckResult:
    import validate  # noqa: PLC0415

    deck = deck.resolve()
    result = CheckResult()
    path = deck / CONTENT_MAP_NAME
    if not path.is_file():
        result.errors.append(f"missing {path}; run `content_analyze.py prepass` first")
        return result
    schema = validate.validate_file(path, "content_map")
    result.errors.extend(schema.errors)
    result.warnings.extend(schema.warnings)
    if schema.errors:
        return result
    data = _read_json(path)
    brief = _read_json(deck / "brief.json") if (deck / "brief.json").is_file() else {}
    must_keep = list(brief.get("must_keep") or [])

    sources: dict[str, list[str]] = {}
    for entry in data["sources"]:
        source_path = deck / entry["path"]
        if not source_path.is_file():
            result.errors.append(f"source {entry['id']} not found: {entry['path']}")
            continue
        text = source_path.read_text(encoding="utf-8")
        sources[entry["id"]] = text.splitlines()
        digest = entry.get("sha256")
        if digest and hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
            result.warnings.append(f"source {entry['id']} changed since prepass ({entry['path']}); re-check excerpts")

    covered: set[int] = set()
    for unit in data["units"]:
        uid = unit["id"]
        lines = sources.get(unit["source"])
        if lines is None:
            continue
        start, end = unit["lines"]
        if end < start or end > len(lines):
            result.errors.append(f"{uid}: line range {start}-{end} outside {unit['source']} ({len(lines)} lines)")
            continue
        window = _squash("\n".join(lines[start - 1 : end]))
        if _squash(unit["excerpt"]) not in window:
            result.errors.append(f"{uid}: excerpt is not verbatim in {unit['source']} lines {start}-{end}")
        for number in unit["numbers"]:
            if _squash(number["raw"]) not in window:
                result.errors.append(f"{uid}: number {number['raw']!r} does not appear in {unit['source']} lines {start}-{end}")
        for index in unit["must_keep"]:
            if index >= len(must_keep):
                result.errors.append(f"{uid}: must_keep index {index} out of range (brief has {len(must_keep)})")
            covered.add(index)

    for index, item in enumerate(must_keep):
        if index not in covered:
            message = f"brief.must_keep[{index}] is not carried by any unit: {item}"
            (result.errors if final else result.warnings).append(message)

    if final:
        if data["status"] != "reviewed":
            result.errors.append("status must be 'reviewed' after the agent checks the draft")
        thesis = data["deck"]["thesis"].strip()
        if not thesis:
            result.errors.append("deck.thesis is empty")
        elif cjk_units(thesis) > THESIS_MAX_UNITS:
            result.errors.append(f"deck.thesis is {cjk_units(thesis):.0f} CJK units (max {THESIS_MAX_UNITS})")
        if not data["deck"]["tone"]:
            result.errors.append("deck.tone is empty")

    outline = deck / "outline.md"
    if outline.is_file():
        outline_text = outline.read_text(encoding="utf-8")
        _check_outline(outline_text, data, result, final=final)
        _check_must_keep_numbers(outline_text, must_keep, result)
    return result


_PLAIN_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _plain_numbers(text: str) -> list[str]:
    return [raw.rstrip(",").replace(",", "") for raw in _PLAIN_NUMBER_RE.findall(text)]


def _check_must_keep_numbers(text: str, must_keep: list[str], result: CheckResult) -> None:
    """A page may reference the right unit yet drop the fact itself; compare the numbers.

    Speaker notes and the `>` header block do not count: the audience never sees them.
    """
    visible = "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith((">", "- 备注", "- 内容单元"))
    )
    present = set(_plain_numbers(visible))
    for index, item in enumerate(must_keep):
        missing = [n for n in _plain_numbers(str(item)) if n not in present]
        if missing:
            result.warnings.append(
                f"brief.must_keep[{index}] numbers {', '.join(missing)} do not appear in outline page text: {item}"
            )


def _check_outline(text: str, data: dict[str, Any], result: CheckResult, *, final: bool) -> None:
    pages = parse_outline_refs(text)
    known = {u["id"]: u for u in data["units"]}
    if not pages:
        return
    if all(page["units"] is None for page in pages):
        message = "outline.md has no `- 内容单元：` lines; reference content_map unit ids on every page"
        (result.errors if final else result.warnings).append(message)
        return
    referenced: set[str] = set()
    for page in pages:
        label = f"outline page {page['index']} {page['title']!r}"
        if page["units"] is None:
            if page["role"] not in ("cover", "toc", "section", "ending"):
                result.warnings.append(f"{label} has no `- 内容单元：` line")
            continue
        for uid in page["units"]:
            if uid not in known:
                result.errors.append(f"{label} references unknown unit {uid}")
            referenced.add(uid)
    for uid, unit in known.items():
        if uid in referenced:
            continue
        if unit["must_keep"]:
            result.errors.append(
                f"{uid} carries brief.must_keep {unit['must_keep']} but no outline page references it"
            )
        elif unit["weight"] == "core":
            result.warnings.append(f"core unit {uid} is not referenced by any outline page: {unit['excerpt'][:40]}")


# ------------------------------------------------------------------- summary


def render_summary(data: dict[str, Any], brief: dict[str, Any] | None = None) -> str:
    brief = brief or {}
    deck = data["deck"]
    units = data["units"]
    shapes: dict[str, int] = {}
    for unit in units:
        shapes[unit["shape"]] = shapes.get(unit["shape"], 0) + 1
    lines = [
        "# 内容地图摘要（G1 附件）",
        "",
        f"- 状态：`{data['status']}`",
        f"- 一句话主张：{deck['thesis'] or '（待填写）'}",
        f"- 语气：{', '.join(deck['tone']) or '（待填写）'}",
        f"- 数据密度：每千字 {deck['data_density']} 个数字 ｜ 引语占比 {deck['quote_ratio']:.0%} ｜ 图像：{deck['image_availability']}",
        f"- 内容形状分布：" + "，".join(f"{k} {v}" for k, v in sorted(shapes.items(), key=lambda kv: -kv[1])),
        "",
        "## 核心单元",
        "",
        "| ID | 形状 | 情绪 | 必留 | 原文摘录 | 数字 |",
        "|---|---|---|---|---|---|",
    ]

    def row(unit: dict[str, Any]) -> str:
        excerpt = unit["excerpt"].replace("\n", " / ").replace("|", "｜")
        if len(excerpt) > 48:
            excerpt = excerpt[:47] + "…"
        numbers = "、".join(n["raw"] for n in unit["numbers"][:4]) + ("…" if len(unit["numbers"]) > 4 else "")
        keep = ",".join(str(i) for i in unit["must_keep"]) or ""
        return f"| {unit['id']} | {unit['shape']} | {unit['emotion']} | {keep} | {excerpt} | {numbers} |"

    lines += [row(u) for u in units if u["weight"] == "core"]
    lines += ["", "## 支撑单元", "", "| ID | 形状 | 情绪 | 必留 | 原文摘录 | 数字 |", "|---|---|---|---|---|---|"]
    lines += [row(u) for u in units if u["weight"] == "support"]
    details = [u for u in units if u["weight"] == "detail"]
    lines += ["", f"## 可能舍弃的细节（{len(details)} 条）", ""]
    lines += [f"- {u['id']}：{u['excerpt'][:40]}" for u in details]
    must_keep = list(brief.get("must_keep") or [])
    if must_keep:
        carried: dict[int, list[str]] = {}
        for unit in units:
            for index in unit["must_keep"]:
                carried.setdefault(index, []).append(unit["id"])
        lines += ["", "## brief.must_keep 映射", ""]
        for index, item in enumerate(must_keep):
            ids = carried.get(index)
            lines.append(f"- [{index}] {item} → {', '.join(ids) if ids else '**未找到对应单元**'}")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- linebreak

_NO_LINE_START = set("，。、；：？！）」》】’”%％,.;:?!)")
_NO_LINE_END = set("（「《【‘“(")
_GOOD_AFTER = set("，。、；：？！—")
_CONNECTORS = set("但而却让把和与及或也就才并从向对在")
_PARTICLES = set("的地得了着过")
_ATOM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.,%'’\-]*(?:\s?(?:" + _UNIT_RE + r"))?|\s+|.", re.S)


def _atoms(text: str) -> list[str]:
    """Split into unbreakable atoms: Latin/number(+unit) runs, single CJK chars, punctuation."""
    return [a for a in _ATOM_RE.findall(text) if a]


def _break_score(left: str, right: str) -> float | None:
    """Score a break between two lines; None means forbidden."""
    if not left.strip() or not right.strip():
        return None
    first, last = right.lstrip()[0], left.rstrip()[-1]
    if first in _NO_LINE_START or last in _NO_LINE_END:
        return None
    score = 0.0
    if last in _GOOD_AFTER:
        score += 3.0
    if first in _CONNECTORS:
        score += 1.0
    if last in _PARTICLES or first in _PARTICLES:
        score -= 2.0
    if _CJK_RE.match(last) and _CJK_RE.match(first) and last not in _GOOD_AFTER:
        score -= 0.5  # splitting a CJK word run without punctuation
    return score


def suggest_linebreaks(text: str, max_units: float, *, lines: int | None = None, top: int = 3) -> list[dict[str, Any]]:
    """Return up to ``top`` semantic line-break candidates for a CJK headline/body string.

    Rules: never start a line with closing punctuation or end one with opening
    punctuation, never split a number from its unit or a Latin word, avoid
    1–3-character orphan last lines, prefer breaks after punctuation and before
    connectors, and keep lines balanced.
    """
    from itertools import combinations  # noqa: PLC0415

    text = text.strip()
    atoms = _atoms(text)
    total = cjk_units(text)
    if total <= max_units and (lines is None or lines == 1):
        return [{"lines": [text], "score": 0.0}]
    positions = list(range(1, len(atoms)))
    min_lines = max(2, int(-(-total // max_units)))
    counts = [lines] if lines else [min_lines, min_lines + 1]
    candidates: list[tuple[float, list[str]]] = []
    for count in counts:
        if count is None or count < 2 or count - 1 > len(positions):
            continue
        usable = [i for i in positions if _break_score("".join(atoms[:i]), "".join(atoms[i:])) is not None]
        if len(usable) > 40:  # keep the search small: prefer good-looking break points
            usable.sort(key=lambda i: -(_break_score("".join(atoms[:i]), "".join(atoms[i:])) or 0))
            usable = sorted(usable[:40])
        for cut in combinations(usable, count - 1):
            bounds = [0, *cut, len(atoms)]
            parts = ["".join(atoms[a:b]).strip() for a, b in zip(bounds, bounds[1:])]
            widths = [cjk_units(part) for part in parts]
            if max(widths) > max_units or min(widths) == 0:
                continue
            if total > 6 and widths[-1] < 4:
                continue  # orphan last line
            score = sum(_break_score(parts[k], parts[k + 1]) or 0 for k in range(len(parts) - 1))
            mean = sum(widths) / len(widths)
            score -= sum((w - mean) ** 2 for w in widths) ** 0.5 / max(mean, 1) * 2
            score -= 0.5 * (count - min_lines)
            candidates.append((round(score, 2), parts))
    candidates.sort(key=lambda item: -item[0])
    seen: set[tuple[str, ...]] = set()
    out: list[dict[str, Any]] = []
    for score, parts in candidates:
        key = tuple(parts)
        if key in seen:
            continue
        seen.add(key)
        out.append({"lines": parts, "score": score})
        if len(out) >= top:
            break
    return out


# ------------------------------------------------------------------- CLI


def cmd_prepass(args: argparse.Namespace) -> int:
    deck = Path(args.deck).resolve()
    target = deck / CONTENT_MAP_NAME
    if target.exists() and not args.force:
        print(f"refusing to overwrite {target} (reviewed edits would be lost); pass --force", file=sys.stderr)
        return 2
    data = build_content_map(deck)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    brief = _read_json(deck / "brief.json") if (deck / "brief.json").is_file() else {}
    (deck / SUMMARY_NAME).write_text(render_summary(data, brief), encoding="utf-8")
    stats = {
        "content_map": str(target),
        "units": len(data["units"]),
        "core": sum(1 for u in data["units"] if u["weight"] == "core"),
        "numbers": sum(len(u["numbers"]) for u in data["units"]),
        "must_keep_unmapped": [
            i for i in range(len(brief.get("must_keep") or []))
            if not any(i in u["must_keep"] for u in data["units"])
        ],
    }
    print(json.dumps(stats, ensure_ascii=False, indent=2) if args.json else
          f"Content map draft: {target} ({stats['units']} units, {stats['core']} core, {stats['numbers']} numbers; "
          f"unmapped must_keep: {stats['must_keep_unmapped'] or 'none'})")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    result = check_content_map(Path(args.deck), final=args.final)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"Content map: {'PASS' if result.ok else 'FAIL'} ({len(result.errors)} error(s), {len(result.warnings)} warning(s))")
        for message in result.errors:
            print(f"ERROR   {message}")
        for message in result.warnings:
            print(f"WARNING {message}")
    return 0 if result.ok else 1


def cmd_summary(args: argparse.Namespace) -> int:
    deck = Path(args.deck).resolve()
    data = _read_json(deck / CONTENT_MAP_NAME)
    brief = _read_json(deck / "brief.json") if (deck / "brief.json").is_file() else {}
    text = render_summary(data, brief)
    out = Path(args.output) if args.output else deck / SUMMARY_NAME
    out.write_text(text, encoding="utf-8")
    print(text if args.print else out)
    return 0


def cmd_linebreak(args: argparse.Namespace) -> int:
    options = suggest_linebreaks(args.text, args.max, lines=args.lines, top=args.top)
    if args.json:
        print(json.dumps(options, ensure_ascii=False, indent=2))
    elif not options:
        print("no valid break: shorten the copy or raise --max", file=sys.stderr)
        return 1
    else:
        for rank, option in enumerate(options, 1):
            print(f"#{rank} (score {option['score']}): " + " ⏎ ".join(option["lines"]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepass", help="draft content_map.json from sources/*.md")
    p.add_argument("deck")
    p.add_argument("--force", action="store_true", help="overwrite an existing content_map.json")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_prepass)
    p = sub.add_parser("validate", help="check content_map.json and outline references")
    p.add_argument("deck")
    p.add_argument("--final", action="store_true", help="G1 gate: require reviewed status, thesis, tone, full coverage")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_validate)
    p = sub.add_parser("summary", help="write content_map.md for Gate G1")
    p.add_argument("deck")
    p.add_argument("-o", "--output")
    p.add_argument("--print", action="store_true", help="print the Markdown instead of the path")
    p.set_defaults(func=cmd_summary)
    p = sub.add_parser("linebreak", help="suggest semantic CJK line breaks for one string")
    p.add_argument("text")
    p.add_argument("--max", type=float, required=True, help="max CJK-equivalent units per line (font-size → see typography calibration)")
    p.add_argument("--lines", type=int, help="force this many lines")
    p.add_argument("--top", type=int, default=3)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_linebreak)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    return int(args.func(args))


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
