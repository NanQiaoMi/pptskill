"""A chameleon: whatever ground it stands on, it takes that colour.

``chameleon`` wears one colour, or, given ``bands``, the colour of every band it crosses. ``patches`` compares numbers by the height of
the ground each one stands on, ``chameleons`` counts, and ``changes`` walks over one ground after another.
"""

from __future__ import annotations

import functools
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

CREAM, SAND, INK, RED, WHITE = "#FFF0DC", "#FFDDB3", "#2B1B45", "#A81C1C", "#FFFFFF"
TEAL, ORANGE, VIOLET, GREEN, STONE = "#12A594", "#FF8A3C", "#7B4FD6", "#8BC34A", "#CDBFA9"
WOOD, WOOD_DARK, LEAF, LEAF_DARK = "#5B3A2A", "#3D2519", "#2F8F57", "#1F6E40"
# ground: skin, its shaded side, its stripes
SKINS = {TEAL: ("#5FE0C8", "#2FBFA6", "#B8FFF0"), ORANGE: ("#FFD08A", "#F2A550", "#FFEBC4"), VIOLET: ("#C3A5FF", "#9C78EE", "#E6D9FF"), CREAM: ("#8BC34A", "#6A9E2F", "#B9E07A"),
         SAND: ("#8BC34A", "#6A9E2F", "#B9E07A"), GREEN: ("#D3F09A", "#A9D25C", "#F0FFD0"), STONE: ("#E3D8C5", "#BDAE96", "#F2EBDD")}
LONG, TALL = 772.0, 368.0  # from its nose to its tail, and from its feet to its crest
LEGS = (((264, -140), (240, -68), (274, -10)), ((324, -140), (370, -80), (342, -14)), ((596, -176), (646, -96), (610, -12)), ((538, -150), (512, -74), (544, -14)))


class ChameleonError(ValueError):
    """The chameleon cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=4)
def _parts(fine: int) -> dict[str, Shape]:
    """The pieces with the tip of the nose at (70, -176) and the feet at 0."""
    body = blob([(74, -176), (100, -218), (156, -264), (206, -318), (252, -364), (276, -318), (290, -280), (360, -318), (450, -336), (540, -322), (620, -280), (680, -244), (692, -204), (650, -168), (580, -132), (480, -102), (360, -98), (270, -110), (190, -118), (120, -130), (80, -148)], fine)
    n, line = 18 + 11 * fine, []
    for i in range(n):
        u = i / (n - 1)
        a, r, half = -1.9 + u * 11, 112 * (1 - u) ** .9 + 4, 24 * (1 - u) ** .8 + 6
        line.append([(718 + q * math.cos(a), -156 + q * math.sin(a) * 1.02) for q in (r + half, max(r - half, 0))])
    tail = poly([p for p, _ in line] + [q for _, q in reversed(line)]) | oval(*[(p + q) / 2 for p, q in zip(*line[0])], 30, sides=8 + 2 * fine)
    feet = [stroke([(x + s * 22, -4), (x + s * 5, -14)], 20, fine=fine) for x in (274, 342, 610, 544) for s in (-1, 1)]
    near, far = (join(stroke(LEGS[i], w, fine=fine) for i, w in pair) for pair in (((0, 38), (2, 42)), ((1, 34), (3, 36))))
    stripes = [stroke([(x, -318 + abs(470 - x) * .13), (x + 10, -274 + abs(470 - x) * .13), (x + 2, -228)], 17, smooth=True, fine=fine) for x in range(316, 630, 52)]
    return {"far": far, "body": body | tail, "belly": (body - body.move(-6, -26)) | (tail - tail.move(-7, -7)), "near": near | join(feet), "near_dark": near - near.move(-10, 0),
            "stripes": join([*stripes, stroke([(156, -258), (206, -312), (250, -358)], 12, smooth=True, fine=fine)]) & body}


def skin(ground: str) -> tuple[str, str, str]:
    """What it wears on this ground."""
    return SKINS.get(ground) or (mix(ground, WHITE, .45), mix(ground, WHITE, .2), mix(ground, WHITE, .75))


def chameleon(paper, x: float, foot: float, k: float = 1.0, *, ground: str = CREAM, bands: Sequence[tuple[float, float, str]] = (), flip: bool = False, plain: str | None = None) -> None:
    """A chameleon with the tip of its nose on ``x`` and its feet on ``foot``, 772 long at ``k`` = 1, looking to the left; ``flip`` turns
    it round. ``bands`` are (from, to, colour) across the page: in each it wears what suits that colour."""
    sign, fine = -1 if flip else 1, 12 if k > 1.4 else 6 if k > .45 else 3 if k > .2 else 1
    p, parts = Turned(paper, x - sign * 70 * k, foot, k, 0, flip), _parts(fine)
    if plain:
        put(p, parts["far"] | parts["body"] | parts["near"], plain)
        return
    fields = []
    for a, b, color in bands or ((-1e4, 1e4, ground),):
        u, v = sorted(((a - x) / (sign * k) + 70, (b - x) / (sign * k) + 70))
        fields.append((rect(max(u, -900), -600, min(v, 1800) - max(u, -900), 900) if v > -900 and u < 1800 else None, skin(color)))
    for name, tone in (("far", 1), ("body", 0), ("belly", 1), ("stripes", 2), ("near", 0), ("near_dark", 1)):
        if name == "near_dark" and k <= .2:
            continue
        for field, tones in fields:
            if field is not None:
                put(p, parts[name] if len(fields) == 1 else parts[name] & field, tones[tone])
    if k > .2:
        put(p, join(oval(a, b, r, sides=14) for a, b, r in ((342, -162, 9), (394, -148, 7), (446, -166, 9), (498, -152, 7))), WHITE)
    tones = next((t for f, t in fields if f is not None and (f & oval(150, -205, 4)).rings()), fields[0][1])
    put(p, oval(182, -206, 48, sides=30 if k > .3 else 12), tones[1])
    put(p, oval(180, -210, 43, sides=30 if k > .3 else 12), tones[2])
    put(p, oval(166, -214, 21, sides=18 if k > .3 else 10), INK)
    if k > .2:
        put(p, oval(159, -222, 7, sides=12), WHITE)
        put(p, stroke([(84, -156), (140, -146), (206, -154)], 7, smooth=True, fine=4), mix(tones[1], INK, .45))
        put(p, oval(96, -186, 4.5, sides=10), mix(tones[1], INK, .45))


def branch(paper, x0: float, x1: float, y: float, thick: float = 34) -> None:
    line = [(x0 + (x1 - x0) * i / 24, y + thick + thick * .18 * math.sin(i * .9)) for i in range(25)]
    whole = poly([(x0, y + 5), (x0 + 16, y), (x1, y), *reversed(line)])
    put(paper, whole, WOOD)
    put(paper, whole - whole.move(0, -thick * .42), WOOD_DARK)


def leaf(paper, x: float, y: float, long: float, turn: float) -> None:
    """A leaf whose stalk is at (x, y); ``turn`` in degrees."""
    p, whole = Turned(paper, x, y, long / 100, math.radians(turn)), drawn("M0 0Q40 -42 100 0Q40 42 0 0Z", 8)
    put(p, whole, LEAF)
    put(p, whole & rect(0, 0, 100, 60), LEAF_DARK)


def bands(paper, fields: Sequence[tuple[float, float, str]], top: float = 0, foot: float = 720) -> None:
    for a, b, color in fields:
        paper.rect(a, top, b - a, foot - top, color)


def patches(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A ground for each number, exactly as high as the number is large, and a chameleon in its colour on top; only the one at ``focus``
    is bright. Returns the middle of each and the top of its chameleon."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ChameleonError("要 2–7 个大于 0 的数")
    step = w / len(values)
    k = min(step * .9 / LONG, h * .3 / TALL)
    tall, foot, most = h - TALL * k - 8, y + h, max(values)
    if k < .1 or tall * min(values) / most < 10:
        raise ChameleonError("变色龙太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        color = (TEAL, ORANGE, VIOLET)[(i - 1) % 3] if focus is None else TEAL if i == focus else STONE
        ground = rect(mid - step * .4, foot - high, step * .8, high)
        put(sheet, ground, color)
        put(sheet, ground & rect(mid + step * .32, foot - high, step * .08, high), mix(color, INK, .18))
        chameleon(sheet, mid - LONG * k / 2, foot - high + 2, k, ground=color)
        sheets.append(sheet)
        out.append((mid, foot - high - TALL * k))
    side_by_side(paper, sheets)
    return out


def chameleons(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (TEAL, STONE), across: int | None = None) -> list[Point]:
    """``count`` small chameleons in rows, each on a tile; the first ``lit`` have changed colour. Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ChameleonError("要 1–100 只，变了色的不能比一共的多")
    spots, wide, _ = grid(count, box, .72, 240, across)
    if wide < 34:
        raise ChameleonError("变色龙太小，数不清；把 box 放大")
    k, sheets = wide * .8 / LONG, []
    for i, (a, b) in enumerate(spots):
        sheet, color = Print(), colors[0] if i < lit else colors[1]
        put(sheet, rect(a - wide * .46, b - wide * .33, wide * .92, wide * .66, wide * .09), color)
        chameleon(sheet, a - LONG * k / 2, b + TALL * k * .5, k, ground=color)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def changes(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One ground for each step, coloured as far as it has come; the chameleon stands on the one at ``focus`` and wears its colour.
    Where it has been,
    only its shadow is left. Returns the middle of each ground and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ChameleonError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ChameleonError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .86 / LONG, h * .72 / TALL)
    if k < .15:
        raise ChameleonError("地方太小，变色龙看不清；把 box 放大")
    foot, fields = y + h - h * .16, []
    for i in range(count):
        color = (GREEN, TEAL, ORANGE, VIOLET)[i % 4] if i < now else SAND
        fields.append((x + step * i, x + step * (i + 1), color))
    bands(paper, fields, y, y + h)
    put(paper, rect(x, foot, w, 14 + 10 * k), WOOD)
    put(paper, rect(x, foot + 8 + 6 * k, w, 6 + 4 * k), WOOD_DARK)
    for i, (a, b, _) in enumerate(fields, 1):
        if i < now:
            chameleon(paper, (a + b) / 2 + LONG * k * .35, foot + 2, k * .7, flip=True, plain=mix(fields[i - 1][2], INK, .16))
    chameleon(paper, x + step * (now - .5) + LONG * k / 2, foot + 2, k, ground=fields[now - 1][2], flip=True)
    return [((a + b) / 2, y) for a, b, _ in fields]


__all__ = ["CREAM", "ChameleonError", "GREEN", "INK", "ORANGE", "RED", "SAND", "STONE", "TEAL", "VIOLET", "WHITE", "bands", "branch", "chameleons", "changes", "leaf", "patches", "side_by_side", "skin"]
