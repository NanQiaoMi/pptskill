"""Geometry of a field of parallel lines: what bends is what happened.

Pure functions, no knowledge of styles or materials. A ``Field`` is a set of evenly spaced lines; ``bend`` moves
every point of a line, ``gaps`` push the lines around a block of words like water around a stone, ``cuts`` interrupt
them for one small label, and lines in front can hide the ones behind. A line is a filled ribbon whose weight may
change along the way; all ribbons of one colour are one path.

    field = Field(rows(40, 0, 720), bend=lambda x, y: -swell(x, 640, 90) * 200, gaps=[Gap(120, 300, 420, 120)])
    d = field.path()
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Iterable, Sequence

Point = tuple[float, float]
Ribbon = list[tuple[float, float, float]]  # along, upper edge, lower edge
STEP = 4.0


class FieldError(ValueError):
    """The lines cannot be drawn like this; the message says what to change."""


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def swell(x: float, at: float, wide: float) -> float:
    """One hump, 0–1: exactly 1 at ``at``, flat again well before ``at ± 3 × wide``."""
    return math.exp(-(((x - at) / wide) ** 2))


def curve(knots: Sequence[Point]) -> Callable[[float], float]:
    """A smooth line through the knots that never swings past them (monotone cubic)."""
    if len(knots) < 2 or any(b[0] <= a[0] for a, b in zip(knots, knots[1:])):
        raise FieldError("轮廓至少要两个点，并且从左到右排列")
    slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(knots, knots[1:])]
    lean = [slopes[0], *(0.0 if p * q <= 0 else 2 * p * q / (p + q) for p, q in zip(slopes, slopes[1:])), slopes[-1]]

    def at(x: float) -> float:
        if x <= knots[0][0]:
            return knots[0][1]
        if x >= knots[-1][0]:
            return knots[-1][1]
        low, high = 0, len(knots) - 1
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if knots[middle][0] <= x else (low, middle)
        (x0, y0), (x1, y1) = knots[low], knots[high]
        w = x1 - x0
        t = (x - x0) / w
        return (y0 * (1 + 2 * t) + lean[low] * w * t) * (1 - t) ** 2 + (y1 * (3 - 2 * t) + lean[high] * w * (t - 1)) * t * t

    return at


def plateaus(spans: Sequence[tuple[float, float, float]]) -> Callable[[float], float]:
    """A value per stretch (from, to, value): constant inside its stretch, a soft step in between."""
    knots = sorted(spans)

    def at(x: float) -> float:
        for (_a, b, v), (c, _d, w) in zip(knots, knots[1:]):
            if x <= b:
                return v
            if x < c:
                return v + (w - v) * ease((x - b) / (c - b))
        return knots[-1][2]

    return at


@dataclass(frozen=True)
class Gap:
    """A block of words the lines flow around. ``pad`` is the free paper between the words and the first line.

    ``run`` is how far before and after the words the lines start to part (``math.inf`` keeps them apart up to the
    page edge); ``reach`` is how far above and below they still notice. Both have quiet defaults.
    """

    x: float
    y: float
    w: float
    h: float
    pad: float = 24.0
    run: tuple[float, float] | None = None
    reach: tuple[float, float] | None = None
    split: float | None = None  # lines that start above this height pass above the words

    def push(self, x: float, y: float, above: bool | None = None) -> float:
        """Where a point goes. ``above`` is the side its line belongs to: a restless line must not jump over the words."""
        half = self.h / 2 + self.pad
        middle, run = self.y + self.h / 2, self.run or (max(110.0, 1.7 * half),) * 2
        left, right = self.x - self.pad, self.x + self.w + self.pad
        if x < left:
            open_ = 1.0 if math.isinf(run[0]) else ease(1 - (left - x) / run[0])
        elif x > right:
            open_ = 1.0 if math.isinf(run[1]) else ease(1 - (x - right) / run[1])
        else:
            open_ = 1.0
        if open_ <= 0:
            return y
        split = middle if self.split is None else self.split
        up = y < split if above is None else above
        away = split - y if up else y - split
        need = (split - (middle - half) if up else middle + half - split) * open_
        reach = (self.reach or (3.2 * half,) * 2)[0 if up else 1]
        if away >= reach or need <= 0:
            return y
        power = min(2.0, 0.86 * reach / need)
        if power < 1:
            raise FieldError(f"({self.x:g}, {self.y:g}) 这块字周围太挤，线没有地方让：字放小，或把 reach 放大到 {need * 1.2:.0f} 以上")
        if away >= 0:
            far = away + need * (1 - away / reach) ** power
        else:  # the line wants to be on the other side: press it against the edge, never past half of the free paper
            soft = self.pad / 2 / open_
            far = need + (1 - power * need / reach) * soft * (math.exp(away / soft) - 1)
        return split - far if up else split + far

    def holds(self, x: float, y: float) -> bool:
        return self.x < x < self.x + self.w and self.y < y < self.y + self.h


def rows(count: int, first: float, last: float) -> list[float]:
    return [first + (last - first) * i / max(1, count - 1) for i in range(count)]


def _keep(ribbon: Ribbon, slack: float) -> Ribbon:
    """Fewer points, the same line: drops what is within ``slack`` of a straight run on both edges."""
    if len(ribbon) < 3:
        return ribbon
    kept, stack = {0, len(ribbon) - 1}, [(0, len(ribbon) - 1)]
    while stack:
        a, b = stack.pop()
        (x0, p0, q0), (x1, p1, q1) = ribbon[a], ribbon[b]
        worst, where = slack, 0
        for i in range(a + 1, b):
            x, p, q = ribbon[i]
            k = (x - x0) / (x1 - x0)
            off = max(abs(p - p0 - (p1 - p0) * k), abs(q - q0 - (q1 - q0) * k))
            if off > worst:
                worst, where = off, i
        if where:
            kept.add(where)
            stack += [(a, where), (where, b)]
    return [ribbon[i] for i in sorted(kept)]


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


@dataclass
class Field:
    """Parallel lines across ``span``, one per entry of ``lines`` (its resting height).

    ``bend(x, y)`` is the move of the line that rests at ``y``; ``weight(x, y)`` its thickness. ``hide`` lets lines in
    front (lower on the page) cover the ones behind. ``turn`` draws the same field standing: along runs down the page.
    """

    lines: Sequence[float]
    bend: Callable[[float, float], float] = lambda x, y: 0.0
    weight: Callable[[float, float], float] = lambda x, y: 2.6
    gaps: Sequence[Gap] = ()
    cuts: Sequence[tuple[float, float, float, float]] = ()  # x, y, w, h
    span: tuple[float, float] = (0.0, 1280.0)
    limits: tuple[float, float] = (0.0, 720.0)
    hide: bool = False
    air: float = 1.6  # paper between a line and the one it hides
    turn: bool = False
    slack: float = 0.16
    _ribbons: list[list[Ribbon]] = field(default_factory=list, repr=False)

    def height(self, x: float, y: float) -> float:
        """Where the line that rests at ``y`` passes at ``x``, bend and detours included."""
        out = y + self.bend(x, y)
        for gap in self.gaps:
            out = gap.push(x, out, y < (gap.y + gap.h / 2 if gap.split is None else gap.split))
        return out

    def ribbons(self) -> list[list[Ribbon]]:
        """For every line its visible runs, in the order of ``lines``."""
        if self._ribbons:
            return self._ribbons
        low, high = self.span
        count = max(2, math.ceil((high - low) / STEP))
        xs = [low + (high - low) * i / count for i in range(count + 1)]
        order = sorted(range(len(self.lines)), key=lambda k: -self.lines[k])
        paths = {k: [self.height(x, self.lines[k]) for x in xs] for k in order}
        rest = sorted(self.lines)
        pitch = min((b - a for a, b in zip(rest, rest[1:])), default=12.0)
        horizon = [math.inf] * len(xs)
        found: dict[int, list[Ribbon]] = {}
        for place, k in enumerate(order):
            ys, runs, run = paths[k], [], []
            for i, x in enumerate(xs):
                slope = (ys[min(i + 1, count)] - ys[max(i - 1, 0)]) / (xs[min(i + 1, count)] - xs[max(i - 1, 0)])
                near = min((abs(paths[order[j]][i] - ys[i]) for j in (place - 1, place + 1) if 0 <= j < len(order)), default=pitch)
                squeeze = 1.0 if self.hide else min(1.0, max(0.35, near / math.hypot(1, slope) / pitch))
                half = self.weight(x, self.lines[k]) * squeeze ** 0.8 / 2 * min(3.0, math.hypot(1, slope))
                top, bottom = max(self.limits[0], ys[i] - half), min(self.limits[1], ys[i] + half)
                if self.hide:
                    bottom = min(bottom, horizon[i] - self.air)
                    horizon[i] = min(horizon[i], ys[i] - half)
                shown = bottom - top > 0.25 and not any(a < x < a + w and top < b + h and bottom > b for a, b, w, h in self.cuts)
                if shown:
                    run.append((x, top, bottom))
                if run and (not shown or i == count):
                    if len(run) > 1:
                        runs.append(_keep(run, self.slack))
                    run = []
            found[k] = runs
        self._ribbons = [found[k] for k in range(len(self.lines))]
        return self._ribbons

    def path(self, only: Iterable[int] | None = None) -> str:
        """The chosen lines (all by default) as one path."""
        ribbons, out = self.ribbons(), ""
        for k in range(len(self.lines)) if only is None else only:
            for run in ribbons[k]:
                edge = [(x, top) for x, top, _b in run] + [(x, bottom) for x, _t, bottom in reversed(run)]
                out += "M" + "L".join(f"{_n(y)} {_n(x)}" if self.turn else f"{_n(x)} {_n(y)}" for x, y in edge) + "Z"
        return out

    def check(self) -> None:
        """No line inside any block of words."""
        for gap in self.gaps:
            for runs in self.ribbons():
                for run in runs:
                    for (a, t, b), (c, u, v) in zip(run, run[1:]):
                        if c > gap.x and a < gap.x + gap.w and max(b, v) > gap.y and min(t, u) < gap.y + gap.h:
                            raise FieldError(f"有线穿过 ({gap.x:g}, {gap.y:g}) 这块字：两块字离得太近，或线拱得太高；挪开字，或调 reach")


def wave(x: float, k: float) -> float:
    """An uneasy line, between -1 and 1; neighbours (k, k + 1) move almost together, so they do not tangle."""
    return 0.62 * math.sin(x / 41 + k * 0.23) + 0.38 * math.sin(x / 23 - k * 0.31 + 1)


def relief(rings: Sequence[Sequence[Point]], soft: float = 10.0, cell: float = 2.0, box: tuple[float, float, float, float] = (0, 0, 1280, 720)) -> Callable[[float, float], float]:
    """Closed outlines (a numeral, a hand) as a soft height map, 0 outside and 1 inside; holes by even-odd."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: PLC0415 - only for outlines

    x0, y0, w, h = box
    size = (math.ceil(w / cell) + 1, math.ceil(h / cell) + 1)
    sheet = Image.new("1", size)
    for ring in rings:
        one = Image.new("1", size)
        ImageDraw.Draw(one).polygon([((x - x0) / cell, (y - y0) / cell) for x, y in ring], fill=1)
        sheet = ImageChops.logical_xor(sheet, one)
    data = sheet.convert("L").filter(ImageFilter.GaussianBlur(soft / cell / 2)).load()

    def at(x: float, y: float) -> float:
        u, v = (x - x0) / cell, (y - y0) / cell
        if not (0 <= u < size[0] - 1 and 0 <= v < size[1] - 1):
            return 0.0
        i, j = int(u), int(v)
        s, t = u - i, v - j
        return ((data[i, j] * (1 - s) + data[i + 1, j] * s) * (1 - t) + (data[i, j + 1] * (1 - s) + data[i + 1, j + 1] * s) * t) / 255

    return at


# Outlines the field can rise into: share of the width, share of the height. Everyday shapes, no subject of its own.
SKYLINES: dict[str, tuple[Point, ...]] = {
    "mountain": ((0, 0.10), (0.10, 0.20), (0.22, 0.46), (0.28, 0.42), (0.36, 0.62), (0.46, 1.0), (0.52, 0.86), (0.57, 0.90), (0.66, 0.52), (0.72, 0.56), (0.82, 0.28), (0.92, 0.16), (1, 0.08)),
    "wave": ((0, 0.08), (0.18, 0.16), (0.36, 0.42), (0.50, 0.82), (0.57, 1.0), (0.615, 0.92), (0.64, 0.50), (0.68, 0.24), (0.76, 0.14), (0.86, 0.20), (1, 0.10)),
    "hand": ((0, 0.0), (0.12, 0.05), (0.20, 0.36), (0.25, 0.42), (0.30, 0.22), (0.34, 0.22), (0.39, 0.84), (0.42, 0.88), (0.45, 0.80), (0.475, 0.44), (0.50, 0.90), (0.53, 1.0), (0.56, 0.90), (0.585, 0.46), (0.61, 0.86), (0.64, 0.93), (0.67, 0.82), (0.695, 0.40), (0.72, 0.66), (0.745, 0.72), (0.77, 0.62), (0.82, 0.20), (0.90, 0.03), (1, 0.0)),
    "drop": ((0, 0.05), (0.14, 0.13), (0.22, 0.04), (0.30, 0.24), (0.37, 0.04), (0.42, 0.10), (0.455, 0.34), (0.485, 0.92), (0.5, 1.0), (0.515, 0.92), (0.545, 0.34), (0.58, 0.10), (0.63, 0.04), (0.70, 0.24), (0.78, 0.04), (0.86, 0.13), (1, 0.05)),
    "roofs": ((0, 0.1), (0.08, 0.1), (0.084, 0.42), (0.1033, 0.487), (0.1207, 0.533), (0.138, 0.58), (0.1553, 0.627), (0.1727, 0.673), (0.19, 0.72), (0.2073, 0.673), (0.2247, 0.627), (0.242, 0.58), (0.2593, 0.533), (0.2767, 0.487), (0.296, 0.42), (0.3, 0.1), (0.34, 0.1), (0.344, 0.58), (0.3717, 0.667), (0.3973, 0.733), (0.423, 0.8), (0.4487, 0.867), (0.4743, 0.933), (0.5, 1), (0.5257, 0.933), (0.5513, 0.867), (0.577, 0.8), (0.6027, 0.733), (0.6283, 0.667), (0.656, 0.58), (0.66, 0.1), (0.7, 0.1), (0.704, 0.36), (0.7233, 0.42), (0.7407, 0.46), (0.758, 0.5), (0.7753, 0.54), (0.7927, 0.58), (0.81, 0.62), (0.8273, 0.58), (0.8447, 0.54), (0.862, 0.5), (0.8793, 0.46), (0.8967, 0.42), (0.916, 0.36), (0.92, 0.1), (1, 0.1)),
    "pulse": ((0, 0.12), (0.20, 0.12), (0.26, 0.24), (0.32, 0.12), (0.38, 0.12), (0.41, 0.0), (0.46, 1.0), (0.51, 0.0), (0.55, 0.12), (0.62, 0.12), (0.70, 0.36), (0.78, 0.12), (1, 0.12)),
    "face": ((0, 0.42), (0.07, 0.64), (0.14, 0.84), (0.21, 0.92), (0.26, 0.90), (0.292, 0.79), (0.306, 0.77), (0.322, 0.80), (0.335, 0.79), (0.36, 0.90), (0.39, 1.10), (0.418, 1.27), (0.434, 1.31), (0.447, 1.24), (0.456, 1.08), (0.466, 1.02), (0.478, 1.05), (0.490, 1.115), (0.500, 1.09), (0.5075, 1.02), (0.516, 1.055), (0.527, 1.085), (0.538, 1.03), (0.552, 0.93), (0.575, 0.98), (0.598, 1.03), (0.622, 0.98), (0.648, 0.82), (0.675, 0.60), (0.71, 0.46), (0.76, 0.42), (0.82, 0.47), (0.90, 0.60), (1, 0.70)),
}


def skyline(name: str, left: float = 0.0, width: float = 1280.0, tall: float = 1.0, soft: float = 0.004) -> Callable[[float], float]:
    """One of the outlines as a height over x, ``tall`` at its top. ``soft`` rounds it off (share of the width)."""
    if name not in SKYLINES:
        raise FieldError(f"没有这种轮廓；可用：{'、'.join(SKYLINES)}")
    top = max(v for _u, v in SKYLINES[name])
    return smooth(curve([(left + u * width, v / top * tall) for u, v in SKYLINES[name]]), left, width, soft * width)


def smooth(shape: Callable[[float], float], left: float, width: float, soft: float) -> Callable[[float], float]:
    """The same height, rounded off over ``soft`` pixels; sampled once, so it is cheap to ask."""
    if soft <= 0:
        return shape
    step = max(1.0, soft / 3)
    first, count = left - 3 * step, math.ceil(width / step) + 7
    raw = [shape(first + (i - 9) * step) for i in range(count + 18)]
    bell = [math.exp(-(((i - 9) * step / soft) ** 2) / 2) for i in range(19)]
    table = [sum(a * b for a, b in zip(raw[i:], bell)) / sum(bell) for i in range(count)]

    def at(x: float) -> float:
        place = max(0.0, min(count - 1.001, (x - first) / step))
        i = int(place)
        return table[i] + (table[i + 1] - table[i]) * (place - i)

    return at
