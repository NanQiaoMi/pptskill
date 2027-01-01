"""A kaleidoscope: a few splinters between mirrors, and every turn is another flower.

``flower`` is what one sees, ``splinters`` are the same pieces before the mirrors make something of them. ``flowers`` compares numbers by
how much room each flower takes, ``blooms`` counts, and ``opening`` adds a ring of petals with every step.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

NIGHT, DISC, CREAM, AMBER, RED, TEAL, INDIGO, PINK, BLUE = "#2A1050", "#3D1D6B", "#FFF3DC", "#FF9A2E", "#FF4E6A", "#18B7A0", "#6A5AF0", "#FF8FB8", "#0E7BD6"
DIM, DIM_LIGHT, DIM_DARK = "#4A2D78", "#5E4190", "#3D1D6B"
BRIGHT = {"red": RED, "amber": AMBER, "teal": TEAL, "indigo": INDIGO, "pink": PINK, "cream": CREAM, "blue": BLUE, "disc": DISC}
FADED = {"red": DIM_LIGHT, "amber": DIM_LIGHT, "teal": DIM, "indigo": DIM, "pink": DIM, "cream": DIM_LIGHT, "blue": DIM, "disc": DIM_DARK}
# ring, half a petal wide?, inner radius, where it is widest, outer radius, how wide, colour
PETALS = (
    (4, 0, .62, .80, 1.0, .98, "indigo"), (4, 0, .69, .80, .95, .62, "amber"), (4, 0, .73, .80, .88, .30, "red"),
    (3, 1, .44, .60, .78, .96, "teal"), (3, 1, .49, .60, .72, .60, "cream"), (3, 1, .545, .60, .655, .30, "blue"),
    (2, 0, .28, .42, .57, .96, "red"), (2, 0, .33, .42, .52, .60, "pink"), (2, 0, .38, .42, .46, .30, "disc"),
    (1, 1, .05, .26, .40, .96, "amber"), (1, 1, .14, .255, .33, .50, "indigo"),
)
REACH = (0, .40, .57, .78, 1.0)


class KaleidoError(ValueError):
    """The mirrors cannot make this; the message says what to change."""


def flower(paper, x: float, y: float, r: float, petals: int, *, rings: int = 4, on: bool = True, disc: bool = True, turn: float = 0) -> None:
    """A flower with ``petals`` petals that reaches ``r`` round (x, y); ``rings`` leaves out the outer ones, which makes it smaller."""
    if petals < 3 or not 1 <= rings <= 4:
        raise KaleidoError("一朵花至少三瓣，圈数是 1–4")
    wide, tint, out = 2 * math.pi / petals, BRIGHT if on else FADED, REACH[rings]
    at = lambda far, a: (x + far * r * math.sin(a + turn), y - far * r * math.cos(a + turn))  # noqa: E731
    if disc:
        put(paper, poly([at(out * (1 if k % 2 else .965), k * wide / 8) for k in range(8 * petals)]), tint["disc"])
    with paper.apart() if isinstance(paper, Print) else _plain():
        for rank, (ring, half, a, b, c, w, color) in enumerate(PETALS):
            if ring > rings or (r < 46 and w < .4):
                continue
            for k in range(petals):
                m = (k + half / 2) * wide
                paper.fill([at(c, m), at(b, m + wide / 2 * w), at(a, m), at(b, m - wide / 2 * w)], tint[color], rank)


class _plain:
    def __enter__(self) -> None: ...

    def __exit__(self, *_: object) -> None: ...


def splinters(paper, box: Box, count: int, size: float, seed: int = 3, *, on: bool = True) -> list[Point]:
    """Loose pieces that do not touch, thrown into ``box``."""
    x, y, w, h = box
    q, spots, colors = random.Random(seed), [], ("red", "amber", "teal", "cream", "indigo", "pink", "blue")
    for _ in range(4000):
        if len(spots) == count:
            break
        a, b = q.uniform(x + size / 2, x + w - size / 2), q.uniform(y + size / 2, y + h - size / 2)
        if all(math.hypot(a - c, b - d) > size * 1.06 for c, d in spots):
            spots.append((a, b))
    else:
        raise KaleidoError("碎片太多，放不下；少放几片，或者把地方放大")
    for i, (a, b) in enumerate(spots):
        t, k = q.uniform(0, 2 * math.pi), q.uniform(.34, .5)
        put(paper, poly([(a + math.cos(t + s) * size / 2 * m, b + math.sin(t + s) * size / 2 * m) for s, m in ((0, 1), (math.pi / 2, k), (math.pi, .96), (-math.pi / 2, k))]), (BRIGHT if on else FADED)[colors[i % 7]])
    return spots


def flowers(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A flower for each number on one line; the room it takes is exactly as large as the number. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise KaleidoError("要 2–7 个大于 0 的数")
    step, most, foot, out = w / len(values), max(values), y + h, []
    big = min(step * .47, h / 2)
    if big * math.sqrt(min(values) / most) < 15:
        raise KaleidoError("花太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values, 1):
        r, mid = big * math.sqrt(v / most), x + step * (i - .5)
        flower(paper, mid, foot - r, r, 12, on=focus in (None, i))
        out.append((mid, foot - 2 * r))
    return out


def bloom(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small flower inside a square of ``w`` round (x, y)."""
    flower(paper, x, y, w * .44, 8, rings=4, on=on, disc=on)


def blooms(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small flowers in rows; the first ``lit`` are in colour, the rest dark. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise KaleidoError("要 1–100 朵，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise KaleidoError("花太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        bloom(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def opening(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One flower that opens: every step has more petals than the one before. At ``focus`` in colour, the others dark. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise KaleidoError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise KaleidoError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    r = min(step * .47, h / 2)
    if r < 30:
        raise KaleidoError("地方太小，看不出花一点点开；把 box 放大")
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        far = r * (.5 + .5 * i / count)
        if i <= now:
            flower(paper, mid, y + h / 2, far, 4 + 3 * i, on=i == now)
        else:
            put(paper, oval(mid, y + h / 2, far, sides=60), DIM_DARK)
        out.append((mid, y + h / 2 - far))
    return out


__all__ = ["BLUE", "BRIGHT", "CREAM", "DIM", "DIM_DARK", "DIM_LIGHT", "DISC", "FADED", "AMBER", "INDIGO", "KaleidoError", "NIGHT", "PINK", "Print", "RED", "Shape", "TEAL", "bloom", "blooms", "flower", "flowers", "join", "opening", "oval", "poly", "put", "rect", "side_by_side", "splinters", "stroke"]
