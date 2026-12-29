"""An hourglass: one layer of sand is one share, every layer has the same area, and nothing is lost on the way down.

``hourglass`` draws one with so many layers above and the rest below; ``level`` finds how high the sand must stand for that,
from the inside of the glass. ``tubes`` compares numbers by how high the sand stands, ``steps`` runs one glass out after the
other, ``grains`` counts single grains, ``cup`` waits next to it. Everything is a flat polygon, so nothing needs a gradient,
a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from bisect import bisect_right
from collections.abc import Sequence
from functools import lru_cache
from math import cos, pi, radians, sin, sqrt, tan

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]

WALL, SHADE, GLOW = "#F0B9A3", "#E09F88", "#F6CBB8"
TABLE, TABLE2, EDGE = "#C4644B", "#A54D38", "#D98169"
WOOD, WOOD_L, WOOD_D, WOOD_DD, GRAIN = "#6B3524", "#97563A", "#4A2218", "#34160F", "#582A1C"
TEAL, TEAL2, TEAL_D, TEAL2_D = "#0F6A68", "#2A8782", "#0A5150", "#1B6B68"
IVORY, IVORY2, IVORY_D, IVORY2_D = "#FFF4DC", "#EFD9B0", "#E9D2AE", "#D7BB8C"
GLASS, GLASS_D, RIM, RIM_D, WHITE = "#F9DACB", "#EFC2AE", "#FFF1E8", "#C98F7C", "#FFFFFF"
INK, ACCENT = "#3A1710", "#0B4F4E"

# One hourglass, 590 high and 428 wide, with its axis at x = 0; ``_Placed`` puts it on the page.
HIGH, WIDE = 590, 428
ROOM, SILL = 1.10, 0.071  # with the round edges it takes so much height, and so much of it is under the foot
FULL = 0.80  # all the sand fills so much of one bulb
MOST = 30  # layers in one glass
CX, EYE, TILT = 0, 215, 0.00045
TOP0, TOP1, BOT0, BOT1, NECK = 50, 92, 598, 640, 345
DISC, RING = 212, 184
REPOSE, DIP = radians(32), radians(20)
LOW = [(0, 98), (0.05, 112), (0.15, 131), (0.29, 143), (0.44, 139), (0.60, 113), (0.75, 75), (0.87, 41), (0.95, 20), (1, 12.5)]
BASE = {-1: 108, 1: 582}


class HourglassError(ValueError):
    """The sand cannot be poured like this; the message says what to change."""


def tip(y: float) -> float:
    return TILT * (y - EYE)


@lru_cache(None)
def outer(u):
    """Radius of the glass outside; u = 0 at the collar, 1 at the waist."""
    xs = [a for a, _ in LOW]; i = min(max(bisect_right(xs, u) - 1, 0), len(LOW) - 2)
    slope = lambda k: (LOW[min(k + 1, len(LOW) - 1)][1] - LOW[max(k - 1, 0)][1]) / (xs[min(k + 1, len(LOW) - 1)] - xs[max(k - 1, 0)]) if k < len(LOW) - 1 else 0
    h = xs[i + 1] - xs[i]; s = (u - xs[i]) / h
    return (2*s**3 - 3*s*s + 1) * LOW[i][1] + (s**3 - 2*s*s + s) * h * slope(i) + (3*s*s - 2*s**3) * LOW[i + 1][1] + (s**3 - s*s) * h * slope(i + 1)


def where(y): b = BASE[1 if y >= NECK else -1]; return min(1, max(0, (y - b) / (NECK - b)))
def ro(y): return outer(round(where(y), 5))
def ri(y):
    """Radius inside: the wall is about 6 thick and more towards the waist, where only a small hole is left."""
    d = (ro(y + 1) - ro(y - 1)) / 2
    return max(3.0, ro(y) - 6 * sqrt(1 + min(d * d, 4)) - 4 * max(0, (where(y) - .86) / .14) ** 2)


def area(s: Sequence[Point]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(s, [*s[1:], s[0]]))) / 2


def both(half: Sequence[Point]) -> list[Point]:
    return [*half, *((-x, y) for x, y in half[::-1])]


def pile(h):
    """The heap below: its tip at h, sliding down on both sides until it meets the glass."""
    b = BASE[1]; w = ri(b); base = lambda x: b + tip(b) * sqrt(max(0, w*w - x*x))
    out, x = [], 0.0
    while True:
        y = h + tan(REPOSE) * (sqrt(x*x + 64) - 8)
        if y >= b or x >= ri(y): break
        out.append((x, y)); x += 1.5
    if y >= b:
        while y < base(x): out.append((x, y)); x += 1.5; y = h + tan(REPOSE) * (sqrt(x*x + 64) - 8)
    else:
        while y < b: out.append((ri(y), y)); y += 3
        x = w
    return both(out + [(x * (1 - k / 16), base(x * (1 - k / 16))) for k in range(17)])


def bowl(h):
    """The sand above: sunk to h in the middle, rising to the glass."""
    out, x = [], 0.0
    while True:
        y = h - tan(DIP) * (sqrt(x*x + 100) - 10)
        if x >= ri(y): break
        out.append((x, y)); x += 1.0
    while y < NECK: out.append((ri(y), y)); y += 2.5
    return both(out + [(ri(NECK), NECK)])


@lru_cache(None)
def total() -> float:
    return FULL * sum(ri(NECK + 0.5 * k) for k in range(int((BASE[1] - NECK) * 2) + 1))


@lru_cache(None)
def level(kind: str, share: float) -> float:
    """How high ``share`` of all the sand stands, in the ``bowl`` above or as the ``pile`` below."""
    shape, want = {"pile": pile, "bowl": bowl}[kind], share * total()
    low, high = (NECK + 4, BASE[1] + 14) if kind == "pile" else (BASE[-1] + 10, NECK - 0.5)
    for _ in range(40):
        middle = (low + high) / 2
        if area(shape(middle)) > want:
            low = middle
        else:
            high = middle
    return low


def surf(p, x, prof, a, b, c, n=26):
    """A strip of something turned on a lathe, from angle a to b (0 faces us); prof is (height, radius)."""
    at = lambda y, r, k: (x + r * sin(k), y + tip(y) * r * cos(k))
    arc = lambda q: [at(*q, a + (b - a) * i / n) for i in range(n + 1)]
    p.fill(arc(prof[0]) + [at(*q, b) for q in prof[1:-1]] + arc(prof[-1])[::-1] + [at(*q, a) for q in prof[-2:0:-1]], c)


def _hull(points: Sequence[Point]) -> list[Point]:
    points, out = sorted(set(points)), []
    for half in (points, points[::-1]):
        part: list[Point] = []
        for q in half:
            while len(part) > 1 and (part[-1][0] - part[-2][0]) * (q[1] - part[-2][1]) - (part[-1][1] - part[-2][1]) * (q[0] - part[-2][0]) <= 0:
                part.pop()
            part.append(q)
        out += part[:-1]
    return out


def _oval(x: float, y: float, a: float, b: float, n: int = 40) -> list[Point]:
    return [(x + a * cos(2 * pi * i / n), y + b * sin(2 * pi * i / n)) for i in range(n)]


def disc(p, x, y, r, c): p.fill(_oval(x, y, r, max(.6, abs(tip(y)) * r), 80), c)


def wood(p, x, prof, light=(-1.0, -.55), dark=.55, tones=(WOOD, WOOD_L, WOOD_D, WOOD_DD)):
    q = pi / 2
    surf(p, x, prof, -q, q, tones[0]); surf(p, x, prof, dark, q, tones[2]); surf(p, x, prof, 1.12, q, tones[3])
    surf(p, x, prof, *light, tones[1])


def _grain(p, x, y0, y1, r, seed):
    q = random.Random(seed)
    for _ in range(11):
        y, a = q.uniform(y0 + 3, y1 - 4), q.uniform(-1.4, .9); w = q.uniform(.12, .4)
        surf(p, x, [(y, r), (y + 1.5, r)], a, a + w, GRAIN if a > -.95 else WOOD, 8)


def bead(y, half, r, n=8, neck=.62):
    """One turned bead, out from the neck to r and back."""
    return [(y - half * cos(pi * k / n), r * (neck + (1 - neck) * sin(pi * k / n) ** .7)) for k in range(n + 1)]


RIMS = bead(TOP0 + 12, 12, DISC + 2, 10, .962) + [(TOP0 + 25, DISC - 9), (TOP0 + 28, DISC - 9)] + bead(TOP1 - 7, 7, DISC - 3, 8, .955)
FEET = bead(BOT0 + 7, 7, DISC - 3, 8, .955) + [(BOT0 + 15, DISC - 9), (BOT0 + 18, DISC - 9)] + bead(BOT1 - 11, 11, DISC + 2, 10, .962)
POST = [(0, 13), (.026, 13), (.031, 8.5), (.04, 8.5)] + bead(.072, .028, 15.8) + [(.107, 7.6), (.125, 7.8), (.15, 9.2), (.18, 11.0), (.21, 12.4), (.25, 13), (.29, 12.7), (.33, 11.5), (.37, 10), (.41, 8.6), (.45, 7.6)] + [q for q in bead(.5, .042, 14.2) if q[0] < .5001]
POST += [(1 - a, b) for a, b in POST[-2::-1]]
STAND = [(radians(a), RING * cos(radians(a)), RING * sin(radians(a))) for a in (24, 144, 264)]


def ends(z): return TOP1 + tip(TOP1) * z, BOT0 + tip(BOT0) * z


def spindle(p, x, z, tones=(WOOD, WOOD_L, WOOD_D, WOOD_DD)):
    a, b = ends(z)
    prof = [(a + (b - a) * u, r) for u, r in POST]
    wood(p, x, prof, (-.95, -.35), .35, tones)
    for u in (.105, .455, .545, .895): surf(p, x, [(a + (b - a) * u - 1, 9), (a + (b - a) * u + 1, 9)], -pi/2, pi/2, tones[3], 6)


def band(f, g, y0, y1, step=2.0):
    """What lies between two upright curves."""
    n = max(2, int((y1 - y0) / step)); ys = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    return [(CX + f(y), y) for y in ys] + [(CX + g(y), y) for y in ys[::-1]]


def _plates(p, detail):
    q = pi / 2

    prof = FEET
    wood(p, CX, prof, (-1.05, -.72), .7); _grain(p, CX, BOT0 + 20, BOT1 - 1, DISC + 1, 5) if detail > 1 else None; surf(p, CX, [(BOT0 + 14.5, DISC - 9), (BOT0 + 18, DISC - 9)], -q, q, WOOD_DD)
    disc(p, CX, BOT0, DISC - 10, WOOD_L); disc(p, CX, BOT0, DISC - 14, "#83472F")
    for r in () if detail < 2 else (176, 158, 140): p.fill([(CX + r * cos(a), BOT0 + tip(BOT0) * r * sin(a)) for a in [.2 + 2.6 * k / 40 for k in range(41)]] + [(CX + r * cos(a), BOT0 + tip(BOT0) * r * sin(a) - 1.4) for a in [2.8 - 2.6 * k / 40 for k in range(41)]], "#74402B")

    prof = RIMS
    disc(p, CX, TOP1, DISC - 10, WOOD_DD)
    wood(p, CX, prof, (-1.05, -.72), .7); _grain(p, CX, TOP0 + 1, TOP1 - 20, DISC + 1, 9) if detail > 1 else None; surf(p, CX, [(TOP0 + 24.5, DISC - 9), (TOP0 + 28, DISC - 9)], -q, q, WOOD_DD)


def _glass_back(p, detail):
    a, b = BASE[-1] - 6, BASE[1]
    full = band(lambda y: -ro(y), ro, a, b)
    foot = [(CX + ro(b) * cos(k), b + tip(b) * ro(b) * sin(k)) for k in [pi * i / 40 for i in range(41)]]
    p.fill(full, RIM_D); p.fill(foot, RIM_D)
    p.fill(band(lambda y: -ro(y) + 1.6, lambda y: ro(y) - 1.6, a, b), GLASS_D)
    p.fill(band(lambda y: -ri(y), ri, a, b), GLASS); p.fill([(CX + (x - CX) * ri(b) / ro(b), y) for x, y in foot], GLASS)
    if detail < 1: return

    _, x, z = STAND[2]; t0, t1 = ends(z); W = [mix(c, GLASS, k) for c, k in ((WOOD, .60), (WOOD_L, .66), (WOOD_D, .50))]
    def wide(y):
        u = (y - t0) / (t1 - t0); i = max(1, min(len(POST) - 1, bisect_right([q[0] for q in POST], u))); (u0, r0), (u1, r1) = POST[i - 1], POST[i]
        return 1.2 * (r0 + (r1 - r0) * (u - u0) / ((u1 - u0) or 1))
    keep = lambda v, y: max(-ri(y), min(ri(y), v))
    mid = lambda y: x * (1 + .35 * ri(y) / 140)
    for lo, hi, c in ((-1, 1, W[0]), (.35, 1, W[2]), (-.8, -.35, W[1])):
        for y0, y1 in ((a, NECK - 12), (NECK + 12, b)):
            p.fill(band(lambda y: keep(mid(y) + lo * wide(y), y), lambda y: keep(mid(y) + hi * wide(y), y), y0, y1, 1.5), c)


def _glass_front(p, detail):
    a, b = BASE[-1] - 6, BASE[1]

    for y0, y1, s in ((116, 262, 1), (412, 572, 1)):
        w = lambda y: 7 * sin(pi * (y - y0) / (y1 - y0)) ** .7
        p.fill(band(lambda y: ri(y) - 5 - w(y), lambda y: ri(y) - 5, y0, y1), "#FBE6DB")
    p.fill(band(lambda y: -ro(y) + 1.6, lambda y: -ro(y) + 4.6, a, b), RIM)
    p.fill(band(lambda y: ro(y) - 3.4, lambda y: ro(y) - 1.6, a, b), RIM)
    if detail < 1:
        p.fill(band(lambda y: -.76 * ri(y), lambda y: -.60 * ri(y), 140, 232), WHITE)
        return

    for y0, y1 in ((134, 236), (420, 512)):
        for u0, u1 in ((-.80, -.70), (-.67, -.54)):
            m = (y0 + y1) / 2; cut = 10 if u0 < -.7 else 0
            for q0, q1 in ((y0 + cut, m - 2), (m + 2, y1 - cut * 1.4)):
                p.fill(band(lambda y: u0 * ri(y), lambda y: u1 * ri(y), q0, q1), WHITE)

    thick = lambda y: .20 * (ro(y) - ri(y)) * cos((y - NECK) / 34 * pi / 2) + .1
    for s in (-1, 1): p.fill(band(lambda y: s * ((ro(y) + ri(y)) / 2 - thick(y)), lambda y: s * ((ro(y) + ri(y)) / 2 + thick(y)), NECK - 34, NECK + 34), WHITE)


def _cup(p, x, y, k, full):
    rim, foot = y - 78 * k, y - 6 * k
    p.fill(_oval(x + 34 * k, y + 3, 92 * k, 15 * k, 50), TABLE2)
    disc(p, x, y - 2, 78 * k, IVORY_D); disc(p, x, y - 6, 78 * k, IVORY); disc(p, x + 3, y - 5, 52 * k, IVORY_D)
    p.fill(_ribbon([(x + (44 + 34 * sin(a)) * k, y - (48 - 24 * cos(a)) * k) for a in [pi * i / 24 for i in range(25)]], 10 * k), IVORY_D)
    for sx, lean in () if not full else ((-14, 1), (14, 1)):
        p.fill(_ribbon([(x + sx * k + lean * 9 * k * sin(2.1 * pi * i / 40), rim - (12 if sx < 0 else 24) * k - 74 * k * i / 40) for i in range(41)], lambda u: .4 + 8 * k * sin(pi * u) ** .8), GLOW)
    surf(p, x, [(foot - 3 * k, 30 * k), (foot + 3 * k, 30 * k)], -pi/2, pi/2, IVORY2_D)
    high = foot - rim; prof = [(rim + high * i / 14, (54 - 24 * (i / 14) ** 2.6) * k) for i in range(15)]
    surf(p, x, prof, -pi/2, pi/2, IVORY); surf(p, x, prof, .5, pi/2, IVORY_D); surf(p, x, prof, 1.05, pi/2, IVORY2_D)
    surf(p, x, [(rim + 11 * k, 54 * k), (rim + 20 * k, 53.6 * k)], -pi/2, pi/2, TEAL); surf(p, x, [(rim + 11 * k, 54 * k), (rim + 20 * k, 53.6 * k)], .5, pi/2, TEAL_D)
    disc(p, x, rim, 54 * k, WHITE); disc(p, x, rim + 1.5, 49 * k, WOOD_D if full else IVORY_D)


# ---------------------------------------------------------------- on the page


def _thin(points: Sequence[Point], slack: float = 0.22) -> list[Point]:
    """The same outline without the points nobody would miss."""
    if len(points) < 8:
        return list(points)
    keep, todo = {0, len(points) - 1}, [(0, len(points) // 2), (len(points) // 2, len(points) - 1)]
    keep.add(len(points) // 2)
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        (x0, y0), (x1, y1) = points[a], points[b]
        long = math.hypot(x1 - x0, y1 - y0)
        off = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / long if long > 1e-9 else math.hypot(x - x0, y - y0) for x, y in points[a + 1 : b]]
        worst = max(range(len(off)), key=off.__getitem__)
        if off[worst] > slack:
            keep.add(a + 1 + worst)
            todo += [(a, a + 1 + worst), (a + 1 + worst, b)]
    return [points[i] for i in sorted(keep)]


class _Placed:
    """Takes the drawing of one hourglass and sets it down with its foot at (x, y), ``k`` times as large; ``lying`` tips it over."""

    def __init__(self, paper: Print, x: float, y: float, k: float, lying: bool = False) -> None:
        self.paper, self.x, self.y, self.k, self.lying = paper, x, y, k, lying

    def at(self, x: float, y: float) -> Point:
        u, v = x * self.k, (y - BOT1) * self.k
        return (self.x - v, self.y + u - (DISC + 2) * self.k) if self.lying else (self.x + u, self.y + v)

    def fill(self, points: Sequence[Point], color: str) -> None:
        shape = _thin([self.at(*p) for p in points])
        if len(shape) > 2:
            self.paper.fill(shape, color)


def _layers(p: _Placed, parts: int, left: int, colors: tuple[str, ...], lit: bool) -> None:
    """The sand itself: every layer takes the same area away from the glass."""
    old, old2, old_d, old2_d = (TEAL, TEAL2, TEAL_D, TEAL2_D) if lit else (IVORY, IVORY2, IVORY_D, IVORY2_D)
    for k in range(left, 0, -1):
        s = bowl(level("bowl", k / parts))
        p.fill(s, (old, old2)[k % 2 == 0])
        p.fill(overlap(s, [(4, NECK + 2), (60, 60), (200, 60), (200, NECK + 2)]), (old_d, old2_d)[k % 2 == 0])
    down = parts - left
    top = level("pile", down / parts) if down else 0
    for k in range(down, 0, -1):
        s = pile(level("pile", k / parts))
        p.fill(s, (colors[0], colors[1])[k % 2 == 0])
        p.fill(overlap(s, [(0, top), (66, 640), (200, 640), (200, top)]), (colors[2], colors[3])[k % 2 == 0])


def _speckle(p: _Placed, parts: int, left: int) -> None:
    q = random.Random(7)
    h = level("bowl", left / parts) if left else NECK
    top = level("pile", 1 - left / parts) if left < parts else BASE[1]
    for color, above in (("#5FB0A8", True), ("#C9A874", False)):
        for _ in range(110):
            x, y, r = q.uniform(-140, 140), q.uniform(200, 596), q.uniform(0.8, 1.5)
            if abs(x) < ri(y) - 5 and (h - tan(DIP) * abs(x) + 5 < y < NECK - 8 if above else y > max(NECK, top + tan(REPOSE) * abs(x) + 5)):
                p.fill(_oval(x, y, r, r, 6), color)


def _stream(p: _Placed, parts: int, left: int, detail: int) -> None:
    top = level("pile", 1 - left / parts) if left < parts else BASE[1] + 6
    wide = lambda y: (2.1 + 0.9 * max(0, 1 - (y - NECK) / 9)) * (1 if detail else 1.7)  # noqa: E731
    p.fill(band(lambda y: -wide(y), wide, NECK - 3, top + 2), TEAL)
    slope = lambda x: top + tan(REPOSE) * (sqrt(x * x + 64) - 8)  # noqa: E731
    p.fill([*((x, slope(x) + 1 - 4 * (1 - (x / 17) ** 2)) for x in range(-17, 18, 2)), *((x, slope(x) + 1) for x in range(15, -16, -2))], TEAL)
    if detail > 1:
        for x, y, r in ((-9, -6, 1.7), (8, -9, 1.6), (15, 0, 1.6), (-17, 3, 1.5), (4, -15, 1.3), (-26, 13, 1.7), (30, 15, 1.6), (47, 26, 1.5), (-43, 24, 1.4)):
            p.fill(_oval(x, top + y, r, r, 8), TEAL)


def _flat(p: _Placed, side: int, count: int, parts: int, colors: tuple[str, str]) -> None:
    """The same layers in a bulb that lies on its side: they settle level."""
    ys = [BASE[side] + (NECK - BASE[side]) * k / 80 for k in range(81)]
    room = [(ri(y), y) for y in ys] + [(-ri(y), y) for y in ys[::-1]]
    for k in range(count, 0, -1):
        low, high = -150.0, 150.0  # x grows downwards once the glass is tipped over
        for _ in range(30):
            middle = (low + high) / 2
            shape = overlap(room, [(middle, 0), (300, 0), (300, 700), (middle, 700)])
            if len(shape) > 2 and area(shape) > total() * k / parts:
                low = middle
            else:
                high = middle
        p.fill(overlap(room, [(low, 0), (300, 0), (300, 700), (low, 700)]), colors[k % 2 == 0])


def _check(parts: int, left: int) -> None:
    if not 1 <= parts <= MOST or not 0 <= left <= parts:
        raise HourglassError(f"一共 1–{MOST} 层沙，上面剩的不能比一共的多")


def shadow(paper: Print, x: float, y: float, high: float, floor: float, *, parts: int = 10, left: int = 5, shift: Point = (104, 20)) -> None:
    """What the glass throws on the wall behind it, down to ``floor``, and on the table: wood and sand stop the light."""
    _check(parts, left)
    k, sheet = high / HIGH, Print()
    p = _Placed(sheet, x + shift[0] * k, y + shift[1] * k, k)
    a, b = BASE[-1] - 14, BASE[1] + 14
    p.fill(band(lambda y: -ro(y), ro, a, b), GLOW)
    p.fill(band(lambda y: -ro(y), lambda y: 1 - ri(y), a, b), SHADE)
    p.fill(band(lambda y: ri(y) - 1, ro, a, b), SHADE)
    if left:
        p.fill(bowl(level("bowl", left / parts)), SHADE)
    if left < parts:
        p.fill(pile(level("pile", 1 - left / parts)), SHADE)
    for _, side, _z in STAND[:2]:
        u0, u1 = ends(0)
        p.fill([(side * 0.92 + s * r, u0 + (u1 - u0) * u) for s, q in ((-1, POST), (1, POST[::-1])) for u, r in q], SHADE)
    p.fill([(s * r, y) for s, q in ((-1, RIMS), (1, RIMS[::-1])) for y, r in q], SHADE)
    p.fill([(-116, TOP1), (116, TOP1), (116, TOP1 + 18), (-116, TOP1 + 18)], SHADE)
    p.fill([(-DISC, BOT0 - 18), (DISC, BOT0 - 18), (DISC, BOT1), (-DISC, BOT1)], SHADE)
    for color, shapes in sheet.layers:
        for shape in shapes:
            paper.fill(overlap(shape, [(0, 0), (1280, 0), (1280, floor), (0, floor)]), color)
    foot = [(x + ((DISC + 1) * cos(t) + 3) * k, y + (3 + tip(BOT1) * DISC * sin(t)) * k) for t in (2 * pi * i / 60 for i in range(60))]
    paper.fill(_hull([*foot, (x + (shift[0] - DISC) * k, floor + 5), (x + (shift[0] + DISC) * k, floor + 5)]), TABLE2)


def hourglass(paper: Print, x: float, y: float, high: float, *, parts: int = 10, left: int = 5, detail: int | None = None, runs: bool | None = None, lit: bool = True, frame: bool = True) -> None:
    """One with its foot at (x, y): ``left`` of ``parts`` equal layers still above. The sand runs unless one bulb is empty
    or ``runs`` says otherwise; without ``lit`` the sand above is pale too. ``detail`` 0–2 follows the size.
    Without ``frame`` it is only the glass, for a close look at the waist."""
    _check(parts, left)
    k = high / HIGH
    detail = (2 if high > 420 else 1 if high > 230 else 0) if detail is None else detail
    p, q = _Placed(paper, x, y, k), pi / 2
    runs = 0 < left if runs is None else runs
    if frame:
        _plates(p, detail)
    if frame and detail:
        spindle(p, STAND[2][1], STAND[2][2])
    if frame:
        surf(p, 0, [(TOP1, 118), (TOP1 + 12, 118), (TOP1 + 18, 110)], -q, q, WOOD_D)
    _glass_back(p, detail if frame else 0)
    _layers(p, parts, left, (IVORY, IVORY2, IVORY_D, IVORY2_D), lit)
    if detail > 1:
        _speckle(p, parts, left)
    if runs:
        _stream(p, parts, left, detail)
    _glass_front(p, detail)
    if not frame:
        return
    wood(p, 0, [(TOP1 + 1, 120), (TOP1 + 12, 120), (TOP1 + 19, 111)], (-1.05, -0.7), 0.7)
    wood(p, 0, [(BOT0 - 19, 107), (BOT0 - 12, 118), (BOT0, 121)], (-1.05, -0.7), 0.7)
    for _, side, z in STAND[:2]:
        spindle(p, side, z)


def lying(paper: Print, x: float, y: float, long: float, *, parts: int = 10, left: int = 5) -> None:
    """The same glass on its side, its foot to the left at x and resting on y: nothing runs."""
    _check(parts, left)
    p, q = _Placed(paper, x, y, long / HIGH, lying=True), pi / 2
    _plates(p, 2)
    spindle(p, STAND[2][1], STAND[2][2])
    surf(p, 0, [(TOP1, 118), (TOP1 + 12, 118), (TOP1 + 18, 110)], -q, q, WOOD_D)
    _glass_back(p, 0)
    _flat(p, 1, parts - left, parts, (IVORY, IVORY2))
    _flat(p, -1, left, parts, (TEAL, TEAL2))
    _glass_front(p, 1)
    wood(p, 0, [(TOP1 + 1, 120), (TOP1 + 12, 120), (TOP1 + 19, 111)], (-1.05, -0.7), 0.7)
    wood(p, 0, [(BOT0 - 19, 107), (BOT0 - 12, 118), (BOT0, 121)], (-1.05, -0.7), 0.7)
    for _, side, z in STAND[:2]:
        spindle(p, side, z)


def cup(paper: Print, x: float, y: float, k: float = 1.0, *, full: bool = True, ground: str = TABLE2) -> None:
    """Something to drink meanwhile, standing at (x, y)."""
    if ground:
        paper.fill(_oval(x + 34 * k, y + 3, 92 * k, 15 * k, 50), ground)
    _cup(paper, x, y, k, full)


# ---------------------------------------------------------------- numbers


def side_by_side(paper: Print, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]  # whoever is furthest behind goes first, so that they stay in step
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def tube(paper: Print, x: float, foot: float, r: float, high: float, sand: float, *, bands: int = 1, lit: bool = True) -> None:
    """A straight glass on a wooden foot, filled ``sand`` pixels high in ``bands`` equal layers."""
    d = r * 0.16
    arc = lambda y, k=1.0, a=0.0, b=pi: [(x + r * k * cos(a + (b - a) * i / 24), y + d * k * sin(a + (b - a) * i / 24)) for i in range(25)]  # noqa: E731
    slab = lambda y0, y1, k=1.0, a=0.0, b=pi: arc(y1, k, a, b) + arc(y0, k, a, b)[::-1]  # noqa: E731
    paper.fill(slab(foot - 6, foot + r * 0.16, 1.24), WOOD)
    paper.fill(slab(foot - 6, foot + r * 0.16, 1.24, 0, 0.9), WOOD_D)
    paper.fill(_oval(x, foot - 6, r * 1.24, d * 1.24, 48), WOOD_L)
    paper.fill(arc(foot - high, 1.0, pi, 2 * pi) + arc(foot), RIM_D)
    paper.fill(arc(foot - high, 0.965, pi, 2 * pi) + arc(foot, 0.965), GLASS)
    tones = (TEAL, TEAL2, TEAL_D, TEAL2_D) if lit else (IVORY, IVORY2, IVORY_D, IVORY2_D)
    if sand > 0:
        for part, cut in ((0, pi), (2, 1.05)):
            for tone in (0, 1):
                for i in range(tone, bands, 2):
                    paper.fill(slab(foot - sand * (i + 1) / bands, foot - sand * i / bands, 0.93, 0, cut), tones[part + tone])
        paper.fill(_oval(x, foot - sand, r * 0.93, d * 0.93, 48), mix(tones[0], WHITE, 0.30) if lit else "#FFFBF0")
    paper.fill([(x - r * 0.74, foot - high + d * 1.5), (x - r * 0.60, foot - high + d * 1.7), (x - r * 0.60, foot - high * 0.42), (x - r * 0.74, foot - high * 0.42 - 4)], WHITE)
    paper.fill(slab(foot - high, foot - high + max(3, r * 0.05), 1.03), RIM)


def tubes(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, each: float | None = None) -> list[Point]:
    """Sand in straight glasses, each exactly as high as its number; one layer is ``each``
    as long as that fits every number.
    Returns the middle of each glass and the height its number stands at, just over the sand's glass."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) < 0 or max(values) <= 0:
        raise HourglassError("要 2–7 个不小于 0 的数，至少一个大于 0")
    step, most = w / len(values), max(values)
    r = min(step * 0.31, h * 0.22, 84)
    if r < 18 or h < 110:
        raise HourglassError("玻璃管太细，看不清；少放几根，或者把 box 放大")
    whole = lambda unit: all(abs(v / unit - round(v / unit)) < 1e-6 for v in values)  # noqa: E731
    if each is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        each = next((ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 12 and whole(ten * m)), most)
    if most / each > 24:
        raise HourglassError("沙子分得太细；让一层代表更多（each 调大）")
    foot, high = y + h - r * 0.36, h - r * 0.56
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        page, sand = Print(), (high - r * 0.5) * v / most
        tube(page, x + step * (i - 0.5), foot, r, high, sand, bands=max(1, round(v / each)) if whole(each) else 1, lit=focus is None or i == focus)
        sheets.append(page)
        out.append((x + step * (i - 0.5), foot - high - r * 0.18))
    side_by_side(paper, sheets)
    return out


def run(paper: Print, count: int, left: int, box: Box) -> None:
    """One hourglass in the middle of the box, ``left`` of ``count`` layers still to come."""
    x, y, w, h = box
    _check(count, left)
    high = min(h / ROOM, w * HIGH / WIDE)
    if high < 130:
        raise HourglassError("沙漏太小，看不清层数；把 box 放大")
    hourglass(paper, x + w / 2, y + (h + high * ROOM) / 2 - high * SILL, high, parts=count, left=left, detail=0)


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One glass for each step: run out as far as it has got, still running at the one that matters, full after it."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise HourglassError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise HourglassError("focus 是第几步，从 1 数起")
    cell = w / count
    high = min(h / ROOM, cell * 0.86 * HIGH / WIDE)
    if high < 110:
        raise HourglassError("地方太小，沙漏看不清；把 box 放大")
    sheets, spots = [], []
    for i in range(1, count + 1):
        page = Print()
        left = 0 if focus is None or i < focus else 2 if i == focus else 4
        hourglass(page, x + cell * (i - 0.5), y + h - high * SILL, high, parts=4, left=left, detail=0, runs=i == focus)
        sheets.append(page)
        spots.append((x + cell * (i - 0.5), y + h))
    side_by_side(paper, sheets)
    return spots


def grains(paper: Print, count: int, box: Box, *, first: int = 0) -> int:
    """Single grains heaped up to a triangle, the ones that do not fill a row still falling; the ``first`` ones are pale."""
    x, y, w, h = box
    if not 1 <= count <= 91 or not 0 <= first <= count:
        raise HourglassError("沙粒 1–91 粒，颜色浅的不能比总数多")
    base = int((sqrt(8 * count + 1) - 1) / 2)
    over = count - base * (base + 1) // 2
    r = min(w / base / 2, h / (2 + 1.74 * (base - 1) + 2.6 * over))
    if r < 5:
        raise HourglassError("沙粒太小，数不清；把 box 放大")
    foot, middle = y + h - r, x + w / 2
    spots = [(middle + (i - (base - row - 1) / 2) * 2 * r, foot - row * 1.74 * r) for row in range(base) for i in range(base - row)]
    spots += [(middle, foot - (base - 1) * 1.74 * r - 2.6 * r * (i + 1)) for i in range(over)]
    q = random.Random(4)
    shapes = []
    for u, v in spots:
        turn = q.uniform(0, 1)
        shapes.append([(u + r * 0.98 * cos(turn + 2 * pi * i / 9) * s, v + r * 0.98 * sin(turn + 2 * pi * i / 9) * s) for i, s in enumerate(q.uniform(0.88, 1.0) for _ in range(9))])
    for lo, hi, body, dark, light in ((0, first, IVORY, IVORY2_D, WHITE), (first, count, TEAL, TEAL_D, "#5FB0A8")):
        for shape in shapes[lo:hi]:
            paper.fill(shape, dark)
        for (u, v), shape in zip(spots[lo:hi], shapes[lo:hi]):
            paper.fill([(u + (a - u) * 0.80 - r * 0.12, v + (b - v) * 0.80 - r * 0.13) for a, b in shape], body)
        for (u, v), shape in zip(spots[lo:hi], shapes[lo:hi]):
            paper.fill([(u + (a - u) * 0.30 - r * 0.34, v + (b - v) * 0.26 - r * 0.38) for a, b in shape], light)
    return count
