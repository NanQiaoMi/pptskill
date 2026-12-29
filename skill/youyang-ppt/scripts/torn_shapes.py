"""Posters torn open: what is under the first layer.

``rip`` tears a shape out of the poster and shows the layer below; ``strip`` is a piece of poster with torn ends. ``columns`` compares
numbers by how high a column of paper is, ``scraps`` counts, and ``peel`` goes one layer deeper with every step.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

YELLOW, STRAW, BLUE, RED, PINK, INK, PAPER, WINE = "#FFC61A", "#FFE39A", "#1B36A6", "#F0452B", "#FF9DB8", "#17130F", "#FFFDF6", "#A3180A"
FOLD, FAINT, FAINT_DARK = "#DDD3C3", "#EDB20A", "#D79E00"
LAYERS = (BLUE, PINK, RED, YELLOW)


class TornError(ValueError):
    """This cannot be torn; the message says what to change."""


@functools.lru_cache(maxsize=256)
def _noise(seed: int, wave: float) -> Callable[[float], float]:
    """A smooth line that wanders between -1 and 1, about ``wave`` long from one bend to the next."""
    q = random.Random(seed)
    knots = [q.uniform(-1, 1) for _ in range(600)]

    def at(t: float) -> float:
        t = t / wave + 40
        i = int(t)
        k = t - i
        k = k * k * (3 - 2 * k)
        return knots[i % 600] * (1 - k) + knots[(i + 1) % 600] * k

    return at


def tear(line: Sequence[Point], seed: int = 1, *, core: tuple[float, float] = (4, 20), rough: float = 1.0, step: float = 5.0) -> tuple[list[Point], list[Point]]:
    """A torn edge along ``line``: where the paper ends, and where its print ends a little before that, so that the white inside of the
    paper shows between the two. The hole is on the left of the line."""
    walk, run = [], 0.0
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        long = math.dist((ax, ay), (bx, by))
        n = max(1, int(long / step))
        walk += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, (by - ay) / (long or 1), (ax - bx) / (long or 1), run + long * i / n) for i in range(n)]
        run += long
    walk.append((*line[-1], walk[-1][2], walk[-1][3], run))
    big, mid, small, hair, wide, vary = (_noise(seed * 7 + i, w) for i, w in enumerate((95, 31, 12, 6, 120, 34)))
    edge, print_edge = [], []
    for x, y, u, v, s in walk:
        out = rough * (10 * big(s) + 4.5 * mid(s) + 2 * small(s) + 1.1 * hair(s))
        white = core[0] + (core[1] - core[0]) * max(0.0, min(1.0, .38 + .75 * wide(s) + .35 * vary(s))) ** 1.4
        edge.append((x + u * out, y + v * out))
        print_edge.append((x + u * (out - white), y + v * (out - white)))
    return edge, print_edge


def rip(paper, outline: Sequence[Point], color: str, seed: int = 1, *, core: tuple[float, float] = (4, 18), rough: float = 1.0, shade: str | None = None, step: float = 5.0, deep: float = 12) -> Shape:
    """A hole torn into the poster along the closed ``outline`` (clockwise), the layer below in ``color`` with the shadow of the edge on it."""
    ring = [*outline, outline[0]]
    edge, printed = tear(ring[::-1], seed, core=core, rough=rough, step=step)
    hole = poly(edge)
    put(paper, poly(printed) | hole, PAPER)
    put(paper, hole, color)
    put(paper, hole - hole.move(deep * .4, deep), shade or mix(color, "#120A20", .3))
    return hole


def bow(x: float, y: float, r: float, high: float, width: float, fine: int = 24) -> Shape:
    """A mouth or an eye: a bow ``r`` to each side of ``x``; ``high`` > 0 hangs down like a smile."""
    return stroke([(x - r + 2 * r * i / fine, y + high * (1 - (2 * i / fine - 1) ** 2)) for i in range(fine + 1)], width)


def face(x: float, y: float, r: float, mood: float = 1.0, *, eyes: bool = True) -> Shape:
    """Eyes and mouth in a circle of ``r``; ``mood`` 1 laughs, 0 is flat, -1 is sad."""
    fine = 24 if r > 60 else 10
    mouth = bow(x, y + r * (.34 if mood > 0 else .56), r * .5, r * .34 * mood, r * .13, fine)
    return mouth | bow(x - r * .39, y - r * .26, r * .18, -r * .2, r * .11, fine) | bow(x + r * .39, y - r * .26, r * .18, -r * .2, r * .11, fine) if eyes else mouth


def flap(paper, a: Point, b: Point, drop: float, seed: int = 5, *, ground: str = YELLOW) -> None:
    """A piece of poster that hangs down from the torn edge between ``a`` and ``b``, its white back towards us."""
    (x0, y0), (x1, y1) = a, b
    w, h = x1 - x0, y1 - y0
    free = [(x0 + w * u, y0 + h * u + drop * v) for u, v in ((1, 0), (.97, .34), (.86, .62), (.70, .80), (.55, 1), (.40, .86), (.24, .90), (.10, .50), (0, 0))]
    edge, _ = tear(free, seed, core=(0, 1), rough=.55)
    top = [(x0 + w * i / 20, y0 + h * i / 20 - 9 * math.sin(math.pi * i / 20)) for i in range(21)]
    body = poly([*top, *edge])
    put(paper, (body.move(8, 14) - body) & rect(x0 - 40, max(y0, y1) - 4, w + 90, drop + 60), mix(ground, "#5A2A00", .3))
    put(paper, body, PAPER)
    put(paper, body - body.move(0, drop * .2), FOLD)


def strip(paper, x: float, y: float, w: float, h: float, color: str, seed: int = 1, *, rough: float = .6, core: tuple[float, float] = (3, 12)) -> None:
    """A piece of poster, straight above and below, torn to the left and to the right."""
    left, left_print = tear([(x, y), (x, y + h)], seed, core=core, rough=rough)
    right, right_print = tear([(x + w, y + h), (x + w, y)], seed + 3, core=core, rough=rough)
    put(paper, poly([*left, *right]), PAPER)
    put(paper, poly([*left_print, *right_print]) & rect(x - 40, y, w + 80, h), color)


def _square(x: float, y: float, w: float, h: float, r: float) -> list[Point]:
    """The outline of a box with round corners, clockwise."""
    corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180))
    return [(a + r * math.cos(math.radians(t + k * 22.5)), b + r * math.sin(math.radians(t + k * 22.5))) for a, b, t in corners for k in range(5)]


def scrap(paper, x: float, y: float, w: float, seed: int = 1, *, on: bool = True, color: str = BLUE, mood: float = 1.0) -> None:
    """A small torn piece with a face on it, inside a square of ``w`` round (x, y); ``on`` False is blank and pale."""
    q = random.Random(seed)
    corners = [(x + w * a * q.uniform(.37, .43), y + w * b * q.uniform(.37, .43)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    size = w / 170
    edge, printed = tear([*corners, corners[0]][::-1], seed, core=(3 * size + 1, 9 * size + 1.5), rough=min(.5, .5 * size), step=max(3.5, w / 18))
    put(paper, poly(printed) | poly(edge), PAPER if on else FAINT_DARK)
    put(paper, poly(edge) & poly(printed) if on else poly(edge) & poly(printed), color if on else FAINT)
    if on:
        put(paper, face(x, y, w * .3, mood), PAPER if color in (BLUE, RED, INK) else INK)


def columns(paper, values: Sequence[float], box: Box, *, focus: int | None = None, mood: float = 1.0) -> list[Point]:
    """A column of poster for each number, torn off exactly as high as the number is large; the one that matters in blue. Returns the
    middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TornError("要 2–7 个大于 0 的数")
    step, most, foot, tall = w / len(values), max(values), y + h, h - 12
    wide = min(step * .66, 210)
    if wide < 30 or tall * min(values) / most < 24:
        raise TornError("纸条太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, top, on = Print(), x + step * (i - .5), foot - tall * v / most, focus in (None, i)
        line = [(mid - wide / 2, top), (mid + wide / 2, top)]
        edge, printed = tear(line, 11 + i, core=(4, 15), rough=.45, step=4)
        lift = sum(b for _, b in edge) / len(edge) - top  # up and down of the torn edge even out exactly at the number
        edge, printed = ([(max(mid - wide / 2, min(mid + wide / 2, a)), min(foot, b - lift)) for a, b in line] for line in (edge, printed))
        put(sheet, poly([*edge, (mid + wide / 2, foot), (mid - wide / 2, foot)]), PAPER if on else FAINT_DARK)
        put(sheet, poly([*printed, (mid + wide / 2, foot), (mid - wide / 2, foot)]), BLUE if on else FAINT)
        if on and foot - top > wide * .8:
            put(sheet, face(mid, top + wide * .46, wide * .36, mood), PAPER)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


def scraps(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small pieces of poster in rows; the first ``lit`` with a face, the rest blank and pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise TornError("要 1–100 张，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 26:
        raise TornError("纸片太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        scrap(sheet, a, b, wide, i + 1, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def peel(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same poster at every step, one layer deeper each time; at ``focus`` in full colour, before that pale, and still whole where
    nobody has torn yet. Returns the middle of each step and the top of its poster."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise TornError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise TornError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    size = min(step * .86, h - 12)
    if size < 74:
        raise TornError("地方太小，看不出撕了几层；把 box 放大")
    for i in range(1, count + 1):
        mid, middle = x + step * (i - .5), y + h / 2
        put(paper, rect(mid - size / 2, middle - size / 2, size, size, 3), PAPER if i == now else STRAW)
        if i > now:
            put(paper, bow(mid, middle, size * .2, 0, max(3, size * .03)), FAINT)
        for j in range(1, i + 1 if i <= now else 1):
            half = size * (.5 - .4 * j / (count + 1))
            color = LAYERS[(j - 1) % 4] if i == now else mix(FAINT, STRAW, .55 * ((j - 1) % 2))
            outline = _square(mid - half, middle - half * .92, 2 * half, half * 1.84, half * .5)
            if i == now:
                rip(paper, outline, color, i * 5 + j, core=(2, max(4, size * .045)), rough=min(.42, size / 600), step=max(4, size / 40), deep=size * .03)
            else:
                put(paper, poly(tear([*outline, outline[0]], i * 5 + j, rough=min(.42, size / 600), step=7)[0]), color)
        out.append((mid, middle - size / 2))
    return out


__all__ = ["BLUE", "FAINT", "INK", "PAPER", "PINK", "RED", "STRAW", "TornError", "WINE", "YELLOW", "bow", "columns", "face", "flap", "join", "oval", "peel", "poly", "put", "rect", "rip", "scrap", "scraps", "side_by_side", "stroke", "strip", "tear"]
