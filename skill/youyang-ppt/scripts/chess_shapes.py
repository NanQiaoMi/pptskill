"""A chessboard at sundown: one square is one, a lane is as long as its number, one piece is one part to play.

``field`` lays the board out in true perspective and tells where a square lies, so a piece placed further back is smaller
by itself. ``piece`` turns any of the six pieces from a half outline, ``cast`` gives it its long shadow. ``squares``
counts one by one, ``lanes`` compares numbers as distances walked, ``lineup`` sets a piece beside every name. Everything is
a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, CREAM, INK, RED = "#F5E8CC", "#FFF3D8", "#33213A", "#B5371E"
DUSK, SUN, LIGHT, GREEN, GREEN_DARK = "#B9432A", "#D0603E", "#F0DDB5", "#2E4F4A", "#1D3431"
IVORY, PLUM, DARK, CLAY = "#F8ECD0", "#3A2740", "#120A12", "#D65A3A"
PAGE: Box = (0, 0, 1280, 720)

_FOOT = [(72, 0), (75, 16), (66, 28), (57, 36), (55, 48)]
_PROFILES: dict[str, list[Point]] = {
    "pawn": [(62, 0), (64, 14), (56, 24), (48, 30), (46, 40), (34, 56), (24, 92), (20, 128), (22, 140), (38, 146), (40, 154), (24, 160), (31, 170), (38, 186), (39, 202), (33, 220), (20, 233), (0, 238)],
    "rook": [*_FOOT, (44, 66), (37, 110), (35, 186), (40, 200), (56, 212), (58, 226), (58, 252)],
    "bishop": [*_FOOT, (40, 70), (27, 110), (20, 190), (22, 204), (42, 212), (44, 223), (28, 231), (34, 256), (41, 284), (36, 320), (20, 350), (7, 362), (12, 374), (8, 386), (0, 389)],
    "queen": [(86, 0), (89, 20), (78, 34), (66, 42), (64, 56), (48, 76), (36, 130), (28, 200), (26, 262), (30, 276), (52, 284), (54, 296), (38, 304), (44, 350), (62, 412), (44, 404), (24, 420), (12, 424), (16, 436), (12, 448), (0, 452)],
    "king": [(92, 0), (95, 20), (84, 36), (72, 44), (70, 58), (54, 78), (40, 130), (31, 210), (28, 290), (32, 304), (56, 312), (59, 324), (42, 332), (40, 344), (50, 350), (50, 360), (42, 366), (52, 420), (66, 470), (58, 480), (34, 494), (12, 500), (0, 502)],
    "knight": [*_FOOT, (54, 60)],
}
_HEAD = [(-54, 56), (-47, 92), (-30, 132), (-12, 166), (-30, 178), (-58, 172), (-86, 164), (-102, 180), (-100, 206), (-80, 232), (-56, 264), (-32, 290), (-26, 330), (-4, 304), (22, 306), (48, 274), (62, 224), (66, 170), (60, 110), (54, 56)]
PROFILES = {kind: curve(half, 4, False) if kind != "rook" else half for kind, half in _PROFILES.items()}
HEAD = curve(_HEAD, 4)
HEIGHT = {"pawn": 238, "rook": 288, "knight": 330, "bishop": 389, "queen": 452, "king": 550}
KINDS = tuple(HEIGHT)


class ChessError(ValueError):
    """The board cannot be drawn like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 36) -> list[Point]:
    return [(x + a * cos(2 * PI * i / sides), y + (b or a) * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


# ---------------------------------------------------------------- the board


def field(paper: Print, horizon: float, *, middle: float = 640, high: float = 330, wide: float = 300, light: str = LIGHT, dark: str = GREEN, box: Box = PAGE, far: int = 14) -> Callable[[float, float], tuple[float, float, float]]:
    """The board running to the horizon. Returns ``at(u, z)``: where that spot lies and how large things are there.

    ``u`` counts squares to the right of ``middle``; ``z`` is the distance, 1 being the front, and squares are 1 deep."""
    right, low = box[0] + box[2], box[1] + box[3]
    at = lambda u, z: (middle + u * wide / z, horizon + high / z, 1 / z)  # noqa: E731
    paper.rect(box[0], horizon, box[2], low - horizon, mix(light, dark, 0.55))
    depth = [high / (low - horizon) * 0.98 + k for k in range(far)]
    for tone, odd in ((light, 0), (dark, 1)):
        for j, (near, back) in enumerate(zip(depth, depth[1:])):
            left_u = math.floor((box[0] - middle) * back / wide) - 1
            for i in range(left_u, math.ceil((right - middle) * back / wide) + 1):
                if (i + j) % 2 == odd:
                    crop(paper, [[at(i, near)[:2], at(i + 1, near)[:2], at(i + 1, back)[:2], at(i, back)[:2]]], tone, box)
    return at


def _outline(kind: str) -> list[list[Point]]:
    """The whole silhouette, y upwards, foot in the middle of the base."""
    half = PROFILES[kind]
    out = [[(-r, h) for r, h in half] + [(r, h) for r, h in half[::-1]]]
    if kind == "knight":
        out.append(HEAD)
    if kind == "rook":
        out += [_rect(u, 250, 28, 38) for u in (-58, -14, 30)]
    if kind == "king":
        out += [_rect(-7, 494, 14, 56), _rect(-23, 520, 46, 13)]
    return out


def cast(paper: Print, kind: str, x: float, y: float, size: float, *, lean: float = 0.62, flat: float = 0.24, color: str = GREEN_DARK, box: Box = PAGE) -> None:
    """The long shadow of a low sun behind the piece, falling to the front left; a negative ``lean`` turns it right."""
    shapes = [[(x + (u * 0.92 - h * lean) * size, y + h * flat * size) for u, h in shape] for shape in _outline(kind)]
    crop(paper, [*shapes, _oval(x, y, PROFILES[kind][0][0] * size * 1.05, PROFILES[kind][0][0] * size * 0.27)], color, box)


def piece(paper: Print, kind: str, x: float, y: float, size: float = 1.0, color: str = IVORY, *, turn: float = 0, flip: bool = False, foot: bool = True, box: Box = PAGE) -> None:
    """A piece standing on (x, y): lit from the left, dark on the right. ``turn`` topples it about its foot."""
    c, s, f = cos(turn) * size, sin(turn) * size, -1 if flip else 1
    put = lambda shape, tone: crop(paper, [[(x + u * f * c + h * s, y + u * f * s - h * c) for u, h in shape]], tone, box)  # noqa: E731
    pale = sum(int(color[i:i + 2], 16) for i in (1, 3, 5)) > 420
    dim, deep, shine = mix(color, DARK, 0.22 if pale else 0.30), mix(color, DARK, 0.40 if pale else 0.52), mix(color, "#FFFFFF", 0.55 if pale else 0.20)
    half = PROFILES[kind]
    if foot and not turn:
        crop(paper, [_oval(x, y, half[0][0] * size, half[0][0] * size * 0.20)], deep, box)
    strip = lambda a, b: [(r * a, h) for r, h in half] + [(r * b, h) for r, h in half[::-1]]  # noqa: E731
    for a, b, tone in ((-1, 1, color), (0.28, 1, dim), (0.68, 1, deep), (-0.72, -0.46, shine)):
        put(strip(a * f, b * f) if flip else strip(a, b), tone)
    if kind == "knight":
        put(HEAD, color)
        put(curve([(-4, 304), (22, 306), (48, 274), (62, 224), (66, 170), (60, 110), (54, 56), (22, 56), (30, 120), (32, 190), (20, 246)], 5), dim)
        put(curve([(22, 306), (48, 274), (62, 224), (66, 170), (60, 110), (54, 56), (44, 56), (48, 130), (50, 200), (40, 258)], 5), deep)
        for k in range(4):
            put([(66 - k * 1.5, 150 + k * 34), (38 - k * 3, 158 + k * 34), (64 - k * 4, 164 + k * 34)], dim)
        put(_oval(-48, 238, 6.5, sides=16), deep)
        put(_oval(-90, 192, 4, 6, sides=12), deep)
        put(_ribbon(curve([(-98, 176), (-76, 184), (-60, 182)], 5, False), lambda _: 3), deep)
    if kind == "rook":
        for u, tone in ((-58, color), (-14, color), (30, dim)):
            put(_rect(u, 250, 28, 38), tone)
        put(_rect(48, 250, 10, 38), deep)
    if kind == "bishop":
        put(_ribbon([(4, 318), (31, 284)], lambda _: 6), deep)
    if kind == "king":
        put(_rect(-7, 494, 14, 56), color)
        put(_rect(-23, 520, 46, 13), color)
        put(_rect(2, 494, 5, 56), deep)


# ---------------------------------------------------------------- the numbers


def squares(paper: Print, count: int, box: Box, *, marked: Sequence[int] = (), across: int = 0, mark: str = CLAY, light: str = LIGHT, dark: str = GREEN, rim: str = PLUM) -> list[Box]:
    """A board seen from straight above with exactly ``count`` squares, counted from the top left; those in ``marked`` stand out."""
    if not 4 <= count <= 120:
        raise ChessError("棋盘要 4–120 格，再多就数不清了")
    if any(not 1 <= i <= count for i in marked):
        raise ChessError("要标的格子从 1 数起，不能超过总数")
    x, y, w, h = box
    across = across or min((n for n in range(2, count + 1) if math.ceil(count / n) * n - count < n), key=lambda n: (count % n != 0) * 0.35 + abs(math.log(n / math.ceil(count / n) / (w / h))))
    rows, frame = math.ceil(count / across), 14
    step = min((w - 2 * frame) / across, (h - 2 * frame) / rows)
    if step < 22:
        raise ChessError("地方太小，一格看不清；放大一些，或者少放几格")
    left, top = x + (w - step * across) / 2, y + (h - step * rows) / 2
    spots = [(left + step * (i % across), top + step * (i // across), step, step) for i in range(count)]
    lines = [(left, top, step * across, step * (count // across))] + ([(left, top + step * (count // across), step * (count % across), step)] if count % across else [])
    for u, v, a, b in lines:
        paper.rect(u - frame, v - frame, a + 2 * frame, b + 2 * frame, rim)
    for tone, odd in ((light, 0), (dark, 1)):
        for i, spot in enumerate(spots, 1):
            if i not in marked and ((i - 1) % across + (i - 1) // across) % 2 == odd:
                paper.rect(*spot, tone)
    for odd, tone in ((0, mark), (1, mix(mark, DARK, 0.10))):  # neighbours stay two squares
        for i in marked:
            if ((i - 1) % across + (i - 1) // across) % 2 == odd:
                paper.rect(*spots[i - 1], tone)
    return spots


def lanes(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, ground: str = PAPER, kind: str = "pawn") -> list[tuple[float, float]]:
    """A lane of squares for every number: its piece has walked exactly that far. Returns the end and the foot of each lane."""
    if not 2 <= len(values) <= 6 or min(values) <= 0:
        raise ChessError("要 2–6 条道，数都要大于 0")
    if min(values) < max(values) * 0.06:
        raise ChessError("最短的不到最长的百分之六，棋子没地方站；换一种画法")
    x, y, w, h = box
    pitch = h / len(values)
    deep = min(46.0, pitch * 0.34)
    tall = min(pitch - deep - 14, 128.0)
    if tall < 34 or w < 300:
        raise ChessError("地方太小；每条道至少 80 高，整张图至少 300 宽")
    size, cell, out = tall / HEIGHT[kind], w / 24, []
    rest, rest_dark = mix(ground, GREEN, 0.10), mix(ground, GREEN, 0.18)
    ends = [w * v / max(values) for v in values]
    feet = [y + pitch * (i + 1) - deep for i in range(len(values))]
    for start, tones in ((0, ((rest, 0), (rest_dark, 1))), (1, ((LIGHT if ground != LIGHT else CREAM, 0), (GREEN, 1)))):
        for tone, odd in tones:
            for end, foot, number in zip(ends, feet, range(1, len(values) + 1)):
                color = CLAY if start and odd and number == focus else tone
                a, b = (end, w) if not start else (0, end)
                for k in range(24):
                    lo, hi = max(a, k * cell), min(b, (k + 1) * cell)
                    if k % 2 == odd and hi - lo > 0.05:
                        paper.rect(x + lo, foot, hi - lo, deep, color)
    for number, (end, foot) in enumerate(zip(ends, feet), 1):
        paper.rect(x, foot + deep, end, 5, INK)
        px = x + end - PROFILES[kind][0][0] * size - 4
        piece(paper, kind, max(px, x + PROFILES[kind][0][0] * size), foot + 2, size, CLAY if number == focus else PLUM, foot=False)
        out.append((x + end, foot))
    return out


def lineup(paper: Print, kinds: Sequence[str], box: Box, *, focus: int | None = None, color: str = PLUM) -> list[Point]:
    """Pieces side by side on one line, all to the same scale; returns the top of each."""
    if not 2 <= len(kinds) <= 6 or any(k not in KINDS for k in kinds):
        raise ChessError("要 2–6 枚棋子，可选：" + "、".join(KINDS))
    x, y, w, h = box
    step, size = w / len(kinds), min((h - 18) / max(HEIGHT[k] for k in kinds), w / len(kinds) / 210)
    if size < 0.2:
        raise ChessError("地方太小，棋子看不清；放大一些，或者少放几枚")
    foot, out = y + h - 18, []
    cell = w / (len(kinds) * 4)
    for tone, odd in ((LIGHT, 0), (GREEN, 1)):
        for k in range(len(kinds) * 4):
            if k % 2 == odd:
                paper.rect(x + cell * k, foot, cell, 18, tone)
    for i, kind in enumerate(kinds, 1):
        mid = x + step * (i - 0.5)
        piece(paper, kind, mid, foot + 1, size, CLAY if i == focus else color, foot=False)
        out.append((mid, foot - HEIGHT[kind] * size))
    return out
