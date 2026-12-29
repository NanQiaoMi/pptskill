"""Pictures made of round dots of pure colour: from near only dots, from far a sea.

A dot is (x, y, radius, colour) and no two of them touch. ``scatter`` fills a picture with them, ``spread`` lays a given number of equal
dots. ``trees`` compares numbers by how many dots their crowns have, ``flowers`` counts, and ``filling_in`` adds more at every step.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Iterable, Sequence

from cyanotype_shapes import Print
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Dot = tuple[float, float, float, str]

CREAM, SAND, INK, WINE = "#FFF6E3", "#FBE6C4", "#14265C", "#B3172E"
DEEP, BLUE, SKY, TEAL, ORANGE, SUN, FLAME, RED, PEACH, ROSE = "#1F55A8", "#2F86C9", "#5FB6D9", "#19A79B", "#FF8A1F", "#FFC02E", "#FF5A2B", "#D7263D", "#FFB98F", "#F48FA8"
PALE, PALE_DARK, BARK, PLUM = "#E2CFAF", "#CDB790", "#5A2A4A", "#7A1F4E"


class PointillistError(ValueError):
    """The dots cannot do this; the message says what to change."""


def dots(paper, some: Iterable[Dot]) -> None:
    """Lay the dots down, each colour as one shape."""
    by: dict[str, list[Dot]] = {}
    for dot in some:
        by.setdefault(dot[3], []).append(dot)
    with paper.apart():
        for color, group in by.items():
            for x, y, r, _ in group:
                n = 8 if r < 4 else 10 if r < 7 else 14 if r < 14 else 28 if r < 40 else 56
                paper.fill([(x + r * math.cos(2 * math.pi * (i + .5) / n), y + r * math.sin(2 * math.pi * (i + .5) / n)) for i in range(n)], color)


def pick(q: random.Random, shares: Sequence[tuple[str, float]]) -> str:
    return q.choices([c for c, _ in shares], [w for _, w in shares])[0]


def scatter(zone: Callable[[float, float], str | None], size: Callable[[float, float, str], float], tone: Callable[[float, float, str, random.Random], str], area: Box, *, seed: int = 7, tries: int = 26000, gap: float = 1.4) -> list[Dot]:
    """Dots of ``size`` in ``tone`` wherever ``zone`` names a part of the picture, large ones first. A dot lies in one part only, so the
    edges stay clear."""
    q, cell, near, out = random.Random(seed), 34.0, {}, []
    x0, y0, w, h = area
    for k in (1, .74, .54):
        for _ in range(tries):
            x, y = x0 + q.random() * w, y0 + q.random() * h
            part = zone(x, y)
            r = size(x, y, part) * k * q.uniform(.9, 1.06) if part else 0
            if r <= 0:
                continue
            i, j = int(x // cell), int(y // cell)
            if any((u - x) ** 2 + (v - y) ** 2 < (r + s + gap) ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1) for u, v, s in near.get((i + a, j + b), ())):
                continue
            if any(zone(x + a * r, y + b * r) != part for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))):
                continue
            near.setdefault((i, j), []).append((x, y, r))
            out.append((x, y, r, tone(x, y, part, q)))
    return out


HORIZON, SUN_AT, BOAT_AT = 372, (880, 148), (330, 520)


def _seaside(boat: Point, sun: tuple[float, float]) -> Callable[[float, float], str | None]:
    (bx, by), (sx, sr) = boat, sun

    def zone(x: float, y: float) -> str | None:
        u, v = x - bx, y - by
        if -236 < v < -14:
            t = (v + 236) / 222
            if 6 < u < 8 + 118 * t**.85:
                return "main"
            if -5 - 78 * t**1.1 < u < -6 and v > -196:
                return "jib"
        if -8 <= v < 28 and -98 + (v + 8) * 1.1 < u < 128 - (v + 8) * 1.3:
            return "hull"
        if y < HORIZON:
            return "sun" if math.hypot(x - sx, y - HORIZON) < sr else "sky" if sr else None
        t = (y - HORIZON) / (720 - HORIZON)
        half = sr * (.86 - .42 * t) + 12 * math.sin(y / 7) + 9 * math.sin(y / 17)
        return "glow" if abs(x - sx + 10 * math.sin(y / 29)) < half and math.sin(9 * math.log(y - HORIZON + 26)) > -.6 else "sea"

    return zone


def _sea_size(x: float, y: float, part: str) -> float:
    if part in ("main", "jib", "hull"):
        return 5.2
    if part == "sun":
        return 5.8
    if part == "sky":
        fresh = (math.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1  # thinner and thinner upwards, so that there is room to write
        return 4 if fresh < max(0.0, (y - 262) / (HORIZON - 262)) ** 1.5 * .3 else 0
    return 4.6 + 8.6 * ((y - HORIZON) / 348) ** 1.05


def _sea_tone(boat: Point, night: bool) -> Callable[[float, float, str, random.Random], str]:
    def tone(x: float, y: float, part: str, q: random.Random) -> str:
        warm = night and part in ("sun", "glow")
        if part == "main":
            return pick(q, ((RED, 6), (FLAME, 2)))
        if part == "jib":
            return pick(q, ((FLAME, 3), (RED, 2)))
        if part == "hull":
            return INK
        if part == "sun":
            return pick(q, ((SUN, 6), ("#FFE08A", 4))) if warm else pick(q, ((FLAME, 4), (ORANGE, 5), (SUN, 1)) if y + q.gauss(0, 8) > HORIZON - 50 else ((ORANGE, 5), (SUN, 4), (FLAME, 1)))
        if part == "glow":
            return pick(q, ((SUN, 5), ("#FFE08A", 3))) if warm else pick(q, ((ORANGE, 4), (SUN, 4), (FLAME, 2)))
        if part == "sky":
            return pick(q, ((SKY, 4), (ROSE, 2))) if night else pick(q, ((PEACH, 4), (SUN, 2), (ROSE, 3)))
        if abs(x - boat[0] - 12) < 70 and boat[1] + 28 < y < boat[1] + 120 and q.random() < .45:
            return RED
        t = (y + q.gauss(0, 8) - HORIZON) / (720 - HORIZON) + (.34 if night else 0)
        if t < .16:
            return pick(q, ((SKY, 5), (BLUE, 4), (ROSE, 1)))
        if t < .45:
            return pick(q, ((BLUE, 5), (DEEP, 3), (SKY, 2), (TEAL, 1)))
        if t < .75:
            return pick(q, ((DEEP, 5), (BLUE, 3), (INK, 1), (TEAL, 1)))
        return pick(q, ((DEEP, 4), (INK, 4), (BLUE, 1), (TEAL, .7)))

    return tone


@functools.lru_cache(maxsize=4)
def seaside(boat: Point = BOAT_AT, sun: tuple[float, float] = SUN_AT, *, night: bool = False) -> tuple[Dot, ...]:
    """The sea with a sailing boat before a low sun, at (x, radius); the upper third of the page stays empty."""
    return tuple(scatter(_seaside(boat, sun), _sea_size, _sea_tone(boat, night), (-6, 262, 1292, 466)))


@functools.lru_cache(maxsize=8)
def _field(seed: int, most: int) -> tuple[Point, ...]:
    """More than ``most`` points that keep a distance of 1, from the middle outwards."""
    q, near, out, r = random.Random(seed), {}, [], math.sqrt(most / .6 / math.pi) + 3
    for _ in range(int(most * 90 + 2500)):
        x, y = q.uniform(-r, r), q.uniform(-r, r)
        i, j = int(x // 1), int(y // 1)
        if any((u - x) ** 2 + (v - y) ** 2 < 1 for a in (-1, 0, 1) for b in (-1, 0, 1) for u, v in near.get((i + a, j + b), ())):
            continue
        near.setdefault((i, j), []).append((x, y))
        out.append((x, y))
    turn = seed * 1.7
    wavy = lambda p: math.hypot(*p) / (1 + .05 * math.sin(5 * math.atan2(p[1], p[0]) + turn) + .035 * math.sin(8 * math.atan2(p[1], p[0]) + 2 * turn))  # noqa: E731
    return tuple(sorted(out, key=wavy))


def spread(x: float, y: float, count: int, r: float, tone: Callable[[float, float, random.Random], str], *, seed: int = 1) -> list[Dot]:
    """Exactly ``count`` dots of radius ``r`` in a round heap about (x, y); ``tone`` is asked with where a dot lies, from -1 to 1."""
    if count < 1:
        raise PointillistError("至少要一个点")
    points, q, step = _field(seed, count)[:count], random.Random(seed), r * 2.2
    if len(points) < count:
        raise PointillistError("点太多，撒不下；一堆不要超过两千个")
    far = max(math.hypot(*p) for p in points) or 1
    return [(x + u * step, y + v * step, r, tone(u / far, v / far, q)) for u, v in points]


def _leaf(warm: bool) -> Callable[[float, float, random.Random], str]:
    def tone(u: float, v: float, q: random.Random) -> str:
        light = u + v
        if light + q.gauss(0, .3) < -.35:
            return pick(q, ((SUN, 4), (ORANGE, 4), (RED, 1)) if warm else (("#8CCBB0", 4), (SKY, 3), (TEAL, 2)))
        if light < .7:
            return pick(q, ((FLAME, 4), (RED, 4), (ORANGE, 2)) if warm else ((TEAL, 4), (BLUE, 3)))
        return pick(q, ((RED, 5), (PLUM, 3)) if warm else ((DEEP, 4), ("#0F6E73", 3)))

    return tone


def tree(x: float, foot: float, count: int, r: float, *, warm: bool = False, seed: int = 1) -> tuple[list[Dot], float]:
    """A tree on ``foot`` whose crown has exactly ``count`` dots, and where its top is. Its trunk is of other dots."""
    step = r * 2.2
    crown = spread(0, 0, count, r, _leaf(warm), seed=seed)
    low, top, half = max(d[1] for d in crown), min(d[1] for d in crown), max(abs(d[0]) for d in crown)
    trunk, q = max(step * 3, half * .55), random.Random(seed)
    y, wide = foot - trunk - low, max(1, round(half / step / 3.6))
    out = [(x + a, y + b, s, c) for a, b, s, c in crown]
    at, row = foot - trunk + step * 1.05, 0
    while at <= foot - r:
        out += [(x + (k - (wide - 1) / 2 + (.25 if row % 2 else -.25)) * step, at, r, pick(q, ((BARK, 3), (INK, 2)))) for k in range(wide)]
        at, row = at + step * .92, row + 1
    return out, y + top - r


def ground(x: float, y: float, w: float, r: float = 3.6, seed: int = 9) -> list[Dot]:
    q, n = random.Random(seed), max(2, int(w / (r * 3.2)))
    return [(x + r + (w - 2 * r) * i / (n - 1), y + q.uniform(-.3, .3) * r, r, pick(q, (("#E3A93A", 3), ("#C98A6A", 2), ("#8CCBB0", 2)))) for i in range(n)]


def disc(x: float, y: float, count: int, lit: int, step: float, r: float) -> list[Dot]:
    """``count`` dots laid like the seeds of a sunflower round (x, y), the first ``lit`` from the middle warm, the others pale."""
    q, out = random.Random(3), []
    for i in range(count):
        a, far = i * math.pi * (3 - math.sqrt(5)), step * math.sqrt(i + .5)
        k = i / count
        tone = pick(q, ((SUN, 6 - 7 * k + .4), (ORANGE, 3), (FLAME, 5 * k), (RED, max(.01, 6 * k - 3)))) if i < lit else PALE
        out.append((x + far * math.cos(a), y + far * math.sin(a), r, tone))
    return out


def trees(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A tree for each number; how many dots its crown has says how large the number is. The one that matters is red. Returns the middle
    of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PointillistError("要 2–7 个大于 0 的数")
    step, most, foot = w / len(values), max(values), y + h - 8
    half = min(step * .47, (h - 14) / 2.95)
    if half < 26 or min(values) / most * 260 < 5:
        raise PointillistError("树太小，点数看不出来；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    many = 260 if half > 60 else 130
    r, out, all_dots = half / (2.2 * math.sqrt(many / .6 / math.pi)) / 1.02, [], ground(x, y + h - 5, w, 3.2)
    for i, v in enumerate(values, 1):
        mid = x + step * (i - .5)
        some, top = tree(mid, foot - 3, max(1, round(many * v / most)), r, warm=focus in (None, i), seed=i)
        all_dots += some
        out.append((mid, top))
    dots(paper, all_dots)
    return out


def flower(x: float, y: float, w: float, *, on: bool = True, seed: int = 1) -> list[Dot]:
    """Seven dots that make a flower inside a square of ``w``."""
    q, r = random.Random(seed), w * .125
    turn = q.uniform(0, 1)
    around = [(x + w * .29 * math.cos(turn + i * math.pi / 3), y + w * .29 * math.sin(turn + i * math.pi / 3)) for i in range(6)]
    petals = ((RED, FLAME), (ORANGE, FLAME), (ROSE, RED))[seed % 3]
    return [(x, y, r * .98, SUN if on else PALE_DARK), *((a, b, r, petals[i % 2] if on else PALE) for i, (a, b) in enumerate(around))]


def flowers(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` flowers in rows; the first ``lit`` in colour, the rest pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PointillistError("要 1–100 朵，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 170, across)
    if wide < 26:
        raise PointillistError("花太小，数不清；把 box 放大")
    dots(paper, [d for i, (a, b) in enumerate(spots) for d in flower(a, b, wide, on=i < lit, seed=i + 1)])
    return spots


def filling_in(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same round picture, with more dots at every step until it is whole at ``focus``; behind that only its first dots, pale. Returns
    the middle of each step and the top of its picture."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PointillistError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PointillistError("focus 是第几步，从 1 数起")
    step, now, some = w / count, focus or count, []
    half = min(step * .42, h * .48)
    if half < 34:
        raise PointillistError("地方太小，看不出点在变多；把 box 放大")
    whole, out = 91, []
    r = half / (math.sqrt(whole) * 2.32)
    full = disc(0, 0, whole, whole, r * 2.2, r)
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        q = random.Random(i)
        n = round(whole * (i / now) ** 2) if i <= now else 12
        chosen = sorted(q.sample(range(whole), max(6, n)))
        some += [(mid + full[k][0], y + h / 2 + full[k][1], r, full[k][3] if i <= now else PALE_DARK) for k in chosen]
        out.append((mid, y + h / 2 - half))
    dots(paper, some)
    return out


__all__ = ["BLUE", "CREAM", "DEEP", "FLAME", "INK", "ORANGE", "PALE", "PEACH", "PointillistError", "Print", "RED", "ROSE", "SAND", "SKY", "SUN", "TEAL", "WINE", "disc", "dots", "filling_in", "flower", "flowers", "ground", "pick", "scatter", "seaside", "spread", "tree", "trees"]
