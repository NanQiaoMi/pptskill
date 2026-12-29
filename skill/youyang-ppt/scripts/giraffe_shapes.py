"""A giraffe against a ruler: how tall it is, is the number.

``grown`` is a whole giraffe exactly as high as it is told, ``ruler`` stands beside it. ``necks`` compares numbers by how high each
head reaches from behind a hedge, ``birds`` counts small birds on their wires, and ``taller`` lets one giraffe grow at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PINK, BLUSH, PLUM, NAVY, GROUND, GROUND_DARK, SHADOW = "#FF8FA6", "#FFB3C0", "#4A1326", "#17347F", "#D9506E", "#B83A57", "#EE7390"
COAT, COAT_DARK, SPOT, HOOF, MUZZLE, EAR = "#FFC53D", "#DE9414", "#B5562A", "#5B2333", "#FFE3A6", "#FF9EB0"
BLUE, BLUE_DARK, CREAM, CREAM_DARK, LEAF, LEAF_DARK, LEAF_LIGHT = "#2C63D6", "#1C459E", "#FFF6E2", "#E2CFA8", "#3E9A63", "#2A7348", "#7CC48F"
DARK = {BLUE: BLUE_DARK, CREAM: CREAM_DARK, COAT: COAT_DARK}
LEAST = 440.0  # a giraffe is never less high than this before it is scaled: its neck would be gone


_SIX = ((15, 0), (6, 6), (2, 16), (4, 25), (10, 28), (17, 24), (18, 18), (12, 12), (4, 16))
# The figures on the ruler, 20 by 28: lines to follow with a round pen, and whether they are soft.
_FIGURES: dict[str, tuple[tuple[tuple[Point, ...], bool], ...]] = {
    "0": ((((10, 0), (17, 5), (18, 14), (17, 23), (10, 28), (3, 23), (2, 14), (3, 5), (10, 0)), True),),
    "1": ((((4, 6), (12, 0), (12, 28)), False),),
    "2": ((((2, 8), (4, 2), (10, 0), (17, 3), (17, 10), (12, 17)), True), (((12, 17), (2, 28), (18, 28)), False)),
    "3": ((((2, 3), (9, 0), (16, 3), (16, 10), (8, 13)), True), (((8, 13), (17, 16), (18, 23), (10, 28), (2, 25)), True)),
    "4": ((((14, 28), (14, 0), (1, 20), (19, 20)), False),),
    "5": ((((17, 0), (5, 0), (4, 12)), False), (((4, 12), (12, 11), (18, 18), (15, 26), (8, 28), (1, 25)), True)),
    "6": ((_SIX, True),),
    "7": ((((2, 0), (18, 0), (8, 28)), False),),
    "8": ((((10, 0), (16, 3), (16, 10), (10, 13), (4, 10), (4, 3), (10, 0)), True), (((10, 13), (18, 17), (17, 25), (10, 28), (3, 25), (2, 17), (10, 13)), True)),
    "9": ((tuple((20 - a, 28 - b) for a, b in _SIX), True),),
}


class GiraffeError(ValueError):
    """The giraffe cannot do this; the message says what to change."""


def _spots(places: Sequence[tuple[float, float, float, float]]) -> Shape:
    return join(blob([(x + r * math.cos(i * math.pi / 3 + x) * (1 + .16 * ((i * 7 + int(abs(x))) % 3 - 1)), y + r * q * math.sin(i * math.pi / 3 + x)) for i in range(6)], 3) for x, y, r, q in places)


def _neck_spots(top: float, end: float, lean: float) -> list[tuple[float, float, float, float]]:
    """Spots down a neck from ``top`` to ``end``, that moves ``lean`` to the right on its way."""
    n = max(1, round((end - top) / 40))
    return [(-103 + lean * (i + .5) / n + (10 if i % 2 else -10), top + (end - top) * (i + .5) / n, 13 + 4 * i / n, 1.15) for i in range(n)]


def _head(p, top: float) -> None:
    for u in (-114, -90):
        put(p, rect(u - 4, top + 6, 8, 34, 3), COAT_DARK)
        put(p, oval(u, top + 9, 9, sides=18), HOOF)
    put(p, oval(-56, top + 44, 24, 11, 26, math.radians(-22)), COAT_DARK)
    put(p, oval(-56, top + 45, 15, 6, 20, math.radians(-22)), EAR)
    head = _skull(top)
    put(p, head, COAT)
    put(p, head - head.move(-4, -8), COAT_DARK)
    put(p, head & oval(-184, top + 82, 30, 28), MUZZLE)
    put(p, oval(-122, top + 58, 8, 10, 20), "#3A1420")
    put(p, oval(-125, top + 54, 3, sides=10), "#FFFFFF")
    for u, v in ((-182, 74), (-170, 72)):
        put(p, oval(u, top + v, 3.5, sides=10), "#8E3F1E")
    put(p, stroke([(-184, top + 90), (-164, top + 92), (-148, top + 84)], 4, smooth=True, fine=3), "#8E3F1E")
    put(p, oval(-112, top + 80, 10, 6, 18), EAR)


def _skull(top: float) -> Shape:
    return drawn(f"M-132 {top + 36}Q-104 {top + 20} -76 {top + 34}Q-58 {top + 58} -72 {top + 88}Q-94 {top + 104} -122 {top + 98}Q-158 {top + 104} -178 {top + 94}Q-196 {top + 78} -180 {top + 62}Q-150 {top + 56} -132 {top + 36}Z")


def _scarf(p, top: float, color: str = BLUE) -> None:
    band = poly([(-134, top + 112), (-68, top + 104), (-62, top + 134), (-132, top + 142)])
    put(p, poly([(-84, top + 130), (-58, top + 126), (-40, top + 186), (-68, top + 192)]), DARK.get(color, BLUE_DARK))
    put(p, band, color)
    put(p, band - band.move(-4, -8), DARK.get(color, BLUE_DARK))


def grown(paper, x: float, foot: float, high: float, k: float = 1.0, *, scarf: bool = False, flip: bool = False, plain: str | None = None) -> None:
    """A giraffe looking to the left, its hoofs on ``foot``, its horns exactly ``high`` above them; 370 wide at ``k`` = 1. ``plain``
    draws only its shape, in that colour."""
    top = -high / k
    if high < LEAST * k - .01:
        raise GiraffeError("长颈鹿太矮，脖子没了；把 high 放大，或者把 k 缩小")
    p = Turned(paper, x, foot, k, flip=flip)
    body = drawn(f"M-132 {top + 76}Q-130 {top + 60} -100 {top + 58}Q-74 {top + 62} -70 {top + 98}Q-56 -330 10 -300Q90 -296 142 -278Q174 -250 160 -190Q154 -150 120 -150H-20Q-62 -150 -72 -200Q-100 -300 -132 {top + 76}Z", 10)
    legs = {u: drawn(f"M{u - 16} -190H{u + 16}L{u + 11} -18H{u - 11}Z") for u in (-52, 88, -18, 120)}
    tail = stroke([(154, -262), (182, -210), (174, -160)], 8, smooth=True)
    if plain:
        horns = join(rect(u - 4, top, 8, 40, 4) for u in (-114, -90))
        put(p, join([body, *legs.values(), tail, _skull(top), horns, oval(-56, top + 44, 24, 11, 26, math.radians(-22)), oval(173, -150, 9, 17, 18), *(rect(u - 13, -20, 26, 20, 4) for u in legs)]), plain)
        return
    put(p, tail, COAT_DARK)
    put(p, oval(173, -150, 9, 17, 18), HOOF)
    for u, leg in legs.items():
        put(p, leg, COAT_DARK if u in (-18, 120) else COAT)
        put(p, rect(u - 13, -20, 26, 20, 4), HOOF)
    put(p, body, COAT)
    put(p, body - body.move(-10, -10), COAT_DARK)
    near = body | (legs[-52] & rect(-200, -160, 400, 142)) | (legs[88] & rect(-200, -160, 400, 142))
    put(p, _spots([*_neck_spots(top + 112, -330, 36), (-42, -262, 22, .95), (6, -250, 24, .85), (-18, -200, 22, .85), (56, -262, 22, .85), (36, -200, 24, .8), (106, -240, 24, .9), (88, -188, 20, .8), (138, -206, 16, 1),
                    (-54, -140, 9, 1.2), (88, -138, 9, 1.2), (90, -104, 7, 1.2), (-51, -104, 7, 1.2)]) & near, SPOT)
    down = -304 - top - 72
    put(p, stroke([(-78, top + 72), (-57, top + 72 + .47 * down), (-42, top + 72 + .82 * down), (14, -304)], 14, smooth=True), SPOT)
    _head(p, top)
    if scarf:
        _scarf(p, top)


def neck(paper, x: float, foot: float, high: float, k: float = 1.0, *, scarf: bool = False) -> None:
    """Only a neck and its head, ``high`` from ``foot`` to the horns; what is below belongs behind a hedge. 160 wide at ``k`` = 1."""
    p, top = Turned(paper, x + 106 * k, foot, k), -high / k
    if high < 176 * k - .01:
        raise GiraffeError("脖子太短；把 high 放大，或者把 k 缩小")
    shape = drawn(f"M-132 {top + 76}Q-130 {top + 60} -100 {top + 58}Q-74 {top + 62} -70 {top + 98}L-48 0H-124Z")
    put(p, shape, COAT)
    put(p, shape - shape.move(-10, 0), COAT_DARK)
    put(p, _spots(_neck_spots(top + 112, 0, 20)) & shape, SPOT)
    put(p, stroke([(-78, top + 74), (-72, top + 104), (-51, 0)], 13, round_ends=False), SPOT)
    _head(p, top)
    if scarf:
        _scarf(p, top)


def hedge(paper, x0: float, x1: float, top: float, foot: float) -> None:
    """A row of bushes from ``x0`` to ``x1``."""
    n = max(2, round((x1 - x0) / (1.5 * (foot - top))))
    wide = (x1 - x0) / n
    r = min(wide * .62, (foot - top) * .7)
    low = rect(x0, top + r * .7, x1 - x0, foot - top - r * .7)
    whole = (join([low, *(oval(x0 + wide * (i + .5), top + r * (1 + .12 * (i % 2)), r, sides=30) for i in range(n))]) & rect(x0, top, x1 - x0, foot - top)) | low
    put(paper, whole, LEAF)
    put(paper, whole & rect(x0, foot - (foot - top) * .24, x1 - x0, foot), LEAF_DARK)
    for i in range(n):
        a, b = x0 + wide * (i + .32), top + r * .62
        put(paper, stroke([(a, b + r * .22), (a + r * .22, b), (a + r * .48, b - r * .12)], max(3, r * .09), smooth=True, fine=3), LEAF_LIGHT)


def ruler(paper, x: float, foot: float, high: float, per: float, *, wide: float = 96, shade: str | None = SHADOW) -> list[Point]:
    """A measuring board with its left edge on ``x``; ``per`` is how high 1 is, with ten marks to it and its figure beside the longest.
    Returns the middle of every figure."""
    if per < 40 or high < per:
        raise GiraffeError("尺子太短或刻度太密；把 per 或 high 放大")
    board = rect(x, foot - high, wide, high)
    if shade:
        put(paper, rect(x + 9, foot - high + 8, wide, high - 8), shade)
    put(paper, board, CREAM)
    put(paper, rect(x + wide - 8, foot - high, 8, high), CREAM_DARK)
    for i in range(1, int((high - 3) / per * 10) + 1):
        long, thick = (.48, 4) if i % 10 == 0 else (.35, 4) if i % 5 == 0 else (.21, 2)
        put(paper, rect(x, foot - per * i / 10 - thick / 2, wide * long, thick), HOOF)
    out, k = [(x + wide * .70, foot - per * i) for i in range(1, int((high - 18) / per) + 1)], min(1.0, wide / 96)
    for i, (a, b) in enumerate(out, 1):
        text = str(i)
        for j, char in enumerate(text):
            p = Turned(paper, a + (j - len(text) / 2) * 24 * k + 2 * k, b - 8 * k, k)
            put(p, join(stroke(line, 5.5, smooth=soft, fine=5) for line, soft in _FIGURES[char]), HOOF)
    return out


def bar(paper, x0: float, x1: float, y: float, color: str = BLUE) -> None:
    """The slide that is let down on a head: its underside is on ``y``."""
    put(paper, rect(x0, y - 14, x1 - x0, 14, 4), color)
    put(paper, rect(x0, y - 4, x1 - x0, 4), DARK.get(color) or mix(color, "#201008", .3))
    put(paper, rect(x0 - 12, y - 26, 36, 38, 6), color)


def bird(paper, x: float, foot: float, k: float = 1.0, *, color: str = CREAM, wing: str = BLUE, flip: bool = False) -> None:
    """A small bird, 118 wide and 96 high at ``k`` = 1; it looks to the right."""
    p = Turned(paper, x, foot, k, flip=flip)
    for u in (-14, 8):
        put(p, rect(u, -22, 5, 22), HOOF)
    body = blob([(-46, -40), (-20, -84), (22, -96), (46, -66), (28, -24), (-16, -16)], 5)
    put(p, poly([(40, -80), (66, -72), (42, -61)]), COAT)
    put(p, body, color)
    put(p, body - body.move(-6, -9), DARK.get(color) or mix(color, "#4A1326", .18))
    put(p, blob([(-52, -46), (-16, -64), (12, -46), (-14, -30)], 4), wing)
    put(p, oval(24, -72, 5, sides=12), "#3A1420" if color != BLUE else "#FFFFFF")


def necks(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A giraffe behind a hedge for each number, its horns exactly as high as the number is large; the one at ``focus`` wears a scarf.
    Returns the middle of each and its horns."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise GiraffeError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall, foot = h - 10, y + h - 10
    k = min(step * .84 / 160, tall * min(values) / most / 230, 1.35)
    if k * 160 < 32:
        raise GiraffeError("长颈鹿太小，看不清；少放几只、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        neck(sheet, mid, foot, high, k, scarf=i == focus)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    hedge(paper, x, x + w, foot - 52 * k, foot)
    put(paper, rect(x, foot, w, 10), GROUND_DARK)
    return out


def birds(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (BLUE, CREAM), across: int | None = None) -> list[Point]:
    """``count`` birds on their wires, the first ``lit`` in the first colour. Returns where they sit."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise GiraffeError("要 1–100 只，算数的不能比一共的多")
    spots, wide, n = grid(count, box, 1.06, 170, across)
    if wide < 20:
        raise GiraffeError("小鸟太小，数不清；把 box 放大")
    k, sheets, out = wide * .80 / 118, [], []
    for r in range(math.ceil(count / n)):
        here = min(n, count - r * n)
        a, b = spots[r * n]
        paper.rect(a - wide / 2, b + 52 * k, here * wide, 7 * k, HOOF)
    for i, (a, b) in enumerate(spots):
        sheet, color = Print(), colors[0] if i < lit else colors[1]
        bird(sheet, a - 7 * k, b + 52 * k, k, color=color, wing=DARK.get(color) or mix(color, "#4A1326", .3))
        sheets.append(sheet)
        out.append((a, b + 52 * k))
    side_by_side(paper, sheets)
    return out


def taller(paper, count: int, box: Box, *, focus: int | None = None, plain: str = "#F07C94") -> list[Point]:
    """A giraffe for each step, every one taller than the last: those done are drawn, the one at ``focus`` wears the scarf, those to
    come are only a shape in ``plain``. Returns the middle of each and its horns."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise GiraffeError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise GiraffeError("focus 是第几步，从 1 数起")
    step, now, most = w / count, focus or count, 640.0
    k = min(step * .86 / 372, (h - 10) / most)
    if k * 372 < 56:
        raise GiraffeError("地方太小，长颈鹿看不清；把 box 放大")
    foot, sheets, out = y + (h + most * k) / 2 - 5, [], []
    for i in range(1, count + 1):
        sheet, mid, high = Print(), x + step * (i - .5), k * (LEAST + (most - LEAST) * (i - 1) / (count - 1))
        grown(sheet, mid, foot, high, k, scarf=i == focus, plain=None if i <= now else plain)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10), GROUND_DARK)
    return out


__all__ = ["BLUE", "BLUSH", "COAT", "CREAM", "GROUND", "GiraffeError", "LEAF", "NAVY", "PINK", "PLUM", "bar", "bird", "birds", "grown", "hedge", "neck", "necks", "ruler", "side_by_side",
           "taller"]
