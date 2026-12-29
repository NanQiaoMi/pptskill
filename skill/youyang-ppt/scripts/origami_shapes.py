"""Folded paper: one sheet, one lamp, and every face as light as it is turned towards the lamp.

``crane`` is a real solid, drawn from any side; ``bellows`` is a standing strip folded to and fro. ``strips`` compares numbers by how
high such a strip is, ``planes`` counts, and ``folding`` folds the same sheet once more with every step.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Solid = tuple[float, float, float]
Box = tuple[float, float, float, float]
Ramp = tuple[tuple[float, str], ...]

DESK, INK, RED, WHITE, SHADE, LINE = "#E8ECE7", "#1E2A33", "#B8231A", "#FBFCF9", "#CBD5CF", "#AEBDB6"
WARM: Ramp = ((0, "#5A0F1C"), (.28, "#8F1A20"), (.52, "#CC2E1E"), (.74, "#EE5A35"), (1, "#FF9C78"))
PALE: Ramp = ((0, "#7C8F88"), (.3, "#A3B3AC"), (.6, "#D6DFD9"), (1, "#FFFFFF"))
LAMP: Solid = (-.622, .301, .723)


class OrigamiError(ValueError):
    """The paper cannot be folded like this; the message says what to change."""


def tone(light: float, ramp: Ramp = WARM) -> str:
    light = min(1.0, max(0.0, light))
    for (a, low), (b, high) in zip(ramp, ramp[1:]):
        if light <= b:
            return mix(low, high, (light - a) / (b - a))
    return ramp[-1][1]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(p * q for p, q in zip(a, b))


def _normal(face: Sequence[Solid]) -> Solid:
    a, b = ([q - p for p, q in zip(face[0], face[i])] for i in (1, 2))
    n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    long = math.sqrt(_dot(n, n)) or 1.0
    return n[0] / long, n[1] / long, n[2] / long


class View:
    """Where a point in space is on the page: ``k`` px to the unit, turned by ``yaw`` and seen from ``pitch`` degrees above."""

    def __init__(self, x: float, y: float, k: float, yaw: float = -32, pitch: float = 40) -> None:
        a, b = math.radians(yaw), math.radians(pitch)
        self.x, self.y, self.k, self.c, self.n, self.cp, self.sp = x, y, k, math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        self.eye = (self.n * self.cp, self.c * self.cp, -self.sp)

    def deep(self, p: Solid) -> float:
        return (p[0] * self.n + p[1] * self.c) * self.cp - p[2] * self.sp

    def __call__(self, p: Solid) -> Point:
        u, w = p[0] * self.c - p[1] * self.n, p[0] * self.n + p[1] * self.c
        return self.x + u * self.k, self.y - (w * self.sp + p[2] * self.cp) * self.k


def crane(up: float = 1.0, span: float = 2.6) -> list[tuple[Solid, ...]]:
    """The faces of a paper crane: its head along x, its wings along y, their tips ``up`` high and ``span`` out."""
    faces: list[tuple[Solid, ...]] = []
    top, keel = (0.0, 0.0, .46), (0.0, 0.0, -.55)
    part = lambda a, b, k: tuple(p + (q - p) * k for p, q in zip(a, b))  # noqa: E731
    for s in (1, -1):
        a, b, m, tip = (.70, s * .12, -.02), (-.70, s * .12, -.02), (0, s * .36, .24), (-.42, s * span, up)
        a2 = part(a, m, .36)
        faces += [(a2, m, tip), (m, b, tip), (a, a2, tip), (a, m, top), (m, b, top), (a, b, keel)]
        for q, end in ((1, (1.95, 0, 1.30)), (-1, (-2.15, 0, 1.12))):
            ridge, side, low = (q * .66, 0, .10), (q * .62, s * .13, -.06), (q * .22, 0, -.40)
            faces += [(ridge, side, end), (side, low, end)]
            if q > 0:
                h = part(low, end, .80)
                faces.append((end, (2.36, 0, .74), (h[0], s * .02, h[2])))
    return [*faces, ((.70, .12, -.02), (.70, -.12, -.02), top), ((-.70, .12, -.02), (-.70, -.12, -.02), top)]


def solid(paper, faces: Sequence[Sequence[Solid]], view: View, ramp: Ramp = WARM) -> None:
    """Faces of folded paper, the far ones first, each as light as the lamp makes it."""
    put(paper, join(poly([view(p) for p in f]) for f in faces), tone(.5, ramp))
    for f in sorted(faces, key=lambda f: -sum(map(view.deep, f)) / len(f)):
        n = _normal(f)
        light = _dot(n, LAMP) * (-1 if _dot(n, view.eye) > 0 else 1)
        paper.fill([view(p) for p in f], tone(.34 + .66 * light, ramp))


def shadow(faces: Sequence[Sequence[Solid]], view: View, z: float) -> Shape:
    """What the lamp leaves dark on a table at height ``z``."""
    fall = lambda p: view((p[0] - LAMP[0] * (p[2] - z) / LAMP[2], p[1] - LAMP[1] * (p[2] - z) / LAMP[2], z))  # noqa: E731
    return join(poly([fall(p) for p in f]) for f in faces)


def creases() -> tuple[list[tuple[Point, Point]], list[tuple[Point, Point]]]:
    """The folds of a crane on its open sheet, from -1 to 1: those that stand up, and those that go down."""
    t, up, down = 1 - math.tan(math.pi / 8), [], []
    for sx in (1, -1):
        for sy in (1, -1):
            up += [((0, 0), (sx, sy)), ((0, sy * t), (sx * t, 0))]
            down += [((sx, sy), (0, sy * t)), ((sx, sy), (sx * t, 0))]
    for s in (1, -1):
        down += [((0, 0), (0, s * t)), ((0, 0), (s * t, 0))]
        up += [((0, s * t), (0, s)), ((s * t, 0), (s, 0))]
    return up, down


def _dash(a: Point, b: Point, width: float, on: float = 11, off: float = 8) -> list[Shape]:
    long, out, s = math.dist(a, b), [], 0.0
    u = ((b[0] - a[0]) / long, (b[1] - a[1]) / long)
    while s < long:
        e = min(long, s + on)
        out.append(stroke([(a[0] + u[0] * s, a[1] + u[1] * s), (a[0] + u[0] * e, a[1] + u[1] * e)], width, round_ends=False))
        s += on + off
    return out


def sheet(paper, at: Callable[[Point], Point], *, width: float = 2, color: str = LINE, fill: str = WHITE) -> None:
    """An open sheet that keeps the folds of a crane; ``at`` says where a point of the paper is on the page."""
    corners = [at(p) for p in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    put(paper, poly(corners), fill)
    up, down = creases()
    lines = [stroke([at(a), at(b)], width, round_ends=False) for a, b in up] + [d for a, b in down for d in _dash(at(a), at(b), width)]
    put(paper, join(lines) & poly(corners), color)


def bellows(paper, x: float, top: float, foot: float, wide: float, faces: int, ramp: Ramp = WARM, *, lean: float = .22) -> None:
    """A strip of paper folded to and fro ``faces`` times, standing on ``foot`` and exactly as high as ``top``."""
    high, shift = (foot - top) / faces, wide * lean
    left = x - (wide + shift) / 2
    put(paper, poly([(left + shift, foot - high * .5), (left + wide + shift, foot - high * .5), (left + wide * 1.25 + shift, foot), (left + wide * .3, foot)]) if high > 0 else Shape(), SHADE)
    for i in range(faces):
        low, a, b = foot - high * i, (0, shift)[i % 2], (shift, 0)[i % 2]
        paper.fill([(left + a, low), (left + a + wide, low), (left + b + wide, low - high), (left + b, low - high)], tone((.30, .72)[i % 2] if ramp is WARM else (.34, .86)[i % 2], ramp))


def strips(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A folded strip for each number, standing exactly as high as the number is large; the one that matters is red. Returns the middle
    of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise OrigamiError("要 2–7 个大于 0 的数")
    step, most, foot, spots, sheets = w / len(values), max(values), y + h, [], []
    wide = min(step * .56, 150)
    if wide < 24 or h * min(values) / most < 12:
        raise OrigamiError("纸条太矮或太窄，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    each = max(h / 13, 14)
    for i, value in enumerate(values):
        mid, high = x + step * (i + .5), h * value / most
        sheets.append(Print())
        bellows(sheets[-1], mid, foot - high, foot, wide, max(1, round(high / each)), WARM if focus is None or i + 1 == focus else PALE)
        spots.append((mid, foot - high))
    side_by_side(paper, sheets)
    return spots


def plane(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A paper plane in a place ``w`` wide, on its way up to the right; or a sheet nobody has folded."""
    k = w * .43
    at = lambda u, v: (x + u * k, y + v * k)  # noqa: E731
    if on:
        paper.fill([at(-1, -.12), at(1, -.72), at(-.34, .22)], tone(.86))
        paper.fill([at(-.34, .22), at(1, -.72), at(-.22, .74)], tone(.16))
        paper.fill([at(-.04, .30), at(1, -.72), at(.44, .60)], tone(.62))
    else:
        paper.fill([at(-.62, -.62), at(.62, -.62), at(.62, .62), at(-.62, .62)], "#D6DFD9")
        put(paper, join([stroke([at(-.62, -.62), at(.62, .62)], max(1, w * .02), round_ends=False), stroke([at(-.62, .62), at(.62, -.62)], max(1, w * .02), round_ends=False)]), LINE)


def planes(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` sheets in rows; the first ``lit`` have been folded into planes, the rest are still flat. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise OrigamiError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 210, across)
    if wide < 16:
        raise OrigamiError("纸飞机太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheets.append(Print())
        plane(sheets[-1], a, b, wide, on=i < lit)
    side_by_side(paper, sheets)
    return spots


def bent(paper, x: float, y: float, k: float, corners: int, ramp: Ramp = PALE) -> None:
    """A square sheet, ``k`` from its middle to its side, with so many of its four corners folded to the middle."""
    around = [(-k, -k), (0, -k), (k, -k), (k, 0), (k, k), (0, k), (-k, k), (-k, 0)]
    keep = [p for i, p in enumerate(around) if i % 2 or i // 2 >= corners]
    put(paper, poly([(x + a, y + b) for a, b in keep]).move(k * .07, k * .07), SHADE)
    paper.fill([(x + a, y + b) for a, b in keep], WHITE)
    for i in range(corners):
        a, b = around[(2 * i - 1) % 8], around[2 * i + 1]
        paper.fill([(x + a[0], y + a[1]), (x + b[0], y + b[1]), (x, y)], tone((.5, .3, .42, .22)[i], ramp))


def folding(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same sheet at every step, folded once more each time; at ``focus`` it is a crane, after that nobody has touched it. Returns
    the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise OrigamiError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise OrigamiError("focus 是第几步，从 1 数起")
    step, now, spots = w / count, focus or count, []
    k = min(step * .33, h * .30)
    if k < 24:
        raise OrigamiError("地方太小，看不出折了几下；把 box 放大")
    middle = y + h * .56
    for i in range(count):
        mid = x + step * (i + .5)
        if i == now - 1:
            solid(paper, crane(), View(mid, middle, min(step * .196, h * .17)))
        else:
            bent(paper, mid, middle, k, min(4, i + 1) if i < now else 0)
            if i >= now:
                put(paper, join([stroke([(mid - k, middle - k), (mid + k, middle + k)], 2, round_ends=False), stroke([(mid - k, middle + k), (mid + k, middle - k)], 2, round_ends=False)]), LINE)
        spots.append((mid, middle - k))
    return spots


__all__ = ["DESK", "INK", "LINE", "OrigamiError", "PALE", "Print", "RED", "SHADE", "Trimmed", "View", "WARM", "WHITE", "bellows", "bent", "crane", "creases", "folding", "join", "oval", "plane", "planes", "poly", "put", "rect", "shadow", "sheet", "side_by_side", "solid", "strips", "stroke", "tone"]
