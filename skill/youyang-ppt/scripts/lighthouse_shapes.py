"""A lighthouse at dusk: the angle it sweeps is the share it covers, a beam is as long as its number, one boat is one.

``seascape`` is the whole view, one scene in two sets of colours that change exactly at the edge of the beam. ``tower`` is
the lighthouse with its lantern, ``beacon`` a small one. ``reach`` compares numbers by the length of beams, ``sweep`` counts
boats from above inside and outside the light, ``climb`` puts steps on a rising stair. ``lens``, ``logbook``, ``section``,
``keeper`` and the small things make the rest. Everything is a flat polygon: no gradient, no filter, no clip path.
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
Put = Callable[[Sequence[Point], str], None]
PI, cos, sin, rad = math.pi, math.cos, math.sin, math.radians

INK, NIGHT, DEEP, CREAM, SAND, ACCENT = "#22304A", "#2C3A55", "#22324D", "#FBF0D2", "#F5DFA6", "#B82D14"
RED, AMBER, GLOW, MIST, BLUSH = "#D9421F", "#F4C766", "#FFF7DC", "#5F7190", "#D9ADA6"
LIGHT = ("#FFF3CB", "#FCE9B4", "#F7DFA3")  # the beam, paler step by step
WALL, BRICK, STONE, IRON = ("#F6EADB", "#DCC9C4", "#A99AA8"), ("#B8453C", "#97342F", "#692833"), ("#9A93A6", "#6F6E86", "#474C66"), "#1D2840"
BRASS = ("#F2CE7E", "#E0A83E", "#A86F22")
DARK = {
    "sky": ["#2C3A55", "#3E4B69", "#5B617F", "#857A92", "#B4929C", "#D9ADA6"], "cloud": ["#4A5674", "#6C6D89", "#C59CA0"], "isle": ["#8A7F96", "#5F6683"], "sea": ["#4E5F7C", "#3C4E6C", "#2D3F5C", "#22324D"],
    "wave": "#5F7190", "deep": "#1B2942", "hull": "#17233A", "hull2": "#22314C", "sail": "#465878", "sail2": "#364766", "mast": "#17233A", "trim": "#4A5B7A", "man": "#17233A",
}
LIT = {
    "cloud": ["#FFF6D8", "#FFF6D8", "#FFF3CD"], "isle": ["#D9C79B", "#C3B48F"], "sea": ["#B9CDB6", "#A3C0B1", "#8FB2AB", "#7DA3A2"], "wave": "#F3ECC4", "deep": "#6E9698",
    "hull": "#22304A", "hull2": "#3A4A66", "sail": "#D9421F", "sail2": "#B02F16", "mast": "#5A3A2A", "trim": "#FFF6D8", "man": "#22304A",
}
DAWN = {
    "sky": ["#FBF0D2", "#FCE9C4", "#FBDDBB", "#F6CDB4", "#EFBFAE", "#E6B0A8"], "cloud": ["#FFF9E8", "#FFF3DC", "#FBE3CE"], "isle": ["#C9A3A6", "#A98E9F"], "sea": ["#C6D3C2", "#A9C4BB", "#8AB0AE", "#6C979C"],
    "wave": "#EAF0D8", "deep": "#5B868D", "hull": "#22304A", "hull2": "#3A4A66", "sail": "#D9421F", "sail2": "#B02F16", "mast": "#5A3A2A", "trim": "#FFF6D8", "man": "#22304A",
}
PAGE: Box = (0, 0, 1280, 720)
HORIZON = 452.0
TOP, LAMP, SILL, EAVE = -334.0, -424.0, -382.0, -456.0  # heights of the tower at size 1, from its foot


class LighthouseError(ValueError):
    """The light cannot show this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 40) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def _put(shape: Sequence[Point], x: float, y: float, k: float = 1.0, turn: float = 0.0) -> list[Point]:
    return [(x + (u * cos(turn) - v * sin(turn)) * k, y + (u * sin(turn) + v * cos(turn)) * k) for u, v in shape]


def inside(paper: Print, box: Box = PAGE) -> Put:
    """A pen that leaves nothing outside the box."""
    window = _rect(*box)
    return lambda shape, color: paper.fill(overlap(list(shape), window), color)


def cropped(paper: Print, draw: Callable[[Print], object], box: Box = PAGE) -> None:
    """Draw something larger than its place and keep only what is inside."""
    whole, pen = Print(), inside(paper, box)
    draw(whole)
    for color, shapes in whole.layers:
        for shape in shapes:
            pen(shape, color)


# ---------------------------------------------------------------- the light


def covered(lamp: Point, spot: Point, up: float, down: float) -> bool:
    """Is the spot in a beam that looks left, between ``up`` degrees above and ``down`` below the level?"""
    angle = math.degrees(math.atan2(spot[1] - lamp[1], lamp[0] - spot[0]))
    return spot[0] < lamp[0] and -up <= angle <= down


def fan(x: float, y: float, r: float, start: float, sweep: float, inner: float = 0.0) -> list[Point]:
    """A slice from above: ``start`` degrees clockwise from twelve o'clock, ``sweep`` degrees wide."""
    n = max(3, int(sweep / 3))
    edge = lambda q: [(x + q * sin(rad(start + sweep * i / n)), y - q * cos(rad(start + sweep * i / n))) for i in range(n + 1)]  # noqa: E731
    return [*edge(r), *(edge(inner)[::-1] if inner else [(x, y)])]


# ---------------------------------------------------------------- the lighthouse


class _Round:
    """A round wall seen from the height ``eye``: rings above it bow upwards, rings below it downwards; light from the left."""

    def __init__(self, paper: Print, x: float, y: float, k: float, eye: float) -> None:
        self.paper, self.x, self.y, self.k, self.eye = paper, x, y, k, eye

    def bow(self, v: float, r: float) -> float:
        return (self.eye - v) * 0.062 * r / 60

    def at(self, v: float, a: float, r: float) -> Point:
        return self.x + r * sin(a) * self.k, self.y + (v - self.bow(v, r) * cos(a)) * self.k

    def fill(self, shape: Sequence[Point], color: str) -> None:
        self.paper.fill([(self.x + u * self.k, self.y + v * self.k) for u, v in shape], color)

    def solid(self, profile: Sequence[Point], tones: Sequence[str], start: float = -PI / 2, end: float = PI / 2) -> None:
        """A turned solid, its profile given from top to bottom as (height, radius)."""
        for a, b, color in ((-PI / 2, -0.28, tones[0]), (-0.28, 0.43, mix(tones[0], tones[1], 0.62)), (0.43, PI / 2, tones[2])):
            a, b = max(a, start), min(b, end)
            if b - a < 0.01:
                continue
            n = max(2, int((b - a) * 11))
            turn = [a + (b - a) * i / n for i in range(n + 1)]
            (v0, r0), (v1, r1) = profile[0], profile[-1]
            self.paper.fill([*[self.at(v0, t, r0) for t in turn], *[self.at(v, b, r) for v, r in profile[1:-1]], *[self.at(v1, t, r1) for t in turn[::-1]], *[self.at(v, a, r) for v, r in profile[-2:0:-1]]], color)

    def disc(self, v: float, r: float, color: str) -> None:
        self.paper.fill(_oval(self.x, self.y + v * self.k, r * self.k, max(0.6, abs(self.bow(v, r)) * self.k), 48), color)


def girth(v: float) -> float:
    """Half the width of the tower at a height: narrower towards the top, a little flare at the foot."""
    s = (v - TOP) / -TOP
    return 45 + 27 * s + 13 * max(0.0, s) ** 6


def _wall(w: _Round, v0: float, v1: float, tones: Sequence[str], start: float = -PI / 2, end: float = PI / 2) -> None:
    w.solid([(v0 + (v1 - v0) * i / 6, girth(v0 + (v1 - v0) * i / 6)) for i in range(7)], tones, start, end)


def _arch(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x - w, y), *[(x - w * cos(PI * i / 14), y - h - w * sin(PI * i / 14)) for i in range(15)], (x + w, y)]


def tower(paper: Print, x: float, y: float, k: float = 1.0, *, marks: str = "bands", eye: float = -144, lit: bool = True, light: Callable[[], object] | None = None) -> Point:
    """The lighthouse, its foot at (x, y), 548 high at size 1; ``light`` is drawn between the lens and its bars. Returns the lamp."""
    w = _Round(paper, x, y, k, eye)
    foot = -14
    w.solid([(-14, 96), (0, 97), (8, 98)], STONE)
    w.disc(-14, 96, mix(STONE[0], "#FFFFFF", 0.22)) if eye < -14 else None
    levels = [TOP + (foot - TOP) * i / 6 for i in range(7)]
    if marks == "bands":
        for i in range(6):
            _wall(w, levels[i], levels[i + 1], WALL if i % 2 else BRICK)
    elif marks == "checks":
        for i in range(6):
            for j in range(4):
                _wall(w, levels[i], levels[i + 1], WALL if (i + j) % 2 else BRICK, -PI / 2 + PI * j / 4, -PI / 2 + PI * (j + 1) / 4)
    elif marks == "stripes":
        for j in range(5):
            _wall(w, TOP, foot, BRICK if j % 2 else WALL, -PI / 2 + PI * j / 5, -PI / 2 + PI * (j + 1) / 5)
    elif marks == "spiral":
        _wall(w, TOP, foot, WALL)
        for i in range(-1, 4):
            for a, b, tone in ((-PI / 2, -0.28, BRICK[0]), (-0.28, 0.43, mix(BRICK[0], BRICK[1], 0.62)), (0.43, PI / 2, BRICK[2])):
                turn = [a + (b - a) * j / 8 for j in range(9)]
                edge = lambda d: [min(foot, max(TOP, TOP + (i + d) * 110 + 48 * t)) for t in turn]  # noqa: B023, E731
                up, low = edge(0.0), edge(0.5)
                if max(low[j] - up[j] for j in range(9)) > 1:
                    paper.fill([w.at(v, t, girth(v)) for v, t in zip(up, turn)] + [w.at(v, t, girth(v)) for v, t in zip(low[::-1], turn[::-1])], tone)
    else:
        raise LighthouseError("塔身的花纹只有 bands、checks、stripes、spiral 四种")
    for v, a in ((-278, 0.10), (-192, -0.36), (-118, 0.16)):  # the windows follow the stair up
        u, h = girth(v) * sin(a), v - w.bow(v, girth(v)) * cos(a)
        w.fill(_arch(u, h + 17, 13, 27), "#C9B6B2")
        w.fill(_arch(u, h + 13, 9, 23), INK)
        if lit:
            w.fill([(u - 9, h + 13), *[(u - 9 * cos(PI / 2 * i / 6), h - 10 - 9 * sin(PI / 2 * i / 6)) for i in range(7)], (u - 1.5, h + 13)], AMBER)
        w.fill(_rect(u - 9, h - 2, 18, 2), INK)
        w.fill(_rect(u - 15, h + 16, 30, 4), WALL[0])
    w.fill(_arch(-26, 7, 22, 38), "#C9B6B2")
    w.fill(_arch(-26, 7, 16, 38), INK)
    w.fill([*_arch(-26, 7, 16, 38)[:9], (-27, 7)], "#3A4C6B")
    w.fill(_oval(-31, -20, 2.2, sides=10), AMBER)
    w.fill(_rect(-52, 5, 52, 7), STONE[0])
    lantern(paper, x, y, k, eye=eye, lit=lit, light=light)
    return x, y + LAMP * k


def lantern(paper: Print, x: float, y: float, k: float = 1.0, *, eye: float = -144, lit: bool = True, light: Callable[[], object] | None = None) -> None:
    """The room of the lamp: parapet, glass, lens, bars, dome, and the walk around it. (x, y) is the foot of its tower."""
    w = _Round(paper, x, y, k, eye)
    floor, r = TOP - 24, 38
    glass = "#F3D488" if lit else "#56668A"
    w.solid([(SILL, 42), (floor + 2, 42)], WALL)
    turn = [-PI / 2 + PI * i / 16 for i in range(17)]
    paper.fill([*[w.at(EAVE, a, r) for a in turn], *[w.at(SILL, a, r) for a in turn[::-1]]], glass)
    if light:
        light()
    mid = (EAVE + SILL) / 2 - 5
    w.fill(_oval(0, mid, 23, 33), BRASS[1])
    w.fill(_oval(0, mid, 20, 30), GLOW if lit else "#8796AE")
    for i in (-3, -2, -1, 1, 2, 3):
        half = 20 * math.sqrt(max(0, 1 - (i * 8 / 30) ** 2))
        w.fill(_rect(-half, mid + i * 8 - 1.3, half * 2, 2.6), "#E9BC58" if lit else "#5C6C8A")
    w.fill(_oval(0, mid, 9, sides=28), "#E9BC58" if lit else "#5C6C8A")
    w.fill(_oval(0, mid, 6.6, sides=28), "#FFFFFF" if lit else "#A9B5C8")
    w.fill(_rect(-14, mid + 33, 28, 5), IRON)
    w.disc(EAVE + 1, 48, "#3A1B2A")
    w.disc(EAVE + 2, 38, glass)
    for a in (-1, -0.62, 0, 0.62, 1):
        half = 1.8 if abs(a) < 1 else 2.4
        w.fill(_rect(r * a - half, EAVE - 2, half * 2, SILL - EAVE + 3), IRON)
    w.solid([(SILL - 3, 44), (SILL + 2, 44)], (IRON,) * 3)
    w.solid([(EAVE - 9, 48), (EAVE + 1, 48)], BRICK)
    rise = [PI / 2 * i / 16 for i in range(17)]
    side = lambda u: [(47 * cos(a) * u, EAVE - 8 - 35 * sin(a) - w.bow(EAVE, 47) * math.sqrt(max(0, 1 - u * u)) * cos(a) ** 3) for a in rise]  # noqa: E731
    for a, b, tone in ((-1, -0.28, BRICK[0]), (-0.28, 0.42, mix(BRICK[0], BRICK[1], 0.62)), (0.42, 1, BRICK[2])):
        w.fill([*side(a), *side(b)[::-1], *[side(b + (a - b) * i / 14)[0] for i in range(1, 14)]], tone)
    w.fill(_rect(-7, EAVE - 50, 14, 10), IRON)
    w.fill(_oval(0, EAVE - 55, 9, sides=26), BRICK[1])
    w.fill(_oval(-3, EAVE - 57, 3.4, sides=14), BRICK[0])
    w.fill(_rect(-1.4, EAVE - 92, 2.8, 32), IRON)
    w.disc(floor + 8, 80, "#121A2C")
    w.solid([(floor, 80), (floor + 8, 80)], (IRON, IRON, "#121A2C"))
    w.solid([(TOP - 14, 66), (TOP - 9, 65), (TOP - 5, 58), (TOP - 1, 52), (TOP + 6, 49), (TOP + 12, 47)], WALL)
    for high, wide in ((31, 3.2), (20, 1.8), (10, 1.8)):
        paper.fill(_ribbon([w.at(floor - high, -PI / 2 + PI * i / 36, 78) for i in range(37)], wide * k), IRON)
    for i in range(13):
        u, v = w.at(floor, -PI / 2 + PI * i / 12, 78)
        paper.rect(u - 1.4 * k, v - 32 * k, 2.8 * k, 35 * k, IRON)


def beacon(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True) -> Point:
    """A small lighthouse in few shapes, its foot at (x, y), 100 high at size 1; returns the lamp."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    half = lambda v: 9 + 8 * (v + 66) / 66  # noqa: E731
    for i in range(5):
        a, b = -66 + 13.2 * i, -52.8 + 13.2 * i
        put([(-half(a), a), (half(a), a), (half(b), b), (-half(b), b)], WALL[0] if i % 2 else BRICK[0])
        put([(half(a) * 0.36, a), (half(a), a), (half(b), b), (half(b) * 0.36, b)], WALL[2] if i % 2 else BRICK[2])
    put(_rect(-8, -84, 16, 16), GLOW if lit else "#56668A")
    for u in (-8, -1, 6):
        put(_rect(u, -84, 2, 16), IRON)
    put(_rect(-14, -69, 28, 4), IRON)
    put([(-11, -83), *[(-11 * cos(PI * i / 12), -83 - 11 * sin(PI * i / 12)) for i in range(13)]], BRICK[1])
    put(_rect(-1, -101, 2, 9), IRON)
    put(_rect(-21, -3, 42, 3), STONE[1])
    return x, y - 76 * k


# ---------------------------------------------------------------- land and sea


def boat(put: Put, x: float, y: float, k: float = 1.0, colors: dict = LIT, *, way: int = 1) -> None:
    """A small sailing boat with one at the helm, its waterline on y, 134 wide at size 1; ``way`` is where it heads."""
    pen = lambda shape, name: put([(x + way * u * k, y + v * k) for u, v in shape], colors[name])  # noqa: E731
    pen([(-60, 5), (58, 5), (44, 11), (-46, 11)], "deep")
    pen([(-2.2, -128), (2.2, -128), (2.6, -16), (-2.6, -16)], "mast")
    pen([*curve([(-5, -118), (-36, -78), (-56, -30)], 8, False), (-5, -26)], "sail")
    pen([(-5, -56), (-44.5, -56), (-56, -30), (-5, -26)], "sail2")
    pen([*curve([(5, -112), (32, -66), (62, -24)], 8, False), (5, -28)], "sail")
    pen([(5, -54), (40, -54), (62, -24), (5, -28)], "sail2")
    pen([(-60, -27), (3, -23), (3, -19), (-60, -23)], "mast")
    pen([(-22, -13), (-22, -9), (20, -9), (16, -20), (-18, -20)], "hull2")
    pen([(-39, -12), (-41, -24), (-37, -29), (-32, -29), (-28, -24), (-28, -12)], "man")
    pen(_oval(-34.5, -34, 4.6, sides=14), "man")
    rim = curve([(-62, -15), (-10, -9), (34, -11), (72, -22)], 6, False)
    pen([*rim, *curve([(72, -22), (62, -4), (46, 7)], 5, False), (-50, 7), (-57, -2)], "hull")
    pen([*rim, *curve([(70, -17), (34, -6), (-10, -4), (-61, -10)], 6, False)], "trim")
    for u in (-26, 0, 26):
        pen(_oval(u, 0, 2.4, sides=12), "trim")


def cloud(put: Put, x: float, y: float, w: float, color: str) -> None:
    """A flat cloud of four long rounded bars."""
    for dx, dy, long, h in ((0, 0, 1, 11), (0.16, -10, 0.58, 11), (0.30, -20, 0.26, 10), (-0.10, 10, 0.5, 7)):
        a, b, m, r = x + w * dx, x + w * (dx + long), y + dy, h / 2 + 1
        put([*[(a - r * sin(PI * i / 10), m + r * cos(PI * i / 10)) for i in range(11)], *[(b + r * sin(PI * i / 10), m - r * cos(PI * i / 10)) for i in range(11)]], color)


def gull(paper: Print, x: float, y: float, k: float = 1.0, color: str = "#F6EADB", turn: float = 0.0) -> None:
    """A gull on the wing, 54 wide at size 1."""
    shape = [*curve([(-26, -6), (-13, -12), (0, 0)], 5, False), *curve([(0, 0), (13, -13), (27, -8)], 5, False), *curve([(27, -8), (13, -8), (0, 6), (-13, -7), (-26, -6)], 5, False)]
    paper.fill(_put(shape, x, y, k, turn), color)


def perched(paper: Print, x: float, y: float, k: float = 1.0, *, way: int = 1, color: str = "#F6EADB") -> None:
    """A gull standing on y, 44 wide and 34 high at size 1."""
    put = lambda shape, tone: paper.fill([(x + way * u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    for u in (-3, 4):
        put(_rect(u, -9, 1.8, 9), AMBER)
    put(curve([(-24, -10), (-8, -20), (6, -30), (14, -31), (17, -25), (12, -12), (0, -7)], 5), color)
    put(curve([(-25, -10), (-8, -19), (5, -19), (0, -11)], 5), STONE[1])
    put([(16, -29), (24, -26), (16, -24.5)], AMBER)
    put(_oval(12.5, -27.5, 1.3, sides=8), INK)


def swell(put: Put, colors: dict, horizon: float = HORIZON, *, seed: int = 7, low: float = 720) -> None:
    """The sea below the horizon in four flat depths, with short crests that grow as they come nearer."""
    deep = low - horizon
    for i, part in enumerate((0, 0.157, 0.388, 0.672)):
        top, a = horizon + deep * part, i * 2.6
        put([(0, low), *[(u, top + a * sin(u / (60 + 22 * i) + i * 2)) for u in range(0, 1281, 20)], (1280, low)], colors["sea"][i])
    q = random.Random(seed)
    for r in range(17):
        d = r / 16
        y, long, x = horizon + 10 + (deep - 18) * d**1.35, 26 + 84 * d, q.uniform(-60, 40)
        while x < 1280:
            w = long * q.uniform(0.6, 1.3)
            put([(x, y), (x + w * 0.3, y - 1.1 - 1.7 * d), (x + w * 0.7, y - 1.0 - 1.5 * d), (x + w, y), (x + w * 0.6, y + 0.9 + d), (x + w * 0.3, y + 0.8 + d)], colors["wave"])
            x += w + long * q.uniform(1.6, 4.2)


def scene(put: Put, colors: dict, *, air: str | None = None, horizon: float = HORIZON) -> None:
    """One sky and one sea; ``air`` is a single colour for the sky inside a beam."""
    if air:
        put(_rect(0, 0, 1280, 720), air)
    else:
        for i, part in enumerate((0, 0.261, 0.473, 0.655, 0.80, 0.912)):
            y = horizon * part
            put([*([(0, 0), (1280, 0)] if not i else [(u, y + 7 * sin(u / 170 + i * 1.7)) for u in range(0, 1281, 32)]), (1280, horizon + 18), (0, horizon + 18)], colors["sky"][i])
    up = horizon - HORIZON
    for x, y, w, tone in ((610, 262, 150, 1), (1120, 152, 190, 0), (548, 60, 170, 0), (560, 398, 170, 2), (1090, 372, 230, 2)):
        cloud(put, x, y + up * y / HORIZON, w, colors["cloud"][tone])
    put([(x, y + up) for x, y in curve([(300, 454), (380, 436), (452, 428), (520, 410), (584, 424), (660, 432), (770, 454)], 6, False)], colors["isle"][0])
    put([(-20, 456 + up), *[(x, y + up) for x, y in curve([(-20, 424), (50, 420), (120, 434), (210, 440), (300, 455)], 6, False)]], colors["isle"][1])
    swell(put, colors, horizon)


def boulder(put: Put, x: float, y: float, w: float, h: float, *, lean: float = 0.0, seed: int = 1, tones: Sequence[str] = STONE) -> None:
    """One sea-worn rock sitting on y: lit from the left, a soft shadow side, a crack or two."""
    q = random.Random(seed)
    j = lambda s=0.05: q.uniform(-s, s)  # noqa: E731
    at = lambda u, v: (x + w * (u + lean * v), y - h * v)  # noqa: E731
    crest = [(-0.50, 0), (-0.47 + j(), 0.40 + j()), (-0.32 + j(), 0.78 + j()), (-0.08 + j(), 0.97), (0.16 + j(), 0.93 + j()), (0.36 + j(), 0.66 + j()), (0.47, 0.30 + j()), (0.50, 0)]
    put(curve([at(*p) for p in crest], 5, False), tones[1])
    put([*curve([at(*p) for p in crest[1:5]], 5, False), *curve([at(0.10, 0.72), at(-0.12, 0.70), at(-0.26, 0.46), at(-0.36, 0.30)], 4, False)], tones[0])
    ridge = [crest[4], (0.20 + j(0.03), 0.62), (0.10 + j(0.03), 0.34), (0.16, 0)]
    put([*curve([at(*p) for p in crest[4:]], 5, False), *curve([at(*p) for p in ridge[::-1]], 4, False)], tones[2])
    put(_ribbon(curve([at(-0.20, 0.44), at(-0.12, 0.28), at(-0.16, 0.10)], 4, False), lambda s: 0.6 + min(3.0, w * 0.014) * (1 - s)), tones[2])


def foam(put: Put, x: float, y: float, w: float, *, seed: int = 1, tones: Sequence[str] = ("#F2EDE4", "#C4CCD6")) -> None:
    """White water at the foot of a rock: uneven flat patches, thick in the middle and torn at the ends."""
    q = random.Random(seed)
    for color, dy, n in ((tones[1], 5, 5), (tones[0], 0, 6)):
        for i in range(n):
            u = (i + q.uniform(0.2, 0.8)) / n
            a = w * (0.10 + 0.07 * sin(PI * u)) * q.uniform(0.8, 1.25)
            mid, b = x + w * (u - 0.5), max(2.4, a * 0.16)
            put(curve([(mid - a, y + dy), (mid - a * 0.55, y + dy - b * q.uniform(0.7, 1.3)), (mid, y + dy - b * q.uniform(0.5, 1.0)), (mid + a * 0.6, y + dy - b * q.uniform(0.8, 1.4)), (mid + a, y + dy + 1), (mid + a * 0.4, y + dy + b * 0.7), (mid - a * 0.5, y + dy + b * 0.8)], 4), color)


def islet(paper: Print, x: float, y: float, k: float = 1.0, *, box: Box = PAGE) -> None:
    """The rock under the lighthouse, its level top at (x, y), with a stair to the water; about 640 wide and 130 deep."""
    def draw(whole: Print) -> None:
        put = lambda shape, color: whole.fill(_put(shape, x, y, k), color)  # noqa: E731
        for u, v, w, h, s in ((-196, 98, 150, 84, 3), (214, 62, 190, 74, 5), (320, 92, 170, 96, 8)):
            boulder(put, u, v, w, h, seed=s, tones=[mix(t, STONE[2], 0.25) for t in STONE])
        body = curve([(-250, 134), (-206, 84), (-150, 56), (-132, 16), (-96, -6), (0, -10), (110, -8), (210, -8), (262, 2), (300, 40), (330, 134)], 6, False)
        put(body, STONE[1])
        put([*curve([(-206, 84), (-150, 56), (-132, 16), (-96, -6), (0, -10), (110, -8), (210, -8), (262, 2)], 6, False), *curve([(262, 2), (190, 12), (90, 10), (-20, 14), (-84, 22), (-104, 52), (-140, 78)], 5, False)], STONE[0])
        put(curve([(60, 34), (120, 24), (200, 30), (266, 20), (300, 48), (326, 134), (120, 134), (96, 96)], 5), STONE[2])
        put(curve([(-126, 78), (-96, 62), (-70, 80), (-74, 134), (-160, 134)], 5), STONE[2])
        for line in ([(120, 100), (150, 92), (196, 96), (236, 84)], [(228, 50), (244, 66), (240, 88)], [(20, 60), (40, 76), (34, 100)]):
            put(_ribbon(curve(line, 5, False), lambda s: 0.8 + 2.4 * sin(PI * min(1, max(0, s)))), mix(STONE[2], INK, 0.45))
        put([(-22, 8), (-8, 14), (-54, 108), (-72, 108)], mix(STONE[2], INK, 0.40))  # the side of the stair
        for i in range(9):
            u, v, w = -66 - i * 9, 8 + i * 11, 44 + i * 2
            put(_rect(u, v, w, 5), "#C9BDC0")
            put(_rect(u, v + 5, w, 6), "#575A73")
        put(_rect(-330, 104, 700, 60), DEEP)  # the sea closes over the rock
        for u, v, w, h, s in ((-186, 104, 92, 44, 11), (22, 106, 122, 50, 12), (136, 108, 98, 40, 21), (236, 106, 130, 58, 14)):
            boulder(put, u, v, w, h, seed=s)
        for u, v, w, s in ((-226, 101, 150, 2), (-150, 107, 130, 7), (-52, 104, 130, 9), (52, 108, 170, 4), (164, 109, 130, 5), (254, 107, 170, 6)):
            foam(put, u, v, w, seed=s)
    cropped(paper, draw, box)


def cottage(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """The keeper's house, its left corner at (x, y), 146 wide and 126 high."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    put(_rect(0, -54, 132, 58), WALL[1])
    put([(0, 4), (0, -54), (22, -92), (44, -54), (44, 4)], WALL[0])
    put([(22, -98), (118, -98), (142, -50), (46, -50)], BRICK[1])
    put([(22, -98), (46, -50), (38, -50), (21, -86), (4, -50), (-6, -50)], BRICK[2])
    for i in range(1, 4):
        put([(22 + i * 6, -98 + i * 12), (118 + i * 6, -98 + i * 12), (119 + i * 6, -96 + i * 12), (23 + i * 6, -96 + i * 12)], BRICK[2])
    put(_rect(86, -122, 18, 34), WALL[1])
    put(_rect(98, -122, 6, 34), WALL[2])
    put(_rect(83, -126, 24, 6), BRICK[2])
    for u in (62, 98):
        put(_rect(u, -38, 22, 24), INK)
        put(_rect(u + 3, -35, 7, 18), AMBER)
        put(_rect(u + 12, -35, 7, 18), AMBER)
    put(_rect(13, -34, 18, 38), BRICK[2])
    put(_oval(27, -14, 1.8, sides=10), AMBER)
    put(_rect(-4, 2, 140, 6), STONE[2])


def seascape(paper: Print, boats: Sequence[tuple[float, float, float]], *, at: Point = (1000, 596), k: float = 1.0, up: float = 9, down: float = 27, step: float = 330, house: bool = True) -> list[bool]:
    """Dusk, the lighthouse, and a beam to the left; a boat (x, waterline, size) is lit only if the beam covers it. Returns which are."""
    dark, lamp = inside(paper), (at[0], at[1] + LAMP * k)
    seen = [covered(lamp, (x, y), up, down) for x, y, _ in boats]
    scene(dark, DARK)
    for x, y, size in ((860, 92, 1.0), (800, 74, 0.7), (1136, 246, 0.8)):
        gull(paper, x, y, size)
    order = sorted(range(len(boats)), key=lambda i: boats[i][1])
    for i in order:
        if not seen[i]:
            boat(dark, *boats[i], DARK, way=-1 if i % 3 == 1 else 1)
    islet(paper, at[0], at[1] + 6 * k, k)
    if house:
        cottage(paper, at[0] + 108 * k, at[1] - 2 * k, k)

    def light() -> None:
        for i in (2, 1, 0):  # from far to near, each step brighter
            reach_ = (step, step * 2, 1400)[i]
            wedge = [lamp, *[(lamp[0] - reach_ * cos(rad(a)), lamp[1] + reach_ * sin(rad(a))) for a in (-up + (up + down) * n / 40 for n in range(41))]]
            colors = {**LIT, "sea": [mix(tone, LIGHT[0], 0.12 * (2 - i)) for tone in LIT["sea"]]}
            scene(lambda shape, color, wedge=wedge: dark(overlap(list(shape), wedge), color), colors, air=LIGHT[i])
        for i in order:
            if seen[i]:
                boat(dark, *boats[i], LIT)

    tower(paper, at[0], at[1], k, eye=(HORIZON - at[1]) / k, light=light)
    return seen


# ---------------------------------------------------------------- the numbers


def reach(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, left: float = 0, right: float = 0, ground: bool = True) -> list[Point]:
    """One lighthouse a row on a night sea, each beam exactly as long as its number, a boat where it ends. ``left`` and
    ``right`` keep room for names and numbers. Returns the tips of the beams."""
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise LighthouseError("要 2–6 道光，数都要大于 0")
    x, y, w, h = box
    row = h / len(values)
    k = min(row * 0.80, 150.0) / 101
    start = x + left + 24 * k
    most = w - left - right - 24 * k
    if row < 62 or most < 160:
        raise LighthouseError("地方太小，光束看不清；放大一些，或者少放几道")
    if most * min(values) / max(values) < 22:
        raise LighthouseError("最短的一道光太短，看不出来；换一种画法")
    if ground:
        paper.rect(x, y, w, h, NIGHT)
    out = []
    for i, v in enumerate(values, 1):
        foot, here = y + row * i - row * 0.12, focus is None or i == focus
        if ground:
            paper.rect(x, foot - 5 * k, w, y + row * i - foot + 5 * k, DARK["sea"][2])
        lamp = (start, foot - 76 * k)
        long, end = most * v / max(values), row * 0.22
        tip = lamp[0] + long
        lift = min(0.55, end / long) if long > end else 0.55
        arc = [(lamp[0] + long * cos(a), lamp[1] + end * sin(a) / sin(lift)) for a in (-lift + 2 * lift * n / 16 for n in range(17))]
        tone = LIGHT[1] if here else "#A9B0B8"
        paper.fill([(lamp[0], lamp[1] - 3 * k), *arc, (lamp[0], lamp[1] + 3 * k)], tone)
        size = min(row * 0.0040, 0.52)
        if long > 150 * size:
            hue = LIT if here else {**DARK, "sail": MIST, "sail2": "#4C5E7E"}
            boat(paper.fill, tip - 74 * size, foot, size, hue)
        beacon(paper, start, foot, k)
        out.append((tip, lamp[1]))
    return out


def moorings(count: int) -> list[Point]:
    """Where the boats lie around the light: boat i has its own slice of the circle, so the first m fill m/count of it.
    Each comes as (turn, distance), both from 0 to 1."""
    if not 1 <= count <= 100:
        raise LighthouseError("一圈最多 100 条船，再多就数不清了")
    if count <= 12:
        return [((i + 0.5) / count, 0.76 if i % 2 else 0.56) for i in range(count)]
    rings = (0.44, 0.60, 0.76, 0.92) if count > 40 else (0.52, 0.72, 0.90)
    order = (3, 1, 2, 0) if count > 40 else (2, 0, 1)
    return [((i + 0.5) / count, rings[order[i % len(rings)]]) for i in range(count)]


def sweep(paper: Print, count: int, lit: int, at: Point, r: float, *, start: float = 0.0, box: Box = PAGE, ground: bool = True) -> list[Point]:
    """The lighthouse from above: the light turns through exactly ``lit`` / ``count`` of the circle and falls on that many
    boats. ``start`` is in degrees, clockwise from twelve o'clock. Returns where the boats are, the lit ones first."""
    if not 0 <= lit <= count:
        raise LighthouseError("照到的不能比总数多")
    spots, put, (x, y) = moorings(count), inside(paper, box), at
    if 0 < lit < count and count > 12:  # next to the edge of the light a boat lies far out, where there is room beside it
        for i in (0, lit - 1, lit, count - 1):
            spots[i] = (spots[i][0], 0.91)
    size = min(1.15, r / 330 * (1.5 if count <= 12 else 1.12 if count <= 40 else 0.80))
    if size < 0.36:
        raise LighthouseError("地方太小，一条船看不清；放大一些，或者少放几条")
    if ground:
        put(_oval(x, y, r + 5, sides=120), INK)
        put(_oval(x, y, r, sides=120), NIGHT)
        put(_oval(x, y, r * 0.68, sides=100), mix(NIGHT, DARK["sea"][1], 0.45))
        put(_oval(x, y, r * 0.36, sides=80), DARK["sea"][1])
    if lit:
        angle = 360 * lit / count
        for part, tone in ((1.0, LIGHT[2]), (0.68, LIGHT[1]), (0.36, LIGHT[0])):
            for a in range(math.ceil(angle / 90)):  # convex pieces, so they crop cleanly
                put(fan(x, y, r * part, start + 90 * a, min(90, angle - 90 * a)), tone)
    out = []
    for i, (turn, far) in enumerate(spots):
        a = rad(start + 360 * turn)
        u, v = x + r * far * sin(a), y - r * far * cos(a)
        ship(put, u, v, size, a + PI / 2, i < lit)
        out.append((u, v))
    crown(paper, x, y, r / 330)
    return out


def ship(put: Put, x: float, y: float, k: float, turn: float, lit: bool) -> None:
    """A sailing boat from above, 38 long at size 1."""
    hull = [(20, 0), *curve([(11, -6), (-4, -7.5), (-17, -5)], 4, False), *curve([(-17, 5), (-4, 7.5), (11, 6)], 4, False)]
    put(_put(hull, x, y, k, turn), INK if lit else DARK["wave"])
    put(_put(curve([(9, -1), (0, -9), (-14, -12), (-12, -4)], 5), x, y, k, turn), RED if lit else "#8593AB")


def crown(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """The lighthouse straight from above on its rock: walk, rail and red dome, about 90 across at size 1."""
    q = random.Random(4)
    paper.fill(curve([(x + 48 * k * q.uniform(0.92, 1.18) * cos(2 * PI * i / 11), y + 48 * k * q.uniform(0.92, 1.18) * sin(2 * PI * i / 11)) for i in range(11)], 5), STONE[1])
    paper.fill(_oval(x, y, 38 * k), IRON)
    paper.fill(_oval(x, y, 35 * k), WALL[1])
    for i in range(16):
        paper.fill(_oval(x + 36.5 * k * cos(PI * i / 8), y + 36.5 * k * sin(PI * i / 8), 2.4 * k, sides=10), IRON)
    paper.fill(_oval(x, y, 25 * k), BRICK[2])
    for i in range(8):
        paper.fill(fan(x, y, 23.5 * k, 45 * i, 45), BRICK[0] if i % 2 else BRICK[1])
    paper.fill(_oval(x, y, 6 * k, sides=20), IRON)
    paper.fill(_oval(x - 1.4 * k, y - 1.4 * k, 2.6 * k, sides=14), WALL[0])


def climb(paper: Print, steps: int, box: Box, *, focus: int | None = None, treads: int = 3, lamps: bool = True, plinth: float = 40, tone: str = NIGHT) -> list[Point]:
    """A stair with one landing for every step, each higher than the last by the same rise; a lamp on every landing, the
    one that matters burning. Returns the middle of each landing."""
    if not 2 <= steps <= 6:
        raise LighthouseError("一道楼梯放 2–6 步")
    if focus is not None and not 1 <= focus <= steps:
        raise LighthouseError("重点是第几步，要在这几步里，从 1 数起")
    x, y, w, h = box
    step, head = w / steps, min(118.0, h * 0.36) if lamps else 0.0
    rise = (h - head - plinth) / (steps - 1)
    if step < 80 or rise < 14 or h < 170:
        raise LighthouseError("地方太小，楼梯看不清；放大一些，或者少放几步")
    run = min(step * 0.30, 26.0 * treads)
    out, tops, base = [], [], y + h
    for i in range(steps):
        level = base - plinth - rise * i
        a = x + step * i + (run / 2 if i else 0)
        b = x + step * (i + 1) - (run / 2 if i < steps - 1 else 0)
        for t in range(1, treads + 1) if i else ():
            tops.append((a - run + run * (t - 1) / treads, level + rise * (treads - t) / treads, run / treads))
        tops.append((a, level, b - a))
        out.append(((a + b) / 2, level))
    outline = [(x, base)]
    for a, v, long in tops:
        outline += [(a, v), (a + long, v)]
    paper.fill([*outline, (x + w, base)], tone)
    for a, v, long in tops:
        lip = 3 if a > x else 0
        paper.rect(a - lip, v, long + lip, 7, STONE[0])
    if lamps:
        k = min(head / 118, step / 110)
        for i, (mid, level) in enumerate(out, 1):
            storm(paper, mid, level, k, lit=focus is None or i == focus)
    return out


# ---------------------------------------------------------------- the inside, and small things


def storm(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True) -> None:
    """A storm lamp standing on y, 72 wide and 116 high."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    metal, shade = (RED, "#8E2412") if lit else ("#5B6B88", "#3C4A66")
    put(_ribbon(curve([(-26, -28), (-35, -52), (-28, -86), (0, -102), (28, -86), (35, -52), (26, -28)], 6, False), 5), shade)
    put([(-28, 0), (28, 0), (24, -22), (-24, -22)], metal)
    put([(10, 0), (28, 0), (24, -22), (10, -22)], shade)
    put(_rect(-18, -30, 36, 8), shade)
    put(curve([(-16, -30), (-24, -50), (-14, -76), (14, -76), (24, -50), (16, -30)], 6), LIGHT[0] if lit else "#93A1B8")
    if lit:
        put(curve([(0, -68), (9, -50), (6, -36), (-6, -36), (-9, -50)], 6), "#F2A33A")
        put(curve([(0, -56), (4, -46), (0, -36), (-4, -46)], 5), "#FFFFFF")
    put([(-18, -76), (18, -76), (12, -92), (-12, -92)], metal)
    put(_rect(-8, -98, 16, 7), shade)


def lens(paper: Print, x: float, y: float, k: float = 1.0, *, box: Box = PAGE) -> None:
    """The great lens from close by: a beehive of prisms in a brass frame, 520 wide and 820 high at size 1, a bull's eye in each panel."""
    high, wide = 410.0, 260.0
    half = lambda v: wide * (1 - (abs(v) / (high * 1.06)) ** 2.6) ** 0.62  # noqa: E731
    rise = [-high + 2 * high * i / 40 for i in range(41)]
    hive = [*[(-half(v), v) for v in rise], *[(half(v), v) for v in rise[::-1]]]

    def draw(whole: Print) -> None:
        put = lambda shape, color: whole.fill(_put(shape, x, y, k), color)  # noqa: E731
        put([(u * 1.055, v * 1.03) for u, v in hive], BRASS[2])
        put(hive, LIGHT[1])
        slats = 7
        for way in (-1, 1):  # the prisms above and below bend with the hive
            for i in range(slats):
                a, b = 178 + i * 33, 178 + i * 33 + 23
                bow = lambda v: 10 + 16 * (v - 178) / 232  # noqa: E731
                for u0, u1, color in ((-1, -0.36, "#FFFBEC"), (-0.36, 0.36, "#FFFFFF"), (0.36, 1, "#EBC877")):
                    turn = [u0 + (u1 - u0) * n / 8 for n in range(9)]
                    edge = lambda v: [(half(v) * u, way * (v + bow(v) * (1 - u * u))) for u in turn]  # noqa: B023, E731
                    put([*edge(min(b, high - 4)), *edge(min(a, high - 8))[::-1]], color)
                    put([*edge(min(b + 6, high - 2)), *edge(min(b, high - 4))[::-1]], "#DDAA48" if u0 < 0.3 else "#B77F2C")
        for mid, squeeze, left, right in ((-186, 0.34, -254, -122), (186, 0.34, 122, 254), (0, 1.0, -110, 110)):
            window = _rect(left, -168, right - left, 336)
            clip = lambda shape, color: put(overlap(overlap(list(shape), window), hive), color)  # noqa: B023, E731
            clip(window, "#FFFBEC")
            for i in range(9, 0, -1):
                r = 22 + i * 21
                clip(_oval(mid, 0, r * squeeze, r, 72), "#DDAA48" if mid < 100 else "#C48E38")
                clip(_oval(mid - 2 * squeeze, -2, (r - 6) * squeeze, r - 6, 72), "#FFFFFF" if i % 2 else "#FFF3CB" if mid < 100 else "#F0D08A")
            clip(_oval(mid, 0, 36 * squeeze, 36), "#DDAA48")
            clip(_oval(mid, 0, 31 * squeeze, 31), "#FFFFFF")
        for u in (-116, 116):
            put(_rect(u - 7, -176, 14, 352), BRASS[1])
            put(_rect(u - 7, -176, 4, 352), BRASS[0])
        for v in (-172, 172):
            edge = [(half(v) * n / 12, v + (10 if v > 0 else -10) * (1 - (n / 12) ** 2)) for n in range(-12, 13)]
            put(_ribbon(edge, 15), BRASS[1])
            put(_ribbon([(a, b - 5) for a, b in edge], 4), BRASS[0])
        for v in (-high - 8, high - 10):
            put(_rect(-150, v, 300, 20), BRASS[1])
            put(_rect(-150, v, 300, 5), BRASS[0])
    cropped(paper, draw, box)


def logbook(paper: Print, box: Box, *, rows: int = 10, left: int = 10, right: int = 10) -> None:
    """An open log on a table, seen from above: a night is a line, and a night that was kept has writing on it."""
    if not 4 <= rows <= 14 or not 0 <= left <= rows or not 0 <= right <= rows:
        raise LighthouseError("日志一页 4–14 行，写了字的不能比行数多")
    x, y, w, h = box
    mid, row = x + w / 2, h / (rows + 1.6)
    if w < 420 or row < 18:
        raise LighthouseError("地方太小，日志的行看不清；放大一些，或者少写几行")
    for side, filled, page, line, ink in ((-1, left, "#8E98AE", "#75819B", INK), (1, right, "#FFFDF4", "#DCC592", INK)):
        a, b = (x, mid) if side < 0 else (mid, x + w)
        paper.rect(a - (14 if side < 0 else 0), y - 12, b - a + 14, h + 24, "#17233A" if side < 0 else BRICK[2])
        for i in range(3):
            paper.rect(a - (6 - 2 * i if side < 0 else 0), y + 2 + i, b - a + 6 - 2 * i, h - 1, mix(page, INK, 0.22 - 0.07 * i))
        paper.rect(a, y, b - a, h, page)
        q = random.Random(5 + side)
        for i in range(rows):
            base = y + row * (i + 1.45)
            paper.rect(a + 34, base + 6, b - a - 68, 1.8, line)
            if (i in _spread(rows, filled)) if filled < rows else True:
                u, stop = a + 44, a + (b - a) * q.uniform(0.56, 0.74)
                while u < stop:
                    long = q.uniform(26, 62)
                    paper.fill(_ribbon([(u + long * n / 32, base - 4 - 4.4 * sin(n * 0.85) * (0.65 + 0.35 * cos(n * 0.31 + i))) for n in range(33)], 2.6), ink)
                    u += long + 14
    for i, tone in ((22, "#75819B"), (10, "#5F6C88")):
        paper.rect(mid - i, y, i, h, tone)
        paper.rect(mid, y, i, h, "#EADDB8" if i > 12 else "#D9C690")


def _spread(rows: int, filled: int) -> set[int]:
    return {round((i + 0.35) * rows / filled) for i in range(filled)} if filled else set()


def section(paper: Print, x: float, y: float, w: float, h: float, floors: int = 4, *, mark: int | None = None, spare: int | None = None) -> list[Box]:
    """The tower cut open: ``floors`` rooms joined by stairs, counted from the door up, a red tag in room ``mark`` and an
    empty hook in ``spare``. (x, y) is the middle of its foot; returns the rooms, the lowest first."""
    if not 2 <= floors <= 6:
        raise LighthouseError("塔里放 2–6 层")
    if mark is not None and not 1 <= mark <= floors or spare is not None and not 1 <= spare <= floors:
        raise LighthouseError("标出来的那一层要在塔里，从底下数起")
    k = h / 548
    wall = -TOP * k
    room = wall / floors
    if room < 62 or w < 116 * k:
        raise LighthouseError("地方太小，一层看不清；放大一些，或者少画几层")
    top, neck = y - wall, 50 * k
    half = lambda v: neck + (w / 2 - neck) * (v - top) / wall  # noqa: E731
    thick = max(12.0, w * 0.075)
    paper.fill([(x - half(top), top), (x + half(top), top), (x + half(y), y), (x - half(y), y)], WALL[2])
    paper.fill([(x - half(top), top), (x + half(top) - thick * 0.4, top), (x + half(y) - thick * 0.4, y), (x - half(y), y)], WALL[0])
    for i in range(6):  # the bands show on the cut wall
        a, b = top + wall * i / 6, top + wall * (i + 1) / 6
        if i % 2 == 0:
            for s in (-1, 1):
                paper.fill([(x + s * half(a), a), (x + s * (half(a) - thick), a), (x + s * (half(b) - thick), b), (x + s * half(b), b)], BRICK[0] if s < 0 else BRICK[2])
    out = []
    for n in range(1, floors + 1):
        low, up = y - room * (n - 1), y - room * n
        a, b = half(low) - thick, half(up) - thick
        beam_ = 8.0
        paper.fill([(x - b, up + beam_), (x + b, up + beam_), (x + a, low), (x - a, low)], "#3A4C6B" if n != mark else "#F7DFA3")
        paper.fill([(x + b * 0.45, up + beam_), (x + b, up + beam_), (x + a, low), (x + a * 0.45, low)], "#2F3F5C" if n != mark else "#EFCF86")
        way = 1 if n % 2 else -1
        count = 8
        if n < floors:
            for i in range(count):  # the stair to the next room
                u, v = way * (-a * 0.72 + a * 1.30 * i / count), low - (room - 2) * (i + 1) / count
                paper.rect(x + u - (a * 0.09), v, a * 0.18, 4.5, WALL[1] if n != mark else BRICK[2])
                if not i % 2:
                    paper.rect(x + u - 1, v - room * 0.20, 2, room * 0.20, STONE[0])
            rail = [(x + way * -a * 0.72, low - (room - 2) / count - room * 0.20), (x + way * (-a * 0.72 + a * 1.30 * 6 / count), low - (room - 2) * 7 / count - room * 0.20)]
            paper.fill(_ribbon(rail, 3), STONE[0])
        paper.rect(x - b - 2, up, b * 2 + 4, beam_, "#5A3A2A")
        out.append((x - (a + b) / 2, up + beam_, a + b, room - beam_))
    for n, solid in ((spare, False), (mark, True)):
        if n:
            u, v, wide, high = out[n - 1]
            tag(paper, u + wide / 2 + (wide * (-0.24 if n % 2 else 0.24) if n < floors else 0), v, min(high * 0.62, wide * 0.52) / 60, solid=solid)
    paper.rect(x - half(y) - 12, y - 2, half(y) * 2 + 24, 10, STONE[1])
    lantern(paper, x, y, k, eye=-144)
    return out


def tag(paper: Print, x: float, y: float, k: float = 1.0, *, solid: bool = True) -> None:
    """A price tag hanging from (x, y), 52 wide and 60 high; an open one is only its outline."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    shape = [(-14, 14), (14, 14), (26, 26), (26, 60), (-26, 60), (-26, 26)]
    put(_rect(-1, 0, 2, 20), IRON if solid else WALL[0])
    put(shape, RED if solid else WALL[0])
    if not solid:
        put([(u * 0.86, 37 + (v - 37) * 0.86) for u, v in shape], "#3A4C6B")
    put(_oval(0, 23, 4, sides=16), WALL[0])
    if solid:
        put(_ribbon([(-9, 33), (0, 42), (9, 33)], 4.4), WALL[0])
        for a, b, c, d in ((-2.2, 40, 4.4, 15), (-10, 43, 20, 3.6), (-10, 49, 20, 3.6)):
            put(_rect(a, b, c, d), WALL[0])


def telescope(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A brass telescope on three legs standing on y, 190 wide and 170 high, looking up to the left."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    for u in (-44, 44, 6):
        put(overlap(_ribbon([(0, -98), (u, 2)], 7), _rect(-90, -110, 180, 110)), "#5A3A2A" if u != 6 else "#3E2719")
    put(_oval(0, -100, 11, sides=24), IRON)
    turn = 0.40
    for a, b, half, tones in ((-96, -20, 17, BRASS), (-20, 44, 13, BRICK), (44, 84, 9, BRASS)):
        barrel = lambda lo, hi: _put(_rect(a, lo, b - a, hi - lo), 0, -114, 1, turn)  # noqa: B023, E731
        put(barrel(-half, half), tones[1])
        put(barrel(-half, -half * 0.35), tones[0])
        put(barrel(half * 0.45, half), tones[2])
    for a, half in ((-102, 20), (-23, 18), (41, 14), (82, 11)):
        put(_put(_rect(a, -half, 8, half * 2), 0, -114, 1, turn), BRASS[2])


def bell(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A brass bell on its post, standing on y, 120 wide and 176 high, struck."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    put(_rect(-56, -8, 56, 8), "#3E2719")
    put(_rect(-36, -170, 12, 164), "#5A3A2A")
    put(_rect(-28, -170, 4, 164), "#3E2719")
    put(_rect(-36, -172, 86, 10), "#5A3A2A")
    put(_ribbon([(-26, -126), (6, -164)], 7), "#3E2719")
    m = 30
    put(_rect(m - 3, -164, 6, 14), IRON)
    shape = curve([(m - 14, -148), (m + 14, -148), (m + 25, -122), (m + 28, -98), (m + 40, -80), (m - 40, -80), (m - 28, -98), (m - 25, -122)], 6)
    put(_oval(m, -78, 8, sides=22), IRON)
    put(shape, BRASS[1])
    put(overlap(shape, _rect(m + 10, -160, 60, 90)), BRASS[2])
    put(overlap(shape, _rect(m - 22, -160, 10, 90)), BRASS[0])
    put(_rect(m - 42, -85, 84, 7), BRASS[2])
    for r in (22, 36):
        put(_ribbon([(m + 34 + r * cos(-0.6 + i / 10), -100 + r * sin(-0.6 + i / 10)) for i in range(13)], 4.4), RED)


def desk(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """A sloping desk with the log on it, standing on y, 150 wide and 130 high."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    for u in (-56, 46):
        put(_rect(u, -78, 11, 78), "#5A3A2A")
        put(_rect(u + 7, -78, 4, 78), "#3E2719")
    put(_rect(-50, -30, 100, 7), "#3E2719")
    put([(-74, -76), (74, -76), (58, -124), (-58, -124)], "#7A4E35")
    put([(-74, -76), (74, -76), (74, -66), (-74, -66)], "#3E2719")
    put([(-52, -80), (0, -76), (0, -116), (-42, -119)], "#FFFDF4")
    put([(52, -80), (0, -76), (0, -116), (42, -119)], "#EADDB8")
    for i in range(4):
        v = -110 + i * 8
        put(_ribbon([(-39 - i * 2, v - 1), (-6, v + 1.5)], 1.9), INK)
        if i < 2:
            put(_ribbon([(6, v + 1.5), (37 + i * 2, v - 1)], 1.9), INK)
    put(_ribbon([(20, -88), (54, -136)], 5), RED)
    put([(20, -88), (18, -84.5), (23.5, -86.6)], INK)


def keeper(paper: Print, x: float, y: float, k: float = 1.0) -> None:
    """The keeper from behind, cap on, both elbows on a rail at y; 250 wide, the coat reaching 170 below the rail."""
    put = lambda shape, color: paper.fill(_put(shape, x, y, k), color)  # noqa: E731
    coat, dark, collar = "#3B4F78", "#26365A", "#5A71A0"
    for s, tone in ((-1, coat), (1, dark)):  # the arms go forward to the rail, so only the elbows stick out
        put(curve([(s * 48, -128), (s * 78, -112), (s * 104, -66), (s * 122, -18), (s * 114, 2), (s * 88, 2), (s * 66, -34), (s * 52, -60)], 6), tone)
    put([*curve([(-74, 172), (-68, 40), (-70, -40), (-72, -100), (-36, -138), (36, -138), (72, -100), (70, -40), (68, 40), (74, 172)], 7, False)], coat)
    put([*curve([(36, -138), (72, -100), (70, -40), (68, 40), (74, 172)], 7, False), (30, 172), *curve([(28, 40), (34, -60), (24, -136)], 6, False)], dark)
    put(_ribbon([(-1, -122), (-1, 172)], 3), dark)
    put(_rect(-34, -6, 66, 10), dark)
    for u in (-28, 26):
        put(_oval(u, -1, 3.4, sides=14), BRASS[1])
    put(_rect(-20, -168, 40, 40), "#C98F6B")
    put(_rect(7, -168, 13, 40), "#A8704F")
    put(curve([(-40, -128), (-34, -150), (0, -143), (34, -150), (40, -128), (0, -118)], 6), collar)
    for s in (-1, 1):
        put(_oval(s * 35, -186, 7, 11, 18), "#D9A27C" if s < 0 else "#A8704F")
    put(curve([(-34, -190), (-32, -214), (32, -214), (34, -190), (26, -170), (0, -164), (-26, -170)], 7), "#7C716E")
    put(curve([(34, -190), (26, -170), (9, -165), (16, -182), (18, -212), (32, -214)], 6), "#5E5557")
    put(curve([(-39, -204), (-48, -230), (-26, -248), (26, -248), (48, -230), (39, -204)], 7), INK)
    put(curve([(-44, -228), (-26, -244), (4, -246), (-20, -232)], 6), "#3F5177")
    put([(-40, -214), (40, -214), (38, -198), (-38, -198)], BRICK[0])
    put([(16, -214), (40, -214), (38, -198), (15, -198)], BRICK[2])


def rail(paper: Print, y: float, *, box: Box = PAGE, step: float = 92, tone: str = IRON) -> None:
    """The rail of the walk from inside, right across the page, its hand rail at y."""
    x, top, w, h = box
    n = math.ceil(w / step)
    for i in range(n + 1):
        u = x + w * i / n
        a, b = max(x, u - 5), min(x + w, u + 5)
        paper.rect(a, y, b - a, top + h - y, tone)
    for v, high in ((y + 58, 6), (y + 104, 6)):
        if v + high < top + h:
            paper.rect(x, v, w, high, tone)
    paper.rect(x, y - 8, w, 16, tone)
    paper.rect(x, y - 8, w, 4, MIST)
