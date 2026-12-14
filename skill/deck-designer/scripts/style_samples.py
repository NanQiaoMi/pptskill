#!/usr/bin/env python3
"""Stage 4 / Gate G2 style sample generator.

The module renders two canonical ppt-master Quick SVGs per style candidate
(cover + content), writes a self-contained side-by-side comparison board, and
can persist the selected style as ``<deck>/style.json``.
"""

from __future__ import annotations

import argparse
import copy
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence
from xml.sax.saxutils import escape as xml_escape

from engine import canonical_font_stack
from validate import validate_data, validate_file, wcag_contrast_ratio

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PRESET_DIR = SKILL_DIR / "references" / "style-presets"

DEFAULT_PRESETS = (
    "swiss-minimal",
    "warm-editorial",
    "dark-tech",
)

ALL_PRESETS = (
    "swiss-minimal",
    "warm-editorial",
    "dark-tech",
    "soft-modern",
    "photo-magazine",
    "academic-clarity",
    "keynote-launch",
    "warm-humanist",
)

SAMPLE_FILES = ("01_cover.svg", "02_content.svg")

PURPOSE_LABELS = {
    "product-launch": "产品发布",
    "pitch": "融资路演",
    "exec-report": "经营复盘",
    "training": "培训课程",
    "tech-talk": "技术分享",
    "case-study": "客户案例",
    "status-briefing": "进展汇报",
    "keynote": "主题演讲",
}

ENGLISH_PURPOSE_LABELS = {
    "product-launch": "Product launch",
    "pitch": "Pitch",
    "exec-report": "Executive review",
    "training": "Training",
    "tech-talk": "Tech talk",
    "case-study": "Case study",
    "status-briefing": "Status briefing",
    "keynote": "Keynote",
}

OUTLINE_GENERIC_HEADINGS = {
    "封面",
    "目录",
    "章节",
    "章节页",
    "收尾",
    "结尾",
    "g1 自检",
    "g1 审核问题",
}

FALLBACK_POINTS_ZH = (
    "统一的目标与语言",
    "更少的会议与切换",
    "可复用的决策记录",
)

FALLBACK_POINTS_EN = (
    "One clear entry point",
    "Fewer meetings, faster decisions",
    "Reusable records by default",
)


class StyleSampleError(ValueError):
    """A style candidate, deck, or selection cannot be resolved."""


@dataclass(frozen=True)
class SampleContent:
    """Visible copy used by every candidate sample."""

    title: str
    subtitle: str
    kicker: str
    content_heading: str
    points: tuple[str, str, str]
    language: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "subtitle": self.subtitle,
            "kicker": self.kicker,
            "content_heading": self.content_heading,
            "points": list(self.points),
            "language": self.language,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SampleContent":
        points = list(data.get("points") or [])
        while len(points) < 3:
            points.append("")
        return cls(
            title=str(data.get("title") or ""),
            subtitle=str(data.get("subtitle") or ""),
            kicker=str(data.get("kicker") or ""),
            content_heading=str(data.get("content_heading") or ""),
            points=(str(points[0]), str(points[1]), str(points[2])),
            language=str(data.get("language") or "zh-CN"),
        )


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _slugify(value: str, fallback: str = "style") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or fallback


def _clean_inline(value: Any) -> str:
    text = str(value or "").strip()
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"^[#>\-*+\s]+", "", text)
    text = re.sub(
        r"^(?:标题|副标题|核心观点|一句话主张|一句话|支撑|备注|屏幕文字|"
        r"角色|版式原型|密度|用途|观众|时长|目标页数|叙事框架|语言)\s*[:：]\s*",
        "",
        text,
    )
    text = re.sub(r"^\d{1,3}[.、)]\s*", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t-—–·|｜")


def _clean_heading(value: str) -> str:
    text = _clean_inline(value)
    text = re.split(r"\s*[｜|]\s*", text, maxsplit=1)[0]
    text = re.sub(r"^\d{1,3}\s+", "", text)
    return text.strip()


def _strip_point_label(value: str) -> str:
    text = _clean_inline(value)
    text = re.sub(
        r"^(?:问题|洞察|方案|证据|行动|结论|发现|风险|建议|下一步|核心观点|要点)"
        r"\s*[:：]\s*",
        "",
        text,
    )
    return text.strip(" \t\"'“”‘’")


def _shorten(value: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip(" ,，、;；:：") + "…"


def _language_from_brief(brief: dict[str, Any] | None) -> str:
    language = str((brief or {}).get("language") or "").strip()
    if re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", language):
        return language
    return "zh-CN"


def _is_english(language: str) -> bool:
    return language.casefold().startswith("en")


def _purpose_label(purpose: str, language: str) -> str:
    key = str(purpose or "").strip()
    labels = ENGLISH_PURPOSE_LABELS if _is_english(language) else PURPOSE_LABELS
    if key in labels:
        return labels[key]
    return _clean_inline(key) if key else ("Design proposal" if _is_english(language) else "设计提案")


def _fallback_points(language: str) -> tuple[str, str, str]:
    return FALLBACK_POINTS_EN if _is_english(language) else FALLBACK_POINTS_ZH


def _parse_outline(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}

    title = ""
    blockquotes: list[str] = []
    core_points: list[str] = []
    page_headings: list[str] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# ") and not title:
            title = _clean_heading(line[2:])
            continue
        if line.startswith("## "):
            heading = _clean_heading(line[3:])
            if heading and heading.casefold() not in OUTLINE_GENERIC_HEADINGS:
                page_headings.append(heading)
            continue
        if line.startswith("> "):
            blockquotes.append(line[2:].strip())
            continue
        if line.startswith(("- ", "* ")):
            raw_item = line[2:].strip()
            if re.match(r"^(?:核心观点|结论|要点|洞察)\s*[:：]", raw_item):
                point = _strip_point_label(raw_item)
                if point:
                    core_points.append(point)

    subtitle = ""
    for quote in blockquotes:
        if re.match(
            r"^(?:叙事框架|用途|观众|时长|目标页数|语言|\d+\s*分钟)\b",
            quote,
        ):
            continue
        if quote:
            subtitle = quote
            break

    return {
        "title": title,
        "subtitle": subtitle,
        "core_points": core_points,
        "page_headings": page_headings,
        "blockquotes": blockquotes,
    }


def _coerce_text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        parts = re.split(r"\s*(?:\||\n)\s*", value)
    elif isinstance(value, Iterable):
        parts = [str(item) for item in value]
    else:
        parts = [str(value)]
    result: list[str] = []
    for part in parts:
        cleaned = _strip_point_label(part)
        if cleaned:
            result.append(cleaned)
    return result


def extract_sample_text(
    deck_dir: Path | str,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    points: Sequence[str] | str | None = None,
) -> SampleContent:
    """Resolve realistic sample copy from outline.md / brief.json."""

    deck = Path(deck_dir).expanduser().resolve()
    brief = _read_json(deck / "brief.json") or {}
    outline = _parse_outline(deck / "outline.md")
    language = _language_from_brief(brief)
    english = _is_english(language)

    purpose = str(brief.get("purpose") or "")
    label = _purpose_label(purpose, language)
    fallback_title = (
        "Make complex work feel simple"
        if english
        else "让复杂的事情变得简单"
    )
    fallback_subtitle = (
        "A clearer structure for every decision, every meeting, every story."
        if english
        else "一套更清晰的结构，让每个观点都被看见"
    )

    resolved_title = _clean_inline(
        title or outline.get("title") or brief.get("title") or fallback_title
    )
    if not resolved_title:
        resolved_title = fallback_title

    resolved_subtitle = _clean_inline(subtitle or "")
    if not resolved_subtitle:
        for quote in outline.get("blockquotes", []):
            if re.match(
                r"^(?:叙事框架|用途|场景|观众|时长|目标页数|语言|"
                r"\d+\s*(?:分钟|min))",
                quote,
            ):
                continue
            candidate = _clean_inline(quote)
            if candidate:
                resolved_subtitle = candidate
                break
    if not resolved_subtitle:
        audience = _clean_inline(brief.get("audience"))
        tone = _clean_inline(brief.get("tone"))
        if audience and tone:
            resolved_subtitle = f"{audience} · {tone}"
        elif audience:
            resolved_subtitle = audience
    if not resolved_subtitle:
        resolved_subtitle = fallback_subtitle

    kicker = ""
    for quote in outline.get("blockquotes", []):
        match = re.search(r"(?:用途|场景)\s*[:：]\s*([^｜|]+)", quote)
        if match:
            kicker = _clean_inline(match.group(1))
            break
    if not kicker:
        kicker = label

    raw_points: list[str] = []
    if points is not None:
        raw_points.extend(_coerce_text_list(points))
    else:
        raw_points.extend(outline.get("core_points", []))
        for heading in outline.get("page_headings", []):
            lowered = heading.casefold()
            if any(token in lowered for token in ("g1", "自检", "审核", "模板")):
                continue
            if heading == outline.get("title"):
                continue
            raw_points.append(heading)
        raw_points.extend(_coerce_text_list(brief.get("must_keep")))

    shaped: list[str] = []
    seen: set[str] = set()
    for raw_point in raw_points:
        point = _strip_point_label(raw_point)
        point = re.sub(r"[。；;，,]\s*$", "", point).strip()
        if len(point) < 2:
            continue
        point = _shorten(point, 42)
        key = point.casefold()
        if key in seen:
            continue
        seen.add(key)
        shaped.append(point)
        if len(shaped) == 3:
            break

    for fallback in _fallback_points(language):
        if len(shaped) >= 3:
            break
        if fallback.casefold() not in seen:
            shaped.append(fallback)
            seen.add(fallback.casefold())

    content_heading = "Three key takeaways" if english else "三条关键结论"
    return SampleContent(
        title=resolved_title,
        subtitle=resolved_subtitle,
        kicker=kicker,
        content_heading=content_heading,
        points=(shaped[0], shaped[1], shaped[2]),
        language=language,
    )


def list_presets() -> list[str]:
    """Return the built-in preset names in curated order."""

    names = [
        name for name in ALL_PRESETS
        if (PRESET_DIR / f"{name}.json").is_file()
    ]
    if PRESET_DIR.is_dir():
        extras = sorted(
            path.stem
            for path in PRESET_DIR.glob("*.json")
            if path.stem not in names
        )
        names.extend(extras)
    return names


def preset_info(name: str) -> dict[str, Any]:
    style = load_preset(name)
    return {
        "name": name,
        "display_name": style.get("name") or name,
        "description": style.get("description") or "",
        "visual_style": style.get("engine", {}).get("visual_style"),
        "mode": style.get("engine", {}).get("mode"),
        "motion_language": style.get("motion_language"),
    }


def _normalize_style(style: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(style)
    palette = normalized.get("palette")
    if isinstance(palette, dict):
        for key, value in list(palette.items()):
            if isinstance(value, str):
                palette[key] = value.strip().upper()
    return normalized


def _validate_style_dict(style: dict[str, Any], label: str) -> dict[str, Any]:
    normalized = _normalize_style(style)
    result = validate_data("style", normalized)
    if not result.ok:
        detail = "\n".join(f"- {error}" for error in result.errors)
        raise StyleSampleError(f"{label} is not a valid style:\n{detail}")
    return normalized


def _find_preset_file(name: str) -> Path | None:
    direct = PRESET_DIR / f"{name}.json"
    if direct.is_file():
        return direct
    target = name.casefold()
    for path in sorted(PRESET_DIR.glob("*.json")):
        if path.stem.casefold() == target:
            return path
    for path in sorted(PRESET_DIR.glob("*.json")):
        data = _read_json(path)
        if data and str(data.get("preset") or "").casefold() == target:
            return path
    return None


def load_preset(name_or_path: str | Path) -> dict[str, Any]:
    """Load one built-in preset by name or any style JSON by path."""

    raw = str(name_or_path)
    expanded = Path(raw).expanduser()
    path: Path | None = None
    if expanded.is_file():
        path = expanded.resolve()
    else:
        preset = _find_preset_file(raw)
        if preset:
            path = preset.resolve()
    if path is None:
        available = ", ".join(list_presets())
        raise StyleSampleError(
            f"unknown style preset or path {raw!r}; available presets: {available}"
        )
    data = _read_json(path)
    if data is None:
        raise StyleSampleError(f"cannot read style JSON: {path}")
    return _validate_style_dict(data, str(path))


def _resolve_candidates(
    candidates: Sequence[Any] | str | Path | None,
    deck: Path,
) -> list[dict[str, Any]]:
    if candidates is None:
        raw_items: list[Any] = list(DEFAULT_PRESETS)
    elif isinstance(candidates, (str, Path)):
        value = str(candidates)
        local = Path(value).expanduser()
        if isinstance(candidates, str) and "," in value and not local.exists():
            raw_items = [item.strip() for item in value.split(",") if item.strip()]
        else:
            raw_items = [candidates]
    else:
        raw_items = list(candidates)
    if not raw_items:
        raise StyleSampleError("at least one style candidate is required")

    resolved: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for index, item in enumerate(raw_items, start=1):
        source: Path | None = None
        if isinstance(item, dict):
            style = _validate_style_dict(item, f"candidate {index}")
        else:
            value = str(item)
            candidate_path = Path(value).expanduser()
            if not candidate_path.is_absolute() and not candidate_path.is_file():
                deck_relative = deck / candidate_path
                if deck_relative.is_file():
                    candidate_path = deck_relative
            if candidate_path.is_file():
                source = candidate_path.resolve()
                style = load_preset(source)
            else:
                style = load_preset(value)
        preset = str(style.get("preset") or "").strip()
        base_slug = _slugify(
            preset
            or (source.stem if source else "")
            or str(style.get("name") or "")
            or f"style-{index}"
        )
        slug = base_slug
        counter = 2
        while slug in seen_slugs:
            slug = f"{base_slug}-{counter}"
            counter += 1
        seen_slugs.add(slug)
        resolved.append(
            {
                "index": index,
                "slug": slug,
                "preset": preset or slug,
                "name": str(style.get("name") or preset or slug),
                "source": str(source) if source else None,
                "style": style,
            }
        )
    return resolved


def _palette(style: dict[str, Any]) -> dict[str, str]:
    palette = style.get("palette")
    if not isinstance(palette, dict):
        palette = {}

    def color(key: str, fallback: str) -> str:
        value = palette.get(key)
        return str(value).strip().upper() if isinstance(value, str) and value else fallback

    background = color("bg", "#FFFFFF")
    text = color("text", "#111111")
    muted = color("muted", "#666666")
    accent = color("accent", "#2563EB")
    surface = color("surface", background)
    border = color("border", muted)
    return {
        "bg": background,
        "text": text,
        "muted": muted,
        "accent": accent,
        "surface": surface,
        "border": border,
    }


def _bounds_disjoint(bounds: Sequence[tuple[int, int, int, int]]) -> None:
    for index, (x, y, width, height) in enumerate(bounds):
        if width <= 0 or height <= 0:
            raise StyleSampleError(f"sample group {index + 1} has non-positive bounds")
        if x < 0 or y < 0 or x + width > 1280 or y + height > 720:
            raise StyleSampleError(
                f"sample group {index + 1} falls outside the 1280x720 canvas: "
                f"{x} {y} {width} {height}"
            )
    for index, first in enumerate(bounds):
        x1, y1, w1, h1 = first
        for second in bounds[index + 1 :]:
            x2, y2, w2, h2 = second
            overlap_x = min(x1 + w1, x2 + w2) - max(x1, x2)
            overlap_y = min(y1 + h1, y2 + h2) - max(y1, y2)
            if overlap_x > 1 and overlap_y > 1:
                raise StyleSampleError(
                    "sample group bounds overlap: "
                    f"{first} and {second}"
                )


def _group(
    group_id: str,
    bounds: Sequence[float],
    body: str,
    *,
    extra_attrs: str = "",
) -> str:
    values = tuple(int(round(value)) for value in bounds)
    if len(values) != 4:
        raise StyleSampleError(f"group {group_id!r} needs four bounds values")
    x, y, width, height = values
    indented = "\n".join(
        f"    {line}" if line.strip() else line
        for line in body.strip("\n").splitlines()
    )
    suffix = f" {extra_attrs}" if extra_attrs else ""
    return (
        f'  <g id="{group_id}" data-pptx-bounds="{x} {y} {width} {height}"{suffix}>\n'
        f"{indented}\n"
        f"  </g>"
    )


def _rect(
    x: float,
    y: float,
    width: float,
    height: float,
    fill: str,
    *,
    rx: float | None = None,
    stroke: str | None = None,
    stroke_width: float | None = None,
) -> str:
    attributes = [
        f'x="{int(round(x))}"',
        f'y="{int(round(y))}"',
        f'width="{int(round(width))}"',
        f'height="{int(round(height))}"',
        f'fill="{fill}"',
    ]
    if rx is not None:
        attributes.append(f'rx="{int(round(rx))}"')
    if stroke is not None:
        attributes.append(f'stroke="{stroke}"')
    if stroke_width is not None:
        attributes.append(f'stroke-width="{stroke_width:g}"')
    return f"<rect {' '.join(attributes)}/>"


def _circle(
    cx: float,
    cy: float,
    radius: float,
    fill: str,
    *,
    stroke: str | None = None,
    stroke_width: float | None = None,
) -> str:
    attributes = [
        f'cx="{int(round(cx))}"',
        f'cy="{int(round(cy))}"',
        f'r="{int(round(radius))}"',
        f'fill="{fill}"',
    ]
    if stroke is not None:
        attributes.append(f'stroke="{stroke}"')
    if stroke_width is not None:
        attributes.append(f'stroke-width="{stroke_width:g}"')
    return f"<circle {' '.join(attributes)}/>"


def _text(
    x: float,
    y: float,
    size: float,
    fill: str,
    value: str,
    *,
    weight: str | int | None = None,
    anchor: str | None = None,
    italic: bool = False,
    letter_spacing: float | None = None,
) -> str:
    attributes = [
        f'x="{int(round(x))}"',
        f'y="{int(round(y))}"',
        f'font-size="{int(round(size))}"',
        f'fill="{fill}"',
    ]
    if weight is not None:
        attributes.append(f'font-weight="{weight}"')
    if anchor:
        attributes.append(f'text-anchor="{anchor}"')
    if italic:
        attributes.append('font-style="italic"')
    if letter_spacing is not None:
        attributes.append(f'letter-spacing="{letter_spacing:g}"')
    return f"<text {' '.join(attributes)}>{xml_escape(str(value))}</text>"


def _text_lines(
    x: float,
    y: float,
    size: float,
    fill: str,
    lines: Sequence[str],
    *,
    line_step: float | None = None,
    weight: str | int | None = None,
    anchor: str | None = None,
    italic: bool = False,
) -> str:
    visible = [line for line in lines if line]
    if not visible:
        visible = [" "]
    step = int(round(line_step if line_step is not None else size * 1.24))
    attributes = [
        f'x="{int(round(x))}"',
        f'y="{int(round(y))}"',
        f'font-size="{int(round(size))}"',
        f'fill="{fill}"',
    ]
    if weight is not None:
        attributes.append(f'font-weight="{weight}"')
    if anchor:
        attributes.append(f'text-anchor="{anchor}"')
    if italic:
        attributes.append('font-style="italic"')
    spans = "".join(
        f'<tspan x="{int(round(x))}" dy="{step}">{xml_escape(line)}</tspan>'
        for line in visible[1:]
    )
    return (
        f"<text {' '.join(attributes)}>"
        f"{xml_escape(visible[0])}{spans}</text>"
    )


def _is_cjk(character: str) -> bool:
    return ord(character) >= 0x2E80


def _text_width(value: str, size: float) -> float:
    width = 0.0
    for character in value:
        if character.isspace():
            width += size * 0.32
        elif _is_cjk(character):
            width += size
        else:
            width += size * 0.56
    return width


def _truncate_to_width(value: str, width: float, size: float) -> str:
    text = value.rstrip()
    if _text_width(text, size) <= width:
        return text
    ellipsis = "…"
    result = ""
    for character in text:
        if _text_width(result + character + ellipsis, size) > width:
            break
        result += character
    return result.rstrip(" ,，、;；:：") + ellipsis


_WORD_TOKEN_RE = re.compile(
    r"[A-Za-z0-9]+(?:[._/+%#-][A-Za-z0-9]+)*|\s+|.",
    re.UNICODE,
)


def _wrap_text(
    value: str,
    width: float,
    size: float,
    *,
    max_lines: int = 2,
) -> list[str]:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        return [""]
    tokens = _WORD_TOKEN_RE.findall(text)
    lines: list[str] = []
    current = ""
    for token in tokens:
        if token.isspace():
            if current and not current.endswith(" "):
                current += " "
            continue
        candidate = (current + token).strip()
        if not current or _text_width(candidate, size) <= width:
            current = candidate
            continue
        lines.append(current.strip())
        current = token
        if len(lines) == max_lines:
            current = (lines[-1] + " " + current).strip()
            lines[-1] = _truncate_to_width(current, width, size)
            current = ""
            break
    if current:
        if len(lines) < max_lines:
            lines.append(current.strip())
        elif lines:
            lines[-1] = _truncate_to_width(
                (lines[-1] + " " + current).strip(),
                width,
                size,
            )
    if not lines:
        lines = [text]
    if len(lines) == 2 and max_lines == 2:
        second = lines[1].strip()
        if len(second) <= 2 and len(lines[0]) >= 6:
            # Prefer a natural punctuation break before falling back to balanced split.
            combined = text
            for sep in ("：", ":", "，", "、", " · "):
                idx = combined.find(sep)
                if 2 <= idx <= len(combined) - 3:
                    left = combined[: idx + len(sep)].strip()
                    right = combined[idx + len(sep) :].strip()
                    if (
                        _text_width(left, size) <= width
                        and _text_width(right, size) <= width
                    ):
                        lines = [left, right]
                        break
            else:
                non_space = [tok for tok in tokens if not tok.isspace()]
                best_pair: tuple[str, str] | None = None
                best_diff = float("inf")
                for split_idx in range(1, len(non_space)):
                    pos = 0
                    seen_ns = 0
                    for i, tok in enumerate(tokens):
                        if not tok.isspace():
                            if seen_ns == split_idx:
                                pos = i
                                break
                            seen_ns += 1
                    left = "".join(tokens[:pos]).strip()
                    right = "".join(tokens[pos:]).strip()
                    if not left or not right or len(right) <= 2:
                        continue
                    lw = _text_width(left, size)
                    rw = _text_width(right, size)
                    if lw <= width and rw <= width and abs(lw - rw) < best_diff:
                        best_diff = abs(lw - rw)
                        best_pair = (left, right)
                if best_pair is not None:
                    lines = [best_pair[0], best_pair[1]]
    return [
        _truncate_to_width(line, width, size)
        for line in lines[:max_lines]
    ]


def _one_line(value: str, width: float, size: float) -> str:
    return _truncate_to_width(
        re.sub(r"\s+", " ", str(value or "")).strip(),
        width,
        size,
    )


def _path_underline(x1: int, y1: int, x2: int, y2: int, color: str, width: int) -> str:
    middle = (x1 + x2) // 2
    return (
        f'<path d="M{x1} {y1} C {middle} {y1 - 10}, '
        f'{middle + (x2 - x1) // 6} {y2 + 8}, {x2} {y2}" '
        f'fill="none" stroke="{color}" stroke-width="{width}" '
        'stroke-linecap="round"/>'
    )


def _svg_document(
    style: dict[str, Any],
    sample: SampleContent,
    role: str,
    body: str,
) -> str:
    palette = _palette(style)
    font_stack = canonical_font_stack(style)
    font_attribute = xml_escape(font_stack, {'"': "&quot;"})
    bounds_values = [
        tuple(int(value) for value in match.groups())
        for match in re.finditer(
            r'data-pptx-bounds="(-?\d+) (-?\d+) (\d+) (\d+)"',
            body,
        )
    ]
    _bounds_disjoint(bounds_values)
    language = sample.language if re.fullmatch(
        r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*",
        sample.language,
    ) else "zh-CN"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
        f'lang="{xml_escape(language)}" data-pptx-page-role="{role}" '
        f'font-family="{font_attribute}">\n'
        f'  <rect id="bg" data-pptx-role="background" x="0" y="0" '
        f'width="1280" height="720" fill="{palette["bg"]}"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def _footer(
    palette: dict[str, str],
    *,
    x: int = 80,
    y: int = 632,
    width: int = 1100,
    baseline: int = 660,
    label: str = "Deck Designer · G2 Style Sample",
) -> str:
    return _group(
        "footer",
        (x, y, width, 40),
        _text(x, baseline, 14, palette["muted"], label),
    )


def _swiss_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 760, 62, max_lines=2)
    body = "\n".join(
        [
            _group(
                "brand-mark",
                (80, 56, 520, 44),
                _text(80, 84, 16, p["accent"], "SWISS / STUDIO 2026", weight="bold"),
            ),
            _group(
                "kicker",
                (80, 128, 840, 56),
                _rect(80, 140, 48, 6, p["accent"])
                + "\n"
                + _text(148, 164, 21, p["muted"], _one_line(sample.kicker, 720, 21)),
            ),
            _group(
                "title",
                (80, 196, 820, 260),
                _rect(80, 204, 90, 6, p["accent"])
                + "\n"
                + _text_lines(80, 300, 62, p["text"], title_lines, line_step=76, weight="bold"),
            ),
            _group(
                "subtitle",
                (80, 488, 800, 84),
                _text(80, 536, 24, p["muted"], _one_line(sample.subtitle, 740, 24)),
            ),
            _group(
                "folio",
                (930, 150, 270, 380),
                _rect(930, 150, 2, 300, p["border"])
                + "\n"
                + _text(962, 400, 150, p["accent"], "01", weight="bold"),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _swiss_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    columns = (80, 470, 860)
    for index, (x, point) in enumerate(zip(columns, sample.points), start=1):
        y = 240
        bar_w = (220, 178, 250)[index - 1]
        point_lines = _wrap_text(point, 284, 22, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 290),
                "\n".join(
                    [
                        _rect(x, y, 340, 290, p["surface"], rx=12, stroke=p["border"]),
                        _rect(x + 28, y + 28, 44, 26, p["bg"], rx=13, stroke=p["border"]),
                        _text(x + 50, y + 46, 14, p["accent"], f"{index:02d}", weight="bold", anchor="middle"),
                        _text_lines(
                            x + 28,
                            y + 112,
                            22,
                            p["text"],
                            point_lines,
                            line_step=32,
                            weight="bold",
                        ),
                        _rect(x + 28, y + 236, 284, 8, p["bg"], rx=4),
                        _rect(x + 28, y + 236, bar_w, 8, p["accent"], rx=4),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 144),
                "\n".join(
                    [
                        _rect(80, 64, 40, 6, p["accent"]),
                        _text(136, 82, 18, p["accent"], _one_line(sample.kicker, 720, 18)),
                        _text(80, 152, 40, p["text"], _one_line(sample.content_heading, 1040, 40), weight="bold"),
                        _rect(80, 176, 1120, 1, p["border"]),
                    ]
                ),
            ),
            *cards,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _editorial_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 760, 58, max_lines=2)
    body = "\n".join(
        [
            _group(
                "masthead",
                (80, 48, 1120, 58),
                "\n".join(
                    [
                        _text(80, 74, 15, p["accent"], "THE WARM REVIEW", weight="bold", letter_spacing=2),
                        _text(1200, 74, 13, p["muted"], "ISSUE 04 — 2026", anchor="end"),
                        _rect(80, 94, 1120, 1, p["border"]),
                    ]
                ),
            ),
            _group(
                "kicker",
                (80, 132, 760, 52),
                _rect(80, 148, 36, 2, p["accent"])
                + "\n"
                + _text(128, 164, 18, p["muted"], _one_line(sample.kicker, 620, 18)),
            ),
            _group(
                "title",
                (80, 196, 820, 250),
                _text_lines(80, 280, 58, p["text"], title_lines, line_step=70)
                + "\n"
                + _rect(80, 412, 120, 4, p["accent"]),
            ),
            _group(
                "subtitle",
                (80, 470, 760, 90),
                _text(80, 520, 23, p["muted"], _one_line(sample.subtitle, 690, 23), italic=True),
            ),
            _group(
                "sidebar",
                (940, 150, 260, 360),
                "\n".join(
                    [
                        _rect(940, 150, 2, 300, p["border"]),
                        _text(980, 190, 15, p["accent"], "VOL. 04", weight="bold"),
                        _text(980, 224, 13, p["muted"], "FIELD / NOTES"),
                        _text(980, 402, 110, p["muted"], "01"),
                    ]
                ),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _editorial_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    rows: list[str] = []
    for index, (y, point) in enumerate(
        zip((238, 362, 486), sample.points),
        start=1,
    ):
        rows.append(
            _group(
                f"point-{index:02d}",
                (80, y, 1120, 112),
                "\n".join(
                    [
                        _text(80, y + 58, 18, p["accent"], f"{index:02d}"),
                        _text(
                            150,
                            y + 52,
                            26,
                            p["text"],
                            _one_line(point, 940, 26),
                        ),
                        _rect(150, y + 92, 1030, 1, p["border"]),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 164),
                "\n".join(
                    [
                        _text(80, 82, 16, p["accent"], _one_line(sample.kicker, 720, 16), letter_spacing=1),
                        _text(80, 148, 38, p["text"], _one_line(sample.content_heading, 1030, 38)),
                        _rect(80, 180, 1120, 2, p["accent"]),
                    ]
                ),
            ),
            *rows,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _dark_tech_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 720, 58, max_lines=2)
    body = "\n".join(
        [
            _group(
                "brand",
                (80, 52, 600, 44),
                _circle(92, 76, 6, p["accent"])
                + "\n"
                + _text(112, 82, 15, p["text"], "NEXUS // 2026", weight="bold", letter_spacing=2),
            ),
            _group(
                "kicker",
                (80, 130, 760, 56),
                _rect(80, 132, 260, 36, p["surface"], rx=18, stroke=p["border"])
                + "\n"
                + _text(100, 156, 14, p["accent"], _one_line(sample.kicker, 220, 14)),
            ),
            _group(
                "title",
                (80, 196, 760, 260),
                _rect(80, 204, 90, 6, p["accent"])
                + "\n"
                + _text_lines(80, 300, 58, p["text"], title_lines, line_step=72, weight="bold"),
            ),
            _group(
                "subtitle",
                (80, 486, 720, 84),
                _text(80, 530, 24, p["muted"], _one_line(sample.subtitle, 660, 24)),
            ),
            _group(
                "telemetry",
                (900, 140, 300, 420),
                "\n".join(
                    [
                        _rect(900, 140, 300, 420, p["surface"], rx=16, stroke=p["border"]),
                        _rect(900, 140, 300, 4, p["accent"]),
                        _text(928, 190, 13, p["muted"], "SYSTEM STATUS", letter_spacing=1),
                        _text(928, 244, 30, p["accent"], "ONLINE", weight="bold"),
                        _rect(928, 276, 244, 1, p["border"]),
                        _rect(928, 306, 176, 8, p["accent"]),
                        _rect(928, 330, 220, 8, p["border"]),
                        _rect(928, 354, 132, 8, p["border"]),
                    ]
                ),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _dark_tech_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    for index, (x, point) in enumerate(zip((80, 470, 860), sample.points), start=1):
        y = 240
        point_lines = _wrap_text(point, 284, 23, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 280),
                "\n".join(
                    [
                        _rect(x, y, 340, 280, p["surface"], rx=16, stroke=p["border"]),
                        _rect(x, y, 64, 4, p["accent"]),
                        _text(x + 28, y + 56, 16, p["accent"], f"{index:02d}", weight="bold"),
                        _text_lines(
                            x + 28,
                            y + 136,
                            23,
                            p["text"],
                            point_lines,
                            line_step=30,
                            weight="bold",
                        ),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 142),
                "\n".join(
                    [
                        _text(80, 82, 16, p["accent"], _one_line(sample.kicker, 720, 16), letter_spacing=1),
                        _text(80, 148, 40, p["text"], _one_line(sample.content_heading, 1040, 40), weight="bold"),
                        _rect(80, 172, 120, 4, p["accent"]),
                    ]
                ),
            ),
            *cards,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _soft_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 740, 62, max_lines=2)
    body = "\n".join(
        [
            _group(
                "brand-pill",
                (80, 52, 360, 48),
                _rect(80, 52, 360, 48, p["surface"], rx=24, stroke=p["border"])
                + "\n"
                + _text(106, 82, 14, p["accent"], "SOFT / WORKSPACE", weight="bold", letter_spacing=1),
            ),
            _group(
                "kicker",
                (80, 130, 760, 44),
                _text(80, 160, 20, p["muted"], _one_line(sample.kicker, 700, 20)),
            ),
            _group(
                "title",
                (80, 200, 800, 270),
                _text_lines(80, 288, 62, p["text"], title_lines, line_step=78, weight="bold")
                + "\n"
                + _rect(80, 430, 120, 8, p["accent"], rx=4),
            ),
            _group(
                "subtitle",
                (80, 486, 760, 84),
                _text(80, 534, 24, p["muted"], _one_line(sample.subtitle, 700, 24)),
            ),
            _group(
                "ornament",
                (900, 120, 300, 320),
                _circle(1050, 280, 110, p["surface"], stroke=p["border"], stroke_width=2)
                + "\n"
                + _circle(1050, 280, 56, p["bg"], stroke=p["accent"], stroke_width=2)
                + "\n"
                + _circle(1050, 280, 10, p["accent"]),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _soft_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    for index, (x, point) in enumerate(zip((80, 470, 860), sample.points), start=1):
        y = 230
        point_lines = _wrap_text(point, 284, 23, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 300),
                "\n".join(
                    [
                        _rect(x, y, 340, 300, p["surface"], rx=20, stroke=p["border"]),
                        _circle(x + 52, y + 56, 24, p["accent"]),
                        _text(x + 52, y + 64, 14, "#FFFFFF", f"{index:02d}", weight="bold", anchor="middle"),
                        _text_lines(
                            x + 28,
                            y + 140,
                            23,
                            p["text"],
                            point_lines,
                            line_step=30,
                            weight="bold",
                        ),
                        _text(x + 28, y + 268, 13, p["muted"], "关键结论"),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 132),
                "\n".join(
                    [
                        _text(80, 88, 18, p["accent"], _one_line(sample.kicker, 720, 18)),
                        _text(80, 150, 40, p["text"], _one_line(sample.content_heading, 1040, 40), weight="bold"),
                    ]
                ),
            ),
            *cards,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _photo_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 600, 52, max_lines=2)
    body = "\n".join(
        [
            _group(
                "masthead",
                (80, 48, 580, 52),
                _text(80, 78, 14, p["accent"], "FIELD NOTES", weight="bold", letter_spacing=3)
                + "\n"
                + _rect(80, 94, 560, 1, p["border"]),
            ),
            _group(
                "kicker",
                (80, 140, 600, 50),
                _text(80, 172, 18, p["muted"], _one_line(sample.kicker, 560, 18)),
            ),
            _group(
                "title",
                (80, 200, 640, 240),
                _text_lines(80, 270, 52, p["text"], title_lines, line_step=66, weight="bold")
                + "\n"
                + _rect(80, 420, 80, 6, p["accent"]),
            ),
            _group(
                "subtitle",
                (80, 460, 600, 90),
                _text(80, 510, 22, p["muted"], _one_line(sample.subtitle, 550, 22)),
            ),
            _group(
                "photo",
                (740, 0, 540, 720),
                "\n".join(
                    [
                        _rect(740, 0, 540, 720, p["surface"], stroke=p["border"]),
                        _rect(740, 0, 8, 720, p["accent"]),
                        _circle(1010, 350, 150, "none", stroke=p["border"], stroke_width=2),
                        _text(780, 60, 13, p["accent"], "PORTRAIT / 2026", letter_spacing=2),
                        _text(780, 656, 14, p["muted"], "PHOTO DIRECTION"),
                    ]
                ),
            ),
            _footer(p, width=560),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _photo_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    for index, (x, point) in enumerate(zip((80, 470, 860), sample.points), start=1):
        y = 230
        point_lines = _wrap_text(point, 292, 22, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 330),
                "\n".join(
                    [
                        _rect(x, y, 340, 330, p["surface"], stroke=p["border"]),
                        _rect(x, y, 340, 120, p["bg"]),
                        _rect(x, y, 340, 4, p["accent"]),
                        _text(x + 24, y + 160, 16, p["accent"], f"{index:02d}", weight="bold"),
                        _text_lines(
                            x + 24,
                            y + 214,
                            22,
                            p["text"],
                            point_lines,
                            line_step=28,
                            weight="bold",
                        ),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 152),
                "\n".join(
                    [
                        _text(80, 82, 16, p["accent"], _one_line(sample.kicker, 720, 16), letter_spacing=1),
                        _text(80, 152, 38, p["text"], _one_line(sample.content_heading, 1030, 38), weight="bold"),
                        _rect(80, 178, 1120, 2, p["border"]),
                    ]
                ),
            ),
            *cards,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _academic_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 660, 56, max_lines=2)
    body = "\n".join(
        [
            _group(
                "masthead",
                (80, 48, 1120, 54),
                "\n".join(
                    [
                        _text(80, 74, 13, p["accent"], "JOURNAL OF DECISIONS", weight="bold", letter_spacing=1),
                        _text(1200, 74, 13, p["muted"], "FIG. 01", anchor="end"),
                        _rect(80, 92, 1120, 1, p["border"]),
                    ]
                ),
            ),
            _group(
                "kicker",
                (80, 140, 700, 50),
                _text(80, 172, 18, p["muted"], _one_line(sample.kicker, 640, 18)),
            ),
            _group(
                "title",
                (80, 200, 720, 250),
                _text_lines(80, 272, 56, p["text"], title_lines, line_step=68, weight="bold")
                + "\n"
                + _rect(80, 410, 80, 4, p["accent"]),
            ),
            _group(
                "subtitle",
                (80, 472, 700, 84),
                _text(80, 518, 22, p["muted"], _one_line(sample.subtitle, 640, 22)),
            ),
            _group(
                "figure",
                (840, 130, 360, 410),
                "\n".join(
                    [
                        _rect(840, 130, 360, 410, p["surface"], stroke=p["border"]),
                        _text(868, 172, 12, p["muted"], "FIG. 01 / SIGNAL", letter_spacing=1),
                        _rect(892, 410, 40, 90, p["border"]),
                        _rect(964, 350, 40, 150, p["accent"]),
                        _rect(1036, 290, 40, 210, p["text"]),
                        _text(868, 520, 13, p["muted"], "样本 = 3 项关键发现"),
                    ]
                ),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _academic_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    for index, (x, point) in enumerate(zip((80, 470, 860), sample.points), start=1):
        y = 230
        point_lines = _wrap_text(point, 292, 23, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 300),
                "\n".join(
                    [
                        _rect(x, y, 340, 300, p["surface"], stroke=p["border"]),
                        _rect(x, y, 340, 4, p["accent"]),
                        _text(x + 24, y + 56, 16, p["accent"], f"{index:02d}", weight="bold"),
                        _text_lines(
                            x + 24,
                            y + 120,
                            23,
                            p["text"],
                            point_lines,
                            line_step=30,
                            weight="bold",
                        ),
                        _text(x + 24, y + 268, 13, p["muted"], "关键发现"),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 150),
                "\n".join(
                    [
                        _text(80, 82, 16, p["accent"], "摘要 / 01", letter_spacing=1),
                        _text(80, 152, 40, p["text"], _one_line(sample.content_heading, 1040, 40), weight="bold"),
                        _rect(80, 180, 1120, 1, p["border"]),
                    ]
                ),
            ),
            *cards,
            _footer(p, label="资料：访谈与内部复盘 · Deck Designer"),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _keynote_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 880, 58, max_lines=2)
    body = "\n".join(
        [
            _group(
                "brand",
                (460, 48, 360, 40),
                _text(640, 74, 14, p["muted"], "KEYNOTE / 2026", anchor="middle", letter_spacing=2),
            ),
            _group(
                "kicker",
                (470, 120, 340, 50),
                _rect(470, 120, 340, 40, p["surface"], rx=20, stroke=p["border"])
                + "\n"
                + _text(640, 146, 14, p["accent"], _one_line(sample.kicker, 280, 14), anchor="middle"),
            ),
            _group(
                "hero",
                (140, 190, 1000, 330),
                "\n".join(
                    [
                        _rect(140, 190, 1000, 330, p["surface"], rx=32, stroke=p["border"]),
                        _text_lines(
                            640,
                            300,
                            58,
                            p["text"],
                            title_lines,
                            line_step=72,
                            weight="bold",
                        ),
                        _text(
                            640,
                            420,
                            24,
                            p["muted"],
                            _one_line(sample.subtitle, 860, 24),
                        ),
                    ]
                ),
                extra_attrs='text-anchor="middle"',
            ),
            _group(
                "glow-left",
                (80, 540, 260, 100),
                _rect(80, 570, 220, 8, p["accent"], rx=4)
                + "\n"
                + _circle(110, 600, 5, p["muted"]),
            ),
            _group(
                "glow-right",
                (940, 540, 260, 100),
                _rect(940, 570, 220, 8, p["accent"], rx=4)
                + "\n"
                + _circle(1170, 600, 5, p["muted"]),
            ),
            _footer(p, x=460, width=360, baseline=660, label="STYLE SAMPLE / 02"),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _keynote_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    cards: list[str] = []
    for index, (x, point) in enumerate(zip((80, 470, 860), sample.points), start=1):
        y = 220
        point_lines = _wrap_text(point, 284, 23, max_lines=2)
        cards.append(
            _group(
                f"point-{index:02d}",
                (x, y, 340, 320),
                "\n".join(
                    [
                        _rect(x, y, 340, 320, p["surface"], rx=20, stroke=p["border"]),
                        _rect(x + 28, y + 28, 64, 28, p["bg"], rx=14, stroke=p["border"]),
                        _text(x + 60, y + 47, 12, p["accent"], f"{index:02d}", weight="bold", anchor="middle"),
                        _text_lines(
                            x + 28,
                            y + 128,
                            23,
                            p["text"],
                            point_lines,
                            line_step=30,
                            weight="bold",
                        ),
                        _text(x + 28, y + 270, 12, p["muted"], "KEY IDEA", letter_spacing=1),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (140, 52, 1000, 120),
                _text(
                    640,
                    86,
                    16,
                    p["accent"],
                    _one_line(sample.kicker, 820, 16),
                    letter_spacing=1,
                )
                + "\n"
                + _text(
                    640,
                    148,
                    40,
                    p["text"],
                    _one_line(sample.content_heading, 900, 40),
                    weight="bold",
                ),
                extra_attrs='text-anchor="middle"',
            ),
            *cards,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


def _humanist_cover(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    title_lines = _wrap_text(sample.title, 760, 56, max_lines=2)
    body = "\n".join(
        [
            _group(
                "brand",
                (80, 48, 500, 44),
                _circle(92, 70, 5, p["accent"])
                + "\n"
                + _text(110, 78, 14, p["text"], "HUMAN / NOTES", weight="bold", letter_spacing=2),
            ),
            _group(
                "kicker",
                (80, 130, 760, 46),
                _text(80, 162, 20, p["muted"], _one_line(sample.kicker, 700, 20)),
            ),
            _group(
                "title",
                (80, 196, 820, 250),
                _text_lines(80, 276, 56, p["text"], title_lines, line_step=70)
                + "\n"
                + _path_underline(80, 408, 520, 404, p["accent"], 4),
            ),
            _group(
                "subtitle",
                (80, 472, 760, 84),
                _text(80, 518, 23, p["muted"], _one_line(sample.subtitle, 700, 23)),
            ),
            _group(
                "mark",
                (940, 160, 260, 320),
                _circle(1070, 300, 104, p["surface"], stroke=p["border"], stroke_width=2)
                + "\n"
                + _text(1070, 332, 90, p["accent"], "01", anchor="middle"),
            ),
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "cover", body)


def _humanist_content(style: dict[str, Any], sample: SampleContent) -> str:
    p = _palette(style)
    rows: list[str] = []
    for index, (y, point) in enumerate(
        zip((244, 370, 496), sample.points),
        start=1,
    ):
        rows.append(
            _group(
                f"point-{index:02d}",
                (80, y, 1120, 112),
                "\n".join(
                    [
                        _circle(108, y + 52, 24, p["surface"], stroke=p["border"], stroke_width=2),
                        _text(108, y + 60, 16, p["accent"], f"{index:02d}", weight="bold", anchor="middle"),
                        _text(156, y + 58, 25, p["text"], _one_line(point, 960, 25)),
                        _path_underline(156, y + 88, 1160, y + 86, p["border"], 2),
                    ]
                ),
            )
        )
    body = "\n".join(
        [
            _group(
                "header",
                (80, 52, 1120, 160),
                _text(80, 82, 16, p["accent"], _one_line(sample.kicker, 720, 16), letter_spacing=1)
                + "\n"
                + _text(80, 150, 38, p["text"], _one_line(sample.content_heading, 1030, 38))
                + "\n"
                + _path_underline(80, 180, 520, 176, p["accent"], 3),
            ),
            *rows,
            _footer(p),
        ]
    )
    return _svg_document(style, sample, "content", body)


_COVER_BUILDERS = {
    "swiss-minimal": _swiss_cover,
    "editorial": _editorial_cover,
    "dark-tech": _dark_tech_cover,
    "soft-rounded": _soft_cover,
    "photo-editorial": _photo_cover,
    "data-journalism": _academic_cover,
    "glassmorphism": _keynote_cover,
    "ink-notes": _humanist_cover,
}

_CONTENT_BUILDERS = {
    "swiss-minimal": _swiss_content,
    "editorial": _editorial_content,
    "dark-tech": _dark_tech_content,
    "soft-rounded": _soft_content,
    "photo-editorial": _photo_content,
    "data-journalism": _academic_content,
    "glassmorphism": _keynote_content,
    "ink-notes": _humanist_content,
}


def render_cover_svg(style: dict[str, Any], sample: SampleContent) -> str:
    visual_style = str(style.get("engine", {}).get("visual_style") or "")
    builder = _COVER_BUILDERS.get(visual_style, _swiss_cover)
    return builder(style, sample)


def render_content_svg(style: dict[str, Any], sample: SampleContent) -> str:
    visual_style = str(style.get("engine", {}).get("visual_style") or "")
    builder = _CONTENT_BUILDERS.get(visual_style, _swiss_content)
    return builder(style, sample)


BOARD_CSS = """
:root {
  --board-bg: #0d1016;
  --board-panel: #151a23;
  --board-line: #2a3240;
  --board-text: #e8edf4;
  --board-muted: #94a3b8;
  --board-accent: #8b5cf6;
  --board-good: #34d399;
  --board-warn: #fbbf24;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background:
    radial-gradient(circle at 15% 0%, rgba(139, 92, 246, 0.16), transparent 32rem),
    radial-gradient(circle at 90% 10%, rgba(56, 189, 248, 0.10), transparent 28rem),
    var(--board-bg);
  color: var(--board-text);
  font-family: "Segoe UI", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, sans-serif;
}
a { color: inherit; }
.page { max-width: 1900px; margin: 0 auto; padding: 48px 36px 72px; }
.masthead { display: flex; align-items: flex-end; justify-content: space-between; gap: 32px; margin-bottom: 32px; }
.eyebrow { color: var(--board-accent); font-size: 13px; font-weight: 700; letter-spacing: 0.18em; text-transform: uppercase; }
h1 { margin: 10px 0 8px; font-size: clamp(30px, 3vw, 52px); line-height: 1.1; letter-spacing: -0.02em; }
.lede { margin: 0; color: var(--board-muted); font-size: 17px; line-height: 1.7; max-width: 780px; }
.badge { display: inline-flex; align-items: center; gap: 8px; border: 1px solid var(--board-line); background: var(--board-panel); color: var(--board-muted); padding: 9px 13px; border-radius: 999px; font-size: 13px; white-space: nowrap; }
.badge strong { color: var(--board-text); }
.board { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; align-items: start; }
.candidate { background: var(--board-panel); border: 1px solid var(--board-line); border-radius: 22px; padding: 20px; box-shadow: 0 18px 60px rgba(0,0,0,0.24); }
.candidate.selected { border-color: rgba(52, 211, 153, 0.65); box-shadow: 0 0 0 2px rgba(52, 211, 153, 0.12), 0 18px 60px rgba(0,0,0,0.24); }
.candidate-head { display: flex; gap: 14px; align-items: flex-start; margin-bottom: 18px; }
.candidate-index { width: 42px; height: 42px; flex: 0 0 42px; display: grid; place-items: center; border-radius: 13px; background: #202735; color: var(--board-accent); font-weight: 800; font-size: 16px; }
.candidate h2 { margin: 2px 0 5px; font-size: 22px; line-height: 1.2; }
.candidate-sub { margin: 0; color: var(--board-muted); font-size: 13px; line-height: 1.5; word-break: break-word; }
.selected-pill { display: inline-block; margin-top: 7px; padding: 4px 8px; border-radius: 999px; background: rgba(52, 211, 153, 0.12); color: var(--board-good); font-size: 11px; font-weight: 700; letter-spacing: 0.08em; }
.preview { display: grid; gap: 14px; }
.preview figure { margin: 0; border-radius: 14px; overflow: hidden; background: #090b10; border: 1px solid var(--board-line); }
.preview figcaption { display: flex; justify-content: space-between; gap: 12px; color: var(--board-muted); font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; padding: 9px 11px; border-bottom: 1px solid var(--board-line); }
.preview svg { display: block; width: 100%; height: auto; }
.section { margin-top: 20px; padding-top: 18px; border-top: 1px solid var(--board-line); }
.section h3 { margin: 0 0 12px; color: var(--board-muted); font-size: 11px; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase; }
.swatches { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.swatch { min-width: 0; border: 1px solid var(--board-line); border-radius: 10px; overflow: hidden; }
.swatch-color { height: 40px; }
.swatch-label { padding: 7px 8px; font-size: 10px; color: var(--board-muted); display: flex; justify-content: space-between; gap: 5px; }
.swatch-label code { color: var(--board-text); font-size: 10px; }
.contrast { display: grid; gap: 7px; }
.contrast-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: 12px; color: var(--board-muted); }
.contrast-row code { color: var(--board-text); font-size: 11px; }
.ratio { font-variant-numeric: tabular-nums; font-weight: 700; }
.ratio.pass { color: var(--board-good); }
.ratio.decor { color: var(--board-warn); }
.scale { display: grid; gap: 6px; }
.scale-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; border-bottom: 1px dashed rgba(148,163,184,0.18); padding-bottom: 5px; }
.scale-row:last-child { border-bottom: 0; }
.scale-name { color: var(--board-muted); font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; }
.scale-size { font-weight: 700; font-size: 13px; font-variant-numeric: tabular-nums; }
.font-pair { margin: 10px 0 0; color: var(--board-text); font-size: 13px; line-height: 1.6; }
.meta-list { display: grid; gap: 7px; font-size: 12px; line-height: 1.55; }
.meta-row { display: grid; grid-template-columns: 92px minmax(0, 1fr); gap: 9px; }
.meta-row dt { color: var(--board-muted); }
.meta-row dd { margin: 0; color: var(--board-text); word-break: break-word; }
.command { margin-top: 18px; border: 1px solid var(--board-line); border-radius: 12px; background: #0c1017; padding: 11px 12px; }
.command p { margin: 0 0 6px; color: var(--board-muted); font-size: 10px; letter-spacing: 0.12em; text-transform: uppercase; }
.command code { display: block; color: #c4b5fd; font-family: Consolas, "Microsoft YaHei", monospace; font-size: 11px; line-height: 1.6; overflow-wrap: anywhere; }
.footnote { margin-top: 32px; color: var(--board-muted); font-size: 12px; line-height: 1.7; }
@media (max-width: 1320px) {
  .board { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 860px) {
  .page { padding: 28px 18px 48px; }
  .masthead { display: block; }
  .board { grid-template-columns: 1fr; }
}
"""


def _contrast_rows(style: dict[str, Any]) -> list[dict[str, Any]]:
    p = _palette(style)
    definitions = (
        ("正文 / 背景", "text", "bg", 4.5),
        ("次级 / 背景", "muted", "bg", 3.0),
        ("正文 / 卡片", "text", "surface", 4.5),
        ("强调 / 背景", "accent", "bg", None),
    )
    rows: list[dict[str, Any]] = []
    for label, foreground, background, threshold in definitions:
        ratio = wcag_contrast_ratio(p[foreground], p[background])
        if threshold is None:
            status = "decor"
        else:
            status = "pass" if ratio >= threshold else "fail"
        rows.append(
            {
                "label": label,
                "foreground": p[foreground],
                "background": p[background],
                "ratio": ratio,
                "threshold": threshold,
                "status": status,
            }
        )
    return rows


def _type_scale(style: dict[str, Any]) -> dict[str, int]:
    type_spec = style.get("type") if isinstance(style.get("type"), dict) else {}
    body = int(type_spec.get("body_px") or 24)
    scale = float(type_spec.get("scale") or 1.333)
    return {
        "hero": round(body * scale**3),
        "title": round(body * scale**2),
        "subtitle": round(body * scale),
        "body": body,
        "kicker": max(14, round(body / scale)),
        "caption": max(12, round(body * 0.65)),
    }


def _panel_html(
    entry: dict[str, Any],
    *,
    deck: Path,
    selected_slug: str | None,
) -> str:
    style = entry["style"]
    palette = _palette(style)
    slug = html.escape(str(entry["slug"]), quote=True)
    selected = entry["slug"] == selected_slug
    selected_html = (
        '<span class="selected-pill">已选定 / SELECTED</span>'
        if selected
        else ""
    )
    cover_svg = entry.get("cover_svg") or ""
    content_svg = entry.get("content_svg") or ""
    if not cover_svg:
        cover_svg = '<div class="preview-empty">Cover SVG 尚未生成</div>'
    if not content_svg:
        content_svg = '<div class="preview-empty">Content SVG 尚未生成</div>'

    swatch_names = (
        ("bg", "背景", palette["bg"]),
        ("text", "正文", palette["text"]),
        ("muted", "次级", palette["muted"]),
        ("accent", "强调", palette["accent"]),
        ("surface", "卡片", palette["surface"]),
        ("border", "描边", palette["border"]),
    )
    swatches = "".join(
        (
            '<div class="swatch">'
            f'<div class="swatch-color" style="background:{html.escape(color)}"></div>'
            '<div class="swatch-label">'
            f"<span>{html.escape(label)}</span>"
            f"<code>{html.escape(color)}</code>"
            "</div></div>"
        )
        for key, label, color in swatch_names
    )

    contrast_rows = _contrast_rows(style)
    contrast_html = "".join(
        (
            '<div class="contrast-row">'
            f"<span>{html.escape(row['label'])}</span>"
            f'<span class="ratio {row["status"]}">{row["ratio"]:.2f}:1</span>'
            "</div>"
        )
        for row in contrast_rows
    )

    scale = _type_scale(style)
    scale_html = "".join(
        (
            '<div class="scale-row">'
            f'<span class="scale-name">{name}</span>'
            f'<span class="scale-size">{size}px</span>'
            "</div>"
        )
        for name, size in (
            ("Hero", scale["hero"]),
            ("Title", scale["title"]),
            ("Subtitle", scale["subtitle"]),
            ("Body", scale["body"]),
            ("Kicker", scale["kicker"]),
            ("Caption", scale["caption"]),
        )
    )

    type_spec = style.get("type") if isinstance(style.get("type"), dict) else {}
    font_pair = f"{type_spec.get('latin', '—')} + {type_spec.get('cjk', '—')}"
    engine_spec = style.get("engine") if isinstance(style.get("engine"), dict) else {}
    command = (
        'python skill/deck-designer/scripts/style_samples.py '
        f'"{deck}" --select "{entry["slug"]}"'
    )
    return f"""
<article class="candidate{' selected' if selected else ''}" id="candidate-{slug}">
  <header class="candidate-head">
    <div class="candidate-index">{entry['index']:02d}</div>
    <div>
      <h2>{html.escape(str(entry.get('name') or entry['slug']))}</h2>
      <p class="candidate-sub">{html.escape(str(entry['preset']))} · {html.escape(str(engine_spec.get('visual_style', '—')))} / {html.escape(str(engine_spec.get('mode', '—')))}</p>
      {selected_html}
    </div>
  </header>
  <div class="preview">
    <figure>
      <figcaption><span>Cover</span><span>01_cover.svg</span></figcaption>
      {cover_svg}
    </figure>
    <figure>
      <figcaption><span>Content</span><span>02_content.svg</span></figcaption>
      {content_svg}
    </figure>
  </div>
  <section class="section">
    <h3>Palette</h3>
    <div class="swatches">{swatches}</div>
  </section>
  <section class="section">
    <h3>WCAG Contrast</h3>
    <div class="contrast">{contrast_html}</div>
  </section>
  <section class="section">
    <h3>Typography Scale</h3>
    <div class="scale">{scale_html}</div>
    <p class="font-pair">{html.escape(str(font_pair))}</p>
  </section>
  <section class="section">
    <h3>Direction</h3>
    <dl class="meta-list">
      <div class="meta-row"><dt>visual_style</dt><dd>{html.escape(str(engine_spec.get('visual_style', '—')))}</dd></div>
      <div class="meta-row"><dt>mode</dt><dd>{html.escape(str(engine_spec.get('mode', '—')))}</dd></div>
      <div class="meta-row"><dt>motion_language</dt><dd>{html.escape(str(style.get('motion_language', '—')))}</dd></div>
      <div class="meta-row"><dt>shape</dt><dd>{html.escape(str(style.get('shape_language', '—')))}</dd></div>
      <div class="meta-row"><dt>image</dt><dd>{html.escape(str(style.get('image_direction', '—')))}</dd></div>
    </dl>
  </section>
  <div class="command">
    <p>Select this style</p>
    <code>{html.escape(command)}</code>
  </div>
</article>
"""


def render_comparison_board(
    deck_dir: Path | str,
    sample: SampleContent,
    candidates: Sequence[dict[str, Any]],
    *,
    selected_slug: str | None = None,
) -> str:
    """Render the self-contained G2 comparison HTML."""

    deck = Path(deck_dir).expanduser().resolve()
    panels = "\n".join(
        _panel_html(entry, deck=deck, selected_slug=selected_slug)
        for entry in candidates
    )
    selected_note = (
        f"当前已选定：{html.escape(selected_slug)}"
        if selected_slug
        else "尚未选定；用每张卡片底部的命令写入 style.json。"
    )
    title = html.escape(sample.title)
    subtitle = html.escape(sample.subtitle)
    kicker = html.escape(sample.kicker)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>G2 风格样稿 · {title}</title>
<style>{BOARD_CSS}</style>
</head>
<body>
<main class="page">
  <header class="masthead">
    <div>
      <div class="eyebrow">Deck Designer · Gate G2</div>
      <h1>{title}</h1>
      <p class="lede">{kicker} · {subtitle}</p>
    </div>
    <div class="badge"><strong>{len(candidates)}</strong> 个候选 · {selected_note}</div>
  </header>
  <section class="board">
  {panels}
  </section>
  <p class="footnote">
    样稿使用真实内容占位，并以 ppt-master Quick 规范 SVG 生成；页面中的字体栈已替换为 PowerPoint 安全字体。
    浏览器里的字体渲染可能与最终 PowerPoint 略有差异，最终以 G2 选定的 style.json 为准。
    对比度按 WCAG 2.1 计算；强调色对背景通常用于装饰，不作为正文阅读门槛。
  </p>
</main>
</body>
</html>
"""


def _public_candidate(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "index": entry.get("index"),
        "slug": entry.get("slug"),
        "preset": entry.get("preset"),
        "name": entry.get("name"),
        "source": entry.get("source"),
        "cover": entry.get("cover"),
        "content": entry.get("content"),
        "style": copy.deepcopy(entry.get("style")),
    }


def generate_style_samples(
    deck_dir: Path | str,
    candidates: Sequence[Any] | str | Path | None = None,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    points: Sequence[str] | str | None = None,
) -> dict[str, Any]:
    """Generate cover/content SVGs and the side-by-side comparison board."""

    deck = Path(deck_dir).expanduser().resolve()
    deck.mkdir(parents=True, exist_ok=True)
    sample = extract_sample_text(
        deck,
        title=title,
        subtitle=subtitle,
        points=points,
    )
    resolved = _resolve_candidates(candidates, deck)
    sample_root = deck / "style_samples"
    sample_root.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []
    for candidate in resolved:
        slug = candidate["slug"]
        candidate_root = sample_root / slug
        svg_dir = candidate_root / "svg_output"
        validation_dir = candidate_root / "validation"
        svg_dir.mkdir(parents=True, exist_ok=True)
        validation_dir.mkdir(parents=True, exist_ok=True)
        cover_svg = render_cover_svg(candidate["style"], sample)
        content_svg = render_content_svg(candidate["style"], sample)
        cover_path = svg_dir / SAMPLE_FILES[0]
        content_path = svg_dir / SAMPLE_FILES[1]
        cover_path.write_text(cover_svg, encoding="utf-8")
        content_path.write_text(content_svg, encoding="utf-8")
        entries.append(
            {
                "index": candidate["index"],
                "slug": slug,
                "preset": candidate["preset"],
                "name": candidate["name"],
                "source": candidate["source"],
                "cover": str(cover_path),
                "content": str(content_path),
                "cover_svg": cover_svg,
                "content_svg": content_svg,
                "style": candidate["style"],
            }
        )

    manifest = {
        "version": 1,
        "deck": str(deck),
        "sample": sample.to_dict(),
        "selected": None,
        "candidates": [
            {
                "index": entry["index"],
                "slug": entry["slug"],
                "preset": entry["preset"],
                "name": entry["name"],
                "source": entry["source"],
                "cover": entry["cover"],
                "content": entry["content"],
                "style": entry["style"],
            }
            for entry in entries
        ],
    }
    _write_json(sample_root / "candidates.json", manifest)
    index_path = sample_root / "index.html"
    index_path.write_text(
        render_comparison_board(deck, sample, entries),
        encoding="utf-8",
    )
    return {
        "ok": True,
        "deck": str(deck),
        "index": str(index_path),
        "manifest": str(sample_root / "candidates.json"),
        "sample": sample.to_dict(),
        "candidates": [_public_candidate(entry) for entry in entries],
    }


def _match_candidate(
    entries: Sequence[dict[str, Any]],
    selection: str | int,
) -> dict[str, Any]:
    if not entries:
        raise StyleSampleError("no generated style candidates are available")
    index: int | None = None
    if isinstance(selection, int) and not isinstance(selection, bool):
        index = selection
    elif isinstance(selection, str) and selection.strip().isdigit():
        index = int(selection.strip())
    if index is not None:
        if index < 1 or index > len(entries):
            raise StyleSampleError(
                f"selection index {index} is out of range 1..{len(entries)}"
            )
        return entries[index - 1]

    needle = str(selection).strip().casefold()
    for entry in entries:
        values = {
            str(entry.get("slug") or "").casefold(),
            str(entry.get("preset") or "").casefold(),
            str(entry.get("name") or "").casefold(),
        }
        source = entry.get("source")
        if source:
            values.add(Path(str(source)).stem.casefold())
        if needle in values:
            return entry
    choices = ", ".join(
        f"{entry.get('index')}:{entry.get('slug')}" for entry in entries
    )
    raise StyleSampleError(
        f"unknown style selection {selection!r}; choose one of {choices}"
    )


def _hydrate_entries(entries: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    hydrated: list[dict[str, Any]] = []
    for entry in entries:
        item = copy.deepcopy(entry)
        for key in ("cover", "content"):
            path = item.get(key)
            item[f"{key}_svg"] = (
                Path(str(path)).read_text(encoding="utf-8")
                if path and Path(str(path)).is_file()
                else ""
            )
        item["style"] = _validate_style_dict(
            item.get("style") or {},
            f"candidate {item.get('index')}",
        )
        hydrated.append(item)
    return hydrated


def select_style(
    deck_dir: Path | str,
    selection: str | int,
    candidates: Sequence[Any] | str | Path | None = None,
) -> dict[str, Any]:
    """Persist the selected candidate as ``<deck>/style.json``."""

    deck = Path(deck_dir).expanduser().resolve()
    sample_root = deck / "style_samples"
    manifest_path = sample_root / "candidates.json"
    manifest = _read_json(manifest_path)

    if candidates is None:
        if not manifest or not manifest.get("candidates"):
            raise StyleSampleError(
                "no style candidates found; run style_samples.py first or pass candidates"
            )
        entries = _hydrate_entries(manifest["candidates"])
        sample = (
            SampleContent.from_dict(manifest["sample"])
            if isinstance(manifest.get("sample"), dict)
            else extract_sample_text(deck)
        )
    else:
        resolved = _resolve_candidates(candidates, deck)
        entries = []
        for candidate in resolved:
            candidate_root = sample_root / candidate["slug"]
            cover_path = candidate_root / "svg_output" / SAMPLE_FILES[0]
            content_path = candidate_root / "svg_output" / SAMPLE_FILES[1]
            entries.append(
                {
                    "index": candidate["index"],
                    "slug": candidate["slug"],
                    "preset": candidate["preset"],
                    "name": candidate["name"],
                    "source": candidate["source"],
                    "cover": str(cover_path),
                    "content": str(content_path),
                    "story_style": None,
                    "style": candidate["style"],
                }
            )
        entries = _hydrate_entries(entries)
        sample = (
            SampleContent.from_dict(manifest["sample"])
            if manifest and isinstance(manifest.get("sample"), dict)
            else extract_sample_text(deck)
        )

    selected = _match_candidate(entries, selection)
    style = _validate_style_dict(
        copy.deepcopy(selected["style"]),
        f"selected candidate {selected.get('slug')}",
    )
    style_path = deck / "style.json"
    _write_json(style_path, style)
    validation = validate_file(style_path, "style")
    if not validation.ok:
        try:
            style_path.unlink()
        except OSError:
            pass
        detail = "\n".join(f"- {error}" for error in validation.errors)
        raise StyleSampleError(f"style.json failed validation:\n{detail}")

    manifest = manifest or {}
    manifest.update(
        {
            "version": 1,
            "deck": str(deck),
            "sample": sample.to_dict(),
            "selected": selected["slug"],
            "candidates": [
                {
                    "index": entry["index"],
                    "slug": entry["slug"],
                    "preset": entry["preset"],
                    "name": entry["name"],
                    "source": entry["source"],
                    "cover": entry["cover"],
                    "content": entry["content"],
                    "style": entry["style"],
                }
                for entry in entries
            ],
        }
    )
    _write_json(manifest_path, manifest)
    if any(Path(str(entry.get("cover") or "")).is_file() for entry in entries):
        index_path = sample_root / "index.html"
        index_path.write_text(
            render_comparison_board(
                deck,
                sample,
                entries,
                selected_slug=selected["slug"],
            ),
            encoding="utf-8",
        )
    return {
        "ok": True,
        "deck": str(deck),
        "selection": selection,
        "slug": selected["slug"],
        "preset": selected["preset"],
        "name": selected["name"],
        "path": str(style_path),
        "style": style,
        "validation": validation.to_dict(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate three ppt-master Quick SVG style samples and a side-by-side "
            "G2 comparison board."
        )
    )
    parser.add_argument(
        "deck_dir",
        nargs="?",
        help="working deck directory (contains or will contain outline.md / brief.json)",
    )
    parser.add_argument(
        "--presets",
        help=(
            "comma-separated preset names or style JSON paths; "
            "default: swiss-minimal,warm-editorial,dark-tech"
        ),
    )
    parser.add_argument(
        "--select",
        help="candidate slug or 1-based index to persist as <deck>/style.json",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="print the built-in preset inventory and exit",
    )
    parser.add_argument("--title", help="override the cover title")
    parser.add_argument("--subtitle", help="override the cover subtitle")
    parser.add_argument(
        "--points",
        help="override the three content points, separated by | or newlines",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def _print_preset_list(as_json: bool) -> None:
    infos = [preset_info(name) for name in list_presets()]
    if as_json:
        print(
            json.dumps(
                {"ok": True, "presets": infos},
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    print("Built-in style presets:")
    for info in infos:
        print(
            f"- {info['name']}: {info['display_name']} "
            f"({info['visual_style']} / {info['mode']}, "
            f"motion={info['motion_language']})"
        )


def _print_generation_summary(result: dict[str, Any], selection: dict[str, Any] | None) -> None:
    print(f"[OK] style samples: {result['index']}")
    for candidate in result.get("candidates", []):
        print(
            f"  {candidate['index']}. {candidate['slug']} "
            f"({candidate['preset']}) -> "
            f"{candidate['cover']} | {candidate['content']}"
        )
    if selection:
        print(
            f"[OK] selected {selection['slug']} -> {selection['path']}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list_presets:
        _print_preset_list(args.json)
        return 0
    if not args.deck_dir:
        parser.error("deck_dir is required unless --list-presets is used")
    deck = Path(args.deck_dir).expanduser().resolve()
    if not deck.is_dir():
        message = f"deck directory does not exist: {deck}"
        if args.json:
            print(json.dumps({"ok": False, "errors": [message]}, ensure_ascii=False))
        else:
            print(f"ERROR: {message}", file=sys.stderr)
        return 1

    selection: dict[str, Any] | None = None
    try:
        manifest_path = deck / "style_samples" / "candidates.json"
        existing = _read_json(manifest_path)
        select_only = (
            bool(args.select)
            and not args.presets
            and not args.title
            and not args.subtitle
            and not args.points
            and bool(existing and existing.get("candidates"))
        )
        if select_only:
            selection = select_style(deck, args.select or "")
            result = {
                "ok": True,
                "deck": str(deck),
                "index": str(deck / "style_samples" / "index.html"),
                "manifest": str(manifest_path),
                "sample": (existing or {}).get("sample"),
                "candidates": [
                    _public_candidate(entry)
                    for entry in _hydrate_entries((existing or {}).get("candidates", []))
                ],
            }
        else:
            result = generate_style_samples(
                deck,
                candidates=args.presets,
                title=args.title,
                subtitle=args.subtitle,
                points=args.points,
            )
            if args.select:
                selection = select_style(deck, args.select)
    except (StyleSampleError, OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    payload = dict(result)
    if selection:
        payload["selection"] = selection
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_generation_summary(result, selection)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())







