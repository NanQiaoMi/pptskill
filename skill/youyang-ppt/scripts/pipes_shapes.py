"""Water pipes, and the one joint that leaks.

``pipe`` runs through corners with a flange on both sides of each, ``flange``, ``wheel``, ``tap`` and ``drop`` are the parts. ``risers`` compares
numbers by how high a pipe stands, ``drops`` counts, and ``mains`` is one pipe with a joint for every step, blue as far as the water got.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid
from surge_shapes import mix

Point = tuple[float, float]
Box = tuple[float, float, float, float]

WALL, INK, WHITE, WATER = "#FFCF33", "#17202B", "#FFF8E4", "#39B6F2"
BLUE, RED, GREEN, PALE, PALE_DARK, FADE = "#1F5FD6", "#E5402F", "#12906B", "#EDB61C", "#B98A08", "#F3C12A"


class PipeError(ValueError):
    """The pipes cannot be laid like this; the message says what to change."""


def _bend(points: Sequence[Point], r: float) -> list[Point]:
    """The line through the points, every corner rounded by ``r``."""
    out = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        p, q = math.dist(a, b), math.dist(b, c)
        u, v = ((a[0] - b[0]) / p, (a[1] - b[1]) / p), ((c[0] - b[0]) / q, (c[1] - b[1]) / q)
        for t in (i / 10 for i in range(11)):
            k, m = math.cos(t * math.pi / 2), math.sin(t * math.pi / 2)
            out.append((b[0] + u[0] * r * (1 - m) + v[0] * r * (1 - k), b[1] + u[1] * r * (1 - m) + v[1] * r * (1 - k)))
    return [*out, points[-1]]


def tube(points: Sequence[Point], width: float, r: float) -> Shape:
    return stroke(_bend(points, r), width, round_ends=False)


def flange(paper, x: float, y: float, w: float, color: str = BLUE, *, along: bool = True) -> None:
    """The ring that holds two pipes ``w`` thick together; ``along`` is for a pipe that lies, otherwise it stands."""
    t, h, e = w * .3, w * 1.36, max(2, w * .07)
    a, b = (t, h) if along else (h, t)
    put(paper, rect(x - a / 2 - e, y - b / 2 - e, a + 2 * e, b + 2 * e, w * .1), INK)
    put(paper, rect(x - a / 2, y - b / 2, a, b, w * .05), mix(color, "#000000", .2))
    a, b = (t, h * .17) if along else (h * .17, t)
    put(paper, rect(x - a / 2, y - b / 2, a, b), mix(color, "#FFFFFF", .5))


def pipe(paper, points: Sequence[Point], color: str = BLUE, w: float = 70, *, flanges: bool = True) -> None:
    """A pipe ``w`` thick through the points, which turn at right angles."""
    r = w * 1.05
    put(paper, tube(points, w + w * .14, r), INK)
    put(paper, tube(points, w, r), color)
    put(paper, tube(points, w * .5, r), mix(color, "#FFFFFF", .18))
    put(paper, tube(points, w * .16, r), mix(color, "#FFFFFF", .62))
    if flanges:
        for a, b, c in zip(points, points[1:], points[2:]):
            for e in (a, c):
                long = math.dist(e, b)
                u, v = (e[0] - b[0]) / long, (e[1] - b[1]) / long
                flange(paper, b[0] + u * (r + w * .12), b[1] + v * (r + w * .12), w, color, along=abs(u) > .5)


def _drop(x: float, y: float, r: float) -> Shape:
    return blob([(x, y - r * 1.95), (x + r * .42, y - r * 1.1), (x + r * .93, y - r * .36), (x + r * .72, y + r * .69), (x, y + r), (x - r * .72, y + r * .69), (x - r * .93, y - r * .36), (x - r * .42, y - r * 1.1)], 4 if r < 30 else 12)


def drop(paper, x: float, y: float, r: float, *, on: bool = True) -> None:
    """A drop whose round part is ``r``; one that does not count is only a dent in the wall."""
    put(paper, _drop(x, y, r + max(1.6, r * .2)), INK if on else PALE_DARK)
    put(paper, _drop(x, y, r), WATER if on else FADE)
    if on:
        put(paper, oval(x - r * .36, y + r * .1, r * .18, r * .32, 12), WHITE)


def leak(paper, x: float, y: float, k: float = 1) -> None:
    """Water running out under a joint: a tongue from (x, y) down, and two drops."""
    tongue = lambda e: blob([(x - (20 + e) * k, y - e * k), (x, y - (7 + e) * k), (x + (20 + e) * k, y - e * k), (x + (15 + e) * k, y + 30 * k), (x + 4 * k, y + (68 + e) * k), (x - (10 + e) * k, y + 30 * k)], 5)  # noqa: E731
    put(paper, tongue(5), INK)
    put(paper, tongue(0), WATER)
    drop(paper, x + 3 * k, y + 122 * k, 15 * k)
    drop(paper, x + 3 * k, y + 194 * k, 19 * k)


def wheel(paper, x: float, y: float, r: float, color: str = RED) -> None:
    """A hand wheel with four spokes."""
    e, rim = max(2.5, r * .08), max(7, r * .2)
    spokes = lambda wide: join(stroke([(x, y), (x + (r - rim / 2) * math.cos(a), y + (r - rim / 2) * math.sin(a))], wide) for a in (.5, 2.07, 3.64, 5.21))  # noqa: E731
    n = max(28, int(r * .7))
    put(paper, (oval(x, y, r + e, sides=n) - oval(x, y, r - rim - e, sides=n)) | spokes(r * .16 + 2 * e) | oval(x, y, r * .25 + e, sides=24), INK)
    put(paper, (oval(x, y, r, sides=n) - oval(x, y, r - rim, sides=n)) | spokes(r * .16), color)
    put(paper, oval(x, y, r * .17, sides=20), WHITE)


def tap(paper, x: float, y: float, w: float, color: str = GREEN) -> Point:
    """A tap whose pipe comes from the left edge of the page at the height ``y``; returns where the water leaves it."""
    pipe(paper, [(-60, y), (x, y), (x, y + w * 1.9)], color, w)
    flange(paper, x, y + w * 1.9, w, color, along=False)
    stem = x - w * 2.1
    put(paper, rect(stem - w * .2, y - w * 1.15, w * .4, w * .62), INK)
    put(paper, rect(stem - w * .9, y - w * 1.5, w * 1.8, w * .42, w * .2), INK)
    put(paper, rect(stem - w * .82, y - w * 1.43, w * 1.64, w * .28, w * .14), RED)
    return x, y + w * 2.1


def risers(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pipe for each number standing on one main, its rim exactly as high as the number is large; the one that matters is red. Returns
    the middle of each and its rim."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PipeError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    wide = min(step * .42, 92)
    main = wide * .5
    foot, tall = y + h - main, h - main
    if wide < 24 or tall * min(values) / most < wide * .42:
        raise PipeError("水管太短，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, e = [], [], max(2, wide * .07)
    put(paper, rect(x + step * .5 - wide * .9, foot, w - step + wide * 1.8, main, main * .3), INK)
    put(paper, rect(x + step * .5 - wide * .9 + e, foot + e, w - step + wide * 1.8 - 2 * e, main - 2 * e, main * .2), BLUE)
    for i, v in enumerate(values, 1):
        high, mid, sheet, color = tall * v / most, x + step * (i - .5), Print(), RED if i == focus else BLUE
        top, rim = foot - high, wide * .3
        put(sheet, rect(mid - wide / 2 - e, top + rim / 2, wide + 2 * e, high - rim / 2), INK)
        put(sheet, rect(mid - wide / 2, top + rim / 2, wide, high - rim / 2), color)
        put(sheet, rect(mid - wide / 4, top + rim / 2, wide / 2, high - rim / 2), mix(color, "#FFFFFF", .18))
        put(sheet, rect(mid - wide * .08, top + rim / 2, wide * .16, high - rim / 2), mix(color, "#FFFFFF", .62))
        put(sheet, rect(mid - wide * .68 - e, top, wide * 1.36 + 2 * e, rim + e, wide * .1), INK)
        put(sheet, rect(mid - wide * .68, top + e, wide * 1.36, rim - e, wide * .05), mix(color, "#000000", .2))
        put(sheet, rect(mid - wide * .11, top + e, wide * .22, rim - e), mix(color, "#FFFFFF", .5))
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


def drops(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` drops in rows; the first ``lit`` are water, the rest only dents. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PipeError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.3, 130, across)
    if wide < 18:
        raise PipeError("水滴太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        drop(sheet, a, b + wide * .16, wide * .3, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def mains(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One pipe with a joint for every step; water has got as far as ``focus``, where somebody is turning the wheel, and the rest is still
    dry. Returns the middle of each joint and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PipeError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PipeError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .3, h * .3)
    if wide < 20:
        raise PipeError("地方太小，看不清水管；把 box 放大")
    at, spots, e = y + h * .62, [x + step * (i - .5) for i in range(1, count + 1)], wide * .07
    for left, right, color, line in ((spots[now - 1], x + w, PALE, PALE_DARK), (x, spots[now - 1], BLUE, INK)):
        if right - left < 2:
            continue
        put(paper, rect(left, at - wide / 2 - e, right - left, wide + 2 * e), line)
        put(paper, rect(left, at - wide / 2, right - left, wide), color)
        put(paper, rect(left, at - wide / 4, right - left, wide / 2), mix(color, "#FFFFFF", .18))
        put(paper, rect(left, at - wide * .08, right - left, wide * .16), mix(color, "#FFFFFF", .62))
    sheets = []
    for i, mid in enumerate(spots, 1):
        sheet = Print()
        if i == now:
            put(sheet, rect(mid - wide * .1, y + h * .2, wide * .2, at - y - h * .2), INK)
            flange(sheet, mid, at, wide, RED)
            wheel(sheet, mid, y + h * .2, min(h * .18, step * .3))
        elif i < now:
            flange(sheet, mid, at, wide, BLUE)
        else:
            flange_pale(sheet, mid, at, wide)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(mid, y + h) for mid in spots]


def flange_pale(paper, x: float, y: float, w: float) -> None:
    """A joint the water has not reached."""
    t, h, e = w * .3, w * 1.36, max(2, w * .07)
    put(paper, rect(x - t / 2 - e, y - h / 2 - e, t + 2 * e, h + 2 * e, w * .1), PALE_DARK)
    put(paper, rect(x - t / 2, y - h / 2, t, h, w * .05), PALE)


__all__ = ["BLUE", "FADE", "GREEN", "INK", "PALE", "PALE_DARK", "PipeError", "Print", "RED", "WALL", "WATER", "WHITE", "blob", "drop", "drops", "flange", "flange_pale", "join", "leak", "mains", "mix", "oval", "pipe", "poly", "put", "rect", "risers", "side_by_side", "stroke", "tap", "tube", "wheel"]
