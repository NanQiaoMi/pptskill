"""Sun prints: paper brushed with blue, things laid on it, and light. What was covered stays white.

There is only blue and white. A thing that lets light through (glass) comes out half blue; the longer the light, the
deeper the blue. Every specimen is drawn once and laid down at the height asked for, so heights can be numbers.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager

from house_shapes import curve, path
from surge_shapes import mix
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

PAPER, INK, WHITE = "#F2EEE2", "#0E2F52", "#F4F6F0"
DEEP, GHOST, MIDDLE, LIGHT, PALE = "#123F6D", "#1F5588", "#3B74A5", "#8AB0CB", "#C6D8E4"  # from long in the sun to hardly at all
SOFT = "#BCD3DF"  # something thin, a little light came through
KINDS = ("fern", "umbel", "ginkgo", "sprig", "feather", "shirt", "key", "bottle", "bulb", "cup")


class CyanotypeError(ValueError):
    """The print cannot be made like this; the message says what to change."""


# ---------------------------------------------------------------- cutting


def _oval(x: float, y: float, a: float, b: float | None = None, sides: int = 32) -> list[Point]:
    return [(x + a * cos(2 * PI * i / sides), y + (b or a) * sin(2 * PI * i / sides)) for i in range(sides)]


def _ribbon(line: Sequence[Point], width: float | Callable[[float], float]) -> list[Point]:
    wide = width if callable(width) else (lambda _: width)
    left, right, m = [], [], len(line) - 1
    for i, (x, y) in enumerate(line):
        (a, b), (c, d) = line[max(0, i - 1)], line[min(m, i + 1)]
        long, k = math.hypot(c - a, d - b) or 1.0, wide(i / m) / 2
        left.append((x - (d - b) / long * k, y + (c - a) / long * k))
        right.append((x + (d - b) / long * k, y - (c - a) / long * k))
    return left + right[::-1]


def _leaf(x: float, y: float, turn: float, long: float, wide: float, bend: float = 0.0, steps: int = 4) -> list[Point]:
    out = []
    for side in (1, -1):
        edge = []
        for i in range(steps + 1):
            u = i / steps
            h = wide * sin(PI * u**0.72) ** 0.85 / 2
            edge.append((x + long * u * cos(turn + bend * u) - side * h * sin(turn), y + long * u * sin(turn + bend * u) + side * h * cos(turn)))
        out += edge if side > 0 else edge[::-1][1:-1]
    return out


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def between(base: str, color: str, k: float) -> str:
    """Part of the way from the blue to the white; it stays blue on the way, as half-tones on such paper do."""
    return mix(mix(base, color, k), "#3F8AC4", 1.6 * k * (1 - k))


# ---------------------------------------------------------------- the paper


class Print:
    """Flat shapes in the order they are laid down; neighbours of one colour become one shape. A colour with two more digits, as
    #1F4FB0A0, lets what is under it through."""

    def __init__(self) -> None:
        self.layers: list[tuple[str, list[list[Point]]]] = []
        self._loose: dict[tuple[int, str], list[list[Point]]] | None = None

    def fill(self, points: Sequence[Point], color: str, rank: int = 0) -> None:
        if len(points) < 3:
            return
        turned = list(points) if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) >= 0 else list(points)[::-1]
        if self._loose is not None:
            self._loose.setdefault((rank, color), []).append(turned)
        elif self.layers and self.layers[-1][0] == color:
            self.layers[-1][1].append(turned)
        else:
            self.layers.append((color, [turned]))

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.fill(_rect(x, y, w, h), color)

    @contextmanager
    def apart(self) -> Iterator[None]:
        """Things laid down inside do not touch each other, so each colour is one shape."""
        self._loose = {}
        yield
        loose, self._loose = self._loose, None
        self.layers += [(color, shapes) for (_, color), shapes in sorted(loose.items(), key=lambda q: q[0][0])]

    def paths(self) -> list[str]:
        veil = lambda c: f' fill-opacity="{int(c[7:], 16) / 255:.2f}"' if len(c) == 9 else ""  # noqa: E731
        return [f'<path d="{"".join(path(p) for p in shapes)}" fill="{color[:7]}"{veil(color)}/>' for color, shapes in self.layers]


def coat(paper: Print, box: Box, color: str = DEEP, *, seed: int = 4, rag: float = 18) -> None:
    """The blue as it was brushed on: ragged to the left and right, where the brush was lifted; it stays in ``box``."""
    x, y, w, h = box
    if w < rag * 6 or h < 20:
        raise CyanotypeError("纸太小，刷不出毛边；宽至少是毛边的六倍")
    q, top, dry = random.Random(seed), y, []
    shapes = []
    while top < y + h - 4:
        step = min(q.uniform(20, 44), y + h - top)
        low, start = min(y + h, top + step + 6), top - (6 if top > y else 0)
        left, right = x + rag * 0.95 + q.uniform(0, rag * 1.4), x + w - rag * 0.95 - q.uniform(0, rag * 1.4)
        edge = lambda at: [(at + q.uniform(-rag, rag) * 0.45, start + (low - start) * i / 8) for i in range(9)]  # noqa: B023, E731
        shapes.append(edge(left)[::-1] + edge(right))
        top += step
    for _ in range(int(h / 14)):
        at, long, near = q.uniform(y + 6, y + h - 6), q.uniform(rag, rag * 3), q.random() < 0.5
        dry.append(_ribbon([(x, at), (x + long, at + q.uniform(-1, 1))] if near else [(x + w - long, at), (x + w, at + q.uniform(-1, 1))], q.uniform(1.4, 3.2)))
    for shape in shapes + dry:
        paper.fill(shape, color)


# ---------------------------------------------------------------- specimens: rank 0 lets light through, 1 is solid, 2 is cut open


Pieces = list[tuple[int, list[Point]]]


def _fern(fine: bool = True, line: Sequence[Point] = ((0, 0), (10, -190), (-30, -400), (-120, -600)), wide: float = 190, pairs: int = 17, seed: int = 3) -> Pieces:
    q, m = random.Random(seed), curve(line, 20, False)
    out, last = [_ribbon(m, lambda u: 7 * (1 - u) + 1.6)], len(m) - 1
    pairs = pairs if fine else 11
    for i in range(pairs):
        u = 0.08 + 0.90 * (i / pairs) ** 0.95
        j = min(last - 1, int(u * last))
        (x, y), turn = m[j], math.atan2(m[j + 1][1] - m[j][1], m[j + 1][0] - m[j][0])
        long = wide * sin(PI * min(1, u * 0.80 + 0.20)) ** 0.9
        for s in (1, -1):
            b, c = turn + s * (1.12 - 0.30 * u) + q.uniform(-0.03, 0.03), -s * 0.20
            if not fine:
                out.append(_leaf(x, y, b, long, long * 0.17 + 5, c, 6))
                continue
            k = max(4, int(long / 11))
            axis = [(x + long * v * cos(b + c * v), y + long * v * sin(b + c * v)) for v in (z / k for z in range(k + 1))]
            out.append(_ribbon(axis, lambda v: 2.2 * (1 - v) + 0.8))
            for z in range(1, k + 1):
                size, way = (1 - z / k) ** 0.8 * long * 0.082 + 3, math.atan2(axis[z][1] - axis[z - 1][1], axis[z][0] - axis[z - 1][0])
                out += [_leaf(*axis[z], way + e * 0.95, size, size * 0.40 + 1.4, -e * 0.2) for e in (1, -1)]
            out.append(_leaf(*axis[-1], b + c, long * 0.05 + 4, 3.4))
    out.append(_leaf(*m[-1], math.atan2(m[-1][1] - m[-3][1], m[-1][0] - m[-3][0]), 16, 5))
    return [(1, p) for p in out]


def _umbel(fine: bool = True) -> Pieces:
    q, r, rays = random.Random(5), 146, 15 if fine else 9
    out = [_ribbon(curve([(0, 0), (24, -230), (52, -430)], 12, False), lambda u: 6 * (1 - u) + 3)]
    for i in range(rays):
        turn = -PI / 2 + (i / (rays - 1) - 0.5) * 2.5
        long = r * (1 - 0.10 * abs(i / (rays - 1) - 0.5) * 2) * q.uniform(0.90, 1.05)
        x, y = 52 + long * cos(turn), -430 + long * sin(turn) * 0.86
        out.append(_ribbon(curve([(52, -430), (52 + long * 0.55 * cos(turn * 0.96 - 0.06), -430 + long * 0.5 * sin(turn)), (x, y)], 7, False), 2.0 if fine else 4.0))
        if not fine:
            out += [_oval(x + 11 * cos(turn + b), y + 11 * sin(turn + b), 8, sides=10) for b in (-1.2, 0, 1.2)]
            continue
        for j in range(11):
            b, h = turn + (j / 10 - 0.5) * 3.0, r * 0.17 * q.uniform(0.75, 1.1)
            a, c = x + h * cos(b), y + h * sin(b)
            out.append(_ribbon([(x, y), (a, c)], 1.3))
            out += [_oval(a + 3 * cos(2 * PI * z / 5 + j), c + 3 * sin(2 * PI * z / 5 + j), 2.5, sides=7) for z in range(5)]
    return [(1, p) for p in out]


def _ginkgo(fine: bool = True) -> Pieces:
    turn, r, fan, veins, steps = -1.75, 112, [(-3.0, 1.0), (3.0, 1.0)], [], 160 if fine else 40
    for i in range(steps, -1, -1):
        u = i / steps
        h = r * (1 + 0.035 * sin(u * 31) - 0.34 * math.exp(-(((u - 0.5) / 0.028) ** 2)) - 0.10 * math.exp(-(((u - 0.27) / 0.02) ** 2)))
        fan.append((h * cos(turn + (u - 0.5) * 2.15), h * sin(turn + (u - 0.5) * 2.15)))
    for i in range(1, 14 if fine else 6):
        b = turn + (i / (14 if fine else 6) - 0.5) * 2.05
        if abs(b - turn) > 0.02:
            line = curve([(r * v * cos(b * w + turn * (1 - w)), r * v * sin(b * w + turn * (1 - w))) for v, w in ((0.14, 0.62), (0.40, 0.90), (0.68, 0.98), (0.93, 1))], 6 if fine else 2, False)
            veins.append(_ribbon(line, (lambda v: 0.5 + 1.1 * v) if fine else 3.0))
    stem = _ribbon(curve([(0, -2), (12, 52), (-6, 112)], 14, False), lambda u: 5.5 + 1.8 * u)
    return [(1, fan), (1, stem), *((2, v) for v in veins)]


def _sprig(fine: bool = True) -> Pieces:
    m = curve([(0, 0), (22, -150), (-6, -300), (30, -440)], 14, False)
    out: Pieces = [(1, _ribbon(m, lambda u: 7 * (1 - u) + 2))]
    for i in range(11):
        j = int((0.16 + 0.80 * i / 10) * (len(m) - 1))
        (x, y), s = m[min(j, len(m) - 2)], 1 if i % 2 else -1
        long, turn = 116 - 6.2 * i, -PI / 2 + s * (0.98 - 0.045 * i)
        out.append((1, _leaf(x, y, turn, long, long * 0.52, -s * 0.10, 9)))
        out.append((2, _ribbon([(x + long * v * cos(turn - s * 0.10 * v), y + long * v * sin(turn - s * 0.10 * v)) for v in (0.10, 0.5, 0.86)], lambda u: 2.6 * (1 - u) + 1)))
    out.append((1, _leaf(*m[-1], -1.35, 58, 30, 0.1, 9)))
    return out


def _feather(fine: bool = True) -> Pieces:
    m = curve([(0, 0), (-16, -130), (-6, -330), (62, -520)], 24, False)
    last, out = len(m) - 1, [(1, _ribbon(m, lambda u: 8 * (1 - u) + 1.5))]
    for s, wide in ((1, 62), (-1, 44)):
        edge, inner = [], []
        for i in range(int(last * 0.20), last + 1):
            u = (i / last - 0.20) / 0.80
            (x, y), (a, b) = m[i], m[max(0, i - 1)]
            turn = math.atan2(y - b, x - a)
            h = wide * sin(PI * min(1, 0.10 + u * 0.90)) ** 0.62
            edge.append((x - s * h * sin(turn - s * 0.35), y + s * h * cos(turn - s * 0.35)))
            inner.append((x, y))
        out.append((1, inner + edge[::-1]))
        for i in range(3, len(edge) - 4, 3 if fine else 8):  # where the barbs have come apart
            p, q = inner[max(0, i - 4)], edge[i]
            out.append((2, _ribbon([(p[0] + (q[0] - p[0]) * v, p[1] + (q[1] - p[1]) * v) for v in (0.12, 0.6, 1.02)], (lambda u: 0.6 + 1.6 * u) if i % 9 else (lambda u: 1 + 6 * u))))
    return out


def _shirt(fine: bool = True) -> Pieces:
    half = [(46, -300), (150, -262), (204, -168), (140, -132), (112, -172), (116, 0)]
    body = [*((-x, y) for x, y in reversed(half)), *curve([(-46, -300), (-26, -274), (0, -264), (26, -274), (46, -300)], 5, False)[1:-1], *half]
    out: Pieces = [(1, body)]
    collar = curve([(-54, -298), (-30, -262), (0, -250), (30, -262), (54, -298)], 6, False)
    out += [(2, _ribbon(collar, 4)), (2, _rect(-112, -20, 224, 4)), (2, _rect(30, -196, 54, 4)), (2, [(30, -196), (34, -196), (34, -150), (57, -136), (80, -150), (80, -196), (84, -196), (84, -147), (57, -131), (30, -147)])]
    out += [(2, _ribbon([(s * 112, -172), (s * 122, -238)], 3.5)) for s in (1, -1)]
    return out


def _key(fine: bool = True) -> Pieces:
    ring = [(62 * cos(t), -330 + 62 * sin(t)) for t in (2 * PI * i / 40 for i in range(42))]
    return [(1, p) for p in (_ribbon(ring, 26), _rect(-11, -262, 22, 262), _rect(-20, -262, 40, 12), _rect(-20, -238, 40, 8), _rect(8, -84, 52, 20), _rect(40, -84, 20, 40), _rect(8, -34, 62, 20), _rect(46, -34, 24, 34))]


def _bottle(fine: bool = True) -> Pieces:
    half = [(20, -400), (20, -300), (30, -262), (62, -222), (70, -180), (70, -12), (58, 0)]
    glass = [*half, *((-x, y) for x, y in reversed(half))]
    shine = [(-46, -196), (-36, -204), (-36, -40), (-46, -32)]
    return [(0, glass), *((1, _ribbon([(s * x, y) for x, y in half], 7)) for s in (1, -1)), (1, _rect(-62, -8, 124, 8)), (1, _rect(-26, -424, 52, 30)), (1, [(-68, -120), *((-68 + 136 * i / 8, -120 + (3 if i % 2 else -3)) for i in range(1, 8)), (68, -120), (68, -12), (58, -2), (-58, -2), (-68, -12)]), (1, shine)]


def _bulb(fine: bool = True) -> Pieces:
    half = [(34, -96), (40, -134), (74, -188), (100, -244), (100, -300), (76, -352), (36, -380), (0, -388)]
    side = curve(half, 6, False)
    glass = [*side, *((-x, y) for x, y in reversed(side[:-1]))]
    wire = [(-26, -226), *((-26 + 52 * i / 8, -262 if i % 2 else -232) for i in range(1, 8)), (26, -226)]
    out = [(0, glass), *((1, _ribbon([(s * x, y) for x, y in side], 7)) for s in (1, -1))]
    out += [(1, _ribbon(line, 4.5)) for line in ([(-10, -104), (-14, -160), (-26, -228)], [(10, -104), (14, -160), (26, -228)], wire)]
    out += [(1, _leaf(-70, -238, -1.35, 84, 13, 0.55, 8))]
    out += [(1, [(-w, y), (w, y - 5), (w, y + 11), (-w, y + 16)]) for w, y in ((36, -98), (36, -78), (36, -58), (33, -38))]
    return [*out, (1, [(-22, -16), (22, -19), (12, 0), (-12, 0)])]


def _cup(fine: bool = True) -> Pieces:
    side = curve([(82, -190), (80, -110), (66, -36), (36, 0)], 7, False)
    handle = curve([(76, -158), (118, -160), (128, -112), (104, -70), (68, -58)], 8, False)
    return [(1, [*side, *((-x, y) for x, y in reversed(side))]), (1, _ribbon(handle, 15)), (1, [(-98, 6), (98, 6), (70, 18), (-70, 18)]), (2, _ribbon([(-81, -172), (81, -172)], 4)), (2, _ribbon(curve([(-52, -62), (-20, -40), (24, -58), (54, -44)], 7, False), 3.5))]


@functools.cache
def specimen(kind: str, fine: bool = True) -> tuple[tuple[tuple[int, list[Point]], ...], Box]:
    """The pieces of a thing with its foot around (0, 0), and the box they fill."""
    if kind not in KINDS:
        raise CyanotypeError(f"压的东西要是 {'、'.join(KINDS)} 之一")
    pieces = globals()[f"_{kind}"](fine)
    xs, ys = [p[0] for _, q in pieces for p in q], [p[1] for _, q in pieces for p in q]
    return tuple(pieces), (min(xs), min(ys), max(xs), max(ys))


def width(kind: str, high: float, *, fine: bool = True) -> float:
    x0, y0, x1, y1 = specimen(kind, fine)[1]
    return (x1 - x0) / (y1 - y0) * high


def lay(
    paper: Print, kind: str, x: float, floor: float, high: float, color: str = WHITE, *, base: str = DEEP, turn: float = 0.0, flip: bool = False,
    fine: bool = True, box: Box | None = None,
) -> Box:
    """Lay a thing on the paper, ``high`` tall with its foot on ``floor`` and its middle at ``x``; ``turn`` (radians) tips it about its middle, ``box`` is where the paper ends."""
    if high <= 0:
        raise CyanotypeError("高度要大于 0")
    pieces, (x0, y0, x1, y1) = specimen(kind, fine)
    k, way = high / (y1 - y0), -1 if flip else 1
    a, b, cx, cy = cos(turn), sin(turn), (x0 + x1) / 2, (y0 + y1) / 2
    colors = (between(base, color, 0.50), color, between(base, color, 0.30))
    frame = _rect(*box) if box else None
    seen: list[Point] = []
    for rank, piece in pieces:
        shape = []
        for px, py in piece:
            u, v = way * (px - cx) * k, (py - cy) * k
            shape.append((x + u * a - v * b, floor - high / 2 + u * b + v * a))
        if frame and not all(box[0] <= p[0] <= box[0] + box[2] and box[1] <= p[1] <= box[1] + box[3] for p in shape):
            shape = overlap(shape, frame)
        paper.fill(shape, colors[rank], rank)
        seen += shape
    if not seen:
        raise CyanotypeError("东西全在纸外面")
    return min(p[0] for p in seen), min(p[1] for p in seen), max(p[0] for p in seen), max(p[1] for p in seen)


def loose(paper: Print, kind: str, x: float, floor: float, high: float, *, base: str = DEEP, box: Box | None = None, slip: float = 0.045) -> None:
    """The same thing not pressed flat: light crept under it, so its shadow is there three times and none is white."""
    for dx, dy, k in ((-slip, slip * 0.5, 0.14), (slip * 0.9, -slip * 0.45, 0.26), (0, 0, 0.55)):
        lay(paper, kind, x + dx * high, floor + dy * high, high, between(base, WHITE, k), base=base, box=box)


# ---------------------------------------------------------------- measured prints


def rows_for(count: int, w: float, h: float, high: float = 1.0) -> tuple[float, int]:
    """Size and columns for ``count`` things in ``w`` by ``h``: near the largest that fits, with the fullest last row."""
    fits = [(min(w / c, h / math.ceil(count / c) / high), c) for c in range(1, count + 1)]
    most = max(fits)[0]
    return max((q for q in fits if q[0] >= most * 0.8), key=lambda q: (-(-count % q[1]) / q[1], q[0]))


def blue(share: float) -> str:
    """The blue after ``share`` (0–1) of the longest time in the sun; it deepens fast at first."""
    if not 0 <= share <= 1:
        raise CyanotypeError("晒了多久要在 0 到 1 之间")
    steps, at = (PALE, LIGHT, MIDDLE, DEEP), 3 * max(0.0, 1 + math.log2(max(share, 1e-6)) / 3)
    i = min(2, int(at))
    return mix(steps[i], steps[i + 1], at - i)


def exposure(paper: Print, times: Sequence[float], box: Box) -> list[Box]:
    """One sheet uncovered bit by bit with one fern across it: a strip is as wide as its time and as blue."""
    if not 2 <= len(times) <= 6 or min(times) <= 0:
        raise CyanotypeError("要 2–6 格，每格都大于 0")
    x, y, w, h = box
    out, at = [], x
    for i, v in enumerate(times):
        wide = w * v / sum(times)
        paper.rect(at, y, wide + (0.6 if i < len(times) - 1 else 0), h, blue(v / max(times)))
        out.append((at, y, wide, h))
        at += wide
    left = times[0] <= times[-1]  # the tip lies where there was least light
    line = [(1.014, 0.464), (0.793, 0.540), (0.483, 0.491), (0.233, 0.461), (0.028, 0.503)]
    spine = [((x + w * (u if left else 1 - u)) , y + h * v) for u, v in line]
    for _, piece in _fern(True, spine, h * 0.52, max(9, round(w / 55)), 5):
        paper.fill(piece if all(x <= p[0] <= x + w and y <= p[1] <= y + h for p in piece) else overlap(piece, _rect(*box)), WHITE)
    return out
