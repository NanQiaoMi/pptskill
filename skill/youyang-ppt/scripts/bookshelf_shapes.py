"""Books on their shelves: one book is one, a spine stands as high or lies as thick as its number.

``book`` stands a spine up, ``flat`` lays one down; both get their cloth, their gold lines and a title in bars from a
seed, so no two rows look alike and the same row always looks the same. ``spines`` compares heights, ``pile`` adds up
thicknesses, ``rack`` counts books on shelves and leaves a dark gap, or a book still in its wrapper, for every one that
is missing. Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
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

PAPER, PAGE_LIGHT, INK, RED, WALL, RECESS, GAP = "#F3E8D0", "#FBF4E4", "#22382F", "#B23A26", "#2E4A40", "#22382F", "#13211B"
WOOD, WOOD_LIGHT, WOOD_DARK, GILT, SEPIA, CREAM = "#B9804C", "#D6A06A", "#7D4E2B", "#F1D79B", "#6A4A2A", "#F0E3C4"
CLOTH = ("#C9462E", "#E3A33B", "#F0E3C4", "#2F6F73", "#1F3A56", "#8C2F39", "#D98E73", "#6E8B5B", "#E9C9A8", "#4A3A5E")
WRAP, WRAP_DARK, LEAF, LEAF_DARK, CLAY = "#DCCBA6", "#BFA97C", "#7FA36A", "#547A49", "#D9714A"
SHADE = "#0C1512"
PAGE: Box = (0, 0, 1280, 720)


class BookshelfError(ValueError):
    """The books cannot be put up like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 28) -> list[Point]:
    return [(x + a * cos(t), y + (b or a) * sin(t)) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def pale(color: str) -> bool:
    return sum(int(color[i : i + 2], 16) for i in (1, 3, 5)) > 400


# ---------------------------------------------------------------- one book


def book(paper: Print, x: float, y: float, w: float, h: float, color: str, *, turn: float = 0, kind: int = 0, seed: int = 1, plain: bool = False) -> None:
    """A spine standing on (x, y), its lower left corner; ``turn`` leans it about that corner, ``plain`` leaves out the title."""
    c, s, q = cos(turn), sin(turn), random.Random(seed)
    put = lambda shape, tone: paper.fill([(x + (u - x) * c - (v - y) * s, y + (u - x) * s + (v - y) * c) for u, v in shape], tone)  # noqa: E731
    gold, top = SEPIA if pale(color) else GILT, y - h
    put(_rect(x, top, w, h), color)
    put(_rect(x + w * 0.80, top, w * 0.20, h), mix(color, SHADE, 0.28))
    put(_rect(x, top, w * 0.10, h), mix(color, SHADE, 0.14))
    put(_rect(x + w * 0.20, top, w * 0.10, h), mix(color, "#FFFFFF", 0.20))
    if h < 46:
        return
    k = min(1.0, h / 150)
    lines = {0: (16, 23, h - 22 / k, h - 28 / k), 1: (h * 0.22 / k, h * 0.64 / k), 2: (16, 23, h - 22 / k, h - 28 / k), 3: ()}[kind % 4]
    if kind % 4 == 1 and not plain:  # a label in another colour
        put(_rect(x, top + h * 0.22, w, h * 0.42), "#A2452F" if pale(color) else mix(color, SHADE, 0.28))
        gold = GILT
    for i, at in enumerate(lines):
        put(_rect(x, top + at * k, w, 3 * k if i in (0, 2) or kind % 4 == 1 else 1.6 * k), SEPIA if pale(color) else GILT)
    if plain:
        return
    v = top + h * 0.28
    while v < top + h * 0.58:
        bar = q.uniform(9, 17) * k
        put(_rect(x + w * 0.38, v, max(2.0, w * 0.26), min(bar, top + h * 0.60 - v)), gold)
        v += bar + 5 * k
    if kind % 4 == 2 and w > 26:
        mx, my, r = x + w / 2, y - h * 0.19, min(9, w * 0.22) * k
        put([(mx, my - r * 1.4), (mx + r, my), (mx, my + r * 1.4), (mx - r, my)], gold)


def wrapped(paper: Print, x: float, y: float, w: float, h: float) -> None:
    """A book still in its wrapper, tied with string: nobody has opened it yet."""
    paper.rect(x, y - h, w, h, WRAP)
    paper.rect(x + w * 0.80, y - h, w * 0.20, h, WRAP_DARK)
    paper.rect(x, y - h * 0.62, w, max(1.6, h * 0.018), SEPIA)


def flat(paper: Print, x: float, y: float, w: float, thick: float, color: str, *, seed: int = 1, plain: bool = False) -> None:
    """A book lying on its side, its spine towards us; (x, y) is its lower left corner."""
    q, gold = random.Random(seed), SEPIA if pale(color) else GILT
    paper.rect(x, y - thick, w, thick, color)
    paper.rect(x, y - thick * 0.22, w, thick * 0.22, mix(color, SHADE, 0.26))
    paper.rect(x, y - thick * 0.86, w, thick * 0.10, mix(color, "#FFFFFF", 0.20))
    for u, wide in ((14, 3), (20, 1.6), (w - 17, 3), (w - 22, 1.6)):
        paper.rect(x + u, y - thick, wide, thick, gold)
    if not plain and thick >= 14:
        u, end, bar = x + w * q.uniform(0.24, 0.34), x + w * 0.72, min(7.0, thick * 0.16)
        while u < end:
            long = min(q.uniform(12, 30), end - u)
            if long > 4:
                paper.rect(u, y - thick * 0.52 - bar / 2, long, bar, gold)
            u += long + 6


def open_book(paper: Print, x: float, y: float, size: float = 1.0, *, read: float = 0.5, cover: str = "#C9462E", mark: str | None = "#E3A33B") -> None:
    """An open book seen from the front edge, about 350 wide; ``read`` of its pages lie on the left. Its foot is at (x, y)."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    put([(-176, -16), (0, -8), (176, -16), (176, -7), (0, 0), (-176, -7)], cover)
    for way, share in ((-1, read), (1, 1 - read)):
        tall = 10 + 34 * share
        for i, tone in enumerate(("#D9C7A0", "#EADBBB", "#F8F0DC")):
            up = tall * (0.50 + 0.25 * i)
            put([*curve([(0, -10), (way * 50, -22 - up), (way * 120, -22 - up), (way * 168, -14 - up * 0.72)], 8, False), (way * 168, -14), (0, -8)], tone)
    if mark:
        put([(44, -46), (56, -47), (56, 16), (50, 8), (44, 16)], mark)


def front(paper: Print, x: float, y: float, w: float, h: float, color: str, *, label: str | None = CREAM, shadow: str | None = None) -> Box:
    """A closed book from the front, its lower left corner at (x, y); returns the paper label on its cover."""
    if shadow:
        paper.fill([(x + 10, y - h + 14), (x + w + 14, y - h + 14), (x + w + 14, y + 10), (x + 10, y + 10)], shadow)
    paper.rect(x + 6, y - h + 7, w + 3, h - 7, "#EADBBB")
    paper.rect(x, y - h, w, h, color)
    paper.rect(x, y - h, w * 0.09, h, mix(color, SHADE, 0.28))
    paper.rect(x + w * 0.09, y - h, w * 0.015, h, mix(color, "#FFFFFF", 0.22))
    plate = (x + w * 0.22, y - h * 0.80, w * 0.66, h * 0.30)
    if label:
        paper.rect(*plate, label)
        a, b, c, d = plate
        for edge in (_rect(a + 5, b + 5, c - 10, 1.6), _rect(a + 5, b + d - 6.6, c - 10, 1.6)):
            paper.fill(edge, RED)
    return plate


# ---------------------------------------------------------------- shelves and what else stands there


def board(paper: Print, x: float, y: float, w: float, *, thick: float = 22, shadow: str | None = "#17271F") -> None:
    """A shelf whose top is at y."""
    if shadow:
        paper.rect(x, y + thick, w, 12, shadow)
    paper.rect(x, y, w, thick, WOOD)
    paper.rect(x, y, w, max(2.0, thick * 0.23), WOOD_LIGHT)


def post(paper: Print, x: float, y: float, h: float, *, wide: float = 24, shadow: str | None = "#1A2C24") -> None:
    if shadow:
        paper.rect(x + wide, y, 9, h, shadow)
    paper.rect(x, y, wide, h, WOOD)
    paper.rect(x, y, wide * 0.21, h, WOOD_LIGHT)


def row(paper: Print, x: float, end: float, y: float, high: float, *, seed: int = 1, last: str = "", least: float = 0.70, wide: Sequence[float] = (18, 22, 26, 30, 36, 44, 52)) -> float:
    """Books of all sizes from x on, as many as fit before ``end``; returns where the last one stops."""
    q = random.Random(seed)
    while True:
        w = q.choice(wide)
        if x + w > end:
            return x
        last = q.choice([c for c in CLOTH if c != last])
        book(paper, x, y, w, high * q.uniform(least, 0.97), last, kind=q.randrange(4), seed=q.randrange(999))
        x += w + 1.2


def plant(paper: Print, x: float, y: float, size: float = 1.0) -> None:
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    q, turns = random.Random(5), (-2.75, -2.3, -1.95, -1.57, -1.2, -0.85, -0.4)
    for a in turns:
        long = q.uniform(82, 118)
        put([(u * cos(a) - v * sin(a), -60 + u * sin(a) + v * cos(a)) for u, v in curve([(0, 0), (long * 0.35, -13), (long * 0.75, -9), (long, 0), (long * 0.75, 9), (long * 0.35, 13)], 5)], LEAF)
    for a in turns:
        put(_ribbon([(0, -60), (78 * cos(a), -60 + 78 * sin(a))], lambda u: 1.8), LEAF_DARK)
    put([(-36, -66), (36, -66), (27, 0), (-27, 0)], CLAY)
    put([(14, -66), (36, -66), (27, 0), (10, 0)], "#B4522F")
    put(_rect(-40, -74, 80, 14), "#E58A62")


def mug(paper: Print, x: float, y: float, size: float = 1.0) -> None:
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    put(_ribbon(curve([(14, -34), (34, -32), (34, -12), (14, -10)], 5, False), lambda u: 6), "#E3DAC6")
    put([(-20, -42), (18, -42), (15, 0), (-17, 0)], "#F6F0E2")
    put([(8, -42), (18, -42), (15, 0), (6, 0)], "#D8CDB6")
    put([(-19.2, -29), (17.2, -29), (16.7, -22), (-18.6, -22)], "#C9462E")


def reading_lamp(paper: Print, x: float, y: float, size: float = 1.0, *, light: str | None = None, floor: float | None = None) -> None:
    """A desk lamp standing on (x, y) and leaning over to the left; ``light`` is the colour of what it lights up."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    if light:
        low = ((floor if floor is not None else y) - y) / size
        put([(-150, -196), (-72, -178), (20, low), (-330, low)], light)
    put(_oval(0, -7, 46, 8), "#17271F")
    put(_ribbon(curve([(0, -8), (26, -110), (8, -196), (-60, -226)], 10, False), lambda u: 8), "#17271F")
    put([(-86, -252), (-52, -244), (-62, -172), (-160, -198)], "#E3A33B")
    put([(-52, -244), (-62, -172), (-84, -178), (-66, -247)], "#B97F24")
    put([(-154, -197), (-68, -174), (-72, -166), (-152, -188)], "#FFF1C4")


# ---------------------------------------------------------------- the numbers


def _checked(values: Sequence[float], low: int, most: int) -> None:
    if not low <= len(values) <= most or min(values) <= 0:
        raise BookshelfError(f"书要 {low}–{most} 本，数都要大于 0")
    if min(values) < max(values) * 0.08:
        raise BookshelfError("最小的一本不到最大的百分之八，看着不像书；换一种画法")


def _cloth(i: int, focus: int | None) -> str:
    return CLOTH[0] if i == focus else ("#2F6F73", "#1F3A56", "#6E8B5B", "#4A3A5E", "#8A6A3C", "#54747F")[(i - 1) % 6]


def spines(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Books standing on one shelf, each exactly as high as its number; returns the middle of every top edge."""
    _checked(values, 2, 7)
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.52, 120.0)
    if step < 80 or h < 140:
        raise BookshelfError("地方太小；一本书至少 80 宽，整张图至少 140 高")
    board(paper, x, y + h - 20, w, thick=20, shadow=None)
    out, floor = [], y + h - 20
    for i, v in enumerate(values, 1):
        mid, high = x + step * (i - 0.5), (h - 20) * v / max(values)
        book(paper, mid - wide / 2, floor, wide, high, _cloth(i, focus), kind=2 if i == focus else i, seed=i * 7)
        out.append((mid, floor - high))
    return out


def pile(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[tuple[float, float]]:
    """Books lying on each other, the first on top, each exactly as thick as its number; together they fill the box.

    Returns the middle and the thickness of every book."""
    _checked(values, 2, 7)
    x, y, w, h = box
    unit = h / sum(values)
    if min(values) * unit < 24 or w < 180:
        raise BookshelfError("最薄的一本不到 24 高，字写不下；放高一些，或者把小的合并")
    q, top, out = random.Random(9), y, []
    for i, v in enumerate(values, 1):
        thick, room = v * unit, w * 0.10
        left = x + (q.uniform(0, room) if i != len(values) else 0)
        flat(paper, left, top + thick, w - room if i != len(values) else w, thick, _cloth(i, focus), seed=i, plain=True)
        out.append((top + thick / 2, thick))
        top += thick
    return out


def rack(paper: Print, count: int, box: Box, *, gone: Sequence[int] = (), closed: Sequence[int] = (), rows: int = 0, seed: int = 3) -> list[tuple[float, float, float]]:
    """A bookcase holding ``count`` books. Places in ``gone`` are dark gaps, those in ``closed`` are still wrapped.

    Returns, for every place from the top left on, its left edge, its shelf and its width."""
    x, y, w, h = box
    if not 1 <= count <= 120:
        raise BookshelfError("书最多 120 本，再多就数不清了")
    if any(not 1 <= i <= count for i in (*gone, *closed)):
        raise BookshelfError("空位和没拆的书要从 1 数起，不能超过总数")
    rows = rows or min(range(1, 6), key=lambda r: abs(math.log((h / r) / (w / math.ceil(count / r)) / 5.2)))
    across, deep, frame = math.ceil(count / rows), h / rows, 14
    step = (w - 2 * frame - 12) / across
    if step < 9 or deep < 70:
        raise BookshelfError("地方太小，一本书看不清；放大一些，或者少放几本")
    q, out, last, books = random.Random(seed), [], "", Print()
    paper.rect(x, y, w, h, RECESS)
    for r in range(rows):
        here = min(across, count - r * across)
        floor = y + deep * (r + 1) - frame
        widths = [q.uniform(0.80, 1.20) for _ in range(here)]
        k, left = step * here / sum(widths), x + frame + 6
        for c, share in enumerate(widths):
            i, wide = r * across + c + 1, share * k
            high = (deep - frame - 8) * q.uniform(0.74, 0.97)
            last, kind, own = q.choice([c for c in CLOTH if c != last]), q.randrange(4), q.randrange(999)
            if i in gone:
                paper.rect(left, floor - (deep - frame - 8) * 0.90, wide - 1, (deep - frame - 8) * 0.90, GAP)
            elif i in closed:
                wrapped(books, left, floor, wide - 1, high)
            else:
                book(books, left, floor, wide - 1, high, last, kind=kind, seed=own)
            out.append((left, floor, wide - 1))
            left += wide
        board(paper, x, floor, w, thick=frame, shadow=None)
    depth: dict[str, int] = {}  # books never overlap, so one colour can go down for all of them at once, cloth first and gold last
    for color in [*CLOTH, WRAP]:
        depth |= {color: 0, mix(color, "#FFFFFF", 0.20): 1, mix(color, SHADE, 0.14): 1, mix(color, SHADE, 0.28): 2}
    depth |= {WRAP_DARK: 2, "#A2452F": 3, GILT: 4, SEPIA: 4}
    tones: dict[str, list] = {}
    for color, shapes in books.layers:
        tones.setdefault(color, []).extend(shapes)
    for color in sorted(tones, key=lambda color: depth[color]):
        for shape in tones[color]:
            paper.fill(shape, color)
    paper.rect(x, y, w, 10, WOOD)
    for side in (x, x + w - frame):
        paper.rect(side, y, frame, h, WOOD)
        paper.rect(side, y, 3, h, WOOD_LIGHT)
    return out
