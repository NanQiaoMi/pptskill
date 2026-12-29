"""An old lift: the pointer says how far up it is, and a door that is open is where it has stopped.

``dial`` shows the floors and which one it is at, ``doorway`` opens as far as it is told, ``cat`` waits inside. ``shafts`` compares
numbers by how high each cabin has gone up, ``buttons`` counts the floors that are lit, and ``ride`` opens the doors one by one.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import blob, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PLUM, WINE, CREAM, LAMP, STRIPE = "#701845", "#4F0E30", "#FFF3DC", "#FFCB57", "#5F1338"
BRASS, BRASS_DARK, BRASS_LIGHT, PANEL, SEAM = "#E3B04B", "#A87820", "#FFDF8E", "#C9902F", "#7E560F"
LIGHT, WALL, BOARDS, FACE = "#FFF0CF", "#FBE0AC", "#B98652", "#FFF6E0"
RED, RED_DARK, OFF, OFF_DARK, NEEDLE = "#D32A3C", "#96182A", "#8E6417", "#6B480C", "#2A0A1B"
FLOOR, FLOOR_DARK, SKIRT = "#E9D7BF", "#C9AC8A", "#3A0A22"
FUR, PINK, EYE = "#3A2438", "#E77F95", "#FFD84D"


class ElevatorError(ValueError):
    """The lift cannot do this; the message says what to change."""


def hall(paper, y: float = 636, middle: float = 930) -> None:
    """Stripes on the wall and a tiled floor from ``y`` down."""
    for x in range(560, 1290, 120):
        put(paper, rect(x, 0, 3, y), STRIPE)
    put(paper, rect(0, y, 1280, 720 - y), FLOOR)
    page = rect(0, y, 1280, 720 - y)
    for i in range(-15, 15, 2):
        put(paper, poly([(middle + i * 110, y), (middle + (i + 1) * 110, y), (middle + (i + 1) * 180, 720), (middle + i * 180, 720)]) & page, FLOOR_DARK)
    put(paper, rect(0, y - 14, 1280, 28), SKIRT)


def cat(paper, x: float, foot: float, k: float = 1.0, *, shade: str | None = "#8F6236") -> None:
    """A black cat sitting on (x, foot), 196 high at ``k`` = 1."""
    p = Turned(paper, x, foot, k)
    if shade:
        put(p, oval(6, 0, 74, 9), shade)
    put(p, stroke([(44, -12), (80, -22), (84, -62), (68, -84)], 15, smooth=True), FUR)
    put(p, drawn("M-50 0Q-52 -84 -26 -116H26Q56 -80 52 0Z", 10), FUR)
    put(p, oval(0, -134, 47, 40), FUR)
    for s in (-1, 1):
        put(p, poly([(s * 45, -140), (s * 42, -196), (s * 8, -168)]), FUR)
        put(p, poly([(s * 38, -156), (s * 37, -182), (s * 20, -167)]), PINK)
        put(p, oval(s * 18, -138, 9, 10, 20), EYE)
        put(p, oval(s * 18, -138, 3, 8, 14), "#1A0E18")
        put(p, oval(s * 18, -6, 17, 6, 20), "#FFF6E6")
    put(p, poly([(-6, -122), (6, -122), (0, -115)]), PINK)
    put(p, blob([(-24, -88), (0, -96), (24, -88), (14, -40), (-14, -40)]), "#FFF6E6")


def doorway(paper, x: float, foot: float, wide: float, *, open: float = 1.0, frame: str = BRASS) -> Box:  # noqa: A002
    """A lift door ``wide`` between its posts, standing on ``foot``; ``open`` from 0 to 1. Returns the box of the opening."""
    if not 0 <= open <= 1:
        raise ElevatorError("open 是 0 到 1，0 是关着")
    k = wide / 376
    p = Turned(paper, x, foot, k)
    put(p, rect(-234, -420, 468, 420, 6), BRASS_DARK)
    put(p, rect(-228, -414, 450, 414, 4), frame)
    put(p, rect(-210, -398, 420, 398), BRASS_DARK)
    if open > 0:
        put(p, rect(-188, -380, 376, 380), LIGHT)
        put(p, poly([(-188, 0), (188, 0), (134, -52), (-134, -52)]), BOARDS)
        put(p, rect(-134, -380, 268, 328), WALL)
        put(p, rect(-1.5, -380, 3, 328), "#E2BE7E")
        put(p, rect(-134, -160, 268, 10, 5), BRASS_DARK)
        put(p, rect(-60, -380, 120, 12), "#FFFFFF")
    leaf = 188 * (1 - open * .52)
    if open >= 1:
        leaf = 34.0
    for s in (-1, 1):
        a = -188 if s < 0 else 188 - leaf
        door = rect(a, -380, leaf, 380)
        put(p, door, PANEL)
        inner = a + leaf if s < 0 else a  # the edge where the two leaves meet
        for j in range(5):
            put(p, (oval(inner, -10, 60 + j * 62, sides=64) - oval(inner, -10, 54 + j * 62, sides=64)) & door, BRASS_LIGHT)
        for q in range(1, 6):
            t = q * math.pi / 12
            put(p, stroke([(inner, -10), (inner + s * 420 * math.cos(t), -10 - 420 * math.sin(t))], 4, round_ends=False) & door, BRASS_LIGHT)
        put(p, rect(inner - 7 if s < 0 else inner, -380, 7, 380), SEAM)
    return x - 188 * k, foot - 380 * k, 376 * k, 380 * k


def dial(paper, x: float, y: float, r: float, *, floors: int = 6, at: int = 1) -> list[Point]:
    """The half-round dial above the door, its straight edge on ``y``; the pointer stands at floor ``at``. Returns where the figures
    1 to ``floors`` belong."""
    if not 2 <= floors <= 9 or not 1 <= at <= floors:
        raise ElevatorError("要 2–9 层，指针停在其中一层")
    k, above = r / 150, lambda extra: rect(x - 2 * r, y - 2 * r, 4 * r, 2 * r + extra)
    put(paper, oval(x, y, r + 16 * k, sides=80) & above(12 * k), BRASS_DARK)
    put(paper, oval(x, y, r + 10 * k, sides=80) & above(6 * k), BRASS)
    put(paper, oval(x, y, r, sides=80) & above(0), FACE)
    for i in range(1, floors):
        t = math.pi * i / floors
        put(paper, stroke([(x + r * math.cos(t), y - r * math.sin(t)), (x + (r - 20 * k) * math.cos(t), y - (r - 20 * k) * math.sin(t))], 3 * k, round_ends=False), BRASS_DARK)
    out = []
    for i in range(1, floors + 1):
        t = math.pi * (1 - (i - .5) / floors)
        out.append((x + r * .773 * math.cos(t), y - r * .773 * math.sin(t)))
    put(paper, oval(*out[at - 1], min(25 * k, r * .773 * math.pi / floors * .46)), RED)
    t = math.pi * (1 - (at - .5) / floors)
    ux, uy = math.cos(t), -math.sin(t)
    put(paper, poly([(x + uy * 9 * k, y - ux * 9 * k - 8 * k), (x + ux * 84 * k, y + uy * 84 * k), (x - uy * 9 * k, y + ux * 9 * k - 8 * k)]) & above(0), NEEDLE)
    put(paper, oval(x, y - 6 * k, 17 * k) & above(4 * k), NEEDLE)
    return out


def button(paper, x: float, y: float, r: float, *, lit: bool = True, color: str = FACE) -> None:
    """A round button; one that is lit glows in ``color``."""
    put(paper, oval(x, y, r), BRASS_DARK)
    if lit:
        put(paper, oval(x, y, r * .86), "#FFFFFF" if color == FACE else "#FF9AA2")
        put(paper, oval(x, y, r * .72), color)
    else:
        put(paper, oval(x, y, r * .86), OFF_DARK)
        put(paper, oval(x + r * .03, y + r * .05, r * .76), OFF)


def call(paper, x: float, y: float, k: float = 1.0, *, up: bool = True) -> None:
    """The plate beside the door, its button up or down lit."""
    p = Turned(paper, x, y, k)
    put(p, rect(-31, -62, 62, 124, 10), BRASS_DARK)
    put(p, rect(-28, -59, 56, 116, 8), BRASS)
    for s in (-1, 1):
        on = (s < 0) == up
        put(p, oval(0, s * 27, 19), FACE if on else OFF)
        put(p, poly([(-10, s * 27 - s * 6), (10, s * 27 - s * 6), (0, s * 27 + s * 11)]), RED if on else "#5A3C08")


def plant(paper, x: float, foot: float, k: float = 1.0) -> None:
    p = Turned(paper, x, foot, k)
    for turn, long in ((-46, 150), (-22, 190), (4, 210), (28, 184), (50, 140)):
        leaf = blob([(0, 0), (-20, -long * .5), (0, -long), (20, -long * .5)]).turn(math.radians(turn)).move(0, -78)
        put(p, leaf, "#2F9468" if turn % 4 else "#1F7550")
    put(p, poly([(-46, -92), (46, -92), (34, 0), (-34, 0)]), "#F3E3C8")
    put(p, poly([(12, -92), (46, -92), (34, 0), (8, 0)]), "#CDB48C")


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def shafts(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A shaft for each number with its cabin on top, exactly as high as the number is large; the one that matters is lit. Returns
    the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ElevatorError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    wide, tall, foot = min(step * .62, 150), h - 10, y + h - 10
    if wide < 36 or tall * min(values) / most < 18:
        raise ElevatorError("电梯井太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, storey = [], [], wide * .5
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        on, body = i == focus, rect(x + step * (i - .5) - wide / 2, foot - high, wide, high)
        put(sheet, body, BRASS)
        put(sheet, rect(mid - wide / 2 + 6, foot - high + 6, wide - 12, high - 6) & body, SKIRT)
        car = min(wide * 1.05, high)
        level = foot - storey
        while level > foot - high + car:
            put(sheet, rect(mid - wide / 2 + 6, level - 2, wide - 12, 4), BRASS_DARK)
            level -= storey
        put(sheet, rect(mid - wide / 2, foot - high, wide, car), RED if on else BRASS)
        edge = car * .1
        put(sheet, rect(mid - wide / 2 + edge, foot - high + edge * 1.4, wide - 2 * edge, car - edge * 2.4, 3), LIGHT if on else PANEL)
        put(sheet, rect(mid - 1.5, foot - high + edge * 1.4, 3, car - edge * 2.4), BRASS_DARK if on else SEAM)
        sheets.append(sheet)
        out.append((mid, foot - high))
    put(paper, rect(x, foot, w, 10), BRASS_DARK)
    side_by_side(paper, sheets)
    return out


def places(count: int, box: Box, across: int | None = None) -> tuple[list[Point], float, Box]:
    """Where ``count`` buttons go, how big they are, and the plate behind them."""
    x, y, w, h = box
    pitch, n = max((min((w - 20) / (n + .3), (h - 20) / (math.ceil(count / n) + .3), 130), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    if pitch < 20:
        raise ElevatorError("按钮太小，数不清；把 box 放大")
    rows = math.ceil(count / n)
    wide, high = pitch * (n + .3), pitch * (rows + .3)
    x0, y0 = x + (w - wide) / 2, y + (h - high) / 2
    return [(x0 + pitch * (i % n + .65), y0 + pitch * (i // n + .65)) for i in range(count)], pitch * .39, (x0, y0, wide, high)


def buttons(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (FACE, RED), across: int | None = None) -> list[Point]:
    """A brass plate with ``count`` buttons, the first ``lit`` of them glowing. With ``lit`` negative all glow and that many, from
    the first, in the second colour. Returns where they are."""
    pale, on = max(0, -lit), lit if lit >= 0 else count
    if not 1 <= count <= 100 or on > count or pale > count:
        raise ElevatorError("要 1–100 个，亮着的不能比一共的多")
    spots, r, (x, y, w, h) = places(count, box, across)
    edge = max(4.0, r * .16)
    put(paper, rect(x - edge, y - edge, w + 2 * edge, h + 2 * edge, r * .7), BRASS_DARK)
    put(paper, rect(x, y, w, h, r * .6), BRASS)
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        button(sheet, a, b, r, lit=i < on, color=colors[1] if i < pale else colors[0])
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def ride(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A door for each step: those done stand open, at ``focus`` the cat is inside, those to come are still shut."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ElevatorError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ElevatorError("focus 是第几步，从 1 数起")
    step = w / count
    wide = min(step * .72, (h - 6) / 420 * 376, 330)
    if wide < 60:
        raise ElevatorError("地方太小，电梯门看不清；把 box 放大")
    foot, sheets, out = y + (h + wide / 376 * 420) / 2, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        doorway(sheet, mid, foot, wide, open=1.0 if focus is None or i <= focus else 0.0, frame=RED if i == focus else BRASS)
        if i == (focus or count):
            cat(sheet, mid - wide * .01, foot - wide * .035, wide / 330)
        sheets.append(sheet)
        out.append((mid, foot - wide / 376 * 420))
    side_by_side(paper, sheets)
    return out


__all__ = ["BRASS", "CREAM", "ElevatorError", "FACE", "LAMP", "PLUM", "RED", "WINE", "button", "buttons", "call", "cat", "dial", "doorway", "hall", "places", "plant", "ride",
           "shafts", "side_by_side"]
