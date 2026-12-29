"""A plug, a socket and what lights up at the other end: it only shines once the plug is in.

``powerstrip`` has four sockets and the plugs that are in them, ``prongs`` is a plug by itself, ``desklamp`` and ``bulb`` are on or
off. ``posts`` compares numbers by how high each street lamp stands, ``bulbs`` counts those that shine, and ``lighting`` lights one
more bulb on the same cord at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import blob, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

NIGHT, DEEP, WHITE, SUN, SHADE, GLOW = "#2B1D63", "#1B1240", "#FFFFFF", "#FFD766", "#120B2E", "#FFF1BC"
LIGHT = "#FFCE4A"  # what shines; SUN is for words
CASE, CASE_DARK, SOCKET, SLOT = "#F3EFFF", "#BDB1E6", "#D8CFF5", "#2A1C5E"
CORAL, CORAL_DARK, TEAL, ROSE, SKY, LILAC, OFF = "#FF6B4A", "#C43E22", "#2FB7A8", "#E8559A", "#5B9BF0", "#CFC4F2", "#7565B4"
DARK = {CORAL: CORAL_DARK, TEAL: "#1B8377", ROSE: "#AE2F6C", SKY: "#2F6CC0", LIGHT: "#D9A02A", LILAC: "#9C8CD2", OFF: "#54459A", CASE: CASE_DARK}


class PlugError(ValueError):
    """The lamps cannot do this; the message says what to change."""


def _dark(color: str) -> str:
    return DARK.get(color) or mix(color, "#150A30", .32)


def cord(paper, points: Sequence[Point], width: float = 11, color: str = WHITE) -> None:
    """A soft cord through the points."""
    put(paper, stroke(points, width, smooth=True, fine=8), color)


def powerstrip(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, plugs: Sequence[str | None] = (None, None, CORAL, None), on: bool = True) -> list[Point]:
    """A strip of four sockets, 500 by 104 at ``k`` = 1; ``plugs`` gives the colour of the plug in each, or None. Returns where the
    cord of each leaves."""
    if len(plugs) != 4:
        raise PlugError("插线板有四个孔，plugs 就写四个")
    p, body = Turned(paper, x, y, k, turn), rect(-250, -52, 500, 104, 30)
    put(Turned(paper, x + 8 * k, y + 22 * k, k, turn), body, SHADE)
    put(p, body, CASE)
    put(p, body - body.move(-5, -11), CASE_DARK)
    put(p, rect(208, -24, 24, 42, 8), "#3FD07A" if on else OFF)
    put(p, rect(213, -18 if on else 0, 14, 12, 4), "#C9FFDD" if on else SOCKET)
    out = []
    for i, color in enumerate(plugs):
        mid = -190 + 108 * i
        put(p, rect(mid - 40, -38, 80, 72, 18), SOCKET)
        out.append(p.at(mid, 64))
        if color is None:
            put(p, rect(mid - 19, -16, 7, 24, 3), SLOT)
            put(p, rect(mid + 12, -16, 7, 24, 3), SLOT)
            continue
        head, neck = rect(mid - 34, -44, 68, 72, 18), rect(mid - 14, 14, 28, 50, 10)
        put(p, head.move(5, 9), "#9A8BD0")
        put(p, neck, color)
        put(p, rect(mid - 14, 34, 28, 6), _dark(color))
        put(p, rect(mid - 14, 48, 28, 6), _dark(color))
        put(p, head, color)
        put(p, head - head.move(-6, -8), _dark(color))
    return out


def prongs(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, color: str = CORAL, shade: str | None = SHADE) -> Point:
    """A plug seen from the side, its two pins pointing right and ending in (0, 0). Returns where its cord leaves."""
    p = Turned(paper, x, y, k, turn)
    body, neck = drawn("M-52 -58V58H-112Q-150 52 -164 26V-26Q-150 -52 -112 -58Z", 8), rect(-222, -17, 66, 34, 10)
    if shade:
        cast = Turned(paper, x + 9 * k, y + 16 * k, k, turn)
        for shape in (body, neck, rect(-56, -34, 54, 13, 4), rect(-56, 21, 54, 13, 4)):
            put(cast, shape, shade)
    for v in (-34, 21):
        put(p, rect(-56, v, 54, 13, 4), "#E6E1F5")
        put(p, rect(-56, v + 8, 54, 5, 2), "#A79BCB")
    put(p, neck, color)
    for u in (-208, -192, -176):
        put(p, rect(u, -17, 7, 34), _dark(color))
    put(p, body, color)
    put(p, body - body.move(0, -14), _dark(color))
    put(p, rect(-120, -42, 54, 9, 4), mix(color, "#FFFFFF", .5))
    return p.at(-222, 0)


def bulb(paper, x: float, top: float, k: float = 1.0, *, on: bool = True, color: str = LIGHT, rays: bool = False) -> None:
    """A bulb hanging from (x, top), 80 across and 120 high at ``k`` = 1; ``rays`` reach 34 further to every side."""
    p, tone = Turned(paper, x, top, k), color if on else OFF
    glass = drawn("M-17 24H17Q18 40 30 52A40 40 0 1 1 -30 52Q-18 40 -17 24Z", 10)
    put(p, glass, tone)
    if on:
        put(p, oval(0, 82, 23, sides=30), mix(color, "#FFFFFF", .62))
    else:
        put(p, glass - glass.move(-7, -4), _dark(tone))
        put(p, stroke([(-9, 34), (-12, 74), (-4, 64), (4, 74), (12, 64), (9, 34)], 4), "#B9ACE4")
    put(p, rect(-19, 0, 38, 28, 6), CASE)
    put(p, rect(-19, 9, 38, 5), CASE_DARK)
    put(p, rect(-19, 19, 38, 5), CASE_DARK)
    if rays:
        for i in range(-3, 4):
            a = math.pi / 2 + i * .62
            put(p, stroke([(52 * math.cos(a), 80 + 52 * math.sin(a)), (70 * math.cos(a), 80 + 70 * math.sin(a))], 7), color)


def desklamp(paper, x: float, floor: float, k: float = 1.0, *, on: bool = True, air: str = NIGHT, flip: bool = False) -> Point:
    """A lamp with its foot on (x, floor) and its light 510 to the left, 460 high; ``air`` is the colour the light falls through.
    Returns where the cord goes in."""
    p = Turned(paper, x, floor, k, flip=flip)
    red, dark = (CORAL, CORAL_DARK) if on else ("#8877C6", "#5E4EA2")
    if on:
        put(p, poly([(-336, -304), (-126, -304), (54, -4), (-516, -4)]), mix(air, "#FFDCA8", .22))
        put(p, poly([(-300, -304), (-160, -304), (-56, -4), (-406, -4)]), mix(air, "#FFDCA8", .46))
        put(p, oval(-231, -4, 286, 40, sides=64), LIGHT)
        put(p, oval(-231, -4, 180, 25, sides=52), GLOW)
    put(p, oval(4, 8, 106, 20, sides=48), SHADE)
    foot = drawn("M-96 0Q-96 -32 -56 -32H54Q94 -32 94 0Z")
    put(p, foot, red)
    put(p, foot - foot.move(-26, 0), dark)
    arm = stroke([(0, -28), (70, -228), (-176, -378)], 20)
    put(p, arm, red)
    put(p, arm - arm.move(-6, -3), dark)
    put(p, oval(70, -228, 21, sides=28), LIGHT if on else SOCKET)
    put(p, oval(0, -30, 16, sides=24), LIGHT if on else SOCKET)
    put(p, oval(70, -228, 9, sides=18), dark)
    put(p, oval(-231, -300, 54, 40, sides=44), "#FFFFFF" if on else OFF)
    if on:
        put(p, oval(-231, -286, 40, 26, sides=36), GLOW)
    shade = drawn("M-268 -434H-194Q-176 -432 -170 -414L-110 -308Q-106 -296 -120 -296H-342Q-356 -296 -352 -308L-292 -414Q-286 -432 -268 -434Z")
    put(p, shade, red)
    put(p, shade & poly([(-206, -440), (-90, -440), (-90, -290), (-152, -290)]), dark)
    put(p, rect(-350, -310, 238, 14, 6), LIGHT if on else SOCKET)
    put(p, rect(-260, -458, 58, 30, 8), dark)
    put(p, poly([(-268, -408), (-252, -408), (-294, -328), (-308, -328)]), mix(red, "#FFFFFF", .5))
    return p.at(-84, -8)


def posts(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A street lamp for each number, exactly as high as the number is large; the one at ``focus`` shines. Returns the middle of each
    and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PlugError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall, foot = h - 10, y + h - 10
    k = min(step * .72 / 130, tall * min(values) / most / 128, 1.5)
    if k * 130 < 26:
        raise PlugError("路灯太小，看不清；少放几盏、把 box 放大，或者别把相差太多的数放在一起")
    put(paper, rect(x, foot, w, 10), SHADE)
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most / k
        p, on = Turned(sheet, mid, foot, k), i == focus
        pole, cap = CASE if on else "#A294D8", CORAL if on else "#8877C6"
        put(p, rect(-8, -high + 70, 16, high - 70), pole)
        put(p, rect(2, -high + 70, 6, high - 70), _dark(pole))
        put(p, drawn("M-34 0Q-32 -22 -12 -24H12Q32 -22 34 0Z"), pole)
        put(p, drawn("M2 -24H12Q32 -22 34 0H18Q14 -18 2 -24Z"), _dark(pole))
        glass = drawn(f"M-44 {-high + 50}H44Q40 {-high + 98} 0 {-high + 98}Q-40 {-high + 98} -44 {-high + 50}Z")
        put(p, glass, LIGHT if on else OFF)
        put(p, glass & rect(-20, -high + 50, 24, 50), GLOW if on else mix(OFF, "#FFFFFF", .25))
        hat = drawn(f"M-65 {-high + 56}Q-58 {-high + 14} -10 {-high + 12}V{-high}H10V{-high + 12}Q58 {-high + 14} 65 {-high + 56}Z")
        put(p, hat, cap)
        put(p, hat - hat.move(-14, 0), _dark(cap) if on else "#5E4EA2")
        sheets.append(sheet)
        out.append((mid, foot - high * k))
    side_by_side(paper, sheets)
    return out


def _small(paper, x: float, top: float, k: float, color: str) -> None:
    """A bulb simple enough to be one of many."""
    p = Turned(paper, x, top, k)
    put(p, drawn("M-17 24H17Q18 40 30 52A40 40 0 1 1 -30 52Q-18 40 -17 24Z", 5), color)
    put(p, blob([(-26, 78), (-14, 60), (-8, 66), (-16, 84)], 3), mix(color, "#FFFFFF", .62 if color != OFF else .3))
    put(p, rect(-18, 0, 36, 27, 4), CASE)
    put(p, rect(-18, 11, 36, 6), CASE_DARK)


def bulbs(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (LIGHT, OFF), across: int | None = None) -> list[Point]:
    """``count`` bulbs on their cords, the first ``lit`` in the first colour. Returns where they hang."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PlugError("要 1–100 盏，亮着的不能比一共的多")
    spots, wide, n = grid(count, box, 1.55, 190, across)
    if wide < 16:
        raise PlugError("灯泡太小，数不清；把 box 放大")
    k, sheets, out = wide * .70 / 80, [], []
    for r in range(math.ceil(count / n)):
        here = min(n, count - r * n)
        a, b = spots[r * n]
        paper.rect(a - wide / 2, b - 74 * k, here * wide, 7 * k, "#8E7FD0")
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        _small(sheet, a, b - 68 * k, k, colors[0] if i < lit else colors[1])
        sheets.append(sheet)
        out.append((a, b - 68 * k))
    side_by_side(paper, sheets)
    return out


def lighting(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A bulb for each step on the same cord: those done shine, the one at ``focus`` has rays, those to come are still dark."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PlugError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PlugError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .88 / 148, (h - 12) / 190)
    if k * 148 < 40:
        raise PlugError("地方太小，灯泡看不清；把 box 放大")
    line = y + (h - 190 * k) / 2 + 8 * k
    mids = [x + step * (i + .5) for i in range(count)]
    sag = 24 * k
    way = [(x + 4 * k, line + 2)]
    for i, mid in enumerate(mids):
        way += [(mid, line + sag)] + ([(mid + step / 2, line + 2)] if i < count - 1 else [])
    way.append((x + w - 4 * k, line + 2))
    here = 2 * now
    cord(paper, way, 8 * k, "#7565B4")
    cord(paper, way[:here], 8 * k)
    sheets = []
    for i, mid in enumerate(mids, 1):
        sheet = Print()
        bulb(sheet, mid, line + sag - 2 * k, k, on=i <= now, rays=i == focus)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(mid, line + sag - 2 * k) for mid in mids]


__all__ = ["CASE", "CORAL", "DEEP", "LIGHT", "LILAC", "NIGHT", "OFF", "PlugError", "ROSE", "SHADE", "SKY", "SUN", "TEAL", "WHITE", "bulb", "bulbs", "cord", "desklamp", "lighting", "posts",
           "powerstrip", "prongs", "side_by_side"]
