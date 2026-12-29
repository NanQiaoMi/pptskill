"""A Ferris wheel at dusk: one cabin is one, and the angle it has turned is how far things have come; a full turn is a cycle.

``at`` says where a share of a turn is: 0 is the lowest point, then up the left side, over the top and down the right.
``wheel`` is the whole machine, ``truss`` a piece of its rim, ``cabin`` one cabin hanging straight down from its pin.
``dials`` compares shares by angle, ``racks`` counts cabins, ``climb`` puts steps on the rim. ``lamps`` counts bulbs along a
rim, ``tickets`` counts tickets on a strip, ``queue`` counts people. ``booth``, ``person``, ``tree``, ``town`` and ``sky`` make
the fairground. Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

NIGHT, DUSK, VEIL, HAZE, MAUVE, PINK = "#2C1440", "#43245A", "#593670", "#7C5489", "#A377A2", "#CB9FBB"
CREAM, SAND, FAR = "#FCEBD0", "#D9B9AE", "#8C668F"
HERO, PLUM, ROSE, LILAC = "#FF9550", "#A33A74", "#E58FA3", "#C9B3E0"
LIT, DIM, GROUND, PATH, SUN = "#FFE08A", "#8A6699", "#3A1C4E", "#6B4379", "#F6CDB6"
SKIN, DAWN = "#F2BBA0", "#F0DDE6"
PAGE: Box = (0, 0, 1280, 720)
TONES = (PLUM, LILAC, ROSE)


class FerrisError(ValueError):
    """The wheel cannot turn like this; the message says what to change."""


class Window:
    """A frame on the page: whatever is drawn through it is cut at its edge."""

    def __init__(self, paper: Print, box: Box = PAGE) -> None:
        self.paper, self.frame = paper, _rect(*box)

    def fill(self, points: Sequence[Point], color: str) -> None:
        self.paper.fill(overlap(list(points), self.frame), color)

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.fill(_rect(x, y, w, h), color)


Paper = Print | Window


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 0) -> list[Point]:
    b, sides = b or a, sides or max(14, min(72, int(10 + a * 1.3)))
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _round(x: float, y: float, w: float, h: float, top: float, foot: float | None = None) -> list[Point]:
    """A box with round corners, the upper and the lower ones set apart."""
    foot = top if foot is None else foot
    out = []
    for u, v, r, start in ((x + w, y, top, -PI / 2), (x + w, y + h, foot, 0.0), (x, y + h, foot, PI / 2), (x, y, top, PI)):
        a, b = u + (-r if u > x else r), v + (-r if v > y else r)
        out += [(a + r * cos(start + PI / 2 * i / 6), b + r * sin(start + PI / 2 * i / 6)) for i in range(7)]
    return out


def at(turn: float, r: float, x: float, y: float) -> Point:
    """Where a share of a turn is on a circle round (x, y): 0 is the lowest point, 0.25 the left, 0.5 the top."""
    return x - r * sin(2 * PI * turn), y + r * cos(2 * PI * turn)


def band(x: float, y: float, r: float, wide: float, start: float, end: float) -> list[Point]:
    """A piece of a ring from one share of a turn to another."""
    n = max(2, math.ceil(abs(end - start) * max(48, min(150, r * 0.45))))
    way = [start + (end - start) * i / n for i in range(n + 1)]
    return [at(t, r + wide / 2, x, y) for t in way] + [at(t, r - wide / 2, x, y) for t in reversed(way)]


def _ring(paper: Paper, x: float, y: float, r: float, wide: float, color: str, start: float = 0.0, end: float = 1.0) -> None:
    n = max(1, math.ceil((end - start) * 4 - 1e-9))
    for i in range(n):
        a, b = start + (end - start) * i / n, start + (end - start) * (i + 1) / n
        paper.fill(band(x, y, r, wide, a, b + (0.0006 if i < n - 1 or end - start >= 1 else 0)), color)


def _line(paper: Paper, a: Point, b: Point, wide: float, color: str) -> None:
    paper.fill(_ribbon([a, b], wide), color)


# ---------------------------------------------------------------- cabins and people


def _rider(paper: Paper, x: float, y: float, k: float, coat: str, hair: str = NIGHT, skin: str = SKIN) -> None:
    """Head and shoulders in a window, the shoulders cut by its lower edge at y; 13 wide."""
    paper.fill([(x + u * k, y + v * k) for u, v in ((-6.5, 0), (-5.6, -3.4), (-3, -5.2), (3, -5.2), (5.6, -3.4), (6.5, 0))], coat)
    paper.fill(_oval(x, y - 8.2 * k, 3.6 * k, 4 * k), skin)
    paper.fill([(x + 4 * k * cos(a), y - 9 * k + 3.9 * k * sin(a)) for a in (PI + PI * i / 10 for i in range(11))], hair)


def cabin(paper: Paper, x: float, y: float, k: float = 1.0, *, color: str = PLUM, riders: int = 0, bright: bool = False, snow: bool = False, door: bool = False, plain: bool = False) -> None:
    """One cabin hanging straight down from its pin at (x, y): 68 wide and 81 from pin to floor at size 1."""
    if not 0 <= riders <= 3:
        raise FerrisError("一个座舱坐 0–3 个人")
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    hero = color == HERO
    dark, light = mix(color, NIGHT, 0.28), mix(color, "#FFFFFF", 0.30)
    for way in (-1, 1):
        paper.fill(put(_ribbon([(0, 0), (way * 19, 27)], 5)), NIGHT)
    body = _round(-33, 32, 66, 49, 3, 15)
    paper.fill(put(body), color)
    if not plain:
        paper.fill(put([(max(u, 17), v) for u, v in body]), dark)
    paper.fill(put(_round(-28, 36, 56, 22, 3)), "#8F3C12" if hero else NIGHT)
    glass = "#FFEDC2" if bright else "#54336A"
    for u in (-25, -7.6, 9.8):
        paper.fill(put(_rect(u, 38.4, 15.2, 17.2)), glass)
    for i, u in enumerate((-17.4, 17.4, 0)[:riders]):
        _rider(paper, x + u * k, y + 55.6 * k, k, (PLUM, "#5A3B8C", "#C25B86")[i], skin="#C98768" if bright and not hero else SKIN)
    paper.fill(put(_rect(-33, 61, 66, 3.6)), CREAM)
    if door:  # it stands open: the dark way in, the leaf slid to the side
        paper.fill(put(_rect(-10, 36, 20, 42)), NIGHT)
        paper.fill(put(_rect(10, 36, 17, 42)), light)
        paper.fill(put(_rect(13, 40, 11, 17)), glass)
    elif not plain:
        for u in (-9.6, 8):
            paper.fill(put(_rect(u, 64.6, 1.8, 13)), dark)
    roof = [(38 * cos(a), 34 - 16 * sin(a)) for a in (PI * i / 20 for i in range(21))]
    paper.fill(put(roof), light if hero else CREAM)
    if not plain:
        paper.fill(put([(max(u, 15), v) for u, v in roof]), mix(color, "#FFFFFF", 0.08) if hero else SAND)
    if snow:
        paper.fill(put([(38 * cos(a), 34 - 16 * sin(a)) for a in (PI * i / 20 for i in range(1, 20))] + [(-30, 29), (-22, 32), (-13, 27), (-3, 31), (8, 27), (19, 32), (30, 28)][0:7]), "#FFFFFF")
    paper.fill(put(_round(-39, 32, 78, 5, 2.4)), dark)
    paper.fill(put(_oval(0, 0, 10, sides=26)), NIGHT)
    paper.fill(put(_oval(0, 0, 6, sides=22)), HERO if hero else CREAM)


def person(paper: Paper, x: float, y: float, high: float = 45.0, *, coat: str = ROSE, legs: str = NIGHT, way: int = 1, bag: str | None = None, shade: str | None = "#563163") -> None:
    """Somebody standing with their feet on y, turned right (``way`` 1) or left (-1)."""
    k = high / 45
    if shade:
        paper.fill(_oval(x + 4 * k, y, 13 * k, 2.4 * k, 22), shade)
    for u in (-4.6, 1.2):
        paper.rect(x + u * k, y - 18 * k, 3.8 * k, 18 * k, legs)
    paper.fill([(x + u * k, y + v * k) for u, v in ((-5, -34), (5, -34), (8, -14), (-8, -14))], coat)
    paper.fill([(x + u * k, y + v * k) for u, v in ((1.6, -34), (5, -34), (8, -14), (3, -14))], mix(coat, NIGHT, 0.22))
    paper.fill(_ribbon([(x - way * 2 * k, y - 32 * k), (x + way * 6 * k, y - 21 * k)], 3.4 * k), mix(coat, NIGHT, 0.40))
    paper.fill(_oval(x + way * 0.8 * k, y - 39 * k, 4.6 * k, 5.2 * k, 22), SKIN)
    paper.fill([(x + way * 0.4 * k + 5.2 * k * cos(a), y - 40.4 * k + 5 * k * sin(a)) for a in (PI * (1 + i / 10) for i in range(11))] + [(x - way * 2 * k, y - 38 * k), (x - way * 5 * k, y - 34.6 * k)][:: way], NIGHT)
    if bag:
        paper.fill(_round(x + (way * 7 - 4) * k, y - 21 * k, 8 * k, 8 * k, 1.5 * k), bag)


# ---------------------------------------------------------------- the machine


def lamps(paper: Paper, x: float, y: float, r: float, count: int, lit: int, *, size: float = 6.5, start: float = 0.0, end: float = 1.0, clear: bool = False, off: str = DIM) -> list[Point]:
    """``count`` bulbs on brackets outside a rim of radius ``r``, the first ``lit`` of them on; returns where they are.

    ``clear`` moves each a little away from the cabins, which hang below their pins on either side.
    """
    if not 1 <= count <= 120 or not 0 <= lit <= count:
        raise FerrisError("一圈放 1–120 盏灯，亮的不能比总数多")
    if 2 * PI * r * (end - start) / count < size * 2.2:
        raise FerrisError("灯太密，数不清；轮子放大一些，或者少放几盏")
    turns = [start + (end - start) * (i + (0.5 if not clear else 0.4 if 2 * i < count else 0.6)) / count for i in range(count)]
    out = [at(turn, r + size * 2.1, x, y) for turn in turns]
    for i, spot in enumerate(out):
        _line(paper, at(turns[i], r, x, y), spot, size * 0.8, SAND)
        paper.fill(_oval(*spot, size), LIT if i < lit else off)
    return out


def truss(paper: Paper, x: float, y: float, r: float, *, start: float = 0.0, end: float = 1.0, deep: float = 31.0, main: str = CREAM, dark: str | None = SAND, k: float = 1.0) -> None:
    """The rim: two rings with bracing between them; its outer ring, where the pins are, has radius ``r``."""
    n = max(3, round(2 * PI * r * (end - start) / (deep * 1.32)))
    step = (end - start) / n
    for i in range(n):
        a, m, b = at(start + i * step, r - deep, x, y), at(start + (i + 0.5) * step, r, x, y), at(start + (i + 1) * step, r - deep, x, y)
        _line(paper, a, m, 3.2 * k, main)
        _line(paper, m, b, 3.2 * k, main)
    _ring(paper, x, y, r - deep, 8 * k, main, start, end)
    _ring(paper, x, y, r, 12 * k, main, start, end)
    if dark:
        _ring(paper, x, y, r - deep - 3 * k, 2.4 * k, dark, start, end)
        _ring(paper, x, y, r - 4.4 * k, 3.2 * k, dark, start, end)


def _spokes(paper: Paper, x: float, y: float, r: float, count: int, turn: float, k: float, main: str, dark: str | None) -> None:
    for i in range(count):  # each pair runs between two cabins, so none is crossed out
        share = turn + (i + 0.5) / count
        tip, a = at(share, r, x, y), 2 * PI * share
        for way in (-1, 1):
            root = (x + (-24 * sin(a) + way * 21 * cos(a)) * k, y + (24 * cos(a) + way * 21 * sin(a)) * k)
            _line(paper, root, tip, 6 * k, main)
            if dark:
                _line(paper, (root[0] + 1.6 * k, root[1] + 1.6 * k), (tip[0] + 1.6 * k, tip[1] + 1.6 * k), 2.2 * k, dark)


def stand(paper: Paper, x: float, y: float, ground: float, k: float = 1.0, *, main: str = CREAM, dark: str = SAND, braces: bool = True, wide: float = 17.0) -> None:
    """The two front legs from the bearing at (x, y) down to the ground, on their footings."""
    high = ground - y
    reach = lambda v: (8 + 122 * (v - y) / (384 * k)) * k  # noqa: E731
    rungs = [y + high * 0.37, y + high * 0.65] if braces else []
    for v in rungs:
        paper.rect(x - reach(v), v, 2 * reach(v), 9 * k, main)
        paper.rect(x - reach(v), v + 6 * k, 2 * reach(v), 3 * k, dark)
    for way in (-1, 1):
        top, foot = (x + way * 8 * k, y), (x + way * reach(ground), ground)
        paper.fill(_ribbon([top, foot], lambda u: (wide + 5 * u) * k), main)
        paper.fill(_ribbon([(top[0] + 5 * k, top[1]), (foot[0] + 7 * k, foot[1])], lambda u: (5 + 3 * u) * k), dark)
        paper.rect(foot[0] - 24 * k, ground - 13 * k, 48 * k, 13 * k, "#A98392")
        for v in rungs:
            paper.fill(_round(x + way * reach(v) - 13 * k, v - 7 * k, 26 * k, 23 * k, 4 * k), dark)
            for u in (-6, 6):
                paper.fill(_oval(x + way * reach(v) + u * k, v + 4.5 * k, 2.2 * k), NIGHT)


def bearing(paper: Paper, x: float, y: float, k: float = 1.0) -> None:
    """The cap over the axle, twelve bolts round it; 92 across."""
    paper.fill(_oval(x, y, 46 * k), SAND)
    paper.fill(_oval(x - 2 * k, y - 2 * k, 43 * k), CREAM)
    for i in range(12):
        paper.fill(_oval(x + (35 * cos(PI * i / 6) - 1) * k, y + (35 * sin(PI * i / 6) - 1) * k, 3 * k), PLUM)
    paper.fill(_oval(x, y, 25 * k), "#7E2A5A")
    paper.fill(_oval(x - 2 * k, y - 2 * k, 18 * k), "#C05A8C")
    paper.fill(_oval(x - 2 * k, y - 2 * k, 7 * k), CREAM)


def wheel(paper: Paper, x: float, y: float, r: float, *, cabins: int = 12, turn: float = 0.0, focus: Sequence[int] = (0,), months: int = 0, lit: int = 0, ground: float | None = None, size: float | None = None, hero: float = 1.5, bright: Sequence[int] = (), riders: bool = True, back: str = FAR, main: str = CREAM, dark: str = SAND) -> list[Point]:
    """The whole wheel. The first cabin has gone ``turn`` of a full turn, the others follow it evenly ahead; returns their pins.

    ``focus`` lists the cabins that matter, orange and ``hero`` times as large. ``months`` bulbs stand clear of the cabins.
    """
    if not 3 <= cabins <= 16:
        raise FerrisError("一座轮子挂 3–16 个座舱")
    if r < 90:
        raise FerrisError("轮子太小，结构看不清；半径至少 90")
    if any(not 0 <= n < cabins for n in focus):
        raise FerrisError("重点座舱要在这座轮子上，从 0 数起")
    k = r / 304
    size = k if size is None else size
    bx, by, deep = x + 17 * k, y - 9 * k, 31 * k
    if ground is not None:
        for way in (-1, 1):
            foot = bx + way * (8 + 122 * (ground - y) / (384 * k)) * k
            paper.fill(_ribbon([(bx + way * 8 * k, by), (foot, ground - 8 * k)], lambda u: (14 + 4 * u) * k), mix(back, NIGHT, 0.18))
            paper.rect(foot - 20 * k, ground - 21 * k, 42 * k, 15 * k, mix(back, NIGHT, 0.18))
    _spokes(paper, bx, by, r - deep, cabins, turn, k, back, None)
    _ring(paper, bx, by, 150 * k, 5 * k, back)
    truss(paper, bx, by, r, deep=deep, main=back, dark=None, k=k)
    for i in range(2 * cabins):
        _line(paper, at(turn + i / 2 / cabins, r, x, y), at(turn + i / 2 / cabins, r, bx, by), 5 * k, mix(back, CREAM, 0.4))
    _line(paper, (bx, by), (x, y), 44 * k, mix(back, NIGHT, 0.35))
    _spokes(paper, x, y, r - deep, cabins, turn, k, main, dark)
    _ring(paper, x, y, 150 * k, 6 * k, main)
    truss(paper, x, y, r, deep=deep, main=main, dark=dark, k=k)
    if months:
        lamps(paper, x, y, r + 4 * k, months, lit, size=8 * k, clear=True)
    if ground is not None:
        stand(paper, x, y, ground, k, main=main, dark=dark)
    bearing(paper, x, y, k)
    pins = [at(turn + i / cabins, r, x, y) for i in range(cabins)]
    for i in sorted(range(cabins), key=lambda n: n in focus):
        here = i in focus
        cabin(paper, *pins[i], size * (hero if here else 1.0), color=HERO if here else TONES[i % 3], riders=2 if here else (i * 2 % 3) * int(riders), bright=here or i in bright)
    return pins


# ---------------------------------------------------------------- the numbers


def dials(paper: Paper, values: Sequence[float], total: float, box: Box, *, focus: int | None = None) -> list[tuple[Point, float]]:
    """One small wheel for each number, turned by exactly its share of ``total``; returns every axle and the radius."""
    if not 1 <= len(values) <= 5:
        raise FerrisError("一排放 1–5 座轮子")
    if not total > 0 or min(values) < 0 or max(values) > total:
        raise FerrisError("每个数都要在 0 和 total 之间；转满一圈就是 total")
    x, y, w, h = box
    step = w / len(values)
    r = min(step * 0.40, (h - 10) / 2.42)
    if r < 58:
        raise FerrisError("地方太小，轮子转了多少看不清；放大一些，或者少放几座")
    k, out = r / 150, []
    for i, value in enumerate(values, 1):
        cx, cy, share, here = x + step * (i - 0.5), y + h - r * 1.36, value / total, i == focus
        ground = y + h
        for way in (-1, 1):
            _line(paper, (cx + way * 4 * k, cy), (cx + way * r * 0.46, ground - 5 * k), 11 * k, SAND)
        paper.rect(cx - r * 0.62, ground - 7 * k, r * 1.24, 7 * k, "#A98392")
        for j in range(12):
            _line(paper, (cx, cy), at(j / 12, r, cx, cy), 3.2 * k, FAR)
        _ring(paper, cx, cy, r * 0.5, 3 * k, FAR)
        _ring(paper, cx, cy, r, 22 * k, "#6A4580")
        if share:
            _ring(paper, cx, cy, r, 22 * k, HERO if here else CREAM, 0.0, share)
        for j in range(12):
            paper.fill(_oval(*at(j / 12, r, cx, cy), 2.6 * k), NIGHT)
        paper.fill(_oval(cx, cy, 17 * k), CREAM)
        paper.fill(_oval(cx, cy, 8 * k), PLUM)
        cabin(paper, *at(share, r, cx, cy), 0.62 * k, color=HERO if here else LILAC, bright=here, plain=True)
        out.append(((cx, cy), r))
    return out


def _grid(count: int, box: Box, tall: float, across: int) -> tuple[int, int, float]:
    """Columns, rows and the size of one, for things ``tall`` times as high as they are wide."""
    x, y, w, h = box
    best = max((across,) if across else range(1, count + 1), key=lambda n: min(w / n, h / math.ceil(count / n) / tall))
    return best, math.ceil(count / best), min(w / best, h / math.ceil(count / best) / tall)


def racks(paper: Paper, count: int, lit: int, box: Box, *, across: int = 0, tone: str = LILAC) -> list[Point]:
    """Cabins taken off the wheel and hung on rails: one is one, the first ``lit`` are orange; returns their pins."""
    if not 1 <= count <= 100:
        raise FerrisError("座舱最多 100 个，再多就数不清了")
    if not 0 <= lit <= count:
        raise FerrisError("挑出来的不能比总数多")
    across, rows, wide = _grid(count, box, 1.16, across)
    if wide < 40:
        raise FerrisError("地方太小，一个座舱看不清；放大一些，或者少放几个")
    wide = min(wide, 190.0)
    k, row = wide / 92, wide * 1.16
    left, top, out = box[0] + (box[2] - wide * across) / 2, box[1] + (box[3] - row * rows) / 2, []
    for j in range(rows):
        n = min(across, count - j * across)
        paper.rect(left, top + j * row + 9 * k, wide * across, 6 * k, CREAM)
        paper.rect(left, top + j * row + 13 * k, wide * across, 2 * k, SAND)
        out += [(left + wide * (i + 0.5), top + j * row + 14 * k) for i in range(n)]
    for i, (px, py) in enumerate(out):
        cabin(paper, px, py, k, color=HERO if i < lit else tone, bright=i < lit, plain=wide < 74)
    return out


def climb(paper: Paper, count: int, box: Box, *, focus: int | None = None, size: float = 0, low: bool = False) -> list[tuple[Point, float]]:
    """``count`` cabins on one piece of rim that rises and falls across the box; ``low`` shows the foot of the wheel instead.

    Returns every pin and the size of the cabins.
    """
    if not 2 <= count <= 6:
        raise FerrisError("一段轮圈上挂 2–6 个座舱")
    x, y, w, h = box
    step = w / count
    k = size or min(step / 92, (h - 50) / 128, 2.3)
    if k < 0.75:
        raise FerrisError("地方太小，座舱看不清；放大一些，或者少放几步")
    rise = min(h - 50 - 82 * k, w * 0.12)
    if rise < 8:
        raise FerrisError("地方太矮，轮圈弯不起来；把 box 加高一些")
    r = (w * w / 4 + rise * rise) / (2 * rise)
    cx, cy = x + w / 2, y + 22 + rise - r if low else y + 22 + r
    half = math.asin(w / 2 / r) / 2 / PI
    middle = 0.0 if low else 0.5
    frame = Window(paper, box) if isinstance(paper, Print) else paper
    truss(frame, cx, cy, r, start=middle - half * 1.04, end=middle + half * 1.04, deep=-26 if low else 26, k=1.0)
    out = []
    for i in range(1, count + 1):
        px = x + step * (i - 0.5)
        py = cy + math.sqrt(r * r - (px - cx) ** 2) * (1 if low else -1)
        cabin(paper, px, py, k, color=HERO if i == focus else TONES[(i - 1) % 3], bright=i == focus)
        out.append(((px, py), k))
    return out


def ticket(paper: Paper, x: float, y: float, w: float, h: float, color: str, ink: str = NIGHT) -> None:
    """One ticket from its upper left corner, a bite out of both short sides, a torn line and a small wheel on it."""
    b = h * 0.13
    paper.fill([(x, y), (x + w, y), (x + w, y + h / 2 - b), (x + w - b, y + h / 2), (x + w, y + h / 2 + b), (x + w, y + h), (x, y + h), (x, y + h / 2 + b), (x + b, y + h / 2), (x, y + h / 2 - b)], color)
    for i in range(4):
        paper.rect(x + w * 0.70, y + h * (0.12 + i * 0.21), max(1.4, w * 0.018), h * 0.12, ink)
    r = h * 0.24
    for i in range(3):
        a = PI * i / 3
        _line(paper, (x + w * 0.37 - r * cos(a), y + h / 2 - r * sin(a)), (x + w * 0.37 + r * cos(a), y + h / 2 + r * sin(a)), h * 0.045, ink)
    _ring(paper, x + w * 0.37, y + h / 2, r, h * 0.06, ink)


def tickets(paper: Paper, count: int, usual: int, box: Box, *, across: int = 6) -> list[Point]:
    """One strip of tickets folded to and fro: one ticket is one, the first ``usual`` cream and the rest rose."""
    if not 1 <= count <= 100 or not 0 <= usual <= count:
        raise FerrisError("票要 1–100 张，平时的不能比总数多")
    x, y, w, h = box
    rows = math.ceil(count / across)
    wide, row = (w - 44) / across, h / rows
    high = min(row * 0.72, wide * 0.62)
    if wide < 40 or high < 24:
        raise FerrisError("地方太小，一张票看不清；放大一些，或者少放几张")
    out = []
    for i in range(count):
        j, n = divmod(i, across)
        px, py = x + 22 + wide * (n if j % 2 == 0 else across - 1 - n), y + row * j + (row - high) / 2
        color = CREAM if i < usual else ROSE
        if n == across - 1 and i < count - 1:  # the strip turns under and comes back a row lower
            side, way = (x + w - 22, 1) if j % 2 == 0 else (x + 22, -1)
            mid, big = py + (high + row) / 2, (high + row) / 2
            paper.fill([(side + way * 22 * cos(a), mid + big * sin(a)) for a in (-PI / 2 + PI * s / 16 for s in range(17))], mix(color, NIGHT, 0.42))
            paper.fill([(side + way * 8 * cos(a), mid + (row - high) / 2 * sin(a)) for a in (-PI / 2 + PI * s / 12 for s in range(13))], DUSK)
        out.append((px + wide / 2, py + high / 2))
    for i, (px, py) in enumerate(out):
        ticket(paper, px - wide / 2 + 1.2, py - high / 2, wide - 2.4, high, CREAM if i < usual else ROSE)
    return out


def queue(paper: Paper, count: int, x: float, y: float, step: float, *, high: float = 45.0, way: int = -1, seed: int = 3) -> list[float]:
    """``count`` people in a line, ``step`` apart, the first at x; returns where each one stands."""
    if not 1 <= count <= 60:
        raise FerrisError("一队最多 60 个人")
    q = random.Random(seed)
    coats = (ROSE, LILAC, PLUM, SAND, "#7F62A8")
    talls = [high * q.uniform(0.92, 1.0) for _ in range(count)]
    for i in (*range(0, count, 2), *range(1, count, 2)):  # every other one first: neighbours overlap, the next but one does not
        person(paper, x + i * step, y, talls[i], coat=coats[(i * 2 + i // 5) % 5], legs=MAUVE, way=way, shade=None)
    return [x + i * step for i in range(count)]


# ---------------------------------------------------------------- the fairground


def pill(x: float, y: float, w: float, h: float) -> list[Point]:
    r = h / 2
    return [(x + w - r + r * cos(a), y + r + r * sin(a)) for a in (-PI / 2 + PI * i / 12 for i in range(13))] + [(x + r + r * cos(a), y + r + r * sin(a)) for a in (PI / 2 + PI * i / 12 for i in range(13))]


def sky(paper: Paper, *, colors: Sequence[str] = (DUSK, VEIL, HAZE, MAUVE, PINK), first: float = 396, last: float = 596, foot: float = 650, seed: int = 1, sun: Point | None = None) -> None:
    """Dusk in flat layers, each edge a bank of long clouds; the first colour down to ``first`` is where words go."""
    paper.rect(0, 0, 1280, foot, colors[0])
    q, n = random.Random(seed), len(colors) - 1
    edges = [first + (last - first) * (1 - (1 - i / max(1, n - 1)) ** 1.25) if n > 1 else first for i in range(n)]
    for y, color in zip(edges, colors[1:]):
        paper.rect(0, y, 1280, foot - y, color)
    for i, y in enumerate(edges):
        room = (edges[i + 1] if i + 1 < n else foot) - y
        u = -80.0
        while u < 1280:
            w, h = q.uniform(150, 420), min(room, 60) * q.uniform(0.5, 0.9)
            paper.fill(pill(u, y - h * 0.42, w, h), colors[i + 1])
            if q.random() < 0.7:
                paper.fill(pill(u + w + q.uniform(-60, 30), y - 1, q.uniform(90, 200), h * 0.42), colors[i])
            u += w + q.uniform(90, 330)
    if sun:
        paper.fill(_oval(*sun, 74), SUN)


def town(paper: Paper, foot: float, high: float = 90, *, color: str = "#7B4E84", lights: str | None = None, seed: int = 5, start: float = 0, end: float = 1280) -> None:
    """Roofs along the horizon, some windows lit."""
    q, x = random.Random(seed), start - 20
    while x < end:
        w, h = q.uniform(44, 92), high * q.uniform(0.42, 1.0)
        paper.rect(x, foot - h, w, h, color)
        if q.random() < 0.5:
            paper.fill([(x - 5, foot - h), (x + w + 5, foot - h), (x + w / 2, foot - h - w * 0.32)], color)
        elif q.random() < 0.6:
            paper.rect(x + w * 0.2, foot - h - 14, w * 0.3, 15, color)
        if lights:
            for u in range(int(w // 20)):
                for v in range(int((h - 14) // 24)):
                    if q.random() < 0.36:
                        paper.rect(x + 9 + u * 20, foot - h + 12 + v * 24, 7, 10, lights)
        x += w + q.choice((-3, -3, 10))


def trees(paper: Paper, foot: float, *, start: float = 0, end: float = 1280, tones: Sequence[str] = ("#8A5C91", "#7B4E84"), seed: int = 4) -> None:
    """A far line of round tree tops."""
    q, x = random.Random(seed), start
    while x < end:
        r = q.uniform(16, 30)
        paper.fill(_oval(x, foot - r * 0.5, r, r * 1.05, 30), q.choice(list(tones)))
        x += r * 1.15


def tree(paper: Paper, x: float, y: float, high: float, light: str = "#54306A", dark: str = DUSK) -> None:
    paper.rect(x - high * 0.035, y - high * 0.42, high * 0.07, high * 0.42, NIGHT)
    for u, v, r in ((0, 0.68, 0.30), (-0.17, 0.50, 0.22), (0.17, 0.50, 0.22)):
        paper.fill(_oval(x + u * high, y - v * high, r * high, sides=40), light)
    paper.fill(curve([(x + u * high, y - v * high) for u, v in ((0.02, 0.36), (0.16, 0.52), (0.14, 0.78), (0.26, 0.74), (0.37, 0.50), (0.20, 0.30))], 6), dark)


def tent(paper: Paper, x: float, foot: float, w: float, h: float, light: str = "#8A5C91", dark: str = "#7B4E84") -> None:
    """A far striped top with its flag, its left foot at x."""
    paper.fill([(x, foot), (x, foot - h * 0.42), (x + w / 2, foot - h), (x + w, foot - h * 0.42), (x + w, foot)], light)
    paper.fill([(x + w / 2, foot - h), (x + w * 0.62, foot - h * 0.42), (x + w * 0.62, foot), (x + w, foot), (x + w, foot - h * 0.42)], dark)
    paper.rect(x + w / 2 - 1.5, foot - h - 20, 3, 24, light)
    paper.fill([(x + w / 2, foot - h - 20), (x + w / 2 + 20, foot - h - 14), (x + w / 2, foot - h - 8)], light)


def booth(paper: Paper, x: float, y: float, k: float = 1.0, *, shade: str | None = "#563163", open_: bool = True) -> None:
    """The ticket booth, its left wall at x and its foot on y; 128 wide with the awning and 130 high."""
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    box = lambda u, v, w, h, color: paper.fill(put(_rect(u, v, w, h)), color)  # noqa: E731
    if shade:
        paper.fill(put(_oval(62, 1, 78, 5, 40)), shade)
    box(0, -82, 112, 82, "#F0D3BE")
    box(84, -82, 28, 82, SAND)
    box(0, -8, 112, 8, PLUM)
    for u in range(16, 84, 16):
        box(u, -32, 2, 24, SAND)
    box(14, -74, 60, 36, NIGHT)
    box(17, -71, 54, 33, LIT if open_ else "#54336A")
    if open_:
        _rider(paper, x + 44 * k, y - 38 * k, 1.7 * k, PLUM, skin="#C98768")
    box(8, -39, 72, 6, PLUM)
    box(8, -34, 72, 2, NIGHT)
    box(90, -58, 16, 58, "#A98392")
    paper.fill(put(_oval(94, -28, 1.8)), NIGHT)
    for i in range(8):
        a, b, c, d, color = -8 + i * 16, 8 + i * 16, 6 + i * 12.5, 18.5 + i * 12.5, CREAM if i % 2 else PLUM
        paper.fill(put([(c, -104), (d, -104), (b, -82), (a, -82)]), color)
        paper.fill(put([(a, -82), (b, -82)] + [((a + b) / 2 + 8 * cos(t), -80 + 7 * sin(t)) for t in (PI * j / 10 for j in range(11))]), mix(color, NIGHT, 0.16))
    box(4, -108, 104, 5, NIGHT)
    ticket(paper, x + 28 * k, y - 129 * k, 56 * k, 21 * k, LIT)


def lights(paper: Paper, a: Point, b: Point, *, sag: float = 26, count: int = 6, posts: float | None = None) -> None:
    """A string of bulbs from a to b, with posts down to ``posts`` if given."""
    way = [(a[0] + (b[0] - a[0]) * u / 24, a[1] + (b[1] - a[1]) * u / 24 + sag * (1 - (u / 12 - 1) ** 2)) for u in range(25)]
    paper.fill(_ribbon(way, 2), NIGHT)
    for i in range(count):
        s = (i + 0.5) / count
        px, py = a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s + sag * (1 - (2 * s - 1) ** 2)
        paper.rect(px - 1.5, py, 3, 4, NIGHT)
        paper.fill(_oval(px, py + 7.5, 4.4, 5, 18), LIT)
    if posts:
        for px, py in (a, b):
            paper.rect(px - 2.5, py - 3, 5, posts - py + 3, NIGHT)
            paper.fill(_oval(px, py - 5, 5), NIGHT)
            paper.rect(px - 7, posts - 5, 14, 5, NIGHT)


def deck(paper: Paper, x: float, y: float, w: float, high: float = 16.0, *, rail: bool = True) -> None:
    """A boarding deck from x, its foot on y, with a rail behind it."""
    if rail:
        n = max(1, round(w / 22))
        for i in range(n + 1):
            paper.rect(x + 3 + (w - 8.4) * i / n, y - high - 27, 2.4, 27, NIGHT)
        paper.rect(x + 1, y - high - 29, w - 2, 3.4, NIGHT)
        paper.rect(x + 3, y - high - 15, w - 6, 2, NIGHT)
    paper.rect(x, y - high, w, high, "#A98392")
    paper.rect(x, y - high, w, min(4.0, high / 3), SAND)
