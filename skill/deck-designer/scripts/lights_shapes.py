"""Traffic lights: green goes, red waits.

``signal`` is one set of lights, ``car`` waits for it. ``towers`` compares numbers by how high a set of lights is, ``lamps`` counts what
may go and what must wait, and ``crossing`` puts one set of lights at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

DUSK, DEEP, WHITE, GO, ROAD, KERB = "#22335C", "#17233F", "#FFFFFF", "#5DF0A0", "#101829", "#5B6C94"
CASE, CASE_DARK, FACE, PLATE, HOOD, POLE, POLE_DARK, TOWN, PANE = "#FFC43D", "#C98A10", "#20283E", "#2C3C66", "#0E1424", "#8D9ABD", "#5F6D94", "#2F4470", "#4A6296"
RED, AMBER, GREEN = "#FF5A4F", "#FFB52E", "#3EDC84"
ORDER = ("red", "amber", "green")
ON = {"red": RED, "amber": AMBER, "green": GREEN}
OFF = {"red": "#6B2A33", "amber": "#6A5426", "green": "#1F5A40"}
BLUE, CORAL, IVORY, VIOLET = "#3E8BFF", "#FF8A4A", "#F4F6FF", "#B06BFF"
SIDES = {BLUE: "#2560BF", CORAL: "#C75A22", IVORY: "#B9C3DE", VIOLET: "#7A3FC0"}


class LightsError(ValueError):
    """The lights cannot do this; the message says what to change."""


def lamp(paper, x: float, y: float, r: float, color: str, *, on: bool = True, hood: bool = False) -> None:
    """One lamp in ``color`` ("red", "amber", "green"), lit or not."""
    if color not in ON:
        raise LightsError("灯只有 red、amber、green 三种")
    main = ON[color] if on else OFF[color]
    whole = oval(x, y, r, sides=max(20, min(60, int(r) + 14)))
    put(paper, whole, main)
    put(paper, whole - whole.move(-r * .08, -r * .12), mix(main, "#0E1424", .32))
    if r >= 9:
        put(paper, oval(x - r * .36, y - r * .40, r * .27, r * .15, 18, math.radians(-38)), mix(main, "#FFFFFF", .75 if on else .28))
    if hood:
        rim = oval(x, y, r * 1.24, sides=44) - oval(x, y + r * .14, r * 1.12, sides=44)
        put(paper, rim & rect(x - 2 * r, y - 2 * r, 4 * r, 1.9 * r), HOOD)


def arrow(paper, x: float, y: float, k: float = 1.0) -> None:
    """The arrow in a green lamp, 64 wide at ``k`` = 1."""
    put(paper, poly([(x + u * k, y + v * k) for u, v in ((-34, -9), (-2, -9), (-2, -28), (30, 0), (-2, 28), (-2, 9), (-34, 9))]), "#0C4A2A")


def signal(paper, x: float, foot: float, k: float = 1.0, *, on: str | None = "green", pole: float = 120, points: bool = False, shade: str | None = None) -> None:
    """A set of lights on its pole, the middle on ``x``; 208 wide and 462 + ``pole`` high at ``k`` = 1. ``on`` is the lamp that is lit,
    ``points`` puts the arrow in the green one."""
    if on is not None and on not in ON:
        raise LightsError("on 只能是 red、amber、green 或者不亮")
    p, top = Turned(paper, x, foot, k), -462 - pole
    if pole > 0:
        put(p, rect(-16, -pole - 20, 32, pole + 20), POLE)
        put(p, rect(4, -pole - 20, 12, pole + 20), POLE_DARK)
        put(p, rect(-46, -14, 92, 14, 5), POLE_DARK)
    case = rect(-104, top, 208, 462, 40)
    if shade:
        put(p, case.move(12, 16), shade)
    put(p, case, CASE)
    put(p, case - case.move(-12, -10), CASE_DARK)
    put(p, rect(-86, top + 18, 164, 420, 30), FACE)
    for i, color in enumerate(ORDER):
        y = top + 90 + i * 138
        if on == color:
            put(p, oval(-4, y, 65, sides=48), mix(ON[color], FACE, .62))
        lamp(p, -4, y, 56, color, on=on == color, hood=True)
    if points:
        arrow(p, -2, top + 366)


def car(paper, x: float, foot: float, k: float = 1.0, *, color: str = BLUE, flip: bool = False) -> None:
    """A small car, 224 wide and 134 high at ``k`` = 1, its middle on ``x``, driving to the right."""
    if color not in SIDES:
        raise LightsError("车只有蓝、橙、白、紫四种颜色")
    p, dark = Turned(paper, x, foot, k, flip=flip), SIDES[color]
    put(p, drawn("M-76 -78L-48 -126Q-42 -134 -30 -134H34Q46 -134 54 -124L80 -78Z"), color)
    put(p, drawn("M-56 -82L-36 -118Q-34 -122 -28 -122H-4V-82Z") | drawn("M6 -82V-122H30Q38 -122 43 -116L62 -82Z"), "#CFE6FF")
    body = rect(-112, -84, 224, 58, 20)
    put(p, body, color)
    put(p, body & rect(-120, -46, 240, 40), dark)
    put(p, rect(92, -72, 20, 14, 6), "#FFF3B0")
    put(p, rect(-112, -72, 12, 16, 5), RED)
    put(p, rect(-8, -70, 20, 5, 2), dark)
    for u in (-60, 60):
        put(p, oval(u, -26, 26, sides=30), "#0B1122")
        put(p, oval(u, -26, 13, sides=20), "#C6D0E6")
        put(p, oval(u, -26, 5, sides=12), POLE_DARK)


def road(paper, y: float, x0: float = 0, x1: float = 1280, foot: float = 720) -> None:
    """A road from ``y`` down, with its kerb and its broken line."""
    put(paper, rect(x0, y, x1 - x0, foot - y), ROAD)
    put(paper, rect(x0, y, x1 - x0, 9), KERB)
    if foot - y > 70:
        marks = join(rect(a, y + 74, 84, 8, 3) for a in range(int(x0) - 30, int(x1), 150))
        put(paper, marks & rect(x0, y, x1 - x0, foot - y), "#DCE4F7")


def town(paper, foot: float, houses: Sequence[tuple[float, float, float]]) -> None:
    """Houses in the dark: left edge, width, height."""
    put(paper, join(rect(x, foot - h, w, h) for x, w, h in houses), TOWN)
    put(paper, join(rect(x + 14 + i * 26, foot - h + 18 + j * 34, 12, 16) for x, w, h in houses for i in range(int((w - 14) // 26)) for j in range(int((h - 30) // 34)) if (i * 5 + j * 3 + int(x)) % 4), PANE)


def towers(paper, values: Sequence[float], box: Box, *, focus: int | None = None, color: str = "green") -> list[Point]:
    """A set of lights for each number, exactly as high as the number is large; the lamps of the one at ``focus`` are lit in
    ``color``. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise LightsError("要 2–7 个大于 0 的数")
    most, step, foot, tall = max(values), w / len(values), y + h - 10, h - 10
    wide = min(step * .56, 124)
    if wide < 30 or tall * min(values) / most < wide * .62:
        raise LightsError("灯箱太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, room = [], [], tall - 2.2 * wide * .085
    each = room / max(1, int(room / (wide * .72)))  # the lamps stand as close in every one, so that they can be compared too
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        case, edge = rect(mid - wide / 2, foot - high, wide, high, wide * .2), wide * .085
        put(sheet, case, CASE if focus in (None, i) else POLE)
        put(sheet, case - case.move(-edge * .6, -edge * .5), CASE_DARK if focus in (None, i) else POLE_DARK)
        put(sheet, rect(mid - wide / 2 + edge, foot - high + edge, wide - 2.3 * edge, high - 2.2 * edge, wide * .14), FACE)
        inside = Trimmed(sheet, (mid - wide / 2, foot - high + edge * 1.4, wide, high - edge * 1.4))
        for j in range(math.ceil((high - 2.2 * edge) / each)):
            lamp(inside, mid - edge * .15, foot - edge * 1.2 - each * (j + .5), min(wide * .30, each * .40), color, on=focus in (None, i))
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), KERB)
    return out


def lamps(paper, count: int, lit: int, box: Box, *, colors: tuple[str | None, str | None] = ("green", None), across: int | None = None) -> list[Point]:
    """``count`` lamps on a board, the first ``lit`` in the first colour, the rest in the second; None is a lamp that is off. Returns
    their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise LightsError("要 1–100 盏，算数的不能比一共的多")
    if any(c is not None and c not in ON for c in colors):
        raise LightsError("灯只有 red、amber、green 三种，None 是不亮")
    spots, wide, _ = grid(count, box, 1.0, 150, across)
    if wide < 18:
        raise LightsError("灯太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet, color = Print(), colors[0] if i < lit else colors[1]
        put(sheet, rect(a - wide * .46, b - wide * .46, wide * .92, wide * .92, wide * .2), PLATE)
        if color:
            lamp(sheet, a, b, wide * .36, color)
        else:
            put(sheet, oval(a, b, wide * .36, sides=30), "#4B5C88")
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def crossing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A set of lights for each step: green where it is done, amber at ``focus``, red where it is still to come. Returns the middle of
    each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise LightsError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise LightsError("focus 是第几步，从 1 数起")
    step = w / count
    k = min(step * .70 / 208, (h - 10) / 552)
    if k < .16:
        raise LightsError("地方太小，红绿灯看不清；把 box 放大")
    foot, sheets, out = y + (h + 552 * k) / 2 - 5, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        signal(sheet, mid, foot, k, on="green" if focus is None or i < focus else "amber" if i == focus else "red", pole=90)
        sheets.append(sheet)
        out.append((mid, foot - 552 * k))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), KERB)
    return out


def speed(paper, x: float, y: float, k: float = 1.0) -> None:
    """Three lines behind something that drives to the right."""
    put(paper, join(stroke([(x - (44 + 10 * (i % 2)) * k, y + i * 24 * k), (x, y + i * 24 * k)], 7 * k) for i in range(3)), WHITE)


__all__ = ["BLUE", "CORAL", "DEEP", "DUSK", "GO", "IVORY", "KERB", "LightsError", "VIOLET", "WHITE", "arrow", "car", "crossing", "lamp", "lamps", "road", "side_by_side", "signal", "speed", "towers", "town"]
