"""A pencil on paper: it is as long as what is left, and one turn of the shaving is a tenth that has been used.

``pencil`` lays one down from its point, ``run`` sets what is left beside the outline of the whole, ``bars`` compares numbers by
the length of standing pencils and ``steps`` draws one line from step to step. ``shaving``, ``sharpener``, ``stroke``,
``tally``, ``holder``, ``sheet`` and ``tin`` make the rest. Everything is a flat polygon, so nothing needs a gradient,
a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, SHADE, INK, LINE, WHITE = "#E9ECEE", "#CCD2D8", "#23262E", "#6F7681", "#FFFFFF"
RED, BLUE, GREEN, AMBER, BRICK = "#DB3A22", "#1F4FC4", "#3F9B48", "#EDA526", "#C42C16"  # BRICK is the red for words
WOOD, BRASS, PINK, LEAD = "#EBC590", "#D9B45B", "#EE9C95", "#3A3D46"
LT, DK, BARK, RUST = "#FFFFFF", "#1A1430", "#8A4A18", "#7A3F14"
ROLL, CORE, SLOPE = math.radians(4), 0.28, 0.46  # how far the hexagon is turned, how thick the lead is, how blunt the point


class PencilError(ValueError):
    """The pencil cannot be drawn like this; the message says what to change."""


# ---------------------------------------------------------------- outlines


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 24) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _slab(x: float, y: float, w: float, h: float, r: float) -> list[Point]:
    corners = ((x + w - r, y + r, -PI / 2), (x + w - r, y + h - r, 0), (x + r, y + h - r, PI / 2), (x + r, y + r, PI))
    return [(a + r * cos(t + PI / 2 * i / 6), b + r * sin(t + PI / 2 * i / 6)) for a, b, t in corners for i in range(7)]


def bend(a: Point, b: Point, c: Point, d: Point, n: int = 60) -> list[Point]:
    """A curve from ``a`` to ``d`` that leaves towards ``b`` and arrives from ``c``."""
    at = lambda u, k: (1 - u) ** 3 * a[k] + 3 * u * (1 - u) ** 2 * b[k] + 3 * u * u * (1 - u) * c[k] + u**3 * d[k]  # noqa: E731
    return [(at(i / n, 0), at(i / n, 1)) for i in range(n + 1)]


def _hull(points: Sequence[Point]) -> list[Point]:
    points, out = sorted(set(points)), []
    for half in (points, points[::-1]):
        h: list[Point] = []
        for q in half:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        out += h[:-1]
    return out


class Rod:
    """A round or six-sided rod. ``u`` runs from the point, ``r`` is the radius and ``a`` turns around it: 0 is the dark edge,
    a quarter faces the reader and a half is the edge in the light, which is always the one further up or to the left."""

    def __init__(self, paper: Print, tip: Point, tilt: float, r: float, k: float = 0.2) -> None:
        self.p, (self.x, self.y), self.r, self.k = paper, tip, r, k
        self.c, self.s = cos(tilt), sin(tilt)
        self.side = 1 if 0.5 * self.s + 0.85 * self.c > 0 else -1

    def flat(self, u: float, v: float) -> Point:
        v *= self.side
        return self.x + u * self.c + v * self.s, self.y - u * self.s + v * self.c

    def at(self, u: float, r: float, a: float) -> Point:
        return self.flat(u + self.k * r * sin(a), r * cos(a))

    def patch(self, f: Callable, g: Callable, a: float, b: float, color: str, n: int = 14) -> None:
        """The piece between the angles ``a`` and ``b``; ``f`` and ``g`` give (u, r) at either end for each angle."""
        turn = [a + (b - a) * i / n for i in range(n + 1)]
        self.p.fill([self.at(*f(t), t) for t in turn] + [self.at(*g(t), t) for t in turn[::-1]], color)

    def tube(self, u0: float, u1: float, r0: float, r1: float, tones: Sequence[tuple[float, float, str]], n: int = 14) -> None:
        for a, b, c in tones:
            self.patch(lambda t: (u0, r0), lambda t: (u1, r1), a * PI, b * PI, c, n)


def _hex(a: float, r: float) -> float:
    return r * cos(PI / 6) / cos((a - ROLL) % (PI / 3) - PI / 6)


def _round(c: str, light: float = 0.42, dark: float = 0.26) -> tuple[tuple[float, float, str], ...]:
    return (0, 0.16, mix(c, DK, dark + 0.14)), (0.16, 0.36, mix(c, DK, dark * 0.6)), (0.36, 0.70, c), (0.70, 0.84, mix(c, LT, light)), (0.84, 1, mix(c, LT, light * 0.3))


def end_of(tip: Point, tilt: float, long: float) -> Point:
    return tip[0] + long * cos(tilt), tip[1] - long * sin(tilt)


def tip_of(end: Point, tilt: float, long: float) -> Point:
    return end[0] - long * cos(tilt), end[1] + long * sin(tilt)


# ---------------------------------------------------------------- pencil


def slim(long: float, r: float) -> float:
    """The radius of a pencil this long: a stub shorter than its own point is thinner, so that it is never longer than its number."""
    return min(r, long * SLOPE * 0.72)


def pencil(paper: Print, tip: Point, tilt: float, long: float, paint: str = RED, r: float = 76, *, eraser: bool = True, k: float = 0.2, seed: int = 1, plain: bool = False) -> Rod:
    """A six-sided pencil from its point to its end, exactly ``long``; ``k`` below 0 turns the cut end to the reader and
    ``plain`` leaves out what only shows close up."""
    r = slim(long, r)
    d, q, fine = Rod(paper, tip, tilt, r, k), random.Random(seed), r > 34 and not plain
    n = 1 if fine else 2
    cone = lambda t: (_hex(t, r) / SLOPE, _hex(t, r))  # noqa: E731 - where the cut meets the six faces: one wave for each
    butt, band = 58 * r / 72, 74 * r / 72
    eraser = eraser and k >= 0 and long > r / SLOPE + (butt + band) * 1.15
    e = long - abs(k * r)
    f = e - butt if eraser else e
    g = f - band if eraser else e
    faces = [(0, ROLL, mix(paint, DK, 0.46)), (ROLL, ROLL + PI / 3, mix(paint, DK, 0.30)), (ROLL + PI / 3, ROLL + 2 * PI / 3, paint), (ROLL + 2 * PI / 3, PI, mix(paint, LT, 0.20))]
    rc, sharp = r * CORE, lambda z: lambda t: (z / SLOPE, z)
    wood = ((0, 0.20, mix(WOOD, RUST, 0.42)), (0.20, 0.42, mix(WOOD, BARK, 0.20)), (0.42, 0.74, WOOD), (0.74, 1, mix(WOOD, LT, 0.40)))
    for a, b, c in wood if not plain else ((0, 0.36, mix(WOOD, BARK, 0.24)), (0.36, 0.74, WOOD), (0.74, 1, mix(WOOD, LT, 0.40))):
        d.patch(sharp(rc), lambda t: (cone(t)[0] + 1, cone(t)[1]), a * PI, b * PI, c, 24 // n)
    for i in range(15 if fine else 5):  # the grain runs to the point
        m = 14 if fine else 4
        t = PI * (0.05 + 0.9 * (i + q.uniform(-0.3, 0.3)) / m)
        u0 = q.uniform(0.34, 0.55)
        u1 = min(0.93, u0 + q.uniform(0.2, 0.5))
        a, b = d.at(u0 * r / SLOPE, u0 * r, t), d.at(u1 * r / SLOPE, u1 * r, t)
        paper.fill(_ribbon([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), b], lambda w: (0.5 + 2.0 * sin(PI * w)) * max(0.6, r / 76)), mix(WOOD, BARK, 0.38 if t > PI * 0.4 or not fine else 0.55))
    ragged = [rc * (1 + (0.07 if i % 2 else -0.02) + q.uniform(-0.03, 0.03)) for i in range(15)]
    pick = lambda t: ragged[min(14, int(round(t / PI * 14)))]  # noqa: E731
    for a, b, c in ((0, 0.42, mix(LEAD, "#000000", 0.35)), (0.42, 0.72, LEAD), (0.72, 1, mix(LEAD, LT, 0.28))) if fine else ((0, 0.62, LEAD), (0.62, 1, mix(LEAD, LT, 0.28))):
        d.patch(sharp(0.2), lambda t: (pick(t) / SLOPE, pick(t)), a * PI, b * PI, c)
    if fine:
        d.patch(sharp(rc * 0.45), sharp(rc * 0.95), 0.60 * PI, 0.66 * PI, mix(LEAD, LT, 0.55), 4)
    for a, b, c in faces:
        d.patch(cone, lambda t: (g, _hex(t, r)), a, min(b, PI), c, 26 // n if b - a > 0.2 else 2)
    if fine:  # how thick the paint is, and the light on the edges
        for a, b, c in faces[1:]:
            d.patch(cone, lambda t: (cone(t)[0] + 3.4 * r / 76, cone(t)[1]), a, min(b, PI), mix(c, LT, 0.42), 26)
    e1, e2 = ROLL + PI / 3, ROLL + 2 * PI / 3
    top, far = lambda t: (cone(t)[0] + 9 * r / 76, cone(t)[1]), lambda t: (g, _hex(t, r))
    d.patch(top, far, e2 - 0.035, e2 + 0.035, mix(paint, LT, 0.50), 4)
    if fine:
        d.patch(top, far, e1 - 0.02, e1 + 0.02, mix(paint, LT, 0.16), 4)
    m = g - r / SLOPE
    if m > r * 0.8:
        for a, b in ((0.10, 0.56), (0.60, 0.66)):
            d.patch(lambda t: (r / SLOPE + m * a, _hex(t, r)), lambda t: (r / SLOPE + m * b, _hex(t, r)), e2 + 0.22, e2 + 0.40, mix(paint, LT, 0.62), 4)
    if eraser:
        _ferrule(d, g, band, r, faces, fine)
        _rubber(d, f, butt, r)
    elif k < 0:
        ring = lambda z, c: paper.fill([d.at(e + 0.5, _hex(2 * PI * i / 72, r) * z, 2 * PI * i / 72) for i in range(72)], c)  # noqa: E731
        ring(1, mix(paint, LT, 0.30))
        ring(0.93, mix(WOOD, BARK, 0.10))
        for z in (0.80, 0.64, 0.48):
            ring(z, mix(WOOD, BARK, 0.30))
            ring(z - 0.025, mix(WOOD, BARK, 0.10))
        paper.fill([d.at(e + 0.5, r * CORE, 2 * PI * i / 40) for i in range(40)], LEAD)
    else:  # dipped in white
        wet = max(r / SLOPE * 1.02, g - 30 * r / 72)
        for (a, b, _), c in zip(faces, ("#99A1AE", "#B9BFC9", "#F7F5F0", "#FFFFFF")):
            d.patch(lambda t: (wet, _hex(t, r)), lambda t: (g, _hex(t, r)), a, min(b, PI), c, 12)
    return d


def _ferrule(d: Rod, g: float, band: float, r: float, faces: Sequence[tuple[float, float, str]], fine: bool) -> None:
    for a, b, c in faces:
        d.patch(lambda t: (g - 12 * r / 76, _hex(t, r)), lambda t: (g + 9 * r / 76, _hex(t, r)), a, min(b, PI), mix(c, DK, 0.45), 12)
    d.tube(g, g + band, r, r, ((0, 1, mix(BRASS, DK, 0.42)),), 30)
    for x0, x1, k in ((0, 0.10, 1.02), (0.10, 0.20, 0.99), (0.20, 0.30, 1.02), (0.30, 0.70, 1.0), (0.70, 0.80, 1.02), (0.80, 0.90, 0.99), (0.90, 1, 1.02)) if fine else ((0, 0.24, 1.02), (0.30, 0.70, 1.0), (0.76, 1, 1.02)):
        d.tube(g + band * x0, g + band * x1, r * k, r * k, _round(BRASS if k > 0.995 else mix(BRASS, DK, 0.24), 0.55, 0.34))
        if fine:
            d.tube(g + band * x1 - 2, g + band * x1, r * k, r * k, ((0, 1, mix(BRASS, DK, 0.42)),), 20)
    for i in range(7 if fine else 0):
        t = PI * (0.12 + 0.76 * i / 6)
        d.patch(lambda a: (g + band * 0.40, r), lambda a: (g + band * 0.60, r), t - 0.10, t + 0.10, mix(BRASS, DK, 0.46), 4)
        d.patch(lambda a: (g + band * 0.40, r), lambda a: (g + band * 0.60, r), t + 0.05, t + 0.10, mix(BRASS, LT, 0.45), 3)


def _rubber(d: Rod, f: float, butt: float, r: float) -> None:
    n = 8
    prof = [(f, r * 0.90)] + [(f + butt * 0.55 + butt * 0.45 * sin(PI / 2 * i / n), r * 0.90 * (1 - 0.16 * (1 - cos(PI / 2 * i / n)))) for i in range(n + 1)]
    d.p.fill(_hull([d.at(*q, PI * i / 24) for q in prof[1:] for i in range(25)]), PINK)
    for a0, b0, c in _round(PINK, 0.40, 0.30):  # every tone is one piece, so no seam shows
        turn = [PI * (a0 + (b0 - a0) * i / 8) for i in range(9)]
        d.p.fill([d.at(*prof[0], t) for t in turn] + [d.at(*q, turn[-1]) for q in prof] + [d.at(*prof[-1], t) for t in turn[::-1]] + [d.at(*q, turn[0]) for q in prof[::-1]], c)
    d.tube(f, f + 7 * r / 76, r * 0.90, r * 0.90, ((0, 1, mix(PINK, DK, 0.34)),), 20)


def shadow(paper: Print, tip: Point, tilt: float, long: float, r: float = 76, *, dx: float | None = None, dy: float | None = None, color: str = SHADE) -> None:
    r = slim(long, r)
    dx, dy, back = 16 * r / 76 if dx is None else dx, 26 * r / 76 if dy is None else dy, 26 * r / 76
    d = Rod(paper, (tip[0] + dx, tip[1] + dy), tilt, r)
    paper.fill([d.flat(4, 0), d.flat(r / SLOPE, -r), *[d.flat(long - back + back * cos(a), r * 0.93 * sin(a)) for a in [-PI / 2 + PI * i / 16 for i in range(17)]], d.flat(r / SLOPE, r)], color)


def shaving(paper: Print, tip: Point, tilt: float, long: float, turns: int, paint: str = RED, big: float = 70, *, seed: int = 3, cast: bool = False, plain: bool = False) -> None:
    """One unbroken shaving: ``turns`` turns that take up exactly ``long``. ``cast`` lays only its shadow, ``plain`` leaves out the grain."""
    d, q, small = Rod(paper, tip, tilt, big, 0.30), random.Random(seed), big * 0.386
    d.side, step, z = 1, long / turns, big / 70
    n = 48 if big > 44 else 28
    jag = [(1 if i % 2 else -1) * q.uniform(0.5, 1.5) * z for i in range(n * turns + 1)]
    deep = step * 1.12

    def edge(i: int, w: float) -> Point:  # 0 is the painted rim, 1 the inner edge
        u = i / n
        s = min(1, u / 0.55, max(0.0, turns - u) / 0.35) ** 0.7
        k = w * max(0.02, s)
        r = big * (1 + 0.05 * sin(u * 2.3 + 1)) + (1.5 * jag[i] if w == 0 else 0) + (small - big) * k
        return d.at(u * step + deep * k + (2.0 * jag[i] if w == 0 else 0), max(4 * z, r + 5 * z * sin(PI * k)), (PI + 2 * PI * u) % (2 * PI))

    runs = [(h, t, range(int((t + h / 2) * n), int((t + h / 2 + 0.5) * n) + 1)) for t in range(turns) for h in (0, 1)]
    if cast:
        for _, _, span in runs:
            paper.fill([(x + 14 * z, y + 24 * z) for x, y in [edge(i, 0) for i in span] + [edge(i, 1) for i in reversed(span)]], SHADE)
        return
    order = sorted((r for r in runs if not r[0]), key=lambda r: -r[1]) + sorted((r for r in runs if r[0]), key=lambda r: r[1])
    for front, _, span in order:
        span = list(span)
        if plain:
            paper.fill([edge(i, 0) for i in span] + [edge(i, 1) for i in reversed(span)], mix(WOOD, LT, 0.10) if front else mix(WOOD, RUST, 0.42))
            if front:
                half = span[: len(span) // 2 + 1]  # the lower part, turned away from the light
                paper.fill([edge(i, 0) for i in half] + [edge(i, 1) for i in reversed(half)], mix(WOOD, BARK, 0.24))
        for a, b in zip(span, span[1:]) if not plain else ():
            up = (1 - cos((a + 0.5) / n * 2 * PI + PI)) / 2
            c = (mix(WOOD, BARK, 0.36), mix(WOOD, BARK, 0.14), mix(WOOD, LT, 0.16), mix(WOOD, LT, 0.42))[min(3, int(up * 4))] if front else mix(WOOD, RUST, (0.60, 0.46, 0.34, 0.26)[min(3, int((1 - up) * 4))])
            w = [0, 0.25, 0.5, 0.75, 1]
            paper.fill([edge(a, v) for v in w] + [edge(b, v) for v in w[::-1]], c)
        for i in span[1:-1]:
            if i % 3 == 0 and not plain:
                w0, w1 = q.uniform(0.22, 0.4), q.uniform(0.6, 0.95)
                paper.fill(_ribbon([edge(i, w0), edge(i, (w0 + w1) / 2), edge(i, w1)], lambda v: (0.4 + 1.5 * sin(PI * v)) * max(0.6, z)), mix(WOOD, BARK, 0.40 if front else 0.62))
        rim = paint if front else mix(paint, DK, 0.34)
        wave = lambda i: 0.045 + 0.13 * abs(sin(3 * (PI + 2 * PI * i / n) - 3 * ROLL)) ** 0.8  # noqa: E731
        paper.fill([edge(i, 0) for i in span] + [edge(i, wave(i)) for i in reversed(span)], rim)
        if not plain:
            paper.fill(_ribbon([edge(i, 0) for i in span], 2.4 * z), mix(rim, LT, 0.45 if front else 0.15))
            paper.fill(_ribbon([edge(i, 1) for i in span], 2.0 * z), mix(LEAD, WOOD, 0.35))


def crumbs(paper: Print, spots: Sequence[tuple[float, float, float, float, str]]) -> None:
    """Loose bits: x, y, how it is turned, how big, colour."""
    for x, y, a, z, c in spots:
        paper.fill([(x + z * u * cos(a) - z * v * sin(a), y + z * u * sin(a) + z * v * cos(a)) for u, v in ((-1, -0.3), (0.2, -0.55), (1, 0.1), (0.1, 0.5))], c)


def ghost(paper: Print, tip: Point, tilt: float, to: float, r: float = 76, *, long: float = 0, ticks: int = 0, side: int = 1, width: float = 3.2, color: str = LINE) -> None:
    """The outline of the pencil as it was when new, drawn from its point as far as ``to``; ``ticks`` parts are marked along ``long``."""
    d, r = Rod(paper, tip, tilt, r), r + 9 * r / 76
    long = long or to
    for (u0, v0), (u1, v1) in (((-4, 0), (r / SLOPE - 4, -r)), ((r / SLOPE - 10, -r), (to, -r)), ((-4, 0), (r / SLOPE - 4, r)), ((r / SLOPE - 10, r), (to, r))):
        if u1 <= u0:
            continue
        paper.fill(_ribbon([d.flat(u0 + (u1 - u0) * i / 24, v0 + (v1 - v0) * i / 24 + 0.014 * r * sin(i * 0.55 + v0 * 0.1)) for i in range(25)], lambda t: width * (0.9 + 0.25 * sin(9 * t))), color)
    for i in range(ticks + 1 if ticks else 0):
        tall = 0.40 if ticks <= 12 or i % 10 == 0 else 0.22
        paper.fill(_ribbon([d.flat(long * i / ticks, side * r * 1.12), d.flat(long * i / ticks, side * r * (1.12 + tall))], width if ticks <= 40 else 2), color)


def sharpener(p: Print, x0: float, y0: float, tilt: float, k: float = 1.0, *, cast: bool = False) -> None:
    """A metal sharpener: a wedge with the hole at its left end, a slanting blade and a screw on top; ``cast`` lays only its shadow."""
    ex, ey, ez = (cos(tilt), -sin(tilt) * .92), (.42, .60), (0, -.84)
    f = lambda x, y, z: (x0 + k * (x * ex[0] + y * ey[0] + z * ez[0]), y0 + k * (x * ex[1] + y * ey[1] + z * ez[1]))
    L = 176; side = lambda x: 60 - 6 * x / L - 12 * sin(PI * min(1, max(0, (x - 26) / (L - 52)))) ** .8
    high = lambda x: 96 - 24 * x / L
    X = [L * i / 32 for i in range(33)]; poly = lambda pts, c: p.fill([f(*q) for q in pts], c)
    if cast:
        p.fill([(a + 15 * k, b + 13 * k) for a, b in [f(x, -side(x), 0) for x in X] + [f(x, side(x), 0) for x in X[::-1]]], SHADE)
        p.fill([(a + 10 * k, b + 8 * k) for a, b in [f(x, side(x), 0) for x in X] + [f(x, side(x), 30) for x in X[::-1]]], SHADE); return
    A, B, C, D = "#B2BCC8", "#8792A0", "#5F6875", "#454D59"
    poly([(x, side(x), 0) for x in X] + [(x, side(x), high(x)) for x in X[::-1]], B)
    for i in range(11):
        x = 36 + i * 10.4; poly([(x, side(x), 8), (x + 4.6, side(x + 4.6), 8), (x + 4.6, side(x + 4.6), high(x) - 9), (x, side(x), high(x) - 9)], C)
        poly([(x + 4.6, side(x + 4.6), 8), (x + 6.4, side(x + 6.4), 8), (x + 6.4, side(x + 6.4), high(x) - 9), (x + 4.6, side(x + 4.6), high(x) - 9)], "#A5AEB9")
    s0 = side(0); poly([(0, -s0, 0), (0, s0, 0), (0, s0, high(0)), (0, -s0, high(0))], C)
    hole = lambda r, dy=0: [(0, dy + r * cos(a), 48 + r * sin(a)) for a in [2 * PI * i / 48 for i in range(48)]]
    poly(hole(44), "#99A3AF"); poly(hole(40), "#20242C")
    poly([(0, 40 * cos(a), 48 + 40 * sin(a)) for a in [PI + PI * i / 20 for i in range(21)]] + [(0, 40 * cos(a), 48 + 27 * sin(a)) for a in [2 * PI - PI * i / 20 for i in range(21)]], "#59616D")
    poly([(x, -side(x), high(x)) for x in X] + [(x, side(x), high(x)) for x in X[::-1]], A)
    poly([(x, side(x), high(x)) for x in X] + [(x, side(x) - 3.4, high(x)) for x in X[::-1]], "#E9EDF1")
    poly([(0, -s0, high(0)), (0, s0, high(0)), (3.4, s0, high(0)), (3.4, -s0, high(0))], "#E9EDF1")
    up = lambda x, y, z=0: (x, y, high(x) + z)
    poly([up(16, -4), up(14, 34), up(150, 10), up(150, -4)], D)
    poly([up(14, 34), up(150, 10), up(150, 6), up(14, 27)], "#737D8A")
    P = [(10, 9), (158, -5), (150, -40), (4, -31)]
    poly([up(x, y) for x, y in P] , "#6E7885")
    poly([up(x, y, 6) for x, y in P], "#DDE3E9")
    poly([up(*P[0], 6), up(*P[1], 6), up(*P[1], 1), up(*P[0], 1)], "#7C8693")
    poly([up(10, 9, 6), up(158, -5, 6), up(157, -12, 6), up(9, 1, 6)], "#FFFFFF")
    poly([up(96, -36, 6), up(112, -37.3, 6), up(118, -8.6, 6), up(102, -7, 6)], "#F1F4F7")
    disc = lambda r, z, dx=0: [up(76 + r * cos(a), -18 + r * sin(a), z) for a in [2 * PI * i / 36 for i in range(36)]]
    poly(disc(17, 6), "#8E98A5"); poly(disc(15.5, 8), mix(BRASS, DK, .35)); poly(disc(15.5, 12), BRASS); poly(disc(12, 12), mix(BRASS, LT, .30))
    poly([up(76 + a * cos(.9) - b * sin(.9), -18 + a * sin(.9) + b * cos(.9), 12) for a, b in ((-13, -2.4), (13, -2.4), (13, 2.4), (-13, 2.4))], "#6A4E1C")




# ---------------------------------------------------------------- what goes with it


def stroke(paper: Print, points: Sequence[Point], width: float = 7, color: str = LEAD) -> None:
    """A line drawn by hand: a little thicker here, a little thinner there, and with ends that taper."""
    far = sum(math.dist(a, b) for a, b in zip(points, points[1:])) / width
    taper = max(1.5, far * 0.25)
    paper.fill(_ribbon(points, lambda t: width * (0.90 + 0.10 * sin(far * t * 0.21) + 0.06 * sin(far * t * 0.53 + 1)) * min(1, 0.5 + taper * t, 0.5 + taper * (1 - t))), color)


def loops(a: Point, b: Point, turns: int, r: float) -> list[Point]:
    """A line from ``a`` to ``b`` that curls ``turns`` times on the way."""
    n = 40 * (turns + 1)
    long, tilt = math.dist(a, b), math.atan2(b[1] - a[1], b[0] - a[0])
    out = []
    for i in range(n + 1):
        u, t = i / n, 2 * PI * (turns + 1) * i / n
        grow = min(1, u * 5, (1 - u) * 5)
        x, y = long * u - r * 1.05 * grow * sin(t), -r * grow * (1 - cos(t))
        out.append((a[0] + x * cos(tilt) - y * sin(tilt), a[1] + x * sin(tilt) + y * cos(tilt)))
    return out


_ZHENG = (((-0.44, -0.42), (0.44, -0.46)), ((0.02, -0.44), (0.0, 0.44)), ((0.02, 0.0), (0.36, -0.03)), ((-0.30, -0.08), (-0.28, 0.44)), ((-0.50, 0.46), (0.52, 0.42)))


def tally(paper: Print, count: int, box: Box, *, across: int = 4, first: int = 0, color: str = BRICK, pale: str = LINE, seed: int = 5) -> int:
    """Counting by hand: every stroke is one and five of them make the character 正; the ``first`` strokes are paler."""
    if count < 1 or not 0 <= first <= count or across < 1:
        raise PencilError("正字至少要画一笔，颜色浅的笔数不能比总数多")
    x, y, w, h = box
    rows, q = math.ceil(math.ceil(count / 5) / across), random.Random(seed)
    cell, row = w / across, h / rows
    size = min(cell, row) * 0.74
    if size < 24:
        raise PencilError("正字太小，看不清；放宽 box，或者每行多放几个")
    for i in range(count):
        n, part = divmod(i, 5)
        cx, cy = x + cell * (n % across + 0.5), y + row * (n // across + 0.5)
        (a, b), (c, d) = _ZHENG[part]
        a, b, c, d = (v + q.uniform(-0.02, 0.02) for v in (a, b, c, d))
        mid = ((a + c) / 2 + 0.012, (b + d) / 2 - 0.02)
        stroke(paper, bend((cx + a * size, cy + b * size), (cx + mid[0] * size, cy + mid[1] * size), (cx + mid[0] * size, cy + mid[1] * size), (cx + c * size, cy + d * size), 12), size * 0.10, pale if i < first else color)
    return count


def holder(paper: Print, tip: Point, tilt: float, long: float, out: float, paint: str = BLUE, r: float = 46) -> None:
    """A stub in a metal holder: ``out`` of the pencil shows, the rest of ``long`` is the holder."""
    d = pencil(paper, tip, tilt, out + 30, paint, r, eraser=False)
    steel, wide = "#A9B3BF", r * 1.13
    d.tube(out, out + 12, wide * 0.98, wide * 1.04, _round(steel, 0.6, 0.45))
    d.tube(out + 12, out + 190, wide, wide, _round(steel, 0.6, 0.4))
    d.patch(lambda t: (out + 30, wide), lambda t: (out + 180, wide), 0.47 * PI, 0.53 * PI, "#4A525E", 4)
    d.tube(out + 74, out + 104, wide * 1.12, wide * 1.12, _round("#C6CED7", 0.7, 0.5))
    d.tube(out + 104, out + 109, wide * 1.12, wide * 1.12, ((0, 1, "#59626E"),), 20)
    d.tube(out + 190, out + 214, wide, wide * 0.8, _round("#8E98A5", 0.5, 0.4))
    d.tube(out + 214, long - 14, wide * 0.8, wide * 0.72, _round("#33404F", 0.3, 0.4), 20)
    d.tube(long - 14, long, wide * 0.72, wide * 0.5, _round("#33404F", 0.3, 0.4), 20)


def sheet(paper: Print, box: Box, *, color: str = WHITE, lines: int = 0, turn: float = 0, margin: float = 26, seed: int = 2) -> Turned:
    """A sheet of paper with its shadow; ``lines`` rows of writing nobody has to read."""
    x, y, w, h = box
    q, p = random.Random(seed), Turned(paper, x + w / 2, y + h / 2, 1, turn)
    p.fill([(-w / 2 + 8, -h / 2 + 12), (w / 2 + 8, -h / 2 + 12), (w / 2 + 8, h / 2 + 12), (-w / 2 + 8, h / 2 + 12)], SHADE)
    p.fill([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], color)
    for i in range(lines):
        top, long = -h / 2 + margin + i * (h - 2 * margin) / max(1, lines - 1), (w - 2 * margin) * q.uniform(0.62, 1)
        p.fill(_ribbon([(-w / 2 + margin + long * k / 30, top + 2.2 * sin(k * 1.7 + i)) for k in range(31)], 4), "#B9C0C8")
    return p


def tin(paper: Print, box: Box, color: str = "#8792A0") -> None:
    """An open pencil tin seen from above."""
    x, y, w, h = box
    paper.fill(_slab(x + 8, y + 13, w, h, 20), SHADE)
    paper.fill(_slab(x, y, w, h, 20), color)
    paper.fill(_slab(x + 4, y + 4, w - 8, h - 8, 17), mix(color, LT, 0.55))
    paper.fill(_slab(x + 11, y + 11, w - 22, h - 22, 12), mix(color, DK, 0.42))
    paper.fill(_slab(x + 11, y + 22, w - 22, h - 33, 12), mix(color, DK, 0.18))


# ---------------------------------------------------------------- numbers


def run(paper: Print, count: int, left: float, box: Box, *, paint: str = RED, ticks: int | None = None, width: float = 3.2, plain: bool = False) -> tuple[float, float, float]:
    """One pencil out of ``count`` parts with ``left`` still there: the outline shows how long it was, and the shaving turns once
    for every tenth that has been used. Returns where its point is, the middle of the pencil and its radius."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= left <= count:
        raise PencilError("一共 1–100 份，剩下的不能比一共的多")
    r = min(76.0, h * 0.31, w * 0.075)
    if r < 16:
        raise PencilError("地方太小，铅笔看不清；把 box 放大")
    x, w = x + 8, w - 26
    axis, gone = y + (h - r * 0.62) / 2, w * (1 - left / count)
    turns = max(1, round((1 - left / count) * 10)) if left < count else 0
    if turns:
        big = min(r * 0.90, gone / turns * 0.95)
        curl = max(1.0, min(gone - big * 0.3, (w - big * 0.9) / (1 + 0.8 / turns)))  # it stays inside even when nothing is left
        shaving(paper, (x + big * 0.3, axis), 0, curl, turns, paint, big, cast=True)
    if left:
        shadow(paper, (x + gone, axis), 0, w - gone, r)
    ghost(paper, (x, axis), 0, w if not left else gone + slim(w - gone, r) / SLOPE * 0.86, r, long=w, ticks=count if ticks is None else ticks, width=width)
    if turns:
        shaving(paper, (x + big * 0.3, axis), 0, curl, turns, paint, big, plain=plain)
    if left:
        pencil(paper, (x + gone, axis), 0, w - gone, paint, r, plain=plain)
    return x + gone, axis, r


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


def bars(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, full: float | None = None, paints: Sequence[str] | None = None, ticks: int = 0, eraser: bool = False) -> list[Point]:
    """Pencils standing on one line, each as long as its number; ``full`` also draws how long a new one is. Returns the points."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) < 0 or max(values) <= 0:
        raise PencilError("要 2–7 个不小于 0 的数，至少一个大于 0")
    if full is not None and full < max(values):
        raise PencilError("full 是一支新铅笔的长度，不能比最大的数还小")
    step, top = w / len(values), full or max(values)
    r = min(44.0, step * 0.24, h * 0.10)
    if r < 12:
        raise PencilError("铅笔太细，看不清；少放几支，或者把 box 放大")
    foot, out, sheets = y + h, [], []
    high = h - r * 0.4
    paper.rect(x, foot - 3, w, 3, LINE)
    foot -= 3
    for i, v in enumerate(values):
        mid, long, paint = x + step * (i + 0.5), high * v / top, paints[i] if paints else RED if i + 1 == focus or focus is None else BLUE
        page = Print()
        if full is not None:
            ghost(page, (mid, foot - high), -PI / 2, high - 4, r, long=high, ticks=ticks, side=-1, width=2.4)
        if long > 4:
            shadow(page, (mid, foot - long), -PI / 2, long, r, dx=10, dy=0)
            pencil(page, (mid, foot - long), -PI / 2, long, paint, r, eraser=eraser)
        sheets.append(page)
        out.append((mid, foot - long))
    side_by_side(paper, sheets)
    return out


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None, paint: str = RED) -> list[Point]:
    """One line drawn from step to step: a ring for each, filled when the line has got there, and the pencil at the one that matters."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PencilError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PencilError("focus 是第几步，从 1 数起")
    if h < 130 or w / count < 60:
        raise PencilError("地方太小，铅笔放不下；把 box 放大")
    cell, at = w / count, focus or count
    dot = min(17.0, cell * 0.12)
    line = y + h - dot * 2.2
    wave = lambda u: line + 5 * sin(u / cell * 2.6 + 0.8)  # noqa: E731
    spots = [(x + cell * (i + 0.5), wave(cell * (i + 0.5))) for i in range(count)]
    end = cell * (at - 0.5)
    for i in range(int((w - end) / 22)):  # the part that has not been drawn yet
        u = end + 22 * (i + 0.5)
        if u < w - cell * 0.2:
            paper.fill(_ribbon([(x + u, wave(u)), (x + u + 9, wave(u + 9))], 3), "#A7AEB7")
    with paper.apart():
        for i, (px, py) in enumerate(spots, 1):
            paper.fill(_oval(px, py, dot), LEAD if i <= at else LINE, 0)
            if i > at:
                paper.fill(_oval(px, py, dot - 3.4), PAPER, 1)
    start = cell * 0.2
    stroke(paper, [(x + start + (end - start) * i / 80, wave(start + (end - start) * i / 80)) for i in range(81)], 7)
    px, py = spots[at - 1]
    long = min((h - dot * 3) / 0.88, w * 0.62)
    reach = long * 0.62 + 1.7 * min(46.0, long * 0.105)
    right = px + reach < x + w
    r, tilt = min(46.0, long * 0.105), math.radians(52 if right else 128)
    if not right and px - reach < x:
        long, tilt = min(long, (h - dot * 3) / 1.08), PI / 2 * 0.98
    tip = (px, py - dot * 0.5)
    shadow(paper, tip, tilt, long, r, dx=r * 0.5, dy=0)
    pencil(paper, tip, tilt, long, paint, r, plain=True)
    return spots
