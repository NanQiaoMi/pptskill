"""A magnet and paper clips: what is worth coming to, pulls.

``magnet`` is the horseshoe, ``clip`` one paper clip, ``cling`` hangs clips on its ends. ``bars`` compares numbers by how high a bar
magnet stands, ``clips`` counts, and ``gathering`` lets the same magnet hold more clips at every step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

YELLOW, PALE, INK, WINE, SHADOW, TABLE = "#FFC636", "#FFE08A", "#3B1D08", "#9E0F26", "#E3A41E", "#C98A10"
RED, RED_DARK, RED_LIGHT, STEEL, STEEL_DARK = "#E5383B", "#A81F2A", "#FF9C94", "#F3F5FA", "#B4BED0"
BLUE, GREEN, VIOLET, GREY, GREY_DARK = "#2456C8", "#15785A", "#7A3FC0", "#A9AFBD", "#7F8798"
WIRES = (BLUE, GREEN, VIOLET)


class MagnetError(ValueError):
    """The magnet cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=8)
def _wire(thick: float = 5.6) -> Shape:
    bend = lambda x, y, r, start: [(x + r * math.cos(math.radians(start + q * 18)), y - r * math.sin(math.radians(start + q * 18))) for q in range(11)]  # noqa: E731
    return stroke([(-10, -14), *reversed([(a, 34 - b) for a, b in bend(0, 17, 10, 0)]), *bend(-4, -21, 14, 0), *reversed([(a, 44 - b) for a, b in bend(0, 22, 18, 0)]), (18, -16)], thick)


def clip(paper, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, color: str = BLUE, shade: str | None = SHADOW, thick: float = 5.6) -> None:
    """A paper clip 42 wide and 80 high at ``k`` = 1, its middle on (x, y)."""
    if shade:
        put(Turned(paper, x + 4 * k, y + 6 * k, k, turn), _wire(thick), shade)
    put(Turned(paper, x, y, k, turn), _wire(thick), color)


def magnet(paper, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, shade: str | None = SHADOW, plain: str | None = None) -> list[Point]:
    """A horseshoe magnet, the middle of its bend on (x, y), its two ends 186 below; 380 wide at ``k`` = 1. Returns the middles of the
    ends."""
    p = Turned(paper, x, y, k, turn)
    arch = (oval(0, 0, 190, sides=80) - oval(0, 0, 84, sides=56)) & rect(-200, -200, 400, 200)
    whole = arch | rect(-190, -2, 106, 188) | rect(84, -2, 106, 188)
    ends = [p.at(-137, 186), p.at(137, 186)]
    if plain:
        put(p, whole, plain)
        return ends
    if shade:
        put(p, whole.move(16, 22), shade)
    put(p, whole, RED)
    put(p, whole - whole.move(-14, -8), RED_DARK)
    put(p, ((oval(0, 0, 172, sides=70) - oval(0, 0, 156, sides=70)) & poly([(-200, 1), (-200, -200), (-20, -200), (0, 1)])) | rect(-172, -2, 16, 92, 6), RED_LIGHT)
    for u in (-190, 84):
        end = rect(u, 112, 106, 74)
        put(p, end, STEEL)
        put(p, end - end.move(-14, 0), STEEL_DARK)
    return ends


def _places(count: int) -> list[tuple[float, float, float]]:
    """Where ``count`` clips hang under one end: rows of three, then two, then one; and how each is turned."""
    out, row = [], 0
    while len(out) < count:
        n = min((3, 3, 2, 2, 1)[min(row, 4)], count - len(out))
        out += [((i - (n - 1) / 2) * 47 + (row % 2) * 8, 34 + row * 56, math.radians(((row * 3 + i * 5) % 7 - 3) * 6)) for i in range(n)]
        row += 1
    return out


def cling(paper, ends: Sequence[Point], count: int, k: float = 1.0, *, shade: str | None = SHADOW) -> list[Point]:
    """``count`` clips on the two ends of a magnet, as many on one as on the other; returns where they are."""
    if not 0 <= count <= 22:
        raise MagnetError("一块磁铁最多吸住 22 枚；再多就数不清")
    out = []
    for e, (x, y) in enumerate(ends):
        for u, v, turn in _places((count + 1 - e) // 2):
            clip(paper, x + u * k, y + v * k, k, turn=turn, color=WIRES[len(out) % 3], shade=shade)
            out.append((x + u * k, y + v * k))
    return out


def flying(paper, spots: Sequence[tuple[float, float, float]], target: Point, k: float = 1.0, *, first: int = 0, shade: str | None = SHADOW) -> None:
    """Clips on their way to ``target``, with two lines behind each; ``spots`` are x, y and the turn in degrees."""
    for i, (x, y, turn) in enumerate(spots):
        long = math.hypot(target[0] - x, target[1] - y) or 1
        u, v = (target[0] - x) / long, (target[1] - y) / long
        for side in (-10, 10):
            a, b = x - u * 50 * k - v * side * k, y - v * 50 * k + u * side * k
            put(paper, stroke([(a, b), (a - u * 28 * k, b - v * 28 * k)], 5 * k), "#FFF3C4")
        clip(paper, x, y, k, turn=math.radians(turn), color=WIRES[(first + i) % 3], shade=shade)


def bars(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A bar magnet for each number, exactly as high as the number is large: the one at ``focus`` is red and blue, the others grey.
    Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise MagnetError("要 2–7 个大于 0 的数")
    most, step, foot, tall = max(values), w / len(values), y + h - 10, h - 10
    wide = min(step * .46, 118)
    if wide < 22 or tall * min(values) / most < 16:
        raise MagnetError("磁铁太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        whole, half = rect(mid - wide / 2, foot - high, wide, high, min(8, wide * .1)), rect(mid - wide, foot - high, wide * 2, high / 2)
        top, low = (RED, BLUE) if on else ("#C9CEDA", GREY)
        for part, color in ((whole & half, top), (whole - half, low)):
            put(sheet, part, color)
            put(sheet, part - rect(mid - wide, foot - high - 1, wide * 1.36, high + 2), RED_DARK if color == RED else mix(color, INK, .28))
        put(sheet, rect(mid - wide * .36, foot - high + min(12, high * .1), wide * .09, max(4, high * .5 - min(24, high * .2)), 3), RED_LIGHT if on else "#EEF0F5")
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), TABLE)
    return out


def clips(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (BLUE, "#D9A53A"), across: int | None = None) -> list[Point]:
    """``count`` paper clips in rows, the first ``lit`` in the first colour, the rest in the second. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise MagnetError("要 1–100 枚，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.5, 120, across)
    if wide < 22:
        raise MagnetError("回形针太小，数不清；把 box 放大")
    k, sheets = wide * .80 / 48, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        clip(sheet, a, b - 2 * k, k, color=colors[0] if i < lit else colors[1], shade=None, thick=6.4)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def gathering(paper, count: int, box: Box, *, focus: int | None = None, plain: str = "#EDB02A") -> list[Point]:
    """The same magnet for each step with more clips on it every time; those after ``focus`` are only a shape in ``plain``. Returns the
    middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise MagnetError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise MagnetError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .72 / 380, h / 610)
    if k < .15:
        raise MagnetError("地方太小，磁铁看不清；把 box 放大")
    middle, sheets, out = y + h / 2 - 115 * k, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        ends = magnet(sheet, mid, middle, k, shade=None, plain=None if i <= now else plain)
        if i <= now:
            cling(sheet, ends, round(16 * i / count), k, shade=None)
        sheets.append(sheet)
        out.append((mid, middle - 190 * k))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "GREEN", "GREY", "INK", "MagnetError", "PALE", "RED", "SHADOW", "TABLE", "VIOLET", "WINE", "WIRES", "YELLOW", "bars", "cling", "clip", "clips", "flying", "gathering", "side_by_side"]
