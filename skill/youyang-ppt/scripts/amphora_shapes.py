"""Greek vase painting: black runners on terracotta, with a band of meander above and below.

``meander`` is the band, ``runner`` a man running to the right, ``vase`` the jar they run round, ``dish`` a round picture and ``wreath`` what
the winner gets. ``pillars`` compares numbers by how high a fluted column stands, ``runners`` counts, and ``relay`` hands a torch on.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CLAY, BLACK, CREAM, RED, CLAY_DARK, CLAY_LIGHT = "#F29B5E", "#17110E", "#FFEBCB", "#A32314", "#D67C40", "#F8B984"
FADE, FADE_DARK = "#DE8A4E", "#C06C34"


class AmphoraError(ValueError):
    """This cannot be painted on the jar; the message says what to change."""


def meander(x0: float, x1: float, y: float, h: float, thick: float | None = None) -> Shape:
    """A band of meander from ``x0`` to ``x1``, ``h`` high; the pattern always ends whole."""
    t = thick or h / 6.5
    n = max(1, round((x1 - x0) / (h * 1.2)))
    s = (x1 - x0) / n
    bars = [rect(x0, y + h - t, x1 - x0, t)]
    for i in range(n):
        x, right = x0 + i * s, x0 + i * s + s * .8
        bars += [rect(x, y, t, h), rect(x, y, s * .8, t), rect(right - t, y, t, h * .74), rect(x + s * .34, y + h * .74 - t, s * .46, t), rect(x + s * .34, y + h * .36, t, h * .38), rect(x + s * .34, y + h * .36, s * .24, t)]
    return join(bars)


def _limb(a: Point, b: Point, c: Point, w0: float, w1: float, w2: float) -> Shape:
    """Thigh and shin, or upper arm and forearm."""

    def part(p: Point, q: Point, u: float, v: float) -> Shape:
        long = math.dist(p, q)
        nx, ny = -(q[1] - p[1]) / long, (q[0] - p[0]) / long
        m, z = (p[0] * .62 + q[0] * .38, p[1] * .62 + q[1] * .38), u * 1.1
        return blob([(p[0] + nx * u / 2, p[1] + ny * u / 2), (m[0] + nx * z / 2, m[1] + ny * z / 2), (q[0] + nx * v / 2, q[1] + ny * v / 2), (q[0] - nx * v / 2, q[1] - ny * v / 2), (m[0] - nx * z / 2, m[1] - ny * z / 2), (p[0] - nx * u / 2, p[1] - ny * u / 2)], 3) | oval(*p, u / 2, sides=12) | oval(*q, v / 2, sides=12)

    return part(a, b, w0, w1) | part(b, c, w1, w2)


@functools.lru_cache(maxsize=4)
def _runner(torch: bool) -> tuple[Shape, Shape]:
    torso = blob([(-2, -166), (30, -168), (33, -146), (18, -118), (13, -96), (-12, -94), (-10, -116), (-8, -144)], 4)
    front = _limb((4, -98), (50, -92), (40, -44), 30, 20, 11) | blob([(34, -44), (46, -46), (50, -36), (66, -30), (64, -24), (36, -28)], 3)
    rear = _limb((-4, -98), (-22, -52), (-76, -38), 30, 20, 10) | blob([(-78, -44), (-70, -32), (-78, -20), (-90, 0), (-96, -4), (-88, -32)], 3)
    arm = _limb((28, -158), (58, -142), (76, -186), 15, 12, 8) | oval(78, -190, 8, sides=12) if torch else _limb((28, -158), (56, -128), (86, -150), 15, 12, 8) | oval(90, -154, 7, sides=12)
    other = _limb((2, -158), (-36, -142), (-46, -106), 15, 12, 8) | oval(-47, -100, 7, sides=12)
    head = blob([(16, -190), (24, -206), (40, -207), (46, -194), (52, -184), (46, -180), (45, -172), (36, -170), (30, -164), (20, -166)], 3) | blob([(38, -172), (50, -174), (46, -158), (36, -164)], 3)
    hair = blob([(14, -184), (16, -204), (30, -214), (46, -206), (40, -200), (28, -196), (24, -182), (14, -172)], 3)
    cuts = [oval(39, -191, 3.6, sides=12) - oval(39, -191, 1.5, sides=8), stroke([(22, -184), (27, -198), (44, -203)], 2.2, smooth=True, fine=3), stroke([(4, -150), (16, -142), (28, -148)], 2, smooth=True, fine=3), stroke([(8, -130), (14, -112)], 2), stroke([(4, -96), (34, -88)], 2), stroke([(-12, -76), (-20, -56)], 2)]
    return join([torso, front, rear, arm, other, head, hair]), join(cuts)


def runner(paper, x: float, foot: float, high: float, *, color: str = BLACK, line: str | None = CLAY, torch: bool = False) -> None:
    """A man ``high`` tall running to the right, his toes on ``foot``; ``line`` is the colour scratched into the black, ``torch`` what he
    carries."""
    k = high / 214
    place = lambda s: Shape(s.path.transform(k, 0, 0, k, x, foot))  # noqa: E731
    body, cuts = _runner(torch)
    if torch:
        put(paper, place(poly([(72, -184), (84, -184), (92, -222), (70, -222)])), color)
        put(paper, place(blob([(68, -222), (62, -240), (76, -252), (78, -274), (96, -250), (100, -234), (94, -222)], 4)), RED)
    put(paper, place(body), color)
    if line and high > 60:
        put(paper, place(cuts), line)


def outline(x: float, top: float, high: float, fat: float = 1.5) -> Shape:
    """The body of the jar, without its handles."""
    k = high / 680
    half = drawn("M0 20L74 20C84 20 84 38 72 40C54 46 50 70 50 110C50 150 120 168 184 220C236 264 250 330 236 400C216 500 110 600 70 650C66 664 108 676 110 700L0 700Z", 10)
    place = lambda m: Shape(half.path.transform(m * k * fat, 0, 0, k, x, top - 20 * k))  # noqa: E731
    return place(1) | place(-1)


def width_at(body: Shape, y: float) -> tuple[float, float]:
    """Where the jar starts and ends at the height ``y``."""
    points = [p for ring in (body & rect(-2000, y, 5000, 2)).rings() for p in ring]
    return min(p[0] for p in points), max(p[0] for p in points)


def vase(paper, x: float, top: float, high: float, fat: float = 1.5, *, color: str = BLACK) -> Shape:
    """A jar with two handles, black all over; returns its body, to paint bands on."""
    body, k = outline(x, top, high, fat), high / 680
    grips = [stroke([(x + s * u * k * fat / 1.5, top + v * k) for u, v in ((84, 62), (200, 42), (268, 110), (256, 220))], 26 * k, smooth=True) for s in (-1, 1)]
    put(paper, join([body, *grips]), color)
    return body


def leaf(x: float, y: float, long: float, turn: float) -> Shape:
    return blob([(0, 0), (long * .3, -long * .16), (long * .72, -long * .13), (long, 0), (long * .72, long * .13), (long * .3, long * .16)], 3).turn(math.radians(turn)).move(x, y)


def wreath(paper, x: float, y: float, r: float, color: str = BLACK, *, n: int = 15) -> None:
    """A laurel wreath, open at the top."""
    parts = []
    for s in (-1, 1):
        line = []
        for i in range(n):
            a = math.radians(90 - s * (6 + i * 148 / n))
            px, py = x + r * math.cos(a), y + r * math.sin(a)
            line.append((px, py))
            way = math.degrees(a) - s * 90
            parts += [leaf(px, py, r * .34, way + 34), leaf(px, py, r * .34, way - 34)]
        parts.append(stroke(line, r * .03))
    put(paper, join(parts), color)


def dish(paper, x: float, y: float, r: float) -> None:
    """A round picture from the bottom of a cup: black rim, a ring of meander, and one runner."""
    put(paper, oval(x, y, r, sides=90), BLACK)
    put(paper, oval(x, y, r * .9, sides=90), CLAY_LIGHT)
    n, ring = 26, []
    for i in range(n):
        piece = meander(-r * .0905, r * .0905, -r * .868, r * .13, r * .02)
        ring.append(piece.turn(2 * math.pi * i / n))
    put(paper, join(ring).move(x, y), BLACK)
    put(paper, oval(x, y, r * .71, sides=90), BLACK)
    put(paper, oval(x, y, r * .685, sides=90), CLAY_LIGHT)
    put(paper, (oval(x, y, r * .69, sides=90) & rect(x - r, y + r * .44, 2 * r, r)), BLACK)
    runner(paper, x - r * .01, y + r * .44, r * .98, line=CLAY_LIGHT)


def pillars(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A fluted column for each number, exactly as high as the number is large; the one that matters is red. Returns the middle of each and
    its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise AmphoraError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 8
    wide, tall = min(step * .6, 130), h - 8
    if wide < 36 or tall * min(values) / most < wide * .36:
        raise AmphoraError("柱子太短，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        high, mid, sheet, color = tall * v / most, x + step * (i - .5), Print(), RED if i == focus else BLACK
        top, cap = foot - high, min(high * .3, wide * .2)
        put(sheet, rect(mid - wide / 2, top, wide, cap * .5) | poly([(mid - wide * .5, top + cap * .5), (mid + wide * .5, top + cap * .5), (mid + wide * .37, top + cap), (mid - wide * .37, top + cap)]) | poly([(mid - wide * .36, top + cap), (mid + wide * .36, top + cap), (mid + wide * .42, foot), (mid - wide * .42, foot)]), color)
        if high - cap > 16:
            put(sheet, join(poly([(mid + wide * (u * .72 - .014), top + cap + 6), (mid + wide * (u * .72 + .014), top + cap + 6), (mid + wide * (u * .84 + .018), foot - 5), (mid + wide * (u * .84 - .018), foot - 5)]) for u in (-.3, -.1, .1, .3)), CLAY_LIGHT)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 8), BLACK)
    return out


def runners(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` runners in rows; the first ``lit`` are still black, the rest have faded. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise AmphoraError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.12, 200, across)
    if wide < 30:
        raise AmphoraError("人太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        runner(sheet, a + wide * .015, b + wide * .48, wide * .96, color=BLACK if i < lit else FADE, line=CLAY if i < lit else None)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def relay(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One runner for every step on a track; the torch has got to ``focus``, the ones before have handed it on, and those after it are still
    waiting. Returns the middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise AmphoraError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise AmphoraError("focus 是第几步，从 1 数起")
    step, now, sheets, out = w / count, focus or count, [], []
    band = max(14, h * .09)
    high = min((h - band - 6) / 1.3, step * .95)
    if high < 56:
        raise AmphoraError("地方太小，看不清人；把 box 放大")
    foot = y + h - band - 6
    for i in range(1, count + 1):
        mid, sheet = x + step * (i - .5), Print()
        runner(sheet, mid, foot, high, color=BLACK if i == now else FADE_DARK if i < now else FADE, line=CLAY if i == now else None, torch=i == now)
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 5), BLACK)
    put(paper, meander(x, x + w, foot + 11, band - 5), BLACK)
    return out


__all__ = ["AmphoraError", "BLACK", "CLAY", "CLAY_DARK", "CLAY_LIGHT", "CREAM", "FADE", "FADE_DARK", "Print", "RED", "dish", "join", "meander", "outline", "oval", "pillars", "poly", "put", "rect", "relay", "runner", "runners", "side_by_side", "stroke", "vase", "width_at", "wreath"]
