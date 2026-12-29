"""An octopus with eight hands: one thing in each.

``octopus`` holds as many things as it is told, ``pup`` is a small one to count. ``arms`` compares numbers by how high an arm reaches
out of the water, ``pups`` counts, and ``juggling`` puts more things in its hands at every step.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from cut_shapes import Shape, blob, curve, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

SEA, DEEP, WHITE, SUN, SAND, SAND_DARK, WEED, FOAM = "#0D6D80", "#0A4F60", "#FFFFFF", "#FFE76B", "#F3D79A", "#D9B66E", "#0B5A60", "#BDEFF2"
CORAL, CORAL_DARK, CORAL_LIGHT, BLUSH, EYE = "#FF6F4E", "#CF4128", "#FFB09A", "#FF9A82", "#3A1420"
PALE, PALE_DARK, SLATE = "#7FC3CF", "#5AA3B2", "#20304E"
SIDES = {CORAL: (CORAL_DARK, CORAL_LIGHT), PALE: (PALE_DARK, "#A9DAE2")}


class OctopusError(ValueError):
    """The octopus cannot do this; the message says what to change."""


def limb(points: Sequence[Point], thick: float, thin: float, fine: int = 8) -> tuple[Shape, list[Point], list[float]]:
    """An arm along ``points``, ``thick`` where it starts and ``thin`` at its round tip: its shape, its middle line, its half widths."""
    line = curve(points, False, fine)
    n = len(line) - 1
    half = [(thick + (thin - thick) * (i / n) ** .8) / 2 for i in range(n + 1)]
    pieces = [oval(*line[i], half[i], sides=16) for i in range(0, n + 1, 2)] + [oval(*line[n], half[n], sides=18)]
    sides = []
    for i, (px, py) in enumerate(line):
        (ax, ay), (bx, by) = line[max(0, i - 1)], line[min(n, i + 1)]
        long = math.hypot(bx - ax, by - ay) or 1
        u, v = (by - ay) / long * half[i], (ax - bx) / long * half[i]
        sides.append(((px + u, py + v), (px - u, py - v)))
    pieces += [poly([a[0], b[0], b[1], a[1]]) for a, b in zip(sides, sides[1:])]
    return join(pieces), line, half


def _arm(paper, points: Sequence[Point], thick: float, thin: float, color: str = CORAL, *, skip: int = 14, off: Point = (3, 5), foot: float = 1e6) -> None:
    dark, light = SIDES[color]
    shape, line, half = limb(points, thick, thin)
    shape = shape & rect(-1e6, -1e6, 2e6, 1e6 + foot) if foot < 1e6 else shape
    put(paper, shape, color)
    put(paper, shape - shape.move(-thick * .08, -thick * .14), dark)
    put(paper, join(oval(line[i][0] + off[0], line[i][1] + off[1], half[i] * .28, sides=10) for i in range(skip, len(line) - 3, 4)), light)


# ---------------------------------------------------------------- what it can hold; (x, y) is where the hand grips


def _mug(p) -> None:
    put(p, oval(34, -28, 20, sides=24) - oval(34, -28, 11, sides=20), WHITE)
    cup = drawn("M-34 -60H34L27 10H-27Z")
    put(p, cup, WHITE)
    put(p, cup - cup.move(-9, 0), "#CFE3E8")
    put(p, oval(0, -60, 34, 8, 28), "#7A4427")
    put(p, join(stroke([(u, -80), (u + 6, -94), (u - 2, -110)], 5, smooth=True, fine=3) for u in (-12, 12)), FOAM)


def _phone(p) -> None:
    q = Turned(p, 0, -34, 1, math.radians(-14))
    put(q, rect(-27, -50, 54, 100, 10), SLATE)
    put(q, rect(-21, -40, 42, 74, 3), "#8FE3FF")
    put(q, rect(-13, -28, 26, 8, 3) | rect(-13, -12, 18, 8, 3), WHITE)


def _mail(p) -> None:
    q = Turned(p, 0, -14, 1, math.radians(-8))
    put(q, rect(-46, -31, 92, 62, 5), WHITE)
    put(q, stroke([(-42, -27), (0, 8), (42, -27)], 6), "#E03E5A")


def _pencil(p) -> None:
    q = Turned(p, 0, -18, 1, math.radians(14))
    put(q, rect(-10, -52, 20, 82), "#FFD23F")
    put(q, rect(4, -52, 6, 82), "#D99A12")
    put(q, rect(-10, -66, 20, 16, 4), "#F0567A")
    put(q, poly([(-10, 30), (10, 30), (0, 54)]), "#F6D7A8")
    put(q, poly([(-4, 44), (4, 44), (0, 54)]), SLATE)


def _wrench(p) -> None:
    q = Turned(p, 0, -20, 1, math.radians(12))
    shape = (rect(-9, -30, 18, 96, 8) | oval(0, -42, 27, sides=28)) - rect(-10, -80, 20, 40)
    put(q, shape, "#E3EAF4")
    put(q, shape - shape.move(-6, 0), "#A9B6CB")


def _lens(p) -> None:
    q = Turned(p, 0, -50, 1, math.radians(18))
    put(q, rect(-7, 28, 14, 50, 6) | oval(0, 0, 36), SLATE)
    put(q, oval(0, 0, 27), "#D5F6FF")
    put(q, oval(-9, -9, 9, 5, 14, math.radians(-40)), WHITE)


def _bulb(p) -> None:
    put(p, oval(0, -46, 31) | poly([(-20, -26), (20, -26), (13, -4), (-13, -4)]), SUN)
    put(p, rect(-14, -6, 28, 20, 5), "#7F8DA8")
    put(p, oval(-11, -56, 8, 12, 14, math.radians(20)), WHITE)


def _flag(p) -> None:
    put(p, rect(-4, -112, 8, 124, 3), SLATE)
    cloth = drawn("M4 -110Q34 -124 62 -108T104 -108V-60Q84 -54 62 -62T4 -62Z")
    put(p, cloth, "#FFD23F")
    put(p, cloth - cloth.move(0, -8), "#D99A12")


THINGS: dict[str, Callable[[object], None]] = {"mug": _mug, "phone": _phone, "mail": _mail, "pencil": _pencil, "wrench": _wrench, "lens": _lens, "bulb": _bulb, "flag": _flag}


def hold(paper, kind: str, x: float, y: float, k: float = 1.0) -> None:
    """One of the eight things, gripped at (x, y)."""
    if kind not in THINGS:
        raise OctopusError(f"手里只能拿这几样：{'、'.join(THINGS)}")
    THINGS[kind](Turned(paper, x, y, k))


# Where the arms go, from the middle of the head; the first is the uppermost on the left, then around.
_REACH: tuple[tuple[Point, ...], ...] = (
    ((-90, 100), (-152, 170), (-232, 170), (-292, 110), (-304, 66)),
    ((-70, 120), (-132, 218), (-232, 236), (-332, 210), (-390, 160)),
    ((-40, 130), (-70, 260), (-146, 332), (-242, 346), (-296, 306)),
    ((-10, 140), (-2, 250), (-40, 330), (-100, 310), (-88, 262)),
    ((20, 140), (48, 260), (108, 326), (164, 290), (144, 244)),
    ((50, 130), (128, 230), (228, 302), (298, 266), (288, 214)),
    ((80, 110), (158, 170), (258, 170), (328, 110), (334, 64)),
    ((96, 80), (158, 90), (228, 20), (238, -70), (228, -120)),
)
_LAID = (3, 4, 2, 5, 1, 6, 0, 7)
KINDS = ("mug", "phone", "mail", "pencil", "wrench", "lens", "bulb", "flag")


def _head(p, color: str = CORAL, *, face: bool = True) -> None:
    dark, light = SIDES[color]
    head = blob([(-150, -60), (-120, -190), (0, -250), (122, -190), (152, -60), (120, 70), (104, 130), (0, 158), (-104, 130), (-120, 70)], 8)
    put(p, head, color)
    put(p, head - head.move(-14, -10), dark)
    put(p, blob([(-100, -150), (-60, -206), (-24, -216), (-64, -160), (-92, -108)]), light)
    if not face:
        return
    for u in (-58, 58):
        put(p, oval(u, 12, 38, 44), WHITE)
        put(p, oval(u - 6, 18, 20, 25, 28), EYE)
        put(p, oval(u - 13, 8, 7, sides=14), WHITE)
        put(p, oval(u * 1.72, 72, 20, 12, 20), BLUSH)
    put(p, stroke([(-26, 74), (0, 90), (26, 74)], 8, smooth=True, fine=4), "#8E2414")
    put(p, oval(66, -150, 12, 16, 18, .35) | oval(98, -112, 8, 11, 16, .35) | oval(42, -190, 7, 9, 14, .35), dark)


def octopus(paper, x: float, y: float, k: float = 1.0, *, holds: Sequence[str | None] = KINDS, plain: str | None = None) -> None:
    """The whole octopus, the middle of its head on (x, y): 790 wide and 620 high at ``k`` = 1 with what it holds. ``holds`` says what is
    in each hand, from the upper left around to the upper right; None is an empty hand."""
    if len(holds) != 8:
        raise OctopusError("八只手，holds 要写满 8 样，空着的写 None")
    p = Turned(paper, x, y, k)
    if plain:
        put(p, join([blob([(-150, -60), (-120, -190), (0, -250), (122, -190), (152, -60), (120, 70), (104, 130), (0, 158), (-104, 130), (-120, 70)], 8), *(limb(points, 62, 20)[0] for points in _REACH)]), plain)
        return
    for i in _LAID:
        _arm(p, _REACH[i], 62, 20)
    _head(p)
    for points, kind in zip(_REACH, holds, strict=True):
        if kind:
            hold(p, kind, *points[-1])


def pup(paper, x: float, foot: float, k: float = 1.0, *, color: str = CORAL) -> None:
    """A small octopus standing on ``foot``, 100 wide and 104 high at ``k`` = 1."""
    if color not in SIDES:
        raise OctopusError("小章鱼只有珊瑚红和浅蓝两种颜色")
    dark, light = SIDES[color]
    p = Turned(paper, x, foot, k)
    legs = join(stroke([(u * .5, -36), (u, -20), (u * 1.12, -7)], 14, smooth=True, fine=3) for u in (-38, -14, 14, 38))
    head = blob([(-36, -58), (-26, -92), (0, -104), (26, -92), (36, -58), (28, -30), (-28, -30)], 6)
    whole = legs | head
    put(p, whole, color)
    put(p, whole - whole.move(-4, -4), dark)
    put(p, oval(-17, -86, 9, 5, 12, -.8), light)
    if color == CORAL:
        put(p, oval(-13, -56, 9, sides=16) | oval(13, -56, 9, sides=16), WHITE)
        put(p, oval(-14, -54, 5, sides=12) | oval(12, -54, 5, sides=12), EYE)


def water(paper, x0: float, x1: float, y: float, foot: float, color: str = DEEP) -> None:
    """Water with small waves, from ``y`` down to ``foot``."""
    n = max(4, round((x1 - x0) / 56))
    wide = (x1 - x0) / n
    top = [(x0 + wide * i / 4, y + 5 - 5 * math.cos(math.pi * i / 2)) for i in range(n * 4 + 1)]
    put(paper, poly([*top, (x1, foot), (x0, foot)]), color)
    put(paper, poly([*top, *((a, b + 5) for a, b in reversed(top))]), FOAM)


def bubbles(paper, spots: Sequence[tuple[float, float, float]]) -> None:
    put(paper, join(oval(a, b, r) - oval(a, b, r - max(2.5, r * .26)) for a, b, r in spots), FOAM)


def seabed(paper, y: float = 640) -> None:
    put(paper, blob([(-140, y + 24), (200, y - 18), (460, y + 26), (760, y), (1060, y + 30), (1420, y - 12), (1420, y + 240), (-140, y + 240)], 8), SAND)
    put(paper, blob([(-140, y + 60), (300, y + 36), (700, y + 62), (1420, y + 38), (1420, y + 240), (-140, y + 240)], 8), SAND_DARK)


def weed(paper, x: float, foot: float, high: float) -> None:
    put(paper, stroke([(x, foot), (x - 14, foot - high * .35), (x + 14, foot - high * .7), (x, foot - high)], 16, smooth=True), WEED)


def arms(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """An arm out of the water for each number, its tip exactly as high as the number is large; the one at ``focus`` is coral, the
    others pale. Returns the middle of each and its tip."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise OctopusError("要 2–7 个大于 0 的数")
    most, step, foot, tall = max(values), w / len(values), y + h - 10, h - 10
    thick = min(step * .30, 66, tall * min(values) / most / 1.3)
    if thick < 16:
        raise OctopusError("手太短或太细，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        thin, bend = thick * .42, min(step * .13, high * .10)
        top = foot - high + thin / 2
        points = [(mid - bend * .4, foot), (mid + bend, foot - high * .30), (mid - bend, foot - high * .62), (mid + bend * .2, top + thin * .9), (mid, top)]
        _arm(sheet, points, thick, thin, CORAL if focus in (None, i) else PALE, skip=5, off=(-thick * .12, 0), foot=foot)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), FOAM)
    return out


def pups(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (CORAL, PALE), across: int | None = None) -> list[Point]:
    """``count`` small octopuses in rows, the first ``lit`` in the first colour. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise OctopusError("要 1–100 只，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.06, 170, across)
    if wide < 24:
        raise OctopusError("小章鱼太小，数不清；把 box 放大")
    k, sheets = wide * .84 / 100, []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        pup(sheet, a, b + 52 * k, k, color=colors[0] if i < lit else colors[1])
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(a, b + 52 * k) for a, b in spots]


def juggling(paper, count: int, box: Box, *, focus: int | None = None, plain: str = "#1B8599") -> list[Point]:
    """The same octopus for each step, with more in its hands every time and all eight full at the last; those after ``focus`` are only
    a shape in ``plain``. Returns the middle of each and the top of its head."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise OctopusError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise OctopusError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .94 / 800, h / 640)
    if k < .16:
        raise OctopusError("地方太小，章鱼看不清；把 box 放大")
    middle, sheets, out = y + h / 2 - 50 * k, [], []
    for i in range(1, count + 1):
        sheet, mid, full = Print(), x + step * (i - .5) + 24 * k, max(1, 8 * i // count)
        order = (0, 7, 1, 6, 2, 5, 3, 4)[:full]
        octopus(sheet, mid, middle, k, holds=[KINDS[j] if j in order else None for j in range(8)], plain=None if i <= now else plain)
        sheets.append(sheet)
        out.append((mid, middle - 250 * k))
    side_by_side(paper, sheets)
    return out


def faded(color: str) -> str:
    return mix(color, SEA, .5)


__all__ = ["CORAL", "DEEP", "KINDS", "OctopusError", "PALE", "SEA", "SUN", "THINGS", "WHITE", "arms", "bubbles", "hold", "juggling", "limb", "pup", "pups", "seabed", "side_by_side", "water", "weed"]
