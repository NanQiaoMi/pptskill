"""Mother-of-pearl on black lacquer: every piece of shell is cut in two tones, so it seems to turn in the light.

``Inlay`` collects pieces and joins what may be joined. ``medallion`` and ``butterfly`` hold an exact number of pieces;
``peacock``, ``abalone``, ``plume``, ``crane``, ``branch`` and ``casket`` are drawn once and placed at any scale.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from house_shapes import Scene, area, curve

Point = tuple[float, float]
PI, cos, sin = math.pi, math.cos, math.sin

LACQUER, SHADE, DULL, GOLD, PALE_GOLD, CREAM, CINNABAR = "#130E0D", "#1D1513", "#33251F", "#D0A650", "#E6C987", "#F6E9CC", "#7E2418"
SHELL = ("#2F8F95", "#58BFB4", "#A5E3C6", "#F3E6C4", "#F0BBD0", "#B79BE2", "#7FA3EA", "#3E6FC4")  # one turn of the light
WOOD, WOOD_TOP, WOOD_SIDE = "#B98550", "#D3A56C", "#94663A"
PIECES = 96  # in one butterfly
MOST = 60  # petals in one medallion


class NacreError(ValueError):
    """The inlay cannot be made like this; the message says what to change."""


def mix(a: str, b: str, t: float) -> str:
    pairs = ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in pairs)


def hue(t: float) -> str:
    """The colour at one moment of the turn; 0 and 1 are the same. Sixteen steps, so pieces can share a shape."""
    t = (t % 1) * len(SHELL)
    i = int(t)
    return mix(SHELL[i], SHELL[(i + 1) % len(SHELL)], round((t - i) * 2) / 2)


def half(points: Sequence[Point], x: float, y: float, u: float, v: float) -> list[Point]:
    """What lies behind the line through ``(x, y)`` that faces ``(u, v)``."""
    side, out = (lambda p: (p[0] - x) * u + (p[1] - y) * v), []
    for a, b in zip(points, [*points[1:], points[0]]):
        s, t = side(a), side(b)
        if s <= 0:
            out.append(a)
        if s * t < 0:
            k = s / (s - t)
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
    return out


def turn(points: Sequence[Point], x: float, y: float, a: float, k: float = 1.0) -> list[Point]:
    c, s = cos(a) * k, sin(a) * k
    return [(x + p * c - q * s, y + p * s + q * c) for p, q in points]


def leaf(x: float, y: float, a: float, long: float, wide: float, tip: float = 0.5, steps: int = 7) -> list[Point]:
    """Pointed at both ends, from ``(x, y)`` towards ``a``."""
    out = [(long * i / steps, wide / 2 * abs(sin(PI * (i / steps) ** tip)) ** 0.9) for i in range(steps + 1)]
    return turn([*out, *((p, -q) for p, q in out[-2:0:-1])], x, y, a)


def feather(x: float, y: float, a: float, long: float, wide: float, steps: int = 8) -> list[Point]:
    """Narrow at the root, round at the tip."""
    tip = [(long * (0.5 + 0.5 * cos(t)), wide * 0.5 * sin(t)) for t in (-PI / 2 + PI * i / steps for i in range(1, steps))]
    return turn([(0, -wide * 0.36), (long * 0.5, -wide * 0.5), *tip, (long * 0.5, wide * 0.5), (0, wide * 0.36)], x, y, a)


def oval(x: float, y: float, a: float, b: float | None = None, t: float = 0, sides: int = 24) -> list[Point]:
    return turn([(a * cos(2 * PI * i / sides), (b or a) * sin(2 * PI * i / sides)) for i in range(sides)], x, y, t)


def strip(line: Sequence[Point], wide: float | Callable[[float], float]) -> list[Point]:
    """A line made as thick as ``wide``, which may change along it."""
    many, left, right = len(line) - 1, [], []
    for i, (x, y) in enumerate(line):
        a, b = line[max(0, i - 1)], line[min(many, i + 1)]
        h, w = math.dist(a, b) or 1, (wide(i / many) if callable(wide) else wide) / 2
        u, v = (b[0] - a[0]) / h, (b[1] - a[1]) / h
        left.append((x - v * w, y + u * w))
        right.append((x + v * w, y - u * w))
    return left + right[::-1]


class Inlay(Scene):
    """Shapes in drawing order. ``pieces`` counts the shells."""

    def __init__(self, seed: int = 1) -> None:
        super().__init__()
        self.rnd, self.pieces = random.Random(seed), 0

    def shell(self, points: Sequence[Point], t: float, cut: float | None = None, step: float = 0.1, jitter: float = 0.035) -> None:
        """One piece of shell: a line through its middle, square to ``cut``, parts two close tones."""
        self.pieces += 1
        t += self.rnd.uniform(-jitter, jitter)
        x, y = (sum(p[i] for p in points) / len(points) for i in (0, 1))
        a = self.rnd.uniform(0.4, 1.4) if cut is None else cut
        for way, tone in ((1, t), (-1, t + step)):
            face = half(points, x, y, way * cos(a), way * sin(a))
            if len(face) > 2 and abs(area(face)) > 0.8:
                self.fill(face, hue(tone))

    def dull(self, points: Sequence[Point]) -> None:
        """A piece still under the lacquer."""
        self.pieces += 1
        self.fill(points, DULL)


def dust(s: Scene, box: tuple[float, float, float, float], many: int, seed: int = 3, color: str = "#6B5124", clear: Sequence[tuple[float, float, float, float]] = ()) -> None:
    """Gold flakes in the ground; ``clear`` lists boxes (x, y, w, h) where words stand."""
    rnd = random.Random(seed)
    while many:
        x, y = box[0] + box[2] * rnd.random(), box[1] + box[3] * rnd.random()
        if any(a < x < a + c and b < y < b + d for a, b, c, d in clear):
            continue
        r, a = rnd.choice((0.9, 1.2, 1.6, 2.4)), rnd.uniform(0, PI)
        s.fill([(x + r * cos(a + PI / 2 * i) * (1.5 if i % 2 else 1), y + r * sin(a + PI / 2 * i) * (1.5 if i % 2 else 1)) for i in range(4)], color)
        many -= 1


def flower(s: Inlay, x: float, y: float, r: float, t: float = 0.52, petals: int = 5, a: float = 0.3) -> None:
    with s.side_by_side():
        for i in range(petals):
            b = a + 2 * PI * i / petals
            s.shell(feather(x + r * 0.2 * cos(b), y + r * 0.2 * sin(b), b, r * 0.8, 2.06 * r * sin(PI / petals)), t + 0.04 * (i % 2), b + PI / 2, 0.12)
    s.fill(oval(x, y, r * 0.17, sides=16), GOLD)


def branch(s: Inlay, x: float, y: float, k: float = 1.0, bark: str = "#8E6A2E") -> None:
    """A plum branch, 200 wide and 120 high, growing right from ``(x, y)``."""
    at = lambda points: [(x + a * k, y + b * k) for a, b in points]  # noqa: E731
    main, up, down = curve(at([(0, 0), (50, -18), (104, -20), (152, -46), (200, -58)]), 8, False), curve(at([(96, -20), (112, -52), (140, -78)]), 7, False), curve(at([(56, -18), (92, 4), (132, 16)]), 7, False)
    for line, w in ((main, 7), (up, 4.5), (down, 4)):
        s.fill(strip(line, lambda f, w=w: (w * (1 - 0.72 * f)) * k), bark)
    for line, f, way in ((main, 0.2, -1), (main, 0.7, 1), (up, 0.45, 1), (up, 0.6, -1), (down, 0.5, 1), (down, 0.75, -1), (main, 0.9, -1)):
        i = int(f * (len(line) - 1))
        a = math.atan2(line[i + 1][1] - line[i][1], line[i + 1][0] - line[i][0]) + way * 0.8
        s.shell(leaf(*line[i], a, 25 * k, 11 * k, 0.6), 0.16, a + PI / 2)
    for (a, b), r, t in (((104, -24), 17, 0.52), ((140, -80), 15, 0.6), ((134, 16), 14, 0.55), ((196, -58), 13, 0.5), ((40, -16), 10, 0.62)):
        flower(s, x + a * k, y + b * k, r * k, t, 5, a)


# ---------------------------------------------------------------- pieces that can be counted


def petal(cx: float, cy: float, a: float, inner: float, outer: float, wide: float, frm: float = 0, to: float = 1, side: int = 0) -> list[Point]:
    """One petal of a round lid between two shares of its length; ``side`` 1 or -1 takes one half of it."""
    across = lambda q: 3 + (wide / 2 - 3) * sin(PI * min(1, q / 0.72) / 2) if q < 0.72 else wide / 2 * max(0.0, cos((q - 0.72) / 0.28 * PI / 2)) ** 0.75  # noqa: E731
    marks = [frm + (to - frm) * i / 6 for i in range(7)]
    edge = lambda way: [(inner + (outer - inner) * q, way * across(q)) for q in marks]  # noqa: E731
    axis = [(inner + (outer - inner) * q, 0.0) for q in (to, frm)]
    points = edge(1) + edge(-1)[::-1] if side == 0 else edge(side) + axis
    return turn(points, cx, cy, a)


def medallion(s: Inlay, cx: float, cy: float, r: float, groups: Sequence[tuple[int, bool]], heart: bool = True) -> list[float]:
    """A round lid with one petal for each unit; ``groups`` lists (how many, gold). Returns the middle angle of each group."""
    count = sum(many for many, _ in groups)
    if not 6 <= count <= MOST or any(many < 1 for many, _ in groups):
        raise NacreError(f"漆盒盖上能排 6–{MOST} 瓣，每组至少一瓣；再多就写明一瓣代表几个")
    inner, outer, start, middles = r * 0.53, r * 0.935, 0, []
    s.oval(cx, cy, r, None, GOLD, 96)
    s.oval(cx, cy, r - 2, None, SHADE, 96)
    s.oval(cx, cy, r - 9, None, GOLD, 96)
    s.oval(cx, cy, r - 10, None, SHADE, 96)
    wide, shells = 2 * PI * outer / count * 0.86, max(1, sum(many for many, gold in groups if not gold))
    wide, seen = min(wide, (outer - inner) * 0.62), 0
    with s.side_by_side():
        for many, gold in groups:
            middles.append(-PI / 2 + 2 * PI * (start + many / 2) / count)
            for i in range(start, start + many):
                a = -PI / 2 + 2 * PI * (i + 0.5) / count
                s.pieces += 1
                if gold:
                    for side, color in ((1, GOLD), (-1, PALE_GOLD)):
                        s.fill(petal(cx, cy, a, inner, outer, wide, side=side), color)
                    continue
                for j, (frm, to) in enumerate(((0, 0.42), (0.45, 0.70), (0.73, 1.0))):
                    for side in (1, -1):
                        s.fill(petal(cx, cy, a, inner, outer, wide, frm, to, side), hue(0.02 + seen / shells + j * 0.09 + (0.07 if side < 0 else 0)))
                seen += 1
            start += many
    if heart:
        with s.side_by_side():
            for j in range(16):
                a = 2 * PI * j / 16
                s.shell(leaf(cx + r * 0.225 * cos(a), cy + r * 0.225 * sin(a), a, r * 0.23, r * 0.08, 0.6), 0.5 + 0.02 * (j % 4), a + PI / 2)
                a += PI / 16
                s.shell(leaf(cx + r * 0.38 * cos(a), cy + r * 0.38 * sin(a), a, r * 0.11, r * 0.042, 0.6), 0.16, a + PI / 2)
        flower(s, cx, cy, r * 0.2, 0.92, 8)
        s.pieces -= 40
    return middles


def _wings() -> list[tuple[int, int, int, list[Point]]]:
    """The 48 pieces of the right wings: (wing, row, column, outline)."""
    out = []
    for wing, (points, rows, columns) in enumerate(((((8, -10), (60, -150), (150, -214), (232, -196), (238, -120), (190, -44), (100, -4)), 5, 6), (((8, 4), (96, 16), (168, 50), (186, 112), (140, 176), (84, 188), (44, 120)), 3, 6))):
        base, edge = points[0], curve(points, 10)
        polar = sorted((math.atan2(y - base[1], x - base[0]), math.dist((x, y), base)) for x, y in edge if math.dist((x, y), base) > 20)

        def reach(a: float, polar: list = polar) -> float:
            for (p, r), (q, t) in zip(polar, polar[1:]):
                if p <= a <= q:
                    return r + (t - r) * ((a - p) / (q - p) if q > p else 0)
            return polar[0][1] if a < polar[0][0] else polar[-1][1]

        wide = [a for a, r in polar if r > max(r for _, r in polar) / 2]
        first, last = min(wide), max(wide)
        for c in range(columns):
            u, v = (first + (last - first) * (c + i) / columns for i in (0, 1))
            for r in range(rows):
                near, far = 0.10 if r == 0 else (r / rows) ** 0.8 * 0.88 + 0.12, ((r + 1) / rows) ** 0.8 * 0.88 + 0.12
                bow = lambda a: 1 - 0.035 * (cos((a - u) / (v - u) * 2 * PI) + 1) / 2 if r == rows - 1 else 1  # noqa: B023, E731
                ring = [(a, reach(a) * far * bow(a)) for a in (u + (v - u) * i / 6 for i in range(7))] + [(a, reach(a) * near) for a in (v - (v - u) * i / 6 for i in range(7))]
                piece = [(base[0] + d * cos(a), base[1] + d * sin(a)) for a, d in ring]
                mx, my = (sum(p[i] for p in piece) / 14 for i in (0, 1))
                pull = lambda x, y: min(0.4, 2.1 / max(6, math.dist((x, y), (mx, my))))  # noqa: B023, E731
                out.append((wing, r, c, [(x + (mx - x) * pull(x, y), y + (my - y) * pull(x, y)) for x, y in piece]))
    return out


def butterfly(s: Inlay, cx: float, cy: float, k: float = 1.0, lit: int = PIECES, start: Point = (168, -104)) -> None:
    """96 pieces, 480 wide and 400 high at scale 1; ``lit`` of them are polished free, spreading from ``start``."""
    if not 0 <= lit <= PIECES:
        raise NacreError(f"一只蝴蝶是 {PIECES} 片，磨出来的不能比这个多")
    both = [(way, wing, r, c, [(way * x, y) for x, y in points]) for wing, r, c, points in _wings() for way in (-1, 1)]
    far = lambda points: math.dist((sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)), start)  # noqa: E731
    with s.side_by_side():
        for i, (way, wing, r, c, points) in enumerate(sorted(both, key=lambda p: far(p[4]))):
            placed = [(cx + x * k, cy + y * k) for x, y in points]
            if i < lit:
                s.shell(placed, 0.50 + 0.09 * r + 0.035 * c if wing == 0 else 0.06 + 0.10 * r + 0.03 * c, 0.9 * way + 0.2 * c, 0.09)
            else:
                s.dull(placed)
    ink = GOLD if lit == PIECES else "#8A6F4E"
    for way in (-1, 1):
        s.fill(strip(curve([(cx + way * 4 * k, cy - 38 * k), (cx + way * 12 * k, cy - 104 * k), (cx + way * 36 * k, cy - 166 * k)], 9, False), lambda f: 2.6 - 1.2 * f), ink)
        s.fill(oval(cx + way * 37 * k, cy - 168 * k, 5.4 * k, 3.8 * k, -1.1 * way, 14), ink)
    s.fill(oval(cx, cy - 32 * k, 8.5 * k, 11 * k), ink)
    s.fill(leaf(cx, cy - 24 * k, PI / 2, 150 * k, 20 * k, 0.62, 12), ink)


def plume(s: Inlay, x: float, y: float, a: float, k: float = 1.0, pieces: int = 286) -> None:
    """One tail feather with exactly ``pieces`` pieces; its eye is at ``(x, y)`` and the quill runs back along ``a``."""
    rings = ((126, 96, 30, 0.40), (99, 75, 26, 0.02), (74, 56, 23, 0.86), (49, 36, 14, 0.76))
    eye = sum(many for _, _, many, _ in rings) + 1
    barbs = pieces - eye
    if barbs < 40 or barbs % 2:
        raise NacreError(f"一根尾羽至少 {eye + 40} 片，去掉羽眼的 {eye} 片后要是双数")
    place = lambda points: turn(points, x, y, a, k)  # noqa: E731
    s.fill(place(strip([(900 * i / 30, 26 * sin(i / 30 * 2.4)) for i in range(31)], lambda f: 5 + 5 * f)), GOLD)
    many = barbs // 2
    for i in range(many - 1, -1, -1):  # from the quill up: loose barbs, the first ones bend round the eye
        f = i / (many - 1)
        u = -96 + 926 * f**1.2
        for way in (-1, 1):
            b, long = way * (3.12 - 1.04 * min(1, f * 2.2) ** 0.62), (262 if i % 2 else 226) - 96 * f
            root = (u, 26 * sin(max(0.0, u) / 900 * 2.4))
            line = curve([root, *((root[0] + long * q * cos(b + way * bend), root[1] + long * q * sin(b + way * bend)) for q, bend in ((0.35, -0.34), (0.7, -0.14), (1, 0.12)))], 4, False)
            s.shell(place(strip(line, lambda q: 1 + 8.5 * sin(PI * q**0.75))), 0.10 + 0.72 * f + 0.10 * (i % 2) + 0.05 * way, b + a + PI / 2, 0.09, 0.02)
    s.fill(place(oval(-20, 0, 137, 107, 0, 48)), LACQUER)
    inner = [*rings[1:], (24, 18, 0, 0)]
    with s.side_by_side():
        for (p, q, count, t), (p2, q2, *_) in zip(rings, inner):
            for i in range(count):
                u, v = (2 * PI * (i + e) / count for e in (0.05, 0.95))
                arc = [u + (v - u) * j / 4 for j in range(5)]
                s.shell(place([(-20 + p * cos(z), q * sin(z)) for z in arc] + [(-20 + (p2 + 4) * cos(z), (q2 + 4) * sin(z)) for z in arc[::-1]]), t + 0.03 * cos(u), (u + v) / 2 + a + PI / 2, 0.07, 0.02)
    s.shell(place(oval(-20, 0, 23, 17)), 0.52, a)


def tesserae(s: Inlay, box: tuple[float, float, float, float], count: int, last: int = 0) -> float:
    """One lozenge for each unit, up to 1,500, filling ``box`` row by row; the last ones in gold. Returns their size."""
    x, y, w, h = box
    if not 1 <= count <= 1500 or not 0 <= last <= count:
        raise NacreError("贝片能铺 1–1500 片，重点的几片不能比总数多；再多就写明一片代表几个")
    best = (0.0, 1, 1)
    for columns in range(1, count + 1):  # lozenges lock into each other: every second row moves in by half
        rows = math.ceil(count / columns)
        best = max(best, (min(w / (columns + 0.5), h / (rows + 1) * 1.25), columns, rows))
    size, columns, rows = best
    if size < 9:
        raise NacreError("一片太小，投出来看不清；放大 box，或一片代表几个")
    tall = size * 1.6
    left, top = x + (w - (columns + 0.5) * size) / 2, y + (h - (rows + 1) * tall / 2) / 2
    with s.side_by_side():
        for i in range(count):
            r, c = divmod(i, columns)
            cx, cy, a, b = left + (c + 0.5 + 0.5 * (r % 2)) * size, top + (r + 1) * tall / 2, size * 0.44, tall * 0.44
            points = [(cx - a, cy), (cx, cy - b), (cx + a, cy), (cx, cy + b)]
            if i < count - last:
                u, v = (cx - x) / w, (cy - y) / h
                s.shell(points, 0.55 + 0.55 * u + 0.30 * v + 0.10 * sin(7 * u + 5 * v), 0.0, 0.08, 0.02)
            else:
                s.pieces += 1
                s.fill(half(points, cx, cy, 1, 0), PALE_GOLD)
                s.fill(half(points, cx, cy, -1, 0), GOLD)
    return size


# ---------------------------------------------------------------- creatures and things


def peacock(s: Inlay) -> None:
    """A page-wide peacock whose tail runs out at the lower left; at home on 1280 × 720, head near (1120, 92)."""
    root, ends, gold, barbs = (952.0, 356.0), [], [], Inlay()
    for ring, (many, size) in enumerate(((14, 1.0), (12, 0.82), (10, 0.64), (8, 0.47), (6, 0.32))):
        for i in range(many):
            u = (i + 0.5 * (ring % 2)) / (many - 0.5)
            a, long = PI * (0.985 - 0.47 * u), (930 - 150 * u) * size
            ends.append((root[0] + long * cos(a), root[1] + long * sin(a) * 0.60 + 70 * size * (1 - u), ring, u))
    for ex, ey, ring, u in ends:
        line = curve([root, (root[0] * 0.55 + ex * 0.45, root[1] * 0.55 + ey * 0.45 - 64 * (1 - u * 0.6)), (ex, ey)], 20, False)
        gold.append(strip(line, lambda q: 1.3 + 0.9 * q))
        last = len(line) - 1
        for i in range(int(last * 0.34), last - 2):
            (x, y), (p, q) = line[i], line[i + 1]
            a, g = math.atan2(q - y, p - x), (i / last - 0.34) / 0.66
            w = (11 + 21 * g) * (1 - 0.10 * ring)
            for way in (-1, 1):
                barbs.fill(leaf(x + 3 * cos(a + way * PI / 2), y + 3 * sin(a + way * PI / 2), a + way * (0.62 - 0.2 * g), w, w * 0.24), hue(0.18 + 0.5 * g + 0.12 * ring + way * 0.05 + 0.2 * u))
    for points in gold:
        s.fill(points, GOLD)
    for color in sorted({c for c, _ in barbs.shapes}):  # barbs may cross: one colour after the other keeps the shapes few
        s.shapes += [shape for shape in barbs.shapes if shape[0] == color]
    for ex, ey, ring, _ in ends:
        a, z = math.atan2(ey - root[1], ex - root[0]), 25 * (1 - 0.09 * ring)
        for back, p, q, color in ((0, 1.52, 1.18, LACQUER), (0, 1.36, 1.02, SHELL[3]), (0.04, 1.18, 0.87, "#8A5A2E"), (0.10, 1.0, 0.74, SHELL[1]), (0.2, 0.68, 0.52, "#1F3F9E"), (0.32, 0.3, 0.26, SHELL[4])):
            s.fill(oval(ex + z * back * cos(a), ey + z * back * sin(a), z * p, z * q, a, 26), color)
    bough = curve([(820, 520), (900, 486), (1000, 464), (1096, 466), (1180, 440), (1300, 402)], 10, False)
    twig, shoot = curve([(1110, 464), (1160, 500), (1212, 556), (1226, 610)], 8, False), curve([(1190, 436), (1214, 388), (1250, 350)], 8, False)
    s.fill(strip(bough, lambda f: 4 + 11 * sin(PI * min(1, f * 0.55 + 0.02))), "#8E6A2E")
    s.fill(strip(twig, lambda f: 7 * (1 - f) + 1.5), "#8E6A2E")
    s.fill(strip(shoot, lambda f: 6 * (1 - f) + 1.5), "#8E6A2E")
    for x in (1006, 1036):
        s.line([(x, 384), (x + 1, 453)], GOLD, 4)
        for d in (-13, 2, 13):
            s.line([(x + 1, 453), (x + 1 + d, 461)], GOLD, 3)
    spine = curve([(918, 372), (958, 346), (1016, 336), (1074, 322), (1108, 276), (1104, 216), (1086, 160), (1092, 112), (1118, 92)], 9, False)
    widths, last = (34, 76, 104, 104, 74, 50, 39, 35, 32), len(spine) - 1

    def wide(f: float) -> float:
        i, r = int(f * 8), f * 8 % 1
        return widths[i] + (widths[min(8, i + 1)] - widths[i]) * r

    s.fill(strip(spine, lambda f: wide(f) + 7), LACQUER)
    for row in range(40):  # from the tail up: each row covers the roots of the one before
        f = (row + 0.5) / 40 * 0.955
        i, w = min(last - 1, int(f * last)), wide(f)
        (x, y), (p, q), (u, v) = spine[i], spine[max(0, i - 1)], spine[i + 1]
        a, many = math.atan2(v - q, u - p), max(3, round(w / (17 if w > 62 else 11.5)))
        z, places = w / many, [(j + 0.5 + (0.5 if row % 2 else 0)) / many - 0.5 for j in range(many)]
        spots = [(x - sin(a) * o * w, y + cos(a) * o * w, a + PI + o * 0.5, o) for o in places if abs(o) <= 0.5]
        with s.side_by_side():
            for cx, cy, b, _ in spots:
                s.fill(feather(cx, cy, b, z * 1.7 + 2.4, z * 1.18), LACQUER)
        with s.side_by_side():
            for cx, cy, b, o in spots:
                s.shell(feather(cx, cy, b, z * 1.7, z * 0.87), 0.98 - 0.62 * f + (0.07 if abs(o) > 0.27 else 0), a + PI / 2, 0.09, 0)
    for j in range(9):
        a = PI * 1.02 - 0.075 * j + 0.08
        s.fill(leaf(1058 - 6 * j, 322 + 7.5 * j, a, 182 - 9 * j, 24, 0.62, 9), LACQUER)
        s.shell(leaf(1056 - 6 * j, 322 + 7.5 * j, a, 176 - 9 * j, 19, 0.62, 9), 0.42 + 0.055 * j, a + PI / 2 + 0.12, 0.13)
    s.fill(oval(1122, 92, 23, 18, -0.12, 30), LACQUER)
    s.fill(oval(1122, 92, 20, 15.5, -0.12, 30), SHELL[7])
    s.fill([(1138, 84), (1168, 96), (1138, 101)], GOLD)
    s.fill(curve([(1106, 98), (1116, 103), (1128, 102), (1119, 108), (1108, 105)], 4), CREAM)
    s.fill(oval(1128, 88, 6.2, sides=18), CREAM)
    s.fill(oval(1129.5, 88, 3.1, sides=14), LACQUER)
    for j in range(6):
        a = -PI / 2 - 0.62 + j * 0.2
        s.line([(1116, 80), (1116 + 54 * cos(a), 80 + 54 * sin(a))], GOLD, 1.5)
        s.fill(oval(1116 + 54 * cos(a), 80 + 54 * sin(a), 7.2, 4.4, a, 16), SHELL[1] if j % 2 == 0 else SHELL[6])
    for line, f, way, size in ((twig, 0.30, 1, 40), (twig, 0.45, -1, 42), (twig, 0.66, 1, 44), (twig, 0.80, -1, 38), (shoot, 0.5, -1, 36), (shoot, 0.75, 1, 34), (bough, 0.62, -1, 44), (bough, 0.74, 1, 42), (bough, 0.90, 1, 40)):
        i = int(f * (len(line) - 1))
        a = math.atan2(line[i + 1][1] - line[i][1], line[i + 1][0] - line[i][0]) + way * 0.75
        s.shell(leaf(line[i][0] + 4 * cos(a), line[i][1] + 4 * sin(a), a, size, size * 0.44, 0.6), 0.18, a + PI / 2, 0.1, 0.05)
    for x, y, r, t in ((1150, 446, 32, 0.52), (1227, 614, 28, 0.60), (1249, 348, 25, 0.55), (1208, 430, 18, 0.5)):
        flower(s, x, y, r, t, 5, x)


def abalone(s: Inlay, cx: float, cy: float, k: float = 1.0, a: float = 0.0) -> None:
    """The inside of a shell, 620 wide and 460 high at scale 1: bands that grow away from the eye, with its row of holes."""
    rim = curve([(-300, 20), (-250, -130), (-110, -214), (70, -222), (220, -160), (306, -40), (292, 90), (190, 186), (30, 228), (-140, 200), (-256, 122)], 8)
    eye, place = (150.0, -52.0), lambda points: turn(points, cx, cy, a, k)
    s.fill(place([(x * 1.075, y * 1.085) for x, y in rim]), "#5A3B2A")
    s.fill(place([(x * 1.035, y * 1.04) for x, y in rim]), SHADE)
    many, rows = len(rim), 15
    at = lambda i, f: (eye[0] + (rim[i % many][0] - eye[0]) * f, eye[1] + (rim[i % many][1] - eye[1]) * f)  # noqa: E731
    with s.side_by_side():
        for r in range(rows):
            f0, f1 = ((r + e) / rows for e in (0.03, 0.97))
            f0, f1 = 0.05 + 0.95 * f0**0.86, 0.05 + 0.95 * f1**0.86
            step = 2 if r > 4 else 4
            for i in range(0, many, step):
                twist = int(r * 1.6)
                e = 0.05 if step == 2 else 0
                near = [at(i + twist + j, f0) for j in range(step + 1)]
                far = [at(i + twist + j, f1) for j in range(step + 1)]
                for side in (near, far):
                    side[0], side[-1] = (tuple(p + (q - p) * e for p, q in zip(*pair)) for pair in ((side[0], side[-1]), (side[-1], side[0])))
                wave = 0.5 + 0.075 * r + 0.17 * sin(2 * PI * (i + twist) / many * 2 + r * 0.5) + 0.06 * sin(2 * PI * (i + twist) / many * 5)
                s.shell(place(near + far[::-1]), wave, a + 2 * PI * i / many, 0.08, 0.05)
    for j in range(7):
        z = PI * (0.60 + 0.074 * j)
        r = 14 + 1.9 * j
        x, y = eye[0] + (300 + 16 * j) * cos(z), eye[1] + (222 - 3 * j) * sin(z)
        s.fill(place(oval(x, y, r * 1.35, r * 1.1, z)), CREAM)
        s.fill(place(oval(x + 1.5, y + 1.5, r * 1.05, r * 0.82, z)), LACQUER)


def crane(s: Inlay, x: float, y: float, k: float = 1.0) -> None:
    """A crane flying left with its wings up, 700 wide and 480 high at scale 1; ``(x, y)`` is its shoulder."""
    place = lambda points: turn(points, x, y, 0, k)  # noqa: E731
    pale = lambda t: 0.30 + 0.22 * t  # noqa: E731 - mint, cream and pink: a white bird in shell

    def wing(shift: Point, frm: float, to: float, long: float, back: bool) -> None:
        for i in range(15):  # flight feathers
            f = i / 14
            a, size = frm + (to - frm) * f, long * (1 - 0.42 * f**1.4)
            root = (shift[0] + 12 * i, shift[1] - 6 * sin(f * PI))
            s.fill(place(leaf(root[0], root[1], a, size + 6, 41, 1.15, 12)), LACQUER)
            s.shell(place(leaf(root[0], root[1], a, size, 33, 1.15, 12)), (0.74 + 0.16 * f) if not back else 0.90 + 0.10 * f, a + PI / 2, 0.08, 0.02)
        for row, (size, w) in enumerate(((0.52, 30), (0.36, 26), (0.22, 24))):  # coverts, paler towards the shoulder
            for i in range(15):
                f = i / 14
                a = frm + (to - frm) * f
                root, reach = (shift[0] + 12 * i, shift[1] - 6 * sin(f * PI)), long * size * (1 - 0.42 * f**1.4)
                s.fill(place(feather(root[0], root[1], a, reach + 5, w + 6)), LACQUER)
                s.shell(place(feather(root[0], root[1], a, reach, w)), pale(1 - row * 0.36) if not back else 0.62, a + PI / 2, 0.07, 0.02)

    wing((-40, -10), -2.62, -1.62, 300, True)
    for d in (0, 9):  # legs trail behind
        s.line(place([(190, 26 + d), (330, 58 + d), (430, 66 + d * 1.6)]), GOLD, 4.4 * k)
    for i in range(7):
        a = 0.10 + 0.085 * i
        s.fill(place(leaf(120, 8 + 3 * i, a, 176, 34, 0.5, 9)), LACQUER)
        s.shell(place(leaf(120, 8 + 3 * i, a, 170, 27, 0.5, 9)), 0.80 + 0.02 * i, a + PI / 2)
    neck = [turn([p], x, y, 0, k)[0] for p in curve([(-20, 6), (-92, -2), (-150, 24), (-214, 22), (-268, -6)], 9, False)]
    s.fill(strip(neck, lambda f: (62 * (1 - f) ** 1.6 + 25) * k), LACQUER)
    s.fill(place(oval(66, 14, 132, 46, 0.07, 40)), LACQUER)
    for row in range(9):
        for j in range(5):
            u, v = 176 - 27 * row, (j - 2 + (0.5 if row % 2 else 0)) * 18
            if (u - 66) ** 2 / 126**2 + v**2 / 40**2 <= 1:
                s.fill(place(feather(u - 14, 14 + v, 0.07, 44, 25)), LACQUER)
                s.shell(place(feather(u - 14, 14 + v, 0.07, 40, 20)), pale(0.2 + 0.09 * row), PI / 2, 0.07, 0.02)
    with s.side_by_side():
        for i in range(0, len(neck) - 1):
            f = i / (len(neck) - 1)
            (px, py), (qx, qy) = neck[i], neck[i + 1]
            a, w = math.atan2(qy - py, qx - px), (50 * (1 - f) ** 1.6 + 17) * k
            s.shell([(px - sin(a) * w / 2 * e, py + cos(a) * w / 2 * e) for e in (1, -1)] + [(qx - sin(a) * w / 2 * e * 0.98 - 1.2 * k * cos(a), qy + cos(a) * w / 2 * e * 0.98 - 1.2 * k * sin(a)) for e in (-1, 1)], pale(0.9) if f < 0.42 else 0.93, a + PI / 2, 0.06, 0.01)
    s.fill(place(oval(-280, -12, 21, 15, 0.35)), SHELL[3])
    s.fill(place(oval(-283, -22, 14, 7, 0.30)), "#D2452F")
    s.fill(place([(-296, -18), (-362, -6), (-294, -3)]), GOLD)
    s.fill(place(oval(-286, -13, 3.2, sides=12)), LACQUER)
    wing((-6, -4), -1.98, -0.46, 360, False)


def casket(s: Inlay, x: float, y: float, w: float, h: float, stage: int = 3, rnd: float = 0.34) -> None:
    """A lidded box, front face with its lower left corner at ``(x, y)``. Stage 0 bare wood, 1 lacquered, 2 inlaid under lacquer, 3 polished."""
    if stage not in (0, 1, 2, 3):
        raise NacreError("漆盒只有四个样子：0 木胎、1 上漆、2 贴贝、3 推光")
    dx, dy = w * rnd * 0.62, w * rnd * 0.42
    front, top, side = ((WOOD, WOOD_TOP, WOOD_SIDE) if stage == 0 else ("#2B1D19", "#43302A", "#1E1411"))
    line = "#7A5230" if stage == 0 else GOLD if stage == 3 else "#8A6A34"
    s.fill([(x, y - h), (x + w, y - h), (x + w + dx, y - h - dy), (x + dx, y - h - dy)], top)
    s.fill([(x + w, y), (x + w + dx, y - dy), (x + w + dx, y - h - dy), (x + w, y - h)], side)
    s.rect(x, y - h, w, h, front)
    lid = y - h * 0.70
    for points in ([(x, y - h), (x + w, y - h), (x + w + dx, y - h - dy)], [(x, lid), (x + w, lid), (x + w + dx, lid - dy)], [(x, y - 1), (x + w, y - 1), (x + w + dx, y - 1 - dy)], [(x + w, y), (x + w, y - h)], [(x, y), (x, y - h), (x + dx, y - h - dy), (x + w + dx, y - h - dy), (x + w + dx, y - dy)]):
        s.line(points, line, 2.2 if stage != 0 else 1.6)
    if stage == 0:
        for i in range(4):
            v = y - h * (0.12 + 0.15 * i)
            s.fill(strip(curve([(x + 8, v), (x + w * 0.35, v - 5), (x + w * 0.7, v + 3), (x + w - 8, v - 2)], 6, False), 1.6), "#9C6C3E")
    if stage < 2:
        return
    many = max(5, round(w / 26))
    for i in range(many):  # a border of small lozenges on the lid
        u, v, r = x + w * (i + 0.5) / many, y - h * 0.85, min(h * 0.085, w / many * 0.36)
        points = [(u - r * 1.2, v), (u, v - r), (u + r * 1.2, v), (u, v + r)]
        s.shell(points, 0.05 + 0.5 * i / many, 0.6) if stage == 3 else s.fill(points, "#4B6361" if i % 2 else "#5E5570")
    art, k = Inlay(7), min(w * 0.86 / 212, h * 0.62 / 128)
    branch(art, x + (w - 206 * k) / 2, y - h * 0.68 + (h * 0.66 - 122 * k) / 2 + 97 * k, k, "#8E6A2E" if stage == 3 else "#5A4426")
    s.shapes += art.shapes if stage == 3 else [(mix(color, "#2B1D19", 0.62), points) for color, points in art.shapes]


def open_casket(s: Inlay, x: float, y: float, w: float = 360, h: float = 150) -> None:
    """The box with its lid leaning back and light inside; ``(x, y)`` is the lower left corner of its front."""
    dx, dy, up = w * 0.267, w * 0.183, w * 0.545
    lid = [(x + dx, y - h - dy), (x + dx * 0.646, y - h - dy - up), (x + w + dx * 0.646, y - h - dy - up), (x + w + dx, y - h - dy)]
    s.fill(lid, "#43302A")
    s.line(lid, GOLD, 3)
    branch(s, x + dx + w * 0.11, y - h - dy - up * 0.285, w * 0.00367)
    s.fill([(x, y - h), (x + w, y - h), (x + w + dx, y - h - dy), (x + dx, y - h - dy)], CREAM)
    s.fill([(x + 16, y - h - 5), (x + w - 10, y - h - 5), (x + w + dx - 18, y - h - dy + 6), (x + dx + 6, y - h - dy + 6)], PALE_GOLD)
    s.fill([(x + w, y), (x + w + dx, y - dy), (x + w + dx, y - h - dy), (x + w, y - h)], "#1E1411")
    s.rect(x, y - h, w, h, "#2B1D19")
    s.line([(x, y), (x, y - h), (x + w, y - h), (x + w, y), (x, y)], GOLD, 3)
    s.line([(x + w, y - h), (x + w + dx, y - h - dy), (x + w + dx, y - dy), (x + w, y)], GOLD, 3)
    for i in range(12):
        u, v, r = x + w * (i + 0.5) / 12, y - h / 2, w / 27.7
        s.shell([(u - r, v), (u, v - r * 2.3), (u + r, v), (u, v + r * 2.3)], 0.05 + i * 0.07, 0.6)
