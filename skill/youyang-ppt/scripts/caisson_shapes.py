"""A painted caisson: a well in the ceiling that closes in, square within square, until one flower is left.

A square turned by 45 degrees that touches the sides of the one around it covers exactly half of it. So a well can
carry numbers: ``nested`` makes every square as large as its number. All pigments are flat; ornament lies in bands.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin, ROOT = math.pi, math.cos, math.sin, math.sqrt(2)

WALL, CREAM, EARTH, FADED, INK = "#E9D6B4", "#F1E4C8", "#D6B182", "#DFC79D", "#33201B"
BLUE, NIGHT, GREEN, DEEP, RED, BROWN, ROSE = "#2B6A8C", "#1C4660", "#5BA287", "#2F6E5C", "#A33D2A", "#8E5A2C", "#C9694F"
FIELDS = (BLUE, RED, DEEP, BROWN, NIGHT)
# outer petals: under, over; middle petals: under, over; inner petals
FLOWERS = ((DEEP, GREEN, INK, RED, EARTH), (NIGHT, BLUE, INK, DEEP, EARTH), (RED, ROSE, INK, BLUE, EARTH))


class CaissonError(ValueError):
    """The ceiling cannot be built like this; the message says what to change."""


# ---------------------------------------------------------------- cutting


def _oval(x: float, y: float, r: float, sides: int = 0) -> list[Point]:
    sides = sides or max(10, min(64, int(r * 0.7) + 12))
    return [(x + r * cos(2 * PI * i / sides), y + r * sin(2 * PI * i / sides)) for i in range(sides)]


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _petal(x: float, y: float, turn: float, long: float, wide: float, bend: float = 0.0, steps: int = 8) -> list[Point]:
    out = []
    for side in (1, -1):
        edge = []
        for i in range(steps + 1):
            u = i / steps
            h = wide * sin(PI * u**0.72) ** 0.85 / 2
            edge.append((x + long * u * cos(turn + bend * u) - side * h * sin(turn), y + long * u * sin(turn + bend * u) + side * h * cos(turn)))
        out += edge if side > 0 else edge[::-1][1:-1]
    return out


class Well:
    """A place on the ceiling: shapes are given around (0, 0) and turned by ``turn`` (radians)."""

    def __init__(self, paper: Print, x: float, y: float) -> None:
        self.paper, self.x, self.y = paper, x, y

    def add(self, color: str, shapes: Sequence[Sequence[Point]], turn: float = 0.0, rank: int = 0) -> None:
        c, s = cos(turn), sin(turn)
        for shape in shapes:
            self.paper.fill([(self.x + a * c - b * s, self.y + a * s + b * c) for a, b in shape], color, rank)

    def round(self, color: str, shapes: Sequence[Sequence[Point]], turn: float = 0.0, skip: Sequence[int] = (), rank: int = 0) -> None:
        """The same on all four sides; 0 is the upper one."""
        for i in range(4):
            if i not in skip:
                self.add(color, shapes, turn + PI / 2 * i, rank)

    def square(self, half: float, color: str, turn: float = 0.0, line: float = 0.0) -> None:
        if line:
            self.add(INK, [_rect(-half, -half, 2 * half, 2 * half)], turn)
        self.add(color, [_rect(line - half, line - half, 2 * (half - line), 2 * (half - line))], turn)

    def beads(self, half: float, count: int, r: float, color: str, turn: float = 0.0) -> None:
        self.round(color, [_oval(-half + 2 * half * (i + 0.5) / count, -half, r) for i in range(count)], turn)

    def scroll(self, half: float, wide: float, count: int, color: str, turn: float = 0.0) -> None:
        """A creeper along all four sides, a leaf curled into every bend."""
        step = 2 * half / count
        line = [(-half + 2 * half * i / (count * 12), -half + wide * 0.24 * sin(PI * i / 12)) for i in range(count * 12 + 1)]
        shapes = [[(x, y - wide * 0.0375) for x, y in line] + [(x, y + wide * 0.0375) for x, y in reversed(line)]]
        for i in range(count):
            x, side = -half + step * (i + 0.5), 1 if i % 2 else -1
            shapes += [_petal(x - step * 0.12, -half + side * wide * 0.18, -side * PI / 2 + a, wide * long * 1.15, wide * 0.21, 0.3 * side, 6) for a, long in ((-0.9, 0.40), (-0.1, 0.46), (0.75, 0.40))]
        self.round(color, shapes, turn)

    def drape(self, half: float, deep: float, count: int, color: str, *, end: float = 0.0, turn: float = 0.0) -> None:
        """Pointed hangings from all four sides."""
        reach = half - end
        step = 2 * reach / count
        self.round(color, [[(-reach + step * i, -half), (-reach + step * (i + 1), -half), (-reach + step * (i + 0.5), -half + deep)] for i in range(count)], turn)

    def corners(self, far: float, r: float, under: str, over: str, turn: float = 0.0, skip: Sequence[int] = ()) -> None:
        """Half a lotus in every corner, opening towards the middle; 0 is the upper left one."""
        for rank, size, color in ((1, r, under), (2, r * 0.82, over)):
            self.round(color, [_petal(-far + r * 0.10 * cos(PI / 4 + k * 0.52), -far + r * 0.10 * sin(PI / 4 + k * 0.52), PI / 4 + k * 0.52, size, size * 0.34) for k in (-1.5, -0.75, 0, 0.75, 1.5)], turn, skip, rank)
        self.round(EARTH, [_oval(-far, -far, r * 0.24)], turn, skip, 3)
        self.round(RED, [_oval(-far, -far, r * 0.12)], turn, skip, 4)

    def stars(self, spots: Sequence[Point], r: float, color: str = CREAM, heart: str = RED) -> None:
        self.add(color, [_petal(x, y, PI / 2 * k, r, r * 0.47, 0, 6) for x, y in spots for k in range(4)])
        self.add(heart, [_oval(x, y, r * 0.22) for x, y in spots])


def flower(paper: Print, spots: Sequence[Point], r: float, tone: int = 0, *, stage: int = 3) -> None:
    """A lotus of three rings of petals at every spot, all in one set of shapes.

    ``stage`` is how far the painter has come: 1 lines, 2 flat colours, 3 petals drawn.
    """
    if r <= 0 or not 0 <= tone < len(FLOWERS) or stage not in (1, 2, 3):
        raise CaissonError("花的半径要大于 0，配色 0–2，步骤 1–3")
    a, b, c, d, e = FLOWERS[tone]
    if stage == 1:
        a, b, c, d, e = INK, CREAM, INK, CREAM, CREAM
    turns = [2 * PI * i / 48 for i in range(48)]

    def ring(color: str, count: int, near: float, long: float, wide: float, half: bool) -> None:
        gap = 48 // count
        for x, y in spots:
            for t in turns[gap // 2 if half else 0 :: gap]:
                paper.fill(_petal(x + near * r * cos(t), y + near * r * sin(t), t, long * r, wide * r, 0, 9 if r > 60 else 5), color)

    def disc(color: str, size: float) -> None:
        for x, y in spots:
            paper.fill(_oval(x, y, size * r), color)

    disc(INK, 1.0)
    disc(CREAM, 0.96)
    inner = 0.86 if stage == 1 else 0.80
    for color, over, count, near, long, wide, half in ((a, b, 16, 0.45, 0.48, 0.19, True), (c, d, 12, 0.24, 0.54, 0.23, False), (INK, e, 8, 0.11, 0.40, 0.23, True)):
        ring(over if stage == 2 else color, count, near, long, wide, half)
        if stage != 2:
            ring(over, count, near + long * 0.05, long * inner, wide * (0.72 if stage == 1 else 0.62), half)
    disc(INK, 0.21)
    disc(b, 0.175)
    if stage == 3:
        for x, y in spots:
            for i in range(7):
                t = 2 * PI * i / 6
                paper.fill(_oval(x + (0.10 * r * cos(t) if i < 6 else 0), y + (0.10 * r * sin(t) if i < 6 else 0), 0.028 * r, 8), CREAM)


def worn(paper: Print, box: Box, count: int = 40, seed: int = 12, color: str = FADED) -> None:
    """Where the pigment has come off after all these years."""
    q = random.Random(seed)
    for _ in range(count):
        x, y = q.uniform(box[0], box[0] + box[2]), q.uniform(box[1], box[1] + box[3])
        r, sides = q.uniform(2, 6) * (1.7 if q.random() < 0.1 else 1), q.randint(5, 8)
        paper.fill([(x + r * q.uniform(0.5, 1.3) * cos(2 * PI * j / sides), y + r * q.uniform(0.4, 1) * sin(2 * PI * j / sides)) for j in range(sides)], color)


# ---------------------------------------------------------------- measured ceilings


def nested(paper: Print, values: Sequence[float], x: float, y: float, half: float, *, blossom: bool = True, bare: bool = True) -> list[tuple[float, float, Point]]:
    """Square within square, each as large (in area) as its number.

    A square of half the one around it or less is turned and touches its sides; a larger one stays straight. Gives
    half the side, the turn, and a free place in the upper corner of every square but the last (``bare`` keeps it free).
    """
    if not 2 <= len(values) <= 6 or min(values) <= 0 or any(b >= a for a, b in zip(values, values[1:])):
        raise CaissonError("要 2–6 个数，从大到小，一个比一个小")
    halves, turns = [half], [0.0]
    for a, b in zip(values, values[1:]):
        h = halves[-1] * math.sqrt(b / a)
        halves.append(h)
        turns.append((turns[-1] + PI / 4) % (PI / 2) if b / a <= 0.5 * (1 + 1e-9) else turns[-1])
    if halves[-1] < 14:
        raise CaissonError("最里面的方太小，看不清；去掉最小的数，或者把图放大")
    if any(a - b < 7 for (a, b), s, t in zip(zip(halves, halves[1:]), turns, turns[1:]) if s == t):
        raise CaissonError("有两个数太接近，中间夹不住一层；合并掉一个")
    well, out, with_beads, with_lotus = Well(paper, x, y), [], [], []
    for i, (h, turn) in enumerate(zip(halves, turns)):
        last = i == len(halves) - 1
        line = max(2.0, h * 0.018 + 1)
        well.square(h, CREAM if last else FIELDS[i], turn, line)
    for i, (h, turn) in enumerate(zip(halves[:-1], turns)):  # the ornament keeps to its own band, so it can wait
        line = max(2.0, h * 0.018 + 1)
        turned = turns[i + 1] != turn
        room = h - halves[i + 1]
        if turned or room > 26:
            r = max(2.0, min(4.2, h * 0.0135))
            with_beads.append((h - line - 2 * r - 1, max(8, round(h / 13)), r, EARTH if FIELDS[i] == RED else CREAM, turn))
        far = 0.86 if not turn else 0.80
        if turned:
            under, over = (EARTH, INK) if FIELDS[i] == BROWN else (CREAM, {BLUE: GREEN, RED: BLUE, DEEP: RED}.get(FIELDS[i], EARTH))
            with_lotus.append((h * far, h * (0.36 if not turn else 0.34), under, over, turn, (0,) if bare else ()))
        d = -h * 0.71 if turned else -(h + halves[i + 1]) / 2
        px, py = (d, d) if turned else (0.0, d)
        out.append((h, turn, (x + px * cos(turn) - py * sin(turn), y + px * sin(turn) + py * cos(turn))))
    with paper.apart():
        for band in with_beads:
            well.beads(*band)
        for corner in with_lotus:
            well.corners(*corner)
    if blossom:
        flower(paper, [(x, y)], halves[-1] * 0.9)
    return [*out, (halves[-1], turns[-1], (x, y))]


def coffers(paper: Print, count: int, done: int, box: Box, columns: int, *, fallen: bool = False) -> list[Point]:
    """A flat ceiling of ``count`` square panels: one panel is one. Those not done are bare (``fallen``: the hole is dark)."""
    x, y, w, h = box
    rows = math.ceil(count / columns)
    cell = min(w / columns, h / rows)
    if not 0 <= done <= count or cell < 20:
        raise CaissonError("格子太小或个数不对；一格至少 20px，做好的不能比总数多")
    left, top = x + (w - cell * columns) / 2, y + (h - cell * rows) / 2
    spots = [(left + cell * (i % columns + 0.5), top + cell * (i // columns + 0.5)) for i in range(count)]
    half = cell / 2
    for a, b in spots:
        paper.fill(_rect(a - half, b - half, cell, cell), INK)
    line, frame = max(1.2, cell * 0.025), max(3.0, cell * 0.10)
    for a, b in spots:
        paper.fill(_rect(a - half + line, b - half + line, cell - 2 * line, cell - 2 * line), EARTH)
    for tone, color in enumerate((BLUE, RED, DEEP)):
        for i, (a, b) in enumerate(spots[:done]):
            if (i % columns + i // columns) % 3 == tone:
                paper.fill(_rect(a - half + frame, b - half + frame, cell - 2 * frame, cell - 2 * frame), color)
    for a, b in spots[done:]:
        paper.fill(_rect(a - half + frame, b - half + frame, cell - 2 * frame, cell - 2 * frame), INK if fallen else WALL)
    if cell >= 60:
        if done:
            flower(paper, spots[:done], (half - frame) * 0.86)
    else:
        Well(paper, 0, 0).stars(spots[:done], (half - frame) * 0.8)
    return spots


def bloom(paper: Print, count: int, done: int, x: float, y: float, r: float) -> None:
    """One great flower with a petal for each thing; those not done have no colour yet."""
    if not 3 <= count <= 24 or not 0 <= done <= count:
        raise CaissonError("花瓣要 3–24 片，上色的不能比总数多")
    well = Well(paper, x, y)
    wide = min(0.40, 2 * 0.54 * math.tan(PI / count) * 0.96) * r
    turns = [-PI / 2 + 2 * PI * i / count for i in range(count)]
    petal = lambda t, near, long, w: _petal(near * r * cos(t), near * r * sin(t), t, long * r, w, 0, 14)  # noqa: E731
    well.add(INK, [petal(t, 0.24, 0.76, wide) for t in turns])
    well.add(RED, [petal(t, 0.275, 0.695, wide * 0.86) for t in turns[:done]])
    well.add(WALL, [petal(t, 0.275, 0.695, wide * 0.86) for t in turns[done:]])
    well.add(EARTH, [petal(t, 0.30, 0.44, wide * 0.42) for t in turns[:done]])
    flower(paper, [(x, y)], r * 0.36)
