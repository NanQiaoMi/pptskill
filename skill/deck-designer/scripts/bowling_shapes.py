"""Bowling: a pin is a thing to do, and it is done when it lies down.

``pin`` stands or lies at any angle, ``ball`` rolls, ``lane`` is the wooden floor under both. ``lined`` compares numbers by the
height of the pins, ``rack`` counts those that fell and those that still stand, and ``knocked`` puts one more down at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, curve, oval, poly, put, rect
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

NIGHT, DEEP, CURTAIN, WHITE, YELLOW = "#1B2470", "#121846", "#232E86", "#FFFFFF", "#FFD84D"
FLOOR, BOARD, EDGE, SHADE = "#E9A858", "#F3BD73", "#A86A2B", "#B87734"
IVORY, IVORY_DARK, STRIPE, STRIPE_DARK = "#FFFDF6", "#CFD2E6", "#E5284A", "#A9152F"
SKY, SKY_DARK = "#A9C4FF", "#7893D8"
VIOLET, VIOLET_DARK, VIOLET_LIGHT, HOLE = "#7A45E8", "#4519A3", "#B79BFF", "#240A63"
PINK, PINK_DARK = "#FF4F6E", "#B32448"
DARK = {IVORY: IVORY_DARK, SKY: SKY_DARK, PINK: PINK_DARK}
WIDE = .33  # how wide a pin is for its height


class BowlingError(ValueError):
    """The pins cannot stand like this; the message says what to change."""


def _body() -> Shape:
    """A pin one high, its foot on (0, 0)."""
    side = [(.105, 0), (.13, -.095), (.157, -.26), (.165, -.365), (.143, -.504), (.091, -.643), (.066, -.73), (.078, -.826), (.087, -.896), (.066, -.965), (0, -1)]
    right = curve(side, False, 5)
    top = min(y for _, y in right)
    right = [(x, y / -top) for x, y in right]
    return poly([*right, *[(-x, y) for x, y in right[::-1][1:]]])


_PIN = _body()


def pin(paper, x: float, foot: float, tall: float, turn: float = 0.0, *, color: str = IVORY, shade: str | None = None) -> None:
    """A pin ``tall`` high whose foot stands on (x, foot); ``turn`` (radians, clockwise) tips it over. ``shade`` is the colour of
    its shadow on the floor, or None."""
    size = lambda s: Shape(s.path.transform(tall, 0, 0, tall, 0, 0))  # noqa: E731
    body, dark = size(_PIN), DARK.get(color) or mix(color, "#1B2470", .25)
    if shade:
        if abs(turn) > .3:
            put(paper, body.turn(turn).move(x + tall * .026, foot + tall * .07), shade)
        else:
            put(paper, oval(x + tall * .22, foot, tall * .37, tall * .055), shade)
    sheet = Turned(paper, x, foot, 1, turn)
    put(sheet, body, color)
    put(sheet, body - body.move(-tall * .055, 0), dark)
    band, dim = (IVORY, "#F7C3CC") if color == PINK else (STRIPE, STRIPE_DARK)
    for y in (-.75, -.68):
        put(sheet, body & rect(-tall, y * tall, 2 * tall, tall * .04), band)
        put(sheet, body & rect(tall * .035, y * tall, tall, tall * .04), dim)


def ball(paper, x: float, y: float, r: float, *, turn: float = 0.0, shade: str | None = SHADE, rush: int = 0) -> None:
    """A ball around (x, y), its shadow below; ``rush`` draws that many streaks behind it."""
    for i in range(rush):
        long = (1.35, 2.15, 1.7, 2.15)[i % 4] * r
        put(paper, rect(x - r * .5 - long, y + r * (-.54 + 1.0 * i / max(rush - 1, 1)), long, r * .08, r * .04), "#FFDDA6")
    if shade:
        put(paper, oval(x + r * .3, y + r * .95, r * 1.12, r * .17), shade)
    body = oval(x, y, r, sides=56)
    put(paper, body, VIOLET)
    put(paper, body - oval(x - r * .18, y - r * .2, r * 1.03, sides=56), VIOLET_DARK)
    put(paper, blob([(x + a * r, y + b * r) for a, b in ((-.70, -.23), (-.50, -.59), (-.20, -.79), (-.41, -.48), (-.59, -.16))], 5), VIOLET_LIGHT)
    c, s = math.cos(turn), math.sin(turn)
    for a, b, q in ((.16, -.46, .125), (.48, -.30, .125), (.18, -.09, .15)):
        put(paper, oval(x + (a * c - b * s) * r, y + (a * s + b * c) * r, q * r, q * r * .92, 22), HOLE)


def lane(paper, y: float, *, middle: float = 900, color: str = FLOOR, board: str = BOARD) -> None:
    """The wooden floor from ``y`` down; its boards run away towards (middle, y)."""
    paper.rect(0, y, 1280, 720 - y, color)
    deep = (720 - y) / 288
    page = rect(0, y, 1280, 720 - y)
    for i in range(-15, 15, 2):
        near = 58 + 92 * deep
        put(paper, poly([(middle + i * 58, y), (middle + (i + 1) * 58, y), (middle + (i + 1) * near, 720), (middle + i * near, 720)]) & page, board)
    paper.rect(0, y, 1280, 9, EDGE)


def curtain(paper, floor: float, left: float = 600) -> None:
    """Folds of the curtain behind the lane, from ``left`` to the right edge."""
    x = left
    while x < 1290:
        put(paper, poly([(x, 0), (x + 46, 0), (x + 40, floor), (x - 6, floor)]) & rect(0, 0, 1280, floor), CURTAIN)
        x += 112


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def lined(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pin for each number, exactly as high as the number is large; all stand on the lower edge of ``box`` and the one that
    matters is pink. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise BowlingError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall = min(h - 12, (step - 10) / WIDE)
    if tall < 60 or tall * min(values) / most < 22:
        raise BowlingError("瓶子太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    foot, sheets, out = y + h - 10, [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        pin(sheet, mid, foot, high, color=PINK if i == focus else IVORY)
        sheets.append(sheet)
        out.append((mid, foot - high))
    paper.rect(x, foot, w, 10, EDGE)
    side_by_side(paper, sheets)
    return out


def rack(paper, count: int, down: int, box: Box, *, colors: tuple[str, str] = (IVORY, SKY), across: int | None = None) -> None:
    """``count`` pins in rows; the first ``down`` have fallen, the others stand. With ``down`` negative nothing has fallen and that
    many of them, from the first, are in the second colour. ``across`` is how many stand in a row."""
    x, y, w, h = box
    pale, down = max(0, -down), max(0, down)
    if not 1 <= count <= 100 or down > count or pale > count:
        raise BowlingError("要 1–100 个，倒了的不能比一共的多")
    ratio = 1.02 if down else .46
    high, across = max((min(w / n / ratio, h / math.ceil(count / n) / 1.12, 250), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    if high < 26:
        raise BowlingError("瓶子太小，数不清；把 box 放大")
    rows, sheets = math.ceil(count / across), []
    x0, y0 = x + (w - across * high * ratio) / 2, y + (h - rows * high * 1.12) / 2
    for i in range(count):
        row, col = divmod(i, across)
        sheet, mid, foot = Print(), x0 + high * ratio * (col + .5), y0 + high * 1.12 * (row + 1) - high * .06
        if i < down:
            pin(sheet, mid - high * .48, foot - high * .19, high * .97, math.pi / 2 - .06)
        else:
            pin(sheet, mid, foot, high, color=colors[1] if i < pale else colors[0])
        sheets.append(sheet)
    side_by_side(paper, sheets)


def knocked(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A pin for each step: those before ``focus`` lie down, the one at ``focus`` is just being hit and is pink, the others still
    stand. Without ``focus`` all of them lie."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise BowlingError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise BowlingError("focus 是第几步，从 1 数起")
    step = w / count
    high = min(h - 8, step, 380)
    if high < 60:
        raise BowlingError("地方太小，瓶子看不清；把 box 放大")
    foot, sheets, out = y + h - 4, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        if focus is None or i < focus:
            pin(sheet, mid - high * .48, foot - high * .19, high * .97, math.pi / 2 - .06)
            top = foot - high * .36
        elif i == focus:
            r = high * .19
            pin(sheet, mid + high * .02, foot - high * .015, high * .92, .24, color=PINK)
            ball(sheet, mid - r * 1.62, foot - r, r, shade=None)
            top = foot - high * .92
        else:
            pin(sheet, mid, foot, high)
            top = foot - high
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


__all__ = ["BowlingError", "CURTAIN", "DEEP", "FLOOR", "IVORY", "NIGHT", "PINK", "SHADE", "SKY", "WHITE", "YELLOW", "ball", "curtain", "knocked", "lane", "lined",
           "pin", "rack", "side_by_side"]
