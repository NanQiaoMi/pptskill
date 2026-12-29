"""Black and white that starts to move: one cell of the pattern swells, and nothing else does.

``checks`` is a board of squares, ``Swell`` makes one of them large. ``stripes`` runs straight until something underneath pushes it out.
``bulges`` compares numbers by the size of such balls, ``discs`` counts, and ``swelling`` grows step by step.
"""

from __future__ import annotations

import math
from bisect import bisect_left
from collections.abc import Callable, Sequence

from cut_shapes import oval, poly, put, rect
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Ball = tuple[float, float, float]

PAPER, INK, HOT, GREY, FAINT = "#FEFEFE", "#0B0B0D", "#2B1BFF", "#474752", "#B9B9C4"
CALM = ((0, 470), (190, 450), (262, 150), (312, 38), (338, 13), (362, 12), (430, 26), (540, 42), (1600, 44))


class OpartError(ValueError):
    """The pattern cannot do this; the message says what to change."""


class Swell:
    """From squares to the page: ``knots`` says how wide a square is at which distance from (x, y). Large in the middle, squeezed to thin
    lines at the rim of the ball, then even again. ``wide`` stretches it sideways."""

    def __init__(self, x: float, y: float, knots: Sequence[Point] = CALM, wide: float = 1.0) -> None:
        self.x, self.y, self.wide, self.r, self.u, r = x, y, wide, [0.0], [0.0], 0
        while r < 1590:
            i = max(k for k in range(len(knots) - 1) if knots[k][0] <= r)
            (a, p), (b, q) = knots[i], knots[i + 1]
            k = (r - a) / (b - a)
            r += 1
            self.r.append(r)
            self.u.append(self.u[-1] + 1 / math.exp(math.log(p) + (math.log(q) - math.log(p)) * k * k * (3 - 2 * k)))

    def __call__(self, i: float, j: float) -> Point:
        u = math.hypot(i, j)
        if u < 1e-9:
            return self.x, self.y
        k = min(max(bisect_left(self.u, u), 1), len(self.u) - 1)
        r = self.r[k - 1] + (u - self.u[k - 1]) / (self.u[k] - self.u[k - 1])
        return self.x + i / u * r * self.wide, self.y + j / u * r


def _cell(at: Callable[[float, float], Point], i: int, j: int) -> list[Point]:
    corners, out = ((i - .5, j - .5), (i + .5, j - .5), (i + .5, j + .5), (i - .5, j + .5)), []
    for (a, b), (c, d) in zip(corners, [*corners[1:], corners[0]]):
        n = 26 if (i, j) == (0, 0) else max(2, min(12, int(math.dist(at(a, b), at(c, d)) / 11)))
        out += [at(a + (c - a) * t / n, b + (d - b) * t / n) for t in range(n)]
    return out


def checks(paper, at: Callable[[float, float], Point], box: Box, color: str = INK, hot: str | None = HOT, reach: tuple[int, int] = (36, 26)) -> None:
    """Every other square of a board inside ``box``, each where ``at`` puts it; the one in the middle in ``hot``."""
    x, y, w, h = box
    cut = Trimmed(paper, box)
    for j in range(-reach[1], reach[1] + 1):
        for i in range(-reach[0], reach[0] + 1):
            if (i + j) % 2:
                q = _cell(at, i, j)
                if max(p[0] for p in q) > x and min(p[0] for p in q) < x + w and max(p[1] for p in q) > y and min(p[1] for p in q) < y + h:
                    cut.fill(q, color)
    if hot:
        cut.fill(_cell(at, 0, 0), hot)


def _push(ball: Ball, x: float, y: float, power: float) -> Point:
    """Where a point of the flat pattern goes when ``ball`` comes up under it: large in the middle, squeezed at the rim."""
    u, v = x - ball[0], y - ball[1]
    t = math.hypot(u, v) / ball[2]
    if t >= 1:
        return x, y
    k = (1 - (1 - t) ** power) / t if t > 1e-9 else power
    return ball[0] + u * k, ball[1] + v * k


def stripes(paper, box: Box, line: float, balls: Sequence[Ball] = (), *, hot: Sequence[int] = (), color: str = INK, power: float = 2.7) -> None:
    """Level stripes, each ``line`` high, over the whole ``box``. They run on without a break over the balls underneath, which push them
    apart; on those in ``hot`` they are blue. A ball has its middle on an open stripe, see ``level``."""
    x, y, w, h = box
    middle = balls[0][1] if balls else y + h / 2
    first = math.floor((y - middle) / line)
    half = lambda b, v: math.sqrt(max(0.0, b[2] ** 2 - (v - b[1]) ** 2))  # noqa: E731

    def edge(v: float, left: float, right: float) -> list[Point]:
        """The line at height ``v``, bent wherever a ball is under it."""
        out = [(left, v)]
        for b in sorted(balls):
            r = half(b, v)
            if r > 0:
                n = max(6, int(r / 5))
                out += [_push(b, q, v, power) for q in (b[0] + r * i / n for i in range(-n, n + 1)) if left <= q <= right]
        return [*out, (right, v)]

    for k in range(first, first + math.ceil(h / line) + 2):
        top, low = max(y, middle + (k - .5) * line), min(y + h, middle + (k + .5) * line)
        if k % 2 == 0 or low - top < line * .2:
            continue
        paper.fill([*edge(top, x, x + w), *edge(low, x, x + w)[::-1]], color)
    for i in hot:
        b = balls[i]
        for k in range(math.floor(-b[2] / line) - 1, math.ceil(b[2] / line) + 2):
            top, low = max(b[1] - b[2], b[1] + (k - .5) * line), min(b[1] + b[2], b[1] + (k + .5) * line)
            if k % 2 == 0 or low - top < .5:
                continue
            rows = [top + (low - top) * q / 5 for q in range(6)]
            across = lambda v: [_push(b, b[0] + half(b, v) * q / 40, v, power) for q in range(-40, 41)]  # noqa: B023, E731
            paper.fill([*across(top), *((b[0] + half(b, v), v) for v in rows), *across(low)[::-1], *((b[0] - half(b, v), v) for v in rows[::-1])], HOT)


def level(y: float, middle: float, line: float) -> float:
    """The open stripe nearest to ``y`` when one runs through ``middle``."""
    return middle + round((y - middle) / line / 2) * 2 * line


def tunnel(paper, x: float, y: float, r: float, *, around: int = 24, shrink: float = .8, twist: float = .5, hot: tuple[int, int] | None = None, color: str = INK) -> None:
    """A board rolled up into a tunnel that gets smaller towards (x, y); ``hot`` is the one blue square: which ring, which place."""
    ring, depth = r, 0
    while ring > 7:
        inner = ring * shrink
        for k in range(around):
            if (k + depth) % 2 and (depth, k) != hot:
                continue
            a = 2 * math.pi * (k + depth * twist) / around
            b, turn, fine = a + 2 * math.pi / around, 2 * math.pi * twist / around, 5 if ring > 150 else 2
            q = [(x + ring * math.cos(a + (b - a) * t / fine), y + ring * math.sin(a + (b - a) * t / fine)) for t in range(fine + 1)]
            q += [(x + inner * math.cos(b + turn - (b - a) * t / fine), y + inner * math.sin(b + turn - (b - a) * t / fine)) for t in range(fine + 1)]
            paper.fill(q, HOT if (depth, k) == hot else color)
        ring, depth = inner, depth + 1


def ripple(paper, box: Box, lines: int, *, high: float = 34, hot: int | None = None, color: str = INK) -> None:
    """Upright stripes that lean out and back like a curtain, ``hot`` the one that is blue."""
    x, y, w, h = box
    step = w / lines / 2
    lean = lambda u, v: high * math.sin((v - y) / h * 2 * math.pi + u / w * 5.4) * math.sin(math.pi * (u - x) / w)  # noqa: E731
    for i in range(lines):
        a, rows = x + 2 * step * i + step / 2, [y + h * k / 40 for k in range(41)]
        paper.fill([*((a + lean(a, v), v) for v in rows), *((a + step + lean(a + step, v), v) for v in rows[::-1])], HOT if i == hot else color)


def bulges(paper, values: Sequence[float], box: Box, *, focus: int | None = None, line: float | None = None) -> list[Point]:
    """A band of stripes with a ball for each number, its area as large as the number; the one that matters is blue. Returns the middle of
    each and the top of the band, where its number goes."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise OpartError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    big = min(step * .47, h * .44)
    if big * math.sqrt(min(values) / most) < 13:
        raise OpartError("球太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    line = line or max(5, big / 9)
    middle = y + h / 2
    balls = [(x + step * (i + .5), middle, big * math.sqrt(v / most)) for i, v in enumerate(values)]
    stripes(paper, box, line, balls, hot=() if focus is None else (focus - 1,))
    return [(b[0], y) for b in balls]


def discs(paper, count: int, lit: int, box: Box, *, across: int | None = None, hot: bool = False) -> list[Point]:
    """``count`` discs in rows; the first ``lit`` have swollen, the rest are small and grey. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise OpartError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 16:
        raise OpartError("圆点太小，数不清；把 box 放大")
    for i, (a, b) in enumerate(spots):
        put(paper, oval(a, b, wide * (.44 if i < lit else .16), sides=48 if wide > 50 and i < lit else 24), (HOT if hot else INK) if i < lit else FAINT)
    return spots


def swelling(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One band of stripes; at every step the ball under it is larger, up to ``focus`` in blue. Behind that it is still level. Returns the
    middle of each step and the top of the band."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise OpartError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise OpartError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    big = min(step * .46, h * .44)
    if big < 40:
        raise OpartError("地方太小，看不出一步比一步大；把 box 放大")
    balls = [(x + step * (i + .5), y + h / 2, big * (.42 + .58 * i / max(1, now - 1)) if now > 1 else big) for i in range(now)]
    stripes(paper, box, max(5, big / 9), balls, hot=(now - 1,))
    return [(x + step * (i + .5), y) for i in range(count)]


__all__ = ["FAINT", "GREY", "HOT", "INK", "OpartError", "PAPER", "Print", "Swell", "bulges", "checks", "discs", "level", "oval", "poly", "put", "rect", "ripple", "side_by_side", "stripes", "swelling", "tunnel"]
