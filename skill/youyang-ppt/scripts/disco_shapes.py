"""A mirror ball and its lights, used for parties, prizes and for saying thank you to everybody.

``ball`` hangs a ball of little mirrors, ``hundred`` one with exactly a hundred in front, ``beam`` throws light. ``columns`` compares
numbers by how high the lights climb, ``balls`` counts, and ``lamps`` lights one lamp after the other.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

NIGHT, DARK, WHITE, PINK, CYAN, YELLOW = "#2B0F54", "#160730", "#FFF6FF", "#FF4FA3", "#3FE0F0", "#FFD84A"
ORANGE, VIOLET, LILAC, DIM, DIM_LIGHT = "#FF8A3D", "#8C5BFF", "#C9B6E8", "#4A2A85", "#6A47AC"
LIGHTS = (PINK, CYAN, YELLOW, ORANGE, VIOLET)
ROWS = (5, 8, 11, 13, 13, 13, 13, 11, 8, 5)  # a hundred mirrors


class PartyError(ValueError):
    """The lights cannot be hung like this; the message says what to change."""


def mix(a: str, b: str, k: float) -> str:
    """``k`` of the way from one colour to the other."""
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(u + (v - u) * k):02X}" for u, v in zip(p, q))


def beam(paper, x: float, y: float, turn: float, spread: float, long: float, color: str, strong: float = .34) -> None:
    """Light from (x, y), ``turn`` and ``spread`` in degrees, 0 to the right and 90 down."""
    at = lambda g: (x + long * math.cos(math.radians(g)), y + long * math.sin(math.radians(g)))  # noqa: E731
    put(paper, poly([(x, y), at(turn - spread), at(turn + spread)]), mix(NIGHT, color, strong))


def spark(x: float, y: float, r: float) -> Shape:
    points = ((0, -1), (.07, -.07), (.62, 0), (.07, .07), (0, 1), (-.07, .07), (-.62, 0), (-.07, -.07))
    return poly([(x + u * r, y + v * r) for u, v in points])


def confetti(paper, box: Box = (0, 0, 1280, 720), count: int = 40, seed: int = 12, keep: Sequence[Box] = ()) -> None:
    """Spots of light on the walls, none of them inside the boxes in ``keep``."""
    q, (x, y, w, h), spots = random.Random(seed), box, {}
    for _ in range(count):
        a, b, r, c, g = q.uniform(x + 22, x + w - 22), q.uniform(y + 22, y + h - 22), q.choice((8, 11, 15, 20)), q.choice(LIGHTS), q.uniform(-30, 30)
        if not any(u - r < a < u + p + r and v - r < b < v + s + r for u, v, p, s in keep):
            spots.setdefault(c, []).append(oval(a, b, r, r * .72, sides=20, turn=math.radians(g)))
    for color, shapes in spots.items():
        put(paper, join(shapes), mix(NIGHT, color, .75))


def _hang(paper, x: float, y: float, r: float, top: float) -> None:
    put(paper, rect(x - r * .02, top, r * .04, max(1, y - r - top)), WHITE)
    put(paper, rect(x - r * .1, y - r * 1.1, r * .2, r * .13, r * .02), LILAC)


def ball(paper, x: float, y: float, r: float, *, rows: int = 17, on: bool = True, seed: int = 12, top: float | None = None, colors: Sequence[str] = LIGHTS) -> None:
    """A ball ``r`` round of little square mirrors; they catch the light, or hang in the dark. Given ``top``, it hangs from there."""
    q, sorted_ = random.Random(seed), {}
    if top is not None:
        _hang(paper, x, y, r, top)
    put(paper, oval(x, y, r * 1.016, sides=80), DARK)
    for i in range(rows):
        p0, p1 = -math.pi / 2 + math.pi * i / rows, -math.pi / 2 + math.pi * (i + 1) / rows
        mid = (p0 + p1) / 2
        n, h = max(4, round(2 * rows * math.cos(mid))), (p1 - p0) * .07
        for j in range(n):
            a = -math.pi + 2 * math.pi * (j + .5 * (i % 2)) / n
            b = a + 2 * math.pi / n
            m = (a + b) / 2
            light, chance, jitter = -.5 * math.cos(mid) * math.sin(m) - .62 * math.sin(mid) + .6 * math.cos(mid) * math.cos(m), q.random(), q.uniform(-.1, .18)
            pick = q.choice(colors)
            if math.cos(m) < .02:
                continue
            e = (b - a) * .07
            at = lambda l, p: (x + r * math.cos(p) * math.sin(max(-math.pi / 2, min(math.pi / 2, l))), y + r * math.sin(p))  # noqa: E731
            shape = [at(a + e, p0 + h), at(b - e, p0 + h), at(b - e, p1 - h), at(a + e, p1 - h)]
            tone = round(max(0, min(1, light * .9 + jitter)) * 6) / 6
            if not on:
                color = mix("#2A1452", DIM_LIGHT, tone * .8)
            elif chance < .07 + .16 * max(0, light):
                color = WHITE
            elif chance < .42:
                color = mix(pick, "#1A0838", round(max(0, .45 - light * .6) * 4) / 4 * .9)
            else:
                color = mix("#3A1B73", "#CDB8F5", tone)
            sorted_.setdefault(color, []).append(poly(shape))
    for color, shapes in sorted_.items():
        put(paper, join(shapes), color)


def hundred(paper, x: float, y: float, r: float, parts: Sequence[tuple[int, str]], *, top: float | None = None) -> None:
    """A ball with exactly a hundred mirrors in front, lit row after row in the colours of ``parts``; the rest stays dark."""
    if sum(n for n, _ in parts) > 100 or any(n < 0 for n, _ in parts):
        raise PartyError("正面一共一百块镜片，亮的不能比一百多")
    if top is not None:
        _hang(paper, x, y, r, top)
    put(paper, oval(x, y, r * 1.02, sides=80), DARK)
    shapes = []
    for i, n in enumerate(ROWS):
        p0, p1 = -math.pi / 2 + math.pi * i / 10 + .014, -math.pi / 2 + math.pi * (i + 1) / 10 - .014
        u = lambda q, n=n: .5 * math.sin((q / n - .5) * math.pi) + .5 * (2 * q / n - 1)  # noqa: E731
        for j in range(n):
            left = [(x + r * math.cos(p0 + (p1 - p0) * t / 3) * u(j + .05), y + r * math.sin(p0 + (p1 - p0) * t / 3)) for t in range(4)]
            right = [(x + r * math.cos(p0 + (p1 - p0) * t / 3) * u(j + .95), y + r * math.sin(p0 + (p1 - p0) * t / 3)) for t in range(3, -1, -1)]
            shapes.append(poly([*left, *right]))
    k = 0
    for n, color in [*parts, (100 - sum(n for n, _ in parts), DIM)]:
        if n:
            put(paper, join(shapes[k:k + n]), color)
        k += n


def floor(paper, y: float, horizon: float, *, x: float = 640, lanes: int = 12, rows: int = 5, seed: int = 4, lit: float = .4) -> None:
    """A dance floor of lit squares that runs away to the back, from ``y`` at the front to ``horizon``."""
    q, sorted_ = random.Random(seed), {}
    depth = [1 / (1 + i * .42) for i in range(rows + 1)]
    low = depth[-1]
    line = [horizon + (y - horizon) * (d - low) / (1 - low) for d in depth]
    for i in range(rows):
        for j in range(-lanes // 2, lanes // 2):
            at = lambda c, d: x + c * 190 * d  # noqa: E731
            g, c = .05, q.choice(LIGHTS) if q.random() < lit else q.choice((DIM, "#3A1E70"))
            shape = poly([(at(j + g, depth[i]), line[i] - 3), (at(j + 1 - g, depth[i]), line[i] - 3), (at(j + 1 - g, depth[i + 1]), line[i + 1] + 1), (at(j + g, depth[i + 1]), line[i + 1] + 1)]) & rect(0, 0, 1280, 720)
            sorted_.setdefault(c, []).append(shape)
    for color, shapes in sorted_.items():
        put(paper, join(shapes), color)


def lamp(paper, x: float, y: float, k: float, turn: float = 0, color: str = YELLOW, *, on: bool = True) -> Point:
    """A stage lamp hanging from (x, y), looking down without a turn. Returns the middle of its glass."""
    a = math.radians(turn)
    f = lambda s: Shape(s.path.transform(k * math.cos(a), k * math.sin(a), -k * math.sin(a), k * math.cos(a), x, y + 34 * k))  # noqa: E731
    put(paper, rect(x - 4 * k, y, 8 * k, 30 * k), LILAC if on else DIM_LIGHT)
    put(paper, f(blob([(-22, -14), (0, -24), (22, -14), (26, 20), (38, 58), (-38, 58), (-26, 20)], 5)), LILAC if on else DIM)
    put(paper, f(rect(-40, 52, 80, 12, 5)), WHITE if on else DIM_LIGHT)
    put(paper, f(oval(0, 64, 32, 9, sides=24)), color if on else DARK)
    return x - 64 * k * math.sin(a), y + 34 * k + 64 * k * math.cos(a)


def columns(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Lights that climb for each number, exactly as high as the number is large; those that matter are yellow. Returns the middle of
    each and its upper edge."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PartyError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 8
    wide, tall = min(step * .68, 168), h - 8
    n = 4 if wide > 90 else 3
    size = wide / n
    if size < 11 or tall * min(values) / most < 8:
        raise PartyError("灯柱太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, others = [], [], (PINK, CYAN, VIOLET, ORANGE)
    for i, v in enumerate(values, 1):
        sheet, mid, top, q = Print(), x + step * (i - .5), foot - tall * v / most, random.Random(i)
        main = YELLOW if i == focus else others[(i - 1) % 4]
        put(sheet, rect(mid - wide / 2 - 4, top, wide + 8, foot - top), DARK)
        cells: dict[str, list[Shape]] = {}
        for r in range(math.ceil((foot - top) / size)):
            for c in range(n):
                up = max(top + 3, foot - (r + 1) * size + 1.5)
                low = foot - r * size - 1.5
                if low - up > 1:
                    cells.setdefault(q.choice((main, main, mix(main, "#FFFFFF", .55), mix(main, NIGHT, .3))), []).append(rect(mid - wide / 2 + c * size + 1.5, up, size - 3, low - up))
        for color in sorted(cells):
            put(sheet, join(cells[color]), color)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 8), LILAC)
    return out


def small(paper, x: float, y: float, r: float, color: str = YELLOW, *, on: bool = True) -> None:
    """A little ball: one colour in three strengths, or dark."""
    put(paper, oval(x, y, r, sides=28), DARK if on else DIM_LIGHT)
    rows = [(-.9, -.56), (-.5, -.04), (.04, .5), (.56, .9)]
    parts: dict[str, list[Shape]] = {}
    round_ = oval(x, y, r * .93, sides=28)
    for i, (a, b) in enumerate(rows):
        for j, (c, d) in enumerate(((-.95, -.46), (-.4, .4), (.46, .95))):
            tone = (color, mix(color, "#FFFFFF", .6), mix(color, NIGHT, .35))[(i + j) % 3 if (i, j) != (1, 0) else 1] if on else DIM
            parts.setdefault(tone, []).append(rect(x + c * r, y + a * r, (d - c) * r, (b - a) * r) & round_)
    for tone, shapes in parts.items():
        put(paper, join(shapes), tone)


def balls(paper, count: int, lit: int, box: Box, *, across: int | None = None, colors: Sequence[str] = LIGHTS) -> list[Point]:
    """``count`` little balls in rows; the first ``lit`` catch the light. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PartyError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.0, 190, across)
    if wide < 22:
        raise PartyError("小球太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * .42, colors[i % len(colors)], on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def lamps(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One lamp on a bar for every step, lit as far as ``focus``, which is yellow and has a ball in its light. Returns the middle of each
    and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PartyError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PartyError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(1.3, step / 150, h / 260)
    if k < .34:
        raise PartyError("地方太小，看不清灯；把 box 放大")
    foot, bar, sheets, out = y + h, y + 12 * k, [], []
    for i in range(1, count + 1):
        sheet, mid, on = Print(), x + step * (i - .5), i <= now
        color = YELLOW if i == now else (PINK, CYAN, VIOLET, ORANGE, PINK, CYAN)[i - 1]
        glass = bar + 98 * k
        half = min(step * .44, 92 * k)
        pool = h * .05
        if on:
            put(sheet, poly([(mid - 28 * k, glass), (mid + 28 * k, glass), (mid + half, foot - pool), (mid - half, foot - pool)]) | oval(mid, foot - pool, half, pool, sides=36), mix(NIGHT, color, .55 if i == now else .36))
            put(sheet, oval(mid, foot - pool, half * .82, pool * .66, sides=32), mix(NIGHT, color, .8 if i == now else .55))
        else:
            put(sheet, oval(mid, foot - pool, half * .82, pool * .66, sides=32), "#3A1E70")
        if i == now:
            r = min(half * .5, (foot - glass) * .26)
            small(sheet, mid, glass + (foot - glass) * .55, r, PINK)
        lamp(sheet, mid, bar, k, 0, color, on=on)
        sheets.append(sheet)
        out.append((mid, foot))
    put(paper, rect(x, y, w, 12 * k, 4), LILAC)
    side_by_side(paper, sheets)
    return out


__all__ = ["CYAN", "DARK", "DIM", "DIM_LIGHT", "LIGHTS", "LILAC", "NIGHT", "ORANGE", "PINK", "PartyError", "Print", "ROWS", "VIOLET", "WHITE", "YELLOW", "ball", "balls", "beam", "blob", "columns", "confetti", "floor", "hundred", "join", "lamp", "lamps", "mix", "oval", "poly", "put", "rect", "side_by_side", "small", "spark", "stroke"]
