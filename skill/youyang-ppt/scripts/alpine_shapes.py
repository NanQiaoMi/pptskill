"""Mountains as an old travel poster shows them: flat colour, a lit side, a shaded side, and a ridge between.

The mountain carries the number: in ``summits`` every peak stands exactly as high as its number, on a ``route`` a camp
lies at its true height, the car of a ``ropeway`` hangs exactly as far up the cable as things have come, and in a
``pinewood`` one tree is one. Rock edges are broken again and again at random (always the same for one seed), so no
two ridges are alike. Shapes are cut to size here, so nothing needs a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

NIGHT, DEEP, SKY, TEAL, MIST, CREAM = "#12324A", "#1B536D", "#2C6D83", "#6FA6A4", "#C9D3AC", "#FFF3DD"
SNOW, SHADE, HALF, INK, RED, WINE = "#FFF3DD", "#3F5C93", "#6D86B8", "#16303F", "#BB2D1A", "#96231B"
PAPER, SAND, HAZE, FAR_SNOW, FAR_SHADE, FAR_HALF = "#F6E7C8", "#EBD3A2", "#9FA9B8", "#F5E3CB", "#7F8DB4", "#A9B2CC"
WOODS = (("#5C8C86", "#3E7370"), ("#2F6259", "#1F4B45"), ("#143732", "#0F2C29"))
LAMP, TENT, TENT_DARK = "#FFD27A", "#F0A03C", "#C4702A"
PAGE: Box = (0, 0, 1280, 720)


class AlpineError(ValueError):
    """The mountain cannot be drawn like this; the message says what to change."""


@dataclass(frozen=True)
class Rock:
    """The colours of one mountain: its lit side, its shaded side and the light that slips into the shade."""

    lit: str = SNOW
    shade: str = SHADE
    half: str = HALF


NEAR, FAR = Rock(), Rock(FAR_SNOW, FAR_SHADE, FAR_HALF)
DUSK = Rock("#F2B98C", "#5A4A7D", "#8A6A98")
MOONLIT = Rock("#A9C3D8", "#24466A", "#416890")


# ---------------------------------------------------------------- cutting, breaking and placing


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 20) -> list[Point]:
    return [(x + a * cos(2 * PI * i / sides), y + (b or a) * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    """Lay shapes down, cut off at the edge of ``box``."""
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _broken(a: Point, b: Point, rough: float, q: random.Random, times: int = 5) -> list[Point]:
    """A straight line broken in the middle, and each half again."""
    line = [a, b]
    for _ in range(times):
        out = [line[0]]
        for u, v in zip(line, line[1:]):
            long, side = math.dist(u, v), q.uniform(-rough, rough)
            out += [((u[0] + v[0]) / 2 - (v[1] - u[1]) * side, (u[1] + v[1]) / 2 + (v[0] - u[0]) * side), v] if long > 5 else [v]
        line = out
    return line


# ---------------------------------------------------------------- sky, snow and mountains


def sky(paper: Print, colors: Sequence[str], levels: Sequence[float], *, box: Box = PAGE, swing: float = 10) -> None:
    """Bands of evening sky; band i begins at ``levels[i]``."""
    if len(colors) != len(levels) + 1:
        raise AlpineError("天空的颜色要比分界多一个")
    x, y, w, h = box
    paper.rect(x, y, w, h, colors[0])
    for i, (color, level) in enumerate(zip(colors[1:], levels)):
        edge = [(x + w * k / 60, level + swing * sin(w * k / 60 * 0.006 + i * 1.7) + swing * 0.5 * sin(w * k / 60 * 0.017 + i)) for k in range(61)]
        crop(paper, [[*edge, (x + w, y + h), (x, y + h)]], color, box)


def far_range(paper: Print, base: float, high: float, color: str = HAZE, *, seed: int = 3, box: Box = PAGE) -> None:
    """A distant range without any light on it."""
    q, x, w = random.Random(seed), box[0], box[2]
    edge = [(x + w * k / 48, base - high * (0.62 * abs(sin(k * 0.24 + seed)) + 0.38 * abs(sin(k * 0.55 + seed * 2))) + q.uniform(-7, 7)) for k in range(49)]
    crop(paper, [[*edge, (x + w, box[1] + box[3]), (x, box[1] + box[3])]], color, box)


def massif(paper: Print, peak: Point, left: float, right: float, foot: float, rock: Rock = NEAR, *, spurs: int = 9, seed: int = 21, rough: float = 0.09, box: Box = PAGE) -> list[Point]:
    """One mountain. A crooked ridge falls from the peak and parts the lit side from the shaded one; returns the outline."""
    px, py = peak
    if foot - py < 20 or right - left < 30 or not left < px < right:
        raise AlpineError("山太小，或者山尖不在山脚中间；山至少 20 高、30 宽")
    q, tall = random.Random(seed), foot - py
    west, east = _broken(peak, (left, foot), rough, q, 6), _broken(peak, (right, foot), rough, q, 6)
    top_y = py + 0.6
    west, east = ([(x, max(top_y, y)) if i else (x, y) for i, (x, y) in enumerate(line)] for line in (west, east))
    ridge, y, i = [peak], py, 0
    while y < foot:
        i += 1
        y = min(foot, y + tall * q.uniform(0.07, 0.13))
        u = (y - py) / tall
        ridge.append((px + (right - px) * (0.30 * u + (1 if i % 2 else -1) * 0.075 * u**0.6 * q.uniform(0.6, 1.3)), y))
    outline = [*west, *east[::-1]]
    crop(paper, [outline], rock.lit, box)
    crop(paper, [[*ridge, *east[::-1]]], rock.shade, box)
    near = lambda line, level: min(line, key=lambda p: abs(p[1] - level))  # noqa: E731
    dark, light = [], []
    for j in range(spurs):
        level = py + tall * (j + 0.7) / spurs
        s = near(ridge, level)
        wide = s[0] - near(west, level + tall * 0.16)[0]
        if wide > 24:
            tip = (s[0] - wide * q.uniform(0.45, 0.8), min(foot, s[1] + wide * q.uniform(0.5, 0.85)))
            dark.append([*_broken(s, tip, 0.12, q, 4), *_broken(tip, (s[0] - wide * 0.08, min(foot, s[1] + wide * q.uniform(0.5, 0.7))), 0.12, q, 4)[1:]])
        wide = near(east, level)[0] - s[0]
        if wide > 24:
            tip = (s[0] + wide * q.uniform(0.5, 0.8), min(foot, s[1] + wide * q.uniform(0.5, 0.9)))
            light.append([*_broken((s[0] + wide * 0.12, s[1] + wide * 0.05), tip, 0.10, q, 4), *_broken(tip, (s[0] + wide * 0.16, min(foot, s[1] + wide * 0.40)), 0.12, q, 4)[1:]])
    for shapes, color in ((dark, rock.shade), (light, rock.half)):
        for shape in shapes:
            crop(paper, [overlap(shape, _hull(outline, foot))], color, box)
    return outline


def _hull(outline: Sequence[Point], foot: float) -> list[Point]:
    """A triangle well inside which every spur lies."""
    x0, x1 = min(p[0] for p in outline), max(p[0] for p in outline)
    top = min(outline, key=lambda p: p[1])
    return [top, (x1, foot), (x0, foot)]


def clouds(paper: Print, level: float, color: str, *, seed: int = 1, high: float = 26, box: Box = PAGE) -> None:
    """A sea of cloud from ``level`` down: round heads, flat colour."""
    q, x, heads = random.Random(seed), box[0] - 40.0, []
    while x < box[0] + box[2] + 40:
        r = high * q.uniform(0.7, 1.6)
        heads.append(_oval(x, level + r * 0.55, r * 1.7, r, 22))
        x += r * 1.75
    crop(paper, [*heads, _rect(box[0], level + high * 0.7, box[2], box[1] + box[3] - level)], color, box)


# ---------------------------------------------------------------- woods


def pine(x: float, y: float, high: float, q: random.Random, boughs: int = 6) -> list[Point]:
    """One spruce with its foot at (x, y), exactly ``high`` tall."""
    left, right = [(x, y - high)], []
    for i in range(1, boughs + 1):
        level, half = y - high + high * 0.9 * i / boughs, high * 0.24 * (i / boughs) ** 0.85
        left += [(x - half, level + q.uniform(0, high * 0.02)), (x - half * 0.45, level - high * 0.03)]
        right += [(x + half, level + q.uniform(0, high * 0.02)), (x + half * 0.45, level - high * 0.03)]
    trunk = high * 0.022
    return [*left[:-1], (x - trunk, y - high * 0.1), (x - trunk, y), (x + trunk, y), (x + trunk, y - high * 0.1), *right[:-1][::-1]]


def hill(x: float, level: float, swing: float, phase: float) -> float:
    return level + swing * sin(x * 0.0052 + phase) + swing * 0.4 * sin(x * 0.013 + phase * 2)


def woods(paper: Print, level: float, swing: float, phase: float, count: int, high: float, colors: tuple[str, str], *, seed: int = 5, gap: tuple[float, float] | None = None, box: Box = PAGE) -> None:
    """A wooded slope; no tree stands in ``gap``, so that something can be seen there."""
    q, x0, w = random.Random(seed), box[0], box[2]
    crop(paper, [[*((x0 + w * k / 50, hill(x0 + w * k / 50, level, swing, phase)) for k in range(51)), (x0 + w, box[1] + box[3]), (x0, box[1] + box[3])]], colors[0], box)
    trees = []
    for i in range(count):
        x = x0 + w * (i + q.uniform(0.05, 0.95)) / count
        size = high * q.uniform(0.62, 1.15)
        if not gap or not gap[0] < x < gap[1]:
            trees.append(pine(x, hill(x, level, swing, phase) + high * 0.07, size, q))
    crop(paper, trees, colors[1], box)


def pinewood(paper: Print, count: int, standing: int, box: Box, columns: int, *, color: str = WOODS[1][1], stump: str = "#B98A58", snow: str = "#F9EED8") -> list[Point]:
    """One tree is one; those that are gone are stumps. Returns the foot of every place, in reading order."""
    if not 1 <= count <= 120 or not 0 <= standing <= count or columns < 1:
        raise AlpineError("树最多 120 棵，还站着的不能比总数多")
    x, y, w, h = box
    rows = math.ceil(count / columns)
    step, high = w / columns, min(h / (rows * 1.06 + 0.04), w / columns * 1.75)
    if step < 16 or high < 26:
        raise AlpineError("地方太小，树画不下；放宽一些，或者少种几棵")
    q, spots = random.Random(8), []
    line = (h - high * 1.05) / max(1, rows - 1) if rows > 1 else 0
    for r in range(rows):
        trees, ends, tops, drift = [], [], [], []
        for c in range(columns):
            i = r * columns + c
            if i >= count:
                break
            at = (x + step * (c + 0.5), y + high * 1.0 + line * r)
            spots.append(at)
            drift.append(_oval(at[0], at[1], min(step * 0.40, high * 0.30), min(step * 0.10, high * 0.05)))
            if i < standing:
                trees.append(pine(*at, high * q.uniform(0.90, 1.0), q))
            else:
                a, b = step * 0.17, high * 0.17
                ends.append([(at[0] - a, at[1] - b), (at[0] + a, at[1] - b), (at[0] + a * 1.25, at[1]), (at[0] - a * 1.25, at[1])])
                tops.append(_oval(at[0], at[1] - b, a, a * 0.42))
        for shapes, tone in ((drift, snow), (trees, color), (ends, mix(stump, INK, 0.35)), (tops, stump)):
            for shape in shapes:
                paper.fill(shape, tone)
    return spots


# ---------------------------------------------------------------- what people put on a mountain


def flag(paper: Print, x: float, y: float, size: float = 1, color: str = RED, pole: str = INK, turn: int = 1) -> None:
    """A flag whose pole stands exactly at (x, y)."""
    s = size
    paper.fill(_rect(x - 1.6 * s, y - 48 * s, 3.2 * s, 48 * s), pole)
    paper.fill(curve([(x, y - 48 * s), (x + 18 * s * turn, y - 52 * s), (x + 38 * s * turn, y - 44 * s), (x + 36 * s * turn, y - 28 * s), (x + 18 * s * turn, y - 33 * s), (x, y - 26 * s)], 5), color)


def tent(paper: Print, x: float, y: float, size: float = 1, *, lit: bool = False) -> None:
    """A ridge tent standing on (x, y)."""
    s = size
    light, dark = (LAMP, TENT) if lit else (TENT, TENT_DARK)
    paper.fill([(x - 34 * s, y), (x - 8 * s, y - 36 * s), (x + 14 * s, y)], light)
    paper.fill([(x - 8 * s, y - 36 * s), (x + 24 * s, y - 32 * s), (x + 42 * s, y), (x + 14 * s, y)], dark)
    paper.fill([(x - 14 * s, y), (x - 8 * s, y - 25 * s), (x - 1 * s, y)], "#FFF6DA" if lit else mix(TENT_DARK, INK, 0.5))


def climber(paper: Print, x: float, y: float, size: float = 1, coat: str = RED, *, turn: int = 1, step: float = 0) -> None:
    """Someone walking uphill with a pack and a pole; the feet are at (x, y)."""
    s, f = size, turn
    at = lambda u, v: (x + u * s * f, y + v * s)  # noqa: E731
    limb = lambda points, w, c: paper.fill(_ribbon([at(*p) for p in points], w * s), c)  # noqa: E731
    limb([(1, -24), (-5 - step, -12), (-8 - step, 0)], 5.5, "#22384A")
    limb([(2, -24), (8 + step, -14), (7 + step, -2)], 5.5, INK)
    paper.fill(_rect(*at(-11 - step if f > 0 else -4 - step, -2.5), 8 * s, 3 * s), INK)
    paper.fill([at(-13, -45), at(-4, -46), at(-3, -26), at(-12, -27)], TENT)
    paper.fill(curve([at(-4, -48), at(6, -46), at(7, -34), at(6, -22), at(-5, -22), at(-6, -35)], 4), coat)
    limb([(3, -42), (10, -34), (17, -34)], 4.4, mix(coat, INK, 0.28))
    limb([(16, -42), (19, 0)], 1.8, INK)
    paper.fill(_oval(*at(3, -53), 5.6 * s, 6 * s), "#E4AE86")
    paper.fill([at(-3.5, -53), at(-2, -61), at(5, -62), at(9.5, -56), at(4, -56)], mix(coat, INK, 0.28))


def hut(paper: Print, x: float, y: float, size: float = 1, *, lit: bool = False, snow: str = SNOW) -> None:
    """A wooden hut under snow, seen from the corner; the front foot of the corner is at (x, y)."""
    s = size
    paper.fill([(x, y), (x + 96 * s, y - 12 * s), (x + 96 * s, y - 52 * s), (x, y - 50 * s)], "#8A5232")
    paper.fill([(x, y), (x - 62 * s, y - 10 * s), (x - 62 * s, y - 46 * s), (x - 32 * s, y - 88 * s), (x, y - 50 * s)], "#5E3626")
    for i in range(1, 5):
        paper.fill([(x, y - 10 * i * s), (x + 96 * s, y - (12 + 8 * i) * s), (x + 96 * s, y - (13.4 + 8 * i) * s), (x, y - (10 * i + 1.4) * s)], "#734226")
    pane = LAMP if lit else "#F3DDA9"
    paper.fill([(x + 18 * s, y - 16 * s), (x + 40 * s, y - 18.6 * s), (x + 40 * s, y - 37 * s), (x + 18 * s, y - 36 * s)], pane)
    paper.fill([(x + 58 * s, y - 20 * s), (x + 80 * s, y - 22.6 * s), (x + 80 * s, y - 39 * s), (x + 58 * s, y - 38 * s)], pane)
    paper.fill([(x - 42 * s, y - 7 * s), (x - 22 * s, y - 3.6 * s), (x - 22 * s, y - 36 * s), (x - 42 * s, y - 37 * s)], pane if lit else "#3E241B")
    paper.fill([(x + 4 * s, y - 44 * s), (x - 32 * s, y - 88 * s), (x + 66 * s, y - 92 * s), (x + 104 * s, y - 48 * s)], snow)
    paper.fill([(x + 4 * s, y - 44 * s), (x - 32 * s, y - 88 * s), (x - 70 * s, y - 42 * s), (x - 66 * s, y - 36 * s), (x - 32 * s, y - 77 * s), (x + 1 * s, y - 36 * s), (x + 104 * s, y - 40 * s), (x + 104 * s, y - 48 * s)], mix(snow, SHADE, 0.34))
    paper.fill(_rect(x + 46 * s, y - 112 * s, 13 * s, 28 * s), "#5E3626")
    paper.fill(_rect(x + 43 * s, y - 116 * s, 19 * s, 6 * s), snow)


def gondola(paper: Print, x: float, y: float, size: float = 1, *, lean: float = 0, rider: bool = True, color: str = RED, dark: str = WINE) -> None:
    """A cable car whose wheel runs on the cable exactly at (x, y)."""
    s = size
    c, d = cos(lean), sin(lean)
    paper.fill([(x + (u * c - v * d) * s, y + (u * d + v * c) * s) for u, v in ((-17, -3), (17, -3), (17, 3), (-17, 3))], INK)
    paper.fill([(x - 2 * s, y), (x + 2 * s, y), (x + 3.4 * s, y + 26 * s), (x - 0.6 * s, y + 26 * s)], INK)
    body = lambda u, v, w, h, r: [(x + (a + r * cos(t)) * s, y + (b + r * sin(t)) * s) for a, b, q in ((u + w - r, v + h - r, 0), (u + r, v + h - r, 1), (u + r, v + r, 2), (u + w - r, v + r, 3)) for t in (q * PI / 2 + PI / 2 * i / 5 for i in range(6))]  # noqa: E731
    paper.fill(body(-38, 26, 76, 56, 8), color)
    paper.fill(body(-38, 64, 76, 18, 8), dark)
    for u in (-31, -9, 13):
        paper.fill(_rect(x + u * s, y + 36 * s, 18 * s, 20 * s), "#FBE7BE")
    if rider:
        paper.fill(_oval(x, y + 48 * s, 4.6 * s), INK)
        paper.fill(_rect(x - 6 * s, y + 51.5 * s, 12 * s, 4.5 * s), INK)
    paper.fill(_rect(x - 34 * s, y + 24 * s, 68 * s, 4 * s), "#F0EAD8")


def stars(paper: Print, count: int, box: Box, color: str = CREAM, *, seed: int = 3) -> None:
    q = random.Random(seed)
    for _ in range(count):
        x, y, r = q.uniform(box[0], box[0] + box[2]), q.uniform(box[1], box[1] + box[3]), q.choice((1.1, 1.4, 1.4, 2.0, 2.8))
        paper.fill([(x + (r if i % 2 else r * 0.45) * 1.3 * cos(PI / 4 * i), y + (r if i % 2 else r * 0.45) * 1.3 * sin(PI / 4 * i)) for i in range(8)] if r > 2 else _oval(x, y, r, sides=7), color)


def boulder(x: float, y: float, r: float, q: random.Random) -> tuple[list[Point], list[Point]]:
    """A fallen rock and its shaded lower side."""
    ring = [(x + r * q.uniform(0.80, 1.12) * cos(2 * PI * i / 9 + 0.2), y + r * q.uniform(0.72, 0.98) * sin(2 * PI * i / 9 + 0.2)) for i in range(9)]
    return ring, [ring[0], *ring[1:5], (x - r * 0.25, y + r * 0.12), (x + r * 0.30, y + r * 0.22)]


# ---------------------------------------------------------------- the numbers


def _checked(values: Sequence[float], most: int, thing: str) -> None:
    if not 1 <= len(values) <= most:
        raise AlpineError(f"{thing}要 1–{most} 个")
    if min(values) <= 0:
        raise AlpineError(f"{thing}的数都要大于 0")


def summits(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, rock: Rock = FAR, main: Rock = NEAR, pennant: bool = True, seed: int = 30) -> list[Point]:
    """Mountains on one level ground, each exactly as high as its number; the highest number fills the box."""
    _checked(values, 6, "山")
    if min(values) < max(values) * 0.08:
        raise AlpineError("最小的山不到最高的一成，看不清；换一种画法，或者把小的合并")
    x, y, w, h = box
    step = w / len(values)
    if step < 110 or h < 120:
        raise AlpineError("地方太小；每座山至少 110 宽，整张图至少 120 高")
    tops = [(x + step * (i + 0.5), y + h - h * v / max(values)) for i, v in enumerate(values)]
    for i in sorted(range(len(values)), key=lambda k: (k + 1 == focus, -values[k])):
        (px, py), v = tops[i], values[i] / max(values)
        half = step * (0.40 + 0.36 * v)
        massif(paper, (px, py), max(px - half, x), min(px + half * 1.02, x + w), y + h, main if i + 1 == focus else rock, spurs=max(4, round(9 * v)), seed=seed + i, rough=0.075, box=(x, y - 1, w, h + 1))
    if pennant and focus:
        flag(paper, *tops[focus - 1], 0.9)
    return tops


def cable(a: Point, b: Point, sag: float = 0.10) -> list[Point]:
    """A cable between two points that hangs a little."""
    drop = math.dist(a, b) * sag
    return [(a[0] + (b[0] - a[0]) * i / 60, a[1] + (b[1] - a[1]) * i / 60 + 4 * drop * i / 60 * (1 - i / 60)) for i in range(61)]


def along(line: Sequence[Point], share: float) -> Point:
    """The point after that share of the line's length."""
    if not 0 <= share <= 1:
        raise AlpineError("走到哪要在 0 和 1 之间")
    parts = [math.dist(a, b) for a, b in zip(line, line[1:])]
    left = sum(parts) * share
    for a, b, long in zip(line, line[1:], parts):
        if left <= long and long:
            return (a[0] + (b[0] - a[0]) * left / long, a[1] + (b[1] - a[1]) * left / long)
        left -= long
    return line[-1]


def pylon(paper: Print, x: float, y: float, foot: float, size: float = 1, color: str = INK) -> None:
    """A mast that carries the cable at (x, y)."""
    s = size
    paper.fill([(x - 3 * s, y), (x + 3 * s, y), (x + 9 * s, foot), (x + 4 * s, foot), (x, y + 18 * s), (x - 4 * s, foot), (x - 9 * s, foot)], color)
    paper.rect(x - 22 * s, y - 3 * s, 44 * s, 6 * s, color)
    for k in range(1, 4):
        level = y + (foot - y) * k / 4
        paper.rect(x - (3 + 6 * k / 4) * s, level, (6 + 12 * k / 4) * s, 2.6 * s, color)


def ropeway(paper: Print, a: Point, b: Point, share: float, *, size: float = 1, sag: float = 0.05, done: str = RED, rest: str = INK) -> Point:
    """A cable from a to b; the car hangs after exactly ``share`` of it, and the cable behind the car is red."""
    line = cable(a, b, sag)
    spot = along(line, share)
    cut = sum(math.dist(p, q) for p, q in zip(line, line[1:])) * share
    behind, walked = [line[0]], 0.0
    for p, q in zip(line, line[1:]):
        walked += math.dist(p, q)
        if walked >= cut:
            break
        behind.append(q)
    paper.fill(_ribbon(line, 3 * size), rest)
    if share > 0:
        paper.fill(_ribbon([*behind, spot], 5 * size), done)
    gondola(paper, *spot, size, lean=math.atan2(b[1] - a[1], b[0] - a[0]))
    return spot


def trail(paper: Print, points: Sequence[Point], color: str = RED, wide: float = 5, dash: float = 13) -> list[Point]:
    """A dashed way through the points, straight from one to the next."""
    line = [points[0]]
    for a, b in zip(points, points[1:]):
        parts = max(1, round(math.dist(a, b) / 4))
        line += [(a[0] + (b[0] - a[0]) * i / parts, a[1] + (b[1] - a[1]) * i / parts) for i in range(1, parts + 1)]
    keep, walked, piece = [], 0.0, [line[0]]
    for a, b in zip(line, line[1:]):
        walked += math.dist(a, b)
        piece.append(b)
        if walked >= dash:
            keep.append(piece)
            walked, piece = 0.0, [b]
    keep.append(piece)
    for part in keep[::2]:
        if len(part) > 1:
            paper.fill(_ribbon(part, wide), color)
    return line
