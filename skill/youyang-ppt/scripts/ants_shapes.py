"""Ants: each carries a little, and together they carry the whole thing away.

``ant`` holds something up or walks empty-handed, ``biscuit`` is the big piece and ``crumb`` a small one. ``piles`` compares numbers by
the height of what an ant holds up, ``crew`` counts, and ``line_up`` shows how far along the row they have picked everything up.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PEACH, PALE, SUN, INK, WINE, WHITE = "#FFB184", "#FFD5B8", "#FFC7A3", "#3F1020", "#860C1C", "#FFFFFF"
ANT, SHINE, SOIL, SOIL_DARK, SOIL_DEEP = "#4A1526", "#7A2A3C", "#D9582F", "#BD4522", "#8E3015"
DOUGH, DOUGH_DARK, CRUST, CHIP, CHIP_LIGHT = "#E9A659", "#CF8840", "#A8622A", "#5A2A1C", "#9A5A40"
LEAF, LEAF_DARK, LEAF_LIGHT, FADED = "#4E9A3C", "#35742B", "#8CCB6A", "#E58F62"
REACH = 112.0  # how high above its feet an ant holds things


class AntsError(ValueError):
    """The ants cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=16)
def _ant(hold: bool, fine: int, step: int) -> Shape:
    legs = [stroke(q, 6.4, fine=fine) for q in (((-14, -40), (-34 + step, -26), (-44 + step, -2)), ((0, -40), (-4 - step, -22), (-8 - step, -2)), ((12, -42), (30 + step, -24), (34 + step, -2)))]
    arms = [stroke(q, 6.4, fine=fine) for q in ((((14, -52), (6, -82), (14, -108)), ((20, -52), (38, -80), (44, -108))) if hold else (((16, -46), (44, -34), (54, -14)),))]
    feelers = [stroke(q, 4.6, smooth=True, fine=fine) for q in (((48, -80), (58, -100), (74, -100)), ((54, -76), (70, -88), (84, -84)))]
    n = 8 + 4 * fine
    return join([*legs, *arms, *feelers, oval(-44, -46, 34, 24, n, math.radians(-12)), oval(0, -46, 20, 15, n), oval(40, -62, 24, 22, n)])


def ant(paper, x: float, foot: float, k: float = 1.0, *, hold: bool = True, step: int = 0, flip: bool = False, color: str = ANT) -> None:
    """An ant with its middle on ``x`` and its feet on ``foot``, 162 long at ``k`` = 1, looking to the right. With ``hold`` it holds up
    what is ``REACH`` * k above its feet."""
    p, fine = Turned(paper, x, foot, k, 0, flip), 14 if k > 2 else 5 if k > .6 else 3 if k > .3 else 2
    put(p, _ant(hold, fine, step), color)
    if color != ANT:
        return
    put(p, oval(-50, -54, 18, 9, 8 + 3 * fine, math.radians(-14)), SHINE)
    put(p, oval(48, -66, 7, sides=6 + 2 * fine), WHITE)
    if k > .3:
        put(p, oval(50, -66, 3.4, sides=10), ANT)


def crumb(paper, x: float, foot: float, size: float, *, color: str = DOUGH) -> None:
    """A piece broken off, ``size`` wide, standing on ``foot``."""
    p = Turned(paper, x, foot, size / 100)
    whole = poly([(-48, -16), (-50, -40), (-34, -58), (-12, -66), (14, -64), (30, -50), (46, -44), (50, -20), (36, -4), (10, -6), (-8, 0), (-34, -2)])
    put(p, whole, color)
    if color == DOUGH:
        put(p, whole - whole.move(-6, -9), CRUST)
        put(p, oval(-24, -38, 9, 7, 12) | oval(20, -26, 9, 7, 12), CHIP)


def biscuit(paper, x: float, y: float, r: float, *, bites: bool = True) -> None:
    """The whole big piece, ``r`` from its middle to its edge, one corner already gone."""
    p, whole = Turned(paper, x, y, r / 196), oval(0, 0, 196, sides=80)
    if bites:
        whole = whole - oval(-150, -150, 58) - oval(-84, -196, 46) - oval(-196, -84, 44)
    put(p, whole.move(0, 12), CRUST)
    put(p, whole, DOUGH)
    put(p, whole - whole.move(-14, -16), DOUGH_DARK)
    for a, b, size, turn in ((-70, -60, 24, 20), (40, -120, 26, -10), (110, -40, 24, 40), (10, -20, 28, 10), (-120, 30, 22, -30), (-40, 80, 26, 30), (60, 70, 24, -20), (130, 60, 20, 10), (-10, 150, 22, 0), (-100, 120, 20, 20), (76, 140, 20, 50)):
        put(p, oval(a, b, size, size * .82, 24, math.radians(turn)), CHIP)
        put(p, oval(a - size * .3, b - size * .3, size * .3, size * .2, 12), CHIP_LIGHT)


def tray(paper, x: float, y: float, w: float) -> None:
    """The leaf they carry it on; its hollow is at ``y`` in the middle."""
    p, whole = Turned(paper, x, y, w / 608), drawn("M-304 -40C-210 6 -100 2 0 0S210 6 304 -52C256 22 136 32 0 32S-240 28 -304 -40Z", 10)
    put(p, whole, LEAF)
    put(p, whole - whole.move(0, -12), LEAF_DARK)


def ground(paper, y: float, x0: float = 0, x1: float = 1280, foot: float = 720) -> None:
    line = [(x0 + (x1 - x0) * i / 20, y + 5 * math.sin(i * .8)) for i in range(21)]
    put(paper, poly([*line, (x1, foot), (x0, foot)]), SOIL)
    if foot - y > 60:
        put(paper, poly([(a, b + (foot - y) * .52 + 4 * math.sin(a / 200)) for a, b in line] + [(x1, foot), (x0, foot)]), SOIL_DARK)


def hill(paper, x: float, foot: float, k: float = 1.0) -> None:
    """Their home, 260 wide: a heap with a hole."""
    p, whole = Turned(paper, x, foot, k), drawn("M-130 0Q-96 -30 -66 -92Q-30 -132 0 -132T66 -92Q96 -30 130 0Z", 8)
    put(p, whole, SOIL)
    put(p, whole - whole.move(-12, -6), SOIL_DARK)
    put(p, drawn("M-34 0Q-34 -62 0 -62T34 0Z", 8), ANT)


def piles(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """For each number an ant that holds up a pile, and the pile is exactly as high as the number is large; the one at ``focus`` is of
    biscuits, the rest are pale. Returns the middle of each and the top of its pile."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise AntsError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    k = min(step * .76 / 166, h * .34 / 116, 1.3)
    tall, foot = h - REACH * k - 4, y + h - 4
    if k < .22 or tall * min(values) / most < 6:
        raise AntsError("蚂蚁太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, thick = [], [], max(16.0, tall / 12)
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        base, wide, n = foot - REACH * k, min(step * .56, 210), max(1, round(tall * v / most / thick))
        for j in range(n):
            layer = rect(mid - wide / 2 + (5 if j % 2 else -5) * k, base - high * (j + 1) / n, wide, high / n, min(high / n, 40) * .42)
            put(sheet, layer, (DOUGH if j % 2 else DOUGH_DARK) if on else (PALE if j % 2 else SUN))
            if on:
                put(sheet, layer & rect(mid - wide, base - high * j / n - high / n * .26, wide * 2, high / n * .26), CRUST)
        ant(sheet, mid - 28 * k, foot, k, step=(i % 3) * 4 - 4)
        sheets.append(sheet)
        out.append((mid, base - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot - 2, w, 8, 4), SOIL_DARK)
    return out


def crew(paper, count: int, lit: int, box: Box, *, across: int | None = None, faded: str | None = None) -> list[Point]:
    """``count`` ants in rows; the first ``lit`` carry a crumb, the rest have nothing, or are ``faded``. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise AntsError("要 1–100 只，搬着东西的不能比一共的多")
    spots, wide, _ = grid(count, box, .92, 190, across)
    if wide < 28:
        raise AntsError("蚂蚁太小，数不清；把 box 放大")
    k, sheets = wide * .9 / 166, []
    for i, (a, b) in enumerate(spots):
        sheet, on, foot = Print(), i < lit, b + wide * .42
        if on:
            crumb(sheet, a + 24 * k, foot - (REACH - 7) * k, 76 * k)
        ant(sheet, a - 4 * k, foot, k, hold=on, color=ANT if on or not faded else faded)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def line_up(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A piece for each step along the ground: up to ``focus`` an ant has picked it up, after that it still lies there; their home is at
    the end. Returns the middle of each step and the top of what is there."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise AntsError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise AntsError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .8 / 166, (h - 40) / 196)
    if k < .3:
        raise AntsError("地方太小，蚂蚁看不清；把 box 放大")
    foot, out = y + (h + 196 * k) / 2 - 8, []
    ground(paper, foot - 2, x, x + w, min(y + h, foot + 34))
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        if i <= now:
            big = 1.25 if i == now else .9
            crumb(paper, mid + 26 * k, foot - (REACH - 7) * k, 92 * k * big)
            ant(paper, mid - 4 * k, foot, k, step=(i % 3) * 4 - 4)
            out.append((mid, foot - 196 * k))
        elif i == count:
            hill(paper, mid, foot, k * .7)
            out.append((mid, foot - 100 * k))
        else:
            crumb(paper, mid, foot, 82 * k)
            out.append((mid, foot - 60 * k))
    return out


__all__ = ["ANT", "AntsError", "DOUGH", "FADED", "INK", "PALE", "PEACH", "REACH", "SUN", "WHITE", "WINE", "ant", "biscuit", "crew", "crumb", "ground", "hill", "line_up", "mix", "piles", "side_by_side", "tray"]
