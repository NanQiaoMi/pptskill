"""Washing on a line: what still drips is not done, what is dry can come in.

``hang`` pegs a garment on a rope and lets it drip, ``basket`` holds what is dry or not hung yet. ``towels`` compares numbers by how
far each towel hangs down, ``socks`` counts those that are dry, and ``drying`` lets one drop less fall at every step.
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, curve, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

BLUE, PALE, INK, RED, WHITE = "#A9DDF6", "#E9F6FD", "#17325C", "#B0122A", "#FFFFFF"
ROPE, PEG, PEG_DARK, PEG_LINE, DROP = "#8C5A35", "#F2B33D", "#BC7F18", "#7A4B12", "#2F7FD0"
HILL, HILL_DARK, STRAW, STRAW_DARK, STRAW_LINE = "#7CC66B", "#4FA552", "#D9A05B", "#B0763A", "#8E5A28"
ORANGE, NAVY, SUN, ROSE, MINT, SNOW, CREAM = "#FF7043", "#2F5BC7", "#FFC93C", "#E8466F", "#36B39A", "#FFFFFE", "#FFF3DF"
DARK = {ORANGE: "#CF4A22", NAVY: "#1F3F96", SUN: "#DE9C12", ROSE: "#B42650", MINT: "#20816E", SNOW: "#D5DEEA"}


class LaundryError(ValueError):
    """The washing cannot hang like this; the message says what to change."""


def _tee() -> tuple[Shape, list[tuple[Shape, str]]]:
    return drawn("M-60 0Q0 34 60 0L118 34L92 92L66 78V208Q0 218 -66 208V78L-92 92L-118 34Z"), [(rect(-90, 112, 180, 24), CREAM), (rect(-90, 146, 180, 10), "#E23B4E")]


def _shirt() -> tuple[Shape, list[tuple[Shape, str]]]:
    body = drawn("M-60 0L-26 -4L0 19L26 -4L60 0L120 52L105 215L72 212L74 95V284Q0 296 -74 284V95L-72 212L-105 215L-120 52Z")
    collar = [(drawn("M-28 -6L0 21L-22 45L-48 0Z"), "#A8E5D8"), (drawn("M28 -6L0 21L22 45L48 0Z"), "#A8E5D8")]
    return body, [(rect(-3.5, 17, 7, 285), "#20816E"), *collar, (rect(24, 90, 36, 40, 4), "#20816E"), *[(oval(0, y, 4, sides=12), WHITE) for y in (64, 107, 150, 193, 236)]]


def _dress() -> tuple[Shape, list[tuple[Shape, str]]]:
    body = drawn("M-46 0H-28Q0 44 28 0H46L52 84Q58 100 60 116L116 268Q58 290 0 284Q-58 290 -116 268L-60 116Q-58 100 -52 84Z")
    spots = ((-50, 150), (-10, 140), (34, 156), (-74, 204), (-28, 190), (16, 200), (62, 214), (-50, 250), (0, 246), (44, 262), (-96, 254))
    return body, [(rect(-90, 92, 180, 20), CREAM), *[(oval(x, y, 7, sides=14), "#FFD5DE") for x, y in spots]]


def _shorts() -> tuple[Shape, list[tuple[Shape, str]]]:
    return drawn("M-58 0H58L72 128Q40 136 8 130L0 58L-8 130Q-40 136 -72 128Z"), [(rect(-90, 0, 180, 17), "#1F3F96"), (rect(-2, 14, 4, 46), "#1F3F96")]


def _sock() -> tuple[Shape, list[tuple[Shape, str]]]:
    return drawn("M-26 0H26V74Q26 88 38 98L62 118Q76 134 62 150Q46 164 26 152L-12 126Q-26 114 -26 96Z"), [(rect(-40, 16, 80, 13), CREAM), (rect(-40, 42, 80, 13), CREAM), (oval(60, 140, 30), CREAM)]


def _towel() -> tuple[Shape, list[tuple[Shape, str]]]:
    return rect(-66, 0, 132, 176, 5), [(rect(-90, y, 180, 12), "#E23B4E") for y in (124, 146)]


# what it is: how it is cut, its colour, how far apart its pegs are
GARMENTS = {"tee": (_tee, SUN, 108), "shirt": (_shirt, MINT, 104), "dress": (_dress, ROSE, 80), "shorts": (_shorts, NAVY, 104), "sock": (_sock, ORANGE, 40), "towel": (_towel, SNOW, 120)}
FALL = {1: ((.5, 40),), 2: ((.3, 30), (.68, 58)), 3: ((.24, 28), (.5, 58), (.76, 24)), 4: ((.2, 26), (.4, 58), (.6, 28), (.8, 60)), 5: ((.16, 26), (.33, 58), (.5, 28), (.67, 60), (.84, 26)), 6: ((.2, 26), (.5, 26), (.8, 26), (.2, 66), (.5, 66), (.8, 66))}


def drop(paper, x: float, y: float, k: float = 1.0) -> None:
    """A falling drop whose middle is at (x, y)."""
    put(paper, drawn(f"M{x} {y - 17 * k}C{x + 3 * k} {y - 6 * k} {x + 8 * k} {y} {x + 8 * k} {y + 6 * k}A{8 * k} {8 * k} 0 0 1 {x - 8 * k} {y + 6 * k}C{x - 8 * k} {y} {x - 3 * k} {y - 6 * k} {x} {y - 17 * k}Z", 4), DROP)


def peg(paper, x: float, y: float, turn: float = 0.0, k: float = 1.0) -> None:
    """A clothes peg on the rope at (x, y)."""
    sheet = Turned(paper, x, y, k, turn)
    body = rect(-7, -20, 14, 50, 4)
    put(sheet, body, PEG)
    put(sheet, body & rect(1, -30, 30, 80), PEG_DARK)
    put(sheet, rect(-7, -2, 14, 4), PEG_LINE)


def rope(paper, points: Sequence[Point], width: float = 7.0) -> list[Point]:
    """A rope through ``points``, from left to right; ``on`` finds a place on what this returns."""
    line = curve(points, False, 14)
    put(paper, stroke(line, width), ROPE)
    return line


def on(line: Sequence[Point], x: float) -> tuple[float, float]:
    """How high the rope is at ``x`` and how it slopes there (radians)."""
    i = max(1, min(len(line) - 1, bisect.bisect_left([p[0] for p in line], x)))
    (ax, ay), (bx, by) = line[i - 1], line[i]
    return ay + (by - ay) * (x - ax) / (bx - ax), math.atan2(by - ay, bx - ax)


def garment(paper, what: str, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, color: str | None = None) -> tuple[float, float, float, float]:
    """A garment whose upper edge is around (x, y); returns the box it fills."""
    if what not in GARMENTS:
        raise LaundryError("没有这件衣服；可以是 " + "、".join(GARMENTS))
    cut, usual, _ = GARMENTS[what]
    body, extras = cut()
    color = color or usual
    sheet = Turned(paper, x, y, k, turn)
    put(sheet, body, color)
    put(sheet, body - body.move(-13, -3), DARK.get(color, color))
    for shape, paint in extras:
        put(sheet, shape & body, paint)
    spots = [sheet.at(*p) for ring in body.rings() for p in ring]
    return min(p[0] for p in spots), min(p[1] for p in spots), max(p[0] for p in spots), max(p[1] for p in spots)


def hang(paper, what: str, x: float, line: Sequence[Point], k: float = 1.0, *, drops: int = 0, color: str | None = None, drip: float = 1.0) -> float:
    """A garment pegged on the rope at ``x``, ``drops`` (0–6) falling from it. Returns how low it hangs."""
    if not 0 <= drops <= 6:
        raise LaundryError("水滴是 0–6 滴")
    y, slope = on(line, x)
    x0, _, x1, low = garment(paper, what, x, y + 2, k, slope * .55, color=color)
    for u, v in FALL.get(drops, ()):
        drop(paper, x0 + (x1 - x0) * u, low + v * drip, drip)
    apart = GARMENTS[what][2] * k / 2
    for side in (-1, 1):
        px = x + side * apart
        peg(paper, px, *on(line, px), k=min(1.0, k * 1.15))
    return low


def meadow(paper) -> None:
    """Three clouds and the hills below."""
    for x, y, k in ((620, 90, 1), (1010, 64, .72), (160, -6, .8)):
        for shape in (oval(x, y, 70 * k, 34 * k), oval(x + 62 * k, y - 24 * k, 56 * k, 44 * k), oval(x + 126 * k, y, 72 * k, 32 * k), rect(x - 20 * k, y, 170 * k, 33 * k, 16)):
            put(paper, shape, WHITE)
    put(paper, blob([(-80, 800), (-60, 650), (180, 612), (460, 640), (760, 616), (1060, 636), (1340, 596), (1400, 800)]), HILL)
    put(paper, blob([(-80, 840), (-60, 696), (260, 668), (620, 692), (980, 664), (1360, 680), (1400, 840)]), HILL_DARK)


def basket(paper, x: float, foot: float, wide: float, *, colors: Sequence[str] = (NAVY, SUN, ROSE, SNOW), folded: bool = False) -> float:
    """A wicker basket standing on ``foot``; its washing is heaped up, or ``folded``. Returns how high it all is."""
    k = wide / 400
    sheet = Turned(paper, x, foot, k)
    if folded:
        top = -196
        for i, color in enumerate(colors):
            half = 158 - (i % 2) * 9
            put(sheet, rect(-half, top - 46, half * 2, 52, 18), color)
            put(sheet, rect(-half, top - 10, half * 2, 12, 6), DARK.get(color, color))
            top -= 46
    else:
        heap = [(-120, -222, 84, 62), (112, -226, 92, 66), (-8, -262, 104, 74), (62, -304, 66, 46), (-86, -290, 60, 44)]
        for (a, b, u, v), color in zip(heap, [*colors, *colors]):
            put(sheet, oval(a, b, u, v), color)
            put(sheet, oval(a, b, u, v) - oval(a - 12, b - 9, u, v), DARK.get(color, color))
        top = -350
    body = poly([(-190, -206), (190, -206), (158, 0), (-158, 0)])
    put(sheet, body, STRAW)
    for row in range(5):
        for col in range(-6, 7):
            put(sheet, rect(col * 34 - 13 + (17 if row % 2 else 0), -176 + row * 36, 24, 11, 5) & body, STRAW_DARK)
    put(sheet, body - poly([(-230, -210), (166, -210), (134, 2), (-230, 2)]), STRAW_DARK)
    put(sheet, rect(-204, -216, 408, 30, 13), STRAW_DARK)
    put(sheet, rect(-204, -216, 408, 14, 7), STRAW)
    for side in (-1, 1):
        put(sheet, rect(side * 120 - 30, -158, 60, 20, 10), STRAW_LINE)
    return foot + top * k


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def towels(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A towel for each number on one straight rope, hanging down exactly as far as the number is large; the one that matters is
    rose. Returns the middle of each and how low its hem is."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise LaundryError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    wide, line, longest = min(step * .66, 176), y + 22, h - 24
    if wide < 40 or longest * min(values) / most < 16:
        raise LaundryError("毛巾太小，看不清；少放几条、把 box 放大，或者别把相差太多的数放在一起")
    put(paper, rect(x, line - 3.5, w, 7, 3), ROPE)
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, long = Print(), x + step * (i - .5), longest * v / most
        color = ROSE if i == focus else SNOW
        body = rect(mid - wide / 2, line, wide, long)
        put(sheet, body, color)
        put(sheet, rect(mid + wide / 2 - 9, line, 9, long), DARK[color])
        band = min(11, long * .13)
        for up in (1.8, 3.6):
            put(sheet, rect(mid - wide / 2, line + long - band * up, wide, band), CREAM if i == focus else NAVY)
        for side in (-1, 1):
            peg(sheet, mid + side * (wide / 2 - 14), line, k=min(1, long / 40))
        sheets.append(sheet)
        out.append((mid, line + long))
    side_by_side(paper, sheets)
    return out


def socks(paper, count: int, dry: int, box: Box, *, colors: tuple[str, str] = (ORANGE, NAVY), across: int | None = None, wet: bool = True) -> None:
    """``count`` socks on as many ropes as they need; the first ``dry`` are dry, the others are in the second colour and drip.
    Without ``wet`` none of them drips."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= dry <= count:
        raise LaundryError("要 1–100 只，干了的不能比一共的多")
    k, across = max((min(w / n / 116, h / math.ceil(count / n) / 262, 1.1), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    if k < .16:
        raise LaundryError("袜子太小，数不清；把 box 放大")
    rows, sheets = math.ceil(count / across), []
    x0, y0 = x + (w - across * 116 * k) / 2, y + (h - rows * 262 * k) / 2
    for row in range(rows):
        put(paper, rect(x0, y0 + (row * 262 + 24) * k - 2.5, across * 116 * k, 5, 2), ROPE)
    for i in range(count):
        row, col = divmod(i, across)
        sheet, line = Print(), y0 + (row * 262 + 24) * k
        hang(sheet, "sock", x0 + (col * 116 + 40) * k, [(x - 99, line), (x + w + 99, line)], k, color=colors[i >= dry], drops=2 if wet and i >= dry else 0, drip=k)
        sheets.append(sheet)
    side_by_side(paper, sheets)


def drying(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A tee on the rope for each step, one drop less every time, the last one dry; the one at ``focus`` is yellow and after it
    there are only pegs."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise LaundryError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise LaundryError("focus 是第几步，从 1 数起")
    step = w / count
    k = min(step / 250, h / 330, 1.4)
    if k < .22:
        raise LaundryError("地方太小，衣服看不清；把 box 放大")
    line = y + (h - 330 * k) / 2 + 26 * k
    put(paper, rect(x, line - 3.5, w, 7, 3), ROPE)
    sheets, out = [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        if focus is None or i <= focus:
            hang(sheet, "tee", mid, [(x - 99, line), (x + w + 99, line)], k, drops=count - i, color=SUN if i == focus else SNOW, drip=k)
        else:
            for side in (-1, 1):
                peg(sheet, mid + side * 54 * k, line, k=min(1, k * 1.15))
        sheets.append(sheet)
        out.append((mid, line))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "GARMENTS", "INK", "LaundryError", "MINT", "NAVY", "ORANGE", "PALE", "RED", "ROSE", "SNOW", "SUN", "basket", "drop", "drying", "garment", "hang", "meadow",
           "on", "peg", "rope", "side_by_side", "socks", "towels"]
