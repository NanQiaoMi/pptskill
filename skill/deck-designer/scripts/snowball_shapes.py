"""A snowball that grows as it rolls: how large it is, is the number.

``ball`` is one snowball resting on the snow, ``penguin`` pushes it or stands by. ``rolls`` compares numbers by the size of each ball
(its face, not its width, is as large as the number), ``snowmen`` counts, and ``rolling`` lets one ball grow at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

SKY, PALE, INK, RED, RED_DARK, HILL = "#C6E2F6", "#E2F0FA", "#16294A", "#E5383B", "#B8242B", "#A9CDEB"
SNOW, SNOW_SHADE, SNOW_DEEP, SWIRL, ICE, ICE_SHADE, ICE_DEEP, SHADOW = "#FFFFFF", "#BBD6EE", "#94BADB", "#D3E5F4", "#8DB9DD", "#6C9DC7", "#5688B5", "#B0CEE6"
COAT, COAT_DARK, BEAK, PINE, PINE_DARK, BARK = "#1F3A5F", "#142845", "#F59B23", "#2E6E73", "#1F5459", "#7A4A2C"
SIDES = {SNOW: (SNOW_SHADE, SNOW_DEEP, SWIRL), ICE: (ICE_SHADE, ICE_DEEP, "#A9CDE9"), RED: (RED_DARK, "#8F1A20", "#F2787A")}


class SnowballError(ValueError):
    """The snowball cannot do this; the message says what to change."""


def ball(paper, x: float, foot: float, r: float, *, color: str = SNOW, bits: bool = False) -> None:
    """A snowball of radius ``r`` that rests exactly on ``foot``; ``bits`` are the leaves and the twig it has picked up."""
    if r < 6:
        raise SnowballError("雪球太小，看不见；把 r 放大")
    if color not in SIDES:
        raise SnowballError("雪球只有白、冰蓝、红三种颜色")
    y, (shade, deep, swirl) = foot - r, SIDES[color]
    whole = oval(x, y, r, sides=max(24, min(72, int(r / 2) + 20)))
    put(paper, whole, color)
    put(paper, whole - whole.move(-r * .10, -r * .12), shade)
    put(paper, whole - whole.move(-r * .04, -r * .055), deep)
    if r >= 26:
        for i, (long, thick) in enumerate(((.40, .045), (.31, .045), (.21, .038))):
            a, b = x - r * (.36 - .18 * i), y - r * (.28 - .28 * i)
            line = [(a + r * long * math.cos(t), b + r * long * .66 * math.sin(t)) for t in (3.4, 3.9, 4.4, 4.9, 5.4)]
            put(paper, stroke(line, max(2.5, r * thick), smooth=True, fine=4), swirl)
    if bits:
        put(paper, oval(x + r * .47, y + r * .21, r * .10, r * .043, 20, math.radians(-30)), "#F2A03D")
        put(paper, oval(x - r * .34, y + r * .52, r * .085, r * .038, 20, math.radians(24)), "#E4572E")
        put(paper, stroke([(x + r * .16, y - r * .64), (x + r * .33, y - r * .71)], r * .032) | stroke([(x + r * .245, y - r * .68), (x + r * .255, y - r * .77)], r * .027), BARK)


def penguin(paper, x: float, foot: float, k: float = 1.0, *, push: bool = False, turn: float = 0.0, flip: bool = False) -> None:
    """A penguin with a red scarf, 196 high at ``k`` = 1, its feet on ``foot``; it looks to the right. ``push`` puts its wings out."""
    p = Turned(paper, x, foot, k, turn, flip)
    for u in (-22, 26):
        put(p, oval(u, -8, 26, 8 if push else 9, 20), BEAK)
    body = blob([(-52, -60), (-40, -150), (0, -196), (42, -150), (54, -60), (30, -8), (-30, -8)], 7)
    put(p, body, COAT)
    put(p, body - body.move(-9, -6), COAT_DARK)
    put(p, blob([(-18, -56), (-8, -120), (24, -132), (46, -100), (44, -50), (20, -16), (-6, -20)]), SNOW)
    put(p, blob([(2, -158), (18, -176), (36, -162), (38, -140), (14, -136)]), SNOW)
    put(p, oval(22, -158, 6, 7, 16), "#14233A")
    put(p, oval(24, -161, 2, sides=8), SNOW)
    put(p, poly([(36, -156), (66, -146), (36, -138)]), BEAK)
    if push:
        put(p, blob([(-46, -126), (-96, -138), (-112, -112), (-50, -108)]), RED_DARK)
    else:
        put(p, poly([(-40, -114), (-12, -112), (-16, -58), (-44, -62)]), RED_DARK)
    put(p, poly([(-46, -134), (44, -134), (47, -112), (-50, -112)]), RED)
    put(p, stroke([(18, -92), (64, -96), (104, -118)], 24, smooth=True) if push else blob([(-46, -108), (-26, -104), (-30, -60), (-58, -34), (-60, -66)]), COAT if push else COAT_DARK)


def pine(paper, x: float, foot: float, k: float = 1.0) -> None:
    """A fir with snow on it, 160 high at ``k`` = 1."""
    p = Turned(paper, x, foot, k)
    put(p, rect(-6, -24, 12, 24), BARK)
    for up, wide in ((-22, 60), (-60, 48), (-94, 34)):
        tree = poly([(-wide, up), (wide, up), (0, up - 66)])
        put(p, tree, PINE)
        put(p, tree & rect(0, -200, 100, 200), PINE_DARK)
        put(p, poly([(-wide * .42, up - 38), (0, up - 66), (wide * .42, up - 38), (wide * .2, up - 30), (0, up - 40), (-wide * .2, up - 30)]), SNOW)


def snowman(paper, x: float, foot: float, k: float = 1.0, *, scarf: str | None = RED) -> None:
    """A snowman 82 wide and 134 high at ``k`` = 1; without a scarf it is only a pale shape."""
    p = Turned(paper, x, foot, k)
    low, head = oval(0, -39, 39, sides=36), oval(0, -92, 27, sides=30)
    if not scarf:
        put(p, low | head, ICE)
        put(p, (low | head) - (low | head).move(-6, -6), ICE_SHADE)
        return
    for part in (low, head):
        put(p, part, SNOW)
        put(p, part - part.move(-6, -6), SNOW_DEEP)
    put(p, rect(-27, -116, 54, 7, 3) | rect(-17, -134, 34, 22, 3), COAT)
    put(p, poly([(8, -68), (24, -70), (28, -38), (13, -36)]), RED_DARK if scarf == RED else scarf)
    put(p, rect(-27, -76, 54, 14, 6), scarf)
    put(p, join([oval(-9, -98, 3.6, sides=10), oval(11, -98, 3.6, sides=10), oval(-3, -46, 4, sides=10), oval(-3, -26, 4, sides=10)]), COAT)
    put(p, poly([(-1, -94), (-1, -85), (24, -87)]), BEAK)


def _sizes(values: Sequence[float]) -> list[float]:
    most = max(values)
    return [math.sqrt(v / most) for v in values]


def rolls(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A snowball for each number, its face as large as the number, all on one line; the one at ``focus`` is fresh white, the others
    are ice blue. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise SnowballError("要 2–7 个大于 0 的数")
    n, shares = len(values), _sizes(values)
    gap, least, r = w / n * .08, w / n * .58, (h - 8) / 2
    while sum(max(2 * r * s, least) for s in shares) + gap * (n - 1) > w:
        r *= .985
    if r * min(shares) < 14:
        raise SnowballError("雪球太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    rooms = [max(2 * r * s, least) for s in shares]
    spare, foot = (w - sum(rooms)) / n, y + h - 8
    out, sheets, left = [], [], x
    for i, (s, room) in enumerate(zip(shares, rooms, strict=True), 1):
        mid, sheet = left + (room + spare) / 2, Print()
        ball(sheet, mid, foot, r * s, color=SNOW if focus in (None, i) else ICE, bits=i == focus)
        sheets.append(sheet)
        out.append((mid, foot - 2 * r * s))
        left += room + spare
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 8, 4), SNOW)
    return out


def snowmen(paper, count: int, lit: int, box: Box, *, scarves: tuple[str | None, str | None] = (RED, None), across: int | None = None) -> list[Point]:
    """``count`` snowmen in rows, the first ``lit`` with a hat and the first scarf, the rest with the second. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise SnowballError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.42, 150, across)
    if wide < 24:
        raise SnowballError("雪人太小，数不清；把 box 放大")
    k, sheets = wide * .82 / 82, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        snowman(sheet, a, b + 67 * k, k, scarf=scarves[0] if i < lit else scarves[1])
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(a, b + 67 * k) for a, b in spots]


def rolling(paper, count: int, box: Box, *, focus: int | None = None, plain: str = HILL) -> list[Point]:
    """A snowball for each step, every one larger than the last: the penguin stands on the one at ``focus``, those to come are only a
    shape in ``plain``. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise SnowballError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise SnowballError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .46, (h - 8) / 3.2) / 1.0
    if k < 34:
        raise SnowballError("地方太小，雪球看不清；把 box 放大")
    foot, sheets, out = y + h - 8, [], []
    for i in range(1, count + 1):
        sheet, mid, r = Print(), x + step * (i - .5), k * (.45 + .55 * (i - 1) / (count - 1))
        if i <= now:
            ball(sheet, mid, foot, r, bits=i == focus)
        else:
            put(sheet, oval(mid, foot - r, r, sides=60), plain)
        if i == focus:
            penguin(sheet, mid, foot - 2 * r + 3, k * 1.15 / 196)
        sheets.append(sheet)
        out.append((mid, foot - 2 * r))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 8, 4), SNOW)
    return out


def slope(paper, x0: float, y0: float, x1: float, y1: float, foot: float = 720) -> None:
    """Snow that falls from (x0, y0) to (x1, y1), down to ``foot``."""
    put(paper, poly([(x0, y0), (x1, y1), (x1, foot), (x0, foot)]), SNOW)


def groove(paper, start: Point, end: Point, r0: float, r1: float) -> None:
    """The track a ball has left, wider the larger it got."""
    (ax, ay), (bx, by) = start, end
    put(paper, poly([(ax, ay), (bx, by), (bx, by + r1 * .2), (ax, ay + r0 * .2)]), "#C3DDF1")
    put(paper, poly([(ax, ay), (bx, by), (bx, by + r1 * .06), (ax, ay + r0 * .06)]), "#A5C8E4")


def flakes(paper, spots: Sequence[tuple[float, float, float]]) -> None:
    put(paper, join(oval(a, b, r, sides=14) for a, b, r in spots), SNOW)


def hills(paper, line: Sequence[Point], foot: float, color: str = HILL) -> Shape:
    shape = blob([*line, (line[-1][0] + 80, foot + 120), (line[0][0] - 80, foot + 120)], 8)
    put(paper, shape, color)
    return shape


__all__ = ["HILL", "ICE", "INK", "PALE", "RED", "SKY", "SNOW", "SnowballError", "ball", "flakes", "groove", "hills", "penguin", "pine", "rolling", "rolls", "side_by_side", "slope", "snowman", "snowmen"]
