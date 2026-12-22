#!/usr/bin/env python3
"""Diagram toolkit (M13 PR J): node JSON + style.json -> one SVG diagram.

The model decides which relation to show and which node matters; this script computes positions,
connectors, arrows and line breaks, and refuses a layout in which anything touches.

    diagram_kit.py render data.json --style style.json                       # print the group(s)
    diagram_kit.py render data.json --style style.json --into svg_output/03_x.svg
    diagram_kit.py specimens --out DIR                                        # 6 pages per flagship style

Data JSON::

    {"type": "process", "id": "launch-diagram", "box": [64, 192, 1152, 392], "focus": "试点",
     "nodes": [{"name": "调研", "note": "访谈 12 家门店"}, {"name": "试点"}, {"name": "推广"}]}

Every type takes 3-6 ``nodes``. ``cycle`` may add ``center``; ``hub`` needs ``center`` and may set
``flow`` ("in" / "out"); ``hierarchy`` needs ``root`` and nodes may name a ``parent``; ``quadrant``
needs ``x_axis`` / ``y_axis`` [low, high] and node ``x`` / ``y`` in 0-1, and may add ``quadrants``
[top-left, top-right, bottom-left, bottom-right]; ``before-after`` needs ``before`` / ``after``
column titles and nodes with ``before`` / ``after``. See references/diagrams.md.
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
from typing import Any, Callable, Iterable, Iterator
from xml.sax.saxutils import escape, quoteattr

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import chart_kit  # noqa: E402
import page_visuals  # noqa: E402
from chart_kit import FLAGSHIPS, PRESET_DIR, Theme, _n, build_theme  # noqa: E402
from content_analyze import suggest_linebreaks  # noqa: E402

NAME, NOTE, SMALL = 26.0, 22.0, 20.0
LEADING = 1.35
SCALES = (1.3, 1.2, 1.1, 1.0)  # the largest that fits wins; text never goes below the sizes above
MIN_NODES, MAX_NODES = 3, 6

Box = tuple[float, float, float, float]  # left, top, right, bottom
Point = tuple[float, float]


class DiagramError(ValueError):
    """The content cannot be drawn legibly as this diagram; the message says what to change."""


# ---------------------------------------------------------------- look


@dataclass(frozen=True)
class Look:
    """How a node and a connector look in one style (style DNA: no cards anywhere)."""

    marker: str = "circle"  # circle | square | ring | numeral
    centered: bool = False  # text centred under its marker, or left-aligned with it
    two_digits: bool = False
    link_width: float = 2.0


LOOKS = {
    "keynote-apple": Look("circle", centered=True),
    "editorial-magazine": Look("numeral", two_digits=True, link_width=1.5),
    "swiss-data": Look("square", two_digits=True),
    "cn-launch-stage": Look("ring", centered=True, link_width=2.5),
}


# ---------------------------------------------------------------- sheet


@dataclass(frozen=True)
class Node:
    name: str
    note: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Sheet:
    """What is drawn, plus the boxes needed to prove that nothing touches."""

    id: str
    box: Box
    theme: Theme
    look: Look
    scale: float
    nodes: list[Node]
    focus: str
    raw: dict[str, Any]
    name_font: str = ""  # the style's heading font: serif in a serif style
    parts: list[str] = field(default_factory=list)
    pieces: list[tuple[str, Box, list[str]]] = field(default_factory=list)
    texts: list[tuple[Box, str]] = field(default_factory=list)
    solids: list[tuple[Box, str]] = field(default_factory=list)
    links: list[list[Point]] = field(default_factory=list)
    arrows: dict[str, str] = field(default_factory=dict)  # stroke -> marker id

    # -- text
    def width(self, text: str, size: float, *, bold: bool = False, number: bool = False) -> float:
        serif = number and self.theme.number_serif
        return (1.1 if serif else 1.04) * page_visuals.text_width(text, size, serif=serif, bold=bold)

    def wrap(self, text: str, size: float, width: float, max_lines: int, *, bold: bool = False) -> list[str]:
        """Break at a natural place; the fewest lines that fit."""
        if not text:
            return []
        for lines in range(1, max_lines + 1):
            found = suggest_linebreaks(text, 1000 if lines == 1 else width / size, lines=lines, top=12)
            for option in found:
                if max(self.width(line, size, bold=bold) for line in option["lines"]) <= width:
                    return option["lines"]
        fits = int(width * max_lines / size / 1.04)
        raise DiagramError(f"「{text}」太长：这里最多约 {fits} 个汉字、{max_lines} 行；请改短、减少节点或加大 box")

    def text(
        self, x: float, top: float, lines: list[str], size: float, *, fill: str | None = None, weight: int = 400,
        anchor: str = "start", number: bool = False, opaque: bool = True, font: str = "",
    ) -> float:
        """One editable text box; returns its bottom."""
        if not lines:
            return top
        step = size * LEADING
        font = font or (self.theme.number_font if number else self.theme.body_font)
        extra = f' text-anchor="{anchor}"' if anchor != "start" else ""
        body = escape(lines[0]) + "".join(f'<tspan x="{_n(x)}" dy="{_n(step)}">{escape(l)}</tspan>' for l in lines[1:])
        self.parts.append(
            f'<text x="{_n(x)}" y="{_n(top + 0.98 * size)}" font-family={quoteattr(font)} font-size="{_n(size)}" '
            f'font-weight="{weight}" fill="{fill or self.theme.text}"{extra}>{body}</text>'
        )
        if opaque:
            for index, line in enumerate(lines):
                w = self.width(line, size, bold=weight >= 600, number=number)
                left = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
                y = top + index * step
                self.texts.append(((left, y + 0.1 * size, left + w, y + 1.1 * size), line))
        return top + len(lines) * step

    def label(self, x: float, top: float, name: list[str], note: list[str], *, focus: bool, anchor: str = "start") -> float:
        """Name and note of a node; returns the bottom."""
        bottom = self.text(x, top, name, self.name_size, weight=700, anchor=anchor, font=self.name_font,
                           fill=self.theme.accent if focus else self.theme.text)
        return self.text(x, bottom + 2, note, self.note_size, anchor=anchor, fill=self.theme.muted) if note else bottom

    def label_height(self, name: list[str], note: list[str]) -> float:
        return LEADING * (len(name) * self.name_size + len(note) * self.note_size) + (2 if note else 0)

    @property
    def name_size(self) -> float:
        return round(NAME * self.scale)

    @property
    def note_size(self) -> float:
        return round(NOTE * min(self.scale, 1.1))

    def is_focus(self, node: Node) -> bool:
        return bool(self.focus) and node.name == self.focus

    # -- shapes
    def solid(self, box: Box, name: str) -> None:
        self.solids.append((box, name))

    def dot(self, x: float, y: float, r: float, fill: str, name: str) -> None:
        self.solid((x - r, y - r, x + r, y + r), name)
        self.parts.append(f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}" fill="{fill}"/>')

    def marker(self, x: float, y: float, r: float, number: int, name: str, focus: bool) -> None:
        """The numbered node of an ordered diagram."""
        t, kind = self.theme, self.look.marker
        self.solid((x - r, y - r, x + r, y + r), name)
        fill = t.accent if focus else {"circle": t.rule, "square": t.text, "ring": t.bg}.get(kind, t.context)
        if kind == "square":
            self.parts.append(f'<rect x="{_n(x - r)}" y="{_n(y - r)}" width="{_n(2 * r)}" height="{_n(2 * r)}" fill="{fill}"/>')
        elif kind != "numeral":
            edge = f' stroke="{t.context_line}" stroke-width="2"' if kind == "ring" and not focus else ""
            self.parts.append(f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}" fill="{fill}"{edge}/>')
        label = f"{number:02d}" if self.look.two_digits else str(number)
        if kind == "numeral":
            size, ink = 1.7 * r, t.accent if focus else t.text
        else:
            size = max(18.0, 0.95 * r)
            ink = max((t.bg, t.text), key=lambda color: chart_kit.contrast(color, fill))
        size = round(size)
        self.text(x, y - 0.63 * size, [label], size, fill=ink, weight=600, anchor="middle", number=True, opaque=False)

    def link(self, points: list[Point], *, focus: bool = False, arrow: bool = True, arc: float = 0.0) -> None:
        """Straight or elbow connector; with `arc` (a radius) a clockwise circular one."""
        stroke = self.theme.accent if focus else self.theme.context_line
        if arc:
            (x1, y1), (x2, y2) = points[0], points[-1]
            path = f"M {_n(x1)} {_n(y1)} A {_n(arc)} {_n(arc)} 0 0 1 {_n(x2)} {_n(y2)}"
        else:
            path = " ".join(f"{'M' if i == 0 else 'L'} {_n(x)} {_n(y)}" for i, (x, y) in enumerate(points))
        end = ""
        if arrow:
            name = self.arrows.setdefault(stroke, f"{self.id}-arrow{'-focus' if focus else ''}")
            end = f' marker-end="url(#{name})"'
        width = self.look.link_width + (1 if focus and self.look.link_width >= 2 else 0)
        if len(points) == 2 and not arc:
            (x1, y1), (x2, y2) = points
            shape = f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}"'
        else:
            shape = f'<path d="{path}" fill="none"'
        self.parts.append(f'{shape} stroke="{stroke}" stroke-width="{_n(width)}"{end}/>')
        self.links.append(points)

    def rule(self, x1: float, y1: float, x2: float, y2: float, stroke: str, width: float) -> None:
        self.parts.append(
            f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" stroke="{stroke}" stroke-width="{_n(width)}"/>'
        )

    @contextmanager
    def piece(self, name: str, zone: Box, *, focus: bool = False) -> Iterator[None]:
        """Draw what follows as its own root group, so it can enter on its own."""
        frame, self.parts = self.parts, []
        try:
            yield
            self.pieces.append((f"{self.id}-{name}{'-focus' if focus else ''}", zone, self.parts))
        finally:
            self.parts = frame

    # -- proof
    def check(self) -> None:
        left, top, right, bottom = self.box
        for (l, t, r, b), name in [*self.texts, *self.solids]:
            if l < left - 1 or t < top - 1 or r > right + 1 or b > bottom + 1:
                raise DiagramError(f"「{name}」超出 box；请改短文字、减少节点或加大 box")
        items = [(box, name, True) for box, name in self.texts] + [(box, name, False) for box, name in self.solids]
        for i, (a, name_a, text_a) in enumerate(items):
            for b, name_b, text_b in items[i + 1:]:
                gap = 0.0 if text_a and text_b else 5.0
                if a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap:
                    raise DiagramError(f"「{name_a}」和「{name_b}」挤在一起；请改短文字、减少节点或加大 box")
        for points in self.links:
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                steps = max(1, int(math.hypot(x2 - x1, y2 - y1) // 4))
                for k in range(steps + 1):
                    px, py = x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps
                    for (l, t, r, b), name in self.texts:
                        if l - 4 < px < r + 4 and t - 2 < py < b + 2:
                            raise DiagramError(f"连线穿过「{name}」；请改短文字、减少节点或加大 box")


def _first_fit(sheet: Sheet, options: Iterable[Any], draw: Callable[[Any], None]) -> None:
    """Keep the first option that passes the check."""
    error: DiagramError | None = None
    for option in options:
        state = {name: list(getattr(sheet, name)) for name in ("parts", "pieces", "texts", "solids", "links")}
        arrows = dict(sheet.arrows)
        try:
            draw(option)
            sheet.check()
            return
        except DiagramError as exc:
            error = error or exc
            sheet.arrows = arrows
            for name, value in state.items():
                setattr(sheet, name, value)
    raise error or DiagramError("no layout fits this box")


def _title(s: Sheet) -> Box:
    """Draw the optional title; return what is left of the box."""
    left, top, right, bottom = s.box
    title = str(s.raw.get("title") or "")
    if title:
        s.text(left, top, s.wrap(title, NOTE, right - left, 1, bold=True), NOTE, weight=600, fill=s.theme.muted)
        top += 48
    return left, top, right, bottom


# ---------------------------------------------------------------- diagrams


def draw_process(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    col = (right - left) / len(s.nodes)
    gutter, r = 32.0, 32 * s.scale
    names = [s.wrap(n.name, s.name_size, col - gutter, 2, bold=True) for n in s.nodes]
    notes = [s.wrap(n.note, s.note_size, col - gutter, 4) for n in s.nodes]
    name_h = max(map(len, names)) * s.name_size * LEADING
    text_h = name_h + max(map(len, notes)) * s.note_size * LEADING + 6
    grow = 1.2  # the focus marker
    drop = 32 * s.scale
    height = 2 * grow * r + drop + text_h
    if height > bottom - top:
        raise DiagramError("流程的文字太高；请改短说明或加大 box")
    spare = bottom - top - height
    drop += min(0.3 * spare, 36.0)
    y = top + 0.3 * spare + grow * r
    text_top = y + grow * r + drop
    radii = [r * (grow if s.is_focus(n) else 1) for n in s.nodes]
    xs = [left + col * i + (col / 2 if s.look.centered else radii[i]) for i in range(len(s.nodes))]
    for i, node in enumerate(s.nodes):
        s.marker(xs[i], y, radii[i], i + 1, node.name, s.is_focus(node))
        if i:
            s.link([(xs[i - 1] + radii[i - 1] + 16, y), (xs[i] - radii[i] - 16, y)])
    for i, node in enumerate(s.nodes):
        x, anchor = (xs[i], "middle") if s.look.centered else (left + col * i, "start")
        focus = s.is_focus(node)
        with s.piece(f"n{i + 1}", (left + col * i, text_top - 6, left + col * (i + 1), text_top + text_h), focus=focus):
            s.text(x, text_top, names[i], s.name_size, weight=700, anchor=anchor, font=s.name_font,
                   fill=s.theme.accent if focus else s.theme.text)
            s.text(x, text_top + name_h + 6, notes[i], s.note_size, anchor=anchor, fill=s.theme.muted)


_START = {3: -60.0, 4: -45.0, 5: -72.0, 6: -60.0}  # no node straight above or below: labels go beside


def _side_label(s: Sheet, node: Node, angle: float, edge: Callable[[float, float], float], at: Point) -> None:
    """Name and note beside a node on a ring; `edge(y1, y2)` is how far the ring reaches there."""
    side = 1 if math.cos(angle) > 0 else -1
    middle = (s.box[0] + s.box[2]) / 2
    limit = min(340 * s.scale, (s.box[2] - s.box[0]) / 2 - abs(at[0] - middle) - 40)
    if limit < 120:
        raise DiagramError("环形图两侧没有地方写字；请加宽 box")
    name = s.wrap(node.name, s.name_size, limit, 2, bold=True)
    note = s.wrap(node.note, s.note_size, limit, 3)
    height = s.label_height(name, note)
    top = at[1] + math.sin(angle) * (height / 2 - 0.5 * s.name_size) - height / 2
    top = min(max(top, s.box[1]), s.box[3] - height)
    x = middle + side * (edge(top, top + height) + 20)
    s.label(x, top, name, note, focus=s.is_focus(node), anchor="start" if side > 0 else "end")


def draw_cycle(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    cx, cy, count = (left + right) / 2, (top + bottom) / 2, len(s.nodes)
    angles = [math.radians(_START[count] + 360 / count * i) for i in range(count)]
    r = 24 * s.scale

    def draw(radius: float) -> None:
        def reach(marker_r: float, at: Point) -> Callable[[float, float], float]:
            def edge(y1: float, y2: float) -> float:
                near = max(0.0, y1 - cy, cy - y2)
                ring = math.sqrt(max(0.0, radius ** 2 - near ** 2))
                beside = abs(at[0] - cx) + marker_r if y1 < at[1] + marker_r and y2 > at[1] - marker_r else 0.0
                return max(ring, beside)
            return edge

        radii = [r * (1.2 if s.is_focus(n) else 1) for n in s.nodes]
        for i, node in enumerate(s.nodes):
            after = (i + 1) % count
            start = angles[i] + (radii[i] + 12) / radius
            end = angles[i] + math.radians(360 / count) - (radii[after] + 12) / radius
            if (end - start) * radius < 24:
                raise DiagramError("环太小，放不下箭头；请减少节点或加高 box")
            sweep = [start + (end - start) * k / 12 for k in range(13)]
            s.link([(cx + radius * math.cos(a), cy + radius * math.sin(a)) for a in sweep], arc=radius)
        for i, node in enumerate(s.nodes):
            at = (cx + radius * math.cos(angles[i]), cy + radius * math.sin(angles[i]))
            s.marker(*at, radii[i], i + 1, node.name, s.is_focus(node))
            _side_label(s, node, angles[i], reach(radii[i], at), at)
        center = str(s.raw.get("center") or "")
        if center:
            lines = s.wrap(center, s.name_size, 1.25 * radius, 3, bold=True)
            s.text(cx, cy - len(lines) * s.name_size * LEADING / 2, lines, s.name_size, weight=700, anchor="middle", font=s.name_font)

    biggest = min((bottom - top) / 2 - r, (right - left) / 4)
    _first_fit(s, [biggest - 10 * k for k in range(9) if biggest - 10 * k >= 90], draw)


def draw_hub(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    center = str(s.raw.get("center") or "")
    if not center:
        raise DiagramError("hub 需要 `center`（中心写什么）")
    flow = str(s.raw.get("flow") or "")
    if flow not in {"", "in", "out"}:
        raise DiagramError("flow 只能是 in 或 out")
    cx, cy, count, t = (left + right) / 2, (top + bottom) / 2, len(s.nodes), s.theme
    angles = [math.radians(_START[count] + 360 / count * i) for i in range(count)]
    core = 74 * s.scale
    lines = s.wrap(center, s.name_size, 1.55 * core, 2, bold=True)

    def draw(tall: float) -> None:
        wide = min(1.75 * tall, 0.27 * (right - left))
        if s.look.marker == "square":
            s.parts.append(f'<rect x="{_n(cx - core)}" y="{_n(cy - core)}" width="{_n(2 * core)}" height="{_n(2 * core)}" fill="{t.text}"/>')
            ink = t.bg
        else:
            paint = {"circle": f'fill="{t.text}"', "ring": f'fill="{chart_kit._mix(t.bg, t.context, 0.45)}" stroke="{t.context_line}" stroke-width="2"'}
            style = paint.get(s.look.marker, f'fill="none" stroke="{t.text}" stroke-width="1.5"')
            s.parts.append(f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(core)}" {style}/>')
            ink = t.bg if s.look.marker == "circle" else t.text
        s.text(cx, cy - len(lines) * s.name_size * LEADING / 2, lines, s.name_size, weight=700, anchor="middle",
               fill=ink, opaque=False, font=s.name_font)
        for node, angle in zip(s.nodes, angles):
            focus = s.is_focus(node)
            at = (cx + wide * math.cos(angle), cy + tall * math.sin(angle))
            distance = math.hypot(at[0] - cx, at[1] - cy)
            ux, uy = (at[0] - cx) / distance, (at[1] - cy) / distance
            out = core / max(abs(ux), abs(uy)) if s.look.marker == "square" else core
            r = 13.0 if focus else 9.0
            if distance - out - r < 44:
                raise DiagramError("中心和分支离得太近；请减少节点或加大 box")
            gap = 10.0
            ends = [(cx + ux * (out + gap), cy + uy * (out + gap)), (at[0] - ux * (r + gap), at[1] - uy * (r + gap))]
            s.link(ends[::-1] if flow == "in" else ends, focus=focus, arrow=bool(flow))
            s.dot(*at, r, t.accent if focus else t.context_line, node.name)
            _side_label(s, node, angle, lambda _a, _b, x=abs(at[0] - cx) + r: x, at)

    biggest = (bottom - top) / 2 - 14
    _first_fit(s, [biggest - 10 * k for k in range(10) if biggest - 10 * k >= 80], draw)


def draw_hierarchy(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    root = Node(str(s.raw.get("root") or ""))
    if not root.name:
        raise DiagramError("hierarchy 需要 `root`（最上层写什么）")
    names = {n.name for n in s.nodes}
    children: dict[str, list[Node]] = {root.name: []}
    for node in s.nodes:
        parent = str(node.raw.get("parent") or root.name)
        if parent != root.name and parent not in names:
            raise DiagramError(f"「{node.name}」的 parent「{parent}」不存在")
        children.setdefault(parent, []).append(node)
    levels = [[root], children[root.name]]
    levels.append([kid for node in levels[1] for kid in children.get(node.name, [])])
    if len(levels[1]) + len(levels[2]) != len(s.nodes):
        raise DiagramError("层级图最多 3 层（含最上层），且不能互为上级")
    if len(levels[1]) < 2:
        raise DiagramError("最上层至少要有 2 个下级")
    levels = [level for level in levels if level]

    big = round(s.name_size * 1.25)
    room = right - left
    caps = [0.26 * room, (0.3 if len(levels) == 3 else 0.55) * room, 0.34 * room]
    text: dict[str, tuple[list[str], list[str]]] = {root.name: (s.wrap(root.name, big, caps[0], 3, bold=True), [])}
    for level, cap in zip(levels[1:], caps[1:]):
        for node in level:
            text[node.name] = (s.wrap(node.name, s.name_size, cap, 1, bold=True), s.wrap(node.note, s.note_size, cap, 2))

    def extent(node: Node) -> float:
        name, note = text[node.name]
        return max([s.width(l, big if node is root else s.name_size, bold=True) for l in name]
                   + [s.width(l, s.note_size) for l in note])

    widths = [max(map(extent, level)) for level in levels]
    joint = min(170.0, (room - sum(widths)) / (len(levels) - 1))
    if joint < 72:
        raise DiagramError("层级图太宽；请改短说明或加宽 box")
    offset = left + ((room - sum(widths) - joint * (len(levels) - 1)) / 2 if s.look.centered else 0)
    xs = [offset + sum(widths[:i]) + joint * i for i in range(len(levels))]

    leaves = [kid for node in children[root.name] for kid in (children.get(node.name) or [node])]
    heights = [s.label_height(*text[node.name]) for node in leaves]
    row = min((bottom - top) / len(leaves), max(heights) + 46 * s.scale)
    if row < max(heights) + 8:
        raise DiagramError("层级图太高；最下一层超过 5 项时请去掉说明，或加大 box")
    first = (top + bottom) / 2 - row * (len(leaves) - 1) / 2
    ys = {node.name: first + row * i for i, node in enumerate(leaves)}
    for parent in [*levels[1], root]:
        kids = children.get(parent.name)
        if kids:
            ys[parent.name] = (ys[kids[0].name] + ys[kids[-1].name]) / 2

    focus_path = {s.focus} if s.focus else set()
    for parent, kids in children.items():
        if s.focus in {k.name for k in kids}:
            focus_path.add(parent)
    links = []
    for depth, level in enumerate(levels[:-1]):
        for parent in level:
            kids = children.get(parent.name) or []
            for kid in kids:
                x1 = xs[depth] + extent(parent) + 16
                x2, y1, y2 = xs[depth + 1] - 16, ys[parent.name], ys[kid.name]
                bend = xs[depth + 1] - joint / 2
                straight = abs(y1 - y2) < 1
                points = [(x1, y1), (x2, y1)] if straight else [(x1, y1), (bend, y1), (bend, y2), (x2, y2)]
                links.append((kid.name in focus_path, points))
    for focus, points in sorted(links, key=lambda item: item[0]):
        s.link(points, focus=focus, arrow=False)
    for depth, level in enumerate(levels):
        for node in level:
            name, note = text[node.name]
            if node is root:
                s.text(xs[0], ys[root.name] - len(name) * big * LEADING / 2, name, big, weight=700, font=s.name_font)
            else:
                s.label(xs[depth], ys[node.name] - s.label_height(name, note) / 2, name, note, focus=s.is_focus(node))


def draw_quadrant(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    axes = [s.raw.get(key) or [] for key in ("x_axis", "y_axis")]
    if any(len(a) != 2 or not all(str(v).strip() for v in a) for a in axes):
        raise DiagramError("quadrant 需要 `x_axis` 和 `y_axis`，各写 [低的一端, 高的一端]")
    corners = [str(q) for q in s.raw.get("quadrants") or []]
    if corners and len(corners) != 4:
        raise DiagramError("quadrants 要写 4 个：左上、右上、左下、右下")
    spots = []
    for node in s.nodes:
        try:
            x, y = float(node.raw["x"]), float(node.raw["y"])
        except (KeyError, TypeError, ValueError):
            raise DiagramError(f"「{node.name}」缺少 x / y（0 到 1）") from None
        if not (0 <= x <= 1 and 0 <= y <= 1):
            raise DiagramError(f"「{node.name}」的 x / y 要在 0 到 1 之间")
        if min(abs(x - 0.5), abs(y - 0.5)) < 0.04:
            raise DiagramError(f"「{node.name}」正好压在分界线上；请判断它属于哪一格")
        spots.append((x, y))
    t, mx, my = s.theme, (left + right) / 2, (top + bottom) / 2
    inset = 26.0
    points = [(left + inset + x * (right - left - 2 * inset), bottom - inset - y * (bottom - top - 2 * inset)) for x, y in spots]
    focus = next((i for i, n in enumerate(s.nodes) if s.is_focus(n)), None)

    def draw(option: tuple[bool, bool]) -> None:
        below, beside = option  # which side of its axis each axis label takes
        if focus is not None:
            fx, fy = points[focus]
            x0, y0 = (mx if fx > mx else left), (my if fy > my else top)
            tint = chart_kit._mix(t.bg, t.accent, 0.07)
            s.parts.append(f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(mx - left)}" height="{_n(my - top)}" fill="{tint}"/>')
        axis = t.baseline if chart_kit.contrast(t.baseline, t.bg) >= 3 else t.context_line
        s.rule(left, my, right, my, axis, 1.5)
        s.rule(mx, top, mx, bottom, axis, 1.5)
        low, high = axes[0]
        y = my + 8 if below else my - 8 - SMALL * LEADING
        s.text(left + 10, y, [str(low)], SMALL, fill=t.muted)
        s.text(right - 10, y, [str(high)], SMALL, fill=t.muted, anchor="end")
        low, high = axes[1]
        x, anchor = (mx + 12, "start") if beside else (mx - 12, "end")
        s.text(x, top + 4, [str(high)], SMALL, fill=t.muted, anchor=anchor)
        s.text(x, bottom - 4 - SMALL * LEADING, [str(low)], SMALL, fill=t.muted, anchor=anchor)
        for index, corner in enumerate(corners):
            x, anchor = (right - 14, "end") if index % 2 else (left + 14, "start")
            y = top + 10 if index < 2 else bottom - 10 - s.note_size * LEADING
            s.text(x, y, [corner], s.note_size, weight=600, fill=t.muted, anchor=anchor)
        for i, node in enumerate(s.nodes):
            on = i == focus
            s.dot(*points[i], 13 if on else 9, t.accent if on else t.context_line, node.name)
        s.check()
        labels = [(s.wrap(n.name, s.name_size, 300, 1, bold=True), s.wrap(n.note, s.note_size, 300, 2)) for n in s.nodes]

        def place(i: int) -> bool:
            if i == len(s.nodes):
                return True
            (px, py), (name, note) = points[i], labels[i]
            h, r = s.label_height(name, note), 13 if i == focus else 9
            for x, y, anchor in ((px + r + 12, py - h / 2, "start"), (px - r - 12, py - h / 2, "end"),
                                 (px, py + r + 6, "middle"), (px, py - r - 6 - h, "middle")):
                before = len(s.parts), len(s.texts)
                s.label(x, y, name, note, focus=i == focus, anchor=anchor)
                spans = [b for b, _ in s.texts[before[1]:]]
                crosses = any(b[0] - 6 < mx < b[2] + 6 or b[1] - 4 < my < b[3] + 4 for b in spans)
                try:
                    if not crosses:
                        s.check()
                        if place(i + 1):
                            return True
                except DiagramError:
                    pass
                del s.parts[before[0]:], s.texts[before[1]:]
            return False

        if not place(0):
            raise DiagramError("定位图里有名称放不下；请改短名称或说明，或把靠得太近的点合并")

    _first_fit(s, [(True, True), (True, False), (False, True), (False, False)], draw)


def draw_before_after(s: Sheet) -> None:
    left, top, right, bottom = _title(s)
    heads = [str(s.raw.get(key) or "") for key in ("before", "after")]
    if not all(heads):
        raise DiagramError("before-after 需要 `before` 和 `after` 两个栏名")
    for node in s.nodes:
        if not node.raw.get("before") or not node.raw.get("after"):
            raise DiagramError(f"「{node.name}」缺少 before 或 after")
    room, arrow = right - left, 120.0
    name_w = min(0.24 * room, max(s.width(n.name, s.name_size, bold=True) for n in s.nodes) + 48)
    cell = (room - name_w - arrow) / 2
    x1, x2 = left + name_w, left + name_w + cell + arrow
    s.text(x1, top, [heads[0]], s.note_size, weight=600, fill=s.theme.muted)
    s.text(x2, top, [heads[1]], s.note_size, weight=600, fill=s.theme.text)
    head = s.note_size * LEADING + 12
    s.rule(left, top + head, right, top + head, s.theme.baseline, s.theme.baseline_width)
    row = min((bottom - top - head - 2) / len(s.nodes), 116 * s.scale)
    y = top + head + 2
    for i, node in enumerate(s.nodes):
        focus = s.is_focus(node)
        size = round(s.name_size * (1.2 if focus else 1))
        name = s.wrap(node.name, s.name_size, name_w - 24, 2, bold=True)
        old = s.wrap(str(node.raw["before"]), s.note_size, cell - 12, 2)
        new = s.wrap(str(node.raw["after"]), size, cell - 12, 2, bold=True)
        tallest = LEADING * max(len(name) * s.name_size, len(old) * s.note_size, len(new) * size)
        if tallest + 14 > row:
            raise DiagramError("前后对照的行太高；请改短文字、减少行或加大 box")
        middle = y + row / 2
        with s.piece(f"r{i + 1}", (left, y, right, y + row), focus=focus):
            s.text(left, middle - len(name) * s.name_size * LEADING / 2, name, s.name_size, weight=700, font=s.name_font)
            s.text(x1, middle - len(old) * s.note_size * LEADING / 2, old, s.note_size, fill=s.theme.muted)
            s.link([(x2 - arrow + 14, middle), (x2 - 30, middle)], focus=focus)
            s.text(x2, middle - len(new) * size * LEADING / 2, new, size, weight=700, font=s.name_font,
                   fill=s.theme.accent if focus else s.theme.text)
            if i < len(s.nodes) - 1:
                s.rule(left, y + row - 1, right, y + row - 1, s.theme.rule, 1)
        y += row


DIAGRAMS: dict[str, Callable[[Sheet], None]] = {
    "process": draw_process,
    "cycle": draw_cycle,
    "hierarchy": draw_hierarchy,
    "hub": draw_hub,
    "quadrant": draw_quadrant,
    "before-after": draw_before_after,
}


# ---------------------------------------------------------------- render


@dataclass(frozen=True)
class Diagram:
    svg: str
    scale: float
    warnings: list[str]
    sheet: Sheet


def heading_font(style: dict[str, Any], role: str = "heading") -> str:
    import engine  # noqa: PLC0415 - heavy, only for the font stacks

    stacks = engine.role_font_stacks(style)
    return stacks.get(role) or stacks.get("heading") or engine.canonical_font_stack(style, role="heading")


def _arrow_defs(sheet: Sheet) -> list[str]:
    if not sheet.arrows:
        return []
    head = 5 if sheet.look.link_width >= 2 else 7
    markers = "".join(
        f'<marker id="{name}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="{head}" markerHeight="{head}" orient="auto">'
        f'<path d="M 0 0 L 10 5 L 0 10 Z" fill="{stroke}"/></marker>'
        for stroke, name in sheet.arrows.items()
    )
    return [f"<defs>{markers}</defs>"]


def render(raw: dict[str, Any], style: dict[str, Any]) -> Diagram:
    kind = str(raw.get("type") or "")
    if kind not in DIAGRAMS:
        raise DiagramError(f"unknown diagram type {kind!r}; use one of {', '.join(DIAGRAMS)}")
    diagram_id = str(raw.get("id") or "diagram")
    if not re.fullmatch(r"diagram|[a-z][a-z0-9-]*-diagram", diagram_id):
        raise DiagramError(f"id {diagram_id!r} must be `diagram` or end in `-diagram` (lint and motion recognise it by that)")
    x, y, w, h = (float(v) for v in raw.get("box") or [64, 192, 1152, 392])
    if w < 480 or h < 200:
        raise DiagramError("box must be [x, y, width, height], at least 480 x 200")
    nodes = [Node(str(n.get("name") or "").strip(), str(n.get("note") or "").strip(), n) for n in raw.get("nodes") or []]
    if not MIN_NODES <= len(nodes) <= MAX_NODES:
        raise DiagramError(f"要 {MIN_NODES}–{MAX_NODES} 个节点，现在是 {len(nodes)} 个；太多就合并或拆页，太少就用文字画面")
    names = [n.name for n in nodes]
    if not all(names) or len(set(names)) != len(names):
        raise DiagramError("每个节点都要有名称，且不能重名")
    focus = str(raw.get("focus") or "")
    if focus and focus not in names:
        raise DiagramError(f"focus「{focus}」不在节点里（{'、'.join(names)}）")
    theme, look, name_font = build_theme(style), LOOKS.get(str(style.get("preset", "")), Look()), heading_font(style)

    error: DiagramError | None = None
    for scale in SCALES:
        sheet = Sheet(diagram_id, (x, y, x + w, y + h), theme, look, scale, nodes, focus, raw, name_font)
        try:
            DIAGRAMS[kind](sheet)
            sheet.check()
            break
        except DiagramError as exc:
            error = exc
    else:
        assert error is not None
        raise error
    warnings = [] if focus else ["no `focus`: every node looks equally important; name the one the headline is about"]
    frame_h = min([p[1][1] for p in sheet.pieces], default=y + h) - y
    groups = [(diagram_id, (x, y, w, frame_h), _arrow_defs(sheet) + sheet.parts)]
    groups += [(name, (l, t, r - l, b - t), parts) for name, (l, t, r, b), parts in sheet.pieces]
    svg = "\n  ".join(
        f'<g id="{name}" data-pptx-bounds="{" ".join(_n(v) for v in box)}">\n    ' + "\n    ".join(parts) + "\n  </g>"
        for name, box, parts in groups
    )
    return Diagram(svg, scale, warnings, sheet)


# ---------------------------------------------------------------- specimens

SPECIMENS: dict[str, tuple[str, dict[str, Any]]] = {
    "process": ("新品上市，成败在试点这一步", {"focus": "门店试点", "nodes": [
        {"name": "需求调研", "note": "访谈店长和老顾客，找出真实痛点"},
        {"name": "配方打样", "note": "三轮盲测，留下得分最高的一款"},
        {"name": "门店试点", "note": "先开两座城市，两周内看复购"},
        {"name": "全国推广", "note": "按城市分批铺开，供应链同步扩产"},
    ]}),
    "cycle": ("口碑越好，下一轮获客越便宜", {"focus": "主动推荐", "center": "增长循环", "nodes": [
        {"name": "首次体验", "note": "新客用低门槛套餐试用"},
        {"name": "形成习惯", "note": "每周提醒，保留连续记录"},
        {"name": "主动推荐", "note": "老用户把成果分享给同事"},
        {"name": "新客到来", "note": "带着信任而来，决策更快"},
    ]}),
    "hierarchy": ("交付变慢，根子在需求反复", {"focus": "需求反复", "root": "交付周期变长", "nodes": [
        {"name": "需求阶段"},
        {"name": "研发阶段"},
        {"name": "需求反复", "note": "评审后仍有大改", "parent": "需求阶段"},
        {"name": "口径不一", "note": "业务和产品各写一份", "parent": "需求阶段"},
        {"name": "联调排队", "note": "只有一套测试环境", "parent": "研发阶段"},
        {"name": "返工偏多", "note": "缺少自动化检查", "parent": "研发阶段"},
    ]}),
    "hub": ("所有渠道，最终都汇到同一份客户档案", {"focus": "门店", "center": "客户档案", "flow": "in", "nodes": [
        {"name": "门店", "note": "到店与购买记录"},
        {"name": "小程序", "note": "浏览与收藏"},
        {"name": "客服", "note": "咨询与投诉"},
        {"name": "社群", "note": "活动参与"},
        {"name": "售后", "note": "维修与退换"},
    ]}),
    "quadrant": ("先做自助退款：见效快，又不难做", {
        "focus": "自助退款", "x_axis": ["容易做", "很难做"], "y_axis": ["收益小", "收益大"],
        "quadrants": ["马上做", "排期做", "顺手做", "先不做"], "nodes": [
            {"name": "自助退款", "note": "客服量最大的一类", "x": 0.2, "y": 0.72},
            {"name": "智能排班", "x": 0.72, "y": 0.75},
            {"name": "页面换肤", "x": 0.25, "y": 0.27},
            {"name": "自建仓库", "x": 0.82, "y": 0.3},
        ]}),
    "before-after": ("换了流程，最大的变化是不用再等审批", {
        "focus": "审批", "before": "以前", "after": "现在", "nodes": [
            {"name": "提需求", "before": "群里口头说，常常漏掉", "after": "统一表单，自动编号"},
            {"name": "审批", "before": "逐级签字，平均要等几天", "after": "按金额分级，当天放行"},
            {"name": "验收", "before": "各看各的，标准不一", "after": "一张清单，共同打勾"},
        ]}),
}


def specimen_data(kind: str, style: dict[str, Any]) -> dict[str, Any]:
    margin = float(style["grid"]["margin_x"])
    return {**SPECIMENS[kind][1], "type": kind, "id": f"{kind}-diagram", "box": [margin, 192, 1280 - 2 * margin, 392]}


def specimen_page(kind: str, style: dict[str, Any]) -> str:
    diagram = render(specimen_data(kind, style), style)
    return chart_kit.sample_page(SPECIMENS[kind][0], diagram.svg, style, "虚构内容，仅用于展示示意图样式")


def write_specimens(out: Path) -> list[Path]:
    written = []
    for preset in FLAGSHIPS:
        style = json.loads((PRESET_DIR / f"{preset}.json").read_text(encoding="utf-8"))
        folder = out / preset
        (folder / "svg_output").mkdir(parents=True, exist_ok=True)
        (folder / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for number, kind in enumerate(SPECIMENS, 1):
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
    ren = commands.add_parser("render", help="Render a node JSON as one SVG diagram")
    ren.add_argument("data", type=Path)
    ren.add_argument("--style", type=Path, required=True)
    ren.add_argument("--into", type=Path, help="Slide SVG: replace the group with the same id, or add it before the footer")
    spe = commands.add_parser("specimens", help="Write 6 sample pages for each flagship style")
    spe.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            raw = _load(args.data)
            diagram = render(raw, _load(args.style))
            for warning in diagram.warnings:
                print(f"warning: {warning}", file=sys.stderr)
            if args.into:
                page = args.into.read_text(encoding="utf-8")
                args.into.write_text(chart_kit.insert_group(page, diagram.svg, diagram.sheet.id), encoding="utf-8")
                print(f"Diagram written into {args.into}")
            else:
                print(diagram.svg)
        else:
            print(f"{len(write_specimens(args.out))} specimen pages written to {args.out}")
    except (ValueError, OSError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
