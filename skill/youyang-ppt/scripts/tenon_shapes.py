"""Timber joinery: parts that fit, drawn as solid wood. Red is only ever where two parts meet.

``Timber`` turns a side view into a solid with a light top, a middle front and a dark end, with grain along the wood
and rings on its ends. On top of it: parts in a row whose length is their number, a tenon that is in as far as asked,
pegs to count, and the bracket set of a temple roof, apart or put together.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from house_shapes import Scene, area
from surge_shapes import mix

Point = tuple[float, float]
PI, cos, sin = math.pi, math.cos, math.sin

INK, RED = "#2B211B", "#B23A24"
TOP, FRONT, END = "#EBC48C", "#D0964F", "#9C6433"
PAPER, PANEL, LINE, WALNUT = "#F2EADB", "#E6DAC3", "#D2C2A4", "#33241A"
ISO = ((cos(PI / 6), 0.5), (-cos(PI / 6), 0.5))  # where x and y go on the page
FLAT = ((cos(math.radians(7)), sin(math.radians(7))), (-0.46, 0.30))  # nearly a side view, for long things


class TenonError(ValueError):
    """The parts cannot be made like this; the message says what to change."""


def box(u0: float, u1: float, h: float, low: float = 0.0) -> list[Point]:
    """The side view of a plain block."""
    return [(u0, low), (u1, low), (u1, low + h), (u0, low + h)]


def _stroke(line: Sequence[Point], width: float) -> list[Point]:
    """A thin line that swells in the middle, as grain does."""
    left, right, m = [], [], len(line) - 1
    for i, (x, y) in enumerate(line):
        (a, b), (c, d) = line[max(0, i - 1)], line[min(m, i + 1)]
        long = math.hypot(c - a, d - b) or 1.0
        k = (width * sin(PI * i / m) ** 0.5 + 0.35) / 2
        left.append((x - (d - b) / long * k, y + (c - a) / long * k))
        right.append((x + (d - b) / long * k, y - (c - a) / long * k))
    return left + right[::-1]


class Timber(Scene):
    """Solid parts, drawn from the back to the front: x comes towards us on the right, y on the left, z goes up."""

    def __init__(self, x: float, y: float, unit: float, view: tuple[Point, Point] = ISO) -> None:
        super().__init__()
        self.origin, self.unit, self.view = (x, y), unit, view

    def at(self, x: float, y: float, z: float) -> Point:
        (a, b), (c, d) = self.view
        return self.origin[0] + (x * a + y * c) * self.unit, self.origin[1] + (x * b + y * d - z) * self.unit

    def _grain(self, a: Point, b: Point, d: Point, seed: float, color: str, lines: int) -> None:
        """A few lines from ``a`` towards ``b``, spread out towards ``d``."""
        q = random.Random(seed)
        with self.side_by_side():
            for i in range(lines):
                v, turn = (i + 0.5 + q.uniform(-0.28, 0.28)) / lines, q.uniform(0, 6)
                low = q.uniform(0, 0.22) if q.random() < 0.6 else 0.0
                high = 1 - (q.uniform(0, 0.3) if q.random() < 0.5 else 0.0)
                line = []
                for j in range(11):
                    u = low + (high - low) * j / 10
                    w = v + 0.022 * sin(u * 6 + turn)
                    line.append((a[0] + (b[0] - a[0]) * u + (d[0] - a[0]) * w, a[1] + (b[1] - a[1]) * u + (d[1] - a[1]) * w))
                self.fill(_stroke(line, 1.9), color)

    def _rings(self, a: Point, b: Point, d: Point, color: str) -> None:
        """The rings of the tree on a sawn end, around a point below ``a``–``b``."""
        with self.side_by_side():
            for i in range(5):
                r = 0.28 + 0.2 * i
                arc = [(0.42 + r * cos(PI * j / 24), r * sin(PI * j / 24) - 0.10) for j in range(25)]
                arc = [(u, v) for u, v in arc if 0.02 < u < 0.98 and 0.02 < v < 0.98]
                if len(arc) > 2:
                    self.fill(_stroke([(a[0] + (b[0] - a[0]) * u + (d[0] - a[0]) * v, a[1] + (b[1] - a[1]) * u + (d[1] - a[1]) * v) for u, v in arc], 1.5), color)

    def solid(
        self, side: Sequence[Point], along: str, low: float, high: float, z: float = 0.0, *,
        at: float = 0.0, seed: int = 1, red: Sequence[int] = (), front: str | None = None,
        zones: Sequence[tuple[float, float, float, float]] | None = None, grain: bool = True, post: bool = False,
    ) -> None:
        """A part with the side view ``side`` (length, height; anticlockwise), as thick as ``low`` to ``high``.

        ``along`` is the way it lies, ``at`` moves it that way. ``red`` numbers the edges that touch another part,
        ``zones`` says where the front has room for grain, ``post`` stands the grain up.
        """
        if area(side) <= 0:
            raise TenonError("侧面轮廓要逆时针走一圈，高往上算")
        put = (lambda u, v, h: self.at(u + at, v, z + h)) if along == "x" else (lambda u, v, h: self.at(v, u + at, z + h))
        cap, edge = (FRONT, END) if along == "x" else (END, FRONT)
        faces = []
        for i, (a, b) in enumerate(side):
            c, d = side[(i + 1) % len(side)]
            long = math.hypot(c - a, d - b) or 1.0
            out, up = (d - b) / long, (a - c) / long
            if out * 0.61 + up * 0.58 > 0.02:
                faces.append(((a + c) * 0.6 + b + d, i, out, up, [put(a, low, b), put(c, low, d), put(c, high, d), put(a, high, b)]))
        for _, i, out, up, (p, q, r, s) in sorted(faces, key=lambda f: f[0]):
            if i in red:
                self.fill([p, q, r, s], RED if up > 0.5 else mix(RED, INK, 0.18))
                continue
            color = mix(edge, TOP, max(0.0, up) ** 0.8)
            self.fill([p, q, r, s], color)
            if not grain:
                continue
            if up > 0.99:
                if post:
                    self._rings(s, r, p, mix(TOP, INK, 0.16))
                else:
                    self._grain(p, q, s, seed + i, mix(TOP, INK, 0.13), 4)
            elif out > 0.99 and post:
                self._grain(p, q, s, seed + i, mix(edge, INK, 0.20), 7)
            elif out > 0.99 and math.dist(p, q) > max(30.0, self.unit * 0.9):
                self._rings(s, p, r, mix(edge, INK, 0.20))
        self.fill([put(u, high, h) for u, h in side], front or cap)
        if grain:
            u0, u1 = min(u for u, _ in side), max(u for u, _ in side)
            h0, h1 = min(h for _, h in side), max(h for _, h in side)
            dark = mix(cap, INK, 0.18)
            if post:
                self._grain(put(u0, high, h0), put(u0, high, h1), put(u1, high, h0), seed + 30, dark, 7)
            else:
                for j, (a, b, c, d) in enumerate(zones or [(u0, u1, h0, h1)]):
                    self._grain(put(a, high, c), put(b, high, c), put(a, high, d), seed + 20 + j, dark, 5)

    def dots(self, x: float, y: float, low: float, high: float, color: str = RED) -> None:
        """The way a part comes down, as a dotted line."""
        a, b = self.at(x, y, low), self.at(x, y, high)
        with self.side_by_side():
            for i in range(int((a[1] - b[1]) / 13)):
                self.rect(a[0] - 1.3, a[1] - (i + 0.8) * 13, 2.6, 7, color)


# ---------------------------------------------------------------- parts whose length is a number


def chain(t: Timber, lengths: Sequence[float], tall: float, deep: float, *, lap: float | None = None, gap: float = 0.0) -> list[Point]:
    """One long timber in pieces, each as long as asked, stepped into the next; gives the point under each piece.

    Half of a step belongs to one piece and half to the other, so the front of a piece is exactly length times height.
    """
    if not 1 <= len(lengths) <= 6 or min(lengths) <= 0:
        raise TenonError("一根梁接 1–6 段，每段都要大于 0")
    lap = min(lengths) * 0.5 if lap is None else lap
    if lap > min(lengths) * 0.8:
        raise TenonError("最短的一段放不下接口；把接口改短，或者合并太短的段")
    under, x, last = [], 0.0, len(lengths) - 1
    for i, long in enumerate(lengths):
        left = [(-lap / 2, tall), (-lap / 2, tall / 2), (lap / 2, tall / 2), (lap / 2, 0.0)] if i else [(0.0, tall), (0.0, 0.0)]
        right = [(long + lap / 2, 0.0), (long + lap / 2, tall / 2), (long - lap / 2, tall / 2), (long - lap / 2, tall)] if i < last else [(long, 0.0), (long, tall)]
        inner = (lap / 2 if i else 0.0) + lap * 0.06, long - (lap / 2 if i < last else 0.0) - lap * 0.06
        m = len(left)
        t.solid(left + right, "x", 0.0, deep, at=x, seed=10 + 7 * i, red=(m, m + 1, m + 2) if i < last else (), zones=[(*inner, tall * 0.05, tall * 0.95)])
        under.append(t.at(x + long / 2, deep, 0.0))
        x += long + gap
    return under


# ---------------------------------------------------------------- one tenon and its mortise


def joint(t: Timber, share: float, *, misfit: bool = False, tall: float = 6.6, reach: float = 5.2, seed: int = 4) -> None:
    """A post and a rail; the tenon is in by ``share`` (0–1). ``misfit`` is one that will not go
    in: taller than its mortise and still in front of it."""
    if not 0 <= share <= 1:
        raise TenonError("榫头插进去多少，用 0 到 1 表示")
    w, half, rail, tongue = 1.25, 0.62, 1.2, 2.2
    middle = tall * 0.40
    t.solid(box(-w, w, tall, -tall * 0.24), "x", -w, w, seed=seed, post=True)
    away = 1.45 if misfit else 0.0
    out = 1.5 if misfit else tongue * (1 - share)
    if out > 0:  # the hole is only seen while the rail is away from it
        hole = [t.at(w, v, middle + h) for v, h in ((-half, -0.75), (half, -0.75), (half, 0.75), (-half, 0.75))]
        t.fill(hole, mix(RED, INK, 0.45))
        t.fill([hole[0], hole[1], t.at(w, half, middle - 0.49), t.at(w, 0.35 - half, middle - 0.49)], RED)
        thick = 0.98 if misfit else 0.75
        t.solid(box(0, out, 2 * thick, -thick), "x", -half, half, middle + (0.42 if misfit else 0.0), at=w + away, red=(0, 1, 2, 3), front=mix(RED, INK, 0.12), grain=False)
    t.solid(box(0, reach - (1.0 if misfit else out), 2 * rail, -rail), "x", -1.0, 1.0, middle + (0.21 if misfit else 0.0), at=w + away + max(out, 0.10), seed=seed + 10)
    if out <= 0:
        a, b, c = (t.at(w + 0.10, v, middle + h) for v, h in ((-1.0, rail), (1.0, rail), (1.0, -rail)))
        for p, q in ((a, b), (b, c)):
            t.line([p, q], RED, max(2.4, t.unit * 0.12))


# ---------------------------------------------------------------- pegs to count


def pegs(t: Timber, columns: int, rows: int, done: int, count: int | None = None, *, step: float = 1.5, thick: float = 0.8) -> None:
    """A board with ``count`` holes in rows; the first ``done`` have their peg."""
    count = columns * rows if count is None else count
    if not 1 <= count <= columns * rows or not 0 <= done <= count:
        raise TenonError("销子的数目要在板子的孔数以内")
    w, d = columns * step / 2, rows * step / 2
    t.solid(box(-w, w, thick, -thick), "x", -d, d, seed=6)
    k = step * 0.26
    for i in range(count):  # row by row from the back, so nearer pegs cover those behind
        x, y = -w + step * (i % columns + 0.5), -d + step * (i // columns + 0.5)
        foot = [(x - k, y - k), (x + k, y - k), (x + k, y + k), (x - k, y + k)]
        if i < done:
            high = step * 0.42
            t.fill([t.at(x - k, y + k, 0), t.at(x + k, y + k, 0), t.at(x + k, y + k, high), t.at(x - k, y + k, high)], mix(RED, INK, 0.18))
            t.fill([t.at(x + k, y + k, 0), t.at(x + k, y - k, 0), t.at(x + k, y - k, high), t.at(x + k, y + k, high)], mix(RED, INK, 0.38))
            t.fill([t.at(a, b, high) for a, b in foot], RED)
        else:
            t.fill([t.at(a, b, 0) for a, b in foot], mix(END, INK, 0.55))


# ---------------------------------------------------------------- a bracket set


def bearing(t: Timber, x: float, y: float, z: float, a: float, h: float, *, open_top: bool = True) -> None:
    """The block that carries: square above, drawn in below, with a crossed slot in its top."""
    b, k = a * 0.66, h * 0.45
    for near, foot, color in ((((a, -a), (a, a)), ((b, -b), (b, b)), END), (((-a, a), (a, a)), ((-b, b), (b, b)), FRONT)):
        low, mid, top = ([t.at(x + u, y + v, z + up) for u, v in edge] for edge, up in ((foot, 0.0), (near, k), (near, h)))
        t.fill(mid + low[::-1], mix(color, INK, 0.22))
        t.fill(top + mid[::-1], color)
    t.fill([t.at(x + u, y + v, z + h) for u, v in ((-a, -a), (a, -a), (a, a), (-a, a))], TOP)
    if open_top:
        w, d = a * 0.36, h * 0.32
        t.fill([t.at(x + u, y + v, z + h) for u, v in ((-w, -a), (w, -a), (w, -w), (a, -w), (a, w), (w, w), (w, a), (-w, a), (-w, w), (-a, w), (-a, -w), (-w, -w))], RED)
        t.fill([t.at(x + w, y + a, z + h), t.at(x + w, y + a, z + h - d), t.at(x - w, y + a, z + h - d), t.at(x - w, y + a, z + h)], mix(RED, INK, 0.30))
        t.fill([t.at(x + a, y + w, z + h), t.at(x + a, y + w, z + h - d), t.at(x + a, y - w, z + h - d), t.at(x + a, y - w, z + h)], mix(RED, INK, 0.42))


def _arm(long: float, tall: float) -> tuple[list[Point], list[Point]]:
    left = [(-long, tall), (-long, tall * 0.55)] + [(-long + long * 0.42 * (1 - cos(PI / 12 * i)), tall * 0.55 * (1 - sin(PI / 12 * i))) for i in range(1, 7)]
    return left, [(-u, h) for u, h in reversed(left)]


def arm(t: Timber, along: str, long: float, tall: float, z: float, *, slot: str = "up", seed: int = 5, thick: float = 0.6) -> None:
    """One arm of the bracket: rounded below at both ends, slotted in the middle to take the one that crosses it."""
    if slot not in ("up", "down"):
        raise TenonError("拱的口要朝上（up）或朝下（down）")
    left, right = _arm(long, tall)
    w = thick * 1.03
    side = left + right + [(w, tall), (w, tall / 2), (-w, tall / 2), (-w, tall)] if slot == "up" else left + [(-w, 0.0), (-w, tall / 2), (w, tall / 2), (w, 0.0)] + right
    red = (len(left) + len(right) + 1, len(left) + len(right) + 2) if slot == "up" else ()
    t.solid(side, along, -thick, thick, z, seed=seed, red=red, zones=[(-long * 0.98, -w * 1.2, tall * 0.56, tall), (w * 1.2, long * 0.98, tall * 0.56, tall)])


def cross(t: Timber, long: float, tall: float, z: float, *, seed: int = 5, thick: float = 0.6) -> None:
    """Two arms that have found each other: level on top, with the joint showing as a thin red square."""
    left, right = _arm(long, tall)
    behind, before = [*left, (-thick, 0.0), (-thick, tall)], [(thick, tall), (thick, 0.0), *right]
    room = tall * 0.56, tall
    for along in "xy":
        t.solid(behind, along, -thick, thick, z, seed=seed, zones=[(-long * 0.98, -thick, *room)])
    t.solid(box(-thick, thick, tall), "x", -thick, thick, z, grain=False)
    for along in "xy":
        t.solid(before, along, -thick, thick, z, seed=seed + 1, zones=[(thick, long * 0.98, *room)])
    corner = [t.at(u, v, z + tall) for u, v in ((-thick, -thick), (thick, -thick), (thick, thick), (-thick, thick))]
    for p, q in zip(corner, [*corner[1:], corner[0]]):
        t.line([p, q], RED, max(1.6, t.unit * 0.07))


def bracket(t: Timber, *, apart: bool = True) -> None:
    """Nine parts on a post: a big bearing, two arms, three bearings, two longer arms and the post itself."""
    t.solid(box(-1.25, 1.25, 4.5, -4.5), "x", -1.25, 1.25, 0.2 if apart else 0.0, seed=3, post=True)
    if not apart:
        bearing(t, 0, 0, 0, 2.0, 2.0)
        cross(t, 4.9, 1.7, 1.55, seed=5)
        for x, y in ((-4.0, 0), (0, -4.0), (0, 0), (4.0, 0), (0, 4.0)):
            bearing(t, x, y, 3.25, 1.0, 1.2, open_top=False)
        cross(t, 6.3, 1.6, 4.2, seed=8)
        return
    t.dots(0, 0, 0.3, 1.5)
    bearing(t, 0, 0, 1.5, 2.0, 2.0)
    t.dots(0, 0, 3.6, 5.2)
    arm(t, "x", 4.9, 1.7, 5.2, slot="up", seed=5)
    t.dots(0, 0, 6.2, 8.2)
    arm(t, "y", 4.9, 1.7, 8.2, slot="down", seed=6)
    for low, high in ((10.0, 11.0), (12.3, 13.4)):
        for y in (-4.0, 0.0, 4.0):
            t.dots(0, y, low, high)
        if low == 10.0:
            for y in (-4.0, 0.0, 4.0):
                bearing(t, 0, y, 11.0, 1.0, 1.2)
    arm(t, "y", 6.3, 1.6, 13.4, slot="up", seed=8)
    t.dots(0, 0, 14.4, 16.4)
    arm(t, "x", 6.3, 1.6, 16.4, slot="down", seed=9)


# ---------------------------------------------------------------- something that stands


def stool(t: Timber, *, whole: bool = True) -> None:
    """A stool without a nail: the legs come up through the seat, the rails through the legs.

    Not ``whole``: the front leg was never fitted, and its place in the seat is an open hole.
    """
    a, b, k, high = 3.1, 2.3, 0.42, 5.4

    def leg(x: float, y: float) -> None:
        t.solid(box(x - k, x + k, high), "x", y - k, y + k, seed=int(9 * x + 4 * y) % 50, post=True)

    def rail(along: str, other: float, z: float) -> None:
        long = a if along == "x" else b
        t.solid(box(k - long, long - k, 0.62), along, other - 0.24, other + 0.24, z, seed=int(z * 10) + 3)

    leg(-a, -b)
    rail("x", -b, 1.9)
    rail("y", -a, 1.3)
    leg(a, -b)
    leg(-a, b)
    if whole:
        rail("y", a, 1.3)
        rail("x", b, 1.9)
        leg(a, b)
    for y in (-b, b)[:2 if whole else 1]:  # the ends of the long rails, seen on the outer side of the right legs
        t.fill([t.at(a + k, y + u, 1.9 + h) for u, h in ((-0.24, 0.0), (0.24, 0.0), (0.24, 0.62), (-0.24, 0.62))], RED)
    if whole:
        t.fill([t.at(a + u, b + k, 1.3 + h) for u, h in ((-0.24, 0.0), (0.24, 0.0), (0.24, 0.62), (-0.24, 0.62))], RED)
    t.fill([t.at(u - a, b + k, 1.3 + h) for u, h in ((-0.24, 0.0), (0.24, 0.0), (0.24, 0.62), (-0.24, 0.62))], RED)
    t.solid(box(-a - 1.0, a + 1.0, 0.75), "x", -b - 0.9, b + 0.9, high, seed=21)
    for x in (-a, a):
        for y in (-b, b):
            t.fill([t.at(x + u, y + v, high + 0.75) for u, v in ((-k, -k), (k, -k), (k, k), (-k, k))], RED if whole or (x, y) != (a, b) else mix(END, INK, 0.7))
