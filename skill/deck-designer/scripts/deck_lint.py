#!/usr/bin/env python3
"""Stage 7b design-rule linter for deck-designer.

The linter checks the design-facing invariants that the ppt-master technical
quality gate does not cover: narrative rhythm, text density, type hierarchy,
WCAG contrast, motion discipline, group alignment, and module-bounds overlap.
Every finding names the layer that must be repaired, so an automated repair
loop never edits the wrong artifact.

    python deck_lint.py work/my-deck
    python deck_lint.py work/my-deck --json -o validation/deck_lint.json \
        --md qa-report.md
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from xml.etree import ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import reading_checks  # noqa: E402
import style_registry  # noqa: E402
from slide_selector import resolve_slide_ids  # noqa: E402
from validate import wcag_contrast_ratio  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
MOTION_REFERENCE_DIR = SKILL_DIR / "references" / "motion"
DEFAULT_LINT_PATH = Path("validation") / "deck_lint.json"

MAX_TRANSITION_KINDS = 4
OWNING_LAYERS = ("outline", "style", "storyboard", "svg", "motion")
OWNING_LAYER_SET = frozenset(OWNING_LAYERS)
SEVERITIES = ("error", "warning")

DENSITY_BUDGETS = {
    "anchor": 50.0,
    "breathing": 100.0,
    "dense": 180.0,
}
DENSITY_ERROR_RATIO = 1.25
CUTOUT_PER_SLIDE_LIMIT = 2
CUTOUT_OVER_TEXT_MAX_OPACITY = 0.35
CUTOUT_ASPECT_TOLERANCE = 0.03
_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
HEADLINE_WARNING_UNITS = 32.0
HEADLINE_ERROR_UNITS = 45.0

CHROME_ROLES = frozenset(
    {
        "background",
        "chrome",
        "decoration",
        "footer",
        "header",
        "logo",
        "page-number",
        "watermark",
    }
)

FORBIDDEN_AMATEUR_EFFECTS = frozenset(
    {
        "entrance_bounce",
        "entrance_spinner",
        "emphasis_spin",
        "entrance_boomerang",
        "entrance_pinwheel",
        "entrance_whip",
        "entrance_spiral",
    }
)

# Anti-template aesthetic lint thresholds. Overridable per deck via
# style.json `lint_overrides` (and tightened by style.json `forbidden` / `type.roles`).
DEFAULT_LINT_CONFIG: dict[str, Any] = {
    "min_caption_px": 16.0,
    "min_body_px": 20.0,
    "min_footer_px": 12.0,
    "body_text_min_units": 8.0,
    "max_text_blocks_warn": 6,
    "max_text_blocks_error": 9,
    "text_cluster_y_gap_px": 56.0,
    "text_cluster_x_gap_px": 48.0,
    "max_cards_per_slide": 3,
    "nested_card_warn_depth": 2,
    "nested_card_error_depth": 3,
    "max_pill_tags_per_slide": 2,
    "pill_max_height_px": 40.0,
    "pill_min_rx_ratio": 0.4,
    "kicker_max_slide_ratio": 0.30,
    "kicker_max_font_px": 22.0,
    "max_content_coverage": 0.65,
    "safe_margin_x": 64.0,
    "safe_margin_y": 48.0,
    "max_consecutive_similar": 2,
    "diversity_min_slides": 6,
    "progress_bar_max_height_px": 24.0,
    "progress_bar_min_width_px": 60.0,
    "progress_bar_decor_severity": "warning",
    # Calibrated against the 32 flagship exemplars (max bottom-empty 0.25,
    # max internal gap 0.16 of the safe height): anything beyond reads as a hole.
    "vertical_balance_max_top_ratio": 0.75,
    "vertical_balance_min_bottom_empty_ratio": 0.27,
    "vertical_balance_max_internal_gap_ratio": 0.19,
    # M12.3 copy discipline (active only when storyboard slides declare `copy`)
    "hero_min_ratio": 1.25,
    "max_emphasis_runs": 2,
    # M12.3 fact tracing (active only when content_map.json exists)
    "fact_trace_severity": "warning",
    # M13 visual carriers and spacing (active only when storyboard slides declare `visual`).
    # Calibrated on the 32 flagship exemplars, see page_visuals.py.
    "max_type_only_run": 2,
    "layout_repeat_similarity": 0.80,
    # Same kind of chart again and again (M14 PR W): in a row, and in the whole deck.
    "max_chart_form_run": 2,
    "max_chart_form_pages": 3,
    # A column that stops this far above the footer. Calibrated on 75 pages scored by a blind judge.
    "column_max_empty_ratio": 0.40,
    "column_gutter_px": 40.0,
    "column_min_width_px": 260.0,  # narrower ones are items of a row or vertical titles
    "crowding_label_ratio": 0.40,
    "crowding_display_ratio": 0.20,
    "crowding_display_px": 96.0,
    "unit_gap_ratio": 1.0,
    "unit_number_min_px": 40.0,
    # M14 whitespace and rhythm, same switch. Problem pages against 48 exemplars: 56-61 px of gap
    # (exemplars never put a big number, a picture and a third block in one row); 27% more room
    # below than above on a colour block (exemplars <= 17%).
    "column_min_gap_px": 64.0,
    "colour_block_max_lopsided_ratio": 0.20,
    "max_bleed_pages": 2,
}

_GENERIC_FONT_FAMILIES = frozenset(
    {
        "sans-serif",
        "serif",
        "monospace",
        "cursive",
        "fantasy",
        "system-ui",
        "ui-sans-serif",
        "ui-serif",
        "ui-monospace",
        "emoji",
        "math",
        "fangsong",
    }
)
_FULLWIDTH_RE = re.compile(
    r"[\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af\uff00-\uffef]"
)
_PAGE_NUMBER_RE = re.compile(r"^\s*\d{1,3}\s*/\s*\d{1,3}\s*$")
_CHART_ID_TOKENS = ("chart", "graph", "plot", "histogram", "sparkline")
_DIAGRAM_ID_RE = re.compile(r"^(?:.+-)?diagram(?:-(?:[rn]\d+(?:-focus)?))?$")  # written by diagram_kit.py
_AXIS_START_RE = re.compile(r"^[横纵]轴从 \S+ 起$")  # written by chart_kit.py
_CHART_PIECE_RE = re.compile(r"^((?:.+-)?(?:chart|diagram))-(?:ref|[rcpn]\d+(?:-focus)?)$")  # written by chart_kit.py, diagram_kit.py
_CHART_GROUP_RE = re.compile(r"^((?:.+-)?(?:chart|diagram))(-(?:ref|[rcpn]\d+(?:-focus)?))?$")
_CHART_ROLES = frozenset({"chart", "data-viz", "graph"})
_FOOTER_ID_TOKENS = ("footer", "page")
_FOLIO_ID_TOKENS = ("folio", "margin-rule", "backdrop", "chrome")
_KICKER_ID_TOKENS = ("kicker", "eyebrow")
_CAPTION_ROLES = frozenset({"header", "footer", "decoration"})
_CAPTION_ID_TOKENS = ("kicker", "eyebrow", "caption", "source", "footnote", "credit")
_NON_CONTENT_ID_TOKENS = (
    "header",
    "footer",
    "decoration",
    "caption",
    "source",
    "footnote",
    "credit",
    "masthead",
    "folio",
    "page-number",
)
_VERTICAL_BALANCE_EXEMPT_ARCHETYPES = frozenset(
    {"statement", "section-break", "cover-hero", "closing-cta"}
)

_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
)
_LATIN_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s*[, ]\s*([0-9.]+)\s*[, ]\s*([0-9.]+)"
    r"(?:\s*[,/]\s*[0-9.]+)?\s*\)$",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)")
_SLIDE_FILE_RE = re.compile(r"([0-9]{2,3}_[a-z0-9_-]+)\.svg")

_NAMED_COLORS = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "blue": "#0000FF",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#C0C0C0",
    "lightgray": "#D3D3D3",
    "lightgrey": "#D3D3D3",
    "darkgray": "#A9A9A9",
    "darkgrey": "#A9A9A9",
    "navy": "#000080",
    "orange": "#FFA500",
    "yellow": "#FFFF00",
    "purple": "#800080",
    "teal": "#008080",
    "maroon": "#800000",
    "olive": "#808000",
    "lime": "#00FF00",
    "aqua": "#00FFFF",
    "cyan": "#00FFFF",
    "fuchsia": "#FF00FF",
    "magenta": "#FF00FF",
}


@dataclass
class LintFinding:
    """One actionable design-rule violation."""

    code: str
    severity: str
    owning_layer: str
    message: str
    slide_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"invalid severity: {self.severity!r}")
        if self.owning_layer not in OWNING_LAYER_SET:
            raise ValueError(f"invalid owning_layer: {self.owning_layer!r}")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "owning_layer": self.owning_layer,
            "message": self.message,
        }
        if self.slide_id is not None:
            payload["slide_id"] = self.slide_id
        if self.details:
            payload["details"] = self.details
        return payload


@dataclass
class LintReport:
    """Aggregate lint result consumed by the CLI and the G4 QA report."""

    ok: bool
    findings: list[LintFinding]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "findings": [finding.to_dict() for finding in self.findings],
            "summary": dict(self.summary),
        }


@dataclass(frozen=True)
class _TextBox:
    element: ET.Element
    ancestors: tuple[ET.Element, ...]
    chrome: bool
    hidden: bool
    tx: float
    ty: float
    sx: float
    sy: float


@dataclass(frozen=True)
class _TextLayout:
    box: _TextBox
    text: str
    font_size: float
    left: float
    top: float
    right: float
    bottom: float
    parent_group: ET.Element | None
    in_decoration: bool

    @property
    def cx(self) -> float:
        return (self.left + self.right) * 0.5

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) * 0.5


@dataclass(frozen=True)
class _RectInfo:
    index: int
    element: ET.Element
    ancestors: tuple[ET.Element, ...]
    left: float
    top: float
    right: float
    bottom: float
    rx: float
    fill_raw: str | None
    has_fill: bool
    has_stroke: bool
    in_decoration: bool
    in_chart: bool
    in_footer: bool
    opacity: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _style_properties(element: ET.Element) -> dict[str, str]:
    raw = element.get("style")
    if not raw:
        return {}
    properties: dict[str, str] = {}
    for declaration in raw.split(";"):
        if ":" not in declaration:
            continue
        name, value = declaration.split(":", 1)
        properties[name.strip().casefold()] = value.strip()
    return properties


def _attribute(element: ET.Element, name: str) -> str | None:
    value = element.get(name)
    if value is not None:
        return value.strip()
    styled = _style_properties(element).get(name.casefold())
    return styled.strip() if styled is not None else None


def _effective_attribute(
    element: ET.Element,
    ancestors: tuple[ET.Element, ...],
    name: str,
) -> str | None:
    value = _attribute(element, name)
    if value is not None:
        return value
    for ancestor in reversed(ancestors):
        value = _attribute(ancestor, name)
        if value is not None:
            return value
    return None


def _number(value: Any, default: float | None = None) -> float | None:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        match = _NUMBER_RE.search(str(value))
        if not match:
            return default
        number = float(match.group(0))
    if number != number or math.isinf(number):
        return default
    return number


def _attribute_number(
    element: ET.Element,
    ancestors: tuple[ET.Element, ...],
    name: str,
    default: float | None = None,
) -> float | None:
    return _number(_effective_attribute(element, ancestors, name), default)


def _normalize_color(value: str | None) -> str | None:
    if value is None:
        return None
    color = value.strip()
    if not color or color.casefold() in {"none", "transparent", "inherit", "currentcolor"}:
        return None
    lowered = color.casefold()
    if lowered in _NAMED_COLORS:
        return _NAMED_COLORS[lowered]
    match = _RGB_RE.fullmatch(color)
    if match:
        channels = []
        for component in match.groups():
            channel = int(round(float(component)))
            channels.append(max(0, min(255, channel)))
        return "#{:02X}{:02X}{:02X}".format(*channels)
    match = _HEX_RE.fullmatch(color)
    if not match:
        return None
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(component * 2 for component in digits)
    return "#" + digits.upper()


def _apply_transform(
    transform: str | None,
    tx: float,
    ty: float,
    sx: float,
    sy: float,
) -> tuple[float, float, float, float]:
    if not transform:
        return tx, ty, sx, sy
    for name, raw_arguments in re.findall(
        r"(translate|scale|matrix)\s*\(([^)]*)\)",
        transform,
        flags=re.IGNORECASE,
    ):
        values = [
            float(value)
            for value in re.split(r"[\s,]+", raw_arguments.strip())
            if value
        ]
        lowered = name.casefold()
        if lowered == "translate" and values:
            dx = values[0]
            dy = values[1] if len(values) > 1 else 0.0
            tx += sx * dx
            ty += sy * dy
        elif lowered == "scale" and values:
            scale_x = values[0]
            scale_y = values[1] if len(values) > 1 else values[0]
            sx *= scale_x
            sy *= scale_y
        elif lowered == "matrix" and len(values) == 6:
            a, _b, _c, d, e, f = values
            tx += sx * e
            ty += sy * f
            sx *= a
            sy *= d
    return tx, ty, sx, sy


def _is_hidden(element: ET.Element) -> bool:
    if (_attribute(element, "display") or "").casefold() == "none":
        return True
    if (_attribute(element, "visibility") or "").casefold() in {"hidden", "collapse"}:
        return True
    opacity = _number(_attribute(element, "opacity"))
    if opacity is not None and opacity <= 0:
        return True
    fill_opacity = _number(_attribute(element, "fill-opacity"))
    if fill_opacity is not None and fill_opacity <= 0:
        return True
    return False


def _walk(
    element: ET.Element,
    *,
    ancestors: tuple[ET.Element, ...] = (),
    chrome: bool = False,
    hidden: bool = False,
    tx: float = 0.0,
    ty: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
) -> Iterator[_TextBox]:
    role = (_attribute(element, "data-pptx-role") or "").strip().casefold()
    current_chrome = chrome or role in CHROME_ROLES
    current_hidden = hidden or _is_hidden(element)
    yield _TextBox(
        element=element,
        ancestors=ancestors,
        chrome=current_chrome,
        hidden=current_hidden,
        tx=tx,
        ty=ty,
        sx=sx,
        sy=sy,
    )
    child_tx, child_ty, child_sx, child_sy = _apply_transform(
        element.get("transform"),
        tx,
        ty,
        sx,
        sy,
    )
    for child in element:
        yield from _walk(
            child,
            ancestors=(*ancestors, element),
            chrome=current_chrome,
            hidden=current_hidden,
            tx=child_tx,
            ty=child_ty,
            sx=child_sx,
            sy=child_sy,
        )


def _element_text(element: ET.Element) -> str:
    return "".join(part or "" for part in element.itertext()).strip()


def cjk_equivalent_units(text: str) -> float:
    """Count 1.0 per CJK character and 1.5 per Latin/digit word token."""

    cjk_count = len(_CJK_RE.findall(text))
    latin_text = _CJK_RE.sub(" ", text)
    latin_count = len(_LATIN_TOKEN_RE.findall(latin_text))
    return float(cjk_count) + 1.5 * float(latin_count)


def _is_text_element(element: ET.Element) -> bool:
    return _local_name(element.tag) in {"text", "tspan"}


def _visible_text_boxes(root: ET.Element) -> list[_TextBox]:
    return [
        box
        for box in _walk(root)
        if _is_text_element(box.element)
        and not box.chrome
        and not box.hidden
        and _element_text(box.element)
    ]


def _visible_text(root: ET.Element) -> str:
    pieces = [
        _element_text(box.element)
        for box in _visible_text_boxes(root)
        if _local_name(box.element.tag) == "text"
    ]
    return " ".join(pieces)


def _text_anchor(box: _TextBox) -> tuple[float, float]:
    element = box.element
    ancestors = box.ancestors
    x = _attribute_number(element, ancestors, "x")
    y = _attribute_number(element, ancestors, "y")
    if _local_name(element.tag) == "tspan":
        parent_text = next(
            (
                ancestor
                for ancestor in reversed(ancestors)
                if _local_name(ancestor.tag) == "text"
            ),
            None,
        )
        if parent_text is not None:
            if x is None:
                x = _number(parent_text.get("x"))
            if y is None:
                y = _number(parent_text.get("y"))
            dy = _attribute_number(element, (), "dy", 0.0)
            if dy:
                y = (y or 0.0) + float(dy)
    return box.tx + box.sx * (x or 0.0), box.ty + box.sy * (y or 0.0)


def _effective_font_size(box: _TextBox) -> float:
    return float(
        _attribute_number(box.element, box.ancestors, "font-size", 16.0)
        or 16.0
    )


def _canvas_size(root: ET.Element) -> tuple[float, float]:
    viewbox = root.get("viewBox")
    if viewbox:
        numbers = [
            float(value)
            for value in re.split(r"[\s,]+", viewbox.strip())
            if value
        ]
        if len(numbers) == 4 and numbers[2] > 0 and numbers[3] > 0:
            return numbers[2], numbers[3]
    width = _number(root.get("width"), 1280.0) or 1280.0
    height = _number(root.get("height"), 720.0) or 720.0
    return width, height


def _page_background(root: ET.Element, fallback: str | None) -> str | None:
    canvas_width, canvas_height = _canvas_size(root)
    full_canvas_color: str | None = None
    for box in _walk(root):
        if box.hidden:
            continue
        element = box.element
        if _local_name(element.tag) != "rect":
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        role = (_attribute(element, "data-pptx-role") or "").strip().casefold()
        if role == "background":
            return fill
        if full_canvas_color is None:
            x = box.tx + box.sx * (_number(element.get("x"), 0.0) or 0.0)
            y = box.ty + box.sy * (_number(element.get("y"), 0.0) or 0.0)
            width = abs(box.sx) * (_number(element.get("width"), 0.0) or 0.0)
            height = abs(box.sy) * (_number(element.get("height"), 0.0) or 0.0)
            if (
                x <= 1
                and y <= 1
                and width >= canvas_width - 1
                and height >= canvas_height - 1
            ):
                full_canvas_color = fill
    return full_canvas_color or _normalize_color(fallback) or "#FFFFFF"


_STRAIGHT_PATH_RE = re.compile(r"[MLZ\d\s.,+-]+")
_ROUND_PATH_RE = re.compile(r"[MLAZ\d\s.,+-]+")


def _straight_outlines(d: str) -> list[list[tuple[float, float]]]:
    """The closed polygons of a path made of straight lines and circle arcs (cut paper, rivers); [] when it has other curves."""
    if not _STRAIGHT_PATH_RE.fullmatch(d):
        if not _ROUND_PATH_RE.fullmatch(d) or any(rx != ry for rx, ry in re.findall(r"A\s*([\d.]+)[\s,]+([\d.]+)", d)):
            return []
        from stream_shapes import outline  # noqa: PLC0415 - only pages with arcs need it

        return [ring for ring in outline(d, 6) if len(ring) >= 3]
    rings = []
    for part in d.split("M"):
        numbers = [float(value) for value in re.findall(r"-?\d*\.?\d+", part)]
        if len(numbers) >= 6 and len(numbers) % 2 == 0:
            rings.append(list(zip(numbers[::2], numbers[1::2])))
    return rings


def _inside(ring: list[tuple[float, float]], x: float, y: float) -> bool:
    hit = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def _filled_containers(root: ET.Element) -> list[tuple[Any, ...]]:
    """Filled rects, circles and straight-edged paths as (x, y, w, h, fill, paint order[, contains])."""
    containers: list[tuple[Any, ...]] = []
    order = {element: index for index, element in enumerate(root.iter())}
    for box in _walk(root):
        if box.hidden:
            continue
        element = box.element
        kind = _local_name(element.tag)
        if kind not in {"rect", "circle", "path"}:
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        if kind == "path":
            if any(
                (_number(_effective_attribute(element, box.ancestors, name), 1.0) or 0.0) < 0.9
                for name in ("opacity", "fill-opacity")
            ):
                continue  # a tint, such as the area under a curve, is not the colour behind the words
            rings = [
                [(box.tx + box.sx * px, box.ty + box.sy * py) for px, py in ring]
                for ring in _straight_outlines(element.get("d") or "")
            ]
            if not rings:
                continue
            xs, ys = [p[0] for ring in rings for p in ring], [p[1] for ring in rings for p in ring]
            holes = _effective_attribute(element, box.ancestors, "fill-rule") == "evenodd"

            def contains(px: float, py: float, rings: Any = rings, holes: bool = holes) -> bool:
                hits = sum(_inside(ring, px, py) for ring in rings)
                return hits % 2 == 1 if holes else hits > 0

            containers.append(
                (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), fill, order[element], contains)
            )
            continue
        if kind == "circle":
            cx, cy, r = (_number(element.get(name), 0.0) or 0.0 for name in ("cx", "cy", "r"))
            half = 0.8 * r  # leaves out the corners, where a label may stand beside the circle
            x, y, width, height = cx - half, cy - half, 2 * half, 2 * half
        else:
            x = _number(element.get("x"), None)
            y = _number(element.get("y"), None)
            width = _number(element.get("width"), None)
            height = _number(element.get("height"), None)
        if x is None or y is None or width is None or height is None:
            continue
        absolute_x = box.tx + box.sx * x
        absolute_y = box.ty + box.sy * y
        absolute_width = abs(box.sx) * width
        absolute_height = abs(box.sy) * height
        if absolute_width < 1 or absolute_height < 1:
            continue
        containers.append(
            (absolute_x, absolute_y, absolute_width, absolute_height, fill, order[element])
        )
    return containers


def _topmost_fill(
    containers: list[tuple[Any, ...]],
    x: float,
    y: float,
    fallback: str | None,
    before: int,
) -> str | None:
    """Fill under a text painted at position ``before``; later shapes are not its background."""
    selected = fallback
    for left, top, width, height, fill, order, *contains in containers:
        if order < before and left <= x <= left + width and top <= y <= top + height:
            if not contains or contains[0](x, y):
                selected = fill
    return selected


def _distinct_font_sizes(root: ET.Element) -> set[int]:
    """Sizes the page itself sets; the labels inside a chart follow the chart's own scale."""
    charts = {
        element
        for group in root
        if _CHART_GROUP_RE.match(group.get("id") or "")
        for element in group.iter()
    }
    sizes: set[int] = set()
    for box in _visible_text_boxes(root):
        if box.element in charts:
            continue
        size = _effective_font_size(box)
        sizes.add(int(math.floor(size + 0.5)))
    return sizes


def _headline_units(root: ET.Element) -> float:
    headline_groups = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "g" and element.get("id") == "headline"
    ]
    if headline_groups:
        total = 0.0
        for group in headline_groups:
            for box in _walk(group):
                if (
                    _local_name(box.element.tag) == "text"
                    and not box.chrome
                    and not box.hidden
                ):
                    total += cjk_equivalent_units(_element_text(box.element))
        return total

    best_size = -1.0
    best_text = ""
    for box in _visible_text_boxes(root):
        if _local_name(box.element.tag) != "text":
            continue
        size = _effective_font_size(box)
        if size > best_size:
            best_size = size
            best_text = _element_text(box.element)
    return cjk_equivalent_units(best_text) if best_text else 0.0


def _slide_id_from_message(message: str) -> str | None:
    match = _SLIDE_FILE_RE.search(message)
    return match.group(1) if match else None


def _finding_key(finding: LintFinding) -> tuple[str, str, str, str | None]:
    return (finding.code, finding.severity, finding.message, finding.slide_id)


def _append_unique(findings: list[LintFinding], finding: LintFinding) -> None:
    key = _finding_key(finding)
    if all(_finding_key(existing) != key for existing in findings):
        findings.append(finding)


def _effective_opacity(box: _TextBox) -> float:
    opacity = 1.0
    for element in (*box.ancestors, box.element):
        value = _number(_attribute(element, "opacity"))
        if value is not None:
            opacity *= max(0.0, min(1.0, value))
    return opacity


def _png_info(path: Path) -> tuple[tuple[int, int], bool] | None:
    try:
        from PIL import Image  # local import keeps the linter stdlib-only otherwise
    except ImportError:  # pragma: no cover - Pillow is a declared dependency
        return None
    try:
        with Image.open(path) as image:
            has_alpha = "A" in image.getbands() or (
                image.mode == "P" and "transparency" in image.info
            )
            return image.size, has_alpha
    except OSError:
        return None


def _check_cutouts(
    deck: Path,
    root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    """M8 rules for transparent decorative cutouts (storyboard images[].kind == "cutout")."""

    slide_id = str(slide.get("id"))
    cutouts = [
        image
        for image in slide.get("images") or []
        if isinstance(image, dict) and image.get("kind") == "cutout"
    ]
    if not cutouts:
        return
    if len(cutouts) > CUTOUT_PER_SLIDE_LIMIT:
        findings.append(
            LintFinding(
                code="CUTOUT_BUDGET",
                severity="warning",
                owning_layer="storyboard",
                slide_id=slide_id,
                message=(
                    f"{len(cutouts)} decorative cutouts on one slide (limit "
                    f"{CUTOUT_PER_SLIDE_LIMIT}); keep the strongest and drop the rest."
                ),
            )
        )

    import asset_plan  # noqa: PLC0415

    by_name = {asset_plan.image_file(deck, image).name: image for image in cutouts}
    texts = [(_text_anchor(box), _estimate_text_bbox(box)) for box in _visible_text_boxes(root)]
    for box in _walk(root):
        element = box.element
        if _local_name(element.tag) != "image" or box.hidden:
            continue
        href = element.get("href") or element.get(_XLINK_HREF) or ""
        image = by_name.get(Path(href).name) if href else None
        if image is None:
            continue
        image_id = str(image.get("id"))
        if not box.chrome:
            findings.append(
                LintFinding(
                    code="CUTOUT_NOT_DECORATION",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"cutout `{image_id}` must sit inside a "
                        "`data-pptx-role=\"decoration\"` group so it never counts as content "
                        "or receives a content animation."
                    ),
                )
            )

        x = _number(element.get("x"), 0.0) or 0.0
        y = _number(element.get("y"), 0.0) or 0.0
        width = _number(element.get("width"), 0.0) or 0.0
        height = _number(element.get("height"), 0.0) or 0.0
        png_path = (deck / "svg_output" / href).resolve()
        info = _png_info(png_path) if png_path.is_file() else None
        if info is not None:
            (png_w, png_h), has_alpha = info
            if not has_alpha:
                findings.append(
                    LintFinding(
                        code="CUTOUT_NOT_TRANSPARENT",
                        severity="error",
                        owning_layer="storyboard",
                        slide_id=slide_id,
                        message=(
                            f"cutout `{image_id}` ({png_path.name}) has no alpha channel; "
                            "regenerate it with `image_pipeline.py generate` and select again."
                        ),
                    )
                )
            if width > 0 and height > 0 and png_w > 0 and png_h > 0:
                drift = abs((width / height) / (png_w / png_h) - 1.0)
                if drift > CUTOUT_ASPECT_TOLERANCE:
                    findings.append(
                        LintFinding(
                            code="CUTOUT_ASPECT_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=slide_id,
                            message=(
                                f"cutout `{image_id}` is placed at {width:g}x{height:g} but the "
                                f"trimmed PNG is {png_w}x{png_h}; match the PNG ratio."
                            ),
                            details={"svg_ratio": round(width / height, 4), "png_ratio": round(png_w / png_h, 4)},
                        )
                    )

        opacity = _effective_opacity(box)
        if opacity <= CUTOUT_OVER_TEXT_MAX_OPACITY or width <= 0 or height <= 0:
            continue
        left = box.tx + box.sx * x
        top = box.ty + box.sy * y
        right = left + box.sx * width
        bottom = top + box.sy * height
        near = [area for (px, py), area in texts if left <= px <= right and top <= py <= bottom]
        if near and info is not None and info[1]:
            # Text in a transparent part of the PNG (inside a ring, beside a curve) is not covered.
            import asset_kit  # noqa: PLC0415

            outline = asset_kit.Asset(png_path)
            near = [area for area in near if outline.touches((left, top, right, bottom), area)]
        covered = len(near)
        if covered:
            findings.append(
                LintFinding(
                    code="CUTOUT_OVER_TEXT",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"cutout `{image_id}` covers {covered} text anchor(s) at opacity "
                        f"{opacity:.2f}; move it off the text block or drop it to "
                        f"<= {CUTOUT_OVER_TEXT_MAX_OPACITY} opacity."
                    ),
                )
            )


def _check_consecutive_archetypes(
    slides: list[dict[str, Any]],
    findings: list[LintFinding],
) -> None:
    start = 0
    for index in range(1, len(slides) + 1):
        if index < len(slides):
            previous = slides[index - 1]
            current = slides[index]
            same = (
                isinstance(previous, dict)
                and isinstance(current, dict)
                and previous.get("archetype") == current.get("archetype")
            )
        else:
            same = False
        if same:
            continue
        run = slides[start:index]
        if len(run) >= 3 and all(isinstance(slide, dict) for slide in run):
            archetype = run[0].get("archetype")
            slide_ids = [str(slide.get("id")) for slide in run]
            findings.append(
                LintFinding(
                    code="CONSECUTIVE_ARCHETYPE",
                    severity="error",
                    owning_layer="storyboard",
                    slide_id=slide_ids[0],
                    message=(
                        f"{len(run)} consecutive slides use archetype "
                        f"{archetype!r}: {', '.join(slide_ids)}. "
                        "Break the run with a visually different archetype."
                    ),
                    details={
                        "archetype": archetype,
                        "slides": slide_ids,
                        "run_length": len(run),
                    },
                )
            )
        start = index


def _check_density(
    storyboard: dict[str, Any],
    svg_root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    slide_id = str(slide.get("id"))
    density = str(slide.get("density") or "breathing").casefold()
    budget = DENSITY_BUDGETS.get(density, DENSITY_BUDGETS["breathing"])
    measured = cjk_equivalent_units(_visible_text(svg_root))
    ratio = measured / budget if budget else 0.0
    if ratio > DENSITY_ERROR_RATIO:
        severity = "error"
    elif ratio > 1.0:
        severity = "warning"
    else:
        severity = None
    if severity:
        findings.append(
            LintFinding(
                code="TEXT_DENSITY_EXCEEDED",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {measured:.1f} CJK-equivalent units "
                    f"of visible copy against a {density} budget of "
                    f"{budget:.0f} ({ratio:.0%}). Split, shorten, or promote "
                    "one idea to its own slide."
                ),
                details={
                    "measured": round(measured, 2),
                    "budget": budget,
                    "density": density,
                    "ratio": round(ratio, 3),
                },
            )
        )

    headline = _headline_units(svg_root)
    if headline > HEADLINE_ERROR_UNITS:
        severity = "error"
    elif headline > HEADLINE_WARNING_UNITS:
        severity = "warning"
    else:
        severity = None
    if severity:
        findings.append(
            LintFinding(
                code="TEXT_DENSITY_EXCEEDED",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} headline is {headline:.1f} "
                    f"CJK-equivalent units; the hard cap is "
                    f"{HEADLINE_ERROR_UNITS:.0f} and the comfortable limit is "
                    f"{HEADLINE_WARNING_UNITS:.0f}."
                ),
                details={
                    "headline_units": round(headline, 2),
                    "warning_cap": HEADLINE_WARNING_UNITS,
                    "error_cap": HEADLINE_ERROR_UNITS,
                },
            )
        )


def _check_font_hierarchy(
    svg_root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    role = (
        svg_root.get("data-pptx-page-role")
        or slide.get("role")
        or ""
    ).strip()
    if role != "content":
        return
    sizes = _distinct_font_sizes(svg_root)
    count = len(sizes)
    if count <= 3:
        return
    severity = "error" if count >= 5 else "warning"
    slide_id = str(slide.get("id"))
    findings.append(
        LintFinding(
            code="FONT_HIERARCHY_TOO_MANY_SIZES",
            severity=severity,
            owning_layer="svg",
            slide_id=slide_id,
            message=(
                f"Slide {slide_id} uses {count} distinct font sizes "
                f"({', '.join(str(size) for size in sorted(sizes))}px); "
                "keep at most 3 content sizes."
            ),
            details={"sizes_px": sorted(sizes), "distinct_sizes": count},
        )
    )


def _check_brand(deck: Path, selected_ids: list[str] | None, findings: list[LintFinding]) -> None:
    """A confirmed brand must reach the style, and no page may keep the style's own accent or bend the logo."""
    import brand_apply  # noqa: PLC0415

    for item in brand_apply.findings(deck):
        if selected_ids is None or not item["slide"] or item["slide"] in selected_ids:
            findings.append(
                LintFinding(
                    code=item["code"], severity="warning" if not item["slide"] else "error", owning_layer=item["layer"],
                    slide_id=item["slide"] or None, message=item["message"],
                )
            )


def _check_style_contrast(
    style: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    if not style:
        return
    palette = style.get("palette")
    if not isinstance(palette, dict):
        return
    background = _normalize_color(palette.get("bg"))
    text = _normalize_color(palette.get("text"))
    muted = _normalize_color(palette.get("muted"))
    if background and text:
        ratio = wcag_contrast_ratio(text, background)
        if ratio < 4.5:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="error",
                    owning_layer="style",
                    message=(
                        f"style.palette.text {text} on palette.bg {background} "
                        f"is {ratio:.2f}:1; body text requires at least 4.5:1."
                    ),
                    details={
                        "foreground": text,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "required": 4.5,
                    },
                )
            )
    if background and muted:
        ratio = wcag_contrast_ratio(muted, background)
        if ratio < 2.5:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="error",
                    owning_layer="style",
                    message=(
                        f"style.palette.muted {muted} on palette.bg "
                        f"{background} is {ratio:.2f}:1; decorative/secondary "
                        "copy requires at least 2.5:1."
                    ),
                    details={
                        "foreground": muted,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "required": 2.5,
                    },
                )
            )
        elif ratio < 3.0:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="warning",
                    owning_layer="style",
                    message=(
                        f"style.palette.muted {muted} on palette.bg "
                        f"{background} is {ratio:.2f}:1; 3.0:1 is recommended."
                    ),
                    details={
                        "foreground": muted,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "recommended": 3.0,
                    },
                )
            )


def _check_svg_contrast(
    svg_root: ET.Element,
    slide_id: str,
    fallback_background: str | None,
    findings: list[LintFinding],
) -> None:
    page_background = _page_background(svg_root, fallback_background)
    containers = _filled_containers(svg_root)
    order = {element: index for index, element in enumerate(svg_root.iter())}
    checked: set[tuple[str, str, str, int]] = set()
    for box in _visible_text_boxes(svg_root):
        element = box.element
        if _local_name(element.tag) == "tspan" and _attribute(element, "fill") is None:
            continue
        text = _element_text(element)
        if not text:
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        font_size = _effective_font_size(box)
        x, y = _text_anchor(box)
        background = _topmost_fill(containers, x, y, page_background, order[element])
        if background is None:
            continue
        required = 4.5 if font_size < 32 else 3.0
        ratio = wcag_contrast_ratio(fill, background)
        if ratio + 1e-9 >= required:
            continue
        fingerprint = (fill, background, text[:60], int(round(font_size)))
        if fingerprint in checked:
            continue
        checked.add(fingerprint)
        snippet = text if len(text) <= 36 else text[:35] + "…"
        findings.append(
            LintFinding(
                code="LOW_CONTRAST",
                severity="error",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} text {snippet!r} uses {fill} on "
                    f"{background} at {ratio:.2f}:1; {required:.1f}:1 is "
                    f"required for {font_size:.0f}px text."
                ),
                details={
                    "foreground": fill,
                    "background": background,
                    "ratio": round(ratio, 3),
                    "required": required,
                    "font_size": round(font_size, 2),
                    "anchor": [round(x, 2), round(y, 2)],
                    "text": text[:120],
                },
            )
        )


def _load_motion_reference(language: str) -> dict[str, Any] | None:
    path = MOTION_REFERENCE_DIR / f"{language}.json"
    return _load_json(path) if path.is_file() else None


def _forbidden_effects(
    language: str,
    motion_reference: dict[str, Any] | None,
) -> set[str]:
    forbidden = set(FORBIDDEN_AMATEUR_EFFECTS)
    if motion_reference:
        rules = motion_reference.get("rules")
        if isinstance(rules, dict):
            configured = rules.get("forbid")
            if isinstance(configured, list):
                forbidden.update(
                    value for value in configured if isinstance(value, str)
                )
    return forbidden


def _collect_effects(value: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key == "effect" and isinstance(child, str):
                yield child_path, child
            yield from _collect_effects(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            child_path = f"{path}[{index}]"
            if isinstance(child, str):
                yield child_path, child
            else:
                yield from _collect_effects(child, child_path)
    elif isinstance(value, str):
        yield path, value


def _normalize_slide_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value[:-4] if value.endswith(".svg") else value


def _transition_effect(
    slide: dict[str, Any],
    animations: dict[str, Any] | None,
    motion_reference: dict[str, Any] | None,
) -> str:
    slide_id = str(slide.get("id"))
    if animations and isinstance(animations.get("slides"), dict):
        entry = animations["slides"].get(slide_id)
        if not isinstance(entry, dict):
            entry = animations["slides"].get(f"{slide_id}.svg")
        if isinstance(entry, dict):
            transition = entry.get("transition")
            if isinstance(transition, dict) and isinstance(
                transition.get("effect"), str
            ):
                return transition["effect"].casefold()
    motion = slide.get("motion")
    token = (
        motion.get("transition")
        if isinstance(motion, dict)
        else None
    ) or "default"
    token = str(token).casefold()
    if token == "continuity":
        return "morph"
    if token == "none":
        return "none"
    if token == "section" and motion_reference:
        transition = motion_reference.get("transition")
        if isinstance(transition, dict):
            section = transition.get("section")
            if isinstance(section, dict) and isinstance(section.get("effect"), str):
                return section["effect"].casefold()
    return "fade"


def _check_motion_discipline(
    storyboard: dict[str, Any],
    animations: dict[str, Any] | None,
    style: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    slides = storyboard.get("slides")
    if not isinstance(slides, list):
        slides = []
    language = str(storyboard.get("motion_language") or "")
    motion_reference = _load_motion_reference(language) if language else None

    for slide in slides:
        if not isinstance(slide, dict):
            continue
        slide_id = str(slide.get("id"))
        motion = slide.get("motion")
        units = motion.get("units", []) if isinstance(motion, dict) else []
        heroes = [
            unit.get("id")
            for unit in units
            if isinstance(unit, dict) and unit.get("role") == "hero"
        ]
        if len(heroes) > 1:
            findings.append(
                LintFinding(
                    code="MOTION_DISCIPLINE",
                    severity="error",
                    owning_layer="motion",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} declares {len(heroes)} hero units "
                        f"({', '.join(str(hero) for hero in heroes)}); only one "
                        "hero entrance is allowed per slide."
                    ),
                    details={"hero_units": heroes},
                )
            )

    if style:
        style_language = style.get("motion_language")
        if (
            isinstance(style_language, str)
            and style_language
            and language
            and style_language != language
        ):
            findings.append(
                LintFinding(
                    code="MOTION_DISCIPLINE",
                    severity="error",
                    owning_layer="motion",
                    message=(
                        f"style.motion_language {style_language!r} does not "
                        f"match storyboard.motion_language {language!r}; the "
                        "deck may use only one motion language."
                    ),
                    details={
                        "style_motion_language": style_language,
                        "storyboard_motion_language": language,
                    },
                )
            )

    if animations:
        forbidden = _forbidden_effects(language, motion_reference)
        for path, effect in _collect_effects(animations):
            if effect in forbidden:
                slide_id = None
                match = re.search(r"slides\.([0-9]{2,3}_[a-z0-9_-]+)", path)
                if match:
                    slide_id = match.group(1)
                findings.append(
                    LintFinding(
                        code="MOTION_DISCIPLINE",
                        severity="error",
                        owning_layer="motion",
                        slide_id=slide_id,
                        message=(
                            f"animations.json uses forbidden effect {effect!r} "
                            f"at {path}."
                        ),
                        details={"effect": effect, "path": path},
                    )
                )

    strong_run: list[str] = []

    def flush_strong_run() -> None:
        if len(strong_run) < 3:
            return
        findings.append(
            LintFinding(
                code="MOTION_DISCIPLINE",
                severity="warning",
                owning_layer="motion",
                slide_id=strong_run[0],
                message=(
                    f"{len(strong_run)} consecutive slides use a strong "
                    f"transition ({', '.join(strong_run)}); alternate with "
                    "fade or none so the deck does not feel restless."
                ),
                details={"slides": list(strong_run), "run_length": len(strong_run)},
            )
        )

    for slide in slides:
        if not isinstance(slide, dict):
            flush_strong_run()
            strong_run.clear()
            continue
        effect = _transition_effect(slide, animations, motion_reference)
        token = (slide.get("motion") or {}).get("transition")
        if effect not in {"fade", "none"} and token != "advance":
            strong_run.append(str(slide.get("id")))
        else:
            flush_strong_run()
            strong_run.clear()
    flush_strong_run()


def _check_transition_plan(
    deck: Path,
    storyboard: dict[str, Any],
    animations: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    """PR S: transitions follow page relations. Only for decks written in the current flow."""
    import asset_kit  # noqa: PLC0415
    import asset_plan  # noqa: PLC0415

    if asset_plan.imagery_mode(deck) is None:
        return
    slides = [s for s in storyboard.get("slides") or [] if isinstance(s, dict)]
    reference = _load_motion_reference(str(storyboard.get("motion_language") or ""))
    effects = [_transition_effect(slide, animations, reference) for slide in slides[1:]]
    kinds = sorted(set(effects))
    explained = all((s.get("motion") or {}).get("why") for s in slides[1:])
    if len(slides) >= 6 and len(kinds) == 1 and not explained:
        findings.append(
            LintFinding(
                code="TRANSITION_VARIETY",
                severity="warning",
                owning_layer="storyboard",
                message=(
                    f"all {len(slides)} slides use the same transition ({kinds[0]}); run `motion_plan.py suggest` "
                    "and mark steps, chapters and continuing objects, or write `motion.why` on every slide."
                ),
            )
        )
    if len(kinds) > MAX_TRANSITION_KINDS:
        findings.append(
            LintFinding(
                code="TRANSITION_VARIETY",
                severity="warning",
                owning_layer="storyboard",
                message=f"{len(kinds)} kinds of transition ({', '.join(kinds)}); keep at most {MAX_TRANSITION_KINDS}.",
            )
        )
    software = str((asset_plan._load(deck / "brief.json").get("delivery") or {}).get("software") or "PowerPoint")
    if not software.casefold().startswith("powerpoint"):
        return  # Morph is downgraded on purpose
    for before, after in zip(slides, slides[1:]):
        if before.get("morph_to_next"):
            continue
        assets = [
            {asset_kit.group_id_for(i) for i in s.get("images") or [] if i.get("kind") == "cutout"} for s in (before, after)
        ]
        shared = assets[0] & assets[1]
        declared = (after.get("motion") or {}).get("transition") == "continuity"
        if not declared and (not shared or (after.get("motion") or {}).get("why")):
            continue
        findings.append(
            LintFinding(
                code="MORPH_MISSING",
                severity="warning",
                owning_layer="storyboard",
                slide_id=str(after.get("id")),
                message=(
                    f"{'the asset ' + ', '.join(sorted(shared)) + ' continues' if shared else 'transition is continuity'}"
                    f" but {before.get('id')} has no morph_to_next; run `motion_plan.py suggest --write` or pair it by hand."
                ),
            )
        )


def _direct_group_ids(root: ET.Element) -> set[str]:
    return {
        child.get("id")
        for child in root
        if _local_name(child.tag) == "g" and child.get("id")
    }


def _check_alignment(
    deck: Path,
    findings: list[LintFinding],
) -> None:
    try:
        from engine import verify_alignment

        alignment = verify_alignment(deck)
    except Exception as exc:  # engine unavailable or storyboard unreadable
        _append_unique(
            findings,
            LintFinding(
                code="ALIGNMENT_UNAVAILABLE",
                severity="warning",
                owning_layer="svg",
                message=f"engine.verify_alignment could not run: {exc}",
            ),
        )
        return

    group_markers = (
        "missing SVG page",
        "unexpected SVG page",
        "SVG page count",
        "required direct-root",
        "duplicate direct-root",
        "cannot parse",
    )
    bounds_markers = (
        "overlaps group",
        "bounds extend beyond",
        "bounds must start",
        "invalid data-pptx-bounds",
        "must have positive data-pptx-bounds",
    )
    for error in alignment.errors:
        slide_id = _slide_id_from_message(error)
        if any(marker in error for marker in bounds_markers):
            _append_unique(
                findings,
                LintFinding(
                    code="BOUNDS_OVERLAP",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=error,
                    details={"alignment_error": error},
                ),
            )
        elif any(marker in error for marker in group_markers):
            _append_unique(
                findings,
                LintFinding(
                    code="GROUP_ID_MISMATCH",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=error,
                    details={"alignment_error": error},
                ),
            )


def _check_animation_group_ids(
    deck: Path,
    storyboard: dict[str, Any],
    animations: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    if not animations:
        return
    direct_ids: dict[str, set[str]] = {}
    svg_dir = deck / "svg_output"
    for path in sorted(svg_dir.glob("*.svg")) if svg_dir.is_dir() else []:
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            continue
        direct_ids[path.stem] = _direct_group_ids(root)

    slides = animations.get("slides")
    if not isinstance(slides, dict):
        return
    for raw_slide_id, entry in slides.items():
        slide_id = _normalize_slide_id(raw_slide_id)
        if not slide_id or not isinstance(entry, dict):
            continue
        available = direct_ids.get(slide_id, set())
        groups = entry.get("groups")
        if isinstance(groups, dict):
            for group_id in groups:
                if group_id not in available:
                    _append_unique(
                        findings,
                        LintFinding(
                            code="GROUP_ID_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=slide_id,
                            message=(
                                f"animations.json targets group {group_id!r} on "
                                f"slide {slide_id}, but no direct-root "
                                f"<g id=\"{group_id}\"> exists in "
                                f"{slide_id}.svg."
                            ),
                            details={"group_id": group_id, "slide_id": slide_id},
                        ),
                    )
        morph = entry.get("morph")
        if not isinstance(morph, dict):
            continue
        source_slide = _normalize_slide_id(morph.get("from"))
        pairs = morph.get("pairs")
        if not isinstance(pairs, dict):
            continue
        for pair_key, pair in pairs.items():
            if not isinstance(pair, dict):
                continue
            source_id = pair.get("from")
            target_id = pair.get("to")
            if isinstance(source_id, str):
                source_groups = direct_ids.get(source_slide or slide_id, set())
                if source_id not in source_groups:
                    _append_unique(
                        findings,
                        LintFinding(
                            code="GROUP_ID_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=source_slide or slide_id,
                            message=(
                                f"Morph pair {pair_key!r} source group "
                                f"{source_id!r} is not a direct-root <g id> on "
                                f"slide {source_slide or slide_id}."
                            ),
                            details={"group_id": source_id, "pair": pair_key},
                        ),
                    )
            if isinstance(target_id, str) and target_id not in available:
                _append_unique(
                    findings,
                    LintFinding(
                        code="GROUP_ID_MISMATCH",
                        severity="error",
                        owning_layer="svg",
                        slide_id=slide_id,
                        message=(
                            f"Morph pair {pair_key!r} target group "
                            f"{target_id!r} is not a direct-root <g id> on "
                            f"slide {slide_id}."
                        ),
                        details={"group_id": target_id, "pair": pair_key},
                    ),
                )


def _element_transform(box: _TextBox) -> tuple[float, float, float, float]:
    return _apply_transform(
        box.element.get("transform"),
        box.tx,
        box.ty,
        box.sx,
        box.sy,
    )


def _rendered_font_size(box: _TextBox) -> float:
    base = float(
        _attribute_number(box.element, box.ancestors, "font-size", 16.0)
        or 16.0
    )
    _tx, _ty, sx, sy = _element_transform(box)
    ax, ay = abs(sx), abs(sy)
    if ax > 0 and ay > 0:
        scale = min(ax, ay)
    elif ay > 0:
        scale = ay
    elif ax > 0:
        scale = ax
    else:
        scale = 1.0
    return base * scale


def _effective_fill_opacity(box: _TextBox) -> float:
    opacity = _effective_opacity(box)
    fill_opacity = _attribute_number(box.element, box.ancestors, "fill-opacity")
    if fill_opacity is not None:
        opacity *= max(0.0, min(1.0, fill_opacity))
    return opacity


def _has_visible_fill(element: ET.Element, ancestors: tuple[ET.Element, ...]) -> tuple[bool, str | None]:
    raw = _effective_attribute(element, ancestors, "fill")
    if raw is None:
        # SVG default fill is black when unset on shapes, unless ancestor sets fill="none".
        return True, "#000000"
    cleaned = raw.strip()
    if not cleaned or cleaned.casefold() in {"none", "transparent"}:
        return False, None
    normalized = _normalize_color(cleaned)
    return True, (normalized or cleaned)


def _has_visible_stroke(element: ET.Element, ancestors: tuple[ET.Element, ...]) -> bool:
    raw = _effective_attribute(element, ancestors, "stroke")
    if not raw or raw.strip().casefold() in {"none", "transparent"}:
        return False
    width = _attribute_number(element, ancestors, "stroke-width", 1.0)
    return width is None or width > 0


def _is_in_role(
    element: ET.Element,
    ancestors: tuple[ET.Element, ...],
    roles: frozenset[str],
) -> bool:
    for node in (*ancestors, element):
        role = (_attribute(node, "data-pptx-role") or "").strip().casefold()
        if role in roles:
            return True
    return False


def _is_in_decoration(element: ET.Element, ancestors: tuple[ET.Element, ...]) -> bool:
    return _is_in_role(element, ancestors, frozenset({"decoration"}))


def _is_in_background(element: ET.Element, ancestors: tuple[ET.Element, ...]) -> bool:
    return _is_in_role(element, ancestors, frozenset({"background"}))


def _module_key(group: ET.Element | None) -> Any:
    """One key per module; the pieces of a chart_kit.py chart belong to one."""
    if group is None:
        return None
    group_id = group.get("id") or ""
    piece = _CHART_PIECE_RE.match(group_id)
    chart_id = piece.group(1) if piece else group_id
    return chart_id if _CHART_GROUP_RE.match(chart_id) else id(group)


def _is_chart_group(element: ET.Element, ancestors: tuple[ET.Element, ...]) -> bool:
    if _is_in_role(element, ancestors, _CHART_ROLES):
        return True
    for node in (*ancestors, element):
        node_id = (node.get("id") or "").casefold()
        node_class = (node.get("class") or "").casefold()
        if any(token in node_id or token in node_class for token in _CHART_ID_TOKENS) or _DIAGRAM_ID_RE.match(node_id):
            return True
    return False


def _is_footer_or_page_box(
    box: _TextBox,
    canvas_height: float,
    text_y: float,
    text_content: str = "",
) -> bool:
    if _is_in_role(box.element, box.ancestors, frozenset({"footer", "page-number"})):
        return True
    has_folio_or_decor = False
    for node in (*box.ancestors, box.element):
        node_id = (node.get("id") or "").casefold()
        if any(token in node_id for token in _FOOTER_ID_TOKENS):
            return True
        if any(token in node_id for token in _FOLIO_ID_TOKENS):
            has_folio_or_decor = True
        if (_attribute(node, "data-pptx-role") or "").strip().casefold() == "decoration":
            has_folio_or_decor = True
    if has_folio_or_decor and text_y >= canvas_height - 90.0:
        return True
    if text_content and text_y >= canvas_height - 100.0 and _PAGE_NUMBER_RE.match(text_content):
        return True
    return False


def _estimate_run_width(
    text: str,
    font_size: float,
    letter_spacing: float = 0.0,
) -> float:
    if not text:
        return 0.0
    width = 0.0
    for ch in text:
        if _FULLWIDTH_RE.match(ch):
            width += 1.0 * font_size
        elif ch.isspace():
            width += 0.3 * font_size
        else:
            width += 0.55 * font_size
    if letter_spacing and len(text) > 1:
        width += letter_spacing * (len(text) - 1)
    return max(0.0, width)


def _estimate_text_bbox(box: _TextBox) -> tuple[float, float, float, float]:
    """Estimate a `<text>` element's canvas bounding box (left, top, right, bottom).

    Uses CJK ≈ 1.0em, Latin ≈ 0.55em, and accounts for `<tspan>` line breaks
    and accumulated SVG transforms.
    """

    element = box.element
    ancestors = box.ancestors
    base_x = _attribute_number(element, ancestors, "x", 0.0) or 0.0
    base_y = _attribute_number(element, ancestors, "y", 0.0) or 0.0
    base_fs = float(_attribute_number(element, ancestors, "font-size", 16.0) or 16.0)
    base_ls = float(_attribute_number(element, ancestors, "letter-spacing", 0.0) or 0.0)
    anchor = (_effective_attribute(element, ancestors, "text-anchor") or "start").strip().casefold()

    # Collect horizontal line spans: (x_anchor, baseline_y, width, max_fs)
    lines: list[list[Any]] = []
    cur_x = base_x
    cur_y = base_y

    def add_segment(seg_text: str, fs: float, ls: float, new_line: bool) -> None:
        cleaned = seg_text.replace("\n", " ").replace("\r", "")
        if not cleaned.strip():
            return
        seg_w = _estimate_run_width(cleaned.strip() if new_line or not lines else cleaned, fs, ls)
        if new_line or not lines:
            lines.append([cur_x, cur_y, seg_w, fs])
        else:
            lines[-1][2] += seg_w
            lines[-1][3] = max(lines[-1][3], fs)

    if element.text:
        add_segment(element.text, base_fs, base_ls, new_line=True)

    for child in element:
        if _local_name(child.tag) != "tspan":
            continue
        child_fs = float(_attribute_number(child, (*ancestors, element), "font-size", base_fs) or base_fs)
        child_ls = float(_attribute_number(child, (*ancestors, element), "letter-spacing", base_ls) or base_ls)
        cx_attr = _number(child.get("x"))
        cy_attr = _number(child.get("y"))
        cdx = _number(child.get("dx"), 0.0) or 0.0
        cdy = _number(child.get("dy"), 0.0) or 0.0
        starts_line = False
        if cy_attr is not None:
            cur_y = cy_attr
            starts_line = True
        elif cdy != 0.0:
            cur_y += cdy
            starts_line = True
        if cx_attr is not None:
            cur_x = cx_attr
            if starts_line or not lines:
                starts_line = True
        if cdx != 0.0:
            cur_x += cdx
        tspan_text = _element_text(child)
        if tspan_text:
            add_segment(tspan_text, child_fs, child_ls, new_line=starts_line)
        if child.tail:
            add_segment(child.tail, base_fs, base_ls, new_line=False)

    if not lines:
        full_text = _element_text(element)
        lines.append([base_x, base_y, _estimate_run_width(full_text, base_fs, base_ls), base_fs])

    tx, ty, sx, sy = _element_transform(box)
    min_x = math.inf
    min_y = math.inf
    max_x = -math.inf
    max_y = -math.inf
    for lx, ly, lw, lfs in lines:
        if anchor == "middle":
            x1, x2 = lx - lw * 0.5, lx + lw * 0.5
        elif anchor == "end":
            x1, x2 = lx - lw, lx
        else:
            x1, x2 = lx, lx + lw
        y1 = ly - 0.85 * lfs
        y2 = ly + 0.20 * lfs
        px1 = tx + sx * x1
        px2 = tx + sx * x2
        py1 = ty + sy * y1
        py2 = ty + sy * y2
        min_x = min(min_x, px1, px2)
        max_x = max(max_x, px1, px2)
        min_y = min(min_y, py1, py2)
        max_y = max(max_y, py1, py2)
    return (min_x, min_y, max_x, max_y)


def _union_rect_area(rects: list[tuple[float, float, float, float]]) -> float:
    """Exact 2D union area of axis-aligned rectangles (x1, y1, x2, y2)."""

    valid = [(x1, y1, x2, y2) for x1, y1, x2, y2 in rects if x2 > x1 and y2 > y1]
    if not valid:
        return 0.0
    xs = sorted({coord for rect in valid for coord in (rect[0], rect[2])})
    area = 0.0
    for idx in range(len(xs) - 1):
        left, right = xs[idx], xs[idx + 1]
        dx = right - left
        if dx <= 0:
            continue
        intervals = sorted(
            (y1, y2) for x1, y1, x2, y2 in valid if x1 <= left and x2 >= right
        )
        if not intervals:
            continue
        merged_len = 0.0
        cur_start, cur_end = intervals[0]
        for start, end in intervals[1:]:
            if start <= cur_end:
                cur_end = max(cur_end, end)
            else:
                merged_len += cur_end - cur_start
                cur_start, cur_end = start, end
        merged_len += cur_end - cur_start
        area += dx * merged_len
    return area


def _split_font_stack(raw: str) -> list[str]:
    families: list[str] = []
    for part in raw.split(","):
        cleaned = part.strip().strip('"').strip("'").strip()
        if cleaned:
            families.append(cleaned)
    return families


def _extract_role_font_families(style: dict[str, Any] | None) -> set[str] | None:
    if not isinstance(style, dict):
        return None
    type_cfg = style.get("type")
    if not isinstance(type_cfg, dict):
        return None
    roles = type_cfg.get("roles")
    if not isinstance(roles, dict) or not roles:
        return None

    allowed: set[str] = set()

    def add_value(val: Any) -> None:
        if isinstance(val, str):
            for fam in _split_font_stack(val):
                allowed.add(fam.casefold())
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str):
                    for fam in _split_font_stack(item):
                        allowed.add(fam.casefold())

    for spec in roles.values():
        if isinstance(spec, str):
            add_value(spec)
        elif isinstance(spec, dict):
            for key in (
                "family",
                "font_family",
                "font",
                "families",
                "fallback",
                "fallbacks",
                "latin",
                "cjk",
                "mono",
                "display",
            ):
                if key in spec:
                    add_value(spec[key])
    return allowed or None


def _resolve_lint_config(style: dict[str, Any] | None) -> dict[str, Any]:
    config: dict[str, Any] = dict(DEFAULT_LINT_CONFIG)
    if not isinstance(style, dict):
        return config

    # 1. Optional type.roles min_px hints
    type_cfg = style.get("type")
    if isinstance(type_cfg, dict):
        roles = type_cfg.get("roles")
        if isinstance(roles, dict):
            caption_spec = roles.get("caption")
            if isinstance(caption_spec, dict):
                cap_min = _number(caption_spec.get("min_px"))
                if cap_min is not None and cap_min >= 10.0:
                    config["min_caption_px"] = cap_min
            body_spec = roles.get("body")
            if isinstance(body_spec, dict):
                body_min = _number(body_spec.get("min_px"))
                if body_min is not None and body_min >= 12.0:
                    config["min_body_px"] = body_min

    # 2. Optional style.forbidden tightening (tolerates list[str] or dict)
    forbidden_raw = style.get("forbidden")
    forbidden_tokens: list[str] = []
    if isinstance(forbidden_raw, list):
        forbidden_tokens = [
            item.strip().casefold()
            for item in forbidden_raw
            if isinstance(item, str) and item.strip()
        ]
    elif isinstance(forbidden_raw, dict):
        forbidden_tokens = [
            key.strip().casefold()
            for key, enabled in forbidden_raw.items()
            if isinstance(key, str) and enabled
        ]
    for token in forbidden_tokens:
        norm = token.replace("_", "-")
        if "pill" in norm or "badge" in norm:
            config["max_pill_tags_per_slide"] = 0
        if "nested" not in norm and ("card" in norm or "boxes" in norm):
            config["max_cards_per_slide"] = 0
        if "kicker" in norm or "eyebrow" in norm:
            config["kicker_max_slide_ratio"] = 0.0

    # 3. Explicit per-deck style.json `lint_overrides` always take precedence
    overrides = style.get("lint_overrides")
    if isinstance(overrides, dict):
        for key, value in overrides.items():
            if key not in config:
                continue
            default_val = config[key]
            if isinstance(default_val, str) and isinstance(value, str):
                if key == "progress_bar_decor_severity" and value not in SEVERITIES:
                    continue
                config[key] = value
            elif isinstance(default_val, int) and not isinstance(default_val, bool):
                num = _number(value)
                if num is not None:
                    config[key] = int(round(num))
            elif isinstance(default_val, float):
                num = _number(value)
                if num is not None:
                    config[key] = float(num)
    return config


def _collect_slide_geometry(
    root: ET.Element,
) -> tuple[list[_TextLayout], list[_RectInfo], tuple[float, float]]:
    canvas_w, canvas_h = _canvas_size(root)
    text_layouts: list[_TextLayout] = []
    rects: list[_RectInfo] = []
    rect_idx = 0

    for box in _walk(root):
        if box.hidden:
            continue
        tag = _local_name(box.element.tag)
        if tag == "text":
            text = _element_text(box.element)
            if not text:
                continue
            if _effective_fill_opacity(box) < 0.15:
                continue
            left, top, right, bottom = _estimate_text_bbox(box)
            baseline_y = (top + bottom) * 0.5
            if _is_footer_or_page_box(box, canvas_h, baseline_y, text):
                continue
            parent_group = next(
                (anc for anc in reversed(box.ancestors) if _local_name(anc.tag) == "g"),
                None,
            )
            text_layouts.append(
                _TextLayout(
                    box=box,
                    text=text,
                    font_size=_rendered_font_size(box),
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    parent_group=parent_group,
                    in_decoration=_is_in_decoration(box.element, box.ancestors),
                )
            )
        elif tag == "rect":
            if _is_in_background(box.element, box.ancestors):
                continue
            w = _number(box.element.get("width"))
            h = _number(box.element.get("height"))
            if w is None or h is None or w <= 0 or h <= 0:
                continue
            x = _number(box.element.get("x"), 0.0) or 0.0
            y = _number(box.element.get("y"), 0.0) or 0.0
            tx, ty, sx, sy = _element_transform(box)
            px1, px2 = tx + sx * x, tx + sx * (x + w)
            py1, py2 = ty + sy * y, ty + sy * (y + h)
            left, right = min(px1, px2), max(px1, px2)
            top, bottom = min(py1, py2), max(py1, py2)
            abs_w, abs_h = right - left, bottom - top
            if abs_w < 1.0 or abs_h < 1.0:
                continue
            # Exclude full-bleed background/overlay rects
            if abs_w >= 0.85 * canvas_w and abs_h >= 0.85 * canvas_h:
                continue
            has_fill, fill_raw = _has_visible_fill(box.element, box.ancestors)
            has_stroke = _has_visible_stroke(box.element, box.ancestors)
            if not has_fill and not has_stroke:
                continue
            rx_val = _number(box.element.get("rx"))
            if rx_val is None:
                rx_val = _number(box.element.get("ry"), 0.0) or 0.0
            scale_r = min(abs(sx), abs(sy)) if sx and sy else 1.0
            in_footer = _is_footer_or_page_box(box, canvas_h, (top + bottom) * 0.5)
            rects.append(
                _RectInfo(
                    index=rect_idx,
                    element=box.element,
                    ancestors=box.ancestors,
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    rx=abs(rx_val) * scale_r,
                    fill_raw=fill_raw,
                    has_fill=has_fill,
                    has_stroke=has_stroke,
                    in_decoration=_is_in_decoration(box.element, box.ancestors),
                    in_chart=_is_chart_group(box.element, box.ancestors),
                    in_footer=in_footer,
                    opacity=_effective_fill_opacity(box),
                )
            )
            rect_idx += 1

    return text_layouts, rects, (canvas_w, canvas_h)


def _rect_contains_text(rect: _RectInfo, layout: _TextLayout) -> bool:
    tol = 2.0
    if not (
        rect.left - tol <= layout.cx <= rect.right + tol
        and rect.top - tol <= layout.cy <= rect.bottom + tol
    ):
        return False
    # Ensure at least half of the text bbox overlaps the rect so thin divider bars don't match.
    ix1 = max(rect.left, layout.left)
    iy1 = max(rect.top, layout.top)
    ix2 = min(rect.right, layout.right)
    iy2 = min(rect.bottom, layout.bottom)
    if ix2 <= ix1 or iy2 <= iy1:
        return False
    text_area = max(1.0, (layout.right - layout.left) * (layout.bottom - layout.top))
    overlap = (ix2 - ix1) * (iy2 - iy1)
    return overlap / text_area >= 0.45


def _segment_indices(rects: list[_RectInfo]) -> set[int]:
    """Segments of a stacked bar: same row, touching, inside a chart group. They may hold their own
    value label without being cards. Cards never qualify, because cards are separated by a gap."""
    found: set[int] = set()
    marks = [rect for rect in rects if rect.in_chart and rect.has_fill]
    for i, a in enumerate(marks):
        for b in marks[i + 1:]:
            if abs(a.top - b.top) > 0.5 or abs(a.height - b.height) > 0.5:
                continue
            if min(abs(a.right - b.left), abs(b.right - a.left)) <= 0.5:
                found.update((a.index, b.index))
    return found


STEP_MARKER_MAX_PX = 120.0


def _classify_rects(
    rects: list[_RectInfo],
    text_layouts: list[_TextLayout],
    config: dict[str, Any],
) -> tuple[list[_RectInfo], list[_RectInfo], set[int]]:
    """Classify non-footer rects into (card_rects, pill_rects, pill_text_indices)."""

    pill_max_h = float(config["pill_max_height_px"])
    pill_min_rx = float(config["pill_min_rx_ratio"])
    cards: list[_RectInfo] = []
    pills: list[_RectInfo] = []
    pill_text_indices: set[int] = set()
    segments = _segment_indices(rects)

    for rect in rects:
        if rect.in_footer or rect.index in segments:
            continue
        contained_indices = [
            idx
            for idx, layout in enumerate(text_layouts)
            if _rect_contains_text(rect, layout)
        ]
        if not contained_indices:
            continue
        is_pill = (
            12.0 <= rect.height <= pill_max_h
            and rect.width >= rect.height
            and rect.rx >= rect.height * pill_min_rx
        )
        if is_pill:
            pills.append(rect)
            pill_text_indices.update(contained_indices)
        elif (
            max(rect.width, rect.height) <= STEP_MARKER_MAX_PX
            and len(contained_indices) == 1
            and re.fullmatch(r"\d{1,2}", text_layouts[contained_indices[0]].text.strip())
        ):
            continue  # a numbered step marker, not a card
        elif rect.width >= 40.0 and rect.height >= 36.0:
            cards.append(rect)

    return cards, pills, pill_text_indices


def _is_caption_or_chrome_box(box: _TextBox) -> bool:
    """Return True if text belongs to header/footer/decoration role or caption/source/footnote/credit id."""
    if _is_in_role(box.element, box.ancestors, _CAPTION_ROLES):
        return True
    for node in (*box.ancestors, box.element):
        node_id = (node.get("id") or "").casefold()
        if any(tok in node_id for tok in _CAPTION_ID_TOKENS):
            return True
    return False


def _is_non_content_text_box(box: _TextBox) -> bool:
    """Return True if text is chrome/decoration/caption/source rather than a content reading block."""
    if _is_in_role(box.element, box.ancestors, CHROME_ROLES):
        return True
    for node in (*box.ancestors, box.element):
        node_id = (node.get("id") or "").casefold()
        if any(tok in node_id for tok in _NON_CONTENT_ID_TOKENS):
            return True
    return False


def _check_min_font_size(
    root: ET.Element,
    slide_id: str,
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    _canvas_w, canvas_h = _canvas_size(root)
    min_caption = float(config["min_caption_px"])
    min_body = float(config["min_body_px"])
    min_footer = float(config["min_footer_px"])
    body_min_units = float(config["body_text_min_units"])

    below_caption: list[tuple[float, str]] = []
    below_body: list[tuple[float, str]] = []
    below_footer: list[tuple[float, str]] = []

    for box in _walk(root):
        if box.hidden:
            continue
        tag = _local_name(box.element.tag)
        if tag not in {"text", "tspan"}:
            continue
        # Only inspect tspan directly if it overrides font-size or transform.
        if tag == "tspan" and _attribute(box.element, "font-size") is None and box.element.get("transform") is None:
            continue
        text = " ".join(
            part.strip() for part in box.element.itertext() if part and part.strip()
        )
        if not text:
            continue
        if _effective_fill_opacity(box) < 0.15:
            continue

        size = _rendered_font_size(box)
        _ax, ay = _text_anchor(box)
        if _is_footer_or_page_box(box, canvas_h, ay, text):
            if size + 1e-6 < min_footer:
                below_footer.append((size, text[:40]))
            continue

        if size + 1e-6 < min_caption:
            below_caption.append((size, text[:40]))
        elif tag == "text" and size + 1e-6 < min_body:
            # Text in header/footer/decoration groups or caption/source/footnote/credit/kicker
            # ids uses the 16px caption floor rather than the 20px body floor.
            if not _is_caption_or_chrome_box(box) and cjk_equivalent_units(text) >= body_min_units:
                below_body.append((size, text[:40]))

    if below_caption:
        smallest = min(size for size, _ in below_caption)
        samples = [snippet for _, snippet in below_caption[:3]]
        findings.append(
            LintFinding(
                code="MIN_FONT_SIZE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {len(below_caption)} visible text element(s) "
                    f"below the {min_caption:g}px caption minimum (smallest {smallest:.1f}px, "
                    f"e.g. {samples[0]!r}). Cut copy or simplify layout instead of shrinking text."
                ),
                details={
                    "kind": "below_caption_min",
                    "min_size_px": round(smallest, 2),
                    "threshold_px": min_caption,
                    "count": len(below_caption),
                    "samples": samples,
                },
            )
        )

    if below_body:
        smallest = min(size for size, _ in below_body)
        samples = [snippet for _, snippet in below_body[:3]]
        findings.append(
            LintFinding(
                code="MIN_FONT_SIZE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {len(below_body)} body text run(s) below "
                    f"{min_body:g}px (smallest {smallest:.1f}px, e.g. {samples[0]!r}). "
                    "Raise body copy to >= 20px and trim text rather than squeezing more in."
                ),
                details={
                    "kind": "below_body_min",
                    "min_size_px": round(smallest, 2),
                    "threshold_px": min_body,
                    "count": len(below_body),
                    "samples": samples,
                },
            )
        )

    if below_footer:
        smallest = min(size for size, _ in below_footer)
        findings.append(
            LintFinding(
                code="MIN_FONT_SIZE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} footer/page-number text is {smallest:.1f}px, "
                    f"below the {min_footer:g}px footer floor. Keep footer/folio text >= 12px."
                ),
                details={
                    "kind": "below_footer_min",
                    "min_size_px": round(smallest, 2),
                    "threshold_px": min_footer,
                    "count": len(below_footer),
                },
            )
        )


def _check_line_breaks(root: ET.Element, slide_id: str, findings: list[LintFinding]) -> None:
    broken: dict[str, list[str]] = {}
    for box in _walk(root):
        if box.hidden or _local_name(box.element.tag) != "text":
            continue
        rows = reading_checks.text_rows(box.element, _effective_font_size(box))
        for kind, sample in reading_checks.line_break_issues(rows):
            broken.setdefault("lonely_character" if kind == "lonely_character" else "bad_break", []).append(sample)
    advice = {
        "bad_break": "Punctuation must not start (or an opening quote end) a line, and a number stays with its digits and %",
        "lonely_character": "The last line is a single character; break the line earlier",
    }
    for kind, samples in broken.items():
        findings.append(
            LintFinding(
                code="LINE_BREAK",
                severity="error" if kind == "bad_break" else "warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=f"Slide {slide_id}: {advice[kind]} (e.g. {samples[0]!r}).",
                details={"kind": kind, "samples": samples[:5]},
            )
        )


def _check_colour_key(root: ET.Element, slide_id: str, findings: list[LintFinding]) -> None:
    texts = [
        _element_text(box.element)
        for box in _walk(root)
        if not box.hidden and _local_name(box.element.tag) == "text"
    ]
    if not reading_checks.named_colours("；".join(texts))[0]:
        return
    import page_visuals

    issues = reading_checks.colour_key_issues(texts, page_visuals.painted_areas(root))
    if issues:
        name, colour, neighbour, kind = issues[0]
        findings.append(
            LintFinding(
                code="COLOUR_ONLY_KEY",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} explains the picture by colour alone ({name}: {colour}), and a "
                    f"colour-blind viewer ({kind}) sees it almost like {neighbour}. Add hatching, cracks, an "
                    "outline, a gap or a direct label, and say so in the key (e.g. 带斜纹的红格是…)."
                ),
                details={"issues": [list(issue) for issue in issues]},
            )
        )


def _check_venue_size(
    root: ET.Element, slide_id: str, venue: str | None, findings: list[LintFinding]
) -> None:
    """A meeting room or a hall (brief.delivery.venue) needs larger type than a laptop."""

    floors = reading_checks.VENUE_FLOORS_PX.get(venue or "")
    if floors is None:
        return
    body_floor, key_floor = floors
    small: list[tuple[float, float, str]] = []
    for box in _walk(root):
        if box.hidden or _local_name(box.element.tag) != "text":
            continue
        text, size = _element_text(box.element), _rendered_font_size(box)
        if reading_checks.explains_picture(text):
            floor = key_floor
        elif _is_footer_or_page_box(box, _canvas_size(root)[1], _text_anchor(box)[1], text) or _is_caption_or_chrome_box(box):
            continue
        else:
            floor = body_floor if cjk_equivalent_units(text) >= 8 else key_floor
        if text and size + 1e-6 < floor:
            small.append((size, floor, text[:40]))
    if small:
        size, floor, sample = min(small)
        findings.append(
            LintFinding(
                code="VENUE_FONT_SIZE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {len(small)} text(s) too small for a {venue} "
                    f"(e.g. {sample!r} at {size:g}px, needs {floor:g}px). Say less, then enlarge it."
                ),
                details={"venue": venue, "count": len(small), "samples": [list(item) for item in small[:5]]},
            )
        )


def _cluster_text_blocks(
    text_layouts: list[_TextLayout],
    pill_text_indices: set[int],
    config: dict[str, Any],
    cards: list[_RectInfo] | None = None,
) -> list[list[_TextLayout]]:
    """Cluster content `<text>` elements into distinct visual text blocks by group & proximity.

    Excludes chrome/header/footer/decoration/caption/source elements so only real content
    reading blocks count toward TEXT_BLOCK_COUNT. Within a shared `<g>`, multi-column texts
    sitting on the same horizontal row band (not inside separate card rects) merge into a
    single row block (e.g. editorial three-row hairline lists).
    """

    # Skip tiny pill-index badges (<=8 chars inside a pill rect) that share a parent group
    # with real card copy, since pill clutter is tracked by PILL_TAG_COUNT.
    groups_with_non_pill: set[int] = {
        id(layout.parent_group)
        for idx, layout in enumerate(text_layouts)
        if idx not in pill_text_indices
        and layout.parent_group is not None
        and not _is_non_content_text_box(layout.box)
    }
    items = [
        layout
        for idx, layout in enumerate(text_layouts)
        if not _is_non_content_text_box(layout.box)
        and not (
            idx in pill_text_indices
            and len(layout.text.strip()) <= 8
            and layout.parent_group is not None
            and id(layout.parent_group) in groups_with_non_pill
        )
    ]
    n = len(items)
    if n == 0:
        return []

    card_list = cards or []
    item_card: list[int | None] = []
    for layout in items:
        enclosing = [
            (card.area, card.index)
            for card in card_list
            if _rect_contains_text(card, layout)
        ]
        item_card.append(min(enclosing)[1] if enclosing else None)

    y_gap_cap = float(config["text_cluster_y_gap_px"])
    x_gap_cap = float(config["text_cluster_x_gap_px"])
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        a = items[i]
        for j in range(i + 1, n):
            b = items[j]
            # Never merge across different direct <g> parents when both have explicit groups.
            if a.parent_group is not b.parent_group and _module_key(a.parent_group) != _module_key(b.parent_group):
                continue
            max_fs = max(a.font_size, b.font_size)
            horiz_gap = max(0.0, max(a.left, b.left) - min(a.right, b.right))
            vert_gap = max(0.0, max(a.top, b.top) - min(a.bottom, b.bottom))
            # Vertical stack in the same column
            same_column = horiz_gap <= x_gap_cap
            close_vertically = vert_gap <= max(y_gap_cap, 2.0 * max_fs)
            # Horizontal pair on the same row
            same_row = vert_gap <= max(16.0, 0.8 * max_fs)
            close_horizontally = horiz_gap <= max(x_gap_cap, 2.5 * max_fs)
            # Editorial hairline row: same explicit <g>, same horizontal row band, not separate cards
            same_row_group = (
                a.parent_group is not None
                and same_row
                and item_card[i] == item_card[j]
            )
            # Labels of one chart are read with its marks, as one block. Text in cards still counts.
            same_chart = (
                a.parent_group is not None
                and item_card[i] is None
                and item_card[j] is None
                and _is_chart_group(a.box.element, a.box.ancestors)
            )
            if (
                (same_column and close_vertically)
                or (same_row and close_horizontally)
                or same_row_group
                or same_chart
            ):
                union(i, j)

    clusters: dict[int, list[_TextLayout]] = {}
    for idx, layout in enumerate(items):
        clusters.setdefault(find(idx), []).append(layout)
    return list(clusters.values())


def _check_text_block_count(
    slide_id: str,
    clusters: list[list[_TextLayout]],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    total = len(clusters)
    warn_cap = int(config["max_text_blocks_warn"])
    error_cap = int(config["max_text_blocks_error"])
    if total <= warn_cap:
        return
    severity = "error" if total > error_cap else "warning"
    findings.append(
        LintFinding(
            code="TEXT_BLOCK_COUNT",
            severity=severity,
            owning_layer="svg",
            slide_id=slide_id,
            message=(
                f"Slide {slide_id} has {total} distinct content text blocks "
                f"(warn > {warn_cap}, error > {error_cap}). "
                "Consolidate fragments into <= 6 clear blocks or split across slides."
            ),
            details={
                "block_count": total,
                "content_block_count": total,
                "warn_limit": warn_cap,
                "error_limit": error_cap,
            },
        )
    )


def _rect_encloses(outer: _RectInfo, inner: _RectInfo) -> bool:
    tol = 2.0
    return (
        outer.left - tol <= inner.left
        and inner.right <= outer.right + tol
        and outer.top - tol <= inner.top
        and inner.bottom <= outer.bottom + tol
        and inner.area < 0.92 * outer.area
    )


def _check_cards_and_nesting(
    slide_id: str,
    cards: list[_RectInfo],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> list[_RectInfo]:
    """Check CARD_COUNT and NESTED_CARD, returning top-level cards for structural signature."""

    max_cards = int(config["max_cards_per_slide"])
    if len(cards) > max_cards:
        findings.append(
            LintFinding(
                code="CARD_COUNT",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {len(cards)} card/container rects holding text "
                    f"(limit {max_cards}). Replace boxed cards with open typography, "
                    "hairline dividers, or asymmetric layout per style DNA."
                ),
                details={"card_count": len(cards), "limit": max_cards},
            )
        )

    if not cards:
        return []

    depths: dict[int, int] = {}
    has_parent: set[int] = set()

    def card_depth(idx: int) -> int:
        if idx in depths:
            return depths[idx]
        candidate = cards[idx]
        parent_depths: list[int] = []
        for other_idx, other in enumerate(cards):
            if other_idx != idx and _rect_encloses(other, candidate):
                has_parent.add(idx)
                parent_depths.append(card_depth(other_idx))
        depth = 1 + (max(parent_depths) if parent_depths else 0)
        depths[idx] = depth
        return depth

    for idx in range(len(cards)):
        card_depth(idx)

    max_depth = max(depths.values(), default=0)
    max_content_depth = max(
        (depths[idx] for idx, card in enumerate(cards) if not card.in_decoration),
        default=0,
    )
    warn_depth = int(config["nested_card_warn_depth"])
    error_depth = int(config["nested_card_error_depth"])

    if max_depth >= warn_depth:
        nested_count = sum(1 for d in depths.values() if d >= warn_depth)
        severity = "error" if max_content_depth >= error_depth else "warning"
        cap_note = (
            " (capped at warning: depth >= 3 inside decoration group)"
            if max_depth >= error_depth and severity == "warning"
            else ""
        )
        findings.append(
            LintFinding(
                code="NESTED_CARD",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} nests container cards {max_depth} levels deep "
                    f"({nested_count} nested box(es); warn >= {warn_depth}, error >= {error_depth}){cap_note}. "
                    "Flatten to at most one surface level and let spacing/type carry hierarchy."
                ),
                details={
                    "max_depth": max_depth,
                    "max_content_depth": max_content_depth,
                    "nested_count": nested_count,
                    "warn_depth": warn_depth,
                    "error_depth": error_depth,
                },
            )
        )

    return [card for idx, card in enumerate(cards) if idx not in has_parent]


def _check_pill_tags(
    slide_id: str,
    pills: list[_RectInfo],
    text_layouts: list[_TextLayout],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    limit = int(config["max_pill_tags_per_slide"])
    if len(pills) <= limit:
        return
    labels: list[str] = []
    for pill in pills[:6]:
        for layout in text_layouts:
            if _rect_contains_text(pill, layout):
                labels.append(layout.text[:24])
                break
    findings.append(
        LintFinding(
            code="PILL_TAG_COUNT",
            severity="warning",
            owning_layer="svg",
            slide_id=slide_id,
            message=(
                f"Slide {slide_id} has {len(pills)} pill tags/badges (limit {limit}). "
                "Drop pill capsules and use plain inline metadata or typographic labels."
            ),
            details={"pill_count": len(pills), "limit": limit, "labels": labels},
        )
    )


def _check_whitespace_ratio(
    root: ET.Element,
    slide_id: str,
    text_layouts: list[_TextLayout],
    rects: list[_RectInfo],
    canvas_size: tuple[float, float],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    canvas_w, canvas_h = canvas_size
    mx = float(config["safe_margin_x"])
    my = float(config["safe_margin_y"])
    safe_x1, safe_y1 = mx, my
    safe_x2, safe_y2 = max(mx + 1.0, canvas_w - mx), max(my + 1.0, canvas_h - my)
    safe_area = (safe_x2 - safe_x1) * (safe_y2 - safe_y1)
    if safe_area <= 0:
        return

    clipped: list[tuple[float, float, float, float]] = []

    def add_box(x1: float, y1: float, x2: float, y2: float) -> None:
        cx1 = max(safe_x1, min(safe_x2, x1))
        cy1 = max(safe_y1, min(safe_y2, y1))
        cx2 = max(safe_x1, min(safe_x2, x2))
        cy2 = max(safe_y1, min(safe_y2, y2))
        if cx2 > cx1 and cy2 > cy1:
            clipped.append((cx1, cy1, cx2, cy2))

    for layout in text_layouts:
        add_box(layout.left, layout.top, layout.right, layout.bottom)

    for rect in rects:
        if rect.in_footer or not rect.has_fill or rect.opacity < 0.15:
            continue
        edges = (rect.left <= 1, rect.top <= 1, rect.right >= canvas_w - 1, rect.bottom >= canvas_h - 1)
        if sum(edges) >= 2:
            continue  # a colour ground running off the page is a second background, not a card
        add_box(rect.left, rect.top, rect.right, rect.bottom)

    # Also include filled circles/ellipses (excluding background/footer/faint shapes)
    for box in _walk(root):
        if box.hidden or _is_in_background(box.element, box.ancestors):
            continue
        tag = _local_name(box.element.tag)
        if tag not in {"circle", "ellipse"}:
            continue
        has_fill, fill_raw = _has_visible_fill(box.element, box.ancestors)
        if _is_in_decoration(box.element, box.ancestors) and str(fill_raw).startswith("url("):
            continue  # a soft glow is still empty space
        if not has_fill or _effective_fill_opacity(box) < 0.15:
            continue
        cx = _number(box.element.get("cx"), 0.0) or 0.0
        cy = _number(box.element.get("cy"), 0.0) or 0.0
        if tag == "circle":
            rx = ry = _number(box.element.get("r"), 0.0) or 0.0
        else:
            rx = _number(box.element.get("rx"), 0.0) or 0.0
            ry = _number(box.element.get("ry"), 0.0) or 0.0
        if rx <= 0 or ry <= 0:
            continue
        tx, ty, sx, sy = _element_transform(box)
        px, py = tx + sx * cx, ty + sy * cy
        arx, ary = abs(sx) * rx, abs(sy) * ry
        if 2 * arx >= 0.85 * canvas_w and 2 * ary >= 0.85 * canvas_h:
            continue
        if _is_footer_or_page_box(box, canvas_h, py):
            continue
        add_box(px - arx, py - ary, px + arx, py + ary)

    coverage = _union_rect_area(clipped) / safe_area
    max_cov = float(config["max_content_coverage"])
    if coverage > max_cov:
        findings.append(
            LintFinding(
                code="WHITESPACE_RATIO",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} covers {coverage:.0%} of the safe area "
                    f"(limit {max_cov:.0%}, leaving only {1.0 - coverage:.0%} whitespace). "
                    "Remove filled card containers or trim elements to restore breathing room."
                ),
                details={
                    "coverage": round(coverage, 3),
                    "whitespace_ratio": round(max(0.0, 1.0 - coverage), 3),
                    "max_coverage": max_cov,
                },
            )
        )


def _content_y_spans(
    root: ET.Element,
    text_layouts: list[_TextLayout],
    rects: list[_RectInfo],
) -> list[tuple[float, float]]:
    """Vertical extents of content (non-chrome text, rects, images, shapes, rules)."""

    y_spans: list[tuple[float, float]] = []
    for layout in text_layouts:
        if _is_non_content_text_box(layout.box):
            continue
        y_spans.append((layout.top, layout.bottom))

    for rect in rects:
        if rect.in_decoration or rect.in_footer:
            continue
        if _is_in_role(rect.element, rect.ancestors, CHROME_ROLES):
            continue
        y_spans.append((rect.top, rect.bottom))

    for box in _walk(root):
        if box.hidden or _is_in_background(box.element, box.ancestors):
            continue
        tag = _local_name(box.element.tag)
        if tag == "image":
            y = _number(box.element.get("y"), 0.0) or 0.0
            h = _number(box.element.get("height"), 0.0) or 0.0
            w = _number(box.element.get("width"), 0.0) or 0.0
            if w > 0 and h > 0:
                _tx, ty, _sx, sy = _element_transform(box)
                y1, y2 = ty + sy * y, ty + sy * (y + h)
                y_spans.append((min(y1, y2), max(y1, y2)))
        elif tag in {"circle", "ellipse"} and not box.chrome:
            cy = _number(box.element.get("cy"), 0.0) or 0.0
            ry = _number(box.element.get("r" if tag == "circle" else "ry"), 0.0) or 0.0
            if ry > 0:
                _tx, ty, _sx, sy = _element_transform(box)
                py, ary = ty + sy * cy, abs(sy) * ry
                y_spans.append((py - ary, py + ary))
        elif tag == "line" and not box.chrome:
            y1_raw = _number(box.element.get("y1"))
            y2_raw = _number(box.element.get("y2"))
            if y1_raw is not None and y2_raw is not None:
                _tx, ty, _sx, sy = _element_transform(box)
                p1, p2 = ty + sy * y1_raw, ty + sy * y2_raw
                y_spans.append((min(p1, p2), max(p1, p2)))
        elif tag == "path" and not box.chrome and not _is_in_decoration(box.element, box.ancestors):
            import page_visuals  # noqa: PLC0415 - imports this module

            ys = [y for _x, y in page_visuals.path_points(box.element.get("d") or "")]
            if ys:
                _tx, ty, _sx, sy = _element_transform(box)
                p1, p2 = ty + sy * min(ys), ty + sy * max(ys)
                y_spans.append((min(p1, p2), max(p1, p2)))

    return y_spans


def _check_content_vertical_balance(
    root: ET.Element,
    slide: dict[str, Any],
    text_layouts: list[_TextLayout],
    rects: list[_RectInfo],
    canvas_size: tuple[float, float],
    config: dict[str, Any],
    style: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    """Warn when non-statement content leaves a large empty bottom band or an internal hole."""

    archetype = str(slide.get("archetype") or "").strip().casefold()
    if archetype in _VERTICAL_BALANCE_EXEMPT_ARCHETYPES:
        return

    _canvas_w, canvas_h = canvas_size
    margin_y = float(config["safe_margin_y"])
    if isinstance(style, dict) and isinstance(style.get("grid"), dict):
        grid_my = _number(style["grid"].get("margin_y"))
        if grid_my is not None and 0.0 <= grid_my < canvas_h * 0.35:
            margin_y = grid_my
    safe_y1 = margin_y
    safe_y2 = max(margin_y + 1.0, canvas_h - margin_y)
    safe_h = safe_y2 - safe_y1
    if safe_h <= 0:
        return

    y_spans = _content_y_spans(root, text_layouts, rects)

    if not y_spans:
        return

    max_y = max(bottom for _, bottom in y_spans)
    rel_bottom = (max_y - safe_y1) / safe_h
    bottom_empty = (safe_y2 - max_y) / safe_h
    max_top_ratio = float(config["vertical_balance_max_top_ratio"])
    min_bottom_empty = float(config["vertical_balance_min_bottom_empty_ratio"])

    if rel_bottom <= max_top_ratio + 1e-9 and bottom_empty >= min_bottom_empty - 1e-9:
        slide_id = str(slide.get("id"))
        findings.append(
            LintFinding(
                code="CONTENT_VERTICAL_BALANCE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} ({archetype or 'content'}) packs all content into the top "
                    f"{max(0.0, rel_bottom):.0%} of the safe area, leaving the bottom "
                    f"{bottom_empty:.0%} empty. Vertically center/anchor the content block, raise "
                    "short body copy to >= 24px, or add a DNA-consistent visual/numeral."
                ),
                details={
                    "archetype": archetype,
                    "content_bottom_y": round(max_y, 1),
                    "safe_y1": round(safe_y1, 1),
                    "safe_y2": round(safe_y2, 1),
                    "top_band_ratio": round(rel_bottom, 3),
                    "bottom_empty_ratio": round(bottom_empty, 3),
                    "kind": "bottom_empty",
                    "max_top_ratio": max_top_ratio,
                    "min_bottom_empty": min_bottom_empty,
                },
            )
        )

    max_gap_ratio = float(config.get("vertical_balance_max_internal_gap_ratio", 1.0))
    clipped = sorted(
        (max(top, safe_y1), min(bottom, safe_y2))
        for top, bottom in y_spans
        if bottom > safe_y1 and top < safe_y2
    )
    merged: list[list[float]] = []
    for top, bottom in clipped:
        if merged and top <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], bottom)
        else:
            merged.append([top, bottom])
    gap_px, gap_top = 0.0, 0.0
    for upper, lower in zip(merged, merged[1:]):
        if lower[0] - upper[1] > gap_px:
            gap_px, gap_top = lower[0] - upper[1], upper[1]
    gap_ratio = gap_px / safe_h
    if gap_ratio >= max_gap_ratio - 1e-9:
        slide_id = str(slide.get("id"))
        findings.append(
            LintFinding(
                code="CONTENT_VERTICAL_BALANCE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} ({archetype or 'content'}) has an empty horizontal band of "
                    f"{gap_px:.0f}px ({gap_ratio:.0%} of the safe height) starting at y={gap_top:.0f}. "
                    "Close the gap: tighten the rhythm between title and body, enlarge the "
                    "content block, or move the anchor element so the page reads as one composition."
                ),
                details={
                    "kind": "internal_gap",
                    "archetype": archetype,
                    "gap_px": round(gap_px, 1),
                    "gap_top_y": round(gap_top, 1),
                    "gap_ratio": round(gap_ratio, 3),
                    "max_internal_gap_ratio": max_gap_ratio,
                },
            )
        )


def _check_progress_bar_decor(
    slide_id: str,
    rects: list[_RectInfo],
    text_layouts: list[_TextLayout],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    max_h = float(config["progress_bar_max_height_px"])
    min_w = float(config["progress_bar_min_width_px"])
    severity = str(config.get("progress_bar_decor_severity", "warning"))
    if severity not in SEVERITIES:
        severity = "warning"

    bar_candidates = [
        rect
        for rect in rects
        if rect.has_fill
        and not rect.in_chart
        and not rect.in_footer
        and 4.0 <= rect.height <= max_h
        and rect.width >= 8.0
        and not any(_rect_contains_text(rect, layout) for layout in text_layouts)
    ]

    matched_tracks: list[_RectInfo] = []
    seen_track_indices: set[int] = set()
    for i, track in enumerate(bar_candidates):
        if track.index in seen_track_indices:
            continue
        if track.width < min_w or (track.width / max(1.0, track.height)) < 4.0:
            continue
        for fill_bar in bar_candidates[i + 1 :]:
            if abs(track.top - fill_bar.top) > 3.0:
                continue
            if abs(track.height - fill_bar.height) > 3.0:
                continue
            if fill_bar.left < track.left - 2.0 or fill_bar.right > track.right + 2.0:
                continue
            if fill_bar.width > track.width + 2.0:
                continue
            if track.fill_raw == fill_bar.fill_raw:
                continue
            seen_track_indices.add(track.index)
            matched_tracks.append(track)
            break

    if matched_tracks:
        findings.append(
            LintFinding(
                code="PROGRESS_BAR_DECOR",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} contains {len(matched_tracks)} decorative progress-bar "
                    "pair(s) outside any chart group. Drop ornamental progress bars or "
                    "replace them with plain numbers or a properly labelled chart group."
                ),
                details={"count": len(matched_tracks)},
            )
        )


def _check_font_role_mismatch(
    root: ET.Element,
    slide_id: str,
    allowed_families: set[str] | None,
    findings: list[LintFinding],
) -> None:
    if not allowed_families:
        return
    mismatched: list[str] = []
    seen: set[str] = set()

    def inspect_stack(raw: str | None) -> None:
        if not raw:
            return
        for family in _split_font_stack(raw):
            key = family.casefold()
            if key in _GENERIC_FONT_FAMILIES or key in allowed_families or key in seen:
                continue
            seen.add(key)
            mismatched.append(family)

    checked_any = False
    for box in _walk(root):
        if box.hidden:
            continue
        if _local_name(box.element.tag) not in {"text", "tspan"}:
            continue
        if not _element_text(box.element):
            continue
        checked_any = True
        inspect_stack(_effective_attribute(box.element, box.ancestors, "font-family"))

    if not checked_any:
        inspect_stack(_attribute(root, "font-family"))

    if mismatched:
        findings.append(
            LintFinding(
                code="FONT_ROLE_MISMATCH",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} uses font family/families not defined in "
                    f"style.json `type.roles`: {', '.join(mismatched)}. "
                    "Switch to the typeface roles configured in style.json."
                ),
                details={
                    "mismatched_families": mismatched,
                    "allowed_families": sorted(allowed_families),
                },
            )
        )


def _slide_has_uppercase_latin_kicker(
    text_layouts: list[_TextLayout],
    canvas_height: float,
    config: dict[str, Any],
) -> str | None:
    max_font = float(config["kicker_max_font_px"])
    for layout in text_layouts:
        if layout.font_size > max_font:
            continue
        in_kicker_group = any(
            any(tok in (node.get("id") or "").casefold() for tok in _KICKER_ID_TOKENS)
            for node in (*layout.box.ancestors, layout.box.element)
        )
        in_top_band = layout.top <= canvas_height * 0.30 and not layout.in_decoration
        if not (in_kicker_group or in_top_band):
            continue
        text = layout.text.strip()
        if not text or _CJK_RE.search(text):
            continue
        letters = [ch for ch in text if ch.isalpha() and ch.isascii()]
        if len(letters) < 4:
            continue
        upper_ratio = sum(1 for ch in letters if ch.isupper()) / len(letters)
        if upper_ratio >= 0.90:
            return text
    return None


def _check_kicker_repetition(
    kicker_slides: list[tuple[str, str]],
    total_slides: int,
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    if total_slides <= 0 or not kicker_slides:
        return
    max_ratio = float(config["kicker_max_slide_ratio"])
    ratio = len(kicker_slides) / total_slides
    # Require >= 2 slides for repetition unless style explicitly forbids kickers (ratio == 0).
    if max_ratio <= 0.0:
        triggered = len(kicker_slides) >= 1
    else:
        triggered = len(kicker_slides) >= 2 and ratio > max_ratio
    if not triggered:
        return
    slide_ids = [sid for sid, _ in kicker_slides]
    samples = [txt[:40] for _, txt in kicker_slides[:3]]
    findings.append(
        LintFinding(
            code="KICKER_REPETITION",
            severity="warning",
            owning_layer="svg",
            slide_id=None,
            message=(
                f"{len(kicker_slides)}/{total_slides} slides ({ratio:.0%}) open with a small "
                f"ALL-CAPS Latin kicker (limit {max_ratio:.0%}, e.g. {samples[0]!r}). "
                "Drop repetitive eyebrows and let headline scale and page rhythm structure sections."
            ),
            details={
                "slides": slide_ids,
                "count": len(kicker_slides),
                "total_slides": total_slides,
                "ratio": round(ratio, 3),
                "max_ratio": max_ratio,
                "samples": samples,
            },
        )
    )


def _estimate_column_count(
    top_cards: list[_RectInfo],
    text_layouts: list[_TextLayout],
    canvas_height: float,
) -> int:
    intervals: list[tuple[float, float]] = []
    if top_cards:
        intervals = [(card.left, card.right) for card in top_cards]
    else:
        body_texts = [
            layout
            for layout in text_layouts
            if layout.top >= canvas_height * 0.28 and not layout.in_decoration
        ]
        intervals = [(layout.left, layout.right) for layout in body_texts]
    if not intervals:
        return 1
    intervals.sort()
    columns: list[list[float]] = []
    for x1, x2 in intervals:
        if not columns or x1 > columns[-1][1] - 12.0:
            columns.append([x1, x2])
        else:
            columns[-1][1] = max(columns[-1][1], x2)
    return min(4, len(columns))


def _svg_structural_signature(
    root: ET.Element,
    top_cards: list[_RectInfo],
    text_layouts: list[_TextLayout],
    canvas_size: tuple[float, float],
) -> str:
    canvas_w, canvas_h = canvas_size
    has_photo = False
    for box in _walk(root):
        if box.hidden or _local_name(box.element.tag) != "image":
            continue
        w = _number(box.element.get("width"), 0.0) or 0.0
        h = _number(box.element.get("height"), 0.0) or 0.0
        # A placed transparent asset sits in a decoration group but still shapes the page.
        is_asset = any((a.get("id") or "").startswith("asset-") for a in box.ancestors)
        if w * h >= 40000.0 and (is_asset or not _is_in_decoration(box.element, box.ancestors)):
            has_photo = True
            break
    cols = _estimate_column_count(top_cards, text_layouts, canvas_h)
    card_count = len(top_cards)
    if card_count >= 1:
        bucket = f"{min(card_count, 4)}{'+' if card_count >= 4 else ''}-cards"
        return f"{bucket}:{cols}col:{'img' if has_photo else 'noimg'}"
    max_fs = max((layout.font_size for layout in text_layouts), default=0.0)
    scale_band = "giant" if max_fs >= 80.0 else "standard"
    role = (root.get("data-pptx-page-role") or "content").strip().casefold()
    return f"open:{role}:{cols}col:{scale_band}:{'img' if has_photo else 'noimg'}"


def _check_archetype_diversity(
    slides: list[dict[str, Any]],
    signatures: list[tuple[str, str]],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    # 1. Deck-level distinct archetype ratio for decks >= 6 slides
    min_slides = int(config["diversity_min_slides"])
    if len(slides) >= min_slides:
        archetypes = [
            str(slide.get("archetype")).strip()
            for slide in slides
            if isinstance(slide.get("archetype"), str) and str(slide.get("archetype")).strip()
        ]
        distinct = sorted(set(archetypes))
        required = math.ceil(len(slides) / 2)
        if len(distinct) < required:
            findings.append(
                LintFinding(
                    code="ARCHETYPE_DIVERSITY",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=None,
                    message=(
                        f"Deck has {len(slides)} slides but only {len(distinct)} distinct "
                        f"archetype(s) ({', '.join(distinct) or 'none'}); decks of "
                        f">= {min_slides} slides need at least {required} distinct archetypes "
                        "(ceil(n/2)). Vary layout archetypes in storyboard.json."
                    ),
                    details={
                        "kind": "low_distinct_archetypes",
                        "slide_count": len(slides),
                        "distinct_count": len(distinct),
                        "required": required,
                        "archetypes": distinct,
                    },
                )
            )

    # 2. >= 3 consecutive structurally similar SVG slides
    max_run = int(config["max_consecutive_similar"])
    if len(signatures) > max_run:
        start = 0
        for idx in range(1, len(signatures) + 1):
            same = idx < len(signatures) and signatures[idx][1] == signatures[idx - 1][1]
            if same:
                continue
            run = signatures[start:idx]
            if len(run) > max_run:
                slide_ids = [sid for sid, _ in run]
                sig = run[0][1]
                findings.append(
                    LintFinding(
                        code="ARCHETYPE_DIVERSITY",
                        severity="warning",
                        owning_layer="storyboard",
                        slide_id=slide_ids[0],
                        message=(
                            f"{len(run)} consecutive slides share the same visual layout "
                            f"structure ({sig}): {', '.join(slide_ids)}. "
                            "Break the repetition with a contrasting composition (e.g. open statement, split media, or big KPI)."
                        ),
                        details={
                            "kind": "consecutive_similar_structure",
                            "signature": sig,
                            "slides": slide_ids,
                            "run_length": len(run),
                            "max_consecutive": max_run,
                        },
                    )
                )
            start = idx


def _build_report(
    findings: list[LintFinding],
    *,
    scope: str = "full",
    selected_slides: list[str] | None = None,
) -> LintReport:
    errors = sum(1 for finding in findings if finding.severity == "error")
    warnings = sum(1 for finding in findings if finding.severity == "warning")
    by_code: dict[str, int] = {}
    by_layer: dict[str, dict[str, int]] = {}
    for finding in findings:
        by_code[finding.code] = by_code.get(finding.code, 0) + 1
        layer_summary = by_layer.setdefault(
            finding.owning_layer,
            {"error": 0, "warning": 0, "total": 0},
        )
        layer_summary[finding.severity] = layer_summary.get(finding.severity, 0) + 1
        layer_summary["total"] += 1
    summary: dict[str, Any] = {
        "errors": errors,
        "warnings": warnings,
        "total": len(findings),
        "ok": errors == 0,
        "scope": scope,
        "by_code": dict(sorted(by_code.items())),
        "by_layer": dict(sorted(by_layer.items())),
    }
    if selected_slides is not None:
        summary["selected_slides"] = list(selected_slides)
    return LintReport(ok=errors == 0, findings=findings, summary=summary)


# --------------------------------------------------------------------------
# M12.3: hero dominance, emphasis discipline and fact tracing


@dataclass(frozen=True)
class _TextRun:
    text: str
    size: float
    fill: str | None
    in_chart: bool
    chrome: bool
    block: int  # id() of the outermost <text>, so tspan lines of one text block stay together
    group: int = 0  # id() of its nearest <g>
    bounds: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)  # of that outermost <text>


def _own_text(element: ET.Element) -> str:
    """Text that belongs to this <text>/<tspan> itself (child tspans excluded)."""
    parts = [element.text or ""]
    for child in element:
        parts.append(child.tail or "")
    return "".join(parts)


def _text_runs(root: ET.Element, *, include_chrome: bool = False) -> list[_TextRun]:
    runs: list[_TextRun] = []
    bounds: dict[int, tuple[float, float, float, float]] = {}
    for box in _walk(root):
        if box.hidden or (box.chrome and not include_chrome):
            continue
        if not _is_text_element(box.element):
            continue
        if _local_name(box.element.tag) == "text":
            bounds[id(box.element)] = _estimate_text_bbox(box)
        text = _own_text(box.element).strip()
        if not text:
            continue
        in_chart = any(
            _local_name(anc.tag) == "g"
            and (any(token in (anc.get("id") or "").casefold() for token in _CHART_ID_TOKENS)
                 or _DIAGRAM_ID_RE.match((anc.get("id") or "").casefold()))
            for anc in box.ancestors
        )
        block = id(next((anc for anc in box.ancestors if _local_name(anc.tag) == "text"), box.element))
        runs.append(
            _TextRun(
                text=text,
                size=_effective_font_size(box),
                fill=_normalize_color(_effective_attribute(box.element, box.ancestors, "fill")),
                in_chart=in_chart,
                chrome=box.chrome,
                block=block,
                group=id(next((anc for anc in reversed(box.ancestors) if _local_name(anc.tag) == "g"), root)),
                bounds=bounds.get(block, (0.0, 0.0, 0.0, 0.0)),
            )
        )
    return runs


def _same_headline(a: _TextRun, b: _TextRun) -> bool:
    """Whether two runs read as neighbouring lines: one group, one size, and less than a line apart."""
    if (a.group, a.size) != (b.group, b.size):
        return False
    if a.block == b.block:
        return True
    (al, at, ar, ab), (bl, bt, br, bb) = a.bounds, b.bounds
    return max(bl - ar, al - br) <= a.size and max(bt - ab, at - bb) <= a.size


def _runs_with_phrase(runs: list[_TextRun], phrase: str) -> list[_TextRun]:
    """Runs that show ``phrase``, also when a headline breaks it over several lines.

    Lines count as one headline when they follow each other in one group at one size, close together.
    """
    if not phrase:
        return []
    found = [run for run in runs if phrase in _squash_text(run.text)]
    if _NUMBER_RE.search(phrase):
        return found  # digits from neighbouring lines must never add up to a number
    start = 0
    for end in range(1, len(runs) + 1):
        if end < len(runs) and _same_headline(runs[end - 1], runs[end]):
            continue
        lines = runs[start:end]
        if len(lines) > 1 and phrase in "".join(_squash_text(run.text) for run in lines):
            found += [run for run in lines if run not in found]
        start = end
    return found


def _squash_text(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("，", ",")


def _hero_key(hero: str) -> str:
    """The part of the hero that must appear verbatim: its first number, else the whole phrase."""
    import content_analyze  # noqa: PLC0415

    numbers = content_analyze.extract_numbers(hero)
    if numbers:
        raw = numbers[0]["raw"]
        match = re.match(r"[+\-−]?[\d,]+(?:\.\d+)?", raw)
        return _squash_text(match.group(0) if match else raw)
    return _squash_text(hero)


def _check_copy_discipline(
    root: ET.Element,
    slide: dict[str, Any],
    style: dict[str, Any] | None,
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    copy = slide.get("copy")
    if not isinstance(copy, dict) or not str(copy.get("hero") or "").strip():
        return
    slide_id = str(slide.get("id"))
    hero = str(copy["hero"]).strip()
    key = _hero_key(hero)
    runs = _text_runs(root)
    hero_runs = _runs_with_phrase(runs, key)
    if not hero_runs:
        findings.append(
            LintFinding(
                code="HERO_MISSING",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} declares copy.hero {hero!r} but no visible text contains "
                    f"{key!r}. Put the hero on the page as live text, or fix copy.hero in storyboard.json."
                ),
                details={"hero": hero, "hero_key": key},
            )
        )
    else:
        hero_size = max(run.size for run in hero_runs)
        hero_blocks = {run.block for run in hero_runs}
        others = [
            run for run in runs
            if run not in hero_runs and not run.in_chart and run.block not in hero_blocks
        ]
        rival = max(others, key=lambda run: run.size, default=None)
        min_ratio = float(config.get("hero_min_ratio", 1.25))
        if rival is not None and hero_size < rival.size * min_ratio:
            relation = "smaller than" if hero_size < rival.size else (
                "the same size as" if hero_size == rival.size else "barely larger than"
            )
            findings.append(
                LintFinding(
                    code="HERO_NOT_DOMINANT",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} hero {hero!r} is {hero_size:g}px, {relation} "
                        f"{rival.text[:24]!r} ({rival.size:g}px). Make the hero the single largest "
                        f"element (>= {min_ratio:g}x any other text) or demote the rival."
                    ),
                    details={
                        "hero": hero,
                        "hero_px": hero_size,
                        "rival_text": rival.text[:40],
                        "rival_px": rival.size,
                        "min_ratio": min_ratio,
                    },
                )
            )

    palette = style.get("palette") if isinstance(style, dict) else None
    accent = _normalize_color(palette.get("accent")) if isinstance(palette, dict) else None
    if not accent:
        return
    accent_text = _normalize_color(palette.get("accent_text")) or accent
    accent_runs = [
        run for run in runs
        if run.fill in (accent, accent_text) and not run.in_chart and run not in hero_runs
    ]
    limit = int(config.get("max_emphasis_runs", 2))
    if len(accent_runs) > limit:
        findings.append(
            LintFinding(
                code="EMPHASIS_OVERUSE",
                severity="warning",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} sets {len(accent_runs)} text runs besides the hero in the accent "
                    f"colour {accent} (limit {limit}): "
                    + ", ".join(repr(run.text[:12]) for run in accent_runs[:5])
                    + ". Keep accent for the hero and at most two emphasis spans (copy.emphasis)."
                ),
                details={"accent": accent, "runs": [run.text[:40] for run in accent_runs], "limit": limit},
            )
        )


def _check_archetype_content_fit(
    deck: Path,
    slides: list[dict[str, Any]],
    selected: list[str] | None,
    findings: list[LintFinding],
) -> None:
    """M12.2: the archetype must be fillable by the content units the slide references."""
    content_map = _load_json(deck / "content_map.json")
    if not isinstance(content_map, dict):
        return
    import archetype_fit  # noqa: PLC0415

    units_by_id = {
        str(unit.get("id")): unit
        for unit in content_map.get("units", []) or []
        if isinstance(unit, dict)
    }
    for slide in slides:
        slide_id = str(slide.get("id"))
        if selected is not None and slide_id not in selected:
            continue
        hard, soft = archetype_fit.check_slide(slide, units_by_id)
        archetype = str(slide.get("archetype"))
        for problem in hard:
            findings.append(
                LintFinding(
                    code="ARCHETYPE_CONTENT_FIT",
                    severity="error",
                    owning_layer="storyboard",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} uses `{archetype}` but its content cannot fill it: {problem}. "
                        "Pick another archetype (`engine.py suggest-archetypes`) or change content_units."
                    ),
                    details={"archetype": archetype, "content_units": slide.get("content_units"), "kind": "hard"},
                )
            )
        if soft and not hard:
            findings.append(
                LintFinding(
                    code="ARCHETYPE_CONTENT_FIT",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id}: {soft}. Check the choice; if it is deliberate, say why in `fit_reason`."
                    ),
                    details={"archetype": archetype, "content_units": slide.get("content_units"), "kind": "soft"},
                )
            )


def _load_fact_numbers(deck: Path) -> set[str] | None:
    """Absolute numeric values found in the deck's sources, or None when no content map exists."""
    content_map = _load_json(deck / "content_map.json")
    if not isinstance(content_map, dict):
        return None
    import content_analyze  # noqa: PLC0415

    values: set[str] = set()
    for entry in content_map.get("sources", []) or []:
        path = deck / str(entry.get("path", ""))
        if path.is_file():
            for number in content_analyze.extract_numbers(path.read_text(encoding="utf-8")):
                values.add(number["value"].lstrip("-"))
    for unit in content_map.get("units", []) or []:
        for number in unit.get("numbers", []) or []:
            values.add(str(number.get("value", "")).lstrip("-"))
    return values


def _check_fact_trace(
    root: ET.Element,
    slide: dict[str, Any],
    allowed: set[str],
    config: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    import content_analyze  # noqa: PLC0415

    slide_id = str(slide.get("id"))
    derived = {
        str(item.get("value", "")).lstrip("-")
        for item in slide.get("derived") or []
        if isinstance(item, dict)
    }
    missing: list[str] = []
    for run in _text_runs(root, include_chrome=True):
        if run.chrome and _PAGE_NUMBER_RE.match(run.text):
            continue
        text = _AXIS_START_RE.sub("", run.text)  # a scale setting, not a claim
        for number in content_analyze.extract_numbers(text):
            value = number["value"].lstrip("-")
            if value in allowed or value in derived:
                continue
            if number["raw"] not in missing:
                missing.append(number["raw"])
    if not missing:
        return
    severity = str(config.get("fact_trace_severity", "warning"))
    findings.append(
        LintFinding(
            code="FACT_TRACE",
            severity="error" if severity == "error" else "warning",
            owning_layer="storyboard",
            slide_id=slide_id,
            message=(
                f"Slide {slide_id} shows number(s) not found in the source material: "
                + ", ".join(missing)
                + ". Use the source figure verbatim, or register a computed value in the slide's "
                "storyboard `derived` list with its arithmetic `expr`."
            ),
            details={"numbers": missing},
        )
    )


# --------------------------------------------------------------------------
# M13: visual carriers, repeated layouts and element spacing

# Findings about several slides: `details.slides` lists all of them.
MULTI_SLIDE_CODES = frozenset({"TYPE_ONLY_RUN", "LAYOUT_REPEAT", "BLEED_PAGE_BUDGET", "CHART_FORM_REPEAT"})
_CHART_FORM_NAMES = {"bar": "horizontal bars", "column": "standing columns"}
_COLUMN_EMPTY_EXEMPT = frozenset({"cover-hero", "section-break", "statement", "pull-quote"})


def _check_visual_craft(
    pages: list[tuple[dict[str, Any], ET.Element]],
    config: dict[str, Any],
    findings: list[LintFinding],
    paper: str | None = None,
) -> None:
    import page_visuals  # noqa: PLC0415 - imports this module

    bleed: list[tuple[int, str]] = []
    seen: list[tuple[dict[str, Any], set[str], Any]] = []
    for position, (slide, root) in enumerate(pages):
        slide_id = str(slide.get("id"))
        found = page_visuals.detect_visuals(root)
        seen.append((slide, found, page_visuals.layout_signature(root)))

        visual = slide.get("visual")
        carrier = visual.get("carrier") if isinstance(visual, dict) else None
        if carrier and carrier not in found:
            findings.append(
                LintFinding(
                    code="VISUAL_CARRIER_MISSING",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} plans a `{carrier}` visual but the SVG does not contain one "
                        f"(found: {', '.join(sorted(found)) or 'nothing besides text'}). Draw it, or change "
                        "visual.carrier in storyboard.json."
                    ),
                    details={"carrier": carrier, "found": sorted(found)},
                )
            )

        crowded = page_visuals.crowded_pairs(
            root,
            label_ratio=float(config["crowding_label_ratio"]),
            display_ratio=float(config["crowding_display_ratio"]),
            display_px=float(config["crowding_display_px"]),
        )
        if crowded:
            findings.append(
                LintFinding(
                    code="ELEMENT_CROWDING",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} has elements that nearly touch: "
                        + "; ".join(
                            f"{item['a']!r} / {item['b']!r} {item['gap_px']}px (need >= {item['min_px']}px)"
                            for item in crowded[:4]
                        )
                        + ". Move them apart or shrink the larger one."
                    ),
                    details={"pairs": crowded},
                )
            )

        detached = page_visuals.detached_units(
            root,
            max_gap_ratio=float(config["unit_gap_ratio"]),
            min_number_px=float(config["unit_number_min_px"]),
        )
        if detached:
            findings.append(
                LintFinding(
                    code="UNIT_DETACHED",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} separates a number from its unit: "
                        + "; ".join(
                            f"{item['number']} … {item['unit']} {item['gap_px']}px (max {item['max_px']}px)"
                            for item in detached
                        )
                        + ". Put the unit in a <tspan> of the same <text>, or move it closer."
                    ),
                    details={"units": detached},
                )
            )

        split = page_visuals.column_split(root)
        kinds = {block["kind"] for block in split["blocks"]}
        min_gap = float(config["column_min_gap_px"])
        if len(split["blocks"]) >= 3 and {"display", "visual"} <= kinds and min(split["gaps_px"], default=min_gap) < min_gap:
            findings.append(
                LintFinding(
                    code="COLUMN_CROWDING",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} lines up {len(split['blocks'])} things in one row ("
                        + ", ".join(repr(block["label"]) for block in split["blocks"])
                        + f") with only {min(split['gaps_px'])}px between two of them (need >= {min_gap:g}px). "
                        "Keep the number and its picture side by side and move the third below them, "
                        "make it a caption, or give it its own slide."
                    ),
                    details={**split, "min_gap_px": min_gap},
                )
            )

        if slide.get("role") != "cover" and slide.get("archetype") not in _COLUMN_EMPTY_EXEMPT:
            _canvas_w, canvas_h = _canvas_size(root)
            limit = float(config["column_max_empty_ratio"])
            for column in page_visuals.hollow_columns(
                root,
                top=float(config["safe_margin_y"]),
                bottom=canvas_h * 0.867,  # the footer starts here
                gutter=float(config["column_gutter_px"]),
                min_width=float(config["column_min_width_px"]),
            ):
                if column.empty < limit:
                    continue
                findings.append(
                    LintFinding(
                        code="CONTENT_VERTICAL_BALANCE",
                        severity="warning",
                        owning_layer="svg",
                        slide_id=slide_id,
                        message=(
                            f"Slide {slide_id}: the column at x {column.left:.0f}-{column.right:.0f} ends at "
                            f"y={column.bottom:.0f} and leaves {column.empty:.0%} of the height empty below it. "
                            "Enlarge its content, bring in something that belongs there, centre it against the "
                            "other column, or give the page to one of the two."
                        ),
                        details={
                            "kind": "column_empty",
                            "column_px": [round(column.left), round(column.right)],
                            "content_bottom_y": round(column.bottom),
                            "empty_ratio": round(column.empty, 3),
                            "max_empty_ratio": limit,
                        },
                    )
                )

        blocks = page_visuals.colour_blocks(root, paper)
        if blocks and slide.get("role") not in {"cover", "ending"}:
            bleed.append((position, slide_id))
        for block in blocks:
            padding = page_visuals.block_padding(root, block)
            height = block.bottom - block.top
            limit = float(config["colour_block_max_lopsided_ratio"])
            if padding is None or padding[1] - padding[0] < limit * height:
                continue
            findings.append(
                LintFinding(
                    code="CONTENT_VERTICAL_BALANCE",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id}: the content on the {block.fill} block sits {padding[0]:.0f}px from its "
                        f"top but {padding[1]:.0f}px from its bottom. Centre it, enlarge it, or make the block shorter."
                    ),
                    details={
                        "kind": "colour_block",
                        "above_px": round(padding[0]),
                        "below_px": round(padding[1]),
                        "block_height_px": round(height),
                        "max_lopsided_ratio": limit,
                    },
                )
            )

    budget = int(config["max_bleed_pages"])
    touching = [pair for pair in zip(bleed, bleed[1:]) if pair[1][0] == pair[0][0] + 1]
    if len(bleed) > budget or touching:
        ids = [slide_id for _position, slide_id in bleed]
        problem = (
            f"{len(ids)} content slides turn a large part of the page into a solid colour (limit {budget})"
            if len(bleed) > budget
            else "Solid-colour slides follow each other"
        )
        findings.append(
            LintFinding(
                code="BLEED_PAGE_BUDGET",
                severity="warning",
                owning_layer="storyboard",
                slide_id=ids[-1] if len(bleed) > budget else touching[0][1][1],
                message=(
                    f"{problem}: {', '.join(ids)}. Keep them for the turning points, apart from each other, "
                    "and set the rest on the normal page colour. Cover and closing do not count."
                ),
                details={"slides": ids, "limit": budget, "adjacent": [[a[1], b[1]] for a, b in touching]},
            )
        )

    # Runs of pages that show nothing but words (tables and type-art are still words).
    limit = int(config["max_type_only_run"])
    run: list[str] = []
    for index in range(len(seen) + 1):
        if index < len(seen) and not seen[index][1] & page_visuals.NON_TEXT_VISUALS:
            run.append(str(seen[index][0].get("id")))
            continue
        if len(run) > limit:
            findings.append(
                LintFinding(
                    code="TYPE_ONLY_RUN",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=run[0],
                    message=(
                        f"{len(run)} consecutive slides show only text: {', '.join(run)}. Give at least one "
                        "of them a chart, diagram, image or icon set that carries its content."
                    ),
                    details={"slides": list(run), "limit": limit},
                )
            )
        run = []

    max_run, max_pages = int(config["max_chart_form_run"]), int(config["max_chart_form_pages"])
    drawn = [
        (str(slide.get("id")), page_visuals.chart_forms(root)) for slide, root in pages if slide.get("role") == "content"
    ]
    for form, name in _CHART_FORM_NAMES.items():
        used = [slide_id for slide_id, forms in drawn if form in forms]
        runs: list[list[str]] = [[]]
        for slide_id, forms in drawn:
            if form in forms:
                runs[-1].append(slide_id)
            elif runs[-1]:
                runs.append([])
        longest = max(runs, key=len)
        if len(longest) <= max_run and len(used) <= max_pages:
            continue
        ids = used if len(used) > max_pages else longest
        findings.append(
            LintFinding(
                code="CHART_FORM_REPEAT",
                severity="warning",
                owning_layer="storyboard",
                slide_id=ids[-1],
                message=(
                    f"{len(ids)} content slides draw {name}: {', '.join(ids)} (limit {max_run} in a row, "
                    f"{max_pages} in the deck). Keep them where values are ranked and draw what the others mean: "
                    "a before/after as a slope, a share of a whole as one square per item, a gap to a goal as one "
                    "bar with the missing part marked, two numbers as big type."
                ),
                details={"slides": ids, "form": form, "longest_run": len(longest), "total": len(used)},
            )
        )

    # Covers and endings may mirror each other, and morph pairs share a layout on purpose.
    threshold = float(config["layout_repeat_similarity"])
    content = [(i, slide, sig) for i, (slide, _found, sig) in enumerate(seen) if slide.get("role") == "content"]
    for position, (index, slide, signature) in enumerate(content):
        for other_index, other, other_signature in content[position + 1:]:
            if other_index == index + 1 and slide.get("morph_to_next"):
                continue
            similarity = page_visuals.layout_similarity(signature, other_signature)
            if similarity < threshold:
                continue
            pair = [str(slide.get("id")), str(other.get("id"))]
            findings.append(
                LintFinding(
                    code="LAYOUT_REPEAT",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=pair[1],
                    message=(
                        f"Slides {pair[0]} and {pair[1]} place the same kinds of blocks in the same positions "
                        f"(similarity {similarity:.2f}, limit {threshold:g}). Change `composition` of one (scripts/composition.py list): "
                        "move the focus, change the column ratio or use another carrier."
                    ),
                    details={"slides": pair, "similarity": round(similarity, 3), "limit": threshold},
                )
            )


def _check_visual_ideas(storyboard: dict[str, Any], findings: list[LintFinding]) -> None:
    """PR U: once a deck plans visual ideas, the first page people see should have one too."""
    slides = [s for s in storyboard.get("slides") or [] if isinstance(s, dict)]
    if not any((s.get("design_intent") or {}).get("visual_idea") for s in slides):
        return
    for slide in slides:
        if slide.get("role") == "cover" and not (slide.get("design_intent") or {}).get("visual_idea"):
            findings.append(
                LintFinding(
                    code="IDEA_MISSING",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=str(slide.get("id")),
                    message=(
                        f"Slide {slide.get('id')} is the cover but has no design_intent.visual_idea, while other slides do. "
                        "Write what its picture says (engine.py suggest-ideas)."
                    ),
                )
            )


def _check_asset_plan(
    deck: Path,
    storyboard: dict[str, Any],
    pages: list[tuple[dict[str, Any], ET.Element]],
    findings: list[LintFinding],
) -> None:
    """PR Q: images the user asked for are planned, generated and really on the page."""
    import asset_plan  # noqa: PLC0415

    mode = asset_plan.imagery_mode(deck)
    if mode is None:
        return
    slots = [
        (str(slide.get("id")), image)
        for slide in storyboard.get("slides") or []
        if isinstance(slide, dict)
        for image in slide.get("images") or []
        if isinstance(image, dict)
    ]
    imagery = storyboard.get("imagery")
    reason = str(imagery.get("none_reason") or "").strip() if isinstance(imagery, dict) else ""
    if mode != "none" and not slots and not reason:
        findings.append(
            LintFinding(
                code="ASSET_PLAN_MISSING",
                severity="warning",
                owning_layer="storyboard",
                message=(
                    f"brief.imagery is {mode!r} but no slide has an image and imagery.none_reason is empty; "
                    "run image_pipeline.py suggest, or write down why this deck needs none."
                ),
            )
        )
    for slide_id, image in slots:
        if mode == "none" or (mode == "photo-only" and image.get("kind") == "cutout"):
            findings.append(
                LintFinding(
                    code="ASSET_AGAINST_CHOICE",
                    severity="warning",
                    owning_layer="storyboard",
                    slide_id=slide_id,
                    message=f"image {image.get('id')!r} contradicts the user's choice brief.imagery={mode!r}.",
                )
            )
    for slide, root in pages:
        used = {
            Path(element.get("href") or element.get(_XLINK_HREF) or "").name
            for element in root.iter()
            if _local_name(element.tag) == "image"
        }
        for image in slide.get("images") or []:
            path = asset_plan.image_file(deck, image)
            if path.is_file() and path.name in used:
                continue
            state = "is not placed on the page" if path.is_file() else "was never generated"
            findings.append(
                LintFinding(
                    code="ASSET_NOT_PLACED",
                    severity="warning",
                    owning_layer="svg" if path.is_file() else "storyboard",
                    slide_id=str(slide.get("id")),
                    message=(
                        f"image {image.get('id')!r} {state}; place it, or remove the slot "
                        "(image_pipeline.py fallback records why)."
                    ),
                )
            )


def _check_asset_look(
    deck: Path,
    storyboard: dict[str, Any],
    style: dict[str, Any] | None,
    pages: list[tuple[dict[str, Any], ET.Element]],
    findings: list[LintFinding],
) -> None:
    """PR R: placed assets are visible, not sticker-sized, and look like one set."""
    import asset_kit  # noqa: PLC0415
    import asset_plan  # noqa: PLC0415

    if asset_plan.imagery_mode(deck) is None:
        return
    style = style or {}
    background = _normalize_color((style.get("palette") or {}).get("bg")) or "#FFFFFF"
    distinct: set[str] = set()
    for slide, root in pages:
        slide_id = str(slide.get("id"))
        canvas_w, canvas_h = _canvas_size(root)
        files = {
            path.name: (image, path)
            for image in slide.get("images") or []
            if image.get("kind") == "cutout"
            and (path := asset_plan.image_file(deck, image)).is_file()
        }
        on_photo = any(
            shape.kind == "image" and shape.width >= 0.85 * canvas_w and shape.height >= 0.85 * canvas_h
            for shape in _page_shapes(root)
        )
        for box in _walk(root):
            element = box.element
            name = Path(element.get("href") or element.get(_XLINK_HREF) or "").name
            if _local_name(element.tag) != "image" or box.hidden or name not in files:
                continue
            image, path = files[name]
            distinct.add(name)
            try:
                asset = asset_kit.Asset(path)
            except (OSError, ValueError):
                continue
            left, top, right, bottom = asset.visible
            shown = max(
                (right - left) * abs(box.sx) * (_number(element.get("width"), 0.0) or 0.0),
                (bottom - top) * abs(box.sy) * (_number(element.get("height"), 0.0) or 0.0),
            ) * 1280 / canvas_w
            if shown < asset_kit.MIN_VISIBLE_EDGE:
                findings.append(
                    LintFinding(
                        code="ASSET_TOO_SMALL",
                        severity="warning",
                        owning_layer="svg",
                        slide_id=slide_id,
                        message=(
                            f"asset {image.get('id')!r} is only {shown:.0f}px on its long side and reads as a "
                            f"sticker (min {asset_kit.MIN_VISIBLE_EDGE:.0f}px); enlarge it or remove it."
                        ),
                    )
                )
            if on_photo or _effective_opacity(box) <= CUTOUT_OVER_TEXT_MAX_OPACITY:
                continue
            ratio = asset_kit.contrast_with(path, background)
            if ratio < asset_kit.MIN_CONTRAST:
                findings.append(
                    LintFinding(
                        code="ASSET_LOW_CONTRAST",
                        severity="warning",
                        owning_layer="storyboard",
                        slide_id=slide_id,
                        message=(
                            f"asset {image.get('id')!r} almost disappears on {background} "
                            f"({ratio:.2f}:1 at its clearest, min {asset_kit.MIN_CONTRAST}); choose the other "
                            "candidate or ask for a rim light / darker material."
                        ),
                    )
                )
    if len(distinct) < 2:
        return
    problems = []
    preset = str(style.get("preset") or "")
    limit = style_registry.kit(preset).max_cutouts
    if len(distinct) > limit:
        problems.append(f"{len(distinct)} different assets (this style: at most {limit}); reuse one with reuse_of")
    if not asset_plan.shared_direction(storyboard, style):
        problems.append("no imagery.set_direction, so material and light were not shared")
    if problems:
        findings.append(
            LintFinding(
                code="ASSET_SET_MIXED",
                severity="warning",
                owning_layer="storyboard",
                message="transparent assets may not look like one set: " + "; ".join(problems) + ".",
            )
        )


def _page_shapes(root: ET.Element) -> list[Any]:
    import page_visuals  # noqa: PLC0415 - imports this module

    return page_visuals.shapes(root)


def _imagery_report_line(deck: Path) -> str | None:
    """What the user should know about generated images, for the QA report."""
    import asset_plan  # noqa: PLC0415

    storyboard = _load_json(deck / "storyboard.json") or {}
    imagery = storyboard.get("imagery") if isinstance(storyboard.get("imagery"), dict) else {}
    if asset_plan.imagery_mode(deck) is None and not imagery:
        return None
    kinds = [
        image.get("kind") or "photo"
        for slide in storyboard.get("slides") or []
        for image in slide.get("images") or []
        if asset_plan.image_file(deck, image).is_file()
    ]
    line = f"- 配图：照片 {kinds.count('photo')} 张，透明素材 {kinds.count('cutout')} 件"
    dropped = imagery.get("dropped") or []
    if dropped:
        reasons = "；".join(dict.fromkeys(str(item.get("reason")) for item in dropped))
        line += f"；{len(dropped)} 处未能生成，已改用其他画面（{reasons}）"
    elif not kinds and imagery.get("none_reason"):
        line += f"（{imagery['none_reason']}）"
    return line


def lint_deck(
    deck_dir: Path | str,
    *,
    slides: str | Sequence[str] | None = None,
    include_deck_rules: bool = True,
    craft: bool | None = None,
) -> LintReport:
    """Lint a deck directory and return every actionable design finding.

    ``craft`` switches the M13 visual rules; by default they run only when the
    storyboard plans visuals, so older decks keep their results.
    """

    deck = Path(deck_dir).expanduser().resolve()
    findings: list[LintFinding] = []
    if not deck.is_dir():
        findings.append(
            LintFinding(
                code="DECK_MISSING",
                severity="error",
                owning_layer="storyboard",
                message=f"deck directory does not exist: {deck}",
            )
        )
        return _build_report(findings)

    storyboard = _load_json(deck / "storyboard.json")
    if storyboard is None:
        findings.append(
            LintFinding(
                code="STORYBOARD_MISSING",
                severity="error",
                owning_layer="storyboard",
                message=(
                    "storyboard.json is missing or invalid; rhythm, density, "
                    "type hierarchy, and motion rules cannot be evaluated."
                ),
            )
        )
        storyboard = {}

    style = _load_json(deck / "style.json")
    animations = _load_json(deck / "animations.json")
    config = _resolve_lint_config(style)
    allowed_role_fonts = _extract_role_font_families(style)
    slides_list = [
        slide
        for slide in storyboard.get("slides", [])
        if isinstance(slide, dict)
    ] if isinstance(storyboard.get("slides"), list) else []

    selected_ids: list[str] | None = None
    if slides is not None:
        available_ids = [
            str(slide["id"]) for slide in slides_list if slide.get("id")
        ]
        if not available_ids:
            svg_dir_fallback = deck / "svg_output"
            if svg_dir_fallback.is_dir():
                available_ids = sorted(
                    p.stem for p in svg_dir_fallback.glob("*.svg") if p.is_file()
                )
        try:
            selected_ids = resolve_slide_ids(available_ids, slides)
        except ValueError as exc:
            findings.append(
                LintFinding(
                    code="INVALID_SLIDE_SELECTOR",
                    severity="error",
                    owning_layer="svg",
                    message=str(exc),
                )
            )
            return _build_report(findings, scope="partial", selected_slides=[])

    if slides_list:
        _check_consecutive_archetypes(slides_list, findings)
        _check_archetype_content_fit(deck, slides_list, selected_ids, findings)
    _check_style_contrast(style, findings)
    _check_brand(deck, selected_ids, findings)

    palette = style.get("palette") if isinstance(style, dict) else None
    fallback_background = (
        _normalize_color(palette.get("bg"))
        if isinstance(palette, dict)
        else None
    )
    svg_dir = deck / "svg_output"
    venue = ((_load_json(deck / "brief.json") or {}).get("delivery") or {}).get("venue")
    fact_numbers = _load_fact_numbers(deck)
    parsed_count = 0
    kicker_slides: list[tuple[str, str]] = []
    signatures: list[tuple[str, str]] = []
    if craft is None:
        craft = any(isinstance(slide.get("visual"), dict) for slide in slides_list)
    craft_pages: list[tuple[dict[str, Any], ET.Element]] = []
    for slide in slides_list:
        slide_id = str(slide.get("id"))
        svg_path = svg_dir / f"{slide_id}.svg"
        if not svg_path.is_file():
            continue
        try:
            root = ET.parse(svg_path).getroot()
        except (ET.ParseError, OSError) as exc:
            findings.append(
                LintFinding(
                    code="SVG_PARSE_ERROR",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=f"cannot parse {svg_path.name}: {exc}",
                )
            )
            continue
        parsed_count += 1
        craft_pages.append((slide, root))
        _check_density(storyboard, root, slide, findings)
        _check_font_hierarchy(root, slide, findings)
        _check_svg_contrast(root, slide_id, fallback_background, findings)
        _check_cutouts(deck, root, slide, findings)

        # Anti-template aesthetic rules
        text_layouts, rects, canvas_size = _collect_slide_geometry(root)
        cards, pills, pill_text_indices = _classify_rects(rects, text_layouts, config)
        clusters = _cluster_text_blocks(text_layouts, pill_text_indices, config, cards=cards)

        _check_min_font_size(root, slide_id, config, findings)
        _check_line_breaks(root, slide_id, findings)
        _check_colour_key(root, slide_id, findings)
        _check_venue_size(root, slide_id, venue, findings)
        _check_text_block_count(slide_id, clusters, config, findings)
        top_cards = _check_cards_and_nesting(slide_id, cards, config, findings)
        _check_pill_tags(slide_id, pills, text_layouts, config, findings)
        _check_whitespace_ratio(
            root, slide_id, text_layouts, rects, canvas_size, config, findings
        )
        _check_content_vertical_balance(
            root, slide, text_layouts, rects, canvas_size, config, style, findings
        )
        _check_progress_bar_decor(slide_id, rects, text_layouts, config, findings)
        _check_font_role_mismatch(root, slide_id, allowed_role_fonts, findings)
        _check_copy_discipline(root, slide, style, config, findings)
        if fact_numbers is not None:
            _check_fact_trace(root, slide, fact_numbers, config, findings)

        kicker_text = _slide_has_uppercase_latin_kicker(
            text_layouts, canvas_size[1], config
        )
        if kicker_text is not None:
            kicker_slides.append((slide_id, kicker_text))
        signatures.append(
            (slide_id, _svg_structural_signature(root, top_cards, text_layouts, canvas_size))
        )

    if craft and craft_pages:
        _check_visual_craft(craft_pages, config, findings, fallback_background)
    if include_deck_rules:
        _check_visual_ideas(storyboard, findings)
    _check_asset_plan(deck, storyboard, craft_pages, findings)
    _check_asset_look(deck, storyboard, style, craft_pages, findings)
    if parsed_count:
        _check_kicker_repetition(kicker_slides, parsed_count, config, findings)
    if slides_list:
        _check_archetype_diversity(slides_list, signatures, config, findings)
        _check_motion_discipline(storyboard, animations, style, findings)
        _check_transition_plan(deck, storyboard, animations, findings)
        _check_alignment(deck, findings)
        _check_animation_group_ids(deck, storyboard, animations, findings)

    if selected_ids is not None:
        selected_set = set(selected_ids)
        findings = [
            f
            for f in findings
            if (f.slide_id in selected_set)
            or (f.code in MULTI_SLIDE_CODES and selected_set & set(f.details["slides"]))
            or (include_deck_rules and f.slide_id is None)
        ]
        return _build_report(
            findings, scope="partial", selected_slides=selected_ids
        )

    if not include_deck_rules:
        findings = [f for f in findings if f.slide_id is not None]
    return _build_report(findings, scope="full")


def _repair_guidance(layer: str) -> str:
    return {
        "outline": "改 `outline.md`：合并/删减观点，重新分配每页核心信息。",
        "style": "改 `style.json` 或所选风格预设：调整色板、字体层级与对比度。",
        "storyboard": "改 `storyboard.json`：调整版式原型、密度标记与页面节奏。",
        "svg": "只改对应页的 `svg_output/<slide>.svg`：文字、字号、卡片底色、分组与 bounds。",
        "motion": "改 `storyboard.json` 的 `motion.units` 或重新编译 `animations.json`。",
    }[layer]


def render_markdown_report(
    report: LintReport,
    deck_dir: Path | str | None = None,
) -> str:
    """Render the lint report as a Gate G4 friendly Markdown document."""

    status = "PASS" if report.ok else "FAIL"
    lines = [
        "# QA Report — Gate G4",
        "",
    ]
    if deck_dir is not None:
        lines.append(f"- Deck: `{Path(deck_dir).expanduser().resolve()}`")
        imagery_line = _imagery_report_line(Path(deck_dir).expanduser().resolve())
        if imagery_line:
            lines.append(imagery_line)
    if report.summary.get("scope") == "partial":
        selected_list = ", ".join(report.summary.get("selected_slides") or [])
        lines.append(f"- Scope: **partial** (`{selected_list or 'none'}`)")
    lines.extend(
        [
            f"- Automated lint: **{status}**",
            f"- Errors: {report.summary.get('errors', 0)}",
            f"- Warnings: {report.summary.get('warnings', 0)}",
            f"- Findings: {report.summary.get('total', 0)}",
            "",
            "## 1. Automated lint summary",
            "",
            "| Severity | Count |",
            "|---|---|",
            f"| error | {report.summary.get('errors', 0)} |",
            f"| warning | {report.summary.get('warnings', 0)} |",
            "",
        ]
    )
    by_layer = report.summary.get("by_layer") or {}
    if by_layer:
        lines.extend(
            [
                "| Owning layer | Errors | Warnings | Total |",
                "|---|---|---|---|",
            ]
        )
        for layer in OWNING_LAYERS:
            if layer not in by_layer:
                continue
            counts = by_layer[layer]
            lines.append(
                f"| `{layer}` | {counts.get('error', 0)} | "
                f"{counts.get('warning', 0)} | {counts.get('total', 0)} |"
            )
        lines.append("")

    lines.extend(
        [
            "## 2. Findings",
            "",
        ]
    )
    if not report.findings:
        lines.extend(["- 无。所有设计规则检查通过。", ""])
    else:
        lines.extend(
            [
                "| Severity | Code | Owning layer | Slide | Message |",
                "|---|---|---|---|---|",
            ]
        )
        for finding in report.findings:
            message = finding.message.replace("|", "\\|")
            lines.append(
                f"| `{finding.severity}` | `{finding.code}` | "
                f"`{finding.owning_layer}` | "
                f"{finding.slide_id or '—'} | {message} |"
            )
        lines.append("")

    lines.extend(
        [
            "## 3. Layer-targeted repair",
            "",
        ]
    )
    layers = [
        layer
        for layer in OWNING_LAYERS
        if layer in by_layer
    ]
    if not layers:
        lines.append("- 无需修复。")
    else:
        for layer in layers:
            lines.append(f"- `{layer}` — {_repair_guidance(layer)}")
    lines.extend(
        [
            "",
            "## 4. Gate G4 decision",
            "",
            (
                "- 自动规则全部通过；继续完成 `snapshot.py --contact-sheet` "
                "的看图检查后放行。"
                if report.ok
                else "- 自动规则未通过；按 `owning_layer` 修复后重新运行 "
                "`deck_lint.py` 与被影响的下游步骤，最多自动修复 2 轮。"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _resolve_output_path(deck: Path, value: Path | str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path.resolve()
    cwd_candidate = (Path.cwd() / path).resolve()
    if cwd_candidate == deck or deck in cwd_candidate.parents:
        return cwd_candidate
    return (deck / path).resolve()


def _write_json_report(path: Path, report: LintReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _print_human(report: LintReport) -> None:
    errors = report.summary.get("errors", 0)
    warnings = report.summary.get("warnings", 0)
    print(
        f"Deck lint: {'PASS' if report.ok else 'FAIL'} "
        f"({errors} error(s), {warnings} warning(s))"
    )
    for finding in report.findings:
        location = f" slide={finding.slide_id}" if finding.slide_id else ""
        print(
            f"{finding.severity.upper():7} {finding.code} "
            f"[{finding.owning_layer}]{location}: {finding.message}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Stage 7b design-rule linter for deck-designer."
    )
    parser.add_argument("deck_dir", type=Path, help="Deck working directory")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full LintReport JSON to stdout",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=(
            "JSON report path, relative paths resolve inside deck_dir "
            "(default: <deck_dir>/validation/deck_lint.json)"
        ),
    )
    parser.add_argument(
        "--no-output",
        action="store_true",
        help="Do not write validation/deck_lint.json",
    )
    parser.add_argument(
        "--md",
        type=Path,
        default=None,
        help=(
            "Also write a Markdown Gate G4 report; relative paths resolve "
            "inside deck_dir"
        ),
    )
    parser.add_argument(
        "--slides",
        default=None,
        help="Focus findings on selected slides (e.g. '03,05' or '2-4')",
    )
    parser.add_argument(
        "--no-deck-rules",
        action="store_true",
        help="Exclude whole-deck findings (slide_id is None) when linting",
    )
    parser.add_argument(
        "--craft",
        action="store_true",
        help="Run the M13 visual rules even if the storyboard plans no `visual`",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    deck = args.deck_dir.expanduser().resolve()
    report = lint_deck(
        deck,
        slides=args.slides,
        include_deck_rules=not args.no_deck_rules,
        craft=args.craft or None,
    )

    if not args.no_output:
        output = (
            _resolve_output_path(deck, args.output)
            if args.output is not None
            else deck / DEFAULT_LINT_PATH
        )
        _write_json_report(output, report)
        if not args.json:
            print(f"Lint JSON: {output}")

    if args.md is not None:
        markdown_path = _resolve_output_path(deck, args.md)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(
            render_markdown_report(report, deck),
            encoding="utf-8",
        )
        if not args.json:
            print(f"Markdown report: {markdown_path}")

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    return 0 if report.ok else 1


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
