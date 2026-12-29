"""A cake on a stand, cut open: how much is cut out is the share, how thick a layer is is the number, one candle is one.

A round cake is seen from a little above, so its top is an ellipse. Shares are cut on the circle itself and only then
flattened, which keeps every wedge exactly as large as its number. A cut shows the layers inside: sponge, cream and
strawberries, with crumbs. Everything is flat colour; shapes are cut to size here, so nothing needs a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from cyanotype_shapes import Print, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

WALL, TABLE, SHADE, INK, RED, WINE, PINK, BLUSH = "#C9D8C5", "#F3E7D3", "#DCCBB2", "#3F2018", "#B3241F", "#8A181B", "#E08A84", "#F6B8A8"
CHOCOLATE, DARK, SPONGE, CREAM, SHADOW_CREAM, WHITE = "#5B3226", "#3F2018", "#7C4A36", "#FFF6E6", "#E8D3BC", "#FFFDF6"
STAND, STAND_LIGHT, STAND_DARK = "#9DB6AC", "#B7CCC2", "#6E8A82"
PLATE, PLATE_SHADE, SEED, LEAF, GOLD = "#FFFFFF", "#D9DED6", "#F9D58A", "#5F8A4E", "#E3A63C"
BERRY, BERRY_DARK, BERRY_LIGHT = "#D5362F", "#9F1F25", "#F0776A"
NIGHT, NIGHT_TABLE, GLOW = "#2B2530", "#4A3A3C", "#FFD894"
PAGE: Box = (0, 0, 1280, 720)


class CakeError(ValueError):
    """The cake cannot be cut like this; the message says what to change."""


@dataclass(frozen=True)
class Flavour:
    """What a cake is made of: icing on top, cream on the side, sponge and filling inside."""

    top: str = CHOCOLATE
    drip: str = SPONGE
    side: str = CREAM
    side_shade: str = SHADOW_CREAM
    sponge: str = SPONGE
    crumb: str = CHOCOLATE
    filling: str = CREAM
    stripe: str = PINK


BLACK_FOREST = Flavour()
VANILLA = Flavour("#FBE3DC", "#F6CFC6", "#FFF6E6", "#EBD8C4", "#EBC27E", "#D09F55", "#FFF6E6", "#E9B7A6")
PLAIN = Flavour("#E9D9C2", "#D9C6AB", "#F1E6D4", "#DCCBB2", "#D8BE97", "#C2A477", "#F7EEDF", "#D9C6AB")
MATCHA = Flavour("#8FA873", "#7C955F", "#EEF0DC", "#D5DAC0", "#A9BF85", "#83996A", "#FFF6E6", "#B9C79B")


# ---------------------------------------------------------------- cutting and placing


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 28) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def sizes(values: Sequence[float], most: int, thing: str) -> list[float]:
    """The numbers as shares of the whole."""
    if not 1 <= len(values) <= most:
        raise CakeError(f"{thing}要 1–{most} 份")
    if min(values) <= 0:
        raise CakeError(f"{thing}的数都要大于 0")
    return [v / sum(values) for v in values]


# ---------------------------------------------------------------- fruit, cream and candles


def berry(paper: Print, x: float, y: float, r: float, *, shadow: str | None = DARK, leaf: bool = False) -> None:
    """A strawberry standing on its cut end; its middle is at (x, y)."""
    if shadow:
        paper.fill(_oval(x + r * 0.25, y + r * 0.30, r * 0.95, r * 0.38), shadow)
    paper.fill(curve([(x - r * 0.72, y - r * 0.55), (x, y - r), (x + r * 0.72, y - r * 0.55), (x + r * 0.80, y - r * 0.02), (x + r * 0.46, y + r * 0.34), (x - r * 0.46, y + r * 0.34), (x - r * 0.80, y - r * 0.02)], 5), BERRY)
    paper.fill(curve([(x + r * 0.30, y - r * 0.88), (x + r * 0.74, y - r * 0.52), (x + r * 0.80, y), (x + r * 0.46, y + r * 0.33), (x + r * 0.10, y + r * 0.34), (x + r * 0.44, y - r * 0.20)], 5), BERRY_DARK)
    paper.fill(_oval(x - r * 0.36, y - r * 0.48, r * 0.13, r * 0.22, 0.5, 12), BERRY_LIGHT)
    for u, v in ((-0.10, -0.55), (0.20, -0.40), (-0.50, -0.10), (-0.15, -0.12), (0.18, 0.02), (0.50, -0.10), (-0.32, 0.16), (0.05, 0.22)):
        paper.fill(_oval(x + u * r, y + v * r, max(0.8, r * 0.05), max(1.2, r * 0.085), sides=6), SEED)
    if leaf:
        for a in (-2.6, -2.0, -1.5, -1.0, -0.5):
            tip = (x + r * 0.62 * cos(a), y - r * 0.86 + r * 0.42 * sin(a))
            paper.fill([(x - r * 0.12, y - r * 0.90), tip, (x + r * 0.12, y - r * 0.86)], LEAF)


def rosette(paper: Print, x: float, y: float, r: float, cream: str = CREAM, light: str = WHITE) -> None:
    """A turn of piped cream."""
    paper.fill(_oval(x, y, r, r * 0.42), cream)
    paper.fill(_oval(x, y - r * 0.12, r * 0.78, r * 0.30), light)


def candle(paper: Print, x: float, y: float, high: float = 60, *, lit: bool = True, color: str = PINK, stripe: str = WHITE) -> Point:
    """A candle standing at (x, y); returns where its wick ends."""
    half = max(2.6, high * 0.062)
    paper.fill(_oval(x, y, half * 1.5, half * 0.6, sides=12), mix(color, INK, 0.35))
    paper.fill(_rect(x - half, y - high, half * 2, high), color)
    for i in range(3):
        v = y - high * (0.88 - 0.30 * i)
        paper.fill([(x - half, v), (x + half, v - half * 1.5), (x + half, v - half * 0.1), (x - half, v + half * 1.4)], stripe)
    top = (x, y - high - half * 1.6)
    paper.fill(_rect(x - 0.9, top[1], 1.8, half * 1.6), INK)
    if lit:
        flame(paper, x, top[1] + half * 0.6, high * 0.42)
    return top


def flame(paper: Print, x: float, y: float, high: float) -> None:
    for k, color in ((1, "#EE8A2A"), (0.68, "#FFC74F"), (0.38, "#FFF4D0")):
        h = high * k
        paper.fill(curve([(x, y - h), (x + h * 0.17, y - h * 0.62), (x + h * 0.27, y - h * 0.26), (x, y), (x - h * 0.27, y - h * 0.26), (x - h * 0.15, y - h * 0.60)], 5), color)


# ---------------------------------------------------------------- one cake


@dataclass(frozen=True)
class Cake:
    """A round cake: the middle of its top at (x, y), radius ``r`` across, ``tilt`` of it in depth, ``high`` tall."""

    x: float
    y: float
    r: float
    high: float
    tilt: float = 0.32
    flavour: Flavour = BLACK_FOREST

    def at(self, turn: float, down: float = 0, out: float = 1) -> Point:
        """A point of the rim; ``turn`` runs clockwise from the right, π/2 is nearest to us."""
        return self.x + self.r * out * cos(turn), self.y + self.r * self.tilt * out * sin(turn) + down

    def arc(self, a: float, b: float, down: float = 0, out: float = 1, steps: int = 0) -> list[Point]:
        steps = steps or max(2, math.ceil(abs(b - a) / 0.07))
        return [self.at(a + (b - a) * i / steps, down, out) for i in range(steps + 1)]


LAYERS = ((0.0, 0.10, "top"), (0.10, 0.26, "sponge"), (0.26, 0.36, "filling"), (0.36, 0.52, "sponge"), (0.52, 0.62, "filling"), (0.62, 0.78, "sponge"), (0.78, 0.88, "filling"), (0.88, 1.0, "sponge"))


def _face(paper: Print, cake: Cake, rim: Point, middle: Point, dim: float, q: random.Random, fruit: bool) -> None:
    """The inside of the cake, seen on a cut from the middle to the rim."""
    f, wide, across = cake.flavour, math.dist(rim, middle), abs(rim[0] - middle[0])
    steps, wave, r = 12, min(3.0, cake.high * 0.016), cake.high * 0.044
    spot = lambda s, v, i: (middle[0] + (rim[0] - middle[0]) * s, middle[1] + (rim[1] - middle[1]) * s + cake.high * v + (wave * sin(s * 20 + i) if 0 < v < 1 else 0))  # noqa: E731
    paint: dict[str, list[list[Point]]] = {"sponge": [], "crumb": [], "filling": [], "top": [], "berry": [], "heart": []}  # one colour after another
    for i, (u, v, kind) in enumerate(LAYERS):
        paint[kind].append([*(spot(s / steps, u, i) for s in range(steps + 1)), *(spot(s / steps, v, i + 1) for s in range(steps, -1, -1))])
        if kind == "sponge" and across > 30:
            for _ in range(round(wide * cake.high / 2600)):
                x, y = spot(q.uniform(0.04, 0.96), q.uniform(u + 0.03, v - 0.03), i)
                paint["crumb"].append(_oval(x, y, q.uniform(1.4, 3.2), q.uniform(1.1, 2.2), sides=7))
        if kind == "filling" and fruit and across > 60:
            for s in (0.22, 0.50, 0.78) if i == 2 else (0.34, 0.66, 0.90):
                x, y = spot(s, (u + v) / 2, i)
                paint["berry"].append(curve([(x - r, y - r * 0.8), (x, y - r * 1.05), (x + r, y - r * 0.8), (x + r * 0.6, y + r * 0.5), (x, y + r * 1.1), (x - r * 0.6, y + r * 0.5)], 3))
                paint["heart"].append(_oval(x, y - r * 0.1, r * 0.42, r * 0.55, sides=10))
    for kind, shapes in paint.items():
        color = mix({"berry": BERRY, "heart": BLUSH}.get(kind) or getattr(f, kind), INK, dim)
        for shape in shapes:
            paper.fill(shape, color)


def wedge(paper: Print, cake: Cake, a: float, b: float, *, drip: bool = True, piping: bool = True, fruit: bool = True, seed: int = 6) -> None:
    """The part of a cake between two cuts, ``a`` to ``b`` clockwise; 2π in all is the whole cake."""
    if not 0 < b - a <= 2 * PI + 1e-9:
        raise CakeError("一块蛋糕要大于 0，最多一整个")
    f, q, whole = cake.flavour, random.Random(seed), b - a > 2 * PI - 1e-6
    middle = (cake.x, cake.y)
    if not whole:
        cuts = [(a, 1), (b, -1)]  # a cut is seen when the cake lies behind it
        for turn, way in sorted(cuts, key=lambda c: sin(c[0])):
            if cos(turn) * way > -1e-6:
                continue
            _face(paper, cake, cake.at(turn), middle, 0.20 if way > 0 else 0.0, q, fruit)
    for lo, hi in _front(a, b):
        paper.fill([*cake.arc(lo, hi), *cake.arc(hi, lo, cake.high)], f.side)
        for u, v, tone in ((0, 0.34, f.side_shade), (0, 0.14, mix(f.side_shade, INK, 0.10)), (2.95, PI, f.side_shade)):
            u, v = max(u, lo), min(v, hi)
            if v - u > 0.01:
                paper.fill([*cake.arc(u, v), *cake.arc(v, u, cake.high)], tone)
        for level in (0.36, 0.68):
            paper.fill([*cake.arc(lo, hi, cake.high * level), *cake.arc(hi, lo, cake.high * (level + 0.042))], f.stripe)
        if piping:
            count = max(1, int((hi - lo) / 0.115))
            for i in range(count):
                turn = lo + (hi - lo) * (i + 0.5) / count
                x, y = cake.at(turn, cake.high * 0.97)
                paper.fill(_oval(x, y, cake.r * 0.055 * (0.35 + 0.65 * abs(sin(turn))), cake.r * 0.047, sides=16), WHITE)
    paper.fill([*([] if whole else [middle]), *cake.arc(a, b, 0, 1.01)][: None if not whole else -1], f.top)
    for lo, hi in _front(a, b) if drip else ():
        steps, run = max(4, round((hi - lo) / 0.03)), []
        for i in range(steps + 1):
            turn = lo + (hi - lo) * i / steps
            deep = cake.high * (0.075 + 0.16 * max(0, sin(turn * 13 + 0.6)) ** 2.2 * (0.55 + 0.45 * sin(turn * 5.1 + 1)))
            run.append(cake.at(turn, deep * min(1, (turn - lo) * 14 + 0.3, (hi - turn) * 14 + 0.3), 1.012))
        paper.fill([*cake.arc(lo, hi, -1, 1.01), *run[::-1]], f.top)
        if hi - lo > 0.12:
            paper.fill([*cake.arc(lo + 0.03, hi - 0.03, cake.high * 0.033, 1.012), *cake.arc(hi - 0.03, lo + 0.03, cake.high * 0.051, 1.012)], f.drip)
    edge = 0.0 if whole else min(0.08, (b - a) / 6)
    paper.fill([*cake.arc(a + edge, b - edge, 0, 0.80), *cake.arc(b - edge, a + edge, 0, 0.77)], f.drip)


def _front(a: float, b: float) -> list[tuple[float, float]]:
    """Those parts of a to b where the side of the cake faces us (0 to π)."""
    out = []
    for k in range(math.floor(a / (2 * PI)) - 1, math.ceil(b / (2 * PI)) + 1):
        lo, hi = max(a, 2 * PI * k), min(b, 2 * PI * k + PI)
        if hi - lo > 1e-6:
            out.append((lo - 2 * PI * k, hi - 2 * PI * k))
    return out


def stand(paper: Print, cake: Cake, foot: float | None = None, *, shadow: str = SHADE) -> None:
    """A cake stand under the cake; its foot is on the table at ``foot``."""
    x, y, r, t = cake.x, cake.y + cake.high, cake.r, cake.tilt
    foot = foot or y + r * 0.62
    paper.fill(_oval(x + r * 0.22, foot + 14, r * 1.2, r * 0.12), shadow)
    paper.fill([(x - r * 0.09, y), (x + r * 0.09, y), (x + r * 0.14, foot), (x - r * 0.14, foot)], "#8FA9A0")
    paper.fill([(x + r * 0.015, y), (x + r * 0.09, y), (x + r * 0.14, foot), (x + r * 0.03, foot)], STAND_DARK)
    paper.fill(_oval(x, foot + r * 0.022, r * 0.43, r * 0.072), STAND_DARK)
    paper.fill(_oval(x, foot, r * 0.43, r * 0.072), "#A9C0B6")
    paper.fill(_oval(x, y + r * 0.058, r * 1.27, r * 1.27 * t, sides=60), STAND_DARK)
    paper.fill(_oval(x, y + r * 0.02, r * 1.27, r * 1.27 * t, sides=60), STAND_LIGHT)
    paper.fill(_oval(x, y + r * 0.008, r * 1.15, r * 1.15 * t, sides=60), STAND)


def plate(paper: Print, x: float, y: float, r: float, tilt: float = 0.32, *, shadow: str = SHADE, light: str = PLATE, dark: str = PLATE_SHADE) -> None:
    paper.fill(_oval(x + r * 0.10, y + r * 0.13, r * 1.04, r * tilt * 1.04, sides=44), shadow)
    paper.fill(_oval(x, y + r * 0.035, r, r * tilt, sides=44), dark)
    paper.fill(_oval(x, y, r, r * tilt, sides=44), light)
    paper.fill(_oval(x, y, r * 0.72, r * tilt * 0.72, sides=40), mix(light, dark, 0.45))
    paper.fill(_oval(x, y + r * 0.012, r * 0.70, r * tilt * 0.69, sides=40), light)


def fork(paper: Print, x: float, y: float, size: float = 1, turn: float = 0, color: str = "#9AA8A4") -> None:
    """A cake fork; its tines end at (x, y)."""
    s, c, d = size, cos(turn), sin(turn)
    put = lambda shape: paper.fill([(x + (u * c - v * d) * s, y + (u * d + v * c) * s) for u, v in shape], color)  # noqa: E731
    for u in (-9, 0, 9):
        put([(u - 2.4, 0), (u + 2.4, 0), (u + 2.6, 36), (u - 2.6, 36)])
    put(curve([(-12, 30), (0, 33), (12, 30), (12, 46), (5, 62), (-5, 62), (-12, 46)], 4))
    put([(-3, 58), (3, 58), (5, 190), (-5, 190)])
    put(_oval(0, 190, 5.2, 7, sides=12))


def serving(paper: Print, x: float, y: float, r: float, share: float = 0.14, *, high: float = 0, turn: float = -PI / 2, flavour: Flavour = BLACK_FOREST, tilt: float = 0.32, dish: bool = True, topped: bool = True) -> Point:
    """One piece on a plate, its tip towards us at (x, y); returns the middle of its top."""
    high, half = high or r * 0.75, PI * share
    if dish:
        plate(paper, x, y - r * tilt * 0.42, r * 0.86, tilt)
    piece = Cake(x, y - high, r, high, tilt, flavour)
    wedge(paper, piece, turn - half, turn + half, drip=False, piping=False)
    top = piece.at(turn, 0, 0.70)
    if topped:
        rosette(paper, top[0], top[1] + r * 0.03, r * 0.13)
        berry(paper, top[0], top[1] - r * 0.05, r * 0.11, shadow=mix(flavour.top, INK, 0.45))
    return top


# ---------------------------------------------------------------- the numbers


def cut(paper: Print, cake: Cake, share: float, *, facing: float = PI / 2 - 0.08, berries: int = 12, seed: int = 6) -> tuple[float, float]:
    """A cake with exactly ``share`` of it taken out, the gap towards us; returns the two cuts."""
    if not 0 <= share < 1:
        raise CakeError("切掉的要在 0 和 1 之间")
    half = PI * share
    a, b = facing + half, facing - half + 2 * PI
    if share == 0:
        a, b = -PI / 2, 1.5 * PI
    else:
        floor = [cake.at(facing - half, cake.high), *cake.arc(facing - half, facing + half, cake.high)[1:-1], cake.at(facing + half, cake.high)]
        paper.fill([(cake.x, cake.y + cake.high), *floor], mix(STAND, INK, 0.25))
    wedge(paper, cake, a, b, seed=seed)
    on_top(paper, cake, a, b, berries)
    return facing - half, facing + half


def on_top(paper: Print, cake: Cake, a: float, b: float, berries: int = 12, *, out: float = 0.70) -> int:
    """Strawberries on cream along the rim, each wholly on the part from a to b."""
    if not berries:
        return 0
    size, spots = cake.r * 0.09, []
    for i in range(berries):
        turn = 2 * PI * (i + 0.5) / berries + 0.10
        turn += 2 * PI * math.ceil((a - turn) / (2 * PI))
        if b - a > 2 * PI - 1e-6 or a + 0.13 < turn < b - 0.13:
            spots.append(cake.at(turn, 0, out))
    for x, y in sorted(spots, key=lambda p: p[1]):
        rosette(paper, x, y + size * 0.28, size * 1.2)
        berry(paper, x, y - size * 0.4, size, shadow=mix(cake.flavour.top, INK, 0.45))
    return len(spots)


def slices(paper: Print, cake: Cake, values: Sequence[float], *, focus: int | None = None, apart: float = 0.10, pull: float = 0.34, start: float = -PI / 2, colors: Sequence[Flavour] | None = None) -> list[tuple[Point, float]]:
    """A cake shared out: every wedge is exactly as large as its number. Returns, for each, a point on top and its angle."""
    parts = sizes(values, 7, "蛋糕")
    if min(parts) < 0.03:
        raise CakeError("最小的一份不到百分之三，切不出来；把小的合并")
    turn, plan = start, []
    for i, part in enumerate(parts):
        a, b = turn, turn + 2 * PI * part
        mid = (a + b) / 2
        away = 0.0 if len(parts) == 1 else pull if i + 1 == focus else apart
        moved = Cake(cake.x + cake.r * away * cos(mid), cake.y + cake.r * cake.tilt * away * sin(mid), cake.r, cake.high, cake.tilt, (colors[i % len(colors)] if colors else BLACK_FOREST if i + 1 == focus or focus is None else VANILLA))
        plan.append((moved, a, b, mid))
        turn = b
    for i in sorted(range(len(plan)), key=lambda k: sin(plan[k][3])):
        moved, a, b, mid = plan[i]
        wedge(paper, moved, a, b, drip=b - a > 0.5, seed=i + 3)
        if i + 1 == focus:
            x, y = moved.at(mid, 0, 0.62)
            rosette(paper, x, y + cake.r * 0.03, cake.r * 0.11)
            berry(paper, x, y - cake.r * 0.04, cake.r * 0.095)
    return [(moved.at(mid, 0, 0.62), mid) for moved, _, _, mid in plan]


def sponge(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[tuple[float, float]]:
    """A tall piece of layer cake from the side, the first number at the bottom: every layer exactly as thick as its number."""
    parts = sizes(values, 7, "夹层")
    x, y, w, h = box
    if w < 160 or h * min(parts) < 22:
        raise CakeError("最薄的一层看不清；把小的合并，或者把图放高")
    q, level, out = random.Random(11), y + h, []
    tones = (("#7C4A36", "#5B3226"), ("#FFF1DA", "#EBD3B0"), ("#EBC27E", "#D09F55"), ("#F3C3B6", "#E39F92"))
    for i, part in enumerate(parts):
        high = h * part
        base, dots = ("#C13A30", "#8A181B") if i + 1 == focus else tones[i % 4]
        edge = lambda v, k: [(x + w * j / 24, v + 1.6 * sin(j * 1.1 + k)) for j in range(25)]  # noqa: B023, E731
        top = edge(level - high, i + 1) if i < len(parts) - 1 else [(x, level - high), (x + w, level - high)]
        low = edge(level, i) if i else [(x, level), (x + w, level)]
        paper.fill([*top, *low[::-1]], base)
        shapes = []
        for _ in range(round(w * high / 900)):
            a, b = q.uniform(x + 6, x + w - 40), q.uniform(level - high + 6, level - 6)
            shapes.append(_oval(a, b, q.uniform(1.5, 3.8), q.uniform(1.2, 2.6), sides=7))
        for shape in shapes:
            paper.fill(shape, dots)
        paper.fill([(x + w - 26, level - high + 1), (x + w, level - high + 1), (x + w, level - 1), (x + w - 26, level - 1)], mix(base, INK, 0.16))
        out.append((level - high, level))
        level -= high
    return out


def candles(paper: Print, count: int, lit: int, cake: Cake, high: float = 58, *, colors: Sequence[str] = (PINK, "#7FA99A", GOLD, "#8FA7C4")) -> list[Point]:
    """One candle is one: ``count`` stand on the cake, ``lit`` of them burn, from the front row back."""
    if not 1 <= count <= 60 or not 0 <= lit <= count:
        raise CakeError("蜡烛最多 60 根，亮着的不能比总数多")
    rings, left = [], count
    for out, most in ((0.84, 28), (0.62, 20), (0.38, 12)):
        take = min(left, most) if count > 12 else left
        if take:
            rings.append((out if count > 1 else 0.0, take))
        left -= take
    spots = [cake.at(PI / 2 + 2 * PI * (i + 0.25) / take, 0, out if take > 1 else 0) for out, take in rings for i in range(take)]
    order = sorted(range(count), key=lambda i: (-spots[i][1], spots[i][0]))
    burning = set(order[:lit])
    for n, i in enumerate(order[::-1]):
        candle(paper, *spots[i], high, lit=i in burning, color=colors[n % len(colors)])
    return spots
