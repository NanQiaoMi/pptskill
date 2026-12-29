"""Packing: a suitcase holds only so much, and what does not fit stays at home.

``opened`` is an open case with up to nine things in it, ``closed`` stands on its wheels, ``item`` lays one thing down on its own.
``cases`` compares numbers by the height of the cases, ``rolls`` counts what is packed and which places are free, and ``packing``
puts one more layer in at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, drawn, oval, poly, put, rect
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

APRICOT, CREAM, INK, WINE, SHADOW = "#F79A52", "#FFE3C4", "#1A2C50", "#7A1206", "#D9772F"
SHELL, SHELL_DARK, LINING, LINING_DARK, SLOT, FOLD = "#1D3F73", "#122B54", "#F7E3C0", "#D8BC8B", "#E6CB9B", "#D3B481"
STEEL, STRAP, BUCKLE, WHEEL = "#8C95A8", "#C2452A", "#2B2F3E", "#232A3A"
RED, TEAL, BLUE, GOLD, PINK, PLUM, WHITE, SLATE = "#E8433F", "#2FA58E", "#4B74D9", "#FFC83A", "#F28BA8", "#8E5BD6", "#FFFFFF", "#343B4E"
DARK = {RED: "#AF2226", TEAL: "#1B7462", BLUE: "#2F4FA6", GOLD: "#D4950F", PINK: "#C75577", PLUM: "#6437A8", WHITE: "#CBD3E0", SLATE: "#1D2231", SHELL: SHELL_DARK}
LIGHT = {RED: "#FF9F93", TEAL: "#A2E3D5", BLUE: "#8FB0FF", GOLD: "#FFE59A", PINK: "#FFD0DC", PLUM: "#D6BDFF", WHITE: "#E3E8F0"}
TALL = 1.5  # how high a standing case is for its width


class SuitcaseError(ValueError):
    """It does not fit like this; the message says what to change."""


def _solid(paper, shape: Shape, color: str, shade: str | None, k: float = 7.0) -> None:
    if shade:
        put(paper, shape.move(5, 9), shade)
    put(paper, shape, color)
    put(paper, shape - shape.move(-k, -k), DARK.get(color) or mix(color, "#1A2C50", .3))


def _shirt(p, shade, color=RED) -> None:
    _solid(p, rect(-68, -73, 136, 146, 12), color, shade)
    put(p, rect(-54, -2, 106, 4, 2), DARK[color])
    put(p, poly([(-26, -73), (26, -73), (0, -43)]), LIGHT[color])


def _stripes(p, shade) -> None:
    body = rect(-138, -46, 276, 92, 14)
    _solid(p, body, BLUE, shade)
    for i in range(6):
        put(p, body & rect(-108 + i * 44, -46, 14, 92), LIGHT[BLUE])


def _book(p, shade) -> None:
    _solid(p, rect(-62, -88, 124, 176, 8), GOLD, shade)
    put(p, rect(-62, -88, 16, 176, 6), "#B87A06")
    put(p, rect(-28, -58, 70, 12, 4), "#7A4C00")
    put(p, rect(-28, -36, 48, 8, 4), "#7A4C00")


def _camera(p, shade) -> None:
    _solid(p, rect(-68, -44, 136, 104, 16) | rect(-32, -60, 56, 30, 8), SLATE, shade)
    put(p, rect(-68, -24, 136, 10), STEEL)
    for a, b, r, c in ((0, 12, 38, "#C9D0DC"), (0, 12, 29, "#141826"), (0, 12, 18, "#2E66B8"), (-8, 3, 6, "#CFE4FF"), (48, -32, 6, "#FF5D4A")):
        put(p, oval(a, b, r), c)


def _shoes(p, shade) -> None:
    sole = drawn("M-34 -84Q0 -104 32 -84Q44 -40 34 0Q30 20 32 54Q30 88 -2 90Q-32 88 -32 54Q-32 20 -38 0Q-46 -40 -34 -84Z")
    for x, flip in ((-41, False), (41, True)):
        one = Turned(p, x, 0, 1, 0, flip)
        _solid(one, sole, WHITE, shade, 6)
        put(one, oval(0, 56, 22, 25), "#7C5A3C")
        put(one, oval(1, 58, 17, 20), "#5A3E28")
        put(one, drawn("M-22 -34Q0 -46 22 -34L18 24Q0 30 -18 24Z"), RED)
        for y in (-24, -8, 8):
            put(one, rect(-19, y, 38, 6, 3), WHITE)


def _washbag(p, shade) -> None:
    _solid(p, rect(-51, -98, 102, 196, 20), PINK, shade)
    put(p, rect(-37, -66, 74, 8, 4), "#8E2B4C")
    put(p, rect(25, -72, 10, 34, 4), "#FFD66B")
    for x, y in ((-21, -16), (15, 2), (-17, 28), (19, 48), (-15, 70)):
        put(p, oval(x, y, 9, sides=16), LIGHT[PINK])


def _roll(p, shade, color=PLUM) -> None:
    body = rect(-139, -42, 278, 84, 42)
    _solid(p, body, color, shade)
    for i in range(5):
        put(p, body & rect(-93 + i * 52, -42, 18, 90), LIGHT[color])


def _towel(p, shade) -> None:
    body = rect(-139, -57, 278, 114, 16)
    if shade:
        put(p, body.move(5, 9), shade)
    put(p, body, "#F6F0E4")
    put(p, body - body.move(-7, -7), "#D2C6AE")
    for y in (-35, -13, 9, 31):
        put(p, rect(-119, y, 238, 7, 3), TEAL)


def _hat(p, shade) -> None:
    brim = oval(0, 0, 186, 84)
    if shade:
        put(p, oval(14, 22, 186, 84), shade)
    put(p, brim, "#F6CE74")
    put(p, brim - brim.move(0, -9), "#C99632")
    for k in (22, 48):
        put(p, oval(0, -4, 186 - k, 84 - k * .46) - oval(0, -4, 182 - k, 81 - k * .46), "#DDAE4C")
    crown = drawn("M-92 -6Q-90 -104 -46 -112Q0 -98 46 -112Q90 -104 92 -6Q0 34 -92 -6Z", 10)
    put(p, crown, "#FBDC8E")
    put(p, crown & blob([(40, -130), (110, -120), (120, 40), (30, 40), (58, -30)]), "#DDAE4C")
    put(p, crown & drawn("M-110 -40Q0 4 110 -40V-4Q0 36 -110 -4Z", 10), SHELL)


ITEMS = {"shirt": _shirt, "stripes": _stripes, "book": _book, "camera": _camera, "shoes": _shoes, "washbag": _washbag, "roll": _roll, "towel": _towel, "hat": _hat}
# where the nine things lie in the open case: what, x, y, size, colour
PLACES = (("shirt", -228, -149, 1, RED), ("shirt", -88, -149, .96, TEAL), ("stripes", -160, -18, 1, None), ("book", -236, 128, 1, None), ("camera", -90, 126, 1, None),
          ("shoes", 114, -124, 1, None), ("washbag", 257, -124, 1, None), ("roll", 169, 44, 1, None), ("towel", 169, 159, 1, None))


def item(paper, what: str, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, shade: str | None = SHADOW, color: str | None = None) -> None:
    """One thing lying around (x, y), ``turn`` in radians."""
    if what not in ITEMS:
        raise SuitcaseError("没有这件东西；可以是 " + "、".join(ITEMS))
    sheet = Turned(paper, x, y, k, turn)
    ITEMS[what](sheet, shade, **({"color": color} if color else {}))


def opened(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, packed: int = 9, shade: str | None = SHADOW) -> None:
    """An open suitcase, 648 wide and 500 high at ``k`` = 1, with the first ``packed`` (0–9) things in it."""
    if not 0 <= packed <= len(PLACES):
        raise SuitcaseError("一只箱子最多摆 9 件")
    sheet = Turned(paper, x, y, k, turn)
    halves = [rect(a, -250, 316, 500, 36) for a in (-324, 8)]
    if shade:
        for half in halves:
            put(sheet, half.move(16, 26), shade)
    for y0 in (-190, 120):
        put(sheet, rect(-12, y0, 24, 70, 5), STEEL)
    put(sheet, rect(320, -64, 20, 128, 9), SHELL_DARK)
    for a, half in zip((-324, 8), halves):
        inside = rect(a + 13, -237, 290, 474, 26)
        put(sheet, half, SHELL)
        put(sheet, half - half.move(-8, -8), SHELL_DARK)
        put(sheet, inside, LINING)
        put(sheet, inside - inside.move(0, 11), LINING_DARK)
    for what, a, b, size, color in PLACES[:packed]:
        item(sheet, what, a, b, size, shade=FOLD, color=color)
    for a in (-166, 166):
        put(sheet, rect(a - 9, -237, 18, 474), STRAP)
        put(sheet, rect(a - 16, -22, 32, 44, 6), BUCKLE)
        put(sheet, rect(a - 8, -12, 16, 24, 3), STEEL)


def closed(paper, x: float, foot: float, tall: float, *, color: str = SHELL, shade: str | None = None, bulging: bool = False) -> None:
    """A suitcase standing on its wheels at ``foot``, ``tall`` high up to the top of its handle; ``bulging`` with too much in it."""
    k = tall / 300
    sheet = Turned(paper, x, foot, k)
    dark = DARK.get(color) or mix(color, "#1A2C50", .3)
    if shade:
        put(sheet, oval(26, 0, 128, 13), shade)
    put(sheet, rect(-42, -300, 84, 60, 14) - rect(-30, -288, 60, 60, 8), BUCKLE)
    for a in (-1, 1):
        put(sheet, rect(a * 66 - 13, -20, 26, 20, 7), WHEEL)
    if bulging:
        for a, b, u, v, c in ((-104, -196, 40, 20, RED), (106, -150, 44, 22, TEAL), (-108, -96, 38, 18, GOLD), (100, -216, 34, 16, PINK)):
            put(sheet, oval(a, b, u, v), c)
            put(sheet, oval(a, b, u, v) - oval(a - 4, b - 6, u, v), DARK[c])
        body = blob([(-78, -254), (0, -262), (78, -254), (116, -190), (122, -120), (106, -36), (70, -12), (0, -8), (-70, -12), (-106, -36), (-122, -120), (-116, -190)])
    else:
        body = rect(-100, -254, 200, 244, 26)
    put(sheet, body, color)
    put(sheet, body - body.move(-13, -7), dark)
    for a in (-52, 0, 52):
        put(sheet, rect(a - 4, -226, 8, 188, 4) & body, dark)
    for b in (-196, -88):
        put(sheet, body & rect(-140, b, 280, 20), STRAP)
        put(sheet, body & (rect(-140, b, 280, 20) - rect(-140, b, 280, 15)), "#96311B")
        put(sheet, rect(-20, b - 6, 40, 32, 6), GOLD)
        put(sheet, rect(-10, b + 3, 20, 14, 3), "#96311B")


def rolled(paper, x: float, y: float, w: float, h: float, color: str = RED) -> None:
    """A rolled-up shirt with its upper left corner at (x, y)."""
    body = rect(x, y, w, h, h / 2)
    put(paper, body, color)
    put(paper, body - body.move(-w * .03, -h * .14), DARK[color])
    for i in (.3, .55):
        put(paper, body & rect(x + w * i, y, w * .09, h), LIGHT[color])


def tray(paper, x: float, y: float, w: float, h: float) -> Box:
    """One half of a case seen from above; returns the room inside."""
    rim = max(6.0, min(w, h) * .035)
    outer, inner = rect(x, y, w, h, rim * 2.6), rect(x + rim, y + rim, w - 2 * rim, h - 2 * rim, rim * 1.8)
    put(paper, outer, SHELL)
    put(paper, outer - outer.move(-rim * .5, -rim * .5), SHELL_DARK)
    put(paper, inner, LINING)
    put(paper, inner - inner.move(0, rim * .7), LINING_DARK)
    return x + rim * 2, y + rim * 2.4, w - 4 * rim, h - 4.4 * rim


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def cases(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A suitcase for each number, exactly as high as the number is large; all stand on the lower edge of ``box`` and the one that
    matters is red. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise SuitcaseError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall = min(h, (step - 14) * TALL * .98)
    if tall < 70 or tall * min(values) / most < 24:
        raise SuitcaseError("箱子太小，看不清；少放几只、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        closed(sheet, mid, y + h, tall * v / most, color=RED if i == focus else SHELL)
        sheets.append(sheet)
        out.append((mid, y + h - tall * v / most))
    side_by_side(paper, sheets)
    return out


def rolls(paper, count: int, packed: int, box: Box, *, colors: tuple[str, str] = (RED, TEAL), across: int | None = None) -> None:
    """A case with a place for each of ``count``; the first ``packed`` places hold a rolled-up shirt, the others are free. With
    ``packed`` negative all are taken and that many of them, from the first, are in the second colour."""
    x, y, w, h = box
    pale, full = max(0, -packed), packed if packed >= 0 else count
    if not 1 <= count <= 100 or full > count or pale > count:
        raise SuitcaseError("要 1–100 件，装进去的不能比一共的多")
    room = min(w, h) * .16
    one, across = max((min((w - room) / n / 1.8, (h - room) / math.ceil(count / n), 120), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    if one < 15:
        raise SuitcaseError("东西太小，数不清；把 box 放大")
    rows = math.ceil(count / across)
    wide, high = across * one * 1.8, rows * one
    rim = min((wide + room), (high + room)) * .035
    x0, y0, _, _ = tray(paper, x + (w - wide - 4 * rim) / 2, y + (h - high - 4.4 * rim) / 2, wide + 4 * rim, high + 4.4 * rim)
    sheets = []
    for i in range(count):
        row, col = divmod(i, across)
        sheet, a, b = Print(), x0 + (col + .06) * one * 1.8, y0 + (row + .12) * one
        if i < full:
            rolled(sheet, a, b, one * 1.8 * .88, one * .76, colors[1] if i < pale else colors[0])
        else:
            put(sheet, rect(a, b, one * 1.8 * .88, one * .76, one * .38), SLOT)
        sheets.append(sheet)
    side_by_side(paper, sheets)


def packing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A case for each step with one layer of clothes more every time, full at the last one; the layers at ``focus`` are red and
    the cases after it are still empty."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise SuitcaseError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise SuitcaseError("focus 是第几步，从 1 数起")
    step = w / count
    wide = min(step * .86, h / 1.24, 300)
    if wide < 70:
        raise SuitcaseError("地方太小，箱子看不清；把 box 放大")
    high = wide * 1.24
    top, sheets, out = y + (h - high) / 2, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        a, b, u, v = tray(sheet, mid - wide / 2, top, wide, high)
        layer = v / count
        for j in range(count):
            under = b + v - (j + 1) * layer
            if j < i and (focus is None or i <= focus):
                color = RED if i == focus else (TEAL, GOLD, BLUE)[j % 3]
                body = rect(a, under + layer * .07, u, layer * .86, layer * .24)
                put(sheet, body, color)
                put(sheet, body - body.move(-u * .03, -layer * .1), DARK[color])
                put(sheet, rect(a + u * .1, under + layer * .44, u * .74, layer * .08, layer * .04), LIGHT[color])
            else:
                put(sheet, rect(a, under + layer * .07, u, layer * .86, layer * .24), SLOT)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


__all__ = ["APRICOT", "BLUE", "CREAM", "GOLD", "INK", "ITEMS", "PINK", "PLUM", "RED", "SHADOW", "SHELL", "SuitcaseError", "TEAL", "WINE", "cases", "closed", "item", "opened",
           "packing", "rolled", "rolls", "side_by_side", "tray"]
