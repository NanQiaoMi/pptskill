"""A little freight train: a wagon that is coupled counts, one that stands by itself does not yet.

``engine`` pulls to the right, ``wagon`` carries one of five loads, ``link`` is the coupling between two of them. ``cargo`` compares
numbers by how high the crates are stacked, ``rakes`` counts loaded wagons, and ``shunt`` couples one more wagon at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import blob, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CREAM, APRICOT, INK, MADDER, SUNSET, HILL = "#FFE6BF", "#FFD59A", "#26324F", "#A81E2A", "#FFD28A", "#F6C48C"
RED, RED_DARK, IRON, STEEL, RAIL, BRASS, BRASS_DARK = "#D7373F", "#9C1F2C", "#2B3042", "#A9B3C4", "#5B6475", "#F4B93E", "#C5830E"
GROUND, GROUND_DARK, SLEEPER = "#D98E55", "#B96C3A", "#7A4022"
YELLOW, BLUE, GREEN, PURPLE, CORAL, PLAIN = "#F0B12E", "#2F6FC4", "#4A9E63", "#8A58B8", "#E9624A", "#C9B08C"
DARK = {YELLOW: "#C5830E", BLUE: "#1E4C93", GREEN: "#2F7446", PURPLE: "#623A8C", CORAL: "#B83F2B", RED: RED_DARK, PLAIN: "#9E8460"}
CRATE, CRATE_DARK, TAPE = "#C98B4F", "#9A6230", "#FFF0D2"
LOADS = ("tulips", "logs", "oranges", "boxes", "sheep", None)


class TrainError(ValueError):
    """The train cannot run like this; the message says what to change."""


def track(paper, y: float, *, x0: float = 0, x1: float = 1280, ground: bool = True) -> None:
    """Rails whose top is at ``y``, on sleepers; with ``ground`` earth down to the foot of the page."""
    if ground:
        put(paper, rect(x0, y, x1 - x0, 720 - y), GROUND)
        put(paper, rect(x0, y + 36, x1 - x0, 720 - y - 36), GROUND_DARK)
    n = int((x1 - x0) / 58)
    for i in range(n + 1):
        a = x0 + 8 + i * 58
        if a + 30 <= x1:
            put(paper, rect(a, y + 10, 30, 18 if ground else 9, 3), SLEEPER)
    put(paper, rect(x0, y, x1 - x0, 11), RAIL)
    put(paper, rect(x0, y, x1 - x0, 4), STEEL)


def hills(paper, y: float, sun: Point = (1010, 250)) -> None:
    put(paper, oval(*sun, 150, sides=72), SUNSET)
    put(paper, blob([(380, y), (560, y - 172), (760, y - 102), (960, y - 202), (1180, y - 122), (1400, y - 182), (1400, y + 66), (380, y + 66)]) & rect(0, 0, 1280, y), HILL)


def wheel(paper, x: float, rail: float, r: float, color: str = RED) -> None:
    y = rail - r
    put(paper, oval(x, y, r), IRON)
    put(paper, oval(x, y, r * .76), color)
    put(paper, oval(x, y, r * .76) - oval(x - r * .1, y - r * .14, r * .76), DARK.get(color, RED_DARK))
    for q in (0, 60, 120):
        put(paper, rect(x - r * .09, y - r * .72, r * .18, r * 1.44).turn(math.radians(q), x, y), CREAM)
    put(paper, oval(x, y, r * .24, sides=18), BRASS)


def _load(p, kind: str | None) -> None:
    """What a wagon 152 wide carries, standing on its rim at (0, 0) from left to right."""
    if kind == "logs":
        for a, b in ((32, -14), (76, -14), (120, -14), (54, -48), (98, -48)):
            put(p, oval(a, b, 23), "#8A4B27")
            put(p, oval(a, b, 17), "#EDBE86")
            put(p, oval(a, b, 11, sides=24) - oval(a, b, 8, sides=24), "#B97A45")
    elif kind == "oranges":
        for a, b in ((26, -8), (60, -10), (94, -8), (126, -8), (42, -36), (78, -38), (110, -34), (62, -62), (94, -62)):
            put(p, oval(a, b, 20, sides=28), "#F08A24")
            put(p, oval(a, b, 20, sides=28) - oval(a - 4, b - 5, 20, sides=28), "#C9620F")
            put(p, oval(a + 2, b - 18, 8, 4, 14, -.42), "#3E8E4E")
    elif kind == "boxes":
        for a, b, w, h, c in ((10, -62, 64, 70, CRATE), (80, -44, 62, 52, "#E3AC6C"), (30, -104, 54, 42, "#E3AC6C")):
            box = rect(a, b, w, h, 3)
            put(p, box, c)
            put(p, box - box.move(-10, 0), CRATE_DARK if c == CRATE else "#B57A40")
            put(p, rect(a + w / 2 - 6, b, 12, h), TAPE)
    elif kind == "sheep":
        for a, f in ((44, -1), (110, 1)):
            head = a + f * 22
            put(p, blob([(a - 40, -20), (a - 22, -44), (a, -50), (a + 24, -44), (a + 40, -20), (a + 26, 6), (a - 26, 6)]), "#FFFFFF")
            put(p, oval(head, -40, 14, 18, 26, f * .17), "#3A3346")
            for s in (-1, 1):
                put(p, oval(head + s * 13, -46, 9, 5, 14, -s * .35), "#3A3346")
                put(p, oval(head + s * 6, -60, 9, sides=18), "#FFFFFF")
                put(p, oval(head + s * 5, -43, 3, sides=10), "#FFFFFF")
    elif kind == "tulips":
        for a, h, c, d in ((24, 58, "#E8395A", "#B31E3E"), (52, 76, "#FFC93C", "#D99A12"), (80, 60, "#E8395A", "#B31E3E"), (106, 80, "#FF8FB0", "#D85F86"), (130, 56, "#FFC93C", "#D99A12")):
            put(p, rect(a - 2, -h, 5, h + 6), "#2F8A55")
            put(p, oval(a + 9, -h * .35, 5, 17, 16, .49), "#2F8A55")
            cup = drawn(f"M{a - 13} {-h - 24}L{a - 6} {-h - 15}L{a} {-h - 28}L{a + 6} {-h - 15}L{a + 13} {-h - 24}Q{a + 17} {-h + 8} {a} {-h + 8}Q{a - 17} {-h + 8} {a - 13} {-h - 24}Z")
            put(p, cup, c)
            put(p, cup - cup.move(-7, 0), d)


def wagon(paper, x: float, rail: float, color: str = BLUE, load: str | None = None, k: float = 1.0) -> None:
    """A wagon 152 across with its middle on ``x``, standing on ``rail``. ``load`` is one of ``LOADS``."""
    if load not in LOADS:
        raise TrainError("车上装的只能是 " + "、".join(str(q) for q in LOADS[:-1]) + "，或者空着")
    p = Turned(paper, x - 76 * k, rail, k)
    _load(Turned(p, 0, -128), load)
    body, dark = poly([(0, -122), (152, -122), (142, -38), (10, -38)]), DARK.get(color, RED_DARK)
    put(p, body, color)
    put(p, body - body.move(-12, 0), dark)
    put(p, rect(-5, -130, 162, 14, 4), dark)
    for q in (44, 74, 104):
        put(p, rect(q, -108, 5, 60), dark)
    put(p, rect(4, -44, 144, 13, 4), IRON)
    for q in (36, 116):
        wheel(p, q, 0, 25)


def link(paper, x0: float, x1: float, rail: float, k: float = 1.0) -> None:
    """The rod that couples two wagons."""
    put(paper, rect(x0, rail - 52 * k, x1 - x0, 9 * k, 4 * k), IRON)


def hook(paper, x: float, rail: float, way: int = 1, k: float = 1.0) -> None:
    """The open end of a coupling, waiting: a rod with a ring, to the right for 1 and to the left for -1."""
    put(paper, rect(min(x, x + way * 24 * k), rail - 52 * k, 24 * k, 9 * k, 4 * k), IRON)
    put(paper, oval(x + way * 30 * k, rail - 47.5 * k, 10 * k, sides=24) - oval(x + way * 30 * k, rail - 47.5 * k, 4.5 * k, sides=16), IRON)


def engine(paper, x: float, rail: float, k: float = 1.0, *, smoke: bool = False, flip: bool = False) -> None:
    """The locomotive, 270 across from its cab at ``x``; it looks to the right, or to the left with ``flip``."""
    p = Turned(paper, x, rail, k, flip=flip)
    if smoke:
        for a, b, r in ((202, -270, 24), (172, -316, 34), (118, -360, 44), (46, -396, 54)):
            put(p, oval(a, b, r) | oval(a - r * .8, b + r * .3, r * .66) | oval(a + r * .8, b + r * .25, r * .6), "#FFFFFF")
    put(p, rect(12, -52, 232, 18, 4), IRON)
    cab = rect(12, -230, 96, 186, 6)
    put(p, cab, RED)
    put(p, cab - cab.move(-10, 0), RED_DARK)
    put(p, rect(30, -204, 58, 60, 8), CREAM)
    put(p, poly([(30, -144), (30, -174), (60, -204), (82, -204)]), "#FFFFFF")
    put(p, rect(-2, -248, 124, 22, 8), IRON)
    boiler = rect(102, -152, 132, 102, 16)
    put(p, boiler, INK)
    put(p, boiler & rect(92, -144, 160, 14), "#53648E")
    put(p, boiler & rect(92, -76, 160, 40), "#18203A")
    for a in (136, 184):
        put(p, rect(a, -152, 9, 102), BRASS)
    put(p, oval(234, -102, 20, 54), BRASS)
    put(p, oval(238, -102, 13, 40), BRASS_DARK)
    put(p, rect(188, -200, 30, 52), INK)
    put(p, poly([(176, -230), (230, -230), (220, -196), (186, -196)]), RED)
    put(p, rect(172, -237, 62, 10, 4), RED_DARK)
    put(p, drawn("M130 -148V-166Q148 -190 166 -166V-148Z"), BRASS)
    put(p, poly([(228, -46), (274, -4), (216, -4)]), RED_DARK)
    for a, r in ((56, 40), (142, 30), (204, 30)):
        wheel(p, a, 0, r)
    put(p, rect(52, -40, 156, 9, 4), STEEL)


def crates(paper, mid: float, foot: float, wide: float, tall: float, each: float, color: str = CRATE) -> None:
    """Crates one on another, ``tall`` high together; what is left over is one lower crate on top."""
    k, dark = 0, RED_DARK if color == RED else CRATE_DARK
    while tall - k * each > .4:
        high = min(each, tall - k * each)
        box = rect(mid - wide / 2, foot - k * each - high, wide, high)
        put(paper, box, color)
        put(paper, box - box.move(-wide * .1, 0), dark)
        put(paper, rect(mid - wide * .07, foot - k * each - high, wide * .14, high), "#FFB9A8" if color == RED else TAPE)
        put(paper, rect(mid - wide / 2, foot - k * each - min(3.0, high), wide, min(3.0, high)), dark)
        k += 1


def cargo(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A flat wagon for each number; the crates on it are together exactly as high as the number is large. Returns the middle of
    each and the top of its crates."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TrainError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20, 50) if most / (ten * m) <= 8)
    wide = min(step * .84, 200)
    under = wide * .27 + 20
    tall = h - under
    each = tall * cell / most
    if wide < 44 or each < 14 or tall * min(values) / most < 6:
        raise TrainError("货箱太小，看不清；少放几节、把 box 放大，或者别把相差太多的数放在一起")
    foot, rail, sheets, out = y + tall, y + h - 20, [], []
    track(paper, rail, x0=x, x1=x + w, ground=False)
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        crates(sheet, mid, foot, wide * .66, tall * v / most, each, RED if i == focus else CRATE)
        put(sheet, rect(mid - wide / 2, foot, wide, wide * .09, 3), IRON)
        for s in (-1, 1):
            wheel(sheet, mid + s * wide * .29, rail, wide * .11)
        sheets.append(sheet)
        out.append((mid, foot - tall * v / most))
    for i in range(1, len(values)):
        link(paper, x + step * (i - .5) + wide / 2 - 2, x + step * (i + .5) - wide / 2 + 2, foot + wide * .045 + 52 - 4.5)
    side_by_side(paper, sheets)
    return out


def _small(paper, x: float, rail: float, wide: float, color: str, loaded: bool) -> None:
    """A wagon simple enough to be one of many, ``wide`` across."""
    k = wide / 100
    if loaded:
        put(paper, blob([(x - 38 * k, rail - 60 * k), (x - 30 * k, rail - 78 * k), (x - 4 * k, rail - 90 * k), (x + 26 * k, rail - 80 * k), (x + 38 * k, rail - 60 * k)], 4), "#6B4326" if color != PLAIN else "#8A6A44")
    body = poly([(x - 46 * k, rail - 66 * k), (x + 46 * k, rail - 66 * k), (x + 39 * k, rail - 18 * k), (x - 39 * k, rail - 18 * k)])
    put(paper, body, color)
    put(paper, body - body.move(-9 * k, 0), DARK.get(color, RED_DARK))
    for s in (-1, 1):
        put(paper, oval(x + s * 22 * k, rail - 12 * k, 12 * k, sides=20), IRON)
        put(paper, oval(x + s * 22 * k, rail - 12 * k, 5 * k, sides=10), BRASS)


def rakes(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (RED, PLAIN), across: int | None = 10, empty: bool = True) -> list[Point]:
    """``count`` wagons in rows on their rails, the first ``lit`` in the first colour and loaded; the others are empty unless told
    otherwise. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise TrainError("要 1–100 节，装了货的不能比一共的多")
    spots, wide, n = grid(count, box, 1.16, 230, across)
    if wide < 24:
        raise TrainError("车厢太小，数不清；把 box 放大")
    rail_at, left = lambda b: b + wide * .47, spots[0][0] - wide / 2  # noqa: E731
    for r in range(math.ceil(count / n)):
        here = min(n, count - r * n)
        rail = rail_at(spots[r * n][1])
        paper.rect(left, rail, here * wide, max(2.0, wide * .05), RAIL)
        paper.rect(left + wide * .5, rail - wide * .24, (here - 1) * wide, wide * .05, IRON)
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        _small(sheet, a, rail_at(b), wide * .92, colors[0] if i < lit else colors[1], i < lit or not empty)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def shunt(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One wagon for each step on the same track: those done are coupled and loaded, the one at ``focus`` is red and just coupled,
    those to come still stand by themselves, empty."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise TrainError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise TrainError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .80 / 162, (h - 20) / 242)
    if k < .26:
        raise TrainError("地方太小，车厢看不清；把 box 放大")
    rail = y + (h + 242 * k - 20) / 2
    track(paper, rail, x0=x, x1=x + w, ground=False)
    colors, loads = (YELLOW, BLUE, GREEN, PURPLE, CORAL, BLUE), ("tulips", "logs", "oranges", "boxes", "sheep", "logs")
    sheets, out = [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        done, half = i <= now, 76 * k
        wagon(sheet, mid, rail, RED if i == focus else colors[i - 1] if done else PLAIN, loads[i - 1] if done else None, k)
        sheets.append(sheet)
        out.append((mid, rail - 240 * k))
        if i < now:
            link(paper, mid + half - 4, mid + step - half + 4, rail, k)
        elif i < count:
            room = step - 2 * half
            if room > 46 * k:
                hook(paper, mid + half - 4, rail, 1, min(k, room / 60))
    side_by_side(paper, sheets)
    return out


__all__ = ["APRICOT", "BLUE", "BRASS", "CORAL", "CRATE", "CREAM", "GREEN", "INK", "LOADS", "MADDER", "PLAIN", "PURPLE", "RED", "TrainError", "YELLOW", "cargo", "crates",
           "engine", "hills", "hook", "link", "rakes", "shunt", "side_by_side", "track", "wagon", "wheel"]
