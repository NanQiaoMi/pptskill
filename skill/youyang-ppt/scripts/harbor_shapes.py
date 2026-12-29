"""A container port: a pile is exactly as high as its number, one container is one, a ship calls at one port after another.

``container`` is the corrugated box everything else is built from. ``stacks`` compares numbers, ``yard`` counts, ``route``
puts the steps along the water with the ship at the one that matters. ``ship`` is seen from the side and ``prow`` from the
front, ``crane`` lets one box down, ``truck``, ``lighthouse``, ``parcels`` and ``sea`` make the rest. Everything is a flat
polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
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

SAND, SKY, SUN, CREAM, NAVY, STEEL, ACCENT = "#F8E6C8", "#F5D3A6", "#F9E3BD", "#F3E4C6", "#17384A", "#C8452C", "#AE3620"
RED, OCHRE, TEAL, BLUE, CLAY, KEEL, DARK = "#D8492E", "#E9A23B", "#2F7F86", "#3E5F8A", "#C96F4A", "#B23A24", "#14202B"
CARGO = (RED, OCHRE, TEAL, CREAM, BLUE, CLAY)
WATER = ("#4E9A9C", "#2F7F86", "#1F5F6B")
PAGE: Box = (0, 0, 1280, 720)


class HarborError(ValueError):
    """The port cannot be loaded like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _turn(shape: Sequence[Point], x: float, y: float, a: float) -> list[Point]:
    return [(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)) for u, v in shape]


# ---------------------------------------------------------------- containers


def container(paper: Print, x: float, y: float, w: float, h: float, color: str, *, turn: float = 0.0, box: Box = PAGE) -> None:
    """A box from the side: ribs, a light upper rail, a dark lower one, a post at either end; turned about its middle."""
    cx, cy = x + w / 2, y + h / 2
    put = lambda u, v, a, b, tone: crop(paper, [_turn(_rect(u - w / 2, v - h / 2, a, b), cx, cy, turn)], tone, box)  # noqa: E731
    rail, post = max(1.2, h * 0.10), max(1.2, w * 0.035)
    put(0, 0, w, h, color)
    ribs = max(3, min(9, round(w / max(9.0, h * 0.26))))
    for i in range(1, ribs):
        put(w * i / ribs - w * 0.014, rail * 1.5, w * 0.028, h - rail * 3, mix(color, DARK, 0.20))
    put(0, 0, w, rail, mix(color, "#FFFFFF", 0.22))
    put(0, h - rail, w, rail, mix(color, DARK, 0.34))
    for u in (0, w - post):
        put(u, 0, post, h, mix(color, DARK, 0.28))


# ---------------------------------------------------------------- water and what floats on it


def sea(paper: Print, level: float, *, colors: Sequence[str] = WATER, box: Box = PAGE, step: float = 31, rise: float = 7) -> None:
    x, y, w, h = box
    n = max(20, int(w / 8))
    for i, color in enumerate(colors):
        paper.fill([(x + w, y + h), (x, y + h), *((x + w * k / n, level + i * step + rise * sin((x + w * k / n) * 0.032 + 0.2 + i * 1.7)) for k in range(n + 1))], color)


def ship(paper: Print, x: float, y: float, k: float = 1.0, *, piles: Sequence[int] = (3, 3, 1, 2, 3, 4), hull: str = NAVY, tones: Sequence[str] = CARGO, box: Box = PAGE) -> None:
    """A container ship heading left, its bow at x and the water at y, 838 long at size 1; ``piles`` says how high each bay is."""
    if len(piles) != 6 or not all(0 <= n <= 4 for n in piles):
        raise HarborError("船上有 6 列，每列 0–4 箱")
    put = lambda shape, color: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], color, box)  # noqa: E731
    for i, n in enumerate(piles):
        for j in range(n):
            container(paper, x + (68 + i * 108) * k, y + (-102 - (j + 1) * 48) * k, 104 * k, 46 * k, tones[(i * 2 + j * 3 + 1) % len(tones)], box=box)
    put(_rect(720, -262, 86, 162), CREAM)
    put(_rect(712, -276, 102, 16), NAVY)
    for r in range(4):
        for c in range(3):
            put(_rect(730 + c * 24, -246 + r * 34, 15, 16), NAVY)
    put(_rect(752, -322, 26, 48), RED)
    put(_rect(752, -310, 26, 10), CREAM)
    put([(0, -124), (68, -102), (838, -102), (812, 18), (86, 18), (46, -32)], hull)
    put([(57, -18), (820, -18), (812, 18), (86, 18)], KEEL)
    put([(0, -124), (68, -102), (838, -102), (836, -92), (66, -92), (4, -114)], CREAM)
    for i in range(3):
        put(_oval(116 + i * 44, -64, 6, sides=14), "#5B7C8C")


def prow(paper: Print, x: float, y: float, k: float = 1.0, *, piles: Sequence[int] = (3, 4, 4, 4, 3), hull: str = NAVY, tones: Sequence[str] = CARGO, box: Box = PAGE) -> None:
    """The same ship coming straight on, its middle at x and the water at y, about 440 wide at size 1."""
    if not 1 <= len(piles) <= 7 or not all(0 <= n <= 5 for n in piles):
        raise HarborError("迎面看有 1–7 列，每列 0–5 箱")
    put = lambda shape, color: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], color, box)  # noqa: E731
    wide = 60.0
    put(_rect(-120, -470, 240, 200), CREAM)
    put(_rect(-176, -484, 352, 20), NAVY)
    for c in range(7):
        put(_rect(-104 + c * 31, -452, 22, 22), NAVY)
    put(_rect(-7, -548, 14, 66), RED)
    for i, n in enumerate(piles):
        for j in range(n):
            u, v, tone = (i - len(piles) / 2) * (wide + 4) + 2, -204 - (j + 1) * 54, tones[(i * 2 + j * 3) % len(tones)]
            put(_rect(u, v, wide, 51), tone)
            put(_rect(u, v, wide, 6), mix(tone, "#FFFFFF", 0.22))
            put(_rect(u, v + 45, wide, 6), mix(tone, DARK, 0.34))
            put(_rect(u + wide / 2 - 1.5, v + 6, 3, 39), mix(tone, DARK, 0.30))
            for q in (wide * 0.30, wide * 0.70):
                put(_rect(u + q - 1, v + 10, 2, 31), mix(tone, DARK, 0.18))
    put([(-222, -226), (0, -206), (222, -226), (206, -120), (120, -20), (44, 40), (-44, 40), (-120, -20), (-206, -120)], hull)
    put([(0, -206), (222, -226), (206, -120), (120, -20), (44, 40), (0, 40)], mix(hull, DARK, 0.38))
    put([(-112, -14), (0, -14), (0, 40), (-44, 40)], KEEL)
    put([(112, -14), (0, -14), (0, 40), (44, 40)], mix(KEEL, DARK, 0.28))
    put([(-222, -226), (0, -206), (222, -226), (221, -214), (0, -193), (-221, -214)], CREAM)
    for way in (-1, 1):
        put([(way * 128, -168), (way * 100, -162), (way * 104, -128), (way * 124, -134)], "#5B7C8C")


# ---------------------------------------------------------------- the quay


def crane(paper: Print, x: float, base: float, k: float = 1.0, *, reach: float = 570, trolley: float = 400, drop: float = 122, load: str | None = RED, color: str = STEEL, box: Box = PAGE) -> Box:
    """A quay crane: its front leg at x, the ground at ``base``, the boom reaching to the left. Returns the box it is holding."""
    if not 60 <= trolley <= reach:
        raise HarborError("小车要在吊臂上，离前腿 60 以上、不超过臂长")
    put = lambda shape, tone: crop(paper, [[(x + u * k, base + v * k) for u, v in shape]], tone, box)  # noqa: E731
    dim = mix(color, DARK, 0.30)
    for u in (0, 106):
        put(_rect(u, -500, 20, 500), color)
        put(_rect(u + 13, -500, 7, 500), dim)
    for v in (-320, -170):
        put(_rect(0, v, 126, 14), dim)
    for a, b in (((14, -318), (108, -168)), ((108, -318), (14, -168))):
        put(_ribbon([a, b], lambda _: 7), dim)
    put(_rect(-reach, -522, reach + 150, 24), color)
    put(_rect(-reach, -505, reach + 150, 7), dim)
    put(_rect(50, -610, 14, 90), color)
    for a in (-reach + 20, -reach * 0.5):
        put(_ribbon([(a, -522), (57, -606)], lambda _: 5), dim)
    put(_rect(-40, -554, 96, 32), NAVY)
    put(_rect(-30, -547, 40, 16), SUN)
    put(_rect(-trolley - 43, -498, 86, 18), NAVY)
    for u in (-trolley - 28, -trolley + 25):
        put(_rect(u, -480, 3.4, drop - 30), NAVY)
    put(_rect(-trolley - 68, -480 + drop - 30, 136, 10), NAVY)
    held = (x + (-trolley - 76) * k, base + (-480 + drop - 18) * k, 152 * k, 62 * k)
    if load:
        container(paper, *held, load, box=box)
    return held


def truck(paper: Print, x: float, y: float, k: float = 1.0, *, load: str | None = RED, cab: str = NAVY) -> None:
    """A lorry facing left, its front at x and its wheels on y, 262 long at size 1."""
    put = lambda shape, color: paper.fill([(x + u * k, y + v * k) for u, v in shape], color)  # noqa: E731
    put(_rect(40, -34, 222, 12), DARK)
    if load:
        container(paper, x + 78 * k, y - 112 * k, 184 * k, 76 * k, load)
    put([(0, -58), (10, -98), (66, -98), (66, -24), (0, -24)], cab)
    put([(9, -60), (16, -88), (42, -88), (42, -60)], "#BFD8D2")
    put(_rect(0, -34, 66, 10), mix(cab, DARK, 0.35))
    for u in (34, 176, 214, 246):
        put(_oval(u, -15, 15, sides=24), DARK)
        put(_oval(u, -15, 6, sides=16), "#9FB0B4")


def lighthouse(paper: Print, x: float, y: float, k: float = 1.0, *, beam: str | None = None, box: Box = PAGE) -> None:
    """A lighthouse, its middle at x and its foot on y, about 420 high at size 1; ``beam`` colours the light to the left."""
    put = lambda shape, color: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], color, box)  # noqa: E731
    if beam:
        put([(0, -372), (-1200, -560), (-1200, -250), (0, -350)], beam)
    half = lambda v: 34 + 26 * (v + 320) / 320  # noqa: E731
    put([(-34, -320), (34, -320), (60, 0), (-60, 0)], CREAM)
    for a, b in ((-256, -192), (-128, -64)):
        put([(-half(a), a), (half(a), a), (half(b), b), (-half(b), b)], RED)
    put([(10, -320), (34, -320), (60, 0), (22, 0)], mix(CREAM, DARK, 0.16))
    for a, b in ((-256, -192), (-128, -64)):
        put([(10 + 12 * (a + 320) / 320, a), (half(a), a), (half(b), b), (10 + 12 * (b + 320) / 320, b)], mix(RED, DARK, 0.20))
    put(_rect(-48, -332, 96, 14), NAVY)
    put(_rect(-26, -386, 52, 54), "#FFD98C")
    for u in (-26, -2, 22):
        put(_rect(u, -386, 4, 54), NAVY)
    put([(-36, -386), (36, -386), (0, -424)], RED)
    put(_rect(-12, -44, 24, 44), NAVY)


def parcels(paper: Print, box: Box, count: int, *, tones: Sequence[str] = ("#C9A06C", "#B98A55", "#D8B482"), seed: int = 4) -> None:
    """Loose cartons heaped on the ground: rows that get narrower, every carton its own size."""
    x, y, w, h = box
    q, left, row = random.Random(seed), count, 0
    across = max(1, math.ceil(math.sqrt(count * 1.7)))
    cell = min(w / across, h / max(1, math.ceil(count / across) + 0.6))
    while left > 0:
        n = min(left, max(1, across - row))
        start = x + (w - cell * n) / 2
        for i in range(n):
            a, b = cell * q.uniform(0.72, 0.94), cell * q.uniform(0.66, 0.90)
            cx, foot = start + cell * (i + 0.5) + q.uniform(-3, 3), y + h - row * cell * 0.90
            tone = tones[(i * 2 + row) % len(tones)]
            paper.rect(cx - a / 2, foot - b, a, b, tone)
            paper.rect(cx - a * 0.08, foot - b, a * 0.16, b, mix(tone, DARK, 0.18))
            paper.rect(cx - a / 2, foot - b * 0.10, a, b * 0.10, mix(tone, DARK, 0.26))
        left, row = left - n, row + 1


# ---------------------------------------------------------------- the numbers


def stacks(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Piles of containers, each exactly as high as its number; returns the middle of every top."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise HarborError("要 2–7 摞箱子，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.76, 190.0)
    if wide < 44:
        raise HarborError("地方太小，一摞箱子看不清；放大一些，或者少放几摞")
    if min(values) / max(values) * h < 12:
        raise HarborError("最矮的一摞太矮，看不出是箱子；换一种画法")
    spots, each = [], max(26.0, min(48.0, wide * 0.32))
    for i, v in enumerate(values, 1):
        high, mid = h * v / max(values), x + step * (i - 0.5)
        n = max(1, round(high / each))
        for j in range(n):
            tone = (RED, OCHRE)[j % 2] if i == focus else (TEAL, BLUE, "#5E8F8A")[(j + i) % 3]
            container(paper, mid - wide / 2, y + h - (j + 1) * high / n, wide, high / n, tone)
        spots.append((mid, y + h - high))
    return spots


def places(count: int, box: Box, *, across: int = 0) -> list[Box]:
    if not 1 <= count <= 100:
        raise HarborError("箱子最多 100 个，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 1.9)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    wide = min(w / across, h / rows * 1.9)
    high = wide / 1.9
    if wide < 34:
        raise HarborError("地方太小，一个箱子看不清；放大一些，或者少放几个")
    left, top, gap = x + (w - wide * across) / 2, y + (h - high * rows) / 2, wide * 0.055
    return [(left + wide * (i % across) + gap / 2, top + high * (i // across) + gap / 2, wide - gap, high - gap) for i in range(count)]


def yard(paper: Print, count: int, here: int, box: Box, *, across: int = 0, ground: str = SAND, tones: Sequence[str] = CARGO) -> list[Box]:
    """One container is one, from the top left; of those that have not come only the marked place is left."""
    if not 0 <= here <= count:
        raise HarborError("到了的不能比总数多")
    spots, layers = places(count, box, across=across), {}
    for i, (x, y, w, h) in enumerate(spots):
        if i >= here:
            line = max(1.6, h * 0.06)
            layers.setdefault((0, mix(ground, NAVY, 0.30)), []).append(_rect(x, y, w, h))
            layers.setdefault((1, mix(ground, "#FFFFFF", 0.20)), []).append(_rect(x + line, y + line, w - 2 * line, h - 2 * line))
            continue
        one = Print()
        container(one, x, y, w, h, tones[(i * 2 + i // 5 * 3 + i // 7) % len(tones)])
        for n, (color, shapes) in enumerate(one.layers):
            layers.setdefault((n, color), []).extend(shapes)
    for (_, color), shapes in sorted(layers.items(), key=lambda entry: entry[0]):  # places never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def adrift(paper: Print, count: int, box: Box, wide: float, *, across: int = 0, tones: Sequence[str] = (RED, CLAY), seed: int = 3) -> list[Point]:
    """Containers thrown about, one for one, none touching."""
    x, y, w, h = box
    across = across or max(1, round(math.sqrt(count * w / h / 1.9)))
    rows, high = math.ceil(count / across), wide / 2.1
    reach = math.hypot(wide, high) / 2
    if w / across < wide * 1.16 or h / rows < high * 1.9:
        raise HarborError("散着的箱子会碰到一起；放大一些，或者画小一点")
    q, out = random.Random(seed), []
    for i in range(count):
        cx, cy = x + w / across * (i % across + 0.5), y + h / rows * (i // across + 0.5)
        turn = q.choice((-1, 1)) * q.uniform(0.10, 0.34)
        cy += q.uniform(-1, 1) * max(0.0, h / rows / 2 - reach * 0.86)
        container(paper, cx - wide / 2, cy - high / 2, wide, high, tones[i % len(tones)], turn=turn)
        out.append((cx, cy))
    return out


def route(paper: Print, stops: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The steps along the water: a buoy for each and the ship at the one that matters (the first if none does)."""
    if not 2 <= stops <= 6:
        raise HarborError("航线上放 2–6 站")
    x, y, w, h = box
    step = w / stops
    if h < 150 or step < 110:
        raise HarborError("地方太小，航线看不清；放大一些，或者少放几站")
    level = y + h - 40
    k = min(step * 0.86 / 838, (h - 60) / 330)
    at = focus or 1
    mid = lambda i: x + step * (i - 0.5)  # noqa: E731
    ship(paper, mid(at) - 419 * k, level + 2, k, box=(x, y, w, h))
    sea(paper, level, colors=WATER[:2], box=(x, y, w, h), step=18, rise=3.4)
    out = []
    for i in range(1, stops + 1):
        px, tone = mid(i), RED if i == at else OCHRE
        if i != at:
            paper.fill([(px - 7, level - 46), (px + 7, level - 46), (px + 17, level + 2), (px - 17, level + 2)], tone)
            paper.rect(px - 11.5, level - 26, 23, 10, CREAM)
            paper.fill(_oval(px, level - 52, 8, sides=20), NAVY)
        paper.fill(_oval(px, level + 21, 8, sides=20), CREAM if i != at else SUN)
        out.append((px, level))
    return out
