"""A kangaroo: it crouches, and the next jump is longer than the last.

``kangaroo`` is in the air, a small one looks out of its pouch; ``arcs`` are jumps exactly as long as they are told to be. ``leaps``
compares numbers by how high its feet are, ``mob`` counts, and ``bounds`` jumps from step to step.
"""

from __future__ import annotations

import functools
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

GRASS, SHADE, BUSH, INK, SUN, WHITE = "#226643", "#1B5236", "#174A30", "#2A1712", "#FFE36E", "#FFFFFF"
FUR, FUR_DARK, BELLY, POUCH, SEAM, EAR = "#E58B45", "#B9602A", "#FFDDB0", "#E9B77C", "#D99A5C", "#FFB59A"
EARTH, EARTH_DARK, PRINT, SAGE, SAGE_DARK = "#D98A3A", "#BE7029", "#8F4F1A", "#5F9A78", "#4A8262"
LONG, TALL = 508.0, 462.0  # from the tip of its tail to its nose, and from its toes to its ears


class KangarooError(ValueError):
    """The kangaroo cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=4)
def _pieces(fine: int) -> list[tuple[Shape, str, int]]:
    """The parts from back to front with the toes at (20, 10); the number is how small it may be for the part to show."""
    n = 8 + 4 * fine
    line = [(-60, -150), (-130, -130), (-200, -90), (-262, -70), (-318, -92)]
    tail = [stroke(line, 18, smooth=True, fine=fine)]
    tail += [oval(-60 - 70 * i / 8, -150 + 20 * i / 8, 34 - i * 2, sides=n) for i in range(9)] + [oval(-130 - 70 * i / 8, -130 + 40 * i / 8, 18 - i, sides=n) for i in range(9)]
    ear = drawn("M0 0C-20 -26 -18 -70 4 -86C22 -62 24 -24 14 0Z", fine)
    body = blob([(-92, -160), (-70, -206), (-10, -238), (40, -290), (66, -330), (100, -332), (108, -300), (92, -250), (78, -190), (50, -134), (0, -104), (-56, -106)], fine)
    head = blob([(62, -352), (82, -384), (120, -390), (152, -366), (182, -346), (186, -326), (160, -314), (120, -312), (80, -316)], fine)
    pouch = drawn("M40 -196C62 -182 96 -178 112 -190C110 -152 76 -126 44 -136C30 -150 30 -176 40 -196Z", fine)
    young = drawn("M0 0C-9 -12 -8 -30 2 -38C10 -28 11 -10 7 0Z", fine)
    thigh = oval(-26, -134, 66, 48, n, math.radians(-28))
    small = ear.turn(math.radians(6)).move(108, -374)
    return [
        (join(tail) | stroke([(-20, -128), (16, -70), (-46, -44), (-14, -14)], 22, smooth=True, fine=fine) | stroke([(-14, -14), (40, -8)], 16, fine=fine), FUR_DARK, 0),
        (ear.turn(math.radians(-20)).move(92, -366), FUR_DARK, 0), (body, FUR, 0),
        (blob([(60, -292), (92, -300), (92, -250), (78, -190), (50, -138), (14, -118), (34, -170), (52, -230)], fine) & body, BELLY, 0), (body - body.move(8, -12), FUR_DARK, 1),
        (head, FUR, 0), (head - head.move(0, -12), BELLY, 1), (small, FUR, 0), (Shape(small.path.transform(.6, 0, 0, .6, 43 + .4 * 0, -152)), EAR, 2),
        (oval(136, -358, 8, sides=n), INK, 0), (oval(139, -361, 2.8, sides=8), WHITE, 2), (oval(182, -338, 9, 7, n, math.radians(20)), INK, 0), (stroke([(172, -322), (156, -320), (146, -326)], 4, smooth=True, fine=3), INK, 2),
        (young.turn(math.radians(-14)).move(84, -220), FUR_DARK, 1), (young.turn(math.radians(8)).move(96, -222) | oval(96, -206, 22, 19, n) | oval(114, -200, 12, 9, n), FUR, 1), (oval(102, -210, 4, sides=10) | oval(123, -202, 4.5, sides=10), INK, 1),
        (pouch, BELLY, 1), (pouch - pouch.move(-2, -9), POUCH, 1), (stroke([(40, -196), (72, -183), (112, -190)], 5, smooth=True, fine=fine), SEAM, 1),
        (stroke([(62, -268), (112, -252), (140, -272)], 16, smooth=True, fine=fine) | thigh | stroke([(20, -104), (-34, -62), (-20, -26)], 25, smooth=True, fine=fine) | stroke([(-22, -20), (20, -8), (66, -4)], 20, smooth=True, fine=fine), FUR, 0),
        (oval(144, -275, 10, sides=n) | (thigh - thigh.move(4, -12)) | stroke([(-18, -12), (22, 1), (64, 4)], 7, smooth=True, fine=fine), FUR_DARK, 1),
    ]


@functools.lru_cache(maxsize=4)
def _whole(fine: int) -> Shape:
    return join(shape for shape, _, need in _pieces(fine) if need < 2)


def kangaroo(paper, x: float, foot: float, k: float = 1.0, *, flip: bool = False, plain: str | None = None) -> None:
    """A kangaroo in the air, looking to the right, its toes ``foot`` high and the middle of its body on ``x``; 508 long and 462 high at
    ``k`` = 1. ``plain`` makes it a silhouette."""
    p = Turned(paper, x, foot - 8 * k, k, 0, flip)
    fine = 14 if k > 1.4 else 7 if k > .5 else 4 if k > .25 else 2
    if plain:
        put(p, _whole(fine), plain)
        return
    for shape, color, need in _pieces(fine):
        if need == 0 or (need == 1 and k > .16) or k > .4:
            put(p, shape, color)


def arcs(paper, x: float, foot: float, lengths: Sequence[float], *, color: str = WHITE, high: float = .38, dot: float = 5, gap: float = 26, hide: tuple[float, float] | None = None) -> list[float]:
    """Dotted jumps one after another, each exactly as long as it says; dots between the two of ``hide`` are left out. Returns every
    place where it lands, the start first."""
    out = [x]
    for long in lengths:
        n = max(4, round(long * 1.25 / gap))
        for i in range(1, n):
            t = i / n
            a, b = x + long * t, foot - 4 * long * high * t * (1 - t)
            if not hide or not hide[0] < a < hide[1]:
                put(paper, oval(a, b, dot, sides=14), color)
        x += long
        out.append(x)
    return out


def ground(paper, y: float, x0: float = 0, x1: float = 1280, foot: float = 720) -> None:
    line = [(x0 + (x1 - x0) * i / 24, y + 6 * math.sin(i * .6)) for i in range(25)]
    put(paper, poly([*line, (x1, foot), (x0, foot)]), EARTH)
    put(paper, poly([(a, y + (foot - y) * .56 + 4 * math.sin(a / 190)) for a, _ in line] + [(x1, foot), (x0, foot)]), EARTH_DARK)


def grass(paper, x: float, foot: float, k: float = 1.0, *, color: str = BUSH) -> None:
    p = Turned(paper, x, foot, k)
    put(p, join(drawn("M-6 0Q-4 -44 0 -64Q5 -40 6 0Z", 5).turn(math.radians(r)) for r in (-34, -14, 8, 30)), color)


def mark(paper, x: float, y: float, w: float = 40, *, color: str = PRINT) -> None:
    """Where it has touched the ground."""
    put(paper, oval(x, y, w / 2, w * .15, 24), color)


def leaps(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A kangaroo for each number, its toes exactly as high above the ground as the number is large; only the one at ``focus`` is
    coloured. Returns the middle of each and the top of its ears."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise KangarooError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    k = min(step * .9 / LONG, h * .46 / TALL)
    tall, foot = h - TALL * k - 30, y + h - 26
    if k < .1 or tall * min(values) / most < 8:
        raise KangarooError("袋鼠太小，看不清；少放几只、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        body = mid + 62 * k
        mark(sheet, body, foot + 5, 190 * k + 20, color=SHADE)
        n = max(1, int(high // 26))
        for j in range(n):
            put(sheet, oval(body + 20 * k, foot - high * (j + .5) / n, 5, sides=14), WHITE if on else SAGE)
        kangaroo(sheet, body, foot - high, k, plain=None if on else SAGE)
        sheets.append(sheet)
        out.append((mid, foot - high - 456 * k))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot + 4, w, 8, 4), SAGE_DARK)
    return out


def mob(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small kangaroos in rows; the first ``lit`` are coloured, the rest silhouettes. Returns where they are."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise KangarooError("要 1–100 只，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, .95, 210, across)
    if wide < 28:
        raise KangarooError("袋鼠太小，数不清；把 box 放大")
    k, sheets = wide * .92 / LONG, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        kangaroo(sheet, a + 62 * k, b + 228 * k, k, plain=None if i < lit else SAGE)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def bounds(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One jump for each step; those behind it are dotted white, the kangaroo is in the one at ``focus``, the rest are faint. Returns
    the middle of each jump and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise KangarooError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise KangarooError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .8 / LONG, (h - 60) / 560)
    if k < .15:
        raise KangarooError("地方太小，袋鼠看不清；把 box 放大")
    foot, lift = y + h - 34, min(60.0, h * .2)
    put(paper, rect(x, foot, w, 26, 8), EARTH)
    put(paper, rect(x, foot + 14, w, 12, 6), EARTH_DARK)
    out = []
    for i in range(1, count + 1):
        a, mid = x + step * (i - 1), x + step * (i - .5)
        if i != now:
            arcs(paper, a, foot - 6, [step], color=WHITE if i < now else SAGE, high=.3)
        out.append((mid, foot - step * .3 if i != now else foot - lift - 456 * k))
    for i in range(count + 1):
        mark(paper, min(max(x + step * i, x + 16), x + w - 16), foot + 6, 32)
    kangaroo(paper, x + step * (now - .5) + 62 * k, foot - lift, k)
    return out


__all__ = ["BUSH", "EARTH", "GRASS", "INK", "KangarooError", "SAGE", "SHADE", "SUN", "WHITE", "arcs", "bounds", "grass", "ground", "leaps", "mark", "mix", "mob", "side_by_side"]
