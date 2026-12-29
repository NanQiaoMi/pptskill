"""A dim sum table: one bamboo steamer is one serving, a pile is as high as its number, and steam rises only from what is ready.

``basket`` is the bamboo steamer from the side, ``tray`` the same from above. ``piles`` compares numbers, ``spread`` counts,
``table`` puts the steps on one tabletop, the lid off as far as we have come. ``dumpling``, ``siumai``, ``bun`` and ``eggroll``
fill them; ``teapot``, ``cup``, ``lid`` and ``steam`` make the rest. Everything is a flat polygon, so nothing needs a gradient,
a filter or a clip path.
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

JADE, GROUT, VAPOR, CREAM, GOLD, INK, ACCENT = "#1F5B4C", "#256857", "#3D7A69", "#FBF1DC", "#F2C24B", "#12362D", "#F2C24B"
BAMBOO, SPLIT, BAND, CLOTH, HEM, SHADE, RED = "#E3B870", "#C99549", "#9A6A2C", "#8E2F22", "#B5463A", "#6E2118", "#C23B28"
COLD, COLD_SPLIT, COLD_BAND = "#4F8071", "#437264", "#356154"
PAGE: Box = (0, 0, 1280, 720)


class SteamerError(ValueError):
    """The table cannot be laid like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def tiles(paper: Print, foot: float = 606, *, color: str = GROUT, box: Box = PAGE) -> None:
    """The tiled wall of the tea house, long tiles in rows."""
    x, y, w, h = box
    for i in range(int(w / 160) + 1):
        if y < foot:
            paper.rect(x + 140 + i * 160 if x + 143 + i * 160 < x + w else x + w - 3, y, 3, foot - y, color)
    for j in range(int((foot - y) / 124) + 1):
        if y + 60 + j * 124 < foot:
            paper.rect(x, y + 60 + j * 124, w, 3, color)


def table(paper: Print, top: float = 606, *, color: str = CLOTH, hem: str = HEM, box: Box = PAGE) -> None:
    x, y, w, h = box
    paper.rect(x, top, w, y + h - top, color)
    paper.rect(x, top, w, 10, hem)


# ---------------------------------------------------------------- steamers


def _tones(warm: bool) -> tuple[str, str, str]:
    return (BAMBOO, SPLIT, BAND) if warm else (COLD, COLD_SPLIT, COLD_BAND)


def basket(paper: Print, x: float, y: float, w: float, h: float, *, warm: bool = True) -> None:
    """One steamer from the side, its middle at x and its foot on y; its rims stick out 3% on either side."""
    body, split, band = _tones(warm)
    rim, out = h * 0.18, w * 0.03
    paper.rect(x - w / 2, y - h, w, h, body)
    paper.rect(x + w * 0.20, y - h, w * 0.20, h, mix(body, split, 0.55))
    paper.rect(x + w * 0.40, y - h, w * 0.10, h, split)
    n = max(4, min(11, round(w / 22)))
    for i in range(1, n):
        paper.rect(x - w / 2 + w * i / n - 0.9, y - h + rim, 1.8, h - rim * 2, split)
    for u in (-0.30, 0.02, 0.34):
        paper.rect(x + w * u - w * 0.04, y - h, w * 0.08, h, band)
        paper.rect(x + w * u - w * 0.03, y - h + rim, w * 0.02, h - rim * 2, mix(band, "#FFFFFF", 0.18))
    for at in (y - h, y - rim):
        paper.rect(x - w / 2 - out, at, w + out * 2, rim, split)
        paper.rect(x - w / 2 - out, at + rim * 0.74, w + out * 2, rim * 0.26, band)


def lid(paper: Print, x: float, y: float, w: float, h: float, *, warm: bool = True) -> None:
    """The woven lid sitting on y."""
    body, split, band = _tones(warm)
    dome = curve([(x - w * 0.5, y), (x - w * 0.40, y - h * 0.52), (x - w * 0.16, y - h * 0.78), (x + w * 0.16, y - h * 0.78), (x + w * 0.40, y - h * 0.52), (x + w * 0.5, y)], 8)
    dome = [(u, min(v, y)) for u, v in dome]
    paper.fill(dome, body)
    paper.fill(overlap(dome, _rect(x + w * 0.22, y - h, w, h)), mix(body, split, 0.6))
    for j in (0.26, 0.50):
        paper.fill(overlap(dome, _rect(x - w, y - h * j - h * 0.03, w * 2, h * 0.06)), split)
    paper.rect(x - w * 0.53, y - h * 0.12, w * 1.06, h * 0.12, split)
    paper.rect(x - w * 0.53, y - h * 0.03, w * 1.06, h * 0.03, band)
    paper.rect(x - w * 0.09, y - h, w * 0.18, h * 0.24, band)


def tray(paper: Print, x: float, y: float, r: float, *, filled: bool = True, kind: int = 0, ground: str = JADE) -> None:
    """One steamer from above with four pieces on its paper; an empty place is a ring of cold bamboo."""
    fine = 44 if r > 40 else 30
    if not filled:
        paper.fill(_oval(x, y, r, sides=fine), COLD_BAND)
        paper.fill(_oval(x, y, r * 0.86, sides=fine), mix(ground, INK, 0.30))
        return
    paper.fill(_oval(x, y, r, sides=fine), BAND)
    paper.fill(_oval(x, y, r * 0.95, sides=fine), BAMBOO)
    paper.fill(_oval(x, y, r * 0.80, sides=fine), SPLIT)
    paper.fill(_oval(x, y, r * 0.75, sides=fine), "#F1E2BE")
    piece, mark = (("#FFFBF2", RED), ("#F2C24B", "#D9603A"), ("#F9D9CB", "#E88C70"))[kind % 3]
    for i in range(4):
        u, v = x + r * 0.36 * cos(PI / 4 + i * PI / 2), y + r * 0.36 * sin(PI / 4 + i * PI / 2)
        paper.fill(_oval(u, v, r * 0.225, sides=18), piece)
        paper.fill(_oval(u, v, r * 0.09, sides=12), mark)


# ---------------------------------------------------------------- what is in them


def dumpling(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A shrimp dumpling, 88 wide and 46 high at size 1, sitting on y."""
    paper.fill(curve([(x - 44 * k, y), (x - 40 * k, y - 26 * k), (x - 18 * k, y - 46 * k), (x + 16 * k, y - 46 * k), (x + 40 * k, y - 26 * k), (x + 44 * k, y)], 7), "#F9EFE2")
    paper.fill(curve([(x - 26 * k, y - 3 * k), (x - 20 * k, y - 22 * k), (x + 6 * k, y - 28 * k), (x + 26 * k, y - 16 * k), (x + 28 * k, y - 3 * k)], 7), "#F2A98C")
    for i in range(7):
        a = -2.72 + i * 0.38
        paper.fill(_ribbon([(x + 20 * k * cos(a), y - 24 * k + 14 * k * sin(a)), (x + 38 * k * cos(a), y - 16 * k + 31 * k * sin(a))], lambda _: 2.6 * k), "#DCC7AE")


def siumai(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """An open dumpling in a yellow skin, 76 wide and 62 high."""
    paper.fill(curve([(x - 34 * k, y), (x - 38 * k, y - 30 * k), (x - 32 * k, y - 46 * k), (x + 32 * k, y - 46 * k), (x + 38 * k, y - 30 * k), (x + 34 * k, y)], 7), "#F2C24B")
    for u in (-20, -7, 7, 20):
        paper.rect(x + (u - 1.6) * k, y - 38 * k, 3.2 * k, 34 * k, "#D09A28")
    paper.fill(curve([(x - 34 * k, y - 44 * k), (x - 24 * k, y - 58 * k), (x, y - 62 * k), (x + 24 * k, y - 58 * k), (x + 34 * k, y - 44 * k), (x, y - 38 * k)], 7), "#D9805A")
    paper.fill(_oval(x, y - 54 * k, 9 * k, 7 * k, 20), "#E8452C")


def bun(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A barbecue bun split on top, 92 wide and 52 high."""
    paper.fill(curve([(x - 46 * k, y), (x - 46 * k, y - 28 * k), (x - 22 * k, y - 52 * k), (x + 22 * k, y - 52 * k), (x + 46 * k, y - 28 * k), (x + 46 * k, y)], 7), "#FFFBF2")
    paper.fill(curve([(x + 26 * k, y - 3 * k), (x + 34 * k, y - 24 * k), (x + 30 * k, y - 42 * k), (x + 44 * k, y - 26 * k), (x + 44 * k, y - 3 * k)], 5), "#E9DECB")
    paper.fill([(x - 22 * k, y - 50 * k), (x - 4 * k, y - 34 * k), (x, y - 14 * k), (x + 5 * k, y - 34 * k), (x + 22 * k, y - 50 * k), (x + 2 * k, y - 42 * k)], "#A8361F")


def roll(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """Two rolls of rice sheet on their side, 92 wide and 50 high."""
    for u, v in ((-22, -20), (22, -20), (0, -38)):
        paper.fill(_oval(x + u * k, y + v * k, 22 * k, 18 * k, 30), "#FBF4E6")
        paper.fill(_oval(x + u * k, y + v * k, 14 * k, 11 * k, 24), "#E3CDA6")
        paper.fill(_oval(x + u * k, y + v * k, 8 * k, 6 * k, 18), "#5E8C4A")


FOOD = (dumpling, siumai, bun, roll)


def serving(paper: Print, x: float, y: float, w: float, kind: int = 0) -> None:
    """Three pieces peeping over the rim of a steamer ``w`` wide whose top is at y."""
    k = w / 210
    for u, z in ((-60, 0.84), (60, 0.84), (0, 0.98)):
        FOOD[kind % 4](paper, x + u * k, y + 10 * k, z * k)


def steam(paper: Print, x: float, y: float, h: float, k: float = 1.0, *, color: str = VAPOR) -> None:
    path = [(x + k * 16 * sin(i * 0.62), y - h * i / 14) for i in range(15)]
    paper.fill(_ribbon(path, lambda s: k * (3 + 15 * sin(PI * min(1.0, max(0.0, s))))), color)


def teapot(paper: Print, x: float, y: float, k: float = 1.0, *, color: str = CREAM, mark: str = JADE) -> None:
    """A round white pot, its spout to the left, about 310 wide and 180 high."""
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    dim = mix(color, "#8A6B3A", 0.26)
    put(_ribbon([(98 + 48 * cos(-1.35 + 2.7 * i / 30), -78 + 48 * sin(-1.35 + 2.7 * i / 30)) for i in range(31)], lambda _: 15), dim)
    put([(-92, -104), (-150, -148), (-166, -142), (-126, -62), (-86, -40)], color)
    put(curve([(-104, -66), (-74, -130), (0, -144), (74, -130), (104, -66), (62, -3), (-62, -3)], 9), color)
    put(curve([(34, -138), (76, -128), (104, -66), (62, -3), (20, -3), (62, -66)], 8), dim)
    put(curve([(-58, -134), (-46, -152), (0, -162), (46, -152), (58, -134)], 7), GOLD)
    put(_oval(0, -168, 13, 12, 24), RED)
    for r, tone in ((30, mark), (22, color), (10, RED)):
        put(_oval(-14, -70, r, sides=40), tone)


def cup(paper: Print, x: float, y: float, k: float = 1.0, *, full: bool = True) -> None:
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    put([(-44, -56), (44, -56), (30, 0), (-30, 0)], CREAM)
    put([(10, -56), (44, -56), (30, 0), (10, 0)], mix(CREAM, "#8A6B3A", 0.26))
    if full:
        put(_rect(-40, -56, 80, 8), "#B9702C")


# ---------------------------------------------------------------- the numbers


def piles(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, food: bool = True) -> list[Point]:
    """Piles of steamers, each exactly as high as its number; returns the middle of every top. Food peeps out above it."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise SteamerError("要 2–7 摞蒸笼，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.78, 200.0)
    if wide < 48:
        raise SteamerError("地方太小，一摞蒸笼看不清；放大一些，或者少放几摞")
    room = h - (wide / 210 * 54 if food else 0)
    if room * min(values) / max(values) < 14:
        raise SteamerError("最矮的一摞太矮，看不出是蒸笼；换一种画法")
    spots, each = [], max(28.0, min(62.0, wide * 0.31))
    for i, v in enumerate(values, 1):
        high, mid, warm = room * v / max(values), x + step * (i - 0.5), focus is None or i == focus
        n = max(1, round(high / each))
        if food and warm:
            serving(paper, mid, y + h - high, wide, i - 1)
        for j in range(n):
            basket(paper, mid, y + h - j * high / n, wide, high / n, warm=warm)
        spots.append((mid, y + h - high))
    return spots


def places(count: int, box: Box, *, across: int = 0) -> tuple[list[Point], float]:
    if not 1 <= count <= 100:
        raise SteamerError("蒸笼最多 100 笼，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)))) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    r = min(w / across, h / rows, 260) * 0.45
    if r < 14:
        raise SteamerError("地方太小，一笼看不清；放大一些，或者少放几笼")
    return [(x + w / across * (i % across + 0.5), y + h / rows * (i // across + 0.5)) for i in range(count)], r


def spread(paper: Print, count: int, ready: int, box: Box, *, across: int = 0, ground: str = JADE, kinds: Sequence[int] = (0, 1, 2)) -> list[Point]:
    """One steamer seen from above is one, from the top left; those that have not come are empty rings."""
    if not 0 <= ready <= count:
        raise SteamerError("上了桌的不能比总数多")
    spots, r = places(count, box, across=across)
    drawn: dict[tuple[int, str], list] = {}
    for i, (x, y) in enumerate(spots):
        one = Print()
        tray(one, x, y, r, filled=i < ready, kind=kinds[(i + i // 7) % len(kinds)], ground=ground)
        for n, (color, shapes) in enumerate(one.layers):
            drawn.setdefault((n, color), []).extend(shapes)
    for (_, color), shapes in sorted(drawn.items(), key=lambda entry: entry[0]):  # they never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def course(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One steamer for every step on one table, the lid off and food inside as far as ``focus``; returns where each stands."""
    if not 2 <= steps <= 6:
        raise SteamerError("一张桌上放 2–6 笼")
    x, y, w, h = box
    step = w / steps
    wide = min(step * 0.78, 230.0, h * 1.25)
    if wide < 76:
        raise SteamerError("地方太小，蒸笼看不清；放大一些，或者少放几笼")
    foot, high, out = y + h - 14, wide * 0.32, []
    paper.rect(x, y + h - 18, w, 18, CLOTH)
    paper.rect(x, y + h - 18, w, 4, HEM)
    for i in range(1, steps + 1):
        mid, ready = x + step * (i - 0.5), focus is None or i <= focus
        if ready:
            if i == (focus or 0) and foot - high - wide * 0.27 - y > 40:
                tall = min(130.0, foot - high - wide * 0.27 - y - 12)
                for u in (-0.18, 0.16):
                    steam(paper, mid + wide * u, foot - high - wide * 0.27, tall, wide / 230)
            serving(paper, mid, foot - high, wide, i - 1)
        else:
            lid(paper, mid, foot - high, wide * 0.98, wide * 0.30, warm=False)
        basket(paper, mid, foot, wide, high, warm=ready)
        out.append((mid, foot))
    return out
