"""Butterflies pinned in boxes, used for kinds of customers and for putting things in order.

``butterfly`` spreads one, ``case`` is a wooden box for them. ``cases`` compares numbers by how high a box is, ``pinned`` counts, and
``stages`` grows one from the egg. ``net`` catches the next.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable, Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Move = Callable[[Shape], Shape]

LINEN, INK, WALNUT, WALNUT_LIGHT, PAPER, EDGE = "#F1E8D5", "#1E1A17", "#6B3F24", "#8C5A37", "#FBF6E9", "#E6DBC2"
SHADE, PIN, PIN_LIGHT, LEAF, TWIG = "#DCCFB4", "#C63A2B", "#F5F0E4", "#7FA65A", "#8A6A45"
# ground, light, edge, dots, pattern, tails
KINDS = {
    "blue": ("#1F6FD0", "#57B5F2", "#0E1F45", "#FFF3D6", 0, False),
    "orange": ("#EE7A1B", "#FFB23E", "#20140E", "#FFF3D6", 1, False),
    "green": ("#1F8F6B", "#7CCB8B", "#0F2F2A", "#F7E27A", 2, True),
    "pink": ("#D8457C", "#F7A1B5", "#3A1230", "#FFE9D6", 2, False),
    "lemon": ("#F2C230", "#FBE48A", "#5A3E10", "#E2572B", 0, True),
    "violet": ("#6A45B5", "#B196E6", "#21123F", "#F9C846", 1, False),
}


class ButterflyError(ValueError):
    """The butterflies cannot be pinned like this; the message says what to change."""


def _place(x: float, y: float, k: float, turn: float = 0, flip: bool = False) -> Move:
    a, f = math.radians(turn), -1 if flip else 1
    return lambda s: Shape(s.path.transform(k * f * math.cos(a), k * f * math.sin(a), -k * math.sin(a), k * math.cos(a), x, y))


def _scaled(s: Shape, k: float, l: float, x: float, y: float) -> Shape:
    return Shape(s.path.transform(k, 0, 0, l, x, y))


@functools.lru_cache(maxsize=8)
def _wings(tails: bool, fine: int) -> tuple[Shape, Shape]:
    """The upper and the lower wing of the right side; the body stands on (0, 0)."""
    upper = blob([(8, -34), (60, -120), (150, -188), (232, -196), (246, -150), (214, -80), (160, -22), (70, 4), (8, 2)], fine)
    lower = blob([(6, 0), (80, 8), (146, 24), (166, 70), (140, 128), (104, 150), (80, 156), (52, 120), (20, 60)], fine)
    if tails:
        lower = lower | blob([(78, 130), (106, 134), (112, 196), (104, 236), (92, 232), (88, 196)], fine)
    return upper, lower


_BODY = [(0, -66), (9, -54), (8, -36), (11, -10), (8, 30), (4, 84), (0, 96), (-4, 84), (-8, 30), (-11, -10), (-8, -36), (-9, -54)]


@functools.lru_cache(maxsize=32)
def _side(kind: str, plain: bool) -> tuple[tuple[Shape, str], ...]:
    """What lies on a right wing, in order."""
    ground, light, edge, dots, pattern, tails = KINDS[kind]
    upper, lower = _wings(tails, 3 if plain else 6)
    top, low = _scaled(upper, .86, .84, 8, -13), _scaled(lower & rect(-20, -20, 260, 176), .8, .8, 9, 9)
    if plain:
        return ((upper | lower, edge), (top | low, ground), (_scaled(top, .6, .6, 12, -14) | _scaled(low, .5, .5, 12, 12), light))
    veins = join([stroke([(14, -22), (40 + j * 44, -205 + j * j * 13)], 5) for j in range(1, 5)] + [stroke([(14, -22), (226, -60)], 5)])
    low_veins = join(stroke([(12, 8), (170 - j * 36, 40 + j * 40)], 5) for j in range(4))
    out = [(upper | lower, edge), (top - veins, ground), (low - low_veins, light if pattern == 1 else ground)]
    if pattern == 0:
        out += [(_scaled(top, .62, .62, 10, -12) - veins, light), (_scaled(low, .55, .55, 8, 8) - low_veins, light)]
    elif pattern == 1:
        out.append(((rect(120, -220, 40, 260).turn(math.radians(24), 140, -90) & top) - veins, light))
    else:
        for x, y, r in ((158, -118, 31), (98, 82, 26)):
            out += [(oval(x, y, r, sides=28), edge), (oval(x, y, r * .76, sides=28), dots), (oval(x, y, r * .46, sides=20), edge), (oval(x - r * .14, y - r * .16, r * .15, sides=10), "#FFFFFF")]
    spots = [oval(238 - j * 17, -172 + j * 27 - (8 if j == 0 else 0), 5.2, sides=10) for j in range(6)] + [oval(151 - j * 18, 78 + j * 20, 4.6, sides=10) for j in range(4)]
    out.append((join(spots) & (upper | lower), dots))
    return tuple(out)


def butterfly(paper, x: float, y: float, w: float, kind: str = "blue", turn: float = 0, *, pin: bool = True, shadow: bool = True) -> None:
    """A butterfly ``w`` from tip to tip, the pin through it on (x, y)."""
    if kind not in KINDS:
        raise ButterflyError("蝴蝶只能是 " + "、".join(KINDS))
    k = w / 496
    sides = [_place(x, y + 22 * k, k, turn, flip) for flip in (False, True)]
    light, edge = KINDS[kind][1:3]
    if shadow:
        put(paper, join(f(_side(kind, False)[0][0]) for f in sides).move(7 * min(1, k * 1.6), 11 * min(1, k * 1.6)), SHADE)
    for right, left in zip(_side(kind, False), _side(kind, False)):
        put(paper, join([sides[0](right[0]), sides[1](left[0])]), right[1])
    f, body = sides[0], blob(_BODY, 4)
    put(paper, f(join([q for s in (-1, 1) for q in (stroke([(s * 3, -60), (s * 20, -104), (s * 46, -132)], 3.6, smooth=True), oval(s * 47, -133, 5, sides=12))])), edge)
    put(paper, f(body), INK)
    put(paper, f(join(rect(-7, j * 13, 14, 3.5) for j in range(1, 6)) & body), light)
    if pin:
        put(paper, f(oval(0, -22, 8, sides=18)), PIN_LIGHT)
        put(paper, f(oval(0, -22, 6, sides=16)), PIN)


def small(paper, x: float, y: float, w: float, kind: str = "orange", *, on: bool = True, turn: float = 0) -> None:
    """A little butterfly ``w`` wide, or the pale place where none is pinned."""
    k = w / 496
    f, g = _place(x, y + 10 * k, k, turn), _place(x, y + 10 * k, k, turn, True)
    if not on:
        put(paper, join([m(s) for m in (f, g) for s in _wings(False, 3)] + [f(blob(_BODY, 2))]), SHADE)
        return
    for shape, color in _side(kind, True):
        put(paper, join([f(shape), g(shape)]), color)
    put(paper, f(blob(_BODY, 2)), INK)


def case(paper, x: float, y: float, w: float, h: float, *, shadow: bool = True) -> None:
    """A flat wooden box lined with paper."""
    t = min(15, w * .07, h * .2)
    if shadow:
        put(paper, rect(x + t * .5, y + t * .8, w, h, 6), SHADE)
    put(paper, rect(x, y, w, h, min(6, t * .4)), WALNUT)
    put(paper, rect(x + t * .34, y + t * .34, w - t * .68, h - t * .68, 2), WALNUT_LIGHT)
    put(paper, rect(x + t, y + t, w - 2 * t, h - 2 * t), PAPER)
    put(paper, rect(x + t, y + t, w - 2 * t, t * .45) | rect(x + t, y + t, t * .45, h - 2 * t), EDGE)


def net(paper, x: float, y: float, r: float, turn: float = 0) -> None:
    """A net: its hoop on (x, y), the stick downwards without a turn."""
    f = _place(x, y, r / 100, turn)
    put(paper, f(rect(-7, 96, 14, 330, 6)), WALNUT)
    put(paper, f(rect(-10, 92, 20, 54, 5)), WALNUT_LIGHT)
    bag = blob([(-96, -6), (-60, 20), (0, 30), (60, 20), (96, -6), (112, -90), (150, -190), (128, -236), (70, -200), (0, -110), (-70, -50)], 6)
    put(paper, f(bag), EDGE)
    lines = [stroke([(-90 + i * 30, 12), (-40 + i * 32, -96), (30 + i * 24, -230)], 3, smooth=True) for i in range(7)] + [stroke([(-110, -20 - i * 34), (0, 10 - i * 34), (160, -40 - i * 40)], 3, smooth=True) for i in range(6)]
    put(paper, f(join(lines) & bag), "#C9BB9B")
    hoop = oval(0, 0, 104, 40, sides=48) - oval(0, 0, 92, 29, sides=48)
    put(paper, f(hoop), PIN)


def cases(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A box for each number, exactly as high as the number is large, with one butterfly at its upper end; the one that matters is
    orange. Returns the middle of each and its upper edge."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ButterflyError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 6
    wide, tall = min(step * .78, 190), h - 6
    if wide < 44 or tall * min(values) / most < 34:
        raise ButterflyError("盒子太小，放不下蝴蝶；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, others = [], [], [k for k in KINDS if k != "orange"]
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        case(sheet, mid - wide / 2, foot - high, wide, high, shadow=False)
        t = min(15, wide * .07, high * .2)
        size = min(wide - 2 * t - 8, (high - 2 * t - 6) / .74)
        kind = "orange" if i == focus else others[(i - 1) % len(others)]
        butterfly(sheet, mid, foot - high + t + 3 + size * .36, size, kind, pin=size > 70, shadow=False)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 6), WALNUT)
    return out


def pinned(paper, count: int, lit: int, box: Box, *, across: int | None = None, kind: str = "orange") -> list[Point]:
    """``count`` butterflies in rows; of those after the first ``lit`` only a pale shape is left. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ButterflyError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, .84, 230, across)
    if wide < 24:
        raise ButterflyError("蝴蝶太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * .88, kind, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def _egg(paper, f: Move, pale: str | None) -> None:
    for x, y in ((-30, -14), (4, -20), (36, -12)):
        put(paper, f(oval(x, y, 15, 19, sides=20)), pale or PAPER)
        if not pale:
            put(paper, f(blob([(x - 8, y + 2), (x - 6, y - 10), (x, y - 13), (x - 3, y - 2)], 3)), "#F2C230")


def _grub(paper, f: Move, pale: str | None) -> None:
    hump = [(-74, -20), (-42, -40), (-8, -56), (28, -42), (62, -22)]
    put(paper, f(join(oval(x, y, 25, sides=24) for x, y in hump)), pale or "#7CCB8B")
    if pale:
        return
    put(paper, f(join(oval(x, y, 11, 23, sides=18) for x, y in hump[:-1])), "#1F8F6B")
    put(paper, f(join(oval(x - 2, y - 4, 4, sides=10) for x, y in hump[:-1])), "#F7E27A")
    put(paper, f(oval(68, -26, 21, sides=22)), "#F2C230")
    put(paper, f(join([oval(76, -30, 4, sides=10), stroke([(66, -44), (72, -62)], 4), stroke([(76, -42), (88, -58)], 4)])), INK)


def _pupa(paper, f: Move, pale: str | None) -> None:
    shell = blob([(0, -146), (22, -130), (32, -92), (26, -48), (10, -14), (0, -4), (-10, -14), (-26, -48), (-32, -92), (-22, -130)], 5)
    put(paper, f(rect(-3, -176, 6, 36)), pale or TWIG)
    put(paper, f(shell), pale or "#B9C96A")
    if not pale:
        put(paper, f(join(stroke([(-30, -96 + i * 24), (0, -84 + i * 24), (30, -96 + i * 24)], 4, smooth=True) for i in range(4)) & shell), "#8A9C3E")
        put(paper, f(join(oval(s * 13, -122, 4.5, sides=12) for s in (-1, 1))), "#F2C230")


def stages(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """From the egg to the butterfly, one shape for every step; those after ``focus`` are only pale. Returns the middle of each and the
    lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ButterflyError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ButterflyError("focus 是第几步，从 1 数起")
    order = {2: "gw", 3: "gpw", 4: "egpw", 5: "eggpw", 6: "eggpww"}[count]
    step, now = w / count, focus or count
    k = min(step / 200, h / 220)
    if k < .3:
        raise ButterflyError("地方太小，看不清；把 box 放大")
    foot, sheets, out = y + h - 12 * k, [], []
    put(paper, rect(x, foot, w, 12 * k, 6 * k), TWIG)
    for i, what in enumerate(order, 1):
        sheet, mid, pale = Print(), x + step * (i - .5), SHADE if i > now else None
        big = 1.0 if what != "g" or i > 2 or count < 5 else .68
        f = _place(mid, foot, k * big * 1.1)
        if what == "e":
            put(sheet, _place(mid, foot, k)(blob([(-80, 0), (-40, -14), (20, -16), (84, 0)], 5)), pale or LEAF)
            _egg(sheet, _place(mid, foot - 10 * k, k), pale)
        elif what == "g":
            _grub(sheet, f, pale)
        elif what == "p":
            _pupa(sheet, _place(mid, foot, k * 1.1), pale)
        else:
            size = (184 if i == count else 120) * k
            if pale:
                small(sheet, mid, y + h * .4, size, on=False)
            else:
                butterfly(sheet, mid, y + h * .4, size, "orange", pin=False, shadow=False)
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    return out


__all__ = ["ButterflyError", "EDGE", "INK", "KINDS", "LEAF", "LINEN", "PAPER", "PIN", "Print", "SHADE", "TWIG", "WALNUT", "WALNUT_LIGHT", "blob", "butterfly", "case", "cases", "join", "net", "oval", "pinned", "poly", "put", "rect", "side_by_side", "small", "stages", "stroke"]
