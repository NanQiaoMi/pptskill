"""Rice terraces: one field is one, a step is as high as its number, falling water is as wide as its number.

A hillside is a stack of wavy lines; between two lines lies a level, cut into fields by small ridges. ``slope`` makes the
lines, ``paint`` colours the fields by a rule, ``plots`` lays out an exact count of them. ``stairs`` is a bar chart of cut
banks, ``cascade`` a funnel of falling water. Fields never overlap, so all fields of one colour go down as one shape.
"""

from __future__ import annotations

import math
import random
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

INK, RED, CLAY = "#23382F", "#A63A1E", "#D9714A"
SKY, SKY_WARM, SKY_PALE, SUN = "#F9E2B4", "#F7D9A0", "#FBEBCB", "#F08A4B"
FAR, FAR_MID, FAR_NEAR = "#C9C7B4", "#9DB0A2", "#6F9287"
BANK, BANK_DARK, GRASS, RICE, RICE_DARK = "#4B6B3E", "#36502F", "#A9BF5E", "#9DB95C", "#5F8A3C"
WATER, WATER_DEEP, WATER_PALE, SHINE = "#8FB6BB", "#6FA0AE", "#B5CFC4", "#FFF7E0"
GLOW = ("#F6C98C", "#F3B27C", "#F9DFAE", "#E9A07C")
GOLD, GOLD_DARK, DRY, DRY_DARK = "#E8B64A", "#B9812A", "#CDB48A", "#8E7148"
NIGHT, NIGHT_WATER, NIGHT_BANK, MOON = "#16283A", "#2F4F68", "#0E1C28", "#FBEFC9"
PAGE: Box = (0, 0, 1280, 720)


class TerraceError(ValueError):
    """The fields cannot be laid out like this; the message says what to change."""


# ---------------------------------------------------------------- cutting


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 24) -> list[Point]:
    return [(x + a * cos(t), y + (b or a) * sin(t)) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- a hillside


@dataclass(frozen=True)
class Slope:
    """Levels between wavy lines; ``cuts[k]`` are the x where level k is divided into fields."""

    xs: list[float]
    lines: list[list[float]]
    lips: list[float]  # how thick the bank below each level is
    cuts: list[list[float]] = field(default_factory=list)

    def at(self, line: int, x: float) -> float:
        i = min(max(0, bisect_right(self.xs, x) - 1), len(self.xs) - 2)
        t = min(1.0, max(0.0, (x - self.xs[i]) / (self.xs[i + 1] - self.xs[i])))
        return self.lines[line][i] * (1 - t) + self.lines[line][i + 1] * t

    def middle(self, k: int, j: int) -> tuple[float, float, float, float]:
        """The middle of a field, how wide it is and how deep there."""
        a, b = self.cuts[k][j : j + 2]
        x = (a + b) / 2
        top, low = self.at(k, x) + self.lips[k] * 0.55, self.at(k + 1, x)
        return x, (top + low) / 2, b - a, low - top

    def field(self, k: int, j: int) -> list[Point]:
        a, b = self.cuts[k][j : j + 2]
        gap = 0.4 + self.lips[k] * 0.13
        inside = [a + gap, *(x for x in self.xs if a + gap < x < b - gap), b - gap]
        lift = 0.6 + self.lips[k] * 0.10
        top = [(x, self.at(k, x) + self.lips[k] * 0.55) for x in inside]
        low = [(x, max(self.at(k, x) + self.lips[k] * 0.55, self.at(k + 1, x) - lift)) for x in inside]
        return top + low[::-1]


def slope(top: float, levels: int, *, far: float = 10, near: float = 56, seed: int = 12, swing: float = 1.0, wide: float = 260, reach: tuple[float, float] = (-20, 1300)) -> Slope:
    """A hillside across the page, its levels deeper the nearer they are; it goes on until the page is full."""
    q = random.Random(seed)
    a, b = q.uniform(0, 6), q.uniform(0, 6)
    xs = [reach[0] + 8 * i for i in range(round((reach[1] - reach[0]) / 8) + 1)]
    lines, lips, cuts = [[top + 9 * sin(x * 0.006 + 1) for x in xs]], [], []
    k = 0
    while k < levels or (min(lines[-1]) < 736 and k < 60):
        u = min(1.0, k / max(1, levels * 0.72))
        deep = far + (near - far) * u**1.35
        lines.append([y + deep * max(0.26, (1 + swing * (0.62 * sin(x * 0.0062 - k * 0.36 + a) + 0.40 * sin(x * 0.0121 + k * 0.27 + b))) * 0.88) for x, y in zip(xs, lines[-1])])
        lips.append(2.0 + 12 * u)
        room, here = wide * (0.62 + 0.75 * u), [reach[0]]
        while here[-1] + room * 1.5 < reach[1]:
            here.append(here[-1] + room * q.uniform(0.62, 1.42))
        cuts.append([*here, reach[1]])
        k += 1
    return Slope(xs, lines, lips, cuts)


def plots(count: int, box: Box, *, seed: int = 5) -> Slope:
    """Exactly ``count`` fields on a rounded hill inside the box, in rows from the top."""
    x, y, w, h = box
    if not 1 <= count <= 100:
        raise TerraceError("田最多 100 块，再多就数不清了")
    rows = min(range(1, 11), key=lambda r: abs(math.log((w * r / count) / (h / r) / 2.6)) + (0.0 if count % r == 0 else 0.06))
    rows = min(rows, count)
    if h / rows < 34 or w / math.ceil(count / rows) < 36:
        raise TerraceError("地方太小，一块田看不清；放大一些，或者少放几块")
    q, xs = random.Random(seed), [x + w * i / 160 for i in range(161)]
    lip, mid = min(12.0, h / rows * 0.15), y + h * 0.50
    curl = min(h * 0.075, h / rows * 0.42)
    lines = []
    for r in range(rows + 1):
        level = (r / rows - 0.5) * (h - 2 * curl - lip)
        lines.append([mid + level * (1 - abs(2 * (v - x) / w - 1) ** 5) ** 0.42 + curl * (0.72 * sin((v - x) / w * 6.4 + 0.5 + r * 0.42) + 0.28 * sin((v - x) / w * 13 + r * 0.9)) * (1 - abs(2 * (v - x) / w - 1) ** 4) - lip * 0.3 for v in xs])
    cuts, left = [], count
    for r in range(rows):
        here = round(left / (rows - r))
        left -= here
        step, edge = w * 0.965 / here, x + w * 0.0175
        cuts.append([edge, *(edge + step * (i + (q.uniform(-0.13, 0.13) if here > 2 else 0)) for i in range(1, here)), edge + step * here])
    return Slope(xs, lines, [lip] * rows, cuts)


def order(land: Slope) -> list[tuple[int, int]]:
    return [(k, j) for k in range(len(land.lips)) for j in range(len(land.cuts[k]) - 1)]


def paint(paper: Print, land: Slope, look: Callable[[int, int], str], *, box: Box = PAGE, bank: str = BANK, dark: str = BANK_DARK, light: str = GRASS, detail: float = 1.0, seed: int = 3) -> None:
    """Colour the fields; green and gold ones get rice, water gets glints, dry ones crack."""
    q, first, last = random.Random(seed), land.lines[0], land.lines[-1]
    crop(paper, [[*zip(land.xs, first), *reversed([(x, y + land.lips[-1] * 0.7) for x, y in zip(land.xs, last)])]], bank, box)
    fields: dict[str, list[list[Point]]] = {}
    marks: dict[str, list[list[Point]]] = {}
    for k, j in order(land):
        color, (cx, cy, wide, deep) = look(k, j), land.middle(k, j)
        shape = land.field(k, j)
        if min(v for _, v in shape) > box[1] + box[3]:
            continue
        fields.setdefault(color, []).append(shape)
        if deep < 5:
            continue
        a, b = land.cuts[k][j : j + 2]
        size = min(1.0, deep / 46)
        spot = lambda v, u: (v, land.at(k, v) + land.lips[k] * 0.55 + (land.at(k + 1, v) - land.at(k, v) - land.lips[k] * 0.55) * u)  # noqa: B023, E731
        if color in (RICE, GOLD, "#C9973A"):
            rows, step = max(1, round(deep / (8 + 6 * size))), (9 + 5 * size) / detail
            for r in range(rows):
                for i in range(int((wide - 12) / step)):
                    px, py = spot(a + 8 + step * (i + 0.5 * (r % 2)), (r + 0.80) / rows)
                    marks.setdefault(RICE_DARK if color == RICE else GOLD_DARK, []).append([(px - 1.1 - 1.3 * size, py), (px, py - 5 - 6 * size), (px + 1.1 + 1.3 * size, py)])
        elif color == DRY:
            for _ in range(max(1, round(wide * deep / 1500))):
                px, py = spot(q.uniform(a + 12, b - 12), q.uniform(0.3, 0.75))
                reach = min(deep * 0.30, 15)
                for turn in (0.3, 2.3, 4.5):
                    t = turn + q.uniform(-0.4, 0.4)
                    marks.setdefault(DRY_DARK, []).append([(px - 1, py), (px + reach * cos(t) * 1.6, py + reach * sin(t) * 0.75), (px + 1.2, py + 1.2)])
        else:
            for _ in range(max(1, round(wide / 90 * (0.6 + 1.3 * size) * detail))):
                half = min(q.uniform(8, 24) * (0.5 + 1.1 * size), wide / 2 - 7)
                if half > 4:
                    px, py = spot(q.uniform(a + half + 5, b - half - 5), q.uniform(0.25, 0.82))
                    marks.setdefault(mix(color, SHINE, 0.55), []).append([(px - half, py), (px, py - 0.7 - 0.9 * size), (px + half, py), (px, py + 0.7 + 0.9 * size)])
    for color, shapes in [*fields.items(), *marks.items()]:
        crop(paper, shapes, color, box)
    for lo, hi, color in ((0.12, 0.62, dark), (-0.10, 0.16, light)):
        crop(paper, [[*((x, y + lip * lo) for x, y in zip(land.xs, line)), *reversed([(x, y + lip * hi) for x, y in zip(land.xs, line)])] for line, lip in zip(land.lines[1:], land.lips)], color, box)


def hills(paper: Print, y: float, colors: Sequence[str] = (FAR, FAR_MID, FAR_NEAR), *, step: float = 27, box: Box = PAGE) -> None:
    for i, color in enumerate(colors):
        a, phase = (44, 38, 26)[i % 3], (1.2, 3.4, 5.2)[i % 3]
        crop(paper, [[(-10, 730), *((x, y + i * step - a * abs(sin(x * 0.0041 + phase)) - a * 0.35 * sin(x * 0.011 + phase)) for x in range(-10, 1300, 12)), (1290, 730)]], color, box)


# ---------------------------------------------------------------- who works there


def seedling(paper: Print, x: float, y: float, high: float = 40, *, color: str = RICE_DARK, mirror: str | None = None, seed: int = 1) -> None:
    """A tuft of rice standing in the water at (x, y); ``mirror`` is the colour of its reflection."""
    q = random.Random(seed)
    for i in range(5):
        lean, tall, wide = (i - 2) * 0.17 + q.uniform(-0.05, 0.05), high * q.uniform(0.72, 1.0), max(1.3, high * 0.034)
        for up, tone in ((-0.52, mirror), (1.0, color)):
            if tone:
                line = curve([(x + (i - 2) * high * 0.012, y), (x + lean * tall * 0.45, y - tall * 0.55 * up), (x + lean * tall * 1.25, y - tall * up)], 5, False)
                paper.fill(_ribbon(line, lambda u: wide * (0.55 + 1.5 * u) * (1 - u) ** 0.75 + 0.3), tone)  # noqa: B023


def buffalo(paper: Print, x: float, y: float, size: float = 1.0, *, color: str = "#2B2A2C", water: str | None = None) -> None:
    """A water buffalo walking to the right; its feet are at (x, y)."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    body = curve([(-44, -34), (-30, -44), (0, -42), (26, -46), (38, -40), (52, -38), (66, -28), (62, -20), (50, -22), (40, -18), (34, -14), (-34, -14), (-44, -20)], 5)
    if water:
        put([(u, 4 - v * 0.42) for u, v in body], water)
    for u in (-38, -26, 18, 28):
        put(_rect(u, -18, 7, 18), color)
    put(body, color)
    put(curve([(50, -38), (44, -50), (30, -54), (44, -46), (54, -36)], 4), "#7A6C60")
    put(curve([(58, -36), (64, -48), (78, -50), (66, -44), (62, -32)], 4), "#7A6C60")
    put(_ribbon(curve([(-44, -32), (-52, -22), (-50, -8)], 5, False), lambda u: 2.4), color)


def farmer(paper: Print, x: float, y: float, size: float = 1.0, *, coat: str = "#B8402F", water: str | None = None, lead: bool = False) -> None:
    """Somebody in a straw hat, standing at (x, y); ``lead`` holds a rope out to the right."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    if water:
        put([(-9, 2), (9, 2), (6, 17), (-6, 17)], water)
    put(_rect(-8, -17, 6, 17), "#33414A")
    put(_rect(2, -17, 6, 17), "#33414A")
    put([(-9, -50), (7, -50), (11, -16), (-11, -16)], coat)
    put(_oval(0, -56, 7), "#D9A57C")
    put([(-19, -56), (0, -70), (19, -56), (0, -53)], "#F1D79A")
    put([(0, -70), (19, -56), (0, -53)], "#DDBB73")
    if lead:
        put(_ribbon([(5, -42), (22, -32), (52, -30)], lambda u: 2.4), "#5A4634")


def heron(paper: Print, x: float, y: float, size: float = 1.0, *, white: str = "#FFFDF4", shade: str = "#CBD5CE", dark: str = INK, water: str | None = None) -> None:
    """A white heron standing on one leg at (x, y), looking to the left."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    if water:
        for a, b, v in ((-30, 26, 3), (-17, 34, 12), (-24, 14, 21), (-8, 26, 31)):
            put([(a, v), ((a + b) / 2, v - 1.8), (b, v), ((a + b) / 2, v + 1.8)], water)
    put(_ribbon([(2, 0), (4, -34), (3, -66)], lambda u: 2.6), dark)
    put(_ribbon([(3, -60), (16, -40), (8, -30)], lambda u: 2.4), dark)
    put(curve([(-22, -92), (-8, -112), (18, -106), (46, -82), (58, -58), (34, -66), (6, -62), (-16, -72)], 6), white)
    put(curve([(0, -84), (24, -88), (46, -76), (58, -58), (34, -66), (10, -66)], 6), shade)
    put(_ribbon(curve([(-12, -90), (-24, -108), (-14, -132), (-18, -152), (-30, -156)], 8, False), lambda u: 13 * (1 - u) + 6.5), white)
    put(_oval(-31, -156, 9, 7), white)
    put([(-38, -159), (-66, -151), (-38, -151)], "#E0A03A")
    put(_ribbon(curve([(-24, -160), (-10, -160), (4, -150)], 5, False), lambda u: 3 * (1 - u) + 0.6), dark)
    put(_oval(-33, -157, 1.6, sides=8), dark)


def duck(paper: Print, x: float, y: float, size: float = 1.0, *, left: bool = False, body: str = "#FFFDF4", wing: str = "#DCD3BC", ripple: str | None = SHINE) -> None:
    """A duck on the water; the water line is at (x, y)."""
    way = -size if left else size
    put = lambda shape, tone: paper.fill([(x + u * way, y + v * size) for u, v in shape], tone)  # noqa: E731
    if ripple:
        put([(-34, 2), (0, 5.5), (32, 2), (0, 8)], ripple)
    put(curve([(-27, -13), (-15, -8), (2, -12), (14, -8), (19, 0), (10, 4), (-12, 4), (-22, -3)], 5), body)
    put(curve([(-21, -8), (-7, -9), (6, -4), (-4, 1), (-15, -1)], 5), wing)
    put(_ribbon(curve([(12, -2), (16, -12), (15, -20)], 5, False), lambda u: 9 - 2 * u), body)
    put(_oval(16.5, -21.5, 6.6, 5.8, 14), body)
    put([(21, -23.5), (31, -19.8), (21, -18.4)], "#E0862F")
    put(_oval(18.6, -23, 1.2, sides=6), INK)


# ---------------------------------------------------------------- the numbers


def _bank(paper: Print, x: float, y: float, w: float, h: float, q: random.Random, *, tone: str = BANK) -> None:
    """The cut front of a level: earth with grass hanging over its edge."""
    dark, soil = mix(tone, INK, 0.30), mix(tone, "#C9A56A", 0.30)
    paper.rect(x, y, w, h, tone)
    for _ in range(round(w * h / 1500)):
        a, b = q.uniform(x + 4, x + max(5, w - 26)), q.uniform(y + 14, max(y + 15, y + h - 5))
        paper.fill([(a, b), (a + 10, b - 1.6), (a + 22, b), (a + 10, b + 1.8)], soil if q.random() < 0.55 else dark)
    count = max(3, round(w / 11))
    fringe = [(x, y - 2), (x + w, y - 2)]
    for i in range(count, 0, -1):
        fringe += [(x + w * (i - 0.02) / count, y + 5), (x + w * (i - 0.5) / count, y + 8 + 7 * ((i * 37) % 5) / 5)]
    paper.fill([*fringe, (x, y + 5)], GRASS)


def stairs(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, back: float = 30) -> list[Point]:
    """Steps cut into a hill, each exactly as high as its number; returns the middle of every level's front edge."""
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise TerraceError("台阶要 2–6 级，数都要大于 0")
    if min(values) < max(values) * 0.08:
        raise TerraceError("最矮的一级不到最高的百分之八，看不清；换一种画法")
    x, y, w, h = box
    step, tall = (w - back) / len(values), h - back
    if step < 90 or tall < 160:
        raise TerraceError("地方太小；一级至少 90 宽，整张图至少 190 高")
    q, base, tops = random.Random(4), y + h, []
    for i, v in enumerate(values):  # the level and its right side first, then its front
        left, high = x + step * i, tall * v / max(values)
        top = base - high
        if i == len(values) - 1 or values[i + 1] < v:
            paper.fill([(left + step, top), (left + step + back, top - back), (left + step + back, base - back), (left + step, base)], BANK_DARK)
        water = GOLD if i + 1 == focus else WATER if i % 2 else WATER_PALE
        paper.fill([(left, top), (left + step, top), (left + step + back, top - back), (left + back, top - back)], GRASS)
        paper.fill([(left + 9, top - 3), (left + step - 3, top - 3), (left + step + back - 9, top - back + 3), (left + back + 3, top - back + 3)], water)
        for r in range(2):
            for c in range(int(step / 24)):
                px, py = left + 20 + c * 24 + r * 15, top - 5 - r * 13
                if px < left + step - 6 + r * 14:
                    seedling(paper, px, py, 17 if i + 1 != focus else 23, color=GOLD_DARK if i + 1 == focus else RICE_DARK, seed=i * 40 + c + r * 9)
        tops.append((left + step / 2, top))
    for i, (_, top) in enumerate(tops):
        _bank(paper, x + step * i, top, step, base - top, q, tone=BANK if i % 2 else mix(BANK, INK, 0.12))
    return tops


def cascade(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[tuple[float, float, float]]:
    """Water coming down from level to level: what falls over each bank is as wide as its number.

    Returns, for each, the middle of its bank (y) and where that level starts and ends (x)."""
    if not 2 <= len(values) <= 5 or min(values) <= 0:
        raise TerraceError("水要流 2–5 层，数都要大于 0")
    x, y, w, h = box
    row = h / (len(values) + 0.45)
    if row < 84 or w < 320:
        raise TerraceError("地方太小；一层至少 84 高，整张图至少 320 宽")
    flat, full, q, out = row * 0.40, w * 0.52, random.Random(7), []
    wide = lambda i: w * (0.70 + 0.30 * i / len(values))  # noqa: E731
    for i in range(len(values) + 1):
        span, top = wide(i), y + row * i
        left = x + (w - span) / 2
        paper.fill([(left + 26, top), (left + span - 26, top), (left + span, top + flat), (left, top + flat)], GRASS)
        paper.fill([(left + 36, top + 5), (left + span - 36, top + 5), (left + span - 13, top + flat - 5), (left + 13, top + flat - 5)], WATER if i % 2 else WATER_PALE)
        for c in range(int(span / 34)):
            px = left + 44 + c * 34
            if abs(px - x - w / 2) > full * max(values[max(0, i - 1)], values[min(i, len(values) - 1)]) / max(values) / 2 + 18 and px < left + span - 40:
                seedling(paper, px, top + flat * 0.66, 22, seed=i * 30 + c)
        if i < len(values):
            _bank(paper, left, top + flat, span, row - flat, q)
            out.append((top + flat + (row - flat) / 2, left, left + span))
    for i, v in enumerate(values):  # the falling water, over the edge and down to the next level
        half, top, mid = full * v / max(values) / 2, y + row * i + flat, x + w / 2
        color = WATER_DEEP if i + 1 != focus else "#3E7F95"
        paper.fill([(mid - half, top - 7), (mid - half + 5, top - 11), (mid + half - 5, top - 11), (mid + half, top - 7), (mid + half, top + row - flat * 0.62), (mid - half, top + row - flat * 0.62)], color)
        for c in range(max(2, round(half / 9))):
            at = mid - half + 2 * half * (c + 0.5 + q.uniform(-0.25, 0.25)) / max(2, round(half / 9))
            paper.fill([(at - 1.4, top + q.uniform(-4, 12)), (at + 1.4, top + q.uniform(-4, 12)), (at + 1.0, top + row * q.uniform(0.30, 0.52)), (at - 1.0, top + row * q.uniform(0.30, 0.52))], mix(color, SHINE, 0.5))
        for c in range(max(3, round(half / 11))):
            at = mid - half + 2 * half * (c + 0.5) / max(3, round(half / 11))
            paper.fill(_oval(at, top + row - flat * 0.62 + 2 * sin(c * 2.1), half / max(3, round(half / 11)) + 3, 5.5, 16), SHINE)
    return out
