"""Kites over a hill: a kite flies exactly as high as its number, one small kite is one, the line stays in the hand.

``swallow`` is the painted swallow of Beijing, bare in its bamboo ``frame``, covered with ``blank`` paper or ``painted``;
``diamond``, ``carp`` and ``butterfly`` are its plainer neighbours. ``heights`` lets one kite up for every number, ``flock``
counts them, ``tail`` hangs a bow for every step. Clouds, hills, a spool and somebody holding the line make the rest.
Everything is a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

SKY, GLOW, HALO, CLOUD, CLOUD_DIM, INK, RED = "#CFE4E0", "#DCEBE3", "#E9F1E4", "#F7F6EA", "#E2ECE4", "#1F3A50", "#AE321D"
NAVY, SCARLET, GOLD, CREAM, LEAF, ROSE, BAMBOO, LINE = "#23405A", "#D2442F", "#E9B23C", "#FBF1DC", "#3F8E7C", "#E9826B", "#B98A4E", "#7A5A46"
HILLS = ("#9CC6A8", "#6FA886", "#3F7D66")
PAGE: Box = (0, 0, 1280, 720)


class KiteError(ValueError):
    """The kites cannot be flown like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 26) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _put(paper: Print, x: float, y: float, k: float, turn: float) -> Callable[..., None]:
    c, s = cos(turn) * k, sin(turn) * k
    return lambda shape, color, way=1: crop(paper, [[(x + u * way * c - v * s, y + u * way * s + v * c) for u, v in shape]], color)


# ---------------------------------------------------------------- sky and ground


def cloud(paper: Print, x: float, y: float, k: float = 1.0, *, light: str = CLOUD, dim: str = CLOUD_DIM) -> None:
    for color, drop in ((dim, 10), (light, 0)):
        for u, v, r in ((-92, 6, 30), (-50, -16, 42), (4, -28, 52), (60, -10, 40), (100, 8, 26)):
            crop(paper, [_oval(x + u * k, y + (v + drop) * k, r * k, r * k * 0.92, sides=32)], color)
        crop(paper, [curve([(x + u * k, y + (v + drop) * k) for u, v in ((-128, 8), (128, 8), (118, 34), (-118, 34))], 4)], color)


def hills(paper: Print, levels: Sequence[float] = (604, 640, 676), colors: Sequence[str] = HILLS, *, swing: float = 22, box: Box = PAGE, phase: float = 0.6) -> None:
    x, y, w, h = box
    for i, (level, color) in enumerate(zip(levels, colors)):
        crop(paper, [[*((u, level + swing * sin(u * 0.0042 + phase + i * 1.8) + swing * 0.36 * sin(u * 0.013 + phase + i * 1.8)) for u in (x + w * n / 80 for n in range(81))), (x + w, y + h), (x, y + h)]], color, box)


def cord(paper: Print, points: Sequence[Point], *, wide: float = 2.6, color: str = LINE) -> None:
    """A line hanging a little between the points."""
    paper.fill(_ribbon(curve(list(points), 14, False), lambda _: wide), color)


def flyer(paper: Print, x: float, y: float, k: float = 1.0, *, coat: str = SCARLET, flip: bool = False) -> Point:
    """Somebody holding the line, feet at (x, y), 90 high at size 1; returns the raised hand."""
    f = -1 if flip else 1
    put = lambda shape, color: paper.fill([(x + u * f * k, y + v * k) for u, v in shape], color)  # noqa: E731
    put(_oval(4, 0, 26, 5, sides=20), mix(HILLS[2], INK, 0.3))
    put([(-9, -34), (-1, -34), (-6, 0), (-13, 0)], NAVY)
    put([(0, -34), (9, -34), (16, 0), (9, 0)], NAVY)
    put(curve([(-11, -66), (8, -66), (12, -30), (-13, -30)], 5), coat)
    put(_ribbon([(3, -61), (18, -78)], lambda _: 6), coat)
    put(_oval(-1, -77, 9.5, sides=20), "#E8B892")
    put(curve([(-11, -78), (-6, -89), (6, -88), (4, -81), (-6, -74)], 5), "#2B211C")
    return x + 18 * f * k, y - 78 * k


def spool(paper: Print, x: float, y: float, k: float = 1.0, *, thread: str = SCARLET) -> Point:
    """A wooden reel wound with line, 300 wide and 340 high at size 1, its middle at (x, y); returns where the line leaves it."""
    put = _put(paper, x, y, k, 0)
    dark = mix(BAMBOO, INK, 0.35)
    put(_rect(-22, -250, 44, 500), dark)
    put(_rect(-22, -250, 14, 500), BAMBOO)
    put(_rect(-112, -120, 224, 240), thread)
    put(_rect(44, -120, 68, 240), mix(thread, INK, 0.24))
    for i in range(11):
        put([(-112, -104 + i * 20), (112, -112 + i * 20), (112, -108.5 + i * 20), (-112, -100.5 + i * 20)], mix(thread, INK, 0.30))
    for v in (-160, 120):
        put(_rect(-150, v, 300, 40), BAMBOO)
        put(_rect(60, v, 90, 40), mix(BAMBOO, INK, 0.2))
        put(_rect(-150, v + 32, 300, 8), dark)
        put(_rect(-150, v, 300, 6), mix(BAMBOO, "#FFFFFF", 0.35))
    return x + 112 * k, y - 60 * k


# ---------------------------------------------------------------- the kites; all around (0, 0), about 780 wide at size 1


_WING = curve([(0, -118), (70, -150), (170, -186), (280, -196), (362, -164), (388, -112), (356, -72), (270, -66), (170, -52), (80, -26), (0, 0)], 8)
_WING_IN = curve([(40, -112), (110, -140), (200, -164), (286, -172), (344, -146), (362, -112), (338, -90), (262, -86), (170, -74), (90, -52), (40, -40)], 8)
_LEG = curve([(4, 52), (34, 96), (92, 190), (150, 300), (112, 322), (74, 300), (38, 214), (8, 140)], 8)
_BODY = curve([(0, -116), (48, -96), (60, -40), (50, 24), (24, 84), (0, 104), (-24, 84), (-50, 24), (-60, -40), (-48, -96)], 8)
_HEAD = curve([(0, -226), (44, -212), (62, -168), (48, -124), (0, -104), (-48, -124), (-62, -168), (-44, -212)], 8)
SWALLOW_TOP, SWALLOW_WIDE = 226, 388


def swallow(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, state: str = "painted", main: str = NAVY, accent: str = SCARLET) -> Point:
    """The swallow of Beijing: ``frame`` of bamboo, covered with ``blank`` paper, ``painted``. Returns where the line is tied."""
    if state not in ("frame", "blank", "painted"):
        raise KiteError("风筝的样子可选：frame 骨架、blank 白纸、painted 画好的")
    put = _put(paper, x, y, k, turn)
    tie = (x - (-10) * sin(turn) * k, y + (-10) * cos(turn) * k)
    if state == "frame":
        rod = lambda pts, way=1, wide=9: put(_ribbon(curve(list(pts), 8, False), lambda _: wide), BAMBOO, way)  # noqa: E731
        for way in (-1, 1):
            rod([(0, -118), (70, -150), (170, -186), (280, -196), (362, -164), (388, -112), (356, -72), (270, -66), (170, -52), (80, -26), (0, 0)], way)
            rod([(4, 40), (34, 96), (92, 190), (150, 300)], way)
            rod([(8, 60), (38, 214), (74, 300), (118, 318), (150, 300)], way, 7)
            rod([(0, -60), (170, -118), (380, -118)], way, 7)
        for ring in (_BODY, _HEAD):
            put(_ribbon([*ring, ring[0]], lambda _: 9), BAMBOO)
        rod([(0, -226), (0, -60), (0, 104)])
        for u, v in ((0, -112), (0, 0), (-170, -118), (170, -118), (-60, -40), (60, -40)):
            put(_rect(u - 8, v - 8, 16, 16), accent)
        return tie
    if state == "blank":
        edge = mix(CREAM, BAMBOO, 0.55)
        for way in (-1, 1):
            put(_LEG, edge, way)
            put(_WING, edge, way)
            put(_WING_IN, CREAM, way)
            put(curve([(20, 110), (48, 150), (96, 236), (128, 300), (108, 306), (74, 262), (38, 190)], 8), CREAM, way)
        put(_BODY, edge)
        put(curve([(u * 0.80, v * 0.84 - 1) for u, v in _BODY[::8]], 8), CREAM)
        put(_HEAD, edge)
        put([(u * 0.82, -165 + (v + 165) * 0.82) for u, v in _HEAD], CREAM)
        return tie
    for way in (-1, 1):  # the scissor tail
        put(_LEG, main, way)
        put(curve([(22, 112), (48, 150), (96, 236), (128, 300), (108, 306), (74, 262), (40, 190)], 8), accent, way)
        put(curve([(40, 160), (66, 200), (98, 262), (108, 292), (92, 280), (62, 226)], 8), GOLD, way)
        for i in range(3):
            put(_oval(56 + i * 22, 188 + i * 42, 7, sides=14), CREAM, way)
    for way in (-1, 1):  # the wings: an eye at the tip, two peonies, leaves
        put(_WING, main, way)
        put(_WING_IN, CREAM, way)
        for share, color in ((1, accent), (0.76, GOLD), (0.52, main), (0.26, CREAM)):
            put(_oval(318, -128, 44 * share, 38 * share), color, way)
        for u, v, r in ((196, -120, 46), (96, -92, 34)):
            for i in range(8):
                a = 2 * PI * i / 8
                put(_oval(u + r * 0.62 * cos(a), v + r * 0.56 * sin(a), r * 0.42, r * 0.36, a, 16), accent, way)
            for i in range(6):
                a = 2 * PI * i / 6 + 0.3
                put(_oval(u + r * 0.34 * cos(a), v + r * 0.30 * sin(a), r * 0.30, r * 0.25, a, 14), ROSE, way)
            put(_oval(u, v, r * 0.24, r * 0.22, sides=16), GOLD, way)
        for u, v, a in ((250, -150, 0.3), (258, -98, -0.2), (142, -142, 0.5), (146, -72, -0.3)):
            put(_oval(u, v, 17, 7, a, 16), LEAF, way)
    put(_BODY, main)
    put(curve([(0, -92), (32, -78), (42, -32), (34, 20), (14, 66), (0, 78), (-14, 66), (-34, 20), (-42, -32), (-32, -78)], 8), CREAM)
    for i in range(4):
        z, w = -52 + i * 34, 30 - i * 5
        put(curve([(-w, z - 10), (0, z + 8), (w, z - 10), (w - 4, z + 4), (0, z + 22), (-w + 4, z + 4)], 6), (accent, main, GOLD, accent)[i])
    put(_HEAD, main)
    for way in (-1, 1):
        put(_oval(25, -168, 21, 25, 0.15), CREAM, way)
        put(_oval(23, -164, 12, 15, sides=18), "#152330", way)
        put(_oval(19, -170, 4, 5, sides=12), CREAM, way)
        put(curve([(4, -196), (28, -208), (50, -192), (30, -198)], 6), GOLD, way)
    put([(-13, -142), (13, -142), (0, -112)], accent)
    put(_oval(0, -204, 7, sides=14), accent)
    return tie


def diamond(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, colors: tuple[str, str] = (GOLD, SCARLET), bows: int = 3, tail: bool = True) -> Point:
    """A plain diamond, 200 wide and 260 high at size 1, with bows on its tail."""
    put, (light, other) = _put(paper, x, y, k, turn), colors
    if tail:
        line = curve([(0, 150), (26, 205), (-16, 255), (14, 310), (-6, 350)], 8, False)
        put(_ribbon(line, lambda _: 5), LINE)
        for i in range(bows):
            u, v = line[int((i + 1) * (len(line) - 1) / bows)]
            for way in (-1, 1):
                put([(u, v), (u + way * 26, v - 15), (u + way * 26, v + 15)], other)
    put([(0, -110), (100, 0), (0, 150)], mix(light, INK, 0.12))
    put([(0, -110), (-100, 0), (0, 150)], light)
    put([(0, -110), (100, 0), (0, 0)], other)
    put([(0, 150), (-100, 0), (0, 0)], other)
    put(_ribbon([(0, -110), (0, 150)], lambda _: 4), CREAM)
    put(_ribbon([(-100, 0), (100, 0)], lambda _: 4), CREAM)
    return x, y


def carp(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, main: str = SCARLET) -> Point:
    """A carp, about 420 long at size 1, swimming to the left."""
    put = _put(paper, x, y, k, turn)
    put(curve([(128, -6), (170, -52), (232, -84), (214, -30), (222, 6), (240, 66), (176, 44), (130, 14)], 7), GOLD)
    put([(150, -8), (222, -60), (226, -48), (152, 0)], main)
    put([(150, 6), (228, 50), (222, 58), (150, 14)], main)
    put(curve([(-20, -66), (24, -112), (86, -96), (92, -50)], 7), GOLD)
    put(curve([(-30, 60), (4, 104), (52, 96), (40, 56)], 7), GOLD)
    put(curve([(-190, 0), (-160, -46), (-90, -76), (0, -76), (90, -44), (142, -4), (90, 40), (0, 72), (-90, 72), (-160, 44)], 8), main)
    put(curve([(-188, 8), (-150, 22), (-60, 34), (50, 26), (120, 8), (80, 42), (0, 70), (-90, 70), (-160, 44)], 8), CREAM)
    for r in range(3):
        for c in range(4):
            u, v = -64 + c * 46 + (22 if r % 2 else 0), -46 + r * 24
            if u < 100 - r * 8:
                put([(u + 20 * cos(a), v + 17 * sin(a)) for a in (-PI / 2 + PI * n / 10 for n in range(11))], GOLD)
                put([(u - 5 + 18 * cos(a), v + 15 * sin(a)) for a in (-PI / 2 + PI * n / 10 for n in range(11))], main)
    put(_oval(-140, -14, 17, sides=20), CREAM)
    put(_oval(-143, -13, 9, sides=16), "#152330")
    return x, y


def butterfly(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, main: str = LEAF) -> Point:
    """A butterfly, about 440 wide at size 1."""
    put = _put(paper, x, y, k, turn)
    for way in (-1, 1):
        put(curve([(6, -30), (60, -130), (150, -170), (214, -138), (206, -66), (130, -14), (10, 4)], 8), main, way)
        put(curve([(6, 0), (110, 14), (160, 66), (136, 134), (78, 150), (34, 90)], 8), NAVY, way)
        put(curve([(34, -44), (76, -112), (146, -142), (186, -120), (178, -74), (120, -36)], 8), CREAM, way)
        put(curve([(30, 20), (98, 32), (134, 70), (118, 116), (80, 124), (48, 76)], 8), GOLD, way)
        for u, v, r, color in ((134, -96, 30, SCARLET), (134, -96, 15, GOLD), (90, 78, 21, SCARLET), (90, 78, 10, CREAM)):
            put(_oval(u, v, r, sides=22), color, way)
        put(_ribbon(curve([(4, -76), (24, -120), (54, -142)], 6, False), lambda _: 5), NAVY, way)
        put(_oval(56, -143, 7, sides=14), NAVY, way)
    put(curve([(0, -84), (15, -60), (13, 40), (0, 100), (-13, 40), (-15, -60)], 7), NAVY)
    return x, y


# ---------------------------------------------------------------- the numbers


def heights(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """One kite for every number, its middle flying exactly that high above the grass; returns the middles."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise KiteError("要 2–7 只风筝，数都要大于 0")
    if min(values) < max(values) * 0.12:
        raise KiteError("最低的不到最高的八分之一，会贴在草地上；换一种画法")
    x, y, w, h = box
    step = w / len(values)
    size = min(step * 0.62, h * 0.30, 150.0)
    if size < 44:
        raise KiteError("地方太小，风筝看不清；放大一些，或者少放几只")
    grass, k, out = y + h - 26, size / 260, []
    top = y + size * 0.44
    for i, v in enumerate(values, 1):
        out.append((x + step * (i - 0.5), grass - (grass - top) * v / max(values)))
    for (mid, at), v in zip(out, values):
        paper.fill(_ribbon(curve([(mid, at), (mid + 7, (at + grass) / 2), (mid - step * 0.12, grass + 4)], 12, False), lambda _: 2.6), LINE)
    crop(paper, [curve([(x, grass + 4), (x + w * 0.25, grass - 5), (x + w * 0.5, grass + 3), (x + w * 0.75, grass - 4), (x + w, grass + 4), (x + w, y + h), (x, y + h)], 8)], HILLS[1], box)
    crop(paper, [_rect(x, grass + 9, w, y + h - grass - 9)], HILLS[2], box)
    for i, (mid, at) in enumerate(out, 1):
        paper.fill(_rect(mid - step * 0.12 - 7, grass - 4, 14, 14), BAMBOO)
        diamond(paper, mid, at, k, colors=(GOLD, SCARLET) if i == focus else (("#8FB9C4", NAVY), ("#A9CDB8", LEAF), ("#B9C3D6", "#4F6A8C"))[i % 3], tail=False)
    return out


def places(count: int, box: Box, *, seed: int = 6) -> tuple[list[Point], float]:
    """Loose places for ``count`` small kites from the top row down, and their size."""
    x, y, w, h = box
    if not 1 <= count <= 100:
        raise KiteError("风筝最多 100 只，再多就数不清了")
    rows = min(range(1, 13), key=lambda r: abs(math.log((w / (math.ceil(count / r) + 0.5)) / (h / r) / 0.86)) + (0.0 if count % r == 0 else 0.12))
    across = math.ceil(count / rows)
    wide, deep, q = w / (across + (0.5 if rows > 1 else 0)), h / rows, random.Random(seed)
    k = min(wide * 0.80 / 200, deep * 0.80 / 300, 0.72)
    if k < 0.085:
        raise KiteError("地方太小，一只风筝看不清；放大一些，或者少放几只")
    slack_x, slack_y = max(0.0, wide / 2 - 108 * k), max(0.0, deep / 2 - 172 * k)
    return [(x + wide * (i % across + 0.5 + (0.5 if i // across % 2 else 0)) + q.uniform(-slack_x, slack_x), y + deep * (i // across + 0.5) - 20 * k + q.uniform(-slack_y, slack_y)) for i in range(count)], k


def flock(paper: Print, count: int, up: int, box: Box, *, ground: str = SKY) -> list[Point]:
    """One small kite is one: the first ``up`` are coloured, the rest are only pale paper."""
    if not 0 <= up <= count:
        raise KiteError("飞起来的不能比总数多")
    spots, k = places(count, box)
    pairs = ((GOLD, SCARLET), ("#8FB9C4", NAVY), ("#A9CDB8", LEAF), (ROSE, "#7C2F3E"))
    pale, tones = (mix(ground, "#FFFFFF", 0.45), mix(ground, INK, 0.16)), {}
    for i, (x, y) in enumerate(spots):
        light, other = pairs[(i * 3 + i // 7) % 4] if i < up else pale
        a = 0.16 * sin(i * 2.3)
        c, s = cos(a) * k, sin(a) * k
        at = lambda shape, x=x, y=y, c=c, s=s: [(x + u * c - v * s, y + u * s + v * c) for u, v in shape]  # noqa: E731
        tones.setdefault((1, light), []).append(at([(0, -110), (100, 0), (0, 150), (-100, 0)]))
        tones.setdefault((2, other), []).extend([at([(0, -110), (100, 0), (0, 0)]), at([(0, 150), (-100, 0), (0, 0)]), at([(0, 150), (-26, 184), (26, 184)])])
    for (_, color), shapes in sorted(tones.items(), key=lambda entry: entry[0]):  # kites never touch, so one colour can go down for all of them
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def tail(paper: Print, bows: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A kite whose long tail carries one bow for every step, from left to right; returns the middle of each bow."""
    if not 2 <= bows <= 6:
        raise KiteError("尾巴上要系 2–6 个结")
    x, y, w, h = box
    size = min(h * 0.62, w * 0.17)
    if size < 70:
        raise KiteError("地方太小，结看不清；放大一些，或者少系几个")
    k, left = size / 260, x + size * 0.92
    step = (x + w - left) / bows
    swing = h * 0.16
    level = y + h * 0.60
    spots = [(left + step * (i + 0.5), level + (swing if i % 2 else -swing * 0.4)) for i in range(bows)]
    start = (x + size * 0.72, y + h * 0.50)
    paper.fill(_ribbon(curve([start, *spots, (x + w, level + (swing * 0.2 if bows % 2 else -swing * 0.1))], 14, False), lambda _: 4), LINE)
    diamond(paper, x + size * 0.46, y + h * 0.42, k, turn=-1.05, tail=False)
    r = min(step * 0.22, h * 0.17, 46.0)
    for i, (px, py) in enumerate(spots, 1):
        color = SCARLET if i == focus else (NAVY, LEAF)[i % 2]
        for way in (-1, 1):
            paper.fill(curve([(px, py), (px + way * r * 1.3, py - r * 0.92), (px + way * r * 1.05, py), (px + way * r * 1.3, py + r * 0.92)], 5), color)
            paper.fill([(px, py), (px + way * r * 1.05, py), (px + way * r * 1.22, py + r * 0.72)], mix(color, INK, 0.25))
        paper.fill(_oval(px, py, r * 0.26, sides=18), GOLD)
    return spots
