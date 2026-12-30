"""An owl at night: everyone sleeps and it is awake.

``owl`` has its eyes open or shut, ``house`` sleeps or has its light on, ``moon`` and ``branch`` are its place. ``perches`` compares
numbers by how high each owl sits, ``owls`` counts those awake, and ``nightwatch`` goes through the hours of one night.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

NIGHT, DUSK, HAZE, INK, GOLD, WHITE = "#143F37", "#1C5247", "#2B6B5D", "#1B120E", "#FFD765", "#FFFFFF"
MOON, MOON_DARK, ROOF, WALL, PANE = "#FFE9A8", "#F2D486", "#071B18", "#0C2A26", "#2A5F55"
FEATHER, FEATHER_DARK, WING, BROW, FACE, SPECK, BEAK, BEAK_DARK, IRIS, IRIS_DARK = "#A8643A", "#824825", "#7A4322", "#6B3A1C", "#F2D2A4", "#C98B52", "#F29A2E", "#CE7415", "#FFC83D", "#E59A1C"
WOOD, WOOD_DARK, LEAF, LEAF_DARK = "#4B2E22", "#33201A", "#3E9A6B", "#2A7350"
ASLEEP = {FEATHER: "#5E7F74", FEATHER_DARK: "#4B6A60", WING: "#486459", BROW: "#3A544B", FACE: "#8FAFA3", SPECK: "#6F9084", BEAK: "#A9A47A", BEAK_DARK: "#8C875F"}
TALL, WIDE = 396.0, 358.0


class OwlError(ValueError):
    """The owl cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=4)
def _pieces(fine: int) -> list[tuple[Shape, str]]:
    body = drawn("M-158 -380C-120 -326 -70 -324 0 -324S120 -326 158 -380C164 -308 166 -248 166 -168C166 -68 96 0 0 0S-166 -68 -166 -168C-166 -248 -164 -308 -158 -380Z", fine)
    n = 14 + 5 * fine
    out = [(drawn("M-52 -28L-38 92Q0 116 38 92L52 -28Z", fine), BROW), (body, FEATHER), (body - body.move(-14, -10), FEATHER_DARK), (oval(0, -96, 104, 118, n) & body, FACE)]
    specks = [drawn(f"M{x - 15} {y}A15 15 0 0 0 {x + 15} {y}Z", 3) for j, y in enumerate((-128, -96, -64, -32)) for x in range(-60 + (j % 2) * 20, 76, 40) if abs(x) < 76 - (j == 3) * 26]
    out.append((join(specks), SPECK))
    wings = join(drawn(f"M{s * 160} -218C{s * 196} -148 {s * 180} -58 {s * 112} -18C{s * 96} -78 {s * 112} -168 {s * 160} -218Z", fine) for s in (-1, 1))
    out.append((wings, WING))
    if fine > 3:
        out.append((join(stroke([(s * (164 - i * 8), -150 + i * 36), (s * (140 - i * 8), -128 + i * 34), (s * (118 - i * 2), -136 + i * 36)], 5, smooth=True, fine=3) for s in (-1, 1) for i in range(3)) & wings, FEATHER))
    out.append((join(oval(s * 72, -248, 82, sides=n) for s in (-1, 1)), FACE))
    return out


def owl(paper, x: float, foot: float, k: float = 1.0, *, awake: bool = True, tail: bool = True) -> None:
    """An owl 357 wide and 380 high at ``k`` = 1 with its feet on ``foot``. Asleep it is grey and its eyes are shut."""
    p, fine = Turned(paper, x, foot, k), 8 if k > .5 else 4 if k > .25 else 2
    tone = (lambda c: c) if awake else (lambda c: ASLEEP.get(c, c))
    n = 12 + 4 * fine
    for i, (shape, color) in enumerate(_pieces(fine)):
        if i or tail:
            put(p, shape, tone(color))
    if awake:
        both = join(oval(s * 72, -248, 62, sides=n) for s in (-1, 1))
        put(p, both, IRIS)
        if k > .25:
            put(p, both - both.move(-5, -6), IRIS_DARK)
        put(p, join(oval(s * 64, -246, 38, sides=n) for s in (-1, 1)), INK)
        put(p, join([oval(s * 64 - 14, -262, 12, sides=6 + 2 * fine) for s in (-1, 1)] + ([oval(s * 64 + 12, -230, 6, sides=10) for s in (-1, 1)] if k > .25 else [])), WHITE)
    else:
        put(p, join(stroke([(s * 72 - 44, -244), (s * 72, -222), (s * 72 + 44, -244)], 12, smooth=True, fine=fine) for s in (-1, 1)), tone(BROW))
    put(p, join(stroke([(s * 22, -316), (s * 70, -336), (s * 140, -342)], 16, smooth=True, fine=fine) for s in (-1, 1)), tone(BROW))
    beak = drawn("M-20 -218Q0 -230 20 -218L0 -176Z", fine)
    put(p, beak, tone(BEAK))
    put(p, beak & rect(0, -240, 40, 80), tone(BEAK_DARK))
    put(p, join(oval(s * 52 + d, -2, 9, 16, 6 + 2 * fine) for s in (-1, 1) for d in (-18, 0, 18)), tone(BEAK))


def moon(paper, x: float, y: float, r: float, *, halo: bool = True) -> None:
    if halo:
        put(paper, oval(x, y, r * 1.22, sides=80), DUSK if r > 150 else HAZE)
    put(paper, oval(x, y, r, sides=80), MOON)
    put(paper, join(oval(x + a * r, y + b * r, c * r, sides=24) for a, b, c in ((.52, -.5, .12), (.7, -.2, .07), (-.6, .56, .1))), MOON_DARK)


def star(paper, x: float, y: float, r: float) -> None:
    put(paper, poly([(x, y - r * 2.6), (x + r * .8, y - r * .8), (x + r * 2.6, y), (x + r * .8, y + r * .8), (x, y + r * 2.6), (x - r * .8, y + r * .8), (x - r * 2.6, y), (x - r * .8, y - r * .8)]), MOON)


def branch(paper, x0: float, x1: float, y: float, thick: float = 34) -> None:
    line = [(x0 + (x1 - x0) * i / 24, y + thick + thick * .2 * math.sin(i * .8)) for i in range(25)]
    whole = poly([(x0, y + 6), (x0 + 14, y), (x1, y), *reversed(line)])
    put(paper, whole, WOOD)
    put(paper, whole - whole.move(0, -thick * .4), WOOD_DARK)


def leaf(paper, x: float, y: float, long: float, turn: float) -> None:
    p, whole = Turned(paper, x, y, long / 100, math.radians(turn)), drawn("M0 0Q40 -42 100 0Q40 42 0 0Z", 8)
    put(p, whole, LEAF)
    put(p, whole & rect(0, 0, 100, 60), LEAF_DARK)


def house(paper, x: float, foot: float, w: float, h: float, *, lit: int = 0, wall: str = WALL) -> None:
    """A house with its left side on ``x``; ``lit`` of its two windows have the light on."""
    paper.rect(x, foot - h, w, h, wall)
    put(paper, poly([(x - 14, foot - h + 2), (x + w / 2, foot - h - w * .32), (x + w + 14, foot - h + 2)]), ROOF)
    for j in range(2):
        put(paper, rect(x + w * (.2 + j * .36), foot - h + 26, w * .22, w * .22, 3), IRIS if j < lit else PANE)


def village(paper, foot: float = 720, *, lit: Sequence[int] = (), k: float = 1.0) -> None:
    """Nine houses across the page; those numbered in ``lit`` have a light on."""
    for i, (x, w, h) in enumerate(((0, 150, 110), (150, 120, 150), (270, 170, 96), (440, 130, 140), (570, 150, 104), (720, 120, 130), (840, 170, 90), (1010, 130, 136), (1140, 150, 100))):
        house(paper, x, foot, w, h * k, lit=int(i in lit), wall=WALL if i % 2 else "#0A2320")


def perches(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A post for each number, exactly as high as the number is large, and an owl on top; the one at ``focus`` is awake. Returns the
    middle of each and the top of its owl."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise OwlError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    k = min(step * .74 / WIDE, h * .42 / TALL, .72)
    tall, foot = h - TALL * k - 12, y + h - 10
    if k < .12 or tall * min(values) / most < 10:
        raise OwlError("猫头鹰太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        wide = 120 * k + 14
        post = rect(mid - wide / 2, foot - high, wide, high)
        put(sheet, post, "#7D5038")
        put(sheet, post & rect(mid + wide * .16, foot - high, wide, high), WOOD)
        put(sheet, rect(mid - wide * .8, foot - high, wide * 1.6, min(high, 16 * k + 6), 4), "#9A6547")
        owl(sheet, mid, foot - high + 3, k, awake=focus in (None, i), tail=False)
        sheets.append(sheet)
        out.append((mid, foot - high - 380 * k))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 8, 4), HAZE)
    return out


def owls(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small owls in rows, the first ``lit`` awake, the rest asleep. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise OwlError("要 1–100 只，醒着的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.12, 190, across)
    if wide < 24:
        raise OwlError("猫头鹰太小，数不清；把 box 放大")
    k, sheets = wide * .86 / WIDE, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        owl(sheet, a, b + 192 * k, k, awake=i < lit, tail=False)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def nightwatch(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The moon goes over the branch step by step: faint where it has been, full behind the owl at ``focus``, a ring where it will be.
    Returns the middle of each step and the top of what is there."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise OwlError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise OwlError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .62 / WIDE, (h - 50) / 460, h / 574)
    if k < .16:
        raise OwlError("地方太小，猫头鹰看不清；把 box 放大")
    foot, out = y + (h + 460 * k - max(112 * k, 40)) / 2, []
    r = 250 * k
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        if i == now:
            moon(paper, mid, foot - 210 * k, r * .98, halo=False)
            out.append((mid, foot - 460 * k))
        else:
            high = foot - 210 * k
            put(paper, oval(mid, high, r * .42, sides=40), HAZE)
            put(paper, oval(mid, high, r * .42 - 7, sides=40) if i > now else oval(mid - r * .1, high - r * .08, r * .3, sides=40), NIGHT if i > now else MOON_DARK)
            out.append((mid, high - r * .42))
    branch(paper, x, x + w, foot, 30)
    owl(paper, x + step * (now - .5), foot + 3, k)
    return out


__all__ = ["DUSK", "GOLD", "HAZE", "INK", "MOON", "NIGHT", "OwlError", "WHITE", "branch", "house", "leaf", "mix", "moon", "nightwatch", "owls", "perches", "side_by_side", "star", "village"]
