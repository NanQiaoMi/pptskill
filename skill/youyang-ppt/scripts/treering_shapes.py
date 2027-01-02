"""The inside of a tree, used for years and for how a thing has grown: a wide ring was a good year, a narrow one a dry year.

``slab`` cuts a trunk across, ``dome`` shows half of it on a table with room for labels. ``stumps`` compares numbers by how high a trunk
was cut, ``logs`` counts, and ``grown`` has more rings with every step. ``sapling`` and ``trunk`` are what stands outside.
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

FOREST, CREAM, OAK, OAK_DARK, LINE, BARK = "#163A2E", "#F6E4BF", "#E9BE7C", "#DBA55E", "#8A4B22", "#3A2115"
EMBER, EMBER_DARK, LEAF, LEAF_DARK, FADE, FADE_LINE = "#F58B62", "#C9481F", "#8CC05A", "#5E9440", "#1F4B3C", "#3D6B58"


class TreeError(ValueError):
    """No tree grows like this; the message says what to change."""


def _wave(t: float, r: float) -> float:
    return .030 * math.sin(2 * t + .6) + .020 * math.sin(3 * t + 2.1) + .012 * math.sin(5 * t + .9 + r * .004) + .006 * math.sin(9 * t + r * .02)


def ring(x: float, y: float, r: float, uneven: float = 1.0, sides: int = 84) -> Shape:
    """One ring of a tree, not quite round."""
    return poly([(x + r * (1 + uneven * _wave(t, r)) * math.cos(t), y + r * (1 + uneven * _wave(t, r)) * math.sin(t)) for t in (2 * math.pi * i / sides for i in range(sides))])


def _bark(x: float, y: float, r: float, seed: int, teeth: int = 130) -> Shape:
    q = random.Random(seed)
    return poly([(x + (r + (i % 2) * r * .033 + q.uniform(-.018, .018) * r) * (1 + _wave(t, r)) * math.cos(t), y + (r + (i % 2) * r * .033 + q.uniform(-.018, .018) * r) * (1 + _wave(t, r)) * math.sin(t)) for i in range(teeth) for t in (2 * math.pi * i / teeth,)])


def slab(paper, x: float, y: float, r: float, widths: Sequence[float], *, focus: int | None = None, grain: bool = True, cracks: Sequence[tuple[float, float]] = (), seed: int = 8) -> list[float]:
    """A trunk cut across, ``r`` to the outside of its bark: one ring for every year, as wide as the year was good; ``focus`` glows.
    Returns how far out each ring ends."""
    if not widths or min(widths) <= 0:
        raise TreeError("每一圈的宽都要大于 0")
    inner, far, edges = r * .875, 0.0, []
    for w in widths:
        far += w / sum(widths) * inner
        edges.append(far)
    thin = max(1.2, r * .0075)
    put(paper, _bark(x, y, r * .945, seed), BARK)
    put(paper, ring(x, y, r * .935), LINE)
    put(paper, ring(x, y, r * .905), CREAM)
    for i in range(len(edges) - 1, -1, -1):
        hot, wide = i + 1 == focus, edges[i] - (edges[i - 1] if i else 0)
        put(paper, ring(x, y, edges[i]), EMBER_DARK if hot else LINE)
        put(paper, ring(x, y, edges[i] - thin), EMBER if hot else (OAK, OAK_DARK)[i % 2])
        n = int(wide / max(11, r * .035)) if grain else 0
        for j in range(1, n + 1):
            at = edges[i] - thin - wide * j / (n + 1)
            if at > r * .03:
                put(paper, ring(x, y, at) - ring(x, y, at - max(1, thin * .45)), EMBER_DARK if hot else "#C18A4A")
    put(paper, oval(x, y, r * .022, sides=16), LINE)
    for turn, start in cracks:
        c, s = math.cos(turn), math.sin(turn)
        at = lambda d, o, c=c, s=s: (x + r * d * c - r * o * s, y + r * d * s + r * o * c)  # noqa: E731
        put(paper, poly([at(start, 0), at(start + (.95 - start) * .55, .012), at(.95, .034), at(.95, -.028), at(start + (.95 - start) * .5, -.006)]), BARK)
    return edges


def dome(paper, x: float, base: float, values: Sequence[float], unit: float, *, focus: int | None = None) -> list[float]:
    """Half a trunk on a table: every ring is exactly ``unit`` times its number wide, with a fine line for each one counted. Returns how
    far the middle of each ring is from the heart."""
    if not values or min(values) <= 0 or unit <= 0:
        raise TreeError("每一圈的数都要大于 0")
    up, far, edges = rect(x - 2000, base - 2000, 4000, 2000), 0.0, []
    for v in values:
        far += v * unit
        edges.append(far)
    half = lambda r: oval(x, base, r, sides=96) & up  # noqa: E731
    put(paper, half(far + 20), BARK)
    put(paper, half(far + 7), CREAM)
    for i in range(len(edges) - 1, -1, -1):
        hot, v = i + 1 == focus, values[i]
        put(paper, half(edges[i]), EMBER_DARK if hot else LINE)
        put(paper, half(edges[i] - 2.6), EMBER if hot else (OAK, OAK_DARK)[i % 2])
        for j in range(1, int(v)):
            at = edges[i] - j * unit
            put(paper, half(at) - half(at - 1.5), EMBER_DARK if hot else "#B98243")
    put(paper, rect(x - far - 34, base, 2 * far + 68, 5), CREAM)
    return [e - v * unit / 2 for e, v in zip(edges, values)]


def trunk(paper, x: float, top: float, foot: float, w: float, color: str = BARK, seed: int = 1) -> None:
    """A standing trunk with the lines of its bark."""
    q, light = random.Random(seed), "#6B4028" if color == BARK else FADE_LINE
    put(paper, poly([(x - w * .5, top), (x + w * .5, top), (x + w * .54, foot), (x - w * .54, foot)]), color)
    marks = []
    for i in range(5):
        a, y = x + (i - 2) * w * .19, top + q.uniform(0, 60)
        while y < foot - 20:
            long = q.uniform(50, 130)
            marks.append(stroke([(a, y), (a + q.uniform(-4, 4), y + long / 2), (a + q.uniform(-3, 3), min(foot, y + long))], max(2, w * .035), fine=2))
            y += long + q.uniform(24, 60)
    put(paper, join(marks), light)


def leaf(x: float, y: float, long: float, turn: float) -> Shape:
    a = math.radians(turn)
    return blob([(0, 0), (long * .3, -long * .2), (long * .68, -long * .16), (long, 0), (long * .68, long * .14), (long * .3, long * .16)], 5).turn(a).move(x, y)


def sapling(paper, x: float, foot: float, high: float, pairs: int = 3) -> None:
    """A young shoot with ``pairs`` of leaves and one on top."""
    bend = [(x, foot), (x + high * .03, foot - high * .4), (x - high * .02, foot - high * .86)]
    put(paper, stroke(bend, max(4, high * .035), smooth=True), LEAF_DARK)
    for i in range(pairs):
        t = .3 + .5 * i / max(1, pairs - 1) if pairs > 1 else .55
        at, long = foot - high * t, high * (.34 - .05 * i)
        for turn, color in ((-28, LEAF), (-152, LEAF_DARK)):
            put(paper, leaf(x + high * .012, at, long, turn), color)
    put(paper, leaf(x - high * .02, foot - high * .84, high * .22, -84), LEAF)


def stumps(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A trunk for each number, cut exactly as high as the number is large, its rings showing on top; the one that matters glows. Returns
    the middle of each and the upper edge of the cut."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TreeError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 6
    wide, tall = min(step * .66, 150), h - 6
    lid = wide * .17
    if wide < 36 or tall * min(values) / most < lid * 2 + 4:
        raise TreeError("木桩太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, top, hot = Print(), x + step * (i - .5), foot - tall * v / most, i == focus
        put(sheet, rect(mid - wide / 2, top + lid, wide, foot - top - lid) | oval(mid, top + lid, wide / 2, lid), BARK if not hot else EMBER_DARK)
        q, marks = random.Random(i), []
        for j in range(5):
            a, b = mid + (j - 2) * wide * .18, top + lid * 2.5 + q.uniform(0, 18)
            while b < foot - 12:
                long = min(q.uniform(24, 64), foot - 5 - b)
                marks.append(rect(a - 1.6, b, 3.2, long))
                b += long + q.uniform(14, 30)
        if marks:
            put(sheet, join(marks), "#6B4028" if not hot else "#8E2C10")
        for k, color in ((1, CREAM), (.86, LINE if not hot else EMBER_DARK), (.82, OAK if not hot else EMBER), (.58, LINE if not hot else EMBER_DARK), (.53, OAK_DARK if not hot else EMBER), (.3, LINE if not hot else EMBER_DARK), (.24, OAK if not hot else EMBER)):
            put(sheet, oval(mid, top + lid, wide / 2 * k, lid * k, sides=36), color)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 6), LEAF_DARK)
    return out


def small(paper, x: float, y: float, r: float, *, on: bool = True) -> None:
    """The round end of a log, or the place where one is missing."""
    for k, color in ((1, BARK if on else FADE_LINE), (.87, CREAM if on else FADE), (.78, LINE if on else FADE), (.72, OAK if on else FADE), (.5, LINE if on else FADE_LINE), (.43, OAK_DARK if on else FADE), (.18, LINE if on else FADE_LINE)):
        if on or k in (1, .87, .5, .43, .18):
            put(paper, oval(x, y, r * k, sides=28), color)


def logs(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` logs in rows, seen from the end; only the first ``lit`` are there. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise TreeError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.0, 200, across)
    if wide < 20:
        raise TreeError("木头太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * .44, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def grown(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One cut for every step, with one ring more each time as far as ``focus``, whose newest ring glows; what has not grown yet is only
    an outline. Returns the middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise TreeError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise TreeError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    most = min(step * .46, h * .48)
    if most < 30:
        raise TreeError("地方太小，看不清年轮；把 box 放大")
    sheets, out = [], []
    for i in range(1, count + 1):
        sheet, mid, r = Print(), x + step * (i - .5), most * (.4 + .6 * i / count)
        middle = y + h - r * 1.04
        if i > now:
            put(sheet, oval(mid, middle, r * .96, sides=48), FADE_LINE)
            put(sheet, oval(mid, middle, r * .96 - 4, sides=48), FADE)
        else:
            slab(sheet, mid, middle, r, [1.0] * (i + 1), focus=i + 1 if i == now else None, grain=False, seed=i)
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    return out


__all__ = ["BARK", "CREAM", "EMBER", "EMBER_DARK", "FADE", "FADE_LINE", "FOREST", "LEAF", "LEAF_DARK", "LINE", "OAK", "OAK_DARK", "Print", "TreeError", "blob", "dome", "grown", "join", "leaf", "logs", "oval", "poly", "put", "rect", "ring", "sapling", "side_by_side", "slab", "small", "stroke", "stumps", "trunk"]
