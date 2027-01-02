"""A trip into space as on old posters, used for launches and for leaving behind what is too heavy.

``ship`` and ``stage`` are what flies, ``planet`` and ``dust`` the sky. ``launches`` compares numbers by how high a ship has come,
``fleet`` counts, and ``voyage`` goes from one planet to the next.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from cut_shapes import Shape, blob, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Move = Callable[[Shape], Shape]

DUSK, INK, CREAM, SAND, RED, YELLOW = "#FF9A52", "#2A1A3E", "#FFF1D6", "#EFD3A6", "#D62F3A", "#FFC93C"
TEAL, PLUM, GLASS, STAR, FAR, NEAR, PALE, PALE_DARK = "#1C7C86", "#5A3478", "#7FD3DA", "#FFE3B8", "#F4803A", "#DF6526", "#FFB884", "#E8823F"


class LaunchError(ValueError):
    """Nothing takes off like this; the message says what to change."""


def _place(x: float, y: float, k: float, turn: float = 0) -> Move:
    a = math.radians(turn)
    return lambda s: Shape(s.path.transform(k * math.cos(a), k * math.sin(a), -k * math.sin(a), k * math.cos(a), x, y))


def star(x: float, y: float, r: float) -> Shape:
    return poly([(x + (r if i % 2 == 0 else r * .2) * math.sin(math.pi * i / 4), y - (r if i % 2 == 0 else r * .2) * math.cos(math.pi * i / 4)) for i in range(8)])


def dust(paper, box: Box = (0, 0, 1280, 720), count: int = 40, seed: int = 5, color: str = STAR) -> None:
    q, (x, y, w, h) = random.Random(seed), box
    put(paper, join(star(q.uniform(x + 18, x + w - 18), q.uniform(y + 18, y + h - 18), q.choice((6, 8, 12, 18))) for _ in range(count)), color)


def planet(paper, x: float, y: float, r: float, color: str = YELLOW, *, band: bool = True, shade: str | None = None) -> None:
    """A planet, with a ring that goes behind it."""
    ball = oval(x, y, r, sides=64 if r > 40 else 32)
    put(paper, ball, color)
    if shade:
        put(paper, ball - oval(x - r * .3, y - r * .2, r, sides=64 if r > 40 else 32), shade)
    if band:
        a = math.radians(-16)
        ring = (oval(0, 0, r * 1.78, r * .33, sides=56) - oval(0, 0, r * 1.5, r * .18, sides=56)).turn(a).move(x, y)
        put(paper, ring - (ball & rect(-r * 2, -r * 1.6, r * 4, r * 1.6).turn(a).move(x, y)), CREAM)


def flame(paper, f: Move, w: float, long: float) -> None:
    """Fire downwards from (0, 0), before ``f`` puts it where it belongs."""
    for m, color in ((1, RED), (.72, YELLOW), (.4, CREAM)):
        put(paper, f(blob([(-w * m, 0), (w * m, 0), (w * m * .95, long * m * .35), (w * m * .3, long * m * .7), (0, long * m), (-w * m * .3, long * m * .7), (-w * m * .95, long * m * .35)], 5)), color)


def ship(paper, x: float, y: float, k: float = 1.0, turn: float = 0, *, fire: float = 150, faint: bool = False) -> None:
    """A ship, nose up, its middle on (x, y): at ``k`` 1 from 180 above it to 176 below, without the ``fire``."""
    f, a = _place(x, y, k, turn), math.radians(turn)
    if fire and not faint:
        flame(paper, _place(x - 142 * k * math.sin(a), y + 142 * k * math.cos(a), k, turn), 34, fire)
    fine = 8 if k > .3 else 4
    wing = drawn("M44 40C104 70 116 120 110 176C92 150 70 136 40 134Z", fine)
    wings = join([wing, Shape(wing.path.transform(-1, 0, 0, 1, 0, 0))])
    body = drawn("M0 -180C52 -130 70 -60 66 10C64 62 54 104 40 138L-40 138C-54 104 -64 62 -66 10C-70 -60 -52 -130 0 -180Z", fine)
    if faint:
        put(paper, f(wings), PALE_DARK)
        put(paper, f(body), PALE)
        put(paper, f(join([oval(0, -34, 32, sides=24), rect(-30, 138, 60, 14, 4)])), PALE_DARK)
        return
    put(paper, f(wings), RED)
    put(paper, f(body), CREAM)
    put(paper, f(body & rect(18, -200, 80, 360)), SAND)
    put(paper, f(body & rect(-90, -200, 180, 104)), RED)
    put(paper, f((body & rect(-90, -96, 180, 9)) | rect(-30, 138, 60, 14, 4)), INK)
    put(paper, f(body & (rect(-90, 84, 180, 12) | rect(-90, 104, 180, 6))), TEAL)
    put(paper, f(oval(0, -34, 34, sides=32)), INK)
    put(paper, f(oval(0, -34, 25, sides=28)), GLASS)
    if k > .25:
        put(paper, f(blob([(-16, -40), (-8, -52), (4, -54), (-6, -42), (-12, -30)], 4)), CREAM)
    put(paper, f(poly([(-7, 60), (7, 60), (10, 172), (-10, 172)])), RED)


def stage(paper, x: float, y: float, k: float = 1.0, turn: float = 0, color: str = TEAL) -> None:
    """A stage that has been dropped, 132 wide and 150 high at ``k`` 1."""
    f = _place(x, y, k, turn)
    put(paper, f(join(poly([(s * 33 - 15, 74), (s * 33 + 15, 74), (s * 33 + 24, 101), (s * 33 - 24, 101)]) for s in (-1, 1)) | rect(-53, -83, 106, 12, 3)), INK)
    put(paper, f(rect(-66, -75, 132, 150, 5)), CREAM)
    put(paper, f(rect(20, -75, 46, 150, 5)), SAND)
    put(paper, f(rect(-66, -59, 132, 16) | rect(-66, 45, 132, 8)), color)


def smoke(x: float, top: float, foot: float, w: float, seed: int = 0) -> Shape:
    """A column of smoke from ``top`` down to ``foot``, spreading on the ground."""
    n = max(1, int((foot - top) / (w * .6)))
    step = (foot - top) / n
    puffs = [oval(x + w * .36 * math.sin(j * 1.9 + seed), top + step * (j + .35), w * (.44 + .32 * (j / n) ** .8 + (j % 3) * .05), sides=20) for j in range(n + 1)]
    ground = [oval(x + q * w * .82, foot - w * .1, w * (.72 - abs(q) * .09), sides=20) for q in (-2, -1, 0, 1, 2)] if foot - top > w * .8 else []
    return join([*puffs, rect(x - w * .34, top, w * .68, foot - top), *ground]) & rect(x - w * 3, top - w * .2, w * 6, foot - top + w * .2)


def launches(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A ship for each number, its nose exactly as high above the ground as the number is large; the one that matters leaves yellow
    smoke. Returns the middle of each and its nose."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise LaunchError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 10
    tall = h - 10
    least = tall * min(values) / most
    k = min(.42, step / 330, least * .8 / 352)
    if k < .1:
        raise LaunchError("火箭太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, nose = Print(), x + step * (i - .5), foot - tall * v / most
        tail, color = nose + 320 * k, YELLOW if i == focus else CREAM
        cloud = smoke(mid, min(tail + 30 * k, foot - 8), foot, min(step * .24, 92 * k), i)
        put(sheet, cloud, color)
        put(sheet, cloud - cloud.move(-step * .035, -3), {YELLOW: "#E9A51F"}.get(color, SAND))
        ship(sheet, mid, nose + 180 * k, k, fire=70 if foot - tail > 60 * k else 0)
        sheets.append(sheet)
        out.append((mid, nose))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10), NEAR)
    return out


def small(paper, x: float, y: float, h: float, *, on: bool = True) -> None:
    """A little ship ``h`` high, flying or still a pale shape."""
    k = h / 420
    ship(paper, x, y - 30 * k, k, fire=92 if on else 0, faint=not on)


def fleet(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` ships in rows; the first ``lit`` are flying. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise LaunchError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.5, 150, across)
    if wide < 20:
        raise LaunchError("火箭太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * 1.38, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def voyage(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A planet for every step and a dotted way between them; the ship has come to ``focus``, and the planets after it are pale. Returns
    the middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise LaunchError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise LaunchError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    r = min(step * .24, h * .2)
    if r < 14:
        raise LaunchError("地方太小，看不清；把 box 放大")
    spots = [(x + step * (i + .5), y + h - r * 1.15 - (h - r * 2.3) * (.0, .22)[i % 2]) for i in range(count)]
    for i, (a, b) in enumerate(zip(spots, spots[1:]), 1):
        long = math.dist(a, b)
        n = max(1, int((long - 2.5 * r) / (r * .34)))
        dots = [oval(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - math.sin(math.pi * t) * r * .5, r * .07, sides=12) for t in ((1.25 * r + (long - 2.5 * r) * (j + .5) / n) / long for j in range(n))]
        put(paper, join(dots), INK if i < now else PALE_DARK)
    sheets = []
    for i, (a, b) in enumerate(spots, 1):
        sheet = Print()
        if i > now:
            planet(sheet, a, b, r, PALE, band=False, shade=PALE_DARK)
        else:
            color, shade = ((TEAL, "#125D66"), (PLUM, "#432458"), (YELLOW, "#E9A51F"), (CREAM, SAND), (TEAL, "#125D66"), (YELLOW, "#E9A51F"))[i - 1]
            planet(sheet, a, b, r, color, band=False, shade=shade)
        if i == now:
            room = b - r - y
            k = min(room / 400, r * 2.2 / 240, .6)
            ship(sheet, a, b - r - 172 * k, k, fire=0)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(a, y + h) for a, _ in spots]


__all__ = ["CREAM", "DUSK", "FAR", "GLASS", "INK", "LaunchError", "NEAR", "PALE", "PALE_DARK", "PLUM", "Print", "RED", "SAND", "STAR", "TEAL", "YELLOW", "blob", "dust", "flame", "fleet", "join", "launches", "oval", "planet", "poly", "put", "rect", "ship", "side_by_side", "small", "smoke", "stage", "star", "stroke", "voyage"]
