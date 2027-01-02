"""Painted faces of the Peking stage, used for roles and for seeing a thing from the other side: two halves, each in its own colour.

``visage`` paints one face, as far up or as far along as it is asked to. ``painted`` compares numbers by how high the paint has come,
``troupe`` counts, and ``makeup`` paints one face further with every step. ``brush`` and ``pots`` are what it is done with.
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

SILK, INK, RED, BLUE, WHITE, GOLD = "#F6EAD3", "#17120F", "#C8202B", "#1C4E9C", "#FFF9EC", "#E9A92B"
GREEN, PURPLE, BARE, WOOD, LIP = "#12795A", "#5B3A8C", "#DCCDB0", "#9A5B2C", "#E8504A"
COLORS = (RED, BLUE, GREEN, PURPLE, GOLD, INK)
TOP, FOOT, SIDE = -292.0, 300.0, 222.0  # the face as it is drawn before it is made larger or smaller


class OperaError(ValueError):
    """The faces cannot be painted like this; the message says what to change."""


def _place(x: float, y: float, k: float, turn: float = 0, flip: bool = False) -> Move:
    a, f = math.radians(turn), -1 if flip else 1
    return lambda s: Shape(s.path.transform(k * f * math.cos(a), k * f * math.sin(a), -k * math.sin(a), k * math.cos(a), x, y))


@functools.lru_cache(maxsize=2)
def outline(fine: int = 6) -> Shape:
    right = [(0, TOP), (110, -280), (196, -205), (SIDE, -80), (214, 40), (178, 160), (104, 258), (0, FOOT)]
    return blob([*right, *((-x, y) for x, y in right[-2:0:-1])], fine)


def _curl(x: float, y: float, r: float, width: float) -> Shape:
    return stroke([(x + r * (1 - i / 30 * .86) * math.cos(-2.2 + i / 30 * 3 * math.pi), y + r * (1 - i / 30 * .86) * math.sin(-2.2 + i / 30 * 3 * math.pi)) for i in range(31)], width, fine=2)


_BROW = [(24, -98), (54, -138), (114, -162), (164, -210), (184, -214), (176, -178), (132, -142), (80, -124), (42, -92)]
_SOCKET = [(24, -42), (54, -74), (112, -90), (166, -116), (206, -126), (190, -66), (146, -24), (98, -8), (52, -16)]


@functools.lru_cache(maxsize=64)
def _half(main: str, pattern: int, stages: int) -> tuple[tuple[Shape, str], ...]:
    """The right half of a face: the ground coat, then eyes and brows, then nose and mouth, then the curls and the forehead."""
    side, out = outline() & rect(0, -340, 260, 700), []
    lay = lambda s, c: out.append((s & side, c))  # noqa: E731
    fire = GOLD if main != GOLD else RED
    lay(side, main)
    if stages > 3:
        if pattern == 0:
            lay(blob([(0, -292), (64, -282), (98, -238), (70, -196), (88, -168), (44, -140), (30, -98), (0, -92), (-30, -180)]), fire)
            lay(blob([(0, -262), (38, -250), (58, -226), (36, -196), (44, -172), (16, -148), (0, -112), (-20, -190)]), main)
            lay(blob([(0, -226), (18, -206), (14, -182), (0, -158), (-14, -190)]), WHITE)
        else:
            lay(blob([(0, -292), (74, -284), (108, -230), (92, -176), (50, -140), (26, -96), (0, -92), (-30, -180)]), WHITE)
            lay(oval(8, -206, 58) - oval(36, -214, 50), fire)
            lay(oval(0, -132, 15, sides=20), RED if main != RED else INK)
    if stages > 1:
        lay(blob([(14, -98), (46, -148), (110, -176), (158, -226), (196, -236), (190, -176), (140, -132), (86, -112), (40, -82)]), WHITE)
        lay(blob([(16, -42), (48, -86), (112, -104), (168, -134), (216, -150), (212, -70), (168, -16), (104, 6), (48, -6)]), WHITE)
        lay(join([blob(_BROW), blob(_SOCKET)]), INK if main != INK else PURPLE)
        lay(blob([(52, -44), (84, -66), (122, -64), (146, -78), (126, -44), (92, -30)]), WHITE)
        lay(oval(98, -48, 13, sides=20), INK)
        lay(oval(102, -52, 4, sides=10), WHITE)
    if stages > 2:
        lay(blob([(-12, -92), (10, -80), (18, -30), (26, 26), (52, 50), (58, 78), (34, 96), (0, 98), (-20, 40)]), WHITE)
        lay(blob([(-10, -84), (5, -70), (9, -10), (14, 40), (8, 62), (-10, 62)]), main)
        lay(blob([(14, 74), (34, 62), (48, 72), (38, 86), (20, 88)]), INK)
        lay(blob([(-20, 128), (14, 130), (60, 122), (112, 92), (124, 104), (98, 150), (50, 182), (0, 190), (-20, 188)]), WHITE)
        lay(blob([(-20, 138), (14, 140), (62, 132), (106, 108), (88, 144), (46, 170), (0, 177), (-20, 176)]), INK)
        lay(blob([(-20, 147), (16, 149), (50, 143), (72, 138), (44, 158), (0, 164), (-20, 163)]), LIP)
    if stages > 3:
        lay(_curl(138, 62, 50, 17) | stroke([(212, 20), (176, 120), (118, 196), (60, 236)], 22, smooth=True), WHITE)
        lay(_curl(138, 62, 50, 7), fire if pattern == 0 else RED if main != RED else INK)
        lay(stroke([(212, 20), (176, 120), (118, 196), (60, 236)], 10, smooth=True), INK)
        lay(blob([(-14, 206), (12, 206), (26, 226), (14, 262), (0, 284), (-14, 270)]), WHITE)
        lay(blob([(-8, 214), (6, 214), (14, 230), (6, 254), (0, 266), (-8, 258)]), INK)
    return tuple(out)


def visage(paper, x: float, y: float, h: float, left: str | None = RED, right: str | None = None, *, turn: float = 0, high: float = 1.0, stages: int = 4, patterns: tuple[int, int] = (0, 0)) -> float:
    """A face ``h`` high with its middle on (x, y), each half in its own colour; a half without a colour is still bare. The paint has come
    up ``high`` of the way from the chin. Returns where the paint ends, if the face stands straight."""
    if not 0 <= high <= 1 or not 0 <= stages <= 4:
        raise OperaError("油彩画到几成写 0–1，画到第几道写 0–4")
    right = left if right is None else right
    k = h / (FOOT - TOP)
    mid = y - (TOP + FOOT) / 2 * k
    both = _place(x, mid, k, turn)
    edge = FOOT - (FOOT - TOP) * high
    wet = rect(-300, edge, 600, FOOT - edge + 20) if high < 1 else None
    put(paper, both(Shape(outline().path.transform(1.045, 0, 0, 1.035, 0, -.14))), INK)
    put(paper, both(outline()), WHITE)
    for color, pattern, flip in ((left, patterns[0], True), (right, patterns[1], False)):
        f = _place(x, mid, k, turn, flip)
        bare = color is None or color == "" or stages == 0
        if bare or wet is not None:
            marks = join([blob(_BROW), blob(_SOCKET)]) & outline()
            put(paper, f(marks if bare or wet is None else marks - wet), BARE)
        if not bare:
            for shape, c in _half(color, pattern, stages):
                put(paper, f(shape if wet is None else shape & wet), c)
    if wet is not None and high > 0:
        put(paper, both(rect(-300, edge, 600, max(3, 3.2 / k)) & outline()), INK)
    return mid + edge * k


def small(paper, x: float, y: float, h: float, color: str = RED, *, on: bool = True) -> None:
    """A little face, ``h`` high: painted, or still bare."""
    k = h / (FOOT - TOP)
    f = _place(x, y - (TOP + FOOT) / 2 * k, k)
    g = _place(x, y - (TOP + FOOT) / 2 * k, k, 0, True)
    line = max(1.5 / k, 16)
    put(paper, f(Shape(outline(3).path.transform(1 + line / SIDE, 0, 0, 1 + line / 300, 0, 0))), INK if on else BARE)
    put(paper, f(outline(3)), color if on else WHITE)
    if not on:
        put(paper, join([m(blob(q, 3)) for m in (f, g) for q in (_BROW, _SOCKET)]), BARE)
        return
    eye = blob([(14, -42), (48, -96), (112, -112), (168, -142), (218, -156), (214, -60), (168, -8), (104, 14), (44, 2)], 3)
    nose = blob([(0, -110), (20, -40), (30, 30), (58, 62), (40, 96), (0, 100), (-40, 96), (-58, 62), (-30, 30), (-20, -40)], 3)
    grin = blob([(0, 128), (60, 120), (124, 92), (98, 156), (0, 194), (-98, 156), (-124, 92), (-60, 120)], 3)
    brow = blob([(14, -110), (60, -160), (150, -236), (190, -220), (130, -150), (60, -116)], 3)
    put(paper, join([m(s) & f(outline(3)) for m in (f, g) for s in (eye, brow)] + [f(nose), f(grin)]), WHITE)
    put(paper, join([m(blob(_SOCKET, 3)) for m in (f, g)] + [f(blob([(0, 142), (60, 134), (104, 112), (80, 150), (0, 176), (-80, 150), (-104, 112), (-60, 134)], 3))]), INK if color != INK else PURPLE)


def brush(paper, x: float, y: float, long: float, turn: float = 0, color: str = RED) -> None:
    """A brush with paint on it, its tip on (x, y); straight up without a turn."""
    f, k = _place(x, y, long / 400, turn), 1
    put(paper, f(blob([(0, 0), (19, -44), (23, -80), (15, -112), (-15, -112), (-23, -80), (-19, -44)])), color)
    put(paper, f(rect(-17, -142, 34, 36, 4)), GOLD)
    put(paper, f(poly([(-14, -140), (14, -140), (9 * k, -388), (-9 * k, -388)]) | oval(0, -388, 9, sides=18)), WOOD)


def pots(paper, x: float, y: float, w: float, colors: Sequence[str] = (RED, BLUE, GOLD)) -> None:
    """Little bowls of paint in a row, standing on ``y``."""
    step = w / len(colors)
    for i, color in enumerate(colors):
        a, r = x + step * (i + .5), step * .44
        put(paper, poly([(a - r, y - r * .9), (a + r, y - r * .9), (a + r * .62, y), (a - r * .62, y)]), WHITE)
        put(paper, poly([(a + r * .2, y - r * .9), (a + r, y - r * .9), (a + r * .62, y), (a + r * .2, y)]), BARE)
        put(paper, oval(a, y - r * .9, r, r * .26), BARE)
        put(paper, oval(a, y - r * .88, r * .86, r * .19), color)


def painted(paper, values: Sequence[float], box: Box, *, focus: int | None = None, most: float | None = None) -> list[Point]:
    """A face for each number, all of one size, painted from the chin up exactly as far as the number is large; the one that matters is
    red. Returns the middle of each and the upper edge of the face, where a number has room."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise OperaError("要 2–7 个大于 0 的数")
    full, step = most or max(values), w / len(values)
    if max(values) > full:
        raise OperaError("most 不能比最大的数还小")
    tall = min(h / 1.04, step * .9 / .785)
    if tall < 90 or tall * min(values) / full < 6:
        raise OperaError("脸太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, others = [], [], [c for c in COLORS if c not in (RED, GOLD)]
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        color = RED if i == focus else others[(i - 1) % len(others)]
        visage(sheet, mid, y + h - tall * .52, tall, color, high=v / full, patterns=(i % 2, i % 2))
        out.append((mid, y + h - tall * 1.04))
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return out


def troupe(paper, count: int, lit: int, box: Box, *, across: int | None = None, colors: Sequence[str] = (RED, BLUE, GREEN, PURPLE)) -> list[Point]:
    """``count`` faces in rows; the first ``lit`` are painted. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise OperaError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.24, 210, across)
    if wide < 24:
        raise OperaError("脸太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * 1.06, colors[i % len(colors)], on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def makeup(paper, count: int, box: Box, *, focus: int | None = None, color: str = BLUE) -> list[Point]:
    """One face for every step, painted a little further each time as far as ``focus``, which is red; after it they are bare. Returns the
    middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise OperaError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise OperaError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    tall = min(h / 1.04, step * .86 / .785)
    if tall < 90:
        raise OperaError("地方太小，看不清脸；把 box 放大")
    sheets, out = [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        visage(sheet, mid, y + h - tall * .52, tall, RED if i == now else color, stages=0 if i > now else max(1, min(4, round(4 * i / now))))
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    return out


__all__ = ["BARE", "BLUE", "COLORS", "GOLD", "GREEN", "INK", "OperaError", "PURPLE", "Print", "RED", "SILK", "WHITE", "WOOD", "blob", "brush", "join", "makeup", "outline", "oval", "painted", "poly", "pots", "put", "rect", "side_by_side", "small", "stroke", "troupe", "visage"]
