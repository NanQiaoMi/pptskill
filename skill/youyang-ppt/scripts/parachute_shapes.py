"""A parachute: slowly down, and exactly on the spot.

``parachute`` carries a crate, or whatever is drawn under it; ``target`` is where it lands. ``loads`` compares numbers by how high the
crates are piled, ``drops`` counts, and ``landing`` comes down step by step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, drawn, join, oval, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CORAL, BLUSH, INK, WINE, CLOUD, WHITE = "#FFA08C", "#FFC9BA", "#35123A", "#7A0B2B", "#FFBFAE", "#FFFFFF"
NAVY, SAIL, GOLD, GOLD_DARK, ROPE = "#24346E", "#FFF4E2", "#FFC93C", "#E0A21C", "#4A1C40"
BOX, BOX_DARK, SLAT, FIELD, FIELD_DARK, SPOT, EYE = "#D99550", "#B87434", "#A3632A", "#C94B5E", "#A5334C", "#E23D50", "#7A1F38"
FAINT, FAINT_DARK = "#F3806F", "#E06F62"
TALL, WIDE = 532.0, 512.0  # with its crate


class ParachuteError(ValueError):
    """The parachute cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=4)
def _sail(fine: int) -> tuple[tuple[Shape, ...], tuple[float, ...]]:
    """The eight pieces of the sail with its top at (0, 0) and its hem at 210, and where its ropes are tied."""
    ends = tuple(-256 * math.cos(math.pi * i / 8) for i in range(9))
    whole = drawn("M-256 210C-256 66 -130 0 0 0S256 66 256 210Z", fine) - join(oval((a + b) / 2, 212, (b - a) / 2, 17, 8 + 2 * fine) for a, b in zip(ends, ends[1:]))
    side = lambda q: f"C{q * .62} 8 {q} 88 {q} 230"  # noqa: E731
    return tuple(drawn(f"M0 -12{side(a)}H{b}C{b} 88 {b * .62} 8 0 -12Z", fine) & whole for a, b in zip(ends, ends[1:])), ends


def crate(paper, x: float, foot: float, w: float, h: float, *, bow: bool = False, faint: bool = False) -> None:
    """A crate with its middle on ``x`` and its foot on ``foot``."""
    p, whole = Turned(paper, x, foot), rect(-w / 2, -h, w, h, min(w, h) * .05)
    put(p, whole, FAINT if faint else BOX)
    if faint:
        return
    put(p, whole & rect(w * .26, -h, w, h), BOX_DARK)
    put(p, rect(-w / 2, -h * .7, w, max(2, h * .04)) | rect(-w / 2, -h * .36, w, max(2, h * .04)), SLAT)
    put(p, rect(-w * .085, -h, w * .17, h) | rect(-w / 2, -h * .6, w, h * .17), NAVY)
    if bow:
        put(p, oval(-w * .115, -h - w * .018, w * .125, w * .07, 24, .42) | oval(w * .115, -h - w * .018, w * .125, w * .07, 24, -.42), GOLD)
        put(p, oval(0, -h - w * .006, w * .054, sides=20), GOLD_DARK)


def parachute(paper, x: float, foot: float, k: float = 1.0, *, load: bool = True, drop: float = 184, faint: bool = False, plain: str | None = None) -> None:
    """An open parachute, 512 wide and 532 high at ``k`` = 1, its crate standing on ``foot``. Without ``load`` its ropes meet at
    ``foot``, ``drop`` below the hem."""
    fine = 18 if k > 1.4 else 10 if k > .5 else 4 if k > .2 else 2
    top = foot - ((TALL - 1) * k if load else (210 + drop) * k)
    p, (pieces, ends) = Turned(paper, x, top, k), _sail(fine)
    knot = 390 if load else 210 + drop
    ropes = join(stroke([(q, 208), ((q > 0) * 26 - (q < 0) * 26, knot)], 3.6 if k > .4 else 5, fine=2) for q in (ends if k > .16 else ends[::2]))
    if plain or faint:
        color = plain or FAINT
        put(p, ropes, color)
        put(p, join(pieces), color)
        if load:
            crate(p, 0, 531, 168, 132, faint=True) if not plain else put(p, rect(-84, 399, 168, 132, 8), color)
        return
    put(p, ropes, ROPE)
    for i, piece in enumerate(pieces):
        color = (NAVY, SAIL, GOLD, SAIL)[i % 4]
        put(p, piece, mix(color, "#5A1F4A", .2) if i > 4 else color)
    put(p, oval(0, 2, 17, 9, 24), NAVY)
    if load:
        put(p, rect(-34, 382, 68, 16, 6) | stroke([(-28, 392), (-62, 406)], 6) | stroke([(28, 392), (62, 406)], 6), NAVY)
        crate(p, 0, 531, 168, 126, bow=k > .3)


def target(paper, x: float, y: float, r: float, *, hit: bool = True) -> None:
    """A round spot on the ground, ``r`` from its middle to its edge."""
    for i, (size, color) in enumerate(((1, SAIL), (.72, SPOT), (.44, SAIL), (.19, SPOT))):
        put(paper, oval(x, y, r * size, r * size * .2, 60 if i < 2 else 36), color)
    if hit:
        put(paper, oval(x, y, r * .34, r * .052, 30), EYE)


def field(paper, y: float, x0: float = 0, x1: float = 1280, foot: float = 720) -> None:
    put(paper, drawn(f"M{x0} {y + 6}C{x0 + (x1 - x0) * .2} {y - 24} {x0 + (x1 - x0) * .4} {y - 14} {x0 + (x1 - x0) * .6} {y}S{x0 + (x1 - x0) * .88} {y - 24} {x1} {y - 12}V{foot}H{x0}Z", 12), FIELD)
    put(paper, drawn(f"M{x0} {y + 42}C{x0 + (x1 - x0) * .25} {y + 24} {x0 + (x1 - x0) * .7} {y + 56} {x1} {y + 28}V{foot}H{x0}Z", 12), FIELD_DARK)


def cloud(paper, x: float, y: float, k: float = 1.0) -> None:
    put(Turned(paper, x, y, k), oval(0, 0, 58, 20) | oval(36, -14, 36, 24) | oval(-22, -10, 28, 18), CLOUD)


def wind(paper, x: float, y: float, k: float = 1.0) -> None:
    """The short lines beside something that comes down; (x, y) is the middle of its crate."""
    p = Turned(paper, x, y, k)
    put(p, join(stroke([(a, b), (a, b - long)], 6) for a, b, long in ((-128, -46, 54), (-150, 14, 34), (128, -36, 54), (150, 20, 34))), SAIL)


def loads(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pile of crates for each number, exactly as high as the number is large; the one at ``focus`` still has its parachute's
    colours, the rest are pale. Returns the middle of each and the top of its pile."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ParachuteError("要 2–7 个大于 0 的数")
    step, most, foot, tall = w / len(values), max(values), y + h - 14, h - 14
    wide = min(step * .56, 170)
    if wide < 26 or tall * min(values) / most < 8:
        raise ParachuteError("箱子太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        n = max(1, round(high / (wide * .72)))
        for j in range(n):
            a, b = foot - high * j / n, high / n
            if on:
                crate(sheet, mid, a, wide, b + .5)
                if j:
                    put(sheet, rect(mid - wide / 2, a - 2.5, wide, 5), SLAT)
            else:
                put(sheet, rect(mid - wide / 2, a - b, wide, b), FAINT)
                put(sheet, rect(mid + wide * .26, a - b, wide * .24, b), FAINT_DARK)
                put(sheet, rect(mid - wide * .085, a - b, wide * .17, b) | rect(mid - wide / 2, a - 4 if j else a - 2, wide, 4), BLUSH)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 5), FIELD)
    return out


def drops(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small parachutes in rows; the first ``lit`` in colour, the rest faint. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ParachuteError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.06, 190, across)
    if wide < 26:
        raise ParachuteError("降落伞太小，数不清；把 box 放大")
    k, sheets = wide * .86 / WIDE, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        parachute(sheet, a, b + TALL * k / 2, k, faint=i >= lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def landing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """It comes down from step to step, the last one on its target; bright at ``focus``, faint where it has been, a cross where it will
    be. Returns the middle of each step and the top of what is there."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ParachuteError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ParachuteError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .88 / WIDE, (h - 30) / (TALL * 1.45))
    if k < .14:
        raise ParachuteError("地方太小，降落伞看不清；把 box 放大")
    foot, out = y + h - 34, []
    fall = h - 42 - TALL * k
    put(paper, rect(x, foot, w, 14, 7), FIELD)
    target(paper, x + step * (count - .5), foot + 4, min(step * .44, 190 * k + 40), hit=now == count)
    spots = [(x + step * (i + .5), foot - fall * (1 - i / (count - 1)) + 2) for i in range(count)]
    for i in range(count - 1):
        (a, b), (c, d) = spots[i], spots[i + 1]
        for t in (.3, .4, .5, .6, .7):
            put(paper, oval(a + (c - a) * t, b + (d - b) * t - 60 * k, 5, sides=14), SAIL if i + 1 < now else FAINT_DARK)
    for i, (a, b) in enumerate(spots, 1):
        if i == now:
            parachute(paper, a, b, k)
        else:
            parachute(paper, a, b, k * .72, faint=True)
        out.append((a, b - TALL * k * (1 if i == now else .72)))
    return out


__all__ = ["BLUSH", "CORAL", "FAINT", "FIELD", "INK", "NAVY", "ParachuteError", "SAIL", "WHITE", "WINE", "cloud", "crate", "drops", "field", "landing", "loads", "side_by_side", "target", "wind"]
