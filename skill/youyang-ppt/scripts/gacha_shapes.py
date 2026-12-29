"""A capsule machine: one capsule is one, what is in the globe is what is left, and the mix of colours is the share.

``globe_spots`` and ``bin_spots`` let any number of equal capsules (1-100) come to rest in a round globe or a straight jar:
nothing overlaps, nothing floats, and the same numbers always give the same heap. ``heap`` paints such spots, ``machine`` is
the whole thing with its globe, knob and chute, ``opened`` and ``dome`` are the two halves of an opened capsule, ``tubes``
compares numbers by capsules in equal jars, ``slide`` lets the steps roll down, ``tray`` counts from above, ``spill`` throws
capsules on the floor. Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from functools import lru_cache

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Group = tuple[str, int]
PI, cos, sin = math.pi, math.cos, math.sin

MINT, FOAM, SHADE, GLASS = "#BDE4D2", "#DFF2E9", "#A3D3BF", "#E3F4EB"
COUNTER, COUNTER_DARK, COUNTER_EDGE = "#2F8573", "#286F61", "#7CC0AC"
RED, RED_DARK, RED_LIGHT, WINE = "#E2452F", "#BC3322", "#F0705A", "#6E1A17"
CREAM, CREAM_DARK, INK, NIGHT = "#FFF3DC", "#E5D0AA", "#173A36", "#1B4A43"
STEEL, STEEL_LIGHT, STEEL_DARK, BRASS = "#9DBDB3", "#C8DDD5", "#7FA196", "#C98F1E"
ACCENT, YELLOW, PINK, BLUE = "#5B2A96", "#F7C23C", "#F383A8", "#3F9FDB"
WHITE = "#FFFFFF"
PAGE: Box = (0, 0, 1280, 720)
GAP = 0.8  # the hair of air between two capsules


class GachaError(ValueError):
    """The machine cannot show this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 48) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _put(shape: Sequence[Point], x: float, y: float, k: float = 1.0, turn: float = 0.0) -> list[Point]:
    c, s = cos(turn) * k, sin(turn) * k
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in shape]


def _round(x: float, y: float, w: float, h: float, k: float, steps: int = 8) -> list[Point]:
    corners = ((x + w - k, y + h - k, 0.0), (x + k, y + h - k, PI / 2), (x + k, y + k, PI), (x + w - k, y + k, 1.5 * PI))
    return [(a + k * cos(s + PI / 2 * i / steps), b + k * sin(s + PI / 2 * i / steps)) for a, b, s in corners for i in range(steps + 1)]


def _tail(x: float, y: float, w: float, h: float, k: float) -> list[Point]:
    """The shaded end of a rounded bar: straight on the left, rounded on the right."""
    q = _round(x, y, w, h, k)
    return q[-9:] + q[:9] + [(x, y + h), (x, y)]


def _arc(x: float, y: float, r: float, a: float, b: float, width: float | Callable[[float], float], steps: int = 20, squash: float = 1.0) -> list[Point]:
    return _ribbon([(x + r * cos(a + (b - a) * i / steps), y + squash * r * sin(a + (b - a) * i / steps)) for i in range(steps + 1)], width)


def _slim(width: float) -> Callable[[float], float]:
    return lambda s: width * 0.02 + width * sin(PI * min(1.0, max(0.0, s)))


def _crescent(x: float, y: float, r: float, a: float = 0.72, wide: float = 1.35, deep: float = 0.30, steps: int = 14) -> list[Point]:
    """The side away from the light, which comes from the upper left."""
    out = [(x + r * cos(a - wide + 2 * wide * i / steps), y + r * sin(a - wide + 2 * wide * i / steps)) for i in range(steps + 1)]
    for i in range(1, steps):
        t, w = a + wide - 2 * wide * i / steps, r * (1 - deep * sin(PI * i / steps))
        out.append((x + w * cos(t), y + w * sin(t)))
    return out


def _below(shape: Sequence[Point], turn: float, dip: float) -> list[Point]:
    """The part of a shape around (0, 0) on the coloured side of a seam turned by ``turn``."""
    side, out = [-u * sin(turn) + v * cos(turn) - dip for u, v in shape], []
    for i, p in enumerate(shape):
        if (side[i] >= 0) != (side[i - 1] >= 0):
            k, o = side[i - 1] / (side[i - 1] - side[i]), shape[i - 1]
            out.append((o[0] + (p[0] - o[0]) * k, o[1] + (p[1] - o[1]) * k))
        if side[i] >= 0:
            out.append(p)
    return out


def stamp(paper: Print, art: Print, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, box: Box | None = PAGE) -> None:
    """Lay down what was drawn at size 1 around (0, 0), cut off at the edge of ``box``."""
    window = _rect(*box) if box else None
    for color, shapes in art.layers:
        out = []
        for shape in shapes:
            points = _put(shape, x, y, k, turn)
            if window and any(not (box[0] <= u <= box[0] + box[2] and box[1] <= v <= box[1] + box[3]) for u, v in points):
                points = overlap(points, window)
            if len(points) > 2:
                out.append(points)
        if out:
            paper.layers.append((color, out))


# ---------------------------------------------------------------- how capsules come to rest


def _settle(count: int, r: float, low: float, inside: Callable[[float, float], bool], beside: Callable[[float, float, float], list[Point]], left: float, right: float, way: int = 0) -> tuple[Point, ...] | None:
    """Fill the floor, then always take the lowest free place that rests on two things; ``None`` when it is full."""
    d, dice = 2 * r + GAP, random.Random(count * 7919 + way * 104729 + 13)
    if right < left:
        return None
    most = int((right - left) / d + 1e-9) + 1
    put: list[Point] = []
    if count < most:  # a few on the floor, close together in the middle
        step = min(d * 1.10, (right - left) / max(1, count - 1))
        put = [((left + right) / 2 + (i - (count - 1) / 2) * step, low) for i in range(count)]
        return tuple(put)
    spare = (right - left) - (most - 1) * d
    parts = [dice.random() + 0.15 for _ in range(most - 1)]
    x = left
    for i in range(most):
        put.append((x, low))
        if i < most - 1:
            x += d + spare * parts[i] / sum(parts)
    if most == 1:
        put = [((left + right) / 2, low)]
    spots: list[Point] = []

    def offer(j: int) -> None:
        a, b = put[j]
        near = [p for p in put if p != (a, b) and math.dist(p, (a, b)) < 2 * d]
        new = list(beside(a, b, d))
        for u, v in near:
            far = math.dist((a, b), (u, v))
            h = math.sqrt(max(0.0, d * d - far * far / 4))
            for s in (1, -1):
                x, y = (a + u) / 2 + s * h * (v - b) / far, (b + v) / 2 - s * h * (u - a) / far
                if min(a, u) + 0.01 < x < max(a, u) - 0.01 and y < (b + v) / 2:
                    new.append((x, y))
        spots.extend(p for p in new if p[1] <= low + 1e-6 and inside(*p) and all(math.dist(p, q) >= d - 1e-6 for q in put))

    for j in range(len(put)):
        offer(j)
    while len(put) < count:
        if not spots:
            return None
        deep = max(p[1] for p in spots)
        spot = dice.choice([p for p in spots if p[1] > deep - r * 0.10])
        put.append(spot)
        spots[:] = [p for p in spots if math.dist(p, spot) >= d - 1e-6]
        offer(len(put) - 1)
    return tuple(put)


def _check(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 100:
        raise GachaError("扭蛋要 1–100 颗，再多就数不清了")


@lru_cache(maxsize=512)
def _in_globe(cx: float, cy: float, big: float, floor: float, count: int, r: float) -> tuple[Point, ...] | None:
    wall, low = big - r - GAP, floor - r - GAP
    if wall <= 0 or wall * wall <= (low - cy) ** 2:
        return None

    def beside(a: float, b: float, d: float) -> list[Point]:
        far = math.dist((a, b), (cx, cy))
        if not abs(wall - d) < far < wall + d:
            return []
        k = (wall * wall - d * d + far * far) / (2 * far)
        h, e, f = math.sqrt(max(0.0, wall * wall - k * k)), (a - cx) / far, (b - cy) / far
        both = [(cx + k * e - s * h * f, cy + k * f + s * h * e) for s in (1, -1)]
        return [(x, y) for x, y in both if cy < y < b and (x - cx) * (x - a) > 0]  # only the lower half of the glass carries

    edge = math.sqrt(wall * wall - (low - cy) ** 2)
    return _settle(count, r, low, lambda x, y: math.dist((x, y), (cx, cy)) <= wall + 1e-6, beside, cx - edge, cx + edge)


@lru_cache(maxsize=512)
def _in_bin(x: float, y: float, w: float, h: float, count: int, r: float, way: int = 0) -> tuple[Point, ...] | None:
    left, right, low = x + r + GAP / 2, x + w - r - GAP / 2, y + h - r - GAP

    def beside(a: float, b: float, d: float) -> list[Point]:
        out = []
        for side, way in ((left, -1), (right, 1)):
            if abs(side - a) < d and (side - a) * way >= -1e-6:
                out.append((side, b - math.sqrt(d * d - (side - a) ** 2)))
        return out

    return _settle(count, r, low, lambda u, v: left - 1e-6 <= u <= right + 1e-6 and v - r >= y, beside, left, right, way)


def _largest(rest: Callable[[float], tuple[Point, ...] | None], start: float, least: float, top: float) -> tuple[float, tuple[Point, ...]]:
    r = start
    while r >= least:
        spots = rest(round(r, 3))
        if spots and min(v for _, v in spots) - r >= top:
            return round(r, 3), spots
        r *= 0.975
    raise GachaError("地方太小，一颗扭蛋看不清；放大一些，或者少放几颗")


def globe_spots(cx: float, cy: float, big: float, floor: float, count: int, r: float | None = None, *, full: float = 0.62, most: float = 0.17) -> tuple[float, tuple[Point, ...]]:
    """Where ``count`` capsules rest in a globe of radius ``big`` with a flat floor; returns their radius and centres.

    Without ``r`` they are as large as they can be while the heap stays under ``full`` of the height."""
    _check(count)
    if r is not None:
        spots = _in_globe(cx, cy, big, floor, count, r)
        if spots is None:
            raise GachaError("罐子装不下这么多颗；把扭蛋画小一些，或者少放几颗")
        return r, spots
    return _largest(lambda k: _in_globe(cx, cy, big, floor, count, k), big * most, 7, floor - (floor - cy + big) * full)


def bin_spots(box: Box, count: int, r: float | None = None, *, most: float = 40.0, way: int = 0) -> tuple[float, tuple[Point, ...]]:
    """Where ``count`` capsules rest in a straight jar; ``way`` picks another heap of the same number."""
    _check(count)
    x, y, w, h = box
    if r is not None:
        spots = _in_bin(x, y, w, h, count, r, way)
        if spots is None:
            raise GachaError("罐子装不下这么多颗；把扭蛋画小一些，或者少放几颗")
        return r, spots
    return _largest(lambda k: _in_bin(x, y, w, h, count, k, way), min(most, w / 2 - GAP), 7, y)


def shuffle(groups: Sequence[Group], seed: int = 5) -> list[str]:
    """One colour for every capsule, exactly as many as each group says, mixed the same way every time."""
    if not groups or any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for _, n in groups):
        raise GachaError("每种扭蛋的颗数要是整数，不能是负的")
    out = [color for color, n in groups for _ in range(n)]
    random.Random(seed).shuffle(out)
    return out


# ---------------------------------------------------------------- one capsule


def capsule(paper: Print, x: float, y: float, r: float, color: str, turn: float = 0.0, *, glass: str = GLASS) -> None:
    """A closed capsule: clear above, coloured below, its seam turned by ``turn``."""
    n = 14 if r < 16 else 18 if r < 36 else 34
    bowl = [(cos(PI * i / n), sin(PI * i / n)) for i in range(n + 1)] + [(-cos(PI * i / n), 0.2 * sin(PI * i / n)) for i in range(1, n)]
    paper.fill(_oval(x, y, r, r, n * 2), mix(glass, color, 0.26), 0)
    paper.fill(_put(_oval(0, 0, 1, 0.2, n * 2), x, y, r, turn), mix(color, INK, 0.16), 1)
    paper.fill(_put(bowl, x, y, r, turn), color, 2)
    dark = _below(_crescent(0, 0, 1, steps=n), turn, 0.16)
    if len(dark) > 2:
        paper.fill(_put(dark, x, y, r), mix(color, INK, 0.20), 3)
    paper.fill(_put(_arc(0, 0, 0.985, 0.10, PI - 0.10, 0.10, n - 2, 0.2), x, y, r, turn), mix(color, WHITE, 0.45), 4)
    paper.fill(_put(_arc(0, 0, 0.76, PI * 1.08, PI * 1.42, _slim(0.15), max(8, n - 8)), x, y, r), WHITE, 5)


def heap(paper: Print, spots: Sequence[Point], colors: Sequence[str], r: float, *, seed: int = 8, glass: str = GLASS) -> None:
    """A capsule at every spot, each lying its own way; they do not touch, so a hundred cost no more shapes than ten."""
    if len(spots) != len(colors):
        raise GachaError("有几个位置，就要给几种颜色")
    dice = random.Random(seed)
    with paper.apart():
        for (x, y), color in zip(spots, colors):
            capsule(paper, x, y, r, color, dice.choice((-1, 1)) * dice.triangular(0, 2.2, 0.3), glass=glass)


def dome(paper: Print, x: float, y: float, k: float = 60, *, floor: str | None = COUNTER_DARK) -> None:
    """The clear half, lying open side down on y; ``k`` is its radius."""
    art = Print()
    if floor:
        art.fill(_oval(0.20, -0.14, 1.04, 0.24), floor)
    art.fill([(cos(PI + PI * i / 36), -0.22 + sin(PI + PI * i / 36)) for i in range(37)] + [(cos(PI * i / 36), -0.22 + 0.22 * sin(PI * i / 36)) for i in range(1, 36)], "#CFEBDF")
    art.fill(_oval(0, -0.22, 0.96, 0.19), "#8CC8B5")
    art.fill(_crescent(0, -0.22, 1, -0.62, 0.60, 0.22, 24), "#AFDACA")
    art.fill(_arc(0, -0.22, 0.98, 0, PI, 0.065, 30, 0.22), WHITE)
    art.fill(_arc(0, -0.22, 0.78, PI * 1.12, PI * 1.38, _slim(0.13), 14), WHITE)
    stamp(paper, art, x, y, k)


def opened(paper: Print, x: float, y: float, k: float = 60, color: str = ACCENT, toy: str | None = "rabbit", *, turn: float = -0.13, floor: str | None = COUNTER_DARK, size: float = 1.0, rise: float = 0.0) -> None:
    """The coloured half standing open on y, something sitting in it (``rise`` lifts that); ``k`` is its radius."""
    art = Print()
    if floor:
        art.fill(_oval(0.26, -0.02, 0.92, 0.14), floor)
    art.fill(_put(_oval(0, 0, 1, 0.27), 0, -1, 1, turn), mix(color, "#000000", 0.36))
    if toy:
        _toy(art, toy, 0.02, -0.52 - rise, size / 62)
    art.fill(_put([(cos(PI * i / 34), sin(PI * i / 34)) for i in range(35)] + [(-cos(PI * i / 34), 0.27 * sin(PI * i / 34)) for i in range(1, 34)], 0, -1, 1, turn), color)
    art.fill([(u, v - 1) for u, v in _below(_crescent(0, 0, 1, 0.72, 1.35, 0.26, 30), turn, 0.2)], mix(color, "#000000", 0.24))
    art.fill(_put(_arc(0, 0, 0.99, 0, PI, lambda s: 0.016 + 0.085 * min(1, 9 * s, 9 * (1 - s)), 34, 0.27), 0, -1, 1, turn), mix(color, WHITE, 0.45))
    art.fill(_arc(0, -1, 0.78, PI * 0.72, PI * 0.93, _slim(0.1), 12), mix(color, WHITE, 0.40))
    stamp(paper, art, x, y, k)


# ---------------------------------------------------------------- what can be inside


def _rabbit(p: Print) -> None:
    body, dim = "#FFFAF0", "#E9DCC6"
    for side, lean in ((-1, -0.16), (1, 0.34)):
        for a, b, tone in ((11, 30, body if side < 0 else dim), (5, 20, PINK)):
            p.fill(_put([(u, v - 27) for u, v in _oval(0, 0, a, b, 28)], side * 11, -78, 1, lean), tone)
    p.fill([(u, min(v, 0)) for u, v in _oval(0, -20, 28, 26, 40)], dim)
    p.fill(_oval(0, -62, 31, 27, 44), body)
    for side in (-1, 1):
        p.fill(_oval(side * 12 - 2, -65, 3.4, 4.4, 18), INK)
        p.fill(_oval(side * 19 - 2, -55, 5, 3.2, 18), "#F9B9CB")
    p.fill(_oval(-2, -57, 3.4, 2.4, 14), PINK)
    p.fill(curve([(-26, -42), (0, -34), (26, -42), (24, -31), (0, -23), (-24, -31)], 6), YELLOW)


def _duck(p: Print) -> None:
    body, dark = "#FFD766", "#E3A72B"
    p.fill([(24, -34), (50, -48), (42, -18), (26, -8)], dark)
    p.fill([(u, min(v, 0)) for u, v in _oval(6, -24, 36, 28, 44)], body)
    p.fill(_oval(16, -24, 18, 13, 30), dark)
    p.fill(_oval(-6, -66, 27, 26, 44), body)
    p.fill(curve([(-28, -66), (-44, -64), (-50, -58), (-40, -53), (-26, -56)], 6), "#EF7B2E")
    p.fill(_oval(-14, -72, 3.8, 4.8, 18), INK)
    p.fill(_oval(-5, -60, 5.4, 3.4, 18), "#F6A25C")
    p.fill(curve([(-4, -90), (0, -104), (10, -108), (6, -98), (6, -89)], 5), dark)


def _pig(p: Print) -> None:
    body, dark = "#FBB3C8", "#E37A9C"
    for u in (-24, 10):
        p.fill(_round(u, -16, 14, 16, 4), dark)
    p.fill(_arc(40, -44, 8, -2.4, 2.6, 4.6, 14), dark)
    p.fill(_oval(2, -42, 40, 33, 48), body)
    p.fill([(-30, -62), (-28, -88), (-8, -74)], dark)
    p.fill([(6, -74), (24, -86), (26, -62)], dark)
    p.fill(_oval(-12, -40, 15, 11, 30), dark)
    for u in (-17, -7):
        p.fill(_oval(u, -40, 2.6, 4, 14), WINE)
    for u in (-28, 6):
        p.fill(_oval(u, -55, 3.4, 4.4, 16), INK)


def _whale(p: Print) -> None:
    body, dark, pale = "#6CBBEA", "#2D7FB6", "#E4F4FB"
    p.fill(curve([(34, -30), (48, -52), (36, -70), (54, -70), (60, -60), (70, -70), (84, -62), (68, -50), (56, -22)], 7), dark)
    p.fill([(u, min(v, 0)) for u, v in _oval(0, -28, 46, 34, 52)], body)
    p.fill([(u, min(v, 0)) for u, v in _oval(-8, -4, 38, 17, 40)], pale)
    p.fill(curve([(14, -20), (30, -14), (34, -2), (20, -4), (8, -12)], 5), dark)
    p.fill(_oval(-26, -32, 3.6, 4.6, 16), INK)
    for way in (-1, 1):
        p.fill(_ribbon(curve([(-4, -62), (-4 + way * 3, -78), (-4 + way * 16, -86), (-4 + way * 24, -76)], 7, False), lambda _: 6), dark)


def _house(p: Print) -> None:
    p.fill(_rect(-30, -46, 60, 46), CREAM)
    p.fill(_rect(12, -46, 18, 46), CREAM_DARK)
    p.fill(_rect(16, -84, 12, 24), RED_DARK)
    p.fill([(-42, -44), (0, -84), (42, -44)], RED)
    p.fill([(u, min(v, 0)) for u, v in _round(-10, -30, 20, 40, 7)], INK)


def _loop(p: Print) -> None:
    for turn in (0, PI):
        p.fill(_put(_arc(0, 0, 32, -2.75, -0.42, 13, 24), 0, -38, 1, turn), CREAM if turn else YELLOW)
        p.fill(_put([(14, -10), (46, -16), (36, 14)], 0, -38, 1, turn), CREAM if turn else YELLOW)


def _tag(p: Print) -> None:
    p.fill([(-30, -76), (0, -96), (30, -76), (30, 0), (-30, 0)], YELLOW)
    p.fill([(18, -84), (30, -76), (30, 0), (18, 0)], "#DDA32A")
    p.fill(_oval(0, -76, 6.5, sides=20), WINE)
    for u in (-1, 1):
        p.fill(_ribbon([(u * 13, -60), (0, -44)], lambda _: 5.4), INK)
    p.fill(_rect(-2.7, -45, 5.4, 32), INK)
    for v in (-38, -27):
        p.fill(_rect(-14, v, 28, 5), INK)


def _pencil(p: Print) -> None:
    for shape, tone in ((_rect(-11, -78, 22, 78), RED), (_rect(4, -78, 7, 78), RED_DARK), (_rect(-11, -20, 22, 9), STEEL_LIGHT), ([(-11, -78), (11, -78), (0, -108)], CREAM), ([(-4.4, -96), (4.4, -96), (0, -108)], INK)):
        p.fill(_put(shape, 0, 0, 1, 0.16), tone)


def _note(p: Print) -> None:
    p.fill(_put(_rect(-26, -92, 52, 88), 0, 0, 1, -0.10), CREAM)
    for i, wide in enumerate((34, 34, 22)):
        p.fill(_put(_rect(-17, -78 + i * 13, wide, 4.6), 0, 0, 1, -0.10), INK)


TOYS: dict[str, Callable[[Print], None]] = {
    "rabbit": _rabbit, "duck": _duck, "pig": _pig, "whale": _whale,
    "house": _house, "loop": _loop, "tag": _tag, "pencil": _pencil, "note": _note,
}  # fmt: skip


def _toy(paper: Print, kind: str, x: float, y: float, k: float) -> None:
    if kind not in TOYS:
        raise GachaError(f"扭蛋里没有“{kind}”；可以放 {'、'.join(TOYS)}")
    art = Print()
    TOYS[kind](art)
    stamp(paper, art, x, y, k, box=None)


def toy(paper: Print, kind: str, x: float, y: float, k: float = 1.0, *, floor: str | None = COUNTER_DARK) -> None:
    """A toy on its own, standing on y; about 80 wide and 90-130 high at size 1."""
    if floor:
        paper.fill(_oval(x + 10 * k, y - 1 * k, 40 * k, 6 * k), floor)
    _toy(paper, kind, x, y, k)


def coin(paper: Print, x: float, y: float, k: float = 30, *, floor: str | None = COUNTER_DARK) -> None:
    """A brass coin lying flat, its middle at (x, y); ``k`` is its radius."""
    if floor:
        paper.fill(_oval(x + k * 0.27, y + k * 0.24, k * 1.1, k * 0.33), floor)
    paper.fill(_oval(x, y + k * 0.2, k, k * 0.30), BRASS)
    paper.rect(x - k, y, 2 * k, k * 0.2, BRASS)
    paper.fill(_oval(x, y, k, k * 0.30), YELLOW)
    paper.fill(_oval(x, y, k * 0.72, k * 0.20), "#E0A62B")
    paper.fill(_oval(x, y + k * 0.03, k * 0.66, k * 0.17), "#FAD061")


# ---------------------------------------------------------------- the machine


def globe(paper: Print, cx: float, cy: float, big: float, floor: float, groups: Sequence[Group], *, r: float | None = None, seed: int = 98, full: float = 0.62) -> tuple[float, tuple[Point, ...]]:
    """The glass and what is left in it; returns the radius and the places of the capsules."""
    k, wall = big / 200, big * 0.045
    paper.fill(_oval(cx, cy, big, sides=96), "#F7FCF9")
    paper.fill(_oval(cx, cy, big - wall, sides=96), GLASS)
    paper.fill(_crescent(cx, cy, big - wall, 0.35, 1.25, 0.16, 40), "#CDE9DD")
    colors, spots, size = shuffle(groups, seed) if groups else [], (), 0.0
    if colors:
        size, spots = globe_spots(cx, cy, big - wall, floor, len(colors), r, full=full)
        heap(paper, spots, colors, size)
    paper.fill(_arc(cx, cy, big - 32 * k, PI * 1.17, PI * 1.33, _slim(14 * k), 26), WHITE)
    return size, spots


def knob(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = -0.62, box: Box | None = PAGE) -> None:
    """The knob on its steel plate, 82 wide at size 1, its bar turned by ``turn``."""
    art = Print()
    art.fill(_oval(3, 4, 41, sides=120), "#C9AF7E")
    art.fill(_oval(0, 0, 41, sides=120), STEEL)
    art.fill(_oval(0, 0, 34, sides=110), STEEL_LIGHT)
    art.fill(_put(_round(-37, -9, 74, 25, 12, 16), 2, 4, 1, turn), STEEL_DARK)
    art.fill(_put(_round(-37, -12.5, 74, 25, 12, 16), 0, 0, 1, turn), RED)
    art.fill(_put(_round(-30, -9, 60, 5, 2.5), 0, 0, 1, turn), RED_LIGHT)
    art.fill(_oval(0, 0, 7, sides=60), CREAM)
    stamp(paper, art, x, y, k, box=box)


def slot(paper: Print, x: float, y: float, k: float = 1.0, *, coin: bool = True, box: Box | None = PAGE) -> None:
    """The coin slot, 42 wide and 62 high at size 1, the next coin half way in."""
    art = Print()
    art.fill(_round(-19, -29, 42, 62, 8), STEEL_DARK)
    art.fill(_round(-21, -31, 42, 62, 8), STEEL_LIGHT)
    art.fill(_round(-4, -22, 8, 44, 4), INK)
    if coin:
        for shift, wide, tone in ((1, 19, BRASS), (-1, 18, YELLOW)):
            art.fill([(shift + wide * cos(b), 19 * sin(b)) for b in (-PI / 2 + PI * i / 20 for i in range(21))], tone)
    stamp(paper, art, x, y, k, box=box)


def _body(p: Print, coin_in: bool, turn: float) -> None:
    """The stand from the collar down, around x = 0, its foot on y = 0."""
    p.fill([(-134, -222), (134, -222), (160, -16), (-160, -16)], RED)
    p.fill([(112, -222), (134, -222), (160, -16), (134, -16)], RED_DARK)
    p.fill([(-125, -202), (-118, -202), (-139, -34), (-147, -34)], RED_LIGHT)
    p.rect(-136, -218, 272, 8, WINE)
    p.fill(_round(-148, -248, 296, 32, 11), CREAM)
    p.fill(_tail(96, -248, 52, 32, 11), CREAM_DARK)
    p.fill(_round(-178, -24, 356, 24, 8), CREAM)
    p.fill(_tail(122, -24, 56, 24, 8), CREAM_DARK)
    p.fill(_round(-104, -201, 212, 98, 16), WINE)
    p.fill(_round(-106, -204, 212, 97, 16), CREAM)
    for u in (-94, 94):
        for v in (-193, -118):
            p.fill(_oval(u, v, 3.4, sides=14), "#C9AF7E")
    knob(p, -32, -155.5, turn=turn, box=None)
    slot(p, 58, -157, coin=coin_in, box=None)
    w, b = CHUTE, -10
    arch = lambda e: [((w + e) * cos(PI + PI * i / 24), -58 + (28 + e) * sin(PI + PI * i / 24)) for i in range(25)] + [(w + e, b), (-w - e, b)]  # noqa: E731
    p.fill(arch(9), CREAM)
    p.fill([q for q in arch(9) if q[0] > w - 3] + [(w - 3, b)], CREAM_DARK)
    p.fill(arch(0), WINE)
    p.fill([(-w + 12, -36), (w - 12, -36), (w, b), (-w, b)], "#A5301F")
    p.fill([(-w - 9, -20), (w + 9, -20), (w + 26, 10), (-w - 26, 10)], RED_LIGHT)
    p.fill([(-w - 26, 10), (w + 26, 10), (w + 26, 21), (-w - 26, 21)], RED_DARK)


CHUTE = 54.0  # half the width of the opening at size 1: a capsule has to get out of it


def machine(paper: Print, x: float, y: float, k: float = 1.0, groups: Sequence[Group] = (), *, r: float | None = None, seed: int = 98, coin: bool = True, turn: float = -0.62, wall: str | None = SHADE, box: Box | None = PAGE, full: float = 0.62, edge: float | None = None, floor: str = COUNTER_DARK) -> tuple[float, list[Point]]:
    """The whole machine standing on y, x its middle; 356 wide and 632 high at size 1. ``edge`` is where the counter meets the wall, so
    that the shadow bends there. Returns the capsules' radius and places."""
    if wall:
        cast = Print()
        for shape in (_oval(52, -384, 200, sides=90), _oval(52, -576, 112, 42), [(52, -248), (200, -248), (232, 0), (52, 0)]):
            cast.fill(shape, wall)
        stamp(paper, cast, x, y, k, box=box if edge is None else (0, 0, PAGE[2], edge))
    if edge is not None:
        up = (y - edge) / k
        flat = Print()
        flat.fill([(-170, 9), (180, 9), (232 - up * 0.129, -up), (0, -up)], floor)
        stamp(paper, flat, x, y, k, box=box)
    art = Print()
    size, spots = globe(art, 0, -400, 200, -248, groups, r=r, seed=seed, full=full)
    top, wide = -570, 112
    art.fill(_oval(0, top - 46, 20, 15), CREAM)
    art.fill([(20 * cos(b), top - 46 + 15 * sin(b)) for b in (-1.2 + 0.12 * i for i in range(21))], CREAM_DARK)
    lid = [(-wide * cos(PI * i / 40), top - 42 * sin(PI * i / 40) ** 0.8) for i in range(41)]
    art.fill(lid, RED)
    art.fill([*lid[25:], (wide * 0.60, top), *[(wide * (0.60 - 0.27 * v), top - 38 * v) for v in (0.35, 0.7)]], RED_DARK)
    art.fill(_ribbon([(-(wide - 22) * cos(a), top - 30 * sin(a)) for a in (0.35 + 0.05 * i for i in range(13))], _slim(8)), RED_LIGHT)
    art.fill(_round(-wide - 9, top - 4, 2 * wide + 18, 17, 8), CREAM)
    art.fill(_tail(wide * 0.62, top - 4, wide * 0.38 + 9, 17, 8), CREAM_DARK)
    _body(art, coin, turn)
    stamp(paper, art, x, y, k, box=box)
    return size * k, [(x + u * k, y + v * k) for u, v in spots]


def stand(paper: Print, x: float, y: float, k: float = 1.0, *, coin: bool = True, turn: float = -0.62, box: Box | None = PAGE) -> None:
    """Only the red stand, for a close view; its foot is on y and its collar 248 above at size 1."""
    art = Print()
    _body(art, coin, turn)
    stamp(paper, art, x, y, k, box=box)


def bowl(paper: Print, cx: float, cy: float, big: float, groups: Sequence[Group], *, r: float | None = None, seed: int = 98, full: float = 0.62) -> tuple[float, tuple[Point, ...]]:
    """The globe alone on a cream collar, 2 x ``big`` wide and 2.01 x ``big`` high."""
    out = globe(paper, cx, cy, big, cy + big * 0.76, groups, r=r, seed=seed, full=full)
    paper.fill(_round(cx - big * 0.76, cy + big * 0.76, big * 1.52, big * 0.17, big * 0.05), CREAM)
    paper.fill(_tail(cx + big * 0.48, cy + big * 0.76, big * 0.28, big * 0.17, big * 0.05), CREAM_DARK)
    paper.rect(cx - big * 0.68, cy + big * 0.93, big * 1.36, big * 0.08, RED)
    return out


# ---------------------------------------------------------------- the numbers


def _jars(paper: Print, rooms: Sequence[Box], heaps: Sequence[tuple[Sequence[Point], Sequence[str]]], r: float, seed: int) -> None:
    """Straight jars that do not touch, all of one kind of shape laid down together."""
    with paper.apart():
        for x, y, w, h in rooms:
            paper.fill(_rect(x - 7, y - 14, w + 14, h + 20), "#F7FCF9", 0)
            paper.fill(_rect(x, y - 14, w, h + 14), GLASS, 1)
            paper.fill(_rect(x + w * 0.93, y - 14, w * 0.07, h + 14), "#CDE9DD", 2)
    heap(paper, [p for spots, _ in heaps for p in spots], [c for _, colors in heaps for c in colors], r, seed=seed)
    with paper.apart():
        for x, y, w, h in rooms:
            paper.fill(_round(x - 13, y - 22, w + 26, 13, 6), CREAM, 0)
            paper.fill(_round(x - 13, y + h, w + 26, 14, 6), CREAM, 0)
            paper.fill(_tail(x + w * 0.80, y + h, w * 0.20 + 13, 14, 6), CREAM_DARK, 1)


def jar(paper: Print, box: Box, groups: Sequence[Group], r: float, *, seed: int = 98) -> tuple[Point, ...]:
    """A straight open jar with its capsules; ``box`` is the room inside. Returns their places."""
    colors = shuffle(groups, seed)
    spots = bin_spots(box, len(colors), r, way=seed)[1] if colors else ()
    _jars(paper, [box], [(spots, colors)], r, seed)
    return spots


def tubes(paper: Print, values: Sequence[float], box: Box, *, each: float = 1, focus: int | None = None, color: str = YELLOW, colors: Sequence[str] | None = None) -> list[Point]:
    """Equal jars side by side, one capsule for every ``each``; returns the middle of every rim."""
    if not 2 <= len(values) <= 7 or min(values) < 0:
        raise GachaError("要 2–7 个罐子，数不能是负的")
    if not each > 0 or any(abs(v / each - round(v / each)) > 1e-9 for v in values):
        raise GachaError("一颗代表多少（each）要能把每个数都除尽，罐里才没有半颗；换一个 each")
    counts = [round(v / each) for v in values]
    if max(counts) < 1 or max(counts) > 100 or sum(counts) > 240:
        raise GachaError("一个罐子最多 100 颗，合起来最多 240 颗；把 each 调大，让一颗代表更多")
    x, y, w, h = box
    step = w / len(values)
    if step < 60 or h < 120:
        raise GachaError("地方太小，罐子看不清；放大一些，或者少放几个")
    room, best = (y + 22, h - 36), None
    for across in range(1, 11):
        r = min(38.0, (step * 0.80 - 26) / across / 2 - GAP / 2)
        if r < 7:
            break
        wide = across * (2 * r + GAP) + 0.01
        while r >= 7:
            if all(not n or _in_bin(0, room[0], round(wide, 3), room[1], n, round(r, 3), i) for i, n in enumerate(counts, 1)):
                if best is None or r > best[0]:
                    best = (round(r, 3), round(wide, 3))
                break
            r *= 0.97
            wide = across * (2 * r + GAP) + 0.01
        if best and across == 1 and best[0] >= 15:
            break  # one on top of another: the height is the number
    if best is None:
        raise GachaError("地方太小，一颗扭蛋看不清；放大一些，或者把 each 调大")
    r, wide = best
    out, rooms, heaps = [], [], []
    for i, n in enumerate(counts, 1):
        mid = x + step * (i - 0.5)
        tone = colors[i - 1] if colors else ACCENT if i == focus else color
        spots = bin_spots((0, room[0], wide, room[1]), n, r, way=i)[1] if n else ()
        rooms.append((mid - wide / 2, room[0], wide, room[1]))
        heaps.append(([(u + mid - wide / 2, v) for u, v in spots], [tone] * n))
        out.append((mid, y))
    _jars(paper, rooms, heaps, r, 8)
    return out


def tray(paper: Print, box: Box, colors: Sequence[str], across: int, *, floor: str = "#4E100F") -> list[Point]:
    """Capsules in a flat tray seen from straight above, in rows; returns their places."""
    if not 1 <= len(colors) <= 100 or across < 1:
        raise GachaError("托盘里放 1–100 颗，每排至少一颗")
    x, y, w, h = box
    rows = math.ceil(len(colors) / across)
    step = min(w / across, h / rows)
    if step < 18:
        raise GachaError("托盘太小，一颗扭蛋看不清；放大一些，或者少放几颗")
    r, left, top = step * 0.42, x + (w - step * across) / 2, y + (h - step * rows) / 2
    spots = [(left + step * (i % across + 0.5), top + step * (i // across + 0.5)) for i in range(len(colors))]
    above(paper, spots, colors, r, floor=floor)
    return spots


def above(paper: Print, spots: Sequence[Point], colors: Sequence[str], r: float, *, floor: str = SHADE) -> None:
    """Closed capsules seen from above: a coloured rim, the clear half on top."""
    n = 24 if r < 26 else 36
    with paper.apart():
        for (x, y), color in zip(spots, colors):
            paper.fill(_oval(x + r * 0.10, y + r * 0.14, r, sides=n), floor, 0)
            paper.fill(_oval(x, y, r, sides=n), color, 1)
            paper.fill(_crescent(x, y, r, 0.8, 1.3, 0.16, 14), mix(color, INK, 0.22), 2)
            paper.fill(_oval(x, y, r * 0.80, sides=n), mix(color, WHITE, 0.45), 3)
            paper.fill(_oval(x + r * 0.05, y + r * 0.07, r * 0.66, sides=n), mix(color, WHITE, 0.16), 4)
            paper.fill(_arc(x, y, r * 0.52, PI * 1.05, PI * 1.45, _slim(r * 0.15), 10), WHITE, 5)


def spill(count: int, box: Box, r: float, *, seed: int = 3, avoid: Sequence[Box] = ()) -> list[Point]:
    """Capsules lying all over a floor seen from above, never on each other; returns their places."""
    _check(count)
    x, y, w, h = box
    if min(w, h) < 2 * r:
        raise GachaError("地上放不下这么多颗；地方放大一些，或者把扭蛋画小")
    dice, out = random.Random(seed), []
    for _ in range(count):
        best, room = None, 0.0
        for _ in range(500):
            p = (dice.uniform(x + r, x + w - r), dice.uniform(y + r, y + h - r))
            if any(a - r < p[0] < a + c + r and b - r < p[1] < b + d + r for a, b, c, d in avoid):
                continue
            far = min((math.dist(p, q) for q in out), default=1e9)
            if far > 2 * r + 3 and (best is None or abs(far - 2.5 * r) < room):
                best, room = p, abs(far - 2.5 * r)
        if best is None:
            raise GachaError("地上放不下这么多颗；地方放大一些，或者把扭蛋画小")
        out.append(best)
    return out


def track(paper: Print, landings: Sequence[Box], *, stop: bool = True) -> None:
    """A chute on the wall: flat landings (x, y, width, thickness), a slope from each to the next, a bracket under every one."""
    for x, y, w, thick in landings:
        paper.fill([(x + w / 2 - 26, y + thick), (x + w / 2 + 26, y + thick), (x + w / 2, y + thick + 24)], RED_DARK)
        paper.fill(_oval(x + w / 2, y + thick + 7, 3.4, sides=14), CREAM)
    for (a, b, c, thick), (u, v, _, _) in zip(landings, landings[1:]):
        paper.fill([(a + c, b), (u, v), (u, v + thick), (a + c, b + thick)], RED_DARK)
    for i, (x, y, w, thick) in enumerate(landings):
        paper.rect(x, y, w, thick, RED)
        paper.rect(x, y, w, 4, RED_LIGHT)
        if stop and i == len(landings) - 1:
            paper.fill(_round(x + w - 8, y - 22, 12, 22 + thick, 4), RED)


def slide(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The steps as capsules rolling down a chute, the one that matters opened; returns the middle under every landing."""
    if not 2 <= steps <= 6:
        raise GachaError("一条滑道上放 2–6 步")
    x, y, w, h = box
    step = w / steps
    r = min(46.0, step * 0.20, h * 0.16)
    if r < 14:
        raise GachaError("地方太小，扭蛋看不清；放大一些，或者少放几步")
    flat, first = step * 0.70, y + r * 3.1
    drop = min((y + h - 36 - first) / (steps - 1), step * 0.42)
    if drop < 12:
        raise GachaError("滑道太平，看不出往下滚；把地方放高一些")
    landings = [(x + step * i + (step - flat) / 2, first + drop * i, flat, 11.0) for i in range(steps)]
    track(paper, landings)
    out = []
    for i, (a, b, c, thick) in enumerate(landings, 1):
        if i == focus:
            opened(paper, a + c / 2, b, r, ACCENT, "note", floor=None)
        else:
            capsule(paper, a + c / 2, b - r, r, (YELLOW, PINK, BLUE)[(i - 1) % 3], 0.5 * (i - 1) - 0.3)
        out.append((a + c / 2, b + thick + 24))
    return out
