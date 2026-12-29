"""Odd blocks in loud patterns, none quite straight, and all of them stand.

``toy`` gives a flat shape a pattern and a black side; ``LOOKS`` are the patterns. ``towers`` compares numbers by how high a block is,
``tiles`` counts, and ``stacking`` puts one more block on the pile with every step.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Look = tuple[str, Callable[..., Shape] | None, str]

PINK, YELLOW, TEAL, ORANGE, INK, WHITE = "#FFA9C6", "#FFD400", "#00A99A", "#FF5533", "#15121A", "#FFFFFF"
VIOLET, BLUSH, FAINT, FAINT_DARK = "#3B1E9E", "#FFE0EB", "#F78FB2", "#E0739B"


class MemphisError(ValueError):
    """This will not stand; the message says what to change."""


# ---------------------------------------------------------------- patterns: each fills a box around (0, 0), ``k`` its size


def _scatter(half: float, gap: float, seed: int) -> list[tuple[float, float, float]]:
    q, out = random.Random(seed), []
    for _ in range(int(60 * (half / gap) ** 2) + 200):
        x, y = q.uniform(-half, half), q.uniform(-half, half)
        if all((x - a) ** 2 + (y - b) ** 2 > gap * gap for a, b, _ in out):
            out.append((x, y, q.uniform(0, 2 * math.pi)))
    return out


@functools.lru_cache(maxsize=64)
def worms(half: float, k: float) -> Shape:
    r = k * 11
    return join(stroke([(x - r, y), (x - r * .35, y - r * .55), (x + r * .35, y + r * .55), (x + r, y)], k * 7.5, smooth=True, fine=3).turn(a, x, y) for x, y, a in _scatter(half, k * 36, 5))


@functools.lru_cache(maxsize=64)
def stripes(half: float, k: float) -> Shape:
    w = k * 13
    return join(rect(-half * 1.5, w * 2 * i - half * 1.5, half * 3, w) for i in range(int(half * 1.5 / w) + 1)).turn(math.pi / 4)


@functools.lru_cache(maxsize=64)
def spots(half: float, k: float) -> Shape:
    step, n = k * 34, int(half / k / 34) + 1
    return join(oval(step * (i + (j % 2) / 2), step * .86 * j, k * 7, sides=14) for j in range(-n - 1, n + 2) for i in range(-n, n + 1))


@functools.lru_cache(maxsize=64)
def zigs(half: float, k: float) -> Shape:
    n, m = int(half / k / 17) + 1, int(half / k / 15) + 1
    return join(stroke([(17 * k * i, 30 * k * j + (9 * k if i % 2 else -9 * k)) for i in range(-n, n + 1)], k * 8) for j in range(-m // 2, m // 2 + 1))


@functools.lru_cache(maxsize=64)
def chips(half: float, k: float) -> Shape:
    r, out = k * 11, []
    for i, (x, y, a) in enumerate(_scatter(half, k * 30, 4)):
        shape = [(-r, -r * .5), (r * .7, -r * .8), (r, r * .4), (-r * .3, r * .8)] if i % 2 else [(-r, r * .6), (0, -r), (r, r * .6)]
        out.append(poly([(x + u, y + v) for u, v in shape]).turn(a, x, y))
    return join(out)


LOOKS: tuple[Look, ...] = ((ORANGE, worms, INK), (WHITE, stripes, INK), (TEAL, spots, WHITE), (YELLOW, zigs, INK), (WHITE, chips, ORANGE))


def side(shape: Shape, dx: float, dy: float) -> Shape:
    """How thick it is: what shows of ``shape`` when it is pushed back by (dx, dy)."""
    walls = [poly([a, b, (b[0] + dx, b[1] + dy), (a[0] + dx, a[1] + dy)]) for ring in shape.rings() for a, b in zip(ring, [*ring[1:], ring[0]]) if math.dist(a, b) > .01 and abs((b[0] - a[0]) * dy - (b[1] - a[1]) * dx) > .5]
    return join([*walls, shape.move(dx, dy)]) - shape


def toy(paper, shape: Shape, look: Look = LOOKS[0], *, k: float = 1.0, thick: Point = (14, -10), edge: str = INK) -> None:
    """A block with a pattern on its front and a dark side."""
    color, pattern, over = look
    points = [p for r in shape.rings() for p in r]
    x0, y0, x1, y1 = min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)
    if thick != (0, 0):
        put(paper, side(shape, *thick), edge)
    put(paper, shape, color)
    if pattern:
        half = math.ceil(max(x1 - x0, y1 - y0) / 2 / 40) * 40
        put(paper, pattern(half, k).move((x0 + x1) / 2, (y0 + y1) / 2) & shape, over)


# ---------------------------------------------------------------- numbers


def towers(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A leaning block for each number; the middle of its crooked top is exactly as high as the number is large. The one that matters is
    in its pattern, the others are plain. Returns the middle of each and that height."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise MemphisError("要 2–7 个大于 0 的数")
    step, most, foot, spots_, sheets = w / len(values), max(values), y + h - 12, [], []
    wide = min(step * .66, 190)
    thick, tip = wide * .09, wide * .045
    if wide < 24 or (foot - y - tip - thick) * min(values) / most < 14:
        raise MemphisError("积木太矮或太窄，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, value in enumerate(values):
        mid, high, sheet = x + step * (i + .5) - thick / 2, (foot - y - tip - thick) * value / most, Print()
        a, on = tip * (1 if i % 2 else -1), focus is None or i + 1 == focus
        lean = min(wide * .06, high * .05) * (1 if i % 2 else -1)
        shape = poly([(mid - wide / 2, foot), (mid + wide / 2, foot), (mid + wide / 2 + lean, foot - high + a), (mid - wide / 2 + lean, foot - high - a)])
        toy(sheet, shape, LOOKS[i % 5] if on else (FAINT, None, FAINT), k=max(.4, wide / 170), thick=(thick, -thick * .7), edge=INK if on else FAINT_DARK)
        spots_.append((mid + lean, foot - high))
        sheets.append(sheet)
    side_by_side(paper, sheets)
    paper.rect(x, foot, w, 12, INK)
    return spots_


def tile(paper, x: float, y: float, w: float, i: int = 0, *, on: bool = True) -> None:
    """One small block in a place ``w`` wide, crooked and patterned; or plain and pale."""
    r = w * .33
    shape = (rect(x - r, y - r, 2 * r, 2 * r), oval(x, y, r * 1.1, sides=28), poly([(x - r * 1.15, y + r), (x, y - r), (x + r * 1.15, y + r)]))[i % 3].turn((-.14, .1, .16, -.08)[i % 4], x, y)
    toy(paper, shape.move(-w * .03, w * .02), LOOKS[i % 5] if on else (FAINT, None, FAINT), k=max(.3, w / 210), thick=(w * .06, -w * .045), edge=INK if on else FAINT_DARK)


def tiles(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small blocks in rows; the first ``lit`` are in their patterns, the rest plain and pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise MemphisError("要 1–100 个，算数的不能比一共的多")
    places, wide, _ = grid(count, box, 1, 200, across)
    if wide < 16:
        raise MemphisError("积木太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(places):
        sheets.append(Print())
        tile(sheets[-1], a, b, wide, i, on=i < lit)
    side_by_side(paper, sheets)
    return places


def pile(paper, x: float, foot: float, wide: float, floor: float, count: int, *, first: int = 0, on: bool = True) -> None:
    """``count`` odd blocks on top of each other, each ``floor`` high, on the ground at (x, foot)."""
    for j in range(count):
        low, r, i = foot - floor * j, wide / 2, first + j
        off = wide * (0, .07, -.06, .05, -.04, .06)[j % 6]
        shape = (
            poly([(x - r, low), (x + r, low), (x + r * .92, low - floor), (x - r * .92, low - floor)]),
            join([oval(x + off, low - floor / 2, floor / 2, sides=44)]),
            poly([(x - r * .62 + off, low), (x + r * .62 + off, low), (x + r * .9 + off, low - floor), (x - r * .9 + off, low - floor)]),
            rect(x - r * .5 + off, low - floor, r, floor),
            poly([(x - r * .7 + off, low), (x + r * .7 + off, low), (x + off, low - floor)]),
        )[i % 5]
        toy(paper, shape, LOOKS[i % 5] if on else (FAINT, None, FAINT), k=max(.4, floor / 120), thick=(wide * .07, -wide * .045), edge=INK if on else FAINT_DARK)


def stacking(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One more block on the pile at every step, up to ``focus``; what comes after it is one plain block. Returns the middle of each
    step and the top of its pile."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise MemphisError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise MemphisError("focus 是第几步，从 1 数起")
    step, now, foot, out, sheets = w / count, focus or count, y + h - 12, [], []
    wide = min(step * .66, h * .7)
    floor = min((foot - y - wide * .06) / now, wide * .8)
    if wide < 40 or floor < 26:
        raise MemphisError("地方太小，积木叠不起来；把 box 放大")
    for i in range(count):
        mid, many = x + step * (i + .5), i + 1 if i < now else 1
        sheets.append(Print())
        pile(sheets[-1], mid - wide * .035, foot, wide, floor, many, on=i < now)
        out.append((mid, foot - floor * many))
    side_by_side(paper, sheets)
    paper.rect(x, foot, w, 12, INK)
    return out


__all__ = ["BLUSH", "FAINT", "FAINT_DARK", "INK", "LOOKS", "MemphisError", "ORANGE", "PINK", "Print", "Shape", "TEAL", "Trimmed", "VIOLET", "WHITE", "YELLOW", "chips", "join", "oval", "pile", "poly", "put", "rect", "side", "side_by_side", "spots", "stacking", "stripes", "stroke", "tile", "tiles", "towers", "toy", "worms", "zigs"]
