#!/usr/bin/env python3
"""Blue-and-white porcelain, drawn flat: brush strokes that swell, washes in three strengths, bands wrapped round a vessel.

Everything is filled paths. A band is drawn once in flat coordinates (``s`` along it, ``t`` across it,
``t = 0`` in its middle) and put on a plate, a vase or a bowl by a mapping: ``polar`` or ``wrap``.
Where a band stands for a number, its height is the number.

    python glaze_shapes.py scales <page.svg>     # how many wave scales each group holds
"""

from __future__ import annotations

import math
import random
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from xml.etree import ElementTree as ET

import engrave_shapes as es

Point = tuple[float, float]
Map = Callable[[float, float], Point]
Tones = tuple[str, str, str]  # dark, middle, pale
GLAZE = "#FCFDFC"
BLUE: Tones = ("#1B3987", "#5478C0", "#B4C8E8")
RED: Tones = ("#C2402C", "#DE8169", "#F5D2C7")
PI, sin, cos = math.pi, math.sin, math.cos
SCALE_MARK = 13  # points in the outline of one wave scale, which is how ``count`` tells scales from the rest


class GlazeError(ValueError):
    """A drawing that cannot be made; the message says what to change."""


def flat(s: float, t: float) -> Point:
    return s, t


def shift(dx: float, dy: float) -> Map:
    return lambda s, t: (dx + s, dy + t)


def polar(cx: float, cy: float, r: float) -> Map:
    """A band round a plate; ``r`` is the radius of its middle and ``t`` grows towards the centre."""
    return lambda s, t: (cx + (r - t) * cos(s / r), cy + (r - t) * sin(s / r))


def wrap(cx: float, half: Callable[[float], float], middle: float, length: float, sag: float = 0.075) -> Map:
    """A band round a vessel seen from the front: ``length`` is what the visible half shows, ``half(y)`` its half width."""

    def at(s: float, t: float) -> Point:
        u = max(-PI / 2, min(PI / 2, (s / length - 0.5) * PI))
        return cx + half(middle + t) * sin(u), middle + t + sag * half(middle + t) * cos(u)

    return at


def profile(points: Sequence[Point]) -> Callable[[float], float]:
    """A smooth half width from (y, half width) pairs, top to bottom."""
    k = list(points)
    if len(k) < 2 or any(b[0] <= a[0] for a, b in zip(k, k[1:])):
        raise GlazeError("轮廓至少两个点，从上往下排")

    def half(y: float) -> float:
        y = max(k[0][0], min(k[-1][0], y))
        i = next(i for i in range(len(k) - 1) if y <= k[i + 1][0])
        a, b, c, d = k[max(0, i - 1)], k[i], k[i + 1], k[min(len(k) - 1, i + 2)]
        h = c[0] - b[0]
        t, m, n = (y - b[0]) / h, (c[1] - a[1]) / (c[0] - a[0]) * h, (d[1] - b[1]) / (d[0] - b[0]) * h
        return (2 * t**3 - 3 * t * t + 1) * b[1] + (t**3 - 2 * t * t + t) * m + (3 * t * t - 2 * t**3) * c[1] + (t**3 - t * t) * n

    return half


def _loops(d: str) -> list[list[Point]]:
    """The outlines of a part as plain points; curves are sampled."""
    loops = []
    for text in d.split("M")[1:]:
        points = [tuple(map(float, p)) for p in re.findall(r"(-?[\d.]+) (-?[\d.]+)", text)]
        if "C" in text:
            traced = points[:1]
            for k in range(0, len(points) - 3, 3):
                p, q, r, e = points[k:k + 4]
                for t in (i / 8 for i in range(1, 9)):
                    a, b, c, g = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
                    traced.append((a * p[0] + b * q[0] + c * r[0] + g * e[0], a * p[1] + b * q[1] + c * r[1] + g * e[1]))
            points = traced
        loops.append(points)
    return loops


def _wound(d: str) -> str:
    """A part turned clockwise, so that two which overlap inside one path never cut a hole."""
    if "C" in d:
        return d  # discs and hoops are always drawn clockwise
    loops = _loops(d)
    area = lambda loop: sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, [*loop[1:], loop[0]]))  # noqa: E731
    if area(max(loops, key=lambda loop: abs(area(loop)))) >= 0:
        return d
    return "".join("M" + "L".join(f"{x:g} {y:g}" for x, y in loop[::-1]) + "Z" for loop in loops)


def _cells(d: str, cell: float = 1.5) -> set[tuple[int, int]]:
    """The squares of a fine grid that a part covers: its edge and what lies inside."""
    found, crossings = set(), {}
    for loop in _loops(d):
        for (x0, y0), (x1, y1) in zip(loop, [*loop[1:], loop[0]]):
            steps = max(1, math.ceil(max(abs(x1 - x0), abs(y1 - y0)) / 2))
            found.update((int((y0 + (y1 - y0) * i / steps) // cell), int((x0 + (x1 - x0) * i / steps) // cell)) for i in range(steps))
            low, high = min(y0, y1), max(y0, y1)
            for row in range(math.ceil(low / cell - 0.5), math.ceil(high / cell - 0.5)):
                crossings.setdefault(row, []).append(x0 + (x1 - x0) * ((row + 0.5) * cell - y0) / (y1 - y0))
    for row, xs in crossings.items():
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            found.update((row, column) for column in range(int(a // cell), int(b // cell) + 1))
    return found


class Ink:
    """Layers from back to front; neighbours of one colour become one path."""

    def __init__(self) -> None:
        self.layers: list[tuple[str, list[str]]] = []

    def add(self, color: str, d: str) -> None:
        if self.layers and self.layers[-1][0] == color:
            self.layers[-1][1].append(d)
        else:
            self.layers.append((color, [d]))

    def fill(self, at: Map, points: Sequence[Point], color: str) -> None:
        self.add(color, es.ring([at(*p) for p in points]))

    def brush(self, at: Map, points: Sequence[Point], width: float, color: str) -> None:
        """One stroke, thin where it starts and stops; ``width`` is half of its widest."""
        last = len(points) - 1
        self.add(color, es.swell([at(*p) for p in points], [max(0.35, width * sin(PI * (i / last)) ** 0.55) for i in range(last + 1)]))

    def line(self, at: Map, points: Sequence[Point], width: float, color: str) -> None:
        self.add(color, es.swell([at(*p) for p in points], [width] * len(points)))

    def disc(self, x: float, y: float, r: float, color: str) -> None:
        self.add(color, es.curve(lambda t: (x + r * cos(t), y + r * sin(t)), 0, 2 * PI, 12) + "Z")

    def hoop(self, x: float, y: float, r: float, width: float, color: str) -> None:
        sides = [es.curve(lambda t, r=r + e * width, e=e: (x + r * cos(e * t), y + r * sin(e * t)), 0, 2 * PI, 12) + "Z" for e in (1, -1)]
        self.add(color, "".join(sides))

    def paths(self) -> list[str]:
        """As few shapes as the picture allows: a stroke joins an earlier one of its colour unless something between them would hide or show."""
        made: list[tuple[str, list[str], set[tuple[int, int]]]] = []
        for color, parts in self.layers:
            for part in parts:
                home, cells = None, _cells(part)
                for layer in reversed(made):
                    if layer[0] == color:
                        home = layer
                    elif not cells.isdisjoint(layer[2]):
                        break
                if home is None:
                    made.append(home := (color, [], set()))
                home[1].append(_wound(part))
                home[2].update(cells)
        return [f'<path d="{"".join(d)}" fill="{color}"/>' for color, d, _ in made]


# ---------------------------------------------------------------- flowers and vines


def petal(x: float, y: float, angle: float, length: float, width: float, steps: int = 12, tip: float = 0.8) -> list[Point]:
    side = [(length * i / steps, width * sin(PI * (i / steps) ** tip) ** 0.8 if 0 < i < steps else 0.0) for i in range(steps + 1)]
    k, s = cos(angle), sin(angle)
    return [(x + a * k - b * s, y + a * s + b * k) for a, b in side + [(a, -b) for a, b in side[-2:0:-1]]]


def flowers(ink: Ink, at: Map, places: Sequence[tuple[float, float]], r: float, tones: Tones = BLUE, turn: float = 0.2, petals: int = 8) -> None:
    """Flowers that do not touch each other, stroke by stroke: outer petals outlined, washed, then darker at the root; the
    inner ones parted by bare glaze. Every other petal lies on top. Tiny flowers get fewer strokes."""
    dark, middle, pale = tones
    small, halves = r < 14, (range(0, petals, 2), range(1, petals, 2))
    outer = [(1, 0.0, 0.30, dark, 12), (0.82, 0.1, 0.225, pale, 12), (0.52, 0.15, 0.13, middle, 8)][: 2 if small else 3]
    inner = [] if small else [(0.56, 0.0, 0.2, GLAZE, 8), (0.48, 0.0, 0.15, dark, 8)]
    for strokes, between in ((outer, 0.0), (inner, 0.5)):
        for half in halves:
            for long, off, wide, color, steps in strokes:
                for x, y in places:
                    for i in half:
                        a = turn + 2 * PI * (i + between) / petals
                        ink.fill(at, petal(x + cos(a) * r * off, y + sin(a) * r * off, a, r * long, r * wide, steps), color)
    for q, color in ((0.30, dark), (0.13, GLAZE)) if small else ((0.24, GLAZE), (0.19, dark), (0.08, GLAZE)):
        for x, y in places:
            ink.fill(at, [(x + r * q * cos(2 * PI * i / 14), y + r * q * sin(2 * PI * i / 14)) for i in range(14)], color)


def flower(ink: Ink, at: Map, x: float, y: float, r: float, tones: Tones = BLUE, turn: float = 0.2, petals: int = 8) -> None:
    """One flower."""
    flowers(ink, at, [(x, y)], r, tones, turn, petals)


def leaf(ink: Ink, at: Map, x: float, y: float, angle: float, length: float, bend: float = 0.8, tones: Tones = BLUE) -> None:
    """One bent stroke, one side of it darker."""
    width, steps, path = length * 0.17, 9, []
    for i in range(steps + 1):
        path.append((x, y))
        a = angle + bend * (i / steps) ** 1.3
        x, y = x + length / steps * cos(a), y + length / steps * sin(a)
    ink.brush(at, path, width, tones[1])
    nx, ny = -sin(angle + bend / 2) * width * 0.36, cos(angle + bend / 2) * width * 0.36
    ink.brush(at, [(u + nx * sin(PI * i / steps), v + ny * sin(PI * i / steps)) for i, (u, v) in enumerate(path)], width * 0.55, tones[0])


def scroll(ink: Ink, at: Map, length: float, height: float, waves: int, tones: Tones = BLUE, start: float = 0, closed: bool = False, line: float = 2.1) -> None:
    """A vine that swings to and fro; from every bend a branch curls round one flower. ``closed`` joins its ends round a plate."""
    if waves < 1 or height < 20:
        raise GlazeError("缠枝至少一个来回，带子至少 20 高")
    wave, r, room = length / waves, height * 0.25, height / 2 - line - 1
    vine = lambda s: (s, height * 0.33 * sin(2 * PI * (s + start) / wave))  # noqa: E731
    steps = max(40, int(length / 10))
    ink.line(at, [vine(length * i / steps) for i in range(steps + 1)], line, tones[0])
    blooms, leaves = [], Ink()

    def put(x: float, y: float, angle: float, size: float, bend: float) -> None:
        ex, ey = x + size * 0.8 * cos(angle + bend / 2), y + size * 0.8 * sin(angle + bend / 2)
        inside = closed or all(length * 0.05 < v < length * 0.95 for v in (x, ex))
        if inside and abs(y) < room and abs(ey) < room:
            leaf(leaves, at, x, y, angle, size, bend, tones)

    for i in range(0 if closed else -1, 2 * waves + (0 if closed else 1)):
        c = (i + 0.5) * wave / 2 - start % (wave / 2)
        side = 1 if sin(2 * PI * (c + start) / wave) > 0 else -1
        if not closed and not -r * 0.4 <= c <= length + r * 0.4:
            continue
        cy = -side * height * 0.09
        ring, begin = min(r * 1.5, room - abs(cy)), vine(c - wave * 0.27)
        a0, far = math.atan2(begin[1] - cy, begin[0] - c), math.hypot(begin[0] - c, begin[1] - cy)
        path = []
        for j in range(33):
            t = j / 32
            a, q = a0 + side * t * 5.2, ring * (1 - 0.1 * t) + (far - ring) * (1 - t) ** 5
            path.append((c + q * cos(a), max(-room, min(room, cy + q * sin(a)))))
        ink.brush(at, path, line * 0.8, tones[0])
        for n, j in enumerate((4, 9, 13, 18, 22, 27)):
            (x, y), (x1, y1) = path[j], path[j + 1]
            put(x, y, math.atan2(y1 - y, x1 - x) - side * 0.75, r * (1.0 if n % 2 else 0.8), side * 1.1)
        for along, angle, size, bend in ((0.13, -0.2, 1.1, 1.0), (0.20, PI / 2 * 0.55, 0.9, -0.9), (-0.02, -0.55, 0.7, 0.4)):
            put(*vine(c + wave * along), side * angle, r * size, side * bend)
        blooms.append((c, cy))
    for tone in (tones[1], tones[0]):  # all the light sides, then all the dark ones
        for color, parts in leaves.layers:
            for d in parts if color == tone else ():
                ink.add(color, d)
    flowers(ink, at, blooms, r, tones)


def lotus(ink: Ink, at: Map, length: float, height: float, petals: int, tones: Tones = BLUE) -> None:
    """Upright lotus petals, side by side, as at the foot of a vase."""
    dark, _, pale = tones
    wide, half = length / petals, height / 2

    def arch(c: float, k: float, up: float) -> list[Point]:
        top = [(c + x * wide / 2 * k, half - up - (height - up * 1.6) * (1 - abs(x) ** 2.6) ** 0.62 * (0.93 + 0.07 * (1 - abs(x))) * k**0.35) for x in (-1 + i / 8 for i in range(17))]
        return [(c - wide / 2 * k, half - up), *top, (c + wide / 2 * k, half - up)]

    middles, dot = [(i + 0.5) * wide for i in range(petals)], min(3, wide * 0.1)
    for k, up, color in ((0.98, 0, dark), (0.88, 1.5, GLAZE), (0.72, 5, pale)):
        for c in middles:
            ink.fill(at, arch(c, k, up), color)
    for size, width, up, color in ((0.56, 0.17, 6, dark), (0.34, 0.075, 11, GLAZE)):
        for c in middles:
            ink.fill(at, [(c + b, half - up - a) for a, b in petal(0, 0, 0, height * size, wide * width, 10, 1.25)], color)
    for c in middles:
        ink.fill(at, [(c + dot * cos(j * PI / 5), -height * 0.30 + dot * sin(j * PI / 5)) for j in range(10)], dark)


# ---------------------------------------------------------------- waves


Wave = tuple[float, float, Tones]  # middle, foot, colours


def scales(ink: Ink, at: Map, places: Sequence[Wave], r: float, top: float = -1e9, bottom: float = 1e9) -> None:
    """Waves standing in rows, each lapping over the one behind: bare glaze first, then only the part of every ring that shows."""
    deep = r * 0.92
    feet: dict[float, list[float]] = {}
    for x, base, _ in places:
        feet.setdefault(round(base, 2), []).append(x)

    def ring(x: float, base: float, q: float, start: float, stop: float) -> list[Point]:
        n = SCALE_MARK - 1
        return [(x + q * r * cos(a), max(top, min(bottom, base - q * deep * sin(a)))) for a in (start + (stop - start) * i / n for i in range(n + 1))]

    def shown(x: float, base: float, q: float, front: list[Point]) -> tuple[float, float] | None:
        clear = [a for a in (PI * i / 90 for i in range(91)) if all(((x + q * r * cos(a) - fx) / r) ** 2 + ((base - q * deep * sin(a) - fy) / deep) ** 2 >= 1 for fx, fy in front)]
        return (clear[0], clear[-1]) if len(clear) > 1 else None

    parts = []
    for x, base, tones in places:
        ink.fill(at, ring(x, base, 1, 0, PI), GLAZE)
        front = [(fx, level) for level in feet if base + 0.02 < level < base + r for fx in feet[level] if abs(fx - x) < 1.9 * r]
        for outer, inner, tone in ((1, 0.90, 0), (0.74, 0.62, 1), (0.46, 0.30, 2), (0.30, 0.16, 0)):
            wide, narrow = shown(x, base, outer, front), shown(x, base, inner, front)
            if wide:
                back = ring(x, base, inner, *narrow)[::-1] if narrow else []
                parts.append((tones, tone, [*ring(x, base, outer, *wide), *back]))
    for tones, tone in dict.fromkeys((tones, tone) for tones, tone, _ in parts):
        for owner, which, points in parts:
            if (owner, which) == (tones, tone):
                ink.fill(at, points, tones[tone])


def scale(ink: Ink, at: Map, x: float, base: float, r: float, tones: Tones = BLUE, top: float = -1e9, bottom: float = 1e9) -> None:
    """One wave."""
    scales(ink, at, [(x, base, tones)], r, top, bottom)


def waves(ink: Ink, at: Map, length: float, height: float, r: float, tones: Tones = BLUE) -> None:
    """Rows of waves filling a band; only a pattern, not a count."""
    rows = max(1, round(height / (r * 0.62)))
    step, across = height / rows, range(-1, int(length / (2 * r)) + 2)
    scales(ink, at, [(i * 2 * r + (r if j % 2 else 0), -height / 2 + step * (j + 1), tones) for j in range(rows + 1) for i in across], r, -height / 2, height / 2)


def draw_sea(ink: Ink, points: Sequence[Point], r: float, last: int = 0, tones: Tones = BLUE, marked: Tones = RED) -> None:
    """The waves of ``sea``, back rows first; the ``last`` ones in the second colour."""
    places = [(x, y, marked if i >= len(points) - last else tones) for i, (x, y) in enumerate(points)]
    scales(ink, flat, sorted(places, key=lambda p: p[1]), r)


def sea(count: int, box: tuple[float, float, float, float]) -> tuple[list[Point], float]:
    """Where ``count`` waves stand (first one bottom left, back rows first to draw) and how big one is."""
    if not 1 <= count <= 400:
        raise GlazeError("海水纹一片算一个，要 1–400 片；再多就一片代表几个")
    x, y, w, h = box
    best: tuple[float, int] = (0.0, 0)
    for columns in range(1, count + 1):
        rows = math.ceil(count / columns)
        r = min(w / (2 * columns + (1 if rows > 1 else 0)), h / (0.92 + 0.6 * (rows - 1)))
        best = max(best, (r, columns))
    r, columns = best
    return [(x + r + (i % columns) * 2 * r + (r if i // columns % 2 else 0), y + h - i // columns * 0.6 * r) for i in range(count)], r


# ---------------------------------------------------------------- fish, grass, vessels, mending


def fish(ink: Ink, x: float, y: float, size: float, turn: float = 0.0, tones: Tones = BLUE, facing: int = 1, bend: float = 0.2) -> None:
    """A carp ``2 × size`` long without its tail; ``facing`` 1 swims right, -1 left."""
    dark, middle, pale = tones
    k, s = cos(turn), sin(turn)

    def at(u: float, v: float) -> Point:
        a, b = (u - 0.5) * 2 * facing, v - bend * sin(PI * u * 0.95)
        return x + size * (a * k - b * s), y + size * (a * s + b * k)

    half = lambda u: 0.05 + 0.27 * sin(PI * u**0.82) ** 0.75 if 0 < u < 1 else (0.05 if u <= 0 else 0.0)  # noqa: E731
    fin = max(0.8, size / 136)
    for side in (-1, 1):
        ink.fill(at, [(0.03, 0), (-0.08, side * 0.10), (-0.24, side * 0.30), (-0.40, side * 0.40), (-0.36, side * 0.22), (-0.27, side * 0.06), (-0.22, 0)], pale)
        for q in range(6):
            ex, ey = -0.40 + 0.036 * q, side * (0.40 - 0.075 * q)
            ink.brush(at, [(0.02 + (ex - 0.02) * t / 9, ey * (t / 9) ** 1.35) for t in range(10)], fin * (1.7 if q else 2.4), dark)
    top = [(u, -half(u) - 0.17 * sin(PI * (u - 0.34) / 0.36) ** 0.6 if 0.34 < u < 0.7 else -half(u)) for u in (0.34 + 0.36 * z / 14 for z in range(15))]
    ink.fill(at, [*top, *((u, -half(u)) for u in (0.7, 0.52, 0.34))], pale)
    for u, v in top[::2]:
        ink.brush(at, [(u + 0.05 * (1 - t / 6), -half(u + 0.05) + (v + half(u + 0.05)) * t / 6) for t in range(7)], fin * 1.5, dark)
    ink.line(at, top, fin * 1.5, dark)
    for u in (0.36, 0.66):
        ink.fill(at, [(u, half(u) * 0.9), (u - 0.10, half(u) + 0.15), (u - 0.17, half(u) + 0.17), (u - 0.14, half(u - 0.1) * 0.95)], pale)
        for q in range(4):
            ink.brush(at, [(u - 0.02 - 0.03 * q - (0.10 + 0.01 * q) * t / 6, half(u - 0.03 * q) * 0.93 + (0.17 - 0.02 * q) * t / 6) for t in range(7)], fin * 1.5, dark)
    us = [i / 30 for i in range(31)]
    back = [(u, -half(u)) for u in us]
    for low, color in ((1, GLAZE), (0.42, pale), (-0.30, middle)):
        ink.fill(at, [*back, *((u, half(u) * low) for u in us[::-1])], color)
    for j in range(-3, 4):
        for i in range(12):
            u, v = 0.09 + 0.052 * i + (0.026 if j % 2 else 0), j * 0.072
            if u < 0.68 and abs(v) + 0.034 < half(u) * 0.93:
                ink.line(at, [(u + 0.024 - 0.034 * sin(PI * z / 6), v - 0.036 * cos(PI * z / 6)) for z in range(7)], fin * 1.05, dark)
    ink.line(at, back, fin * 2.3, dark)
    ink.line(at, [(u, half(u)) for u in us], fin * 1.7, dark)
    ink.brush(at, [(0.755 + 0.045 * cos(t), half(0.76) * 0.88 * sin(t)) for t in (-PI / 2 + PI * z / 12 for z in range(13))], fin * 2.6, dark)
    for r, color in ((0.046, dark), (0.034, GLAZE), (0.019, dark)):
        ink.fill(at, [(0.86 + r * 0.5 * cos(PI * z / 7), -0.055 + r * sin(PI * z / 7)) for z in range(14)], color)
    ink.brush(at, [(0.955 + 0.02 * t / 6, 0.035 + 0.10 * (t / 6) ** 2) for t in range(7)], fin * 1.8, dark)
    ink.brush(at, [(0.99 - 0.05 * t / 5, 0.02 + 0.03 * t / 5) for t in range(6)], fin * 1.8, dark)


def grass(ink: Ink, x: float, y: float, height: float, blades: int = 5, tones: Tones = BLUE) -> None:
    """Water weed, growing up from (x, y)."""
    for i in range(blades):
        off = i - (blades - 1) / 2
        size, sway = height * (1 - 0.16 * abs(off)), 0.22 * (1 if i % 2 else -1)
        path = [(x + size * t / 14 * sin(off * 0.17 + sway * sin(t / 14 * 4)), y - size * t / 14) for t in range(15)]
        ink.brush(flat, path, height * 0.03, tones[2] if i == 1 else tones[0])


def vessel(ink: Ink, cx: float, top: float, bottom: float, half: Callable[[float], float], shade: str = "#E6ECF0") -> None:
    """The bare white body with a strip of shade on its right; draw the bands next, then ``contour``."""
    ys = [top + (bottom - top) * i / 120 for i in range(121)]
    ink.fill(flat, [*((cx - half(y), y) for y in ys), *((cx + half(y), y) for y in ys[::-1])], GLAZE)
    ink.fill(flat, [*((cx + half(y), y) for y in ys), *((cx + half(y) * 0.8, y) for y in ys[::-1])], shade)


def contour(ink: Ink, cx: float, top: float, bottom: float, half: Callable[[float], float], tones: Tones = BLUE, width: float = 2.2) -> None:
    ys = [top + (bottom - top) * i / 120 for i in range(121)]
    for side in (-1, 1):
        ink.line(flat, [(cx + side * half(y), y) for y in ys], width, tones[0])
    ink.line(flat, [(cx - half(bottom) * cos(PI * i / 20), bottom + half(bottom) * 0.075 * sin(PI * i / 20)) for i in range(21)], width, tones[0])
    rim = [(cx - half(top) * cos(PI * i / 15), top - half(top) * 0.12 * sin(PI * i / 15)) for i in range(31)]
    ink.fill(flat, rim, tones[2])
    ink.line(flat, rim, width, tones[0])


def crack(ink: Ink, points: Sequence[Point], color: str = "#22304F") -> None:
    ink.line(flat, points, 3.6, GLAZE)
    ink.line(flat, points, 1.4, color)


def staple(ink: Ink, x: float, y: float, half: float = 20, tilt: float = 0.0, color: str = RED[0]) -> None:
    """A metal staple across a crack; one path of three parts."""
    ends = [(x - half * cos(tilt), y - half * sin(tilt)), (x + half * cos(tilt), y + half * sin(tilt))]
    ink.line(flat, ends, half * 0.31, GLAZE)
    ink.line(flat, ends, half * 0.155, color)
    for ex, ey in ends:
        ink.fill(flat, [(ex + half * 0.27 * cos(-PI * i / 6), ey + half * 0.27 * sin(-PI * i / 6)) for i in range(12)], color)


def bowl(ink: Ink, cx: float, rim: float, k: float = 1.0, staples: Sequence[int] = (), tones: Tones = BLUE, metal: str = RED[0], hand: random.Random | None = None) -> None:
    """A footed bowl, 672k wide and 430k high from the back of its rim; ``staples`` is how many hold each crack (left to right)."""
    hand, deep, wide, foot = hand or random.Random(4), 316 * k, 336 * k, 104 * k
    low, length = rim + deep, 942 * k
    half = lambda y: k * (104 + 232 * max(0, 1 - (max(0, y - rim) / deep) ** 2.3) ** 0.62) if y < low else foot  # noqa: E731
    sag = lambda u, y: y + 50 * k * half(y) / wide * cos(u)  # noqa: E731
    ys = [rim + deep * (1 - (1 - i / 50) ** 1.6) for i in range(51)]
    base = [(cx - foot + 4 * k * (1 + 2 * i * 0.98), low + 44 * k + 16 * k * sin(PI * i / 25)) for i in range(26)]
    ink.fill(flat, [(cx - foot, low - 4), *base, (cx + foot, low - 4)], GLAZE)
    ink.line(flat, [(cx - foot, low + 10 * k), *base, (cx + foot, low + 10 * k)], 2 * k, tones[0])
    front = [(cx + foot * sin(-PI / 2 + PI * i / 20), sag(-PI / 2 + PI * i / 20, low)) for i in range(21)]
    ink.fill(flat, [*((cx - half(y), y) for y in ys), *front, *((cx + half(y), y) for y in ys[::-1]), *((cx + wide * cos(PI * i / 30), rim + 50 * k * sin(PI * i / 30)) for i in range(31))], GLAZE)

    def band(middle: float) -> Map:
        def at(s: float, t: float) -> Point:
            u, y = max(-PI / 2, min(PI / 2, (s / length - 0.5) * PI)), max(rim, min(low, middle + t))
            return cx + half(y) * sin(u), sag(u, y)

        return at

    around = [(length * i / 50, 0.0) for i in range(51)]
    ink.line(band(rim + 15 * k), around, 1.3 * k, tones[0])
    scroll(ink, band(rim + 98 * k), length, 146 * k, 4, tones, start=59 * k, line=2.4 * k)
    ink.line(band(rim + 179 * k), around, 2.2 * k, tones[0])
    ink.line(band(rim + 187 * k), around, max(0.5, k), tones[0])
    lotus(ink, band(rim + 250 * k), length, 112 * k, 15, tones)
    ink.line(band(low), around, 2.2 * k, tones[0])
    for side in (-1, 1):
        ink.line(flat, [(cx + side * half(y), y) for y in ys], 2.4 * k, tones[0])
    mouth = lambda q: [(cx + q * wide * cos(PI * i / 30), rim + q * 50 * k * sin(PI * i / 30)) for i in range(61)]  # noqa: E731
    ink.fill(flat, mouth(1), GLAZE)
    ink.fill(flat, mouth(0.965), "#E9EFF4")
    ink.line(flat, mouth(1), 2.2 * k, tones[0])
    ink.line(flat, mouth(0.965), max(0.5, k), tones[0])
    where = {1: (0.13,), 2: (-0.5, 0.5), 3: (-0.60, 0.13, 0.68)}.get(len(staples), ())
    for u0, number in zip(where, staples):
        path, off = [], 0.0
        for i in range(12):
            y = rim + deep * (0.46 + 0.08 * min(number, 5)) * i / 11
            path.append((cx + half(y) * sin(u0 + off), sag(u0 + off, y)))
            off += hand.uniform(-0.052, 0.052) - off * 0.25 + (0.012 if u0 < 0 else -0.012)
        crack(ink, path)
        for j in range(number):
            a = (j + 0.6) * 11 / (number + 0.15)
            (x0, y0), (x1, y1), f = path[int(a)], path[int(a) + 1], a - int(a)
            staple(ink, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 21 * k * max(0.6, cos(u0)), 0.13 if u0 < -0.3 else -0.13 if u0 > 0.3 else -0.04, metal)


def _cut(points: Sequence[Point], a: Point, b: Point) -> list[Point]:
    """What is left of a polygon on the left of the line from ``a`` to ``b``."""
    side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])  # noqa: E731
    kept = []
    for p, q in zip(points, [*points[1:], points[0]]):
        u, v = side(p), side(q)
        if u >= 0:
            kept.append(p)
        if (u >= 0) != (v >= 0):
            kept.append((p[0] + (q[0] - p[0]) * u / (u - v), p[1] + (q[1] - p[1]) * u / (u - v)))
    return kept


def piece(ink: Ink, outline: Sequence[Point], move: Map = flat) -> Ink:
    """The part of a drawing inside a convex outline (clockwise on the page), moved: real shapes, no clipping mask."""
    made, box = Ink(), (min(p[0] for p in outline), min(p[1] for p in outline), max(p[0] for p in outline), max(p[1] for p in outline))
    for color, parts in ink.layers:
        for d in parts:
            if "C" in d:
                raise GlazeError("要打碎的画只能由折线组成；圆用 fill 画，不用 disc 和 hoop")
            for part in d.split("M")[1:]:
                points = [tuple(map(float, q.split())) for q in part.rstrip("Z").split("L")]
                xs, ys = [p[0] for p in points], [p[1] for p in points]
                if max(xs) < box[0] or min(xs) > box[2] or max(ys) < box[1] or min(ys) > box[3]:
                    continue
                for a, b in zip(outline, [*outline[1:], outline[0]]):
                    points = _cut(points, a, b)
                    if len(points) < 3:
                        break
                else:
                    made.fill(move, points, color)
    return made


# ---------------------------------------------------------------- counting


def count(svg: str) -> dict[str, int]:
    """Wave scales per top-level group: outlines of ``SCALE_MARK`` points whose first and last share a height."""
    found: dict[str, int] = {}
    for group in ET.fromstring(svg).iter():
        if not group.tag.endswith("g") or not group.get("id"):
            continue
        total = 0
        for path in group.iter():
            for part in re.findall(r"M([^MZ]+)Z", path.get("d") or ""):
                pairs = [tuple(map(float, q.split())) for q in part.split("L")] if "C" not in part else []
                total += len(pairs) == SCALE_MARK and abs(pairs[0][1] - pairs[-1][1]) < 0.02 and pairs[SCALE_MARK // 2][1] < pairs[0][1]
        if total:
            found[str(group.get("id"))] = total
    return found


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] != "scales":
        print("用法：glaze_shapes.py scales <页面.svg>", file=sys.stderr)
        return 2
    for name, total in count(Path(args[1]).read_text(encoding="utf-8")).items():
        print(f"{name}：{total} 片")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
