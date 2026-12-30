"""A split-flap board in a station: a lit strip is exactly as long as its number, one flap is one, one row is one departure.

``flaps`` lays one flap behind every character of a line, so the words stay a single editable text; ``flap`` is one wide flap
behind a whole field; ``seams`` draws the cut across them once the words are in place. ``strips`` compares numbers, ``wall``
counts, ``table`` lists departures. A clock, a train, a platform edge and one flap caught halfway make the rest. Everything is
a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

HALL, BOARD, TOP, LOW, GAP, EDGE = "#17191B", "#1F2224", "#2F3437", "#25292B", "#0B0C0D", "#3A3F43"
CREAM, YELLOW, SUN, RED, GREEN, DIM = "#F4ECDA", "#F5B82E", "#F2B21F", "#E0523A", "#5FA777", "#4A5054"
PAGE: Box = (0, 0, 1280, 720)


class FlapError(ValueError):
    """The board cannot show this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _turn(shape: Sequence[Point], x: float, y: float, a: float) -> list[Point]:
    return [(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)) for u, v in shape]


# ---------------------------------------------------------------- flaps


def flap(paper: Print, x: float, y: float, w: float, h: float, *, tone: str | None = None, low: str | None = None) -> Box:
    """One flap: the upper leaf a little lighter than the lower one, a hinge at either side, a dark lip below."""
    top = tone or TOP
    low = low or (mix(tone, GAP, 0.14) if tone else LOW)
    paper.rect(x, y + max(1.5, h * 0.03), w, h, GAP)
    paper.rect(x, y, w, h / 2, top)
    paper.rect(x, y + h / 2, w, h / 2, low)
    pin = min(4.0, w * 0.04)
    for u in (x, x + w - pin):
        paper.rect(u, y + h * 0.43, pin, h * 0.14, GAP)
    return x, y, w, h


def flaps(paper: Print, x: float, y: float, size: float, count: int, *, tone: str | None = None) -> tuple[list[Box], float]:
    """A flap behind each of ``count`` full-width characters set at ``size`` from ``x``; returns the flaps and the baseline."""
    if not 1 <= count <= 12:
        raise FlapError("一行最多 12 个字，再长就换行")
    high, gap = size * 1.34, max(2.0, size * 0.045)
    return [flap(paper, x + size * i + gap / 2, y, size - gap, high, tone=tone) for i in range(count)], y + high / 2 + size * 0.36


def seams(paper: Print, boxes: Sequence[Box], color: str = GAP) -> None:
    """The cut between the two leaves, drawn over the words."""
    for x, y, w, h in boxes:
        thick = max(1.2, min(3.4, h * 0.014))
        paper.rect(x, y + h / 2 - thick / 2, w, thick, color)


def falling(paper: Print, x: float, y: float, w: float, h: float, *, was: str = CREAM, now: str = YELLOW) -> None:
    """One flap caught halfway: above, the new sign already shows; the old leaf is still coming down."""
    r, cx, cy = min(w, h) * 0.41, x + w / 2, y + h / 2
    flap(paper, x, y, w, h)
    half = lambda a, b, k=1.0: [(cx + r * k * cos(a + (b - a) * i / 30), cy + r * sin(a + (b - a) * i / 30)) for i in range(31)]  # noqa: E731
    paper.fill(half(PI, 2 * PI), now)
    paper.fill(half(0, PI), was)
    leaf = h * 0.15  # the leaf in the air: wider towards the viewer
    spread = w * 0.055
    paper.fill([(x, cy), (x + w, cy), (x + w + spread, cy + leaf), (x - spread, cy + leaf)], mix(TOP, "#FFFFFF", 0.12))
    paper.fill([(cx + r * (1 + 0.05 * sin(t)) * cos(t), cy + leaf * (r / (h / 2)) * sin(t)) for t in (PI * i / 30 for i in range(31))], now)
    paper.fill([(x - spread, cy + leaf), (x + w + spread, cy + leaf), (x + w + spread, cy + leaf + 7), (x - spread, cy + leaf + 7)], GAP)
    paper.rect(x, cy - 2, w, 4, GAP)


# ---------------------------------------------------------------- the station


def frame(paper: Print, box: Box = (28, 28, 1224, 664)) -> None:
    x, y, w, h = box
    paper.rect(x, y, w, h, BOARD)
    paper.rect(x, y, w, 6, EDGE)


def clock(paper: Print, x: float, y: float, r: float, hour: float, minute: float) -> None:
    """A station clock at the given time."""
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise FlapError("时间写错了：小时 0–23，分钟 0–59")
    paper.fill(_oval(x, y + r * 0.06, r, sides=80), GAP)
    paper.fill(_oval(x, y, r, sides=80), CREAM)
    paper.fill(_oval(x, y, r * 0.90, sides=80), "#FBF6EA")
    for i in range(12):
        long, wide = (0.20, 0.075) if i % 3 == 0 else (0.12, 0.038)
        paper.fill(_turn(_rect((0.85 - long) * r, -wide * r / 2, long * r, wide * r), x, y, 2 * PI * i / 12), HALL)
    hand = lambda share, reach, wide, color: paper.fill(_turn(_rect(-0.16 * r, -wide * r / 2, (reach + 0.16) * r, wide * r), x, y, share * 2 * PI - PI / 2), color)  # noqa: E731
    hand((hour % 12 + minute / 60) / 12, 0.46, 0.10, HALL)
    hand(minute / 60, 0.76, 0.076, HALL)
    hand(0.60, 0.66, 0.030, RED)
    paper.fill(_oval(x, y, r * 0.075, sides=24), RED)


def platform(paper: Print, top: float, *, ground: str = HALL, line: str = YELLOW) -> None:
    """The edge of the platform: a dark floor, the yellow line and its rows of studs."""
    paper.rect(0, top, 1280, 720 - top, ground)
    paper.rect(0, top, 1280, 7, mix(ground, "#FFFFFF", 0.14))
    paper.rect(0, top + 30, 1280, 26, line)
    for i in range(64):
        paper.fill(_oval(10 + i * 20, top + 43, 4.4, sides=12), mix(line, GAP, 0.30))


def train(paper: Print, x: float, y: float, k: float = 1.0, *, body: str = CREAM, stripe: str = RED, box: Box = PAGE) -> None:
    """A fast train leaving to the left, its nose at x and its wheels on y, about 190 high at size 1; it runs on out of the page."""
    put = lambda shape, color: crop(paper, [[(x + u * k, y + v * k) for u, v in shape]], color, box)  # noqa: E731
    end = (1400 - x) / k
    put(_rect(40, -20, end, 14), GAP)
    for u in (150, 214, 520, 584, 700, 764, 1070, 1134):
        put(_oval(u, -14, 17, sides=24), "#3A3F43")
        put(_oval(u, -14, 8, sides=18), "#8B8F90")
    nose = curve([(0, -40), (26, -74), (90, -118), (170, -158), (250, -178), (330, -184)], 10, False)
    put([*nose, (end, -184), (end, -26), (26, -26), (4, -32)], body)
    put([(end, -26), (26, -26), (4, -32), (0, -40), (6, -50), (end, -50)], mix(body, HALL, 0.20))
    put([(14, -62), (end, -62), (end, -50), (6, -50)], stripe)
    put([(116, -132), (176, -160), (236, -166), (222, -130), (150, -118)], HALL)
    put([(128, -134), (178, -157), (194, -158), (160, -124), (150, -122)], "#4F5A60")
    u = 300.0
    while u < end:
        put(_rect(u, -148, 58, 48), HALL)
        put([(u + 8, -148), (u + 24, -148), (u + 6, -100), (u, -100), (u, -126)], "#4F5A60")
        u += 82
        if int((u - 300) / 82) % 5 == 0:
            put(_rect(u - 4, -170, 3, 144), mix(body, HALL, 0.34))
            u += 22
    paper.rect(0, y - 3 * k, 1280, 7 * k, "#55595B")


# ---------------------------------------------------------------- the numbers


def strips(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, segments: int = 18) -> list[Point]:
    """A row of flaps for every number, lit exactly that far; returns the end of each lit part, at the middle of its row."""
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise FlapError("要 2–6 行，数都要大于 0")
    x, y, w, h = box
    row = h / len(values)
    high = min(row * 0.62, 76.0)
    if high < 24 or w < 240:
        raise FlapError("地方太小，翻牌看不清；放大一些，或者少放几行")
    if min(values) / max(values) * w < 10:
        raise FlapError("最小的一行太短，看不出来；换一种画法")
    out, cell = [], w / segments
    for i, v in enumerate(values, 1):
        top, far = y + row * (i - 0.5) - high / 2, x + w * v / max(values)
        lit = YELLOW if i == focus else "#CFC5AF"
        for n in range(segments):
            left, right = x + cell * n + 1.5, x + cell * (n + 1) - 1.5
            edge = min(right, max(left, far))
            for a, b, tone, low in ((left, edge, lit, mix(lit, GAP, 0.16)), (edge, right, TOP, LOW)):
                if b - a > 0.05:
                    paper.rect(a, top, b - a, high / 2, tone)
                    paper.rect(a, top + high / 2, b - a, high / 2, low)
        paper.rect(x, top + high / 2 - 1, w, 2, GAP)
        out.append((far, top + high / 2))
    return out


def wall(paper: Print, count: int, box: Box, *, lit: Sequence[int] = (), across: int = 0, tones: tuple[str, str] = (YELLOW, TOP)) -> list[Box]:
    """One flap is one, from the top left; those in ``lit`` have turned."""
    if not 1 <= count <= 100:
        raise FlapError("翻牌最多 100 块，再多就数不清了")
    if any(not 1 <= i <= count for i in lit):
        raise FlapError("亮的翻牌要从 1 数起，不能超过总数")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 0.80)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    wide = min(w / across, h / rows * 0.80)
    high, chosen = wide / 0.80, set(lit)
    if wide < 22:
        raise FlapError("地方太小，一块翻牌看不清；放大一些，或者少放几块")
    left, top, gap = x + (w - wide * across) / 2, y + (h - high * rows) / 2, wide * 0.10
    spots = [(left + wide * (i % across) + gap / 2, top + high * (i // across) + gap / 2, wide - gap, high - gap) for i in range(count)]
    for a, b, on in ((0.0, 0.5, 0.0), (0.5, 1.0, 0.16)):
        for i, (u, v, p, q) in enumerate(spots, 1):
            tone = tones[0] if i in chosen else tones[1]
            paper.rect(u, v + q * a, p, q * (b - a), mix(tone, GAP, on * (1 if i in chosen or tones[1] != TOP else 1.4)))
    for u, v, p, q in spots:
        paper.rect(u, v + q / 2 - 0.9, p, 1.8, GAP)
    return spots


def table(paper: Print, rows: int, widths: Sequence[float], box: Box) -> list[list[Box]]:
    """Rows of wide flaps, one for every field; the caller writes on them."""
    if not 1 <= rows <= 6:
        raise FlapError("一块屏最多 6 行")
    x, y, w, h = box
    gap = 12.0
    if sum(widths) + gap * (len(widths) - 1) > w + 0.5:
        raise FlapError("一行放不下；把字写短一些，或者把 box 放宽")
    step = h / rows
    high = step - min(16.0, step * 0.18)
    if high < 40:
        raise FlapError("一行太矮，字放不下；放高一些，或者少放几行")
    out = []
    for r in range(rows):
        left, line = x, []
        for wide in widths:
            line.append(flap(paper, left, y + step * r, wide, high))
            left += wide + gap
        out.append(line)
    return out


def lamp(paper: Print, x: float, y: float, r: float, color: str) -> None:
    paper.fill(_oval(x, y, r, sides=28), color)


def bubble(paper: Print, x: float, y: float, w: float, h: float, color: str, *, left: bool = True, ink: str = "#A79D88") -> None:
    """Somebody said something: a square bubble with three idle lines."""
    foot = x + (w * 0.16 if left else w * 0.72)
    paper.rect(x, y, w, h, color)
    paper.fill([(foot, y + h - 1), (foot + 30, y + h - 1), (foot + (2 if left else 28), y + h + 24)], color)
    for i, share in enumerate((0.76, 0.60, 0.38)):
        paper.rect(x + w * 0.11, y + h * (0.24 + 0.22 * i), w * share, max(4.0, h * 0.07), ink)


def track(paper: Print, points: Sequence[Point], *, focus: int | None = None, color: str = DIM) -> None:
    """The line between the stops."""
    paper.fill(_ribbon(list(points), lambda _: 6), color)
    for i, (x, y) in enumerate(points, 1):
        paper.fill(_oval(x, y, 13, sides=28), YELLOW if i == focus else CREAM)
        paper.fill(_oval(x, y, 6, sides=20), HALL)
