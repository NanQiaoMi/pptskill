"""A pool table under a lamp: one ball is one thing, it rolls as far as its number, and a ball in the pocket is done.

``table`` is the whole table from above, eight diamonds long and four wide, cropped wherever the page ends. ``bank_shot``
works a shot backwards from the pocket, so the angle in is the angle out and the way is as long as asked. ``route`` draws
that way with one dot for every diamond. ``rolls`` compares numbers by distance, ``racks`` counts balls ten to a triangle,
``rails`` puts the steps on the cushions a ball touches. Everything is a flat polygon: no gradient, filter or clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from typing import NamedTuple

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

CLOTH, LIT, DARK, NIGHT = "#6E1730", "#7E1E39", "#4A0D1F", "#1A070C"
CUSHION, NOSE, FAINT = "#95294A", "#B84A69", "#D98BA0"
WOOD, GRAIN, PLANK, EDGE, LEATHER = "#532F1F", "#3E2216", "#60382A", "#8A5936", "#24120C"
IVORY, INK, CHALK, DEEP = "#F7ECD6", "#3A0F1C", "#86CDEB", "#1F5F86"  # DEEP is the chalk blue that can be read on ivory
SHADE = "#DDCBAB"  # what falls on an ivory floor
BLACK, GOLD, BLUE, RED, PLUM, ORANGE, GREEN, MAROON = "#221A20", "#F2A93B", "#2F86B5", "#DE5340", "#70509C", "#E0752F", "#2F8A6C", "#A33A3A"
SUITS = (GOLD, BLUE, RED, PLUM, ORANGE, GREEN, MAROON)  # 1–7; 9–15 wear the same as stripes
PAGE: Box = (0, 0, 1280, 720)
BALL, CUSH, RAIL = 0.20, 0.235, 0.306  # of one diamond: the ball's radius, the cushion, the wood (balls are drawn larger than life)


class BilliardsError(ValueError):
    """The shot cannot be played like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _wedge(x: float, y: float, inner: float, outer: float, a: float, b: float) -> list[Point]:
    n = max(6, int(abs(b - a) * 14))
    turn = [a + (b - a) * i / n for i in range(n + 1)]
    return [(x + outer * cos(t), y + outer * sin(t)) for t in turn] + [(x + inner * cos(t), y + inner * sin(t)) for t in reversed(turn)]


def ring(paper: Print, x: float, y: float, r: float, color: str = CHALK, wide: float = 3.0) -> None:
    """Where a ball will be: an outline of exactly its size."""
    paper.fill(_wedge(x, y, r - wide, r, 0, 2 * PI), color)


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def way(a: Point, b: Point) -> Point:
    long = math.dist(a, b) or 1.0
    return (b[0] - a[0]) / long, (b[1] - a[1]) / long


# ---------------------------------------------------------------- balls


def digits(paper: Print, word: str, x: float, y: float, high: float, turn: float = 0.0, ink: str = BLACK, ground: str = IVORY) -> None:
    """A number painted on a ball, its middle at (x, y)."""
    from glyph_shapes import extent, place, strokes  # noqa: PLC0415 - reads the font file

    parts, at = [], 0.0
    for char in word:
        shape = place(strokes(char), 0, 0, high)
        parts.append((shape, at))
        at += extent(shape)[2] + high * 0.10
    wide, c, s = at - high * 0.10, cos(turn), sin(turn)
    put = lambda ring, dx: [(x + (u + dx - wide / 2) * c - (v - high / 2) * s, y + (u + dx - wide / 2) * s + (v - high / 2) * c) for u, v in ring]  # noqa: E731
    for shape, dx in parts:
        for stroke in shape:
            paper.fill(put(stroke[0], dx), ink)
    for shape, dx in parts:
        for stroke in shape:
            for hole in stroke[1:]:
                paper.fill(put(hole, dx), ground)


def _cap(x: float, y: float, r: float, axis: Sequence[float], c: float, sides: int = 96) -> list[Point]:
    """The part that can be seen of a cap on the ball: everything around ``axis`` cut off at ``c`` of the radius."""
    n = math.hypot(*axis)
    a = [v / n for v in axis]
    e = (0, 0, 1) if abs(a[2]) < 0.9 else (1, 0, 0)
    dot = sum(p * q for p, q in zip(e, a))
    e1 = [p - q * dot for p, q in zip(e, a)]
    n = math.hypot(*e1)
    e1 = [v / n for v in e1]
    e2 = [a[1] * e1[2] - a[2] * e1[1], a[2] * e1[0] - a[0] * e1[2], a[0] * e1[1] - a[1] * e1[0]]
    s = math.sqrt(1 - c * c)
    edge = [[c * a[i] + s * (cos(2 * PI * k / sides) * e1[i] + sin(2 * PI * k / sides) * e2[i]) for i in range(3)] for k in range(sides)]
    if all(q[2] >= 0 for q in edge):
        return [(x + r * q[0], y + r * q[1]) for q in edge]
    if all(q[2] < 0 for q in edge):
        return []
    first = next(k for k in range(sides) if edge[k][2] >= 0 > edge[k - 1][2])
    seen = []
    while edge[(first + len(seen)) % sides][2] >= 0:
        seen.append(edge[(first + len(seen)) % sides])
    mid = math.atan2(a[1], a[0])
    wrap = lambda t: (t + PI) % (2 * PI) - PI  # noqa: E731
    u, v = wrap(math.atan2(seen[-1][1], seen[-1][0]) - mid), wrap(math.atan2(seen[0][1], seen[0][0]) - mid)
    return [(x + r * q[0], y + r * q[1]) for q in seen] + [(x + r * cos(mid + u + (v - u) * i / 24), y + r * sin(mid + u + (v - u) * i / 24)) for i in range(25)]


def ball(paper: Print, x: float, y: float, r: float, number: int = 0, *, lamp: Point = (900, 330), turn: float = 0.0, floor: str | None = DARK, color: str | None = None, dim: float = 0.0) -> None:
    """One ball, its middle at (x, y): 0 is the cue ball, 1–7 plain, 8 black, 9–15 striped. ``lamp`` sets light and shadow."""
    if not 0 <= number <= 15:
        raise BilliardsError("球号要在 0–15 之间，0 是母球")
    d, far = way(lamp, (x, y)), min(1.0, math.dist(lamp, (x, y)) / (12.4 * r))
    if floor:
        s = r * (0.26 + 0.38 * far)
        paper.fill(_ribbon([(x, y), (x + d[0] * s, y + d[1] * s)], 2 * r - 3), floor)
        paper.fill(_oval(x + d[0] * s, y + d[1] * s, r - 1.5), floor)
    sides = 120 if r > 90 else 72
    light = _oval(x - d[0] * r * 0.30, y - d[1] * r * 0.30, r * 1.04, sides=sides)
    tone = lambda c: mix(c, NIGHT, dim) if dim else c  # noqa: E731
    suit = color or (IVORY if number == 0 else BLACK if number == 8 else SUITS[(number - 1) % 8])

    def lay(shape: list[Point], c: str, k: float) -> None:
        if len(shape) > 2:
            paper.fill(shape, tone(mix(c, NIGHT, k)))
            paper.fill(overlap(shape, light), tone(c))

    lay(_oval(x, y, r, sides=sides), suit, 0.30 if suit == IVORY else 0.36)
    if number > 8:
        for side in (1, -1):
            lay(_cap(x, y, r, (-sin(turn) * side, cos(turn) * side, 0.16 * side), 0.56), IVORY, 0.30)
    if number:
        n = math.sqrt(1.04)
        bx, by = x + r * d[0] * 0.20 / n * 0.885, y + r * d[1] * 0.20 / n * 0.885
        lay(_cap(x, y, r, (d[0] * 0.20, d[1] * 0.20, 1), 0.885), IVORY, 0.16)
        if r >= 14:
            digits(paper, str(number), bx, by, r * (0.52 if number < 10 else 0.44), turn, tone(BLACK), tone(IVORY))
    if r >= 9 and not dim:
        hx, hy, a = x - d[0] * r * 0.72, y - d[1] * r * 0.72, math.atan2(d[1], d[0]) + PI / 2
        u, v = r * 0.19, r * 0.088
        paper.fill([(hx + u * cos(t) * cos(a) - v * sin(t) * sin(a), hy + u * cos(t) * sin(a) + v * sin(t) * cos(a)) for t in (2 * PI * i / 24 for i in range(24))], "#FFFFFF")


def balls(paper: Print, spots: Sequence[Point], r: float, colors: Sequence[str], *, floor: str | None = DARK, light: Point = (0.55, -0.83)) -> None:
    """Many plain balls that do not overlap, lit from one side; every tone is one shape, however many there are."""
    lx, ly = light
    with paper.apart():
        for (x, y), c in zip(spots, colors):
            if floor:
                paper.fill(_oval(x - lx * r * 0.34, y - ly * r * 0.34, r * 0.97, sides=30), floor, 0)
            disk = _oval(x, y, r, sides=36)
            paper.fill(disk, mix(c, NIGHT, 0.32), 1)
            paper.fill(overlap(disk, _oval(x + lx * r * 0.30, y + ly * r * 0.30, r * 1.04, sides=36)), c, 2)
            paper.fill(_oval(x + lx * r * 0.58, y + ly * r * 0.58, r * 0.15, sides=12), "#FFFFFF", 3)


# ---------------------------------------------------------------- the table


class Table(NamedTuple):
    """Where things are on a drawn table: ``at`` turns diamonds into pixels, ``pockets`` run round from the first corner."""

    at: Callable[[float, float], Point]
    unit: float
    r: float
    pockets: tuple[Point, ...]


CORNERS = ((0, 0), (8, 0), (8, 4), (0, 4))


def table(paper: Print, x: float, y: float, unit: float, *, upright: bool = False, lamp: tuple[float, float, float, float] | None = None, box: Box = PAGE, aim: Sequence[tuple[float, float]] = (), detail: bool = True, floor: str | None = None) -> Table:
    """The table from above. (x, y) is where the noses of the cushions meet in its first corner, ``unit`` one diamond.

    ``lamp`` is a pool of light (middle and half axes, in pixels); ``aim`` names diamonds to colour, as places in diamonds.
    """
    if unit < 24:
        raise BilliardsError("球台太小，袋口和星都看不清；一格至少 24 像素")
    at = (lambda u, v: (x + v * unit, y + u * unit)) if upright else (lambda u, v: (x + u * unit, y + v * unit))  # noqa: E731
    put = lambda shape, color: crop(paper, [[at(u, v) for u, v in shape]], color, box)  # noqa: E731
    rim, q = CUSH + RAIL, random.Random(7)
    corner = 0.24
    outer = [(cx + sx * corner + corner * cos(a), cy + sy * corner + corner * sin(a)) for cx, cy, sx, sy, start in ((8 + rim, -rim, -1, 1, -PI / 2), (8 + rim, 4 + rim, -1, -1, 0), (-rim, 4 + rim, 1, -1, PI / 2), (-rim, -rim, 1, 1, PI)) for a in (start + PI / 2 * i / 8 for i in range(9))]
    if floor:
        put([(u + 0.16, v + 0.20) for u, v in outer], floor)
    put(outer, WOOD)
    sides = (lambda u, v: (u, -v), lambda u, v: (u, 4 + v), lambda u, v: (-v, u), lambda u, v: (8 + v, u))  # v grows outwards
    inlaid = []
    for i, side in enumerate(sides):
        long, lay = (8, _strip) if i < 2 else (4, _strip)
        for lo, hi, tone in ((0.02, 0.30, PLANK),):  # a lighter board let into the rail
            put([side(*p) for p in lay(-0.10, CUSH + lo + 0.055, long + 0.10, CUSH + hi - 0.045)], tone)
        if detail:
            for _ in range(long * 3):
                a, wide, v = q.uniform(0, long - 0.9), q.uniform(0.35, 1.3), CUSH + q.uniform(0.09, 0.24)
                put([side(*p) for p in ((a, v), (a + wide / 2, v - 0.010), (min(long, a + wide), v), (a + wide / 2, v + 0.010))], q.choice((GRAIN, WOOD, "#6E4433")))
        put([side(*p) for p in lay(-rim + corner, rim - 0.034, long + rim - corner, rim)], EDGE if i in (0, 2) else GRAIN)
        put([side(*p) for p in lay(-0.2, CUSH, long + 0.2, CUSH + 0.028)], GRAIN)
        for k in range(1, long):
            if long == 4 or k != 4:
                u, v = side(k, CUSH + 0.165)
                color = CHALK if any(math.dist((u, v), spot) < 0.75 for spot in aim) else IVORY
                inlaid.append(([side(k - 0.065, CUSH + 0.165), side(k, CUSH + 0.125), side(k + 0.065, CUSH + 0.165), side(k, CUSH + 0.205)], color))
    for shape, color in inlaid:
        put(shape, color)
    put(_rect(-CUSH, -CUSH, 8 + 2 * CUSH, 4 + 2 * CUSH), CLOTH)
    if lamp:
        bed = [at(u, v) for u, v in ((-CUSH, -CUSH), (8 + CUSH, 4 + CUSH))]
        inside = _rect(bed[0][0], bed[0][1], bed[1][0] - bed[0][0], bed[1][1] - bed[0][1])
        crop(paper, [overlap(_oval(*lamp, 120), inside)], LIT, box)
    for i, side in enumerate(sides):
        runs = ((0, 8),) if i > 1 else ((0, 4), (4, 8))
        for a, b in runs:
            a, b = (0, 4) if i > 1 else (a, b)
            middle = i < 2
            left = (0.376, 0.282) if middle and a == 4 else (0.459, 0.235)
            right = (0.376, 0.282) if middle and b == 4 else (0.459, 0.235)
            nose = (a + left[0], b - right[0])
            put([side(*p) for p in _strip(nose[0], -0.053, nose[1], 0)], DARK)
            put([side(*p) for p in ((a + left[1] * (1 if a == 4 else 0.2), CUSH), (b - right[1] * (1 if b == 4 and middle else 0.2), CUSH), (nose[1], 0), (nose[0], 0))], CUSHION)
            put([side(*p) for p in _strip(nose[0], 0, nose[1], 0.030)], NOSE)
    spots = []
    for u, v, big in (*((u + (0.082 if u else -0.082), v + (0.082 if v else -0.082), True) for u, v in CORNERS[:1]), (4, -0.153, False), *((u + (0.082 if u else -0.082), v + (0.082 if v else -0.082), True) for u, v in CORNERS[1:3]), (4, 4.153, False), (-0.082, 4.082, True)):
        r = 0.294 if big else 0.27
        out = math.atan2((1 if v > 2 else -1), (1 if u > 4 else -1) if big else 0)
        half = 1.92 if big else 1.27
        put(_wedge(u, v, r - 0.012, r + 0.076, out - half, out + half), LEATHER)
        put(_wedge(u, v, r + 0.046, r + 0.062, out - half, out + half), EDGE)
        spots.append(at(u, v))
        hole(paper, spots[-1], r * unit, math.atan2(*(b - a for a, b in zip(spots[-1][::-1], at(u + cos(out), v + sin(out))[::-1]))), box=box)
    return Table(at, unit, unit * BALL, tuple(spots))


def _strip(a: float, b: float, c: float, d: float) -> list[Point]:
    return [(a, b), (c, b), (c, d), (a, d)]


def hole(paper: Print, middle: Point, r: float, out: float, *, box: Box = PAGE) -> None:
    """The dark of a pocket, a little light on the wall that faces the table; ``out`` is the way out of the table."""
    crop(paper, [_oval(*middle, r, sides=90)], NIGHT, box)
    lit = _wedge(*middle, r * 0.82, r, out - 1.2, out + 1.2)
    n = len(lit) // 2
    crop(paper, [[lit[i], lit[i + 1], lit[-i - 2], lit[-i - 1]] for i in range(n - 1)], "#3D1A22", box)


def sunk(paper: Print, pocket: Point, r: float, number: int, *, lean: Point = (-0.09, 0.15), turn: float = 0.5) -> None:
    """A ball that is already in the pocket: whole, and in the dark."""
    ball(paper, pocket[0] + lean[0] * r, pocket[1] + lean[1] * r, r * 0.97, number, lamp=(pocket[0] - 9 * r, pocket[1] + 8 * r), turn=turn, floor=None, dim=0.34)


# ---------------------------------------------------------------- shots


class Shot(NamedTuple):
    """The cue ball starts at ``cue``, turns at ``bank``, is at ``ghost`` when it meets ``target``, which ends in ``pocket``."""

    cue: Point
    bank: Point
    ghost: Point
    target: Point
    pocket: Point

    @property
    def legs(self) -> tuple[tuple[Point, Point], ...]:
        return (self.cue, self.bank), (self.bank, self.ghost), (self.target, self.pocket)

    @property
    def long(self) -> float:
        return sum(math.dist(a, b) for a, b in self.legs)


def bank_shot(target: Point, pocket: Point, bank: Point, r: float, long: float) -> Shot:
    """The one-cushion shot off an upright cushion at ``bank`` (the ball's middle) that is ``long`` from cue ball to pocket."""
    d = way(target, pocket)
    ghost = (target[0] - 2 * r * d[0], target[1] - 2 * r * d[1])
    out = way(ghost, bank)
    left = long - math.dist(bank, ghost) - math.dist(target, pocket)
    if left < 3 * r:
        raise BilliardsError("全程太短，母球摆不下；把总格数加大，或者把目标球挪近袋口")
    if abs(out[0]) < 0.2 or -d[0] * out[0] - d[1] * out[1] < 0.1:
        raise BilliardsError("这个角度打不进：母球撞上以后，目标球走不到那个袋；换一个袋口或换一颗星")
    return Shot((bank[0] - out[0] * left, bank[1] + out[1] * left), bank, ghost, target, pocket)


def along(legs: Sequence[tuple[Point, Point]], at: float) -> Point:
    """The place ``at`` pixels from the start of the way."""
    for a, b in legs:
        long = math.dist(a, b)
        if at <= long + 1e-6:
            d = way(a, b)
            return a[0] + d[0] * at, a[1] + d[1] * at
        at -= long
    return legs[-1][1]


def route(paper: Print, legs: Sequence[tuple[Point, Point]], unit: float, *, clear: Sequence[tuple[float, float, float]] = (), color: str = CHALK, wide: float = 4.4, dot: float = 9.0, parts: int = 10) -> list[Point]:
    """The way of a ball: dashes, and one dot for every whole ``unit``; nothing is drawn inside ``clear`` (x, y, radius)."""
    long, step = sum(math.dist(a, b) for a, b in legs), unit / parts
    ends = [sum(math.dist(a, b) for a, b in legs[: i + 1]) for i in range(len(legs))]
    for i in range(int(long / step + 1e-6)):
        a, b = (i + 0.25) * step, (i + 0.75) * step
        if dot and i % parts in (0, parts - 1) and not (i < 1 or i * step > long - step * 1.5):
            continue
        if any(a < e < b for e in ends):
            continue
        p, q = along(legs, a), along(legs, b)
        if any(math.dist(m, (x, y)) < k for m in (p, q) for x, y, k in clear):
            continue
        paper.fill(_ribbon([p, q], wide), color)
    dots = [along(legs, k * unit) for k in range(1, int(long / unit + 1e-6) + 1)] if dot else []
    for x, y in dots:
        paper.fill(_oval(x, y, dot, sides=28), color)
    return dots


def blocked(paper: Print, start: Point, end: Point, clear: Sequence[tuple[float, float, float]], *, color: str = FAINT, dot: float = 3.0, step: float = 11.0) -> None:
    """The straight way that cannot be played, as small dots; ``clear`` keeps them off the balls."""
    d, long = way(start, end), math.dist(start, end)
    for i in range(1, int(long / step)):
        p = (start[0] + d[0] * i * step, start[1] + d[1] * i * step)
        if all(math.dist(p, (x, y)) > k for x, y, k in clear):
            paper.fill(_oval(*p, dot, sides=14), color)


# ---------------------------------------------------------------- the cue, the chalk, the triangle


def cue(paper: Print, tip: Point, toward: Point, k: float = 1.0, *, box: Box = PAGE, floor: str | None = DARK, long: float = 1100, butt: float = 470) -> None:
    """A cue with its tip at ``tip``, pointing at ``toward``, ``long`` at size 1; its shadow falls away behind it."""
    d = way(tip, toward)
    n = (-d[1], d[0])
    if n[1] < 0:
        n = (-n[0], -n[1])  # the shaded side is the lower one
    put = lambda s, w: (tip[0] - d[0] * s * k + n[0] * w * k, tip[1] - d[1] * s * k + n[1] * w * k)  # noqa: E731
    half = lambda s: 6.6 + s * 0.0105  # noqa: E731
    bar = lambda a, b, lo=-1.0, hi=1.0: [put(a, half(a) * lo), put(b, half(b) * lo), put(b, half(b) * hi), put(a, half(a) * hi)]  # noqa: E731
    lay = lambda shape, color: crop(paper, [shape], color, box)  # noqa: E731
    if floor:
        lay([(x + (4 + s * 0.030) * k, y + (12 + s * 0.046) * k) for (x, y), s in zip(bar(0, long), (0, long, long, 0))], floor)
    lay(bar(10, long), "#E3B678")
    lay(bar(10, long, 0.30), "#B98547")
    lay(bar(10, long, -0.62, -0.30), "#F6D9A6")
    lay(bar(8, 30), IVORY)
    lay(bar(8, 30, 0.30), "#CFC0A4")
    lay([put(0, -5), put(0, 5), put(3, 6.6), put(9, 6.7), put(9, -6.7), put(3, -6.6)], "#3E8FBA")
    if butt < long:
        lay(bar(butt, long), "#2B1620")
        lay(bar(butt, long, -0.62, -0.34), "#5B3444")
        lay(bar(butt - 8, butt + 4), IVORY)
        lay(bar(butt + 8, butt + 12), GOLD)
        for w in (-0.5, 0.18, 0.62):  # points of light wood let into the butt
            lay([put(butt + 14, half(butt) * (w - 0.17)), put(butt + 14, half(butt) * (w + 0.17)), put(butt + 120, half(butt) * w)], "#9C5A34")


def chalk(paper: Print, x: float, y: float, size: float = 38, turn: float = 0.22, *, floor: str = LEATHER) -> None:
    """A cube of chalk from above, a hollow worn into it."""
    c, s = cos(turn), sin(turn)
    square = lambda k, dx=0.0, dy=0.0: [(x + dx + (u * c - v * s) * k * size / 2, y + dy + (u * s + v * c) * k * size / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]  # noqa: E731
    paper.fill(square(1, size * 0.13, size * 0.18), floor)
    paper.fill(square(1), "#2C6E94")
    paper.fill(square(0.84), CHALK)
    paper.fill(_oval(x, y, size * 0.25, sides=36), "#4F9EC6")
    paper.fill(_oval(x + size * 0.05, y + size * 0.05, size * 0.19, sides=36), "#69B5D8")


def triangle(paper: Print, x: float, y: float, r: float, rows: int = 4, *, turn: float = 0.0, frame: bool = True, floor: str | None = SHADE, ground: str | None = CLOTH) -> list[Point]:
    """A wooden triangle from above around ``rows`` rows of balls, the ball at its top at (x, y); returns every place in it.

    ``turn`` swings it round that ball; without ``frame`` only the places are worked out.
    """
    if not 2 <= rows <= 5:
        raise BilliardsError("一个三角框放 2–5 排球")
    high = math.sqrt(3) * r
    swing = lambda u, v: (x + u * cos(turn) - v * sin(turn), y + u * sin(turn) + v * cos(turn))  # noqa: E731
    seats = [swing((j - i / 2) * 2 * r, i * high) for i in range(rows) for j in range(i + 1)]
    if not frame:
        return seats
    tips = [seats[0], seats[-1], seats[-rows]]
    hull = lambda by: [(cx + by * cos(a), cy + by * sin(a)) for (cx, cy), mid in zip(tips, (-PI / 2, PI / 6, PI * 5 / 6)) for a in (turn + mid - PI / 3 + PI * 2 / 3 * i / 10 for i in range(11))]  # noqa: E731
    outer = hull(r * 1.62)
    if floor:
        paper.fill([(u - r * 0.20, v + r * 0.34) for u, v in outer], floor)
    paper.fill(outer, WOOD)
    paper.fill(hull(r * 1.52), EDGE)
    paper.fill(hull(r * 1.40), "#A06A40")
    paper.fill(hull(r * 1.16), GRAIN)
    if ground:
        paper.fill(hull(r * 1.07), ground)
    return seats


def cue_rack(paper: Print, x: float, y: float, count: int, k: float = 0.44, *, gap: float = 74, wall: str = GRAIN) -> list[Point]:
    """Cues standing in a wooden rack on the wall; (x, y) is the left end of its foot. Returns the tips."""
    if not 1 <= count <= 8:
        raise BilliardsError("球杆架放 1–8 根球杆")
    wide, tall, tips = gap * count + 30, 1100 * k, []
    paper.rect(x + 8, y + 10, wide, 54, wall)
    paper.rect(x + 6, y - tall * 0.70 + 8, wide, 30, wall)
    paper.rect(x, y - tall * 0.70, wide, 30, PLANK)
    paper.rect(x, y - tall * 0.70, wide, 5, EDGE)
    for i in range(count):
        mid = x + 15 + gap * (i + 0.5)
        paper.fill(_ribbon([(mid + 9, y), (mid + 9, y - tall + 6)], lambda u: k * (36 - 22 * u)), wall)
        cue(paper, (mid, y - tall), (mid, y - tall - 9), k, floor=None)
        half = k * 26
        paper.fill(_rect(mid - half, y - tall * 0.70 + 9, half * 2, 12), CLOTH)  # a leather clip holds it
        tips.append((mid, y - tall))
    paper.rect(x, y - 12, wide, 60, PLANK)
    paper.rect(x, y - 12, wide, 6, EDGE)
    paper.rect(x, y + 42, wide, 6, GRAIN)
    return tips


def tray(paper: Print, box: Box, numbers: Sequence[int], *, places: int = 0) -> list[Point]:
    """The return tray under a table, seen from the front: the potted balls lie side by side from the left."""
    x, y, w, h = box
    r = h * 0.40
    places = max(places, len(numbers))
    if not numbers or places * 2.1 * r + r > w:
        raise BilliardsError("球槽里至少放一颗，也不能放到槽外面；放少一些，或者把槽放长")
    paper.rect(x, y, w, h, "#120507")
    paper.rect(x, y, w, h * 0.10, "#000000")
    paper.rect(x, y + h * 0.90, w, h * 0.10, CLOTH)
    spots = [(x + r * 1.3 + i * 2.06 * r, y + h * 0.90 - r) for i in range(places)]
    for spot, n in zip(spots, numbers):
        ball(paper, *spot, r, n, lamp=(spot[0] - r * 2, spot[1] - r * 8), floor=None, turn=0.12)
    for spot in spots[len(numbers) :]:
        ring(paper, *spot, r, FAINT, 3)
    return spots


# ---------------------------------------------------------------- the opening shot


STAGE = (170, 1188 - 8 * 170, 92)  # one diamond, and where the first corner of the big table is


def stage(paper: Print, aim: Sequence[tuple[float, float]] = ()) -> Table:
    """The big table that fills a page: its upper right part under the lamp, the left end beyond the page."""
    unit, x, y = STAGE
    paper.rect(0, 0, 1280, 720, LEATHER)
    return table(paper, x, y, unit, lamp=(900, 340, 500, 430), aim=aim)


def seven() -> Shot:
    """The shot of the cover: off the second diamond of the right cushion, seven diamonds from cue ball to pocket."""
    unit, x, y = STAGE
    r, pocket = unit * BALL, (x + 4 * unit, y - 0.153 * unit)
    d = way((100, 170), (0, 0))
    return bank_shot((pocket[0] - d[0] * 225, pocket[1] - d[1] * 225), pocket, (x + 8 * unit - r, y + 2 * unit), r, 7 * unit)


def opening(paper: Print) -> Shot:
    """The cover: the 8 stands in the straight way, so the cue ball goes round by one cushion and the 10 drops."""
    s, lamp, unit = seven(), (900, 340), STAGE[0]
    here = stage(paper, ((8, 2),))
    r, block = here.r, ((s.cue[0] + s.ghost[0]) / 2, (s.cue[1] + s.ghost[1]) / 2)
    blocked(paper, s.cue, s.ghost, [(*s.cue, r + 5), (*block, r + 5), (*s.ghost, r + 4)])
    ring(paper, *s.ghost, r)
    ring(paper, *s.bank, r)
    route(paper, s.legs, unit, clear=[(*s.cue, r + 5), (*s.target, r + 5)])
    sunk(paper, here.pockets[2], r, 5)
    chalk(paper, 1262, STAGE[2] + 2.52 * unit, 30)
    for x, y, number, turn in ((1036, 196, 1, -0.35), (940, 650, 11, 0.7), (1006, 634, 4, -0.2), (1104, 590, 9, 0.5), (*block, 8, 0.2), (*s.target, 10, -0.45), (*s.cue, 0, 0.0)):
        ball(paper, x, y, r, number, lamp=lamp, turn=turn)
    d = way(s.cue, s.bank)
    cue(paper, (s.cue[0] - d[0] * (r + 12), s.cue[1] - d[1] * (r + 12)), s.cue)
    return s


# ---------------------------------------------------------------- the numbers


def rack_places(count: int, box: Box, *, across: int = 0) -> tuple[list[tuple[float, float, int]], float]:
    """Where every triangle of ten goes: (x, y of its top ball, balls in it), and the radius of a ball."""
    if not 1 <= count <= 100:
        raise BilliardsError("球最多数到 100 颗，再多就数不清了")
    x, y, w, h = box
    many = math.ceil(count / 10)
    wide, high, gap = 6 + 3.24, 3 * math.sqrt(3) + 1.62 * 2, 0.9  # one triangle in ball radii, with its frame
    size = lambda n: min(w / (n * wide + (n - 1) * gap), h / (math.ceil(many / n) * high + (math.ceil(many / n) - 1) * gap))  # noqa: E731
    across = across or max(range(1, many + 1), key=size)
    r, rows = min(size(across), 30.0), math.ceil(many / across)
    if r < 8:
        raise BilliardsError("地方太小，一颗球看不清；放大一些，或者少放几颗")
    top = y + (h - r * (rows * high + (rows - 1) * gap)) / 2
    out = []
    for i in range(many):
        row, col = divmod(i, across)
        full = min(across, many - row * across)
        left = x + (w - r * (full * wide + (full - 1) * gap)) / 2
        out.append((left + r * (col * (wide + gap) + wide / 2), top + r * (row * (high + gap) + 1.62), min(10, count - i * 10)))
    return out, r


def racks(paper: Print, count: int, lit: int, box: Box, *, across: int = 0, gone: bool = False, color: str = CHALK, plain: str = IVORY, last: bool = True, floor: str = SHADE) -> list[Point]:
    """One ball is one, ten to a triangle; the last ``lit`` are chalk blue, or gone from their places. Returns the balls."""
    if not 0 <= lit <= count:
        raise BilliardsError("挑出来的不能比总数多")
    places, r = rack_places(count, box, across=across)
    seats: list[Point] = []
    for x, y, n in places:
        seats += triangle(paper, x, y, r, floor=floor)[:n]
    marked = set(range(count - lit, count) if last else range(lit))
    stay = [i for i in range(count) if not (gone and i in marked)]
    balls(paper, [seats[i] for i in stay], r * 0.965, [color if i in marked else plain for i in stay])
    if gone:
        for i in sorted(marked):
            ring(paper, *seats[i], r * 0.86, color, max(2.2, r * 0.15))
    return seats


def roll_radius(values: Sequence[float], box: Box) -> float:
    """The largest ball that fits its line and still shows that the smallest number has moved."""
    least = min(values) / max(values)
    return min(box[3] / len(values) * 0.34, 44.0, box[2] * least / (2.3 + 2 * least))


def rolls(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, r: float = 0, numbers: Sequence[int] | None = None, unit: float = 0) -> list[Point]:
    """Balls played along their own lines: from its ring to its middle each has gone exactly as far as its number.

    ``unit`` puts a dot on the way for every so many. Returns where each ball stopped.
    """
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise BilliardsError("要 2–6 颗球，数都要大于 0")
    x, y, w, h = box
    lane = h / len(values)
    r = r or roll_radius(values, box)
    if lane * 0.34 < 15 or w < 9 * 15:
        raise BilliardsError("地方太小，球滚不开；放大一些，或者少放几颗")
    reach, out = w - 2 * r, []
    if r < 15 or reach * min(values) / max(values) < 2.29 * r:
        raise BilliardsError("最小的一颗几乎没有动，看不出走了多远；换一种画法")
    for i, v in enumerate(values, 1):
        here, at = focus is None or i == focus, y + lane * (i - 0.5)
        start, stop = (x + r, at), (x + r + reach * v / max(values), at)
        tone = CHALK if here else FAINT
        ring(paper, *start, r, tone, 3)
        route(paper, [(start, stop)], unit * reach / max(values) if unit else reach / 24, clear=((*start, r + 4), (*stop, r + 6)), color=tone, dot=r * 0.20 if unit else 0, parts=10 if unit else 1, wide=4.4)
        ball(paper, *stop, r, (numbers[i - 1] if numbers else (10 if i == focus else (1, 3, 4, 5, 6, 7)[(i - 1) % 6])), lamp=(stop[0] + r * 5, at - r * 7), turn=-0.2)
        out.append(stop)
    return out


def rails(paper: Print, steps: int, box: Box, *, focus: int | None = None, r: float = 0, bleed: bool = False) -> list[Point]:
    """The steps as a ball going from cushion to cushion, the last one a pocket; returns where it touches each time.

    The touches stand at equal distances, so the angle in is the angle out every time. ``bleed`` runs the rails to the page edges.
    """
    if not 2 <= steps <= 6:
        raise BilliardsError("一条路线放 2–6 步")
    x, y, w, h = box
    r = r or min(h * 0.085, 30.0)
    span = h - 2 * (CUSH + RAIL) * r / BALL * 0.96 - 2 * r
    deep = (span + 1.8 * r) / max(span, 1.0)  # the last leg goes on past the cushion at the same slope, into the pocket
    step = (w - 3.6 * r) / (steps - 1.5 + deep)
    if r < 13 or span < 3 * r or step < 4.0 * r:
        raise BilliardsError("地方太小，路线折不开；放大一些，或者少放几步")
    unit = r / BALL
    cush, wood = CUSH * unit * 0.96, RAIL * unit * 0.96
    lo, hi = (0.0, 1280.0) if bleed else (x, x + w)
    top, low = y + cush + wood, y + h - cush - wood
    paper.rect(lo, y, hi - lo, h, WOOD)
    q = random.Random(5)
    for edge, sign in ((y, 1), (y + h, -1)):
        paper.fill(_strip(lo, edge + sign * wood * 0.18, hi, edge + sign * wood * 0.84), PLANK)
        for _ in range(12):
            a, long, v = q.uniform(lo, hi - 160), q.uniform(60, 150), edge + sign * wood * q.uniform(0.26, 0.76)
            paper.fill([(a, v), (a + long / 2, v - 1.2), (a + long, v), (a + long / 2, v + 1.2)], GRAIN)
        paper.fill(_strip(lo, edge, hi, edge + sign * wood * 0.10), EDGE if sign > 0 else GRAIN)
    paper.rect(lo, y + wood, hi - lo, h - 2 * wood, LIT)
    spots = [(x + 1.9 * r + step * (i - 0.5), top + r if i % 2 else low - r) for i in range(1, steps + 1)]
    hole = spots[-2][0] + step * deep
    spots[-1] = (hole, spots[-1][1])
    for edge, back, sign, cut in ((top, y + wood, 1, steps % 2 == 1), (low, y + h - wood, -1, steps % 2 == 0)):
        runs = ((lo, hole - 2.0 * r), (hole + 2.0 * r, hi)) if cut else ((lo, hi),)
        for a, b in runs:
            if b - a < 2:
                continue
            a2, b2 = a + (0.5 * r if cut and a > lo else 0) * -1, b + (0.5 * r if cut and b < hi else 0)
            paper.fill([(a, edge), (b, edge), (b, edge + sign * 7), (a, edge + sign * 7)], DARK)
            paper.fill([(a2, back), (b2, back), (b, edge), (a, edge)], CUSHION)
            paper.fill(_strip(a, edge - sign * 4, b, edge), NOSE)
    cup = (hole, top - 0.80 * r if steps % 2 else low + 0.80 * r)
    out = -PI / 2 if steps % 2 else PI / 2
    paper.fill(_wedge(*cup, 1.34 * r, 1.68 * r, out - 1.34, out + 1.34), LEATHER)
    paper.fill(_wedge(*cup, 1.54 * r, 1.60 * r, out - 1.34, out + 1.34), EDGE)
    paper.fill(_oval(*cup, 1.36 * r), NIGHT)
    n = int((hi - lo) / step) + 2
    for i in range(-n, n):  # diamonds: one over every touch
        u = spots[0][0] + i * step
        for v, taken in ((y + wood * 0.52, steps % 2 == 1), (y + h - wood * 0.52, steps % 2 == 0)):
            if lo + 9 < u < hi - 9 and not (taken and abs(u - hole) < 2.4 * r):
                paper.fill([(u - 9, v), (u, v - 5.5), (u + 9, v), (u, v + 5.5)], IVORY)
    start = (spots[0][0] - step / 2, (top + low) / 2)
    stops = [start, *spots[:-1], cup]
    legs = list(zip(stops, stops[1:]))
    whole = sum(math.dist(a, b) for a, b in legs)
    route(paper, legs, whole / round(whole / 17), clear=[(*start, r + 5), *((*s, r * 0.55) for s in spots[:-1]), (*cup, r * 1.2)], dot=0, parts=1, wide=4)
    for i, spot in enumerate(spots, 1):
        if i == steps:
            sunk(paper, cup, r, 10 if focus in (None, steps) else 1, lean=(0, 0), turn=0.0)
        else:
            if i == focus:
                paper.fill(_oval(*spot, r), CHALK)
            ring(paper, *spot, r, CHALK, 3)
            if i != focus:
                paper.fill(_oval(*spot, r * 0.22, sides=20), CHALK)
    ball(paper, *start, r, 0, lamp=(start[0] + 5 * r, start[1] - 7 * r))
    return [*spots[:-1], cup]
