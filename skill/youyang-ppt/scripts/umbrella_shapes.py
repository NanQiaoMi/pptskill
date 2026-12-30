"""A rainy street seen from an upstairs window: one umbrella is one person, its panels are the shares of a whole.

``brolly`` is an umbrella from above, its cloth pulled in between the ribs and darker on the side away from the light.
``crowd`` puts out as many as there are people, ``canopy`` divides one large umbrella exactly by the numbers, ``gauges``
fill glass tubes as high as the rain that fell. Wet stones, puddles, ripples and people without an umbrella make the
street. Everything is a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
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

MIST, PALE, INK, RED, STONE, STONE_DARK, JOINT = "#E3E9E8", "#F2F5F3", "#22313B", "#B5361F", "#4C5B64", "#3D4A53", "#36424A"
STONES = ("#51606A", "#4C5B64", "#475660", "#56656E")
DAY_STONES, DAY_JOINT = ("#D5D9D3", "#CDD2CC", "#DADED8", "#D1D6D0"), "#BCC3BD"
POOL, POOL_LIGHT, POOL_DARK, WHITE, SHADOW = "#A9BDC4", "#C9D7DA", "#7F98A2", "#FFFFFF", "#26323A"
YELLOW, CREAM, NAVY, TEAL, OCHRE, CORAL, ASH, WINE = "#F7CF3C", "#F1E8D2", "#24405C", "#2F7C7A", "#D9A03A", "#D3563C", "#A9B7BD", "#7C2F3E"
CLOTH = ((NAVY,), (CORAL, CREAM), (TEAL,), (OCHRE,), (WINE,), (TEAL, CREAM), (NAVY, CREAM), (CORAL,))
WATER, WATER_DARK, GLASS = "#6FA3B5", "#4C8093", "#F2F7F7"
DARK = "#0D1A26"
PAGE: Box = (0, 0, 1280, 720)


class UmbrellaError(ValueError):
    """The street cannot be drawn like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 24) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- the street


def stones(paper: Print, box: Box = PAGE, *, wide: float = 104, high: float = 54, colors: Sequence[str] = STONES, joint: str = JOINT, seed: int = 9) -> None:
    """Paving in running bond."""
    q, tones = random.Random(seed), {}
    x, y, w, h = box
    paper.rect(x, y, w, h, joint)
    for j in range(math.ceil(h / high) + 1):
        for i in range(-1, math.ceil(w / wide) + 1):
            left, top = x + i * wide + (wide / 2 if j % 2 else 0), y + j * high
            tones.setdefault(q.choice(colors), []).append(_rect(left + 1.5, top + 1.5, wide - 3, high - 3))
    for color, slabs in tones.items():
        crop(paper, slabs, color, box)


def _inside(x: float, y: float, keep: Box | None, room: float = 0) -> bool:
    return keep is not None and keep[0] - room < x < keep[0] + keep[2] + room and keep[1] - room < y < keep[1] + keep[3] + room


def ripples(paper: Print, count: int, box: Box, color: str, *, seed: int = 4, least: float = 5, most: float = 15, keep: Box | None = None) -> None:
    """Rings where drops have just hit the ground; none inside ``keep``, where the words are."""
    q = random.Random(seed)
    for _ in range(count):
        r = q.uniform(least, most)
        x, y = q.uniform(box[0] + r + 2, box[0] + box[2] - r - 2), q.uniform(box[1] + r + 2, box[1] + box[3] - r - 2)
        if not _inside(x, y, keep, r):
            ring(paper, x, y, r, r * 0.9, color, 1.4)


def ring(paper: Print, x: float, y: float, a: float, b: float, color: str, wide: float = 2) -> None:
    line = _oval(x, y, a, b, sides=max(16, round(a / 2.5)))
    paper.fill(_ribbon([*line, line[0]], lambda u: wide), color)


def rain(paper: Print, count: int, box: Box, color: str, *, seed: int = 2, long: float = 46, keep: Box | None = None) -> None:
    """Falling drops, all slanting one way; none across ``keep``."""
    q = random.Random(seed)
    for _ in range(count):
        x, y = q.uniform(box[0] + long * 0.3, box[0] + box[2]), q.uniform(box[1], box[1] + box[3] - long)
        if not _inside(x, y + long / 2, keep, long / 2):
            paper.fill([(x, y), (x + 1.6, y), (x - long * 0.26, y + long), (x - long * 0.28, y + long)], color)


def puddle(paper: Print, x: float, y: float, a: float, b: float, *, color: str = POOL, light: str = POOL_LIGHT, seed: int = 3) -> None:
    """Standing water with a piece of sky in it."""
    q = random.Random(seed)
    edge = [(x + a * q.uniform(0.80, 1.0) * cos(2 * PI * i / 9), y + b * q.uniform(0.80, 1.0) * sin(2 * PI * i / 9)) for i in range(9)]
    paper.fill(curve(edge, 8), color)
    paper.fill(curve([(x - a * 0.62, y - b * 0.28), (x - a * 0.10, y - b * 0.62), (x + a * 0.46, y - b * 0.44), (x + a * 0.20, y - b * 0.16), (x - a * 0.36, y - b * 0.06)], 8), light)


# ---------------------------------------------------------------- umbrellas from above


def _rim(x: float, y: float, r: float, u: float, v: float, steps: int = 8) -> list[Point]:
    """The hem between two ribs, pulled in towards the middle."""
    return [(x + r * (1 - 0.075 * sin(PI * j / steps)) * cos(u + (v - u) * j / steps), y + r * (1 - 0.075 * sin(PI * j / steps)) * sin(u + (v - u) * j / steps)) for j in range(steps + 1)]


def lit(color: str, angle: float, steps: int = 0) -> str:
    """The cloth of a panel facing ``angle``: the light comes from the upper left. ``steps`` rounds it to a few tones."""
    away = cos(angle - 0.75)
    away = round(away * steps) / steps if steps else away
    return mix(color, DARK, 0.26 * away) if away > 0 else mix(color, WHITE, -0.16 * away)


def brolly(paper: Print, x: float, y: float, r: float, colors: Sequence[str] = (YELLOW,), *, turn: float = 0.2, panels: int = 8, shadow: str | None = SHADOW, feet: bool = True) -> None:
    """An open umbrella from above; every panel ends exactly ``r`` from the middle at its two ribs."""
    ribs = [turn + 2 * PI * i / panels for i in range(panels)]
    if shadow:
        paper.fill([(u + r * 0.18, v + r * 0.24) for a in ribs for u, v in _rim(x, y, r, a, a + 2 * PI / panels, 4)[:-1]], shadow)
    if feet and r >= 20:
        k = r / 96
        for u, v in ((-13, 0), (12, 13)):
            paper.fill(_oval(x + r * 0.02 + u * k, y + r * 0.98 + v * k, 8 * k, 17 * k, sides=14), "#151D24")
    small = 4 if r < 40 else 8
    for i, a in enumerate(ribs):
        paper.fill([(x, y), *_rim(x, y, r, a, a + 2 * PI / panels, small)], lit(colors[i % len(colors)], a + PI / panels, 2 if r < 40 else 0))
    if r >= 40:
        for i, a in enumerate(ribs):
            paper.fill(_ribbon([(x, y), (x + r * cos(a), y + r * sin(a))], lambda u: 1.5), mix(colors[i % len(colors)], DARK, 0.42))
        for a in ribs:
            paper.fill(_oval(x + r * 1.012 * cos(a), y + r * 1.012 * sin(a), 2.6, sides=8), PALE)
    paper.fill(_oval(x, y, max(1.8, min(6.5, r * 0.06)), sides=12), PALE)


def walker(paper: Print, x: float, y: float, size: float = 1.0, *, coat: str = NAVY, hair: str = "#2B211C", turn: float = 0.0, shadow: str = "#A9B0AA") -> None:
    """Somebody without an umbrella, from above, walking down the page."""
    c, s = cos(turn) * size, sin(turn) * size
    put = lambda shape, color: paper.fill([(x + u * c - v * s, y + u * s + v * c) for u, v in shape], color)  # noqa: E731
    paper.fill([(u + 9 * size, v + 12 * size) for u, v in _oval(x, y, 27 * size, 16 * size, turn)], shadow)
    put(_oval(-9, 14, 6, 12, sides=14), "#151D24")
    put(_oval(10, -10, 6, 12, sides=14), "#151D24")
    put(_oval(0, 0, 27, 13.5), coat)
    put(_oval(-22, 6, 6, 9, sides=14), mix(coat, DARK, 0.25))
    put(_oval(22, -3, 6, 9, sides=14), mix(coat, DARK, 0.25))
    put(_oval(0, 1, 11.5, 12.5), hair)


# ---------------------------------------------------------------- umbrellas from the side


def upright(paper: Print, x: float, y: float, size: float = 1.0, colors: Sequence[str] = (YELLOW,), *, handle: str = "#7A4A2C") -> None:
    """An open umbrella from the side, about 260 wide; the end of its handle is at (x, y)."""
    put = lambda shape, color: paper.fill([(x + u * size, y + v * size) for u, v in shape], color)  # noqa: E731
    put(_rect(-3.5, -196, 7, 180), handle)
    put(_ribbon(curve([(0, -20), (1, -2), (13, 5), (24, -3), (25, -14)], 6, False), lambda u: 7.5), handle)
    put(_rect(-2.5, -252, 5, 22), INK)
    edges = (-130, -78, 0, 78, 130)
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        mid = (a + b) / 2
        put([(0, -238), *curve([(0, -238), (a * 0.62, -214), (a, -140)], 6, False), *curve([(a, -140), (mid, -154), (b, -140)], 6, False), *curve([(b, -140), (b * 0.62, -214), (0, -238)], 6, False)], mix(colors[i % len(colors)], DARK, (0, 0.05, 0.14, 0.24)[i]) if i else mix(colors[0], WHITE, 0.16))


def folded(paper: Print, x: float, y: float, long: float = 240, color: str = YELLOW, *, turn: float = 0.0, handle: str = "#7A4A2C") -> None:
    """An umbrella rolled up, its tip at (x, y) and its handle above it."""
    k, c, s = long / 240, cos(turn), sin(turn)
    put = lambda shape, tone: paper.fill([(x + (u * c - v * s) * k, y + (u * s + v * c) * k) for u, v in shape], tone)  # noqa: E731
    put(_ribbon(curve([(0, -170), (0, -222), (10, -238), (24, -232), (25, -218)], 6, False), lambda u: 7), handle)
    put([(-2, -18), (2, -18), (1.4, 0), (-1.4, 0)], INK)
    put([(-4, -12), (-17, -60), (-19, -150), (-8, -178), (8, -178), (19, -150), (17, -60), (4, -12)], color)
    put([(4, -12), (17, -60), (19, -150), (8, -178), (3, -178), (7, -120)], mix(color, DARK, 0.22))
    put([(-5, -14), (-10, -70), (-9, -150), (-5, -176), (-2, -176), (-5, -140), (-5, -70), (-2, -14)], mix(color, DARK, 0.12))
    put([(-19, -112), (19, -120), (19, -112), (-19, -104)], mix(color, DARK, 0.34))


# ---------------------------------------------------------------- the numbers


def places(count: int, box: Box, *, seed: int = 5) -> tuple[list[Point], float]:
    """Loose places for ``count`` umbrellas that do not touch, from the top row down; their middles and their radius."""
    x, y, w, h = box
    if not 1 <= count <= 120:
        raise UmbrellaError("伞最多 120 把，再多就数不清了")
    rows = min(range(1, 13), key=lambda r: abs(math.log((w / (math.ceil(count / r) + 0.5)) / (h / r))) + (0.0 if count % r == 0 else 0.12))
    across = math.ceil(count / rows)
    step, deep = w / (across + (0.5 if rows > 1 else 0)), h / rows
    r = min(step * 0.42, deep * 0.41)
    if r < 11:
        raise UmbrellaError("地方太小，一把伞看不清；放大一些，或者少放几把")
    r, q, out = min(r, 96.0), random.Random(seed), []
    slack_x, slack_y = max(0.0, step / 2 - r * 1.04), max(0.0, deep / 2 - r * 1.08)
    for i in range(count):
        row, col = divmod(i, across)
        out.append((x + step * (col + 0.5 + (0.5 if row % 2 else 0)) + q.uniform(-slack_x, slack_x), y + deep * (row + 0.46) + q.uniform(-slack_y, slack_y)))
    return out, r


def crowd(paper: Print, count: int, done: int, box: Box, *, ground: str = MIST, plain: str = "#C3CDCF") -> list[Point]:
    """One umbrella is one person: the first ``done`` in colour, the rest pale and shut to the rain only by their ribs."""
    if not 0 <= done <= count:
        raise UmbrellaError("有颜色的伞不能比总数多")
    spots, r = places(count, box)
    q, shade, tones = random.Random(7), mix(ground, SHADOW, 0.30), {}
    for i, (x, y) in enumerate(spots):
        cloth = CLOTH[(i * 5 + i // 7) % len(CLOTH)] if i < done else (plain,)
        one = Print()
        brolly(one, x, y, r, cloth, turn=q.uniform(0, PI / 4), shadow=shade if i < done else None, feet=False)
        for color, shapes in one.layers:
            tones.setdefault(color, []).extend(shapes)
    pin = tones.pop(PALE)  # umbrellas never touch, so one colour can go down for all of them at once: shadows, cloth, pins
    for color, shapes in [*((c, s) for c, s in tones.items() if c == shade), *((c, s) for c, s in tones.items() if c != shade), (PALE, pin)]:
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def canopy(paper: Print, values: Sequence[float], x: float, y: float, r: float, *, focus: int | None = None, shadow: str = "#BDC7C8", colors: Sequence[str] = (NAVY, TEAL, OCHRE, WINE, "#54717E", "#8C6A3A")) -> list[tuple[Point, float]]:
    """One umbrella divided exactly by the numbers, clockwise from the top. Returns a point on every share and its angle."""
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise UmbrellaError("伞面要分成 2–6 份，数都要大于 0")
    if min(values) < sum(values) * 0.04:
        raise UmbrellaError("最小的一份不到百分之四，伞面上看不见；把小的合并")
    if r < 90:
        raise UmbrellaError("伞太小，分不清；半径至少 90")
    turn, plan = -PI / 2, []
    for i, v in enumerate(values, 1):  # every share gets ribs of its own, never more than an eighth of a turn apart
        a, b = turn, turn + 2 * PI * v / sum(values)
        count = max(1, math.ceil((b - a) / (PI / 4) - 1e-9))
        color = CORAL if i == focus else colors[(i - 1) % len(colors)]
        plan.append((a, b, count, color))
        turn = b
    hem = [p for a, b, count, _ in plan for k in range(count) for p in _rim(x, y, r, a + (b - a) * k / count, a + (b - a) * (k + 1) / count)[:-1]]
    paper.fill([(u + r * 0.09, v + r * 0.12) for u, v in hem], shadow)
    for a, b, count, color in plan:
        for k in range(count):
            u, v = a + (b - a) * k / count, a + (b - a) * (k + 1) / count
            paper.fill([(x, y), *_rim(x, y, r, u, v)], mix(color, lit(color, (u + v) / 2), 0.7))
    for a, b, count, color in plan:
        for k in range(count):
            u = a + (b - a) * k / count
            paper.fill(_ribbon([(x, y), (x + r * cos(u), y + r * sin(u))], lambda _, k=k: 5.0 if k == 0 else 1.6), PALE if k == 0 else mix(color, DARK, 0.4))
            paper.fill(_oval(x + r * 1.01 * cos(u), y + r * 1.01 * sin(u), 4, sides=12), INK)
    paper.fill(_oval(x, y, r * 0.05, sides=20), INK)
    return [((x + r * 0.62 * cos((a + b) / 2), y + r * 0.62 * sin((a + b) / 2)), (a + b) / 2) for a, b, _, _ in plan]


def gauges(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, water: str = WATER) -> list[tuple[float, float]]:
    """Rain gauges side by side, each filled exactly as high as its number; returns the middle and the water level of each."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise UmbrellaError("雨量筒要 2–7 个，数都要大于 0")
    if min(values) < max(values) * 0.05:
        raise UmbrellaError("最低的不到最高的百分之五，看不见水；换一种画法")
    x, y, w, h = box
    step = w / len(values)
    half = min(step * 0.27, 62.0)
    if step < 76 or h < 160:
        raise UmbrellaError("地方太小；一个雨量筒至少 76 宽，整张图至少 160 高")
    foot, brim = y + h - 16, y + 26
    room, out = (foot - 6 - brim) * 0.94, []
    for i, v in enumerate(values, 1):
        mid, level = x + step * (i - 0.5), foot - 6 - room * v / max(values)
        tone = CORAL if i == focus else water
        paper.fill([(mid - half * 1.35, y), (mid + half * 1.35, y), (mid + half, brim), (mid - half, brim)], "#B9C6C9")
        paper.rect(mid - half, brim, half * 2, foot - brim, "#B9C6C9")
        paper.rect(mid - half + 5, brim - 4, half * 2 - 10, foot - 2 - brim, GLASS)
        paper.rect(mid - half + 5, level, half * 2 - 10, foot - 6 - level, tone)
        paper.rect(mid - half + 5, level, half * 2 - 10, 4, mix(tone, WHITE, 0.45))
        paper.rect(mid + half * 0.42, brim + 6, half * 0.20, foot - brim - 16, mix(GLASS, tone, 0.18) if level > brim + 6 else tone)
        paper.rect(mid + half * 0.42, max(brim + 6, level + 4), half * 0.20, foot - 10 - max(brim + 6, level + 4), mix(tone, WHITE, 0.24))
        for k in range(1, 10):
            at = foot - 6 - room * k / 10
            paper.rect(mid - half + 5, at, half * (0.50 if k == 5 else 0.30), 2, mix(tone, DARK, 0.45) if at > level + 4 else "#8FA2A8")
        paper.rect(mid - half * 1.25, foot, half * 2.5, 16, INK)
        out.append((mid, level))
    return out
