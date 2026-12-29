"""A still life: jars, bottles, bowls, a jug and a teapot on one table, in one light from the side.

The vessels are real solids. An outline is turned round its axis, handles and spouts are bent tubes, and every tone is
the exact place on that solid where the light passes a threshold, so each edge is smooth and nothing is painted by eye.
Shadows are cast by the same light. The numbers are measured: ``measured`` makes vessels of one width as high as
their numbers, ``daylight`` turns one bottle's shadow with the hours, and on a ``shelf`` one cup is one.
Everything comes out as flat polygons in five tones of one glaze.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache

from cyanotype_shapes import Print, mix
from texture_kit import overlap

Point = tuple[float, float]
Vector = tuple[float, float, float]
Box = tuple[float, float, float, float]
Shapes = list[list[Point]]
PI, cos, sin = math.pi, math.cos, math.sin

WALL, TABLE, SHADOW, CONTACT, FRONT, INK, RED = "#DDD8CD", "#EDE8DC", "#C5BDAF", "#8A8177", "#CFC7B8", "#2B303A", "#A0381F"
WOOD, WOOD_LIGHT, WOOD_DARK = "#B79F82", "#D2BFA3", "#8E7860"
NIGHT, NIGHT_TABLE, NIGHT_SHADE, GLOW, CREAM = "#2E3140", "#393A47", "#23252F", "#E3A56B", "#F3E9D6"
BASE = {"cream": "#D9CFBB", "white": "#DDD6C8", "clay": "#B98367", "pink": "#CDA598", "sage": "#97A48B", "blue": "#4C5B74", "red": "#C0492B", "raw": "#B5A28C", "linen": "#C9CCC8"}
OWN = {"red": {"light": "#DD7350", "dark": "#7A2C27", "glint": "#983A2A"}, "white": {"light": "#F8F4EA", "dark": "#9A9594", "glint": "#B9B2AA"}}
TONES = ("light", "mid", "dark", "glint", "hollow", "shine")
LIGHT: Vector = (-0.64, 0.60, 0.48)  # from the upper left, a little in front
BOUNCE: Vector = (0.94, -0.33, 0.12)  # what the table throws back into the dark side
GLAZES = tuple(g for g in BASE if g != "linen")

# From the foot to the mouth, as parts of the greatest radius and of the height; a new list starts at every sharp turn.
OUTLINES: dict[str, list[list[Point]]] = {
    "bottle": [[(0.46, 0), (0.47, 0.018)], [(0.47, 0.018), (0.72, 0.07), (0.95, 0.19), (1, 0.30), (0.86, 0.42), (0.52, 0.53), (0.30, 0.64), (0.245, 0.78), (0.245, 0.90), (0.29, 0.965), (0.37, 1)]],
    "slim": [[(0.66, 0), (0.68, 0.015)], [(0.68, 0.015), (0.88, 0.12), (1, 0.32), (0.95, 0.50), (0.74, 0.64), (0.47, 0.75), (0.36, 0.85), (0.38, 0.94), (0.52, 1)]],
    "jar": [[(0.55, 0), (0.57, 0.03)], [(0.57, 0.03), (0.74, 0.22), (0.93, 0.48), (1, 0.67), (0.90, 0.82), (0.66, 0.895)], [(0.66, 0.895), (0.63, 0.93), (0.65, 0.975), (0.70, 1)]],
    "round": [[(0.52, 0), (0.54, 0.035)], [(0.54, 0.035), (0.86, 0.22), (1, 0.48), (0.90, 0.74), (0.66, 0.90)], [(0.66, 0.90), (0.64, 0.95), (0.70, 1)]],
    "column": [[(0.92, 0), (0.95, 0.02)], [(0.95, 0.02), (0.985, 0.20), (1, 0.44), (0.985, 0.62), (0.88, 0.75), (0.60, 0.825), (0.42, 0.875), (0.38, 0.93), (0.40, 0.975), (0.47, 1)]],
    "bowl": [[(0.42, 0), (0.43, 0.13)], [(0.43, 0.13), (0.66, 0.24), (0.86, 0.52), (0.96, 0.82), (1, 1)]],
    "cup": [[(0.60, 0), (0.62, 0.07)], [(0.62, 0.07), (0.84, 0.20), (0.96, 0.50), (1, 1)]],
    "jug": [[(0.62, 0), (0.63, 0.025)], [(0.63, 0.025), (0.86, 0.13), (1, 0.31), (0.94, 0.50), (0.72, 0.66), (0.58, 0.77), (0.57, 0.86), (0.66, 1)]],
    "teapot": [[(0.56, 0), (0.58, 0.03)], [(0.58, 0.03), (0.88, 0.17), (1, 0.37), (0.92, 0.56), (0.64, 0.695)], [(0.64, 0.695), (0.60, 0.71)], [(0.61, 0.71), (0.61, 0.735)], [(0.61, 0.735), (0.46, 0.80), (0.20, 0.845), (0.10, 0.86)], [(0.10, 0.86), (0.085, 0.885), (0.15, 0.935), (0.13, 0.98), (0.05, 1), (0.01, 1)]],
    "potless": [[(0.56, 0), (0.58, 0.043)], [(0.58, 0.043), (0.88, 0.245), (1, 0.532), (0.92, 0.806), (0.64, 1)]],  # a teapot whose lid is off
    "lid": [[(0.90, 0), (1, 0.03)], [(1, 0.03), (1, 0.16)], [(1, 0.16), (0.76, 0.42), (0.33, 0.53), (0.16, 0.56)], [(0.16, 0.56), (0.14, 0.64), (0.25, 0.80), (0.21, 0.94), (0.08, 1), (0.01, 1)]],
}
CLOSED = ("teapot", "lid")
KINDS = tuple(OUTLINES)


class StillError(ValueError):
    """The table cannot be laid like this; the message says what to change."""


# ---------------------------------------------------------------- the eye, the light and the vessels


@dataclass(frozen=True)
class View:
    """Looking down at ``pitch`` degrees; the middle of the table is at (x, y) on the page."""

    pitch: float = 13.0
    x: float = 0.0
    y: float = 0.0
    light: Vector = LIGHT

    @property
    def eye(self) -> Vector:
        return (0.0, sin(math.radians(self.pitch)), cos(math.radians(self.pitch)))

    @property
    def lamp(self) -> Vector:
        return _unit(self.light)

    def at(self, x: float, up: float, z: float) -> Point:
        """Where a place on the page is: right, up from the table, towards the viewer."""
        _, s, c = self.eye
        return self.x + x, self.y - up * c + z * s


@dataclass(frozen=True)
class Vessel:
    kind: str
    x: float
    z: float
    radius: float
    height: float
    glaze: str = "cream"
    turn: float = 0.0  # where handle and spout point, 0 is to the right
    base: float = 0.0  # height of the board it stands on
    dusk: float = 0.0  # how much of the day is gone, 0 to 1


def shades(glaze: str, dusk: float = 0.0) -> dict[str, str]:
    """The tones of one glaze, from the lit side to the inside."""
    b = BASE[glaze]
    deep = glaze == "blue"
    out = {
        "light": mix(b, "#FFF8E8", 0.30 if deep else 0.52), "mid": b, "dark": mix(b, "#373546", 0.50 if deep else 0.46),
        "glint": mix(b, "#4A4348", 0.30 if deep else 0.28), "hollow": mix(b, "#26242F", 0.74), "shine": mix(b, "#FFFDF4", 0.88),
    } | OWN.get(glaze, {})
    return {k: mix(v, NIGHT_SHADE, dusk * (0.8 if k == "light" else 1)) for k, v in out.items()} if dusk else out


def _unit(v: Vector) -> Vector:
    long = math.sqrt(sum(k * k for k in v))
    return (v[0] / long, v[1] / long, v[2] / long)


def _dot(a: Vector, b: Vector) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


# ---------------------------------------------------------------- outlines


def _spline(points: Sequence[Point], steps: int = 24) -> list[Point]:
    """A curve through the points without a jump in how much it bends, so the edge of a tone has no kink."""
    n = len(points)
    if n < 3:
        (a, b), (c, d) = points
        return [(a + (c - a) * i / 4, b + (d - b) * i / 4) for i in range(5)]
    h = [math.sqrt(math.dist(a, b)) for a, b in zip(points, points[1:])]
    bends = []
    for k in (0, 1):
        low, mid, up, want = [0.0], [1.0], [-0.6], [0.0]
        for i in range(1, n - 1):
            low.append(h[i - 1])
            mid.append(2 * (h[i - 1] + h[i]))
            up.append(h[i])
            want.append(6 * ((points[i + 1][k] - points[i][k]) / h[i] - (points[i][k] - points[i - 1][k]) / h[i - 1]))
        low.append(-0.6)
        mid.append(1.0)
        up.append(0.0)
        want.append(0.0)
        for i in range(1, n):
            w = low[i] / mid[i - 1]
            mid[i] -= w * up[i - 1]
            want[i] -= w * want[i - 1]
        m = [0.0] * n
        m[-1] = want[-1] / mid[-1]
        for i in range(n - 2, -1, -1):
            m[i] = (want[i] - up[i] * m[i + 1]) / mid[i]
        bends.append(m)
    out = []
    for i in range(n - 1):
        for j in range(steps):
            t = h[i] * j / steps
            q = h[i] - t
            out.append(tuple((m[i] * q**3 + m[i + 1] * t**3) / (6 * h[i]) + (points[i][k] / h[i] - m[i] * h[i] / 6) * q + (points[i + 1][k] / h[i] - m[i + 1] * h[i] / 6) * t for k, m in enumerate(bends)))
    return [*out, points[-1]]  # type: ignore[list-item]


Row = tuple[float, float, float, float]  # radius, height, and the way the skin faces: outwards, upwards


def _rows(line: Sequence[Point], step: float, inward: bool = False) -> list[Row]:
    faces = []
    for i in range(len(line)):
        (a, b), (c, d) = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        long = math.hypot(c - a, d - b) or 1.0
        k = -1 if inward else 1
        faces.append((k * (d - b) / long, -k * (c - a) / long))
    run = [0.0]
    for a, b in zip(line, line[1:]):
        run.append(run[-1] + math.dist(a, b))
    cells, out, j = max(5, min(100, round(run[-1] / step))), [], 0
    for i in range(cells + 1):
        want = run[-1] * i / cells
        while j < len(run) - 2 and run[j + 1] < want:
            j += 1
        t = (want - run[j]) / ((run[j + 1] - run[j]) or 1.0)
        mixd = [line[j][k] * (1 - t) + line[j + 1][k] * t for k in (0, 1)] + [faces[j][k] * (1 - t) + faces[j + 1][k] * t for k in (0, 1)]
        out.append(tuple(mixd))
    return out  # type: ignore[return-value]


@dataclass(frozen=True)
class _Skin:
    outside: tuple[tuple[Row, ...], ...]
    lip: tuple[Row, ...]
    inside: tuple[Row, ...]
    mouth: float  # radius of the opening


@lru_cache(maxsize=512)
def _unit_outline(kind: str) -> tuple[tuple[Point, ...], ...]:
    if kind not in OUTLINES:
        raise StillError(f"没有这种器物：{kind}；可用 {'、'.join(KINDS)}")
    parts = [_spline(part) for part in OUTLINES[kind]]
    wide, high = max(r for part in parts for r, _ in part), max(h for part in parts for _, h in part)
    return tuple(tuple((r / wide, h / high) for r, h in part) for part in parts)


def _wall(radius: float) -> float:
    return max(3.0, min(8.0, radius * 0.075)) if radius < 200 else radius * 0.05


@lru_cache(maxsize=512)
def _skin(kind: str, radius: float, height: float) -> _Skin:
    parts = [[(r * radius, h * height) for r, h in part] for part in _unit_outline(kind)]
    step = max(4.0, math.hypot(radius, height) / 95)
    outside = tuple(tuple(_rows(part, step)) for part in parts)
    if kind in CLOSED:
        return _Skin(outside, (), (), 0.0)
    wall, whole = _wall(radius), [p for i, part in enumerate(parts) for p in (part if not i else part[1:])]
    floor, inner = height * (0.20 if kind == "bowl" else 0.06) + 2, []
    for i in range(0, len(whole), 3):
        (a, b), (c, d) = whole[max(0, i - 1)], whole[min(len(whole) - 1, i + 1)]
        long = math.hypot(c - a, d - b) or 1.0
        r, h = whole[i][0] - (d - b) / long * wall, whole[i][1] + (c - a) / long * wall
        if h > floor and r > 1 and (not inner or h > inner[-1][1]):
            inner.append((r, h))
    top, end = whole[-1], inner[-1]
    middle, size = ((top[0] + end[0]) / 2, (top[1] + end[1]) / 2), math.dist(top, end) / 2
    start = math.atan2(top[1] - middle[1], top[0] - middle[0])
    ring = [(middle[0] + size * cos(start + PI * i / 16), middle[1] + size * sin(start + PI * i / 16)) for i in range(17)]
    lip = tuple((r, h, cos(start + PI * i / 16), sin(start + PI * i / 16)) for i, (r, h) in enumerate(ring))
    bottom = [(inner[0][0] * k, floor) for k in (0.02, 0.3, 0.6, 0.85)]
    return _Skin(outside, lip, tuple(_rows([*bottom, *inner], step, inward=True)), end[0])


def rise(view: View, kind: str, radius: float, height: float) -> tuple[float, float]:
    """How far the drawn vessel reaches above and below the middle of its foot, in pixels on the page."""
    _, s, c = view.eye
    skin = _skin(kind, radius, height)
    rows = [q for part in skin.outside for q in part] + list(skin.lip)
    return max(h * c + r * s for r, h, *_ in rows), max(r * s - h * c for r, h, *_ in rows)


def as_high(view: View, kind: str, radius: float, pixels: float) -> float:
    """The height that makes the drawing exactly ``pixels`` high, from its lowest to its highest point."""
    _, s, c = view.eye
    height = pixels / c
    for _ in range(30):
        height += (pixels - sum(rise(view, kind, radius, height))) / c
        if height < 6:
            raise StillError("这个数太小，器物比自己的底还矮；减小宽度，或者换一组相差没那么大的数")
    return height


# ---------------------------------------------------------------- tones: thresholds on the solid, traced in its own coordinates


def _trace(field: list[list[float]]) -> list[list[Point]]:
    """Outlines of the part of a grid above zero, in grid coordinates (column, row)."""
    wide = len(field[0])
    edge = [-1e-3] * (wide + 2)
    f = [edge, *([-1e-3, *(v if abs(v) > 1e-9 else 1e-9 for v in row), -1e-3] for row in field), edge]
    follow: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    turns = {1: ((3, 0),), 2: ((0, 1),), 3: ((3, 1),), 4: ((1, 2),), 5: ((3, 0), (1, 2)), 6: ((0, 2),), 7: ((3, 2),), 8: ((2, 3),), 9: ((2, 0),), 10: ((0, 1), (2, 3)), 11: ((2, 1),), 12: ((1, 3),), 13: ((1, 0),), 14: ((0, 3),)}
    for j in range(len(f) - 1):
        a, b = f[j], f[j + 1]
        for i in range(wide + 1):
            code = (a[i] > 0) + 2 * (a[i + 1] > 0) + 4 * (b[i + 1] > 0) + 8 * (b[i] > 0)
            if 0 < code < 15:
                spots = ((j, i, 0), (j, i + 1, 1), (j + 1, i, 0), (j, i, 1))
                for p, q in turns[code]:
                    follow[spots[p]] = spots[q]

    def spot(key: tuple[int, int, int]) -> Point:
        j, i, down = key
        a, b = f[j][i], f[j + 1][i] if down else f[j][i + 1]
        t = a / (a - b)
        return (i - 1.0, j + t - 1) if down else (i + t - 1, j - 1.0)

    out = []
    while follow:
        first, at = follow.popitem()
        ring = [first]
        while at != first and at in follow:
            ring.append(at)
            at = follow.pop(at)
        if len(ring) > 3:
            out.append([spot(k) for k in ring])
    return out


def _thin(line: list[Point], slack: float) -> list[Point]:
    keep, todo = {0, len(line) - 1}, [(0, len(line) - 1)]
    while todo:
        a, b = todo.pop()
        (x, y), (u, v) = line[a], line[b]
        long, worst, far = math.hypot(u - x, v - y), slack, -1
        for i in range(a + 1, b):
            p, q = line[i][0] - x, line[i][1] - y
            d = abs(p * (v - y) - q * (u - x)) / long if long > 1e-6 else math.hypot(p, q)
            if d > worst:
                worst, far = d, i
        if far >= 0:
            keep.add(far)
            todo += [(a, far), (far, b)]
    return [line[i] for i in sorted(keep)]


def _area(shape: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, [*shape[1:], shape[0]])) / 2


def _outlines(field: list[list[float]], place: Callable[[float, float], Point], least: float = 5.0, slack: float = 0.12) -> Shapes:
    out, wide, high = [], len(field[0]) - 1.0, len(field) - 1.0
    for ring in _trace(field):
        shape = [place(min(wide, max(0.0, u)), min(high, max(0.0, v))) for u, v in ring]
        if abs(_area(shape)) < least:
            continue
        half = max(range(len(shape)), key=lambda i: math.dist(shape[0], shape[i]))
        shape = _thin(shape[: half + 1], slack)[:-1] + _thin([*shape[half:], shape[0]], slack)[:-1]
        if len(shape) > 2:
            out.append(shape)
    if out and _area(max(out, key=lambda q: abs(_area(q)))) < 0:
        out = [q[::-1] for q in out]
    return out


@dataclass(frozen=True)
class _Solid:
    """What a vessel throws a shadow with: rings one above the other, and beads along its handle and spout."""

    x: float
    z: float
    wide: float
    rings: tuple[Point, ...]  # radius, height above the table
    beads: tuple[tuple[Vector, float], ...]
    middle: Vector
    reach: float


def _lip_out(v: Vessel) -> tuple[float, float]:
    return (v.radius * 0.30, v.height * 0.17) if v.kind == "jug" else (0.0, 1.0)


Tube = tuple[tuple[tuple[float, float, float], ...], float, bool]  # (along, up, radius) points, how flat, open end


@lru_cache(maxsize=256)
def _tubes(kind: str, r: float, h: float) -> tuple[Tube, ...]:
    def pipe(points: Sequence[Point], size: Callable[[float], float], flat: float, hole: bool) -> Tube:
        line = [(a * r, b * h) for a, b in points]
        curve = _spline(line, 12)
        n = len(curve) - 1
        return tuple((a, b, size(i / n) * r) for i, (a, b) in enumerate(curve)), flat, hole

    if kind == "jug":
        return (pipe([(-0.38, 0.86), (-0.62, 0.925), (-0.98, 0.965), (-1.42, 0.86), (-1.50, 0.66), (-1.24, 0.46), (-0.88, 0.35)], lambda u: 0.115 - 0.03 * sin(PI * u), 1.5, False),)
    k = {"teapot": 1.0, "potless": 1 / 0.695}.get(kind)
    if k is None:
        return ()
    spout = [(0.80, 0.23), (1.18, 0.33), (1.42, 0.52), (1.55, 0.68), (1.74, 0.735)]
    handle = [(-0.84, 0.55), (-1.18, 0.68), (-1.52, 0.62), (-1.60, 0.42), (-1.34, 0.24), (-0.90, 0.22)]
    return (
        pipe([(a, b * k) for a, b in spout], lambda u: 0.27 * (1 - u) ** 1.3 + 0.105, 1.0, True),
        pipe([(a, b * k) for a, b in handle], lambda u: 0.088, 1.45, False),
    )


@lru_cache(maxsize=512)
def _solid(v: Vessel) -> _Solid:
    skin = _skin(v.kind, v.radius, v.height)
    rows = [q for part in skin.outside for q in part] + list(skin.lip[1:12:2])
    c, s = cos(v.turn), sin(v.turn)
    beads = tuple(((v.x + a * c, v.base + b, v.z + a * s), r) for line, _, _ in _tubes(v.kind, v.radius, v.height) for a, b, r in line[::2])
    lip = _lip_out(v)[0]
    if lip:  # the pouring lip, as three beads
        beads += tuple(((v.x + (v.radius * 0.66 + lip * k) * c, v.base + v.height * (0.96 + 0.03 * k), v.z + (v.radius * 0.66 + lip * k) * s), v.radius * (0.17 - 0.10 * k)) for k in (0.1, 0.45, 0.8))
    middle = (v.x, v.base + v.height / 2, v.z)
    reach = max([math.hypot(v.radius, v.height / 2), *(math.dist(p, middle) + r for p, r in beads)])
    return _Solid(v.x, v.z, v.radius, tuple((r, v.base + h) for r, h, *_ in rows), beads, middle, reach)


def _peak(depth: Callable[[float, float], float], rings: Sequence[Point]) -> float:
    """The greatest depth along an outline, looked up between the rings too, so that a shadow's edge has no scallops."""
    if not rings:
        return -1e3
    found = [depth(r, h) for r, h in rings]
    i = max(range(len(found)), key=found.__getitem__)
    best, (r, h) = found[i], rings[i]
    for j in (i - 1, i + 1):
        if 0 <= j < len(rings):
            p, q = rings[j]
            best = max(best, *(depth(r + (p - r) * k, h + (q - h) * k) for k in (0.12, 0.25, 0.4, 0.55, 0.7)))
    return best


def _hidden(p: Vector, lamp: Vector, solid: _Solid, above: float, span: float = 12.0) -> float:
    """How deep a place lies in the shadow of a solid, in pixels and up to ``span``; below zero it is in the light."""
    dx, dy, dz = p[0] - solid.middle[0], p[1] - solid.middle[1], p[2] - solid.middle[2]
    along = dx * lamp[0] + dy * lamp[1] + dz * lamp[2]
    if dx * dx + dy * dy + dz * dz - along * along > (solid.reach + span + 2) ** 2 or along > solid.reach:
        return -span
    best, kx, kz = -span, lamp[0] / lamp[1], lamp[2] / lamp[1]
    best = max(best, _peak(lambda r, h: r - math.hypot(p[0] + kx * (h - p[1]) - solid.x, p[2] + kz * (h - p[1]) - solid.z), [q for q in solid.rings if q[1] - p[1] > above]))
    for (x, y, z), r in solid.beads:
        a, b, c = x - p[0], y - p[1], z - p[2]
        t = a * lamp[0] + b * lamp[1] + c * lamp[2]
        if t > r:
            d = r - math.sqrt(max(0.0, a * a + b * b + c * c - t * t))
            if d > best:
                best = d
    return min(span, best)


Tone = tuple[str, Shapes]


@lru_cache(maxsize=512)
def _painted(view: View, v: Vessel, others: tuple[Vessel, ...], high: float, low: float, shine: float) -> tuple[Tone, ...]:
    """Every tone of one vessel, in the order they are laid down."""
    skin, lamp, eye = _skin(v.kind, v.radius, v.height), view.lamp, view.eye
    gleam, back, out = _unit(tuple(a + b for a, b in zip(lamp, eye))), _unit(BOUNCE), []  # type: ignore[arg-type]
    own, solids = _solid(v), [_solid(o) for o in others]
    lip, deep = _lip_out(v)
    span = max(12.0, v.radius * 0.18)  # wide enough to read an edge between two samples
    clear, slack = max(3.0, v.radius * 0.03), max(0.6, v.radius * 0.007)  # a skin does not shade itself where it is merely sampled
    sides = max(40, min(200, round(v.radius * 1.1) // 2 * 2))
    tube_only, fine = replace(own, rings=()), 0.12 if v.radius > 45 else 0.22

    def body(rows: Sequence[Row], inside: bool = False, thin: bool = False) -> list[Tone]:
        turn = [PI * 2 * i / sides - PI / 2 for i in range(sides + 1)]  # the seam is at the back

        def bulge(row: Row, t: float) -> float:
            if not lip:
                return row[0]
            u = max(0.0, min(1.0, (row[1] - v.height + deep) / deep))
            return row[0] + lip * u * u * max(0.0, cos(t - v.turn)) ** 9

        def spot(i: float, j: float) -> Vector:
            a = min(len(rows) - 2, int(j))
            k, t = j - a, PI * 2 * i / sides - PI / 2
            p, q = rows[a], rows[a + 1]
            r = bulge(p, t) * (1 - k) + bulge(q, t) * k
            return (v.x + r * cos(t), v.base + p[1] * (1 - k) + q[1] * k, v.z + r * sin(t))

        facing, lit, dark, bounce, glow = [], [], [], [], []
        for j, row in enumerate(rows):
            lines: list[list[float]] = [[], [], [], [], []]
            for i, t in enumerate(turn):
                n = (row[2] * cos(t), row[3], row[2] * sin(t))
                if lip and row[1] > v.height - deep:
                    e, a, b = 0.02, max(0, j - 1), min(len(rows) - 1, j + 1)
                    p, q, f, g = spot(i + e * 9, j), spot(i - e * 9, j), spot(i, b), spot(i, a)
                    x, y = [p[k] - q[k] for k in range(3)], [f[k] - g[k] for k in range(3)]
                    m = _unit((x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]))
                    n = m if _dot(m, n) > 0 else (-m[0], -m[1], -m[2])
                face = _dot(n, eye)
                lam = _dot(n, lamp)
                size = max(20.0, v.radius)
                hide = -span
                if face > -0.12 and lam > low - 0.05:
                    x, y, z = spot(i, j)
                    p = (x + n[0] * 1.5, y + n[1] * 1.5, z + n[2] * 1.5)
                    if inside:
                        up = [(r, h - row[1]) for r, h, *_ in rows[j + 1 :] if h - row[1] > clear] + ([(skin.mouth, v.height - row[1])] if v.height - row[1] > clear else [])
                        hide = _peak(lambda r, u: math.hypot(x + lamp[0] / lamp[1] * u - v.x, z + lamp[2] / lamp[1] * u - v.z) - r - slack, up)  # noqa: B023
                        hide = max(-span, min(span, hide))
                    else:
                        hide = max([_hidden(p, lamp, s, 0, span) for s in solids] + [_hidden(p, lamp, own, clear, span) - slack if row[3] < 0.5 else _hidden(p, lamp, tube_only, clear, span)])
                cap = lambda k: max(-span, min(span, k * size))  # noqa: B023, E731
                shade = max(cap(low - lam), hide)
                lines[0].append(cap(face))
                lines[1].append(max(cap(high - lam), shade))
                lines[2].append(shade)
                lines[3].append(cap(_dot(n, back) - 0.62))
                lines[4].append(cap(_dot(n, gleam) - shine))
            for store, line in zip((facing, lit, dark, bounce, glow), lines):
                store.append(line)
        if v.radius > 200:  # seen from so near, the samples lie far apart
            dark = [[(a + 2 * b + c) / 4 for a, b, c in zip([k[0], *k], k, [*k[1:], k[-1]])] for k in dark]
        place = lambda i, j: view.at(*spot(i, j))  # noqa: E731
        least = lambda *fields: [[min(k) for k in zip(*lines)] for lines in zip(*fields)]  # noqa: E731
        bright = least(facing, [[-k for k in line] for line in lit])
        if inside:  # the hollow is there already
            return [("mid", _outlines(least(facing, [[-k for k in line] for line in dark]), place, slack=fine)), ("light", _outlines(bright, place, slack=fine))]
        found = [("mid", _outlines(facing, place, 0.5, slack=fine)), ("light", _outlines(bright, place, slack=fine)), ("dark", _outlines(least(facing, dark), place, slack=fine))]
        if not thin:
            found.append(("glint", _outlines(least(facing, dark, bounce), place, slack=fine)))
            if shine < 1:
                found.append(("shine", _outlines(least(facing, glow, [[-k for k in line] for line in dark]), place, slack=fine)))
        return found

    def tube(line: Sequence[tuple[float, float, float]], flat: float, hole: bool) -> None:
        c, s, around = cos(v.turn), sin(v.turn), 28
        frames = []
        for i, (a, b, r) in enumerate(line):
            p, q = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
            long = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
            tx, ty = (q[0] - p[0]) / long, (q[1] - p[1]) / long
            frames.append(((v.x + a * c, v.base + b, v.z + a * s), (-ty * c, tx, -ty * s), r, (tx * c, ty, tx * s)))
        side = (-s, 0.0, c)
        start = math.atan2(-_dot(side, eye), -sum(_dot(f[1], eye) for f in frames) / len(frames) or -1e-9)

        def spot(i: float, j: float) -> Vector:
            a = min(len(frames) - 2, int(j))
            k, t = j - a, start + PI * 2 * i / around
            (o, m, r, _), (p, n, q, _) = frames[a], frames[a + 1]
            size = r * (1 - k) + q * k
            return tuple(o[z] * (1 - k) + p[z] * k + (m[z] * (1 - k) + n[z] * k) * size * cos(t) + side[z] * size * flat * sin(t) for z in range(3))  # type: ignore[return-value]

        rings = [q for part in skin.outside for q in part]
        facing, lit, dark, bounce = [], [], [], []
        for j, (_, m, r, _) in enumerate(frames):
            lines: list[list[float]] = [[], [], [], []]
            for i in range(around + 1):
                t = start + PI * 2 * i / around
                n = _unit(tuple(m[z] * cos(t) + side[z] * sin(t) / flat for z in range(3)))  # type: ignore[arg-type]
                x, y, z = spot(i, j)
                level = y - v.base
                near = min(rings, key=lambda q: abs(q[1] - level))[0] if level < v.height else 0.0
                free = math.hypot(x - v.x, z - v.z) - near + 0.8  # the part inside the body is not there
                p = (x + n[0] * 1.5, y + n[1] * 1.5, z + n[2] * 1.5)
                cap = lambda k: max(-8.0, min(8.0, k * max(8.0, r)))  # noqa: B023, E731
                hide = max([_hidden(p, lamp, s_, 0) for s_ in solids] + [_hidden(p, lamp, replace(own, beads=()), 0)]) if _dot(n, lamp) > low - 0.05 else -8.0
                shade = max(cap(low - _dot(n, lamp)), hide)
                for store, value in zip(lines, (min(cap(_dot(n, eye)), free), max(cap(high - _dot(n, lamp)), shade), shade, cap(_dot(n, back) - 0.62))):
                    store.append(value)
            for store, line_ in zip((facing, lit, dark, bounce), lines):
                store.append(line_)
        place = lambda i, j: view.at(*spot(i, j))  # noqa: E731
        least = lambda *fields: [[min(k) for k in zip(*lines)] for lines in zip(*fields)]  # noqa: E731
        out.append(("mid", _outlines(facing, place, 1, slack=fine)))
        out.append(("light", _outlines(least(facing, [[-k for k in line] for line in lit]), place, slack=fine)))
        out.append(("dark", _outlines(least(facing, dark), place, slack=fine)))
        out.append(("glint", _outlines(least(facing, dark, bounce), place, slack=fine)))
        if hole:
            (o, m, r, ahead) = frames[-1]
            if _dot(ahead, eye) > 0.03:
                rim = lambda k: [view.at(*(o[z] + (m[z] * cos(t) + side[z] * sin(t)) * r * k for z in range(3))) for t in (PI * i / 16 for i in range(32))]  # noqa: E731
                out.append(("mid", [rim(1.0)]))
                out.append(("hollow", [rim(0.72)]))

    tubes = _tubes(v.kind, v.radius, v.height)
    in_front = [(sum(p[0] for p in line) * sin(v.turn)) > -abs(sum(p[0] for p in line)) * 0.12 for line, *_ in tubes]
    for part, first in zip(tubes, in_front):
        if not first:
            tube(*part)
    if skin.inside:
        _, s, c = eye
        r, h = skin.lip[-1][:2]
        out.append(("hollow", [[view.at(v.x + r * cos(t), v.base + h, v.z + r * sin(t)) for t in (PI * i / 36 for i in range(72))]]))
        seen = v.height - 3.2 * (skin.mouth + lip) * s / c - 8
        out += body([q for q in skin.inside if q[1] >= seen][-90:], inside=True)
    drop = max(0.8, v.height * 0.002)
    lower = lambda part: ((part[0][0], part[0][1] - drop, *part[0][2:]), *part)  # noqa: E731 - so that no gap shows at the turn
    whole = [body(lower(part) if i else part) for i, part in enumerate(skin.outside)]
    for i in range(max(map(len, whole))):  # nothing below hides what is above, so one tone of all parts goes down at once
        out.append((whole[0][i][0], [q for part in whole for q in part[i][1]]))
    if skin.lip:
        out += body(lower(skin.lip), thin=True)
    for part, first in zip(tubes, in_front):
        if first:
            tube(*part)
    return tuple((name, shapes) for name, shapes in out if shapes)


def outline(view: View, v: Vessel) -> Shapes:
    """The vessel as one dark shape: what is left of it against the light."""
    tones = _painted(view, v, (), 0.80, 0.30, 1.0)
    skin = _skin(v.kind, v.radius, v.height)
    out = [q for name, shapes in tones if name == "mid" for q in shapes if _area(q) > 0]
    if skin.lip:
        r, h = max((q[0], q[1]) for q in skin.lip)
        out.append([view.at(v.x + r * cos(t), v.base + h, v.z + r * sin(t)) for t in (PI * i / 24 for i in range(48))])
    return out


# ---------------------------------------------------------------- shadows on the table


def _swept(rings: Sequence[Point], pace: float, samples: int = 90) -> list[Point]:
    """The outline of all the discs a turned shape leaves on the table: (along, across), one side only."""
    low = min(pace * h - r for r, h in rings)
    high = max(pace * h + r for r, h in rings)
    out = []
    for i in range(samples + 1):
        a = (low + high) / 2 - (high - low) / 2 * cos(PI * i / samples)
        best = 0.0
        for r, h in rings:
            d = r * r - (a - pace * h) ** 2
            if d > best:
                best = d
        out.append((a, math.sqrt(best)))
    return out


@lru_cache(maxsize=512)
def cast(view: View, v: Vessel, light: Vector | None = None) -> tuple[tuple[Point, ...], ...]:
    """The shadow of a vessel on the board it stands on, as shapes on the page."""
    lamp = _unit(light or view.light)
    if lamp[1] < 0.1:
        raise StillError("光太平，影子长得没有尽头；把光抬高一些")
    level = math.hypot(lamp[0], lamp[2])
    ex, ez = (-lamp[0] / level, -lamp[2] / level) if level > 1e-6 else (1.0, 0.0)
    skin, solid = _skin(v.kind, v.radius, v.height), _solid(v)
    rings = [(r, h) for part in skin.outside for r, h, *_ in part] + [(r, h) for r, h, *_ in skin.lip]
    side = _swept(rings, level / lamp[1])
    ground = lambda a, b: view.at(v.x + ex * a - ez * b, v.base, v.z + ez * a + ex * b)  # noqa: E731
    out = [_thin([ground(a, b) for a, b in side], 0.1) + _thin([ground(a, -b) for a, b in reversed(side)], 0.1)]
    tubes, at = _tubes(v.kind, v.radius, v.height), 0
    for line, flat, _ in tubes:
        count = len(line[::2])
        beads, at = solid.beads[at : at + count], at + count
        spots = [(p[0] - lamp[0] / lamp[1] * (p[1] - v.base), p[2] - lamp[2] / lamp[1] * (p[1] - v.base), r * (1 + flat) / 2) for p, r in beads]
        left, right = [], []
        for i, (x, z, r) in enumerate(spots):
            p, q = spots[max(0, i - 1)], spots[min(len(spots) - 1, i + 1)]
            long = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
            nx, nz = -(q[1] - p[1]) / long, (q[0] - p[0]) / long
            wide = r * math.hypot(nx * -ez + nz * ex, (nx * ex + nz * ez) / lamp[1])
            left.append(view.at(x + nx * wide, v.base, z + nz * wide))
            right.append(view.at(x - nx * wide, v.base, z - nz * wide))
        out.append(left + right[::-1])
    if _lip_out(v)[0]:
        r, h = v.radius * 0.66, v.height
        lip = [(r + _lip_out(v)[0] * max(0.0, cos(t - v.turn)) ** 9, t) for t in (PI * i / 24 for i in range(48))]
        out.append([view.at(v.x + q * cos(t) - lamp[0] / lamp[1] * h, v.base, v.z + q * sin(t) - lamp[2] / lamp[1] * h) for q, t in lip])
    return tuple(tuple(q if _area(q) > 0 else q[::-1]) for q in out)


def _touch(view: View, v: Vessel) -> list[Point]:
    """The darkest shadow, right where the foot meets the table."""
    r = _skin(v.kind, v.radius, v.height).outside[0][0][0]
    k = max(2.0, min(6.0, r * 0.07))
    x, z = v.x - view.lamp[0] * k, v.z - view.lamp[2] * k
    return [view.at(x + (r + k * 0.8) * cos(t), v.base, z + (r + k * 0.8) * sin(t)) for t in (PI * i / 24 for i in range(48))]


def stand(paper: Print, view: View, vessels: Sequence[Vessel], *, floor: Box | None = None, shadow: str = SHADOW, contact: str = CONTACT, high: float = 0.80, low: float = 0.30, among: bool = True) -> None:
    """Put vessels on the table: all their shadows first, then the vessels from the back to the front."""
    window = None if floor is None else [(floor[0], floor[1]), (floor[0] + floor[2], floor[1]), (floor[0] + floor[2], floor[1] + floor[3]), (floor[0], floor[1] + floor[3])]
    cut = (lambda q: overlap(list(q), window)) if window else list
    if shadow:
        lay(paper, [cut(q) for v in vessels for q in cast(view, v)], shadow)
    if contact:
        lay(paper, [cut(_touch(view, v)) for v in vessels], contact)
    for v in sorted(vessels, key=lambda v: v.z):
        others = tuple(o for o in vessels if o is not v) if among else ()
        put(paper, view, v, others, high=high, low=low)


def lay(paper: Print, shapes: Sequence[Sequence[Point]], color: str) -> None:
    """Shapes of one colour that may lie over each other; together they are one stain."""
    whole = [list(q) if _area(q) > 0 else list(q)[::-1] for q in shapes if len(q) > 2]
    if whole:
        paper.layers.append((color, whole))


def put(paper: Print, view: View, v: Vessel, others: tuple[Vessel, ...] = (), *, high: float = 0.80, low: float = 0.30) -> None:
    """One vessel without its shadow; ``others`` may throw theirs on it."""
    colors = shades(v.glaze, v.dusk)
    for name, shapes in _painted(view, v, others, high, low, 0.985 if v.glaze in ("red", "blue") and not v.dusk else 1.0):
        paper.layers.append((colors[name], [list(q) for q in shapes]))


def table(paper: Print, line: float, front: float | None = None, box: Box = (0, 0, 1280, 720)) -> None:
    """The table top from ``line`` down, and its front edge from ``front``."""
    x, y, w, h = box
    paper.rect(x, line, w, y + h - line, TABLE)
    if front is not None and front < y + h:
        paper.rect(x, front, w, y + h - front, FRONT)


def cloth(paper: Print, view: View, x0: float, x1: float, edge: float, back: float, drop: float, vessels: Sequence[Vessel] = (), seed: float = 1.0) -> None:
    """A striped cloth lying on the table and hanging over its front edge at depth ``edge``."""
    colors, blue = shades("linen"), BASE["blue"]
    slant = 0.10 * back
    top = lambda u, k: view.at(x0 + u + slant * k, 0, edge - back * k)  # noqa: E731
    wide = x1 - x0
    flat = [top(0, 0), top(wide, 0), top(wide, 1), top(0, 1)]
    shade = [q for v in vessels for q in cast(view, v)]
    bands = [(19, 33), (40, 44), (wide - 44, wide - 40), (wide - 33, wide - 19)]
    lay(paper, [flat], colors["mid"])
    lay(paper, [overlap(list(q), flat) for q in shade], mix(colors["mid"], colors["dark"], 0.62))
    for a, b in bands:
        strip = [top(a, 0), top(b, 0), top(b, 1), top(a, 1)]
        lay(paper, [strip], mix(colors["mid"], blue, 0.62))
        lay(paper, [overlap(list(q), strip) for q in shade], mix(colors["mid"], blue, 0.86))
    # the part that hangs down, in folds
    fold = lambda x: sin(x * 0.062 + seed) + 0.6 * sin(x * 0.101 + seed * 2.3)  # noqa: E731
    lamp, columns, lines = view.lamp, 80, 14

    def spot(i: float, j: float) -> Vector:
        u, down = wide * i / columns, drop * j / lines
        k = min(1.0, down / 46) ** 0.7
        return (x0 + u - 4 * down / drop * (u / wide - 0.5), -down, edge + 8 * k * (fold(u) + 1.7))

    darks = []
    for j in range(lines + 1):
        b = []
        for i in range(columns + 1):
            p, q, f, g = spot(min(columns, i + 0.5), j), spot(max(0, i - 0.5), j), spot(i, min(lines, j + 0.5)), spot(i, max(0, j - 0.5))
            x, y = [p[k] - q[k] for k in range(3)], [g[k] - f[k] for k in range(3)]
            lam = _dot(_unit((x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0])), lamp)
            b.append(max(-8.0, min(8.0, (0.42 - lam) * 60)))
        darks.append(b)
    place = lambda i, j: view.at(*spot(i, j))  # noqa: E731
    whole = [[1.0] * (columns + 1) for _ in range(lines + 1)]
    fields = (("mid", whole), ("dark", darks))
    for name, field in fields:
        lay(paper, _outlines(field, place), mix(colors["mid"], colors[name], 0.7))
        for a, b in bands:
            part = [[min(k, i * wide / columns - a + 1e-6, b - i * wide / columns + 1e-6) for i, k in enumerate(line)] for line in field]
            lay(paper, _outlines(part, place, 2), mix(colors["mid"], blue, 0.62 if name == "mid" else 0.86))


def gathering(x: float = 0.0) -> list[Vessel]:
    """Six things on one table that belong together, a tall red one in the middle."""
    return [
        Vessel("column", 712 + x, -130, 86, 392, "white"), Vessel("jug", 1046 + x, 10, 84, 306, "sage", PI - 0.3), Vessel("bottle", 856 + x, 0, 106, 502, "red"),
        Vessel("teapot", 1092 + x, 165, 80, 146, "blue", 0.25), Vessel("round", 640 + x, 120, 64, 112, "clay"), Vessel("bowl", 868 + x, 190, 88, 74, "pink"),
    ]


def tabletop(paper: Print, vessels: Sequence[Vessel], *, line: float = 462, foot: float = 584, front: float = 656, spread: tuple[float, float] | None = (742, 978)) -> None:
    """A whole still life: light on the wall, the table, a cloth under the front bowl, and the vessels."""
    view = View(13, 0, foot)
    paper.fill([(760, 0), (1280, 0), (1280, line), (1222, line)], "#CFC9BC")
    table(paper, line, front)
    lay(paper, [q for v in vessels for q in cast(view, v)], SHADOW)
    if spread:
        cloth(paper, view, *spread, (front - foot) / view.eye[1], 236, 110, vessels)
    stand(paper, view, vessels, shadow="")


# ---------------------------------------------------------------- measured tables


def measured(view: View, values: Sequence[float], middles: Sequence[float], radius: float, tallest: float, kinds: Sequence[str], glazes: Sequence[str]) -> list[Vessel]:
    """Vessels of one width, each as high on the page as its number; the largest one is ``tallest`` pixels high."""
    if not 1 <= len(values) <= 5:
        raise StillError("一张桌子放 1–5 件，再多就看不出高低")
    if min(values) <= 0:
        raise StillError("数要大于 0，高度才画得出来")
    one = tallest / max(values)
    if min(values) * one < radius * 0.42 + 10:
        raise StillError("几个数相差太大，最小的那件只剩一个底；分两页讲，或者只比最大的几个")
    return [Vessel(kind, x - view.x, 0, radius, as_high(view, kind, radius, v * one), glaze) for v, x, kind, glaze in zip(values, middles, kinds, glazes, strict=True)]


def extent(view: View, v: Vessel) -> tuple[float, float]:
    """The top and the bottom of a vessel on the page."""
    up, down = rise(view, v.kind, v.radius, v.height)
    ground = view.at(v.x, v.base, v.z)[1]
    return ground - up, ground + down


def fitting(value: float, largest: float) -> str:
    """A shape that still looks right at this height: bowls are low, bottles are tall."""
    k = value / largest
    return "bowl" if k < 0.30 else "round" if k < 0.62 else "jar" if k < 0.86 else "bottle"


def sun(hour: float, latitude: float = 31.0, declination: float = 0.0) -> tuple[float, float]:
    """How high the sun stands at an hour and where it is, in radians; the second one turns from north by east."""
    a, d, w = math.radians(latitude), math.radians(declination), math.radians((hour - 12) * 15)
    high = math.asin(sin(a) * sin(d) + cos(a) * cos(d) * cos(w))
    if high < math.radians(12):
        raise StillError("太阳太低，影子拖出桌子；时间取上午八点到下午四点之间")
    return high, math.atan2(-sin(w) * cos(d), cos(a) * sin(d) - sin(a) * cos(d) * cos(w)) % (2 * PI)


HOURS = ("#CFC6B6", "#C1B6A6", "#B0A497", "#9E9188", "#8B7F79")  # shadows from the first hour to the last


def daylight(paper: Print, view: View, hours: Sequence[float], x: float, z: float, radius: float, height: float, *, glaze: str = "red", facing: float = 90.0, plain: bool = False) -> list[tuple[float, Point, Point]]:
    """One slim bottle and its shadow at every hour, as long as the sun makes it at 31 degrees north in autumn.

    Gives back, for every hour, how long the shadow is compared to the bottle, where the middle of the mouth falls, and which way it points.
    """
    if not 2 <= len(hours) <= 5 or list(hours) != sorted(set(hours)):
        raise StillError("要 2–5 个时刻，从早到晚，不重复")
    if min(b - a for a, b in zip(hours, hours[1:])) < 0.75:
        raise StillError("两个时刻至少隔四十五分钟，不然影子叠在一起")
    out, shadows = [], []
    vessel = Vessel("slim", x, z, radius, height, glaze)
    for hour in hours:
        high, where = sun(hour)
        away = where + PI + math.radians(facing)  # the noon shadow points along ``facing``, clockwise from the back
        light = (-sin(away) * cos(high), sin(high), cos(away) * cos(high))
        long = 1 / math.tan(high)
        end = view.at(x + sin(away) * height * long, 0, z - cos(away) * height * long)
        foot = view.at(x, 0, z)
        shadows.append(cast(view, vessel, light))
        far = math.dist(end, foot) or 1.0
        out.append((long, end, ((end[0] - foot[0]) / far, (end[1] - foot[1]) / far)))
    pick = HOURS if len(hours) == 5 else [HOURS[round(i * 4 / (len(hours) - 1))] for i in range(len(hours))]
    for shape, color in zip(shadows, pick):
        lay(paper, shape, color)
    if not plain:
        away = math.radians(facing) + 0.42  # lit from the side the sun is on in the middle of the day
        put(paper, replace(view, light=(-sin(away) * 0.8, 0.6, -cos(away) * 0.8)), vessel, high=0.80, low=0.24)
    return out


def board(paper: Print, x: float, y: float, w: float, deep: float = 34, thick: float = 9) -> None:
    """One wooden shelf seen a little from above; ``y`` is the back edge."""
    paper.rect(x, y, w, deep, WOOD_LIGHT)
    paper.rect(x, y + deep, w, thick, WOOD)
    paper.rect(x, y + deep + thick, w, max(2.0, thick * 0.4), mix(WOOD_DARK, WALL, 0.35))


def ring(paper: Print, x: float, y: float, r: float, pitch: float = 13.0, color: str = WOOD_DARK) -> None:
    """The mark a cup leaves: something should stand here and does not."""
    s = sin(math.radians(pitch))
    paper.layers.append((color, [[(x + r * k * cos(t), y + r * k * s * sin(t)) for t in (PI * i / 14 for i in range(28))][:: 1 if k == 1 else -1] for k in (1, 0.80)]))


def shelf(paper: Print, count: int, done: int, box: Box, columns: int, *, kind: str = "cup", glazes: Sequence[str] = ("cream",), last: str | None = None, pitch: float = 13.0) -> list[Point]:
    """Something to count: one cup is one. ``done`` cups stand there; where one is missing only its ring is left.

    ``last`` is the glaze of the last cup. Gives back the middle of every place.
    """
    if count < 1 or not 0 <= done <= count or columns < 1:
        raise StillError("一共几只、做成几只都要是整数，做成的不能比一共的多")
    x, y, w, h = box
    lines = math.ceil(count / columns)
    cell, tall = w / columns, h / lines
    radius = min(cell * 0.37, tall * 0.50)
    if radius < 12:
        raise StillError("架子太小，一只杯子不到 24 像素宽，数不清；放大架子，或者写明一只代表几个")
    view = View(pitch)
    _, s, c = view.eye
    high = min(radius * (1.25 if kind == "cup" else 0.8), (tall - radius * 1.6) / c)
    depth, thick = radius * 3.0, max(4.0, min(radius * 0.28, tall * 0.075))
    spots, sets = [], {}
    for line in range(lines):
        ground = y + tall * (line + 1) - thick - (depth - radius * 1.25) * s
        top, front = ground - radius * 1.75 * s, ground + (depth - radius * 1.75) * s
        board(paper, x, top, w, front - top, thick)
        for i in range(line * columns, min(count, (line + 1) * columns)):
            spots.append((x + cell * (i % columns + 0.5), ground))
    for i, (a, b) in enumerate(spots):
        there = i < done
        glaze = last if last and i == done - 1 else glazes[(i // columns) % len(glazes)]
        sets.setdefault((there, glaze), []).append((a, b))
    window = lambda b: [(x, b - radius * 1.75 * s), (x + w, b - radius * 1.75 * s), (x + w, b + (depth - radius * 1.75) * s), (x, b + (depth - radius * 1.75) * s)]  # noqa: E731
    cup = Vessel(kind, 0, 0, radius, high)
    moved = lambda q, a, b: [(px + a, py + b) for px, py in q]  # noqa: E731
    lay(paper, [overlap(moved(q, a, b), window(b)) for (there, _), places in sets.items() if there for a, b in places for q in cast(view, cup)], mix(WOOD_LIGHT, WOOD_DARK, 0.55))
    for (there, glaze), places in sets.items():
        if there:
            colors = shades(glaze)
            for name, shapes in _painted(view, cup, (), 0.80, 0.30, 1.0):
                paper.layers.append((colors[name], [moved(q, a, b) for a, b in places for q in shapes]))
        else:
            marks = Print()
            for a, b in places:
                ring(marks, a, b, radius * 0.62, pitch)
            paper.layers.append((WOOD_DARK, [q for _, pair in marks.layers for q in pair]))
    return spots
