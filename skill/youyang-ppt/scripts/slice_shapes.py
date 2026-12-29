"""One solid thing, cut open: outlines, three flat tones of light, exact shares by area.

Pure geometry for the ``core`` and ``slices`` materials of ``texture_kit.py`` and for pages drawn by hand.
A shape is a list of points. Everything that carries a number is measured on the real polygon, never on its width.
"""

from __future__ import annotations

import math
import random
from typing import Callable

Point = tuple[float, float]
Shape = list[Point]
PAGE: Shape = [(0, 0), (1280, 0), (1280, 720), (0, 720)]


# ---------------------------------------------------------------- outlines


def egg(cx: float, cy: float, rx: float, ry: float, turn: float = 0.0, blunt: float = -0.17, sides: int = 160) -> Shape:
    """An egg lying on its side; ``blunt`` makes one end wider (0 is an ellipse), ``turn`` is in degrees."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    out = []
    for i in range(sides):
        t = 2 * math.pi * i / sides
        x, y = rx * math.cos(t), ry * math.sin(t) * (1 + blunt * math.cos(t))
        out.append((cx + c * x - s * y, cy + s * x + c * y))
    return out


def pebble(cx: float, cy: float, rx: float, ry: float, square: float = 2.7, sides: int = 160) -> Shape:
    """A rounded block: 2 is an ellipse, 4 is nearly a rectangle with very soft corners. Fits any small product."""
    power = lambda v: math.copysign(abs(v) ** (2 / square), v)  # noqa: E731
    return [(cx + rx * power(math.cos(2 * math.pi * i / sides)), cy + ry * power(math.sin(2 * math.pi * i / sides))) for i in range(sides)]


def capsule(cx: float, cy: float, rx: float, ry: float, sides: int = 160) -> Shape:
    """Two half circles and the straight stretch between them: a pill, a case, a loaf, a battery."""
    r = min(rx, ry)
    dx, dy = rx - r, ry - r
    out = []
    for i in range(sides):
        t = 2 * math.pi * (i + 0.5) / sides
        out.append((cx + (dx if math.cos(t) > 0 else -dx) + r * math.cos(t), cy + (dy if math.sin(t) > 0 else -dy) + r * math.sin(t)))
    return out


def puddle(cx: float, cy: float, rx: float, ry: float, sides: int = 200) -> Shape:
    """Something soft that ran out and set: a fried egg, a drop of sauce, a pancake."""
    out = []
    for i in range(sides):
        t = 2 * math.pi * i / sides
        r = 1 + 0.10 * math.cos(2 * t + 0.4) + 0.045 * math.sin(3 * t + 1) + 0.035 * math.cos(5 * t + 0.6) + 0.016 * math.sin(8 * t)
        out.append((r * math.cos(t), r * math.sin(t)))
    left, right, top, bottom = min(p[0] for p in out), max(p[0] for p in out), min(p[1] for p in out), max(p[1] for p in out)
    return [(cx - rx + (x - left) / (right - left) * 2 * rx, cy - ry + (y - top) / (bottom - top) * 2 * ry) for x, y in out]


BODIES: dict[str, Callable[[float, float, float, float], Shape]] = {"egg": egg, "pebble": pebble, "capsule": capsule, "puddle": puddle}


# ---------------------------------------------------------------- measuring and moving


def area(shape: Shape) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1]))) / 2


def centre(shape: Shape) -> Point:
    """The centre of gravity: where a word sits steadily inside a piece."""
    twice = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1])) or 1e-9
    return tuple(sum((a[k] + b[k]) * (a[0] * b[1] - b[0] * a[1]) for a, b in zip(shape, shape[1:] + shape[:1])) / (3 * twice) for k in (0, 1))  # type: ignore[return-value]


def shift(shape: Shape, dx: float, dy: float) -> Shape:
    return [(x + dx, y + dy) for x, y in shape]


def scale(shape: Shape, k: float, about: Point) -> Shape:
    return [(about[0] + (x - about[0]) * k, about[1] + (y - about[1]) * k) for x, y in shape]


def rotate(shape: Shape, degrees: float, about: Point = (0, 0)) -> Shape:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(about[0] + (x - about[0]) * c - (y - about[1]) * s, about[1] + (x - about[0]) * s + (y - about[1]) * c) for x, y in shape]


def half(shape: Shape, axis: int, at: float, keep: int) -> Shape:
    """The part of a shape on one side of a straight cut; ``axis`` 0 cuts at x = ``at``, ``keep`` is -1 or 1."""
    out: Shape = []
    for a, b in zip(shape, shape[1:] + shape[:1]):
        u, v = (a[axis] - at) * keep, (b[axis] - at) * keep
        if u >= 0:
            out.append(a)
        if u * v < 0:
            k = u / (u - v)
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
    return out if len(out) > 2 else []


def on_page(shape: Shape, page: tuple[float, float, float, float] = (0, 0, 1280, 720)) -> Shape:
    """What is left of a shape that runs off the page. Always cut before writing it into the SVG."""
    x, y, w, h = page
    for axis, at, keep in ((0, x, 1), (0, x + w, -1), (1, y, 1), (1, y + h, -1)):
        shape = half(shape, axis, at, keep) if shape else []
    return shape


def reach(shape: Shape, origin: Point, angle: float) -> float:
    """How far a shape goes from a point inside it in one direction (the nearest edge)."""
    dx, dy = math.cos(angle), math.sin(angle)
    best = 0.0
    for a, b in zip(shape, shape[1:] + shape[:1]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        d = dx * ey - dy * ex
        if abs(d) < 1e-12:
            continue
        ax, ay = a[0] - origin[0], a[1] - origin[1]
        far, along = (ax * ey - ay * ex) / d, (ax * dy - ay * dx) / d
        if far > 0 and -1e-9 <= along <= 1 + 1e-9 and (not best or far < best):
            best = far
    return best


def common(a: Shape, b: Shape, origin: Point, sides: int = 180) -> Shape:
    """Where two shapes lie over each other; both must be seen whole from ``origin`` (no hooks or handles)."""
    out = []
    for i in range(sides):
        t = 2 * math.pi * i / sides
        r = min(reach(a, origin, t), reach(b, origin, t))
        out.append((origin[0] + r * math.cos(t), origin[1] + r * math.sin(t)))
    return out


def width_at(shape: Shape, y: float, x: float) -> tuple[float, float]:
    """The free stretch around ``x`` on one line of text."""
    marks = sorted(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(shape, shape[1:] + shape[:1]) if (a[1] > y) != (b[1] > y))
    left, right = [m for m in marks if m <= x], [m for m in marks if m > x]
    return (left[-1], right[0]) if left and right and len(left) % 2 else (x, x)


# ---------------------------------------------------------------- light


def tones(shape: Shape, depth: float = 1.0) -> list[Shape]:
    """A solid lit from the upper left, as three shapes to lay over each other: dark edge, half tone, light face."""
    c = centre(shape)
    out = [shape]
    for dx, dy in ((-10, -22), (-26, -58)):
        moved = shift(shape, dx * depth, dy * depth)
        out.append(common(shape, moved, (c[0] + dx * depth / 2, c[1] + dy * depth / 2)))
    return out


def glint(shape: Shape, start: float = 195.0, end: float = 255.0, inset: float = 0.8, thick: float = 0.07) -> Shape:
    """One highlight that follows the edge, pointed at both ends. Angles in degrees, 270 is straight up."""
    c = centre(shape)
    outer, inner = [], []
    for i in range(29):
        u = i / 28
        t = math.radians(start + (end - start) * u)
        r = reach(shape, c, t)
        fat = thick * math.sin(math.pi * u) ** 0.7
        outer.append((c[0] + r * inset * math.cos(t), c[1] + r * inset * math.sin(t)))
        inner.append((c[0] + r * (inset - fat) * math.cos(t), c[1] + r * (inset - fat) * math.sin(t)))
    return outer + inner[::-1]


# ---------------------------------------------------------------- cuts that carry a number


def inside(shape: Shape, inner: Shape, share: float, about: Point) -> Shape:
    """``inner`` made just large enough to take ``share`` of the whole area. Raises if it does not fit in."""
    grown = scale(inner, math.sqrt(share * area(shape) / area(inner)), about)
    for x, y in grown:
        far = math.dist(about, (x, y))
        if far > reach(shape, about, math.atan2(y - about[1], x - about[0])) * 0.985:
            raise ValueError("inner shape does not fit")
    return grown


def cuts(shape: Shape, values: list[float], axis: int = 0) -> list[float]:
    """Where to cut so that the areas of the pieces are in the ratio of ``values``."""
    whole, total, done, out = area(shape), sum(values), 0.0, []
    for value in values[:-1]:
        done += value
        low, high = min(p[axis] for p in shape), max(p[axis] for p in shape)
        for _ in range(50):
            middle = (low + high) / 2
            low, high = (middle, high) if area(half(shape, axis, middle, -1)) / whole < done / total else (low, middle)
        out.append((low + high) / 2)
    return out


def pieces(shape: Shape, at: list[float], axis: int = 0) -> list[Shape]:
    """The shape between each pair of cuts. Use the same cuts for the tones of one body."""
    edges = [-1e6, *at, 1e6]
    out = []
    for a, b in zip(edges, edges[1:]):
        part = half(shape, axis, a, 1)
        out.append(half(part, axis, b, -1) if part else [])
    return out


def snapped(shape: Shape, y: float, teeth: int = 9, depth: float = 46.0, seed: int = 1) -> tuple[Shape, Shape]:
    """Broken in two along a jagged line near ``y``: (upper, lower). Both share the same edge, so they fit together."""
    rnd = random.Random(seed)
    level = [p[0] for p in half(shape, 1, y, 1) if abs(p[1] - y) < 1e-6]
    left, right = min(level), max(level)
    spots = [left + (right - left) * (i + rnd.uniform(-0.28, 0.28)) / (2 * teeth) for i in range(1, 2 * teeth)]
    edge = [(left, y), *((x, y + (-1 if i % 2 else 1) * depth * rnd.uniform(0.3, 0.62)) for i, x in enumerate(spots)), (right, y)]

    def join(part: Shape) -> Shape:
        i = next(i for i, (a, b) in enumerate(zip(part, part[1:] + part[:1])) if abs(a[1] - y) < 1e-6 and abs(b[1] - y) < 1e-6)
        around = part[i + 1:] + part[:i + 1]  # ends at a, starts at b
        between = edge[1:-1] if around[-1][0] < around[0][0] else edge[1:-1][::-1]
        return around + between

    return join(half(shape, 1, y, -1)), join(half(shape, 1, y, 1))
