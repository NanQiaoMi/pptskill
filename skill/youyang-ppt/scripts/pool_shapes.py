"""A swimming pool at noon: how far a fingertip has come is the number, and one float on the lane rope is one metre.

``race`` looks down on lanes and puts each fingertip exactly at its number; the water behind is rough, the water
ahead is still. ``soundings`` cuts the pool open and lets every line down as deep as its number. In ``floats`` one
float is one. The net of light is not a pattern: ``Water`` bends rays through a rippled surface and counts where they land.
Everything is flat. Shapes are cut to size here, so nothing needs a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from functools import cache, lru_cache

import numpy as np
from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import pierced, tidy
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Pieces = list[tuple[str, list[list[Point]]]]
PI, cos, sin = math.pi, math.cos, math.sin

DECK, SEAM, SHADE, INK, RED, WINE = "#FBEEDB", "#F3E2CA", "#E5CDB6", "#0B3350", "#C92A17", "#961B0D"
PALE, WATER, DEEP, LINE, FOAM, GLOW = "#74D3DA", "#43BACC", "#1F9ABA", "#0F6E98", "#F4FFFB", "#A6E7E4"
BLUE, NAVY, SKY_BLUE, YELLOW, AMBER, CREAM = "#1B5F9E", "#123F70", "#2D8FC4", "#FFCB3F", "#E9A91F", "#FFF9EC"
WHITE, GROUT, STEEL, DARK_STEEL, AIR = "#FFFFFF", "#D3DFDF", "#A9BCC4", "#8FA6B0", "#DFF2F0"
NIGHT, NIGHT_DECK, NIGHT_SEAM, LAMP = "#0A2238", "#17344B", "#1F4059", "#D9FFF2"
SKINS = (("#E9A97C", "#C97F55"), ("#C98A5E", "#A5673F"), ("#F2C29B", "#D69468"))
PAGE: Box = (0, 0, 1280, 720)


class PoolError(ValueError):
    """The pool cannot be drawn like this; the message says what to change."""


# ---------------------------------------------------------------- cutting and placing


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 16) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def _moved(shapes: Sequence[Sequence[Point]], x: float, y: float, turn: float = 0, size: float = 1, flip: float = 1) -> list[list[Point]]:
    c, s = cos(turn) * size, sin(turn) * size
    return [[(x + u * c - v * flip * s, y + u * s + v * flip * c) for u, v in q] for q in shapes]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    """Lay shapes down, cut off at the edge of ``box``."""
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _steps(values: Sequence[float]) -> Callable[[float], float]:
    """Runs through the values as u goes from 0 to 1."""
    def at(u: float) -> float:
        v = u * (len(values) - 1)
        i = min(len(values) - 2, int(v))
        return values[i] + (values[i + 1] - values[i]) * (v - i)
    return at


def _limb(points: Sequence[Point], widths: Sequence[float], fine: int = 7) -> list[list[Point]]:
    line = curve(list(points), fine, False)
    return [_ribbon(line, _steps(widths)), _oval(*line[0], widths[0] / 2), _oval(*line[-1], widths[-1] / 2, sides=12)]


# ---------------------------------------------------------------- water


_PAD = 160


@lru_cache(maxsize=6)
def _slopes(seed: int, wave: float) -> tuple[np.ndarray, np.ndarray]:
    """How the rippled surface leans at every pixel of the page (and a margin around it)."""
    high, wide = 720 + 2 * _PAD, 1280 + 2 * _PAD
    noise = np.fft.rfft2(np.random.default_rng(seed).standard_normal((high, wide)))
    ky, kx = np.fft.fftfreq(high)[:, None], np.fft.rfftfreq(wide)[None]
    far = np.maximum(np.hypot(kx, ky), 1e-9)
    noise = noise * np.exp(-(np.log(far * wave) ** 2) / 0.36)
    gx, gy = (np.fft.irfft2(noise * 1j * k, (high, wide)) for k in (kx, ky))
    unit = math.sqrt(float((gx**2 + gy**2).mean()))
    return gx / unit, gy / unit


def _contours(field: np.ndarray, level: float, cell: float, small: float) -> list[list[Point]]:
    """Closed lines around everything brighter than ``level``; a hole runs the other way round."""
    field = np.pad(field, 1, constant_values=-9.0)
    up = field > level
    kind = up[:-1, :-1] * 1 + up[:-1, 1:] * 2 + up[1:, 1:] * 4 + up[1:, :-1] * 8
    turns = {1: "LT", 2: "TR", 3: "LR", 4: "RB", 6: "TB", 7: "LB", 8: "BL", 9: "BT", 11: "BR", 12: "RL", 13: "RT", 14: "TL", 5: "LTRB", 10: "TRBL"}
    onward: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    for y, x in zip(*(v.tolist() for v in np.nonzero((kind > 0) & (kind < 15)))):
        side = {"T": (0, y, x), "B": (0, y + 1, x), "L": (1, y, x), "R": (1, y, x + 1)}
        word = turns[int(kind[y, x])]
        for i in range(0, len(word), 2):
            onward[side[word[i]]] = side[word[i + 1]]

    def spot(edge: tuple[int, int, int]) -> Point:
        way, y, x = edge
        a, b = float(field[y, x]), float(field[y, x + 1] if way == 0 else field[y + 1, x])
        t = min(1.0, max(0.0, (level - a) / (b - a)))
        return ((x + t - 1) * cell, (y - 1) * cell) if way == 0 else ((x - 1) * cell, (y + t - 1) * cell)

    out = []
    while onward:
        first, here = next(iter(onward.items()))
        del onward[first]
        ring = [first]
        while here != first and here in onward:
            ring.append(here)
            here = onward.pop(here)
        if len(ring) < 6:
            continue
        points = np.array([spot(e) for e in ring])
        after = np.roll(points, -1, 0)
        area = float((points[:, 0] * after[:, 1] - points[:, 1] * after[:, 0]).sum()) / 2
        if abs(area) < small:
            continue
        points = (points + 0.5 * (np.roll(points, 1, 0) + after)) / 2  # soften the corners of the grid
        half = len(points) // 2
        thin = [*_thinned(points[: half + 1])[:-1], *_thinned(np.vstack([points[half:], points[:1]]))[:-1]]
        if len(thin) > 2:
            out.append([(float(a), float(b)) for a, b in thin])
    return out


def _thinned(points: np.ndarray, slack: float = 0.45) -> list[np.ndarray]:
    """Leave out the points a straight line can do without."""
    keep, jobs = np.zeros(len(points), bool), [(0, len(points) - 1)]
    keep[[0, -1]] = True
    while jobs:
        a, b = jobs.pop()
        if b - a < 2:
            continue
        way, rest = points[b] - points[a], points[a + 1 : b] - points[a]
        long = math.hypot(*way)
        off = np.abs(way[0] * rest[:, 1] - way[1] * rest[:, 0]) / long if long > 1e-6 else np.hypot(rest[:, 0], rest[:, 1])
        i = int(off.argmax())
        if off[i] > slack:
            keep[a + 1 + i] = True
            jobs += [(a, a + 1 + i), (a + 1 + i, b)]
    return list(points[keep])


class Water:
    """One rippled surface over a page. ``wave`` is about how far apart the ripples are, in pixels."""

    def __init__(self, seed: int = 11, wave: float = 120) -> None:
        if not 40 <= wave <= 400:
            raise PoolError("水波的间隔要在 40 到 400 像素之间")
        self.seed, self.wave = seed, wave

    def bend(self, points: Sequence[Point], much: float | Callable[[float, float], float]) -> list[Point]:
        """What lies on the floor, as the surface shows it: every point moved by the lean of the water above it."""
        gx, gy = _slopes(self.seed, self.wave)
        out = []
        for x, y in points:
            i, j = min(max(int(y + _PAD), 0), gx.shape[0] - 1), min(max(int(x + _PAD), 0), gx.shape[1] - 1)
            k = much(x, y) if callable(much) else much
            out.append((x + k * float(gx[i, j]), y + k * float(gy[i, j])))
        return out

    def light(self, rough: np.ndarray | None = None, cell: int = 2) -> tuple[np.ndarray, np.ndarray]:
        """How much light lands on every cell of the floor, seen soft and seen sharp; 1 is even light.

        ``rough`` (720 x 1280, 0 to 1) flattens the ripples. The sun is a disc, so lines have a soft edge; and the eye
        gets used to a bright patch, so the light is weighed against what is around it: knots do not grow into blots.
        """
        gx, gy = _slopes(self.seed, self.wave)
        if rough is not None:
            strength = np.pad(rough, _PAD, mode="edge")
            gx, gy = gx * strength, gy * strength
        far, fine = self.wave / 7.4, 2
        high, wide = gx.shape
        yy, xx = np.arange((high - 1) * fine) / fine, np.arange((wide - 1) * fine) / fine
        y0, x0 = yy.astype(int), xx.astype(int)
        fy, fx = (yy - y0)[:, None], (xx - x0)[None]
        dense = lambda a: (a[y0][:, x0] * (1 - fx) + a[y0][:, x0 + 1] * fx) * (1 - fy) + (a[y0 + 1][:, x0] * (1 - fx) + a[y0 + 1][:, x0 + 1] * fx) * fy  # noqa: E731
        px, py = (xx[None] + far * dense(gx) - _PAD) / cell, (yy[:, None] + far * dense(gy) - _PAD) / cell
        w, h = 1280 // cell + 1, 720 // cell + 1
        inside = (px >= 0) & (px < w) & (py >= 0) & (py < h)
        field = np.bincount(py[inside].astype(int) * w + px[inside].astype(int), minlength=w * h).reshape(h, w) / (cell * fine) ** 2
        ky, kx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
        spread = np.fft.rfft2(field)
        soft = lambda size: np.fft.irfft2(spread * np.exp(-2 * (PI * size / cell) ** 2 * (kx**2 + ky**2)), (h, w))  # noqa: E731
        around = np.maximum(soft(self.wave / 6), 0.35)
        calm = np.ones((h, w)) if rough is None else np.minimum(1.0, np.pad(rough[::cell, ::cell], ((0, 1), (0, 1)), mode="edge") * 1.6)  # still water has no net
        return 1 + (soft(4.6) / around - 1) * calm, 1 + (soft(2.0) / around - 1) * calm

    def net(self, box: Box = PAGE, rough: np.ndarray | None = None, levels: tuple[float, float] = (1.22, 2.05), small: float = 26) -> tuple[list[list[Point]], list[list[Point]]]:
        """The net of light inside ``box``: the soft glow and the bright lines in it."""
        fields, (x, y, w, h) = self.light(rough), box
        yy, xx = np.mgrid[0 : fields[0].shape[0], 0 : fields[0].shape[1]] * 2.0
        inside = (xx >= x) & (xx <= x + w) & (yy >= y) & (yy <= y + h)
        glow, bright = (_contours(np.where(inside, field, 0.0), level, 2, small) for field, level in zip(fields, levels))
        return glow, bright


def _lay_net(paper: Print, net: tuple[list[list[Point]], list[list[Point]]], colors: tuple[str, str], box: Box, place: Callable[[Point], Point] | None = None) -> None:
    """Outlines and holes keep their direction, so they go down as they are."""
    for shapes, color in zip(net, colors):
        kept = [q for q in (overlap([place(p) for p in shape] if place else shape, _rect(*box)) for shape in shapes) if len(q) > 2]
        if kept:
            paper.layers.append((color, kept))


def shine(paper: Print, water: Water, box: Box = PAGE, rough: np.ndarray | None = None, colors: tuple[str, str] = (GLOW, "#EDFFFA"), levels: tuple[float, float] = (1.22, 2.05)) -> None:
    """The net of light on the floor of the pool."""
    _lay_net(paper, water.net(box, rough, levels), colors, box)


def tiles(paper: Print, water: Water, box: Box, size: float, turn: float = 0, start: Point = (0, 0), color: str = "#2FA9C0", much: float = 8, wide: float = 1.6) -> None:
    """The seams between the tiles on the floor, bent by the water."""
    x0, y0, w, h = box
    corners = [(x - start[0], y - start[1]) for x, y in _rect(*box)]
    c, s = cos(turn), sin(turn)
    us, vs = [u * c + v * s for u, v in corners], [v * c - u * s for u, v in corners]
    for one, other, swap in ((us, vs, False), (vs, us, True)):
        for i in range(math.floor(min(one) / size), math.ceil(max(one) / size) + 1):
            line = [(i * size, k * 16.0) for k in range(int(min(other) // 16) - 1, int(max(other) // 16) + 2)]
            points = _moved([[(b, a) for a, b in line] if swap else line], *start, turn)[0]
            run: list[Point] = []
            for p in [*points, (1e9, 0.0)]:
                if x0 - 24 < p[0] < x0 + w + 24 and y0 - 24 < p[1] < y0 + h + 24:
                    run.append(p)
                    continue
                if len(run) > 2:
                    crop(paper, [_ribbon(water.bend(run, much), wide)], color, box)
                run = []


# ---------------------------------------------------------------- lane ropes


def rope(paper: Print, under: Print, water: Water, start: Point, count: int, metre: float, turn: float = 0, thick: float = 6.6, *, drop: Point = (10, 14), shadow: str = DEEP, box: Box = PAGE, every: int = 5) -> list[Point]:
    """A lane rope seen from above: ``count`` floats of one metre each, white and blue by turns of ``every``. Gives their middles.

    Its shadow on the floor goes to ``under``, so that a swimmer can lie between the two.
    """
    if count < 1 or metre < 6:
        raise PoolError("一根泳道线至少一个浮标，一个浮标至少 6 像素长")
    at = lambda k: (start[0] + cos(turn) * metre * k, start[1] + sin(turn) * metre * k)  # noqa: E731
    middles = [at(i + 0.5) for i in range(count)]
    cast = curve([(-0.42 * metre, -thick * 0.8), (0.42 * metre, -thick * 0.8), (0.42 * metre, thick * 0.8), (-0.42 * metre, thick * 0.8)], 4)
    crop(under, [water.bend([(x + drop[0], y + drop[1]) for x, y in _moved([cast], *p, turn)[0]], 4) for p in middles], shadow, box)
    crop(paper, [_ribbon([at(0), at(count)], 2.4)], INK, box)
    half, cut = 0.43 * metre, min(1.8, metre * 0.1)
    body = [(-half, cut - thick), (cut - half, -thick), (half - cut, -thick), (half, cut - thick), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    low = [(-half, thick * 0.28), (half, thick * 0.28), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    lit = _rect(-0.30 * metre, -thick * 0.66, 0.6 * metre, max(1.2, thick * 0.24))
    for which, color, dark, light in ((0, FOAM, "#B9DCE0", WHITE), (1, BLUE, NAVY, "#6FA9D6")):
        mine = [p for i, p in enumerate(middles) if (i // every) % 2 == which]
        for shape, tone in ((body, color), (low, dark), (lit, light)):
            crop(paper, [_moved([shape], *p, turn)[0] for p in mine], tone, box)
    return middles


# ---------------------------------------------------------------- a swimmer seen from above; the leading fingertip is at (0, 0)


def _above(stroke: str, skin: tuple[str, str], cap: tuple[str, str], suit: str, trunks: bool, side: float) -> tuple[Pieces, list[list[Point]]]:
    """The body as it lies in the water, swimming to the right, about 150 long; and the outline for its shadow."""
    out: Pieces = []
    torso = curve([(-47, -17), (-40, -8), (-40, 8), (-47, 17), (-60, 15.5), (-78, 10.5), (-90, 12), (-99, 10), (-103, 0), (-99, -10), (-90, -12), (-78, -10.5), (-60, -15.5)], 6)
    hand = lambda x, y, t, s=1.0: _moved([curve([(0, -3.4), (7, -4.2), (15, -2.6), (18, 0), (14, 2.6), (6, 3.6), (0, 3.2)], 4)], x, y, t, s)[0]  # noqa: E731
    if stroke == "free":
        far = _limb([(-49, 14 * side), (-32, 14 * side), (-16, 9 * side)], [10, 8.6, 6.4]) + [hand(-17.3, 8.7 * side, -0.45 * side)]
        near = _limb([(-49, -14 * side), (-60, -27 * side), (-50, -38 * side)], [10, 9.2, 6.4]) + [hand(-51, -37.6 * side, -0.18 * side, 0.92)]
        legs = _limb([(-98, 6), (-118, 7), (-138, 3), (-151, 5)], [12, 9.5, 7, 5]) + _limb([(-98, -6), (-118, -5), (-137, -8), (-149, -7)], [12, 9.5, 7, 5])
    elif stroke == "breast":
        far = _limb([(-49, 14), (-34, 16), (-17, 9)], [10, 8.6, 6.4]) + [hand(-18, 8.6, -0.42)]
        near = _limb([(-49, -14), (-34, -16), (-17, -9)], [10, 8.6, 6.4]) + [hand(-18, -8.6, 0.42)]
        legs = [q for s in (1, -1) for q in _limb([(-98, 7 * s), (-112, 24 * s), (-130, 17 * s), (-137, 28 * s)], [12, 10.5, 7.5, 5])]
    else:  # float: on the back, arms and legs apart, nothing moves
        far = _limb([(-49, 14), (-40, 32), (-26, 48)], [10, 9, 6.4]) + [hand(-26, 47, 0.75, 0.9)]
        near = _limb([(-49, -14), (-40, -32), (-26, -48)], [10, 9, 6.4]) + [hand(-26, -47, -0.75, 0.9)]
        legs = [q for s in (1, -1) for q in _limb([(-98, 6 * s), (-120, 12 * s), (-140, 17 * s), (-153, 23 * s)], [12.5, 10, 7.4, 6])]
    out += [(skin[0], legs), (skin[0], far), (skin[0], [torso])]
    if stroke != "float":
        out.append((skin[1], [curve([(-46, 17.5), (-58, 16), (-78, 11), (-90, 12.5), (-99, 10.5), (-92, 7), (-78, 6), (-60, 9.5)], 6)]))
    if trunks:
        out.append((suit, [curve([(-86, -12.6), (-86, 12.6), (-100, 13), (-112, 14), (-113, 1.5), (-104, 0), (-113, -1.5), (-112, -14), (-100, -13)], 4)]))
    else:
        back = [(-70, -14), (-78, -11.5), (-90, -12.8), (-100, -9), (-107, -1), (-107, 1), (-100, 9), (-90, 12.8), (-78, 11.5), (-70, 14)]
        inner = [(-73, 5), (-74, 0), (-73, -5)] if stroke != "float" else [(-56, 13), (-54, 6), (-57, 0), (-54, -6), (-56, -13)]
        out.append((suit, [curve([*back, *inner], 5), _ribbon([(-71, -12), (-56, -7), (-43, -9)], 3.6), _ribbon([(-71, 12), (-56, 7), (-43, 9)], 3.6)]))
    if stroke != "float" and trunks:
        out.append((skin[1], [_ribbon(curve([(-52, 1), (-66, 0), (-84, 0)], 5, False), 1.6)]))
    out += [(skin[0], near), (skin[1], [_oval(-37, 0, 7, 8, sides=20)]), (cap[0], [_oval(-31, 0, 12.4, 10.4, sides=30)])]
    if stroke == "float":  # the face looks up at us; the cap is behind it
        out += [(skin[0], [_oval(-34.5, 0, 9.4, 7.8, sides=24)]), (INK, [_oval(-31, -3.4, 2, 2.8, sides=10), _oval(-31, 3.4, 2, 2.8, sides=10), _rect(-31.6, -3, 1.2, 6)]), (skin[1], [_ribbon([(-39.6, -2.2), (-40.2, 0), (-39.6, 2.2)], 1.3)])]
    else:
        out += [(cap[1], [curve([(-42, 5), (-33, 6), (-20, 3), (-22, 8), (-31, 10.4), (-39, 8)], 5)]), (mix(cap[0], WHITE, 0.55), [curve([(-37, -6), (-30, -7.6), (-24, -5), (-30, -5.6)], 4)])]
    whole = [*legs, *far, *near, torso, _oval(-31, 0, 12.4, 10.4)]
    tip = max(p[0] for shape in whole for p in shape)
    shift = lambda shapes: [[(a - tip, b) for a, b in shape] for shape in shapes]  # noqa: E731 - the fingertip exactly at 0
    return [(color, shift(shapes)) for color, shapes in out], shift(whole)


STROKES = ("free", "breast", "float")


def swimmer(paper: Print, water: Water, x: float, y: float, turn: float = 0, size: float = 1, *, stroke: str = "free", skin: int = 0, cap: tuple[str, str] = (RED, WINE), suit: str = INK, trunks: bool = False, side: float = 1, tone: str = WATER, shadow: str = LINE, drop: Point = (24, 34), seed: int = 1, splash: bool = True, box: Box = PAGE) -> None:
    """A swimmer from above. The leading fingertip is exactly at (x, y); ``turn`` is the way they swim. About 150 times ``size`` long."""
    if stroke not in STROKES:
        raise PoolError(f"没有 {stroke} 这种姿势；可用：{'、'.join(STROKES)}")
    q, (body, whole) = random.Random(seed), _above(stroke, SKINS[skin], cap, suit, trunks, side)
    lay = lambda shapes, color: crop(paper, _moved(shapes, x, y, turn, size), color, box)  # noqa: E731
    crop(paper, [water.bend([(a + drop[0], b + drop[1]) for a, b in shape], 7) for shape in _moved(whole, x, y, turn, size)], shadow, box)
    if splash:  # the band of shallow, stirred water along the body
        lay([_oval(-31 - i * 7.2 + q.uniform(-3, 3), q.uniform(-2, 2) + (1 if i % 2 else -1) * (12 + i * 0.45), q.uniform(6, 11), sides=14) for i in range(17)], mix(tone, FOAM, 0.42))
    for color, shapes in body:
        lay(shapes, color)
    if not splash:
        return
    foam = [_oval(-134 - u * 58 + q.uniform(-4, 4), q.uniform(-1, 1) * (11 + u * 13), q.uniform(2.6, 8.2) * (1 - 0.62 * u), sides=12) for u in (q.random() ** 0.8 for _ in range(44))]
    foam += [_oval(-190 - q.uniform(0, 40), q.uniform(-24, 24), q.uniform(1, 2.4), sides=8) for _ in range(12)]
    if stroke == "free":
        foam += [_oval(-32 + q.uniform(-9, 9), -42 * side + q.uniform(-7, 7), q.uniform(1.2, 3.2), sides=8) for _ in range(9)]
    for j in (1, -1):  # the water pushed aside by the head
        line = [(-14, -15 * j), (-24, -24 * j), (-40, -29 * j)] if j != side or stroke == "breast" else [(-8, -10 * j), (-20, -20 * j), (-34, -24 * j)]
        foam.append(_ribbon(curve(line, 7, False), lambda u: 4.6 * sin(PI * min(1, u * 0.9 + 0.1)) + 0.6))
    lay(foam, FOAM)


def wake(paper: Print, x: float, y: float, long: float, turn: float = 0, size: float = 1, half: float = 38, *, seed: int = 2, color: str = FOAM, box: Box = PAGE) -> None:
    """The two lines of ripples that run apart behind a swimmer whose fingertip is at (x, y), ``long`` pixels back."""
    q, lines = random.Random(seed), []
    for k, wide in enumerate((5.0, 3.6, 2.6)):
        first = -(40 + 34 * k) * size
        if long + first < 30:
            continue
        for j in (1, -1):
            n, phase = max(8, int((long + first) / 9)), q.uniform(0, 6)
            line = []
            for i in range(n + 1):
                u = i / n
                a = first - u * (long + first - 2)
                reach = (17 * size + 2 * k) + (half - 17 * size - 9 * k) * (1 - math.exp(-u * (long + first) / (120 + 40 * k)))
                line.append((a, j * reach + 2.6 * sin(a * 0.052 + phase) * min(1, u * 4) + 1.4 * sin(a * 0.021 + phase * 2)))
            i = 0
            while i < n - 4:  # broken into pieces, like light on ripples
                end, fade = min(n, i + q.randint(5, 13)), 1 - 0.55 * i / n
                lines.append(_ribbon(line[i : end + 1], lambda u, f=fade * wide: f * max(0.0, sin(PI * u)) ** 0.7 + 0.3))
                i = end + q.randint(1, 4)
    crop(paper, _moved(lines, x, y, turn), color, box)


# ---------------------------------------------------------------- a swimmer seen from the side, facing right; one unit is one centimetre


Outline = tuple[tuple[Point, ...], tuple[Point, ...]]  # (how far along, how far out) on the front and on the back
_THIGH: Outline = (((0, 9.6), (0.25, 10.4), (0.6, 8.8), (0.88, 7.0), (1, 6.8)), ((0, 10.2), (0.2, 10.4), (0.5, 8.8), (0.85, 6.4), (1, 6.0)))
_SHIN: Outline = (((0, 6.8), (0.07, 7.1), (0.17, 5.5), (0.5, 4.9), (0.88, 3.5), (1, 3.4)), ((0, 6.0), (0.14, 7.0), (0.33, 8.3), (0.58, 6.2), (0.84, 3.7), (1, 3.7)))
_UPPER: Outline = (((0, 5.8), (0.2, 6.3), (0.6, 5.3), (1, 4.5)), ((0, 5.8), (0.25, 6.0), (0.6, 5.4), (1, 4.7)))
_LOWER: Outline = (((0, 4.5), (0.25, 5.0), (0.7, 3.7), (1, 3.0)), ((0, 4.7), (0.2, 5.1), (0.7, 3.6), (1, 2.9)))
_TRUNK: Outline = (((-0.05, 6), (0.08, 9.4), (0.28, 11.2), (0.5, 9.2), (0.74, 8.2), (0.95, 9.4), (1.08, 8.6)), ((-0.05, 6.4), (0.1, 9.2), (0.32, 10.2), (0.6, 7.6), (0.82, 9.6), (1.0, 11.6), (1.12, 9.2)))
_SUIT: Outline = (((0.09, 7.6), (0.17, 10.6), (0.30, 11.5), (0.5, 9.5), (0.74, 8.5), (0.92, 9.8), (0.98, 7.6)), ((0.20, 1.2), (0.30, 6.4), (0.42, 9.6), (0.6, 7.9), (0.82, 9.9), (1.0, 11.9), (1.14, 9.4)))
_FOOT = ((3.4, -2.5), (7.5, 0.6), (13, 3.2), (18.4, 5.4), (20.4, 7.0), (18.6, 8.4), (13.5, 8.2), (7, 6.6), (1, 7.9), (-4, 8), (-6, 5), (-4.2, 0.5), (-3.7, -2.5))
_POINTED = ((-2, -3.6), (3, -3.4), (9, -3.2), (15, -2.4), (20.6, -0.4), (20.4, 1.2), (15, 1.8), (8, 2.2), (3, 4.4), (-1, 4.4), (-3, 3.4))
_HAND = ((-1, -3.0), (4, -3.7), (9, -3.6), (14.5, -2.6), (18, -0.4), (16.5, 1.5), (11, 2.9), (5, 3.7), (-1, 3.0))
_THUMB = ((2, 2.4), (6, 4.6), (10.5, 6.6), (11.4, 5.2), (8, 2.2), (4, 0.6))
_FIST = ((-1, -3.0), (4, -4.0), (8.4, -2.8), (9.6, 1.0), (7.6, 4.6), (2.6, 4.6), (-1, 3.0))


def _along(line: Sequence[Point], outline: Outline) -> list[Point]:
    """An outline laid along a line."""
    n = len(line) - 1

    def at(u: float, v: float) -> Point:
        i = max(0, min(n - 1, int(u * n)))
        (a, b), (c, d) = line[i], line[i + 1]
        t, long = u * n - i, math.hypot(c - a, d - b) or 1.0
        return a + (c - a) * t + (d - b) / long * v, b + (d - b) * t - (c - a) / long * v

    front, back = outline
    long = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
    round_off = lambda pair: 0.55 * (pair[0][1] + pair[1][1]) / 2 / long  # noqa: E731
    end, start = at(front[-1][0] + round_off((front[-1], back[-1])), 0), at(front[0][0] - round_off((front[0], back[0])), 0)
    return curve([start, *(at(u, v) for u, v in front), end, *(at(u, -v) for u, v in reversed(back))], 4)


def _placed(shape: Sequence[Point], at: Point, toward: float, size: float = 1) -> list[Point]:
    return _moved([curve(list(shape), 4)], *at, toward, size)[0]


# Joints in centimetres. Fingertips or soles are at (0, 0), so a figure stands exactly at its number.
# near/far: shoulder is shared; arm = elbow, wrist, way of the hand; leg = knee, ankle, way of the foot.
_POSES: dict[str, dict] = {
    "start": {"shoulder": (16, -67), "middle": (-8, -83), "hip": (-31, -80), "head": (33, -59), "face": 0.98, "arm": ((13, -37), (4, -12), 1.75), "arm2": ((17, -38), (8, -13), 1.75), "leg": ((-1, -48), (-17, -11), 0.10), "leg2": ((-18, -39), (-53, -16), 0.42), "grip": True},
    "glide": {"shoulder": (-73, 3), "middle": (-98, 4), "hip": (-123, 4), "head": (-56, 7), "face": 1.42, "arm": ((-44, 0), (-18, 0), 0.0), "arm2": ((-44, 3), (-18, 2.6), -0.06), "leg": ((-166, 3), (-208, 2), 3.22), "leg2": ((-165, 8), (-206, 9), 3.10)},
    "stroke": {"shoulder": (-71, 4), "middle": (-96, 6), "hip": (-120, 7), "head": (-53, -3), "face": 1.42, "arm": ((-57, 31), (-76, 49), 2.62), "arm2": ((-43, 1), (-18, 0), 0.02), "leg": ((-161, 15), (-200, 1), 3.42), "leg2": ((-161, 13), (-200, 29), 2.86), "breath": True},
    "stand": {"shoulder": (1, -141), "middle": (-1, -117), "hip": (0, -93), "head": (7, -160), "face": 0.0, "arm": ((23, -122), (46, -132), -0.30), "arm2": ((25, -125), (47, -135), -0.30), "leg": ((3, -50), (0, -8), 0.0), "leg2": ((9, -51), (11, -8), 0.0)},
    "tread": {"shoulder": (2, -141), "middle": (-2, -117), "hip": (-4, -93), "head": (8, -160), "face": -0.10, "arm": ((22, -119), (45, -107), 0.15), "arm2": ((-17, -118), (-41, -108), 2.90), "leg": ((25, -63), (12, -23), 1.75), "leg2": ((8, -52), (-27, -30), 2.35)},
}
POSES = tuple(_POSES)


def _beside(pose: str, skin: tuple[str, str], cap: tuple[str, str], suit: str) -> Pieces:
    j, out = _POSES[pose], []

    def leg(joints: tuple, color: str) -> None:
        knee, ankle, way = joints
        thigh, shin = [j["hip"], knee], [knee, ankle]
        long = abs(math.remainder(way - math.atan2(ankle[1] - knee[1], ankle[0] - knee[0]), 2 * PI))  # toes in line with the shin
        out.append((color, [_along(thigh, _THIGH), _along(shin, _SHIN), _oval(*knee, 6.5, sides=18), _placed(_POINTED if long < 0.75 else _FOOT, ankle, way)]))

    def arm(joints: tuple, color: str) -> None:
        elbow, wrist, way = joints
        upper, lower = [j["shoulder"], elbow], [elbow, wrist]
        hand = [_placed(_FIST, wrist, way)] if j.get("grip") else [_placed(_HAND, wrist, way)] + ([] if pose in {"glide", "start"} else [_placed(_THUMB, wrist, way)])
        out.append((color, [_along(upper, _UPPER), _along(lower, _LOWER), _oval(*elbow, 4.5), *hand]))

    arm(j["arm2"], skin[1])
    leg(j["leg2"], skin[1])
    leg(j["leg"], skin[0])
    trunk = curve([j["shoulder"], j["middle"], j["hip"]], 8, False)
    neck = [j["shoulder"], j["head"]]
    out.append((skin[0], [_ribbon(neck, _steps((14, 11, 10))), _along(trunk, _TRUNK)]))
    a, b = trunk[3], j["shoulder"]
    out.append((suit, [_along(trunk, _SUIT), _ribbon([a, (a[0] + (b[0] - a[0]) * 1.1, a[1] + (b[1] - a[1]) * 1.1)], 4)]))
    out.append((SKY_BLUE, [_ribbon(curve([trunk[5], trunk[10], trunk[-1]], 6, False), 3.2)]))
    head = lambda shape: _moved([shape], *j["head"], j["face"])[0]  # noqa: E731
    if j.get("breath"):  # the face is turned towards us, mouth open above the water
        out.append((skin[0], [head(_oval(0, 0, 9.6, 12, sides=28))]))
        out.append((cap[0], [head(curve([(-10.4, 1), (-10.4, -7), (-5, -13.4), (5, -13.4), (10.4, -7), (10.4, 1), (6, -3.4), (0, -4.6), (-6, -3.4)], 5))]))
        out.append((INK, [head(q) for q in (_oval(-4.2, -0.6, 3.3, 2.4, sides=14), _oval(4.2, -0.6, 3.3, 2.4, sides=14), _rect(-9.8, -1.3, 19.6, 1.4))]))
        out.append((WINE, [head(_oval(0, 7, 2.6, 2.0, sides=14))]))
    else:
        out.append((skin[0], [head(curve([(-10, -9), (4, -11), (10, -5), (11.4, -0.6), (14.4, 3.2), (11.4, 4.8), (11.6, 7), (10.4, 10.6), (5, 13), (-3, 11), (-10, 6)], 4))]))
        out.append((cap[0], [head(curve([(-11, 5), (-13.4, -4), (-8, -13), (3, -15), (10.4, -9.6), (11.5, -3.6), (4, -2.6), (-2, 1.4), (-6, 7)], 5))]))
        out.append((cap[1], [head(curve([(-11, 5), (-13.1, -4), (-9, -10), (-6, -2), (-6, 7)], 4))]))
        out.append((INK, [head(_oval(9.2, 0.6, 4, 2.8, sides=16)), head(_ribbon([(-12, -1), (8, 0.4)], 1.7))]))
    arm(j["arm"], skin[0])
    if pose in {"glide", "stroke"}:  # the fingertip exactly at 0
        tip = max(p[0] for _, shapes in out for shape in shapes for p in shape)
        out = [(color, [[(a - tip, b) for a, b in shape] for shape in shapes]) for color, shapes in out]
    return out


def figure(paper: Print, pose: str, x: float, y: float, size: float = 1, turn: float = 0, *, flip: bool = False, line: float | None = None, tone: str = PALE, much: float = 0.24, skin: int = 0, cap: tuple[str, str] = (RED, WINE), suit: str = INK, box: Box = PAGE) -> None:
    """A swimmer from the side. (x, y) is the leading fingertip, or the soles of ``stand`` and ``tread``; ``size`` is pixels per centimetre.

    What lies below the water ``line`` takes on a little of the colour of the water.
    """
    if pose not in _POSES:
        raise PoolError(f"没有 {pose} 这个动作；可用：{'、'.join(POSES)}")
    a, b, w, h = box
    for color, shapes in _beside(pose, SKINS[skin], cap, suit):
        shapes = [[(-u, v) for u, v in q] for q in shapes] if flip else shapes
        placed = _moved(shapes, x, y, turn, size)
        if line is None:
            crop(paper, placed, color, box)
            continue
        crop(paper, placed, color, (a, b, w, line - b))
        crop(paper, placed, mix(color, tone, much), (a, line, w, b + h - line))


# ---------------------------------------------------------------- what lies on the deck, seen from above; the middle is at (0, 0)


def _bar(a: float, b: float, r0: float, r1: float, fine: int = 10) -> list[Point]:
    """A piece of a ring between two angles."""
    turn = [a + (b - a) * i / fine for i in range(fine + 1)]
    return [(r0 * cos(t), r0 * sin(t)) for t in turn] + [(r1 * cos(t), r1 * sin(t)) for t in reversed(turn)]


def _parasol() -> tuple[list[list[Point]], Pieces]:
    k, out = 10, []
    rim = [[(100 * (1 - 0.045 * sin(PI * j / 8)) * cos(t), 100 * (1 - 0.045 * sin(PI * j / 8)) * sin(t)) for j, t in ((j, 0.2 + 2 * PI * (i + j / 8) / k) for j in range(9))] for i in range(k)]
    for i, edge in enumerate(rim):
        base, dark = ((YELLOW, AMBER), (CREAM, "#EFDDC4"))[i % 2]
        out.append((mix(base, dark, max(0.0, min(1.0, 0.5 - 0.62 * cos(0.2 + 2 * PI * (i + 0.5) / k + 2.36)))), [[(0, 0), *edge]]))
    out.append((mix(AMBER, "#B97A10", 0.35), [_ribbon([(0, 0), edge[0]], 1.4) for edge in rim]))
    out += [("#C98C15", [_oval(2, 3, 7.5)]), (CREAM, [_oval(0, 0, 6)])]
    return [[p for edge in rim for p in edge]], out


def _lounger() -> tuple[list[list[Point]], Pieces]:
    at = lambda x, y, w, h: _rect(x - 100, y - 33, w, h)  # noqa: E731
    edge = lambda y: [(8 + i * 12.5 - 100, y - 33 + 1.6 * sin(i * 1.3)) for i in range(11)]  # noqa: E731
    towel = edge(9) + edge(58)[::-1]
    return [at(0, 0, 200, 66)], [
        ("#9FB4BC", [at(x, y, 14, 8) for x in (-4, 176) for y in (2, 56)]), ("#C9D7DA", [at(0, 0, 200, 66)]),
        (WHITE, [at(6 + i * 9.7, 5, 7.2, 56) for i in range(20)]), ("#9FB4BC", [at(138, 0, 3, 66)]), ("#A9BCC0", [[(x + 3, y + 4) for x, y in towel]]),
        (SKY_BLUE, [towel, *(at(x, 11 + i * 4.2, 3.6, 1.6) for x in (6, 131) for i in range(12))]), (FOAM, [at(16 + i * 30, 8.5, 11, 49) for i in range(4)]),
    ]


def _sandals() -> tuple[list[list[Point]], Pieces]:
    sole = [curve([(-30, -9), (-14, -11), (8, -8), (26, -11), (36, -4), (36, 6), (26, 11), (8, 8), (-14, 10), (-30, 8), (-35, 0)], 5)]
    strap = [_ribbon(curve([(25, 0), (12, -9), (-2, -11)], 5, False), 4), _ribbon(curve([(25, 0), (12, 7), (-2, 10)], 5, False), 4), _oval(25, 0, 3, sides=10)]
    both = lambda shapes: _moved(shapes, -3, -13) + _moved(shapes, 5, 13, 0.12, 1, -1)  # noqa: E731
    return both(sole), [("#1C6B99", [[(x + 1, y + 2) for x, y in q] for q in both(sole)]), (SKY_BLUE, both(sole)), (CREAM, both(strap))]


def _ring_buoy(belt: tuple[str, str] = (YELLOW, AMBER)) -> tuple[list[list[Point]], Pieces]:
    around = [_bar(i * PI / 2, (i + 1) * PI / 2 + 0.01, 100, 64) for i in range(4)]
    spots = [0.5 + PI / 2 * i for i in range(4)]
    return around, [
        ("#FFFDF6", around), ("#E4D8C8", [_bar(-0.35, 1.9, 100, 89, 16), _bar(2.6, 5.2, 73, 64, 16)]), (belt[0], [_bar(t - 0.27, t + 0.27, 101, 63) for t in spots]),
        (belt[1], [_bar(t - 0.27, t + 0.27, 101, 89) for t in (spots[0], spots[3])] + [_bar(t - 0.27, t + 0.27, 73, 63) for t in (spots[1], spots[2])]),
    ]


def _block() -> tuple[list[list[Point]], Pieces]:
    """A starting block; the water begins at x = 0."""
    top = _rect(-48, -21, 50, 42)
    return [_rect(-52, -21, 50, 42)], [
        (STEEL, [_rect(-60, -15, 14, 30)]), (WHITE, [top]), ("#C4D3D8", [_rect(-48, 14, 50, 7)]),
        (BLUE, [_rect(-38 + i * 8, -15, 3.4, 28) for i in range(4)]), ("#8CA3AD", [_rect(-2, -21, 4, 42)]),
    ]


def _cap() -> tuple[list[list[Point]], Pieces]:
    """A swimming cap put down to dry, with its goggles."""
    shape = curve([(-34, 6), (-30, -16), (-8, -27), (18, -23), (33, -6), (32, 14), (14, 18), (-4, 13), (-20, 19)], 7)
    lens = [_oval(-14, 34, 9, 6.4, 0.1, 18), _oval(9, 37, 9, 6.4, 0.1, 18)]
    strap = _ribbon(curve([(-23, 33), (-40, 26), (-34, 46), (2, 55), (34, 48), (36, 34), (18, 38)], 7, False), 2.6)
    return [shape, *lens], [(RED, [shape]), (WINE, [curve([(-34, 6), (-20, 19), (-4, 13), (14, 18), (32, 14), (12, 9), (-6, 5), (-22, 10)], 6)]), ("#E27A66", [curve([(-20, -12), (-4, -20), (12, -18), (-4, -14)], 5)]), (SKY_BLUE, [strap, *lens, _ribbon([(-6, 35), (2, 36)], 3)]), (FOAM, [_oval(-16, 32, 3.6, 2, 0.1, 10), _oval(7, 35, 3.6, 2, 0.1, 10)])]


_THINGS: dict[str, tuple[Callable[..., tuple[list[list[Point]], Pieces]], float]] = {  # how, and how far its shadow falls
    "parasol": (_parasol, 0.36), "lounger": (_lounger, 0.12), "sandals": (_sandals, 0.05), "ring": (_ring_buoy, 0.14), "block": (_block, 0.16), "cap": (_cap, 0.10),
}
THINGS = tuple(_THINGS)


@cache
def _thing(name: str) -> tuple[list[list[Point]], Pieces]:
    if name not in _THINGS:
        raise PoolError(f"池边没有 {name}；可用：{'、'.join(THINGS)}")
    return _THINGS[name][0]()


def put(paper: Print, name: str, x: float, y: float, size: float = 1, turn: float = 0, *, shadow: str | None = SHADE, dim: tuple[str, float] | None = None, swap: dict[str, str] | None = None, box: Box = PAGE) -> None:
    """Lay one thing on the deck. The sun stands top left, so every shadow falls to the bottom right.

    ``dim`` is for the night; ``swap`` paints one colour as another, for caps that belong to different people.
    """
    outline, pieces = _thing(name)
    if shadow:
        far = _THINGS[name][1] * 100 * size
        crop(paper, _moved(outline, x + 0.85 * far, y + far, turn, size), shadow, box)
    for color, shapes in pieces:
        color = (swap or {}).get(color, color)
        crop(paper, _moved(shapes, x, y, turn, size), mix(color, *dim) if dim else color, box)


def ladder(paper: Print, water: Water, x: float, y: float, turn: float = 0, size: float = 1, *, shadow: str = SHADE, dim: tuple[str, float] | None = None) -> None:
    """Two rails bent over the edge into the water, which begins at (x, y); the steps under water look bent."""
    tint = lambda c: mix(c, *dim) if dim else c  # noqa: E731
    rails = [_ribbon(curve([(-46, 20 * s), (-20, 20 * s), (12, 20 * s)], 5, False), 7) for s in (1, -1)]
    crop(paper, [water.bend(q, 5) for q in _moved([_rect(8 + i * 17, -20, 7, 40) for i in range(3)], x, y, turn, size)], tint("#B8E4EA"))
    crop(paper, [[(a + 7 * size, b + 9 * size) for a, b in q] for q in _moved(rails, x, y, turn, size)], shadow)
    crop(paper, _moved(rails, x, y, turn, size), tint(DARK_STEEL))
    crop(paper, _moved([_ribbon([(-46, 20 * s - 1.4), (12, 20 * s - 1.4)], 2.6) for s in (1, -1)], x, y, turn, size), tint(WHITE))
    crop(paper, _moved([_oval(-46, 20 * s, 6) for s in (1, -1)], x, y, turn, size), tint("#6E8794"))


def edge(paper: Print, box: Box, wide: float = 14, tile: float = 45, colors: tuple[str, str, str] = (WHITE, GROUT, BLUE)) -> None:
    """The white tiles around a pool and the blue line at the water; ``box`` is the water itself."""
    x, y, w, h = box
    pierced(paper, _rect(x - wide, y - wide, w + 2 * wide, h + 2 * wide), [_rect(*box)], colors[0])
    seams = [_rect(x + i * tile - 1, b, 2, wide - 2) for i in range(int(w / tile) + 1) for b in (y - wide, y + h + 2)]
    seams += [_rect(a, y + i * tile - 1, wide - 2, 2) for i in range(1, int(h / tile) + 1) for a in (x - wide, x + w + 2)]
    for q in seams:
        paper.fill(q, colors[1])
    pierced(paper, _rect(x - 2, y - 2, w + 4, h + 4), [_rect(x + 2, y + 2, w - 4, h - 4)], colors[2])


def paving(paper: Print, box: Box, size: float, turn: float = 0, start: Point = (0, 0), colors: tuple[str, str] = (DECK, SEAM)) -> None:
    """The deck and its seams."""
    paper.rect(*box, colors[0])
    corners = [((x - start[0]) * cos(turn) + (y - start[1]) * sin(turn), (y - start[1]) * cos(turn) - (x - start[0]) * sin(turn)) for x, y in _rect(*box)]
    (a, b), (c, d) = (min(p[0] for p in corners), min(p[1] for p in corners)), (max(p[0] for p in corners), max(p[1] for p in corners))
    lines = [_rect(a, i * size - 1.1, c - a, 2.2) for i in range(math.floor(b / size), math.ceil(d / size) + 1)] + [_rect(i * size - 1.1, b, 2.2, d - b) for i in range(math.floor(a / size), math.ceil(c / size) + 1)]
    crop(paper, _moved(lines, *start, turn), colors[1], box)


# ---------------------------------------------------------------- measured pools


CAPS = ((RED, WINE), (CREAM, "#C9D8DA"), (BLUE, NAVY), (INK, "#07243A"), (YELLOW, AMBER))


def race(paper: Print, values: Sequence[float], total: float, box: Box, *, focus: int | None = None, floats: int = 50, water: Water | None = None, blocks: bool = True) -> list[tuple[float, float]]:
    """Lanes from above, one for each value, ``total`` long. Every fingertip is exactly at its value; the water behind it is rough.

    ``floats`` is how many floats one lane rope has. ``box`` is the water; tiles reach 14 outside, blocks 56 to the left.
    ``focus`` (from 1) wears the red cap. Gives every fingertip as drawn.
    """
    x, y, w, h = box
    count = len(values)
    if not 1 <= count <= 6 or min(values) <= 0 or max(values) > total:
        raise PoolError("要 1–6 条泳道，每个数大于 0，也不能超过泳池的全长")
    lane = h / count
    size = min(lane / 124, w / 640, 1.0)
    if lane < 56 or w / floats < 6:
        raise PoolError("泳道太窄或浮标太密；把图放大，或者让一个浮标代表更多")
    if min(values) / total * w < 62 * size:
        raise PoolError("最小的数太短，泳者放不下；合并掉太小的数，或者把泳池的全长改短")
    water = water or Water(23, max(70.0, min(120.0, lane * 0.85)))
    tips = [(x + w * v / total, y + lane * (i + 0.5)) for i, v in enumerate(values)]
    yy, xx = np.mgrid[0:720, 0:1280].astype(float)
    which = np.clip(((yy - y) // lane).astype(int), 0, count - 1)
    rough = 0.10 + 0.90 / (1 + np.exp(np.clip((xx - np.array([t[0] for t in tips])[which] + 44 * size) / 16, -50, 50)))
    here = lambda a, b: 12 * size * float(rough[min(719, max(0, int(b))), min(1279, max(0, int(a)))])  # noqa: E731
    paper.rect(*box, WATER)
    worn = mix(PALE, WATER, 0.45)
    for a, b in tips:
        r, k = lane / 2 - 5, size / 0.84
        head = [(a - 150 * k, b + r), (a - 90 * k, b + r - 7), (a - 46 * k, b + 20 * k), (a - 28 * k, b), (a - 46 * k, b - 20 * k), (a - 90 * k, b - r + 7), (a - 150 * k, b - r)]
        crop(paper, [[*curve(head, 6, False), (min(x, a - 150 * k), b - r), (min(x, a - 150 * k), b + r)]], worn, box)
    ends = (x + 0.04 * w, x + 0.96 * w)
    crop(paper, [_ribbon(water.bend([(ends[0] + (ends[1] - ends[0]) * i / 140, b) for i in range(141)], here), 12 * size + 1) for _, b in tips], LINE, box)
    crop(paper, [_rect(a - 6 * size, b - 0.23 * lane, 12 * size, 0.46 * lane) for _, b in tips for a in ends], LINE, box)
    shine(paper, water, box, rough, ("#A9EAE6", FOAM))
    crop(paper, [[(x, y), (x + w, y), *((x + w - i * 10, y + 13 + 2.2 * sin(i * 0.7) + 1.4 * sin(i * 1.9)) for i in range(int(w / 10) + 1))], _rect(x, y, 9, h)], DEEP, box)  # the shadow of the edge
    ropes = Print()
    for i in range(1, count):
        rope(ropes, paper, water, (x, y + i * lane), floats, w / floats, 0, max(3.4, 5.4 * size / 0.84), drop=(9, 13), box=box)
    others = [c for c in range(1, len(CAPS))]
    for i, (a, b) in enumerate(tips):
        mine = i + 1 == focus
        wake(paper, a, b, a - x, 0, size, lane / 2 - 18 * size, seed=i + 2, box=box)
        style = {"cap": CAPS[0], "suit": INK, "trunks": False} if mine else {"cap": CAPS[others[i % 4]], "suit": (BLUE, INK, SKY_BLUE)[i % 3], "trunks": i % 2 == 0}
        swimmer(paper, water, a, b, 0, size, stroke="breast" if not mine and i % 3 == 2 else "free", skin=0 if mine else (2, 0, 1)[i % 3], side=-1 if i % 2 else 1, tone=worn, drop=(16 * size, 21 * size), seed=i + 3, box=box, **style)
    paper.layers += ropes.layers
    edge(paper, box, tile=w / 20)
    if blocks:
        for _, b in tips:
            put(paper, "block", x - 8, b, min(0.88 * size, 0.0125 * lane))
    return tips


def winding(paper: Print, count: int, done: int, box: Box, columns: int, *, water: Water | None = None) -> list[Point]:
    """One float is one. A single rope winds through still water with ``done`` floats on it; the rest still lie on the floor.

    Colours change after every five, so they are quick to count. Gives the middle of every float.
    """
    x, y, w, h = box
    rows = math.ceil(count / columns)
    step, lane = w / (columns + 1.6), h / rows
    if not 0 <= done <= count or not 1 <= columns <= 20 or step < 16 or lane < 20:
        raise PoolError("浮标太小或个数不对；一个至少 16 像素长，完成的不能比总数多")
    water = water or Water(7, 130)
    left, thick = x + (w - columns * step) / 2, min(lane * 0.24, step * 0.36)
    spots, line = [], []
    for r in range(rows):
        b, way = y + lane * (r + 0.5), 1 if r % 2 == 0 else -1
        here = min(columns, count - r * columns)
        start = left if way > 0 else left + columns * step
        spots += [(start + way * step * (i + 0.5), b) for i in range(here)]
        line += [(start + way * step * k / 4, b) for k in range(here * 4 + 1)]
        if r < rows - 1:
            a = line[-1][0]
            line += [(a + way * min(0.62 * step, 0.5 * lane) * sin(PI * k / 10), b + lane * (1 - cos(PI * k / 10)) / 2) for k in range(1, 10)]
    drop = (step * 0.16, lane * 0.20)
    bead = curve([(-0.40 * step, -thick), (0.40 * step, -thick), (0.40 * step, thick), (-0.40 * step, thick)], 4)
    crop(paper, [_ribbon(water.bend([(a + drop[0], b + drop[1]) for a, b in line], 5), 3)], DEEP, box)
    with paper.apart():
        for i, (a, b) in enumerate(spots):
            if i < done:
                crop(paper, [water.bend([(p + a + drop[0], q + b + drop[1]) for p, q in bead], 4)], DEEP, box)
            else:  # sunk: only its place on the floor
                paper.fill(water.bend([(p * 0.92 + a, q * 0.92 + b) for p, q in bead], 2.5), LINE, 1)
    paper.fill(_ribbon(line, max(2.0, thick * 0.22)), INK)
    half, cut = 0.43 * step, thick * 0.32
    body = [(-half, cut - thick), (cut - half, -thick), (half - cut, -thick), (half, cut - thick), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    low = [(-half, thick * 0.30), (half, thick * 0.30), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    with paper.apart():
        for i, (a, b) in enumerate(spots[:done]):
            color, dark, light = (FOAM, "#B9DCE0", WHITE) if (i // 5) % 2 == 0 else (BLUE, NAVY, "#6FA9D6")
            for rank, (shape, tone) in enumerate(((body, color), (low, dark), (_rect(-0.28 * step, -0.66 * thick, 0.56 * step, thick * 0.24), light))):
                paper.fill([(p + a, q + b) for p, q in shape], tone, rank)
    return spots


# ---------------------------------------------------------------- the pool cut open


def surface(paper: Print, x0: float, x1: float, line: float, seed: float = 0) -> None:
    """The water line seen from the side: a white rim and the brighter water right under it."""
    xs = [x0 + (x1 - x0) * i / 140 for i in range(141)]
    at = lambda x: line + 2.0 * sin(x * 0.027 + seed) + 1.2 * sin(x * 0.071 + seed * 2)  # noqa: E731
    paper.fill([(x, at(x)) for x in xs] + [(x, at(x) + 8) for x in reversed(xs)], "#8FDFE0")
    paper.fill([(x, at(x) - 3.4) for x in xs] + [(x, at(x)) for x in reversed(xs)], WHITE)


def basin(paper: Print, box: Box, *, floor: float = 58, water: Water | None = None, seed: int = 6) -> None:
    """The water of a cut-open pool: three depths of blue, slanting light, and the lit floor running away from us.

    ``box`` reaches from the water line to the front edge of the floor; ``floor`` is how high the floor is drawn, seen a little from above.
    """
    x, y, w, h = box
    q, wide = random.Random(seed), range(41)
    wave = lambda top, k: [(x + w * i / 40, top + 6 * sin(i * 0.34 + k) + 2.5 * sin(i * 0.8 + 3 * k)) for i in wide]  # noqa: E731
    deep = h - floor
    rays = []
    for i in range(int(w / 104) + 2):
        a, b = x - 70 + i * 104 + q.uniform(-30, 30), q.uniform(8, 30)
        rays.append([(a, y), (a + b, y), (a + 2.1 * b + 0.42 * h, y + h), (a + 0.42 * h - 0.4 * b, y + h)])
    for top, k, tone in ((0.0, 0.0, WATER), (0.34, 1.0, mix(WATER, DEEP, 0.42)), (0.68, 2.2, mix(WATER, DEEP, 0.84))):
        shape = [*wave(y + deep * top, k), (x + w, y + h), (x, y + h)] if top else _rect(*box)
        crop(paper, [shape], tone, box)
        for ray in rays:
            crop(paper, [overlap(shape, ray)], mix(tone, "#B4F0EC", 0.24), box)
    lit_floor(paper, (x, y + deep, w, floor), water)


def lit_floor(paper: Print, ground: Box, water: Water | None = None) -> None:
    """The floor of the pool seen from the side and a little from above, with the net of light lying on it."""
    x, top, w, floor = ground
    paper.rect(*ground, mix(WATER, PALE, 0.35))
    water = water or Water(31, 150)
    # the floor is seen at a low angle: things far away are narrower and closer together
    far = min(720.0, floor * 3.6)
    place = lambda p: (x + w / 2 + (p[0] - 640) * (w / 1280) * (0.92 + 0.30 * p[1] / far), top + floor * max(0.0, p[1] / far) ** 1.2)  # noqa: E731
    _lay_net(paper, water.net((0, 0, 1280, far), small=60), ("#A9EAE6", FOAM), ground, place)


def bottom(paper: Print, profile: Sequence[Point], base: float, ground: str = DECK, thick: float = 14) -> None:
    """The ground under a cut-open pool: everything below ``profile`` down to ``base``, with a layer of white tiles on it."""
    line = list(profile)
    paper.fill([*line, (line[-1][0], base), (line[0][0], base)], ground)
    paper.fill([*line, *((x, y + thick) for x, y in reversed(line))], WHITE)
    for (a, b), (c, d) in zip(line, line[1:]):
        for k in range(1, int((c - a) / 26) + 1):
            x, y = a + k * 26, b + (d - b) * k * 26 / (c - a)
            paper.rect(x - 1, y, 2, thick, GROUT)


def wall(paper: Print, x: float, top: float, low: float, thick: float = 14) -> None:
    """The white tiles of a side wall."""
    paper.rect(x, top, thick, low - top, WHITE)
    for k in range(1, int((low - top) / 26) + 1):
        paper.rect(x, top + 26 * k - 1, thick, 2, GROUT)


def splash(paper: Print, x: float, y: float, wide: float, high: float, seed: int = 1, count: int = 32) -> None:
    """Water thrown up where something breaks the surface: high in the middle, smaller the higher it flies."""
    q, drops = random.Random(seed), []
    for _ in range(count):
        u, v = q.uniform(-1, 1), q.random() ** 1.4
        v *= 1 - abs(u) ** 1.5
        drops.append(_oval(x + u * wide, y - v * high, q.uniform(1.4, 5) * (1 - 0.6 * v), sides=10))
    drops += [_oval(x + u * wide * 0.66, y, wide * (0.38 - 0.14 * abs(u)), 5 - 1.4 * abs(u)) for u in (-1, 0, 1)]
    for q_ in drops:
        paper.fill(q_, WHITE)


def bubbles(paper: Print, path: Sequence[Point], seed: int = 1, count: int = 40, size: float = 5) -> None:
    """The trail of air behind somebody under water; thick at the start of the path, thin at the end."""
    q, line = random.Random(seed), curve(list(path), 12, False)
    spots = []
    for _ in range(count):
        u = q.random() ** 1.7
        x, y = line[int(u * (len(line) - 1))]
        spots.append((x + q.uniform(-1, 1) * size * 2.8, y + q.uniform(-1.4, 0.8) * size * 2.2, q.uniform(0.32, 1.0) * size * (1 - 0.35 * u)))
    for x, y, r in spots:
        paper.fill(_oval(x, y, r, sides=12), "#C9F3F0")
    for x, y, r in spots:
        if r > 2.6:
            paper.fill(_oval(x - r * 0.28, y - r * 0.3, r * 0.36, sides=8), WHITE)


def soundings(paper: Print, depths: Sequence[float], box: Box, *, focus: int | None = None, ground: str = DECK, water: Water | None = None) -> list[tuple[float, float]]:
    """A pool cut open whose floor lies as deep as each number, one scale for all. The water line is the top of ``box``.

    A weighted line hangs from a float to every floor. Gives the middle and the floor of every part.
    """
    x, y, w, h = box
    if not 2 <= len(depths) <= 6 or min(depths) <= 0:
        raise PoolError("要 2–6 段水深，每个数都要大于 0")
    unit, part = h / max(depths), w / len(depths)
    if min(depths) * unit < 34 or part < 90:
        raise PoolError("最浅的一段太浅，画不出水；合并掉太小的数，或者把图放大")
    floors = [y + unit * d for d in depths]
    basin(paper, box, floor=0.1, water=water)
    # floors: tiles in front, a lit strip on top, the ground under them
    for i, bottom in enumerate(floors):
        a = x + i * part
        paper.rect(a - 0.5, bottom, part + 1, y + h - bottom + 14, ground)
    paper.rect(x, y + h, w, 14, WHITE)
    for i, bottom in enumerate(floors):
        a = x + i * part
        paper.rect(a - (7 if i else 0), bottom, part + (14 if i < len(floors) - 1 else 7), 14, WHITE)
        for k in range(1, int(part / 26) + 1):
            paper.rect(a + k * 26 - 1, bottom, 2, 14, GROUT)
        if i and abs(floors[i - 1] - bottom) > 1:  # the step between two floors
            top, low, deeper = min(floors[i - 1], bottom), max(floors[i - 1], bottom), bottom > floors[i - 1]
            paper.rect(a - 14 if deeper else a, top, 14, low - top + 14, WHITE)
            for k in range(1, int((low - top) / 26) + 1):
                paper.rect(a - 14 if deeper else a, top + k * 26 - 1, 14, 2, GROUT)
    for a in (x - 14, x + w):
        paper.rect(a, y - 18, 14, h + 32, WHITE)
        for k in range(int((h + 32) / 26) + 1):
            paper.rect(a, y - 18 + k * 26, 14, 2, GROUT)
    spots = [(x + part * (i + 0.5), bottom) for i, bottom in enumerate(floors)]
    for i, (a, bottom) in enumerate(spots):
        hot = i + 1 == focus
        paper.rect(a - 1.3, y, 2.6, bottom - y - 12, INK)
        for k in range(1, int((bottom - y - 20) / 26) + 1):  # knots, to see how long it is
            paper.fill(_oval(a, y + 26 * k, 2.8, sides=8), INK)
        paper.fill([(a - 5, bottom - 22), (a + 5, bottom - 22), (a + 10, bottom), (a - 10, bottom)], RED if hot else NAVY)
    surface(paper, x, x + w, y)
    for i, (a, _) in enumerate(spots):
        hot = i + 1 == focus
        paper.fill(_oval(a, y, 13, 11, sides=24), RED if hot else FOAM)
        paper.fill([p for p in _oval(a, y, 13, 11, sides=24) if p[1] >= y - 0.01], WINE if hot else BLUE)
    return spots


# ---------------------------------------------------------------- three more places to look from


def along(paper: Print, far: Point, near: Point, thick: float, count: int, *, tone: str = WATER, every: int = 2) -> None:
    """A lane rope seen with the eyes just above the water, running away from us towards ``far`` on the horizon.

    ``near`` is the middle of the first float and ``thick`` its radius there; ``count`` floats, all of one size, get smaller
    as they are farther. Below the middle of the rope we see its image in the water.
    """
    if count < 2 or thick <= 4 or near[1] <= far[1]:
        raise PoolError("这根线要从近处往远处走，至少两个浮标")
    at = lambda k: (far[0] + (near[0] - far[0]) / k, far[1] + (near[1] - far[1]) / k, thick / k)  # noqa: E731
    half = lambda c, u, way: [(c[0] + c[2] * u * cos(t), c[1] - way * c[2] * u * sin(t)) for t in (PI * j / 24 for j in range(25))]  # noqa: E731

    def wavy(shape: list[Point], r: float) -> list[Point]:
        fine = [(a + (c - a) * k / n, b + (d - b) * k / n) for (a, b), (c, d) in zip(shape, [*shape[1:], shape[0]]) for n in [1 + int(math.hypot(c - a, d - b) / 14)] for k in range(n)]
        return [(x + 0.045 * r * sin(y * 14 / (r + 14)) + 0.02 * r * sin(y * 33 / (r + 14)), y) for x, y in fine]

    for i in range(count - 1, -1, -1):
        k = 1 + 0.60 * i
        ends, wire = (at(k), at(k + 0.40)), at(k + 0.60)
        r = ends[0][2]
        if r < 3:
            continue
        color, dark, side = (FOAM, "#B9DCE0", "#D9EDEE") if (i // every) % 2 == 0 else (BLUE, NAVY, "#2F78BA")
        for way in (-1, 1):  # first the image in the water, then the float
            lay = lambda shape, c, way=way, r=r: crop(paper, [shape if way > 0 else wavy(shape, r)], c if way > 0 else mix(c, tone, 0.60))  # noqa: E731
            lay(_hull(half(ends[1], 0.10, way) + half(wire, 0.10, way)), INK)
            lay(half(ends[1], 1, way), dark)
            lay(_hull(half(ends[1], 0.74, way) + half(ends[0], 0.74, way)), side)
            if r > 12:
                lay(_hull(half(at(k + 0.05), 1, way) + half(ends[0], 1, way)), dark)
            lay(half(ends[0], 1, way), color)
            if r > 20:
                lay(half(ends[0], 0.84, way), mix(color, dark, 0.40))
                for j in range(5):  # the blades that break the waves
                    t0, t1 = PI * (j + 0.14) / 5, PI * (j + 0.86) / 5
                    a, b, _ = ends[0]
                    lay([(a + r * u * cos(t), b - way * r * u * sin(t)) for u, t in ((0.32, t0 + 0.12), (0.76, t0), (0.76, (t0 + t1) / 2), (0.76, t1), (0.32, t1 - 0.12))], dark)
                lay(half(ends[0], 0.24, way), color)
        a, b, _ = ends[0]
        rim = lambda reach, low, wide: _ribbon([(a - r * reach + 2 * r * reach * n / 12, b + r * (low + 0.012 * sin(n * 1.7))) for n in range(13)], lambda u: wide * sin(PI * min(1, max(0, u))) ** 0.6 + 0.2)  # noqa: E731, B023
        crop(paper, [rim(1.24, 0.03, max(1.0, r * 0.05))] + ([rim(0.9, 0.15, r * 0.035)] if r > 24 else []), FOAM)


def _hull(points: Sequence[Point]) -> list[Point]:
    points = sorted(set(points))
    def side(ps: Sequence[Point]) -> list[Point]:
        out: list[Point] = []
        for p in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return side(points) + side(points[::-1])


def looking_up(paper: Print, x: float, y: float, r: float, *, size: float = 1.8, turn: float = -0.5, water: Water | None = None) -> None:
    """From the floor of the deep end: the sky is a bright disc in the surface, and somebody floats in it, dark against the light."""
    water = water or Water(5, 300)
    tones = (mix(LINE, DEEP, 0.30), mix(LINE, DEEP, 0.75), mix(DEEP, WATER, 0.6), PALE, "#B9F0EC", "#E9FFF9")
    for k, (reach, tone) in enumerate(zip((1.62, 1.36, 1.16, 1.0, 0.80, 0.42), tones)):
        ring = [(x + r * reach * cos(t), y + r * reach * sin(t)) for t in (2 * PI * i / 150 for i in range(150))]
        crop(paper, [water.bend(ring, 20 - 2 * k)], tone)
    _, whole = _above("float", SKINS[0], CAPS[0], INK, False, 1)
    dark = mix(INK, LINE, 0.25)
    placed = _moved(whole, x + 92 * size * cos(turn), y + 92 * size * sin(turn), turn, size)
    crop(paper, placed, dark)
    crop(paper, _moved([whole[-1]], x + 92 * size * cos(turn), y + 92 * size * sin(turn), turn, size), RED)


def night(paper: Print, line: float, *, water: Water | None = None, lamps: int = 4) -> None:
    """After closing time: a dark deck, and a pool below ``line`` lit from inside. Nobody is in the water."""
    paving(paper, PAGE, 116, 0, (60, line), (NIGHT_DECK, NIGHT_SEAM))
    box = (0, line, 1280, 720 - line)
    water = water or Water(17, 150)
    deep = mix(LINE, NIGHT, 0.30)
    paper.rect(*box, deep)
    gap = 1280 / lamps
    for reach, tone in ((0.96, mix(LINE, DEEP, 0.45)), (0.72, mix(DEEP, WATER, 0.30)), (0.48, mix(WATER, PALE, 0.15)), (0.27, mix(PALE, "#BDF5EC", 0.35))):
        cones = []
        for i in range(lamps):  # light spreads from the wall
            a, far = gap * (i + 0.5), (720 - line) * 1.18 * reach
            cones.append(water.bend([(a - 12, line), *((a + far * 1.02 * sin(t), line + far * cos(t) ** 0.8) for t in (-1.32 + 2.64 * k / 26 for k in range(27))), (a + 12, line)], 14 * reach))
        crop(paper, cones, tone, box)
    shine(paper, water, (0, line, 1280, 720 - line), None, (mix(WATER, PALE, 0.35), mix(PALE, "#BDF5EC", 0.45)), (1.5, 2.9))
    paper.rect(0, line - 16, 1280, 16, "#4E7088")
    for i in range(29):
        paper.rect(i * 45 + 10, line - 16, 2, 16, NIGHT_DECK)
    paper.rect(0, line - 3, 1280, 5, BLUE)
    for i in range(lamps):
        paper.fill([p for p in _oval(gap * (i + 0.5), line + 2, 26, 13, sides=28) if p[1] >= line + 2], WHITE)


def footprints(paper: Print, path: Sequence[Point], count: int, size: float = 1, color: str = "#0F2A40") -> None:
    """Wet feet on the deck, left and right in turn, walking along the path."""
    line = curve(list(path), 14, False)
    sole = [curve([(-13, -4), (-6, -5.4), (1, -3.6), (8, -6.2), (13, -4), (14, 2), (9, 5.4), (0, 3), (-8, 4.6), (-13, 3)], 4)] + [_oval(17.4 - 0.9 * abs(k), -4.4 + 2.5 * (k + 1), 2.3 if k < 0 else 1.7, sides=8) for k in range(-1, 4)]
    for i in range(count):
        j = min(len(line) - 2, int((i + 0.5) / count * (len(line) - 1)))
        (a, b), (c, d) = line[j], line[j + 1]
        turn, side = math.atan2(d - b, c - a), 1 if i % 2 else -1
        crop(paper, _moved(sole, a - side * 11 * size * sin(turn), b + side * 11 * size * cos(turn), turn, size, side), color)


def sideways(paper: Print, chair: float, pole: float, ground: float, size: float = 1) -> None:
    """A deck chair with a towel and a parasol, seen from the side, standing on ``ground``."""
    bar = lambda points, wide: _ribbon([(chair + a * size, ground - b * size) for a, b in points], wide * size)  # noqa: E731
    for q in (bar([(14, 30), (8, 0)], 4), bar([(118, 30), (124, 0)], 4)):
        paper.fill(q, "#9FB4BC")
    for q in (bar([(-4, 32), (104, 32)], 7), bar([(100, 32), (148, 74)], 7)):
        paper.fill(q, WHITE)
    for q in (bar([(-4, 28.4), (104, 28.4)], 2), bar([(102, 29), (151, 71)], 2)):
        paper.fill(q, "#9FB4BC")
    paper.fill(bar([(30, 36.5), (101, 36.5), (140, 71)], 5), SKY_BLUE)
    paper.fill([(chair + a * size, ground - b * size) for a, b in ((30, 39), (36, 39), (35, 14), (27, 15))], SKY_BLUE)
    at = lambda a, b: (pole + a * size, ground - b * size)  # noqa: E731
    paper.fill([at(-2.5, 0), at(2.5, 0), at(2.5, 158), at(-2.5, 158)], "#C9B9A0")
    rib = lambda u, back: [at(*p) for p in (curve([(0, 158), (u * 0.72, 142), (u, 112)], 8, False)[:: -1 if back else 1])]  # noqa: E731
    fringe = lambda a, b: [at(a + (b - a) * j / 6, 112 - 7 * sin(PI * j / 6)) for j in range(1, 6)]  # noqa: E731
    spans = [(-104 + 208 * i / 6, -104 + 208 * (i + 1) / 6) for i in range(6)]
    for i, (a, b) in enumerate(spans):
        paper.fill([*rib(a, False), *fringe(a, b), *rib(b, True)], (AMBER if i >= 4 else YELLOW) if i % 2 == 0 else CREAM)
    paper.fill([at(-104 + 208 * i / 24, 112) for i in range(25)] + [p for a, b in reversed(spans) for p in fringe(a, b)[::-1]], "#D9C39C")
    paper.fill(_oval(*at(0, 160), 4 * size, sides=12), AMBER)


def oblique(paper: Print, box: Box, start: Point, turn: float = -0.30, *, metre: float = 23, lane: float = 150, tip: float = 22, seed: int = 11) -> Callable[[float, float], Point]:
    """A pool seen from above at a slant, with the deck on its left; the first swimmer's fingertip is ``tip`` metres out.

    ``start`` is where the lane rope above the swimmer meets the wall. ``box`` is the part of the page that can show water.
    Gives a function from (along the lane, across the lanes) to the page, for putting things on the deck.
    """
    water, c, s = Water(seed, 132), cos(turn), sin(turn)
    at = lambda a, b: (start[0] + c * a - s * b, start[1] + s * a + c * b)  # noqa: E731
    paper.rect(*PAGE, WATER)
    tiles(paper, water, box, 46, turn, start, mix(WATER, DEEP, 0.8), 9)
    lines = []
    for i in range(-3, 6):
        b = (i + 0.5) * lane
        lines += [_ribbon(water.bend([at(a * 9, b) for a in range(5, 130)], 13), 17), _ribbon(water.bend([at(46, b - 34 + j * 8.5) for j in range(9)], 13), 17)]
    crop(paper, lines, LINE, box)
    shine(paper, water, box)
    crop(paper, [[at(-6, -900), at(-6, 900), *(at(26 + 5 * sin(k * 0.9) + 3 * sin(k * 2.3), 900 - k * 18) for k in range(101))]], DEEP)
    ropes = Print()
    for i in range(-3, 6):
        rope(ropes, paper, water, at(0, i * lane), 46, metre, turn, 8, drop=(20, 30))
    x, y = at(metre * tip, 0.5 * lane + 9)
    wake(paper, x, y, metre * tip - 20, turn, 1.3, 58, seed=4)
    swimmer(paper, water, x, y, turn, 1.32, shadow=mix(DEEP, LINE, 0.6), drop=(30, 46), seed=3)
    paper.layers += ropes.layers
    deck, ground = [at(0, -900), at(0, 900), at(-1500, 900), at(-1500, -900)], Print()
    paving(ground, PAGE, 92, turn, start)
    crop(paper, [deck], DECK)
    for color, shapes in ground.layers[1:]:
        for shape in shapes:
            paper.fill(overlap(shape, deck), color)
    crop(paper, [[at(-26, -900), at(4, -900), at(4, 900), at(-26, 900)]], WHITE)
    crop(paper, [[at(0, -900), at(6, -900), at(6, 900), at(0, 900)]], BLUE)
    crop(paper, [_moved([_rect(-26, i * 46 - 1, 26, 2)], *start, turn)[0] for i in range(-19, 19)], GROUT)
    for i in range(-3, 6):
        put(paper, "block", *at(-18, (i + 0.5) * lane), 1.25, turn)
    return at


def dive_ring(paper: Print, x: float, y: float, size: float = 1, colors: tuple[str, str, str] = (RED, WINE, "#E27A66"), shadow: str | None = LINE) -> None:
    """A heavy ring that sinks, lying flat, seen from the side and a little from above; (x, y) is where it touches the floor."""
    a, b, thick = 46 * size, 17 * size, 13 * size
    top = y - b - thick * 0.45
    band = lambda t0, t1, r0, r1, dy: [(x + a * r0 * cos(t), top + dy + b * r0 * sin(t)) for t in (t0 + (t1 - t0) * i / 24 for i in range(25))] + [(x + a * r1 * cos(t), top + dy + b * r1 * sin(t)) for t in (t1 + (t0 - t1) * i / 24 for i in range(25))]  # noqa: E731
    if shadow:
        for i in range(2):
            paper.fill(band(PI * i, PI * (i + 1) + 0.01, 1.12, 0.62, thick), shadow)
    for i in range(2):
        paper.fill(band(PI * i, PI * (i + 1) + 0.01, 1.0, 0.60, thick * 0.55), colors[1])
    for i in range(2):
        paper.fill(band(PI * i, PI * (i + 1) + 0.01, 1.0, 0.60, 0), colors[0])
    paper.fill(band(PI * 1.12, PI * 1.62, 0.90, 0.80, 0), colors[2])


def adrift(paper: Print, count: int, strung: int, box: Box, *, size: float = 44, water: Water | None = None, seed: int = 3) -> list[Point]:
    """A lane rope that broke: ``strung`` floats still on it, the others loose on the water, every one of them to be counted.

    The rope comes in at the top left of ``box``; loose floats keep a clear gap between each other. Gives the middle of every float.
    """
    if not 0 <= strung <= min(count, 14) or size < 18:
        raise PoolError("还串着的浮标在 0 到 14 个之间，也不能比总数多")
    x, y, w, h = box
    q, water = random.Random(seed), water or Water(7, 150)
    line = curve([(x, y + 0.10 * h), (x + 0.30 * w, y + 0.13 * h), (x + 0.62 * w, y + 0.09 * h), (x + 0.90 * w, y + 0.20 * h), (x + 0.97 * w, y + 0.36 * h)], 40, False)
    lengths = [0.0]
    for p, r in zip(line, line[1:]):
        lengths.append(lengths[-1] + math.dist(p, r))
    spots: list[tuple[float, float, float]] = []
    for i in range(strung):
        far = min((i + 0.6) * size * 1.12, lengths[-1] * 0.98)
        j = next(k for k, v in enumerate(lengths) if v >= far)
        (a, b), (c, d) = line[max(0, j - 1)], line[min(len(line) - 1, j + 1)]
        spots.append((*line[j], math.atan2(d - b, c - a)))
    end = next((k for k, v in enumerate(lengths) if v >= (strung + 0.9) * size * 1.12), len(line) - 1)
    tries, gap = 0, size * 1.42
    while len(spots) < count:
        p = (q.uniform(x + size * 0.7, x + w - size * 0.7), q.uniform(y + size * 0.7, y + h - size * 0.7))
        tries += 1
        if tries > 4000:
            gap, tries = gap * 0.94, 0
            if gap < size * 1.02:
                raise PoolError("水面太小，放不下这么多散开的浮标；放大水面，或者把浮标画小")
        if all(math.dist(p, s[:2]) >= gap for s in spots) and all(math.dist(p, t) >= size * 0.8 for t in line[: end + 1 : 4]):
            spots.append((*p, q.uniform(-1.3, 1.3)))
    half, thick, cut = size * 0.43, size * 0.21, size * 0.07
    body = [(-half, cut - thick), (cut - half, -thick), (half - cut, -thick), (half, cut - thick), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    low = [(-half, thick * 0.30), (half, thick * 0.30), (half, thick - cut), (half - cut, thick), (cut - half, thick), (-half, thick - cut)]
    crop(paper, [water.bend([(a + size * 0.3, b + size * 0.4) for a, b in _moved([curve(_rect(-half, -thick, 2 * half, 2 * thick), 3)], *p[:2], p[2])[0]], 4) for p in spots], DEEP, box)
    paper.fill(_ribbon(line[: end + 1], max(2.0, size * 0.07)), INK)
    with paper.apart():
        for i, (a, b, t) in enumerate(spots):
            color, dark = (FOAM, "#B9DCE0") if i < strung else (BLUE, NAVY)
            paper.fill(_moved([body], a, b, t)[0], color)
            paper.fill(_moved([low], a, b, t)[0], dark, 1)
    return [p[:2] for p in spots]
