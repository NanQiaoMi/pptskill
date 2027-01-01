"""Two pictures in one: somebody's head, and inside it the place they have been to.

``head`` is the outline, ``dusk``, ``ridge``, ``pines``, ``town`` and ``birds`` are what can be seen in it. ``horizons`` compares numbers
by how high the land stands in each head, ``heads`` counts, and ``filling`` puts one more thing into the same head with every step.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PAPER, INK, ORANGE, AMBER, HONEY, GLOW, SUN = "#F8E3D3", "#17313A", "#F0703A", "#F68F4B", "#FBAE62", "#FFCB85", "#FFF6DF"
ROSE, STONE, SLATE, PINE = "#E9A384", "#8F8E92", "#4B7078", "#24505A"
MIST, MIST_DARK, NIGHT, STAR = "#C9CFC9", "#8FA3A3", "#22405F", "#FFE7A8"
_FACE = ((.30, .02), (.155, .10), (.105, .22), (.108, .315), (.085, .375), (.030, .475), (.022, .505), (.075, .530), (.085, .560), (.062, .592), (.082, .622), (.072, .655), (.100, .690), (.100, .745), (.150, .800), (.255, .800), (.335, .815), (.365, .90), (.34, 1.02), (.34, 1.10), (.98, 1.10), (.86, .98), (.80, .84), (.84, .70), (.93, .54), (.97, .36), (.91, .18), (.76, .05), (.55, -.01))
WIDE = .86


class DoubleError(ValueError):
    """These two pictures do not fit into one; the message says what to change."""


def head(x: float, y: float, s: float, *, right: bool = False) -> Shape:
    """A head seen from the side, looking left or ``right``; ``s`` from its crown at ``y`` to the cut of the neck, .86 ``s`` wide from ``x``."""
    points = [(x + (1 - u if right else u) * s * WIDE, y + v * s) for u, v in _FACE]
    return blob(points, 5) & rect(x - s, y - s * .1, s * 3, s * 1.1)


def crown(shape: Shape, x: float) -> float:
    """How high the outline is above ``x``."""
    return min(p[1] for r in (shape & rect(x - 1, -2000, 2, 6000))._raw() for p in r)


def dusk(paper, inside: Shape, x: float, y: float, r: float, *, sun: bool = True) -> None:
    """The sky of an evening in flat rings round a sun of radius ``r`` at (x, y)."""
    put(paper, inside, ORANGE)
    for k, color in ((4.3, AMBER), (3.1, HONEY), (2.0, GLOW)):
        put(paper, oval(x, y, r * k, sides=72) & inside, color)
    if sun:
        put(paper, oval(x, y, r, sides=48) & inside, SUN)


def ridge(x0: float, x1: float, y: float, high: float, seed: int, step: float = 46, low: float = 4000) -> Shape:
    """Mountains from ``x0`` to ``x1``: their feet on ``y``, no peak more than ``high`` above it, and solid down to ``low``."""
    q, points, x, up = random.Random(seed), [], x0, True
    while x < x1 + step:
        points.append((x, y - high * (q.uniform(.55, 1) if up else q.uniform(0, .3))))
        x, up = x + step * q.uniform(.7, 1.3), not up
    return poly([(x0, low), *points, (points[-1][0], low)])


def pine(x: float, foot: float, h: float) -> Shape:
    w, parts = h * .36, [rect(x - h * .035, foot - h * .12, h * .07, h * .12)]
    for k in range(4):
        half, top = w * (.45 + .18 * k), foot - h + h * .2 * k
        parts.append(poly([(x, top), (x + half, foot - h + h * (.42 + .165 * k)), (x - half, foot - h + h * (.42 + .165 * k))]))
    return join(parts)


def pines(x0: float, x1: float, foot: float, low: float, high: float, seed: int, step: float = 30) -> Shape:
    """A wood along ``foot``, its trees between ``low`` and ``high``, solid below."""
    q = random.Random(seed)
    return join([*(pine(x0 + i * step, foot + high * q.uniform(.16, .24), q.uniform(low, high)) for i in range(int((x1 - x0) / step) + 1)), rect(x0 - step, foot, x1 - x0 + 2 * step, 4000)])


def town(x0: float, x1: float, foot: float, high: float, seed: int, *, step: float = 52) -> tuple[Shape, Shape]:
    """Roofs along ``foot``, and the windows that are lit in them."""
    q, walls, panes, x = random.Random(seed), [], [], x0
    while x < x1:
        w, h = step * q.uniform(.7, 1.3), high * q.uniform(.4, 1)
        walls.append(rect(x, foot - h, w + 1, h + 2000))
        if q.random() < .3:
            walls.append(rect(x + w * .46, foot - h - high * .16, max(2, w * .07), high * .2))
        size = step * .13
        for i in range(max(1, int(w / size / 2.4))):
            for j in range(int(h / size / 2.6)):
                if q.random() < .5:
                    panes.append(rect(x + size * (.8 + i * 2.3), foot - h + size * (1.2 + j * 2.5), size, size * 1.3))
        x += w
    return join(walls), join(panes)


def birds(spots: Sequence[tuple[float, float, float]]) -> Shape:
    return join(stroke([(x - 13 * k, y - 7 * k), (x - 6 * k, y - 6 * k), (x, y), (x + 6 * k, y - 7 * k), (x + 13 * k, y - 8 * k)], 3.2 * k, smooth=True) for x, y, k in spots)


def horizons(paper, values: Sequence[float], box: Box, *, focus: int | None = None, full: float | None = None) -> list[Point]:
    """A head for each number, all of one size; the land in it stands exactly as high as the number is large. ``full`` is the number that
    would fill a head, otherwise the largest one reaches nine tenths. Returns the middle of each and its crown."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise DoubleError("要 2–7 个大于 0 的数")
    full = full or max(values) / .9
    if max(values) > full:
        raise DoubleError("装不下：full 不能比最大的数小")
    step, out, sheets = w / len(values), [], []
    s = min(h * .985, step * .9 / WIDE)
    if s < 60 or s * min(values) / full < 3:
        raise DoubleError("头像太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values, 1):
        sheet, mid, top, on = Print(), x + step * (i - .5), y + h - s, i == focus
        left = mid - s * WIDE / 2
        inside, level = head(left, top, s), y + h - s * v / full
        if on:
            dusk(sheet, inside, left + s * .42, level, s * .15)
        else:
            put(sheet, inside, MIST)
        land = inside & rect(left - s, level, s * 3, s * 3)
        put(sheet, land, ROSE if on else MIST_DARK)
        deep = y + h - level
        for k, color in enumerate((STONE, SLATE, INK) if on else ("#7B9297", "#647F87", SLATE), 1):
            put(sheet, ridge(left - s * .1, left + s, level + deep * k / 4, min(s * .1, deep * .2), 3 + i + k, s * .17, y + h * 2) & land, color)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


def portrait(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small head inside a square of ``w`` round (x, y), a mountain and the sun in it if it is ``on``."""
    s = w * .88
    left, top = x - s * WIDE * .5, y - s * .5
    inside = head(left, top, s)
    if not on:
        put(paper, inside, MIST)
        return
    put(paper, inside, AMBER)
    put(paper, oval(left + s * .5, top + s * .34, s * .14, sides=20) & inside, SUN)
    put(paper, poly([(left - s, top + s * .9), (left + s * .30, top + s * .46), (left + s * .46, top + s * .64), (left + s * .62, top + s * .42), (left + s * 2, top + s * 1.5), (left - s, top + s * 1.5)]) & inside, INK)


def heads(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small heads in rows; the first ``lit`` have a landscape in them, the rest are empty. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise DoubleError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise DoubleError("头像太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        portrait(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def filling(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same head once for every step, and one more range of hills in it each time; at ``focus`` the sun is out, after it the head is
    still empty. Returns the middle of each and its crown."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise DoubleError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise DoubleError("focus 是第几步，从 1 数起")
    step, now, out, sheets = w / count, focus or count, [], []
    s = min(h * .985, step * .9 / WIDE)
    if s < 60:
        raise DoubleError("地方太小，看不清头像里的东西；把 box 放大")
    for i in range(1, count + 1):
        sheet, mid, top, on = Print(), x + step * (i - .5), y + h - s, i == now
        left = mid - s * WIDE / 2
        inside = head(left, top, s)
        if on:
            dusk(sheet, inside, left + s * .5, top + s * .32, s * .12)
        else:
            put(sheet, inside, MIST)
        if i <= now:
            tints = (INK, PINE, SLATE, STONE, ROSE, "#F3BE9F") if on else (SLATE, "#62858B", "#7B9A9D", "#93ABAC", "#A9BBBA", "#B9C5C3")
            for k in range(i - 1, -1, -1):
                put(sheet, ridge(left - s * .1, left + s, top + s * (.86 - k * .42 / max(3, count - 1)), s * .15, 5 + k, s * .15, top + s * 2) & inside, tints[k])
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


__all__ = ["AMBER", "DoubleError", "GLOW", "HONEY", "INK", "MIST", "MIST_DARK", "NIGHT", "ORANGE", "PAPER", "PINE", "Print", "ROSE", "SLATE", "STAR", "STONE", "SUN", "WIDE", "birds", "blob", "crown", "dusk", "filling", "head", "heads", "horizons", "join", "oval", "pine", "pines", "poly", "portrait", "put", "rect", "ridge", "side_by_side", "stroke", "town"]
