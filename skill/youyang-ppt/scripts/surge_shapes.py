"""Woodblock-like sea: a breaking wave as high as its number, a boat as deep in the water as its load.

``curl`` draws a breaking wave whose stripes all run to the tip; its height is measured from the water to the top of
the wave, without the foam. ``swell`` is a wave that does not break. ``boat`` floats at a depth, ``crate`` drifts.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from house_shapes import Scene, area, curve

Point = tuple[float, float]
Shape = tuple[str, list[Point]]
PI, cos, sin = math.pi, math.cos, math.sin

INK, DEEP, BLUE, MID, LIGHT, ICE = "#12263F", "#17355C", "#20497A", "#3F749A", "#8DB7C3", "#C5DAD8"
FOAM, PAPER, RED, WOOD, DAWN = "#FAF3E3", "#F2E6CC", "#B93226", "#9A5A33", "#E8C391"
STRAW, SKIN = "#E9D29A", "#EBC6A0"
CRATES = ("#D9A35C", "#C98B49", "#E3BE85", "#B97642")
MOST_CRATES = 15  # in one boat
HULL = 0.65  # from the gunwale to the bottom of a deep hull, amidships

BACK = ((-1.75, -0.06), (-1.35, 0.0), (-0.95, 0.13), (-0.6, 0.38), (-0.3, 0.68), (0.0, 0.91), (0.28, 1.0), (0.54, 0.96), (0.74, 0.82), (0.84, 0.63))
FACE = ((1.75, -0.02), (1.25, -0.05), (0.8, 0.0), (0.44, 0.13), (0.24, 0.33), (0.20, 0.55), (0.31, 0.73), (0.50, 0.80), (0.68, 0.76), (0.84, 0.63))
STRIPES = ((BLUE, 0.10), (LIGHT, 0.145), (BLUE, 0.25), (MID, 0.33), (ICE, 0.365), (DEEP, 0.49), (LIGHT, 0.535), (BLUE, 0.66), (MID, 0.74), (ICE, 0.78), (BLUE, 0.90), (LIGHT, 1.0))


class SurgeError(ValueError):
    """The sea cannot be drawn like this; the message says what to change."""


def mix(a: str, b: str, t: float) -> str:
    pairs = ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in pairs)


def oval(x: float, y: float, a: float, b: float | None = None, turn: float = 0.0, sides: int = 18) -> list[Point]:
    b, c, s = a if b is None else b, cos(turn), sin(turn)
    ring = [(a * cos(2 * PI * i / sides), b * sin(2 * PI * i / sides)) for i in range(sides)]
    return [(x + p * c - q * s, y + p * s + q * c) for p, q in ring]


def even(points: Sequence[Point], steps: int) -> list[Point]:
    """The same line with its points at equal distances."""
    along = [0.0]
    for a, b in zip(points, points[1:]):
        along.append(along[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(steps + 1):
        at = along[-1] * i / steps
        while j < len(points) - 2 and along[j + 1] < at:
            j += 1
        k = (at - along[j]) / ((along[j + 1] - along[j]) or 1)
        out.append(tuple(p + (q - p) * k for p, q in zip(points[j], points[j + 1])))
    return out


def strip(line: Sequence[Point], width: float | Callable[[float], float]) -> list[Point]:
    """A line with a thickness, or with one that changes from its start (0) to its end (1)."""
    wide, last, left, right = width if callable(width) else (lambda _: width), len(line) - 1, [], []
    for i, (x, y) in enumerate(line):
        (p, q), (u, v) = line[max(0, i - 1)], line[min(last, i + 1)]
        h, k = math.dist((p, q), (u, v)) or 1.0, wide(i / last) / 2
        left.append((x - (v - q) / h * k, y + (u - p) / h * k))
        right.append((x + (v - q) / h * k, y - (u - p) / h * k))
    return left + right[::-1]


def grow(points: Sequence[Point], by: float) -> list[Point]:
    """A little larger all round, for an outline underneath."""
    m, way = len(points), 1 if area(points) >= 0 else -1
    out = []
    for i, (x, y) in enumerate(points):
        (p, q), (u, v) = points[i - 1], points[(i + 1) % m]
        h = math.hypot(u - p, v - q) or 1.0
        out.append((x + (v - q) / h * by * way, y - (u - p) / h * by * way))
    return out


def half(points: Sequence[Point], level: float, below: bool = True) -> list[Point]:
    """What is under (or over) the water line."""
    way, out = 1 if below else -1, []
    for a, b in zip(points, [*points[1:], points[0]]):
        s, t = (a[1] - level) * way, (b[1] - level) * way
        if s >= 0:
            out.append(a)
        if s * t < 0:
            k = s / (s - t)
            out.append((a[0] + (b[0] - a[0]) * k, level))
    return out


def _add(scene: Scene, shapes: Sequence[Shape]) -> None:
    for color, points in shapes:
        if len(points) > 2:
            scene.fill(points, color)


def trim(scene: Scene, left: float, right: float) -> None:
    """Cut off what runs over the sides."""
    kept, before = [], [0]
    for color, points in scene.shapes:
        for level, below in ((left, True), (right, False)):
            points = [(y, x) for x, y in half([(y, x) for x, y in points], level, below)] if points else []
        if len(points) > 2:
            kept.append((color, points))
        before.append(len(kept))
    scene.shapes, scene.flat = kept, [(before[a], before[b]) for a, b in scene.flat]  # the runs move with what is left


# ---------------------------------------------------------------- sky and water


def sky(scene: Scene, stops: Sequence[tuple[float, str]], width: float = 1280, band: float = 4.0) -> None:
    """Colour printed from one tone into the next, in thin flat bands instead of a gradient."""
    for (y, a), (v, b) in zip(stops, stops[1:]):
        many = 1 if a == b else max(2, round((v - y) / band))
        for i in range(many):
            scene.rect(0, y + (v - y) * i / many, width, (v - y) / many + 0.8, mix(a, b, i / max(1, many - 1) if many > 1 else 0))


def swell(scene: Scene, top: Sequence[Point], floor: float, colors: Sequence[str], seed: float = 1.0, stripes: int = 7) -> None:
    """A wave that does not break: the stripes follow its back and grow flat with depth."""
    line = curve(top, 12, closed=False)
    scene.fill([*line, (line[-1][0], floor), (line[0][0], floor)], colors[0])
    low = max(y for _, y in line) + 26
    wide = (floor - low) * 0.052 + 7
    for j in range(stripes):
        u = ((j + 0.55) / stripes) ** 1.15
        path = [(x + 18 * u * sin(i * 0.07 + seed), y + (low + (floor - low) * u - y) * u**0.72 + 8 * u * sin(i * 0.11 + seed + j * 1.3)) for i, (x, y) in enumerate(line)]
        scene.fill(strip(path, lambda t, j=j: wide * (0.18 + 0.82 * abs(sin(t * 5.3 + seed + j * 0.9)))), colors[1 + j % (len(colors) - 1)])
    scene.fill(strip(line, 2.4), INK)


def froth(scene: Scene, top: Sequence[Point], parts: Sequence[tuple[float, float]], size: float, seed: int = 1) -> None:
    """Broken foam on the back of a swell, from ``a`` to ``b`` of its length."""
    q, line, blobs = random.Random(seed), curve(top, 12, closed=False), []
    last = len(line) - 1
    for a, b in parts:
        t = a
        while t < b:
            r = size * (0.22 + 0.34 * sin(PI * (t - a) / (b - a)) ** 0.6) * q.uniform(0.7, 1.2)
            x, y = line[min(last, int(t * last))]
            blobs.append(oval(x, y + r * 0.15, r * 1.35, r * 0.85))
            t += r * 1.25 / 1300
        part = line[int(a * last):int(b * last) + 1]
        m = len(part) - 1
        blobs.append(part + [(x, y + size * (0.10 + 0.62 * sin(PI * z / m) * (0.62 + 0.38 * sin(z * 1.7 + seed)))) for z, (x, y) in list(enumerate(part))[::-1]])
    _add(scene, [(INK, grow(p, 1.7)) for p in blobs] + [(FOAM, p) for p in blobs])


def ripple(scene: Scene, x: float, y: float, long: float, wide: float = 5.0, color: str = FOAM) -> None:
    """A thin line of foam on flat water."""
    m = max(8, int(long / 5))
    scene.fill(strip([(x + long * i / m, y + 3.2 * sin((x + long * i / m) * 0.021) + 2.2 * sin(i * 0.42)) for i in range(m + 1)], lambda t: wide * sin(PI * t) + 0.5), color)


def spray(scene: Scene, box: tuple[float, float, float, float], many: int, seed: int = 1, size: float = 5.0) -> None:
    q, (x, y, w, h) = random.Random(seed), box
    for _ in range(many):
        a, b = x + w * q.random(), y + h * q.random()
        r = q.choice((0.35, 0.5, 0.7, 1.0)) * size
        scene.fill(oval(a, b, r + 1.4, sides=12), INK)
        scene.fill(oval(a, b, r, sides=12), FOAM)


# ---------------------------------------------------------------- the breaking wave


def _claw(x: float, y: float, a: float, long: float, wide: float, bend: float, q: random.Random, kids: int = 0, steps: int = 12) -> list[tuple[list[Point], float]]:
    """One finger of foam: broad at the root, and it hooks harder towards the tip."""
    line, turn, way = [(x, y)], a, 1 if bend > 0 else -1
    for i in range(steps):
        turn += bend * 2 * (i + 0.5) / steps / steps
        line.append((line[-1][0] + long / steps * cos(turn), line[-1][1] + long / steps * sin(turn)))
    out = [(line, wide)]
    for j in range(kids):
        i = int(steps * (0.30 + 0.26 * j))
        d = math.atan2(line[i + 1][1] - line[i][1], line[i + 1][0] - line[i][0])
        out += _claw(*line[i], d - way * q.uniform(0.45, 0.75), long * (0.52 - 0.10 * j), wide * 0.55, bend * 1.05, q, 0, 9)
    return out


def curl(scene: Scene, x: float, y: float, h: float, *, flip: int = 1, floor: float | None = None, foam: float | None = None, seed: int = 4, claws: int = 10, start: float = 0.53, wide: float = 1.0, steps: int = 72) -> None:
    """A breaking wave with its foot at ``(x, y)``: ``h`` from the water to the top of the back; ``flip=-1`` breaks to the left."""
    if h < 40:
        raise SurgeError("浪高至少要 40，再矮就看不出浪头了")
    place = lambda line: even([(x + flip * a * h * wide, y - b * h) for a, b in curve(line, 12, closed=False)], steps)  # noqa: E731
    back, face, floor, size = place(BACK), place(FACE), y + 100 if floor is None else floor, h * 0.165 if foam is None else foam
    between = lambda k: [(p[0] + (r[0] - p[0]) * k, p[1] + (r[1] - p[1]) * k) for p, r in zip(back, face)]  # noqa: E731
    scene.fill([*back, *face[::-1], (face[0][0], floor), (back[0][0], floor)], DEEP)
    before = back
    with scene.side_by_side():
        for color, k in STRIPES:
            line = between(k)
            scene.fill([*before, *line[::-1]], color)
            before = line
    scene.fill(strip(back, 2.6), INK)
    scene.fill(strip(face, 2.4), INK)

    # Foam: lumps along the back, fingers at the lip, a few streaks trailing down the stripes.
    q, line_width, blobs, fingers = random.Random(seed), min(2.0, 1.0 + h / 300), [], []

    def at(t: float) -> tuple[float, float, float]:
        i = min(steps - 1, int(t * steps))
        (p, r), (u, v), k = back[i], back[i + 1], t * steps - i
        return p + (u - p) * k, r + (v - r) * k, math.atan2(v - r, u - p)

    thick = lambda t: size * (0.10 + 0.62 * max(0.0, (t - start) / (1 - start)) ** 0.8)  # noqa: E731
    t = start
    while t < 1:
        (a, b, d), r = at(t), thick(t) * q.uniform(0.42, 0.66)
        out = d - flip * PI / 2
        blobs.append(oval(a + cos(out) * thick(t) * 0.20, b + sin(out) * thick(t) * 0.20, r * 1.12, r * 0.92, d, 20))
        t += r * 1.05 / (h * 2.9)
    upper, lower = [], []
    for i in range(41):
        t = start + (1 - start) * i / 40
        a, b, d = at(t)
        u, v, inner = cos(d - flip * PI / 2), sin(d - flip * PI / 2), 0.34 * (1 + 0.35 * sin(t * 61))
        upper.append((a + u * thick(t) * 0.42, b + v * thick(t) * 0.42))
        lower.append((a - u * thick(t) * inner, b - v * thick(t) * inner))
    core = upper + lower[::-1]
    blobs.append(core)
    for i in range(claws):
        u = i / max(1, claws - 1)
        t = min(0.999, start + (1 - start) * (0.34 + 0.66 * u))
        a, b, d = at(t)
        out = d - flip * PI / 2
        fingers += _claw(a + cos(out) * thick(t) * 0.40, b + sin(out) * thick(t) * 0.40, d - (0.62 - 0.50 * u) * flip, size * (0.62 + 0.95 * u**1.2) * q.uniform(0.88, 1.12), size * (0.24 + 0.20 * u), flip * q.uniform(1.5, 2.0), q, 2 if u > 0.3 else 1)
    a, b, d = at(0.999)
    into = d + flip * PI / 2
    blobs.append(oval(a - cos(into) * size * 0.42 + cos(d) * size * 0.34, b - sin(into) * size * 0.42 + sin(d) * size * 0.34, size * 0.2, size * 0.11, d))
    for j, (g, long) in enumerate(((0.55, 1.05), (1.05, 0.8), (1.55, 0.55))):
        fingers += _claw(a + cos(into) * size * 0.12 * j, b + sin(into) * size * 0.12 * j, d + flip * g * 0.6, size * long, size * 0.30, flip * 1.7, q, 1)
    for j, t in enumerate((0.76, 0.82, 0.875, 0.925, 0.965)):  # on the inner side too, so that the lip is no pipe
        a, b, d = at(t)
        into = d + flip * PI / 2
        fingers += _claw(a + cos(into) * thick(t) * 0.18, b + sin(into) * thick(t) * 0.18, d + flip * (0.75 + 0.10 * j), size * (0.50 + 0.07 * j), size * 0.25, flip * 1.5, q, j % 2)
    for k, (u0, u1, w) in enumerate(((0.56, 0.90, 0.09), (0.66, 0.91, 0.08), (0.50, 0.88, 0.06), (0.74, 0.92, 0.07))):
        scene.fill(strip(between(0.045 + 0.062 * k)[int(u0 * steps):int(u1 * steps) + 1], lambda t, w=w: size * w * t**1.5 + 0.4), FOAM)
    taper = lambda t: (1 - t) ** 0.7 * (1 - 0.12 * t)  # noqa: E731
    scene.fill(strip([*core, core[0]], 2 * line_width), INK)
    _add(scene, [(INK, grow(p, line_width)) for p in blobs])
    for line, w in fingers:
        scene.fill(strip(line, lambda t, w=w: w * taper(t) + 2 * line_width), INK)
        scene.fill(oval(*line[-1], line_width * 0.9, sides=10), INK)
    _add(scene, [(FOAM, p) for p in blobs] + [(FOAM, strip(line, lambda t, w=w: w * taper(t))) for line, w in fingers])
    for line, w in fingers:
        if w > size * 0.17:
            scene.fill(strip(line[1:-3], lambda t, w=w: w * 0.16 * sin(PI * (0.15 + 0.85 * t))), LIGHT)


# ---------------------------------------------------------------- boats and what they carry


def _boat(load: int, sail: str, crew: int, deep: float) -> list[Shape]:
    """In its own units: two long, the keel at 0, the bow to the right, up is positive."""
    sink = lambda line: [(x, y - deep * min(1, max(0, (0.70 - y) / 0.45))) for x, y in line]  # noqa: E731
    rail = even(curve([(-1.0, 0.50), (-0.72, 0.375), (-0.3, 0.30), (0.2, 0.29), (0.62, 0.36), (0.9, 0.50), (1.10, 0.70)], 8, False), 48)
    keel = even(sink(curve([(-0.90, 0.16), (-0.72, 0.02), (-0.35, -0.005), (0.2, 0.0), (0.62, 0.06), (0.90, 0.26), (1.10, 0.70)], 8, False)), 48)
    at = lambda k: [(p[0] + (r[0] - p[0]) * k, p[1] + (r[1] - p[1]) * k) for p, r in zip(rail, keel)]  # noqa: E731
    out: list[Shape] = []
    if sail != "none":
        out.append((INK, [(-0.002, 0.15), (0.042, 0.15), (0.034, 1.62), (0.006, 1.62)]))
    if sail == "up":
        a = even(curve([(-0.52, 0.66), (-0.60, 0.98), (-0.52, 1.32), (-0.40, 1.50)], 8, False), 30)
        b = even(curve([(0.50, 0.62), (0.66, 0.94), (0.60, 1.28), (0.36, 1.56)], 8, False), 30)
        foot, head = curve([a[0], (-0.02, 0.58), b[0]], 10, False), curve([a[-1], (0, 1.555), b[-1]], 10, False)
        cloth = foot + b[1:-1] + head[::-1] + a[::-1][1:-1]
        bow = lambda i: curve([a[i], ((a[i][0] + b[i][0]) / 2, (a[i][1] + b[i][1]) / 2 - 0.045), b[i]], 10, False)  # noqa: E731
        out += [(INK, [(x + (x - 0.02) * 0.028, y + (y - 1.08) * 0.028) for x, y in cloth]), (FOAM, cloth)]
        out += [(ICE, foot + b[1:4] + bow(4)[::-1] + a[1:4][::-1]), (RED, bow(16) + b[17:22] + bow(22)[::-1] + a[17:22][::-1])]
        out += [(INK, strip(bow(i), 0.011)) for i in (4, 10, 16, 22, 27)]
    if sail == "down":  # rolled up on its yard
        roll = [(-0.58, 0.80), (-0.02, 0.86), (0.56, 0.80)]
        yard = curve(roll, 10, False)
        out += [(INK, strip(yard, lambda t: 0.05 + 0.13 * sin(PI * t) ** 0.5)), (FOAM, strip(yard, lambda t: 0.028 + 0.13 * sin(PI * t) ** 0.5))]
        out += [(RED, strip([(x - 0.012, y - 0.075), (x + 0.012, y + 0.075)], 0.035)) for x, y in (yard[4], yard[10], yard[16])]
    if sail != "none":
        out += [(INK, strip([(0.02, 1.60), (-0.92, 0.46)], 0.008)), (INK, strip([(0.02, 1.60), (1.06, 0.66)], 0.008))]
        out.append((RED, curve([(0.02, 1.62), (-0.12, 1.66), (-0.26, 1.62), (-0.40, 1.655), (-0.26, 1.69), (-0.12, 1.73), (0.02, 1.70)], 4)))
    slots = [(-0.62 + 0.205 * i, 0.30) for i in range(6)] + [(-0.52 + 0.205 * i, 0.48) for i in range(5)] + [(-0.42 + 0.205 * i, 0.66) for i in range(4)]
    for i, (x, y) in enumerate(slots[:load]):
        out.append((INK, [(x - 0.009, y - 0.02), (x + 0.199, y - 0.02), (x + 0.199, y + 0.184), (x - 0.009, y + 0.184)]))
        out.append((CRATES[i * 3 % 4], [(x, y), (x + 0.19, y), (x + 0.19, y + 0.175), (x, y + 0.175)]))
        out += [(INK, [(x + 0.02, y + 0.08), (x + 0.17, y + 0.08), (x + 0.17, y + 0.089), (x + 0.02, y + 0.089)]), (INK, [(x + 0.09, y), (x + 0.10, y), (x + 0.10, y + 0.175), (x + 0.09, y + 0.175)])]
    for (x, y), coat in list(zip(((0.72, 0.40), (-0.86, 0.44)), (RED, BLUE)))[:crew]:
        out += [(INK, [(x - 0.055, y - 0.08), (x + 0.055, y - 0.08), (x + 0.04, y + 0.13), (x - 0.03, y + 0.13)]), (coat, [(x - 0.045, y - 0.08), (x + 0.045, y - 0.08), (x + 0.032, y + 0.12), (x - 0.022, y + 0.12)])]
        out += [(SKIN, oval(x + 0.006, y + 0.165, 0.036, sides=14)), (STRAW, [(x - 0.075, y + 0.175), (x + 0.085, y + 0.175), (x + 0.005, y + 0.245)])]
    rim = even(curve([(-1.03, 0.52), (-0.72, 0.392), (-0.3, 0.317), (0.2, 0.307), (0.62, 0.377), (0.9, 0.517), (1.135, 0.735)], 8, False), 40)
    under = even(sink(curve([(-0.93, 0.145), (-0.73, 0.002), (-0.35, -0.022), (0.2, -0.017), (0.63, 0.044), (0.915, 0.245), (1.135, 0.735)], 8, False)), 40)
    out += [(INK, rim + under[::-1]), (WOOD, rail + keel[::-1]), (mix(WOOD, "#E2B27A", 0.55), rail + at(0.20)[::-1]), (RED, at(0.20) + at(0.30)[::-1])]
    out += [(mix(WOOD, INK, 0.62), strip(at(k), 0.009)) for k in (0.48, 0.66, 0.83)]
    return [*out, (FOAM, oval(0.86, 0.44, 0.034, sides=16)), (INK, oval(0.866, 0.44, 0.016, sides=12))]


def boat(scene: Scene, x: float, y: float, k: float, *, tilt: float = 0.0, load: int = 6, sail: str = "up", crew: int = 2, flip: int = 1) -> None:
    """A cargo boat with its keel at ``(x, y)``; ``k`` is half its length, ``tilt`` raises the bow when negative."""
    if not 0 <= load <= MOST_CRATES:
        raise SurgeError(f"一条船装 0–{MOST_CRATES} 箱；更多就换算成一箱代表几个")
    c, s = cos(tilt * flip), sin(tilt * flip)
    _add(scene, [(color, [(x + (flip * a * c + b * s) * k, y + (flip * a * s - b * c) * k) for a, b in p]) for color, p in _boat(load, sail, crew, 0.0)])


def afloat(scene: Scene, x: float, water: float, depth: float, k: float, *, load: int = 0, sail: str = "up", crew: int = 2) -> float:
    """The same boat seen through the water: ``depth`` of its hull is under the line. Returns the y of its bottom."""
    if not 0 <= load <= MOST_CRATES:
        raise SurgeError(f"一条船装 0–{MOST_CRATES} 箱；更多就换算成一箱代表几个")
    if not 0 < depth <= HULL * k * 0.94:
        raise SurgeError("吃水比船身还深，船要沉了；把比例调小")
    bottom = water + depth
    shapes = [(color, [(x + a * k, bottom - (b + 0.365) * k) for a, b in p]) for color, p in _boat(load, sail, crew, 0.36)]
    _add(scene, [(color if color == INK else mix(color, BLUE, 0.62), half(p, water)) for color, p in shapes])
    _add(scene, [(color, half(p, water, below=False)) for color, p in shapes])
    return bottom


def crate(scene: Scene, x: float, y: float, size: float, tilt: float = 0.0, tone: int = 0, water: str = BLUE) -> None:
    """One box adrift: the lower part is in the water, with a line of foam around it."""
    c, s = cos(tilt), sin(tilt)
    put = lambda ps: [(x + (a * c - b * s) * size, y + (a * s + b * c) * size) for a, b in ps]  # noqa: E731
    box = lambda g: [(-0.62 - g, -0.80 - g), (0.62 + g, -0.80 - g), (0.62 + g, 0.36), (-0.62 - g, 0.36)]  # noqa: E731
    color, line = CRATES[tone % 4], 2.0 / size
    shapes = [(INK, put(box(line))), (color, put(box(0)))]
    shapes += [(mix(color, INK, 0.28), put([(-0.62, v), (0.62, v), (0.62, v + 0.05), (-0.62, v + 0.05)])) for v in (-0.52, -0.22)]
    shapes += [(mix(color, FOAM, 0.35), put([(u, -0.80), (u + 0.16, -0.80), (u + 0.16, 0.36), (u, 0.36)])) for u in (-0.50, 0.34)]
    _add(scene, [(k, half(p, y, below=False)) for k, p in shapes])
    m = 24
    rim = [(x + size * (-1.15 + 2.3 * i / m), y + 1.6 * sin(i * 0.9 + x)) for i in range(m + 1)]
    scene.fill(strip(rim, lambda t: size * 0.17 * sin(PI * t) ** 0.6 + 0.4), FOAM)
    scene.fill(strip([(p + size * 0.1, q + size * 0.30) for p, q in rim[4:-4]], lambda t: size * 0.09 * sin(PI * t) + 0.3), LIGHT)


# ---------------------------------------------------------------- living things, and the shore


def gull(scene: Scene, x: float, y: float, size: float, tilt: float = 0.0, color: str = INK) -> None:
    c, s = cos(tilt), sin(tilt)
    wing = strip(curve([(-1, -0.18), (-0.55, -0.42), (-0.12, -0.05), (0, 0.04), (0.12, -0.05), (0.55, -0.42), (1, -0.18)], 5, False), lambda t: 0.03 + 0.13 * sin(PI * t))
    scene.fill([(x + (p * c - q * s) * size, y + (p * s + q * c) * size) for p, q in wing], color)


def flying_fish(scene: Scene, x: float, y: float, k: float, tilt: float = 0.0, flip: int = 1) -> None:
    """Two long, head to the right, with its fins spread."""
    c, s = cos(tilt), sin(tilt)
    put = lambda ps: [(x + (p * c - q * s) * k * flip, y + (p * s + q * c) * k) for p, q in ps]  # noqa: E731
    back = curve([(-0.80, -0.02), (-0.30, -0.15), (0.35, -0.19), (0.82, -0.09), (0.98, 0.02)], 7, False)
    belly = curve([(0.98, 0.02), (0.80, 0.11), (0.35, 0.17), (-0.30, 0.10), (-0.80, 0.04)], 7, False)
    body, side = back + belly[1:], curve([(-0.80, 0.01), (0.0, 0.0), (0.98, 0.02)], 7, False)
    tail = curve([(-0.76, 0.0), (-1.02, -0.26), (-1.22, -0.30), (-1.04, 0.02), (-1.30, 0.42), (-1.06, 0.30)], 5)
    root = (0.36, -0.08)

    def fin(tip: Point, end: Point) -> list[Point]:  # a long front edge, then the scalloped rim back to the root
        front = curve([root, ((root[0] + tip[0]) / 2 + 0.10, (root[1] + tip[1]) / 2 - 0.07), tip], 7, False)
        rim = [(tip[0] + (end[0] - tip[0]) * i / 20, tip[1] + (end[1] - tip[1]) * i / 20) for i in range(21)]
        return front + [(p - 0.05 * abs(sin(i * PI / 5)), q + 0.05 * abs(sin(i * PI / 5))) for i, (p, q) in enumerate(rim)][1:] + [(0.10, -0.04)]

    far, near = fin((-0.02, -0.98), (-0.26, -0.46)), fin((-0.70, -0.80), (-0.52, -0.20))
    line = 1.8 / k
    shapes = [(INK, grow(far, line)), (LIGHT, far), (INK, grow(tail, line)), (MID, tail), (INK, grow(body, line)), (BLUE, body), (FOAM, side + belly[1:])]
    shapes += [(INK, grow(near, line)), (ICE, near)] + [(MID, strip([(0.26, -0.09), (-0.68 + 0.045 * i, -0.78 + 0.15 * i)], lambda t: 0.012 + 0.012 * t)) for i in range(1, 4)]
    shapes += [(FOAM, oval(0.72, -0.03, 0.065, sides=14)), (INK, oval(0.735, -0.03, 0.034, sides=12))]
    _add(scene, [(color, put(p)) for color, p in shapes])


def whale(scene: Scene, x: float, y: float, k: float, flip: int = 1) -> None:
    """Two long, head to the right, belly grooves in pale lines; far larger than any wave."""
    put = lambda ps: [(x + p * k * flip, y + q * k) for p, q in ps]  # noqa: E731
    back = curve([(-0.86, 0.02), (-0.55, -0.09), (-0.15, -0.23), (0.35, -0.29), (0.78, -0.21), (1.0, -0.02)], 9, False)
    mouth = curve([(1.0, -0.02), (0.86, 0.02), (0.62, 0.015), (0.50, 0.06)], 7, False)
    belly = curve([(1.0, -0.02), (0.97, 0.13), (0.74, 0.25), (0.35, 0.28), (-0.10, 0.19), (-0.52, 0.10), (-0.86, 0.06)], 9, False)
    side = curve([(1.0, -0.02), (0.86, 0.02), (0.62, 0.015), (0.42, 0.10), (0.0, 0.11), (-0.45, 0.065), (-0.86, 0.045)], 9, False)
    body = back + belly[1:]
    fluke = curve([(-0.80, 0.03), (-0.98, -0.06), (-1.10, -0.26), (-1.26, -0.34), (-1.20, -0.12), (-1.12, 0.03), (-1.30, 0.14), (-1.42, 0.30), (-1.18, 0.26), (-0.98, 0.12)], 6)
    fin = curve([(0.44, 0.12), (0.26, 0.24), (0.02, 0.46), (-0.16, 0.52), (-0.06, 0.34), (0.12, 0.18), (0.26, 0.10)], 6)
    line = 2.2 / k
    shapes = [(INK, grow(fluke, line)), (DEEP, fluke), (INK, grow(body, line)), (DEEP, body), (mix(DEEP, MID, 0.45), back + curve([(1.0, -0.02), (0.72, -0.12), (0.30, -0.17), (-0.2, -0.12), (-0.86, 0.03)], 9, False)[1:]), (FOAM, side + belly[1:][::-1])]
    for i in range(1, 6):  # the grooves lie between the side line and the belly
        a, b = even(side, 60), even(belly, 60)
        shapes.append((LIGHT, strip([(p[0] + (q[0] - p[0]) * i / 6, p[1] + (q[1] - p[1]) * i / 6) for p, q in zip(a, b)][5:44], lambda t: 0.004 + 0.012 * sin(PI * t))))
    shapes += [(INK, strip(mouth, 0.012)), (INK, grow(fin, line)), (mix(DEEP, MID, 0.45), fin), (FOAM, oval(0.56, -0.045, 0.026, sides=16)), (INK, oval(0.563, -0.045, 0.014, sides=12))]
    _add(scene, [(color, put(p)) for color, p in shapes])


def lighthouse(scene: Scene, x: float, y: float, h: float) -> None:
    """Standing on its rock at ``(x, y)``."""
    put = lambda ps: [(x + p * h, y + q * h) for p, q in ps]  # noqa: E731
    tower = lambda a, b: [(-0.13 + 0.05 * a, -a * 0.72), (0.13 - 0.05 * a, -a * 0.72), (0.13 - 0.05 * b, -b * 0.72), (-0.13 + 0.05 * b, -b * 0.72)]  # noqa: E731
    line = 2.2 / h
    shapes = [(INK, grow(tower(0, 1), line)), (FOAM, tower(0, 1)), (RED, tower(0.22, 0.44)), (RED, tower(0.66, 0.88))]
    shapes += [(INK, [(-0.12, -0.75), (0.12, -0.75), (0.12, -0.72), (-0.12, -0.72)]), (INK, [(-0.066, -0.87), (0.066, -0.87), (0.066, -0.75), (-0.066, -0.75)]), (STRAW, [(-0.052, -0.86), (0.052, -0.86), (0.052, -0.76), (-0.052, -0.76)])]
    shapes += [(INK, [(-0.004, -0.87), (0.004, -0.87), (0.004, -0.75), (-0.004, -0.75)]), (INK, [(-0.092, -0.868), (0.092, -0.868), (0.02, -0.965), (0, -1.0), (-0.02, -0.965)]), (INK, [(-0.03, -0.11), (0.03, -0.11), (0.03, 0), (-0.03, 0)])]
    _add(scene, [(color, put(p)) for color, p in shapes])


def pier(scene: Scene, x: float, y: float, w: float, floor: float) -> None:
    """Planks on posts; the deck is at ``y``."""
    posts = max(2, round(w / 90))
    for i in range(posts):
        a = x + 14 + (w - 40) * i / max(1, posts - 1)
        scene.rect(a - 2, y, 18, floor - y, INK)
        scene.rect(a, y, 14, floor - y, mix(WOOD, INK, 0.35))
    scene.rect(x - 2, y - 2, w + 4, 20, INK)
    scene.rect(x, y, w, 16, mix(WOOD, "#E2B27A", 0.45))
    for i in range(1, int(w / 30)):
        scene.rect(x + i * 30, y, 2, 16, mix(WOOD, INK, 0.5))
