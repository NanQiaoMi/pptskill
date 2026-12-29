"""A mechanical movement with its back off: wheels, plates, jewels and blued screws.

Teeth carry the numbers. Wheels that touch share one module, so a wheel is as large as its number of teeth, and the
second wheel is turned until its gap meets the first one's tooth. ``train`` finds whole teeth for the turns it is given.
Light comes from the upper left everywhere. A colour may carry an alpha (``#RRGGBBAA``); only cast shadows use that.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from cyanotype_shapes import Print, _ribbon, curve, mix, path
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Metal = tuple[str, str, str, str]  # lit edge, face, dark face, side
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, NIGHT, INK, WHITE, RUBY, GLOW = "#E3E7EA", "#18202C", "#18202C", "#F0F2F3", "#AE1838", "#F2647C"
BRASS: Metal = ("#F3D995", "#D6AC55", "#B98B38", "#7A561C")
STEEL: Metal = ("#F4F7F8", "#CDD5DA", "#A7B3BB", "#5F6C77")
BAR: Metal = ("#C3CCD3", "#9AA7B1", "#8895A1", "#5F6C77")
SLATE: Metal = ("#93A1AE", "#637281", "#4F5D6B", "#2A333E")
BLUED: Metal = ("#6FA0DC", "#2B5FA8", "#1B3F78", "#0F2447")
GEM: Metal = ("#F28A9B", "#C2203F", "#7D0F28", "#5C0A1D")
CAST, SLOT = "#0A0F1758", "#0A1526"
LIGHT = -2.25  # where the light comes from
PAGE: Box = (0, 0, 1280, 720)


class MovementError(ValueError):
    """The movement cannot be built like this; the message says what to change."""


def _signed(points: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) / 2


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def at(x: float, y: float, r: float, turn: float) -> Point:
    return x + r * cos(turn), y + r * sin(turn)


def circle(x: float, y: float, r: float, sides: int = 0) -> list[Point]:
    n = sides or max(14, min(120, int(r * 0.9) + 12))
    return [at(x, y, r, 2 * PI * i / n) for i in range(n)]


def sector(x: float, y: float, outer: float, inner: float, a: float, b: float) -> list[Point]:
    """A piece of a ring from direction ``a`` to ``b``."""
    n = max(2, int(abs(b - a) * outer / 10) + 1)
    far = [at(x, y, outer, a + (b - a) * i / n) for i in range(n + 1)]
    return far + ([(x, y)] if inner <= 0 else [at(x, y, inner, b - (b - a) * i / n) for i in range(n + 1)])


def _move(points: Sequence[Point], dx: float, dy: float) -> list[Point]:
    return [(x + dx, y + dy) for x, y in points]


class Tray(Print):
    """Parts laid out by height. Everything of one rank and colour becomes one shape, holes included.

    ``fine=False`` leaves out the second fan of light, bright groove lines and dark edges: fewer shapes for a diagram.
    """

    def __init__(self, box: Box = PAGE, *, fine: bool = True) -> None:
        super().__init__()
        self.fine = fine
        self.window = _rect(*box)
        self._ranks: dict[tuple[int, str], list[list[Point]]] = {}

    def add(self, rank: int, color: str, shapes: Sequence[Sequence[Point]], holes: Sequence[Sequence[Point]] = ()) -> None:
        bin_ = self._ranks.setdefault((rank, color), [])
        for group, way in ((shapes, 1), (holes, -1)):
            for shape in group:
                cut = overlap(list(shape), self.window)
                if len(cut) > 2:
                    bin_.append(cut if _signed(cut) * way >= 0 else cut[::-1])

    def settle(self) -> None:
        """Whatever comes next lies on top of all that is here."""
        self.layers += [(color, shapes) for (_, color), shapes in sorted(self._ranks.items(), key=lambda q: q[0][0]) if shapes]
        self._ranks = {}

    def paths(self) -> list[str]:
        self.settle()
        out = []
        for color, shapes in self.layers:
            veil = f' fill-opacity="{int(color[7:9], 16) / 255:.2f}"' if len(color) == 9 else ""
            out.append(f'<path d="{"".join(path(p) for p in shapes)}" fill="{color[:7]}"{veil}/>')
        return out


# ---------------------------------------------------------------- metal: ranks 0 shadow, 1 side, 2 face, 3-5 sheen, 6-7 grooves, 8 spokes, 9-11 edges


def sheen(tray: Tray, x: float, y: float, outer: float, inner: float, metal: Metal, rank: int = 3, *, dark: bool = False, turn: float = -0.75, wide: float = 0.62) -> None:
    """A turned face: two opposite fans of light, narrower and brighter step by step."""
    base = metal[2] if dark else metal[1]
    tray.add(rank, base, [circle(x, y, outer)], [circle(x, y, inner)] if inner > 0 else [])
    for i in (1, 2) if tray.fine else (1,):
        half = wide * (1.3 - 0.5 * i)
        tray.add(rank + i, mix(base, metal[0], 0.30 * i), [sector(x, y, outer, inner, turn + s - half, turn + s + half) for s in (0, PI)])


def groove(tray: Tray, x: float, y: float, r: float, metal: Metal, rank: int = 6, wide: float = 1.3) -> None:
    tray.add(rank, metal[3], [circle(x, y, r + wide / 2)], [circle(x, y, r - wide / 2)])
    if tray.fine:
        tray.add(rank, metal[0], [circle(x, y, r + wide * 1.4)], [circle(x, y, r + wide / 2)])


def bevel(tray: Tray, outline: Sequence[Point], wide: float, metal: Metal, rank: int = 9, *, hole: bool = False) -> None:
    """A polished edge: every stretch is light or dark as it faces the light or turns away."""
    p = list(outline) if _signed(outline) >= 0 else list(outline)[::-1]
    n, s = len(p), -1 if hole else 1
    normals = []
    for i in range(n):
        (a, b), (c, d) = p[i - 1], p[(i + 1) % n]
        long = math.hypot(c - a, d - b) or 1
        normals.append(((d - b) / long, -(c - a) / long))
    inner = [(x - u * wide * s, y - v * wide * s) for (x, y), (u, v) in zip(p, normals)]
    tone = []
    for i in range(n):
        u, v = normals[i][0] + normals[(i + 1) % n][0], normals[i][1] + normals[(i + 1) % n][1]
        facing = (u * cos(LIGHT) + v * sin(LIGHT)) * s / 2
        tone.append(0 if facing > 0.35 else 3 if facing < -0.35 else 1)
    start, i = next((k for k in range(n) if tone[k] != tone[k - 1]), 0), 0
    while i < n:
        j = i
        while j < n and tone[(start + j) % n] == tone[(start + i) % n]:
            j += 1
        run = [(start + k) % n for k in range(i, j + 1)]
        if tone[run[0]] == 0 or tray.fine and tone[run[0]] == 3:
            tray.add(rank, metal[tone[run[0]]], [[p[k] for k in run] + [inner[k] for k in reversed(run)]])
        i = j


# ---------------------------------------------------------------- teeth


WHEEL_TOOTH = ((-0.31, -1.2), (-0.23, 0.0), (-0.185, 0.5), (-0.095, 0.95), (0.095, 0.95), (0.185, 0.5), (0.23, 0.0), (0.31, -1.2))
LEAF = ((-0.23, -1.3), (-0.21, 0.0), (-0.16, 0.5), (-0.06, 0.88), (0.06, 0.88), (0.16, 0.5), (0.21, 0.0), (0.23, -1.3))


def teeth(x: float, y: float, count: int, module: float, turn: float = 0.0, *, pinion: bool = False, missing: Sequence[int] = ()) -> list[Point]:
    """The outline of a wheel. Its pitch radius is ``module * count / 2``; ``turn`` is where the first tooth points."""
    if isinstance(count, bool) or not isinstance(count, int) or count < 6:
        raise MovementError("齿数要是不小于 6 的整数")
    r, step, gone = module * count / 2, 2 * PI / count, set(missing)
    out = []
    for i in range(count):
        shape = ((-0.31, -1.2), (0.0, -1.2), (0.31, -1.2)) if i in gone else LEAF if pinion else WHEEL_TOOTH
        out += [at(x, y, r + k * module, turn + step * (i + u)) for u, k in shape]
    return out


def facing(toward: float, count: int, turn: float, other: int) -> float:
    """How far the next wheel is turned, so that its gap meets the tooth of this one in direction ``toward``."""
    part = ((toward - turn) * count / (2 * PI)) % 1
    return toward + PI - (0.5 - part) * 2 * PI / other


def beside(center: Point, count: int, toward: float, other: int, module: float) -> Point:
    """Where the next wheel stands, so that both pitch circles touch."""
    return at(*center, module * (count + other) / 2, toward)


def _openings(x: float, y: float, outer: float, inner: float, spokes: int, turn: float, wide: float) -> list[list[Point]]:
    """The gaps between straight spokes, with rounded corners."""
    out, step = [], 2 * PI / spokes
    c = min(9.0, (outer - inner) * 0.16)
    a, b = math.asin(min(0.9, wide / 2 / outer)), math.asin(min(0.9, wide / 2 / inner))
    side = math.asin(min(0.9, wide / 2 / (inner + c)))
    e, f = c / outer, c / inner * 0.8
    bends = max(5, int(outer * step / 14))
    for i in range(spokes):
        t = turn + step * i
        far0, far1, near0, near1 = t + a, t + step - a, t + b, t + step - b
        shape = [at(x, y, outer, far0 + e + (far1 - far0 - 2 * e) * j / bends) for j in range(bends + 1)] + [at(x, y, outer - c * 0.3, far1 - e * 0.3), at(x, y, outer - c, far1)]
        if near1 - near0 > 2.2 * f:
            shape += [at(x, y, inner + c, t + step - side), *(at(x, y, inner, near1 - f - (near1 - near0 - 2 * f) * j / 4) for j in range(5)), at(x, y, inner + c, t + side)]
        else:
            shape.append(at(x, y, inner, t + step / 2))
        out.append([*shape, at(x, y, outer - c, far0), at(x, y, outer - c * 0.3, far0 + e * 0.3)])
    return out


def wheel(
    tray: Tray, x: float, y: float, count: int, module: float, turn: float = 0.0, metal: Metal = BRASS, *,
    spokes: int = 5, lean: float = 0.3, rim: float = 0.80, hub: float = 0.2, wide: float = 0, drop: Point = (7, 10), missing: Sequence[int] = (), marks: int = 0,
) -> None:
    """A wheel on its spokes; ``spokes=0`` is a full disc. ``marks=10`` puts a dot at every tenth tooth."""
    r = module * count / 2
    edge = teeth(x, y, count, module, turn, missing=missing)
    wide, near, far, track = wide or max(6.0, r * 0.085), max(r * hub, 9.0), r * rim, r - module * 1.6
    gaps = _openings(x, y, far, near, spokes, lean, wide) if spokes else []
    if drop != (0, 0):
        tray.add(0, CAST, [_move(edge, *drop)], [_move(g, *drop) for g in gaps])
    tray.add(1, metal[3], [_move(edge, 1.2, 3.0)], [_move(g, 1.2, 3.0) for g in gaps])
    tray.add(2, mix(metal[1], metal[2], 0.55), [edge], gaps)
    sheen(tray, x, y, track, far + 2 if spokes else near, metal)
    groove(tray, x, y, track, metal, wide=1.1)
    if spokes:
        tray.add(8, metal[1], [_ribbon([at(x, y, near - 2, lean + 2 * PI * i / spokes), at(x, y, far + 3, lean + 2 * PI * i / spokes)], wide - 3.4) for i in range(spokes)])
        for g in gaps:
            bevel(tray, g, 1.8, metal, hole=True)
        tray.add(10, metal[1], [circle(x, y, near - 1.5)])
    if marks:
        tray.add(11, metal[3], [circle(*at(x, y, (track + far) / 2, turn + 2 * PI * i / count), 3.4, 12) for i in range(0, count, marks)])


def pinion(tray: Tray, x: float, y: float, count: int, module: float, turn: float, metal: Metal = STEEL, drop: Point = (4, 6), rank: int = 12) -> None:
    """The small wheel on the same shaft: few, long teeth."""
    edge = teeth(x, y, count, module, turn, pinion=True)
    tray.add(rank, CAST, [_move(edge, *drop)])
    tray.add(rank + 1, metal[3], [_move(edge, 0.8, 2.4)])
    tray.add(rank + 2, metal[1], [edge])
    if tray.fine:
        bevel(tray, edge, 1.1, metal, rank + 3)
        sheen(tray, x, y, module * (count / 2 - 1.3), 0, metal, rank + 4, dark=True)


def pivot(tray: Tray, x: float, y: float, r: float = 7, rank: int = 20) -> None:
    tray.add(rank, STEEL[3], [circle(x, y, r + 0.8, 20)])
    tray.add(rank + 1, STEEL[1], [circle(x, y, r - 0.8, 20)])
    tray.add(rank + 2, STEEL[0], [circle(x - r * 0.22, y - r * 0.25, r * 0.42, 12)])


def jewel(tray: Tray, x: float, y: float, r: float = 15, rank: int = 20) -> None:
    """A ruby bearing in its gold setting."""
    sheen(tray, x, y, r * 1.45, 0, BRASS, rank, dark=True)
    groove(tray, x, y, r * 1.45, BRASS, rank + 3, max(0.8, r * 0.06))
    tray.add(rank + 4, GEM[2], [circle(x, y, r)])
    tray.add(rank + 5, GEM[1], [circle(x, y, r * 0.90)])
    tray.add(rank + 6, GEM[0], [sector(x, y, r * 0.80, r * 0.60, LIGHT - 0.7, LIGHT + 0.7)])
    tray.add(rank + 6, GEM[3], [circle(x, y, r * 0.42)])
    tray.add(rank + 7, STEEL[1], [circle(x, y, r * 0.25, 14)])


def hole(tray: Tray, x: float, y: float, r: float, rank: int = 20) -> None:
    """A seat for a screw head of radius ``r`` with nothing in it; the thread goes on below."""
    tray.add(rank, STEEL[3], [circle(x, y, r * 1.22)])
    tray.add(rank + 1, STEEL[0], [sector(x, y, r * 1.22, r * 1.05, LIGHT + PI - 1.2, LIGHT + PI + 1.2)])
    tray.add(rank + 2, "#1B2430", [circle(x, y, r)])
    tray.add(rank + 3, "#3B4856", [circle(x + r * 0.07, y + r * 0.09, r * 0.88)])
    tray.add(rank + 4, "#0B1017", [circle(x, y, r * 0.46)])


def screw(tray: Tray, x: float, y: float, r: float = 13, turn: float = 0.6, rank: int = 20) -> None:
    """A blued screw driven home; ``turn`` is the direction of its slot."""
    tray.add(rank, STEEL[3], [circle(x, y, r * 1.22)])
    tray.add(rank + 1, STEEL[0], [sector(x, y, r * 1.22, r * 1.05, LIGHT + PI - 1.2, LIGHT + PI + 1.2)])
    sheen(tray, x, y, r, 0, BLUED, rank + 2, dark=True, turn=turn + 0.9, wide=0.5)
    tray.add(rank + 5, SLOT, [_ribbon([at(x, y, r - 0.4, turn + PI), at(x, y, r - 0.4, turn)], r * 0.26)])
    tray.add(rank + 6, BLUED[0], [_ribbon([at(x + 0.3, y + r * 0.14, r * 0.92, turn + PI), at(x + 0.3, y + r * 0.14, r * 0.92, turn)], max(0.8, r * 0.05))])


def loose_screw(tray: Tray, x: float, y: float, size: float, turn: float = 0.0, rank: int = 0) -> None:
    """The same screw lying on its side: a round head of radius ``size`` with one slot, at (x, y); the thread runs towards ``turn``."""
    c, s = cos(turn), sin(turn)
    put = lambda q: [(x + (a * c - b * s) * size, y + (a * s + b * c) * size) for a, b in q]  # noqa: E731
    flat, deep, long = 0.34, 0.78, 3.0  # how round the face looks from here, how thick the head is, where the thread ends
    rim = lambda a, b0, b1, r=1.0, n=10: [(a + flat * r * cos(t), r * sin(t)) for t in (math.asin(b0 / r) + (math.asin(b1 / r) - math.asin(b0 / r)) * i / n for i in range(n + 1))]  # noqa: E731
    tube = lambda a0, a1, b0, b1, r=1.0: rim(a0, b0, b1, r) + rim(a1, b1, b0, r)  # noqa: E731
    face = lambda k: [(flat * k * cos(2 * PI * i / 32), k * sin(2 * PI * i / 32)) for i in range(32)]  # noqa: E731
    thin, step = 0.44, 0.24
    turns = [deep + 0.10 + step * i for i in range(int((long - deep - 0.10) / step))]
    head, shaft = [*face(1.0)[8:25], *rim(deep, -1, 1)], tube(deep, long, -thin, thin, thin)
    for q in (shaft, head):
        tray.add(rank, CAST, [_move(put(q), 0.28 * size, 0.46 * size)])
    lit = -1 if c >= 0 else 1  # the side that looks up
    tray.add(rank + 1, BLUED[2], [put(shaft)])
    tray.add(rank + 2, BLUED[1], [put(tube(deep, long, *sorted((lit * thin, lit * -0.02)), thin))])
    tray.add(rank + 3, BLUED[0], [put(tube(deep, long, *sorted((lit * 0.31, lit * 0.20)), thin))])
    tray.add(rank + 4, SLOT, [put(tube(a, a + 0.07, -thin, thin, thin)) for a in turns])
    tray.add(rank + 5, BLUED[2], [put(head)])
    tray.add(rank + 6, BLUED[1], [put(tube(0, deep, *sorted((lit * 1.0, lit * 0.10))))])
    tray.add(rank + 7, BLUED[0], [put(tube(0, deep, *sorted((lit * 0.74, lit * 0.48))))])
    tray.add(rank + 8, BLUED[0], [put(face(1.0))])
    tray.add(rank + 9, "#3468AE", [put(face(0.90))])
    tray.add(rank + 10, SLOT, [put([(flat * k * cos(t), k * sin(t)) for k, t in ((0.90, 0.62), (0.90, 0.92), (0.90, 0.62 + PI), (0.90, 0.92 + PI))])])


# ---------------------------------------------------------------- plates


def finger(points: Sequence[tuple[float, float, float]]) -> list[Point]:
    """The outline of a slim bridge along (x, y, width) with round ends."""
    line = curve([(x, y) for x, y, _ in points], 10, False)
    wide = [w for w, _ in curve([(w, 0) for *_, w in points], 10, False)]
    left, right = [], []
    for i, (x, y) in enumerate(line):
        (a, b), (c, d) = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        t = math.atan2(d - b, c - a)
        left.append(at(x, y, wide[i] / 2, t + PI / 2))
        right.append(at(x, y, wide[i] / 2, t - PI / 2))
    first, last = math.atan2(line[1][1] - line[0][1], line[1][0] - line[0][0]), math.atan2(line[-1][1] - line[-2][1], line[-1][0] - line[-2][0])
    ends = [at(*line[-1], wide[-1] / 2, last + PI / 2 - PI * i / 14) for i in range(1, 14)], [at(*line[0], wide[0] / 2, first - PI / 2 - PI * i / 14) for i in range(1, 14)]
    return [*left, *ends[0], *right[::-1], *ends[1]]


def plate(tray: Tray, outline: Sequence[Point], metal: Metal = STEEL, *, lean: float = 0.95, stripe: float = 38, drop: Point = (9, 13), edge: float = 4) -> None:
    """A bridge: cast shadow, side, broad stripes all in one direction, polished edge. Settles what lies below."""
    tray.settle()
    shape = overlap(list(outline) if _signed(outline) >= 0 else list(outline)[::-1], tray.window)
    if len(shape) < 3:
        return
    if drop != (0, 0):
        tray.add(0, CAST, [_move(outline, *drop)])
    tray.add(1, metal[3], [_move(outline, 1.6, 4.5)])
    tray.add(2, metal[1], [shape])
    c, s = cos(lean), sin(lean)
    across = [x * c + y * s for x, y in shape]
    for i in range(math.floor(min(across) / stripe), math.ceil(max(across) / stripe)):
        for color, a, b in ((mix(metal[1], metal[2], 0.62), 0, 0.34), (mix(metal[1], metal[2], 0.30), 0.34, 0.62), (metal[0], 0.94, 1))[: 3 if tray.fine else 1]:
            strip = [((i + u) * stripe * c - v * s, (i + u) * stripe * s + v * c) for u, v in ((a, -3000), (b, -3000), (b, 3000), (a, 3000))]
            tray.add(3, color, [q for q in [overlap(shape, strip)] if len(q) > 2])
    bevel(tray, outline, edge, metal, 4)
    tray.settle()


def pearls(tray: Tray, box: Box, inside: Callable[[float, float], bool], light: str, line: str, size: float = 46) -> None:
    """The ground of the main plate: small turned spots, each laid over the last."""
    x, y, w, h = box
    r, fans, rims = size * 0.6, [], []
    for i in range(int(h / (size * 0.86)) + 1):
        for j in range(int(w / size) + 2):
            a, b = x + j * size + (size / 2 if i % 2 else 0), y + i * size * 0.86
            if inside(a, b):
                rims.append(_ribbon([at(a, b, r, 0.5 + 2.2 * k / 6) for k in range(7)], 1.4))
                fans += [[(a, b), at(a, b, r * 0.82, s - 1.17), at(a, b, r * 0.82, s - 0.33)] for s in (0, PI)]
    tray.add(0, light, fans)
    tray.add(1, line, rims)
    tray.settle()


# ---------------------------------------------------------------- what swings


def hairspring(tray: Tray, x: float, y: float, inner: float, step: float, coils: float, wide: float, rank: int = 14, drop: Point = (5, 8), turn: float = 2.2) -> Point:
    """The blued spiral; the distance from coil to coil is always ``step``. Gives where its outer end is."""
    each = 40 if inner + step * coils < 150 else 96
    n = int(coils * each)
    line = [at(x, y, inner + step * i / each, turn + 2 * PI * i / each) for i in range(n + 1)]
    for a in range(0, n, each):
        part = line[a : a + each + 1]
        tray.add(rank, "#0A0F1740", [_ribbon(_move(part, *drop), wide)])
        tray.add(rank + 1, BLUED[1], [_ribbon(part, wide)])
        if wide >= 6:
            tray.add(rank + 2, BLUED[0], [_ribbon([at(x, y, math.dist((x, y), q) - wide * 0.28, math.atan2(q[1] - y, q[0] - x)) for q in part], wide * 0.22)])
    return line[-1]


def balance(tray: Tray, x: float, y: float, r: float, lean: float = 0.5, *, spring: bool = True, drop: Point = (14, 20)) -> Point:
    """The balance: a heavy brass rim with weights, three spokes and its spring."""
    tray.settle()
    weights = []
    for i in range(18):
        t = lean + PI / 18 + 2 * PI * i / 18
        weights.append([(x + u * cos(t) - v * sin(t), y + u * sin(t) + v * cos(t)) for u, v in ((r - 2, -r * 0.037), (r * 1.07, -r * 0.037), (r * 1.07, r * 0.037), (r - 2, r * 0.037))])
    ring, gaps = circle(x, y, r, 110), _openings(x, y, r * 0.88, r * 0.16, 3, lean, r * 0.115)
    tray.add(0, CAST, [_move(q, *drop) for q in (ring, *weights)], [_move(g, *drop) for g in gaps])
    tray.add(1, BRASS[3], [_move(q, 1.2, 3.4) for q in (ring, *weights)], [_move(g, 1.2, 3.4) for g in gaps])
    tray.add(2, BRASS[1], [ring, *weights], gaps)
    sheen(tray, x, y, r - 2, r * 0.895, BRASS, 3, dark=True)
    groove(tray, x, y, r * 0.945, BRASS, wide=1.1)
    bevel(tray, ring, 1.8, BRASS)
    for g in gaps:
        bevel(tray, g, 2, BRASS, hole=True)
    end = hairspring(tray, x, y, r * 0.12, r * 0.0385, 12, max(2.0, r * 0.0165)) if spring else (x, y)
    tray.settle()
    return end


def escape(tray: Tray, x: float, y: float, r: float, turn: float = 0.1, metal: Metal = STEEL, count: int = 15, drop: Point = (5, 8)) -> None:
    """The escape wheel: hooked teeth that all lean one way."""
    edge, step = [], 2 * PI / count
    for i in range(count):
        edge += [at(x, y, r * k, turn + step * (i + u)) for u, k in ((-0.30, 0.76), (-0.06, 0.80), (0.20, 1), (0.30, 1), (0.24, 0.80), (0.40, 0.76))]
    gaps = _openings(x, y, r * 0.62, r * 0.27, 4, turn, r * 0.13)
    tray.add(0, CAST, [_move(edge, *drop)], [_move(g, *drop) for g in gaps])
    tray.add(1, metal[3], [_move(edge, 1, 2.6)], [_move(g, 1, 2.6) for g in gaps])
    tray.add(2, metal[1], [edge], gaps)
    sheen(tray, x, y, r * 0.74, r * 0.64, metal)
    bevel(tray, edge, 1.3, metal)
    for g in gaps:
        bevel(tray, g, 1.3, metal, hole=True)


def fork(tray: Tray, wheel_at: Point, r: float, toward: Point) -> None:
    """The pallet fork between the escape wheel (radius ``r``) and the balance; its two stones touch the teeth."""
    x, y = wheel_at
    way = math.atan2(toward[1] - y, toward[0] - x)
    f = at(x, y, r * 1.53, way)
    arms = [_ribbon(curve([f, at(x, y, r * 1.6, way + s * 0.36), at(x, y, r * 1.4, way + s * 0.62), at(x, y, r * 1.15, way + s * 0.66)], 7, False), lambda u: r * (0.23 - 0.05 * u)) for s in (1, -1)]
    parts = [*arms, _ribbon([f, at(x, y, r * 2.9, way)], lambda u: r * (0.23 - 0.10 * u)), circle(*f, r * 0.21)]
    tray.add(0, CAST, [_move(q, 4, 7) for q in parts])
    tray.add(1, STEEL[3], [_move(q, 1, 2.8) for q in parts])
    tray.add(2, STEEL[1], parts)
    for s in (1, -1):
        e, g = at(x, y, r * 1.17, way + s * 0.66), way + s * 0.66 + PI
        for rank, color, a, b, w in ((3, GEM[2], -0.09, 0.23, 0.16), (4, GEM[1], -0.06, 0.21, 0.11)):
            tray.add(rank, color, [_ribbon([at(*e, r * a, g), at(*e, r * b, g)], r * w)])
    pivot(tray, *f, r * 0.12, 5)


# ---------------------------------------------------------------- the front


def dial(tray: Tray, x: float, y: float, r: float, *, ticks: int = 60, heavy: int = 5, face: Metal = STEEL, ink: str = INK, case: Metal = STEEL, bars: bool = True) -> None:
    """The front: case, turned face, a tick for each of ``ticks`` and a long bar for every ``heavy``-th."""
    tray.add(0, CAST, [_move(circle(x, y, r * 1.08), 10, 16)])
    tray.add(1, case[3], [circle(x, y, r * 1.085, 120)])
    sheen(tray, x, y, r * 1.075, r * 1.0, case, 2, dark=True, turn=LIGHT)
    groove(tray, x, y, r * 1.0, case, 5, 2)
    tray.add(6, mix(face[1], face[0], 0.55), [circle(x, y, r * 0.99, 120)])
    for i in (1, 2):
        half = 0.62 * (1.3 - 0.5 * i)
        tray.add(6 + i, mix(face[1], face[0], 0.55 + 0.22 * i), [sector(x, y, r * 0.99, 0, -0.75 + s - half, -0.75 + s + half) for s in (0, PI)])
    marks = [i for i in range(ticks) if not bars or i % heavy]
    tray.add(9, ink, [_ribbon([at(x, y, r * 0.90, 2 * PI * i / ticks - PI / 2), at(x, y, r * 0.955, 2 * PI * i / ticks - PI / 2)], max(1.2, r * 0.007)) for i in marks])
    if bars:
        long = [2 * PI * i / ticks - PI / 2 for i in range(0, ticks, heavy)]
        block = lambda t, w, a, b: _ribbon([at(x, y, r * a, t), at(x, y, r * b, t)], r * w)  # noqa: E731
        tray.add(9, CAST, [_move(block(t, 0.036, 0.77, 0.955), 2, 3) for t in long])
        tray.add(10, SLATE[3], [block(t, 0.036, 0.77, 0.955) for t in long])
        tray.add(11, SLATE[0], [block(t, 0.010, 0.785, 0.94) for t in long])


def porthole(tray: Tray, x: float, y: float, r: float) -> None:
    """A round opening in the dial; the balance swings behind it."""
    tray.settle()
    tray.add(0, STEEL[3], [circle(x, y, r * 1.12)])
    tray.add(1, STEEL[0], [circle(x + r * 0.03, y + r * 0.04, r * 1.05)])
    tray.add(2, SLATE[3], [circle(x, y, r)])
    balance(tray, x, y, r * 0.86, drop=(3, 4))
    jewel(tray, x, y, r * 0.11)
    tray.settle()


def hand(tray: Tray, x: float, y: float, long: float, wide: float, turn: float, metal: Metal = BLUED, rank: int = 14, drop: Point = (4, 7)) -> None:
    """A leaf-shaped hand, ``turn`` measured clockwise from twelve; one half catches the light."""
    t = turn - PI / 2
    spot = lambda u, v: (x + long * u * cos(t) - wide * v * sin(t), y + long * u * sin(t) + wide * v * cos(t))  # noqa: E731
    left = [spot(u, -v) for u, v in ((-0.16, 0.30), (0.0, 0.24), (0.42, 0.5), (0.80, 0.22), (1.0, 0.0))]
    right = [spot(u, v) for u, v in ((-0.16, 0.30), (0.0, 0.24), (0.42, 0.5), (0.80, 0.22), (1.0, 0.0))]
    tray.add(rank, CAST, [_move(left + right[::-1], *drop)])
    axis = [spot(-0.16, 0), spot(1, 0)]
    a, b = (left, right) if cos(t - PI / 2 - LIGHT) > 0 else (right, left)
    tray.add(rank + 1, metal[1], [a + axis[::-1]])
    tray.add(rank + 1, metal[2], [b + axis[::-1]])


# ---------------------------------------------------------------- measured work


@dataclass(frozen=True)
class Seat:
    """One wheel in its place."""

    x: float
    y: float
    count: int
    module: float
    turn: float

    @property
    def r(self) -> float:
        """Pitch radius."""
        return self.module * self.count / 2

    @property
    def reach(self) -> float:
        """To the tips of the teeth."""
        return self.r + 0.95 * self.module


def row(counts: Sequence[int], leans: Sequence[float], module: float, start: Point = (0, 0), turn: float = 0.05) -> list[Seat]:
    """Wheels in one plane, each driving the next; ``leans`` are the directions from one to the next."""
    if len(leans) != len(counts) - 1:
        raise MovementError("方向的个数要比轮子少一个")
    seats = [Seat(*start, counts[0], module, turn)]
    for count, lean in zip(counts[1:], leans):
        a = seats[-1]
        seats.append(Seat(*beside((a.x, a.y), a.count, lean, count, module), count, module, facing(lean, a.count, a.turn, count)))
    for i, a in enumerate(seats):
        for b in seats[i + 2 :]:
            if math.dist((a.x, a.y), (b.x, b.y)) < a.reach + b.reach:
                raise MovementError("有两只不相邻的轮撞在一起；中间那只太小，换个顺序或把几项合并")
    return seats


def span(seats: Sequence[Seat]) -> Box:
    x0, y0 = min(s.x - s.reach for s in seats), min(s.y - s.reach for s in seats)
    return x0, y0, max(s.x + s.reach for s in seats) - x0, max(s.y + s.reach for s in seats) - y0


def fit_row(counts: Sequence[int], box: Box, sway: float = 0.3) -> list[Seat]:
    """The row as large as it fits into ``box``, going up and down a little."""
    if not 2 <= len(counts) <= 6:
        raise MovementError("一排放 2–6 只轮")
    if any(isinstance(c, bool) or not isinstance(c, int) or not 8 <= c <= 120 for c in counts):
        raise MovementError("一只轮要有 8–120 个整齿；数太大就写明一齿代表几个")
    down = 1 if counts[0] <= counts[1] else -1
    leans = [sway * down * (-1) ** (i + 1) for i in range(len(counts) - 1)]
    x0, y0, w, h = span(row(counts, leans, 1.0))
    module = min(box[2] / w, box[3] / h, 12.0)
    if module < 2.4:
        raise MovementError("齿太细，数不清；把 box 放大，或者让一齿多代表几个")
    return row(counts, leans, module, (box[0] + (box[2] - w * module) / 2 - x0 * module, box[1] + (box[3] - h * module) / 2 - y0 * module))


def bar_under(tray: Tray, seats: Sequence[Seat], metal: Metal = BAR, wide: float = 44) -> None:
    """The bar that carries every shaft of a row."""
    a, b = seats[0], seats[-1]
    k, m = min(40.0, a.r * 0.5), min(40.0, b.r * 0.5)
    first, last = math.atan2(seats[1].y - a.y, seats[1].x - a.x), math.atan2(b.y - seats[-2].y, b.x - seats[-2].x)
    points = [(a.x - k * cos(first), a.y - k * sin(first), wide * 0.92), *((s.x, s.y, wide) for s in seats), (b.x + m * cos(last), b.y + m * sin(last), wide * 0.92)]
    plate(tray, finger(points), metal, lean=1.2, stripe=30, drop=(6, 9), edge=3)


def gears(tray: Tray, seats: Sequence[Seat], focus: int | None = None, *, bar: bool = True) -> None:
    """A row of wheels. The one that matters is brass and runs in a ruby; the others are steel."""
    if bar:
        bar_under(tray, seats, wide=max(18.0, min(44.0, min(s.r for s in seats) * 0.72)))
    for i, s in enumerate(seats):
        hot = i == focus
        wheel(tray, s.x, s.y, s.count, s.module, s.turn, BRASS if hot else STEEL, spokes=6 if s.r > 100 else 5, lean=0.28 + i, rim=0.80 if s.r > 140 else 0.74, hub=0.17 if s.r > 140 else 0.26, wide=max(5.0, min(19.0, s.r * 0.085)), drop=(6, 9), marks=10 if hot and s.count % 10 == 0 else 0)
    for i, s in enumerate(seats):
        if i == focus:
            jewel(tray, s.x, s.y, max(6.0, min(17.0, s.r * 0.13)))
        else:
            pivot(tray, s.x, s.y, max(3.5, min(8.0, s.r * 0.085)))
    tray.settle()


def whole_teeth(ratio: float, wanted: float) -> tuple[int, int]:
    """A wheel of about ``wanted`` teeth and the pinion it drives, whose teeth give exactly this ratio."""
    best = None
    for leaves in range(8, 25):
        count = ratio * leaves
        if abs(count - round(count)) < 1e-9 and 20 <= count <= 108:
            choice = (abs(count - wanted), round(count), leaves)
            best = min(best, choice) if best else choice
    if best is None or not 1.5 <= ratio <= 13:
        raise MovementError(f"快 {ratio:g} 倍凑不出整数的齿；相邻两级要快 1.5–13 倍，而且比例简单一些")
    return best[1], best[2]


def train(turns: Sequence[float], module: float = 1.0, start: Point = (0, 0), leans: Sequence[float] | None = None) -> tuple[list[Seat], list[Seat]]:
    """Shafts that turn ``turns`` times in the same while, each driven by the one before.

    Gives the wheels (one for every shaft but the last) and the pinions (one for every shaft but the first).
    """
    if not 2 <= len(turns) <= 5 or min(turns) <= 0:
        raise MovementError("传动链要 2–5 根轴，圈数都大于 0")
    if any(b <= a for a, b in zip(turns, turns[1:])):
        raise MovementError("圈数要越来越多；反过来的话，把顺序倒一下")
    leans = leans or [0.10 * (-1) ** i for i in range(len(turns) - 1)]
    wheels, pinions, place, last = [], [], start, None
    for i, (a, b) in enumerate(zip(turns, turns[1:])):
        count, leaves = whole_teeth(b / a, (90, 64, 48, 40)[i] if last is None else min(last - 8, (90, 64, 48, 40)[i]))
        w = Seat(*place, count, module, 0.03)
        place = beside(place, count, leans[i], leaves, module)
        wheels.append(w)
        pinions.append(Seat(*place, leaves, module, facing(leans[i], count, w.turn, leaves)))
        last = count
    for i, w in enumerate(wheels):  # a wheel may lie over the next one, but not on a shaft further on
        for p in pinions[i + 1 :]:
            if math.dist((w.x, w.y), (p.x, p.y)) < w.reach + 6 * module:
                raise MovementError("前面的大轮压住了后面的轴；中间那一级快得太少，合并一级")
    return wheels, pinions


def drive(tray: Tray, wheels: Sequence[Seat], pinions: Sequence[Seat], *, bar: Metal = BAR, metals: Sequence[Metal] = (), end: float = 0) -> None:
    """Lay the train out from the last shaft up, so that every pinion can be seen on its wheel."""
    metals = metals or [STEEL] * len(wheels)
    last, first = pinions[-1], wheels[0]
    end = end or max(last.r * 1.9, 11 * last.module)
    shafts = [(first.x, first.y), *((p.x, p.y) for p in pinions)]
    points = [(first.x - first.r * 0.26, first.y, 11 * first.module), *((x, y, 11 * first.module) for x, y in shafts), (last.x + end * 0.7, last.y, 11 * first.module)]
    plate(tray, finger(points), bar, lean=1.2, stripe=34, drop=(6, 9), edge=3)
    escape(tray, last.x, last.y, end, 0.1, BRASS)
    for i in range(len(wheels) - 1, -1, -1):
        w, p = wheels[i], pinions[i]
        tray.settle()
        wheel(tray, w.x, w.y, w.count, w.module, w.turn, metals[i], spokes=6 if i == 0 else 5, lean=0.28 + 0.3 * i, rim=0.84 if i == 0 else 0.80, hub=0.16)
        pinion(tray, p.x, p.y, p.count, p.module, p.turn)
    tray.settle()
    pivot(tray, first.x, first.y, max(4.0, 2.2 * first.module))
    for p in pinions[:-1]:
        pivot(tray, p.x, p.y, max(3.0, 1.5 * p.module))
    tray.settle()
    jewel(tray, last.x, last.y, max(4.5, 1.9 * last.module))
    tray.settle()


def swept(values: Sequence[float], whole: float) -> list[tuple[float, float]]:
    """From where to where a hand moves for each value, clockwise from twelve; ``whole`` is once around."""
    if not values or min(values) <= 0 or sum(values) > whole * (1 + 1e-9):
        raise MovementError("每一段都要大于 0，加起来不能超过一圈")
    out, done = [], 0.0
    for v in values:
        out.append((2 * PI * done / whole, 2 * PI * (done + v) / whole))
        done += v
    return out


def sweep(tray: Tray, x: float, y: float, r: float, values: Sequence[float], whole: float, focus: int | None = None, *, ticks: int = 60, accent: str = RUBY) -> list[tuple[float, float]]:
    """A dial on which one hand has gone from twelve through every value in turn; the focus is in ruby."""
    parts = swept(values, whole)
    if min(b - a for a, b in parts) < 0.06:
        raise MovementError("有一段太小，指针看不出动过；合并掉太小的几段")
    dial(tray, x, y, r, ticks=ticks, heavy=max(1, ticks // 12))
    tones, gap = ("#7F8E9C", "#A3AFB9"), 0.012
    for i, (a, b) in enumerate(parts):
        color = accent if i == focus else tones[i % 2]
        tray.add(12, color, [sector(x, y, r * (0.72 if i == focus else 0.66), r * 0.30, a - PI / 2 + gap, b - PI / 2 - gap)])
    hand(tray, x, y, r * 0.86, r * 0.09, parts[-1][1], rank=14)
    pivot(tray, x, y, r * 0.05, 18)
    tray.settle()
    return parts


def tally(tray: Tray, count: int, done: int, box: Box, columns: int) -> list[Point]:
    """One screw is one: those driven home are blue, those still missing are empty holes."""
    x, y, w, h = box
    rows = math.ceil(count / columns)
    cell = min(w / columns, h / rows)
    if not 0 <= done <= count or cell < 24:
        raise MovementError("螺丝太小或个数不对；一颗至少占 24px，拧好的不能比总数多")
    left, top = x + (w - cell * columns) / 2, y + (h - cell * rows) / 2
    spots = [(left + cell * (i % columns + 0.5), top + cell * (i // columns + 0.5)) for i in range(count)]
    for i, spot in enumerate(spots):
        if i < done:
            screw(tray, *spot, cell * 0.30, 0.35 + (i * 0.77) % 2.6)
        else:
            hole(tray, *spot, cell * 0.30)
    tray.settle()
    return spots


def movement(tray: Tray, x: float, y: float, r: float, *, size: float = 1.0) -> list[tuple[Seat, Seat]]:
    """The whole movement seen from the back, centre (x, y), radius ``r`` of the plate; parts are drawn at ``size``.

    Gives the pairs of wheels that touch.
    """
    to = lambda a, b: (x + (a - 900) * size, y + (b - 366) * size)  # noqa: E731
    k, m = size, 4.6 * size
    tray.add(0, STEEL[3], [circle(x, y, r + 13 * k, 140)])
    sheen(tray, x, y, r + 10 * k, r - 10 * k, STEEL, 1, dark=True, turn=-2.7)
    tray.add(4, "#8D9AA5", [circle(x, y, r - 13 * k, 140)])
    tray.add(5, "#B7C2CA", [circle(x + 4 * k, y + 6 * k, r - 19 * k, 140)])
    tray.settle()
    x0, y0 = max(tray.window[0][0], x - r), max(tray.window[0][1], y - r)
    x1, y1 = min(tray.window[2][0], x + r), min(tray.window[2][1], y + r)
    pearls(tray, (x0, y0, x1 - x0, y1 - y0), lambda a, b: math.hypot(a - x, b - y) < r - 44 * k, "#BFCAD1", "#A6B2BB", 46 * k)
    b0 = Seat(*to(1078, 196), 96, m, 0.04)
    pairs, wheels = [], [b0]
    for lean, leaves, count in ((PI - 0.44, 12, 72), (1.42, 10, 60), (2.50, 8, 0)):
        w = wheels[-1]
        spot = beside((w.x, w.y), w.count, lean, leaves, m)
        pairs.append((w, Seat(*spot, leaves, m, facing(lean, w.count, w.turn, leaves))))
        if count:
            wheels.append(Seat(*spot, count, m, 0.02))
    s2, s3, s4 = (p for _, p in pairs)
    swing = to(546, 430)
    escape(tray, s4.x, s4.y, 60 * k)
    tray.settle()
    fork(tray, (s4.x, s4.y), 60 * k, swing)
    tray.settle()
    for w, p, lean in ((wheels[2], s4, 0.5), (wheels[1], s3, 0.2)):
        wheel(tray, w.x, w.y, w.count, m, w.turn, BRASS, lean=lean, drop=(7 * k, 10 * k))
        pinion(tray, p.x, p.y, p.count, m, p.turn)
        tray.settle()
    wheel(tray, b0.x, b0.y, 96, m, b0.turn, BRASS, spokes=0, hub=0.1, drop=(7 * k, 10 * k))
    pinion(tray, s2.x, s2.y, 12, m, s2.turn)
    for v in (0.86, 0.80):
        groove(tray, b0.x, b0.y, b0.r * v, BRASS)
    # the barrel bridge lies over most of the barrel; the ratchet wheel lies on it
    rx, ry = to(1120, 150)
    lobe = [at(rx, ry, 172 * k, PI * (0.97 - 0.47 * i / 9)) for i in range(10)]
    plate(tray, [to(1420, -120), *curve([to(860, -120), to(884, -50), to(922, 40), to(943, 104), *lobe, to(1182, 330), to(1246, 362), to(1330, 384), to(1420, 392)], 8, False)], stripe=38 * k)
    wheel(tray, rx, ry, 60, 4.2 * k, 0.03, STEEL, spokes=0, hub=0.08, drop=(5 * k, 8 * k))
    tray.add(8, STEEL[2], [_ribbon([at(rx, ry, (56 + 44 * u) * k, 2 * PI * i / 44 + 0.55 * u) for u in (0, 0.33, 0.66, 1)], lambda u: (1.2 + 2.4 * u) * k) for i in range(44)])
    groove(tray, rx, ry, 104 * k, STEEL, 9)
    sheen(tray, rx, ry, 50 * k, 0, STEEL, 10, dark=True)
    groove(tray, rx, ry, 50 * k, STEEL, 13)
    screw(tray, rx, ry, 27 * k, 0.5)
    e = lambda s, *q: finger([((s.x + a * k), (s.y + b * k), w * k) for a, b, w in q])  # noqa: E731
    dx, dy = (s3.x - s2.x) / k, (s3.y - s2.y) / k
    plate(tray, e(s2, (0, 0, 50), (14, 50, 34), (24, 110, 32), (dx, dy, 56), (dx + 70, dy + 30, 42), (dx + 150, dy + 72, 56), (dx + 214, dy + 100, 84)), stripe=38 * k)
    plate(tray, e(s4, (0, 0, 31), (34, 44, 30), (84, 88, 56)), stripe=38 * k, drop=(6 * k, 9 * k), edge=3)
    jewel(tray, s2.x, s2.y, 11 * k)
    jewel(tray, s3.x, s3.y, 11 * k)
    jewel(tray, s4.x, s4.y, 6 * k)
    screw(tray, s3.x + 210 * k, s3.y + 98 * k, 17 * k, 0.3)
    screw(tray, s4.x + 82 * k, s4.y + 86 * k, 12 * k, 1.4)
    end = balance(tray, *swing, 142 * k, drop=(14 * k, 20 * k))
    a, b = swing
    plate(tray, finger([(a, b, 72 * k), (a + 4 * k, b + 60 * k, 58 * k), (a + 14 * k, b + 130 * k, 70 * k), (a + 34 * k, b + 196 * k, 116 * k)]), stripe=38 * k, drop=(12 * k, 17 * k))
    screw(tray, a + 32 * k, b + 196 * k, 17 * k, 1.1)
    jewel(tray, a, b, 19 * k)
    pivot(tray, *end, 6 * k)
    tray.settle()
    return pairs
