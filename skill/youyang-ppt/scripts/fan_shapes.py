"""Folding fans: how far one has opened is the number, one pleat is one.

A ``Fan`` is a leaf of pleated paper on ribs that turn about one rivet. Pictures are drawn on the flat sheet, (u, v)
from 0 to 1 along and across the leaf, and ``paint`` lays them on pleat by pleat, so a sun or a crane bends at every
fold as it does on paper. Wide open is half a circle: ``fans`` opens each one exactly as far as its number, ``pleated``
counts pleats, ``screen`` stands folded panels side by side. Everything is a flat polygon, cut to size here, so nothing
needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Art = list[tuple[str, list[list[Point]]]]
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, SHADOW, INK, TEAL, SEA, MIST = "#EDE0C6", "#CFBE9B", "#17404A", "#17404A", "#2B6470", "#3F8087"
RED, GOLD, GOLD_DARK, CREAM, BLANK = "#B5321F", "#D9A648", "#A87A28", "#FBF4E2", "#F7EDD6"
RIB, RIB_LIGHT, GUARD, GUARD_LIGHT, DARK = "#7A3B22", "#A9633C", "#54230F", "#93512F", "#0B2229"
NIGHT, BARK, PLUM, PLUM_PALE = "#0F2B33", "#4A2A1E", "#C8412C", "#F0B7A4"
PAGE: Box = (0, 0, 1280, 720)
WIDE = PI  # a fan wide open is half a circle


class FanError(ValueError):
    """The fan cannot be opened like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 36) -> list[Point]:
    return [(x + a * cos(t), y + (b or a) * sin(t)) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- one fan


@dataclass(frozen=True)
class Fan:
    """A fan about the rivet (x, y): its leaf runs from ``inner`` to ``r`` and from the angle ``start`` to ``end``."""

    x: float
    y: float
    r: float
    inner: float
    start: float
    end: float
    folds: int

    def corner(self, fold: float, v: float) -> Point:
        """Where a fold crosses the height ``v`` of the leaf; every other fold lies a little further back."""
        a = self.start + (self.end - self.start) * fold / self.folds
        reach = (self.inner + (self.r - self.inner) * v) * (1.0 if int(fold) % 2 else 0.978)
        return self.x + reach * cos(a), self.y + reach * sin(a)

    def at(self, u: float, v: float) -> Point:
        i = min(self.folds - 1, max(0, int(u * self.folds)))
        t = u * self.folds - i
        a, b = self.corner(i, v), self.corner(i + 1, v)
        return a[0] * (1 - t) + b[0] * t, a[1] * (1 - t) + b[1] * t

    @property
    def aspect(self) -> float:
        """How much of the length is as long as the whole height, halfway up."""
        return (self.r - self.inner) / ((self.inner + self.r) / 2 * (self.end - self.start))

    def pleat(self, i: int, low: float = 0, high: float = 1) -> list[Point]:
        return [self.corner(i, low), self.corner(i + 1, low), self.corner(i + 1, high), self.corner(i, high)]


def spread(x: float, y: float, r: float, share: float = 0.85, folds: int = 24, *, inner: float = 0.43, middle: float = -PI / 2) -> Fan:
    """A fan opened to exactly ``share`` of half a circle, evenly to both sides of ``middle``."""
    if not 0 < share <= 2:
        raise FanError("打开的份额要大于 0；1 是半个圆，最多 2，是一整个圆")
    if not 1 <= folds <= 120:
        raise FanError("扇子要 1–120 折")
    if r < 40:
        raise FanError("扇子太小，折痕看不见；半径至少 40")
    half = WIDE * share / 2
    return Fan(x, y, r, r * inner, middle - half, middle + half, folds)


def paint(paper: Print, fan: Fan, shapes: Sequence[Sequence[Point]], color: str, *, shade: float = 0.20) -> None:
    """Lay flat (u, v) shapes on the leaf: each is cut at the folds, and every other pleat lies in the shade."""
    lit: list[list[Point]] = []
    dim: list[list[Point]] = []
    for shape in shapes:
        low, high = min(p[0] for p in shape), max(p[0] for p in shape)
        for i in range(max(0, int(low * fan.folds)), min(fan.folds, math.ceil(high * fan.folds))):
            piece = overlap(list(shape), _rect(i / fan.folds, 0, 1 / fan.folds, 1))
            if len(piece) > 2:
                (dim if i % 2 else lit).append([fan.at(u, v) if 0 < u * fan.folds - i < 1 else fan.corner(i + round(u * fan.folds - i), v) for u, v in piece])
    for pieces, tone in ((lit, color), (dim, mix(color, DARK, shade))):  # pleats lie side by side, so one colour can follow the other
        for piece in pieces:
            paper.fill(piece, tone)


def shade(paper: Print, fan: Fan, color: str = SHADOW, by: Point = (14, 18)) -> None:
    """The shadow of the leaf and of the ribs."""
    edge = [fan.corner(i, 0) for i in range(fan.folds + 1)] + [fan.corner(i, 1) for i in range(fan.folds, -1, -1)]
    paper.fill([(x + by[0], y + by[1]) for x, y in edge], color)
    step = max(1, fan.folds // 12)
    for i in range(0, fan.folds + 1, step):
        a, b = _stick(fan, i, 0)
        paper.fill(_ribbon([(a[0] + by[0] * 0.5, a[1] + by[1] * 0.5), (b[0] + by[0] * 0.5, b[1] + by[1] * 0.5)], lambda u: max(2.0, fan.r * 0.010)), color)


def _stick(fan: Fan, i: int, v: float) -> tuple[Point, Point]:
    a, tail, top = fan.start + (fan.end - fan.start) * i / fan.folds, fan.r * 0.10, fan.inner + (fan.r - fan.inner) * v
    return (fan.x - tail * cos(a), fan.y - tail * sin(a)), (fan.x + top * cos(a), fan.y + top * sin(a))


def ribs(paper: Print, fan: Fan, *, color: str = RIB, light: str = RIB_LIGHT, every: int = 1) -> None:
    """Bamboo ribs from behind the rivet up into the leaf."""
    wide = min(max(2.0, fan.r * 0.0115), fan.inner * (fan.end - fan.start) / fan.folds * every * 0.62 + 0.8)
    for tone, share, way in ((color, 1.0, 0.0), (light, 0.28, -0.25)):
        for i in range(every, fan.folds, every):
            (ax, ay), (bx, by) = _stick(fan, i, 0.04)
            a = math.atan2(by - ay, bx - ax) + PI / 2
            off = wide * way
            paper.fill(_ribbon([(ax + off * cos(a), ay + off * sin(a)), (bx + off * cos(a), by + off * sin(a))], lambda u: wide * share), tone)  # noqa: B023


def guards(paper: Print, fan: Fan, *, color: str = GUARD, light: str = GUARD_LIGHT, rivet: str = GOLD) -> None:
    """The two outer sticks and the rivet; they lie on top of the leaf."""
    wide = max(3.0, fan.r * 0.021)
    for i in (0, fan.folds):
        a, b = _stick(fan, i, 1.0)
        paper.fill(_ribbon([a, b], lambda u: wide), color)
        paper.fill(_ribbon([a, b], lambda u: wide * 0.22), light)
    paper.fill(_oval(fan.x, fan.y, fan.r * 0.027, sides=20), color)
    paper.fill(_oval(fan.x, fan.y, fan.r * 0.014, sides=16), rivet)


def leaf(paper: Print, fan: Fan, color: str = TEAL, *, edge: str | None = GOLD, shade: float = 0.20) -> None:  # noqa: A002
    """The pleated paper, with a gold rim."""
    paint(paper, fan, [_rect(0, 0, 1, 1)], color, shade=shade)
    if edge:
        paint(paper, fan, [_rect(0, 0.965, 1, 0.035)], edge, shade=shade)


def tassel(paper: Print, x: float, y: float, long: float = 100, *, color: str = RED, bead: str = GOLD) -> None:
    """A silk tassel hanging from (x, y), ``long`` in all."""
    s = long / 100
    paper.fill(_ribbon(curve([(x, y), (x - 7 * s, y + 18 * s), (x + 2 * s, y + 34 * s)], 6, False), lambda u: 2.4 * s), color)
    for i in range(-4, 5):
        paper.fill(_ribbon([(x + 2 * s + i * s * 1.1, y + 42 * s), (x + 2 * s + i * 2.5 * s, y + long - abs(i) * 1.2 * s)], lambda u: 2.5 * s), color if i % 2 else mix(color, DARK, 0.22))
    paper.fill(_oval(x + 2 * s, y + 39 * s, 6.4 * s, sides=18), bead)


def closed(paper: Print, x: float, y: float, long: float, turn: float = -PI / 2, *, color: str = TEAL, shadow: str | None = SHADOW) -> Point:
    """A fan folded shut. Its rivet is at (x, y), it points along ``turn``; returns its far end."""
    c, s, k = cos(turn), sin(turn), long / 500
    at = lambda u, v: (x + (u * c - v * s) * k, y + (u * s + v * c) * k)  # noqa: E731
    put = lambda shape, tone: paper.fill([at(u, v) for u, v in shape], tone)  # noqa: E731
    body = [(-46, -11), (-52, 0), (-46, 11), (500, 25), (500, -25)]
    if shadow:
        paper.fill([(px + 13 * k, py + 17 * k) for px, py in (at(u, v) for u, v in body)], shadow)
    put([(-40, -10), (500, -24), (500, 24), (-40, 10)], RIB)
    for i in range(9):  # the folded edges of the leaf between the two guards
        v = -19 + i * 38 / 8
        put([(196, v * 0.62 - 1.5), (496, v - 2.2), (496, v + 2.2), (196, v * 0.62 + 1.5)], (color, mix(color, CREAM, 0.30))[i % 2])
        put([(488, v - 2.2), (498, v - 2.2), (498, v + 2.2), (488, v + 2.2)], GOLD)
    for way in (-1, 1):
        put([(-46, way * 11), (-46, way * 3), (500, way * 14), (500, way * 25)], GUARD)
        put([(-40, way * 9.5), (-40, way * 7.6), (496, way * 20.5), (496, way * 23.4)], GUARD_LIGHT)
    paper.fill(_oval(x, y, 9 * k, sides=20), GOLD)
    paper.fill(_oval(x, y, 4 * k, sides=14), GUARD)
    return at(500, 0)


# ---------------------------------------------------------------- what is painted on them


def crane(*, white: str = CREAM, back: str = "#CFD9D2", dark: str = "#142B33", crown: str = PLUM) -> Art:
    """A crane flying to the left; one unit is the length of its wing, up is minus."""
    body = curve([(-1.55, -0.02), (-1.02, 0.05), (-0.70, 0.11), (-0.30, 0.12), (0.10, 0.17), (0.55, 0.05), (0.80, -0.03), (0.50, -0.10), (0.05, -0.12), (-0.35, -0.03), (-0.70, 0.04), (-1.02, 0)], 4)
    near = [(-0.28, 0.08), (-0.10, -0.45), (0.22, -0.80), (0.75, -1.05), (0.66, -0.90), (0.72, -0.84), (0.58, -0.72), (0.62, -0.64), (0.48, -0.52), (0.50, -0.42), (0.36, -0.32), (0.34, 0.02)]
    far = [(-0.20, 0.02), (-0.34, -0.44), (-0.32, -0.86), (-0.12, -1.22), (-0.10, -1.02), (0, -1.0), (-0.01, -0.82), (0.08, -0.76), (0.06, -0.56), (0.14, -0.46), (0.12, 0.02)]
    tips = [(0.62, -1.0), (0.75, -1.05), (0.66, -0.90), (0.72, -0.84), (0.58, -0.72), (0.62, -0.64), (0.48, -0.52), (0.50, -0.42), (0.42, -0.36), (0.44, -0.55), (0.52, -0.74)]
    legs = [(0.55, 0.0), (1.25, 0.03), (1.25, 0.055), (0.52, 0.05)]
    return [(back, [far]), (white, [body, near]), (dark, [tips, [(-1.02, 0), (-1.0, 0.05), (-0.70, 0.045), (-0.72, 0.105)][::-1], legs]), (crown, [_oval(-1.09, 0.005, 0.055, 0.035, 10)])]


def blossom(color: str = PLUM, middle: str = GOLD) -> Art:
    """Five round petals; one unit is the reach of a petal."""
    petals = [_oval(0.56 * cos(a), 0.56 * sin(a), 0.44, sides=16) for a in (-PI / 2 + 2 * PI * i / 5 for i in range(5))]
    lines = [_ribbon([(0.12 * cos(a), 0.12 * sin(a)), (0.52 * cos(a), 0.52 * sin(a))], lambda u: 0.055) for a in (-PI / 2 + 2 * PI * i / 10 for i in range(10))]
    return [(color, petals), (mix(color, DARK, 0.30), lines), (middle, [_oval(0, 0, 0.17, sides=12), *(_oval(0.55 * cos(a), 0.55 * sin(a), 0.065, sides=8) for a in (-PI / 2 + 2 * PI * i / 10 for i in range(10)))])]


def place(paper: Print, art: Art, x: float, y: float, size: float, *, turn: float = 0, flip: bool = False) -> None:
    """Put a motif on flat ground."""
    c, s, f = cos(turn) * size, sin(turn) * size, -1 if flip else 1
    for color, shapes in art:
        for shape in shapes:
            paper.fill([(x + u * f * c - v * s, y + u * f * s + v * c) for u, v in shape], color)


def on_leaf(paper: Print, fan: Fan, art: Art, u: float, v: float, size: float, *, turn: float = 0, flip: bool = False) -> None:
    """Put a motif on the leaf at (u, v); ``size`` is its unit as a share of the height of the leaf."""
    c, s, k, f = cos(turn) * size, sin(turn) * size, fan.aspect, -1 if flip else 1
    for color, shapes in art:
        paint(paper, fan, [[(u + (a * f * c - b * s) * k, v - (a * f * s + b * c)) for a, b in shape] for shape in shapes], color)


def sun(paper: Print, fan: Fan, u: float, v: float, r: float, color: str = PLUM) -> None:
    paint(paper, fan, [_oval(u, v, r * fan.aspect, r, 48)], color)


def ranges(paper: Print, fan: Fan, layers: Sequence[tuple[float, float, str, float]] = ((0.30, 0.30, SEA, 1.3), (0.20, 0.24, MIST, 4.2))) -> None:
    """Distant hills along the foot of the leaf: (base, height, colour, phase)."""
    for base, high, color, phase in layers:
        edge = [(i / 72, min(0.96, base + high * (0.6 * abs(sin(i / 72 * 7 + phase)) + 0.35 * sin(i / 72 * 17 + phase)))) for i in range(73)]
        paint(paper, fan, [[(0, 0), *edge, (1, 0)]], color)


def waves(paper: Print, fan: Fan, rows: int = 3, across: int = 17, *, light: str = GOLD, dark: str = TEAL, size: float = 0.105) -> None:
    """Rows of round waves along the foot of the leaf, the nearest in front."""
    for r in range(rows)[::-1]:
        level = 0.02 + r * size * 0.81
        for share, color in ((1.0, light), (0.876, dark), (0.63, light), (0.514, dark), (0.267, light)):
            reach = size * share
            paint(paper, fan, [[(max(0.0, min(1.0, x)), max(0.0, y)) for x, y in _oval((i + (0.5 if r % 2 else 0)) / across, level, reach * fan.aspect, reach, 26)] for i in range(across + 1)], color)


def branch(points: Sequence[Point], wide: float, twigs: int = 7, *, seed: int = 3, color: str = BARK, bloom: str = PLUM, size: float = 0.05, flowers: int = 16) -> Art:
    """An old plum branch along ``points``, with twigs, buds and flowers; the unit is whatever the points use."""
    q, line = random.Random(seed), curve(list(points), 8, False)
    wood, art = [_ribbon(line, lambda u: wide * (1 - u) ** 0.8 + wide * 0.10 + wide * 0.10 * sin(u * 40))], []
    spots: list[tuple[float, float, float]] = []
    for i in range(twigs):
        at = int(len(line) * (0.12 + 0.80 * i / twigs))
        (x, y), (a, b) = line[at], line[min(len(line) - 1, at + 2)]
        way = math.atan2(b - y, a - x) + (0.75 if i % 2 else -0.75) * q.uniform(0.7, 1.2)
        long = size * q.uniform(2.6, 4.8)
        end = (x + long * cos(way), y + long * sin(way))
        mid = (x + long * 0.55 * cos(way + 0.22), y + long * 0.55 * sin(way + 0.22))
        wood.append(_ribbon(curve([(x, y), mid, end], 6, False), lambda u: wide * 0.42 * (1 - u) + wide * 0.07))
        spots += [(*end, 1.0), (*mid, 0.8)]
    art.append((color, wood))
    spots += [(*line[int(len(line) * u)], 0.9) for u in (0.30, 0.52, 0.72, 0.97)]
    q.shuffle(spots)
    kept: list[tuple[float, float, float]] = []
    for x, y, k in spots:
        if len(kept) < flowers and all(math.dist((x, y), p[:2]) > size * 1.7 for p in kept):
            kept.append((x, y, k))
    for tone in range(3):  # colour by colour, so that few shapes are needed
        shapes = []
        for n, (x, y, k) in enumerate(kept):
            turn = n * 1.7
            shapes += [[(x + (u * cos(turn) - v * sin(turn)) * size * k, y + (u * sin(turn) + v * cos(turn)) * size * k) for u, v in shape] for shape in blossom(bloom)[tone][1]]
        art.append((blossom(bloom)[tone][0], shapes))
    return art


# ---------------------------------------------------------------- the numbers


def _checked(values: Sequence[float], most: int) -> None:
    if not 2 <= len(values) <= most or min(values) <= 0:
        raise FanError(f"扇子要 2–{most} 把，数都要大于 0")
    if min(values) < max(values) * 0.06:
        raise FanError("最小的一把不到最大的百分之六，几乎打不开；换一种画法")


def gauge(paper: Print, fan: Fan, color: str) -> None:
    """The half circle a fan could open to, as a pale band behind it."""
    middle, half = (fan.start + fan.end) / 2, WIDE / 2
    ring = [(fan.x + k * cos(middle - half + WIDE * i / 60), fan.y + k * sin(middle - half + WIDE * i / 60)) for k, way in ((fan.r, 1), (fan.inner, -1)) for i in range(61)[::way]]
    paper.fill(ring, color)


def fans(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, folds: int = 18, ground: str = PAPER, most: float | None = None) -> list[tuple[Point, float]]:
    """Fans in a row, each opened exactly as far as its number; the largest (or ``most``) is half a circle.

    Returns the rivet of every fan and the radius."""
    _checked(values, 5)
    x, y, w, h = box
    step, top = w / len(values), most or max(values)
    if top < max(values):
        raise FanError("most 不能比最大的数还小")
    r = min(step * 0.47, h / 1.12)
    if r < 70:
        raise FanError("地方太小；一把扇子至少 150 宽、80 高")
    out = []
    for i, v in enumerate(values):
        fan = spread(x + step * (i + 0.5), y + h - r * 0.11, r, v / top, folds)
        gauge(paper, fan, mix(ground, SHADOW, 0.42))
        ribs(paper, fan)
        leaf(paper, fan, RED if i + 1 == focus else TEAL)
        paint(paper, fan, [_rect(0, 0.80, 1, 0.045), _rect(0, 0.10, 1, 0.045)], GOLD)
        guards(paper, fan)
        out.append(((fan.x, fan.y), r))
    return out


def pleated(paper: Print, count: int, done: int, box: Box, *, share: float = 0.94, color: str = TEAL, blank: str = BLANK, marks: Sequence[int] = (), mark: str = RED) -> Fan:
    """One big fan on which one pleat is one: the first ``done`` are painted, the rest are bare paper."""
    if not 2 <= count <= 100 or not 0 <= done <= count:
        raise FanError("折数要 2–100，画好的不能比总数多")
    x, y, w, h = box
    r = min(w / 2, h / 1.11)
    if r * PI * share / count < 9:
        raise FanError("地方太小，一折一折数不清；放大一些，或者少画几折")
    fan = spread(x + w / 2, y + r, r, share, count, inner=0.40)
    ribs(paper, fan, every=max(1, math.ceil(count / 40)))
    tones: dict[str, list[list[Point]]] = {}
    for i in range(count):
        base = mark if i + 1 in marks else color if i < done else blank
        tones.setdefault(mix(base, DARK, 0.20 if i < done else 0.10) if i % 2 else base, []).append(fan.pleat(i))
    for i in range(count):
        tones.setdefault(mix(GOLD, DARK, 0.18 * (i % 2)), []).append(fan.pleat(i, 0.965))
    for tone, shapes in tones.items():
        for shape in shapes:
            paper.fill(shape, tone)
    guards(paper, fan)
    return fan


def screen(paper: Print, panels: int, box: Box, *, focus: int | None = None, color: str = TEAL, blank: str = BLANK, deep: float = 34) -> list[Box]:
    """A folding screen seen from the front, its panels leaning in turn; returns the face of each."""
    x, y, w, h = box
    if not 2 <= panels <= 8 or w / panels < 80 or h < 140:
        raise FanError("屏风要 2–8 扇，一扇至少 80 宽、140 高")
    step, out = w / panels, []
    for i in range(panels):
        left, right = (0.0, deep) if i % 2 else (deep, 0.0)
        a, b = x + step * i, x + step * (i + 1)
        frame = [(a, y + left), (b, y + right), (b, y + h - right * 0.55), (a, y + h - left * 0.55)]
        paper.fill(frame, GUARD if i % 2 else mix(GUARD, GUARD_LIGHT, 0.45))
        inset = lambda k, t: (a + step * k, y + left + (right - left) * k + 14 + (h - 28 - left * 1.55 - (right - left) * 1.55 * k) * t)  # noqa: B023, E731
        tone = color if i + 1 == focus else blank
        paper.fill([inset(0.07, 0), inset(0.93, 0), inset(0.93, 1), inset(0.07, 1)], mix(tone, DARK, 0.10) if i % 2 else tone)
        out.append((a, y + deep, step, h - deep * 1.55))
    return out
