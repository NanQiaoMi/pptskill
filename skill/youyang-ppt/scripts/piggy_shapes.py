"""A piggy bank: one coin at a time, and the window in its side shows how much is in it.

``pig`` is the bank with its window filled to a share, ``coin`` one coin. ``stacks`` compares numbers by the height of a pile of coins,
``coins`` counts, and ``filling`` lets the same pig fill up at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, drawn, join, oval, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

MINT, PALE, INK, WINE, TABLE, TABLE_DARK, SHADOW = "#8FDCC2", "#C4EFE0", "#0F3B34", "#A3123F", "#3FA98A", "#2C8A6F", "#63C0A3"
PINK, PINK_DARK, PINK_LIGHT, HOOF, SLOT, CHEEK, EYE = "#FF9DB8", "#E8708F", "#FFC6D5", "#B84C6B", "#8E2F4C", "#FF7FA2", "#4A1830"
GOLD, GOLD_DARK, GOLD_LINE, GOLD_LIGHT = "#FFC933", "#B97A0C", "#D99412", "#FFF0B3"
SILVER, COPPER, EMPTY, GLASS, GLASS_LIGHT = "#EEF3F6", "#E8704A", "#6FC7AB", "#2F7F88", "#BFE9EC"
METALS = {GOLD: (GOLD_DARK, GOLD_LINE, GOLD_LIGHT), SILVER: ("#8FA3AE", "#A9BAC4", "#FFFFFF"), COPPER: ("#A5401F", "#C2532F", "#FFC2AC")}


class PiggyError(ValueError):
    """The piggy bank cannot do this; the message says what to change."""


def coin(paper, x: float, y: float, r: float, *, color: str = GOLD) -> None:
    """A coin seen from the front, with a square hole."""
    if color not in METALS:
        raise PiggyError("硬币只有金、银、铜三种颜色")
    dark, line, light = METALS[color]
    whole = oval(x, y, r, sides=max(24, min(60, int(r) + 16)))
    put(paper, whole.move(r * .07, r * .09), dark)
    put(paper, whole, color)
    put(paper, oval(x, y, r * .77, sides=36) - oval(x, y, r * .66, sides=36), line)
    put(paper, rect(x - r * .2, y - r * .2, r * .4, r * .4, r * .05), line)
    if r >= 24:
        put(paper, stroke([(x + r * .87 * math.cos(t), y + r * .87 * math.sin(t)) for t in (3.3, 3.6, 3.9, 4.2, 4.5)], r * .07, smooth=True, fine=3), light)


def hole(paper, x: float, y: float, r: float, color: str = EMPTY) -> None:
    """The place of a coin that is not there."""
    put(paper, oval(x, y, r, sides=40), color)


def pile(paper, x: float, foot: float, high: float, wide: float, *, color: str = GOLD, each: float = 19) -> int:
    """A pile of coins exactly ``high`` and ``wide`` across; returns how many coins that is."""
    dark, line, light = METALS[color]
    n = max(1, round(high / (each * wide / 100)))
    one = high / n
    for i in range(n):
        slip, y = wide * .03 * ((i * 2) % 3 - 1) if n > 1 else 0, foot - one * (i + 1)
        w = wide * .94
        whole = rect(x + slip - w / 2, y, w, one, min(one * .42, 9))
        put(paper, whole, color)
        put(paper, whole & rect(x - wide, y + one * .62, wide * 2, one), dark)
        put(paper, join(rect(x + slip - w * .38 + w * .16 * q, y + one * .16, w * .035, one * .36) for q in range(6)), line)
        put(paper, whole & rect(x - wide, y, wide * 2, max(1.5, one * .1)), light)
    return n


def _level(share: float) -> float:
    """How far below the middle of a circle of radius 1 a level lies that leaves ``share`` of it filled."""
    a, b = -1.0, 1.0
    for _ in range(40):
        m = (a + b) / 2
        if (math.acos(m) - m * math.sqrt(1 - m * m)) / math.pi > share:
            a = m
        else:
            b = m
    return (a + b) / 2


def pig(paper, x: float, foot: float, k: float = 1.0, *, share: float = .5, plain: str | None = None, flip: bool = False) -> None:
    """The bank, 640 wide and 402 high at ``k`` = 1, looking to the left; ``share`` of the window's face is filled with coins. ``plain``
    draws only its shape, in that colour."""
    if not 0 <= share <= 1:
        raise PiggyError("share 是攒到几成，0 到 1 之间")
    p = Turned(paper, x, foot, k, flip=flip)
    cy = -228
    body = blob([(-214, cy + 10), (-170, cy - 110), (-20, cy - 164), (150, cy - 128), (236, cy - 6), (190, cy + 122), (20, cy + 170), (-150, cy + 130)], 8)
    head = blob([(-300, cy - 10), (-262, cy - 92), (-176, cy - 106), (-112, cy - 40), (-124, cy + 58), (-206, cy + 92), (-284, cy + 58)], 8)
    far = [drawn(f"M{u - 34} -110H{u + 38}L{u + 28} -14H{u - 24}Z") for u in (-86, 120)]
    near = [drawn(f"M{u - 38} -130H{u + 44}L{u + 32} 0H{u - 26}Z") for u in (-140, 66)]
    ear = drawn(f"M-262 {cy - 76}Q-276 {cy - 156} -240 {cy - 172}Q-198 {cy - 146} -184 {cy - 94}Z")
    back_ear = drawn(f"M-150 {cy - 86}Q-120 {cy - 164} -84 {cy - 158}Q-78 {cy - 104} -112 {cy - 58}Z")
    tail = stroke([(226, cy - 10), (262, cy - 26), (276, cy - 60), (250, cy - 70), (246, cy - 40), (290, cy - 24)], 13, smooth=True)
    snout = oval(-300, cy + 22, 38, 44, 36)
    if plain:
        put(p, join([body, head, ear, back_ear, tail, snout, *far, *near]), plain)
        return
    for leg in far:
        put(p, leg, PINK_DARK)
        put(p, leg & rect(-400, -30, 800, 20), HOOF)
    put(p, tail, PINK_DARK)
    for leg in near:
        put(p, leg, PINK)
        put(p, leg - leg.move(-12, 0), PINK_DARK)
        put(p, leg & rect(-400, -18, 800, 20), HOOF)
    put(p, body, PINK)
    put(p, body - body.move(-14, -22), PINK_DARK)
    window(p, 62, cy + 18, 104, share)
    put(p, back_ear, PINK_DARK)
    put(p, head.move(14, 8) & body, PINK_DARK)
    put(p, head, PINK)
    put(p, head - head.move(-6, -13), PINK_DARK)
    put(p, ear, PINK)
    put(p, drawn(f"M-248 {cy - 92}Q-254 {cy - 136} -236 {cy - 148}Q-212 {cy - 132} -204 {cy - 102}Z"), PINK_DARK)
    put(p, oval(-296, cy + 26, 40, 46, 36), PINK_DARK)
    put(p, snout, PINK_LIGHT)
    put(p, oval(-314, cy + 22, 7, 13, 16) | oval(-288, cy + 22, 7, 13, 16), HOOF)
    put(p, oval(-216, cy - 24, 11, 14, 20), EYE)
    put(p, oval(-220, cy - 29, 4, sides=10), "#FFFFFF")
    put(p, oval(-176, cy + 22, 24, 15, 24), CHEEK)
    put(p, stroke([(-262, cy + 66), (-236, cy + 74), (-210, cy + 62)], 7, smooth=True, fine=4), HOOF)
    put(p, oval(16, cy - 150, 64, 11, 30, math.radians(3)), SLOT)


def window(paper, x: float, y: float, r: float, share: float) -> None:
    """A round window; ``share`` of its face is coins."""
    glass = oval(x, y, r, sides=60)
    put(paper, oval(x, y, r * 1.13, sides=60), PINK_DARK)
    put(paper, oval(x, y, r * 1.075, sides=60), "#FFFFFF")
    put(paper, glass, GLASS)
    if share > 0:
        top = y + r * _level(share)
        full = glass & rect(x - r, top, 2 * r, 2 * r)
        put(paper, full, GOLD)
        size = r * .175
        rows = math.ceil((y + r - top) / (size * 1.5))
        rims = []
        for j in range(rows):
            for i in range(-6, 7):
                a, b = x + i * size * 1.95 + (size if j % 2 else 0), top + size + j * size * 1.5
                if abs(a - x) < r + size:
                    whole = oval(a, b, size, sides=20)
                    rims.append(whole - whole.move(-size * .16, -size * .2))
        put(paper, join(rims) & full, GOLD_DARK)
    if share < .8:
        put(paper, stroke([(x + r * .84 * math.cos(t), y + r * .84 * math.sin(t)) for t in (3.45, 3.75, 4.05, 4.35)], r * .06, smooth=True, fine=4) - rect(x - r, y + r * _level(share), 2 * r, 2 * r), GLASS_LIGHT)


def falling(paper, x: float, y: float, r: float) -> None:
    """A coin on its way down, with the lines that say so."""
    coin(paper, x, y, r)
    for u, v in ((-1.36, -.5), (1.36, -.5), (-1.56, .42), (1.56, .42)):
        put(paper, stroke([(x + r * u, y + r * v), (x + r * u, y + r * (v - .68))], r * .12), "#FFFFFF")


def stacks(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pile of coins for each number, exactly as high as the number is large; the one at ``focus`` is gold, the others silver.
    Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PiggyError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 10
    wide, tall = min(step * .60, 170), h - 10
    if wide < 34 or tall * min(values) / most < 8:
        raise PiggyError("硬币太小，看不清；少放几摞、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        pile(sheet, mid, foot, high, wide, color=GOLD if focus in (None, i) else SILVER)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), TABLE)
    return out


def coins(paper, count: int, lit: int, box: Box, *, colors: tuple[str | None, str | None] = (GOLD, None), across: int | None = None) -> list[Point]:
    """``count`` coins in rows, the first ``lit`` in the first colour, the rest in the second; None leaves only the place of a coin.
    Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PiggyError("要 1–100 枚，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.0, 170, across)
    if wide < 18:
        raise PiggyError("硬币太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet, color = Print(), colors[0] if i < lit else colors[1]
        if color:
            coin(sheet, a, b, wide * .40, color=color)
        else:
            hole(sheet, a, b, wide * .40)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def filling(paper, count: int, box: Box, *, focus: int | None = None, plain: str = EMPTY) -> list[Point]:
    """The same pig for each step, fuller every time and full at the last: a coin falls into the one at ``focus``, those to come are
    only a shape in ``plain``. Returns the middle of each and its back."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PiggyError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PiggyError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .90 / 640, (h - 10) / 560)
    if k < .14:
        raise PiggyError("地方太小，存钱罐看不清；把 box 放大")
    foot, sheets, out = y + (h + 560 * k) / 2 - 10, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5) + 24 * k
        pig(sheet, mid, foot, k, share=i / count, plain=None if i <= now else plain)
        if i == focus:
            falling(sheet, mid + 16 * k, foot - 470 * k, 56 * k)
        sheets.append(sheet)
        out.append((mid, foot - 392 * k))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), TABLE)
    return out


def shade(color: str) -> str:
    return mix(color, "#0F3B34", .25)


__all__ = ["COPPER", "EMPTY", "GOLD", "INK", "MINT", "PALE", "PiggyError", "SILVER", "Shape", "TABLE", "WINE", "coin", "coins", "falling", "filling", "hole", "pig", "pile", "side_by_side", "stacks", "window"]
