"""Shadow puppets on a lit screen: hide cut thin, dyed, pierced, and moved from below by rods.

Every character is drawn once in its own coordinates and then put on the stage at the height asked for, so heights can
be numbers. ``lamp`` says how much light there is: at 1 the colours glow, at 0 only a dark figure is left.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable, Sequence

import numpy as np
from house_shapes import Scene, area, curve
from surge_shapes import mix
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

LINE, RED, GREEN, YELLOW = "#2A1510", "#B92B22", "#2E6B45", "#D98A17"
HOLE, GLOW, HALO, EDGE = "#F6D58E", "#FBE6B4", "#F0C172", "#E9B45C"  # the screen, from the lamp outwards
PAPER, WOOD, NIGHT, ROD, HIDE = "#F9E8C2", "#5A2116", "#2C1A12", "#8A5A2C", "#DDB377"
CAST = ("chick", "hen", "rooster", "general", "elder", "keeper")


class PuppetError(ValueError):
    """The scene cannot be staged like this; the message says what to change."""


# ---------------------------------------------------------------- cutting


def _oval(x: float, y: float, a: float, b: float | None = None, sides: int = 32) -> list[Point]:
    return [(x + a * cos(2 * PI * i / sides), y + (b or a) * sin(2 * PI * i / sides)) for i in range(sides)]


def _ribbon(line: Sequence[Point], width: float | Callable[[float], float]) -> list[Point]:
    """A line with a width that may change along it."""
    wide = width if callable(width) else (lambda _: width)
    left, right, m = [], [], len(line) - 1
    for i, (x, y) in enumerate(line):
        (a, b), (c, d) = line[max(0, i - 1)], line[min(m, i + 1)]
        long, k = math.hypot(c - a, d - b) or 1.0, wide(i / m) / 2
        left.append((x - (d - b) / long * k, y + (c - a) / long * k))
        right.append((x + (d - b) / long * k, y - (c - a) / long * k))
    return left + right[::-1]


def _leaf(x: float, y: float, turn: float, long: float, wide: float, bend: float = 0.0, steps: int = 7) -> list[Point]:
    out = []
    for side in (1, -1):
        edge = []
        for i in range(steps + 1):
            u = i / steps
            h = wide * sin(PI * u**0.72) ** 0.85 / 2
            edge.append((x + long * u * cos(turn + bend * u) - side * h * sin(turn), y + long * u * sin(turn + bend * u) + side * h * cos(turn)))
        out += edge if side > 0 else edge[::-1][1:-1]
    return out


def _grow(points: Sequence[Point], by: float) -> list[Point]:
    """The same outline, further out: what is left standing when the inside is cut away."""
    side, out, m = (1 if area(points) > 0 else -1), [], len(points)
    for i in range(m):
        (ax, ay), (bx, by_), (cx, cy) = points[i - 1], points[i], points[(i + 1) % m]
        p, q = math.hypot(bx - ax, by_ - ay) or 1.0, math.hypot(cx - bx, cy - by_) or 1.0
        nx, ny = (by_ - ay) / p + (cy - by_) / q, (ax - bx) / p + (bx - cx) / q
        long = math.hypot(nx, ny) or 1.0
        k = min(1.9, 2 / long) if long > 0.05 else 1.0
        out.append((bx + side * by * nx / long * k, by_ + side * by * ny / long * k))
    return out


def _inside(p: Point, shape: Sequence[Point]) -> bool:
    return sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(shape, [*shape[1:], shape[0]])) % 2 == 1


def _scales(shape: Sequence[Point], box: Box, dx: float, dy: float, r: float) -> list[list[Point]]:
    """Rows of little moons, as cut into armour and feathers; only those that lie wholly in ``shape``."""
    x0, y0, x1, y1 = box
    out, row, y = [], 0, y0
    while y < y1:
        x = x0 + (dx / 2 if row % 2 else 0)
        while x < x1:
            if all(_inside(q, shape) for q in _oval(x, y + r * 0.3, r * 1.15, sides=10)):
                turns = [PI * (0.05 + 0.1 * i) for i in range(10)]
                out.append([(x + r * cos(t), y + r * sin(t)) for t in turns] + [(x + r * cos(t), y + r * 0.1 + r * 0.5 * sin(t)) for t in reversed(turns)])
            x += dx
        y += dy
        row += 1
    return out


class Puppet:
    """One character: coloured pieces of hide, in the order they lie on each other."""

    def __init__(self) -> None:
        self.shapes: list[tuple[str, list[Point]]] = []

    def add(self, color: str, *pieces: Sequence[Point]) -> None:
        self.shapes += [(color, list(piece)) for piece in pieces if len(piece) > 2]

    def part(self, color: str, piece: Sequence[Point], line: float = 6) -> None:
        """A piece with the dark rim that is left when hide is cut."""
        self.add(LINE, _grow(piece, line))
        self.add(color, piece)

    def nail(self, x: float, y: float, r: float = 14) -> None:
        """Where two pieces turn on each other."""
        self.add(LINE, _oval(x, y, r))
        self.add(YELLOW, _oval(x, y, r * 0.6, sides=20))
        self.add(LINE, _oval(x, y, r * 0.24, sides=10))

    def bounds(self) -> Box:
        xs, ys = [p[0] for _, q in self.shapes for p in q], [p[1] for _, q in self.shapes for p in q]
        return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- the cast, all facing left


def _chick() -> Puppet:
    u = Puppet()
    for x in (-6, 12):
        u.add(LINE, _ribbon([(x, 36), (x, 62)], 6), *(_ribbon([(x, 61), (x + a, 67)], 4) for a in (-13, 10)))
    u.part(YELLOW, curve([(-34, 4), (-8, -10), (34, -14), (46, -22), (42, 10), (20, 38), (-14, 40), (-36, 24)], 9), 5)
    u.part(RED, curve([(-4, 2), (24, 0), (34, 12), (8, 22)], 7), 4)
    u.add(HOLE, _leaf(2, 10, 0.05, 24, 6))
    u.part(YELLOW, _oval(-28, -22, 23), 5)
    u.part(RED, [(-48, -26), (-64, -17), (-47, -14)], 3.5)
    u.add(HOLE, _oval(-34, -26, 6, sides=18))
    u.add(LINE, _oval(-35, -26, 3.4, sides=12), *(_leaf(-26, -44, -1.9 + 0.5 * i, 15, 5) for i in range(3)))
    return u


def _hen() -> Puppet:
    u = Puppet()
    for x in (-14, 26):
        u.add(LINE, _ribbon([(x, 60), (x - 2, 118)], 13))
        u.add(YELLOW, _ribbon([(x, 62), (x - 2, 114)], 5))
        u.add(LINE, *(_ribbon([(x - 2, 116), (x - 2 + a, 126)], lambda v: 9 * (1 - v) + 3) for a in (-26, 18, 30)))
    for i, (p, c) in enumerate((([(70, 0), (104, -52), (142, -66), (140, -24), (106, 20)], RED), ([(66, 14), (118, -20), (156, -22), (142, 12), (98, 36)], GREEN))):
        u.part(c, curve(p, 9))
        u.add(HOLE, _leaf(92, -4 + i * 18, -0.75 + 0.3 * i, 54, 12))
    body = curve([(-86, -30), (-50, -48), (0, -22), (56, -14), (98, 6), (92, 46), (44, 78), (-20, 80), (-72, 52), (-94, 10)], 9)
    u.part(YELLOW, body, 7)
    u.add(RED, *_scales(body, (-80, 22, 60, 72), 20, 18, 9))
    u.part(RED, curve([(-26, -10), (26, -10), (76, 14), (92, 40), (56, 38), (46, 56), (4, 44), (-20, 20)], 9))
    u.add(HOLE, *(_leaf(2 + i * 18, 2 + i * 5, 0.55, 40, 9, 0.1) for i in range(3)))
    u.nail(-10, 8, 11)
    u.part(YELLOW, curve([(-92, -6), (-100, -62), (-92, -104), (-62, -114), (-42, -92), (-36, -50), (-28, -22), (-60, 4)], 9), 7)
    u.add(RED, *(_leaf(-84 + c * 19 - (r % 2) * 4, -58 + r * 18, 1.25, 17, 7) for r in range(3) for c in range(3)))
    u.part(RED, curve([(-90, -106), (-92, -128), (-78, -120), (-68, -136), (-60, -118), (-46, -122), (-50, -100)], 6), 5)
    u.part(RED, curve([(-96, -96), (-126, -82), (-96, -76)], 5), 4)
    u.part(RED, curve([(-96, -72), (-104, -54), (-94, -46), (-86, -62)], 6), 4)
    u.add(HOLE, _oval(-76, -90, 10, 8, 24))
    u.add(LINE, _oval(-77, -90, 5, sides=16))
    return u


def _rooster() -> Puppet:
    u = Puppet()

    def plume(points: Sequence[Point], wide: float, color: str) -> None:
        m = curve(points, 14, False)
        f = lambda v: wide * sin(PI * min(1, v * 0.93 + 0.05)) ** 0.55 * (1 - 0.35 * v)  # noqa: E731
        u.add(LINE, _ribbon(m, lambda v: f(v) + 9))
        u.add(color, _ribbon(m, f))
        for i in range(3, 17):
            v = i / 18
            j = int(v * (len(m) - 1))
            (x, y), turn = m[j], math.atan2(m[j + 1][1] - m[j][1], m[j + 1][0] - m[j][0])
            u.add(HOLE, *(_leaf(x - s * f(v) * 0.09 * sin(turn), y + s * f(v) * 0.09 * cos(turn), turn + s * 0.95, f(v) * 0.42, f(v) * 0.17, steps=5) for s in (1, -1)))
        u.add(LINE, _ribbon(m[2:-3], 2.6))

    for points, wide, color in (
        ([(840, 400), (960, 250), (1120, 190), (1226, 300)], 46, GREEN), ([(850, 415), (990, 320), (1130, 300), (1200, 420)], 46, RED),
        ([(840, 390), (930, 190), (1070, 124), (1204, 176)], 50, RED), ([(850, 425), (985, 395), (1095, 410), (1130, 520)], 40, YELLOW),
        ([(835, 380), (880, 170), (980, 104), (1100, 92)], 48, GREEN), ([(828, 375), (838, 200), (884, 130), (960, 84)], 40, YELLOW),
    ):
        plume(points, wide, color)
    for x, y, dx, color in ((700, 480, -14, RED), (772, 486, 18, GREEN)):
        knee = (x + dx, y + 92)
        foot, thigh = (knee[0] + 4, knee[1] + 74), curve([(x, y), (x + dx * 0.6, y + 46), knee], 8, False)
        u.add(LINE, _ribbon(thigh, lambda v: 44 * (1 - v) + 19))
        u.add(color, _ribbon(thigh, lambda v: 34 * (1 - v) + 10))
        u.add(LINE, _ribbon([knee, foot], 15))
        u.add(YELLOW, _ribbon([knee, foot], 7))
        u.add(LINE, *(_ribbon(curve([foot, (foot[0] + 30 * cos(a), foot[1] + 15 * sin(a)), (foot[0] + 58 * cos(a), foot[1] + 16 + 8 * sin(a))], 6, False), lambda v: 13 * (1 - v) + 3) for a in (2.75, 0.15, 0.55)))
        u.add(LINE, _ribbon(curve([(knee[0] + 3, knee[1] + 38), (knee[0] + 24, knee[1] + 34), (knee[0] + 36, knee[1] + 22)], 6, False), lambda v: 10 * (1 - v) + 2))
        u.nail(*knee, 10)
    u.add(LINE, curve([(560, 250), (640, 262), (700, 320), (790, 352), (868, 366), (872, 420), (820, 486), (730, 516), (640, 500), (572, 438), (540, 350)], 10))
    body = curve([(566, 266), (632, 276), (690, 332), (784, 364), (856, 378), (858, 416), (812, 474), (728, 502), (646, 487), (586, 430), (556, 350)], 10)
    u.add(RED, body)
    u.add(HOLE, *_scales(body, (570, 372, 740, 486), 22, 25, 10))
    u.add(LINE, curve([(660, 352), (740, 344), (836, 372), (908, 424), (930, 470), (870, 474), (884, 502), (812, 488), (806, 512), (742, 486), (690, 440)], 10))
    u.add(GREEN, curve([(668, 362), (738, 356), (828, 382), (892, 430), (908, 458), (858, 462), (860, 486), (806, 474), (794, 494), (746, 474), (700, 432)], 10))
    u.add(YELLOW, *(_leaf(712 + i * 34, 384 + i * 9, 0.62 - 0.03 * i, 86 - i * 3, 17, 0.1, 8) for i in range(5)))
    u.add(LINE, *(_leaf(724 + i * 34, 393 + i * 9, 0.62 - 0.03 * i, 58 - i * 2, 7, 0.1, 8) for i in range(5)))
    u.add(HOLE, *(_oval(712 + i * 30, 374 + i * 8, 6, sides=14) for i in range(5)))
    u.nail(686, 378, 15)
    u.add(LINE, curve([(546, 360), (520, 280), (514, 200), (540, 150), (592, 138), (624, 176), (630, 232), (664, 296), (650, 350), (600, 380)], 10))
    u.add(YELLOW, curve([(556, 350), (532, 280), (526, 204), (548, 162), (588, 151), (612, 182), (618, 236), (648, 298), (638, 340), (598, 366)], 10))
    u.add(RED, *(_leaf(556 + c * 24 - (r % 2) * 6 + r * 3, 212 + r * 24, 1.2, 24, 10) for r in range(6) for c in range(3 + r // 3)))
    u.add(LINE, curve([(536, 160), (520, 116), (546, 128), (548, 84), (576, 114), (596, 72), (606, 116), (642, 96), (628, 140), (610, 172)], 8))
    u.add(RED, curve([(545, 156), (536, 132), (554, 140), (557, 108), (577, 128), (592, 96), (599, 128), (624, 115), (614, 142), (602, 164)], 8))
    u.add(HOLE, *(_oval(x, y, 5, sides=12) for x, y in ((560, 132), (582, 126), (603, 134))))
    u.add(LINE, curve([(534, 164), (490, 174), (464, 204), (500, 200), (534, 212)], 8))
    u.add(YELLOW, curve([(536, 173), (498, 181), (482, 194), (506, 192), (536, 202)], 8))
    u.add(LINE, curve([(536, 206), (516, 238), (524, 276), (546, 268), (554, 230)], 10))
    u.add(RED, curve([(539, 214), (526, 238), (530, 264), (542, 258), (546, 230)], 10))
    u.add(HOLE, _oval(562, 180, 17, 13))
    u.add(LINE, _oval(560, 180, 8.5, sides=20), _ribbon(curve([(540, 164), (562, 158), (588, 170)], 6, False), 5))
    u.add(HOLE, _oval(557, 178, 2.6, sides=8))
    return u


def _boots(u: Puppet) -> None:
    for x in (-62, 46):
        u.part("#4A2A1C", curve([(x - 22, 566), (x + 22, 566), (x + 24, 612), (x + 14, 622), (x - 52, 622), (x - 58, 608), (x - 24, 598)], 6), 5)
        u.add(LINE, [(x - 58, 622), (x + 18, 622), (x + 16, 636), (x - 58, 636)])
        u.add(GLOW, [(x - 52, 625), (x + 12, 625), (x + 11, 632), (x - 52, 632)])


def _front_arm(u: Puppet, upper: str, lower: str) -> None:
    """Upper arm, forearm and fist, on two nails; the fist closes around x = -150."""
    u.part(upper, curve([(34, 190), (66, 226), (28, 300), (-26, 330), (-52, 300), (-10, 250), (4, 204)], 9), 7)
    u.add(HOLE, *(_leaf(38 - i * 17, 214 + i * 24, 2.25, 30, 11) for i in range(4)))
    u.part(lower, curve([(-20, 290), (-34, 330), (-96, 330), (-142, 302), (-134, 272), (-86, 280), (-44, 280)], 9))
    u.add(YELLOW, *(_ribbon([(-52 - i * 17, 287), (-55 - i * 17, 326 - i * 3)], 4.5) for i in range(4)))
    u.part(GLOW, curve([(-132, 268), (-166, 262), (-174, 284), (-164, 308), (-134, 308)], 7), 5)
    u.add(LINE, *(_ribbon([(-170, 274 + i * 10), (-150, 275 + i * 10)], 2.6) for i in range(3)))
    u.nail(-34, 308, 13)
    u.nail(38, 214, 14)


def _face(u: Puppet, skin: str, brow: str) -> None:
    u.part(skin, curve([(-42, 62), (-54, 84), (-52, 98), (-78, 112), (-62, 122), (-70, 132), (-60, 140), (-60, 156), (-36, 170), (14, 160), (34, 120), (28, 66)], 6))
    u.add(HOLE, curve([(-50, 96), (-34, 86), (-6, 82), (-22, 96), (-38, 102)], 7))
    u.add(LINE, _oval(-34, 93, 6.5, sides=16), _ribbon(curve([(-54, 98), (-36, 85), (4, 76)], 8, False), lambda v: 4 + 3 * v))
    u.add(brow, _ribbon(curve([(-58, 84), (-36, 68), (10, 60)], 8, False), lambda v: 9 * sin(PI * min(1, v + 0.12)) + 2))
    u.add(YELLOW, curve([(10, 100), (26, 96), (28, 122), (14, 132)], 6))
    u.add(LINE, _ribbon(curve([(14, 104), (22, 110), (16, 124)], 5, False), 2.6))


def _beard(u: Puppet, color: str, strands: str) -> None:
    u.add(LINE, _grow(curve([(-66, 136), (-30, 142), (10, 146), (4, 196), (-16, 262), (-44, 306), (-58, 256), (-72, 196)], 9), 0 if color == LINE else 5))
    u.add(color, curve([(-66, 136), (-30, 142), (10, 146), (4, 196), (-16, 262), (-44, 306), (-58, 256), (-72, 196)], 9))
    u.add(strands, *(_ribbon(curve([(-54 + i * 15, 156), (-56 + i * 13, 206), (-50 + i * 7, 262 - i * 6)], 7, False), lambda v: 3.0 * (1 - v) + 0.8) for i in range(4)))


def _general() -> Puppet:
    """A general in full armour: pheasant plumes, four flags on the back, a spear before him."""
    u = Puppet()
    for points, color in (([(16, 6), (70, -120), (190, -150), (290, -60)], GREEN), ([(2, 2), (20, -140), (130, -206), (250, -160)], RED)):
        m = curve(points, 18, False)
        u.add(LINE, _ribbon(m, lambda v: 21 - 9 * v))
        u.add(color, _ribbon(m, lambda v: 12 - 5 * v))
        u.add(YELLOW, *(_ribbon([m[j], m[j + 1]], 12) for j in range(6, len(m) - 3, 5)))
    ox, oy = 58, 216
    for turn, long, color in ((0.10, 196, GREEN), (-0.28, 226, RED), (-0.66, 240, GREEN), (-1.05, 232, RED)):
        c, s = cos(turn), sin(turn)
        at = lambda v, w, c=c, s=s, long=long: (ox + c * long * v - s * w, oy + s * long * v + c * w)  # noqa: E731
        u.add(LINE, _ribbon([(ox, oy), at(1.16, 0)], 9))
        u.add(YELLOW, _ribbon([(ox, oy), at(1.12, 0)], 3))
        u.part(YELLOW, [at(0.36, 2), *curve([at(1.04, 2), at(1.02, 40), at(0.84, 74), at(0.72, 104)], 6, False), *curve([at(0.72, 104), at(0.58, 60), at(0.42, 30), at(0.36, 2)], 6, False)[1:-1]], 5)
        u.add(color, [at(0.45, 9), *curve([at(0.97, 9), at(0.94, 38), at(0.80, 64), at(0.72, 82)], 6, False), *curve([at(0.72, 82), at(0.62, 54), at(0.50, 28), at(0.45, 9)], 6, False)[1:-1]])
        u.add(HOLE, *(_leaf(*at(0.76, 32), turn + 2 * PI * k / 5, 18, 9) for k in range(5)))
        u.add(LINE, _oval(*at(0.76, 32), 4.5, sides=12), _leaf(*at(1.16, 0), turn, 22, 13))
    u.add(LINE, _ribbon([(-168, -70), (-128, 640)], 11))
    u.add(YELLOW, _ribbon([(-168, -70), (-128, 640)], 5))
    _boots(u)
    u.part(GREEN, curve([(-20, 214), (-58, 250), (-104, 300), (-84, 326), (-30, 290), (6, 250)], 9))
    skirt = [(-62, 320), *curve([(70, 320), (112, 430), (150, 560)], 8, False), *((150 - 20 * i, 560 + (14 if i % 2 else 0)) for i in range(1, 14)), *curve([(-116, 560), (-92, 440), (-62, 320)], 8, False)[1:-1]]
    u.part(RED, skirt, 7)
    u.add(HOLE, *_scales(skirt, (-110, 356, 150, 500), 25, 26, 11))
    u.add(LINE, [(-110, 516), (140, 516), (143, 526), (-111, 526)])
    u.add(YELLOW, *(_leaf(-94 + i * 30, 556, -PI / 2, 26, 15) for i in range(8)))
    u.add(LINE, *(_oval(-94 + i * 30, 546, 3.6, sides=10) for i in range(8)))
    u.part(GREEN, [(-26, 318), (40, 318), (56, 500), (14, 548), (-34, 500)])
    u.add(YELLOW, [(-16, 330), (31, 330), (44, 494), (13, 530), (-24, 494)])
    u.add(GREEN, *(_leaf(12, 410, -PI / 2 + PI / 4 * k, 30 if k % 2 else 44, 17) for k in range(8)))
    u.add(RED, _oval(12, 410, 10, sides=18), *(_leaf(12, 482, PI / 2 + q, 30, 11) for q in (-0.7, 0, 0.7)), *(_oval(12 + q, 350, 5, sides=12) for q in (-14, 0, 14)))
    trunk = curve([(-56, 184), (0, 168), (66, 184), (80, 250), (74, 330), (-66, 330), (-70, 250)], 9)
    u.part(RED, trunk, 7)
    u.add(HOLE, *_scales(trunk, (-60, 214, 76, 286), 23, 22, 10))
    u.part(YELLOW, curve([(-74, 302), (0, 290), (82, 302), (86, 336), (4, 350), (-78, 336)], 9))
    u.add(GREEN, *(_oval(-54 + i * 29, 320, 9, sides=20) for i in range(5)))
    u.add(HOLE, *(_oval(-54 + i * 29, 320, 3.6, sides=10) for i in range(5)))
    _front_arm(u, GREEN, RED)
    u.part(GLOW, curve([(-168, -74), (-186, -104), (-170, -166), (-156, -104)], 8), 5)
    u.add(LINE, _ribbon([(-170, -148), (-168, -84)], 3))
    u.part(RED, curve([(-186, -70), (-150, -72), (-140, -20), (-152, 0), (-160, -16), (-168, 6), (-178, -14), (-190, -2), (-194, -30)], 7), 5)
    u.add(HOLE, *(_ribbon([(-176 + i * 11, -60), (-180 + i * 13, -22)], 2.6) for i in range(3)))
    _face(u, "#C9402E", LINE)
    _beard(u, LINE, HOLE)
    u.part(GREEN, curve([(-52, 66), (-56, 34), (-24, -2), (18, -10), (48, 24), (46, 72), (0, 60)], 9))
    u.part(YELLOW, curve([(-64, 70), (-74, 36), (-52, 16), (-34, 34), (-16, 10), (4, 34), (26, 14), (44, 38), (58, 30), (52, 74), (0, 58)], 7), 5)
    u.add(RED, *(_leaf(-46 + i * 24, 60 - i % 2 * 3, -PI / 2, 26, 11) for i in range(4)))
    u.part(RED, curve([(-10, -10), (-14, -34), (4, -66), (20, -34), (14, -10)], 7), 5)
    u.add(HOLE, _leaf(4, -14, -PI / 2, 38, 9))
    for x, y, color in ((-66, 14, RED), (-46, -6, YELLOW), (-22, -20, RED), (34, -14, YELLOW), (54, 8, RED)):
        u.part(color, _oval(x, y, 11, sides=24), 4)
        u.add(HOLE, _oval(x - 3, y - 3, 3.2, sides=10))
    u.part(GREEN, curve([(38, 72), (58, 80), (66, 140), (56, 190), (42, 184), (40, 130)], 7), 5)
    u.add(HOLE, *(_oval(52, 100 + i * 24, 4.5, sides=12) for i in range(4)))
    return u


def _elder(lamp: bool = False) -> Puppet:
    """The old master: long robe, white beard, a carving knife held up in front of him, or a lantern on a stick."""
    u = Puppet()
    _boots(u)
    robe = [(-60, 320), *curve([(72, 320), (98, 440), (116, 578)], 8, False), *curve([(-100, 578), (-84, 440), (-60, 320)], 8, False)]
    u.part(GREEN, robe, 7)
    u.add(YELLOW, [(-96, 548), (111, 548), (114, 566), (-98, 566)])
    u.add(RED, *(_oval(-78 + i * 28, 557, 5.5, sides=12) for i in range(7)))
    u.add(HOLE, *(_leaf(x + 11 * cos(t), y + 11 * sin(t), t, 22, 10) for x, y in ((-36, 400), (52, 440), (-44, 496), (62, 366)) for t in (PI / 2 * k + 0.4 for k in range(4))))
    u.add(LINE, _ribbon([(8, 322), (4, 546)], 5))
    trunk = curve([(-52, 186), (0, 170), (62, 186), (76, 250), (74, 330), (-64, 330), (-66, 250)], 9)
    u.part(GREEN, trunk, 7)
    u.part(YELLOW, [(-34, 176), (-8, 172), (44, 326), (14, 328)], 5)
    u.part(RED, curve([(-68, 306), (0, 298), (78, 306), (80, 330), (4, 340), (-72, 330)], 9))
    u.add(HOLE, *(_oval(-46 + i * 26, 319, 4.5, sides=12) for i in range(5)))
    u.part(RED, curve([(6, 330), (30, 332), (38, 420), (20, 432), (4, 418)], 7), 5)
    if lamp:
        u.part(WOOD, _ribbon([(-120, 300), (-262, 236)], 10), 4)
        u.add(LINE, _ribbon([(-258, 238), (-258, 290)], 5), _ribbon([(-258, 384), (-258, 410)], 5))
        u.part(RED, _oval(-258, 338, 58, 46, 36), 5)
        u.add("#DE5A2E", _oval(-258, 338, 37, 43))
        u.add(HOLE, _oval(-258, 338, 18, 38))
        u.part(YELLOW, [(-282, 288), (-234, 288), (-234, 298), (-282, 298)], 3)
        u.part(YELLOW, [(-282, 378), (-234, 378), (-234, 388), (-282, 388)], 3)
        u.part(RED, [(-265, 406), (-251, 406), (-247, 440), (-269, 440)], 3)
    else:
        u.part(WOOD, _ribbon([(-150, 330), (-150, 232)], 14), 4)
        u.part(GLOW, [(-158, 232), (-142, 232), (-142, 176), (-158, 152)], 4)
    _front_arm(u, GREEN, YELLOW)
    _face(u, "#E7A765", GLOW)
    u.add(LINE, *(_ribbon(curve([(-2, 90 + i * 7), (6, 92 + i * 9), (10, 88 + i * 12)], 4, False), 2.2) for i in range(2)))
    _beard(u, GLOW, ROD)
    u.part(GREEN, curve([(-52, 64), (-54, 30), (-20, 4), (22, 4), (46, 34), (42, 76), (0, 60)], 9))
    u.part(YELLOW, curve([(-60, 70), (-60, 52), (0, 44), (52, 56), (50, 78), (0, 62)], 7), 5)
    u.part(GREEN, _oval(6, -14, 21, 18, 26), 5)
    u.add(HOLE, _leaf(-6, -14, 0, 24, 9), _oval(0, 26, 7, sides=14))
    return u


def _keeper() -> Puppet:
    return _elder(lamp=True)


@functools.cache
def character(name: str) -> Puppet:
    if name not in CAST:
        raise PuppetError(f"角色要是 {'、'.join(CAST)} 之一")
    return globals()[f"_{name}"]()


@functools.cache
def _on_top(name: str, i: int, j: int) -> bool:
    """Whether piece ``i`` of a character touches the earlier piece ``j``: an edge crosses, or one lies in the other."""
    p, q = character(name).shapes[i][1], character(name).shapes[j][1]
    if _inside(p[0], q) or _inside(q[0], p):
        return True
    a, c = np.array(p), np.array(q)
    b, d = np.roll(a, -1, 0), np.roll(c, -1, 0)
    side = lambda o, e, x: (e[..., 0] - o[..., 0]) * (x[..., 1] - o[..., 1]) - (e[..., 1] - o[..., 1]) * (x[..., 0] - o[..., 0])  # noqa: E731
    a, b, c, d = a[:, None], b[:, None], c[None], d[None]
    return bool(((side(a, b, c) * side(a, b, d) <= 0) & (side(c, d, a) * side(c, d, b) <= 0)).any())


class Stage(Scene):
    """A scene that knows its puppets, so that pieces of one colour which only pass close to each other become one shape."""

    def __init__(self) -> None:
        super().__init__()
        self.cast: dict[int, tuple[int, str, int]] = {}

    def meet(self, i: int, j: int) -> bool:
        a, b = self.cast.get(i), self.cast.get(j)
        return a is None or b is None or a[0] != b[0] or _on_top(a[1], a[2], b[2])


def place(scene: Scene, name: str, x: float, floor: float, high: float, *, flip: bool = False, lamp: float = 1.0, night: str = NIGHT, tint: Callable[[str], str] | None = None) -> Box:
    """Put a character on the stage: exactly ``high`` tall, feet on ``floor``, the middle of it at ``x``."""
    if high <= 0 or not 0 <= lamp <= 1:
        raise PuppetError("身量要大于 0；灯光在 0 到 1 之间")
    puppet = character(name)
    x0, y0, x1, y1 = puppet.bounds()
    k, way, middle = high / (y1 - y0), -1 if flip else 1, (x0 + x1) / 2
    paint = tint or (lambda c: c if lamp == 1 else mix("#1A0E09" if c == LINE else c, night, (1 - lamp) * (0.4 if c == LINE else 1.0)))
    first = len(scene.shapes)
    for i, (color, shape) in enumerate(puppet.shapes):
        if isinstance(scene, Stage):
            scene.cast[first + i] = (first, name, i)
        scene.fill([(x + way * (a - middle) * k, floor + (b - y1) * k) for a, b in shape], paint(color))
    half = (x1 - x0) * k / 2
    return x - half, floor - high, x + half, floor


def width(name: str, high: float) -> float:
    x0, y0, x1, y1 = character(name).bounds()
    return (x1 - x0) / (y1 - y0) * high


# ---------------------------------------------------------------- the stage


def glow(scene: Scene, x: float, y: float, box: Box, rings: Sequence[tuple[float, str]] = ((1.45, HALO), (1.12, HOLE), (0.72, GLOW))) -> None:
    """The light of the lamp on the screen, in a few flat rings, cut to ``box`` (x, y, width, height)."""
    a, b, w, h = box
    frame = [(a, b), (a + w, b), (a + w, b + h), (a, b + h)]
    for k, color in rings:
        ring = curve([(x + p * k, y + q * k) for p, q in ((-440, -330), (0, -380), (430, -300), (520, 20), (400, 350), (-20, 390), (-430, 320), (-530, -10))], 10)
        shape = overlap(ring, frame)
        if len(shape) > 2:
            scene.fill(shape, color)


def rods(scene: Scene, lines: Sequence[tuple[Point, Point]], box: Box, wide: float = 5) -> None:
    a, b, w, h = box
    for p, q in lines:
        scene.fill(overlap(_ribbon([p, q], wide), [(a, b), (a + w, b), (a + w, b + h), (a, b + h)]), ROD)


def fringe(scene: Scene, *, bottom: bool = True) -> None:
    """The beam over the screen with its pennants, and the edge of the stage."""
    scene.rect(0, 0, 1280, 20, WOOD)
    if bottom:
        scene.rect(0, 700, 1280, 20, WOOD)
    for i in range(21):
        scene.fill([(40 + i * 60, 20), (70 + i * 60, 20), (55 + i * 60, 46)], RED)
        scene.oval(55 + i * 60, 52, 5, None, WOOD, 12)


def lantern(scene: Scene, x: float, y: float, r: float, *, lit: bool = True, night: str = NIGHT, dark: bool = False) -> None:
    """A paper lantern around ``(x, y)``; it takes 1.5 r above and 1.75 r below."""
    dim = lambda c: c if lit else mix(c, night if dark else HALO, 0.62)  # noqa: E731
    scene.rect(x - r * 0.035, y - r * 1.5, r * 0.07, r * 0.8, dim(LINE))
    scene.fill(_oval(x, y, r * 1.06, r * 0.86), dim(LINE))
    scene.fill(_oval(x, y, r * 0.98, r * 0.78), dim(RED))
    if lit:
        scene.fill(_oval(x, y, r * 0.62, r * 0.70), "#DE5A2E")
        scene.fill(_oval(x, y, r * 0.30, r * 0.62), HOLE)
    else:
        for k in (0.62, 0.30):
            scene.fill(_oval(x, y, r * k + r * 0.025, r * 0.74), dim(LINE))
            scene.fill(_oval(x, y, r * k - r * 0.025, r * 0.72), dim(RED))
    for s in (-1, 1):
        scene.rect(x - r * 0.42, y + s * r * 0.80 - r * 0.09, r * 0.84, r * 0.18, dim(YELLOW))
    scene.rect(x - r * 0.05, y + r * 0.88, r * 0.10, r * 0.24, dim(LINE))
    scene.fill([(x - r * 0.13, y + r * 1.10), (x + r * 0.13, y + r * 1.10), (x + r * 0.20, y + r * 1.72), (x - r * 0.20, y + r * 1.72)], dim(RED))


def rows_of(count: int, w: float, h: float, wide: float = 1.0, high: float = 1.0) -> tuple[float, int]:
    """Size and columns for ``count`` things in ``w`` by ``h``: near the largest that fits, with the fullest last row."""
    fits = [(min(w / c / wide, h / math.ceil(count / c) / high), c) for c in range(1, count + 1)]
    most = max(fits)[0]
    return max((q for q in fits if q[0] >= most * 0.8), key=lambda q: (-(-count % q[1]) / q[1], q[0]))


def audience(scene: Scene, count: int, box: Box, color: str = WOOD) -> float:
    """Heads and shoulders in rows, one for each person; gives the size of a seat."""
    x, y, w, h = box
    if not 1 <= count <= 1500:
        raise PuppetError("观众 1–1500 人；再多就写明一个代表几人")
    seat, columns = rows_of(count, w, h)
    if seat < 9:
        raise PuppetError("地方太小，人会挤成一片；放大一些")
    rows = math.ceil(count / columns)
    top = y + (h - rows * seat) / 2
    sides = 8 if count > 300 else 14
    with scene.side_by_side():
        for i in range(count):
            a, b = x + (w - columns * seat) / 2 + seat * (i % columns + 0.5), top + seat * (i // columns)
            head = _oval(a, b + seat * 0.30, seat * 0.21, sides=sides)
            half = seat * 0.38
            scene.fill(head, color)
            scene.fill([(a - half, b + seat * 0.92), (a - half * 0.8, b + seat * 0.62), (a - half * 0.3, b + seat * 0.54), (a + half * 0.3, b + seat * 0.54), (a + half * 0.8, b + seat * 0.62), (a + half, b + seat * 0.92)], color)
    return seat
