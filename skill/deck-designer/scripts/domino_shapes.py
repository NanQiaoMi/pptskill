"""Dominoes on a mustard table: one tile is one, the tile in place n has n pips, and who knocks whom is cause and effect.

Tiles are solids in a small 3D world and are only then projected, so near ones are large, a falling tile rests exactly on
the next one, and every shadow falls the same way. ``trail`` and ``snake`` place a run, ``settle`` lets its first tiles
fall, ``draw`` paints them for a ``Camera``; ``fit`` moves the camera so that a run fills a box. ``lanes``, ``run`` and
``stages`` are the three materials, ``stacks`` compares numbers by piles. Flat polygons only.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Spot = tuple[float, float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

MUSTARD, STRAW, SHADE, IVORY, INK, ACCENT = "#E9B83C", "#F6DFA0", "#C08E22", "#FBF3DF", "#1E1A17", "#98190B"
SAND, RED, WINE, BRASS, UMBER = "#D8B65F", "#C8321F", "#8E1E12", "#D9A441", "#6B3B12"
PAGE: Box = (0, 0, 1280, 720)
TALL, WIDE, THICK, ROUND = 2.0, 1.0, 0.40, 0.10
PITCH = 1.45  # from one tile to the next; a tile reaches the next one while this is under TALL + THICK
SUN = (0.50, -1.0, 0.42)
MOST_PIPS, MOST_TILES = 18, 100


class DominoError(ValueError):
    """The tiles cannot be set up like this; the message says what to change."""


def _dot(a: Spot, b: Spot) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a: Spot, b: Spot) -> Spot:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _cross(a: Spot, b: Spot) -> Spot:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _unit(a: Spot) -> Spot:
    long = math.sqrt(_dot(a, a))
    return a[0] / long, a[1] / long, a[2] / long


def _hull(points: Iterable[Point]) -> list[Point]:
    points, out = sorted(set(points)), []
    for row in (points, points[::-1]):
        part: list[Point] = []
        for q in row:
            while len(part) > 1 and (part[-1][0] - part[-2][0]) * (q[1] - part[-2][1]) <= (part[-1][1] - part[-2][1]) * (q[0] - part[-2][0]):
                part.pop()
            part.append(q)
        out += part[:-1]
    return out


def _bounds(points: Iterable[Point]) -> tuple[float, float, float, float]:
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _rim(bends: int) -> list[Point]:
    """The rounded outline of a face, as (across, up)."""
    w, r = WIDE / 2, ROUND
    corners = ((w - r, r, -PI / 2), (w - r, TALL - r, 0.0), (r - w, TALL - r, PI / 2), (r - w, r, PI))
    return [(x + r * cos(a + PI / 2 * i / bends), y + r * sin(a + PI / 2 * i / bends)) for x, y, a in corners for i in range(bends + 1)]


# ---------------------------------------------------------------- one tile


@dataclass(frozen=True)
class Tile:
    """A tile that stands at (x, z) and falls towards ``head``; ``lean`` is how far, 0 upright, a quarter turn flat."""

    x: float
    z: float
    head: float = 0.0
    lean: float = 0.0
    pips: int = 0
    red: bool = False
    lift: float = 0.0
    thick: float = THICK

    def at(self, along: float, across: float, up: float) -> Spot:
        """``along`` runs from the struck face (0) to the leading one (thick); the tile turns on its leading bottom edge."""
        u, c, s = along - self.thick, cos(self.lean), sin(self.lean)
        go, high = self.thick / 2 + u * c + up * s, up * c - u * s
        return self.x + go * cos(self.head) + across * sin(self.head), high + self.lift, self.z + go * sin(self.head) - across * cos(self.head)

    def solid(self, bends: int = 3) -> list[Spot]:
        return [self.at(a, u, h) for a in (0.0, self.thick) for u, h in _rim(bends)]

    def axes(self) -> tuple[Spot, Spot, Spot]:
        """Unit directions: out of the leading face, across, and up the tile."""
        o = self.at(0, 0, 0)
        return _unit(_sub(self.at(self.thick, 0, 0), o)), _sub(self.at(0, 1, 0), o), _sub(self.at(0, 0, 1), o)


def apart(a: Tile, b: Tile) -> tuple[float, Spot]:
    """How far apart two tiles are and the direction from a to b that shows it; below zero they run into each other."""
    one, two, pa, pb = a.axes(), b.axes(), a.solid(), b.solid()
    ways = [*one, *two]
    for u in one:
        for v in two:
            w = _cross(u, v)
            if _dot(w, w) > 1e-9:
                ways.append(_unit(w))
    best = (-math.inf, (0.0, 0.0, 0.0))
    for w in ways:
        da, db = [_dot(q, w) for q in pa], [_dot(q, w) for q in pb]
        for gap, way in ((min(db) - max(da), w), (min(da) - max(db), (-w[0], -w[1], -w[2]))):
            if gap > best[0]:
                best = gap, way
    return best


# ---------------------------------------------------------------- setting them up


def trail(count: int, *, start: Point = (0.0, 0.0), head: float = 0.0, turns: Sequence[float] = (), gaps: Sequence[float] = (), pips: int | None = None, red: Sequence[int] = ()) -> list[Tile]:
    """A run of standing tiles. ``turns`` and ``gaps`` are the bend in degrees and the distance from each tile to the next;
    the last one repeats. Tile n has n pips; with more than eighteen tiles ``pips`` has to say what all of them show."""
    if not 1 <= count <= MOST_TILES:
        raise DominoError("一列放 1–100 张牌")
    if pips is None and count > MOST_PIPS:
        raise DominoError("一张牌最多十八点；超过十八张要用 pips 统一点数，并在注脚写明")
    (x, z), way, tiles = start, math.radians(head), []
    for i in range(count):
        tiles.append(Tile(x, z, way, pips=i + 1 if pips is None else pips, red=i + 1 in red))
        bend = math.radians(turns[min(i, len(turns) - 1)]) if turns else 0.0
        step = gaps[min(i, len(gaps) - 1)] if gaps else PITCH
        x, z, way = x + step * cos(way + bend / 2), z + step * sin(way + bend / 2), way + bend
    return tiles


def snake(count: int, across: int, *, row: float = 2.9, pitch: float = PITCH, pips: int = 6) -> list[Tile]:
    """A run that goes right, turns back, and so on away from the viewer; ``across`` tiles to a straight."""
    if not 1 <= count <= MOST_TILES or across < 3:
        raise DominoError("一共 1–100 张牌，一排至少 3 张")
    long, bow, tiles = pitch * (across - 1), PI * row / 2, []
    for i in range(count):
        n, s = divmod(i * pitch, long + bow)
        back = int(n) % 2
        if s <= long:
            x, z, way = s, 0.0, 0.0
        else:
            way = (s - long) / (row / 2)
            x, z = long + row / 2 * sin(way), row / 2 * (1 - cos(way))
        tiles.append(Tile(long - x if back else x, n * row + z, PI - way if back else way, pips=pips))
    return tiles


def settle(tiles: Sequence[Tile], fallen: int) -> list[Tile]:
    """Knock the first ``fallen`` tiles over: each comes to rest on the next one, or flat on the table when it reaches none."""
    if not 0 <= fallen <= len(tiles):
        raise DominoError("倒下的不能比总数多")
    out = list(tiles)
    for i in reversed(range(fallen)):
        a, after = out[i], out[i + 1] if i + 1 < len(out) else None
        if after is None:
            out[i] = replace(a, lean=PI / 2)
            continue
        if apart(a, after)[0] < 0:
            raise DominoError("两张牌挨得太近，还没倒就碰上了；把间距放大")
        free, hit = 0.0, None
        for step in range(1, 91):
            if apart(replace(a, lean=math.radians(step)), after)[0] < 0:
                hit = math.radians(step)
                break
            free = math.radians(step)
        if hit is None:
            free = PI / 2
        else:
            for _ in range(40):
                mid = (free + hit) / 2
                free, hit = (free, mid) if apart(replace(a, lean=mid), after)[0] < 0 else (mid, hit)
        out[i] = replace(a, lean=free)
    return out


def spots(n: int) -> list[Point]:
    """Where n pips sit on a face, as (across, up): up to nine on the upper half, the rest on the lower one."""
    if not 0 <= n <= MOST_PIPS:
        raise DominoError("一张牌只有 0–18 点")
    corners, sides, ends = [(-1, 1), (1, -1), (1, 1), (-1, -1)], [(-1, 0), (1, 0)], [(0, 1), (0, -1)]

    def half(k: int) -> list[Point]:
        ring = corners[: 2 * min(2, k // 2)] + (sides if k >= 6 else []) + (ends if k >= 8 else [])
        return ring + ([(0, 0)] if k % 2 else [])

    high = min(n, 9)
    return [(u * 0.27, TALL * c + v * 0.27) for k, c in ((high, 0.75), (n - high, 0.25)) for u, v in half(k)]


# ---------------------------------------------------------------- looking at them


@dataclass(frozen=True)
class Camera:
    """Where the eye is, what it looks at, how long the lens is and where that point lands on the page."""

    eye: Spot
    look: Spot
    lens: float = 1000.0
    mid: Point = (640.0, 360.0)
    _axes: tuple[Spot, Spot, Spot] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        ahead = _unit(_sub(self.look, self.eye))
        side = _unit(_cross((0.0, 1.0, 0.0), ahead))
        object.__setattr__(self, "_axes", (side, _cross(ahead, side), ahead))

    def see(self, q: Spot) -> Point:
        v = _sub(q, self.eye)
        side, up, ahead = self._axes
        far = _dot(v, ahead)
        if far <= 0.05:
            raise DominoError("镜头离牌太近，牌跑到镜头后面去了；把镜头退远")
        return self.mid[0] + self.lens * _dot(v, side) / far, self.mid[1] - self.lens * _dot(v, up) / far


def from_afar(*, left: float = 28.0, above: float = 38.0, look: Spot = (0.0, 0.0, 0.0)) -> Camera:
    """An almost parallel view for charts: tiles far and near keep nearly one size. Angles in degrees."""
    a, b, d = math.radians(left), math.radians(above), 150.0
    return Camera((look[0] - d * sin(a) * cos(b), look[1] + d * sin(b), look[2] - d * cos(a) * cos(b)), look, 5000.0)


def _drop(q: Spot, o: Spot = (0.0, 0.0, 0.0), out: Spot = (0.0, 1.0, 0.0)) -> Spot:
    """Follow the light from a point down to a plane."""
    k = _dot(_sub(o, q), out) / _dot(SUN, out)
    return q[0] + k * SUN[0], q[1] + k * SUN[1], q[2] + k * SUN[2]


def shadow(tile: Tile, camera: Camera) -> list[Point]:
    return _hull(camera.see(_drop(q)) for q in tile.solid())


def ghost(paper: Print, tile: Tile, camera: Camera, color: str, *, lean: float = PI / 2) -> None:
    """Where the tile was, or lay, as one flat patch."""
    paper.fill(_hull(camera.see(q) for q in replace(tile, lean=lean).solid()), color)


def raised(paper: Print, tile: Tile, camera: Camera, *, table: str = STRAW, floor: str = SHADE) -> None:
    """A tile just put back on its feet: three fading patches show it coming up from the table."""
    for lean, strength in ((90, 0.20), (62, 0.36), (34, 0.55)):
        ghost(paper, tile, camera, mix(table, floor, strength), lean=math.radians(lean))
    draw(paper, [tile], camera, floor=None)


def extent(tiles: Sequence[Tile], camera: Camera, *, shadows: bool = True) -> tuple[float, float, float, float]:
    points = [camera.see(q) for tile in tiles for q in tile.solid()]
    return _bounds(points + ([p for tile in tiles for p in shadow(tile, camera)] if shadows else []))


def fit(tiles: Sequence[Tile], camera: Camera, box: Box) -> Camera:
    """The same view, moved and zoomed so that the tiles and their shadows fill ``box`` without leaving it."""
    x, y, w, h = box
    left, top, right, bottom = extent(tiles, camera)
    k = min(w / (right - left), h / (bottom - top))
    mid = x + w / 2 - k * ((left + right) / 2 - camera.mid[0]), y + h / 2 - k * ((top + bottom) / 2 - camera.mid[1])
    return replace(camera, lens=camera.lens * k, mid=mid)


def _meet(one: Sequence[Point], two: Sequence[Point]) -> bool:
    """Whether two convex outlines on the page overlap."""
    for shape in (one, two):
        for (ax, ay), (bx, by) in zip(shape, [*shape[1:], shape[0]]):
            u, v = by - ay, ax - bx
            a, b = [x * u + y * v for x, y in one], [x * u + y * v for x, y in two]
            if max(a) <= min(b) + 0.01 or max(b) <= min(a) + 0.01:
                return False
    return True


def _layers(tiles: Sequence[Tile], camera: Camera) -> list[list[int]]:
    """Tiles from the back to the front, in as few layers as can be: within one layer nothing hides anything.

    Of two tiles, the one on the eye's side of the plane between them hides the other."""
    views, eye = [_hull(camera.see(q) for q in tile.solid()) for tile in tiles], camera.eye
    boxes = [_bounds(view) for view in views]
    behind: list[set[int]] = [set() for _ in tiles]
    for i, a in enumerate(tiles):
        for j in range(i):
            p, q = boxes[i], boxes[j]
            if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3] and _meet(views[i], views[j]):
                gap, way = apart(a, tiles[j])
                wall = max(_dot(s, way) for s in a.solid()) + gap / 2
                front, back = (i, j) if _dot(eye, way) < wall else (j, i)
                behind[front].add(back)
    out: list[list[int]] = []
    left = set(range(len(tiles)))
    while left:
        row = sorted(i for i in left if not behind[i] & left)
        if not row:
            raise DominoError("这几张牌互相遮成一圈，分不出前后；换个镜头或挪开一张")
        out.append(row)
        left -= set(row)
    return out


def _paint(paper: Print, tile: Tile, before: Tile | None, camera: Camera, box: Box, size: float) -> None:
    """One tile: ebony behind, bone in front, pips on the face that gets struck."""
    x, y, w, h = box
    window = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    bends = 6 if size > 230 else 4 if size > 90 else 2

    def put(shape: list[Point], color: str, rank: int) -> None:
        paper.fill(overlap(shape, window), color, rank)

    see = lambda a, u, v: camera.see(tile.at(a, u, v))  # noqa: E731
    face, back, dusk = (RED, WINE, "#4A0D06") if tile.red else (IVORY, INK, UMBER)
    rim, seam = _rim(bends), tile.thick * 0.62
    put(_hull(camera.see(q) for q in tile.solid(bends)), back, 0)
    leading = tile.at(tile.thick, 0, 0)
    if _dot(_sub(camera.eye, leading), tile.axes()[0]) > 0:  # seen from the far side: all ebony, a shade by the light
        lit = -_dot(tile.axes()[0], _unit(SUN))
        put([see(tile.thick, u, v) for u, v in rim], mix(back, "#FFFFFF", 0.0 if tile.red else 0.10 if lit > 0.2 else 0.03), 2)
    for start, end, base in ((seam, tile.thick, back), (0.0, seam, face)):
        for (u0, v0), (u1, v1) in zip(rim, [*rim[1:], rim[0]]):
            o = tile.at(start, u0, v0)
            out = _sub(tile.at(start, u0 + v1 - v0, v0 + u0 - u1), o)
            if _dot(_sub(camera.eye, o), out) <= 0 or math.dist((u0, v0), (u1, v1)) < 1e-9:
                continue
            lit = -_dot(_unit(out), _unit(SUN))
            step = 0 if lit > 0.55 else 1 if lit > 0.2 else 2
            step = min(step, 1) if size < 150 else step  # small tiles get by with two tones
            tone = mix(base, "#FFFFFF", (0.22, 0.12, 0.05)[step]) if base == INK else mix(base, dusk, (0.04, 0.20, 0.34)[step])
            put([see(start, u0, v0), see(end, u0, v0), see(end, u1, v1), see(start, u1, v1)], tone, 1)
    out = tuple(-v for v in tile.axes()[0])
    o = tile.at(0, 0, 0)
    if _dot(_sub(camera.eye, o), out) <= 0:
        return
    front, away = [see(0, u, v) for u, v in rim], _dot(SUN, out) >= 0
    put(front, mix(face, dusk, 0.13) if away else face, 2)
    if before is not None and not away:
        cast = [q for q in before.solid(bends) if _dot(_sub(q, o), out) > -1e-6]
        shade = overlap(_hull(camera.see(_drop(q, o, out)) for q in cast), front) if len(cast) > 2 else []
        if len(shade) > 2:
            put(shade, mix(face, dusk, 0.30), 3)
    mark = IVORY if tile.red else INK
    if size > 34:
        put([see(0, u, v) for u, v in ((-0.38, TALL / 2 - 0.014), (0.38, TALL / 2 - 0.014), (0.38, TALL / 2 + 0.014), (-0.38, TALL / 2 + 0.014))], mark, 6)
    dots, sides = [(u, v, 0.098, mark) for u, v in spots(tile.pips)], 28 if size > 230 else 18 if size > 90 else 10
    for u, v, r, color in ([(0.0, TALL / 2, 0.055, IVORY if tile.red else BRASS)] if size > 60 else []) + dots:
        put([see(0, u + r * cos(2 * PI * i / sides), v + r * sin(2 * PI * i / sides)) for i in range(sides)], color, 7 if v == TALL / 2 else 6)


def draw(paper: Print, tiles: Sequence[Tile], camera: Camera, *, floor: str | None = SHADE, box: Box = PAGE) -> None:
    """Every shadow on the table first, then the tiles from the back to the front. Tiles that do not meet on the page share
    their shapes, so a hundred of them stay a few dozen paths."""
    x, y, w, h = box
    window = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if floor:
        for tile in tiles:
            paper.fill(overlap(shadow(tile, camera), window), floor)
    for row in _layers(tiles, camera):
        with paper.apart():
            for i in row:
                near = tiles[i - 1] if i and math.dist((tiles[i].x, tiles[i].z), (tiles[i - 1].x, tiles[i - 1].z)) < 3.4 else None
                left, top, right, bottom = _bounds(camera.see(q) for q in tiles[i].solid())
                _paint(paper, tiles[i], near, camera, box, math.hypot(right - left, bottom - top))


# ---------------------------------------------------------------- numbers


def _whole(values: Sequence[float], least: int, most: int) -> list[int]:
    if any(isinstance(v, bool) or v != int(v) or not least <= v <= most for v in values):
        raise DominoError(f"一张牌是一个，数要是 {least}–{most} 的整数；更大的数先换个单位，或者换一种画法")
    return [int(v) for v in values]


def lanes(paper: Print, values: Sequence[float], box: Box, *, total: int | None = None, focus: int | None = None, floor: str = SAND) -> list[tuple[Point, Point]]:
    """Rows of equally many tiles, as many of them down as the number says. Where each row begins and ends, first row on top."""
    if not 2 <= len(values) <= 5:
        raise DominoError("要 2–5 列牌")
    values = _whole(values, 0, 24)
    total = total or max(values) + 1
    if not max(values) <= total <= 24:
        raise DominoError("每列的总数要装得下最大的数，最多 24 张")
    row, rows = 3.5, []
    for i, value in enumerate(values):
        line = trail(total, start=(0.0, (len(values) - 1 - i) * row), pips=6)
        if i + 1 == focus and value:
            line[value - 1] = replace(line[value - 1], red=True)
        rows.append(settle(line, value))
    tiles = [tile for line in rows for tile in line]
    camera = fit(tiles, from_afar(left=19, above=33), box)
    if camera.lens / 150 * TALL < 26:
        raise DominoError("地方太小，牌看不清；放大一些，或者少放几列")
    draw(paper, tiles, camera, floor=floor, box=box)
    return [(camera.see((line[0].x - 0.4, 0.8, line[0].z)), camera.see((line[-1].x + 0.4, 0.8, line[-1].z))) for line in rows]


def run(paper: Print, count: int, down: int, box: Box, *, across: int = 0, red: Sequence[int] = (), floor: str = SAND) -> list[Tile]:
    """One long run winding away, ``count`` tiles in all, the first ``down`` of them fallen."""
    if not 1 <= count <= MOST_TILES:
        raise DominoError("牌最多 100 张，再多就数不清了")
    if not 0 <= down <= count:
        raise DominoError("倒下的不能比总数多")
    best: tuple[float, list[Tile], Camera] | None = None
    for wide in [across] if across else range(4, 26):
        tiles = snake(count, wide)
        camera = fit(tiles, from_afar(left=5, above=46), box)
        if best is None or camera.lens > best[0]:
            best = camera.lens, tiles, camera
    lens, tiles, camera = best
    if lens / 150 * TALL < 26:
        raise DominoError("地方太小，牌看不清；放大一些，或者少放几张")
    tiles = settle([replace(q, red=i in red) for i, q in enumerate(tiles, 1)], down)
    draw(paper, tiles, fit(tiles, camera, box), floor=floor, box=box)
    return tiles


def stages(paper: Print, count: int, box: Box, *, focus: int | None = None, floor: str = SAND) -> list[Point]:
    """Steps as a row of tiles: those before ``focus`` are down, the red one holds, the rest still stand. Feet of each."""
    if not 2 <= count <= 6:
        raise DominoError("一排放 2–6 步")
    x, _, w, h = box
    if w / count < 60 or h < 110:
        raise DominoError("地方太小，牌看不清；放大一些，或者少放几步")
    tiles = settle(trail(count, gaps=(1.9,), red=(focus,) if focus else ()), (focus or 1) - 1)
    camera = fit(tiles, from_afar(left=26, above=26), box)
    draw(paper, tiles, camera, floor=floor, box=box)
    return [camera.see((tile.x, 0.0, tile.z - WIDE / 2)) for tile in tiles]


def stacks(paper: Print, values: Sequence[float], box: Box, *, each: float = 1.0, focus: int | None = None, floor: str = SAND) -> list[tuple[Point, Point]]:
    """Piles of tiles lying flat, one tile for every ``each``; what is left over is a thinner tile, so a pile is exactly as
    high as its number. The middle of the top and of the foot of every pile."""
    if not 2 <= len(values) <= 5 or min(values) <= 0 or each <= 0:
        raise DominoError("要 2–5 摞牌，数都要大于 0")
    if max(values) / each > 24:
        raise DominoError("一摞最多 24 张；把 each 调大，让一张牌代表更多")
    tiles, ends = [], []
    for i, value in enumerate(values):
        high, left = 0.0, value / each
        while left > 1e-9:
            part = min(1.0, left)
            tiles.append(Tile(i * 3.6 - 1.0 + THICK * (1 - part) / 2, 0.0, 0.0, PI / 2, pips=0, red=i + 1 == focus and left <= 1, lift=high, thick=THICK * part))
            high, left = high + THICK * part, left - part
        ends.append((i * 3.6 - 1.0 + (THICK + TALL) / 2, high))
    camera = fit(tiles, from_afar(left=0, above=16), box)
    draw(paper, tiles, camera, floor=floor, box=box)
    return [(camera.see((x, high, -WIDE / 2)), camera.see((x, 0.0, -WIDE / 2))) for x, high in ends]


# ---------------------------------------------------------------- the picture on the cover

COVER_TURNS = (3, 3, 3, 14, -6, 0, 30, 44, 34, 20, 14, 8, 0)
COVER_GAPS = (1.45, 1.45, 1.5, 2.2, 1.8, 1.9, 2.3, 2.38, 2.38, 2.2, 1.9)


def held(count: int = 12, *, stop: int = 5, camera: Camera | None = None) -> tuple[list[Tile], Camera]:
    """The run of the cover: the first ones fall one after the other, the red one stands, the rest bend away behind it."""
    tiles = trail(count, head=-4, turns=COVER_TURNS, gaps=COVER_GAPS, red=(stop,))
    return settle(tiles, stop - 1), camera or Camera((2.4, 7.4, -7.6), (5.2, 0.4, 2.6), 960, (722, 398))
