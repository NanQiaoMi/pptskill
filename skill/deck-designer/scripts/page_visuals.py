#!/usr/bin/env python3
"""Visual carriers and page geometry (M13 PR G).

Three questions the M12 lint could not answer, all computed from the SVG:

* what a page shows besides words (``detect_visuals``), and which carrier fits
  its content units (``suggest_carriers``);
* whether two pages are built the same way (``layout_similarity``);
* whether elements sit too close together, or a unit drifts away from the
  number it belongs to (``crowded_pairs`` / ``detached_units``).

``deck_lint`` turns the answers into findings. The spacing and similarity
thresholds are calibrated on the 32 flagship exemplars, which must stay silent.
"""

from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import deck_lint as dl  # noqa: E402

CARRIERS = ("chart", "diagram", "image", "icon-set", "type-art", "table")

# Content shape -> carriers, best first, each with the concrete form to draw.
SHAPE_CARRIERS: dict[str, tuple[tuple[str, str], ...]] = {
    "quantity": (("chart", "单个数字配参照：目标线、占比条或方阵"), ("type-art", "超大数字做主画面")),
    "trend": (("chart", "折线；只有两个时间点时用斜率图"), ("type-art", "超大变化值")),
    "comparison": (("chart", "斜率图或哑铃图（有数字时）"), ("table", "逐项对照表")),
    "sequence": (("diagram", "时间线"), ("table", "阶段表")),
    "process": (("diagram", "流程图；首尾相接用循环图"), ("icon-set", "每步一个图标")),
    "hierarchy": (("diagram", "层级图或中心辐射图"), ("table", "分级表")),
    "causal": (("diagram", "因果链"), ("type-art", "把结果写成大字")),
    "parallel": (("icon-set", "每点一个图标（风格允许时）"), ("table", "三栏细线列表")),
    "quote": (("type-art", "引语大字做画面"), ("image", "人物或现场照片")),
    "definition": (("type-art", "关键词大字"), ("diagram", "拆解示意")),
    "case": (("image", "现场或产品照片"), ("diagram", "前后变化示意")),
    "claim": (("type-art", "观点大字"), ("image", "情绪照片")),
}

# Advance widths (1/100 em) of ASCII 32-126, measured from the locked OFL fonts, so the
# estimate is the same on machines where the fonts are not installed.
_ADVANCES = {
    "sans-regular": bytes.fromhex(
        "1c1d2f3f4062401e242432421d2e1d243f293d3e413b3e393e3e1d1e4242423361454149483c"
        "3b4b4a1b3943395a4b4c404c4040414a456344443f2424242f2e20383d393d3a253d3b181837"
        "18583b3c3d3d2635213b38523738372b212b42"
    ),
    "sans-bold": bytes.fromhex(
        "182237414166432226263844212f2127432b3f41443e413a4141212244444438664b424a483d"
        "3b4b4b1c3a48395d4c4d414e424143494b684a49422627263130253a3f3b3f3c283f3e1b1b3a"
        "1b5b3e3d3f3f2938253e3c553a3c392f252f44"
    ),
    "serif-regular": bytes.fromhex(
        "171d24353258481222222c351e1f1e21323232323232323232321e1e3535352a54423f3f473c"
        "3a444f2525433c5a4a473b4741333c494360413f37202120353328333a31393323343c1e1c37"
        "1e5a3d373a382a2b203a324c35332e221d2235"
    ),
    "serif-bold": bytes.fromhex(
        "15232d393659481826262b361e221e27363636363636363636361e1e3636362d5944413e463c"
        "3a444c2728463a5a49463d4644363f494262413e38232723363628353d333b3424363e201f3c"
        "205b3e383d3a2e2e243d354f37352e221f2236"
    ),
}


# ---------------------------------------------------------------- measuring


@dataclass(frozen=True)
class TextLine:
    """One drawn line of a <text>, as its approximate ink box."""

    text: str
    size: float
    left: float
    top: float
    right: float
    bottom: float
    baseline: float
    block: int  # id() of the owning <text>
    group: int  # id() of its nearest <g>


@dataclass(frozen=True)
class Shape:
    kind: str
    left: float
    top: float
    right: float
    bottom: float
    filled: bool
    decorative: bool = False
    in_chart: bool = False

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


def text_width(text: str, size: float, *, serif: bool = False, bold: bool = False, spacing: float = 0.0) -> float:
    table = _ADVANCES[f"{'serif' if serif else 'sans'}-{'bold' if bold else 'regular'}"]
    total = 0.0
    for char in text:
        code = ord(char)
        if 32 <= code < 127:
            total += table[code - 32] / 100.0
        elif dl._FULLWIDTH_RE.match(char):
            total += 1.0
        else:
            total += 0.6
    return total * size + spacing * len(text)


def _ink_extent(text: str) -> tuple[float, float]:
    """Ink above and below the baseline, in em."""
    if dl._CJK_RE.search(text):
        return 0.86, 0.10
    if re.search(r"[A-Z0-9bdfhklt%]", text):
        return 0.73, 0.20 if re.search(r"[gjpqy]", text) else 0.0
    return 0.56, 0.20


_FURNITURE_ROLES = dl.CHROME_ROLES - {"decoration"}


def _is_page_furniture(box: Any, canvas_h: float, y: float, text: str = "") -> bool:
    return box.chrome or dl._is_footer_or_page_box(box, canvas_h, y, text)


def text_lines(root: ET.Element) -> list[TextLine]:
    canvas_h = dl._canvas_size(root)[1]
    order = {element: index for index, element in enumerate(root.iter())}
    containers = dl._filled_containers(root)
    out: list[TextLine] = []
    for box in dl._walk(root):
        if box.hidden or dl._local_name(box.element.tag) != "text":
            continue
        if dl._effective_fill_opacity(box) < 0.15:
            continue
        text = dl._element_text(box.element)
        if not text:
            continue
        element, ancestors = box.element, box.ancestors
        tx, ty, sx, sy = dl._element_transform(box)
        pen_x = dl._attribute_number(element, ancestors, "x", 0.0) or 0.0
        pen_y = dl._attribute_number(element, ancestors, "y", 0.0) or 0.0
        if _is_page_furniture(box, canvas_h, ty + sy * pen_y, text):
            continue
        anchor = (dl._effective_attribute(element, ancestors, "text-anchor") or "start").strip().casefold()
        group = id(next((a for a in reversed(ancestors) if dl._local_name(a.tag) == "g"), root))

        # Each line: [start_x, baseline, width, [(text, size)]]
        lines: list[list[Any]] = [[pen_x, pen_y, 0.0, []]]

        def add(raw: str | None, node: ET.Element, parents: tuple[ET.Element, ...]) -> None:
            piece = re.sub(r"\s+", " ", raw or "")
            if not lines[-1][3]:
                piece = piece.lstrip()
            if not piece:
                return
            size = dl._attribute_number(node, parents, "font-size", 16.0) or 16.0
            family = (dl._effective_attribute(node, parents, "font-family") or "").casefold()
            weight = (dl._effective_attribute(node, parents, "font-weight") or "400").strip().casefold()
            number = dl._number(weight)
            lines[-1][2] += text_width(
                piece,
                size,
                serif=family.lstrip("'\" ").startswith(("source serif", "source han serif", "georgia", "noto serif")),
                bold=weight in {"bold", "bolder"} or (number is not None and number >= 600),
                spacing=dl._attribute_number(node, parents, "letter-spacing", 0.0) or 0.0,
            )
            lines[-1][3].append((piece, size))

        add(element.text, element, ancestors)
        for child in element:
            if dl._local_name(child.tag) != "tspan":
                continue
            x, y = dl._number(child.get("x")), dl._number(child.get("y"))
            dx, dy = dl._number(child.get("dx"), 0.0) or 0.0, dl._number(child.get("dy"), 0.0) or 0.0
            if x is not None or y is not None:
                pen_y = (y if y is not None else lines[-1][1]) + dy
                start = x if x is not None else lines[-1][0] + lines[-1][2]
                lines.append([start + dx, pen_y, 0.0, []])
            else:
                lines[-1][2] += dx
                lines[-1][1] += dy if not lines[-1][3] else 0.0
            add(dl._element_text(child), child, (*ancestors, element))
            add(child.tail, element, ancestors)

        for start, baseline, width, pieces in lines:
            content = "".join(piece for piece, _ in pieces).strip()
            if not content:
                continue
            if anchor == "middle":
                start -= width / 2
            elif anchor == "end":
                start -= width
            up = max(_ink_extent(piece)[0] * size for piece, size in pieces)
            down = max(_ink_extent(piece)[1] * size for piece, size in pieces)
            left, right = tx + sx * start, tx + sx * (start + width)
            top, bottom = ty + sy * (baseline - up), ty + sy * (baseline + down)
            for x, y, w, h, _fill, painted in containers:
                # a band drawn over the feet of a big word hides them
                if painted > order[element] and x <= left and right <= x + w and top < y < bottom <= y + h:
                    bottom = y
            out.append(
                TextLine(
                    text=content,
                    size=max(size for _, size in pieces) * abs(sy),
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    baseline=ty + sy * baseline,
                    block=id(element),
                    group=group,
                )
            )
    return out


_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_PATH_ARGS = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7}


def path_points(d: str) -> list[tuple[float, float]]:
    """End and control points of a path (enough for a bounding box)."""
    points: list[tuple[float, float]] = []
    x = y = start_x = start_y = 0.0
    command, args = "", []
    for token in _PATH_TOKEN_RE.findall(d):
        if token.isalpha():
            command, args = token, []
            if token in "Zz":
                x, y = start_x, start_y
            continue
        if command.casefold() not in _PATH_ARGS:
            continue
        args.append(float(token))
        lowered = command.casefold()
        if len(args) < _PATH_ARGS[lowered]:
            continue
        base_x, base_y = (x, y) if command.islower() else (0.0, 0.0)
        if lowered == "h":
            x = base_x + args[0]
        elif lowered == "v":
            y = base_y + args[0]
        else:
            pairs = args[5:] if lowered == "a" else args
            for index in range(0, len(pairs) - 2, 2):
                points.append((base_x + pairs[index], base_y + pairs[index + 1]))
            x, y = base_x + pairs[-2], base_y + pairs[-1]
        points.append((x, y))
        if lowered == "m":
            start_x, start_y = x, y
            command = "l" if command == "m" else "L"
        args = []
    return points


def shapes(root: ET.Element) -> list[Shape]:
    """Visible drawn elements, without backgrounds, glows and page furniture."""
    canvas_w, canvas_h = dl._canvas_size(root)
    out: list[Shape] = []
    for box in dl._walk(root):
        element = box.element
        tag = dl._local_name(element.tag)
        if tag not in {"rect", "circle", "ellipse", "line", "path", "polyline", "polygon", "image", "use"}:
            continue
        if box.hidden or dl._effective_opacity(box) < 0.15:
            continue
        if any(dl._local_name(a.tag) in {"defs", "clipPath", "mask", "pattern", "symbol"} for a in box.ancestors):
            continue
        if dl._is_in_background(element, box.ancestors):
            continue
        # Decks mark photos and timeline dots as decoration for the animation engine; keep them,
        # but drop gradient-filled glows.
        decorative = dl._is_in_decoration(element, box.ancestors)
        fill = (dl._effective_attribute(element, box.ancestors, "fill") or "").strip()
        if decorative and tag != "image" and fill.startswith("url("):
            continue

        def num(name: str) -> float:
            return dl._number(element.get(name), 0.0) or 0.0

        if tag in {"rect", "image", "use"}:
            points = [(num("x"), num("y")), (num("x") + num("width"), num("y") + num("height"))]
        elif tag in {"circle", "ellipse"}:
            rx, ry = (num("r"), num("r")) if tag == "circle" else (num("rx"), num("ry"))
            points = [(num("cx") - rx, num("cy") - ry), (num("cx") + rx, num("cy") + ry)]
        elif tag == "line":
            points = [(num("x1"), num("y1")), (num("x2"), num("y2"))]
        elif tag == "path":
            points = path_points(element.get("d") or "")
        else:
            values = [float(v) for v in dl._NUMBER_RE.findall(element.get("points") or "")]
            points = list(zip(values[::2], values[1::2]))
        if not points:
            continue
        filled = tag in {"image", "use"} or (tag != "line" and dl._has_visible_fill(element, box.ancestors)[0])
        if not filled and not dl._has_visible_stroke(element, box.ancestors):
            continue
        tx, ty, sx, sy = dl._element_transform(box)
        xs = [tx + sx * px for px, _ in points]
        ys = [ty + sy * py for _, py in points]
        shape = Shape(tag, min(xs), min(ys), max(xs), max(ys), filled, decorative,
                      dl._is_chart_group(element, box.ancestors))
        if shape.width >= 0.85 * canvas_w and shape.height >= 0.85 * canvas_h and tag != "image":
            continue
        if dl._is_in_role(element, box.ancestors, _FURNITURE_ROLES) or (
            tag != "image" and dl._is_footer_or_page_box(box, canvas_h, (shape.top + shape.bottom) / 2)
        ):
            continue
        out.append(shape)
    return out


def _is_segment(shape: Shape, marks: list[Shape]) -> bool:
    """Part of a stacked bar: a chart rect that touches another one of the same row."""
    return shape.in_chart and any(
        other is not shape and other.in_chart and other.kind == "rect"
        and abs(other.top - shape.top) <= 0.5 and abs(other.bottom - shape.bottom) <= 0.5
        and min(abs(other.left - shape.right), abs(shape.left - other.right)) <= 0.5
        for other in marks
    )


def _holds_text(shape: Shape, lines: list[TextLine]) -> bool:
    return any(
        shape.left - 2 <= (line.left + line.right) / 2 <= shape.right + 2
        and shape.top - 2 <= (line.top + line.bottom) / 2 <= shape.bottom + 2
        for line in lines
    )


# ---------------------------------------------------------------- carriers

MARK_MIN_PX = 6.0  # thinner than this is a hairline rule, not a picture
IMAGE_MIN_CANVAS_RATIO = 0.04
# type-art: one very large word or number, or a multi-line quote that fills the page
TYPE_ART_MIN_PX = 72.0
TYPE_ART_DISPLAY_PX = 40.0
TYPE_ART_MIN_CANVAS_RATIO = 0.08


def _is_rule(shape: Shape) -> bool:
    return shape.kind != "image" and min(shape.width, shape.height) < MARK_MIN_PX


def _table_grid(lines: list[TextLine]) -> bool:
    """At least 3 rows that share 2 or more left/right-aligned columns."""
    rows: dict[int, set[int]] = {}
    for line in lines:
        rows.setdefault(round(line.top / 12), set()).update({round(line.left / 8), -round(line.right / 8)})
    columns: dict[int, int] = {}
    for edges in rows.values():
        for edge in edges:
            columns[edge] = columns.get(edge, 0) + 1
    shared = sorted(abs(edge) * 8 for edge, count in columns.items() if count >= 3)
    return bool(shared) and shared[-1] - shared[0] >= 160


def detect_visuals(root: ET.Element) -> set[str]:
    """Carriers the page really contains. Marks alone cannot tell a chart from a diagram,
    so drawn marks satisfy both."""
    canvas_w, canvas_h = dl._canvas_size(root)
    lines, drawn = text_lines(root), shapes(root)
    found: set[str] = set()
    images = [s for s in drawn if s.kind == "image"]
    if any(s.width * s.height >= IMAGE_MIN_CANVAS_RATIO * canvas_w * canvas_h for s in images):
        found.add("image")
    small = [
        s for s in drawn
        if s.kind in {"image", "use", "path"} and 16 <= max(s.width, s.height) <= 140 and not _is_rule(s)
    ]
    if len(small) >= 2:
        found.add("icon-set")
    marks = [s for s in drawn if s.kind not in {"image", "use"} and not _is_rule(s)]
    holders = [s for s in marks if s.kind == "rect" and _holds_text(s, lines) and not _is_segment(s, marks)]
    marks = [s for s in marks if s not in holders]
    slanted = [s for s in drawn if s.kind == "line" and s.width >= 24 and s.height >= 24]
    if len(marks) + len(slanted) >= 2:
        found.update({"chart", "diagram"})
    elif len(holders) >= 3 and len(marks) + len(slanted) + sum(s.kind in {"line", "path"} for s in drawn) >= 2:
        found.add("diagram")  # boxes joined by connectors
    if any(child.get("id") and dl._DIAGRAM_ID_RE.match(child.get("id") or "") and sum(
        1 for node in child.iter() if node.get("marker-end")
    ) for child in root):
        found.add("diagram")  # rows joined only by thin arrows, as in a before/after diagram
    if _table_grid(lines):
        found.add("table")
    display_area = sum(
        (line.right - line.left) * (line.bottom - line.top) for line in lines if line.size >= TYPE_ART_DISPLAY_PX
    )
    if (
        any(line.size >= TYPE_ART_MIN_PX for line in lines)
        or display_area >= TYPE_ART_MIN_CANVAS_RATIO * canvas_w * canvas_h
    ):
        found.add("type-art")
    for child in root:  # type_kit.py: a punctuation mark is decoration, yet it is the picture
        if re.fullmatch(r"(?:.+-)?type(?:-art)?", child.get("id") or "") and any(
            (dl._number(node.get("font-size")) or 0.0) >= TYPE_ART_MIN_PX for node in child.iter()
        ):
            found.add("type-art")
    return found


NON_TEXT_VISUALS = frozenset({"chart", "diagram", "image", "icon-set"})


# These styles replace generic icons with numerals, rules and charts (see their style DNA).
ICON_FREE_STYLES = ("editorial-magazine", "swiss-data")


def suggest_carriers(units: list[dict[str, Any]], style: dict[str, Any] | None = None) -> list[tuple[str, str]]:
    """Up to two (carrier, form) suggestions for the units of one page, most important unit first."""
    order = {"core": 0, "support": 1, "detail": 2}
    out: list[tuple[str, str]] = []
    icon_free = str((style or {}).get("preset", "")) in ICON_FREE_STYLES
    for unit in sorted(units, key=lambda u: order.get(str(u.get("weight")), 1)):
        for carrier, form in SHAPE_CARRIERS.get(str(unit.get("shape")), ()):
            if (carrier == "chart" and not unit.get("numbers")) or (carrier == "icon-set" and icon_free):
                continue
            if carrier not in {c for c, _ in out}:
                out.append((carrier, form))
    return out[:2]


# ---------------------------------------------------------------- layout repeat

GRID_COLUMNS, GRID_ROWS = 32, 18
Block = tuple[float, float, float, float]


@dataclass(frozen=True)
class LayoutSignature:
    blocks: tuple[Block, ...]  # ink box of every direct group, in canvas fractions
    cells: dict[tuple[int, int], frozenset[str]]  # coarse raster: what sits in each cell
    visual: frozenset[str]


def _bounds(parts: list[Any]) -> tuple[float, float, float, float]:
    return (
        min(p.left for p in parts),
        min(p.top for p in parts),
        max(p.right for p in parts),
        max(p.bottom for p in parts),
    )


def layout_signature(root: ET.Element) -> LayoutSignature:
    canvas_w, canvas_h = dl._canvas_size(root)
    blocks: list[Block] = []
    for child in root:
        if dl._local_name(child.tag) != "g":
            continue
        wrapper = ET.Element("svg", dict(root.attrib))
        wrapper.append(child)
        parts: list[Any] = [*text_lines(wrapper), *shapes(wrapper)]
        if parts:
            left, top, right, bottom = _bounds(parts)
            blocks.append((left / canvas_w, top / canvas_h, right / canvas_w, bottom / canvas_h))

    cells: dict[tuple[int, int], set[str]] = {}
    items: list[tuple[str, Any]] = [("large" if t.size >= 40 else "small", t) for t in text_lines(root)]
    items += [("shape", s) for s in shapes(root) if not _is_rule(s)]
    for kind, part in items:
        for col in range(
            max(0, int(part.left / canvas_w * GRID_COLUMNS)),
            min(GRID_COLUMNS - 1, int(part.right / canvas_w * GRID_COLUMNS)) + 1,
        ):
            for row in range(
                max(0, int(part.top / canvas_h * GRID_ROWS)),
                min(GRID_ROWS - 1, int(part.bottom / canvas_h * GRID_ROWS)) + 1,
            ):
                cells.setdefault((col, row), set()).add(kind)
    return LayoutSignature(
        tuple(blocks),
        {cell: frozenset(kinds) for cell, kinds in cells.items()},
        frozenset(detect_visuals(root) & NON_TEXT_VISUALS),
    )


def _iou(a: Block, b: Block) -> float:
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _block_similarity(a: tuple[Block, ...], b: tuple[Block, ...]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    remaining = list(b)
    score = weight = 0.0
    for block in sorted(a, key=lambda r: -(r[2] - r[0]) * (r[3] - r[1])):
        best = max(remaining, key=lambda other: _iou(block, other))
        remaining.remove(best)
        area = max(0.01, (block[2] - block[0]) * (block[3] - block[1]))
        score += _iou(block, best) * area
        weight += area
    return score / weight


def _cell_coverage(
    a: dict[tuple[int, int], frozenset[str]], b: dict[tuple[int, int], frozenset[str]]
) -> float:
    """Share of a's cells that find the same kind of content in b, one cell of slack allowed."""
    if not a:
        return 0.0
    total = 0.0
    for (col, row), kinds in a.items():
        near: set[str] = set()
        for dc in (-1, 0, 1):
            for dr in (-1, 0, 1):
                near |= b.get((col + dc, row + dr), frozenset())
        total += len(kinds & near) / len(kinds)
    return total / len(a)


def layout_similarity(a: LayoutSignature, b: LayoutSignature) -> float:
    """0-1. Both the main blocks and what fills them must coincide: blocks alone confuse any
    two "title + body" pages, the raster alone confuses any two left-aligned pages."""
    if a.visual != b.visual:
        return 0.0
    return min(
        _block_similarity(a.blocks, b.blocks),
        _cell_coverage(a.cells, b.cells),
        _cell_coverage(b.cells, a.cells),
    )


# ---------------------------------------------------------------- spacing


def _gap(a: Any, b: Any) -> tuple[float, float]:
    """(horizontal, vertical) distance between two boxes; negative = overlap on that axis."""
    return max(a.left, b.left) - min(a.right, b.right), max(a.top, b.top) - min(a.bottom, b.bottom)


def _same_baseline(a: TextLine, b: TextLine) -> bool:
    return abs(a.baseline - b.baseline) <= 0.12 * max(a.size, b.size)


def crowded_pairs(
    root: ET.Element, *, label_ratio: float, display_ratio: float, display_px: float
) -> list[dict[str, Any]]:
    """Elements that nearly touch.

    * stacked texts of different sizes: gap below ``label_ratio`` x the smaller size;
    * a display-size text (>= ``display_px``) beside another text or a drawn shape: gap below
      ``display_ratio`` x the display size. A unit on the same baseline is meant to be close.
    """
    lines = text_lines(root)
    out: list[dict[str, Any]] = []

    def report(a: str, b: str, gap: float, needed: float) -> None:
        out.append({"a": a[:24], "b": b[:24], "gap_px": round(gap), "min_px": math.ceil(needed)})

    for index, first in enumerate(lines):
        for second in lines[index + 1:]:
            if first.block == second.block:
                continue
            small, large = sorted((first, second), key=lambda t: t.size)
            gap_x, gap_y = _gap(first, second)
            if gap_x < 0 and small.size < 0.9 * large.size:
                upper = min(first, second, key=lambda t: t.baseline)
                if re.search(r"[gjpqy]", upper.text) and not dl._CJK_RE.search(upper.text):
                    gap_y += 0.20 * upper.size  # a lone descender does not make a line look tight
                if gap_y < label_ratio * small.size:
                    report(first.text, second.text, gap_y, label_ratio * small.size)
            elif (
                gap_y < 0 <= gap_x
                and large.size >= display_px
                and not _same_baseline(first, second)
                and gap_x < display_ratio * large.size
            ):
                report(first.text, second.text, gap_x, display_ratio * large.size)
    for line in lines:
        if line.size < display_px:
            continue
        gaps = [
            gap_x
            for shape in shapes(root)
            if not shape.decorative and (not _is_rule(shape) or shape.height > shape.width)
            for gap_x, gap_y in [_gap(shape, line)]
            if gap_y < 0 <= gap_x < display_ratio * line.size
        ]
        if gaps:
            report(line.text, "旁边的图形", min(gaps), display_ratio * line.size)
    return out


_BARE_NUMBER_RE = re.compile(r"[+\-−]?\d[\d,.]*")


def detached_units(root: ET.Element, *, max_gap_ratio: float, min_number_px: float) -> list[dict[str, Any]]:
    """Units (a short text on the number's baseline, same group) drawn too far from the number."""
    lines = text_lines(root)
    out: list[dict[str, Any]] = []
    for number in lines:
        if number.size < min_number_px or not _BARE_NUMBER_RE.fullmatch(number.text):
            continue
        if re.fullmatch(r"0\d", number.text):
            continue  # list index, not a quantity
        followers = [
            line
            for line in lines
            if line.group == number.group
            and line.block != number.block
            and line.left > number.left
            and line.size < number.size
            and _same_baseline(number, line)
        ]
        if not followers:
            continue
        unit = min(followers, key=lambda t: t.left)
        gap = unit.left - number.right
        if len(unit.text) <= 6 and not re.search(r"\d", unit.text) and gap > max_gap_ratio * unit.size:
            out.append(
                {
                    "number": number.text,
                    "unit": unit.text,
                    "gap_px": round(gap),
                    "max_px": round(max_gap_ratio * unit.size),
                }
            )
    return out
