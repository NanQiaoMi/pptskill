"""Bamboo basketry: split strips that hold because each goes over one and under the next.

One strip is one. ``tray`` has as many ends round its edge as the number, ``Basket`` grows by one round for each,
``mat`` is as wide as its strips are many, and a ``sieve`` has one hexagonal hole for each. ``over`` alone decides
which strip lies on top, seen from outside or from inside, so no weave can come out wrong. Green strips are fresh,
yellow ones are already dry, dark ones bind the edge. Everything is flat: thickness is shown by a few tones.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

NIGHT, PAPER, INK, GREEN, MUTED = "#17382F", "#E6EBDD", "#1D2F28", "#2F6B2C", "#50625A"
CREAM, SPROUT, MEADOW = "#F6E8C0", "#C9DDA0", "#B7D28A"
SHADE, SHADOW, GAP, DEEP = "#CDD6C3", "#A9B79E", "#2B1C0D", "#0E2620"
TONES = {  # from where a strip dives under another to where it shines
    "weft": ("#7E5D27", "#C9A052", "#EACB85", "#F9E9BC"),
    "stake": ("#6B4A1E", "#B18238", "#D6A859", "#EFCF8E"),
    "fresh": ("#2C4D1E", "#5C8A34", "#8DB955", "#CBE296"),
    "dark": ("#24160E", "#4A2E1C", "#6B452B", "#A0714A"),
}
WEAVES = ("plain", "twill")


class BasketError(ValueError):
    """It cannot be woven like this; the message says what to change."""


def tone(kind: str, light: float, steps: int = 8) -> str:
    """The colour of a strip, ``light`` 0–1; only a few steps, so that shapes of one colour can be joined."""
    at = round(max(0.0, min(1.0, light)) * steps) / steps * 2.6
    colors, i = TONES[kind], min(2, int(at))
    return mix(colors[i], colors[i + 1], at - i)


def over(i: int, j: int, weave: str = "plain") -> bool:
    """Whether crosswise strip ``j`` lies on top of upright strip ``i``; ``twill`` goes over two and under two."""
    if weave not in WEAVES:
        raise BasketError(f"编法只有 {'、'.join(WEAVES)}")
    return (i + j) % 2 == 0 if weave == "plain" else (i + j) % 4 < 2


class Layers:
    """Shapes sorted by how high they lie; things that do not touch may share ranks and so become fewer shapes."""

    def __init__(self, steps: int = 8, box: Box | None = None, turn: tuple[float, float, float] | None = None) -> None:
        """``box`` cuts everything off at its edge; ``turn`` is an angle in degrees and the point to turn round."""
        self.steps, self.window, self.found = steps, _rect(*box) if box else None, {}
        a = math.radians(turn[0]) if turn else 0.0
        self.turn = (cos(a), sin(a), turn[1], turn[2]) if turn else None

    def put(self, rank: float, color: str, *shapes: Sequence[Point]) -> None:
        for q in shapes:
            if self.turn:
                c, k, x, y = self.turn
                q = [(x + (a - x) * c - (b - y) * k, y + (a - x) * k + (b - y) * c) for a, b in q]
            q = overlap(list(q), self.window) if self.window else q
            if len(q) > 2:
                self.found.setdefault((rank, color), []).append(q)

    def lay(self, rank: float, kind: str, light: float, *shapes: Sequence[Point]) -> None:
        self.put(rank, tone(kind, light, self.steps), *shapes)

    def onto(self, paper: Print) -> None:
        for (_, color), shapes in sorted(self.found.items(), key=lambda q: q[0]):
            for q in shapes:
                paper.fill(q, color)


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    return [(x + a * cos(2 * PI * i / sides), y + (b or a) * sin(2 * PI * i / sides)) for i in range(sides)]


# ---------------------------------------------------------------- a basket, seen a little from above


class Basket:
    """A round basket standing at ``(x, y)``: ``rounds`` strips laid round ``stakes`` upright ones, one ``pitch`` high each."""

    def __init__(
        self, x: float, y: float, foot: float, mouth: float, pitch: float, rounds: int, stakes: int = 36, *, full: int | None = None,
        tilt: float = 25, seed: int = 1, fresh: Sequence[int] = (), part: dict[int, tuple[float, float]] | None = None, fine: bool = True,
    ) -> None:
        if isinstance(stakes, bool) or stakes < 12 or stakes % 2:
            raise BasketError("经篾要是 12 根以上的偶数，一圈才合得拢")
        if isinstance(rounds, bool) or not isinstance(rounds, int) or not 1 <= rounds <= 60:
            raise BasketError("一只篮子编 1–60 圈；再多就数不清了")
        if min(foot, mouth, pitch) <= 0 or not 5 <= tilt <= 60:
            raise BasketError("篮子的底、口和一圈的高都要大于 0，俯视 5–60 度")
        self.x, self.y, self.foot, self.mouth, self.pitch, self.rounds, self.stakes = x, y, foot, mouth, pitch, rounds, stakes
        self.high, self.up, self.flat = (full or rounds) * pitch, cos(math.radians(tilt)), sin(math.radians(tilt))
        self.step, self.fresh, self.part, self.fine = 2 * PI / stakes, set(fresh), part or {}, fine
        q = random.Random(seed)
        self._stake = [q.uniform(-0.08, 0.08) for _ in range(stakes)] if fine else [0.0] * stakes
        self._row = [q.uniform(-0.09, 0.09) for _ in range(rounds + 2)] if fine else [0.0] * (rounds + 2)
        self._off = [q.uniform(-0.05, 0.05) * self.step for _ in range(stakes)]
        self.puff = mouth * 0.012

    # the form

    def radius(self, z: float) -> float:
        u = z / self.high
        r = self.foot + (self.mouth - self.foot) * u + 0.12 * self.foot * sin(PI * min(1, max(0, u))) * (1 - 0.35 * u)
        return r - ((1 - u * 9) ** 2 * self.foot * 0.07 if u < 1 / 9 else 0)

    def at(self, r: float, turn: float, z: float) -> Point:
        return self.x + r * cos(turn), self.y + r * sin(turn) * self.flat - z * self.up

    @property
    def top(self) -> float:
        return self.rounds * self.pitch

    def _slope(self, z: float) -> float:
        return (self.radius(z + 1) - self.radius(z - 1)) / 2

    def _light(self, turn: float, z: float) -> tuple[float, float]:
        """How far the outside turns towards us, and how much light from the upper left falls on it."""
        d = self._slope(z)
        h = math.hypot(1, d)
        return (sin(turn) * self.up - d * self.flat) / h, (-0.62 * cos(turn) + 0.52 * sin(turn) - 0.59 * d) / h

    def _on(self, j: int, turn: float) -> bool:
        if j not in self.part:
            return j < self.rounds
        a, b = self.part[j]
        return (turn - a) % (2 * PI) <= b - a

    def _quad(self, a: float, b: float, low: float, high: float, off: float | Callable[[float], float] = 0.0, cuts: int = 1) -> list[Point]:
        push = off if callable(off) else (lambda _: off)
        turns = [a + (b - a) * i / cuts for i in range(cuts + 1)]
        up, down = self.radius(high), self.radius(low)
        return [self.at(up + push(t), t, high) for t in turns] + [self.at(down + push(t), t, low) for t in turns[::-1]]

    def _seen(self, a: float, b: float, z: float, inside: bool) -> list[tuple[float, float]]:
        edge = math.asin(max(-1.0, min(1.0, self._slope(z) * self.flat / self.up)))
        low, high = (PI - edge, 2 * PI + edge) if inside else (edge, PI - edge)
        parts = ((max(a + k, low), min(b + k, high)) for k in (-2 * PI, 0, 2 * PI))
        return [(p, q) for p, q in parts if q - p > 1e-3]

    def _hidden(self, turn: float, z: float) -> bool:
        x, y = self.at(self.radius(z), turn, z)
        top = max([self.rounds - 1, *self.part]) * self.pitch + self.pitch
        room = self.radius(top) ** 2 - (x - self.x) ** 2
        return room > 0 and y - self.pitch * 1.2 > self.y + math.sqrt(room) * self.flat - top * self.up

    # the parts, from back to front

    def wall(self, layers: Layers, inside: bool, base: float = 0.0) -> None:
        """The far wall seen from inside, or the near one from outside."""
        pitch, step, side = self.pitch, self.step, -1 if inside else 1
        for j in range(max([self.rounds - 1, *self.part]) + 1):
            z = (j + 0.5) * pitch
            low, high, row = z - pitch * 0.44, z + pitch * 0.44, "fresh" if j in self.fresh else "weft"
            gaps: list[tuple[float, float]] = []
            for i in range(self.stakes):
                turn = (i + 0.5) * step
                if inside and self._hidden(turn, z):
                    continue
                lit = self._light(turn, z)[1]
                light = 0.40 + 0.44 * lit if not inside else (0.30 - 0.30 * lit) * (0.45 + 0.55 * z / self.high) + 0.10
                here, w = turn + self._off[i], step * 0.31
                if not self._on(j, turn):
                    for a, b in self._seen(here - w, here + w, z, inside):
                        layers.lay(base + 0.1, "stake", light - 0.20, self._quad(a, b, z - pitch * 0.52, z + pitch * 0.52))
                    continue
                for a, b in self._seen(turn - step / 2, turn + step / 2, z, inside):
                    if gaps and abs(gaps[-1][1] - a) < 1e-6 and gaps[-1][1] - gaps[-1][0] < step * 1.9:
                        gaps[-1] = (gaps[-1][0], b)
                    else:
                        gaps.append((a, b))
                above, own = over(i, j) != inside, light + self._row[j]
                bend = lambda t, c=turn, s=1 if over(i, j) else -1: self.puff * s * cos(PI * (t - c) / step)  # noqa: E731
                if above:
                    for a, b in self._seen(turn - step / 2, turn + step / 2, z, inside):
                        layers.lay(base + 0.2, row, own, self._quad(a, b, low, high, bend, 2))
                        if self.fine:
                            layers.lay(base + 0.3, row, own - 0.17, self._quad(a, b, low, low + pitch * 0.17, bend))
                    for a, b in self._seen(turn - step * 0.42, turn + step * 0.42, z, inside):
                        layers.lay(base + 0.4, row, own + 0.24, self._quad(a, b, high - pitch * 0.30, high - pitch * 0.10, bend))
                    continue
                for a, b in self._seen(turn - step * 0.5, turn + step * 0.5, z, inside):  # the strip goes under: only its shaded ends show
                    layers.lay(base + 0.5, row, own - 0.46, self._quad(a, b, low, high, bend))
                light += self._stake[i]
                for a, b in self._seen(here - w, here + w, z, inside):
                    layers.lay(base + 0.6, "stake", light, self._quad(a, b, z - pitch * 0.56, z + pitch * 0.56, self.puff * side))
                    if self.fine:
                        layers.lay(base + 0.7, "stake", light - 0.34, self._quad(a, b, z - pitch * 0.56, z - pitch * 0.40, self.puff * side))
                for a, b in self._seen(here + w * 0.15, here + w * 0.62, z, inside):
                    layers.lay(base + 0.8, "stake", light + 0.26, self._quad(a, b, z - pitch * 0.36, z + pitch * 0.42, self.puff * side))
            for a, b in gaps:
                layers.put(base, GAP, self._quad(a, b, z - pitch * 0.54, z + pitch * 0.54))

    def floor(self, layers: Layers, base: float = 0.0) -> None:
        """The bottom, a plain square weave."""
        m, r = max(6, self.stakes * 2 // 5), self.foot * 0.90
        w, ring = 2 * r / m, _oval(0, 0, r, sides=40)
        flat = lambda q: [(self.x + x, self.y + y * self.flat) for x, y in q]  # noqa: E731
        layers.put(base, GAP, flat(_oval(0, 0, self.radius(0) * 1.004)))
        for u in range(m):
            for v in range(m):
                x, y = -r + (u + 0.5) * w, -r + (v + 0.5) * w
                if math.hypot(x, y) > r + w:
                    continue
                across, h = over(u, v), w * 0.36
                piece = overlap(_rect(x - w * 0.58, y - h, w * 1.16, 2 * h) if across else _rect(x - h, y - w * 0.58, 2 * h, w * 1.16), ring)
                layers.lay(base + 0.1, "weft" if across else "stake", 0.34 - 0.12 * x / r, flat(piece))

    def ends(self, layers: Layers, near: bool, long: Callable[[int], float], bend: Callable[[int], float], base: float = 0.0, skip: Sequence[int] = ()) -> None:
        """Upright strips that nothing holds down yet: they lean out over the last round."""
        half = sorted((i for i in range(self.stakes) if (sin((i + 0.5) * self.step) > 0) == near and i not in skip), key=lambda i: sin((i + 0.5) * self.step))
        beside = [i for i in half if abs(cos((i + 0.5) * self.step)) > 0.68]
        for i in half:
            rank = (beside.index(i) // 2 + (0 if near else 1)) / 100 if i in beside else (0.4 if near else 0.0)
            self.end(layers, i, long(i), bend(i), base + rank)

    def end(self, layers: Layers, i: int, long: float, bend: float, rank: float, start: float | None = None) -> None:
        turn = (i + 0.5) * self.step
        if start is None:  # over the last round: it goes on from the strip below; under it: it comes up behind the edge
            j = max([self.rounds - 1, *(q for q in self.part if self._on(q, turn))])
            start = (j + 1) * self.pitch - self.pitch * (0.06 if over(i, j) == (self._light(turn, j * self.pitch)[0] > 0) else 0.30)
        r, z, lean, cuts, axis = self.radius(start), start, math.atan(self._slope(start)), 10, []
        for u in range(cuts + 1):
            axis.append((r, z))
            q = lean + bend * ((u + 0.4) / cuts) ** 1.3
            r, z = r + long / cuts * sin(q), z + long / cuts * cos(q)
        turn += self._off[i]
        wide, thick = self.radius(start) * self.step * 0.31, 2.6 * self.mouth / 250 + 0.8
        cut = [*axis[:-1], tuple(a + (b - a) * -0.3 for a, b in zip(axis[-2], axis[-1]))]  # the tip is cut slantwise

        def edge(side: int, back: float = 0.0) -> list[Point]:
            return [self.at(r - back, turn + side * wide * (1 - 0.22 * u / cuts) / max(r, 1), z) for u, (r, z) in enumerate(axis if side < 0 else cut)]

        left, right, facing, lit = edge(-1), edge(1), *self._light(turn, start - 4)
        light = (0.45 + 0.42 * lit if facing > 0 else 0.56 - 0.22 * lit) + self._stake[i]
        along = lambda t: [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(left, right)]  # noqa: E731
        layers.lay(rank, "stake", light - 0.45, left + edge(-1, thick)[::-1], right + edge(1, thick)[::-1], edge(-1, thick) + edge(1, thick)[::-1])
        layers.lay(rank + 0.001, "stake", light, left + right[::-1])
        layers.lay(rank + 0.002, "stake", light + 0.24, along(0.58) + along(0.80)[::-1])
        n = 3 + (i * 37) % 10 // 3
        a, b = (left[n], left[n + 1]), (right[n], right[n + 1])
        mark = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for (p, q), t in ((a, 0.3), (a, 0.48), (b, 0.48), (b, 0.3))]
        layers.lay(rank + 0.003, "stake", light - 0.28, mark, along(0.24) + along(0.29)[::-1])

    def rim(self, layers: Layers, near: bool, base: float = 0.0) -> None:
        """The edge, finished: a hoop inside and one outside, lashed together with a fine strip."""
        z, r, out, h = self.top, self.radius(self.top), self.mouth * 0.03, self.pitch * 1.5
        low, high = z - h * 0.04, z + h * 0.96
        turns = [(0 if near else PI) + PI * i / 48 for i in range(49)]
        line = lambda k, at: [self.at(k, t, at) for t in turns]  # noqa: E731
        face = r + (out if near else -out)
        for rank, light, a, b in ((0, 0.40, low, high), (0.1, 0.72, high - h * 0.42, high - h * 0.18), (0.1, 0.10, low, low + h * 0.16)) if near else ((0, 0.28, low, high), (0.1, 0.05, low, low + h * 0.16)):
            layers.lay(base + rank, "dark", light, line(face, b) + line(face, a)[::-1])
        layers.lay(base + 0.2, "dark", 0.62, line(r + out, high) + line(r - out, high)[::-1])
        w, far = self.step * 0.13, r - (out if near else -out)
        front = face + (1.2 if near else -1.2)
        for i in range(self.stakes):
            turn = (i + 0.5) * self.step
            if (sin(turn) > 0) != near:
                continue
            for rank, slip in ((0.3, self.step * 0.09), (0.4, 0.0)) if self.fine else ((0.4, 0.0),):
                a, b = turn - self.step * 0.16 + slip, turn + self.step * 0.30 + slip
                lash = [self.at(front, a - w, low - 1), self.at(front, b - w, high), self.at(far, b - w, high + 1), self.at(far, b + w, high + 1), self.at(front, b + w, high), self.at(front, a + w, low - 1)]
                layers.lay(base + rank, "dark" if slip else "weft", 0 if slip else 0.72, lash)

    def shadow(self, paper: Print, soft: str = SHADE, deep: str = SHADOW, spread: float = 1.24) -> None:
        r = self.radius(self.high * 0.4)
        paper.fill(_oval(self.x + r * 0.10, self.y + r * 0.05, r * spread, r * spread * self.flat, 72), soft)
        paper.fill(_oval(self.x + r * 0.03, self.y + r * 0.02, r * min(0.99, spread * 0.92), r * 1.02 * self.flat, 72), deep)

    def marks(self, first: int, last: int, gap: float = 10, long: float = 14) -> tuple[list[list[Point]], Point]:
        """A scale beside rounds ``first``–``last`` (counted from 0), one space for each, and the point at its middle."""
        spots = [(self.x + self.radius(j * self.pitch) + gap, self.y - j * self.pitch * self.up) for j in range(first, last + 2)]
        out = [_rect(x, y - 1.25, long, 2.5) for x, y in spots] + [_ribbon([(x + long, y) for x, y in spots], 3.5)]
        return out, (spots[len(spots) // 2][0] + long, (spots[0][1] + spots[-1][1]) / 2)


def finished(layers: Layers, basket: Basket) -> None:
    """A basket with its edge done; several that do not touch may go into the same layers."""
    basket.wall(layers, True, 1)
    basket.rim(layers, False, 2)
    basket.wall(layers, False, 3)
    basket.rim(layers, True, 4)


# ---------------------------------------------------------------- a round tray, seen from above


def tray_plan(count: int) -> tuple[int, int, list[tuple[int, int, bool]]]:
    """Upright and level strips of the square bottom, and for each end round the edge the crossing it leaves from.

    Each strip has two ends, so an odd number has one end tucked in; its rounds then run on as one spiral, which is how an odd
    number is really woven."""
    if isinstance(count, bool) or not isinstance(count, int) or not 8 <= count <= 120:
        raise BasketError("一只圆匾有 8–120 个篾头；太少编不成，太多数不清")
    half = (count + 1) // 2
    p, q = half - half // 2, half // 2
    ends = [(i, 0, True) for i in range(p)] + [(p - 1, j, False) for j in range(q)] + [(i, q - 1, True) for i in range(p)][::-1] + [(0, j, False) for j in range(q)][::-1]
    return p, q, ends[:count]


def tray_over(n: int, j: int) -> bool:
    """Whether round ``j`` lies on top of end ``n``: it goes on from the square bottom without two overs in a row."""
    return over(n, j + 1)


def tray(layers: Layers, x: float, y: float, count: int, unit: float, *, mark: int = 10, gone: Sequence[int] = (), seed: int = 1, tip: str = "fresh", base: float = 0.0) -> float:
    """A tray with ``count`` ends sticking out round its edge, ``unit`` of radius for each; every ``mark``-th end is dark.
    Ends listed in ``gone`` have broken off at the edge.

    Returns how far the ends reach from the middle."""
    p, q, ends = tray_plan(count)
    r, d, rnd = unit * count, 2 * PI / count, random.Random(seed)
    if r < 14:
        raise BasketError("圆匾太小；每个篾头多给一点半径")
    s = r * 0.80 / max(p, q)
    w, at = s * 0.40, lambda k, n: (k - (n - 1) / 2) * s
    put = lambda q: [(x + a, y + b) for a, b in q]  # noqa: E731
    shade = [rnd.uniform(-0.07, 0.07) for _ in range(count + 1)]
    layers.put(base, "#4A3315", put(_oval(0, 0, r * 0.985, sides=90)))
    start, corner = -PI / 2 - (p - 1) / 2 * d, max(math.hypot(at(p - 1, p) + s * 0.6, at(q - 1, q) + s * 0.6), r * 0.56)
    reach = r + min(15.0, r * 0.16 + 6)
    for n, (i, j, up) in enumerate(ends):
        turn, side = start + n * d, (0, -1) if n < p else (1, 0) if n < p + q else (0, 1) if n < 2 * p + q else (-1, 0)
        a = (at(i, p) + (0 if up else side[0] * s / 2), at(j, q) + (side[1] * s / 2 if up else 0))
        b, h = (corner * cos(turn), corner * sin(turn)), 0.0
        h = math.dist(a, b) * 0.42
        c, e = (a[0] + side[0] * h, a[1] + side[1] * h), (b[0] - h * cos(turn), b[1] - h * sin(turn))
        fan = [tuple((1 - u) ** 3 * a[k] + 3 * (1 - u) ** 2 * u * c[k] + 3 * (1 - u) * u * u * e[k] + u**3 * b[k] for k in (0, 1)) for u in (m / 5 for m in range(6))]
        fan.append(((corner + s * 0.7) * cos(turn), (corner + s * 0.7) * sin(turn)))
        light = 0.60 - 0.16 * (cos(turn) + sin(turn)) / 1.414 + shade[n]
        layers.lay(base + 0.1, "stake", light - 0.12, put(_ribbon(fan, 2 * w)))
        layers.lay(base + 0.2, "stake", light + 0.12, put(_ribbon([(u - w * 0.2 * sin(turn), v + w * 0.2 * cos(turn)) for u, v in fan], w * 0.6)))
        if n in gone:
            continue
        dark, far = mark and (n + 1) % mark == 0, reach + rnd.uniform(-1.2, 1.2)
        tab = _ribbon([(r * 0.95 * cos(turn), r * 0.95 * sin(turn)), (far * cos(turn), far * sin(turn))], 2.2 * w)
        layers.put(base + 0.01, "#3A2610", put([(u + 1.6, v + 2.2) for u, v in tab]))
        layers.lay(base + 0.02, "dark" if dark else tip, 0.36 if dark else light + 0.1, put(tab))
    layers.put(base + 0.05, "#4A3315", put(_oval(0, 0, r * 0.95, sides=90)))
    for i in range(p):
        for j in range(q):
            u, v, level = at(i, p), at(j, q), over(i, j)
            light = 0.62 - 0.10 * (u + v) / r + shade[j if level else i]
            top = _rect(u - s * 0.5, v - w, s, 2 * w) if level else _rect(u - w, v - s * 0.5, 2 * w, s)
            layers.lay(base + 0.3, "stake" if level else "weft", light - 0.36, put(_rect(u - s * 0.5, v - s * 0.5, s, s)))
            layers.lay(base + 0.4, "weft" if level else "stake", light, put(top))
            layers.lay(base + 0.5, "weft" if level else "stake", light + 0.22, put(_rect(u - s * 0.38, v - w * 0.55, s * 0.76, w * 0.55) if level else _rect(u - w * 0.55, v - s * 0.38, w * 0.55, s * 0.76)))
    rounds = tray_rounds(count, r, s, corner)
    g = (r * 0.945 - corner) / rounds
    arc = lambda r, a, b, k: [(r * cos(a + (b - a) * m / k), r * sin(a + (b - a) * m / k)) for m in range(k + 1)]  # noqa: E731
    for j in range(rounds):
        for n in range(count):
            turn = start + n * d
            here, h = corner + g * (j + 0.5 + ((n / count - 0.5) * 0.9 if count % 2 else 0)), g * 0.42
            light, c, z = 0.58 - 0.20 * (cos(turn) + sin(turn)) / 1.414, cos(turn), sin(turn)
            if tray_over(n, j):
                layers.lay(base + 0.3, "weft", light, put(arc(here + h, turn - d / 2, turn + d / 2, 2) + arc(here - h, turn - d / 2, turn + d / 2, 2)[::-1]))
                layers.lay(base + 0.5, "weft", light + 0.26, put(arc(here + h * 0.55, turn - d * 0.40, turn + d * 0.40, 1) + arc(here + h * 0.05, turn - d * 0.40, turn + d * 0.40, 1)[::-1]))
                continue
            bar = lambda k, a, b, o=0.0: [(m * c - (o + e) * z, m * z + (o + e) * c) for m, e in ((here + a, -k), (here + b, -k), (here + b, k), (here + a, k))]  # noqa: B023, E731
            layers.lay(base + 0.3, "weft", light - 0.42, put(arc(here + h, turn - d / 2, turn + d / 2, 1) + arc(here - h, turn - d / 2, turn + d / 2, 1)[::-1]))
            layers.lay(base + 0.4, "stake", light + shade[n], put(bar(w, -g * 0.55, g * 0.55)))
            layers.lay(base + 0.5, "stake", light + 0.24, put(bar(w * 0.3, -g * 0.36, g * 0.36, -w * 0.35)))
    edge, thick = r * 0.945 + min(3.0, r * 0.03), min(11.0, r * 0.12 + 5)
    for half in (0, 1):  # the hoop, in two halves so that no hole has to be cut
        band = lambda r, k: arc(r + k / 2, PI * half, PI * half + PI, 48) + arc(r - k / 2, PI * half, PI * half + PI, 48)[::-1]  # noqa: B023, E731
        layers.lay(base + 0.6, "dark", 0.12, put(band(edge, thick)))
        layers.lay(base + 0.61, "dark", 0.42, put(band(edge, thick * 0.72)))
        layers.lay(base + 0.62, "dark", 0.85, put(band(edge + thick * 0.13, thick * 0.18)))
    for n in range(count):
        turn, k, o = start + (n + 0.5) * d, 0.135 * d, 0.2 * d
        layers.lay(base + 0.63, "weft", 0.8, put([(m * cos(turn + a), m * sin(turn + a)) for m, a in ((edge - thick / 2, -o - k), (edge + thick / 2, o - k), (edge + thick / 2, o + k), (edge - thick / 2, k - o))]))
    return reach


def tray_rounds(count: int, r: float, s: float, corner: float) -> int:
    return max(1, round((r * 0.945 - corner) / (s * 1.02)))


# ---------------------------------------------------------------- a flat piece, straight strips


def mat(
    layers: Layers, x: float, y: float, strips: int, pitch: float, rows: int, *, weave: str = "plain", height: float | None = None, fresh: Sequence[int] = (), torn: Sequence[int] = (),
    kind: str = "stake", loose: Callable[[int], float] | None = None, seed: int = 1, base: float = 0.0, fine: bool = False,
) -> None:
    """``strips`` upright strips held by ``rows`` level ones, from ``(x, y)`` to the right and down; its width is the number.

    ``height`` is how far apart the rows are. ``torn`` strips are broken in one place each; ``loose`` says how far each row
    still sticks out to the left."""
    if isinstance(strips, bool) or not isinstance(strips, int) or not 2 <= strips <= 120 or not 2 <= rows <= 60:
        raise BasketError("一块编片有 2–120 根竖篾、2–60 根横篾")
    if any(not 0 <= i < strips for i in (*fresh, *torn)):
        raise BasketError("换新的和断掉的篾，要在这块编片里")
    h, rnd = height or pitch, random.Random(seed)
    lean, level = [rnd.uniform(-0.07, 0.07) for _ in range(strips)], [rnd.uniform(-0.07, 0.07) for _ in range(rows)]
    w, k = pitch * 0.43, h * 0.43 if h <= pitch * 1.2 else pitch * 0.30
    broken = {i: rnd.randrange(rows // 4, max(rows // 4 + 1, rows * 3 // 4)) for i in torn}  # each in one place only: between this row and the next

    def piece(a: float, b: float, across: float, half: float, name: str, light: float, upright: bool, rank: float) -> None:
        """One stretch that lies on top, from ``a`` to ``b``: darker where it dives under, a shine along it, fibres if large."""
        spot = lambda u, v: (across + v, u) if upright else (u, across + v)  # noqa: E731
        box = lambda p, q, u, v: [spot(p, u), spot(q, u), spot(q, v), spot(p, v)]  # noqa: E731
        dive = min((b - a) * 0.16, half * 0.7)
        if not fine:
            layers.lay(rank, name, light, box(a, b, -half, half))
            layers.lay(rank + 0.1, name, light - 0.26, box(a, a + dive, -half, half), box(b - dive, b, -half, half))
            layers.lay(rank + 0.2, name, light + 0.22, box(a + dive * 1.3, b - dive * 1.3, -half * 0.62, -half * 0.20))
            return
        wide = lambda t: half * (0.90 + 0.10 * sin(PI * t) ** 0.6)  # noqa: E731
        edge = lambda k, n=10: [spot(a + (b - a) * i / n, k * wide(i / n)) for i in range(n + 1)]  # noqa: E731
        layers.lay(rank, name, light, edge(-1) + edge(1)[::-1])
        for end, way in ((a, 1), (b, -1)):  # it bends down under the next strip: the shade follows the bend
            for deep, dark in ((0.95, 0.10), (0.62, 0.22), (0.30, 0.36)):
                inner = [spot(end + way * half * deep * (1 - 0.42 * (1 - v * v)), v * half * 0.94) for v in (1 - m / 4 for m in range(9))]
                layers.lay(rank + 0.1 - deep / 100, name, light - dark, [spot(end, -half * 0.90), spot(end, half * 0.90), *inner])
        shine = [(t, 0.17 * sin(PI * t)) for t in (m / 8 for m in range(9))]
        long, first = (b - a) - half * 1.1, a + half * 0.55
        layers.lay(rank + 0.11, name, light + 0.24, [spot(first + long * t, half * (-0.42 - v)) for t, v in shine] + [spot(first + long * t, half * (-0.42 + v)) for t, v in shine[::-1]])
        layers.lay(rank + 0.12, name, light - 0.13, *(box(a + half * 0.72, b - half * 0.72, half * t, half * (t + 0.035)) for t in (-0.80, 0.02, 0.22, 0.48, 0.70)))

    layers.put(base, GAP, _rect(x, y, strips * pitch, rows * h))
    for i in range(strips):  # the ends above and below, and what goes under
        c, name = x + (i + 0.5) * pitch, "fresh" if i in fresh else kind
        top, foot = y - h * 0.5 - (i * 7 % 3) * 1.5, y + (rows + 0.5) * h + (i * 5 % 3) * 1.5
        for a, b in ((top, y + h * 0.2), (y + (rows - 0.2) * h, foot)):
            layers.lay(base + 0.1, name, 0.52 + lean[i], _rect(c - w, a, 2 * w, b - a))
            layers.lay(base + 0.2, name, 0.76 + lean[i], _rect(c - w * 0.6, a, w * 0.4, b - a))
        layers.lay(base + 0.1, name, 0.26 + lean[i], _rect(c - w, y, 2 * w, rows * h))
    for j in range(rows):
        c, out = y + (j + 0.5) * h, loose(j) if loose else pitch * 0.35
        layers.lay(base + 0.3, "weft", 0.30 + level[j], _rect(x, c - k, strips * pitch, 2 * k))
        if out > pitch * 0.6:
            layers.put(base + 0.29, "#C3CDB4", _rect(x - out + k * 0.12, c - k + k * 0.35, out, 2 * k))
        tip = [(x - out, c - k), (x + pitch * 0.1, c - k), (x + pitch * 0.1, c + k), (x - out + k * 0.5, c + k)]
        layers.lay(base + 0.3, "weft", 0.62 + level[j], tip)
        layers.lay(base + 0.32, "weft", 0.86 + level[j], _rect(x - out + k * 0.4, c - k * 0.62, out - k * 0.4, k * 0.42))
        if fine:
            layers.lay(base + 0.32, "weft", 0.44 + level[j], *(_rect(x - out + k * 0.6, c + k * t, out - k * 0.6, k * 0.045) for t in (-0.02, 0.24, 0.52, 0.76)), _rect(x - out + k * 0.5, c + k * 0.88, out - k * 0.4, k * 0.12))
        layers.lay(base + 0.3, "weft", 0.56 + level[j], _rect(x + strips * pitch, c - k, pitch * 0.35, 2 * k))
        i = 0
        while i < strips:  # level strips where they are on top
            if not over(i, j, weave):
                i += 1
                continue
            first = i
            while i < strips and over(i, j, weave):
                i += 1
            piece(x + first * pitch - pitch * 0.06, x + i * pitch + pitch * 0.06, c, k, "weft", 0.60 + level[j] - 0.10 * j / rows, False, base + 0.4)
    for i in range(strips):
        c, j = x + (i + 0.5) * pitch, 0
        while j < rows:
            if over(i, j, weave):
                j += 1
                continue
            first = j
            while j < rows and not over(i, j, weave):
                j += 1
            a, b = y + first * h - (h * 0.5 - k) * 0.9, y + j * h + (h * 0.5 - k) * 0.9
            piece(a, b, c, w, "fresh" if i in fresh else kind, 0.56 + lean[i] - 0.12 * i / strips, True, base + 0.7)
    for i, j in broken.items():  # one hole for each, with splintered ends
        c, top, foot = x + (i + 0.5) * pitch, y + (j + 0.5) * h + k, y + (j + 1.5) * h - k
        layers.put(base + 1.0, GAP, _rect(c - pitch * 0.5, top, pitch, foot - top))
        for at, way in ((top, 1), (foot, -1)):
            jag = [(-1, 0), (-1, 0.20), (-0.55, 0.06), (-0.15, 0.30), (0.35, 0.04), (0.75, 0.24), (1, 0.10), (1, 0)]
            layers.lay(base + 1.01, kind, 0.50, [(c + w * u, at + way * (foot - top) * v) for u, v in jag])


# ---------------------------------------------------------------- hexagonal plaiting


def holes(rings: int) -> int:
    """How many hexagonal holes a six-sided sieve has with so many rings of them round the middle one."""
    return 3 * rings * (rings + 1) + 1


def sieve(layers: Layers, x: float, y: float, rings: int, pitch: float, *, width: float = 0.24, base: float = 0.0) -> list[Point]:
    """Open plaiting in three directions; the first goes over the second, the second over the third, the third over the first.

    Returns the middle of every hole; ``pitch`` is how far apart they are."""
    if isinstance(rings, bool) or not isinstance(rings, int) or not 1 <= rings <= 6:
        raise BasketError("六角孔的筛子有 1–6 圈孔")
    if pitch <= 0 or not 0.1 <= width <= 0.4:
        raise BasketError("孔距要大于 0，篾宽是孔距的 0.1–0.4 倍")
    a, h, lines = pitch, pitch * math.sqrt(3) / 2, range(-rings - 1, rings + 1)
    far, w = (rings + 0.5) * h, pitch * width / 2
    frame = [(x + (far + w * 1.6) / cos(PI / 6) * cos(PI / 3 * i), y + (far + w * 1.6) / cos(PI / 6) * sin(PI / 3 * i)) for i in range(6)]
    turns, lights = (PI / 3 * k for k in range(3)), (0.66, 0.52, 0.40)
    axes = [(cos(t), sin(t)) for t in turns]

    def spot(k: int, along: float, off: float) -> Point:
        c, s = axes[k]
        return x + along * c - off * s, y + along * s + off * c

    def strip(k: int, m: int, a0: float, a1: float, lo: float, hi: float) -> list[Point]:
        o = (m + 0.5) * h
        return overlap([spot(k, a0, o + lo), spot(k, a1, o + lo), spot(k, a1, o + hi), spot(k, a0, o + hi)], frame)

    long = 2 * far + 4 * a
    for k in range(3):
        for m in lines:
            for lo, hi, light, rank in ((-w, w, 0, 0), (-w * 0.62, -w * 0.2, 0.22, 0.01), (w * 0.80, w, -0.26, 0.01), (w * 0.25, w * 0.32, -0.16, 0.01)):
                layers.lay(base + (2 - k) * 0.1 + rank, "weft" if k == 0 else "stake", lights[k] + light, strip(k, m, -long, long, lo, hi))
    for top in range(3):  # each crossing: a shaded band on the lower strip, then the upper strip once more
        under = (top + 1) % 3
        (c0, s0), (c1, s1) = axes[top], axes[under]
        for m in lines:
            for n in lines:
                o, p, cross = (m + 0.5) * h, (n + 0.5) * h, c0 * s1 - s0 * c1
                # where the two middle lines meet, measured along each
                along0 = ((-p * s1 + o * s0) * s1 + (p * c1 - o * c0) * -c1) / cross
                px, py = spot(top, along0, o)
                along1 = (px - x) * c1 + (py - y) * s1
                if math.hypot(px - x, py - y) > far / cos(PI / 6) + w * 2:
                    continue
                reach = w / abs(cross)
                layers.lay(base + 0.3, "weft" if under == 0 else "stake", lights[under] - 0.34, strip(under, n, along1 - reach * 1.55, along1 + reach * 1.55, -w, w))
                for lo, hi, light, rank in ((-w, w, 0, 0), (-w * 0.62, -w * 0.2, 0.22, 0.01), (w * 0.80, w, -0.26, 0.01), (w * 0.25, w * 0.32, -0.16, 0.01)):
                    layers.lay(base + 0.4 + rank, "weft" if top == 0 else "stake", lights[top] + light, strip(top, m, along0 - reach * 1.5, along0 + reach * 1.5, lo, hi))
    corners = lambda k: [(x + (px - x) * k, y + (py - y) * k) for px, py in frame]  # noqa: E731
    inner, outer = corners(1 - w * 1.3 / far), corners(1 + w * 0.9 / far)
    for i in range(6):  # the edge: two flat strips lashed together
        n = (i + 1) % 6
        cut = lambda u, v: [(inner[e][0] + (outer[e][0] - inner[e][0]) * t, inner[e][1] + (outer[e][1] - inner[e][1]) * t) for e, t in ((i, u), (n, u), (n, v), (i, v))]  # noqa: B023, E731
        layers.lay(base + 0.5, "dark", 0.18, cut(0, 1))
        layers.lay(base + 0.51, "dark", 0.50, cut(0.12, 0.86))
        layers.lay(base + 0.52, "dark", 0.85, cut(0.62, 0.74))
        for t in (u / (3 * rings + 3) for u in range(1, 3 * rings + 3)):
            f = lambda e, u: (e[i][0] + (e[n][0] - e[i][0]) * u, e[i][1] + (e[n][1] - e[i][1]) * u)  # noqa: B023, E731
            layers.lay(base + 0.53, "weft", 0.8, [f(inner, t - 0.014), f(outer, t + 0.008), f(outer, t + 0.026), f(inner, t + 0.004)])
    return [(x + a * (q + r / 2), y + h * r) for r in range(-rings, rings + 1) for q in range(-rings, rings + 1) if abs(q + r) <= rings]


def egg(layers: Layers, x: float, y: float, r: float, turn: float = 0.0, base: float = 0.0, shell: str = "#F3DDBE") -> None:
    """One egg lying down, lit from the upper left."""
    def oval(k: float, dx: float = 0, dy: float = 0) -> list[Point]:
        return [(x + dx + k * r * (1.16 * cos(t) * (1 + 0.10 * cos(t)) * cos(turn) - 0.90 * sin(t) * sin(turn)), y + dy + k * r * (1.16 * cos(t) * (1 + 0.10 * cos(t)) * sin(turn) + 0.90 * sin(t) * cos(turn))) for t in (2 * PI * i / 18 for i in range(18))]
    layers.put(base, "#3A2610", oval(0.98, r * 0.14, r * 0.20))
    layers.put(base + 0.01, mix(shell, "#8A5A34", 0.34), oval(1))
    layers.put(base + 0.02, shell, oval(0.84, -r * 0.10, -r * 0.12))
    layers.put(base + 0.03, "#FFF6E4", oval(0.34, -r * 0.34, -r * 0.34))


# ---------------------------------------------------------------- single strips, and people


def strip(paper: Print, points: Sequence[Point], width: float | Callable[[float], float], kind: str = "fresh", *, under: str | None = None, knots: Sequence[float] = (0.24, 0.55, 0.82), drop: float = 9) -> None:
    """One strip lying loose along ``points``, thick enough to have an edge; ``under`` is the colour of its shadow."""
    line, wide = curve(points, 14, False), width if callable(width) else (lambda _: width)
    n = len(line)
    near = lambda i: min(1.0, (1 - i / n) * 7)  # noqa: E731
    side = lambda t: [(x, y + t * wide(i / n)) for i, (x, y) in enumerate(line)]  # noqa: E731
    if under:
        paper.fill(_ribbon([(x + drop * 0.45 * near(i), y + drop * near(i)) for i, (x, y) in enumerate(line)], lambda u: wide(u) * min(1, 0.4 + (1 - u) * 7)), under)
    paper.fill(_ribbon([(x, y + 3) for x, y in line], wide), tone(kind, 0.02))
    paper.fill(_ribbon(line, wide), tone(kind, 0.62))
    paper.fill(_ribbon(side(-0.18), lambda u: wide(u) * 0.24), tone(kind, 0.92))
    paper.fill(_ribbon(side(0.22), 1), tone(kind, 0.40))
    for u in knots:
        i = int(u * (n - 1))
        (x, y), (a, b) = line[i], line[i + 1]
        t, h = math.atan2(b - y, a - x) + PI / 2, wide(u) / 2
        paper.fill(_ribbon([(x - h * cos(t), y - h * sin(t)), (x + h * cos(t), y + h * sin(t))], 2.4), tone(kind, 0.22))


def walker(paper: Print, x: float, y: float, high: float, coat: str, step: int = 0, load: str | None = None, hat: bool = True, back: bool = False) -> None:
    """Someone walking to the right, or to the left with ``back``; ``load`` is the kind of strips on the shoulder."""
    k, s = high / 60, -1 if back else 1
    put = lambda q, c: paper.fill([(x + a * k * s, y + b * k) for a, b in q], c)  # noqa: E731
    first, second = ((-9, 9), (-4, 6), (-11, 5))[step % 3]
    leg = lambda f: _ribbon(curve([(0, -27), (f * 0.45 + 1.5, -13), (f, -1)], 5, False), lambda u: 7.5 - 3 * u)  # noqa: E731
    put(leg(first), "#182420")
    put(leg(second), "#26362F")
    for f in (first, second):
        put([(f - 2.4, -2.6), (f + 2.6, -2.6), (f + 6, 0), (f - 2.4, 0)], "#0E1613")
    dark = mix(coat, "#0E1613", 0.28)
    put(curve([(-6, -47), (1, -49), (6, -46), (7, -34), (9, -22), (-8, -21), (-7, -34)], 5), coat)
    put(curve([(-6, -47), (-2, -48), (-3, -34), (-3, -21.5), (-8, -21), (-7, -34)], 5), dark)
    put(_oval(2, -53, 4.6, 5, 18), "#E3B78E")
    if hat:
        put([(-9.5, -54), (2, -63.5), (13.5, -54), (8, -52.6), (-4, -52.6)], "#E9CB86")
        put([(2, -63.5), (13.5, -54), (8, -52.6), (1, -52.6)], "#B8893F")
    else:
        put(curve([(-3, -52), (-2.6, -57.5), (2, -59.5), (6.4, -56.8), (6, -54.5), (0, -54.6), (-1, -50)], 4), "#16211D")
    if load:
        for i in range(4):
            put(_ribbon(curve([(-46, -43 + 1.5 * i), (-18, -47 + 1.4 * i), (6, -47.5 + 1.4 * i), (28, -46 + 1.5 * i), (46, -41 + 1.6 * i)], 4, False), 1.9), tone(load, 0.35 + 0.17 * (i % 3)))
        put(_rect(-20, -49.4, 2.4, 8), "#24160E")
    hand = -43 if load else -29
    put(_ribbon(curve([(-1, -44), (6, -37), (9, hand)], 5, False), 4), mix(coat, "#0E1613", 0.14))
    put(_oval(9.4, hand, 2.3, 2.3, 10), "#E3B78E")


def arch(paper: Print, x: float, y: float, half: float, high: float, deck: float, thick: float, *, down: float = 80, planks: int = 5) -> Callable[[float], Point]:
    """A handle bent from flat strips, wide enough to walk on. Returns the middle of its top for a share 0–1 from right to left."""
    turns = [i / 60 for i in range(61)]
    at = lambda u, v=0.0, drop=0.0: (x + (half + drop) * cos(PI * u), y + v - (high + drop) * sin(PI * u) ** 0.86)  # noqa: E731
    line = lambda v, d: [(x + half + d, y + v + down), *(at(u, v, d) for u in turns), (x - half - d, y + v + down)]  # noqa: E731
    paper.fill(line(deck / 2, 0) + line(deck / 2, -thick)[::-1], tone("stake", 0.12))
    paper.fill(line(deck / 2, -thick * 0.45) + line(deck / 2, -thick * 0.62)[::-1], tone("stake", 0))
    for i in range(planks):
        a, b = -deck / 2 + deck * i / planks, -deck / 2 + deck * (i + 1) / planks
        paper.fill(line(a, 0) + line(b, 0)[::-1], tone("weft", 0.74 if i % 2 else 0.60))
        paper.fill(line(b - max(0.8, deck * 0.045), 0) + line(b, 0)[::-1], tone("weft", 0.2))
    for left in (False, True):  # bound where it goes into the edge
        for i in range(9):
            u = 0.03 + 0.0092 * i
            a, b = (1 - u, 1 - u - 0.0092) if left else (u, u + 0.0092)
            band = [at(a, -deck / 2, 1.4), at(b, -deck / 2, 1.4), at(b, deck / 2, 1.4), at(b, deck / 2, -thick - 1.4), at(a, deck / 2, -thick - 1.4), at(a, deck / 2, 1.4)]
            paper.fill(band, tone("dark", 0.70 if i % 2 else 0.36))
    return lambda u: at(u)


COATS = ("#D9DED2", "#B9503A", "#5E8C8A", "#E3D3AE", "#7C9A5A")


def unfinished(paper: Print, x: float, y: float, *, people: int = 5, handle: bool = True, seed: int = 11) -> None:
    """The cover: a basket half woven on dark ground, a green strip coming in from the left, its handle walked over like a bridge.

    ``(x, y)`` is the middle of the foot; it takes 290 to either side and 530 upwards. At most five people."""
    if not 0 <= people <= len(COATS):
        raise BasketError(f"提梁上最多站 {len(COATS)} 个人")
    q, stakes, last, rows = random.Random(seed), 44, 16, 15
    turn = (last + 1) * 2 * PI / stakes
    b = Basket(x, y, 176, 232, 14.6, rows, stakes, full=17, seed=3, fresh=(rows,), part={rows: (-PI * 0.62, turn)})
    long, bend = [q.uniform(118, 176) for _ in range(stakes)], [q.uniform(0.75, 1.5) for _ in range(stakes)]
    lean = lambda i: bend[i] * (1 - 0.5 * max(0, sin((i + 0.5) * b.step)))  # noqa: E731
    b.shadow(paper, "#0F2B23", "#0A1F19")
    layers = Layers(6)
    b.floor(layers)
    b.wall(layers, True, 1)
    b.ends(layers, False, long.__getitem__, lean, 2)
    layers.onto(paper)
    if handle:
        deck = arch(paper, x, y - ((rows + 1) * b.pitch + 10) * b.up, b.radius(b.top) - 8, 250 * b.up, 74 * b.flat, 13)
        for i, (u, step, load, hat) in enumerate(((0.70, 0, "weft", True), (0.605, 1, None, False), (0.52, 2, "weft", True), (0.43, 0, None, True), (0.34, 1, "weft", False))[:people]):
            a, c = deck(u)
            walker(paper, a, c + 2, 62, COATS[i], step, load, hat)
    layers = Layers(6)
    b.wall(layers, False)
    b.ends(layers, True, long.__getitem__, lean, 1, (last,))
    layers.onto(paper)
    z = (rows + 0.5) * b.pitch
    a, c = b.at(b.radius(z), (last + 0.5) * b.step, z)
    far = x - 884
    strip(paper, [(-40, y + 38), (90, y + 62), (250, y + 50), (400 + far * 0.5, y + 10), (520 + far, y - 30), (612 + far, y - 116), (a - 30, c - 1), (a + 2, c + 2)], lambda u: 12.4 + 5 * (1 - u), under="#0C231C")
    layers = Layers()
    b.end(layers, last, long[last] + b.pitch * 0.5, bend[last] * 0.6, 0, rows * b.pitch + 2)
    layers.onto(paper)
