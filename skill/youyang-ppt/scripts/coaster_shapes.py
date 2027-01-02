"""A ride with ups and downs, used for a year that went like that: the track is the line of the numbers.

``track`` lays rails along any line, ``carriages`` lets cars run on it, ``pylon`` holds it up. ``heights`` compares numbers by how high the
track is carried, ``seats`` counts, and ``ride`` has the train at the step that matters.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from cut_shapes import Shape, blob, curve, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Move = Callable[[Shape], Shape]

SKY, INK, RED, RED_DARK, YELLOW, WHITE = "#A6E1F6", "#1B2440", "#F0433A", "#B32A2A", "#FFD23F", "#FFFFFF"
PINK, TEAL, BLUE, SKIN, GRASS, CLOUD, PALE, PALE_DARK = "#FF7FA8", "#1E9E8A", "#2F55C8", "#F6BE94", "#3DB58C", "#D6F2FC", "#86CDE8", "#6DB9D8"
HAIR = ("#3B2417", "#17120F", "#8A4B22", "#D8722B")


class RideError(ValueError):
    """The track cannot be built like this; the message says what to change."""


def _place(x: float, y: float, k: float, turn: float = 0) -> Move:
    a = math.radians(turn)
    return lambda s: Shape(s.path.transform(k * math.cos(a), k * math.sin(a), -k * math.sin(a), k * math.cos(a), x, y))


def length(line: Sequence[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def along(line: Sequence[Point], far: float) -> tuple[float, float, float]:
    """The place ``far`` down the line, and which way it runs there (degrees)."""
    for a, b in zip(line, line[1:]):
        long = math.dist(a, b)
        if far <= long and long > 0:
            return a[0] + (b[0] - a[0]) * far / long, a[1] + (b[1] - a[1]) * far / long, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        far -= long
    a, b = line[-2:]
    return b[0], b[1], math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _rail(line: Sequence[Point], width: float) -> Shape:
    """A rail along a line of many points, in long pieces: joined out of hundreds of short ones, some would get lost."""
    at, pieces = [], []
    for i, (x, y) in enumerate(line):
        (ax, ay), (bx, by) = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        long = math.hypot(bx - ax, by - ay) or 1
        at.append((x, y, (by - ay) / long * width / 2, (ax - bx) / long * width / 2))
    for i in range(0, len(at) - 1, 16):
        part = at[i:i + 18]
        pieces.append(poly([(x + u, y + v) for x, y, u, v in part] + [(x - u, y - v) for x, y, u, v in reversed(part)]))
    return join([*pieces, *(oval(*q, width / 2, sides=12) for q in (line[0], line[-1]))])


def track(paper, line: Sequence[Point], color: str = RED, *, gap: float = 24, every: float = 30) -> list[Point]:
    """Two rails with sleepers between them; the upper one runs through the points, softly. Returns the line it runs on."""
    path, dark = curve(line, False, 12), {RED: RED_DARK, PALE: PALE_DARK}.get(color, INK)
    far = length(path)
    marks = [along(path, far * i / max(1, round(far / 13))) for i in range(round(far / 13) + 1)]
    under = lambda q: (q[0] - gap * math.sin(math.radians(q[2])), q[1] + gap * math.cos(math.radians(q[2])))  # noqa: E731
    ties = [along(path, d) for d in (every * (i + .5) for i in range(int(far / every)))]
    put(paper, join([stroke([(q[0], q[1]), under(q)], gap * .26, round_ends=False) for q in ties] + [_rail([under(q) for q in marks], gap * .55)]), dark)
    put(paper, _rail([(q[0], q[1]) for q in marks], gap * .38), color)
    return path


def pylon(paper, x: float, top: float, foot: float, w: float = 34, color: str = WHITE) -> None:
    """A lattice tower from ``top`` down to ``foot``."""
    if foot - top < 12:
        return
    n = max(1, round((foot - top) / 62))
    h, thin = (foot - top) / n, max(2, w * .1)
    parts = [stroke([(x + s * w / 2, top), (x + s * (w / 2 + w * .2), foot)], w * .18, round_ends=False) for s in (-1, 1)]
    for i in range(n):
        a, b = top + i * h, top + i * h + h
        parts += [stroke([(x - w / 2, a), (x + w / 2, b)], thin, round_ends=False), stroke([(x + w / 2, a), (x - w / 2, b)], thin, round_ends=False), stroke([(x - w * .6, b - thin / 2), (x + w * .6, b - thin / 2)], thin, round_ends=False)]
    put(paper, join(parts) & rect(x - w, top, 2 * w, foot - top), color)


def car(paper, x: float, y: float, k: float = 1.0, turn: float = 0, color: str = YELLOW, *, front: bool = False, people: int = 2, seed: int = 0, faint: bool = False) -> None:
    """A car standing on the rail at (x, y), 104 wide at ``k`` 1, with people who have put their hands up."""
    f = _place(x, y, k, turn)
    for i in range(people):
        u = (-22, 20)[i] if people == 2 else 0
        hair, shirt = HAIR[(seed * 2 + i) % 4], (BLUE, PINK, TEAL, WHITE)[(seed + i * 2) % 4]
        arms = [[(u - 10, -58), (u - 24 - i * 5, -94), (u - 20 - i * 4, -126)], [(u + 10, -58), (u + 22, -96), (u + 16, -130)]]
        put(paper, f(join([*(stroke(a, 9) for a in arms), oval(u, -82, 16, sides=24)])), SKIN)
        put(paper, f(rect(u - 15, -66, 30, 40, 10)), shirt)
        put(paper, f(blob([(u - 18, -84), (u - 22, -100), (u - 4, -103), (u + 12, -98), (u + 4, -92), (u - 8, -88), (u - 14, -76)], 4)), hair)
        put(paper, f(oval(u + 6, -76, 5, 6, sides=12)), "#7A1E24")
        put(paper, f(join([oval(u + 3, -85, 2, sides=8), oval(u + 11, -85, 2, sides=8)])), INK)
    body = blob([(-46, -46), (-42, -50), (44, -50), (50, -44), (62, -22), (56, -10), (-46, -10), (-52, -16)], 4) if front else rect(-48, -48, 96, 40, 12)
    dark = {YELLOW: "#DDAE18", RED: RED_DARK, PINK: "#D9567F", BLUE: "#1F3C96", TEAL: "#146F61"}.get(color, INK)
    put(paper, f(body), color if not faint else PALE)
    put(paper, f(rect(-48, -26, 96, 8)), dark if not faint else PALE_DARK)
    put(paper, f(rect(-52, -52, 100, 8, 4)), WHITE if not faint else PALE_DARK)
    put(paper, f(join(oval(u, -6, 10, sides=20) for u in (-28, 28))), INK if not faint else PALE_DARK)
    put(paper, f(join(oval(u, -6, 4, sides=12) for u in (-28, 28))), WHITE if not faint else PALE)


def carriages(paper, path: Sequence[Point], far: float, cars: int = 4, k: float = 1.0) -> None:
    """Cars on a line that ``track`` has returned, the first one ``far`` down the way."""
    for j in range(cars - 1, -1, -1):
        x, y, turn = along(path, max(0, far - j * 106 * k))
        car(paper, x, y - 3 * k, k, turn, (RED, YELLOW, PINK, BLUE)[j % 4] if cars > 1 else YELLOW, front=j == 0, seed=j)


def cloud(paper, x: float, y: float, k: float = 1.0, color: str = CLOUD) -> None:
    put(paper, join([oval(x, y, 60 * k, 34 * k), oval(x + 52 * k, y - 16 * k, 46 * k, 38 * k), oval(x + 98 * k, y + 4 * k, 50 * k, 28 * k), rect(x - 50 * k, y, 190 * k, 32 * k, 16 * k)]), color)


def flag(paper, x: float, foot: float, high: float, color: str = YELLOW) -> None:
    put(paper, rect(x - high * .02, foot - high, high * .04, high), INK)
    put(paper, poly([(x + high * .02, foot - high), (x + high * .5, foot - high * .83), (x + high * .02, foot - high * .66)]), color)


def heights(paper, values: Sequence[float], box: Box, *, focus: int | None = None, rows: int = 7) -> list[Point]:
    """A tower for each number, and the track carried over them exactly as high as the number is large; the tower that matters is
    yellow. Returns the middle of each and how high the rail gets close by, so that a number above it has room."""
    x, y, w, h = box
    if not 2 <= len(values) <= rows or min(values) <= 0:
        raise RideError(f"要 2–{rows} 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 8
    gap = min(24, step * .16)
    tall = h - 8 - gap * .2
    if step < 50 or tall * min(values) / most < gap * 1.6:
        raise RideError("架子太矮，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    out = [(x + step * (i + .5), foot - tall * v / most) for i, v in enumerate(values)]
    sheets = []
    for i, (a, b) in enumerate(out, 1):
        sheet = Print()
        pylon(sheet, a, b + gap * .9, foot, min(34, step * .3), YELLOW if i == focus else WHITE)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    # flat on top of every hill and at the foot of every valley, so that the line never runs past a number
    slope = []
    for i, (a, b) in enumerate(out):
        before, after = out[max(0, i - 1)][1], out[min(len(out) - 1, i + 1)][1]
        d0, d1 = b - before, after - b
        slope.append(0.0 if i in (0, len(out) - 1) or d0 * d1 <= 0 else 2 * d0 * d1 / (d0 + d1))
    line = [(x, out[0][1])]
    for i, ((a, b), (c, d)) in enumerate(zip(out, out[1:])):
        for t in (k / 10 for k in range(10)):
            line.append((a + (c - a) * t, (2 * t**3 - 3 * t**2 + 1) * b + (t**3 - 2 * t**2 + t) * slope[i] + (3 * t**2 - 2 * t**3) * d + (t**3 - t**2) * slope[i + 1]))
    line += [out[-1], (x + w, out[-1][1])]
    _rails(Trimmed(paper, (x, y, w, h)), line, gap)
    put(paper, rect(x, foot, w, 8), GRASS)
    near = min(step * .42, 56)
    return [(a, min([b, *(q[1] for q in line if abs(q[0] - a) <= near)])) for a, b in out]


def _rails(paper, path: Sequence[Point], gap: float, color: str = RED) -> None:
    dark, far, every = {RED: RED_DARK}.get(color, PALE_DARK), length(path), gap * 1.25
    under = [(a - gap * math.sin(math.radians(t)), b + gap * math.cos(math.radians(t))) for a, b, t in (along(path, far * i / round(far / 12)) for i in range(round(far / 12) + 1))]
    ties = [along(path, every * (i + .5)) for i in range(int(far / every))]
    put(paper, join([stroke([(a, b), (a - gap * math.sin(math.radians(t)), b + gap * math.cos(math.radians(t)))], gap * .26, round_ends=False) for a, b, t in ties] + [_rail(under, gap * .5)]), dark)
    put(paper, _rail(path, gap * .38), color)


def small(paper, x: float, y: float, w: float, seed: int = 0, *, on: bool = True) -> None:
    """A little car ``w`` wide with one person in it, or an empty one."""
    k = w / 110
    car(paper, x, y + 70 * k, k, 0, (RED, YELLOW, PINK, BLUE)[seed % 4], people=1 if on else 0, seed=seed, faint=not on)


def seats(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` cars in rows; somebody sits in the first ``lit``. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise RideError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.3, 190, across)
    if wide < 24:
        raise RideError("小车太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * .84, i, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def ride(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One hill for every step, lower and higher in turn; a car stands on the one that matters, and the track after it is still pale.
    Returns the middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise RideError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise RideError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(1.25, step / 190, h / 330)
    if k < .34:
        raise RideError("地方太小，看不清小车；把 box 放大")
    gap, foot = 22 * k, y + h - 7
    high, low = y + 146 * k, foot - 44 * k
    tops = [(x + step * (i + .5), high + (low - high) * (.42 if i + 1 != now else 0)) for i in range(count)]
    line: list[Point] = [(x, low)]
    for i, (a, b) in enumerate(tops):
        line += [(a, b), (a + step / 2, low)]
    path: list[Point] = []
    for (a, b), (c, d) in zip(line, line[1:]):
        path += [(a + (c - a) * t, b + (d - b) * (3 * t * t - 2 * t**3)) for t in (j / 12 for j in range(12))]
    path.append(line[-1])
    inner = Trimmed(paper, (x, y, w, h))
    sheets = []
    for i, (a, b) in enumerate(tops, 1):
        sheet = Print()
        pylon(sheet, a, b + gap * .9, foot, 30 * k, WHITE if i < now else YELLOW if i == now else PALE)
        sheets.append(sheet)
    side_by_side(inner, sheets)
    here = tops[now - 1][0]
    done, rest = [q for q in path if q[0] <= here + .01], [q for q in path if q[0] >= here - .01]
    if len(rest) > 1:
        _rails(inner, rest, gap, PALE)
    _rails(inner, done, gap)
    car(inner, here, tops[now - 1][1] - 3 * k, k, 0, YELLOW, front=True, seed=1)
    put(paper, rect(x, foot, w, 7), GRASS)
    return [(a, y + h) for a, _ in tops]


__all__ = ["BLUE", "CLOUD", "GRASS", "INK", "PALE", "PALE_DARK", "PINK", "Print", "RED", "RED_DARK", "RideError", "SKIN", "SKY", "TEAL", "WHITE", "YELLOW", "along", "blob", "car", "cloud", "flag", "heights", "join", "length", "oval", "poly", "put", "pylon", "rect", "ride", "seats", "side_by_side", "small", "stroke", "track", "carriages"]
