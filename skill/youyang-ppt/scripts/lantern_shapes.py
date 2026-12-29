"""An old street at night: one lantern is one, a string of them hangs exactly as long as its number, unlit ones stay dark.

``lamp`` is the round red lantern with its ribs, gold caps and tassel, lit or out; ``palace``, ``melon`` and ``lotus`` are
its neighbours. ``strings`` compares numbers by how far the lanterns hang, ``wall`` counts them, ``rope`` puts the steps on
one sagging line. ``street`` builds the houses, ``water`` lays the reflections. Light is only a few flat rings of a warmer
colour, so nothing needs a gradient, a filter or a clip path.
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

NIGHT, HAZE, MOON, WALL, ROOF, RIVER, BANK = "#1B2147", "#232A58", "#2E3266", "#262C5C", "#121736", "#141A3C", "#3A3F74"
CREAM, GOLD, RED, FIRE, WARM, ROPE, WINDOW = "#FBE7C0", "#F5B84C", "#D8412B", "#FFC65A", "#F3B54A", "#7A4630", "#F0A94A"
OUT, WINE = "#4A4C7C", "#3A0F1E"
PAGE: Box = (0, 0, 1280, 720)


class LanternError(ValueError):
    """The lanterns cannot be hung like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- lanterns


def _tones(lit: bool, color: str) -> tuple[str, str, str]:
    """Body, trimmings and ribs."""
    return (color, WARM, mix(color, WINE, 0.42)) if lit else (OUT, mix(OUT, CREAM, 0.22), mix(OUT, ROOF, 0.45))


def lamp(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True, color: str = RED, tassel: bool = True, box: Box = PAGE) -> None:
    """A round lantern, its middle at (x, y), 176 wide and 144 high with its caps at size 1; the tassel hangs 50 more."""
    body, trim, rib = _tones(lit, color)
    put = lambda shape, tone: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], tone, box)  # noqa: E731
    fine = 56 if k > 0.45 else 30
    put(_rect(-30, -72, 60, 14), trim)
    put(_rect(-30, 58, 60, 14), trim)
    put(_oval(0, 0, 88, 62, fine), mix(body, WINE if lit else ROOF, 0.22))
    for share, warm in ((0.90, 0.0), (0.66, 0.22), (0.40, 0.46), (0.15, 0.70)) if k > 0.30 else ((0.90, 0.0), (0.52, 0.36)):
        put(_oval(0, 0, 88 * share, 62, fine), mix(body, FIRE, warm) if lit else mix(body, CREAM, warm * 0.10))
    if k > 0.30:
        for share in (0.90, 0.66, 0.40):
            ring = _oval(0, 0, 88 * share, 61, fine)
            put(_ribbon([*ring, ring[0]], lambda _: 1.8 + 0.5 / k), rib)
    if tassel:
        for i in range(7 if k > 0.45 else 3):
            u = (-24 + i * 8) if k > 0.45 else (-16 + i * 16)
            wide = 3.4 if k > 0.45 else 7.0
            put(_rect(u - wide / 2, 72, wide, 44 + 6 * (i % 2)), color if lit and i % 2 else mix(body, WINE if lit else ROOF, 0.25))


def palace(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True, box: Box = PAGE) -> None:
    """A six-sided palace lantern, seen square on, as large as ``lamp``."""
    body, trim, rib = _tones(lit, RED)
    put = lambda shape, tone: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], tone, box)  # noqa: E731
    paper_tone = mix(FIRE, CREAM, 0.45) if lit else mix(OUT, CREAM, 0.10)
    put([(-92, -54), (-70, -72), (70, -72), (92, -54), (70, -48), (-70, -48)], body)
    put([(-66, -48), (66, -48), (58, 54), (-58, 54)], mix(paper_tone, body, 0.30))
    put([(-30, -48), (30, -48), (27, 54), (-27, 54)], paper_tone)
    for a, b in (((-66, -48), (-58, 54)), ((-30, -48), (-27, 54)), ((30, -48), (27, 54)), ((66, -48), (58, 54))):
        put(_ribbon([a, b], lambda _: 7), rib)
    put(_oval(0, 2, 15, 15, 24), body)
    for i in range(6):
        put(_oval(14 * cos(PI / 3 * i), 2 + 14 * sin(PI / 3 * i), 8, 8, 16), body)
    put(_oval(0, 2, 6, 6, 16), trim)
    put([(-66, 54), (66, 54), (56, 70), (-56, 70)], body)
    for u in (-82, 82):
        put(_rect(u - 2, -54, 4, 78), trim)
        put(_oval(u, 28, 7, 9, 16), body)
    for i in range(5):
        put(_rect(-18 + i * 9 - 1.7, 70, 3.4, 44 + 6 * (i % 2)), body)


def melon(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True, box: Box = PAGE) -> None:
    """A tall lantern, narrower than ``lamp``, in gold paper."""
    body, trim, rib = _tones(lit, "#E9862F")
    put = lambda shape, tone: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], tone, box)  # noqa: E731
    put(_rect(-26, -76, 52, 12), RED if lit else trim)
    put(_rect(-26, 62, 52, 12), RED if lit else trim)
    for share, warm in ((1.0, 0.0), (0.74, 0.30), (0.44, 0.60)):
        put([(u * share, v) for u, v in curve([(0, -66), (46, -54), (58, 0), (46, 54), (0, 64), (-46, 54), (-58, 0), (-46, -54)], 7)], mix(body, FIRE, warm) if lit else mix(body, CREAM, warm * 0.12))
    for v in (-36, -12, 12, 36):
        wide = 57 - abs(v) * 0.16
        put(_rect(-wide, v - 1.3, wide * 2, 2.6), rib)
    for i in range(3):
        put(_rect(-12 + i * 12 - 1.8, 74, 3.6, 42 + 8 * (i % 2)), RED if lit else rib)


def lotus(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True, box: Box = PAGE) -> None:
    """A lotus lantern: petals round a small flame, as wide as ``lamp``; it hangs, or floats with its middle on the water."""
    body = "#E8788A" if lit else OUT
    put = lambda shape, tone: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], tone, box)  # noqa: E731

    def petal(a: float, long: float, wide: float, tone: str) -> None:
        shape = curve([(0, 44), (wide, 10), (wide * 0.72, -long * 0.62), (0, -long), (-wide * 0.72, -long * 0.62), (-wide, 10)], 6)
        put([(u * cos(a) - (v - 44) * sin(a), 44 + u * sin(a) + (v - 44) * cos(a)) for u, v in shape], tone)

    for a in (-1.12, 1.12):
        petal(a, 62, 22, mix(body, WINE if lit else ROOF, 0.30))
    for a in (-0.74, 0.74):
        petal(a, 66, 25, mix(body, WINE if lit else ROOF, 0.10))
    for a in (-0.36, 0.36):
        petal(a, 68, 26, body)
    petal(0.0, 70, 26, mix(body, CREAM, 0.40 if lit else 0.10))
    if lit:
        put(curve([(0, -30), (12, -4), (8, 14), (0, 20), (-8, 14), (-12, -4)], 6), FIRE)
    put([(-58, 40), (58, 40), (40, 58), (-40, 58)], "#4E8A6C" if lit else mix(OUT, ROOF, 0.4))


def cord(paper: Print, points: Sequence[Point], *, wide: float = 3.0, color: str = ROPE) -> None:
    paper.fill(_ribbon(curve(list(points), 12, False) if len(points) > 2 else list(points), lambda _: wide), color)


# ---------------------------------------------------------------- the street


def moon(paper: Print, x: float, y: float, r: float) -> None:
    for share, tone in ((1.0, HAZE), (0.66, MOON)):
        crop(paper, [_oval(x, y, r * share, sides=80)], tone)


def house(paper: Print, x: float, top: float, w: float, foot: float, *, windows: float = 0.66, wall: str = WALL, roof: str = ROOF, glow: str = WINDOW, seed: int = 3, box: Box = PAGE) -> None:
    """One old house with turned-up eaves; ``windows`` is the share of them that is lit."""
    put = lambda shape, tone: crop(paper, [shape], tone, box)  # noqa: E731
    put(_rect(x, top, w, foot - top), wall)
    put([(x - 16, top), (x + w + 16, top), (x + w - 14, top - 34), (x + 14, top - 34)], roof)
    put(curve([(x - 30, top - 10), (x - 8, top + 2), (x + 20, top - 8), (x + 20, top + 6), (x - 10, top + 10)], 5), roof)
    put(curve([(x + w + 30, top - 10), (x + w + 8, top + 2), (x + w - 20, top - 8), (x + w - 20, top + 6), (x + w + 10, top + 10)], 5), roof)
    q, n = random.Random(seed + int(x)), max(1, int(w // 54))
    for r in range(int((foot - 12 - top) // 72)):
        for i in range(n):
            if q.random() < windows:
                u, v = x + w * (i + 0.5) / n - 15, top + 22 + r * 72
                put(_rect(u, v, 30, 38), glow)
                put(_rect(u + 14, v, 2.6, 38), roof)
                put(_rect(u, v + 17, 30, 2.6), roof)


HOUSES = ((0, 120, 108), (132, 96, 136), (240, 130, 90), (384, 104, 120), (500, 130, 156), (642, 100, 114), (756, 140, 142), (908, 104, 98), (1024, 126, 150), (1162, 130, 120))


def street(paper: Print, foot: float, *, windows: float = 0.66, wall: str = WALL, roof: str = ROOF, glow: str = WINDOW, tall: float = 1.0, box: Box = PAGE) -> None:
    """A row of ten houses standing on ``foot``."""
    for x, w, high in HOUSES:
        if x + w + 30 > box[0] and x - 30 < box[0] + box[2]:
            house(paper, x, foot - high * tall, w, foot, windows=windows, wall=wall, roof=roof, glow=glow, box=box)


def water(paper: Print, level: float, lights: Sequence[tuple[float, float]] = (), *, seed: int = 3, box: Box = PAGE) -> None:
    """The river below ``level`` with a broken streak under each light, given as its x and its size."""
    x, y, w, h = box
    paper.rect(x, level, w, y + h - level, RIVER)
    paper.rect(x, level - 4, w, 8, BANK)
    q = random.Random(seed)
    for i in range(int(w * (y + h - level) / 8000)):
        wide = q.uniform(22, 60)
        paper.rect(x + q.uniform(8, w - wide - 8), level + q.uniform(16, y + h - level - 12), wide, 3, "#2B3166")
    for lx, k in lights:
        for j in range(int(min(7, (y + h - level - 18) // 19))):
            wide = (96 - j * 9) * k * (1 if j % 2 == 0 else 0.66)
            crop(paper, [_rect(lx - wide / 2 + (j % 3 - 1) * 7, level + 18 + j * 19, wide, 7)], mix("#E8683A", RIVER, 0.18 + j * 0.10), box)


# ---------------------------------------------------------------- the numbers


def strings(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """From one beam hangs a string of lanterns for every number, exactly as long as it; returns the middle of every lower end."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise LanternError("要 2–7 串灯笼，数都要大于 0")
    x, y, w, h = box
    step, beam = w / len(values), 14.0
    k = min(step * 0.46 / 176, 0.56)
    room, each = h - beam, 124 * k
    if k < 0.17 or room < each * 1.6:
        raise LanternError("地方太小，灯笼看不清；放大一些，或者少挂几串")
    if room * min(values) / max(values) < each:
        raise LanternError("最短的一串挂不下一盏灯；换一种画法")
    paper.rect(x, y, w, beam, "#5B3A3A")
    paper.rect(x, y + beam - 4, w, 4, WINE)
    out = []
    for i, v in enumerate(values, 1):
        mid, long = x + step * (i - 0.5), room * v / max(values)
        n = max(1, int((long - 12 * k) / each))
        paper.rect(mid - 1.5, y + beam, 3, long - each, ROPE)
        for j in range(n):
            lamp(paper, mid, y + beam + long - each / 2 - 5 * k - (long - 12 * k - each) / max(1, n - 1) * j, k * 0.84, lit=focus is None or i == focus, tassel=False)
        out.append((mid, y + beam + long))
    return out


def places(count: int, box: Box, *, across: int = 0) -> tuple[list[Point], float]:
    if not 1 <= count <= 100:
        raise LanternError("灯笼最多 100 盏，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 1.02)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    wide, high = w / across, h / rows
    k = min(wide * 0.86 / 176, high * 0.86 / 194)
    if k < 0.14:
        raise LanternError("地方太小，一盏灯看不清；放大一些，或者少放几盏")
    return [(x + wide * (i % across + 0.5), y + high * (i // across + 0.5) - 25 * k) for i in range(count)], k


def wall(paper: Print, count: int, lit: int, box: Box, *, across: int = 0) -> list[Point]:
    """One lantern is one, from the top left; the first ``lit`` are burning, the others are dark."""
    if not 0 <= lit <= count:
        raise LanternError("亮着的不能比总数多")
    spots, k = places(count, box, across=across)
    layers: dict[tuple[int, str], list] = {}
    for i, (x, y) in enumerate(spots):
        one = Print()
        lamp(one, x, y, k, lit=i < lit)
        for n, (color, shapes) in enumerate(one.layers):
            layers.setdefault((n, color), []).extend(shapes)
    for (_, color), shapes in sorted(layers.items(), key=lambda entry: entry[0]):  # lanterns never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def rope(paper: Print, count: int, box: Box, *, focus: int | None = None, kinds: Sequence[str] = ("lamp",)) -> list[Point]:
    """One sagging line with a lantern for every step, those up to ``focus`` lit; returns the middle of each lantern."""
    if not 2 <= count <= 6:
        raise LanternError("一根绳上挂 2–6 盏")
    x, y, w, h = box
    step = w / count
    k = min(step * 0.72 / 176, h * 0.62 / 194, 1.1)
    if k < 0.30:
        raise LanternError("地方太小，灯笼看不清；放大一些，或者少挂几盏")
    sag = min(h * 0.20, h - 210 * k - 8)
    line = lambda u: y + 4 + sag * (1 - ((u - x - w / 2) / (w / 2)) ** 2)  # noqa: E731
    cord(paper, [(x + w * i / 24, line(x + w * i / 24)) for i in range(25)], wide=4)
    out = []
    draw = {"lamp": lamp, "palace": palace, "melon": melon, "lotus": lotus}
    for i in range(count):
        mid = x + step * (i + 0.5)
        at = line(mid) + 88 * k
        paper.rect(mid - 1.5, line(mid), 3, 20 * k, ROPE)
        draw[kinds[i % len(kinds)]](paper, mid, at, k, lit=focus is None or i < focus)
        out.append((mid, at))
    return out
