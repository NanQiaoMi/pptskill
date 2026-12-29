"""A zipper sewn into denim: one pair of teeth is one, and the slider stops at the last pair that is closed.

``Zip`` knows where every tooth sits, ``sewn`` lays the whole thing on the cloth. ``lens`` makes a zipper stitched shut at
both ends, ``fill`` counts any number up to a hundred, ``bars`` compares numbers by how far each one is pulled up and
``steps`` walks along one zipper. ``slider``, ``tooth``, ``stitches``, ``denim``, ``snap`` and ``patch`` make the rest.
Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from bisect import bisect_left
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _leaf, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned, _soft  # noqa: F401 - pages cut and turn with them
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

DENIM, NAVY, THREAD, BRASS = "#305285", "#1D3357", "#FFBC3D", "#DDA63A"
LINING, DOT, CREAM, INK = "#F26B4E", "#FFC9A8", "#FFF4DE", "#182A48"
DARK, LIGHT, NIGHT, WINE = "#6B430F", "#FBE39A", "#0A1428", "#7A1420"
SHADE, PALE, WORN = mix(NAVY, NIGHT, 0.5), mix(DENIM, "#FFFFFF", 0.34), mix(DENIM, "#FFFFFF", 0.12)
DEEP = mix(LINING, WINE, 0.42)  # the lining where the cloth throws its shadow on it
STEP, MOUTH, TAPE, FOLD = 34.4, 201.0, 62.0, 54.0  # at full size: tooth to tooth, room for the slider, tape, edge of the cloth


class ZipperError(ValueError):
    """The zipper cannot be made like this; the message says what to change."""


# ---------------------------------------------------------------- outlines


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 24) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def bend(a: Point, b: Point, c: Point, d: Point, n: int = 120) -> list[Point]:
    """A curve from ``a`` to ``d`` that leaves towards ``b`` and arrives from ``c``."""
    at = lambda u, k: (1 - u) ** 3 * a[k] + 3 * u * (1 - u) ** 2 * b[k] + 3 * u * u * (1 - u) * c[k] + u**3 * d[k]  # noqa: E731
    return [(at(i / n, 0), at(i / n, 1)) for i in range(n + 1)]


class Line:
    """A line that can be read by its length and shifted sideways."""

    def __init__(self, points: Sequence[Point]) -> None:
        self.p, self.s = list(points), [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.long = self.s[-1]

    def at(self, s: float) -> Point:
        i = min(max(bisect_left(self.s, s), 1), len(self.p) - 1)
        a, b = self.p[i - 1], self.p[i]
        k = (s - self.s[i - 1]) / ((self.s[i] - self.s[i - 1]) or 1)
        return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k

    def turn(self, s: float) -> float:
        a, b = self.at(max(0, s - 3)), self.at(min(self.long, s + 3))
        return math.atan2(b[1] - a[1], b[0] - a[0])

    def off(self, d: float, s: float, side: int) -> Point:
        (x, y), q = self.at(s), self.turn(s)
        return x - sin(q) * d * side, y + cos(q) * d * side

    def run(self, d: float | Callable[[float], float], side: int, a: float = 0.0, b: float | None = None, step: float = 9.0) -> list[Point]:
        b = self.long if b is None else b
        n, far = max(2, int(abs(b - a) / step)), d if callable(d) else (lambda _: d)
        return [self.off(far(i / n), a + (b - a) * i / n, side) for i in range(n + 1)]


# ---------------------------------------------------------------- a zipper


class Zip:
    """Two edges with ``count`` teeth each, closed up to ``done``. The edges run together to the slider and apart behind it.

    ``done`` may be a fraction: the slider then stands between two teeth, which is how lengths are compared.
    """

    def __init__(self, left: Line, right: Line, start: float, count: int, done: float, k: float = 1.0, *, room: float = MOUTH) -> None:
        if count < 1 or not 0 <= done <= count:
            raise ZipperError("合上的对数要在 0 和总对数之间，至少要有一对牙")
        self.side, self.start, self.count, self.done, self.k = {-1: left, 1: right}, start, count, done, k
        self.pitch, self.closed, self.room = STEP * k, int(done + 1e-6), room * k
        self.stop = start + done * self.pitch
        self.nose, self.aim = right.at(self.stop), right.turn(self.stop)

    def spot(self, n: int, side: int) -> float:
        """How far along its edge the ``n``-th tooth sits; what is still open is counted from the mouth of the slider."""
        half = 0.25 if side < 0 else 0.75
        if n <= self.closed:
            return self.start + (n - 1 + half) * self.pitch
        return self.stop + self.room + (n - self.closed - 1 + half) * self.pitch - 4 * self.k


def along(center: Sequence[Point], start: float, count: int, done: float, k: float = 1.0, *, spread: float = 90, close: bool = True, room: float = MOUTH) -> Zip:
    """A zipper on one middle line. Behind the slider its edges part by up to ``spread`` each; with ``close`` they meet again
    at the end of the line, where the slit is sewn shut."""
    middle = Line(center)
    stop = start + done * STEP * k
    long = middle.long - stop
    if long < 0:
        raise ZipperError("这条线太短，放不下这么多对牙")

    def gape(u: float) -> float:
        if u <= 0:
            return 0.0
        rise = spread * (1 - math.exp(-0.40 * (math.hypot(u, 90 * k) - 90 * k) / spread))
        if not close:
            return rise
        t = min(1.0, max(0.0, (u - 0.42 * long) / (0.58 * long - 44 * k or 1)))
        return rise * (1 - t * t * (3 - 2 * t))

    n = max(12, int(middle.long / max(4.0, 9 * k)))
    at = [middle.long * i / n for i in range(n + 1)]
    edges = {s: Line([middle.off(gape(u - stop), u, s) if u > stop else middle.at(u) for u in at]) for s in (-1, 1)}
    return Zip(edges[-1], edges[1], start, count, done, k, room=room)


def burst(center: Sequence[Point], start: float, count: int, first: int, gone: int, k: float = 1.0, *, spread: float = 90) -> Zip:
    """A zipper pulled shut that has sprung open in the middle: ``gone`` pairs after the ``first`` ones let go of each other."""
    if gone < 3 or first < 0 or first + gone > count:
        raise ZipperError("崩开的几对要在这条拉链里面，至少三对才张得开")
    middle, a, want = Line(center), start + first * STEP * k, gone * STEP * k
    n = max(12, int(middle.long / (6 * k)))
    at, long = [middle.long * i / n for i in range(n + 1)], want
    for _ in range(12):  # the edges run a longer way round than the middle, and have to hold just as many teeth
        gape = lambda u, long=long: spread * sin(PI * min(1.0, max(0.0, (u - a) / long))) ** 1.7  # noqa: E731
        arc = Line([middle.off(gape(a + long * i / 60), a + long * i / 60, 1) for i in range(61)]).long
        long *= want / arc
    edges = {s: Line([middle.off(gape(u), u, s) for u in at]) for s in (-1, 1)}
    return Zip(edges[-1], edges[1], start, count, count, k)


def size_for(long: float, count: int, *, ends: float = 24, room: float = MOUTH) -> float:
    """The scale at which ``count`` pairs, the slider and both ends just fill ``long``."""
    return long / (STEP * count + room + 2 * ends)


def lens(center: Sequence[Point], count: int, done: float, *, spread: float = 60, biggest: float = 1.4) -> Zip:
    """A zipper that fills a line from end to end and is sewn shut at both."""
    middle = Line(center)
    k = min(biggest, size_for(middle.long, count))
    return along(center, (middle.long - k * (STEP * count + MOUTH)) / 2, count, done, k, spread=spread)


# ---------------------------------------------------------------- its parts


def tooth(paper: Print, put: Callable[[Sequence[Point], float, float], list[Point]], k: float = 1.0, *, brass: str = BRASS) -> None:
    """One tooth: the body clamped on the tape, a neck, and a head that crosses the middle. ``put`` lays (along, across) down."""
    ring = [(-11, -30), (-8, -34), (8, -34), (11, -30), (11, -19), (7.6, -13), (7.6, -6), (6.2, -2), (6.2, 1), (8, 5), (7, 11), (3, 14.5), (-3, 14.5), (-7, 11), (-8, 5), (-6.2, 1), (-6.2, -2), (-7.6, -6), (-7.6, -13), (-11, -19)]
    if k < 0.6:  # small teeth keep their outline and one line of shine
        ring = [(-11, -33), (11, -33), (11, -18), (6.8, -9), (6.8, 1), (8, 6), (4, 14.5), (-4, 14.5), (-8, 6), (-6.8, 1), (-6.8, -9), (-11, -18)]
        paper.fill(put(ring, 1.0, 3.2), DARK, 0)
        paper.fill(put(ring, 0, 0), brass, 1)
        if k > 0.34:
            paper.fill(put([(-7, -29), (-3, -29), (-2, -8), (-4.5, -8)], 0, 0), LIGHT, 2)
        return
    paper.fill(put(ring, 0.8, 2.2), DARK, 0)
    paper.fill(put(ring, 0, 0), mix(brass, DARK, 0.28), 1)
    paper.fill(put([(u * 0.70, -9.5 + (v + 9.5) * 0.88) for u, v in ring], -0.8, -1), brass, 2)
    paper.fill(put([(-6, -29), (-2.6, -29), (-1.6, -9), (-4, -9)], 0, 0), LIGHT, 3)
    paper.fill(put(_oval(0, 6.5, 3.1, 4, 24 if k > 2 else 12), 0, 0), mix(brass, DARK, 0.55), 3)


def teeth(paper: Print, z: Zip, shadow: str | None = None, *, only: Sequence[int] = (-1, 1)) -> list[Point]:
    """All the teeth of a zipper; returns where they sit. With ``shadow`` only their shadows are laid."""
    seen = []
    with paper.apart():
        for n in range(1, z.count + 1):
            for side in only:
                s, line = z.spot(n, side), z.side[side]
                (x, y), q, k = line.at(s), line.turn(s), z.k
                c, t = cos(q) * k, sin(q) * k
                put = lambda shape, dx, dy: [(x + u * c + v * t * side + dx * k, y + u * t - v * c * side + dy * k) for u, v in shape]  # noqa: B023, E731
                if shadow:
                    paper.fill(put([(-11, -34), (11, -34), (11, -18), (8, 14), (-8, 14), (-11, -18)], 3, 7), shadow)
                else:
                    tooth(paper, put, k)
                seen.append((x, y))
    return seen


def stitches(paper: Print, line: Line, side: int, d: float, k: float = 1.0, *, a: float = 0.0, b: float | None = None, color: str = THREAD, under: str = mix(DENIM, NIGHT, 0.5)) -> None:
    """A row of stitches ``d`` away from a line."""
    k = max(k, 0.45)
    end, s, n = (line.long if b is None else b) - 15 * k, a, 2 if k > 1.2 else 1
    with paper.apart():
        while s < end:
            m = [line.off(d, s + 15 * k * i / n, side) for i in range(n + 1)]
            paper.fill(_ribbon([(x + k, y + 2.6 * k) for x, y in m], 4.6 * k), under, 0)
            paper.fill(_ribbon(m, 4.4 * k), color, 1)
            s += 21.5 * k


def opening(paper: Print, z: Zip, *, far: Sequence[Point] = (), dots: bool = True, cloth: str = DENIM, worn: bool = True, burst: bool = False, seed: int = 7) -> None:
    """The slit in the cloth: the lining behind it, the tape on both sides, the folded edge and its two rows of stitches.
    ``far`` are corners of the page between the two ends, when the slit leaves the page wide open; ``burst`` is one that gapes in the
    middle although the slider went through."""
    k, (a, b) = z.k, (z.side[-1], z.side[1])
    shut = z.closed == z.count and not far and not burst  # nothing of the lining shows once it is closed
    paper.fill([*a.run(0, -1), *far, *b.run(0, 1)[::-1]], NAVY if shut else LINING)
    since = 0.0 if burst else z.stop
    hole = [*a.run(-1, -1, since), *far, *b.run(-1, 1, since)[::-1]]
    rim = a.run(-2, -1, since, a.long if far or a.p[-1] != b.p[-1] else a.long - 60 * k)
    shadow = [[p for p in rim] + [(x + 12 * k, y + 26 * k) for x, y in rim[::-1]]]
    dots = dots and not shut
    if dots and since < b.long - 60 * k:
        xs, ys, g = [p[0] for p in hole], [p[1] for p in hole], max(24.0, 36 * min(k, 1.2))
        spots = [_oval(g * i + g / 2 * (j % 2), g * 0.87 * j, g * 0.165, sides=14) for j in range(int(min(ys) / g / 0.87) - 1, int(max(ys) / g / 0.87) + 2) for i in range(int(min(xs) / g) - 1, int(max(xs) / g) + 2)]
        spots = [q for q in (overlap(hole, q) for q in spots) if len(q) > 2]
        with paper.apart():
            for q in spots:
                paper.fill(q, DOT)
    for q in shadow:
        if not shut and since < b.long - 60 * k:
            paper.fill(q, DEEP)
    for side, line in z.side.items():
        paper.fill(line.run(0, side) + line.run((TAPE + 6) * k, side)[::-1], NAVY)
        if k >= 0.6:
            with paper.apart():
                for i in range(int(line.long / (13 * k))):  # the weave of the tape
                    s = (i * 13 + 6) * k
                    paper.fill(_ribbon([line.off(34 * k, s, side), line.off(43 * k, s + 5 * k, side), line.off(52 * k, s, side)], 1.6 * k), mix(NAVY, "#FFFFFF", 0.16))
        paper.fill(_ribbon(line.run(1.5 * k, side), 5 * k), mix(NAVY, "#FFFFFF", 0.10))
    rnd = random.Random(seed)
    for side, line in z.side.items():
        e = FOLD * k
        paper.fill(line.run(e - 4 * k, side) + line.run(e + 1 * k, side)[::-1], mix(NAVY, NIGHT, 0.55))
        paper.fill(line.run(e, side) + line.run(e + 40 * k, side)[::-1], cloth)
        paper.fill(line.run(e + k, side) + line.run(e + 7 * k, side)[::-1], mix(cloth, "#FFFFFF", 0.34))
        if worn and k >= 0.6:
            with paper.apart():
                for i in range(int(line.long / (13 * k))):  # where the fold has rubbed pale
                    d, m, long = (9 + rnd.random() * 3) * k, (i * 13 + rnd.random() * 6) * k, (9 + rnd.random() * 12) * k
                    paper.fill(_leaf(*line.off(e + d, m, side), line.turn(m) + side * PI / 2, long, 4.4 * k, steps=2), mix(cloth, "#FFFFFF", 0.20 if rnd.random() < 0.6 else 0.12), i % 2)
        for d in (17, 31):
            stitches(paper, line, side, e + d * k, k)


def _mirror(half: Sequence[Point]) -> list[Point]:
    return [*half, *((u, -v) for u, v in half[::-1] if v)]


def _halves(out: Sequence[Point], holes: Sequence[Sequence[Point]]) -> tuple[list[Point], list[Point]]:
    """A piece with holes as two halves that each walk around them, so no fill rule is needed."""
    back = [(out[-1][0], -0.5)]
    for h in holes[::-1]:
        back += [(h[-1][0], -0.5), *h[::-1], (h[0][0], -0.5)]
    one = [*out, *back, (out[0][0], -0.5)]
    return one, [(u, -v) for u, v in one]


def _arc(half: Sequence[Point]) -> list[Point]:
    """Half an outline with its corners rounded, still ending on the middle line."""
    ring, middle = _smooth(_mirror(half)), sum(u for u, _ in half) / len(half)
    top = sorted((q for q in ring if q[1] >= 0), key=lambda q: math.atan2(q[1], q[0] - middle), reverse=True)
    return [(top[0][0], 0), *top, (top[-1][0], 0)]


def _smooth(ring: Sequence[Point], n: int = 2) -> list[Point]:
    ring = list(ring)
    for _ in range(n):
        ring = [q for a, b in zip(ring, ring[1:] + ring[:1]) for q in ((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25), (a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))]
    return ring


_BODY = [(u + 7, v) for u, v in _smooth(_mirror([(-2, 0), (-2, 42), (10, 50), (44, 52), (84, 74), (112, 90), (146, 90), (166, 74), (168, 40), (152, 0)]))]
_PULL = _arc([(-10, 0), (-10, 26), (0, 34), (78, 34), (104, 20), (126, 20), (150, 32), (262, 38), (286, 34), (296, 0)])
_RING = _arc([(9, 0), (9, 21), (66, 21), (80, 0)])
_SLOT = _arc([(232, 0), (234, 17), (274, 17), (276, 0)])


def slider(paper: Print, x: float, y: float, aim: float, k: float = 1.0, *, pull: float | None = None, on: str = NAVY, over: str = NAVY, tag: str = BRASS) -> None:
    """The slider with its back at (x, y), heading ``aim``. ``pull`` is where the tab points; hanging free it is a quarter turn
    to the page (``PI / 2``). ``on`` and ``over`` are what lies under the slider and under the tab, for their shadows."""
    c, s = cos(aim) * k, sin(aim) * k
    at = lambda shape, dx=0.0, dy=0.0: [(x + u * c - v * s + dx * k, y + u * s + v * c + dy * k) for u, v in shape]  # noqa: E731
    trim = lambda m: [(80 + (u - 80) * (1 - m / 80), v * (1 - m / 80)) for u, v in _BODY]  # noqa: E731
    lean = aim + 0.09 if pull is None else pull
    cc, ss, o = cos(lean) * k, sin(lean) * k, (x + 80 * c, y + 80 * s)
    tab = lambda shape, dx=0.0, dy=0.0: [(o[0] + u * cc - v * ss + dx * k, o[1] + u * ss + v * cc + dy * k) for u, v in shape]  # noqa: E731
    side_, dull, shine = mix(BRASS, DARK, 0.45), mix(BRASS, DARK, 0.42), mix(BRASS, LIGHT, 0.30)

    def lay(dx: float, dy: float, color: str) -> None:
        for h in _halves(_PULL, (_RING, _SLOT)):
            paper.fill(tab(h, dx, dy), color)

    lay(12, 26, mix(over, WINE, 0.66) if over == LINING else mix(over, NIGHT, 0.5))
    paper.fill(at(_BODY, 12, 26), mix(on, NIGHT, 0.4))
    for i in range(14, 0, -2 if k > 0.6 else -4):
        paper.fill(at(_BODY, i * 0.2, i), DARK)
    if k > 0.6:
        paper.fill(at(trim(1.5), 1.5, 6), side_)
    paper.fill(at(_BODY), LIGHT)
    paper.fill(at(trim(4), 0.8, 2), BRASS)
    if k > 0.6:
        paper.fill(at(trim(18), -0.5, -1.5), dull)
    paper.fill(at(trim(19.5), 1, 2), shine)
    ahead = cos(lean - aim) > 0
    under = [p for p, (u, _) in zip(at(_BODY), _BODY) if (u > 62 if ahead else u < 98)]
    for h in _halves(_PULL, (_RING, _SLOT)):
        paper.fill(overlap(tab(h, 7, 15), under), mix(BRASS, DARK, 0.55))
    for i in (10, 8, 6, 4, 2) if k > 0.6 else (10, 6, 3):
        lay(i * 0.2, i, mix(tag, DARK, 0.75) if tag != BRASS else DARK)
    lay(0, 0, LIGHT if tag == BRASS else mix(tag, "#FFFFFF", 0.5))
    small = lambda shape, m, mid: [(mid + (u - mid) * (1 - m / abs(shape[0][0] - mid)), max(0, v * (1 - m / 34))) for u, v in shape]  # noqa: E731
    for h in _halves(small(_PULL, 3, 143), (small(_RING, -2.5, 44), small(_SLOT, -2.5, 254))):
        paper.fill(tab(h, 0.8, 1.4), tag)
    pad = _smooth(_mirror([(150, 0), (150, 21), (216, 25), (216, 0)]))
    if k > 0.6:
        paper.fill(tab(pad), mix(tag, DARK, 0.42))
    paper.fill(tab(pad, 1, 3), mix(tag, LIGHT, 0.30))
    a, b, n = 23, 143, 16  # the bridge that holds the tab
    rise = lambda u: 13 + 14 * max(0, sin(PI * (u - a) / (b - a))) ** 0.8  # noqa: E731
    edge = lambda v: [(px, py - rise(u) * k) for u in (a + (b - a) * i / n for i in range(n + 1)) for px, py in at([(u, v)])]  # noqa: E731
    inner = [(px, py - max(0, rise(u) - 11) * k) for u in (a + 17 + (b - a - 34) * i / n for i in range(n + 1)) for px, py in at([(u, 13)])]
    for q in (_oval(a + 10, 4, 15, 17, 20), _oval(b - 8, 4, 15, 17, 20)) if k > 0.6 else ():
        paper.fill(at(q, 1, 3), mix(BRASS, DARK, 0.5))
    foot = edge(13)
    for q in (foot[:9] + inner[:9][::-1], foot[8:] + inner[8:][::-1], at([(b, -13), (b, 13)], 0, -13) + at([(b, 13), (b, -13)])):
        paper.fill(q, DARK)
    paper.fill(edge(13) + edge(-13)[::-1], LIGHT)
    paper.fill(edge(12) + edge(-9)[::-1], BRASS)
    paper.fill(edge(12) + edge(7)[::-1], mix(BRASS, DARK, 0.28))


def stops(paper: Print, z: Zip) -> None:
    """The brass clips at the ends: one across both edges where it starts, one on each edge after the last tooth."""
    k, last = z.k, z.room if z.closed == z.count else 0
    for side, s, lo, hi in ((1, z.start - 13 * k, -24, 24), (-1, z.spot(z.count, -1) + 30 * k + last, -4, 34), (1, z.spot(z.count, 1) + 30 * k + last, -4, 34)):
        line = z.side[side]
        (x, y), q = line.at(s), line.turn(s)
        c, t = cos(q) * k, sin(q) * k
        ring = [(-10, lo), (-4, lo), (4, lo), (10, lo), (10, lo + 8), (10, hi - 8), (10, hi), (4, hi), (-4, hi), (-10, hi), (-10, hi - 8), (-10, lo + 8)]
        put = lambda m, dx, dy: [(x + u * (1 - m / 10) * c - v * t * side + dx * k, y + u * (1 - m / 10) * t + v * c * side + dy * k) for u, v in _smooth(ring, 1)]  # noqa: B023, E731
        for m, dx, dy, color in ((0, 3, 7, SHADE), (0, 0.8, 2.6, DARK), (0, 0, 0, LIGHT), (2.4, 0.8, 1, BRASS)):
            paper.fill(put(m, dx, dy), color)


def bar_tack(paper: Print, line: Line, s: float, k: float, color: str = THREAD, wide: float = 60) -> None:
    """The dense stitching that shuts a slit at its end."""
    a = [line.off(d * k, s, 1) for d in (-wide, 0, wide)]
    q = line.turn(s)
    paper.fill(_ribbon([(x + 2 * k, y + 3 * k) for x, y in a], 13 * k), mix(DENIM, NIGHT, 0.5))
    paper.fill(_ribbon(a, 12 * k), color)
    with paper.apart():
        for i in range(1, int(wide / 4)):
            x, y = line.off((-wide + 8 * i) * k, s, 1)
            paper.fill(_ribbon([(x - 6 * k * cos(q), y - 6 * k * sin(q)), (x + 6 * k * cos(q + 0.4), y + 6 * k * sin(q + 0.4))], 1.6 * k), mix(color, DARK, 0.45))


def sewn(paper: Print, z: Zip, *, pull: float | None = None, dots: bool = True, tacks: bool = True, over: str | None = None, tag: str = BRASS, cloth: str = DENIM, far: Sequence[Point] = ()) -> None:
    """The whole zipper on the cloth, in the order it is made."""
    opening(paper, z, far=far, dots=dots, cloth=cloth)
    if tacks:
        for s in (z.start - 24 * z.k, z.side[1].long - 6 * z.k):
            bar_tack(paper, z.side[1], max(4 * z.k, s), z.k)
    teeth(paper, z, SHADE)
    if z.k >= 0.45 and not tacks:  # sewn shut, it needs no clips
        stops(paper, z)
    teeth(paper, z)
    slider(paper, *z.nose, z.aim, z.k, pull=pull, over=over or (LINING if pull is None and z.closed < z.count else NAVY), tag=tag)


def loose(paper: Print, z: Zip, *, pull: float | None = None, on: str = CREAM, ground: str = "#E4D3B0", tag: str = BRASS) -> None:
    """A zipper that is not sewn in yet: two tapes lying on ``on``."""
    k = z.k
    for side, line in z.side.items():
        paper.fill([(x + 5 * k, y + 12 * k) for x, y in line.run(-3 * k, side) + line.run((TAPE + 14) * k, side)[::-1]], ground)
    for side, line in z.side.items():
        paper.fill(line.run(0, side) + line.run((TAPE + 14) * k, side)[::-1], DENIM)
        paper.fill(line.run(0, side) + line.run(38 * k, side)[::-1], NAVY)
        stitches(paper, line, side, 52 * k, k, color=mix(DENIM, "#FFFFFF", 0.5), under=DENIM)
    teeth(paper, z, SHADE)
    if k >= 0.45:
        stops(paper, z)
    teeth(paper, z)
    slider(paper, *z.nose, z.aim, k, pull=pull, over=on, tag=tag)


def fallen(paper: Print, x: float, y: float, k: float, turn: float, *, brass: str = BRASS) -> None:
    """One tooth that has come off, lying flat."""
    c, s = cos(turn) * k, sin(turn) * k
    put = lambda shape, dx, dy: [(x + u * c - (v + 10) * s + dx * k, y + u * s + (v + 10) * c + dy * k) for u, v in shape]  # noqa: E731
    paper.fill(put([(-11, -34), (11, -34), (11, -18), (8, 14), (-8, 14), (-11, -18)], 3, 6), mix(DENIM, NIGHT, 0.45), -1)
    tooth(paper, put, k, brass=brass)


def drape(paper: Print, z: Zip, side: int, a: float, b: float, near: float, far: float, wide: float) -> None:
    """A soft fold in cloth that has been pulled open: it starts thin at the slider and widens away from the slit."""
    line, n = z.side[side], 26
    b = min(b, line.long - 4)
    mid = lambda out: [line.off(near + (far - near) * (i / n) ** 1.5 + out(i / n), a + (b - a) * i / n, side) for i in range(n + 1)]  # noqa: E731
    paper.fill(_ribbon(mid(lambda _: 0.0), lambda u: wide * u**1.1 + 0.6), mix(DENIM, NAVY, 0.34))
    paper.fill(_ribbon(mid(lambda u: -(wide * 0.5 * u**1.1 + 3 * u)), lambda u: 7 * u + 0.5), WORN)


# ---------------------------------------------------------------- cloth


def denim(paper: Print, box: Box = (0, 0, 1280, 720), *, quiet: Sequence[Box] = (), around: Sequence[Zip] = (), color: str = DENIM, seed: int = 3) -> None:
    """Denim with its short twill lines; ``quiet`` boxes are left plain so that words can stand there."""
    x, y, w, h = box
    paper.fill(_rect(*box), color)
    rnd = random.Random(seed)
    lines = [(line.p[::4], FOLD * z.k + 44) for z in around for line in z.side.values()]
    with paper.apart():
        for j in range(int(h / 15) + 1):
            for i in range(int(w / 39) + 2):
                u, v, r = x - 10 + (j % 3) * 13 + i * 39 + rnd.uniform(-7, 7), y + j * 15 + rnd.uniform(-3, 3), rnd.uniform(8, 15)
                if not (x + 1 < u < x + w - 10 and y + 16 < v < y + h - 1) or any(a - 6 < u < a + c + 6 and b < v < b + d + 14 for a, b, c, d in quiet):
                    continue
                if any(math.hypot(u - a, v - b) < far for line, far in lines for a, b in line):
                    continue
                paper.fill([(u, v), (u + r * 0.5, v - r), (u + r * 0.5 + 1.7, v - r), (u + 1.7, v)], mix(color, "#FFFFFF", 0.10))


def snap(paper: Print, x: float, y: float, r: float, *, lit: bool = True) -> None:
    """A brass press stud; one that is not reached yet is only a mark in the cloth."""
    if not lit:
        paper.fill(_oval(x, y, r, sides=30), mix(DENIM, "#FFFFFF", 0.34))
        paper.fill(_oval(x, y, r * 0.80, sides=30), mix(DENIM, NAVY, 0.45))
        return
    paper.fill(_oval(x + r * 0.12, y + r * 0.26, r * 1.02, sides=30), mix(DENIM, NIGHT, 0.5))
    paper.fill(_oval(x, y + r * 0.08, r, sides=30), DARK)
    paper.fill(_oval(x, y, r, sides=30), LIGHT)
    paper.fill(_oval(x + r * 0.03, y + r * 0.05, r * 0.90, sides=30), BRASS)
    paper.fill(_oval(x, y, r * 0.60, sides=26), mix(BRASS, DARK, 0.42))
    paper.fill(_oval(x + r * 0.03, y + r * 0.05, r * 0.52, sides=26), mix(BRASS, LIGHT, 0.30))


def patch(paper: Print, box: Box, color: str = DENIM, *, thread: str = THREAD, shade: str = "#E4D3B0", seed: int = 3) -> None:
    """A square of cloth sewn on: pinked edge, one row of stitches, twill."""
    x, y, w, h = box
    nx, ny = max(6, round(w / 13)), max(6, round(h / 13))
    zig = lambda i: 0 if i % 2 else 5  # noqa: E731
    ring = [(x + w * i / nx, y + zig(i)) for i in range(nx + 1)] + [(x + w - zig(i), y + h * i / ny) for i in range(1, ny)]
    ring += [(x + w * i / nx, y + h - zig(i)) for i in range(nx, -1, -1)] + [(x + zig(i), y + h * i / ny) for i in range(ny - 1, 0, -1)]
    paper.fill([(u + 6, v + 11) for u, v in ring], shade)
    paper.fill(ring, color)
    denim(paper, (x + 8, y + 8, w - 16, h - 16), color=color, seed=seed)
    edge = Line([(x + 18, y + 18), (x + w - 18, y + 18), (x + w - 18, y + h - 18), (x + 18, y + h - 18), (x + 18, y + 18)])
    stitches(paper, edge, 1, 0, 0.8, color=thread)


# ---------------------------------------------------------------- numbers


def fill(paper: Print, count: int, done: int, box: Box) -> Zip:
    """One zipper with ``count`` pairs of teeth across ``box``, closed for the first ``done``."""
    x, y, w, h = box
    if isinstance(count, bool) or not 1 <= count <= 100 or not 0 <= done <= count:
        raise ZipperError("一条拉链画 1–100 对牙，合上的不能比总数多")
    k = min(1.25, size_for(w - 8, count), h / 250)
    if k < 0.24:
        raise ZipperError("地方太小，牙会挤成一片；把 box 放宽，或者少画几对")
    if (count - done) * STEP < 190:  # the tab has no room ahead, so it hangs down
        k, pull, mid = min(k, h / 440), PI / 2, y + h * 0.27
    else:
        pull, mid = None, y + h / 2
    long = k * (STEP * count + MOUTH + 48)
    left = x + (w - long) / 2
    z = along([(left + long * i / 160, mid) for i in range(161)], 24 * k, count, done, k, spread=max(8 * k, min(h / 2 - 96 * k, 90 * k)))
    sewn(paper, z, pull=pull)
    return z


def side_by_side(paper: Print, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        ahead = [row[0][0] for row in rows if row]
        color = max(ahead, key=ahead.count)
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def bars(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, full: float | None = None, teeth_each: int | None = None) -> list[Point]:
    """Zippers of one length side by side, each closed from the bottom as high as its number; returns the middle of each and
    where its slider stands."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or any(v < 0 for v in values) or max(values) <= 0:
        raise ZipperError("一次比 2–7 条拉链，数不能是负的，至少有一个大于 0")
    full, teeth_each = max(values) if full is None else full, teeth_each or (24 if len(values) < 5 else 18)
    if full < max(values):
        raise ZipperError("full 是拉到头的数，不能比最大的数小")
    step, k = w / len(values), size_for(h, teeth_each)
    if k < 0.24 or step < 190 * k + 24:
        raise ZipperError("地方太窄，拉链会叠在一起；把 box 放宽，或者少比几个")
    spread, out, sheets = min(66 * k, (step - 190 * k - 12) / 2), [], []
    for i, v in enumerate(values, 1):
        mid = x + step * (i - 0.5)
        z = along([(mid, y + h - h * j / 90) for j in range(91)], 24 * k, teeth_each, teeth_each * v / full, k, spread=max(20 * k, spread))
        sheets.append(Print())
        sewn(sheets[-1], z, pull=PI / 2 if v / full > 0.3 else -PI / 2 + 0.16, over=NAVY if v / full > 0.3 else LINING, tag=CREAM if i == focus else BRASS)
        out.append((mid, z.nose[1]))
    side_by_side(paper, sheets)
    return out


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One zipper for all the steps, pulled to the end of the ``focus``-th, with a press stud under each; returns the studs."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ZipperError("一条拉链分 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ZipperError("focus 是第几步，从 1 数起")
    at, cell, r = focus or count, w / count, min(26.0, h * 0.09)
    k = min(0.82, (h - 3.4 * r) / 250)
    if k < 0.34 or cell < 210 * k:
        raise ZipperError("地方太小，一步放不下一个拉头；把 box 放大，或者少几步")
    pairs = max(count, int((w / k - MOUTH - 48) / STEP))
    mid = y + (h - 3.4 * r) / 2
    done = min(pairs, max(0.0, (cell * at - (MOUTH + 34) * k) / (STEP * k)))
    if at == count:
        done = pairs
    long = k * (STEP * pairs + MOUTH + 48)
    sewn(paper, along([(x + (w - long) / 2 + long * i / 160, mid) for i in range(161)], 24 * k, pairs, done, k, spread=58 * k), pull=PI if at == count else None)
    out = [(x + cell * (i + 0.5), y + h - 1.3 * r) for i in range(count)]
    for i, (u, v) in enumerate(out, 1):
        snap(paper, u, v, r, lit=i <= at)
    return out
