"""A comb lifted out of its hive: one cell is one, a capped cell is finished, honey is made, an empty cell is still missing.

``comb`` draws cells of four kinds, ``frame`` puts a hundred of them in wood, ``fill`` counts any number up to a hundred.
``jars`` compares numbers by how high the honey stands, ``beeline`` walks the steps from flower to flower, ``swarm`` counts
bees. ``bee``, ``bee_top``, ``hive``, ``glove``, ``clover``, ``dipper``, ``knife``, ``extractor`` and ``drip`` make the rest.
Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Cell = tuple[float, float, str]  # its middle and what is in it
PI, cos, sin = math.pi, math.cos, math.sin
ROOT3 = math.sqrt(3)

SKY, CREAM, INK, ACCENT = "#CFE7F1", "#FBF0CF", "#3B1F10", "#B0175A"
WOOD, WOOD_HI, WOOD_LO = "#7B4726", "#A5683B", "#532C16"
WAX, RIM, WAX_LO, CAP, CAP_HI, CAP_LO = "#C98524", "#E9B244", "#8A5210", "#F5D584", "#FCEBB8", "#DDB052"
HONEY, HONEY_HI, HONEY_LO = "#EE9A16", "#FFD25E", "#C46A08"
BERRY, BERRY_LO, BERRY_HI, PETAL = ACCENT, "#7F0E40", "#D0457F", "#EBA3C2"
PAINT, PAINT_LO, PAINT_HI = "#F4F1E6", "#CBD5D3", "#FFFFFF"
STEEL, STEEL_LO, STEEL_HI = "#8FA3AD", "#5F747F", "#C3D0D6"
STEM, LEAF, LEAF_LO, LEAF_HI = "#3E7A5E", "#4F9170", "#35694F", "#9CC9A6"
PAGE: Box = (0, 0, 1280, 720)
KINDS = ("capped", "honey", "empty", "new")  # "new" is honey just brought in: the same cell with a berry rim


class HoneycombError(ValueError):
    """The bees cannot build this; the message says what to change."""


# ---------------------------------------------------------------- outlines


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 40, turn: float = 0.0) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def _hexagon(x: float, y: float, r: float) -> list[Point]:
    return [(x + r * sin(k * PI / 3), y - r * cos(k * PI / 3)) for k in range(6)]


def _soft(ring: Sequence[Point], cut: float = 0.24, steps: int = 2) -> list[Point]:
    """The same outline with its corners rounded off."""
    out = []
    for i, b in enumerate(ring):
        a, c = ring[i - 1], ring[(i + 1) % len(ring)]
        p, q = ((b[0] + (o[0] - b[0]) * cut, b[1] + (o[1] - b[1]) * cut) for o in (a, c))
        for t in (j / steps for j in range(steps + 1)):
            out.append(tuple((1 - t) ** 2 * p[z] + 2 * t * (1 - t) * b[z] + t * t * q[z] for z in (0, 1)))
    return out


class Turned:
    """Paper that turns, scales and shifts what is laid on it: (0, 0) lands on (x, y)."""

    def __init__(self, paper: Print | Turned | Trimmed, x: float, y: float, k: float = 1.0, turn: float = 0.0, flip: bool = False) -> None:
        self.paper, self.x, self.y, self.k, self.c, self.s, self.f = paper, x, y, k, cos(turn), sin(turn), -1 if flip else 1

    def at(self, u: float, v: float) -> Point:
        return self.x + self.f * self.k * (u * self.c - v * self.s), self.y + self.k * (u * self.s + v * self.c)

    def fill(self, points: Sequence[Point], color: str, rank: int = 0) -> None:
        self.paper.fill([self.at(u, v) for u, v in points], color, rank)

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.fill(_rect(x, y, w, h), color)

    @contextmanager
    def apart(self) -> Iterator[None]:
        with self.paper.apart():
            yield


class Trimmed(Turned):
    """Paper that ends at the edges of ``box``; what sticks out is cut off."""

    def __init__(self, paper: Print | Turned, box: Box = PAGE) -> None:
        super().__init__(paper, 0, 0)
        self.box = box

    def fill(self, points: Sequence[Point], color: str, rank: int = 0) -> None:
        x, y, w, h = self.box
        inside = all(x <= u <= x + w and y <= v <= y + h for u, v in points)
        self.paper.fill(points if inside else overlap(list(points), _rect(*self.box)), color, rank)


# ---------------------------------------------------------------- cells


def lattice(rows: Sequence[int], x: float, y: float, wide: float) -> list[Point]:
    """The middles of cells ``wide`` across, row under row; a row that is shorter by one sits in the gaps of the others."""
    r, most = wide / ROOT3, max(rows)
    return [(x + wide * (c + 0.5 + (most - n) / 2), y + r + i * 1.5 * r) for i, n in enumerate(rows) for c in range(n)]


def ripen(spots: Sequence[Point], capped: int, honey: int, wide: float) -> list[Cell]:
    """Bees fill and cap from the top corners down: the cells nearest to them are finished, the farthest are still empty."""
    if capped < 0 or honey < 0 or capped + honey > len(spots):
        raise HoneycombError("封盖的和装蜜的加起来，不能比总格数多")
    left, right, top = min(x for x, _ in spots), max(x for x, _ in spots), min(y for _, y in spots)
    middle = left + (right - left) * 0.56
    far = lambda i: -0.42 * abs(spots[i][0] - middle) + 1.25 * (spots[i][1] - top) + wide * 0.18 * sin(spots[i][0] * 2.5 / wide)  # noqa: E731
    order = {i: n for n, i in enumerate(sorted(range(len(spots)), key=far))}
    return [(x, y, "capped" if order[i] < capped else "honey" if order[i] < capped + honey else "empty") for i, (x, y) in enumerate(spots)]


def comb(paper: Print, cells: Sequence[Cell], wide: float, *, deep: float | None = None, light: bool = False) -> None:
    """Cells of wax ``wide`` across, each with its wall, its depth and what is in it; ``deep`` is how thick the slab looks.
    ``light`` lets the sun into the empty ones, for when a bee stands in them."""
    if any(kind not in KINDS for *_, kind in cells):
        raise HoneycombError("一格只能是 capped（封盖）、honey（装蜜）、empty（空）或 new（刚补上）")
    r, k, fine = wide / ROOT3, wide / 50, wide >= 34
    deep = wide * 0.12 if deep is None else deep
    with paper.apart():
        for x, y, _ in cells:
            if deep:
                paper.fill(_hexagon(x, y + deep, r * 1.06), WAX_LO, 0)
            paper.fill(_hexagon(x, y, r * 1.06), WAX, 1)
    with paper.apart():
        for n, (x, y, kind) in enumerate(cells):
            paper.fill(_hexagon(x, y, r * 0.96), RIM, 0)
            if kind == "new":
                a, b = _hexagon(x, y, r * 0.96), _hexagon(x, y, r * 0.85)
                for i in range(6):
                    paper.fill([a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]], BERRY, 1)
            if kind == "empty":
                a, b = _hexagon(x, y, r * 0.85), _hexagon(x + 1.5 * k, y + 3.5 * k, r * 0.50)
                walls, floor = (("#B97A2C", "#D39A45", "#E3B05C", "#D39A45", "#B97A2C", "#A3661F"), ("#C08434", "#B27628", "#CC9140")) if light else (("#6B3A12", "#8F5418", "#A9681F", "#8F5418", "#6B3A12", "#532A0D"), ("#3A1C0A", "#2C1407", "#4A260D"))
                for i, tone in enumerate(walls):
                    paper.fill([a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]], tone, 1)
                for i, tone in enumerate(floor):  # a cell ends in three lozenges
                    paper.fill([(x + 1.5 * k, y + 3.5 * k), b[2 * i + 1], b[(2 * i + 2) % 6], b[(2 * i + 3) % 6]], tone, 1)
            elif kind == "capped":
                paper.fill(_soft(_hexagon(x, y + k, r * 0.87)), "#B97A1E", 1)
                paper.fill(_soft(_hexagon(x, y, r * 0.83)), CAP_LO, 2)
                paper.fill(_soft(_hexagon(x - 1.2 * k, y - 1.8 * k, r * 0.72)), CAP if n * 7 % 5 else "#F2CC70", 3)
                m = n * 3 % 4
                paper.fill(_oval(x - (5 - m * 0.8) * k, y - 7 * k, (7.5 - m * 0.7) * k, 4.4 * k, 14), CAP_HI, 4)
                for d in range(2 + n % 2 if fine else 0):  # little creases, no two caps alike
                    u, v, t = ((6, -3, 1.1), (3, 8, 0.3), (-8, 5, 1.7), (9, 4, 0.8), (-2, 3, 2.3))[(m + d * 2 + n) % 5]
                    crease = [(x + (u + q * cos(t)) * k, y + (v + q * sin(t)) * k) for q in (-3, 0, 3)]
                    paper.fill(_ribbon(crease, lambda s: (0.6 + 1.6 * sin(PI * s)) * k), CAP_LO, 4)
            else:
                paper.fill(_hexagon(x, y, r * 0.85), "#8F4A06", 1)  # the honey stands a little lower than the wall
                h = _soft(_hexagon(x + 0.6 * k, y + 2.2 * k, r * 0.775), steps=2 if wide < 120 else 6)
                paper.fill(h, HONEY, 2)
                low = [p for p in h if p[1] > y + r * 0.30 - (p[0] - x) * 0.55]
                paper.fill([*low, (x - 6 * k, y + r * 0.42), (x + r * 0.36, y + r * 0.30)], HONEY_LO, 3)
                shine = [(x - r * 0.46, y + k), (x - r * 0.42, y - r * 0.24), (x - r * 0.16, y - r * 0.42)]
                paper.fill(_ribbon(shine if wide < 120 else curve(shine, 8, False), lambda s: (1.6 + 3.6 * sin(PI * s)) * k), HONEY_HI, 4)
                paper.fill(_oval(x + r * 0.06, y - r * 0.47, 2.4 * k, 2 * k, 10 if wide < 120 else 24), HONEY_HI, 4)


def places(count: int, box: Box) -> tuple[list[Point], float]:
    """Where ``count`` cells sit when they are as large as ``box`` allows, and how wide one is."""
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 100:
        raise HoneycombError("一片巢脾放 1–100 格，再多就数不清了")
    x, y, w, h = box
    best = (0.0, 1, 1)
    for across in range(1, count + 1):
        down = math.ceil(count / across)
        wide = min(w / (across + (0.5 if down > 1 else 0)) / 1.05, h / ((1.5 * down + 0.5) / ROOT3 + 0.20), 190.0)
        best = max(best, (wide, across, down), key=lambda b: b[0])
    wide, across, down = best
    if wide < 24:
        raise HoneycombError("地方太小，一格看不清；放大一些，或者少放几格")
    r = wide / ROOT3
    left = x + (w - wide * (across + (0.5 if down > 1 else 0))) / 2
    top = y + (h - r * (1.5 * down + 0.5) - wide * 0.12) / 2
    return [(left + wide * (i % across + 0.5 + (0.5 if i // across % 2 else 0)), top + r + i // across * 1.5 * r) for i in range(count)], wide


def fill(paper: Print, count: int, full: int, box: Box, *, capped: int = 0) -> list[Point]:
    """One cell is one: the first ``full`` hold honey (the first ``capped`` of them are closed), the rest are empty."""
    spots, wide = places(count, box)
    if not 0 <= full <= count or not 0 <= capped <= full:
        raise HoneycombError("装满的不能比总数多，封盖的不能比装满的多")
    comb(paper, [(x, y, "capped" if i < capped else "honey" if i < full else "empty") for i, (x, y) in enumerate(spots)], wide)
    return spots


# ---------------------------------------------------------------- the frame, the hand, the hive


def _grain(paper: Print, x: float, y: float, w: float, lines: Sequence[tuple[float, float, float]], color: str = WOOD_LO, k: float = 1.0) -> None:
    for i, (u, v, long) in enumerate(lines):
        paper.fill(_ribbon([(x + w * u, y + v * k), (x + w * (u + long / 2), y + (v + (1.4 if i % 2 else -1.2)) * k), (x + w * (u + long), y + v * k)], lambda s: (1 + 1.4 * sin(PI * s)) * k), color)


def frame(paper: Print, x: float, y: float, wide: float, capped: int, honey: int, *, rows: Sequence[int] = (13, 12) * 4, lugs: bool = True) -> list[Cell]:
    """A wooden frame with its comb, (x, y) the top left corner of the comb; returns every cell and what is in it."""
    k, r, most = wide / 50, wide / ROOT3, max(rows)
    cells = ripen(lattice(rows, x, y, wide), capped, honey, wide)
    w, foot = wide * most, y + r * (1.5 * len(rows) + 0.5)
    left, side = x - 18 * k, w + 36 * k
    for a, light, dark in ((left, 0, 13), (x + w, 0, 13)):
        paper.rect(a, y - 4 * k, 18 * k, foot - y + 44 * k, WOOD)
        paper.rect(a + light * k, y - 4 * k, 4.5 * k, foot - y + 44 * k, WOOD_HI)
        paper.rect(a + dark * k, y - 4 * k, 5 * k, foot - y + 44 * k, WOOD_LO)
    paper.rect(left, foot + 20 * k, side, 20 * k, WOOD)
    paper.rect(left, foot + 20 * k, side, 5 * k, WOOD_HI)
    paper.rect(left, foot + 36 * k, side, 4 * k, WOOD_LO)
    _grain(paper, left, foot + 30 * k, side, ((0.06, 0, 0.2), (0.4, 2, 0.16), (0.7, -1, 0.22)), k=k)
    for a in (left + 9 * k, left + side - 9 * k):
        paper.fill(_oval(a, foot + 30 * k, 2.6 * k, sides=12), STEEL)
    paper.rect(x - 2 * k, y - 6 * k, w + 4 * k, 1.5 * r * (len(rows) - 2) + r + 4 * k, WAX)  # wax that holds the comb to the wood
    for i, n in enumerate(rows[:-1]):
        if n < most:
            mid = y + r + i * 1.5 * r
            for a, s in ((x, 1), (x + w, -1)):
                paper.fill([(a, mid - r * 0.72), (a + s * wide * 0.36, mid - r * 0.36), (a + s * wide * 0.36, mid + r * 0.36), (a, mid + r * 0.72)], mix(WAX, WAX_LO, 0.35))
    comb(paper, cells, wide)
    e, top = (30 * k if lugs else 0), y - 42 * k
    if lugs:
        paper.rect(left - e, top + 10 * k, side + 2 * e, 12 * k, WOOD)
        paper.rect(left - e, top + 19 * k, side + 2 * e, 3 * k, WOOD_LO)
    paper.fill([(left - e + 5 * k, top), (left + side + e - 5 * k, top), (left + side + e, top + 10 * k), (left - e, top + 10 * k)], WOOD_HI)
    paper.rect(left, top + 9 * k, side, 29 * k, WOOD)
    paper.rect(left, top + 34 * k, side, 4 * k, WOOD_LO)
    paper.rect(left, top + 38 * k, side, 4 * k, mix(WAX, WOOD_LO, 0.55))
    _grain(paper, left, top + 21 * k, side, ((0.03, -3, 0.24), (0.12, 5, 0.2), (0.66, -2, 0.26), (0.72, 6, 0.2)), k=k)
    return cells


def glove(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A gloved hand with its sleeve holding a frame grip; (x, y) is the top of the bar it bites, the arm goes up."""
    p = Turned(paper, x, y, k)
    for s in (-1, 1):
        p.fill(_ribbon([(s * 66, 6), (s * 66, -50), (s * 54, -63)], lambda _: 9), STEEL_LO)
    p.rect(-88, -10, 176, 12, STEEL_LO)
    p.rect(-88, -10, 176, 4, STEEL)
    for s in (-1, 1):
        a = s * 66
        p.fill([(a - 20, -4), (a + 20, -4), (a + 20, 28), (a + 14, 34), (a - 14, 34), (a - 20, 28)], STEEL)
        p.fill([(a + 12, -4), (a + 20, -4), (a + 20, 28), (a + 14, 34), (a + 8, 34)], STEEL_LO)
        p.fill(_oval(a, 12, 4.5, sides=16), STEEL_LO)
    light, half, dark = "#FBF4E2", "#DCCFB2", "#B7A582"
    # the arm comes in from the upper right: white sleeve, elastic cuff, then the back of the glove
    p.fill([(-6, -166), (70, -152), (236, -330), (116, -330)], PAINT_HI)
    p.fill([(44, -157), (70, -152), (236, -330), (200, -330)], PAINT_LO)
    for u, v, long in ((62, -214, 40), (96, -262, 46), (40, -196, 26)):
        p.fill(_ribbon([(u, v), (u + long * 0.5, v + 10), (u + long, v + 9)], lambda s: 1 + 2.6 * sin(PI * s)), PAINT_LO)
    p.fill([(-30, -134), (56, -112), (76, -150), (-6, -174)], BERRY)
    p.fill([(30, -118.6), (56, -112), (76, -150), (52, -157)], BERRY_LO)
    for t in (0.2, 0.4, 0.6, 0.8):
        p.fill(_ribbon([(-30 + 86 * t, -134 + 22 * t), (-6 + 82 * t, -174 + 24 * t)], lambda _: 2), BERRY_LO)
    p.fill(_soft([(-34, -136), (60, -112), (60, -88), (54, -58), (-55, -58), (-58, -92)], 0.18), light)
    p.fill([(34, -118.6), (60, -112), (60, -88), (54, -62), (32, -62)], half)
    p.fill(_ribbon([(-30, -112), (-6, -100), (26, -98)], lambda s: 0.8 + 2 * sin(PI * s)), half)
    p.rect(-74, -68, 148, 15, BERRY)
    p.rect(-74, -57, 148, 4, BERRY_LO)
    a = -54.0
    for low, w in ((-48, 26), (-43, 28), (-44, 28), (-52, 25)):
        for grow, tone, drop in ((0.8, dark, 2), (0, light, 0)):
            p.fill(_soft([(a - grow, -90), (a + w - 1.6 + grow, -90), (a + w - 1.6 + grow, low + drop), (a - grow, low + drop)], 0.22, 4), tone)
        p.fill([(a + w - 8, -84), (a + w - 1.6, -80), (a + w - 1.6, low - 9), (a + w - 5, low - 3), (a + w - 10, low - 1)], half)
        p.fill(_ribbon([(a + 4, -68), (a + w / 2, -69.4), (a + w - 9, -68)], lambda s: 0.6 + 1.4 * sin(PI * s)), dark)
        a += w


def _front(paper: Print, x: float, y: float, w: float, h: float, paint: str, k: float) -> None:
    """The front of one box: boards, finger joints at both corners, a hollow to lift it by."""
    dark, light = mix(paint, INK, 0.16), mix(paint, "#FFFFFF", 0.6)
    paper.rect(x, y, w, h, paint)
    paper.rect(x, y, w, 4 * k, light)
    paper.rect(x, y + h - 4 * k, w, 4 * k, dark)
    paper.rect(x, y + h * 0.52, w, 1.6 * k, dark)
    n = max(3, round(h / (15 * k)))
    step = (h - 8 * k) / n
    for i in range(n):
        for a in (x, x + w - 16 * k):
            if i % 2:
                paper.rect(a, y + 4 * k + i * step, 16 * k, step, mix(WOOD_HI, paint, 0.35))
                paper.rect(a, y + 4 * k + i * step, 16 * k, 1.6 * k, dark)
                paper.rect(a + 5 * k, y + 4 * k + i * step + step * 0.5, 7 * k, 1.4 * k, WOOD_HI)
    paper.rect(x + 16 * k, y + 4 * k, 1.8 * k, h - 8 * k, dark)
    paper.rect(x + w - 17.8 * k, y + 4 * k, 1.8 * k, h - 8 * k, dark)
    _grain(paper, x + 26 * k, y + h * 0.26, w - 52 * k, ((0.02, 0, 0.18), (0.70, 3, 0.2)), dark, k)
    _grain(paper, x + 26 * k, y + h * 0.80, w - 52 * k, ((0.10, 0, 0.22), (0.62, -2, 0.16)), dark, k)
    m, a, b = x + w / 2, min(60 * k, w * 0.16), y + h * 0.30
    paper.fill(_soft([(m - a, b), (m + a, b), (m + a * 0.9, b + 26 * k), (m - a * 0.9, b + 26 * k)], 0.14), mix(paint, INK, 0.30))
    paper.fill(_soft([(m - a, b), (m + a, b), (m + a * 0.94, b + 12 * k), (m - a * 0.94, b + 12 * k)], 0.14), mix(paint, INK, 0.55))
    paper.rect(m - a * 0.88, b + 24 * k, a * 1.76, 3 * k, light)


def open_box(paper: Print, x: float, y: float, w: float, front: float, *, frames: int = 7, missing: int = 4, paint: str = PAINT) -> None:
    """A hive without its lid, seen a little from above; one frame is out, so its slot is dark. ``y`` is the far edge."""
    if not 1 <= missing <= frames <= 10:
        raise HoneycombError("箱里放 1–10 框，拿走的要是其中一框")
    depth, inset = 78.0, 30.0
    lean = lambda v: inset * (1 - v / depth)  # noqa: E731  farther back is narrower
    band = lambda a, b, edge, tone: paper.fill([(x + lean(a) + edge, y + a), (x + w - lean(a) - edge, y + a), (x + w - lean(b) - edge, y + b), (x + lean(b) + edge, y + b)], tone)  # noqa: E731
    band(0, depth, 0, mix(paint, INK, 0.05))
    band(0, 3, 0, PAINT_HI)
    band(9, depth - 9, 18, "#2A1409")
    band(9, 15, 18, mix(paint, INK, 0.42))  # the far wall inside
    band(depth - 13, depth - 9, 18, WOOD_LO)
    pitch = (depth - 26) / frames
    for i in range(1, frames + 1):
        a = 12 + pitch * (i - 1)
        b = a + pitch * 0.74
        if i == missing:
            continue
        band(a, b, 20, WOOD_HI)
        band(b - 1.8, b, 20, WOOD)
        for u, long in ((0.05 + i * 0.06, 0.18), (0.55 + i * 0.03, 0.14)):
            paper.rect(x + 40 + (w - 80) * u, y + (a + b) / 2 - 0.8, (w - 80) * long, 1.4, WOOD)
        for u in (0.02, 0.98):
            paper.fill(_oval(x + 26 + (w - 52) * u, y + (a + b) / 2 - 0.5, 2, 1.4, 10), STEEL_HI)
    for a in (18, w - 23):  # the metal strips the frames hang on
        paper.fill([(x + a + lean(14) * (1 if a < 50 else -1), y + 14), (x + a + 5 + lean(14) * (1 if a < 50 else -1), y + 14), (x + a + 5 + lean(depth - 12) * (1 if a < 50 else -1), y + depth - 12), (x + a + lean(depth - 12) * (1 if a < 50 else -1), y + depth - 12)], STEEL)
    _front(paper, x, y + depth, w, front, paint, 1.0)


def hive(paper: Print, x: float, y: float, k: float = 1.0, *, boxes: Sequence[str] = (PAINT,), entrance: bool = True, high: float = 92.0) -> list[Box]:
    """A closed hive standing on y with its middle at x, 240 wide; one colour is one box, the first on top. Returns the boxes."""
    if not 1 <= len(boxes) <= 6:
        raise HoneycombError("一座蜂箱叠 1–6 层")
    p, out = Turned(paper, x, y, k), []
    for a in (-104, 84):
        p.rect(a, -24, 20, 24, WOOD_LO)
        p.rect(a, -24, 7, 24, WOOD)
    p.rect(-122, -38, 244, 16, WOOD)
    p.rect(-122, -38, 244, 4, WOOD_HI)
    p.fill([(-86, -38), (86, -38), (100, -28), (-100, -28)], WOOD_HI)  # where they land
    p.rect(-100, -28, 200, 5, WOOD_LO)
    foot = -38.0
    for i, paint in enumerate(reversed(boxes)):
        top = foot - high
        _front(p, -120, top, 240, high, paint, 1.0)
        if not i and entrance:
            p.rect(-62, foot - 15, 124, 15, "#2A1409")
            p.rect(-62, foot - 15, 124, 3, mix(paint, INK, 0.5))
        out.insert(0, (x - 120 * k, y + top * k, 240 * k, high * k))
        foot = top
    p.rect(-120, foot, 240, 5, mix(boxes[0], INK, 0.38))
    p.fill([(-130, foot - 20), (130, foot - 20), (130, foot + 1), (-130, foot + 1)], STEEL)
    p.fill([(-130, foot - 20), (130, foot - 20), (118, foot - 32), (-118, foot - 32)], STEEL_HI)
    p.rect(-130, foot - 3, 260, 4, STEEL_LO)
    p.rect(104, foot - 20, 26, 17, STEEL_LO)
    return out


# ---------------------------------------------------------------- bees


def bee(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, flip: bool = False, fly: bool = True, load: str | None = BERRY) -> None:
    """A honeybee from the side, facing right, its thorax at (x, y) and about 135 long: six legs, two pairs of wings."""
    p, m = Turned(paper, x, y, k, turn, flip), 1 if k < 2.2 else 3
    gold, gold_lo, black, fur, fur_hi, far = "#E8A126", "#B8710F", "#2E180C", "#8A5520", "#C98A3A", "#6B4526"
    smooth = lambda line: curve(line, 8, False) if m > 1 else line  # noqa: E731

    def leg(line: Sequence[Point], wide: float, color: str) -> None:
        p.fill(_ribbon(smooth(line), lambda s: wide * (1 - 0.45 * s)), color)

    def wing(a: float, long: float, wide: float, ox: float, oy: float, color: str) -> list[Point]:
        n = 24 * m
        rim = lambda u, g: 1.18 * u**g * max(0.0, 1 - u**5) ** 0.5  # noqa: E731
        side = [(1 - cos(PI * i / n)) / 2 for i in range(n + 1)]
        edge = [(u * long, wide * rim(u, 1.0)) for u in side] + [(u * long, -wide * 0.36 * rim(u, 0.8)) for u in side[-2:0:-1]]
        p.fill([(ox + u * cos(a) - v * sin(a), oy + u * sin(a) + v * cos(a)) for u, v in edge], color)
        return edge

    def vein(a: float, long: float, ox: float, oy: float, line: Sequence[Point], color: str = "#8DB3C3") -> None:
        p.fill(_ribbon(smooth([(ox + long * u * cos(a) - v * sin(a), oy + long * u * sin(a) + v * cos(a)) for u, v in line]), lambda _: 1.1 / m**0.35), color)

    up, down = (-2.15, -2.55) if fly else (-2.72, -2.92), 30 if fly else 38
    for a, b in ((14, 20), (2, 2), (-10, -22)):
        leg([(a + 4, 10), (a + (b - a) * 0.7 + 8, 22), (b + 8, down - 1)], 3.4, far)
    wing(up[0] + 0.32, 62, 20, 4, -13, "#B9D7E3")
    wing(up[1] + 0.30, 42, 15, -4, -12, "#B9D7E3")
    axis = lambda u: (-13 - 62 * u, 1 + 20 * u * u)  # noqa: E731
    half = lambda u: 19.5 * max(0.0, 1 - ((u - 0.34) / 0.66) ** 2) ** 0.62 if u > 0.34 else 13 + 6.5 * sin(PI / 2 * u / 0.34)  # noqa: E731

    def belly(u0: float, u1: float, low: float, high: float, color: str) -> None:
        n = (14 if u1 - u0 > 0.5 else 5) * m
        steps = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
        edge = lambda f: [(axis(u)[0] + f * half(u) * 0.5 * u, axis(u)[1] + f * half(u)) for u in steps]  # noqa: E731
        p.fill(edge(low) + edge(high)[::-1], color)

    belly(0, 0.995, -1, 1, gold)
    belly(0, 0.995, 0.35, 1, gold_lo)
    for i in range(6):
        u = 0.10 + i * 0.155
        belly(u, min(0.995, u + 0.062 + i * 0.006), -1, 1, black)
        if m > 1:
            belly(u - 0.018, u, -0.96, 0.9, "#F6D48C")
    belly(0.93, 0.995, -1, 1, black)
    p.fill([(-73, 17), (-73, 22), (-82, 25)], black)
    for i, (a, b) in enumerate(((12, 24), (0, 3), (-12, -28))):
        leg([(a, 12), (a + (b - a) * 0.75, 24 if fly else 21), (b, down), (b + (6 if i < 2 else -7), down + 4)], 5.2, black)
        if m > 1:
            for j in range(6):
                u, v = a + (b - a) * (0.25 + 0.12 * j), 14 + (down - 16) * (0.15 + 0.13 * j)
                p.fill(_ribbon([(u, v), (u - 3.4, v + 2.6)], lambda s: 0.7 * (1 - 0.6 * s)), black)
        if i == 2 and load:
            p.fill(_oval(b + 1, down - 3, 6.4, 5, 18 * m), load)
            p.fill(_oval(b - 1, down - 5, 2.6, 1.8, 10 * m), mix(load, "#FFFFFF", 0.35))
    tufts = 22 * (2 if m > 1 else 1)
    for a, b, ox, oy, out, tone in ((20, 17.5, 1, -1, 2.4, fur), (15, 9.5, -1, -6, 1.6, fur_hi)):
        p.fill([(ox + (a + out * (i % 2)) * cos(PI * i / tufts), oy + (b + out * (i % 2)) * sin(PI * i / tufts)) for i in range(tufts * 2)], tone)
    if m > 1:
        for i in range(34):
            t, d = i * 2.399, 0.25 + 0.62 * (i / 34) ** 0.5
            u, v = 1 + 19 * d * cos(t), -2 + 16 * d * sin(t)
            p.fill(_ribbon([(u, v), (u - 1.6, v + 1.6), (u - 2.4, v + 3.8)], lambda s: 0.75 * (1 - 0.7 * s)), fur if v < -3 else "#6E4014" if i % 2 else fur_hi)
    p.fill(curve([(18, -9), (28, -13), (37, -5), (36, 7), (29, 14), (20, 9)], 5 * m), black)
    eye = lambda a, b, dx=0.0: [(29 + dx + a * cos(t) - b * 0.25 * sin(t), -1 + b * sin(t)) for t in (2 * PI * i / (24 * m) for i in range(24 * m))]  # noqa: E731
    p.fill(eye(5.4, 8), "#6A4226")
    if m > 1:  # facets
        p.fill(eye(4.7, 7.2), "#7F5231")
        for i in range(-6, 7):
            for j in range(-3, 4):
                u, v = j * 1.35 + (0.675 if i % 2 else 0), i * 1.17
                if (u / 4.2) ** 2 + (v / 6.7) ** 2 < 1:
                    p.fill(_hexagon(29 + u - v * 0.25 * 0.7, -1 + v, 0.6), "#553018")
        for i in range(9):  # fur between the eyes and on the crown
            a = -2.5 + i * 0.2
            p.fill(_ribbon([(26 + 9 * cos(a), -2 + 10 * sin(a)), (26 + 12.5 * cos(a), -2 + 13.6 * sin(a))], lambda s: 0.8 * (1 - 0.7 * s)), fur_hi)
        p.fill(curve([(30, 13), (35, 9), (39, 14), (35, 17)], 8), "#4A2A17")
    p.fill(_oval(28, -4.5, 1.8, 2.4, 10 * m), "#D9B48A")
    p.fill(_ribbon([(32, 11), (36, 18)], lambda _: 2.6), black)
    for feeler in ([(28, -10), (30, -23), (42, -30)], [(33, -9), (37, -20), (50, -23)]):
        p.fill(_ribbon(feeler, lambda _: 2.1), black)
        if m > 1:
            for j in range(1, 8):
                u, v = feeler[1][0] + 13 * j / 8, feeler[1][1] + (feeler[2][1] - feeler[1][1]) * j / 8
                p.fill(_ribbon([(u, v - 1.2), (u + 0.1, v + 1.2)], lambda _: 0.35), "#8A5520")
    for a, long, wide, ox, oy in ((up[1], 46, 17, -4, -11), (up[0], 70, 23, 3, -13)):
        wing(a, long, wide, ox, oy, "#F3FAFC")
        if m == 1:
            vein(a, long, ox, oy, ((0.05, 0), (0.4, wide * 0.25), (0.82, wide * 0.5)))
            vein(a, long, ox, oy, ((0.05, 0), (0.4, 0), (0.82, 0)))
        else:
            for line in (((0.04, -1), (0.4, -wide * 0.26), (0.86, -wide * 0.24)), ((0.05, 0), (0.42, wide * 0.04), (0.9, wide * 0.10)), ((0.06, 0.4), (0.42, wide * 0.34), (0.84, wide * 0.52)), ((0.08, 1), (0.36, wide * 0.42), (0.62, wide * 0.72)), ((0.42, wide * 0.04), (0.46, wide * 0.20), (0.44, wide * 0.36)), ((0.62, -wide * 0.27), (0.66, -wide * 0.1), (0.64, wide * 0.07)), ((0.70, wide * 0.08), (0.74, wide * 0.28), (0.70, wide * 0.46))):
                vein(a, long, ox, oy, line)


def bee_top(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, pale: bool = False) -> None:
    """A honeybee from above with folded wings, its head up, 84 long and 60 wide; ``pale`` for one that did not come."""
    p = Turned(paper, x, y, k, turn)
    gold, black, fur, wing, eye = ("#E3EDF0", "#A9C2CC", "#C6D8DF", "#EFF7FA", "#A9C2CC") if pale else ("#E8A126", "#2E180C", "#A9702B", "#F3FAFC", "#6A4226")
    for s in (-1, 1):
        for line in (((8, -14), (20, -24), (22, -36)), ((10, -8), (25, -8), (30, -1)), ((8, -2), (20, 9), (22, 25))):
            p.fill(_ribbon([(s * u, v) for u, v in line], lambda t: 3.6 * (1 - 0.4 * t)), black)
        p.fill(_ribbon([(s * 3, -33), (s * 8, -41), (s * 15, -43)], lambda _: 2.2), black)
    half = lambda t: 13.5 * sin(PI * min(1.0, 0.16 + 0.84 * t) ** 0.86) ** 0.75  # noqa: E731
    slab = lambda a, b: [(half(a + (b - a) * i / 6), 2 + 42 * (a + (b - a) * i / 6)) for i in range(7)]  # noqa: E731
    whole = [q for a in range(3) for q in slab(a / 3, (a + 1) / 3)]
    p.fill(whole + [(-u, v) for u, v in whole[::-1]], gold)
    for a in (0.16, 0.36, 0.56, 0.76, 0.93):
        part = slab(a, min(1.0, a + 0.10))
        p.fill(part + [(-u, v) for u, v in part[::-1]], black)
    p.fill([((12.5 + 1.6 * (i % 2)) * cos(PI * i / 14), -9 + (12 + 1.6 * (i % 2)) * sin(PI * i / 14)) for i in range(28)], fur)
    p.fill(_oval(0, -11, 7, 6, 18), mix(fur, "#FFFFFF", 0.25))
    p.fill(_oval(0, -27, 10, 7.5, 22), black)
    for s in (-1, 1):
        p.fill(_oval(s * 7.6, -27, 3.4, 5.6, 14), eye)
    for s in (-1, 1):
        for long, wide, a in ((34, 9, 0.62), (44, 10.5, 0.36)):
            edge = [(long * u, wide * 1.1 * u**0.8 * max(0.0, 1 - u**4) ** 0.5) for u in (sin(PI / 2 * i / 12) for i in range(13))]
            ring = edge + [(u, -v * 0.5) for u, v in edge[::-1]]
            p.fill([(s * (5 + u * sin(a) + v * cos(a)), -8 + u * cos(a) - v * sin(a)) for u, v in ring], wing)
            p.fill(_ribbon([(s * (5 + long * t * sin(a)), -8 + long * t * cos(a)) for t in (0.1, 0.85)], lambda _: 1), "#8DB3C3" if not pale else "#C6D8DF")


def swarm(paper: Print, count: int, here: int, box: Box, *, across: int = 0) -> list[Point]:
    """One bee is one, in staggered rows; the first ``here`` came, the others are pale."""
    if not 1 <= count <= 60 or not 0 <= here <= count:
        raise HoneycombError("蜜蜂放 1–60 只，来了的不能比总数多")
    x, y, w, h = box
    across = across or max(range(1, count + 1), key=lambda n: min(w / (n + 0.5) / 74, h / math.ceil(count / n) / 98))
    rows = math.ceil(count / across)
    k = min(w / (across + 0.5) / 74, h / rows / 98, 2.4)
    if k < 0.42:
        raise HoneycombError("地方太小，蜜蜂看不清；放大一些，或者少放几只")
    spots = [(x + w / 2 + 74 * k * (i % across - (across - 1) / 2 + (0.25 if i // across % 2 else -0.25)), y + h / 2 + 98 * k * (i // across - (rows - 1) / 2)) for i in range(count)]
    for i, (a, b) in enumerate(spots):
        bee_top(paper, a, b, k, turn=0.20 * sin(i * 2.4), pale=i >= here)
    return spots


# ---------------------------------------------------------------- flowers


def leaf(paper: Print, x: float, y: float, k: float = 1.0, turn: float = 0.0) -> None:
    """Three leaflets with a pale chevron on each."""
    for d in (-2.15, 0, 2.15):
        p = Turned(paper, x, y, k, turn + d - PI / 2)
        half = [(46 * u, 19 * sin(PI * u**1.25) ** 0.75) for u in (i / 12 for i in range(12))] + [(46, 0)]
        p.fill(half + [(u, -v) for u, v in half[::-1]], LEAF)
        p.fill(half, LEAF_LO)
        p.fill([(20, 15), (31, 0), (20, -15), (25, -15.5), (37, 0), (25, 15.5)], LEAF_HI)


def bloom(paper: Print, x: float, y: float, k: float = 1.0, *, wilted: bool = False) -> None:
    """The head of a red clover, 92 wide, its stalk leaving at (x, y + 40)."""
    p = Turned(paper, x, y, k)
    tones = ("#8A7F86", "#A39AA0", "#BDB5BA", "#D6D0D3") if wilted else (BERRY_LO, BERRY, BERRY_HI, PETAL)
    p.fill(_oval(0, 14, 27, 16, 30), tones[0])
    for ring, (n, rx, ry, tone) in enumerate(((17, 40, 37, tones[0]), (15, 33, 30, tones[1]), (11, 23, 21, tones[2]), (7, 12, 11, tones[3]))):
        for i in range(n):
            a = PI * 0.82 + PI * 1.36 * i / (n - 1)
            c, s = cos(a), sin(a)
            tip = (rx * c, 6 + ry * s)
            out = lambda along, over: (tip[0] + c * along - s * over, tip[1] + s * along + c * over)  # noqa: B023,E731
            p.fill([(rx * 0.15 * c, 20 - ring * 3), out(-6, 5.2), out(0, 3.6), out(2.6, 0), out(0, -3.6), out(-6, -5.2)], tone)
    p.fill([(-21, 21), (-12, 25), (-7, 19), (0, 25), (7, 19), (12, 25), (21, 21), (12, 34), (4, 40), (-4, 40), (-12, 34)], LEAF_LO)


def clover(paper: Print, x: float, y: float, foot: float, k: float = 1.0, *, bend: float = 0.0, leaves: bool = True, wilted: bool = False) -> None:
    """A red clover standing with its stalk on ``foot``, its bloom at (x, y)."""
    paper.fill(_ribbon(curve([(x + bend, foot), (x + bend * 0.45 - 6 * k, (y + foot) / 2 + 20 * k), (x, y + 36 * k)], 8, False), lambda _: 6 * k), STEM)
    if leaves:
        for s, up in ((-1, 0.40), (1, 0.62)):
            a, b = x + bend * 0.6, foot - (foot - y) * up * 0.6
            tip = (a + s * 44 * k, b - 26 * k)
            paper.fill(_ribbon(curve([(a - 3 * k, b + 16 * k), (a + s * 20 * k, b - 4 * k), tip], 6, False), lambda _: 3.6 * k), STEM)
            leaf(paper, *tip, 0.62 * k, s * 0.35)
    bloom(paper, x, y, k, wilted=wilted)


def track(paper: Print, line: Sequence[Point], *, color: str = WOOD, gap: float = 17.0, size: float = 3.2) -> list[Point]:
    """The way a bee flew, as evenly spaced dots; returns the smooth line."""
    way = curve(list(line), 24, False)
    left = 0.0
    with paper.apart():
        for a, b in zip(way, way[1:]):
            left += math.dist(a, b)
            if left >= gap:
                left -= gap
                paper.fill(_oval(b[0], b[1], size, sides=12), color)
    return way


def beeline(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The steps as clovers in a row, the bee flying from one to the next and landing on the one that matters."""
    if not 2 <= steps <= 6:
        raise HoneycombError("一趟飞 2–6 朵花")
    if focus is not None and not 1 <= focus <= steps:
        raise HoneycombError("停在第几朵，要从 1 数起，不能超过一共几朵")
    x, y, w, h = box
    step, stop = w / steps, focus or steps
    k = min(1.25, step / 150, h / 250)
    if k < 0.52:
        raise HoneycombError("地方太小，花和蜜蜂看不清；放大一些，或者少放几步")
    foot = y + h
    paper.rect(x, foot - 6, w, 6, STEM)
    heads = [(x + step * (i + 0.5), foot - (104 + 16 * (i % 2)) * k) for i in range(steps)]
    line: list[Point] = []
    for i, (a, b) in enumerate(heads[:stop]):
        if i:
            line.append((a - step / 2, min(b, heads[i - 1][1]) - 104 * k))
        line.append((a, b - 46 * k))
    if stop > 1:
        track(paper, line, size=3.2 * k)
    for i, (a, b) in enumerate(heads, 1):
        clover(paper, a, b, foot - 4, k, bend=(-10 if i % 2 else 10) * k, leaves=step > 130 * k, wilted=i > stop)
    a, b = heads[stop - 1]
    bee(paper, a + 6 * k, b - 72 * k, 0.92 * k, fly=False)
    return heads


# ---------------------------------------------------------------- honey


def drip(paper: Print, x: float, y: float, long: float, k: float = 1.0) -> None:
    """Honey running over an edge at (x, y) and hanging straight down, ``long`` in all."""
    if long < 60 * k:
        raise HoneycombError("这滴蜜太短，挂不出一滴；放长一些")
    side = [(12, -4), (8, 14), (5.5, 34), (3.6, long / k - 40), (6, long / k - 28), (10.5, long / k - 15), (10, long / k - 5), (5.5, long / k - 1), (0, long / k)]
    p = Turned(paper, x, y, k)
    right = curve(side, 6, False)
    p.fill(right + [(-u, v) for u, v in right[::-1]], HONEY)
    low = right[9:]
    p.fill(low + [(u * min(1, 0.25 + max(0, 1 - i / 14)), v) for i, (u, v) in enumerate(low)][::-1], HONEY_LO)
    p.fill(_oval(-4.5, long / k - 15, 2.4, 5, 14), HONEY_HI)


def jar(paper: Print, x: float, y: float, w: float, h: float, level: float, *, lid: str = WOOD) -> float:
    """A glass jar standing on y with its middle at x; ``h`` is the room for honey and ``level`` (0-1) how much of it is full.
    Returns the height of the honey's surface."""
    if not 0 <= level <= 1:
        raise HoneycombError("蜜面要在 0 和 1 之间：0 是空罐，1 是装满")
    wall, k = max(4.0, w * 0.045), w / 150
    shoulder, neck = h * 0.05 + 16 * k, w * 0.40
    top, inner = y - wall - h, w / 2 - wall
    corner = min(16 * k, h * 0.12)
    turn = lambda half, foot, r: [(half, foot - r), (half - r * 0.3, foot - r * 0.3), (half - r, foot)]  # noqa: E731
    shell = [(neck, top - shoulder - 6 * k), (neck, top - shoulder), (w / 2 - 4 * k, top - shoulder * 0.45), (w / 2, top), *turn(w / 2, y, corner + wall)]
    paper.fill([(x + u, v) for u, v in shell] + [(x - u, v) for u, v in shell[::-1]], "#93B9C8")
    body = [(neck - wall, top - shoulder - 6 * k), (neck - wall, top - shoulder + 2 * k), (inner - 4 * k, top - shoulder * 0.40), (inner, top), *turn(inner, y - wall, corner)]
    paper.fill([(x + u, v) for u, v in body] + [(x - u, v) for u, v in body[::-1]], "#EDF6F9")
    face = y - wall - h * level
    if level > 0:
        r = min(corner, h * level)
        low = turn(inner, y - wall, r)
        paper.fill([(x + inner, face), *((x + u, v) for u, v in low), *((x - u, v) for u, v in low[::-1]), (x - inner, face)], HONEY)
        shade = [(inner, face), *low]
        paper.fill([(x + u, v) for u, v in shade] + [(x + inner * 0.62, y - wall), (x + inner * 0.62, face)], HONEY_LO)
        paper.rect(x - inner, face, inner * 2, min(5 * k, h * level), HONEY_HI)
        if h * level > 60 * k:
            for u, v, a in ((-0.30, 0.42, 4), (0.10, 0.70, 3), (0.28, 0.30, 5), (-0.05, 0.22, 3)):
                paper.fill(_oval(x + inner * u, y - wall - h * level * v, a * k, sides=14), HONEY_HI)
    paper.fill(_soft(_rect(x - inner + 8 * k, top + 6 * k, 9 * k, h - 24 * k), 0.12), "#FFFFFF")
    lip = top - shoulder - 6 * k
    paper.fill(_soft(_rect(x - neck - 8 * k, lip - 24 * k, neck * 2 + 16 * k, 27 * k), 0.12), lid)
    paper.rect(x - neck - 8 * k, lip - 5 * k, neck * 2 + 16 * k, 5 * k, mix(lid, INK, 0.35))
    paper.rect(x - neck - 2 * k, lip - 20 * k, neck * 2 + 4 * k, 3.4 * k, mix(lid, "#FFFFFF", 0.30))
    return face


def jars(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, full: float | None = None) -> list[Point]:
    """Jars of one size on a shelf; the honey stands as high as the number, ``full`` is a jar filled to the shoulder.
    Returns the top middle of every lid."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise HoneycombError("要 2–7 罐蜜，数都要大于 0")
    full = max(values) if full is None else full
    if full < max(values):
        raise HoneycombError("装满是多少，不能比最大的数还小")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.74, 190.0, h * 0.62)
    if wide < 46:
        raise HoneycombError("地方太小，蜜罐看不清；放大一些，或者少放几罐")
    k = wide / 150
    plank = 14.0
    room = (h - plank - max(4.0, wide * 0.045) - 46 * k) / 1.05  # what is left under the shoulder and the lid
    if room * min(values) / full < 7:
        raise HoneycombError("最少的一罐只剩一层底，看不出来；换一种画法")
    out = []
    for i, v in enumerate(values, 1):
        mid = x + step * (i - 0.5)
        jar(paper, mid, y + h - plank, wide, room, v / full, lid=BERRY if i == focus else WOOD)
        out.append((mid, y))
    paper.rect(x, y + h - plank, w, plank, WOOD)
    paper.rect(x, y + h - plank, w, 4, WOOD_HI)
    paper.rect(x, y + h - 3, w, 3, WOOD_LO)
    return out


def dipper(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, long: float = 420.0) -> Point:
    """A wooden honey dipper, its head hanging at (x, y) and its handle going up; returns the lowest point of the honey on it."""
    p = Turned(paper, x, y, k, turn)
    p.fill([(-9, -60), (9, -60), (13, -long), (-13, -long)], WOOD_HI)
    p.fill([(2, -60), (9, -60), (13, -long), (4, -long)], WOOD)
    p.fill(_oval(0, -long, 17, 13, 30), WOOD_HI)
    p.fill(_oval(5, -long + 2, 10, 9, 24), WOOD)
    half = lambda v: 47 * max(0.0, 1 - (v / 78) ** 2) ** 0.5  # noqa: E731
    p.fill([(-12, -70), (12, -70), (12, 66), (-12, 66)], WOOD_LO)
    for i in range(7):
        v = -57 + i * 19
        a, b = half(v - 5.5), half(v + 5.5)
        p.fill(_soft([(-a, v - 5.5), (a, v - 5.5), (b, v + 5.5), (-b, v + 5.5)], 0.10), WOOD_HI)
        p.fill([(a * 0.35, v - 5.5), (a * 0.96, v - 5.5), (b * 0.96, v + 5.5), (b * 0.35, v + 5.5)], WOOD)
    coat = curve([(-46, 2), (-30, 10), (-12, 2), (8, 14), (28, 4), (47, 8), (44, 34), (32, 58), (12, 78), (0, 84), (-14, 78), (-34, 56), (-45, 32)], 7)
    p.fill(coat, HONEY)
    p.fill(curve([(47, 8), (44, 34), (32, 58), (12, 78), (4, 82), (20, 50), (30, 24)], 7), HONEY_LO)
    p.fill(_ribbon(curve([(-35, 18), (-32, 36), (-20, 56)], 8, False), lambda s: 1 + 7 * sin(PI * s)), HONEY_HI)
    return p.at(0, 80)


# ---------------------------------------------------------------- tools of the honey house


def knife(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0) -> None:
    """An uncapping knife, 330 long, the tip of its blade at (x, y) and its handle to the right."""
    p = Turned(paper, x, y, k, turn)
    p.fill([(0, 0), (16, -15), (206, -15), (206, 13), (12, 13)], STEEL_HI)
    p.fill([(0, 0), (12, 13), (206, 13), (206, 5), (8, 5)], STEEL)
    p.fill(_ribbon([(206, -8), (228, -8), (228, -26), (244, -26)], lambda _: 8), STEEL_LO)
    p.fill(_soft(_rect(238, -40, 96, 27), 0.16, 4), WOOD_HI)
    p.fill(_soft(_rect(238, -27, 96, 14), 0.2, 4), WOOD)
    for u in (262, 310):
        p.fill(_oval(u, -28, 3.6, sides=14), STEEL_HI)


def extractor(paper: Print, x: float, y: float, k: float = 1.0) -> Point:
    """A honey extractor standing on y, 190 wide and 290 high, its crank on top; returns the lip of its gate."""
    p = Turned(paper, x, y, k)
    for a in (-78, 62):
        p.fill([(a, -60), (a + 16, -60), (a + 22 * (1 if a > 0 else 0) + (0 if a > 0 else -6), 0), (a + (8 if a > 0 else -20), 0)], STEEL_LO)
    p.fill([(-92, -236), (92, -236), (92, -50), (-92, -50)], STEEL)
    p.fill(_oval(0, -50, 92, 16, 48), STEEL)
    p.fill([(48, -236), (92, -236), (92, -50), (70, -40), (48, -36)], STEEL_LO)
    p.rect(-74, -232, 22, 186, STEEL_HI)
    p.fill(_oval(0, -236, 92, 20, 60), STEEL_HI)
    p.fill(_oval(0, -234, 82, 15, 60), "#3E4E57")
    for a, w in ((-58, 26), (-14, 28), (32, 26)):  # frames standing in the basket
        p.fill([(a, -238), (a + w, -238), (a + w, -224), (a, -224)], WOOD)
        p.fill([(a + 4, -234), (a + w - 4, -234), (a + w - 4, -223), (a + 4, -223)], HONEY)
    for v in (-190, -92):
        p.fill([(-93, v), (93, v), (93, v + 9), (-93, v + 9)], STEEL_LO)
        p.fill([(-93, v), (93, v), (93, v + 3), (-93, v + 3)], STEEL_HI)
    p.fill([(-98, -262), (98, -262), (98, -250), (-98, -250)], STEEL_LO)  # the bar over the drum
    for a in (-98, 88):
        p.rect(a, -262, 10, 34, STEEL_LO)
    p.rect(-6, -276, 12, 44, STEEL_LO)
    p.fill(_ribbon([(0, -274), (58, -274), (58, -296)], lambda _: 8), STEEL_LO)
    p.fill(_soft(_rect(49, -322, 18, 32), 0.2, 4), BERRY)
    p.rect(88, -74, 30, 20, STEEL_LO)  # the gate
    p.rect(106, -82, 14, 34, STEEL)
    p.fill(_ribbon([(113, -82), (113, -100)], lambda _: 5), STEEL_LO)
    p.fill(_oval(113, -103, 8, 5, 18), BERRY)
    return p.at(113, -48)


