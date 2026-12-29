"""A herbalist's cabinet: one drawer is one, the open ones are those in question, and what a scale holds weighs its number.

``drawer`` is one front with its label and brass ring, ``pulled`` the same drawer drawn out towards us with herbs inside.
``wall`` counts drawers, ``jars`` compares numbers by how high the herbs stand in equal jars, ``counter`` lays the steps out
as paper packets along the counter. ``scale``, ``packet``, ``mortar``, ``pot`` and ``bowl`` make the rest. Everything is a
flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, CARD, INK, ACCENT = "#EFE3C8", "#F8F0DC", "#2F1B10", "#A82A1C"
WOOD, LIGHT, FRAME, GAP, BRASS, LABEL, COUNTER, EDGE = "#7A4527", "#9A5C34", "#4A2716", "#2A150C", "#D9A441", "#F1E2BE", "#A9683C", "#C98A55"
RED, KRAFT, STRING = "#C23B28", "#E9D3A2", "#8E2A1C"
HERBS = ("#B5301F", "#E58A2B", "#7C8A3C", "#C9A56A", "#8A5A3A", "#D9C27A", "#5E6E4A")
PAGE: Box = (0, 0, 1280, 720)


class CabinetError(ValueError):
    """The cabinet cannot be filled like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _arc(x: float, y: float, r: float, a: float, b: float, w: float, n: int = 16) -> list[Point]:
    return _ribbon([(x + r * cos(a + (b - a) * i / n), y + r * sin(a + (b - a) * i / n)) for i in range(n + 1)], lambda _: w)


# ---------------------------------------------------------------- drawers


def drawer(paper: Print, x: float, y: float, w: float, h: float, *, color: str = WOOD, label: str = LABEL, ring: bool = True) -> None:
    """One drawer front: light along the top, dark below, a slip of paper on its corner and a brass ring."""
    k = min(w / 138, h / 122)
    paper.rect(x, y, w, h, color)
    paper.rect(x, y, w, 5 * k, mix(color, "#FFFFFF", 0.20))
    paper.rect(x, y + h - 6 * k, w, 6 * k, mix(color, GAP, 0.45))
    if k > 0.55:
        for u, v, long in ((0.08, 0.26, 0.24), (0.66, 0.20, 0.22), (0.12, 0.80, 0.20), (0.66, 0.74, 0.24)):
            paper.rect(x + w * u, y + h * v, w * long, 2.4 * k, mix(color, GAP, 0.24))
    m, at = x + w / 2, y + h * 0.36
    for s, tone in ((25 * k, label), (16.5 * k, mix(label, "#8A5A2A", 0.18))):
        paper.fill([(m, at - s), (m + s, at), (m, at + s), (m - s, at)], tone)
    if ring:
        paper.fill(_oval(m, y + h * 0.70, 8 * k, 6 * k, 16), BRASS)
        paper.fill(_arc(m, y + h * 0.70 + 8 * k, 13 * k, -0.3, PI + 0.3, 4.6 * k), BRASS)


def herbs(paper: Print, box: Box, count: int, *, kinds: Sequence[int] = (0, 1, 2), seed: int = 2, k: float = 1.0) -> None:
    """Dried slices, peel and berries strewn over a small field."""
    x, y, w, h = box
    q = random.Random(seed)
    for i in range(count):
        px, py = q.uniform(x + 13 * k, x + w - 13 * k), y + 9 * k + (h - 18 * k) * (i + 0.5) / count
        kind = kinds[i % len(kinds)]
        if kind == 0:
            paper.fill(_oval(px, py, 11 * k, 8 * k, 20), HERBS[0])
            paper.fill(_oval(px, py - k, 6 * k, 4.4 * k, 16), "#E9A07C")
        elif kind == 1:
            paper.fill(curve([(px - 13 * k, py), (px - 4 * k, py - 8 * k), (px + 11 * k, py - 4 * k), (px + 6 * k, py + 2 * k), (px - 4 * k, py), (px - 9 * k, py + 7 * k)], 4), HERBS[1])
        elif kind == 2:
            paper.fill(_oval(px, py, 7 * k, 4.4 * k, 14), "#E0452C")
        elif kind == 3:
            paper.fill(curve([(px - 13 * k, py + 2 * k), (px, py - 6 * k), (px + 13 * k, py - 2 * k), (px, py + 5 * k)], 4), HERBS[2])
        else:
            paper.fill([(px - 11 * k, py - 4 * k), (px + 10 * k, py - 7 * k), (px + 12 * k, py + 2 * k), (px - 9 * k, py + 6 * k)], HERBS[3])


def pulled(paper: Print, x: float, y: float, w: float, h: float, *, out: float = 0.60, kinds: Sequence[int] = (0, 1, 2), seed: int = 2, label: str = RED) -> None:
    """The drawer at (x, y) drawn out: a dark hole, herbs inside and the front lower and larger."""
    k = min(w / 138, h / 122)
    paper.rect(x, y, w, h, "#170A05")
    front, left, wide = y + h * out, x - 0.10 * w, 1.20 * w
    paper.fill([(x + 4 * k, y + 8 * k), (x + w - 4 * k, y + 8 * k), (left + wide - 6 * k, front + 8 * k), (left + 6 * k, front + 8 * k)], "#3A1E10")
    herbs(paper, (x + 4 * k, y + 14 * k, w - 8 * k, h * out - 10 * k), max(6, int(24 * min(1.0, w / h * out * 1.5))), kinds=kinds, seed=seed, k=k)
    paper.rect(left + 9 * k, front + h - 4 * k, wide, 16 * k, "#1B0C06")
    drawer(paper, left, front, wide, h, color=LIGHT, label=label)


def cabinet(paper: Print, box: Box, across: int, down: int, *, skip: Sequence[tuple[int, int]] = (), quiet: Sequence[tuple[int, int]] = ()) -> dict[tuple[int, int], Box]:
    """A wall of drawers in a dark frame; returns the place of each, those in ``skip`` left for you to draw."""
    x, y, w, h = box
    paper.rect(x, y, w, h, GAP)
    a, b = w / across, h / down
    out = {}
    for r in range(down):
        for c in range(across):
            spot = (x + a * c + a * 0.035, y + b * r + a * 0.035, a * 0.93, b - a * 0.07)
            out[r, c] = spot
            if (r, c) not in skip:
                drawer(paper, *spot, color=mix(WOOD, LIGHT, ((r * 3 + c * 2) % 4) * 0.16), ring=(r, c) not in quiet)
    return out


# ---------------------------------------------------------------- what stands on the counter


def counter(paper: Print, top: float = 616, *, box: Box = PAGE) -> None:
    x, y, w, h = box
    paper.rect(x, top, w, y + h - top, COUNTER)
    paper.rect(x, top, w, 12, EDGE)
    if y + h - top > 60:
        paper.rect(x, y + h - 20, w, 20, WOOD)


def scale(paper: Print, x: float, y: float, k: float = 1.0, *, tilt: float = -0.083, load: str = HERBS[0]) -> None:
    """The hand scale: a pale beam from x to the right, a brass pan at its left end, a weight on a thread."""
    at = lambda u: y + u * tilt * k  # noqa: E731
    paper.fill(_ribbon([(x, at(0)), (x + 336 * k, at(336))], lambda _: 7 * k), "#FFF9EA")
    paper.fill(_ribbon([(x, at(0) + 3 * k), (x + 336 * k, at(336) + 3 * k)], lambda _: 2 * k), "#C9B78C")
    for i in range(11):
        u = 112 + i * 18
        paper.rect(x + u * k, at(u) - 4 * k, 2 * k, 7 * k, INK)
    paper.fill(_ribbon([(x + 66 * k, at(66)), (x + 74 * k, at(66) - 72 * k)], lambda _: 3 * k), RED)
    paper.fill(_oval(x + 75 * k, at(66) - 78 * k, 9 * k, 11 * k, 24), RED)
    px, py = x + 16 * k, at(16) + 94 * k
    for u in (-58, 0, 58):
        paper.fill(_ribbon([(px, at(16)), (px + u * k, py)], lambda _: 2.4 * k), INK)
    paper.fill([(px + 66 * k * cos(a), py + (34 * k * sin(a) if sin(a) > 0 else 0)) for a in (2 * PI * i / 60 for i in range(60))], BRASS)
    paper.fill(_oval(px, py, 66 * k, 8 * k, 50), "#F0C871")
    paper.fill(curve([(px - 42 * k, py), (px - 24 * k, py - 16 * k), (px, py - 24 * k), (px + 26 * k, py - 16 * k), (px + 42 * k, py)], 6), load)
    wx = x + 242 * k
    paper.rect(wx - 1.5 * k, at(242), 3 * k, 80 * k, INK)
    paper.fill([(wx - 15 * k, at(242) + 80 * k), (wx + 15 * k, at(242) + 80 * k), (wx + 21 * k, at(242) + 110 * k), (wx + 12 * k, at(242) + 120 * k), (wx - 12 * k, at(242) + 120 * k), (wx - 21 * k, at(242) + 110 * k)], BRASS)


def packet(paper: Print, x: float, y: float, k: float = 1.0, *, done: bool = True, label: str = RED) -> None:
    """A paper packet tied with string, 152 wide and 122 high; not yet wrapped it is a flat sheet."""
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    if not done:
        put([(-76, 0), (76, 0), (58, -16), (-58, -16)], mix(KRAFT, "#8A5A2A", 0.16))
        put([(-62, -4), (62, -4), (50, -13), (-50, -13)], KRAFT)
        return
    put([(-76, 0), (76, 0), (62, -104), (-62, -104)], KRAFT)
    put([(18, 0), (76, 0), (62, -104), (18, -104)], mix(KRAFT, "#8A5A2A", 0.24))
    put(_rect(-24, -88, 48, 48), label)
    put(_rect(-2.5, -106, 5, 106), STRING)
    put([(-70, -54), (70, -54), (69.4, -59), (-69.4, -59)], STRING)
    put(_arc(0, -104, 15, -PI, 0, 4.5, 14), STRING)


def mortar(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    put([(22, -118), (40, -122), (96, -232), (76, -242)], "#8A6A2A")
    put([(-86, -132), (86, -132), (70, -40), (46, -22), (-46, -22), (-70, -40)], BRASS)
    put([(24, -132), (86, -132), (70, -40), (46, -22), (24, -22)], "#B58430")
    put(_rect(-94, -142, 188, 16), "#F0C871")
    put([(-56, 0), (56, 0), (46, -24), (-46, -24)], "#B58430")


def pot(paper: Print, x: float, y: float, k: float = 1.0, *, fire: bool = True) -> None:
    """A clay pot with a side handle on a small stove."""
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    clay, dark = "#A8683F", "#7E4A2A"
    foot = -52 if fire else 0
    put([(74, foot - 92), (142, foot - 112), (146, foot - 94), (76, foot - 66)], dark)
    put(curve([(-84, foot - 60), (-66, foot - 112), (66, foot - 112), (84, foot - 60), (58, foot), (-58, foot)], 8), clay)
    put(curve([(30, foot - 114), (66, foot - 108), (84, foot - 60), (58, foot - 2), (22, foot - 2), (50, foot - 58)], 7), dark)
    put([(-72, foot - 108), (72, foot - 108), (46, foot - 134), (-46, foot - 134)], clay)
    put(_rect(-76, foot - 114, 152, 9), dark)
    put(_rect(-11, foot - 148, 22, 16), dark)
    if fire:
        put([(-88, -46), (88, -46), (74, 0), (-74, 0)], "#5B4A44")
        put(_rect(-94, -54, 188, 11), "#77645C")
        for u in (-34, 0, 34):
            put(curve([(u, -38), (u + 10, -20), (u + 6, -8), (u - 6, -8), (u - 10, -20)], 5), "#F2A53D")


def bowl(paper: Print, x: float, y: float, k: float = 1.0, *, full: bool = True) -> None:
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    put([(-92, -78), (92, -78), (62, -18), (40, -10), (-40, -10), (-62, -18)], "#FFF9EA")
    put([(30, -78), (92, -78), (62, -18), (40, -10), (22, -10)], "#DCCFB0")
    put(_rect(-36, -12, 72, 12), "#DCCFB0")
    put(_oval(0, -78, 92, 15, 60), "#FFF9EA")
    if full:
        put(_oval(0, -78, 80, 11, 60), "#5E3219")


# ---------------------------------------------------------------- the numbers


def jars(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, head: float = 60) -> list[tuple[float, float, float]]:
    """Equal porcelain jars cut open to show the herbs, exactly as high as their number; returns middle, top and inner width."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise CabinetError("要 2–7 个药罐，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.80, 200.0)
    room = h - head - 26
    if wide < 52 or room < 90:
        raise CabinetError("地方太小，药罐看不清；放大一些，或者少放几个")
    if room * min(values) / max(values) < 6:
        raise CabinetError("最少的一罐太浅，看不出来；换一种画法")
    side, foot, out = max(6.0, wide * 0.05), y + h - 14, []
    for i, v in enumerate(values, 1):
        mid, here = x + step * (i - 0.5), focus is None or i == focus
        shell = "#D9C8A0"
        paper.fill([(mid - wide / 2, y + 16), (mid + wide / 2, y + 16), (mid + wide / 2, y + h - 10), (mid + wide * 0.42, y + h), (mid - wide * 0.42, y + h), (mid - wide / 2, y + h - 10)], shell)
        paper.rect(mid - wide / 2 + side, y + 16, wide - 2 * side, foot - y - 16, CARD)
        level = foot - room * v / max(values)
        tone = RED if here and focus else HERBS[(i + 2) % 6] if focus is None else (HERBS[4], HERBS[6])[i % 2]
        paper.rect(mid - wide / 2 + side, level, wide - 2 * side, foot - level, tone)
        q, inner = random.Random(i), wide - 2 * side
        for _ in range(int(inner * (foot - level) / 620)):   # flecks: leaves and slices
            if foot - level < 16:
                break
            u, z, a = q.uniform(mid - inner / 2 + 9, mid + inner / 2 - 9), q.uniform(level + 7, foot - 7), q.uniform(-0.5, 0.5)
            paper.fill([(u - 7 * cos(a), z - 7 * sin(a)), (u - 1.6 * sin(a), z - 2.6 * cos(a)), (u + 7 * cos(a), z + 7 * sin(a)), (u + 1.6 * sin(a), z + 2.6 * cos(a))], mix(tone, "#FFFFFF" if q.random() < 0.5 else GAP, 0.24))
        paper.rect(mid - wide / 2 - 7, y + 8, wide + 14, 12, BRASS)
        paper.rect(mid - wide * 0.10, y, wide * 0.20, 9, BRASS)
        out.append((mid, level, inner))
    return out


def places(count: int, box: Box, *, across: int = 0) -> tuple[list[Box], int]:
    if not 1 <= count <= 100:
        raise CabinetError("抽屉最多 100 格，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 1.12)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    wide = min((w - 14) / across, (h - 14) / rows * 1.3, 190.0)  # the frame needs a few pixels all round
    high = min((h - 14) / rows, wide)
    if wide < 30 or high < 26:
        raise CabinetError("地方太小，一格抽屉看不清；放大一些，或者少放几格")
    left, top, gap = x + (w - wide * across) / 2, y + (h - high * rows) / 2, wide * 0.04
    return [(left + wide * (i % across) + gap, top + high * (i // across) + gap, wide - 2 * gap, high - 2 * gap) for i in range(count)], across


def wall(paper: Print, count: int, marked: int, box: Box, *, across: int = 0, first: bool = False) -> list[Box]:
    """One drawer is one; the last ``marked`` (or the first) stand open and dark, a red slip on each."""
    if not 0 <= marked <= count:
        raise CabinetError("拉开的不能比总数多")
    spots, across = places(count, box, across=across)
    gap = spots[0][2] / 0.92 * 0.04
    for r in range(math.ceil(count / across)):
        row = spots[r * across : (r + 1) * across]
        paper.rect(row[0][0] - gap * 1.8, row[0][1] - gap * 1.8, row[-1][0] + row[-1][2] - row[0][0] + gap * 3.6, row[0][3] + gap * 3.6, GAP)
    drawn: dict[tuple[int, str], list] = {}
    for i, (x, y, w, h) in enumerate(spots):
        one, k = Print(), min(w / 138, h / 122)
        if (i < marked) if first else (i >= count - marked):
            one.rect(x, y, w, h, "#120703")
            one.fill([(x + 5 * k, y + 5 * k), (x + w - 5 * k, y + 5 * k), (x + w - 2 * k, y + h * 0.50), (x + 2 * k, y + h * 0.50)], "#4A2716")
            one.rect(x, y + h * 0.50, w, h * 0.50, LIGHT)
            one.rect(x, y + h * 0.50, w, 5 * k, mix(LIGHT, "#FFFFFF", 0.22))
            m, at, s = x + w / 2, y + h * 0.76, h * 0.19
            one.fill([(m, at - s), (m + s, at), (m, at + s), (m - s, at)], RED)
        else:
            drawer(one, x, y, w, h, color=mix(WOOD, LIGHT, ((i // across * 3 + i % across * 2) % 4) * 0.16))
        for n, (color, shapes) in enumerate(one.layers):
            drawn.setdefault((n, color), []).extend(shapes)
    for (_, color), shapes in sorted(drawn.items(), key=lambda entry: entry[0]):  # drawers never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def packets(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One paper packet for every step along the counter, tied up as far as ``focus``; returns where each stands."""
    if not 2 <= steps <= 6:
        raise CabinetError("柜台上放 2–6 包")
    x, y, w, h = box
    step = w / steps
    k = min(step * 0.72 / 152, (h - 26) / 126, 1.4)
    if k < 0.42:
        raise CabinetError("地方太小，药包看不清；放大一些，或者少放几包")
    top, out = y + h - 20, []
    paper.rect(x, top, w, 20, COUNTER)
    paper.rect(x, top, w, 5, EDGE)
    for i in range(1, steps + 1):
        mid = x + step * (i - 0.5)
        packet(paper, mid, top, k, done=focus is None or i <= focus, label=RED if focus is None or i == focus else BRASS)
        out.append((mid, top))
    return out
