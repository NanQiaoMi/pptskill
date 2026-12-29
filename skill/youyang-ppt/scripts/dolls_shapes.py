"""Nesting dolls: open one and there is another inside, a size smaller.

``doll`` draws one, ``lid`` an upper half that was taken off and ``opened`` a lower half with the next doll standing in it.
``line_up`` compares numbers by how tall the dolls are, ``crowd`` counts with small ones, ``opens`` goes one doll further in at
every step and ``ghost`` is the dashed outline of a doll that used to be bigger.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, curve, flatten, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PINK, FLOOR, SHADE, CREAM, INK, WINE = "#F7A9BC", "#E8708F", "#C9506F", "#FFF1E6", "#4A1028", "#9C0F27"
# coat, its dark side, scarf, flower
COATS = (("#C8203A", "#8E1230", "#FFD23F", "#1F5FBF"), ("#1F6FC4", "#154C90", "#FF9EB5", "#FFD23F"), ("#0E8F6E", "#0A6450", "#FFE08A", "#E23B4E"),
         ("#F2A71B", "#BF7A0B", "#1F6FC4", "#C8203A"), ("#7B3FA8", "#552877", "#FFB3C6", "#FFD23F"))
RED, BLUE, GREEN, GOLD, PLUM = range(5)
SIDE = ((0, 1), (.12, .985), (.205, .93), (.24, .85), (.232, .77), (.205, .705), (.235, .64), (.30, .55), (.345, .43), (.352, .31), (.33, .17), (.29, .055), (.265, 0))
WIDE = 0.71  # how wide a doll is when it is 1 high
CUT = 0.405  # how high up it comes apart
WAIST = 0.347  # half as wide as it is there


class DollsError(ValueError):
    """The dolls cannot stand like this; the message says what to change."""


def _body(h: float) -> Shape:
    right = curve([(a * h, -b * h) for a, b in SIDE], fine=5 if h > 130 else 2)
    return poly([(-x, y) for x, y in right[::-1]] + right[1:])


def _flower(sheet: Print, x: float, y: float, r: float, petal: str, core: str, leaf: str, zone: Shape, fine: bool) -> None:
    for s in (-1, 1):
        put(sheet, blob([(x, y + r * .4), (x + s * r * 1.25, y + r * .55), (x + s * r * 1.75, y + r * 1.35), (x + s * r * .8, y + r * 1.25)], 6 if fine else 2) & zone, leaf)
    turns = [math.radians(72 * i - 90) for i in range(5)]
    put(sheet, join(oval(x + math.cos(t) * r * .58, y + math.sin(t) * r * .58, r * .46, sides=20 if fine else 8) for t in turns) & zone, petal)
    if fine:
        put(sheet, join(oval(x + math.cos(t) * r * .5, y + math.sin(t) * r * .5, r * .17, sides=12) for t in turns) & zone, mix(petal, "#000000", .18))
    put(sheet, oval(x, y, r * .27, sides=20 if fine else 8) & zone, core)


def _head(sheet: Print, h: float, scarf: str, dark: str, zone: Shape, fine: bool) -> None:
    for s in (-1, 1):
        put(sheet, blob([(0, -.665 * h), (s * .09 * h, -.71 * h), (s * .135 * h, -.655 * h), (s * .085 * h, -.61 * h)], 6 if fine else 2) & zone, scarf)
        if fine:
            put(sheet, blob([(0, -.65 * h), (s * .03 * h, -.585 * h), (s * .075 * h, -.55 * h), (s * .055 * h, -.61 * h)]) & zone, mix(scarf, dark, .3))
    put(sheet, oval(0, -.655 * h, .032 * h, sides=16 if fine else 8), mix(scarf, "#000000", .12))
    face = oval(-.004 * h, -.83 * h, .158 * h, .142 * h, 48 if fine else 16)
    put(sheet, oval(-.004 * h, -.83 * h, .176 * h, .16 * h, 48 if fine else 16), scarf)
    put(sheet, face, "#FFE0C4")
    hair = face - oval(-.09 * h, -.775 * h, .115 * h, .135 * h, 40 if fine else 16, .49) - oval(.085 * h, -.775 * h, .115 * h, .135 * h, 40 if fine else 16, -.49)
    put(sheet, hair & rect(-h, -h, 2 * h, .2 * h), "#5A2A1A")
    for s in (-1, 1):
        eye = -.004 * h + s * .058 * h
        if fine:
            put(sheet, oval(eye + s * .028 * h, -.782 * h, .027 * h, .021 * h, 20), "#FF9C94")
            put(sheet, stroke([(eye - s * .022 * h, -.882 * h), (eye + s * .006 * h, -.881 * h), (eye + s * .028 * h, -.865 * h)], .008 * h, smooth=True, fine=3), "#5A2A1A")
        put(sheet, oval(eye, -.832 * h, (.0145 if fine else .019) * h, (.019 if fine else .024) * h, 16 if fine else 7), "#3A1B14")
        if fine:
            put(sheet, oval(eye - .004 * h, -.838 * h, .005 * h, sides=10), "#FFFFFF")
    put(sheet, blob([(-.028 * h, -.757 * h), (-.01 * h, -.768 * h), (-.004 * h, -.764 * h), (.004 * h, -.768 * h), (.022 * h, -.757 * h), (-.004 * h, -.738 * h)], 3 if fine else 1), "#D4283C")


@functools.lru_cache(maxsize=256)
def _drawn(h: float, coat: int, part: str, plain: bool = False) -> Print:
    """One doll with its foot on (0, 0): the whole of it, the ``top`` half or the front of the ``low`` one."""
    sheet, fine = Print(), h > 130 and not plain
    many = 56 if fine else 18  # sides of the big round shapes
    color, dark, scarf, petal = COATS[coat]
    leaf, body, seam = "#F2A71B" if coat == GREEN else "#2E9B6B", _body(h), -CUT * h
    petal = color if petal == scarf else petal
    zone = {"top": rect(-h, -1.1 * h, 2 * h, 1.1 * h + seam), "low": rect(-h, seam, 2 * h, -seam + 5) - (oval(0, seam, WAIST * .94 * h, WAIST * .145 * h, many) & rect(-h, seam, 2 * h, h)), "": rect(-h, -1.1 * h, 2 * h, 1.2 * h)}[part]
    if part == "top":
        put(sheet, oval(0, seam, WAIST * h, WAIST * .12 * h, many) & rect(-h, seam, 2 * h, h), dark)
    put(sheet, body & zone, color)
    put(sheet, (body - body.move(-.07 * h, 0)) & zone, dark)
    shine = (body - body.move(.05 * h, 0)) - (body - body.move(.022 * h, 0))
    if fine:
        put(sheet, shine & rect(-h, -.9 * h, 2 * h, .84 * h) & zone, mix(color, "#FFFFFF", .28))
    apron = oval(-.01 * h, -.33 * h, .215 * h, .265 * h, many)
    put(sheet, apron & zone, scarf)
    apron = oval(-.01 * h, -.33 * h, .198 * h, .248 * h, many)
    put(sheet, apron & zone, "#FFF3DC")
    if fine:
        put(sheet, (apron - apron.move(-.03 * h, -.005 * h)) & zone, mix("#FFF3DC", dark, .2))
    if part != "top":
        _flower(sheet, -.01 * h, -(.25 if part == "" else .19) * h, .085 * h, petal, scarf, leaf, zone, fine)
    if part == "":
        if fine:
            for s in (-1, 1):
                put(sheet, blob([(s * .05 * h, -.43 * h), (s * .13 * h, -.47 * h), (s * .12 * h, -.40 * h)], 4), leaf)
            put(sheet, oval(-.01 * h, -.455 * h, .035 * h, sides=20), color)
        put(sheet, body & rect(-h, seam - .004 * h, 2 * h, .008 * h), dark)
    if part != "low":
        _head(sheet, h, scarf, dark, zone, fine)
    if part != "top":
        put(sheet, body & rect(-h, -.045 * h, 2 * h, .05 * h), dark)
        put(sheet, body & rect(-h, -.058 * h, 2 * h, .013 * h), scarf)
    if part == "low":
        lip = (oval(0, seam + .009 * h, WAIST * h, WAIST * .17 * h, many) - oval(0, seam, WAIST * .94 * h, WAIST * .145 * h, many)) & rect(-h, seam, 2 * h, h)
        put(sheet, lip, mix(color, "#FFFFFF", .26))
    flatten(sheet)
    return sheet


def _lay(paper, sheet: Print, x: float, y: float) -> None:
    for color, shapes in sheet.layers:
        for shape in shapes:
            paper.fill([(x + a, y + b) for a, b in shape], color)


def ground(paper, x: float, foot: float, h: float, color: str = SHADE) -> None:
    """The shadow a doll stands in."""
    put(paper, oval(x + WAIST * .35 * h, foot - 2, WAIST * 1.25 * h, WAIST * .17 * h, 48), color)


def doll(paper, x: float, foot: float, h: float, coat: int = RED, shadow: str | None = None, plain: bool = False) -> None:
    """A whole doll, exactly ``h`` high, its foot on (x, foot); ``plain`` leaves out the small things."""
    if shadow:
        ground(paper, x, foot, h, shadow)
    _lay(paper, _drawn(round(h, 1), coat, "", plain), x, foot)


def lid(paper, x: float, foot: float, h: float, coat: int = RED, shadow: str | None = None) -> None:
    """The upper half of a doll that was ``h`` high, put down on its rim."""
    if shadow:
        ground(paper, x, foot, h * .98, shadow)
    _lay(paper, _drawn(round(h, 1), coat, "top"), x, foot + CUT * h)


def opened(paper, x: float, foot: float, h: float, coat: int = RED, inside: int | None = BLUE, shadow: str | None = None, size: float = .76) -> None:
    """The lower half of a doll that was ``h`` high; the next one, ``size`` as big, stands in it."""
    if shadow:
        ground(paper, x, foot, h, shadow)
    seam, dark = foot - CUT * h, COATS[coat][1]
    put(paper, oval(x, seam, WAIST * h, WAIST * .17 * h, 56), mix(dark, "#000000", .2))
    put(paper, oval(x, seam + .008 * h, WAIST * .94 * h, WAIST * .145 * h, 56), mix(dark, "#000000", .45))
    if inside is not None:
        _lay(paper, _drawn(round(h * size, 1), inside, ""), x, foot - .05 * h)
    _lay(paper, _drawn(round(h, 1), coat, "low"), x, foot)


def ghost(paper, x: float, foot: float, h: float, color: str = WINE, width: float = 5, dash: float = 16) -> None:
    """The dashed outline of a doll ``h`` high that is not there any more."""
    line = curve([(x + a * h, foot - b * h) for a, b in SIDE], fine=12)
    for side in (line, [(2 * x - a, b) for a, b in line]):
        run, piece, on = 0.0, [side[0]], True
        for a, b in zip(side, side[1:]):
            run += math.dist(a, b)
            piece.append(b)
            if run >= dash:
                if on:
                    put(paper, stroke(piece, width, round_ends=False), color)
                run, piece, on = 0.0, [b], not on


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Dolls that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def line_up(paper, values: Sequence[float], box: Box, *, focus: int | None = None, shadow: str | None = SHADE) -> list[Point]:
    """A doll for each number, exactly as tall as the number is large. Returns the middle of each and the top of its head."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise DollsError("要 2–7 个大于 0 的数")
    step = w / len(values)
    k = min(step * .92 / WIDE, h - 6) / max(values)
    if k * max(values) < 60 or k * min(values) < 12:
        raise DollsError("套娃太小，看不清；少放几只、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        if shadow:
            ground(paper, mid, y + h - 6, v * k * .8, shadow)
        doll(sheet, mid, y + h - 6, v * k, RED if i == focus else BLUE)
        sheets.append(sheet)
        out.append((mid, y + h - 6 - v * k))
    side_by_side(paper, sheets)
    return out


def crowd(paper, count: int, lit: int, box: Box, *, coats: tuple[int, int] = (RED, BLUE)) -> None:
    """``count`` small dolls in rows, from the front; the first ``lit`` of them wear the first coat."""
    x, y, w, h = box
    if not 1 <= count <= 80 or not 0 <= lit <= count:
        raise DollsError("要 1–80 只，挑出来的不能比一共的多")
    high, across = max((min(w / n / .80, h / math.ceil(count / n) / 1.04, 260), n) for n in range(1, count + 1))
    if high < 34:
        raise DollsError("套娃太小，数不清；把 box 放大")
    rows, sheets = math.ceil(count / across), []
    left, low = x + (w - across * high * .80) / 2, y + (h + rows * high * 1.04) / 2
    for i in range(count):
        row, col = divmod(i, across)
        sheet = Print()
        doll(sheet, left + high * .80 * (col + .5), low - row * high * 1.04 - high * .02, high, coats[0] if i < lit else coats[1], plain=count > 8)
        sheets.append(sheet)
    side_by_side(paper, sheets)


def opens(paper, count: int, box: Box, *, focus: int | None = None, shadow: str | None = SHADE) -> list[Point]:
    """One doll for each step, every one a size smaller: open, with the next inside, up to ``focus``; still shut after it."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise DollsError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise DollsError("focus 是第几步，从 1 数起")
    cell, less = w / count, .86
    big = min(cell * .94 / WIDE, h - 8)
    if big * less ** (count - 1) < 40:
        raise DollsError("地方太小，套娃看不清；把 box 放大")
    sheets, out = [], []
    for i in range(1, count + 1):
        sheet, mid, high = Print(), x + cell * (i - .5), big * less ** (i - 1)
        if shadow:
            ground(paper, mid, y + h - 6, high * .8, shadow)
        coat = RED if i == focus else BLUE
        if i <= (focus or count):
            opened(sheet, mid, y + h - 6, high, coat, GOLD)
            flatten(sheet)
        else:
            doll(sheet, mid, y + h - 6, high, coat)
        sheets.append(sheet)
        out.append((mid, y + h - 6 - high))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "COATS", "CREAM", "CUT", "DollsError", "FLOOR", "GOLD", "GREEN", "INK", "PINK", "PLUM", "RED", "SHADE", "WINE",
           "crowd", "doll", "ghost", "ground", "lid", "line_up", "opened", "opens", "side_by_side"]
