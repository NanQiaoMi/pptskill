"""Things that look right and cannot be: a triangle of three beams, a stair that comes back to where it began.

``tribar`` is the triangle, ``prism`` one block seen from above its edge, ``rail`` runs in front of one pillar and behind the next,
``endless`` is the stair that closes on itself. ``pillars`` compares numbers by height, ``tribars`` counts, ``stairs`` goes up step by step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PEACH, NAVY, NAVY_LIGHT, CREAM, RED, RED_DARK = "#F6C9B4", "#1D2B5E", "#5D6796", "#FFF4E2", "#E4523B", "#AB3E2C"
WHITE, RAIL_DARK, PALE, PALE_DARK, PALE_LIGHT = "#FFFFFF", "#8F7480", "#EBB39A", "#DD9E83", "#FBDDCD"
ALL, FAINT = (NAVY, RED, CREAM), (PALE_DARK, PALE, PALE_LIGHT)


class ImpossibleError(ValueError):
    """Not even this style can draw that; the message says what to change."""


def _half(angle: float, far: float) -> Shape:
    """Everything on the near side of a line that lies ``far`` from the middle, its normal pointing to ``angle`` degrees."""
    a, long = math.radians(angle), 9000
    nx, ny = math.cos(a), math.sin(a)
    return poly([(nx * u - ny * v, ny * u + nx * v) for u, v in ((far, -long), (far, long), (-long, long), (-long, -long))])


def arm(k: int, inner: float, thick: float) -> Shape:
    """One of the three beams of the triangle, its middle on (0, 0)."""
    a, far, out = (90, 210, 330), inner + thick, inner + 2 * thick
    side = lambda i, d: _half(a[i % 3], d)  # noqa: E731
    long = (side(k, out) - side(k, far)) & side(k + 1, far) & side(k + 2, out) & _half(a[(k + 1) % 3] + 180, far + out)
    return long | ((side(k + 1, far) - side(k + 1, inner)) & side(k, out) & side(k + 2, inner))


def tribar(paper, x: float, y: float, w: float, colors: Sequence[str] = ALL, *, slim: float = .8, apart: float = 0) -> float:
    """The triangle that cannot be, ``w`` wide round the middle of its hole at (x, y); ``apart`` pulls the three beams away from each
    other. Returns how thick a beam is."""
    thick = w / (6.93 + 3.46 * slim - 1.155)
    for k, color in enumerate(colors):
        a = math.radians((90, 210, 330)[k])
        put(paper, arm(k, slim * thick, thick).move(x + apart * math.cos(a), y + apart * math.sin(a)), color)
    return thick


def prism(paper, x: float, y: float, w: float, h: float, colors: Sequence[str] = (NAVY, NAVY_LIGHT, CREAM)) -> None:
    """A block whose nearest edge stands on (x, y) and is exactly ``h`` high; ``w`` is how far it goes to each side."""
    k = w / 2
    put(paper, poly([(x - w, y - k), (x, y), (x, y - h), (x - w, y - k - h)]), colors[0])
    put(paper, poly([(x, y), (x + w, y - k), (x + w, y - k - h), (x, y - h)]), colors[1])
    put(paper, poly([(x - w, y - k - h), (x, y - h), (x + w, y - k - h), (x, y - 2 * k - h)]), colors[2])


def rail(paper, x0: float, x1: float, y: float, thick: float = 24) -> None:
    put(paper, rect(x0, y - thick / 2, x1 - x0, thick * .56), WHITE)
    put(paper, rect(x0, y + thick * .06, x1 - x0, thick * .44), RAIL_DARK)


def weave(paper, spots: Sequence[tuple[float, float]], foot: float, w: float, up: float, x0: float, x1: float, draw, *, front: int = 0, thick: float = 24) -> None:
    """``draw`` puts up the pillars; the rail at height ``up`` runs behind all of them but every second one, where it is in front."""
    y = foot - w / 4 - up
    rail(paper, x0, x1, y, thick)
    draw()
    for i, (x, high) in enumerate(spots):
        if i % 2 == front and high > up + thick + w / 4:
            rail(paper, x - w - 1, x + w + 1, y, thick)


def ball(paper, x: float, foot: float, r: float, color: str = RED, dark: str = RED_DARK) -> None:
    body = oval(x, foot - r, r)
    put(paper, body, dark)
    put(paper, body & oval(x - r * .22, foot - r * 1.2, r * .98), color)


def pillars(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pillar for each number, exactly as high; a rail runs in front of one and behind the next. Returns the middle of each and the
    highest point of its roof."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ImpossibleError("要 2–7 个大于 0 的数")
    step, most = w / len(values), max(values)
    wide = min(step * .34, 62, h * .2)
    tall, foot = h - wide, y + h
    if wide < 15 or tall * min(values) / most < 8:
        raise ImpossibleError("柱子太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    spots = [(x + step * (i + .5), tall * v / most) for i, v in enumerate(values)]

    def draw() -> None:
        for i, (mid, high) in enumerate(spots, 1):
            prism(paper, mid, foot, wide, high, (RED, RED_DARK, CREAM) if i == focus else (NAVY, NAVY_LIGHT, CREAM))

    weave(paper, spots, foot, wide, min(40, tall * .12), spots[0][0] - wide * 1.25, spots[-1][0] + wide * 1.25, draw, thick=min(22, wide * .4))
    return [(mid, foot - high - wide) for mid, high in spots]


def sign(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small triangle inside a square of ``w`` round (x, y)."""
    tribar(paper, x, y + w * .09, w * .84, ALL if on else FAINT, slim=.7)


def tribars(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small triangles in rows; the first ``lit`` are in colour, the rest pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ImpossibleError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise ImpossibleError("三角太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        sign(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def stairs(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """Blocks that go up one step at a time; the ball is at ``focus``, and the blocks after it are still pale. Returns the middle of each
    and the highest point of its roof."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ImpossibleError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ImpossibleError("focus 是第几步，从 1 数起")
    step, now, foot, out = w / count, focus or count, y + h, []
    wide = min(step * .44, h * .3)
    r = wide * .36
    rise = (h - wide - 2 * r) / count
    if wide < 24 or rise < 10:
        raise ImpossibleError("地方太小，看不出一级级往上；把 box 放大")
    for i in range(1, count + 1):
        mid, high = x + step * (i - .5), rise * i
        prism(paper, mid, foot, wide, high, (RED, RED_DARK, CREAM) if i == now else (NAVY, NAVY_LIGHT, CREAM) if i < now else FAINT)
        if i == now:
            ball(paper, mid, foot - high - wide * .36, r, NAVY, "#101A40")
        out.append((mid, foot - high - wide))
    return out


def endless(paper, x: float, y: float, w: float, deep: float, *, red: int | None = None) -> list[Point]:
    """A square stair, five steps along two sides and three along the other two, that climbs all the way round and arrives where it
    began; its first step has the middle (x, y). Returns the middle of every step."""
    k, rise, at, tops = w / 2, w / 8, (x, y), []
    for (a, b), many in (((1, 1), 5), ((-1, 1), 5), ((-1, -1), 3), ((1, -1), 3)):
        for _ in range(many):
            tops.append(at)
            at = (at[0] + a * w, at[1] + b * k - rise)
    order = sorted(range(16), key=lambda i: (round(tops[i][1] + i * rise), tops[i][0]))
    for i in order:
        a, b = tops[i]
        side = (RED, RED_DARK, CREAM) if i == red else (NAVY, NAVY_LIGHT, CREAM)
        put(paper, poly([(a - w, b), (a, b + k), (a, b + k + deep), (a - w, b + deep)]), side[0])
        put(paper, poly([(a, b + k), (a + w, b), (a + w, b + deep), (a, b + k + deep)]), side[1])
        put(paper, poly([(a - w, b), (a, b - k), (a + w, b), (a, b + k)]), side[2])
    return tops


__all__ = ["ALL", "CREAM", "FAINT", "ImpossibleError", "NAVY", "NAVY_LIGHT", "PALE", "PALE_DARK", "PALE_LIGHT", "PEACH", "Print", "RAIL_DARK", "RED", "RED_DARK", "WHITE", "arm", "ball", "endless", "join", "oval", "pillars", "poly", "prism", "put", "rail", "rect", "side_by_side", "sign", "stairs", "stroke", "tribar", "tribars", "weave"]
