"""Words cut out of newspapers: every letter comes from somewhere else, and nobody has changed any of it.

``scrap`` is one piece of cut paper, ``press`` a printed sheet with holes where the words were, ``scissors`` and ``tape`` do the work.
``sizes`` compares numbers by how much paper each one has, ``slips`` counts, and ``pasting`` adds one more scrap with every step.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CRIMSON, SHADE, WHITE, INK, YELLOW, BLUE, PINK, NEWS, GREEN = "#B3121D", "#7A0A12", "#FFFAEE", "#151312", "#FFB91C", "#1C8FC7", "#F7A8BE", "#DDD6C6", "#0C7C4E"
PALE, PALE_DARK, GREY, TAPE, STEEL, STEEL_DARK = "#CC4A50", "#A8333B", "#A9A294", "#F3E3A6", "#E9EDF0", "#9AA6AE"
PAPERS = (WHITE, YELLOW, BLUE, PINK, NEWS, GREEN, INK)
ON = {WHITE: INK, YELLOW: INK, PINK: INK, NEWS: INK, BLUE: INK, GREEN: WHITE, INK: WHITE}


class ClippingError(ValueError):
    """This cannot be cut out; the message says what to change."""


def scrap(x: float, y: float, w: float, h: float, turn: float = 0.0, seed: int = 1, rough: float = .05) -> Shape:
    """Paper cut out by hand round (x, y), turned by ``turn`` degrees; its edges are crooked, but its area is exactly ``w`` × ``h``."""
    q = random.Random(seed)
    off = lambda k: q.uniform(-k, k) * min(w, h)  # noqa: E731
    a, b = w / 2, h / 2
    ring = [(-a + off(rough), -b + off(rough)), (off(.2), -b + off(rough * .6)), (a + off(rough), -b + off(rough)), (a + off(rough * .6), off(.2)), (a + off(rough), b + off(rough)), (off(.2), b + off(rough * .6)), (-a + off(rough), b + off(rough))]
    area = abs(sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(ring, [*ring[1:], ring[0]]))) / 2
    k, t = math.sqrt(w * h / area), math.radians(turn)
    c, s = math.cos(t) * k, math.sin(t) * k
    return poly([(x + u * c - v * s, y + u * s + v * c) for u, v in ring])


def lay(paper, shape: Shape, color: str, *, lift: float = 7, shade: str | None = SHADE) -> None:
    """A scrap on the page, with its shadow."""
    if shade and lift:
        put(paper, shape.move(lift, lift * 1.3) - shape, shade)
    put(paper, shape, color)


def lines(x: float, y: float, w: float, h: float, step: float, seed: int = 2, thick: float = .42) -> Shape:
    """Small print: lines from (x, y), the last one of every paragraph short."""
    q, out = random.Random(seed), []
    for i in range(int(h // step)):
        out.append(rect(x, y + i * step, w * (q.uniform(.35, .7) if i % 6 == 5 else 1), step * thick))
    return join(out) if out else Shape()


def press(paper, x: float, y: float, w: float, h: float, holes: Sequence[Shape] = (), *, turn: float = 0, across: int = 3, color: str = WHITE, print_color: str = GREY, lift: float = 9) -> None:
    """A printed sheet; through the ``holes`` one sees what lies under it."""
    gone = join(holes) if holes else Shape()
    t, mx, my = math.radians(turn), x + w / 2, y + h / 2
    sheet = rect(x, y, w, h).turn(t, mx, my)
    lay(paper, sheet - gone, color, lift=lift)
    col = (w - 60 - (across - 1) * 22) / across
    words = join([rect(x + 30, y + 26, w - 60, 10), *(lines(x + 30 + i * (col + 22), y + 62, col, h - 92, 17, i + 3) for i in range(across))]).turn(t, mx, my)
    put(paper, words - gone - join(stroke([*r, r[0]], 14) for r in gone._raw()) if holes else words, print_color)


def tape(paper, x: float, y: float, w: float, h: float, turn: float, color: str = TAPE) -> None:
    n = 6
    put(paper, poly([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), *((x + w / 2 - (h * .12 if i % 2 else 0), y - h / 2 + h * i / n) for i in range(1, n)), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2), *((x - w / 2 + (h * .12 if i % 2 else 0), y + h / 2 - h * i / n) for i in range(1, n))]).turn(math.radians(turn), x, y), color)


def scissors(paper, x: float, y: float, k: float, turn: float = 0, gape: float = 16, *, grip: str = INK) -> None:
    """Scissors whose screw is on (x, y), pointing to ``turn`` degrees (0 is to the left), opened by ``gape`` degrees each way; at ``k`` = 1 the blades are 260 long."""
    for side in (1, -1):
        t = math.radians(turn + side * gape)
        blade = poly([(x - 260 * k, y + side * 3 * k), (x - 200 * k, y - side * 15 * k), (x + 20 * k, y - side * 19 * k), (x + 34 * k, y + side * 9 * k), (x - 40 * k, y + side * 9 * k)]).turn(t, x, y)
        put(paper, blade, STEEL if side > 0 else STEEL_DARK)
    for side in (1, -1):
        t = math.radians(turn + side * gape)
        arm = stroke([(x + 20 * k, y - side * 4 * k), (x + 110 * k, y + side * 12 * k)], 25 * k)
        ring = oval(x + 176 * k, y + side * 30 * k, 78 * k, 52 * k, 44) - oval(x + 178 * k, y + side * 30 * k, 51 * k, 27 * k, 36)
        put(paper, (arm | ring).turn(t, x, y), grip)
    put(paper, oval(x, y, 9 * k, sides=18), STEEL_DARK)


def sizes(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A scrap for each number with exactly as much paper as the number is large; the one that matters is yellow. Returns the middle of
    each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ClippingError("要 2–7 个大于 0 的数")
    step, most, foot, out = w / len(values), max(values), y + h, []
    big = min(step * .82, h * .84)
    if big * math.sqrt(min(values) / most) < 18:
        raise ClippingError("纸片太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    rest = iter((WHITE, BLUE, PINK, NEWS, GREEN, WHITE, BLUE))
    for i, v in enumerate(values, 1):
        s, mid = big * math.sqrt(v / most), x + step * (i - .5)
        shape = scrap(mid, 0, s, s, (-4, 3, -3, 5)[i % 4], 20 + i)
        low = max(p[1] for r in shape._raw() for p in r)
        shape = shape.move(0, foot - 10 - low)
        color = YELLOW if i == focus else next(rest)
        lay(paper, shape, color, lift=min(7, s * .07))
        if s > 50:
            put(paper, (rect(mid - s * .28, foot - 10 - s * .74, s * .56, s * .13) | rect(mid - s * .28, foot - 10 - s * .5, s * .42, s * .05) | rect(mid - s * .28, foot - 10 - s * .38, s * .5, s * .05)) & shape, ON[color])
        out.append((mid, min(p[1] for r in shape._raw() for p in r)))
    return out


def snip(paper, x: float, y: float, w: float, *, on: bool = True, n: int = 0) -> None:
    """A small scrap with a few words on it inside a square of ``w`` round (x, y); ``n`` picks its paper and how it lies."""
    color = PAPERS[n % 5] if on else PALE
    lay(paper, scrap(x, y, w * .74, w * .60, (-7, 4, -3, 8, -5, 3)[n % 6], n + 3), color, lift=w * .04 if on else 0)
    if w > 26:
        t = math.radians((-7, 4, -3, 8, -5, 3)[n % 6])
        put(paper, (rect(x - w * .26, y - w * .17, w * .40, w * .12) | rect(x - w * .26, y + w * .02, w * .5, w * .045) | rect(x - w * .26, y + w * .12, w * .34, w * .045)).turn(t, x, y), ON[color] if on else PALE_DARK)


def slips(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` scraps in rows; the first ``lit`` in all colours, the rest faded into the page. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ClippingError("要 1–100 张，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise ClippingError("纸片太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        snip(sheet, a, b, wide, on=i < lit, n=i)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def pasting(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A sheet for every step with one more scrap on it each time; white and in colour at ``focus``, faded before it, bare after it.
    Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ClippingError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ClippingError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    wide = min(step * .8, h * .8)
    high = min(h * .95, wide * 1.3)
    if wide < 60:
        raise ClippingError("地方太小，看不出贴了几张；把 box 放大")
    cell, rows = wide * .42, math.ceil(count / 2)
    for i in range(1, count + 1):
        mid, top, on = x + step * (i - .5), y + (h - high) / 2, i == now
        lay(paper, rect(mid - wide / 2, top, wide, high), WHITE if on else PALE, lift=5 if on else 0)
        for k in range(i if i <= now else 0):
            a, b = mid + (k % 2 - .5) * wide * .46, top + high * ((k // 2 + .5) / rows * .9 + .05)
            tall = min(cell, high * .8 / rows)
            color = (YELLOW, BLUE, PINK, INK, GREEN, NEWS)[k] if on else PALE_DARK
            put(paper, scrap(a, b, cell, tall, (-5, 4, 3, -4, 5, -3)[k], k + 7), color)
            put(paper, rect(a - cell * .28, b - tall * .2, cell * .56, tall * .14) | rect(a - cell * .28, b + tall * .08, cell * .4, tall * .09), ON[color] if on else PALE)
        out.append((mid, top))
    return out


__all__ = ["BLUE", "CRIMSON", "ClippingError", "GREEN", "GREY", "INK", "NEWS", "ON", "PALE", "PALE_DARK", "PAPERS", "PINK", "Print", "SHADE", "STEEL", "TAPE", "WHITE", "YELLOW", "join", "lay", "lines", "oval", "pasting", "poly", "press", "put", "rect", "scissors", "scrap", "side_by_side", "sizes", "snip", "slips", "stroke", "tape"]
