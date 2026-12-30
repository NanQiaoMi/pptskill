"""Black blocks and red wedges: something hard is split open from the middle.

``Tilt`` is a sheet of paper lying at an angle, on which blocks are drawn as if it were level. ``wedges`` compares numbers by how high
each wedge stands, ``splits`` counts blocks that have been split, and ``driving`` drives one wedge deeper with every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CREAM, INK, RED, CLAY, BRICK, CHALK = "#EFE5D0", "#16120E", "#C8201A", "#C9BA9C", "#A8140F", "#FFFDF6"


class ConstructivistError(ValueError):
    """The block cannot be split like this; the message says what to change."""


class Tilt:
    """Where things are on a sheet that lies at ``angle`` degrees with its corner at (x, y): along it, and across it."""

    def __init__(self, x: float, y: float, angle: float) -> None:
        self.x, self.y, self.angle = x, y, angle
        self.c, self.s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def __call__(self, u: float, v: float) -> Point:
        return self.x + u * self.c - v * self.s, self.y + u * self.s + v * self.c

    def poly(self, *points: Point) -> list[Point]:
        return [self(u, v) for u, v in points]

    def bar(self, u: float, v: float, long: float, high: float) -> list[Point]:
        return self.poly((u, v), (u + long, v), (u + long, v + high), (u, v + high))


def split(paper, x: float, y: float, w: float, h: float, deep: float, *, gap: float = 0.0, color: str = INK, wedge: str = RED, back: float = .34) -> None:
    """A block with a wedge driven in from above. ``deep`` says how far, from 0 to 1; at 1 its two halves come apart by ``gap``."""
    top, mid = y + h * back, x + w / 2
    if deep <= 0:
        paper.fill([(x, top), (x + w, top), (x + w, y + h), (x, y + h)], color)
        return
    half, tip = w * .24, top + (y + h - top) * deep
    if deep >= 1:
        lean = half + gap / 2
        paper.fill([(x - gap / 2, top), (mid - lean, top), (mid - gap / 2, y + h), (x - gap / 2, y + h)], color)
        paper.fill([(mid + lean, top), (x + w + gap / 2, top), (x + w + gap / 2, y + h), (mid + gap / 2, y + h)], color)
    else:
        put(paper, rect(x, top, w, y + h - top) - poly([(mid - half - 4, top - 1), (mid + half + 4, top - 1), (mid, tip + 5)]), color)
    wide = half * (1 + (top - y) / max(1.0, tip - top))
    wide = min(wide, w * .42)
    paper.fill([(mid - wide, y), (mid + wide, y), (mid + half - 2, top), (mid, tip), (mid - half + 2, top)], wedge)


def block(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small block in a place ``w`` wide: split by a wedge, or still whole."""
    a = w * .74
    if on:
        split(paper, x - a / 2, y - a / 2, a, a, .82, back=.2)
    else:
        paper.rect(x - a / 2, y - a * .3, a, a * .8, CLAY)


def wedges(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A wedge for each number, standing on its broad end, exactly as high as the number is large; the one that matters is red. Returns
    the middle of each and its tip."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ConstructivistError("要 2–7 个大于 0 的数")
    step, most, foot, spots = w / len(values), max(values), y + h - 14, []
    wide = min(step * .8, 210)
    if wide < 24 or (foot - y) * min(values) / most < 12:
        raise ConstructivistError("楔子太矮或太窄，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, value in enumerate(values):
        mid, top = x + step * (i + .5), foot - (foot - y) * value / most
        paper.fill([(mid - wide / 2, foot), (mid + wide * .16, top), (mid + wide / 2, foot)], RED if focus is None or i + 1 == focus else INK)
        spots.append((mid + wide * .16, top))
    paper.rect(x, foot, w, 14, INK)
    return spots


def splits(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` blocks in rows; the first ``lit`` have been split, the rest are whole and pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ConstructivistError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 200, across)
    if wide < 16:
        raise ConstructivistError("方块太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheets.append(Print())
        block(sheets[-1], a, b, wide, on=i < lit)
    side_by_side(paper, sheets)
    return spots


def driving(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same block at every step, the wedge deeper in each time; at ``focus`` it comes apart, after that it is still whole and pale.
    Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ConstructivistError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ConstructivistError("focus 是第几步，从 1 数起")
    step, now, spots = w / count, focus or count, []
    wide = min(step * .7, h * .8)
    if wide < 50:
        raise ConstructivistError("地方太小，看不出劈到哪；把 box 放大")
    for i in range(count):
        mid, deep = x + step * (i + .5), 1 if i == now - 1 else .3 + .5 * i / max(1, now - 1) if i < now else 0
        split(paper, mid - wide / 2, y, wide, h, deep, gap=wide * .2 if deep == 1 else 0, color=INK if deep else CLAY)
        spots.append((mid, y))
    return spots


__all__ = ["BRICK", "CHALK", "CLAY", "CREAM", "ConstructivistError", "INK", "Print", "RED", "Shape", "Tilt", "Trimmed", "block", "driving", "join", "oval", "poly", "put", "rect", "side_by_side", "split", "splits", "wedges"]
