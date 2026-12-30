"""Seven pieces: every figure is made of the same seven, a square is cut into exactly the shares it is given.

``figure`` lays the real tangram set as a square, a cat, a house, a fish or a boat, ``slab`` is one wooden piece with its
thickness, ``shares`` cuts a square by straight lines so every part has exactly its share of the area, ``columns`` compares
numbers in pairs of triangles, ``count`` shows one small square for one. Everything is a flat polygon worked out here, so
nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

BLUE, NIGHT, CREAM, PAPER, INK, ACCENT = "#1F4C97", "#183C7A", "#F4E9D4", "#FCF6E8", "#16305E", "#B5341D"
RED, CORAL, YELLOW, MINT, IVORY, SKY = "#E9573F", "#F28C6B", "#F2B632", "#8CC7B5", "#F7EBD3", "#5B8FD0"
TONES = {"big1": CORAL, "big2": RED, "middle": YELLOW, "small1": YELLOW, "small2": RED, "square": IVORY, "slant": MINT}

# The set is cut from a square of side 4; every figure below lays the same seven pieces, moved, turned or turned over.
FIGURES: dict[str, dict[str, list[Point]]] = {
    "square": {"big1": [(0, 0), (4, 0), (2, 2)], "big2": [(0, 0), (2, 2), (0, 4)], "middle": [(4, 4), (2, 4), (4, 2)], "small1": [(4, 0), (4, 2), (3, 1)], "small2": [(2, 2), (3, 3), (1, 3)], "square": [(2, 2), (3, 1), (4, 2), (3, 3)], "slant": [(0, 4), (1, 3), (3, 3), (2, 4)]},
    "cat": {"big1": [(1, 0), (1, 4), (-1, 2)], "big2": [(1, 4), (3, 2), (5, 4)], "middle": [(1, 2), (3, 2), (1, 4)], "small1": [(-1, 0), (-1, -2), (0, -1)], "small2": [(1, 0), (0, -1), (1, -2)], "square": [(-1, 0), (0, -1), (1, 0), (0, 1)], "slant": [(4, 3), (4, 1), (5, 2), (5, 4)]},
    "house": {"big1": [(0, 0), (2, -2), (4, 0)], "big2": [(0, 0), (4, 0), (2, 2)], "middle": [(0, 0), (2, 2), (0, 2)], "small1": [(4, 0), (4, 2), (3, 1)], "small2": [(4, 2), (2, 2), (3, 1)], "square": [(2, -2), (1, -3), (2, -4), (3, -3)], "slant": [(3, -1), (3, -3), (4, -2), (4, 0)]},
    "fish": {"big1": [(0, -2), (0, 2), (-2, 0)], "big2": [(0, -2), (2, 0), (0, 2)], "middle": [(2, 0), (4, -2), (4, 0)], "small1": [(2, 0), (4, 0), (3, 1)], "small2": [(4, 0), (4, 2), (3, 1)], "square": [(0, 2), (1, 1), (2, 2), (1, 3)], "slant": [(0, -2), (2, -2), (3, -1), (1, -1)]},
    "boat": {"big1": [(0, -5), (0, -1), (-2, -3)], "big2": [(-2, -1), (2, -1), (0, 1)], "middle": [(0, -3), (2, -1), (0, -1)], "small1": [(-4, -1), (-2, -1), (-3, 0)], "small2": [(-2, -1), (-1, 0), (-3, 0)], "square": [(0, -5), (1, -6), (2, -5), (1, -4)], "slant": [(2, -1), (4, -1), (3, 0), (1, 0)]},
}
ORDER = ("big1", "big2", "middle", "square", "small1", "small2", "slant")


class TangramError(ValueError):
    """The pieces cannot be laid like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def area(shape: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, [*shape[1:], shape[0]])) / 2


def middle(shape: Sequence[Point]) -> Point:
    """The centre of gravity."""
    whole, x, y = area(shape), 0.0, 0.0
    for a, b in zip(shape, [*shape[1:], shape[0]]):
        k = a[0] * b[1] - b[0] * a[1]
        x, y = x + (a[0] + b[0]) * k, y + (a[1] + b[1]) * k
    return x / (6 * whole), y / (6 * whole)


def turned(shape: Sequence[Point], x: float, y: float, k: float, a: float = 0.0) -> list[Point]:
    """The shape about its own middle, turned by ``a``, enlarged ``k`` times, its middle at (x, y)."""
    cx, cy = middle(shape)
    return [(x + ((u - cx) * cos(a) - (v - cy) * sin(a)) * k, y + ((u - cx) * sin(a) + (v - cy) * cos(a)) * k) for u, v in shape]


# ---------------------------------------------------------------- pieces


def slab(paper: Print, shape: Sequence[Point], color: str, thick: float = 0.0, gap: float = 0.0, *, shade: str = INK) -> None:
    """One piece, drawn in by ``gap`` pixels, its thickness showing at the lower right."""
    cx, cy = middle(shape)
    reach = math.sqrt(abs(area(shape)))
    keep = 1 - gap / reach if reach else 1
    q = [(cx + (u - cx) * keep, cy + (v - cy) * keep) for u, v in shape]
    if area(q) < 0:
        q = q[::-1]
    dx, dy = thick * 0.55, thick
    for a, b in zip(q, [*q[1:], q[0]]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        if thick and ey * dx - ex * dy > 1e-6:
            paper.fill([a, b, (b[0] + dx, b[1] + dy), (a[0] + dx, a[1] + dy)], mix(color, shade, 0.44 if abs(ex) > abs(ey) * 0.6 else 0.30))
    paper.fill(q, color)


def size(name: str) -> tuple[float, float]:
    if name not in FIGURES:
        raise TangramError("造型可选：" + "、".join(FIGURES))
    points = [p for shape in FIGURES[name].values() for p in shape]
    return max(x for x, _ in points) - min(x for x, _ in points), max(y for _, y in points) - min(y for _, y in points)


def pieces(name: str, x: float, y: float, k: float) -> dict[str, list[Point]]:
    """The seven pieces of a figure, ``k`` pixels to the unit, standing on y with its middle at x."""
    size(name)
    points = [p for shape in FIGURES[name].values() for p in shape]
    left, right, low = min(p[0] for p in points), max(p[0] for p in points), max(p[1] for p in points)
    return {part: [(x + (u - (left + right) / 2) * k, y + (v - low) * k) for u, v in shape] for part, shape in FIGURES[name].items()}


def figure(paper: Print, name: str, x: float, y: float, k: float, *, thick: float | None = None, show: int = 7, rest: str | None = None, tones: dict[str, str] | None = None, leave: Sequence[str] = ()) -> dict[str, list[Point]]:
    """A figure of the seven; only the first ``show`` pieces are laid, the others wait in ``rest``."""
    if not 0 <= show <= 7:
        raise TangramError("一共只有七块，show 要在 0 和 7 之间")
    laid, thick, tones = pieces(name, x, y, k), k * 0.16 if thick is None else thick, {**TONES, **(tones or {})}
    for part in ORDER[show:]:
        if rest and part not in leave:
            slab(paper, laid[part], rest, 0, k * 0.05)
    for part in ORDER[:show]:
        if part not in leave:
            slab(paper, laid[part], tones[part], thick, k * 0.05)
    return laid


def scatter(paper: Print, spots: Sequence[tuple[float, float, float]], k: float, *, thick: float | None = None, tones: dict[str, str] | None = None, plain: str | None = None) -> None:
    """The seven pieces lying about: a middle and an angle for each, in the order of ``ORDER``."""
    if len(spots) != 7:
        raise TangramError("散着放也要给七个位置")
    tones = {**TONES, **(tones or {})}
    for part, (x, y, a) in zip(ORDER, spots):
        slab(paper, turned(FIGURES["square"][part], x, y, k, a), plain or tones[part], k * 0.16 if thick is None else thick, 0)


# ---------------------------------------------------------------- the numbers


def _cut(shape: list[Point], nx: float, ny: float, level: float) -> tuple[list[Point], list[Point]]:
    """The parts of a convex shape below and above the line n·p = level."""
    low, high = [], []
    for a, b in zip(shape, [*shape[1:], shape[0]]):
        da, db = a[0] * nx + a[1] * ny - level, b[0] * nx + b[1] * ny - level
        if da <= 0:
            low.append(a)
        if da >= 0:
            high.append(a)
        if da * db < 0:
            t = da / (da - db)
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            low.append(p)
            high.append(p)
    return low, high


def shares(values: Sequence[float], x: float, y: float, side: float) -> list[list[Point]]:
    """A square cut by straight lines, largest first, into parts whose areas are exactly the shares; in the order given."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TangramError("要分成 2–7 块，数都要大于 0")
    if min(values) < sum(values) * 0.02:
        raise TangramError("最小的一块不到百分之二，看不出来；和别的并在一起")
    rest, whole, out = _rect(x, y, side, side), sum(values), {}
    ways = [(1, 1), (-1, 1), (0, 1), (1, 1), (-1, 1), (1, 0)]
    for turn, i in enumerate(sorted(range(len(values)), key=lambda i: -values[i])):
        if turn == len(values) - 1:
            out[i] = rest
            break
        goal, best = side * side * values[i] / whole, None
        for nx, ny in (ways[turn % len(ways)], (1, 1), (-1, 1), (1, 0), (0, 1)):  # the way that leaves the stoutest parts
            nx, ny = nx / math.hypot(nx, ny), ny / math.hypot(nx, ny)
            levels = [p[0] * nx + p[1] * ny for p in rest]
            lo, hi = min(levels), max(levels)
            for _ in range(60):
                mid = (lo + hi) / 2
                part = _cut(rest, nx, ny, mid)[0]
                if len(part) > 2 and abs(area(part)) >= goal:
                    hi = mid
                else:
                    lo = mid
            part, left = _cut(rest, nx, ny, hi)
            thin = min(_stout(part), _stout(left)) * (2.2 if abs(nx * ny) > 0.1 else 1.0)  # slanted cuts look like the set
            if best is None or thin > best[0]:
                best = (thin, part, left)
        out[i], rest = best[1], best[2]
    return [out[i] for i in range(len(values))]


def _stout(shape: Sequence[Point]) -> float:
    round_ = sum(math.dist(a, b) for a, b in zip(shape, [*shape[1:], shape[0]]))
    return abs(area(shape)) / round_**2 if round_ else 0.0


def cut_square(paper: Print, values: Sequence[float], x: float, y: float, side: float, tones: Sequence[str], *, ground: str = CREAM) -> list[Point]:
    """The square cut into its shares, a thin gap between them; returns the middle of every part."""
    parts = shares(values, x, y, side)
    for shape, tone in zip(parts, tones):
        paper.fill(shape if area(shape) > 0 else shape[::-1], tone)
    for shape in parts:
        for a, b in zip(shape, [*shape[1:], shape[0]]):
            if math.dist(a, b) > 1:
                paper.fill(overlap(_ribbon([a, b], lambda _: max(3.0, side * 0.011)), _rect(x, y, side, side)), ground)
    return [middle(shape) for shape in parts]


def columns(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Columns of paired triangles, each exactly as high as its number; returns the middle of every top."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TangramError("要 2–7 根，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.58, 120.0)
    if wide < 36:
        raise TangramError("地方太小，三角看不清；放大一些，或者少放几根")
    if min(values) / max(values) * h < 8:
        raise TangramError("最矮的一根太矮，看不出来；换一种画法")
    out = []
    for i, v in enumerate(values, 1):
        high, left = h * v / max(values), x + step * (i - 0.5) - wide / 2
        rows = max(1, round(high / wide))
        each = high / rows
        one, two = (RED, YELLOW) if i == focus else (BLUE, SKY) if i % 2 else ("#3F7F74", MINT)
        for r in range(rows):
            top, right = y + h - (r + 1) * each, left + wide
            a, b, c, d = (left, top), (right, top), (right, top + each), (left, top + each)
            pair = ([a, b, d], [b, c, d]) if r % 2 else ([a, b, c], [a, c, d])
            for shape, tone in zip(pair, (one, two)):
                paper.fill(shape, tone)
        out.append((left + wide / 2, y + h - high))
    return out


def places(count: int, box: Box, *, across: int = 0) -> list[Box]:
    if not 1 <= count <= 100:
        raise TangramError("最多 100 块，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)))) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    cell = min(w / across, h / rows)
    side = cell * 0.88
    if side < 20:
        raise TangramError("地方太小，一块看不清；放大一些，或者少放几块")
    left, top = x + (w - cell * across + cell - side) / 2, y + (h - cell * rows + cell - side) / 2
    return [(left + cell * (i % across), top + cell * (i // across), side, side) for i in range(count)]


def count(paper: Print, number: int, lit: int, box: Box, *, across: int = 0, ground: str = CREAM) -> list[Box]:
    """One small square of two triangles is one: the first ``lit`` are coloured, of the others only the place is left."""
    if not 0 <= lit <= number:
        raise TangramError("有颜色的不能比总数多")
    spots = places(number, box, across=across)
    pairs, tones = ((BLUE, SKY), (RED, CORAL), (YELLOW, RED), ("#3F7F74", MINT), (BLUE, YELLOW)), {}
    pale = mix(ground, INK, 0.11)
    for i, (x, y, side, _) in enumerate(spots):
        a, b, c, d = (x, y), (x + side, y), (x + side, y + side), (x, y + side)
        cut = ([a, b, d], [b, c, d]) if (i + i // 7) % 2 else ([a, b, c], [a, c, d])
        for shape, tone in zip(cut, pairs[(i * 2 + i // 5) % 5] if i < lit else (pale, mix(ground, INK, 0.16))):
            tones.setdefault(tone, []).append(shape)
    for tone, shapes in tones.items():  # squares never touch, so one colour goes down for all of them
        for shape in shapes:
            paper.fill(shape, tone)
    return spots


def tossed(paper: Print, number: int, box: Box, side: float, *, across: int = 0, tones: Sequence[str] = (RED, CORAL), seed: int = 5) -> list[Point]:
    """Small triangles thrown about, one for one, none touching."""
    x, y, w, h = box
    across = across or max(1, round(math.sqrt(number * w / h)))
    rows = math.ceil(number / across)
    if min(w / across, h / rows) < side * 1.45:
        raise TangramError("散着的三角会碰到一起；放大一些，或者画小一点")
    q, out, reach = random.Random(seed), [], side * 0.72
    for i in range(number):
        cx, cy = x + w / across * (i % across + 0.5), y + h / rows * (i // across + 0.5)
        cx, cy = cx + q.uniform(-1, 1) * (w / across / 2 - reach), cy + q.uniform(-1, 1) * (h / rows / 2 - reach)
        paper.fill(turned([(0, 0), (1, 0), (0, 1)], cx, cy, side, q.uniform(0, 2 * PI)), tones[i % len(tones)])
        out.append((cx, cy))
    return out
