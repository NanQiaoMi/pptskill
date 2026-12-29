"""Coffee, drop by drop: a lot goes in at the top, and what comes out below is the best of it.

``dripper``, ``pot`` and ``kettle`` are the set on the counter. ``sieve`` draws a funnel whose layers are exactly as wide as their
numbers, ``pots`` compares by how full they are, ``beans`` counts, and ``pouring`` fills one cup after another.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

MOCHA, LATTE, INK, CREAM, HONEY, WHITE = "#5F3224", "#744232", "#2A110A", "#FFF6E6", "#FFC98A", "#FFFFFF"
COUNTER, EDGE, PAPER, FOLD, WET, FOAM = "#3B1D14", "#8F5A3C", "#FFF6E6", "#E3CDAC", "#8A5230", "#C98B52"
HOLDER, HOLDER_DARK, GLASS, RIM, BREW, DROP = "#F7B267", "#D98B3F", "#A77F6A", "#F2DCCB", "#3A160A", "#C9702F"
STEEL, STEEL_DARK, SHINE, WATER = "#36A79F", "#23807A", "#8FE0D8", "#CFF4FF"
ROAST, ROAST_DARK, SEAM, RAW, RAW_SEAM = "#C07C48", "#8A5230", "#3A1B10", "#7F5443", "#5F3224"
LAYERS = ("#F7B267", "#E39A52", "#CC8140", "#B26A32", "#965426", "#7A411C", "#5E3014")


class CoffeeError(ValueError):
    """The coffee cannot do this; the message says what to change."""


def bean(paper, x: float, y: float, size: float, turn: float = 0.0, *, raw: bool = False, fine: int = 4) -> None:
    """A bean ``size`` long with its middle on (x, y); ``turn`` in degrees. A ``raw`` one is as dark as the ground."""
    p = Turned(paper, x, y, size / 40, math.radians(turn))
    whole = oval(0, 0, 20, 14, 6 + 4 * fine)
    put(p, whole, RAW if raw else ROAST)
    if not raw and size > 30:
        put(p, whole - whole.move(-2.5, -3), ROAST_DARK)
    put(p, stroke([(-17 + 34 * i / (2 * fine), -4.4 * math.sin(math.tau * i / (2 * fine))) for i in range(2 * fine + 1)], 3.4, fine=fine), RAW_SEAM if raw else SEAM)


def counter(paper, y: float, x0: float = 0, x1: float = 1280, foot: float = 720) -> None:
    paper.rect(x0, y, x1 - x0, foot - y, COUNTER)
    paper.rect(x0, y, x1 - x0, 8, EDGE)


def dripper(paper, x: float, top: float, k: float = 1.0, *, level: float = .8) -> None:
    """A paper filter in its holder, 392 wide and 262 high at ``k`` = 1, filled up to ``level``."""
    p = Turned(paper, x, top, k)
    whole = poly([(-172, 0), (172, 0), (30, 224), (-30, 224)])
    put(p, whole, PAPER)
    if level > 0:
        y = 224 * (1 - level)
        put(p, whole & rect(-200, y, 400, 300), WET)
        put(p, whole & rect(-200, y, 400, 12), FOAM)
        put(p, join(stroke([(u, 8), (u * .2, 220)], 4) for u in (-120, -60, 60, 120)) & whole & rect(-200, y + 12, 400, 300), mix(WET, INK, .4))
    put(p, join(stroke([(u, 2), (u * .86, 44)], 4) for u in (-130, -86, -42, 42, 86, 130)) & rect(-200, 0, 400, 224 * (1 - level) - 2 if level < .98 else 1), FOLD)
    holder = poly([(-196, 28), (-168, 28), (-26, 232), (-50, 232)]) | poly([(196, 28), (168, 28), (26, 232), (50, 232)]) | rect(-60, 228, 120, 20, 6) | rect(-118, 246, 236, 16, 8)
    put(p, holder, HOLDER)
    put(p, holder & rect(0, 0, 300, 400), HOLDER_DARK)


def pot(paper, x: float, foot: float, k: float = 1.0, *, level: float = .36, drop: bool = False, handle: bool = True, brew: str = BREW) -> None:
    """A glass pot 280 wide and 198 high at ``k`` = 1; the coffee stands ``level`` of the way up."""
    p = Turned(paper, x, foot, k)
    if handle:
        put(p, stroke([(104, -140), (186, -140), (190, -62), (134, -36)], 15, smooth=True), "#C9A58E")
    whole = drawn("M-74 -198H74L70 -166C140 -128 150 -58 128 -16Q120 0 100 0H-100Q-120 0 -128 -16C-150 -58 -140 -128 -70 -166Z", 10)
    put(p, whole, GLASS)
    if level > 0:
        put(p, whole & rect(-160, -198 * level, 320, 300), brew)
        put(p, whole & rect(-160, -198 * level, 320, 10), HOLDER_DARK)
    put(p, whole - (whole.move(7, 0) & whole.move(-7, 0) & whole.move(0, -7)), RIM)
    put(p, stroke([(-106, -108), (-118, -68), (-108, -28)], 9, smooth=True), PAPER)
    if drop:
        put(p, oval(0, -134, 7, 11, 16), DROP)


def kettle(paper, x: float, y: float, k: float = 1.0, *, pour: float = 120) -> None:
    """A kettle whose spout ends at (x, y); the water falls ``pour`` further down."""
    p = Turned(paper, x, y, k)
    if pour:
        put(p, stroke([(10, 2), (-6, 14), (-8, 40), (-8, pour / k)], 13, smooth=True), WATER)
    put(p, stroke([(376, 20), (424, 32), (418, 112), (384, 130)], 20, smooth=True), STEEL_DARK)
    put(p, stroke([(148, 130), (78, 122), (86, 26), (20, 0)], 22, smooth=True), "#2C908A")
    body = drawn("M158 -14H344Q360 -14 362 2L378 142Q380 162 360 162H148Q128 162 130 142L142 2Q144 -14 158 -14Z", 8)
    put(p, body, STEEL)
    put(p, body - body.move(-16, -10), STEEL_DARK)
    put(p, rect(166, -30, 172, 18, 8), STEEL_DARK)
    put(p, oval(252, -38, 14, sides=24), "#FFD9A0")
    put(p, rect(160, 12, 12, 96, 6), SHINE)


def cup(paper, x: float, foot: float, k: float = 1.0, *, full: bool = True, steam: bool = False) -> None:
    """A cup on its saucer, 230 wide and 130 high at ``k`` = 1; an empty one is only its dark shape."""
    p = Turned(paper, x, foot, k)
    side, edge = (CREAM, FOLD) if full else (RAW, RAW)
    put(p, stroke([(74, -96), (124, -104), (122, -52), (60, -38)], 14, smooth=True), edge)
    whole = drawn("M-88 -122H88Q86 -30 40 -14H-40Q-86 -30 -88 -122Z", 8)
    put(p, whole, side)
    if full:
        put(p, whole - whole.move(-12, 0), edge)
        put(p, whole & rect(-100, -122, 200, 17), BREW)
    put(p, rect(-112, -14, 224, 14, 7), side)
    if steam:
        put(p, join(stroke([(u, -142), (u - 10, -164), (u + 8, -184), (u, -206)], 8, smooth=True) for u in (-30, 26)), RIM)


def sieve(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[tuple[float, float, float]]:
    """A funnel: one layer for each number, exactly as wide as the number is large, darker and darker. Returns the middle height of each
    layer and its two ends."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise CoffeeError("要 2–7 个大于 0 的数")
    row, most = h / len(values), max(values)
    if row < 34 or w * min(values) / most < 8 or w < 120:
        raise CoffeeError("漏斗太小，看不清；少放几层、把 box 放大，或者别把相差太多的数放在一起")
    mid, out, thick = x + w / 2, [], row * .74
    half = [w * v / most / 2 for v in values]
    for i, a in enumerate(half):
        top = y + row * i
        if i + 1 < len(half):
            b = half[i + 1]
            put(paper, poly([(mid - a, top + thick - 1), (mid + a, top + thick - 1), (mid + b, top + row + 1), (mid - b, top + row + 1)]), LATTE)
        layer = rect(mid - a, top, 2 * a, thick, min(9, a))
        color = CREAM if focus == i + 1 else LAYERS[min(i, 6)]
        put(paper, layer, color)
        if a > 30:
            put(paper, layer & rect(mid - a, top + thick * .82, 2 * a, thick), mix(color, INK, .2))
        out.append((top + thick / 2, mid - a, mid + a))
    return out


def pots(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A straight glass for each number, filled exactly as high as the number is large. Returns the middle of each and the top of
    its glass."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise CoffeeError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    wide, tall, foot = min(step * .56, 190), (h - 12) * .9, y + h - 12
    if wide < 24 or tall * min(values) / most < 8:
        raise CoffeeError("杯子太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        glass = rect(mid - wide / 2, y, wide, h - 12, 12)
        put(sheet, glass, LATTE)
        brew = glass & rect(mid - wide, foot - high, 2 * wide, high)
        put(sheet, brew, HOLDER if on else GLASS)
        put(sheet, brew & rect(mid + wide * .32, foot - high, wide, high), HOLDER_DARK if on else "#8E6856")
        put(sheet, rect(mid - wide * .38, foot - high + 12, wide * .07, max(4, min(high - 24, high * .5)), 4), CREAM if on else RIM)
        sheets.append(sheet)
        out.append((mid, y))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), EDGE)
    return out


def beans(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` beans in rows; the first ``lit`` are roasted, the rest are hardly to be seen. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise CoffeeError("要 1–100 颗，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, .8, 150, across)
    if wide < 16:
        raise CoffeeError("豆子太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        bean(sheet, a, b, wide * .84, -28 + 14 * ((i * 7) % 5), raw=i >= lit, fine=4 if wide > 60 else 3)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def pouring(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A cup for each step: full up to ``focus``, where the kettle is just pouring, and still empty after it. Returns the middle of each
    and the top of its cup."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise CoffeeError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise CoffeeError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .8 / 230, (h - 20) / 330)
    if k < .26:
        raise CoffeeError("地方太小，杯子看不清；把 box 放大")
    foot, out = y + (h + 330 * k) / 2 - 8, []
    flip = x + step * (now - .5) + 330 * k > x + w  # at the end of the row the kettle stands over the cup before it
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        cup(paper, mid, foot, k, full=i <= now, steam=i < now - flip)
        out.append((mid, foot - 122 * k))
    mid = x + step * (now - .5)
    sheet = Turned(paper, mid, foot - 286 * k, 1, 0, flip)
    kettle(sheet, 8 * k * .72, 0, k * .72, pour=172 * k)
    put(paper, rect(x, foot, w, 8, 4), EDGE)
    return out


__all__ = ["COUNTER", "CREAM", "CoffeeError", "EDGE", "GLASS", "HOLDER", "HONEY", "INK", "LATTE", "MOCHA", "RAW", "ROAST", "WHITE", "bean", "beans", "counter", "cup", "dripper", "kettle", "pot", "pots", "pouring", "side_by_side", "sieve"]
