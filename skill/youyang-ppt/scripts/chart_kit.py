#!/usr/bin/env python3
"""Chart toolkit (M13 PR H): data JSON + style.json -> one SVG chart group.

The model decides which chart and which item to stress; this script computes every
coordinate, scale and label position, so lengths are always proportional to values.

    chart_kit.py suggest-charts data.json               # top-2 chart types with reasons
    chart_kit.py render data.json --style style.json    # print <g id="…-chart">
    chart_kit.py render data.json --style style.json --into svg_output/03_x.svg
    chart_kit.py specimens --out DIR                    # 8 sample pages per flagship style

Data JSON::

    {"type": "bar", "id": "channel-chart", "box": [468, 176, 748, 400],
     "title": "Q3 营收（万元）", "focus": "外卖",
     "categories": ["堂食", "外卖"],
     "series": [{"name": "Q3 营收", "values": ["8,120", "6,350"]}]}

Values may be strings: the spelling is printed as written, so FACT_TRACE still finds it in
the source. Optional keys: ``target`` / ``average`` {"value", "label"} (bar, column, line),
``notes`` {"title", "values"} (bar), ``callout`` {"at", "text"} (one point of a line), ``area`` and ``axis_min`` (line, slope, dumbbell),
``totals`` [category…] (waterfall). See references/charts.md.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator
from xml.sax.saxutils import escape, quoteattr

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import page_visuals  # noqa: E402
import style_registry  # noqa: E402
import texture_kit  # noqa: E402
from style_registry import PRESET_DIR  # noqa: E402,F401 - re-exported for callers

FLAGSHIPS = style_registry.flagships()
LABEL = 22.0
CAPTION = 18.0
GAP = 14.0  # between a mark and its label


class ChartError(ValueError):
    """The data cannot be drawn honestly or legibly as this chart."""


# ---------------------------------------------------------------- theme


@dataclass(frozen=True)
class Theme:
    bg: str
    text: str
    muted: str
    accent: str
    rule: str
    context: str  # non-focus bars and columns
    context_line: str  # non-focus lines and dots: thin marks need more contrast than areas
    context_ramp: tuple[str, ...]  # neutral steps for stacked segments
    baseline: str
    baseline_width: float
    bar_max: float
    rx: float
    focus_size: float  # value label of the focus item
    line_width: float
    grid_lines: int
    max_items: int
    gradient: tuple[str, str] | None
    body_font: str
    number_font: str
    number_serif: bool
    texture: str | None = None  # a material of texture_kit for bars and columns
    accent_text: str = ""  # the accent as words, when the accent itself is too weak for them

    @property
    def accent_line(self) -> str:
        """The accent as a thin line or a small dot."""
        return self.accent_text if self.accent_text and contrast(self.accent, self.bg) < 3 else self.accent


def _rgb(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _mix(a: str, b: str, share_b: float) -> str:
    return "#" + "".join(f"{round(x + (y - x) * share_b):02X}" for x, y in zip(_rgb(a), _rgb(b)))


def _luminance(color: str) -> float:
    parts = [c / 255 for c in _rgb(color)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def overprint(a: str, b: str, bg: str = "#FFFFFF") -> str:
    """The colour two inks make where they overlap: darker on light paper, lighter on a dark ground."""
    if _luminance(bg) >= 0.18:
        parts = (x * y / 255 for x, y in zip(_rgb(a), _rgb(b)))
    else:
        parts = (255 - (255 - x) * (255 - y) / 255 for x, y in zip(_rgb(a), _rgb(b)))
    return "#" + "".join(f"{round(p):02X}" for p in parts)


def readable(color: str, bg: str, ratio: float = 4.5) -> str:
    """The same hue, moved away from the page just far enough for small words."""
    end = "#000000" if _luminance(bg) >= 0.18 else "#FFFFFF"
    return next(c for c in (_mix(color, end, i / 50) for i in range(51)) if contrast(c, bg) >= ratio or c == end)


def legible(svg: str, style: dict[str, Any]) -> str:
    """Words and thin lines in the accent take ``palette.accent_text``: a brand colour (brand_apply.py) may be
    too weak for them on this paper. Areas keep the colour itself."""
    palette = style["palette"]
    words = str(palette.get("accent_text") or "").upper()
    if not words:
        return svg
    accent = re.escape(str(palette["accent"]))
    svg = re.sub(rf'(<(?:text|tspan)\b[^>]*\bfill="){accent}"', rf'\g<1>{words}"', svg, flags=re.I)
    if contrast(str(palette["accent"]), str(palette["bg"])) >= 3:
        return svg

    def thin(tag: re.Match[str]) -> str:
        width = re.search(r'stroke-width="([\d.]+)"', tag[0])
        if width and float(width[1]) > 8:
            return tag[0]
        heads.update(re.findall(r'marker-(?:start|end)="url\(#([^)]+)\)"', tag[0]))
        return re.sub(rf'stroke="{accent}"', f'stroke="{words}"', tag[0], flags=re.I)

    heads: set[str] = set()  # arrow heads follow the line they end
    svg = re.sub(rf'<[a-z]+\b[^>]*\bstroke="{accent}"[^>]*>', thin, svg, flags=re.I)
    for head in heads:
        svg = re.sub(rf'(<marker id="{re.escape(head)}".*?</marker>)', lambda m: re.sub(rf'fill="{accent}"', f'fill="{words}"', m[0], flags=re.I), svg, flags=re.S)
    return svg


def build_theme(style: dict[str, Any]) -> Theme:
    import engine  # noqa: PLC0415 - heavy, only for the font stacks

    palette = {key: str(value).upper() for key, value in style["palette"].items()}
    extra = dict(style_registry.kit(style).chart)
    accent = {
        "text": palette["text"], "overprint": overprint(palette["text"], palette["accent"], palette["bg"]),
        # a brand colour stays exact on areas; its words already have accent_text
        "readable": palette["accent"] if palette.get("accent_text") else readable(palette["accent"], palette["bg"], 4.8),
    }.get(extra.pop("focus", ""), palette["accent"])
    stacks = engine.role_font_stacks(style)
    body = stacks.get("body") or engine.canonical_font_stack(style, role="body")
    number = stacks.get("numeric") or body
    context = extra.pop("context", _mix(palette["bg"], palette["muted"], 0.45))
    context_line = extra.pop("context_line", _mix(palette["bg"], palette["muted"], 0.7))
    ramp = extra.pop("context_ramp", tuple(_mix(palette["muted"], palette["bg"], s) for s in (0.0, 0.3, 0.55, 0.75)))
    baseline = palette["text"] if extra.pop("baseline", "") == "text" else palette.get("border", palette["muted"])
    values: dict[str, Any] = dict(
        baseline_width=1.0, bar_max=32.0, rx=0.0, focus_size=26.0, line_width=3.0, grid_lines=0, max_items=8, gradient=None
    )
    values.update(extra)
    values["accent_text"] = palette.get("accent_text", "") if accent == palette["accent"] else ""
    values["gradient"] = tuple(values["gradient"]) if values["gradient"] else None
    if values["gradient"] and palette["accent"] != values["gradient"][1]:
        values["gradient"] = None  # recoloured style: never keep the preset's own hue
    return Theme(
        bg=palette["bg"], text=palette["text"], muted=palette["muted"], accent=accent,
        rule=palette.get("border", context), context=context, context_line=context_line, context_ramp=tuple(ramp), baseline=baseline,
        body_font=body, number_font=number,
        number_serif=number.lstrip("'\"").casefold().startswith(("source serif", "georgia", "noto serif")),
        **values,
    )


# ---------------------------------------------------------------- data


@dataclass(frozen=True)
class Value:
    number: float
    label: str


_VALUE_RE = re.compile(r"[-+−]?\s*[\d,]*\.?\d+")


def parse_value(raw: Any) -> Value | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ChartError(f"not a number: {raw!r}")
    if isinstance(raw, (int, float)):
        return Value(float(raw), f"{raw:,}" if isinstance(raw, int) else f"{raw:g}")
    text = str(raw).strip()
    match = _VALUE_RE.search(text)
    if not match:
        raise ChartError(f"no number in value {raw!r}")
    return Value(float(match.group(0).replace(",", "").replace("−", "-").replace(" ", "")), text)


_UNIT_RE = re.compile(r"\d\s*(万亿|亿|万)")


def _check_units(raw: dict[str, Any]) -> None:
    """`1.1 万` next to `5,400` would be drawn as 1.1 and 5400: a fall that looks like a rise."""
    def unit(value: Any) -> str:
        found = _UNIT_RE.search(str(value))
        return found[1] if found else ""

    def zero(value: Any) -> bool:
        parsed = parse_value(value)
        return parsed is None or parsed.number == 0

    values = [v for s in raw.get("series") or [] for v in s.get("values") or []]
    values += [spec["value"] for key in ("target", "average") if (spec := raw.get(key))]
    if unit(raw.get("axis_min")):
        values.append(raw["axis_min"])
    first: dict[str, Any] = {}
    for value in values:
        if not zero(value):
            first.setdefault(unit(value), value)
    if len(first) > 1:
        shown = " / ".join(repr(str(v)) for v in first.values())
        raise ChartError(
            f"values use different units ({shown}) and would be drawn to the wrong size; write them all in one unit, "
            "e.g. '11,000' and '5,400', and register the converted one in the slide's `derived`"
        )


@dataclass(frozen=True)
class Series:
    name: str
    values: list[Value | None]


@dataclass
class Data:
    type: str
    id: str
    box: tuple[float, float, float, float]
    title: str
    focus: str
    categories: list[str]
    series: list[Series]
    raw: dict[str, Any]

    def reference(self) -> tuple[Value, str, bool] | None:
        """(value, label, is_target)"""
        for key in ("target", "average"):
            spec = self.raw.get(key)
            if spec:
                value = parse_value(spec["value"])
                assert value is not None
                return value, str(spec.get("label") or value.label), key == "target"
        return None


def load_data(raw: dict[str, Any]) -> Data:
    kind = str(raw.get("type") or "")
    if kind not in CHARTS:
        raise ChartError(f"unknown chart type {kind!r}; use one of {', '.join(CHARTS)}")
    chart_id = str(raw.get("id") or "chart")
    if chart_id != "chart" and not re.fullmatch(r"[a-z][a-z0-9-]*-chart", chart_id):
        raise ChartError(f"id {chart_id!r} must be `chart` or end in `-chart` (deck_lint recognises charts by it)")
    box = raw.get("box") or [64, 176, 1152, 400]
    if len(box) != 4 or box[2] < 200 or box[3] < 120:
        raise ChartError("box must be [x, y, width, height], at least 200 x 120")
    categories = [str(c) for c in raw.get("categories") or []]
    series = [
        Series(str(s.get("name") or ""), [parse_value(v) for v in s.get("values") or []])
        for s in raw.get("series") or []
    ]
    if not categories or not series:
        raise ChartError("categories and series are required")
    _check_units(raw)
    for item in series:
        if len(item.values) != len(categories):
            raise ChartError(f"series {item.name!r} has {len(item.values)} values for {len(categories)} categories")
        if kind != "line" and any(v is None for v in item.values):
            raise ChartError(f"series {item.name!r} has a missing value; only `line` can show gaps")
        if all(v is None for v in item.values):
            raise ChartError(f"series {item.name!r} is empty")
    focus = str(raw.get("focus") or "")
    names = [*categories, *(s.name for s in series)]
    if focus and focus not in names:
        raise ChartError(f"focus {focus!r} is neither a category nor a series ({', '.join(names)})")
    return Data(
        kind, chart_id, tuple(float(v) for v in box), str(raw.get("title") or ""), focus, categories, series, raw
    )  # type: ignore[arg-type]


# ---------------------------------------------------------------- canvas


@dataclass(frozen=True)
class Mark:
    """A drawn data mark, kept so tests can check it against the value it stands for."""

    kind: str
    x: float
    y: float
    width: float
    height: float
    value: float
    name: str


@dataclass
class Canvas:
    data: Data
    theme: Theme
    parts: list[str] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    uses_gradient: bool = False
    textured: bool = False
    pieces: list[tuple[str, tuple[float, float, float, float], list[str]]] = field(default_factory=list)
    # For `engine.py export --native-charts` (chart_native.py): the chart(s) PowerPoint can hold
    # itself, and the drawn parts it cannot, which stay as ordinary shapes next to them.
    natives: list[dict[str, Any]] = field(default_factory=list)
    chrome: list[str] = field(default_factory=list)
    chrome_texts: list[str] = field(default_factory=list)

    @contextmanager
    def piece(self, name: str, x: float, y: float, w: float, h: float, *, focus: bool = False) -> Iterator[None]:
        """Collect what is drawn inside as its own root group, so it can be animated alone.

        The zones of a chart's pieces must not overlap; the frame keeps the zone above them.
        """
        frame, self.parts = self.parts, []
        try:
            yield
            self.pieces.append((f"{self.data.id}-{name}{'-focus' if focus else ''}", (x, y, w, h), self.parts))
        finally:
            self.parts = frame

    # -- measuring
    def width(self, text: str, size: float, *, bold: bool = False, number: bool = False) -> float:
        # Slack: PowerPoint and the engine's own estimate run wider than Chrome, serifs most of all.
        serif = number and self.theme.number_serif
        if serif:
            slack = 1.16 if "Serif SC" in self.theme.number_font else 1.1
        elif "WenKai" in self.theme.body_font:
            slack = 1.08  # wider spaces and points
        else:
            slack = 1.1 if "Serif" in self.theme.body_font.split(",")[0] else 1.04
        return slack * page_visuals.text_width(text, size, serif=serif, bold=bold)

    def is_focus(self, name: str) -> bool:
        return bool(self.data.focus) and name == self.data.focus

    # -- drawing
    def rect(
        self, x: float, y: float, w: float, h: float, fill: str, *, value: float, name: str, segment: bool = False
    ) -> None:
        self.marks.append(Mark("rect", x, y, w, h, value, name))
        if segment:
            # Background-coloured outline: neighbours look separate, geometry stays exact.
            corner = f' stroke="{self.theme.bg}" stroke-width="2"'
        else:
            corner = f' rx="{_n(self.theme.rx)}"' if min(w, h) > 4 * self.theme.rx > 0 else ""
            if fill == self.theme.accent and self.theme.gradient:
                fill = f"url(#{self.data.id}-accent)"
                self.uses_gradient = True
        over, ink = "", self.theme.bg
        if self.theme.texture and not segment:  # stacked segments touch each other: a material would blur them
            over = texture_kit.bar_texture(self.theme.texture, (x, y, w, h), f"{self.data.id}:{name}", standing=self.data.type != "bar")
            if self.theme.texture == "halftone" and (fill == self.theme.accent or not over):
                over = ""  # the item that matters is printed solid
            elif self.theme.texture == "halftone":
                fill, ink = _mix(self.theme.bg, fill, 0.4), fill
        self.parts.append(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}"{corner} fill="{fill}"/>')
        if over:
            self.textured = True
            self.parts.append(f'<path d="{over}" fill="{ink}"/>')

    def line(
        self, x1: float, y1: float, x2: float, y2: float, stroke: str, width: float, *, dash: bool = False, bound: bool = False
    ) -> None:
        """`bound`: a native chart draws this itself, from its data."""
        extra = ' stroke-dasharray="6 5"' if dash else ""
        self.parts.append(
            f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" stroke="{stroke}" '
            f'stroke-width="{_n(width)}"{extra}/>'
        )
        if not bound:
            self.chrome.append(self.parts[-1])

    def polyline(self, points: list[tuple[float, float]], stroke: str, width: float) -> None:
        path = " ".join(f"{'M' if i == 0 else 'L'} {_n(x)} {_n(y)}" for i, (x, y) in enumerate(points))
        self.parts.append(
            f'<path d="{path}" fill="none" stroke="{stroke}" stroke-width="{_n(width)}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def polygon(self, points: list[tuple[float, float]], fill: str, opacity: float) -> None:
        path = " ".join(f"{'M' if i == 0 else 'L'} {_n(x)} {_n(y)}" for i, (x, y) in enumerate(points))
        self.parts.append(f'<path d="{path} Z" fill="{fill}" fill-opacity="{opacity:g}"/>')

    def dot(self, x: float, y: float, r: float, fill: str, *, value: float, name: str) -> None:
        self.marks.append(Mark("dot", x, y, 0.0, 0.0, value, name))
        self.parts.append(f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}" fill="{fill}"/>')

    def text(
        self, x: float, baseline: float, text: str, *, size: float = LABEL, fill: str | None = None,
        weight: int = 400, anchor: str = "start", number: bool = False,
        bound: bool = False,
    ) -> None:
        font = self.theme.number_font if number else self.theme.body_font
        extra = f' text-anchor="{anchor}"' if anchor != "start" else ""
        self.parts.append(
            f'<text x="{_n(x)}" y="{_n(baseline)}" font-family={quoteattr(font)} font-size="{_n(size)}" '
            f'font-weight="{weight}" fill="{fill or self.theme.text}"{extra}>{escape(text)}</text>'
        )
        if not bound:
            self.chrome.append(self.parts[-1])
            self.chrome_texts.append(text)

    def native(self, kind: str, frame: tuple[float, ...], plot: tuple[float, ...], series: list[dict[str, Any]], **extra: Any) -> None:
        """Describe the same data as a PowerPoint chart; `frame` and `plot` are (x, y, width, height)."""
        if self.textured:
            extra["lost"] = [*extra.get("lost", []), "柱条上的手工纹理"]
        self.natives.append(dict(id=self.data.id, kind=kind, frame=frame, plot=plot, series=series,
                                 categories=self.data.categories, axis_color=self.theme.baseline) | extra)

    def label(self, value: Value, focus: bool, **extra: Any) -> dict[str, Any]:
        style = self.value_style(focus)
        return dict(value=value, size=style["size"], color=style["fill"], bold=style["weight"] >= 600) | extra

    def value_style(self, focus: bool) -> dict[str, Any]:
        if focus:
            return dict(size=self.theme.focus_size, fill=self.theme.accent_text or self.theme.accent, weight=700, number=True)
        return dict(size=LABEL, fill=self.theme.text if not self.data.focus else self.theme.muted, weight=600, number=True)

    def value_width(self, label: str, focus: bool) -> float:
        return self.width(label, self.theme.focus_size if focus else LABEL, bold=True, number=True)


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".") if value % 1 else f"{value:.0f}"


def _middle(y: float, size: float) -> float:
    """Baseline that optically centres one line of this size on y."""
    return y + 0.36 * size


def spread(centers: list[float], sizes: list[float], low: float, high: float, *, gap: float = 6.0) -> list[float]:
    """Move intervals apart as little as needed, inside [low, high], keeping their order."""
    if not centers:
        return []
    order = sorted(range(len(centers)), key=lambda i: centers[i])
    if sum(sizes) + gap * (len(sizes) - 1) > high - low + 0.5:
        raise ChartError("labels do not fit; use fewer items or a larger box")
    # Merge overlapping neighbours into clusters centred on their members' mean position.
    clusters: list[list[int]] = []

    def extent(cluster: list[int]) -> tuple[float, float]:
        total = sum(sizes[i] for i in cluster) + gap * (len(cluster) - 1)
        offsets, cursor = [], 0.0
        for i in cluster:
            offsets.append(cursor + sizes[i] / 2)
            cursor += sizes[i] + gap
        start = sum(centers[i] - off for i, off in zip(cluster, offsets)) / len(cluster)
        start = min(max(start, low), high - total)
        return start, start + total

    for index in order:
        clusters.append([index])
        while len(clusters) > 1 and extent(clusters[-2])[1] + gap > extent(clusters[-1])[0]:
            last = clusters.pop()
            clusters[-1].extend(last)
    out = [0.0] * len(centers)
    for cluster in clusters:
        cursor = extent(cluster)[0]
        for i in cluster:
            out[i] = cursor + sizes[i] / 2
            cursor += sizes[i] + gap
    return out


def _nice_step(span: float, count: int) -> float:
    raw = span / max(1, count)
    power = 10.0 ** math.floor(math.log10(raw))
    return next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw - 1e-9)


# ---------------------------------------------------------------- shared frame


def _plot_area(c: Canvas) -> tuple[float, float, float, float]:
    """Draw the title and return the remaining (left, top, right, bottom)."""
    x, y, w, h = c.data.box
    title, axis_min = c.data.title, c.data.raw.get("axis_min")
    if axis_min and c.data.type not in {"line", "slope", "dumbbell"}:
        raise ChartError(f"{c.data.type} shows lengths, so its axis must start at 0; drop axis_min")
    note = f"{'横' if c.data.type == 'dumbbell' else '纵'}轴从 {axis_min} 起" if axis_min else ""
    title_w = c.width(title, LABEL, bold=True) if title else -16.0
    if title_w + (16 + c.width(note, LABEL) if note else 0) > w:
        raise ChartError("title is wider than the chart box")
    if title:
        c.text(x, y + 24, title, weight=600, fill=c.theme.muted)
    if note:
        c.text(x + title_w + 16, y + 24, note, fill=c.theme.muted)
    top = y + (48 if title or note else 0)
    return x, top, x + w, y + h


def _axis_low(c: Canvas, numbers: list[float]) -> float:
    axis_min = c.data.raw.get("axis_min")
    if not axis_min:
        return min(0.0, min(numbers))
    low = parse_value(axis_min)
    assert low is not None
    if low.number > min(numbers):
        raise ChartError(f"axis_min {axis_min} hides values below it")
    return low.number


def _single(c: Canvas) -> list[Value]:
    if len(c.data.series) != 1:
        raise ChartError(f"{c.data.type} takes exactly 1 series, got {len(c.data.series)}")
    return [v for v in c.data.series[0].values if v is not None]


def _check_items(c: Canvas, limit: int) -> None:
    count = len(c.data.categories)
    if count > limit:
        raise ChartError(f"{c.data.type} is readable up to {limit} items, got {count}; group the rest or split the slide")
    if count > c.theme.max_items and c.data.type != "line":
        c.warnings.append(f"{count} items; this style asks for at most {c.theme.max_items} per chart")


# ---------------------------------------------------------------- charts


def draw_bar(c: Canvas) -> None:
    values = _single(c)
    _check_items(c, 10)
    left, top, right, bottom = _plot_area(c)
    cats = c.data.categories
    reference = c.data.reference()
    notes = c.data.raw.get("notes") or {}
    note_values = [str(v) for v in notes.get("values") or []]
    if note_values and len(note_values) != len(cats):
        raise ChartError("notes.values must have one entry per category")

    label_w = max(c.width(cat, LABEL, bold=c.is_focus(cat)) for cat in cats)
    if label_w > 0.4 * (right - left):
        raise ChartError("category labels take over 40% of the width; shorten them")
    value_w = max(c.value_width(v.label, c.is_focus(cat)) for cat, v in zip(cats, values))
    x0 = left + label_w + 20
    x1 = right - value_w - GAP
    if note_values:
        note_w = max(c.width(n, LABEL, bold=True) for n in [*note_values, str(notes.get("title") or "")])
        x1 -= note_w + 28
    if notes.get("title") or reference:
        header_y = top + 18
        if notes.get("title"):
            c.text(right, header_y, str(notes["title"]), anchor="end", fill=c.theme.muted, weight=500)
        top += 38
    numbers = [v.number for v in values]
    low, high = min(0.0, *numbers), max(0.0, *numbers, reference[0].number if reference else 0.0)
    if low < 0:
        x0 += max(c.value_width(v.label, c.is_focus(cat)) for cat, v in zip(cats, values) if v.number < 0) + GAP
    if x1 - x0 < 80 or high == low:
        raise ChartError("no room left for the bars; widen the box or shorten labels")
    scale = (x1 - x0) / (high - low)
    zero = x0 - low * scale
    pitch = min((bottom - top) / len(cats), c.theme.bar_max * 3)
    bar_h = min(c.theme.bar_max, pitch * 0.55)
    if pitch < c.theme.focus_size * 1.25:
        raise ChartError(f"{len(cats)} rows do not fit in this height; enlarge the box")
    end = top + pitch * len(cats)
    if reference:
        value, label, is_target = reference
        rx = zero + value.number * scale
        c.line(rx, top - 4, rx, end, c.theme.text if is_target else c.theme.muted, 1.5, dash=True)
        width = c.width(label, LABEL, bold=True)
        limit = right - (note_w + 28 if note_values else 0)
        c.text(min(max(rx - width / 2, x0), limit - width), top - 20, label, fill=c.theme.text, weight=600)
    def row(index: int, cat: str, value: Value, focus: bool) -> None:
        mid = top + pitch * (index + 0.5)
        length = abs(value.number) * scale
        x = zero if value.number >= 0 else zero - length
        c.rect(x, mid - bar_h / 2, length, bar_h, c.theme.accent if focus else c.theme.context, value=value.number, name=cat)
        c.text(left, _middle(mid, LABEL), cat, weight=700 if focus else 400, fill=c.theme.text if focus else c.theme.muted, bound=True)
        style = c.value_style(focus)
        lx, anchor = (x + length + GAP, "start") if value.number >= 0 else (x - GAP, "end")
        if reference and value.number >= 0:
            rx = zero + reference[0].number * scale
            if lx - 6 < rx < lx + c.value_width(value.label, focus) + 6:
                lx = rx + 10  # step over the reference line instead of being struck through
        c.text(lx, _middle(mid, style["size"]), value.label, anchor=anchor, bound=True, **style)
        if note_values:
            c.text(right, _middle(mid, LABEL), note_values[index], anchor="end", weight=700 if focus else 500,
                   fill=c.theme.text if focus else c.theme.muted)
        c.line(zero, mid - pitch / 2, zero, mid + pitch / 2, c.theme.baseline, c.theme.baseline_width, bound=True)

    for index, (cat, value) in enumerate(zip(cats, values)):
        with c.piece(f"r{index + 1}", left, top + pitch * index, right - left, pitch, focus=c.is_focus(cat)):
            row(index, cat, value, c.is_focus(cat))
    c.native(
        "bar", (left, top, x1 + value_w + GAP - left, end - top), (x0, top, x1 - x0, end - top), [_bars(c, values)],
        gap=pitch / bar_h - 1, minimum=low if low == 0 or reference else None, maximum=high if reference else None,
    )


def _bars(c: Canvas, values: list[Value]) -> dict[str, Any]:
    marked = [c.is_focus(cat) for cat in c.data.categories]
    return dict(
        name=c.data.series[0].name or c.data.title, values=values, color=c.theme.context,
        point_colors=[c.theme.accent if focus else c.theme.context for focus in marked],
        labels={i: c.label(value, focus, position="outside_end") for i, (value, focus) in enumerate(zip(values, marked))},
    )


def _columns(c: Canvas, left: float, right: float, labels: list[str], max_width: float) -> tuple[float, float]:
    pitch = (right - left) / len(labels)
    widest = max(c.width(cat, LABEL, bold=c.is_focus(cat)) for cat in labels)
    if widest > pitch - 10:
        raise ChartError("category labels do not fit under the columns; use `bar` or shorten them")
    return pitch, min(max_width, pitch * 0.58)


def draw_column(c: Canvas) -> None:
    values = _single(c)
    _check_items(c, 12)
    left, top, right, bottom = _plot_area(c)
    cats = c.data.categories
    reference = c.data.reference()
    if reference:
        right -= c.width(reference[1], LABEL, bold=True) + 16
    pitch, width = _columns(c, left, right, cats, 120.0)
    numbers = [v.number for v in values]
    low, high = min(0.0, *numbers), max(0.0, *numbers, reference[0].number if reference else 0.0)
    if low == high:
        raise ChartError("all values are zero")
    head = c.theme.focus_size + GAP
    y0, y1 = top + head, bottom - 44 - (head if low < 0 else 0)
    if y1 - y0 < 60:
        raise ChartError("no room left for the columns; enlarge the box")
    scale = (y1 - y0) / (high - low)
    zero = y0 + high * scale

    def column(index: int, cat: str, value: Value, focus: bool) -> None:
        if c.value_width(value.label, focus) > pitch - 6:
            raise ChartError("value labels do not fit over the columns; use `bar`")
        mid = left + pitch * (index + 0.5)
        height = abs(value.number) * scale
        y = zero - height if value.number >= 0 else zero
        c.rect(mid - width / 2, y, width, height, c.theme.accent if focus else c.theme.context, value=value.number, name=cat)
        style = c.value_style(focus)
        baseline = y - GAP if value.number >= 0 else y + height + GAP + 0.73 * style["size"]
        if reference and value.number >= 0:
            ry = zero - reference[0].number * scale
            if baseline - style["size"] - 2 < ry < baseline + 6:
                baseline = ry - 10
        c.text(mid, baseline, value.label, anchor="middle", bound=True, **style)
        c.text(mid, bottom - 10, cat, anchor="middle", weight=700 if focus else 400,
               fill=c.theme.text if focus else c.theme.muted, bound=True)
        c.line(mid - pitch / 2, zero, mid + pitch / 2, zero, c.theme.baseline, c.theme.baseline_width, bound=True)

    for index, (cat, value) in enumerate(zip(cats, values)):
        with c.piece(f"c{index + 1}", left + pitch * index, top, pitch, bottom - top, focus=c.is_focus(cat)):
            column(index, cat, value, c.is_focus(cat))
    c.native(
        "column", (left, top, right - left, bottom - top), (left, y0, right - left, y1 - y0), [_bars(c, values)],
        gap=pitch / width - 1, minimum=low if low == 0 or reference else None, maximum=high if reference else None,
    )
    if reference:
        value, label, is_target = reference
        ry = zero - value.number * scale
        with c.piece("ref", right, top, c.data.box[0] + c.data.box[2] - right, bottom - top):
            c.line(left, ry, right, ry, c.theme.text if is_target else c.theme.muted, 1.5, dash=True)
            c.text(right + 16, _middle(ry, LABEL), label, fill=c.theme.text, weight=600)


def _runs(values: list[Value | None]) -> list[list[int]]:
    runs: list[list[int]] = [[]]
    for index, value in enumerate(values):
        if value is None:
            runs.append([])
        else:
            runs[-1].append(index)
    return [run for run in runs if run]


def draw_line(c: Canvas) -> None:
    _check_items(c, 24)
    series, cats = c.data.series, c.data.categories
    if len(cats) < 3:
        raise ChartError("a line needs at least 3 points; use `slope` for 2")
    if len(series) > 5:
        raise ChartError(f"{len(series)} lines tangle; use `small-multiples`")
    if c.data.raw.get("area") and c.data.raw.get("axis_min"):
        raise ChartError("an area is read as a quantity, so its axis must start at 0; drop area or axis_min")
    left, top, right, bottom = _plot_area(c)
    reference = c.data.reference()
    numbers = [v.number for s in series for v in s.values if v is not None]
    high = max(0.0, *numbers, reference[0].number if reference else numbers[0])
    low = _axis_low(c, numbers)
    if high == low:
        raise ChartError("all values are equal to the axis start")
    single = len(series) == 1
    main = next((s for s in series if c.is_focus(s.name)), series[0] if single else None)

    ends = []  # (series, last index, label)
    for item in series:
        last = max(i for i, v in enumerate(item.values) if v is not None)
        value = item.values[last]
        assert value is not None
        ends.append((item, last, value.label if single else f"{item.name} {value.label}"))
    end_w = max(c.value_width(label, item is main) for item, _last, label in ends)
    ref_w = c.width(reference[1], LABEL, bold=True) if reference else 0.0
    first = main.values[0].label if main and main.values[0] else ""
    first_w = max(c.width(cats[0], LABEL), c.width(first, LABEL, bold=True, number=True))
    x0, x1 = left + max(first_w / 2, 8), right - max(end_w, ref_w) - GAP - 4
    callout = c.data.raw.get("callout")
    if callout and (main is None or callout["at"] not in cats or main.values[cats.index(callout["at"])] is None):
        raise ChartError("callout.at must be a category with a value on the focus line")
    y0, y1 = top + c.theme.focus_size + GAP + (28 if callout else 0), bottom - 48
    if x1 - x0 < 120 or y1 - y0 < 60:
        raise ChartError("no room left for the line; enlarge the box")
    xs = [x0 + (x1 - x0) * i / (len(cats) - 1) for i in range(len(cats))]

    def ypos(number: float) -> float:
        return y1 - (number - low) / (high - low) * (y1 - y0)

    labels: dict[str, dict[int, dict[str, Any]]] = {s.name: {} for s in series}
    step = None
    if c.theme.grid_lines:
        step = _nice_step(high - low, c.theme.grid_lines)
        tick = low + step
        while tick <= high + 1e-9:
            c.line(left, ypos(tick), x1, ypos(tick), c.theme.rule, 1.0, bound=True)
            tick += step
    c.line(left, y1 if low >= 0 or c.data.raw.get("axis_min") else ypos(0), x1,
           y1 if low >= 0 or c.data.raw.get("axis_min") else ypos(0), c.theme.baseline, c.theme.baseline_width, bound=True)

    # Category labels: thin out until they no longer touch, always keeping the first and last.
    every = 1
    widest = max(c.width(cat, LABEL) for cat in cats)
    while (x1 - x0) / (len(cats) - 1) * every < widest + 12:
        every += 1
    shown = [i for i in range(0, len(cats), every)]
    if shown[-1] != len(cats) - 1:
        if xs[-1] - xs[shown[-1]] < widest + 12:
            shown.pop()
        shown.append(len(cats) - 1)
    for i in shown:
        c.text(xs[i], bottom - 10, cats[i], anchor="middle", fill=c.theme.muted, bound=every == 1)

    for item in sorted(series, key=lambda s: s is main):
        color = c.theme.accent_line if item is main else c.theme.context_line
        for run in _runs(item.values):
            points = [(xs[i], ypos(item.values[i].number)) for i in run]  # type: ignore[union-attr]
            if c.data.raw.get("area") and item is main:
                c.polygon([(points[0][0], ypos(max(low, 0.0))), *points, (points[-1][0], ypos(max(low, 0.0)))], color, 0.14)
            c.polyline(points, color, c.theme.line_width if item is main else max(2.0, c.theme.line_width - 1))
        for i, value in enumerate(item.values):
            if value is not None:
                last = max(j for j, v in enumerate(item.values) if v is not None)
                if i == last or (item is main and len(cats) <= 8):
                    c.dot(xs[i], ypos(value.number), 5.0 if i == last else 4.0, color, value=value.number, name=item.name)

    # End labels, moved apart when lines finish close together (and away from the reference).
    entries = [(ypos(item.values[last].number), c.theme.focus_size if item is main else LABEL)  # type: ignore[union-attr]
               for item, last, _ in ends]
    if reference:
        entries.append((ypos(reference[0].number), LABEL))
    placed = spread([y for y, _ in entries], [s for _, s in entries], top, y1 + 10, gap=8)
    fixed = bool(reference or callout)
    for (item, last, label), y in zip(ends, placed):
        style = c.value_style(item is main)
        if last != len(cats) - 1:
            c.warnings.append(f"series {item.name!r} ends before the last category; its label sits at the right edge")
        value = item.values[last]
        assert value is not None
        bound = abs(y - ypos(value.number)) <= 4  # a chart cannot move its labels apart
        fixed = fixed or not bound
        if bound:
            labels[item.name][last] = c.label(value, item is main, position="right", series_name=not single)
        c.text(x1 + GAP, _middle(y, style["size"]), label, bound=bound, **style)

    def native() -> None:
        dots = [i for i in range(len(cats)) if len(cats) <= 8]
        rows = []
        for item, last, _label in ends:
            color = c.theme.accent_line if item is main else c.theme.context_line
            shown = {last, *(dots if item is main else [])}
            rows.append(dict(
                name=item.name or c.data.title, values=item.values, color=color, labels=labels[item.name],
                line_width=c.theme.line_width if item is main else max(2.0, c.theme.line_width - 1),
                point_colors=[color if i in shown and v is not None else None for i, v in enumerate(item.values)],
            ))
        c.native(
            "line", (left, top, right - left, bottom - top), (x0, y0, x1 - x0, y1 - y0), rows,
            minimum=low if low >= 0 or fixed else None, maximum=high if fixed else None, major_unit=step,
            hide_categories=every > 1, lost=["重点线下方的填充"] if c.data.raw.get("area") else [],
        )

    if reference:
        value, label, is_target = reference
        c.line(left, ypos(value.number), x1, ypos(value.number), c.theme.text if is_target else c.theme.muted, 1.5, dash=True)
        c.text(x1 + GAP, _middle(placed[-1], LABEL), label, fill=c.theme.text, weight=600)

    # Values on the main line: every point when there is room, else the first, highest and lowest.
    if main is None:
        native()
        return
    known = [i for i, v in enumerate(main.values) if v is not None]
    pick = known[:-1]
    label_w = max(c.width(main.values[i].label, LABEL, bold=True, number=True) for i in known)  # type: ignore[union-attr]
    if not single or len(known) > 8 or (x1 - x0) / (len(cats) - 1) < label_w + 16:
        ranked = sorted(known, key=lambda i: main.values[i].number)  # type: ignore[union-attr]
        pick = sorted({known[0], ranked[0], ranked[-1]} - {known[-1]})
    others = [s for s in series if s is not main]
    if callout:
        at = cats.index(callout["at"])
        point = main.values[at]
        assert point is not None
        pick = [i for i in pick if i != at]
        text = str(callout["text"]) if at == known[-1] else f"{point.label} {callout['text']}"
        width = c.width(text, LABEL, bold=True)
        if width > x1 - left:
            raise ChartError("callout.text is too long; keep it to a short phrase")
        c.text(min(max(xs[at] - width / 2, left), x1 - width), top + 20, text, weight=600)
        c.line(xs[at], top + 30, xs[at], ypos(point.number) - 9, c.theme.muted, 1.0)
    for i in pick:
        value = main.values[i]
        assert value is not None
        near = [main.values[j].number for j in (i - 1, i + 1) if 0 <= j < len(cats) and main.values[j] is not None]  # type: ignore[union-attr]
        valley = all(n > value.number for n in near)
        y = ypos(value.number)
        above = [ypos(s.values[i].number) for s in others if s.values[i] is not None]  # type: ignore[union-attr]
        up_free = not any(y - 44 < o < y for o in above)
        down_free = y + 40 < y1 and not any(y < o < y + 44 for o in above)
        down = (valley and down_free) or (not up_free and down_free)
        c.text(xs[i], y + 30 if down else y - 16, value.label, anchor="middle", weight=600, number=True, fill=c.theme.text, bound=True)
        labels[main.name][i] = dict(value=value, size=LABEL, color=c.theme.text, bold=True, position="below" if down else "above")
    native()


def draw_slope(c: Canvas) -> None:
    series = c.data.series
    if len(c.data.categories) != 2:
        raise ChartError("slope compares exactly 2 moments; use `line` for more")
    if len(series) > 7:
        raise ChartError(f"{len(series)} slopes tangle; keep at most 7")
    left, top, right, bottom = _plot_area(c)
    pairs = [(s, s.values[0], s.values[1]) for s in series]
    numbers = [v.number for _s, a, b in pairs for v in (a, b)]  # type: ignore[union-attr]
    low, high = _axis_low(c, numbers), max(0.0, *numbers)
    if high == low:
        raise ChartError("all values are equal to the axis start")
    single = len(series) == 1

    def side(item: Series, value: Value, is_left: bool) -> tuple[str, float]:
        focus = single or c.is_focus(item.name)
        text = value.label if single or not item.name else (
            f"{item.name} {value.label}" if is_left else value.label
        )
        return text, c.value_width(text, focus)

    x0 = left + max(max(side(s, a, True)[1] for s, a, _b in pairs), c.width(c.data.categories[0], LABEL) / 2) + GAP + 4  # type: ignore[arg-type]
    x1 = right - max(max(side(s, b, False)[1] for s, _a, b in pairs), c.width(c.data.categories[1], LABEL) / 2) - GAP - 4  # type: ignore[arg-type]
    y0, y1 = top + 50, bottom - 16
    if x1 - x0 < 120 or y1 - y0 < 80:
        raise ChartError("no room left for the slopes; enlarge the box")

    def ypos(number: float) -> float:
        return y1 - (number - low) / (high - low) * (y1 - y0)

    for x, cat in zip((x0, x1), c.data.categories):
        c.text(x, top + 20, cat, anchor="middle", weight=600, fill=c.theme.muted, bound=True)
        c.line(x, top + 36, x, bottom, c.theme.rule, 1.0)
    sizes = [c.theme.focus_size if single or c.is_focus(s.name) else LABEL for s in series]
    ends = [
        spread([ypos(pair[k].number) for pair in pairs], sizes, top + 36, bottom - 2, gap=8)  # type: ignore[union-attr]
        for k in (1, 2)
    ]
    rows: list[dict[str, Any]] = [{} for _ in pairs]
    fixed = False
    for index in sorted(range(len(pairs)), key=lambda i: c.is_focus(pairs[i][0].name)):
        item, a, b = pairs[index]
        assert a is not None and b is not None
        focus = single or c.is_focus(item.name)
        color = c.theme.accent_line if focus else c.theme.context_line
        c.polyline([(x0, ypos(a.number)), (x1, ypos(b.number))], color, c.theme.line_width if focus else 2.0)
        for x, value in ((x0, a), (x1, b)):
            c.dot(x, ypos(value.number), 6.0 if focus else 4.5, color, value=value.number, name=item.name)
        style = c.value_style(focus)
        near = [abs(ends[k][index] - ypos(v.number)) <= 4 for k, v in enumerate((a, b))]
        fixed = fixed or not all(near)
        first = c.theme.muted if single else style["fill"]
        c.text(x0 - GAP, _middle(ends[0][index], style["size"]), side(item, a, True)[0], anchor="end", bound=near[0],
               **{**style, "fill": first})
        c.text(x1 + GAP, _middle(ends[1][index], style["size"]), side(item, b, False)[0], bound=near[1], **style)
        labels = {
            0: c.label(a, focus, position="left", series_name=not single and bool(item.name), color=first),
            1: c.label(b, focus, position="right"),
        }
        rows[index] = dict(
            name=item.name or c.data.title, values=item.values, color=color, point_colors=[color, color],
            line_width=c.theme.line_width if focus else 2.0, labels={k: v for k, v in labels.items() if near[k]},
        )
    c.native(
        "line", (left, top, right - left, bottom - top), (x0, y0, x1 - x0, y1 - y0), rows, minimum=low if low >= 0 or fixed else None,
        maximum=high if fixed else None, categories_on_top=True, axis_color=c.theme.bg,
    )


def draw_dumbbell(c: Canvas) -> None:
    if len(c.data.series) != 2:
        raise ChartError("dumbbell compares exactly 2 series")
    _check_items(c, 9)
    first, second = c.data.series
    cats = c.data.categories
    left, top, right, bottom = _plot_area(c)
    numbers = [v.number for s in c.data.series for v in s.values if v is not None]
    low, high = _axis_low(c, numbers), max(0.0, *numbers)
    if high == low:
        raise ChartError("all values are equal to the axis start")
    pairs = list(zip(cats, first.values, second.values))
    label_w = max(c.width(cat, LABEL, bold=c.is_focus(cat)) for cat in cats)
    value_w = max(c.value_width(v.label, c.is_focus(cat)) for cat, a, b in pairs for v in (a, b))  # type: ignore[union-attr]
    x0, x1 = left + label_w + 20 + value_w + GAP + 8, right - value_w - GAP - 8
    top += 44
    pitch = min((bottom - top) / len(cats), 88.0)
    if x1 - x0 < 100 or pitch < c.theme.focus_size * 1.25:
        raise ChartError("no room left for the rows; enlarge the box")

    def xpos(number: float) -> float:
        return x0 + (number - low) / (high - low) * (x1 - x0)

    # Column names sit over the first row's dots and are pushed apart when those are close.
    head = [first, second]
    widths = [c.width(s.name, LABEL, bold=True) for s in head]
    spots = spread([xpos(s.values[0].number) for s in head], widths, left + label_w + 20, right, gap=20)  # type: ignore[union-attr]
    # one ink for the focus and for secondary words: the other rows take the frame colour
    plain = c.theme.rule if c.theme.muted == c.theme.accent else c.theme.muted
    for item, x, color in zip(head, spots, (c.theme.muted, c.theme.accent)):
        c.text(x, top - 20, item.name, anchor="middle", weight=600, fill=color)
    def row(index: int, cat: str, a: Value, b: Value, focus: bool) -> None:
        y = top + pitch * (index + 0.5)
        xa, xb = xpos(a.number), xpos(b.number)
        c.text(left, _middle(y, LABEL), cat, weight=700 if focus else 400, fill=c.theme.text if focus else c.theme.muted)
        c.line(xa, y, xb, y, c.theme.accent_line if focus else c.theme.context_line, 5.0 if focus else 3.0)
        c.dot(xa, y, 8.0, c.theme.context_line, value=a.number, name=f"{cat}/{first.name}")
        c.dot(xb, y, 8.0, c.theme.accent_line if focus or not c.data.focus else plain, value=b.number, name=f"{cat}/{second.name}")
        outer = -1 if xa <= xb else 1
        c.text(xa + outer * (GAP + 6), _middle(y, LABEL), a.label, anchor="end" if outer < 0 else "start",
               number=True, weight=500, fill=c.theme.muted)
        style = c.value_style(focus)
        c.text(xb - outer * (GAP + 6), _middle(y, style["size"]), b.label, anchor="start" if outer < 0 else "end", **style)

    for index, (cat, a, b) in enumerate(pairs):
        assert a is not None and b is not None
        with c.piece(f"r{index + 1}", left, top + pitch * index, right - left, pitch, focus=c.is_focus(cat)):
            row(index, cat, a, b, c.is_focus(cat))


def draw_waterfall(c: Canvas) -> None:
    values = _single(c)
    _check_items(c, 9)
    cats = c.data.categories
    totals = [str(t) for t in c.data.raw.get("totals") or [cats[0], cats[-1]]]
    if set(totals) - set(cats):
        raise ChartError("totals must name categories")
    if cats[0] not in totals:
        raise ChartError("the first item must be a total: a waterfall starts from a known amount")
    spans: list[tuple[float, float]] = []
    running = 0.0
    for index, (cat, value) in enumerate(zip(cats, values)):
        if cat in totals:
            decimals = max(len(v.label.partition(".")[2].rstrip("%")) if "." in v.label else 0 for v in values)
            if index and abs(running - value.number) > 0.51 * 10.0 ** -decimals * max(1, index - 1):
                raise ChartError(f"steps add up to {running:g} but {cat!r} says {value.label}; fix the data or add the missing step")
            running = value.number
            spans.append((0.0, running))
        else:
            spans.append((running, running + value.number))
            running += value.number
    low, high = min(0.0, *(min(s) for s in spans)), max(0.0, *(max(s) for s in spans))
    left, top, right, bottom = _plot_area(c)
    pitch, width = _columns(c, left, right, cats, 120.0)
    y0, y1 = top + c.theme.focus_size + GAP, bottom - 44
    if y1 - y0 < 60 or high == low:
        raise ChartError("no room left for the columns; enlarge the box")
    scale = (y1 - y0) / (high - low)

    def ypos(number: float) -> float:
        return y1 - (number - low) * scale

    def step(index: int, cat: str, value: Value, start: float, end: float, focus: bool) -> None:
        mid = left + pitch * (index + 0.5)
        y = ypos(max(start, end))
        color = c.theme.accent if focus else c.theme.context_ramp[0] if cat in totals else c.theme.context
        c.rect(mid - width / 2, y, width, abs(end - start) * scale, color, value=value.number, name=cat)
        style = c.value_style(focus)
        if c.value_width(value.label, focus) > pitch - 6:
            raise ChartError("value labels do not fit over the columns; use fewer steps")
        c.text(mid, y - GAP, value.label, anchor="middle", **style)
        c.text(mid, bottom - 10, cat, anchor="middle", weight=700 if focus or cat in totals else 400,
               fill=c.theme.text if focus or cat in totals else c.theme.muted)
        if index + 1 < len(cats):
            c.line(mid + width / 2, ypos(end), mid + pitch - width / 2, ypos(end), c.theme.muted, 1.0)
        c.line(mid - pitch / 2, ypos(0), mid + pitch / 2, ypos(0), c.theme.baseline, c.theme.baseline_width)

    for index, (cat, value, (start, end)) in enumerate(zip(cats, values, spans)):
        with c.piece(f"c{index + 1}", left + pitch * index, top, pitch, bottom - top, focus=c.is_focus(cat)):
            step(index, cat, value, start, end, c.is_focus(cat))


def draw_stacked(c: Canvas) -> None:
    series, cats = c.data.series, c.data.categories
    if not 2 <= len(series) <= 5:
        raise ChartError("a 100% bar needs 2-5 parts; group small parts into “其他”")
    _check_items(c, 6)
    left, top, right, bottom = _plot_area(c)
    for index, cat in enumerate(cats):
        parts = [s.values[index] for s in series]
        total = sum(v.number for v in parts)  # type: ignore[union-attr]
        if any(v.number < 0 for v in parts):  # type: ignore[union-attr]
            raise ChartError("parts of a whole cannot be negative; use `bar`")
        if total <= 0 or (any("%" in v.label for v in parts) and abs(total - 100) > 1.0):  # type: ignore[union-attr]
            raise ChartError(f"{cat!r} adds up to {total:g}%, not 100%; add the missing part")
    show_cats = len(cats) > 1 or not c.data.title
    x0 = left + (max(c.width(cat, LABEL, bold=c.is_focus(cat)) for cat in cats) + 20 if show_cats else 0.0)
    top += 40
    pitch = min((bottom - top) / len(cats), 110.0)
    # A single bar carries the page, so it may be thicker than a comparison bar.
    bar_h = min(72.0 if len(cats) == 1 else max(c.theme.bar_max, 44.0), pitch * 0.6)
    if pitch < 44 or right - x0 < 200:
        raise ChartError("no room left for the bars; enlarge the box")
    neutrals = list(c.theme.context_ramp)
    others = [s for s in series if not c.is_focus(s.name)]
    if len(others) < len(neutrals):
        step = (len(neutrals) - 1) / max(1, len(others) - 1) if len(others) > 1 else 0
        neutrals = [neutrals[round(i * step)] if len(others) > 1 else neutrals[2] for i in range(len(others))]
    elif len(others) > len(neutrals):
        neutrals.append(_mix(neutrals[-1], c.theme.bg, 0.5))
    colors = {s.name: c.theme.accent if c.is_focus(s.name) else neutrals[others.index(s)] for s in series}
    starts: list[tuple[float, float]] = []
    labels: dict[str, dict[int, dict[str, Any]]] = {s.name: {} for s in series}

    def draw_row(row: int, cat: str) -> None:
        y = top + pitch * (row + 0.5) - bar_h / 2
        total = sum(s.values[row].number for s in series)  # type: ignore[union-attr]
        x = x0
        if show_cats:
            c.text(left, _middle(y + bar_h / 2, LABEL), cat, weight=700 if c.is_focus(cat) else 400,
                   fill=c.theme.text if c.is_focus(cat) else c.theme.muted, bound=True)
        small: list[tuple[float, float, str]] = []
        for item in series:
            value = item.values[row]
            assert value is not None
            width = value.number / total * (right - x0)
            if row == 0:
                starts.append((x, width))
            if width > 0:
                c.rect(x, y, width, bar_h, colors[item.name], value=value.number,
                       name=f"{cat}/{item.name}", segment=True)
                size = min(c.theme.focus_size, bar_h * 0.6) if c.is_focus(item.name) else LABEL
                label_w = c.width(value.label, size, bold=True, number=True)
                if label_w + 16 <= width:
                    ink = max((c.theme.text, c.theme.bg), key=lambda ink: contrast(ink, colors[item.name]))
                    c.text(x + 12 if width > label_w + 24 else x + 8, _middle(y + bar_h / 2, size), value.label,
                           size=size, weight=700, number=True, fill=ink, bound=True)
                    labels[item.name][row] = dict(value=value, size=size, color=ink, bold=True, position="inside_base")
                else:
                    small.append((x + width / 2, label_w, value.label))
            x += width
        below = (bottom if row == len(cats) - 1 else y + pitch) - (y + bar_h)
        if small and below < 36:
            raise ChartError("a part is too thin for its label; merge it into a neighbour or enlarge the box")
        spots = spread([s[0] for s in small], [s[1] for s in small], x0, right, gap=12)
        for (_x, _w, label), spot in zip(small, spots):
            c.text(spot, y + bar_h + 28, label, anchor="middle", weight=600, number=True, fill=c.theme.muted)

    def draw_names() -> None:
        # Part names above the first bar replace a legend.
        widths = [c.width(s.name, LABEL, bold=True) for s in series]
        spots = spread([x + w / 2 for (x, _), w in zip(starts, widths)], widths, x0, right, gap=16)
        first_top = top + pitch * 0.5 - bar_h / 2
        for item, spot, w in zip(series, spots, widths):
            focus = c.is_focus(item.name)
            c.text(spot - w / 2, first_top - 16, item.name, weight=700 if focus else 500,
                   fill=c.theme.accent if focus else c.theme.muted)

    for row, cat in enumerate(cats):
        # The part names sit right above the first bar, so they belong to its zone.
        above = 40 if row == 0 else 0
        with c.piece(f"r{row + 1}", left, top + pitch * row - above, right - left, pitch + above, focus=c.is_focus(cat)):
            draw_row(row, cat)
            if row == 0:
                draw_names()
    c.native(
        "stacked", (left, top, right - left, pitch * len(cats)), (x0, top, right - x0, pitch * len(cats)),
        [dict(name=s.name, values=s.values, color=colors[s.name], labels=labels[s.name]) for s in series],
        gap=pitch / bar_h - 1, hide_categories=not show_cats, axis_color=c.theme.bg,
    )


def draw_small_multiples(c: Canvas) -> None:
    series, cats = c.data.series, c.data.categories
    if not 2 <= len(series) <= 12 or len(cats) < 3:
        raise ChartError("small-multiples needs 2-12 series with at least 3 points each")
    left, top, right, bottom = _plot_area(c)
    top += 12 if c.data.title else 0
    width, height = right - left, bottom - top
    gap_x, gap_y = 36.0, 28.0
    best = None
    for columns in range(1, min(6, len(series)) + 1):
        rows = -(-len(series) // columns)
        w = (width - gap_x * (columns - 1)) / columns
        h = (height - 34 - gap_y * (rows - 1)) / rows
        empty = rows * columns - len(series)
        if w >= 130 and h >= 90:
            score = -abs(w / h - 1.7) - 1.5 * empty / columns
            if best is None or score > best[0]:
                best = (score, columns, w, h)
    if best is None:
        raise ChartError(f"{len(series)} panels do not fit; enlarge the box or drop some")
    _score, columns, w, h = best
    numbers = [v.number for s in series for v in s.values]  # type: ignore[union-attr]
    low, high = min(0.0, *numbers), max(0.0, *numbers)
    if low == high:
        raise ChartError("all values are zero")
    def panel(index: int, item: Series, focus: bool) -> None:
        x, y = left + (index % columns) * (w + gap_x), top + (index // columns) * (h + gap_y)
        last = item.values[-1]
        assert last is not None
        value_size = LABEL
        if c.width(item.name, LABEL, bold=True) + c.width(last.label, value_size, bold=True, number=True) + 12 > w:
            raise ChartError(f"panel title {item.name!r} is too long")
        c.text(x, y + 20, item.name, weight=700 if focus else 500, fill=c.theme.text if focus else c.theme.muted)
        c.text(x + w, y + 20, last.label, size=value_size, anchor="end", weight=700, number=True,
               fill=c.theme.accent if focus else c.theme.muted)
        y0, y1 = y + 42, y + h - 4
        zero = y1 + low / (high - low) * (y1 - y0)
        points = [
            (x + 5 + (w - 10) * i / (len(cats) - 1), y1 - (v.number - low) / (high - low) * (y1 - y0))  # type: ignore[union-attr]
            for i, v in enumerate(item.values)
        ]
        color = c.theme.accent_line if focus else c.theme.context_line
        c.polygon([(points[0][0], zero), *points, (points[-1][0], zero)], color, 0.16)
        c.polyline(points, color, c.theme.line_width if focus else max(2.0, c.theme.line_width - 1))
        c.dot(*points[-1], 5.0, color, value=last.number, name=item.name)
        c.line(x, zero, x + w, zero, c.theme.baseline, c.theme.baseline_width, bound=True)
        c.native(
            "line", (x, y + 28, w, h - 28), (x + 5, y0, w - 10, y1 - y0),
            [dict(name=item.name, values=item.values, color=color, labels={},
                  line_width=c.theme.line_width if focus else max(2.0, c.theme.line_width - 1),
                  point_colors=[None] * (len(cats) - 1) + [color])],
            id=f"{c.data.id}-p{index + 1}{'-focus' if focus else ''}", minimum=low, maximum=high, hide_categories=True,
            lost=["线下方的淡色填充"],
        )
        if index >= len(series) - columns:
            c.text(x, y + h + 24, cats[0], size=CAPTION, fill=c.theme.muted)
            c.text(x + w, y + h + 24, cats[-1], size=CAPTION, anchor="end", fill=c.theme.muted)

    for index, item in enumerate(series):
        captions = 34 if index >= len(series) - columns else 0
        x, y = left + (index % columns) * (w + gap_x), top + (index // columns) * (h + gap_y)
        with c.piece(f"p{index + 1}", x, y, w, h + captions, focus=c.is_focus(item.name)):
            panel(index, item, c.is_focus(item.name))


CHARTS: dict[str, Callable[[Canvas], None]] = {
    "bar": draw_bar,
    "column": draw_column,
    "line": draw_line,
    "slope": draw_slope,
    "dumbbell": draw_dumbbell,
    "waterfall": draw_waterfall,
    "stacked": draw_stacked,
    "small-multiples": draw_small_multiples,
}


# ---------------------------------------------------------------- render


@dataclass(frozen=True)
class Chart:
    svg: str
    marks: list[Mark]
    warnings: list[str]
    natives: list[dict[str, Any]]
    chrome: list[str]
    chrome_texts: list[str]


def render(raw: dict[str, Any], style: dict[str, Any]) -> Chart:
    data = load_data(raw)
    canvas = Canvas(data, build_theme(style))
    CHARTS[data.type](canvas)
    if not data.focus and not (data.type in {"line", "slope"} and len(data.series) == 1):
        canvas.warnings.append("no `focus`: every item looks equally important; name the one that proves the headline")
    if canvas.uses_gradient:
        assert canvas.theme.gradient is not None
        start, end = canvas.theme.gradient
        direction = 'x1="0%" y1="100%" x2="0%" y2="0%"' if data.type in {"column", "waterfall"} else 'x1="0%" y1="0%" x2="100%" y2="0%"'
        canvas.parts.insert(
            0,
            f'<defs><linearGradient id="{data.id}-accent" {direction}><stop offset="0%" stop-color="{start}"/>'
            f'<stop offset="100%" stop-color="{end}"/></linearGradient></defs>',
        )
    x, y, w, h = data.box
    if canvas.pieces:
        h = max(1.0, min(piece[1][1] for piece in canvas.pieces) - y)
    svg = "\n  ".join(
        f'<g id="{name}" data-pptx-bounds="{" ".join(_n(v) for v in box)}">\n    ' + "\n    ".join(parts) + "\n  </g>"
        for name, box, parts in [(data.id, (x, y, w, h), canvas.parts), *canvas.pieces]
    )
    chrome = [legible(part, style) for part in canvas.chrome]
    return Chart(legible(svg, style), canvas.marks, canvas.warnings, canvas.natives, chrome, canvas.chrome_texts)


def remove_pieces(svg_text: str, chart_id: str) -> str:
    """Drop the piece groups of an earlier render; they hold no nested groups."""
    return re.sub(
        rf'[ \t]*<g id="{re.escape(chart_id)}-(?:ref|[rcpn]\d+(?:-focus)?)"[^>]*>.*?</g>\n?', "", svg_text, flags=re.S
    )


def insert_group(svg_text: str, group: str, chart_id: str) -> str:
    """Replace the page's chart (frame and pieces) with the new one, or add it before the footer."""
    svg_text = remove_pieces(svg_text, chart_id)
    opening = re.search(rf'<g\b[^>]*\bid="{re.escape(chart_id)}"[^>]*>', svg_text)
    if opening:
        if opening.group(0).endswith("/>"):
            return svg_text[:opening.start()] + group + svg_text[opening.end():]
        depth = 0
        for tag in re.finditer(r"<g\b[^>]*?(/?)>|</g\s*>", svg_text[opening.start():]):
            if tag.group(0).startswith("</"):
                depth -= 1
            elif not tag.group(1):
                depth += 1
            if depth == 0:
                return svg_text[:opening.start()] + group + svg_text[opening.start() + tag.end():]
        raise ChartError(f"<g id={chart_id!r}> is never closed")
    anchor = re.search(r'[ \t]*<g\b[^>]*data-pptx-role="footer"', svg_text) or re.search(r"</svg\s*>\s*$", svg_text)
    if not anchor:
        raise ChartError("not an SVG page")
    return f"{svg_text[:anchor.start()]}  {group}\n{svg_text[anchor.start():]}"


# ---------------------------------------------------------------- suggest

_TIME_RE = re.compile(r"(?:19|20)\d\d|Q[1-4]|[一二三四]季度|\d+\s*月|[一二三四五六七八九十]+月|第.+[周天月年期]|^[上本今去前]\S*[年月周季度]+$|W\d+", re.I)


def suggest(raw: dict[str, Any]) -> list[tuple[str, str]]:
    """Top two chart types for this data, each with the reason."""
    categories = [str(c) for c in raw.get("categories") or []]
    series = [[parse_value(v) for v in s.get("values") or []] for s in raw.get("series") or []]
    if not categories or not series:
        raise ChartError("categories and series are required")
    _check_units(raw)
    timed = all(_TIME_RE.search(cat) for cat in categories)
    known = [[v for v in values if v is not None] for values in series]
    flat = [v for values in known for v in values]
    columns = list(zip(*series)) if len({len(s) for s in series}) == 1 else []
    percent = all("%" in v.label for v in flat)
    out: list[tuple[str, str]] = []
    if raw.get("totals"):
        out = [("waterfall", "有起点、增减和终点，要看清每一步的贡献"), ("bar", "只比较各步大小")]
    elif timed and len(categories) == 2:
        out = [("slope", "只有两个时间点，斜线直接显示方向和幅度")]
        out.append(("dumbbell", "项目较多时按行比较前后差距") if len(series) > 2 else ("column", "强调两个时间点的绝对量"))
    elif timed and len(categories) >= 3:
        if len(series) > 3:
            out = [("small-multiples", f"{len(series)} 个系列画在一起会缠绕，拆成同刻度小图"), ("line", "只突出一条、其余退为灰线时可用")]
        else:
            out = [("line", "三个以上时间点，看走势"), ("column", "强调每期的量") if len(series) == 1 else ("small-multiples", "想分别看每个系列时")]
    elif percent and len(series) >= 2 and columns and all(
        abs(sum(v.number for v in col if v) - 100) <= 1 and all(v and v.number >= 0 for v in col) for col in columns
    ):
        out = [("stacked", "各部分合计 100%，看占比结构"), ("bar", "只想比较其中一个部分时")]
    elif len(series) == 2:
        out = [("dumbbell", "每项有两个数，看差距"), ("slope", "把两组看成前后两个时点时（行列互换）")]
    elif len(series) == 1:
        long = max(map(len, categories)) > 5 or len(categories) > 6
        first, second = ("bar", "类别名较长或项目较多，横排易读"), ("column", "项目少、名称短时可用")
        out = [first, second] if long or min(v.number for v in flat) >= 0 and len(categories) > 4 else [
            ("column", "项目少、名称短，高低一眼可比"), ("bar", "需要并排放附注列时")
        ]
    else:
        out = [("small-multiples", "多个系列分开看，刻度一致"), ("bar", "只保留要证明标题的那一个系列")]
    return out[:2]


# ---------------------------------------------------------------- specimens

SPECIMENS: dict[str, tuple[str, dict[str, Any]]] = {
    "bar": ("外卖贡献了最多增量", {
        "title": "Q3 渠道营收（万元）", "focus": "外卖", "categories": ["堂食", "外卖", "小程序自提", "企业团购"],
        "series": [{"name": "Q3", "values": ["8,120", "6,350", "3,410", "720"]}],
        "notes": {"title": "同比", "values": ["-6.8%", "+31.5%", "+48.2%", "+3.1%"]}}),
    "column": ("四季度第一次越过目标线", {
        "title": "季度新增用户（万）", "focus": "Q4", "categories": ["Q1", "Q2", "Q3", "Q4"],
        "series": [{"name": "新增", "values": ["18.2", "21.5", "24.1", "33.6"]}],
        "target": {"value": "30", "label": "目标 30"}}),
    "line": ("会员复购率半年升到 41%", {
        "title": "30 天复购率", "focus": "会员", "area": True, "callout": {"at": "4 月", "text": "会员日上线"},
        "categories": ["1 月", "2 月", "3 月", "4 月", "5 月", "6 月"],
        "series": [{"name": "会员", "values": ["24%", "26%", "25%", "31%", "36%", "41%"]},
                   {"name": "非会员", "values": ["18%", "17%", "19%", "18%", "20%", "19%"]}]}),
    "slope": ("只有自提的满意度在下降", {
        "title": "满意度得分", "focus": "自提", "axis_min": "30", "categories": ["去年", "今年"],
        "series": [{"name": "堂食", "values": ["72", "81"]}, {"name": "外卖", "values": ["58", "69"]},
                   {"name": "自提", "values": ["76", "49"]}, {"name": "团购", "values": ["40", "44"]}]}),
    "dumbbell": ("审批环节省下的时间最多", {
        "title": "各环节耗时（小时）", "focus": "审批", "categories": ["提报", "审批", "采购", "入库"],
        "series": [{"name": "改造前", "values": ["6.5", "31", "18", "9"]}, {"name": "改造后", "values": ["4", "8.5", "14", "7.5"]}]}),
    "waterfall": ("原料涨价吃掉了大半增长", {
        "title": "毛利变化（万元）", "focus": "原料", "totals": ["去年", "今年"],
        "categories": ["去年", "销量", "提价", "原料", "人力", "今年"],
        "series": [{"name": "毛利", "values": ["620", "+180", "+95", "-210", "-45", "640"]}]}),
    "stacked": ("移动端已占去六成流量", {
        "title": "访问来源占比", "focus": "移动端", "categories": ["2024", "2025", "2026"],
        "series": [{"name": "移动端", "values": ["38%", "51%", "62%"]}, {"name": "网页", "values": ["44%", "35%", "28%"]},
                   {"name": "合作渠道", "values": ["18%", "14%", "10%"]}]}),
    "small-multiples": ("六座城市里，成都涨得最快", {
        "title": "月订单量（千单）", "focus": "成都", "categories": ["1 月", "2 月", "3 月", "4 月", "5 月", "6 月"],
        "series": [{"name": "上海", "values": [42, 43, 41, 44, 45, 46]}, {"name": "北京", "values": [38, 37, 39, 38, 40, 41]},
                   {"name": "成都", "values": [12, 16, 21, 29, 38, 52]}, {"name": "杭州", "values": [22, 24, 23, 25, 27, 28]},
                   {"name": "武汉", "values": [15, 14, 16, 17, 16, 18]}, {"name": "西安", "values": [11, 12, 12, 13, 15, 14]}]}),
}


def specimen_data(kind: str, style: dict[str, Any]) -> dict[str, Any]:
    margin = float(style["grid"]["margin_x"])
    return {**SPECIMENS[kind][1], "type": kind, "id": f"{kind}-chart", "box": [margin, 192, 1280 - 2 * margin, 392]}


def specimen_page(kind: str, style: dict[str, Any]) -> str:
    return sample_page(SPECIMENS[kind][0], render(specimen_data(kind, style), style).svg, style, "虚构数据，仅用于展示图表样式")


def sample_page(headline: str, body: str, style: dict[str, Any], note: str) -> str:
    theme = build_theme(style)
    import engine  # noqa: PLC0415

    margin = float(style["grid"]["margin_x"])
    heading = style["type"]["roles"]["heading"]
    heading_font = engine.role_font_stacks(style)["heading"]
    width = 1280 - 2 * margin
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" lang="zh-CN" '
        f'data-pptx-page-role="content" font-family={quoteattr(theme.body_font)}>\n'
        f'  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="{theme.bg}"/>\n'
        f'  <g id="headline" data-pptx-bounds="{_n(margin)} 72 {_n(width)} 80">\n'
        f'    <text x="{_n(margin)}" y="{_n(128)}" font-family={quoteattr(heading_font)} font-size="{heading["size_px"]}" '
        f'font-weight="{heading["weight"]}" fill="{theme.text}">{escape(headline)}</text>\n  </g>\n'
        f"  {body}\n"
        f'  <g id="footer" data-pptx-role="footer" data-pptx-bounds="{_n(margin)} 624 {_n(width)} 32">\n'
        f'    <text x="{_n(margin)}" y="648" font-size="16" fill="{theme.muted}">{escape(note)}</text>\n  </g>\n'
        "</svg>\n"
    )


def write_specimens(out: Path) -> list[Path]:
    written = []
    for preset in FLAGSHIPS:
        style = style_registry.read_preset(preset)
        folder = out / preset
        (folder / "svg_output").mkdir(parents=True, exist_ok=True)
        (folder / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (folder / "charts").mkdir(exist_ok=True)
        for number, kind in enumerate(SPECIMENS, 1):
            data = json.dumps(specimen_data(kind, style), ensure_ascii=False, indent=2) + "\n"
            (folder / "charts" / f"{number:02d}_{kind.replace('-', '_')}.json").write_text(data, encoding="utf-8")
            path = folder / "svg_output" / f"{number:02d}_{kind.replace('-', '_')}.svg"
            path.write_text(specimen_page(kind, style), encoding="utf-8")
            written.append(path)
    return written


# ---------------------------------------------------------------- CLI


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    sug = commands.add_parser("suggest-charts", help="Rank the top-2 chart types for a data JSON")
    sug.add_argument("data", type=Path)
    ren = commands.add_parser("render", help="Render a data JSON as one SVG chart group")
    ren.add_argument("data", type=Path)
    ren.add_argument("--style", type=Path, required=True)
    ren.add_argument("--into", type=Path, help="Slide SVG: replace the group with the same id, or add it before the footer")
    spe = commands.add_parser("specimens", help="Write 8 sample pages for each flagship style")
    spe.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "suggest-charts":
            for rank, (kind, reason) in enumerate(suggest(_load(args.data)), 1):
                print(f"{rank}. {kind} — {reason}")
        elif args.command == "render":
            raw = _load(args.data)
            chart = render(raw, _load(args.style))
            for warning in chart.warnings:
                print(f"warning: {warning}", file=sys.stderr)
            if args.into:
                page = args.into.read_text(encoding="utf-8")
                args.into.write_text(insert_group(page, chart.svg, str(raw.get("id") or "chart")), encoding="utf-8")
                print(f"Chart written into {args.into}")
            else:
                print(chart.svg)
        else:
            print(f"{len(write_specimens(args.out))} specimen pages written to {args.out}")
    except (ChartError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
