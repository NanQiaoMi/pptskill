"""A walled garden: white walls, dark tiles, and openings through which the next thing is seen.

Openings carry the numbers. ``gates`` cuts round gates whose area is the number; ``passage`` sets doors of one size
one behind another in true perspective, so a door looks as small as it is far; in ``windows`` one window is one.
Everything is flat. A wall is laid over the scene with a hole in it, so nothing needs a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from functools import cache

from cyanotype_shapes import Print, _leaf, _ribbon, curve, mix
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Pieces = list[tuple[str, list[list[Point]]]]
PI, cos, sin = math.pi, math.cos, math.sin

WALL, INK, RED, WINE, SKIN = "#F5F2EA", "#28302F", "#B93622", "#8E2417", "#E9C7A6"
TILE, SLATE, STEP, PAVING, SEAM, EAVE, SHADE = "#66706E", "#414A4A", "#8D9793", "#A9B3AC", "#9AA59E", "#DFDCD1", "#DEDFD4"
SKY, AIR, FAR, NEAR, WATER, SHINE, GRASS, PATH = "#CFDCD6", "#E3E8D6", "#C6D5C6", "#A5BCA9", "#B4CBC4", "#D5E2DB", "#8FAE8A", "#CBD0C6"
NIGHT, DUSK, LAMP = "#26312F", "#35433F", "#F3E6BF"
WALLS = (WALL, "#ECEEE4", "#E2E8DE", "#F1F0E6")
KINDS = ("moon", "octagon", "begonia")


class GardenError(ValueError):
    """The garden cannot be laid out like this; the message says what to change."""


# ---------------------------------------------------------------- cutting


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 24) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box) -> None:
    """Lay shapes down, cut off at the edge of ``box``."""
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def pierced(paper: Print, outer: Sequence[Point], holes: Sequence[Sequence[Point]], color: str) -> None:
    """One shape with openings in it."""
    turned = [q if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]])) >= 0 else q[::-1] for q in (list(outer), *map(list, holes))]
    paper.layers.append((color, [turned[0], *(q[::-1] for q in turned[1:])]))


def tidy(paper: Print) -> None:
    """Fewer shapes, same picture: a piece goes down with an earlier layer of its colour if nothing between touches it."""
    Extent = tuple[float, float, float, float]
    span = lambda q: (min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q))  # noqa: E731
    apart = lambda a, b: a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]  # noqa: E731
    layers: list[tuple[str, list[list[Point]], list[Extent]]] = []
    for color, shapes in paper.layers:
        if len(color) > 7:  # what lets light through stays where it is
            layers.append((color, list(shapes), [span([p for q in shapes for p in q])]))
            continue
        whole = [shapes] if any(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]])) < 0 for q in shapes) else [[q] for q in shapes]
        for piece in whole:  # an outline with its holes stays together
            extent, home = span([p for q in piece for p in q]), None
            for layer in reversed(layers):
                if layer[0] == color:
                    home = layer
                    if any(not apart(extent, e) for e in layer[2]):
                        break  # it lies on its own colour, so further down is not safe
                elif any(not apart(extent, e) for e in layer[2]):
                    break
            if home is None:
                layers.append((color, list(piece), [extent]))
            else:
                home[1].extend(piece)
                home[2].append(extent)
    paper.layers = [(color, shapes) for color, shapes, _ in layers]


def opening(kind: str, x: float, y: float, r: float) -> list[Point]:
    """The outline of a door that is ``2 * r`` high: ``moon`` round, ``octagon``, or ``begonia`` with four lobes."""
    if kind == "octagon":
        k = r / cos(PI / 8)
        return [(x + k * cos(PI / 8 + PI / 4 * i), y + k * sin(PI / 8 + PI / 4 * i)) for i in range(8)]
    if kind == "begonia":
        far, lobe, out = r * 0.46, r * 0.54, []
        reach = PI / 4 + math.asin(far * sin(PI / 4) / lobe)
        for i in range(4):
            t = PI / 2 * i
            out += [(x + far * cos(t) + lobe * cos(t + u), y + far * sin(t) + lobe * sin(t + u)) for u in (reach * (j / 12 - 1) for j in range(25))]
        return out
    if kind != "moon":
        raise GardenError("门的形状只有 moon、octagon、begonia")
    return _oval(x, y, r, sides=96)  # the same for every size, so that areas compare exactly


# ---------------------------------------------------------------- what stands in the garden; every foot is at (0, 0)


def _pavilion() -> Pieces:
    roof = curve([(-122, -112), (-92, -108), (-52, -138), (-8, -186)], 8, False) + curve([(8, -186), (52, -138), (92, -108), (122, -112)], 8, False) + curve([(122, -112), (94, -92), (0, -88), (-94, -92), (-122, -112)], 8, False)
    wood = [_rect(u - 3.5, -92, 7, 84) for u in (-72, -26, 26, 72)] + [_rect(-80, -86, 160, 7), _rect(-80, -34, 160, 4), _rect(-92, -8, 184, 11)]
    wood += [_rect(u, -32, 2.6, 24) for u in range(-68, 72, 11) if abs(u) > 24]
    ribs = [_ribbon(curve([(0, -184), (u * 0.36, -140), (u, -94)], 8, False), 1.6) for u in (-78, -52, -26, 0, 26, 52, 78)]
    return [("#6B4A35", wood), (SLATE, [roof, _oval(0, -191, 6, 8, sides=18), _oval(0, -202, 3.6, sides=12)]), (TILE, ribs)]


def _rock() -> Pieces:
    left = [(-75, 0), (-91, -52), (-67, -92), (-85, -138), (-57, -182), (-63, -220), (-29, -260)]
    right = [(41, -240), (31, -198), (61, -164), (43, -120), (71, -78), (55, -32), (77, 0)]
    holes = ((-23, -200, 14, 20, 0.4), (13, -142, 19, 13, -0.5), (-39, -107, 11, 17, 0.2), (11, -64, 22, 14, 0.3), (17, -220, 8, 12, -0.3))
    lit = curve([*left, (-23, -240), (-45, -208), (-39, -172), (-63, -132), (-49, -86), (-69, -46), (-53, 0)], 8)
    dark = curve([*right, (35, 0), (37, -52), (25, -92), (33, -142), (15, -182), (25, -222)], 8)
    return [
        ("#8C9691", [curve([*left, (-7, -244), (15, -272), *right], 9)]), ("#B4BCB4", [lit]), ("#6B7572", [dark]),
        ("#4A5553", [_oval(*h) for h in holes]), (WATER, [_oval(x + 2, y + 3, a * 0.7, b * 0.7, t) for x, y, a, b, t in holes[:4]]),
    ]


def _bamboo(high: float = 360, lean: float = -36, seed: int = 1, wide: float = 9) -> Pieces:
    q, joints = random.Random(seed), max(4, int(high / 62))
    at = lambda u: (lean * u**1.4, -high * u)  # noqa: E731
    stalk, light, leaves = [], [], []
    for i in range(joints):
        (a, b), (c, d) = at(i / joints), at((i + 1) / joints - 0.012)
        stalk.append([(a - wide / 2, b), (a + wide / 2, b), (c + wide / 2, d), (c - wide / 2, d)])
        light.append([(a - wide / 2, b), (a - wide * 0.2, b), (c - wide * 0.2, d), (c - wide / 2, d)])
    tufts = max(2, int(high / 42))
    for i in range(tufts):
        u = 0.42 + 0.58 * i / (tufts - 1)
        x, y = at(u)
        x, side = x + q.uniform(-30, 30), q.choice((-1, 1))
        leaves.append(_ribbon([at(u - 0.04), (x, y)], 1.6))
        leaves += [_leaf(x, y, PI / 2 + (j - 2) * 0.42 + q.uniform(-0.15, 0.15) - side * 0.35, q.uniform(36, 56), 9, 0.15 * side, 8) for j in range(5)]
    return [("#3E6E52", stalk), ("#7BA685", light), ("#3E6E52", leaves)]


def _plantain(seed: int = 1, leaves: int = 6) -> Pieces:
    q = random.Random(seed)
    out: Pieces = [("#7E9460", [_ribbon(curve([(-5, 0), (0, -50), (2, -86)], 8, False), lambda u: 17 - 6 * u)])]
    for i in range(leaves):
        turn, long = -PI / 2 + (i / (leaves - 1) - 0.5) * 2.5 + q.uniform(-0.08, 0.08), q.uniform(118, 150)
        bend = 0.55 if turn > -PI / 2 else -0.55
        rib = [(long * u * cos(turn + bend * u), -82 + long * u * sin(turn + bend * u)) for u in (j / 22 for j in range(23))]
        halves = []
        for side in (1, -1):
            edge = []
            for j, (x, y) in enumerate(rib):
                (a, b), (c, d) = rib[max(0, j - 1)], rib[min(22, j + 1)]
                t, wide = math.atan2(d - b, c - a), 25 * sin(PI * min(1, (j / 22) ** 0.8)) ** 0.6 * (0.62 if j in (9, 14, 18) else 1) + 1
                edge.append((x - side * wide * sin(t), y + side * wide * cos(t)))
            halves.append(edge)
        out += [("#5E8F62", [halves[0] + rib[::-1]]), ("#467551", [halves[1] + rib[::-1]]), ("#B7CC94", [_ribbon(rib, 2.4)])]
    return out


def _pine() -> Pieces:
    wood = [_ribbon(curve([(0, 0), (-12, -50), (14, -96), (-6, -140), (26, -184)], 10, False), lambda u: 18 - 12 * u), _ribbon(curve([(8, -90), (50, -104), (84, -98)], 8, False), 6), _ribbon(curve([(-4, -136), (-46, -146), (-74, -138)], 8, False), 5)]
    out: Pieces = [("#6B5140", wood)]
    for x, y, w in ((78, -106, 56), (-66, -146, 54), (26, -196, 62), (20, -150, 34)):
        cloud = [(x + w * cos(t), y - (w * 0.42 * abs(sin(t)) ** 0.7 if sin(t) < 0 else -4) * (1 + 0.12 * sin(t * 9))) for t in (PI + PI * i / 26 for i in range(27))]
        out += [("#3F6B55", [cloud]), ("#5F8C6E", [[(x + 0.8 * (a - x) - 4, y + (b - y) * 0.62 - w * 0.13) for a, b in cloud]])]
    return out


def _lotus(seed: int = 1, count: int = 6, wide: float = 150) -> Pieces:
    q, pads, veins, stems, outer, inner = random.Random(seed), [], [], [], [], []
    for i in range(count):
        x, y, r = -wide / 2 + wide * (i + 0.5) / count + q.uniform(-8, 8), q.uniform(-14, 18), q.uniform(17, 29)
        pads.append([(x, y)] + [(x + r * cos(t), y + r * 0.38 * sin(t)) for t in (0.3 + 5.7 * j / 24 for j in range(25))])
        veins += [_ribbon([(x, y), (x + r * 0.82 * cos(t), y + r * 0.31 * sin(t))], 1) for t in (1, 1.9, 2.8, 3.7, 4.6, 5.4)]
    for x, high in ((-wide * 0.22, 46), (wide * 0.20, 62)):
        stems.append(_ribbon([(x, 4), (x + 3, -high)], 2.4))
        outer += [_leaf(x + 3, 4 - high, -PI / 2 + k * 0.55, 23, 12, 0, 8) for k in (-2, -1, 1, 2)]
        inner += [_leaf(x + 3, 4 - high, -PI / 2 + k * 0.4, 25, 11, 0, 8) for k in (-0.6, 0.6)]
    return [("#4F7F69", stems + pads), ("#8FB49C", veins), ("#EBC9C0", outer), ("#F8E9E2", inner)]


def _bridge() -> Pieces:
    deck = curve([(-150, 0), (-96, -30), (0, -74), (96, -30), (150, 0)], 12, False)
    arch = [(52 * cos(t), -52 * sin(t)) for t in (PI * i / 24 for i in range(25))]
    rail = [_ribbon([(x, y - 19) for x, y in deck], 3.4)] + [_ribbon([(x, y), (x, y - 22)], 3.4) for x, y in deck[4:-4:5]]
    joints = [_ribbon([(53 * cos(t), -53 * sin(t)), (66 * cos(t), -66 * sin(t))], 1.6) for t in (PI * i / 13 for i in range(1, 13))]
    return [("#7D8883", rail), ("#EEEDE4", [deck + arch]), ("#7D8883", [_ribbon(deck, 4), *joints])]


def _visitor(umbrella: bool = True) -> Pieces:
    coat = curve([(-15, 0), (-13, -44), (-9, -76), (9, -76), (14, -42), (18, 0)], 6)
    hair = curve([(-10, -86), (-8, -97), (8, -97), (10, -84), (4, -90), (-4, -91)], 5)
    out: Pieces = [(INK, [_rect(-9, -2, 7, 8), _rect(4, -2, 7, 8), coat]), (SKIN, [_oval(0, -86, 9.5)]), (INK, [hair])]
    if umbrella:
        top = [(7 + 58 * cos(t), -106 + 40 * sin(t)) for t in (PI + PI * i / 24 for i in range(25))] + [(65 - 116 * i / 40, -106 - 6 * abs(sin(PI * i / 8))) for i in range(41)]
        ribs = [_ribbon(curve([(7, -146), (7 + u * 0.6, -134), (7 + u, -108)], 8, False), 1.8) for u in (-35, -12, 12, 35)]
        out[-1][1].append(_ribbon([(11, -54), (7, -138)], 2.6))
        out += [(RED, [top]), (WINE, ribs), (INK, [_ribbon([(7, -154), (7, -144)], 3.4)])]
    return out


THINGS: dict[str, Callable[..., Pieces]] = {"pavilion": _pavilion, "rock": _rock, "canes": _bamboo, "plantain": _plantain, "pine": _pine, "lotus": _lotus, "bridge": _bridge, "visitor": _visitor}


@cache
def _pieces(name: str, args: tuple) -> Pieces:
    if name not in THINGS:
        raise GardenError(f"园子里没有 {name}；可用：{'、'.join(THINGS)}")
    return THINGS[name](*args)


def put(paper: Print, name: str, x: float, y: float, size: float, box: Box, *args, flip: float = 1, tint: tuple[str, float] | None = None) -> None:
    """Stand one thing with its foot at (x, y), cut off at ``box``. ``flip=-0.6`` with a ``tint`` is its reflection."""
    for color, shapes in _pieces(name, args):
        crop(paper, [[(x + a * size, y + b * size * flip) for a, b in q] for q in shapes], mix(color, *tint) if tint else color, box)


def mirrored(paper: Print, name: str, x: float, y: float, size: float, box: Box, *args) -> None:
    """The thing and, under it, its image in the water."""
    put(paper, name, x, y, size, box, *args)
    put(paper, name, x, y + 4 * size, size, box, *args, flip=-0.55, tint=(WATER, 0.68))


# ---------------------------------------------------------------- walls


def frame(paper: Print, kind: str, x: float, y: float, r: float, wide: float) -> None:
    """The brick edge of an opening. It lies outside: the opening itself stays exactly as large as asked."""
    at = lambda e: opening(kind, x, y, r + e)  # noqa: E731
    pierced(paper, at(wide), [at(-0.5)], TILE)
    pierced(paper, at(wide), [at(wide * 0.82)], SLATE)
    pierced(paper, at(wide * 0.14), [at(-0.5)], SLATE)
    if kind == "moon" and wide >= 8:
        count = max(16, round(r / 4.8))
        for t in (2 * PI * i / count for i in range(count)):
            paper.fill(_ribbon([(x + (r + wide * k) * cos(t), y + (r + wide * k) * sin(t)) for k in (0.14, 0.84)], max(1.0, wide * 0.075)), SLATE)


def coping(paper: Print, x0: float, x1: float, top: float | Callable[[float], float], size: float = 1.0) -> None:
    """The row of tiles on a wall; ``top`` is where the wall begins, a number or a wave. Reaches 46 above, 29 below (times ``size``)."""
    at = top if callable(top) else lambda _: top
    n = 80 if callable(top) else 1
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    strip = lambda a, b: [(x, at(x) + a * size) for x in xs] + [(x, at(x) + b * size) for x in reversed(xs)]  # noqa: E731
    box = (x0, -100, x1 - x0, 900)
    step = 32 * size
    tiles = [(x, at(x)) for x in (x0 + step * (i + 0.5) for i in range(int((x1 - x0) / step) + 1))]
    paper.fill(strip(-32, 8), SLATE)
    paper.fill(strip(-44, -28), TILE)
    paper.fill(strip(-46, -40), SLATE)
    crop(paper, [q for x, y in tiles for q in (_rect(x - 4.5 * size, y - 28 * size, 9 * size, 37 * size), _oval(x, y + 9 * size, 7.5 * size, sides=18))], TILE, box)
    crop(paper, [q for x, y in tiles for q in (_oval(x, y + 9 * size, 3.4 * size, sides=12), [(x + step / 2 + 11 * size * cos(t), at(x + step / 2) + (6 + 13 * sin(t)) * size) for t in (PI * i / 10 for i in range(11))])], SLATE, box)
    paper.fill(strip(22, 29), EAVE)


def floor(paper: Print, y: float, x: float | None = None, color: str = PAVING, seam: str = SEAM) -> None:
    """The paving in front of the wall, down to the edge of the page; with ``x`` the seams run towards that point."""
    paper.rect(0, y, 1280, 720 - y, color)
    if x is not None:
        crop(paper, [_ribbon([(x + (a - x) * 0.78, y + 7), (x + (a - x) * 1.25, 720)], 2) for a in range(-300, 1700, 78)], seam, (0, y + 7, 1280, 713 - y))
    paper.rect(0, y, 1280, 7, SLATE)


def sill(paper: Print, x: float, y: float, wide: float, high: float = 14) -> None:
    """The step under a gate."""
    paper.rect(x - wide / 2, y, wide, high, TILE)
    paper.rect(x - wide / 2, y, wide, 3, STEP)


def shadow(paper: Print, box: Box, seed: int = 9, stalks: int = 2, size: float = 1.0, color: str = SHADE) -> None:
    """Bamboo thrown on the wall by the sun: one pale colour, no edge."""
    x, y, w, h = box
    q = random.Random(seed)
    for i in range(stalks):
        foot, head = x + w * (0.80 + 0.18 * i / max(1, stalks - 1)), x + w * (0.30 + 0.42 * i / max(1, stalks - 1))
        line = curve([(foot, y + h), ((foot + head) / 2 + 4, y + h * 0.5), (head, y)], 10, False)
        crop(paper, [_ribbon(line, 9 * size)], color, box)
        for k in range(5):
            a, b = line[int((0.38 + 0.15 * k) * (len(line) - 1))]
            a += q.uniform(-26, 14) * size
            crop(paper, [_leaf(a, b, PI / 2 + (j - 2) * 0.44 + 0.5 + q.uniform(-0.15, 0.15), q.uniform(48, 76) * size, 12 * size, 0.15, 8) for j in range(5)], color, box)


# ---------------------------------------------------------------- views through an opening


SCENES = ("grove", "yard", "bridge", "pavilion", "pine")


def scene(paper: Print, name: str, x: float, y: float, r: float, seed: int = 5) -> None:
    """A view that fills the square around a round opening; lay the wall over it afterwards."""
    if name not in SCENES:
        raise GardenError(f"没有 {name} 这处景；可用：{'、'.join(SCENES)}")
    q, box, size = random.Random(seed), (x - r - 2, y - r - 2, 2 * r + 4, 2 * r + 2), r / 172
    at = lambda points: [(x + a * r, y + b * r) for a, b in points]  # noqa: E731
    stand = lambda what, a, b, k, *args: put(paper, what, x + a * r, y + b * r, k * size, box, *args)  # noqa: E731
    paper.rect(*box, AIR)
    crop(paper, [curve(at([(-1.3, 0.3), (-0.7, -0.22), (-0.2, 0.02), (0.45, -0.42), (1.3, 0.05), (1.3, 1.2), (-1.3, 1.2)]), 9)], FAR, box)
    crop(paper, [curve(at([(-1.3, 0.1), (-0.4, 0.12), (0.3, -0.04), (1.3, 0.2), (1.3, 1.4), (-1.3, 1.4)]), 9)], NEAR, box)
    line = {"grove": 0.62, "yard": 0.56, "bridge": 0.30, "pavilion": 0.34, "pine": 0.50}[name]
    wet = name in {"bridge", "pavilion"}
    crop(paper, [_rect(box[0], y + line * r, box[2], r * (1 - line) + 4)], WATER if wet else GRASS, box)
    if wet:
        crop(paper, [_oval(x + q.uniform(-1, 1) * r, y + q.uniform(line + 0.05, 1) * r, q.uniform(8, 30) * size, 1.2, sides=12) for _ in range(20)], SHINE, box)
    if name == "grove":
        for a, k, high, lean, s in ((-0.42, 1.0, 300, -30, 1), (0.02, 1.12, 300, 24, 2), (0.40, 0.95, 300, 40, 4)):
            stand("canes", a, 0.95, k, high, lean, s, 11)
    elif name == "yard":
        stand("plantain", -0.34, 0.86, 1.02, 3)
        stand("rock", 0.44, 0.90, 0.62)
    elif name == "pine":
        stand("pine", -0.10, 0.84, 1.15)
        stand("rock", 0.60, 0.92, 0.42)
    elif name == "bridge":
        mirrored(paper, "bridge", x - 0.02 * r, y + 0.34 * r, 0.98 * size, box)
        stand("lotus", -0.10, 0.74, 1.35, 3, 6, 170)
        stand("canes", 0.86, 0.30, 0.9, 230, -40, 6, 8)
    else:
        mirrored(paper, "pavilion", x - 0.24 * r, y + 0.35 * r, 0.98 * size, box)
        stand("pine", 0.56, 0.44, 0.86)
        stand("lotus", -0.46, 0.82, 1.0, 7, 5, 170)
        stand("rock", 0.52, 0.98, 0.52)


def gate(paper: Print, x: float, foot: float, r: float, view: str, *, wall: str = WALL, seed: int = 5) -> float:
    """A round gate standing on the ground at ``foot`` with a view behind it. Gives how wide its edge is."""
    wide = 9 + r * 0.055
    scene(paper, view, x, foot - r, r, seed)
    pierced(paper, _rect(x - r - 4, foot - 2 * r - 4, 2 * r + 8, 2 * r + 4), [opening("moon", x, foot - r, r)], wall)
    frame(paper, "moon", x, foot - r, r, wide)
    sill(paper, x, foot - 6, r * 0.76)
    return wide


# ---------------------------------------------------------------- measured gardens


def radii(values: Sequence[float], widest: float, tallest: float, gap: float = 36) -> list[float]:
    """How large round gates must be so that every area is its number and the row still fits."""
    if not 1 <= len(values) <= 5 or min(values) <= 0:
        raise GardenError("一面墙上开 1–5 道门，每个数都要大于 0")
    roots = [math.sqrt(v) for v in values]
    unit = min((widest - gap * (len(values) - 1) - 18 * len(values)) / (2.11 * sum(roots)), (tallest - 9) / (2.055 * max(roots)))
    if unit * min(roots) < 34:
        raise GardenError("最小的门太小，看不见里面的景；合并掉太小的数，或者把图放大")
    return [unit * v for v in roots]


def passage(paper: Print, distances: Sequence[float], x: float, y: float, r: float, *, visitor: bool = True, plants: bool = True, wall: str = WALL) -> list[tuple[str, float, float, float]]:
    """Doors of one size one behind another, 2–5, seen through the first one, which has radius ``r`` around (x, y).

    A door that is twice as far from the eye looks half as large. The eye stands 0.57 of the whole way before the
    first door. ``plants=False`` leaves the yards between the walls empty. Gives kind, x, y and radius of every door as drawn.
    """
    whole = distances[-1] - distances[0] if len(distances) > 1 else 0
    if not 2 <= len(distances) <= 5 or whole <= 0:
        raise GardenError("要 2–5 道门，距离从近到远")
    eye = 0.57 * whole
    sizes = [eye / (eye + d - distances[0]) for d in distances]
    if any(b > a * 0.88 for a, b in zip(sizes, sizes[1:])):
        raise GardenError("有两道门离得太近，叠在一起分不开；合并掉一道")
    k = r / 290
    mid, level = x + 50 * k, y + 30 * k  # the eye looks a little to the right, below the middle of the door
    count = len(distances)
    kinds = ["moon" if i in (0, count - 1) else KINDS[1 + (i - 1) % 2] for i in range(count)]
    doors = [(kind, mid - 50 * k * s, level - 30 * k * s, r * s) for kind, s in zip(kinds, sizes)]
    box = (x - r - 4, y - r - 4, 2 * r + 8, 2 * r + 4)
    ground = lambda s: level + 260 * k * s  # noqa: E731
    paper.rect(*box, AIR)
    kind, a, b, last = doors[-1]
    crop(paper, [curve([(a + u * last * 3, b + v * last) for u, v in ((-1.1, 0.1), (-0.6, -0.25), (-0.3, -0.5), (0, -0.15), (0.3, -0.65), (0.6, -0.15), (1.1, -0.25), (1.1, 1.2), (-1.1, 1.2))], 10)], FAR, box)
    crop(paper, [_rect(box[0], b + last * 0.34, box[2], last * 1.3)], WATER, box)
    mirrored(paper, "pavilion", a - 0.06 * last, b + 0.40 * last, last / 175, box)
    if plants:
        put(paper, "lotus", a + 0.36 * last, b + 0.86 * last, last / 190, box, 4, 5, 150)
        put(paper, "rock", a - 0.70 * last, b + last, last / 210, box)
    for i in range(count - 1, 0, -1):
        s, before = sizes[i], sizes[i - 1]
        kind, a, b, door = doors[i]
        top, foot, front = level - 330 * k * s, ground(s), ground(before)
        pierced(paper, overlap(_rect(a - 3 * r, top, 6 * r, foot - top), _rect(*box)), [opening(kind, a, b, door)], WALLS[1 + (i - 1) % 3])
        coping(paper, box[0], box[0] + box[2], top, 0.8 * s * k)
        frame(paper, kind, a, b, door, 26 * s * k)
        middle = (s + before) / 2
        crop(paper, [_rect(box[0], foot, box[2], front - foot + 2)], GRASS, box)
        road = lambda s, half: (mid - (50 + half) * k * s, mid - (50 - half) * k * s)  # noqa: E731
        crop(paper, [[(road(s, 70)[0], foot), (road(s, 70)[1], foot), (road(before, 96)[1], front + 2), (road(before, 96)[0], front + 2)]], PATH, box)
        crop(paper, [_rect(box[0], foot, box[2], 4 * s * k)], TILE, box)
        crop(paper, [_rect(road(middle, 84)[0], foot + (front - foot) * (z / 5) ** 1.3, 168 * k * middle, 1.6) for z in range(1, 5)], PAVING, box)
        # plants stand at both sides of the road, just inside the door in front
        _, c, _, near = doors[i - 1]
        stand, m = ground(middle), middle * k
        if not plants:
            pass
        elif i % 3 == 1:
            put(paper, "pine", c + near - 78 * k * before, stand + 6 * k, 1.26 * m, box)
            put(paper, "plantain", c - near + 74 * k * before, stand + 10 * k, 1.10 * m, box, 8)
        elif i % 3 == 2:
            put(paper, "rock", c + near - 78 * k * before, stand + 8 * k, 1.06 * m, box)
            put(paper, "canes", c - near + 45 * k * before, stand + 6 * k, 1.13 * m, box, 330, 26, 8, 9)
            put(paper, "canes", c - near + 78 * k * before, stand + 10 * k, 1.03 * m, box, 280, 30, 9, 9)
        else:
            put(paper, "plantain", c - near + 88 * k * before, stand + 8 * k, 1.06 * m, box, 5)
            put(paper, "canes", c + near - 68 * k * before, stand + 4 * k, 1.20 * m, box, 300, -30, 3, 9)
        if visitor and i == 1:
            put(paper, "visitor", a - 6 * k, stand + 6 * k, 0.96 * m, box)
    pierced(paper, _rect(box[0] - 1, box[1] - 1, box[2] + 2, box[3] + 1), [opening("moon", x, y, r)], wall)
    frame(paper, "moon", x, y, r, 24 * k)
    sill(paper, x, y + r - 8 * k, 220 * k, 18 * k)
    return doors


def windows(paper: Print, count: int, done: int, box: Box, columns: int) -> list[Point]:
    """Lattice windows in a white wall: one is one. An open one shows green; one still to come is a blind niche."""
    x, y, w, h = box
    rows = math.ceil(count / columns)
    cell = min(w / columns, h / rows)
    if not 0 <= done <= count or cell < 24:
        raise GardenError("窗太小或个数不对；一扇至少 24px，开了的不能比总数多")
    left, top, r = x + (w - cell * columns) / 2, y + (h - cell * rows) / 2, cell * 0.42
    spots = [(left + cell * (i % columns + 0.5), top + cell * (i // columns + 0.5)) for i in range(count)]
    kinds = [KINDS[(i % columns + i // columns) % 3] for i in range(count)]
    edge, bar = max(1.6, r * 0.13), max(1.0, r * 0.075)
    with paper.apart():
        for i, ((a, b), kind) in enumerate(zip(spots, kinds)):
            hollow = i >= done
            paper.fill(opening(kind, a, b, r + edge), STEP if hollow else SLATE)
            paper.fill(opening(kind, a, b, r), "#E2E8DE" if hollow else GRASS, 1)
            if hollow:
                continue
            if r >= 24:  # what grows behind the lattice
                for turn, long in ((-2.55, 0.80), (-2.05, 1.15), (-1.57, 1.35), (-1.09, 1.15), (-0.59, 0.80)):
                    paper.fill(_leaf(a, b + r * 0.60, turn, r * long, r * 0.26, 0.25 * (turn + PI / 2), 8), "#3E6E52", 2)
            for shape in _lattice(kind, a, b, r, bar):
                paper.fill(shape, WALL, 3)
    return spots


def _lattice(kind: str, x: float, y: float, r: float, bar: float) -> list[list[Point]]:
    if kind == "moon":  # eight spokes that stop at a small ring
        ring = [_ribbon([(x + r * 0.36 * cos(t), y + r * 0.36 * sin(t)) for t in (2 * PI * i / 24 for i in range(25))], bar)]
        return ring + [_ribbon([(x + r * k * cos(t), y + r * k * sin(t)) for k in (0.36, 0.99)], bar) for t in (PI / 4 * i for i in range(8))]
    if kind == "octagon":  # upright bars
        return [_ribbon([(x + u * r, y - v * r), (x + u * r, y + v * r)], bar) for u, v in ((-0.6, 0.80), (-0.2, 0.98), (0.2, 0.98), (0.6, 0.80))] + [_ribbon([(x - r * 0.98, y), (x + r * 0.98, y)], bar)]
    square = [(x + 0.44 * r * a, y + 0.44 * r * b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
    return [_ribbon([p, q], bar) for p, q in zip(square, square[1:])] + [_ribbon([(x + 0.44 * r * a, y + 0.44 * r * b), (x + 0.97 * r * a, y + 0.97 * r * b)], bar) for a, b in ((0, -1), (1, 0), (0, 1), (-1, 0))]
