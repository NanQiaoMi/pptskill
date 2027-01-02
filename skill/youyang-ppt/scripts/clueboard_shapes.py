"""A wall of cork with photographs, notes and pins, and a red string that runs to what they have in common.

``wall`` is the cork, ``card``, ``photo`` and ``pin`` what hangs on it, ``string`` the thread between two pins. ``strips`` compares numbers
by how long a strip of paper is, ``pins`` counts, and ``trail`` follows the thread from card to card.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, curve, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CORK, CORK_DARK, CORK_LIGHT, SHADE, INK = "#EAC48F", "#D2A468", "#F6DDB6", "#B98A50", "#1E1A17"
CARD, YELLOW, STRING, BLUE, GREY, ORANGE, BROWN = "#FBF2DE", "#FFD84A", "#D3202B", "#2F5D7C", "#A9BBB6", "#E88D5A", "#6B4A2E"
PALE, PALE_DARK, GLEAM = "#DDB680", "#C79B60", "#FFFFFF"
KINDS = ("clock", "door", "truck", "face", "phone", "key")


class ClueError(ValueError):
    """The wall cannot be hung like this; the message says what to change."""


def wall(paper, box: Box = (0, 0, 1280, 720), seed: int = 5, *, dots: int = 420) -> None:
    """Crumbs of darker and lighter cork."""
    q, (x, y, w, h) = random.Random(seed), box
    for color, n, most in ((CORK_DARK, dots, 4.2), (CORK_LIGHT, dots // 2, 3)):
        put(paper, join(oval(q.uniform(x + 5, x + w - 5), q.uniform(y + 5, y + h - 5), q.uniform(1.4, most), sides=6) for _ in range(n)), color)


def card(paper, x: float, y: float, w: float, h: float, turn: float = 0, color: str = CARD, *, shade: str = SHADE) -> None:
    """A piece of paper with its middle on (x, y), turned by ``turn`` degrees, and the edge of its shadow."""
    shape = rect(-w / 2, -h / 2, w, h).turn(math.radians(turn)).move(x, y)
    drop = min(11, max(3, min(w, h) * .035))
    put(paper, shape.move(drop, drop * 1.2), shade)
    put(paper, shape, color)


def pin(paper, x: float, y: float, r: float = 11, color: str = STRING, *, shade: str = SHADE) -> None:
    if shade:
        put(paper, oval(x + r * .34, y + r * .5, r, sides=max(18, int(r))), shade)
    put(paper, oval(x, y, r, sides=max(20, int(r))), color)
    put(paper, oval(x - r * .3, y - r * .3, r * .28, sides=max(10, int(r * .6))), GLEAM)


def thread(a: Point, b: Point, width: float = 4, sag: float = 0) -> Shape:
    """The string from pin to pin; ``sag`` is how far its middle hangs down."""
    if not sag:
        return stroke([a, b], width)
    return stroke([((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1] + 4 * sag * t * (1 - t)) for t in (i / 10 for i in range(11))], width)


def string(paper, a: Point, b: Point, width: float = 4, sag: float = 0, color: str = STRING) -> None:
    put(paper, thread(a, b, width, sag), color)


def _picture(kind: str, w: float, h: float, pale: bool) -> list[tuple[Shape, str]]:
    """What is on a photograph ``w`` by ``h`` round (0, 0)."""
    k, frame = min(w, h) / 150, rect(-w / 2, -h / 2, w, h)
    s = lambda *shapes: join(shapes) & frame  # noqa: E731
    low = h / 2
    if kind == "clock":
        out = [(frame, BLUE), (oval(0, 0, 58 * k, sides=64), INK), (oval(0, 0, 49 * k, sides=64), CARD), (s(stroke([(0, 0), (0, -37 * k)], 6 * k), stroke([(0, 0), (25 * k, 15 * k)], 8 * k)), INK)]
    elif kind == "door":
        out = [(frame, YELLOW), (s(rect(-42 * k, -52 * k, 84 * k, h)), INK), (s(rect(-32 * k, -42 * k, 64 * k, h)), BROWN), (oval(19 * k, 20 * k, 6 * k, sides=14), YELLOW)]
    elif kind == "truck":
        road = low - 22 * k
        out = [(frame, GREY), (s(rect(-w / 2, road, w, h)), INK), (s(rect(-64 * k, road - 64 * k, 80 * k, 58 * k)), CARD), (s(poly([(20 * k, road - 44 * k), (46 * k, road - 44 * k), (64 * k, road - 22 * k), (64 * k, road - 6 * k), (20 * k, road - 6 * k)])), STRING),
               (s(oval(-38 * k, road, 15 * k, sides=24), oval(40 * k, road, 15 * k, sides=24)), INK), (join([oval(-38 * k, road, 6 * k, sides=12), oval(40 * k, road, 6 * k, sides=12)]), CARD)]
    elif kind == "face":
        out = [(frame, ORANGE), (s(oval(0, -14 * k, 32 * k, 38 * k), oval(0, low + 16 * k, 68 * k, 62 * k), rect(-13 * k, 10 * k, 26 * k, 40 * k)), INK)]
    elif kind == "phone":
        out = [(frame, ORANGE), (rect(-34 * k, -60 * k, 68 * k, 120 * k, 12 * k), INK), (rect(-27 * k, -46 * k, 54 * k, 88 * k), BLUE), (join([rect(-18 * k, -34 * k, 30 * k, 12 * k, 4 * k), rect(-10 * k, -14 * k, 28 * k, 12 * k, 4 * k), rect(-18 * k, 6 * k, 24 * k, 12 * k, 4 * k)]), CARD)]
    elif kind == "key":
        out = [(frame, GREY), (oval(-34 * k, 0, 26 * k, sides=28) - oval(-34 * k, 0, 12 * k, sides=18) | rect(-12 * k, -7 * k, 68 * k, 14 * k) | rect(28 * k, 0, 10 * k, 24 * k) | rect(46 * k, 0, 10 * k, 20 * k), INK)]
    else:
        raise ClueError("照片只能是 " + "、".join(KINDS))
    return [(shape, (PALE if i == 0 else PALE_DARK if c in (INK, BROWN, STRING) else CORK)) for i, (shape, c) in enumerate(out)] if pale else out


def photo(paper, x: float, y: float, w: float, turn: float = 0, kind: str = "clock", *, pale: bool = False, frame: str | None = None) -> Point:
    """A snapshot ``w`` wide with the broad white rim at its foot; returns where its pin goes."""
    h = w * 1.06
    card(paper, x, y, w, h, turn, frame or (CORK_LIGHT if pale else CARD), shade=CORK_DARK if pale else SHADE)
    a = math.radians(turn)
    for shape, color in _picture(kind, w * .88, h * .74, pale):
        put(paper, shape.move(0, -h * .07).turn(a).move(x, y), color)
    return x + math.sin(a) * h * .44, y - math.cos(a) * h * .44


def strips(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A strip of paper for each number, exactly as long as the number is large, all standing on one string; the one that matters is
    yellow. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ClueError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 12
    wide, tall = min(step * .6, 130), h - 12
    if wide < 40 or tall * min(values) / most < 16:
        raise ClueError("纸条太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    out = []
    parts = []
    for i, v in enumerate(values, 1):
        mid, high, part = x + step * (i - .5), tall * v / most, Print()
        put(part, rect(mid - wide / 2 + 6, foot - high + 7, wide, high - 7), SHADE)
        put(part, rect(mid - wide / 2, foot - high, wide, high), YELLOW if i == focus else CARD)
        rule, lines = max(18, wide * .2), []
        at = foot - high + rule
        while at < foot - rule * .9:
            lines.append(rect(mid - wide * .36, at, wide * (.72 if len(lines) % 3 else .5), 3))
            at += rule
        if lines:
            put(part, join(lines), SHADE if i != focus else "#D9A800")
        parts.append(part)
        out.append((mid, foot - high))
    side_by_side(paper, parts)
    put(paper, rect(x + step * .5, foot - 2, w - step, 4), STRING)
    with_pins = [Print() for _ in values]
    for part, (mid, _) in zip(with_pins, out):
        pin(part, mid, foot, 10, INK, shade="")
    side_by_side(paper, with_pins)
    return out


def pins(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` pins in rows; the first ``lit`` are red and one string runs through them in reading order, the rest have sunk into
    the cork. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ClueError("要 1–100 个，算数的不能比一共的多")
    spots, wide, n = grid(count, box, 1, 150, across)
    if wide < 20:
        raise ClueError("图钉太小，数不清；把 box 放大")
    r, parts = min(wide * .32, 34), []
    runs = [spots[i:min(i + n, lit)] for i in range(0, lit, n)]
    lines = [stroke([a[0], a[-1]], max(2.5, r * .14)) for a in runs if len(a) > 1] + [stroke([a[-1], b[0]], max(2.5, r * .14)) for a, b in zip(runs, runs[1:])]
    if lines:
        put(paper, join(lines), STRING)
    for i, (a, b) in enumerate(spots):
        part = Print()
        pin(part, a, b, r, STRING if i < lit else PALE_DARK, shade=SHADE if i < lit else CORK_DARK)
        parts.append(part)
    side_by_side(paper, parts)
    return spots


def trail(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A snapshot for every step with the string from pin to pin; it has got as far as ``focus``, whose rim is yellow, and the ones after it
    are faded. Returns the middle of each and the lower edge of its picture."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ClueError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ClueError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .74, h * .74)
    if wide < 50:
        raise ClueError("地方太小，看不清照片；把 box 放大")
    parts, tops, out = [], [], []
    for i in range(1, count + 1):
        mid, part = x + step * (i - .5), Print()
        down = y + h - wide * .62 - (h - wide * 1.2) * (.55 if i % 2 == 0 else 0)
        tops.append(photo(part, mid, down, wide, (-3, 4, -2, 3, -4, 2)[i - 1], KINDS[(1, 0, 2, 3, 4, 5)[i - 1]], pale=i > now, frame=YELLOW if i == now else None))
        parts.append(part)
        out.append((mid, y + h))
    side_by_side(paper, parts)
    for a, b in zip(tops[:now], tops[1:now]):
        string(paper, a, b, max(3, wide * .02), wide * .12)
    heads = [Print() for _ in tops[:now]]
    for part, (a, b) in zip(heads, tops):
        pin(part, a, b, max(6, wide * .05), STRING, shade="")
    side_by_side(paper, heads)
    return out


__all__ = ["BLUE", "BROWN", "CARD", "CORK", "CORK_DARK", "CORK_LIGHT", "ClueError", "GREY", "INK", "KINDS", "ORANGE", "PALE", "PALE_DARK", "Print", "SHADE", "STRING", "YELLOW", "card", "curve", "join", "oval", "photo", "pin", "pins", "poly", "put", "rect", "side_by_side", "string", "strips", "stroke", "thread", "trail", "wall"]
