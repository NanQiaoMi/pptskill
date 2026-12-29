"""Join the dots: numbered dots, a line that has got as far as one of them, and a picture that can be guessed before it is done.

``trail`` draws a picture up to a dot. ``climbs`` compares numbers by how high a line of dots goes, ``stars`` counts, and ``joining``
gets further along the same picture with every step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PAPER, INK, BLUE, RED, GOLD = "#FDFEFF", "#14161F", "#1F3DFF", "#FF4B33", "#FFC21A"
MIST, DEEP, FAINT, FAINT_DARK, PALE = "#EDF1FF", "#152CC4", "#CBD1E0", "#AEB5C7", "#EBEEF5"

ELEPHANT: tuple[Point, ...] = ((91, 435), (96, 380), (120, 331), (126, 274), (142, 219), (176, 170), (224, 134), (279, 111), (338, 98), (399, 93), (460, 91), (521, 94), (582, 103), (641, 118), (697, 134), (743, 109), (797, 87), (854, 82), (907, 96), (950, 131), (976, 178), (991, 230), (1011, 279), (1052, 304), (1094, 288), (1114, 246), (1114, 197), (1111, 149), (1135, 112), (1172, 131), (1181, 183), (1181, 239), (1168, 295), (1135, 342), (1085, 369), (1030, 373), (978, 360), (930, 387), (891, 424), (880, 476), (882, 529), (887, 581), (884, 623), (830, 630), (778, 625), (771, 572), (760, 521), (706, 503), (649, 509), (592, 512), (534, 512), (477, 507), (420, 502), (407, 554), (403, 608), (353, 625), (300, 625), (253, 616), (248, 561), (233, 509), (198, 464), (159, 413))
_FIN = ((27, -134), (43, -94), (50, -48), (50, 0), (50, 44), (80, 84), (84, 138), (48, 112), (26, 146))
ROCKET: tuple[Point, ...] = ((0, -172), *_FIN, (0, 152), *((-x, y) for x, y in _FIN[::-1]))
BOAT: tuple[Point, ...] = ((-100, 34), (-52, 34), (-6, 34), (-6, -30), (-6, -100), (34, -52), (70, 0), (34, 14), (8, 34), (56, 34), (102, 34), (80, 66), (56, 92), (0, 92), (-56, 92), (-80, 66))
BULB: tuple[Point, ...] = ((-34, 118), (-36, 84), (-62, 52), (-88, 16), (-98, -28), (-90, -72), (-64, -108), (-24, -128), (22, -128), (62, -108), (90, -72), (98, -28), (88, 16), (62, 52), (36, 84), (34, 118), (30, 150), (0, 164), (-30, 150))
STAR: tuple[Point, ...] = tuple((r * math.sin(math.pi * i / 5), -r * math.cos(math.pi * i / 5)) for i in range(10) for r in (100 if i % 2 == 0 else 44,))


class DotlinkError(ValueError):
    """These dots cannot be joined; the message says what to change."""


@functools.lru_cache(maxsize=16)
def _digit(char: str) -> tuple[Shape, float]:
    """A digit one high, its left bottom corner at (0, 0), and how wide it is."""
    from glyph_shapes import extent, place, strokes  # noqa: PLC0415 - reads the font file

    parts = place(strokes(char, 5), 0, -1, 1)
    shape = Shape()
    for rings in parts:
        body = poly(rings[0])
        for hole in rings[1:]:
            body = body - poly(hole)
        shape = shape | body
    return shape, extent(parts)[2]


def number(value: int, x: float, y: float, high: float) -> Shape:
    """A number written next to a dot, its middle at (x, y)."""
    signs = [_digit(c) for c in str(value)]
    wide, out = sum(w for _, w in signs) * high + high * .12 * (len(signs) - 1), []
    at = x - wide / 2
    for shape, w in signs:
        out.append(Shape(shape.path.transform(high, 0, 0, high, at, y + high / 2)))
        at += w * high + high * .12
    return join(out)


def placed(picture: Sequence[Point], x: float, y: float, k: float) -> list[Point]:
    """A picture ``k`` times as large with its middle at (x, y)."""
    return [(x + u * k, y + v * k) for u, v in picture]


def outside(points: Sequence[Point], i: int, far: float) -> Point:
    """A place next to dot ``i``, on the outside of a picture that is drawn clockwise."""
    n = len(points)
    (a, b), (c, d) = points[(i - 1) % n], points[(i + 1) % n]
    long = math.hypot(c - a, d - b) or 1
    return points[i][0] + (d - b) / long * far, points[i][1] - (c - a) / long * far


def trail(paper, points: Sequence[Point], now: int, *, width: float = 11, line: str = BLUE, dot: str = INK, closed: bool = False, fill: str | None = None, marks: float = 0, here: str | None = None, only: Sequence[int] | None = None) -> None:
    """The dots of a picture, joined up to dot ``now``. ``closed`` goes back to the first one, ``fill`` paints it in; ``marks`` is how
    high the numbers next to the dots are and ``only`` which of them are written; ``here`` colours the dot the line has got to."""
    if not 0 <= now <= len(points):
        raise DotlinkError("连到第几个点，不能比点还多")
    if fill:
        put(paper, poly(points), fill)
    if now > 1:
        put(paper, stroke([*points[:now], *([points[0]] if closed else [])], width), line)
    put(paper, join(oval(x, y, width * .56, sides=12) for x, y in points[max(0, now if now > 1 else 0):]), dot) if now < len(points) or now <= 1 else None
    if now > 1:
        put(paper, join(oval(x, y, width * .27, sides=10) for x, y in points[:now]), PAPER)
    if here and now:
        put(paper, oval(*points[now - 1], width * 1.6, sides=36), here)
    if marks:
        ids = [i for i in (only or range(1, len(points) + 1)) if not (here and i == now)]
        for some, color in (([i for i in ids if i <= now], line), ([i for i in ids if i > now], dot)):
            if some:
                put(paper, join(number(i, *outside(points, i - 1, width * .6 + marks * 1.15), marks) for i in some), color)


def climbs(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A line of dots for each number, going up to exactly as high as the number is large; the one that matters is joined in blue, with a
    red dot on top. Returns the last dot of each: its middle and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise DotlinkError("要 2–7 个大于 0 的数")
    step, most, foot, spots, sheets = w / len(values), max(values), y + h - 8, [], []
    r = min(step * .13, 17)
    if step < 60 or (foot - y) * min(values) / most < 3 * r:
        raise DotlinkError("线太短或太挤，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, value in enumerate(values):
        mid, high, on, sheet = x + step * (i + .5), (foot - y) * value / most, focus is None or i + 1 == focus, Print()
        n = max(2, round((high - r) / min(46, h / 9)) + 1)
        sway = min(step * .26, 40)
        points = [(mid + (0 if k == n - 1 else sway * (1 if k % 2 else -1)), foot - r * .7 - (high - r * 1.7) * k / (n - 1)) for k in range(n)]
        put(sheet, stroke(points, r * .7), BLUE if on else FAINT)
        put(sheet, join(oval(a, b, r * .7, sides=14) for a, b in points[:-1]), BLUE if on else FAINT_DARK)
        put(sheet, oval(*points[-1], r, sides=30), RED if on else FAINT_DARK)
        spots.append((mid, foot - high))
        sheets.append(sheet)
    side_by_side(paper, sheets)
    paper.rect(x, foot, w, 8, INK)
    return spots


def star(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A star in a place ``w`` wide: joined and painted, or still ten dots."""
    points = placed(STAR, x, y + w * .02, w * .0042)
    if on:
        put(paper, join([poly(points), stroke([*points, points[0]], w * .06)]), BLUE)
        put(paper, join(oval(a, b, w * .014, sides=8) for a, b in points), PAPER)
    else:
        put(paper, poly(points), PALE)
        put(paper, join(oval(a, b, w * .035, sides=8) for a, b in points), FAINT_DARK)


def stars(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` stars in rows; the first ``lit`` have been joined, the rest are still dots. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise DotlinkError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 210, across)
    if wide < 16:
        raise DotlinkError("星星太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheets.append(Print())
        star(sheets[-1], a, b, wide, on=i < lit)
    side_by_side(paper, sheets)
    return spots


def joining(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same boat at every step, joined further each time; whole and painted at ``focus``, nothing but dots after it. Returns the
    middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise DotlinkError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise DotlinkError("focus 是第几步，从 1 数起")
    step, now, spots = w / count, focus or count, []
    k = min(step * .82 / 206, (h - 20) / 206)
    if k < .3:
        raise DotlinkError("地方太小，点挤在一起；把 box 放大")
    for i in range(count):
        mid, full = x + step * (i + .5), i == now - 1
        far = len(BOAT) if full else round(len(BOAT) * (.25 + .5 * i / max(1, now - 1))) if i < now else 0
        points = placed(BOAT, mid, y + h / 2 + 4 * k, k)
        trail(paper, points, far, width=max(4, 10 * k), dot=INK if i < now else FAINT_DARK, closed=full, fill=GOLD if full else None)
        spots.append((mid, y + h / 2 - 96 * k))
    return spots


__all__ = ["BLUE", "BOAT", "BULB", "DEEP", "DotlinkError", "ELEPHANT", "FAINT", "FAINT_DARK", "GOLD", "INK", "MIST", "PALE", "PAPER", "Print", "RED", "ROCKET", "STAR", "Trimmed", "blob", "climbs", "join", "joining", "number", "outside", "oval", "placed", "poly", "put", "rect", "side_by_side", "star", "stars", "stroke", "trail"]
