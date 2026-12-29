"""A wooden bucket that never holds more water than its lowest board allows.

``barrel`` stands up from the heights of its boards and works the water level out itself, ``plank`` is a board by itself. ``boards``
compares numbers by the height of the boards, ``pails`` counts full buckets, and ``mending`` raises the short board step by step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

TEAL, DEEP, WHITE, SUN = "#0A6570", "#064750", "#FFFFFF", "#FFD65C"
WOODS = ("#B9713A", "#D08A4B", "#E09C59", "#DE9A57", "#CC8646", "#A9642F")
GRAIN, INSIDE, INSIDE_DARK, PINE, PINE_DARK = "#8A4E22", "#7A431F", "#6A3817", "#F2C27E", "#B9713A"
RED, RED_DARK, RED_LIGHT = "#E8453C", "#A92420", "#FF8C7A"
WATER, WATER_LIGHT, FOAM, POUR = "#3FB4DE", "#A5E6FA", "#C2EFFC", "#5CC4E8"
HOOP, HOOP_DARK, HOOP_LIGHT = "#F2C14B", "#B98518", "#FFE69A"
STEEL, STEEL_DARK = "#C3CCD8", "#8793A4"


class BucketError(ValueError):
    """The bucket cannot stand like this; the message says what to change."""


def _wide(v: float, tall: float, top: float, low: float) -> float:
    """Half as wide as the bucket is at the height ``v`` above its foot."""
    return low + (top - low) * v / tall


def barrel(paper, x: float, foot: float, wide: float, heights: Sequence[float], *, tall: float | None = None, water: float | None = None, short: int | None = None, pour: bool = True, shade: str | None = DEEP) -> float:
    """A bucket ``wide`` across at the top on ``foot``. ``heights`` are its front boards from left to right as shares of ``tall``;
    ``short`` is the one to be drawn in red, counted from 1. The water stands at ``water`` but never above the lowest board, where it
    then runs out unless ``pour`` is off. Returns the y of the water, or of the foot when it is empty."""
    n, tall = len(heights), tall or wide * .97
    if not 3 <= n <= 11 or min(heights) < .12 or max(heights) > 1:
        raise BucketError("要 3–11 块板，每块的高在 0.12 到 1 之间")
    if short is not None and not 1 <= short <= n:
        raise BucketError("short 是第几块板，从 1 数起")
    a, b, bow = wide / 2, wide * .377, wide * .064
    low = min(heights)
    level = low if water is None else min(water, low)
    over = pour and level >= low - 1e-9 and level > 0 and low < max(heights) - .02
    at = lambda u, v: (x + _wide(v, tall, a, b) * u, foot - v + bow * (math.sqrt(max(0.0, 1 - u * u)) - 1))  # noqa: E731
    k = wide / 472
    if shade:
        put(paper, oval(x + 34 * k, foot + 2 * k, wide * .60, wide * .07), shade)
    ranks = [-1 + 2 * i / 8 for i in range(9)]
    back = (.90, .97, .92, .99, .93, .96, .90, .95)
    cap = max(heights) * .97
    floor = max(0.0, level - .1) * tall
    for i in range(8):
        hi = min(cap, back[i] * max(heights)) * tall
        p, q = ranks[i], ranks[i + 1]
        put(paper, poly([(x + _wide(hi, tall, a, b) * p, foot - hi - bow * .4), (x + _wide(hi, tall, a, b) * q, foot - hi - bow * .4), (x + _wide(floor, tall, a, b) * q, foot - floor), (x + _wide(floor, tall, a, b) * p, foot - floor)]), INSIDE if i % 2 else INSIDE_DARK)
    surface = foot - level * tall - bow * .85
    if level > 0:
        half = _wide(level * tall, tall, a, b) - 6 * k
        put(paper, oval(x, surface, half, 40 * k) | rect(x - half, surface, 2 * half, bow * 2), WATER)
        put(paper, oval(x - 20 * k, surface - 8 * k, half * .56, 15 * k), WATER_LIGHT)
    turn = [-math.cos(math.pi * i / n) for i in range(n + 1)] if n != 7 else [-1, -.8, -.55, -.27, .2, .52, .79, 1]
    fronts = []
    for i, share in enumerate(heights):
        p, q, v = turn[i], turn[i + 1], share * tall
        m, on = (p + q) / 2, short == i + 1
        color = RED if on else WOODS[(i * 5 + 1) % 6 if 0 < i < n - 1 else (0 if i == 0 else 5)]
        shape = poly([at(p, v), at(m, v), at(q, v), at(q, 0), at(m, 0), at(p, 0)])
        put(paper, shape, color)
        put(paper, shape - shape.move(-7 * k, 0), RED_DARK if on else GRAIN)
        lip = [at(p, v), at(m, v), at(q, v)]
        put(paper, poly([*lip, *[(c, d + 9 * k) for c, d in lip[::-1]]]) & shape, RED_LIGHT if on else mix(color, "#FFFFFF", .4))
        if not on and v > 150 * k:
            for e, s, z in ((-.05, .86, .60), (.04, .42, .20)):
                if (s - z) * v > 20 * k:
                    put(paper, stroke([at(m + e, v * s), at(m + e, v * z)], 4 * k), mix(color, "#5A2E10", .35))
        fronts.append(shape)
    body = join(fronts)
    for share in (.56, .16):
        v = share * tall
        line = [(x + _wide(v, tall, a, b) * math.sin(t * math.pi / 24), foot - v + bow * (math.cos(t * math.pi / 24) - 1)) for t in range(-12, 13)]
        hoop = poly([*line, *[(x + (c - x) * .985, d + 30 * k) for c, d in line[::-1]]]) & body
        put(paper, hoop, HOOP)
        put(paper, hoop - hoop.move(0, -8 * k), HOOP_DARK)
        put(paper, hoop & rect(x - a * .80, foot - tall, 50 * k, tall), HOOP_LIGHT)
    if over:
        i = min(range(n), key=lambda j: (heights[j], j))
        (x0, y0), (x1, _) = at(turn[i], low * tall), at(turn[i + 1], low * tall)
        x0 = x0 + (x1 - x0) * .46
        x1, g = x1 - (x1 - x0) * .08, foot + 14 * k
        put(paper, blob([(x0 - 130 * k, g + 28 * k), (x0 - 70 * k, g + 6 * k), (x1 + 10 * k, g + 4 * k), (x1 + 62 * k, g + 26 * k), (x0 + 20 * k, g + 52 * k), (x0 - 90 * k, g + 50 * k)]), "#7ED6F2")
        put(paper, blob([(x0 - 96 * k, g + 30 * k), (x0 - 50 * k, g + 20 * k), (x0 - 4 * k, g + 28 * k), (x0 - 40 * k, g + 42 * k)]), FOAM)
        w = x1 - x0
        fall = drawn(f"M{x0} {y0 - 4 * k}H{x1}Q{x1 + w * .1} {y0 + 22 * k} {x1 + w * .05} {y0 + 80 * k}Q{x1 - w * .04} {(y0 + g) / 2 + 40 * k} {x1 + w * .15} {g - 50 * k}Q{x1 + w * .24} {g} {x1 + w * .5} {g + 26 * k}Q{(x0 + x1) / 2} {g + 44 * k} {x0 - w * .4} {g + 26 * k}Q{x0 - w * .14} {g} {x0 - w * .07} {g - 50 * k}Q{x0 + w * .03} {(y0 + g) / 2} {x0 - w * .05} {y0 + 80 * k}Q{x0 - w * .1} {y0 + 22 * k} {x0} {y0 - 4 * k}Z", 10)
        put(paper, fall, POUR)
        put(paper, stroke([(x0 + w * .26, y0 + 14 * k), (x0 + w * .24, (y0 + g) / 2)], w * .15), FOAM)
        for c, d, r in ((x0 - 26 * k, g - 12 * k, 8), (x0 - 46 * k, g - 36 * k, 5), (x1 + 34 * k, g - 14 * k, 7), (x1 + 54 * k, g - 40 * k, 5)):
            put(paper, oval(c, d, r * k, sides=16), FOAM)
    return foot - level * tall


def plank(paper, x: float, y: float, long: float, thick: float, turn: float = 0.0, *, shade: str | None = DEEP) -> None:
    """A new board lying around (x, y)."""
    p, box = Turned(paper, x, y, 1, turn), rect(-long / 2, -thick / 2, long, thick, 4)
    if shade:
        put(Turned(paper, x + thick * .1, y + thick * .34, 1, turn), box, shade)
    put(p, box, PINE)
    put(p, rect(-long / 2, thick * .28, long, thick * .22), PINE_DARK)
    for a, b, c, d in ((-.40, -.20, -.07, -.14), (.03, .04, .37, -.05), (-.23, .10, -.10, .13)):
        put(p, stroke([(a * long, b * thick), (c * long, d * thick)], max(2.0, thick * .06)), "#D69B55")


def hammer(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, shade: str | None = DEEP) -> None:
    p, grip, head = Turned(paper, x, y, k, turn), rect(-110, -9, 190, 20, 9), rect(62, -44, 42, 90, 6)
    if shade:
        put(Turned(paper, x + 6 * k, y + 14 * k, k, turn), grip | head, shade)
    put(p, grip, RED)
    put(p, rect(-110, 3, 190, 8, 4), RED_DARK)
    put(p, head, STEEL)
    put(p, head - head.move(-9, 0), STEEL_DARK)


def drop(paper, x: float, y: float, r: float, color: str = WATER) -> None:
    """A drop of water whose round part is around (x, y)."""
    shape = drawn(f"M{x} {y - r * 2.1}C{x + r * .35} {y - r * 1.2} {x + r} {y - r * .55} {x + r} {y}C{x + r} {y + r * 1.33} {x - r} {y + r * 1.33} {x - r} {y}C{x - r} {y - r * .55} {x - r * .35} {y - r * 1.2} {x} {y - r * 2.1}Z", 10)
    put(paper, shape, color)
    put(paper, oval(x - r * .4, y + r * .05, r * .16, r * .36, 16, .35), WATER_LIGHT)


def boards(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """The boards of a bucket side by side, each exactly as high as its number, held by two hoops. Returns the middle of each and
    its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise BucketError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    wide, tall, foot = min(step * .70, 190), h - 10, y + h - 10
    if wide < 34 or tall * min(values) / most < 8:
        raise BucketError("木板太小，看不清；少放几块、把 box 放大，或者别把相差太多的数放在一起")
    put(paper, rect(x, foot, w, 10), DEEP)
    out, sheets = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, i == focus
        color = RED if on else WOODS[(i * 2) % 4 + 1]
        body = rect(mid - wide / 2, foot - high, wide, high)
        put(sheet, body, color)
        put(sheet, rect(mid + wide * .42, foot - high, wide * .08, high), RED_DARK if on else GRAIN)
        put(sheet, rect(mid - wide / 2, foot - high, wide, min(9.0, high)), RED_LIGHT if on else mix(color, "#FFFFFF", .4))
        if high > 90:
            for a, s, z in ((-.22, .84, .55), (.12, .62, .30), (-.10, .24, .08)):
                put(sheet, stroke([(mid + a * wide, foot - high * s), (mid + a * wide, foot - high * z)], max(3.0, wide * .03)), mix(color, "#5A2E10", .35))
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    return out


def pail(paper, x: float, foot: float, wide: float, full: bool = True) -> None:
    """A small bucket, full to the brim or empty."""
    k = wide / 100
    put(paper, stroke([(x - 44 * k, foot - 78 * k), (x - 30 * k, foot - 108 * k), (x, foot - 119 * k), (x + 30 * k, foot - 108 * k), (x + 44 * k, foot - 78 * k)], 6 * k, smooth=True, fine=4), HOOP if full else "#5E9AA0")
    body = poly([(x - 46 * k, foot - 80 * k), (x + 46 * k, foot - 80 * k), (x + 35 * k, foot), (x - 35 * k, foot)])
    put(paper, body, WOODS[1] if full else "#2E8089")
    put(paper, body - body.move(-9 * k, 0), GRAIN if full else "#1C616A")
    for v in (56, 16):
        put(paper, body & rect(x - wide, foot - (v + 10) * k, 2 * wide, 10 * k), HOOP if full else "#5E9AA0")
    put(paper, oval(x, foot - 80 * k, 47 * k, 12 * k, 28), GRAIN if full else "#5E9AA0")
    put(paper, oval(x, foot - 80 * k, 41 * k, 9 * k, 28), WATER if full else DEEP)
    if full:
        put(paper, oval(x - 8 * k, foot - 82 * k, 20 * k, 3.6 * k, 18), WATER_LIGHT)


def pails(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` buckets in rows, the first ``lit`` full. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise BucketError("要 1–100 只，装满的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.34, 260, across)
    if wide < 24:
        raise BucketError("水桶太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        pail(sheet, a, b + wide * .60, wide * .88, i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def mending(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same bucket for each step: its red board grows and the water comes up with it, at the last step to the brim. After
    ``focus`` the buckets are still dry."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise BucketError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise BucketError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .78, (h - 4) / 1.08)
    if wide < 56:
        raise BucketError("地方太小，水桶看不清；把 box 放大")
    foot, sheets, out = y + (h + wide * 1.07) / 2, [], []
    for i in range(1, count + 1):
        sheet, mid, share = Print(), x + step * (i - .5), .22 + .74 * i / count
        done = i <= now
        barrel(sheet, mid, foot, wide, [.96, .96, share if done else .22, .96, .96], water=None if done else 0, short=3 if done else None, pour=False, shade=None)
        sheets.append(sheet)
        out.append((mid, foot - wide * .97))
    side_by_side(paper, sheets)
    return out


__all__ = ["BucketError", "DEEP", "HOOP", "PINE", "RED", "SUN", "Shape", "TEAL", "WATER", "WHITE", "barrel", "boards", "drop", "hammer", "mending", "pail", "pails", "plank",
           "side_by_side"]
