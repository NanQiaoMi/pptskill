"""A car park seen from above: what is full, who takes up a place and which car leaves first.

``car`` draws one, ``bay`` the painted lines of one place, ``row`` a line of places with cars in them, ``tree`` and ``arrow`` go
with it. ``queues`` compares numbers by how long the lines of cars are, ``lot`` counts places and cars, and ``leaving`` lets one
car drive away at every step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import blob, flatten, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

ASPHALT, DARK, SHADE, LINE, WHITE, YELLOW = "#555B6B", "#3F4554", "#3A4050", "#F3F0E6", "#FFFFFF", "#FFCF3D"
GRASS, KERB, GLASS = "#3E8F5A", "#C9CCD1", "#26303F"
SUN, CLOUD, RED = "#F6B81A", "#F4F1E8", "#E5402F"
PAINTS = (RED, CLOUD, "#2F7BD9", SUN, "#20A38B", "#8C5BD0", "#F0793A", "#B4BBC8", "#E98BB0", "#58B8E8")
LONG, WIDE = 170.0, 82.0
UP, RIGHT, DOWN, LEFT = 0.0, math.pi / 2, math.pi, -math.pi / 2


class ParkingError(ValueError):
    """The cars do not fit like this; the message says what to change."""


@functools.lru_cache(maxsize=256)
def _drawn(color: str, kind: int, plain: bool) -> Print:
    """One car around (0, 0), its nose up: 0 a plain roof, 1 a longer one, 2 a number plate on it, 3 a roof rack."""
    sheet, t, w = Print(), -LONG / 2, WIDE
    dark, light, fine = mix(color, "#0B0F1C", .28), mix(color, "#FFFFFF", .35), 2 if plain else 4
    for s in (-1, 1):
        put(sheet, blob([(s * w * .46, -LONG * .17), (s * w * .62, -LONG * .165), (s * w * .61, -LONG * .115), (s * w * .46, -LONG * .125)], 2), dark)
    side = [(w * .30, t + 3), (w * .46, t + 16), (w * .5, t + 44), (w * .48, 0), (w * .5, LONG * .28), (w * .47, LONG * .45), (w * .3, LONG * .5)]
    body = blob([(0, t), *side, *[(-x, y) for x, y in side[::-1]]], fine)
    put(sheet, body, color)
    put(sheet, body - body.move(-7, 0), dark)
    if not plain:
        put(sheet, (body - body.move(5, 0)) - (body - body.move(2, 0)), light)
        for s in (-1, 1):
            put(sheet, stroke([(s * w * .20, t + 12), (s * w * .27, -LONG * .20)], 2.2, round_ends=False), dark)
    back = .40 if kind == 1 else .36
    put(sheet, blob([(-w * .37, -LONG * .20), (0, -LONG * .235), (w * .37, -LONG * .20), (w * .41, 0), (w * .38, LONG * back - 6), (0, LONG * back), (-w * .38, LONG * back - 6), (-w * .41, 0)], fine), GLASS)
    roof = blob([(-w * .29, -LONG * .075), (0, -LONG * .095), (w * .29, -LONG * .075), (w * .31, LONG * .08), (w * .28, LONG * .235), (0, LONG * .25), (-w * .28, LONG * .235), (-w * .31, LONG * .08)], fine)
    put(sheet, roof, color)
    put(sheet, roof - roof.move(-6, 0), dark)
    if not plain:
        put(sheet, poly([(-w * .24, -LONG * .115), (-w * .05, -LONG * .125), (-w * .13, -LONG * .205), (-w * .29, -LONG * .19)]), "#6E8AA6")
        for s in (-1, 1):
            put(sheet, rect(min(s * w * .30, s * w * .41), LONG * .08 - 2, w * .11, 4), color)
    for s in (-1, 1):
        put(sheet, blob([(s * w * .27, t + 6), (s * w * .41, t + 13), (s * w * .43, t + 25), (s * w * .33, t + 15)], 2), "#FFF6CF")
        put(sheet, rect(s * w * .34 - 9, LONG * .455, 18, 6), "#6E0B14" if color == RED else "#A8121F")
    if kind == 2 and not plain:
        put(sheet, rect(-22, 20, 44, 16, 4), "#2B3140")
        put(sheet, rect(-18, 23, 36, 10, 2), WHITE)
    if kind == 3 and not plain:
        put(sheet, join(rect(k - 2.5, -LONG * .05, 5, LONG * .26, 2) for k in (-14, 0, 14)), dark)
    flatten(sheet)
    return sheet


def _shade(paper, x: float, y: float, long: float, turn: float, color: str) -> None:
    ring, k = [(-.30, -.485), (.30, -.485), (.47, -.40), (.5, .30), (.46, .46), (.30, .5), (-.30, .5), (-.46, .46), (-.5, .30), (-.47, -.40)], long / LONG
    Turned(paper, x + 9 * k, y + 12 * k, k, turn).fill([(a * WIDE, b * LONG) for a, b in ring], color)


def car(paper, x: float, y: float, color: str = RED, long: float = LONG, turn: float = UP, *, kind: int = 0, shadow: str | None = SHADE) -> None:
    """A car around (x, y), ``long`` from nose to tail; its nose points up and ``turn`` turns it clockwise."""
    k = long / LONG
    if shadow:
        _shade(paper, x, y, long, turn, shadow)
    sheet = Turned(paper, x, y, k, turn)
    for tint, shapes in _drawn(color, kind, long < 75).layers:
        for shape in shapes:
            sheet.fill(shape, tint)


def bay(paper, x: float, y: float, w: float, h: float, color: str = SUN, floor: str = ASPHALT, width: float = 8) -> None:
    """The place that is meant: a coloured frame painted inside its lines."""
    put(paper, rect(x, y, w, h, width * .8), color)
    put(paper, rect(x + width, y + width, w - 2 * width, h - 2 * width, width * .5), floor)


def tree(paper, x: float, y: float, r: float = 42) -> None:
    def crown(dx: float, dy: float, k: float):
        turns = [i * math.tau / 7 for i in range(7)]
        return join([oval(x + dx, y + dy, r * .6 * k), *(oval(x + dx + math.cos(t) * r * .55 * k, y + dy + math.sin(t) * r * .55 * k, r * .55 * k, sides=24) for t in turns)])

    put(paper, crown(8, 10, 1), "#2F6B47")
    put(paper, crown(0, 0, 1), "#4CAB69")
    put(paper, crown(-r * .17, -r * .19, .68), "#74C983")


def arrow(paper, x: float, y: float, long: float = 78, turn: float = RIGHT, color: str = "#7C8292") -> None:
    """An arrow painted on the road, its middle on (x, y)."""
    k = long / 78
    Turned(paper, x, y, k, turn).fill([(-9, 39), (-9, -7), (-22, -7), (0, -39), (22, -7), (9, -7), (9, 39)], color)


def row(paper, x: float, y: float, places: float, pitch: float, deep: float, cars: Sequence[str | None], *, turn: float = UP, line: str = LINE,
        width: float = 5, long: float | None = None, floor: str | None = None, shadow: str | None = SHADE, first: int = 0, back: bool = True) -> None:
    """``places`` places side by side from (x, y), each ``pitch`` wide and ``deep``; a place with ``None`` is empty. The painted
    ground is exactly ``places`` times ``pitch`` wide, so a part of a place is allowed at the end."""
    wide = places * pitch
    if floor:
        paper.rect(x, y, wide, deep, floor)
    marks = [rect(x + min(i * pitch, wide) - width / 2, y, width, deep) for i in range(math.ceil(places - 1e-9) + 1)]
    put(paper, join([*marks, *([rect(x - width / 2, (y + deep if turn == DOWN else y) - width / 2, wide + width, width)] if back else [])]), line)
    span = long or min(deep * .86, pitch * .84 * LONG / WIDE)
    across = abs(math.sin(turn)) > .5
    size, sheets = min(pitch * .90, deep * .84 * LONG / WIDE) if across else span, []
    for i, color in enumerate(cars):
        if color:
            if shadow:
                _shade(paper, x + pitch * (i + .5), y + deep / 2, size, turn, shadow)
            sheet = Print()
            car(sheet, x + pitch * (i + .5), y + deep / 2, color, size, turn, kind=(i * 3 + first) % 4, shadow=None)
            sheets.append(sheet)
    side_by_side(paper, sheets)


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Cars that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for one in rows:
            if one and one[0][0] == color:
                for shape in one.pop(0)[1]:
                    paper.fill(shape, color)


def queues(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None, floor: str = "#6A7183", shadow: str | None = SHADE) -> list[Point]:
    """A line of cars for each number, one car is ``cell``; the ground it stands on is exactly as long as the number is large.
    Returns the right end of each and its middle."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ParkingError("要 2–7 个大于 0 的数")
    most, step = max(values), h / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 12)
    if most / cell > 20:
        raise ParkingError("车太多，数不清；让一辆代表更多（cell 调大）")
    pitch = min(w / (most / cell), step * .80 * LONG / WIDE)
    deep = min(step * .86, pitch * WIDE / LONG * 1.16)
    if pitch < 26 or deep < 14:
        raise ParkingError("车太小，看不清；少放几行，或者把 box 放大")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, n = Print(), y + step * (i - .5), v / cell
        row(sheet, x, mid - deep / 2, n, pitch, deep, [SUN if i == focus else CLOUD] * math.floor(n + 1e-9), turn=RIGHT, floor=floor, width=max(2, pitch * .03), shadow=shadow, back=False)
        sheets.append(sheet)
        out.append((x + n * pitch, mid))
    side_by_side(paper, sheets)
    return out


def lot(paper, count: int, taken: int, box: Box, *, first: Sequence[str] = PAINTS, rest: str | None = None, across: int | None = None, shadow: str | None = SHADE) -> list[Box]:
    """``count`` places in rows, cars in the first ``taken`` of them; the others are empty, or hold cars of the colour ``rest``.
    Returns every place as a box."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= taken <= count:
        raise ParkingError("要 1–100 个车位，停着的不能比一共的多")
    fit = lambda n: min(w / n, (h - 6) / math.ceil(count / n) / 1.98, 150)  # noqa: E731
    across = across or max(range(1, count + 1), key=lambda n: (round(fit(n), 3), -n))
    pitch = min(fit(across), (w - 6) / across)
    if pitch < 17:
        raise ParkingError("车位太小，数不清；把 box 放大")
    rows, deep = math.ceil(count / across), pitch * 1.98
    left, top = x + (w - across * pitch) / 2, y + (h - rows * deep) / 2
    sheets, places = [], []
    for r in range(rows):
        sheet, n = Print(), min(across, count - r * across)
        paints = [first[(r * across + c) % len(first)] if r * across + c < taken else rest for c in range(n)]
        row(sheet, left, top + r * deep, n, pitch, deep, paints, width=max(1.6, pitch * .05), shadow=shadow, first=r)
        sheets.append(sheet)
        places += [(left + c * pitch, top + r * deep, pitch, deep) for c in range(n)]
    side_by_side(paper, sheets)
    return places


def leaving(paper, count: int, box: Box, *, focus: int | None = None, shadow: str | None = SHADE) -> list[Point]:
    """One place for each step: before ``focus`` the cars have left, at ``focus`` one is driving out and after it they still stand."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ParkingError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ParkingError("focus 是第几步，从 1 数起")
    cell, now = w / count, focus or count
    long = min(h / 1.62, cell * .66 * LONG / WIDE)
    if long < 40:
        raise ParkingError("地方太小，车看不清；把 box 放大")
    wide, deep, sheets, out = long * WIDE / LONG * 1.42, long * 1.12, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + cell * (i - .5)
        row(sheet, mid - wide / 2, y + 3, 1, wide, deep, [], width=max(3, long * .03))
        if i < now:
            put(sheet, join(rect(mid + s * wide * .22 - long * .02, y + deep * .12, long * .04, h * .97 - deep * .12) for s in (-1, 1)), DARK)
        elif i == now:
            car(sheet, mid, y + h - long * .5 - long * .1, SUN, long, DOWN, kind=2, shadow=shadow)
        else:
            car(sheet, mid, y + 3 + deep / 2, PAINTS[(i * 3 + 1) % 7 if (i * 3 + 1) % 7 != 3 else 4], long, DOWN, kind=i % 4, shadow=shadow)
        sheets.append(sheet)
        out.append((mid, y + 3))
    side_by_side(paper, sheets)
    return out


__all__ = ["ASPHALT", "CLOUD", "DARK", "DOWN", "GRASS", "KERB", "LEFT", "LINE", "PAINTS", "ParkingError", "RED", "RIGHT", "SHADE", "SUN", "UP",
           "WHITE", "YELLOW", "arrow", "bay", "car", "leaving", "lot", "queues", "row", "side_by_side", "tree"]
