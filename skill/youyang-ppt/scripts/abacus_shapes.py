"""An abacus whose beads really say the number: five to a bead above the beam, one to a bead below it.

``counting_frame`` sets any whole number, ``bead`` draws one bead. ``strung`` compares numbers by beads piled on rods, ``counted``
counts on a frame with ten beads to a wire, and ``moved`` pushes one more bead up at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import pathops
from cut_shapes import Shape, blob, flatten, oval, poly, put, rect
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

GREEN, DEEP, SHADE, CREAM, GOLD = "#0F6152", "#0A4237", "#083B31", "#FFF4DC", "#FFD054"
RED, WALNUT, BUTTER = "#E8432E", "#8A4B2A", "#E3BE86"
DARK = {RED: "#AE2417", WALNUT: "#5F2F18", BUTTER: "#B98B4E"}
SHINE = {RED: "#FF9A7E", WALNUT: "#B97A50", BUTTER: "#F8E2BB"}
WOOD, WOOD_DARK, WOOD_LIGHT = "#9A5526", "#6B3514", "#CF8A4C"
CANE, CANE_DARK, BRASS, BRASS_DARK = "#C9A15C", "#8E6A33", "#E9B949", "#B07F1E"


class AbacusError(ValueError):
    """The beads cannot stand like this; the message says what to change."""


def _bead(w: float, h: float) -> Shape:
    """A bead seen from the side, its middle on (0, 0): round at the rod, sharp at the rim, exactly ``w`` by ``h``."""
    edge = [(-.5, 0), (-.44, -.14), (-.32, -.33), (-.19, -.47), (-.10, -.5)]
    top = [*edge, *[(-a, b) for a, b in edge[::-1]]]
    return poly([(a * w, b * h) for a, b in [*top, *[(a, -b) for a, b in top[::-1][1:-1]]]])


def bead(paper, x: float, y: float, w: float, h: float, color: str = RED) -> None:
    """One bead ``w`` across and ``h`` high, its middle on (x, y)."""
    shape = _bead(w, h).move(x, y)
    put(paper, shape, color)
    put(paper, shape & rect(x - w, y + h * .07, 2 * w, h), DARK.get(color) or mix(color, "#201008", .3))
    if h > 9:
        put(paper, blob([(x + a * w, y + b * h) for a, b in ((-.28, -.19), (-.10, -.36), (.10, -.36), (-.05, -.24))], 4), SHINE.get(color) or mix(color, "#FFFFFF", .4))


def _rod(paper, x: float, y0: float, y1: float, w: float) -> None:
    paper.rect(x - w / 2, y0, w, y1 - y0, CANE)
    paper.rect(x + w * .1, y0, w * .4, y1 - y0, CANE_DARK)


def counting_frame(paper, number: int | str, x: float, y: float, wide: float, *, rods: int = 7, turn: float = 0.0, color: str = RED, shade: str | None = SHADE) -> None:
    """An abacus ``wide`` across around (x, y) that says ``number``; the beads that count are in ``color``. ``shade`` is its
    shadow on the table, or None."""
    digits = str(number).rjust(rods, "0")
    if not digits.isdigit() or len(digits) != rods or not 3 <= rods <= 13:
        raise AbacusError("要一个不带小数的数，位数不能比算盘的档多（3–13 档）")
    k = wide / (rods * 82 + 104)
    px, bw, bh, edge = 82 * k, 75 * k, 41 * k, 34 * k
    up, beam, low = 146 * k, 26 * k, 270 * k
    w, h = rods * px + 36 * k, up + beam + low
    left, top = -w / 2, -h / 2
    if shade:
        put(Turned(paper, x + 20 * k, y + 30 * k, 1, turn), rect(left - edge, top - edge, w + 2 * edge, h + 2 * edge, 14 * k), shade)
    sheet = Print()
    sheet.rect(left - 2, top - 2, w + 4, h + 4, mix(shade or DEEP, "#0F6152", .25))
    middles = [left + 18 * k + px * (i + .5) for i in range(rods)]
    for m in middles:
        _rod(sheet, m, top - 4, -top + 4, 10 * k)
    for m, digit in zip(middles, map(int, digits)):
        five, one = divmod(digit, 5)
        for i in range(2):
            near = i < five
            bead(sheet, m, top + (up - bh * (i + .5) if near else bh * (1.5 - i)), bw, bh, color if near else WALNUT)
        for i in range(5):
            near = i < one
            bead(sheet, m, top + up + beam + bh * (i + .5) if near else -top - bh * (4.5 - i), bw, bh, color if near else WALNUT)
    bar = top + up
    sheet.rect(left - 4, bar, w + 8, beam, mix(WOOD, WOOD_LIGHT, .4))
    sheet.rect(left - 4, bar + beam - 7 * k, w + 8, 7 * k, WOOD_DARK)
    for i in range(rods - 1, -1, -3):
        put(sheet, oval(middles[i], bar + beam * .42, 4.5 * k, sides=14), CREAM)
    outer, inner = rect(left - edge, top - edge, w + 2 * edge, h + 2 * edge, 14 * k), rect(left, top, w, h)
    ring = outer - inner
    put(sheet, ring, WOOD)
    put(sheet, ring - ring.move(0, -8 * k), WOOD_DARK)
    put(sheet, ring - ring.move(0, 5 * k), WOOD_LIGHT)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (w / 2 + edge), sy * (h / 2 + edge)
            tip = poly([(cx - sx * a * k, cy - sy * b * k) for a, b in ((-2, -2), (92, -2), (74, 34), (34, 34), (34, 74), (-2, 92))]) & ring
            put(sheet, tip, BRASS)
            put(sheet, tip - tip.move(0, -6 * k), BRASS_DARK)
            put(sheet, oval(cx - sx * 18 * k, cy - sy * 18 * k, 5 * k, sides=14), WOOD_DARK)
    before = list(sheet.layers)
    try:
        flatten(sheet)
    except pathops.PathOpsError:  # very small beads: lay them down as they are, it looks the same
        sheet.layers = before
    out = Turned(paper, x, y, 1, turn)
    for tint, shapes in sheet.layers:
        for shape in shapes:
            out.fill(shape, tint)


def _stand(paper, x: float, foot: float, w: float, h: float) -> None:
    put(paper, rect(x - w / 2, foot, w, h, h * .3), WOOD)
    put(paper, rect(x - w / 2, foot, w, h, h * .3) & rect(x - w, foot + h * .62, 2 * w, h), WOOD_DARK)


def pile(paper, x: float, foot: float, w: float, tall: float, *, each: float, color: str = WALNUT) -> None:
    """Beads on a rod, ``tall`` high from ``foot``, each ``each`` high; what is left over is one thinner bead on top."""
    _rod(paper, x, foot - tall + min(each, tall) * .5, foot, max(3.0, w * .09))
    whole = int(tall / each + 1e-6)
    for i in range(whole):
        bead(paper, x, foot - each * (i + .5), w, each, color)
    rest = tall - whole * each
    if rest > .4:
        bead(paper, x, foot - whole * each - rest / 2, w, rest, color)


def strung(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A rod for each number; the beads on it are together exactly as high as the number is large and one bead is ``cell``.
    Returns the middle of each and the top of its beads."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise AbacusError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 14)
    if most / cell > 24:
        raise AbacusError("珠子太多，数不清；让一颗代表更多（cell 调大）")
    base = min(26.0, h * .07)
    k = (h - base - 2) / most
    each = cell * k
    wide = min(step * .66, 170, max(each * 2.4, 40))
    if wide < 24 or each < 7 or k * min(values) < 3:
        raise AbacusError("珠子太小，看不清；少放几串、把 box 放大，或者别把相差太多的数放在一起")
    foot, out = y + h - base - 1, []
    for i, v in enumerate(values, 1):
        mid = x + step * (i - .5)
        _stand(paper, mid, foot, min(wide * 1.25, step - 8), base)
        pile(paper, mid, foot, wide, v * k, each=each, color=RED if i == focus else BUTTER)
        out.append((mid, foot - v * k))
    return out


def counted(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (RED, WALNUT), apart: bool = True) -> None:
    """``count`` beads on a frame, ten to a wire. The first ``lit`` are in the first colour and pushed to the left, the others to
    the right; without ``apart`` they all stay together."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise AbacusError("要 1–100 颗，拨过去的不能比一共的多")
    rows, across = math.ceil(count / 10), min(count, 10)
    slot = across + (1.6 if apart and 0 < lit < count else .5)
    side = min(w / (slot + 1.1), h / (rows * .92 + .95), 120)
    if side < 13:
        raise AbacusError("珠子太小，数不清；把 box 放大")
    edge, line = side * .4, side * .92
    iw, ih = slot * side, rows * line + side * .1
    x0, y0 = x + (w - iw) / 2, y + (h - ih) / 2
    ring = rect(x0 - edge, y0 - edge, iw + 2 * edge, ih + 2 * edge, side * .16) - rect(x0, y0, iw, ih)
    paper.rect(x0 - 1, y0 - 1, iw + 2, ih + 2, DEEP)
    for r in range(rows):
        mid = y0 + side * .05 + line * (r + .5)
        paper.rect(x0, mid - side * .05, iw, side * .1, CANE)
        first, here = r * 10, min(10, count - r * 10)
        for c in range(here):
            on = first + c < lit
            left = x0 + side * .06 + side * c if on or not apart or lit >= count or lit == 0 else x0 + iw - side * .06 - side * (here - c)
            bead(paper, left + side / 2, mid, side * .84, side * .9, colors[0] if on else colors[1])
    put(paper, ring, WOOD)
    put(paper, ring - ring.move(0, -side * .09), WOOD_DARK)
    put(paper, ring - ring.move(0, side * .06), WOOD_LIGHT)


def moved(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A small frame for each step with ``count`` beads on its rod; one more is pushed up to the beam every time and the newest at
    ``focus`` is red. After it none has moved yet."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise AbacusError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise AbacusError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .72, h * .66)
    edge = wide * .10
    bar = wide * .10
    each = min((h - 2 * edge - bar) / (count + 1.4), wide * .40)
    if wide < 40 or each < 9:
        raise AbacusError("地方太小，珠子看不清；把 box 放大")
    high = 2 * edge + bar + each * (count + 1.4)
    top, out = y + (h - high), []
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        inner = rect(mid - wide / 2 + edge, top + edge, wide - 2 * edge, high - 2 * edge)
        ring = rect(mid - wide / 2, top, wide, high, edge * .5) - inner
        put(paper, inner, DEEP)
        _rod(paper, mid, top + edge, top + high - edge, max(4.0, wide * .06))
        put(paper, ring, WOOD)
        put(paper, ring - ring.move(0, -edge * .28), WOOD_DARK)
        under = top + edge + bar
        paper.rect(mid - wide / 2 + edge, top + edge, wide - 2 * edge, bar, BRASS)
        up = i if i <= now else 0
        for j in range(count):
            near = j < up
            at = under + each * (j + .5) if near else top + high - edge - each * (count - j - .5)
            bead(paper, mid, at, min(wide - 2 * edge - 6, each * 2.1), each, RED if near and i == focus else BUTTER if near else WALNUT)
        out.append((mid, top))
    return out


__all__ = ["AbacusError", "BUTTER", "CREAM", "DEEP", "GOLD", "GREEN", "RED", "SHADE", "WALNUT", "bead", "counted", "counting_frame", "moved", "pile", "strung"]
