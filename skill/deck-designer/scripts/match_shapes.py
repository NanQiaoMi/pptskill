"""Matches in the dark: how far one has burnt is the number, how high a flame stands is the number, one match is one.

A match is a square stick of pale wood with a round red head. ``match`` draws it fresh, alight or burnt down to an exact
share of its length; the flame then sits exactly where the black part ends. ``burning`` lines several up as a chart,
``tray`` counts them in a drawer, ``flames`` compares heights, ``relay`` passes a fire on. Light is a few flat rings of
colour around the flame, mixed into the ground, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

NIGHT, DEEP, PANEL, INK, CREAM = "#142A38", "#0B1A24", "#1D3A4B", "#142A38", "#F4E3BE"
WOOD, WOOD_SHADE, WOOD_DARK, CHAR, ASH, EMBER = "#F0D9A8", "#D9B878", "#B38E54", "#2B1B14", "#80695E", "#E8602C"
RED, RED_DARK, RED_LIGHT = "#D6402B", "#9E2A20", "#EE7A5C"
FIRE, FIRE_MID, FIRE_IN, FIRE_CORE = "#F07A24", "#F9B233", "#FFE08A", "#FFF8E2"
CARD, CARD_IN, CARD_DARK, STRIKER, GOLD = "#C9A56A", "#7C5B36", "#5E4327", "#5A3A2C", "#F4D27A"
DAY, DAY_SHADE = "#F4E3BE", "#E3CC9C"
PAGE: Box = (0, 0, 1280, 720)


class MatchError(ValueError):
    """The matches cannot be laid like this; the message says what to change."""


# ---------------------------------------------------------------- cutting and placing


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 24) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def _soft(x: float, y: float, w: float, h: float, r: float) -> list[Point]:
    corners = ((x + w - r, y + h - r, 0.0), (x + r, y + h - r, PI / 2), (x + r, y + r, PI), (x + w - r, y + r, 1.5 * PI))
    return [(a + r * cos(t + PI / 2 * i / 5), b + r * sin(t + PI / 2 * i / 5)) for a, b, t in corners for i in range(6)]


def _placed(shape: Sequence[Point], x: float, y: float, turn: float, size: float = 1) -> list[Point]:
    c, s = cos(turn) * size, sin(turn) * size
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in shape]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- fire


FLAME = ((0.0, -1.0), (0.10, -0.72), (0.28, -0.45), (0.37, -0.14), (0.27, 0.16), (0.0, 0.285), (-0.27, 0.16), (-0.36, -0.12), (-0.25, -0.38), (-0.075, -0.60))


def flame(paper: Print, x: float, y: float, high: float, *, lean: float = 0.0, core: bool = True) -> None:
    """A flame whose tip is exactly ``high`` above (x, y); ``lean`` bends the tip sideways, as a share of the height."""
    def shape(k: float, drop: float) -> list[Point]:
        ring = [(u * 0.78 * high * k, v * high * k * (1.0 if v < 0 else 0.45) + drop * high) for u, v in FLAME]
        return [(x + u + lean * high * max(0.0, -v / high) ** 1.6, y + v) for u, v in curve(ring, 6)]
    for k, drop, color in ((1.0, 0.0, FIRE), (0.76, 0.03, FIRE_MID), (0.50, 0.055, FIRE_IN)):
        paper.fill(shape(k, drop), color)
    if core and high > 40:
        paper.fill(shape(0.27, 0.06), FIRE_CORE)


def glow(paper: Print, x: float, y: float, r: float, ground: str = NIGHT, *, warm: str = "#F6A93B", box: Box = PAGE, rings: int = 4) -> None:
    """Rings of light around a flame, brighter towards the middle."""
    for i in range(rings):
        size = r * (1 - 0.21 * i)
        crop(paper, [_oval(x, y, size, sides=72)], mix(ground, warm, 0.05 + 0.055 * i + 0.012 * i * i), box)


def sparks(paper: Print, x: float, y: float, reach: float, count: int, *, seed: int = 3, size: float = 1.0) -> None:
    q = random.Random(seed)
    for _ in range(count):
        a, r = q.uniform(-PI * 0.98, -PI * 0.02), reach * q.uniform(0.35, 1)
        paper.fill(_oval(x + r * cos(a), y + r * sin(a), q.choice((1.8, 2.4, 3.2, 4.4)) * size, sides=9), q.choice((FIRE_MID, FIRE_MID, FIRE_IN)))


# ---------------------------------------------------------------- one match


def match(paper: Print, x: float, y: float, long: float, wide: float = 14, turn: float = PI / 2, *, burnt: float = 0.0, lit: bool = False, fire: float = 0.0, lean: float = 0.0, char: str = CHAR, seed: int = 1) -> Point:
    """One match. Its head is at (x, y) and the stick runs ``long`` in the direction ``turn`` (π/2: head up).

    ``burnt`` is the share of the length that has turned black; a flame sits exactly at its end. Returns that point."""
    if not 0 <= burnt <= 1:
        raise MatchError("烧掉的要在 0 和 1 之间")
    if long < wide * 4:
        raise MatchError("火柴太短，看着不像火柴；长度至少是粗细的四倍")
    q, half, edge = random.Random(seed), wide / 2, long * burnt
    put = lambda shape, color: paper.fill(_placed(shape, x, y, turn), color)  # noqa: E731
    if edge < long - 1:
        start = max(edge, wide * 0.5)
        put([(start, -half), (long, -half), (long, half), (start, half)], WOOD)
        put([(start, half * 0.15), (long, half * 0.15), (long, half), (start, half)], WOOD_SHADE)
        put([(start, half * 0.72), (long, half * 0.72), (long, half), (start, half)], WOOD_DARK)
        if wide > 9:
            for _ in range(round(long / 90)):
                a, v = q.uniform(start, max(start, long - wide * 3)), q.uniform(-half * 0.8, 0)
                put([(a, v), (min(long, a + wide * q.uniform(1.6, 3.4)), v + 0.3), (a, v + max(0.9, wide * 0.07))], WOOD_SHADE)
    if burnt:
        bend = lambda u: -wide * 0.75 * (1 - u) ** 2 * min(1.0, edge / (wide * 5))  # noqa: E731
        line = [(edge * i / 14, bend(i / 14) + wide * 0.10 * sin(i * 1.9 + seed)) for i in range(15)]
        put(_ribbon(line, lambda u: wide * (0.52 + 0.46 * u + 0.06 * sin(u * 31))), char)
        put(_oval(-wide * 0.1, bend(0), wide * 0.55, wide * 0.50, sides=14), char)
        if edge < long - 1:
            put([(edge - wide * 0.35, -half * 0.94), (edge, -half), (edge + wide * 0.22, -half * 0.3), (edge + wide * 0.05, half * 0.25), (edge + wide * 0.25, half * 0.7), (edge, half), (edge - wide * 0.35, half * 0.94)], EMBER if lit else "#6B4630")
    else:
        put(_oval(0, 0, wide * 1.05, wide * 0.72, sides=22), char if lit else RED)
        if not lit:
            put(curve([(-wide * 0.72, wide * 0.42), (0, wide * 0.70), (wide * 0.80, wide * 0.42), (wide * 0.62, wide * 0.18), (-wide * 0.10, wide * 0.36)], 5), RED_DARK)
            put(_oval(-wide * 0.42, -wide * 0.26, wide * 0.30, wide * 0.15, sides=12), RED_LIGHT)
    tip = _placed([(edge, 0)], x, y, turn)[0]
    if lit:
        flame(paper, *tip, fire or wide * 6, lean=lean)
    return tip


# ---------------------------------------------------------------- boxes


def _sun(paper: Print, x: float, y: float, r: float, turn: float = 0) -> None:
    """The mark on the box: a sun with a drop of fire in it."""
    for i in range(24):
        a = 2 * PI * i / 24 + turn
        paper.fill([(x + r * cos(a - 0.055), y + r * sin(a - 0.055)), (x + r * cos(a + 0.055), y + r * sin(a + 0.055)), (x + r * 0.64 * cos(a + 0.03), y + r * 0.64 * sin(a + 0.03)), (x + r * 0.64 * cos(a - 0.03), y + r * 0.64 * sin(a - 0.03))], GOLD)
    paper.fill(_oval(x, y, r * 0.56, sides=40), GOLD)
    paper.fill(_oval(x, y, r * 0.48, sides=40), RED)
    drop = curve([(u * r * 0.33, v * r * 0.33 + r * 0.14) for u, v in ((0, -1.62), (0.16, -1.16), (0.46, -0.72), (0.60, -0.22), (0.44, 0.26), (0, 0.46), (-0.44, 0.26), (-0.58, -0.20), (-0.40, -0.62), (-0.12, -0.96))], 6)
    paper.fill(_placed(drop, x, y, turn), FIRE_CORE)


def open_box(paper: Print, x: float, y: float, size: float = 1.0, turn: float = -0.16, *, count: int = 14, gone: Sequence[int] = (8,), shadow: str = DEEP, seed: int = 4) -> None:
    """A matchbox seen from above, its drawer pulled out; ``gone`` lists the places that are empty."""
    q = random.Random(seed)
    put = lambda shape, color: paper.fill(_placed(shape, x, y, turn, size), color)  # noqa: E731
    put(_soft(26, 34, 330, 520, 6), shadow)
    put(_soft(0, -6, 316, 300, 5), CARD)
    put(_rect(10, 6, 296, 290), CARD_IN)
    put(_rect(10, 6, 296, 22), CARD_DARK)
    step = 280 / count
    for i in range(count):
        left, top, lean = 20 + i * step, 26 + q.uniform(0, 16), q.uniform(-1.5, 1.5)
        if i in gone:
            continue
        put([(left + 5, top + 18), (left + 18, top + 18), (left + 18 + lean, 300), (left + 5 + lean, 300)], "#4A331C")
        put([(left, top + 16), (left + 7.5, top + 16), (left + 7.5 + lean, 300), (left + lean, 300)], WOOD)
        put([(left + 7.5, top + 16), (left + 13, top + 16), (left + 13 + lean, 300), (left + 7.5 + lean, 300)], WOOD_SHADE)
        put(_oval(left + 6.5, top + 15, 8.6, 14), RED)
        put(curve([(left + 9, top + 2), (left + 15, top + 12), (left + 13, top + 27), (left + 7, top + 29), (left + 11, top + 16)], 5), RED_DARK)
        put(_oval(left + 3.6, top + 10, 2.2, 4.6, sides=10), RED_LIGHT)
    put(_rect(-8, 214, 332, 14), "#4C3721")
    put(_soft(-8, 224, 332, 290, 5), RED)
    put(_rect(-8, 224, 26, 290), STRIKER)
    for i in range(172):
        dot = (-4 + 7 * (i % 4) + (3 if (i // 4) % 2 else 0), 230 + i // 4 * 6.4)
        if dot[0] < 16:
            put(_oval(*dot, 1.7, sides=6), "#2E1C17")
    put(_rect(18, 224, 3, 290), RED_DARK)
    put(_soft(38, 242, 268, 254, 4), GOLD)
    put(_soft(46, 250, 252, 238, 3), NIGHT)
    _sun(paper, *_placed([(172, 366)], x, y, turn, size)[0], 104 * size, turn)


def side_box(paper: Print, x: float, y: float, w: float, h: float, *, pulled: float = 0.0, label: str = RED, inside: int = 7) -> None:
    """A closed matchbox from its long side, standing on (x, y); ``pulled`` is how far the drawer sticks out to the right."""
    if pulled:
        paper.rect(x + w, y - h * 0.88, pulled, h * 0.80, CARD)
        paper.rect(x + w, y - h * 0.88, pulled, h * 0.12, CARD_DARK)
        paper.rect(x + w + pulled - 5, y - h * 0.88, 5, h * 0.80, CARD_IN)
        for i in range(inside):
            level = y - h * (0.90 + 0.028 * (i % 3))
            at = x + w + pulled * (0.16 + 0.68 * i / max(1, inside - 1))
            paper.fill(_oval(at, level, h * 0.085, h * 0.10, sides=12), RED)
    paper.rect(x, y - h, w, h, label)
    paper.rect(x, y - h * 0.16, w, h * 0.16, mix(label, INK, 0.32))
    paper.rect(x + w * 0.05, y - h * 0.80, w * 0.90, h * 0.54, STRIKER)
    for i in range(int((w * 0.90 - 14) / 9)):
        for j in range(3):
            paper.fill(_oval(x + w * 0.05 + 6 + i * 9 + (4.5 if j % 2 else 0), y - h * 0.80 + h * 0.54 * (j + 0.5) / 3, 1.8, sides=6), "#2E1C17")


# ---------------------------------------------------------------- the numbers


def burning(paper: Print, values: Sequence[float], total: float, box: Box, *, focus: int | None = None, ground: str = NIGHT, window: Box = PAGE) -> list[Point]:
    """Matches side by side, each as long as ``total``: burnt from the left exactly as far as its number."""
    if not 1 <= len(values) <= 6:
        raise MatchError("火柴要 1–6 根")
    if min(values) < 0 or total <= 0 or max(values) > total:
        raise MatchError("每个数要在 0 和 total 之间；total 是整根火柴的长度")
    x, y, w, h = box
    row = h / len(values)
    wide = min(17.0, row * 0.17)
    if w < 300 or row < 64:
        raise MatchError("地方太小；整张图至少 300 宽，一根火柴至少占 64 高")
    fire, tips = min(row * 0.60, 86.0), []
    level = lambda i: y + row * (i + 0.72)  # noqa: E731
    if focus:
        glow(paper, x + w * values[focus - 1] / total, level(focus - 1) - fire * 0.4, min(row * 1.05, 150), ground, box=window)
    for i, v in enumerate(values):
        tips.append(match(paper, x, level(i), w, wide, 0.0, burnt=v / total, lit=True, fire=fire * (1 if i + 1 == focus or not focus else 0.62), lean=0.10, char=ASH, seed=i + 2))
    return tips


def flames(paper: Print, values: Sequence[float], box: Box, *, ground: str = NIGHT, bundles: Sequence[int] = (), window: Box = PAGE) -> list[Point]:
    """Flames side by side, each exactly as high as its number, on one line; returns where the tips are."""
    if not 1 <= len(values) <= 5 or min(values) <= 0:
        raise MatchError("火苗要 1–5 个，数都要大于 0")
    if min(values) < max(values) * 0.10:
        raise MatchError("最小的火苗不到最高的一成，看不清；换一种画法")
    x, y, w, h = box
    step, stem = w / len(values), min(150.0, h * 0.30)
    tall = h - stem
    if step < 110 or tall < 120:
        raise MatchError("地方太小；一个火苗至少占 110 宽，整张图至少 175 高")
    tips = []
    for i, v in enumerate(values):
        at, high = x + step * (i + 0.5), tall * v / max(values)
        glow(paper, at, y + tall - high * 0.42, min(step * 0.62, 90 + high * 0.55), ground, box=window)
    for i, v in enumerate(values):
        at, high, count = x + step * (i + 0.5), tall * v / max(values), bundles[i] if i < len(bundles) else 1
        for j in range(count):
            spread = (j - (count - 1) / 2) * 15
            match(paper, at + spread, y + tall + abs(spread) * 0.10, stem - abs(spread) * 0.10, 13, PI / 2 - spread * 0.0022, burnt=0.16, seed=i * 7 + j)
        if count > 2:
            band = count * 15 * 0.98
            paper.rect(at - band / 2, y + tall + stem * 0.62, band, 12, RED)
            paper.rect(at - band / 2, y + tall + stem * 0.62 + 8, band, 4, RED_DARK)
        flame(paper, at, y + tall, high)
        tips.append((at, y + tall - high))
    return tips


def tray(paper: Print, count: int, spent: int, box: Box, columns: int, *, lit: bool = False) -> list[Point]:
    """One match is one: they stand in drawers, those that are used are black. Returns their heads, in reading order."""
    if not 1 <= count <= 120 or not 0 <= spent <= count or columns < 1:
        raise MatchError("火柴最多 120 根，用掉的不能比总数多")
    x, y, w, h = box
    rows = math.ceil(count / columns)
    row, step = h / rows, (w - 20) / columns
    wide = min(step * 0.44, 15.0)
    if step < 11 or row < 58:
        raise MatchError("地方太小，火柴挤在一起；放宽一些，或者少放几根")
    heads = []
    for r in range(rows):
        top, deep, here = y + row * r + row * 0.05, row * 0.90, min(columns, count - r * columns)
        long = 20 + step * here
        paper.fill(_soft(x, top, long, deep, 5), CARD)
        paper.rect(x + 7, top + 7, long - 14, deep - 14, CARD_IN)
        paper.rect(x + 7, top + 7, long - 14, min(12, deep * 0.12), CARD_DARK)
        for c in range(here):
            i = r * columns + c
            at = (x + 10 + step * (c + 0.5), top + 13 + wide * 1.3 + 3 * sin(i * 2.4))
            heads.append(at)
            last = lit and i == spent - 1
            match(paper, *at, top + deep - 9 - at[1], wide, PI / 2, burnt=(0.12 if last else 0.34 + 0.10 * sin(i * 1.7)) if i < spent else 0.0, lit=last, fire=wide * 5.4 if last else 0, seed=i)
    return heads


def relay(paper: Print, values: Sequence[float], box: Box, *, ground: str = NIGHT, fire: float = 74, window: Box = PAGE) -> list[Point]:
    """Matches standing in a row, each lit by the one before; ``values`` (0–1) is how far each has burnt down."""
    if not 2 <= len(values) <= 6 or min(values) < 0 or max(values) > 0.9:
        raise MatchError("接力要 2–6 根火柴，每根烧掉 0–0.9")
    x, y, w, h = box
    step, long = w / len(values), h - fire
    if step < 90 or long < 150:
        raise MatchError("地方太小；一根火柴至少占 90 宽，整排至少 225 高")
    spots = [(x + step * (i + 0.5), y + fire) for i in range(len(values))]
    middles = [(px, py + long * v - fire * 0.35) for (px, py), v in zip(spots, values)]
    room = min(min(px - window[0], window[0] + window[2] - px, py - window[1]) for px, py in middles)  # rings are never cut off
    for px, py in middles:
        glow(paper, px, py, min(step * 0.56, 150, max(room, fire)), ground, box=window)
    return [match(paper, px, py, long, 17, PI / 2, burnt=max(0.04, v), lit=True, fire=fire, lean=0.10, char=ASH, seed=i + 5) for i, ((px, py), v) in enumerate(zip(spots, values))]


def cabin(paper: Print, x: float, y: float, size: float = 1.0, *, glowing: bool = True) -> None:
    """A little house built of matches; the middle of its front stands on (x, y)."""
    s = size
    for i in range(13):  # the walls: matches laid on each other, heads to the left and right in turn
        level, left = y - (9 + i * 17) * s, i % 2 == 0
        if left:
            match(paper, x - 178 * s, level, 360 * s, 16 * s, 0.0, seed=i)
        else:
            match(paper, x + 178 * s, level, 360 * s, 16 * s, PI, seed=i)
    pane = "#FFD26B" if glowing else CARD_IN
    paper.rect(x - 132 * s, y - 158 * s, 92 * s, 84 * s, pane)
    paper.rect(x + 34 * s, y - 168 * s, 88 * s, 168 * s, pane)
    for turn, px, py, long in ((0.0, -146, -166, 122), (0.0, -146, -66, 122), (PI / 2, -140, -172, 112), (PI / 2, -34, -172, 112), (PI / 2, -86, -160, 88), (0.0, -134, -116, 96), (PI / 2, 28, -182, 182), (PI / 2, 126, -182, 182), (0.0, 16, -174, 124)):
        match(paper, x + px * s, y + py * s, long * s, 11 * s, turn, seed=round(px))
    for i in range(6):  # the gable, shorter and shorter
        half = (172 - i * 24) * s
        match(paper, x - half if i % 2 else x + half, y - (230 + i * 17) * s, half * 2, 16 * s, 0.0 if i % 2 else PI, seed=i + 40)
    for side in (-1, 1):  # the roof leans against the ridge
        top, foot = (x + side * 6 * s, y - 372 * s), (x + side * 226 * s, y - 206 * s)
        turn = math.atan2(foot[1] - top[1], foot[0] - top[0])
        for k in (0, 1):
            match(paper, top[0] + 5 * k * s * side, top[1] - 15 * k * s, math.dist(top, foot), 17 * s, turn, seed=60 + k)
