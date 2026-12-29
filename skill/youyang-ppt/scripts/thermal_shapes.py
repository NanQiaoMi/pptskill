"""What a heat camera sees: ten colours from cold to hot, each a clear band.

A warm thing is a field of numbers: ``glow`` is one round or long source, ``melt`` puts several together, ``heat`` cuts the field into
bands. ``warmth`` compares numbers by how large the warm spot is, ``warm_spots`` counts, and ``heating`` gets hotter step by step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
import pathops
from cut_shapes import Shape, oval, poly, put, rect
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

RAMP = ("#150A38", "#24105A", "#43127E", "#701494", "#A31B8E", "#D22C6C", "#EE5340", "#F98A1F", "#FFC637", "#FFF3BE")
NIGHT, DUSK, WHITE, LILAC, GOLD = RAMP[0], RAMP[1], "#FFFFFF", "#CFC4F2", RAMP[8]
LEVELS = tuple(.12 + .098 * i for i in range(9))
_STEP = 8
_XS, _YS = np.arange(-40, 1328, _STEP), np.arange(-40, 768, _STEP)
_X, _Y = np.meshgrid(_XS, _YS)
_WX = _X + 7 * np.sin(_Y / 41 + _X / 97) + 4 * np.sin(_X / 23 - _Y / 31)  # a little uneven, as warm things are
_WY = _Y + 7 * np.sin(_X / 47 - _Y / 83) + 4 * np.sin(_Y / 27 + _X / 35)
_ROOM = .10 + .055 * np.sin(_X / 210 + 1.1 * np.sin(_Y / 170)) + .05 * np.sin(_Y / 150 + _X / 330 + 1.4)
_WAYS = {1: "lb", 2: "br", 3: "lr", 4: "rt", 5: "ltrb", 6: "bt", 7: "lt", 8: "tl", 9: "tb", 10: "trbl", 11: "tr", 12: "rl", 13: "rb", 14: "bl"}


class ThermalError(ValueError):
    """The heat cannot be shown like this; the message says what to change."""


def glow(x0: float, y0: float, x1: float, y1: float, r: float, hot: float = 1.0, soft: float = 2.0) -> np.ndarray:
    """A source from (x0, y0) to (x1, y1), half as warm ``r`` away from its middle line; a high ``soft`` has a clear edge."""
    dx, dy = x1 - x0, y1 - y0
    t = np.clip(((_WX - x0) * dx + (_WY - y0) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    return hot * np.exp(-.69 * (np.hypot(_WX - x0 - t * dx, _WY - y0 - t * dy) / r) ** soft)


def melt(fields: Sequence[np.ndarray], sharp: float = 4) -> np.ndarray:
    """Several sources as one: where two meet it is a little warmer than each."""
    return sum(np.asarray(f) ** sharp for f in fields) ** (1 / sharp)


def region(field: np.ndarray, above: float, xs: np.ndarray = _XS, ys: np.ndarray = _YS) -> Shape:
    """The place where ``field`` is larger than ``above``, with a smooth edge."""
    step = float(xs[1] - xs[0])
    f = np.pad(field - above, 1, constant_values=-1e-3)
    f[f == 0] = 1e-9
    x0, y0, b = float(xs[0]) - step, float(ys[0]) - step, f > 0
    code = b[:-1, :-1] * 8 + b[:-1, 1:] * 4 + b[1:, 1:] * 2 + b[1:, :-1] * 1
    near: dict[tuple, list[tuple]] = {}
    for i, j in zip(*np.nonzero((code > 0) & (code < 15))):
        side = {"t": ("h", i, j), "b": ("h", i + 1, j), "l": ("v", i, j), "r": ("v", i, j + 1)}
        way = _WAYS[int(code[i, j])]
        for u, v in zip(way[::2], way[1::2]):
            near.setdefault(side[u], []).append(side[v])
            near.setdefault(side[v], []).append(side[u])

    def spot(edge: tuple) -> Point:
        kind, i, j = edge
        a, c = f[i, j], f[i, j + 1] if kind == "h" else f[i + 1, j]
        k = a / (a - c)
        return x0 + (j + (k if kind == "h" else 0)) * step, y0 + (i + (0 if kind == "h" else k)) * step

    seen, path = set(), pathops.Path(fillType=pathops.FillType.EVEN_ODD)
    pen = path.getPen(glyphSet=None)
    for start in near:
        if start in seen:
            continue
        ring = [start]
        seen.add(start)
        while True:
            on = next((e for e in near[ring[-1]] if e not in seen), None)
            if on is None:
                break
            ring.append(on)
            seen.add(on)
        if len(ring) < 6:
            continue
        q = np.array([spot(e) for e in ring])
        q = (np.roll(q, 1, 0) + 2 * q + np.roll(q, -1, 0)) / 4
        pen.moveTo(tuple(q[0]))
        for p in q[1:]:
            pen.lineTo(tuple(p))
        pen.closePath()
    path.simplify(fix_winding=True, keep_starting_points=False)
    return Shape(path)


def heat(paper, field: np.ndarray, *, room: bool = True, levels: Sequence[float] = LEVELS, box: Box = (0, 0, 1280, 720)) -> None:
    """The field in its bands of colour, warmer over colder; ``room`` adds the slight unevenness of a cold wall."""
    field = field + _ROOM if room else field
    inside = Trimmed(paper, box)  # ring by ring: cutting a whole region with a thousand corners at once can fail
    for above, color in zip(levels, RAMP[1:]):
        put(inside, region(field, above), color)


def hand(x: float, y: float, k: float = 1.0, *, flip: bool = False, hot: float = 1.0, turn: float = 0.0) -> np.ndarray:
    """The warmth a hand leaves on a wall, its wrist at (x, y), 378 to the tip of its longest finger at ``k`` = 1; ``turn`` in degrees."""
    c, s, side = math.cos(math.radians(turn)), math.sin(math.radians(turn)), -1 if flip else 1

    def part(x0: float, y0: float, x1: float, y1: float, r: float, a: float, soft: float) -> np.ndarray:
        ends = [(x + k * (u * side * c - v * s), y + k * (u * side * s + v * c)) for u, v in ((x0, y0), (x1, y1))]
        return glow(*ends[0], *ends[1], r * k, a * hot, soft)

    out = []
    for x0, y0, x1, y1, w, a in ((-68, -192, -104, -338, 23, 1.0), (-22, -206, -30, -378, 24, 1.02), (28, -200, 46, -352, 23, .96), (74, -176, 116, -284, 20, .9)):
        out += [part(x0, y0, x1, y1, w, .62, 2.6), part(x1, y1, x1 + (x0 - x1) * .12, y1 + (y0 - y1) * .12, w * .86, a, 2.2),
                part(x0 + (x1 - x0) * .42, y0 + (y1 - y0) * .42, x0 + (x1 - x0) * .55, y0 + (y1 - y0) * .55, w * .62, .74, 1.9), part(x0, y0 + 16, x0, y0 + 22, w * 1.2, .88, 1.9)]
    out += [part(-84, -62, -172, -176, 25, .62, 2.6), part(-160, -160, -176, -182, 23, 1.0, 2.2), part(-52, -52, -92, -92, 42, .99, 1.8),
            part(56, -34, 72, -104, 36, .9, 1.8), part(-10, -30, 10, -120, 74, .56, 3), part(-30, 2, 36, 2, 40, .6, 2.6)]
    return melt(out, 5)


def footprint(x: float, y: float, k: float = 1.0, *, flip: bool = False, hot: float = 1.0, turn: float = 0.0) -> np.ndarray:
    """The warmth of a bare foot, (x, y) its middle, about 250 long at ``k`` = 1, toes up."""
    c, s, side = math.cos(math.radians(turn)), math.sin(math.radians(turn)), -1 if flip else 1

    def part(x0: float, y0: float, x1: float, y1: float, r: float, a: float) -> np.ndarray:
        ends = [(x + k * (u * side * c - v * s), y + k * (u * side * s + v * c)) for u, v in ((x0, y0), (x1, y1))]
        return glow(*ends[0], *ends[1], r * k, a * hot, 2.6)

    toes = [part(u, v, u, v, r, .95) for u, v, r in ((-34, -138, 20), (-4, -144, 13), (19, -136, 12), (39, -120, 11), (54, -100, 10))]
    return melt([*toes, part(-10, -70, 22, -58, 42, 1.0), part(22, -50, 22, 40, 31, .8), part(4, 82, 6, 92, 39, .98)], 5)


def mug(x: float, foot: float, k: float = 1.0, *, hot: float = 1.0) -> np.ndarray:
    """A mug of something, standing on ``foot``, 230 high at ``k`` = 1; what is in it is warmest, its handle and its rim are cooler."""
    part = lambda x0, y0, x1, y1, r, a, soft=4.0: glow(x + k * x0, foot + k * y0, x + k * x1, foot + k * y1, r * k, a * hot, soft)  # noqa: E731
    ear = [(74, -168), (128, -166), (150, -120), (128, -76), (74, -72)]
    return melt([*(part(q, -38, q, -188, 30, .8 if abs(q) > 30 else .97, 6.0) for q in (-60, -20, 20, 60)), *(part(*a, *b, 13, .52) for a, b in zip(ear, ear[1:]))], 6)


def ring_of(area: float, seed: float = 0.0, stretch: float = 1.0, fine: int = 72) -> list[Point]:
    """The uneven edge of a warm spot round (0, 0) that covers exactly ``area``."""
    g = lambda q: 1 + .06 * math.sin(2 * q + seed) + .045 * math.sin(3 * q + seed * 2.1) + .02 * math.sin(5 * q + seed * .7)  # noqa: E731
    ring = [(g(2 * math.pi * i / fine) * math.cos(2 * math.pi * i / fine) * stretch**.5, g(2 * math.pi * i / fine) * math.sin(2 * math.pi * i / fine) / stretch**.5) for i in range(fine)]
    k = math.sqrt(area / abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]])) / 2))
    return [(x * k, y * k) for x, y in ring]


def spot(paper, x: float, y: float, area: float, bands: float, *, first: int = 2, seed: float = 0.0, stretch: float = 1.0) -> None:
    """A warm spot that covers exactly ``area``, warmer by one colour for each of its ``bands``, which all cover the same."""
    n = math.ceil(bands)
    for i in range(n):
        size = area * (1 - i / bands)
        put(paper, poly(ring_of(size, seed, stretch, 72 if size > 6000 else 28)).move(x, y), RAMP[min(9, first + i)])


def warmth(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A warm spot for each number: it covers as much as the number says, and it is hotter the larger the number is. Returns the middle
    of each and the top of the row, where its number goes."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ThermalError("要 2–7 个大于 0 的数")
    step, most, out = w / len(values), max(values), []
    big = min(step * .45, h * .46)
    if big * math.sqrt(min(values) / most) < 14:
        raise ThermalError("热斑太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values):
        mid = x + step * (i + .5)
        spot(paper, mid, y + h / 2, math.pi * (big * .92) ** 2 * v / most, max(1, 7.6 * v / most), seed=i * 1.3)
        out.append((mid, y + h / 2 - big * math.sqrt(v / most)))
    return out


def warm_spots(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` spots in rows; the first ``lit`` are still warm, the rest have gone cold. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ThermalError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 22:
        raise ThermalError("热斑太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet, area = Print(), math.pi * (wide * .41) ** 2
        if i < lit:
            for k, tone in ((1, 4), (.66, 6), (.36, 7), (.13, 8)):
                put(sheet, poly(ring_of(area * k, i * 1.7, fine=28 if wide > 60 else 18)).move(a, b), RAMP[tone])
        else:
            put(sheet, poly(ring_of(area * .5, i * 1.7, fine=20)).move(a, b), RAMP[2])
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def heating(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same spot, warmer at every step up to ``focus``; behind that it is still cold. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ThermalError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ThermalError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    big = min(step * .43, h * .46)
    if big < 34:
        raise ThermalError("地方太小，看不出冷热；把 box 放大")
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        if i <= now:
            spot(paper, mid, y + h / 2, math.pi * (big * .92) ** 2 * (.5 + .5 * i / now), 7.6 * i / now if now > 1 else 7.6, seed=1.1)
        else:
            put(paper, oval(mid, y + h / 2, big * .62, sides=48) - oval(mid, y + h / 2, big * .62 - 5, sides=48), RAMP[3])
        out.append((mid, y + h / 2 - big))
    return out


__all__ = ["DUSK", "GOLD", "LEVELS", "LILAC", "NIGHT", "Print", "RAMP", "ThermalError", "WHITE", "footprint", "glow", "hand", "heat", "heating", "melt", "mug", "oval", "poly", "put", "rect", "region", "ring_of", "side_by_side", "spot", "warm_spots", "warmth"]
