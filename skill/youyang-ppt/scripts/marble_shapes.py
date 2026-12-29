"""Marbled paper as it is really made: drops of colour on water, then a rake, then a comb.

A drop pushes the others aside and a comb only slides the water along itself, so no colour ever gains or loses area:
what was dropped as 46 parts of 100 is still 46 parts of the finished pattern. ``Bath`` remembers the steps and traces
the edge of every drop through all that came after it, with more points where it was pulled long.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Sequence

import numpy as np
from house_shapes import Scene, area
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Layers = dict[tuple[int, str], list[list[Point]]]
PI, cos, sin = math.pi, math.cos, math.sin

INK, RED, OCHRE, TEAL, CREAM, SKY = "#17264A", "#B8352A", "#DE9C3C", "#2A7478", "#F6EDDC", "#8FB4BE"
PAPER, LABEL, LEATHER, LEATHER_DARK, GOLD = "#F3EAD8", "#FBF5E8", "#6B2A22", "#531E18", "#C99A4B"
COLORS = ((INK, 4), (CREAM, 3), (RED, 2), (TEAL, 3), (OCHRE, 2), (SKY, 1))  # and how many drops of each in a round
PATTERNS = ("stones", "rake", "feather", "comb", "wave", "swirl")


class MarbleError(ValueError):
    """The paper cannot be made like this; the message says what to change."""


def rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def simplify(points: np.ndarray, error: float) -> list[Point]:
    """The same closed line with fewer points, nowhere further off than ``error``."""
    m, keep = len(points), np.zeros(len(points), bool)
    keep[[0, m // 2, m - 1]] = True
    todo = [(0, m // 2), (m // 2, m - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = points[b] - points[a], points[a + 1:b] - points[a]
        long = math.hypot(*d)
        off = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / long if long > 1e-6 else np.hypot(q[:, 0], q[:, 1])
        i = int(off.argmax())
        if off[i] > error:
            keep[a + 1 + i] = True
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return [(float(x), float(y)) for x, y in points[keep]]


class Bath:
    """Drops first, then everything that moves the water."""

    def __init__(self) -> None:
        self.drops: list[tuple[float, float, float, str]] = []
        self.moves: list[Callable[[np.ndarray], np.ndarray]] = []

    # ---------------------------------------------------------------- the steps

    def drop(self, x: float, y: float, r: float, color: str) -> None:
        if self.moves:
            raise MarbleError("要先把颜色都滴完，再动耙子和梳子")
        self.drops.append((x, y, r, color))

    def comb(self, gap: float, pull: float, soft: float, *, along: str = "y", back: bool = False, start: float = 0.0, until: float | None = None) -> None:
        """A row of teeth ``gap`` apart: each pulls the water by ``pull``; with ``back`` every other tooth goes the other way.

        ``until`` is how far across the page the comb has come: past that x the water is as it was.
        """
        u, v = (0, 1) if along == "y" else (1, 0)

        def move(p: np.ndarray) -> np.ndarray:
            near = np.round((p[:, u] - start) / gap)
            push = np.zeros(len(p))
            for j in (-1, 0, 1):
                tooth = start + (near + j) * gap
                way = np.where((near + j) % 2 == 0, 1.0, -1.0) if back else 1.0
                there = 1.0 if until is None or along == "x" else tooth <= until
                push += way * there * pull * np.exp(-np.abs(p[:, u] - tooth) / soft)
            if until is not None and along == "x":  # these teeth travel towards the edge, so they let go before it
                push *= np.clip((until - p[:, 0]) / (2.5 * abs(pull)), 0, 1)
            out = p.copy()
            out[:, v] += push
            return out

        self.moves.append(move)

    def sway(self, height: float, length: float, *, along: str = "y", start: float = 0.0) -> None:
        """The whole sheet pulled into waves."""
        u, v = (0, 1) if along == "y" else (1, 0)

        def move(p: np.ndarray) -> np.ndarray:
            out = p.copy()
            out[:, v] += height * np.sin((p[:, u] - start) * 2 * PI / length)
            return out

        self.moves.append(move)

    def twist(self, x: float, y: float, r: float, turn: float) -> None:
        """A snail: the water turns by ``turn`` in the middle and not at all far away."""
        def move(p: np.ndarray) -> np.ndarray:
            d = p - (x, y)
            a = turn * np.exp(-((np.hypot(d[:, 0], d[:, 1]) / r) ** 1.6))
            c, s = np.cos(a), np.sin(a)
            return np.c_[x + d[:, 0] * c - d[:, 1] * s, y + d[:, 0] * s + d[:, 1] * c]

        self.moves.append(move)

    def needle(self, path: Sequence[Point], r: float, drag: float = 0.9, steps: int = 32) -> None:
        """One needle drawn through the water; what flows in front of it flows back at its sides."""
        line = np.array(path, float)
        far = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
        t = np.linspace(0, far[-1], steps + 1)
        line = np.c_[np.interp(t, far, line[:, 0]), np.interp(t, far, line[:, 1])]

        low, high = line.min(0) - 5 * r, line.max(0) + 5 * r  # further off the water stands still

        def flow(p: np.ndarray, at: np.ndarray, d: np.ndarray) -> np.ndarray:
            q = p - at
            g = np.exp(-(q**2).sum(1) / (2 * r * r))
            s = q[:, 0] * d[1] - q[:, 1] * d[0]
            return np.c_[d[0] * g + s * g * q[:, 1] / r**2, d[1] * g - s * g * q[:, 0] / r**2]

        def move(p: np.ndarray) -> np.ndarray:
            near = ((p > low) & (p < high)).all(1)
            q, out = p[near], p.copy()
            for a, b in zip(line, line[1:]):
                for k in (0.25, 0.75):
                    at, d = a + (b - a) * k, (b - a) * drag / 2
                    q = q + flow(q + flow(q, at, d) / 2, at, d)
            out[near] = q
            return out

        self.moves.append(move)

    # ---------------------------------------------------------------- what it looks like

    def _run(self, rims: Sequence[np.ndarray]) -> list[np.ndarray]:
        """Points on the rim of each drop, carried through everything that came after it, all in one go."""
        ends = np.cumsum([len(rim) for rim in rims])
        p = np.concatenate(rims)
        for j, (x, y, r, _) in enumerate(self.drops):
            if j and ends[j - 1]:  # a drop pushes away those before it
                d = p[:ends[j - 1]] - (x, y)
                p[:ends[j - 1]] = (x, y) + d * np.sqrt(1 + r * r / np.maximum(1e-9, (d * d).sum(1)))[:, None]
        for move in self.moves:
            p = move(p)
        return np.split(p, ends[:-1])

    def edges(self, box: Box | None = None, step: float = 2.4) -> list[np.ndarray]:
        """The outline of every drop in the finished pattern; only what is near ``box`` is traced finely."""
        if not self.drops:
            return []
        rim = lambda i, t: np.c_[self.drops[i][0] + self.drops[i][2] * np.cos(t), self.drops[i][1] + self.drops[i][2] * np.sin(t)]  # noqa: E731
        angles = [np.linspace(0, 2 * PI, 144, endpoint=False) for _ in self.drops]
        lines = self._run([rim(i, t) for i, t in enumerate(angles)])
        for _ in range(10):
            places, middles = [], []
            for t, p in zip(angles, lines):
                q, u = np.roll(p, -1, 0), np.r_[t[1:], t[0] + 2 * PI]
                split = (np.hypot(*(q - p).T) > step) & (u - t > 1e-7)
                if box is not None:
                    low, high, m = np.minimum(p, q), np.maximum(p, q), 30
                    split &= (high[:, 0] > box[0] - m) & (low[:, 0] < box[0] + box[2] + m) & (high[:, 1] > box[1] - m) & (low[:, 1] < box[1] + box[3] + m)
                if len(t) > 60_000:
                    split[:] = False
                places.append(np.nonzero(split)[0] + 1)
                middles.append((t[split] + u[split]) / 2)
            if not any(len(m) for m in middles):
                break
            found = self._run([rim(i, t) for i, t in enumerate(middles)])
            angles = [np.insert(t, where, new) for t, where, new in zip(angles, places, middles)]
            lines = [np.insert(p, where, new, 0) for p, where, new in zip(lines, places, found)]
        return lines

    def depth(self) -> list[int]:
        """A later drop lands either inside an earlier one or beside it: how many it lies in."""
        out = []
        for j, (x, y, _, _) in enumerate(self.drops):
            p, inside = [x, y], 0
            for i in range(j - 1, -1, -1):  # take the drops off the water again, the last one first
                a, b, r, _ = self.drops[i]
                d = math.hypot(p[0] - a, p[1] - b)
                if d <= r:  # the place itself is now covered by drop i; before it, nothing can be said and nothing is needed
                    inside = 1 + out[i]
                    break
                k = math.sqrt(1 - r * r / d / d)
                p = [a + (p[0] - a) * k, b + (p[1] - b) * k]
            out.append(inside)
        return out

    def layers(self, box: Box | None = None, error: float = 0.32) -> Layers:
        """The part inside ``box`` (or all of it), by depth and colour: drops of one depth never touch."""
        out: Layers = {}
        for i, (inside, line) in enumerate(zip(self.depth(), self.edges(box, 2.4 if box else 1.6))):
            part = [(float(x), float(y)) for x, y in line]
            if box:
                part = overlap(part, rect(*box))
            if len(part) > 2 and abs(area(part)) > 1.5:
                shape = simplify(np.array(part), error)
                if len(shape) > 2:
                    out.setdefault((inside, self.drops[i][3]), []).append(shape)
        return out


def stack(*papers: Layers) -> list[str]:
    """One shape for each depth and colour, over all the papers at once; they must not lie on each other."""
    joined: Layers = {}
    for layers in papers:
        for key, shapes in layers.items():
            joined.setdefault(key, []).extend(shapes)
    out = []
    for key in sorted(joined):
        scene = Scene()
        with scene.side_by_side():
            for shape in joined[key]:
                scene.fill(shape, key[1])
        out += scene.paths()
    return out


# ---------------------------------------------------------------- whole papers


def stones(bath: Bath, box: Box, gap: float, *, seed: int = 1, rounds: int = 4, colors: Sequence[tuple[str, int]] = COLORS, size: float = 0.36, jitter: float = 0.34) -> None:
    """Rounds of drops all over ``box``, each round a little smaller, every colour as often as asked."""
    q, (x, y, w, h) = random.Random(seed), box
    places = [(x + (i + 0.5 + (0.5 if j % 2 else 0)) * gap, y + (j + 0.5) * gap * 0.87) for j in range(int(h / gap / 0.87) + 1) for i in range(int(w / gap) + 1)]
    if len(places) * rounds > 700:
        raise MarbleError("颜色滴得太多，会拖慢 PPT；把滴的间距放大")
    bag: list[str] = []
    for k in range(rounds):
        q.shuffle(places)
        for a, b in places:
            if not bag:
                bag = [color for color, many in colors for _ in range(many)]
                q.shuffle(bag)
            bath.drop(a + q.uniform(-1, 1) * gap * jitter, b + q.uniform(-1, 1) * gap * jitter, gap * size * (1 - 0.11 * k) * q.uniform(0.82, 1.18), bag.pop())


def sheet(box: Box, pattern: str = "feather", *, scale: float = 1.0, seed: int = 1, rounds: int = 4, colors: Sequence[tuple[str, int]] = COLORS, ground: str = CREAM, until: float | None = None, error: float = 0.32) -> Layers:
    """A finished paper that fills ``box``, ready for ``stack``; ``scale`` 1 suits a whole page, 0.4 a small sample."""
    return dict(_sheet(tuple(box), pattern, scale, seed, rounds, tuple(map(tuple, colors)), ground, until, error))


@functools.lru_cache(maxsize=64)
def _sheet(box: Box, pattern: str, scale: float, seed: int, rounds: int, colors: tuple[tuple[str, int], ...], ground: str, until: float | None, error: float) -> Layers:
    if pattern not in PATTERNS:
        raise MarbleError(f"花纹要是 {'、'.join(PATTERNS)} 之一")
    x, y, w, h = box
    k, m, bath = scale, 110 * scale, Bath()
    stones(bath, (x - m, y - m * 1.5, w + 2 * m, h + 3 * m), 150 * k, seed=seed, rounds=rounds, colors=colors)
    if pattern != "stones":
        bath.comb(150 * k, 150 * k, 50 * k, back=True, start=x, until=until)
    if pattern in ("feather", "comb", "wave"):
        bath.comb(64 * k, 130 * k, 20 * k, along="x", back=True, start=y, until=until)
    if pattern == "feather":
        bath.comb(66 * k, 62 * k, 19 * k, back=True, start=x + 33 * k, until=until)
    if pattern in ("comb", "wave"):
        bath.comb(34 * k, 44 * k, 10 * k, start=x, until=until)
    if pattern == "wave":
        bath.sway(38 * k, 236 * k, along="x", start=y)
    if pattern == "swirl":
        bath.comb(70 * k, 120 * k, 24 * k, along="x", back=True, start=y)
        r = 118 * k
        for j in range(math.ceil(h / r / 1.9) + 1):
            for i in range(math.ceil(w / r / 2.1) + 1):
                bath.twist(x + r * (0.6 + 2.1 * i + (1.05 if j % 2 else 0)), y + r * (0.6 + 1.9 * j), r * 0.72, 3.1 if (i + j) % 2 else -3.1)
    return {(-1, ground): [rect(*box)], **bath.layers(box, error)}


# ---------------------------------------------------------------- flowers drawn with a needle


def bloom(x: float, y: float, r: float, parts: Sequence[tuple[float, str]], petals: int = 8) -> Bath:
    """One flower: every colour covers its share of the area, the first one outermost. ``r`` is before the needle."""
    if not 1 <= len(parts) <= 6 or any(v <= 0 for v, _ in parts):
        raise MarbleError("一朵花放 1–6 种颜色，每种都要大于 0")
    if not 5 <= petals <= 12:
        raise MarbleError("花瓣 5–12 片")
    bath, total = Bath(), sum(v for v, _ in parts)
    for value, color in parts:
        bath.drop(x, y, r * math.sqrt(value / total), color)
    at = lambda a, d: (x + r * d * cos(a), y + r * d * sin(a))  # noqa: E731
    for i in range(petals):
        a = 2 * PI * i / petals - PI / 2
        bath.needle([at(a, 1.42), at(a, 0.16)], r * 0.68 / petals)
    for i in range(petals):
        a = 2 * PI * (i + 0.5) / petals - PI / 2
        bath.needle([at(a, 0.12), at(a, 1.16)], r * 0.56 / petals, 0.8)
    return bath


def flower(x: float, y: float, r: float, parts: Sequence[tuple[float, str]]) -> Layers:
    """``bloom``, ready for ``stack``. The same shares always give the same flower, so it is traced once and then only sized."""
    k, shapes = r / 260, _flower(tuple((float(v), c) for v, c in parts))
    return {key: [[(x + a * k, y + b * k) for a, b in shape] for shape in many] for key, many in shapes.items()}


@functools.lru_cache(maxsize=64)
def _flower(parts: tuple[tuple[float, str], ...]) -> Layers:
    return bloom(0, 0, 260, parts).layers(error=0.25)


def tulip(x: float, y: float, r: float, colors: Sequence[str]) -> Bath:
    """The marblers' tulip: up to four rings of colour, three petals pulled up from them, and a foot for the stem at ``y + 1.2 r``."""
    if not 2 <= len(colors) <= 4:
        raise MarbleError("一朵郁金香用 2–4 种颜色")
    bath, side, up = Bath(), 0.72, 0.95
    at = lambda a, b: (x + r * a, y + r * b)  # noqa: E731
    for size, color in zip((1.0, 0.70, 0.46, 0.26), colors):
        bath.drop(x, y, r * size, color)
    for w in (-1, 1):
        bath.needle([at(w * 0.40, 0.15), at(w * side, -up)], r * 0.40)
    bath.needle([at(0, 0.1), at(0, -up - 0.12)], r * 0.36)
    for w in (-1, 1):  # the gaps between the petals
        bath.needle([at(w * side * 0.62, -up - 0.9), at(w * 0.30, -0.35)], r * 0.10, 0.95)
    for w in (-1, 0, 1):  # and their tips, with a finer needle each time
        for a, b, low, high, thick in ((0.9, 1.05, 0.25, 0.21, 0.28), (1.0, 1.12, 0.05, 0.45, 0.174), (1.05, 1.2, -0.1, 0.69, 0.10)):
            bath.needle([at(w * side * a, low - up), at(w * side * b, -up - high)], r * thick)
    bath.needle([at(0, 0.5), at(0, 1.18)], r * 0.16, 0.7)
    return bath


# ---------------------------------------------------------------- books


def rosette(scene: Scene, x: float, y: float, r: float, color: str = GOLD) -> None:
    for i in range(6):
        c, s = cos(PI * i / 3), sin(PI * i / 3)
        leaf = [(j / 8, 1) for j in range(9)] + [(1 - j / 8, -1) for j in range(1, 8)]
        scene.fill([(x + r * (0.18 + 0.82 * u) * c - r * 0.24 * sin(PI * u**0.7) * w * s, y + r * (0.18 + 0.82 * u) * s + r * 0.24 * sin(PI * u**0.7) * w * c) for u, w in leaf], color)


def spine(scene: Scene, x: float, y: float, w: float, h: float, *, leather: str = LEATHER, dark: str = LEATHER_DARK, bands: int = 4, flowers: bool = True) -> None:
    """A leather back with raised bands, gold lines and a stamped flower between them."""
    scene.rect(x, y, w, h, leather)
    tall, line = h * 0.036, max(1.4, w * 0.019)
    middles = [y + h * (0.146 + 0.708 * i / max(1, bands - 1)) for i in range(bands)]
    for m in middles:
        scene.rect(x, m - tall / 2, w, tall, dark)
        for edge in (m - tall / 2 - tall * 0.42, m + tall / 2 + tall * 0.30):
            scene.rect(x, edge, w, line, GOLD)
    if flowers:
        for a, b in zip(middles, middles[1:]):
            rosette(scene, x + w / 2, (a + b) / 2, min(w * 0.19, (b - a) * 0.24))


def corners(scene: Scene, x: float, y: float, w: float, h: float, size: float, *, leather: str = LEATHER, dark: str = LEATHER_DARK) -> None:
    """Leather on the two corners of a cover that opens on the right."""
    for way, edge in ((1, y), (-1, y + h)):
        right, put = x + w, lambda a, b, way=way, edge=edge: (x + w - a, edge + way * b)
        scene.fill([put(size, 0), (right, edge), put(0, size)], dark)
        scene.fill([put(size - 4, 0), (right, edge), put(0, size - 4)], leather)
        scene.fill([put(size * 0.91, 0), put(size * 0.887, 0), put(0, size * 0.887), put(0, size * 0.91)], GOLD)


def label(scene: Scene, x: float, y: float, w: float, h: float, color: str = INK) -> None:
    """The pasted title: paper with two printed frames."""
    scene.rect(x + 5, y + 6, w, h, color)
    scene.rect(x, y, w, h, LABEL)
    for inset, line in ((14, 3), (22, 1)):
        for a, b, c, d in ((x + inset, y + inset, w - 2 * inset, line), (x + inset, y + h - inset - line, w - 2 * inset, line), (x + inset, y + inset, line, h - 2 * inset), (x + w - inset - line, y + inset, line, h - 2 * inset)):
            scene.rect(a, b, c, d, color)


def comb_tool(scene: Scene, x: float, y: float, w: float, teeth: int, reach: float, color: str = LEATHER) -> None:
    """The comb itself, teeth down."""
    scene.rect(x, y, w, 16, color)
    scene.rect(x, y + 12, w, 4, LEATHER_DARK)
    for i in range(teeth):
        a = x + w * (i + 0.5) / teeth
        scene.fill([(a - 2.2, y + 16), (a + 2.2, y + 16), (a + 0.6, y + 16 + reach), (a - 0.6, y + 16 + reach)], INK)
