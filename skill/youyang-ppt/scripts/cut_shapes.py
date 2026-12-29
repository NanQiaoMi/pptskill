"""Shapes that can be joined, cut and cut away from each other, for the styles that draw whole things out of flat colour.

A ``Shape`` is made from points, ovals, soft outlines and thick lines; ``|``, ``&`` and ``-`` combine two of them. ``put`` lays
one on a sheet as plain polygons without holes, so that every program fills it the same way.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Iterable, Sequence
from typing import Any

import pathops

Point = tuple[float, float]
_OPTIONS = {"fix_winding": True, "keep_starting_points": False}


def _area(ring: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]])) / 2


class Shape:
    """A flat shape; it never changes once it is made."""

    def __init__(self, path: Any = None) -> None:
        self.path = path if path is not None else pathops.Path(fillType=pathops.FillType.WINDING)

    def _with(self, other: Shape, how: Any) -> Shape:
        return Shape(pathops.op(self.path, other.path, how, **_OPTIONS))

    def __or__(self, other: Shape) -> Shape:
        return self._with(other, pathops.PathOp.UNION)

    def __and__(self, other: Shape) -> Shape:
        return self._with(other, pathops.PathOp.INTERSECTION)

    def __sub__(self, other: Shape) -> Shape:
        return self._with(other, pathops.PathOp.DIFFERENCE)

    def move(self, x: float, y: float) -> Shape:
        return Shape(self.path.transform(1, 0, 0, 1, x, y))

    def turn(self, angle: float, x: float = 0.0, y: float = 0.0) -> Shape:
        """Turned by ``angle`` (radians, clockwise on the page) around (x, y)."""
        c, s = math.cos(angle), math.sin(angle)
        return Shape(self.path.transform(c, s, -s, c, x - c * x + s * y, y - s * x - c * y))

    def _raw(self) -> list[list[Point]]:
        rings: list[list[Point]] = []
        for verb, points in self.path.segments:
            if verb == "moveTo":
                rings.append([points[0]])
            elif verb == "lineTo":
                rings[-1].append(points[0])
        return [r for r in rings if len(r) > 2 and abs(_area(r)) > 0.05]

    def rings(self) -> list[list[Point]]:
        """Plain polygons without holes: a shape with a hole comes apart along a line through the hole."""
        rings = self._raw()
        if not rings:
            return []
        way = 1 if _area(max(rings, key=lambda r: abs(_area(r)))) > 0 else -1
        holes = [r for r in rings if _area(r) * way < 0]
        if not holes:
            return rings
        hole = max(holes, key=lambda r: abs(_area(r)))
        middle = (min(p[0] for p in hole) + max(p[0] for p in hole)) / 2
        points = [p for r in rings for p in r]
        x0, y0, x1, y1 = min(p[0] for p in points) - 9, min(p[1] for p in points) - 9, max(p[0] for p in points) + 9, max(p[1] for p in points) + 9
        return (self & rect(x0, y0, middle - x0, y1 - y0)).rings() + (self & rect(middle, y0, x1 - middle, y1 - y0)).rings()


def poly(points: Sequence[Point]) -> Shape:
    path = pathops.Path(fillType=pathops.FillType.WINDING)
    pen = path.getPen(glyphSet=None)
    pen.moveTo(points[0])
    for point in points[1:]:
        pen.lineTo(point)
    pen.closePath()
    return Shape(path)


def oval(x: float, y: float, a: float, b: float | None = None, sides: int = 40, turn: float = 0.0) -> Shape:
    b = a if b is None else b
    shape = poly([(x + a * math.cos(2 * math.pi * i / sides), y + b * math.sin(2 * math.pi * i / sides)) for i in range(sides)])
    return shape.turn(turn, x, y) if turn else shape


def rect(x: float, y: float, w: float, h: float, r: float = 0.0) -> Shape:
    """A box, its corners rounded by ``r``."""
    r = min(r, w / 2, h / 2)
    if r <= 0:
        return poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180))
    return poly([(cx + r * math.cos(math.radians(a + k * 18)), cy + r * math.sin(math.radians(a + k * 18))) for cx, cy, a in corners for k in range(6)])


def curve(points: Sequence[Point], closed: bool = False, fine: int = 6) -> list[Point]:
    """A smooth line through the points."""
    n = len(points)
    at = (lambda i: points[i % n]) if closed else (lambda i: points[max(0, min(n - 1, i))])
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        for t in (k / fine for k in range(fine)):
            out.append(tuple(0.5 * (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t * t + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t**3) for z in (0, 1)))
    return out if closed else [*out, tuple(points[-1])]


def blob(points: Sequence[Point], fine: int = 6) -> Shape:
    """A soft shape whose edge runs through the points."""
    return poly(curve(points, True, fine))


def drawn(outline: str, fine: int = 6) -> Shape:
    """The shape of an SVG outline; its curves become ``fine`` straight pieces each."""
    from fontTools.pens.recordingPen import RecordingPen  # noqa: PLC0415
    from fontTools.svgLib.path import parse_path  # noqa: PLC0415

    pen = RecordingPen()
    parse_path(outline, pen)
    rings: list[list[Point]] = []
    for verb, points in pen.value:
        if verb == "moveTo":
            rings.append([points[0]])
        elif verb == "lineTo":
            rings[-1].append(points[0])
        elif verb in ("curveTo", "qCurveTo"):
            hull = [rings[-1][-1], *points]
            n = len(hull) - 1
            for t in (k / fine for k in range(1, fine + 1)):
                rings[-1].append(tuple(sum(math.comb(n, i) * (1 - t) ** (n - i) * t**i * hull[i][z] for i in range(n + 1)) for z in (0, 1)))
    return poly(rings[0]) if len(rings) == 1 else join(poly(r) for r in rings)


def join(shapes: Iterable[Shape]) -> Shape:
    builder = pathops.OpBuilder(**_OPTIONS)
    for shape in shapes:
        builder.add(shape.path, pathops.PathOp.UNION)
    return Shape(builder.resolve())


def stroke(line: Sequence[Point], width: float, *, smooth: bool = False, round_ends: bool = True, fine: int = 6) -> Shape:
    """A line as thick as ``width``; its corners, and its ends unless told otherwise, are round."""
    points, r, pieces = curve(line, False, fine) if smooth else list(line), width / 2, []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        long = math.hypot(bx - ax, by - ay)
        if long > 1e-6:
            u, v = (by - ay) / long * r, (ax - bx) / long * r
            pieces.append(poly([(ax + u, ay + v), (bx + u, by + v), (bx - u, by - v), (ax - u, ay - v)]))
    knots = points if round_ends else points[1:-1]
    return join([*pieces, *(oval(x, y, r, sides=14 if width > 5 else 8) for x, y in knots)])


def put(paper: Any, shape: Shape, color: str) -> None:
    for ring in shape.rings():
        paper.fill(ring, color)


@functools.lru_cache(maxsize=64)
def _visible(layers: tuple[tuple[str, tuple[tuple[Point, ...], ...]], ...]) -> list[tuple[str, list[list[Point]]]]:
    """The same drawing is asked for again in every style, so the last ones are kept."""
    seen, parts = Shape(), {}
    for color, rings in reversed(layers):
        shape = join(poly(r) for r in rings)
        parts.setdefault(color, []).append(shape - seen)
        seen = seen | shape
    whole = {color: join(shapes).rings() for color, shapes in parts.items()}
    order = sorted(whole, key=lambda c: -sum(abs(_area(r)) for r in whole[c]))
    return [(c, seen.rings() if i == 0 else whole[c]) for i, c in enumerate(order)]


def flatten(paper: Any, start: int = 0) -> None:
    """Keep only what can be seen of the layers from ``start`` on, each colour as one shape. The whole outline goes underneath in
    the colour there is most of, so that nothing else shines through between two neighbours."""
    layers, paper.layers = paper.layers[start:], paper.layers[:start]
    for color, rings in _visible(tuple((c, tuple(tuple(map(tuple, r)) for r in rings)) for c, rings in layers)):
        for ring in rings:
            paper.fill(ring, color)


__all__ = ["Shape", "blob", "curve", "drawn", "flatten", "join", "oval", "poly", "put", "rect", "stroke"]
