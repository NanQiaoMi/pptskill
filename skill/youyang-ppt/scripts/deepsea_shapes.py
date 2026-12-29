"""The sea from its surface to its floor: how deep something hangs is the number, one fish is one.

Water is a stack of flat bands, each darker than the one above. ``dive`` hangs lines from the surface, each exactly as
long as its number; ``shoal`` counts fish; ``sounding`` marks depths on one plumb line; ``lamp`` lights a cone of water,
and only what lies in the light is seen. Whales, a small submarine, jellyfish and an anglerfish keep it company.
Everything is a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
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

WATER = ("#8FD0CF", "#57B0BC", "#2F8FA6", "#1F6F8E", "#175473", "#113D59", "#0C2A41", "#081B2C")
SURFACE, MIDDLE, DEEP, ABYSS, FLOOR = WATER[0], WATER[3], WATER[5], WATER[7], "#040F1A"
INK, WHITE, FOAM, LAMP, YELLOW, AMBER, BROWN = "#0C2A41", "#FFFFFF", "#E8F6F2", "#FFD873", "#F2B632", "#C98A1E", "#8E5A1C"
WHALE, WHALE_LIGHT, WHALE_DARK, BELLY, GROOVE = "#2B5672", "#4A7C97", "#20435C", "#CFE0DD", "#8FB0B5"
FISH, FISH_LIT, JELLY, JELLY_DARK, JELLY_LIGHT, CORAL = "#6FB4BE", "#FFE9A8", "#E3A8B8", "#A9708C", "#F8D7DC", "#F07F5E"
SAND, SAND_DARK = "#E9DDBE", "#CDBB93"
PAGE: Box = (0, 0, 1280, 720)


class DeepSeaError(ValueError):
    """The sea cannot be drawn like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 28) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def swell(x: float, level: float, phase: float, high: float = 8) -> float:
    """The edge between two waters."""
    return level + high * sin(x * 0.006 + phase * 1.6) + high * 0.5 * sin(x * 0.017 + phase)


# ---------------------------------------------------------------- water


def water(paper: Print, levels: Sequence[float], colors: Sequence[str] = WATER, *, box: Box = PAGE, high: float = 8) -> None:
    """Band after band; band i begins at ``levels[i]`` and reaches down to the next."""
    if len(colors) != len(levels) + 1:
        raise DeepSeaError("水的颜色要比分界多一层")
    x, y, w, h = box
    paper.rect(x, y, w, h, colors[0])
    for i, (color, level) in enumerate(zip(colors[1:], levels)):
        crop(paper, [[*((x + w * k / 70, swell(x + w * k / 70, level, i, high)) for k in range(71)), (x + w, y + h), (x, y + h)]], color, box)


def _bands(levels: Sequence[float], box: Box, high: float) -> list[list[Point]]:
    """The outline of every band of water, wavy above and below."""
    x, y, w, h = box
    xs = [x + w * k / 70 for k in range(71)]
    edges = [[(u, y) for u in xs], *([(u, swell(u, level, i, high)) for u in xs] for i, level in enumerate(levels)), [(u, y + h) for u in xs]]
    return [[*above, *below[::-1]] for above, below in zip(edges, edges[1:])]


def light(paper: Print, cone: list[Point], levels: Sequence[float], colors: Sequence[str], *, tone: str, strength: float, fade: bool = False, box: Box = PAGE, high: float = 8) -> None:
    """Light falling through the bands of water: each band takes on a little of ``tone`` inside the cone, which is convex."""
    for i, (band, color) in enumerate(zip(_bands(levels, box, high), colors)):
        paper.fill(overlap(band, cone), mix(color, tone, strength * (1 - i / len(colors) if fade else 1)))


def beams(paper: Print, levels: Sequence[float], colors: Sequence[str], shafts: Sequence[tuple[float, float, float, float]], deep: float, *, box: Box = PAGE, high: float = 8) -> None:
    """Shafts of daylight from the top of the box, (left, right) there and (left, right) at ``deep``."""
    for a, b, c, d in shafts:
        light(paper, [(a, box[1]), (b, box[1]), (d, deep), (c, deep)], levels, colors, tone="#DDF3EC", strength=0.13, fade=True, box=box, high=high)


def seabed(paper: Print, level: float, color: str = FLOOR, *, seed: int = 1, box: Box = PAGE) -> None:
    x, w = box[0], box[2]
    crop(paper, [[*((x + w * k / 80, level + 10 * sin(w * k / 80 * 0.011 + seed) + 7 * sin(w * k / 80 * 0.031 + seed * 2)) for k in range(81)), (x + w, box[1] + box[3]), (x, box[1] + box[3])]], color, box)


def bubbles(paper: Print, x: float, y: float, rise: float, count: int, color: str, *, seed: int = 3) -> None:
    q = random.Random(seed)
    for i in range(count):
        paper.fill(_oval(x + q.uniform(-10, 12), y - rise * i / count, q.uniform(2.6, 6.8), sides=14), color)


# ---------------------------------------------------------------- what swims there


def whale(paper: Print, x: float, y: float, size: float = 1.0, *, turn: float = -0.06, flip: bool = False, box: Box = PAGE) -> None:
    """A whale swimming to the left, about 770 wide at size 1; its middle is at (x, y)."""
    c, s, f = cos(turn) * size, sin(turn) * size, -1 if flip else 1
    put = lambda shape, color: crop(paper, [[(x + (u * c - v * s) * f, y + u * s + v * c) for u, v in shape]], color, box)  # noqa: E731
    top = [(-330, 6), (-318, -30), (-262, -62), (-170, -84), (-60, -92), (50, -84), (150, -58), (236, -30), (310, -20)]
    low = [(310, -4), (226, 8), (140, 40), (40, 74), (-70, 92), (-180, 88), (-268, 60), (-318, 30)]
    put(curve([(296, -12), (330, -30), (352, -70), (394, -104), (436, -112), (424, -72), (396, -40), (404, -10), (432, 22), (440, 58), (396, 48), (350, 18), (326, -2)], 6), WHALE_DARK)
    put(curve(top + low, 8), WHALE)
    put(curve([(-318, -26), (-262, -60), (-170, -82), (-60, -90), (50, -82), (150, -56), (236, -28), (140, -40), (40, -60), (-60, -68), (-170, -62), (-260, -42)], 8), WHALE_LIGHT)
    put(curve([(-330, 10), (-250, 22), (-150, 26), (-40, 30), (70, 34), (150, 34), (40, 74), (-70, 92), (-180, 88), (-268, 60), (-318, 30)], 8), BELLY)
    for i in range(8):
        put(_ribbon(curve([(-316 + i * 12, 20 + i * 8.4), (-200, 31 + i * 7.0), (-90, 34 + i * 6.7), (10 - i * 6, 36 + i * 5.6)], 8, False), lambda u: 2.2), GROOVE)
    put(_ribbon(curve([(-330, 8), (-270, 12), (-214, 6), (-184, -8)], 8, False), lambda u: 4), "#17364B")
    put(_oval(-176, -22, 6.4, sides=16), "#0E2434")
    put(_oval(-178, -24, 2, sides=8), WHITE)
    put(curve([(120, -66), (150, -92), (176, -96), (170, -74), (182, -50), (150, -50)], 6), WHALE_DARK)
    put(curve([(-108, 46), (-60, 54), (-26, 92), (10, 150), (22, 182), (-14, 172), (-60, 132), (-96, 88)], 8), WHALE_DARK)
    put(curve([(-96, 84), (-60, 128), (-14, 170), (22, 182), (-30, 150), (-70, 104)], 8), WHALE_LIGHT)


def fish(x: float, y: float, size: float, *, left: bool = True) -> list[list[Point]]:
    """One small fish, 3 sizes long; its middle is at (x, y)."""
    f = -1 if left else 1
    return [curve([(x + f * size * 1.5, y), (x + f * size * 0.4, y - size * 0.48), (x - f * size * 0.9, y - size * 0.08), (x - f * size * 0.9, y + size * 0.08), (x + f * size * 0.4, y + size * 0.48)], 4),
            [(x - f * size * 0.75, y), (x - f * size * 1.5, y - size * 0.44), (x - f * size * 1.3, y), (x - f * size * 1.5, y + size * 0.44)]]


def submarine(paper: Print, x: float, y: float, size: float = 1.0, *, left: bool = True, pilot: bool = True, colors: tuple[str, str, str] = (YELLOW, AMBER, BROWN), box: Box = PAGE) -> Point:
    """A small yellow submarine about 200 wide; returns where its lamp is."""
    (body, dark, trim), f = colors, size if left else -size
    glass = "#CBEDEA" if pilot else mix(trim, FLOOR, 0.35)  # nobody aboard, no light
    put = lambda shape, color: crop(paper, [[(x + u * f, y + v * size) for u, v in shape]], color, box)  # noqa: E731
    for q in (_rect(-34, 44, 96, 6), _rect(-18, 30, 6, 16), _rect(40, 30, 6, 16)):
        put(q, trim)
    put(curve([(-58, 0), (-40, -34), (4, -44), (58, -36), (92, -8), (92, 10), (56, 34), (0, 40), (-42, 30)], 8), body)
    put(curve([(-52, 14), (10, 20), (92, 4), (92, 10), (56, 34), (0, 40), (-42, 30)], 8), dark)
    put(_rect(-4, -66, 44, 28), body)
    put(_rect(-8, -70, 52, 7), dark)
    put(_ribbon([(28, -68), (28, -92), (14, -92)], lambda u: 5), dark)
    put([(88, -4), (116, -28), (122, -24), (104, 1), (122, 26), (116, 30), (88, 6)], dark)
    put(_oval(-22, -4, 25), trim)
    put(_oval(-22, -4, 20), glass)
    if pilot:
        put(_oval(-22, 0, 8.5, sides=18), "#17364B")
        put(curve([(-35, 15), (-28, 8), (-16, 8), (-9, 15)], 4), "#17364B")
    put(curve([(-37, -12), (-30, -19), (-20, -21), (-30, -12)], 4), mix(glass, WHITE, 0.6 if pilot else 0.12))
    for u in (22, 50):
        put(_oval(u, -6, 9, sides=20), trim)
        put(_oval(u, -6, 6, sides=16), glass)
    put(_oval(-54, 3, 7, 13, sides=18), "#FFF6D2" if pilot else glass)
    return x - 58 * f, y + 3 * size


def lamp(paper: Print, x: float, y: float, reach: float, turn: float, wide: float, levels: Sequence[float], colors: Sequence[str], *, box: Box = PAGE, high: float = 8, strength: float = 0.26) -> list[Point]:
    """A cone of lamplight from (x, y) towards ``turn``, exactly ``reach`` long; returns the cone."""
    cone = [(x + 5 * sin(turn), y - 5 * cos(turn)), *((x + reach * cos(turn + wide * (k / 10 - 0.5)), y + reach * sin(turn + wide * (k / 10 - 0.5))) for k in range(11)), (x - 5 * sin(turn), y + 5 * cos(turn))]
    light(paper, cone, levels, colors, tone="#F6DE92", strength=strength, box=box, high=high)
    return cone


def jelly(paper: Print, x: float, y: float, size: float = 1.0, *, long: float = 84, box: Box = PAGE, color: str = JELLY) -> None:
    """A jellyfish; the rim of its bell is at y."""
    put = lambda shape, tone: crop(paper, [[(x + u * size, y + v * size) for u, v in shape]], tone, box)  # noqa: E731
    for u in (-20, -8, 6, 20):
        put(_ribbon(curve([(u, 0), (u + 6, long * 0.31), (u - 6, long * 0.64), (u + 5, long)], 14, False), lambda z: 3.4 * (1 - z) + 1.0), mix(color, JELLY_DARK, 0.7))
    put(curve([(-34, 2), (-30, -22), (0, -38), (30, -22), (34, 2), (20, -3), (8, 4), (-6, -3), (-20, 4)], 6), color)
    put(curve([(-22, -14), (-8, -28), (6, -30), (-6, -20)], 5), mix(color, WHITE, 0.55))


def angler(paper: Print, x: float, y: float, size: float = 1.0, *, left: bool = True, body: str = "#1C4058", light: str = LAMP) -> Point:
    """A fish from the very bottom with a lantern of its own; returns where the lantern is."""
    f = -size if left else size
    put = lambda shape, tone: paper.fill([(x + u * f, y + v * size) for u, v in shape], tone)  # noqa: E731
    dark = mix(body, FLOOR, 0.45)
    put([(-84, -4), (-136, -46), (-120, 0), (-138, 44)], dark)
    put(curve([(-20, -58), (-52, -84), (-70, -60), (-60, -36)], 5), dark)
    put(curve([(74, -22), (40, -58), (-12, -66), (-62, -40), (-92, -6), (-62, 38), (-8, 62), (44, 54), (70, 30), (36, 8)], 8), body)
    put(curve([(72, -20), (30, -2), (18, 12), (32, 26), (70, 30), (40, 8)], 6), FLOOR)
    for i in range(6):
        put([(64 - i * 7, -17 + i * 3.4), (58 - i * 7, -14 + i * 3.4), (60 - i * 7, -3 + i * 2.4)], FOAM)
        put([(62 - i * 7, 28 - i * 2.0), (56 - i * 7, 26 - i * 2.0), (59 - i * 7, 15 - i * 0.6)], FOAM)
    put(_oval(26, -32, 9.5, sides=18), FOAM)
    put(_oval(28, -31, 4.6, sides=12), FLOOR)
    put(curve([(-30, 14), (-58, 30), (-52, 44), (-22, 32)], 5), dark)
    put(_ribbon(curve([(14, -56), (30, -104), (78, -112), (104, -78)], 8, False), lambda u: 5 - 2.6 * u), dark)
    put(_oval(105, -70, 11, sides=20), light)
    put(_oval(103, -73, 4.5, sides=12), WHITE)
    return x + 105 * f, y - 70 * size


def ship(paper: Print, x: float, y: float, size: float = 1.0) -> None:
    """A small research ship floating with its water line at (x, y)."""
    put = lambda shape, tone: paper.fill([(x + u * size, y + v * size) for u, v in shape], tone)  # noqa: E731
    put([(-70, -20), (72, -20), (56, 10), (-56, 10)], CORAL)
    put([(-72, -26), (76, -26), (72, -18), (-70, -18)], WHITE)
    put(_rect(-38, -54, 62, 28), WHITE)
    put(_rect(-24, -72, 34, 18), FOAM)
    for u in (-30, -12, 6):
        put(_rect(u, -46, 11, 10), WHALE)
    put(_rect(-20, -67, 26, 7), WHALE)
    put(_ribbon([(46, -26), (46, -78), (66, -60)], lambda u: 4), INK)


# ---------------------------------------------------------------- the numbers


def _checked(values: Sequence[float], most: int, what: str) -> None:
    if not 2 <= len(values) <= most or min(values) <= 0:
        raise DeepSeaError(f"{what}要 2–{most} 个，数都要大于 0")
    if min(values) < max(values) * 0.08:
        raise DeepSeaError("最浅的不到最深的百分之八，会贴在水面上；换一种画法")


def dive(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, line: str = FOAM) -> list[Point]:
    """Diving bells hung from the surface, the top edge of the box: each hangs exactly as deep as its number."""
    _checked(values, 6, "下潜")
    x, y, w, h = box
    step, r = w / len(values), min(34.0, w / len(values) * 0.17)
    if step < 90 or h < 200:
        raise DeepSeaError("地方太小；一根绳至少 90 宽，整张图至少 200 高")
    out = []
    for i, v in enumerate(values):  # the lowest edge of a bell is at its number
        cx, deep = x + step * (i + 0.5), y + h * v / max(values)
        paper.rect(cx - 26, y - 9, 52, 11, CORAL if i + 1 == focus else WHITE)
        paper.fill(_ribbon([(cx, y), (cx, max(y + 2, deep - 2 * r))], lambda u: 3.0), line)
        out.append((cx, deep))
    for i, (cx, deep) in enumerate(out):
        bell(paper, cx, deep - r, r, lit=i + 1 == focus)
    return out


def bell(paper: Print, x: float, y: float, r: float, *, lit: bool = False) -> None:
    """A round diving bell with one window."""
    paper.fill(_oval(x, y, r, sides=36), YELLOW if lit else "#BFD6D8")
    paper.fill([(x + r * cos(a), y + r * sin(a)) for a in (0.25 + 2.65 * k / 16 for k in range(17))], AMBER if lit else "#8FAEB5")
    paper.fill(_oval(x, y - r * 0.05, r * 0.56, sides=26), BROWN if lit else "#54747F")
    paper.fill(_oval(x, y - r * 0.05, r * 0.42, sides=24), "#FFF6D2" if lit else "#17364B")
    paper.rect(x - r * 0.24, y - r * 1.10, r * 0.48, r * 0.22, BROWN if lit else "#54747F")


def places(count: int, box: Box, *, seed: int = 4) -> tuple[list[Point], float]:
    """Loose rows for ``count`` fish, none touching another; returns their middles and their size."""
    x, y, w, h = box
    if not 1 <= count <= 120:
        raise DeepSeaError("鱼最多 120 条，再多就数不清了")
    rows = min(range(1, 13), key=lambda r: abs(math.log((w / math.ceil(count / r)) / (h / r) / 2.0)) + (0.0 if count % r == 0 else 0.35))
    across = math.ceil(count / rows)
    step, deep = w / (across + 0.5), h / rows
    size = min(step / 3.7, deep / 1.5)
    if size < 5:
        raise DeepSeaError("地方太小，鱼看不清；放大一些，或者少放几条")
    size, q, out = min(size, 26.0), random.Random(seed), []
    for i in range(count):
        r, c = divmod(i, across)
        slack_x, slack_y = max(0.0, step - size * 3.2) / 2, max(0.0, deep - size * 1.15) / 2
        out.append((x + step * (c + 0.5 + 0.5 * (r % 2)) + q.uniform(-slack_x, slack_x) * 0.8, y + deep * (r + 0.5) + q.uniform(-slack_y, slack_y) * 0.8))
    return out, size


def shoal(paper: Print, count: int, lit: int, box: Box, *, color: str = FISH, light: str = FISH_LIT) -> list[Point]:
    """One fish is one; the first ``lit``, in reading order, shine and swim the other way."""
    if not 0 <= lit <= count:
        raise DeepSeaError("亮的鱼不能比总数多")
    spots, size = places(count, box)
    for tone, part, left in ((color, spots[lit:], True), (light, spots[:lit], False)):
        for x, y in part:
            for shape in fish(x, y, size, left=left):
                paper.fill(shape, tone)
    return spots


def sounding(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, line: str = FOAM) -> list[Point]:
    """One plumb line from the surface; a float hangs at every depth, each exactly at its number. Returns the floats."""
    _checked(values, 6, "深度")
    if list(values) != sorted(values):
        raise DeepSeaError("深度要从浅到深排")
    x, y, _, h = box
    gaps = [b - a for a, b in zip([0.0, *values], values)]
    if min(gaps[1:]) * h / max(values) < 44:
        raise DeepSeaError("有两个深度靠得太近，字会叠在一起；放高一些，或者合并")
    cx, out = x + 20, []
    paper.fill(_ribbon([(cx, y), (cx, y + h)], lambda u: 4), line)
    paper.rect(cx - 34, y - 9, 68, 12, WHITE)
    for i, v in enumerate(values, 1):
        at = y + h * v / max(values)
        paper.fill(_oval(cx, at, 15 if i == focus else 11, sides=24), YELLOW if i == focus else line)
        if i == focus:
            paper.fill(_oval(cx, at, 7, sides=18), "#FFF6D2")
        out.append((cx, at))
    return out
