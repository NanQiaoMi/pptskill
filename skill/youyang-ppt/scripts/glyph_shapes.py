"""Characters as geometry (M17): the outline of a glyph, the empty room inside it, and exact crowds of small glyphs.

Pure functions, no page and no colours. Coordinates are pixels with y downwards. A *stroke* is one outer ring and
the holes in it. Fonts often draw a character as strokes that overlap; two overlapping strokes never share a path
here, because PowerPoint would punch a hole where they cross.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

Point = tuple[float, float]
Ring = tuple[Point, ...]
Stroke = tuple[Ring, ...]
Box = tuple[float, float, float, float]  # x, y, width, height

FONT = "NotoSansSC-Black.ttf"
STEP = 8  # px of one cell when looking for empty room
# Characters whose parts still say something when they fill a page: people and hands, openings, things that carry or move.
STRONG = "人众从大天夫立走足手工口门户山水火木林土田日月雨风云石川舟车马鸟鱼牛羊米禾竹井刀弓力心目耳子女父母王上下中出入开合分回同共来去行飞止正生长高小少多本末未寸尺丁关今令介会伞全金光星早东西南北春夏秋冬夜家国城市书文字言语声信问闪闭间听看见思想快慢停"
EMPTY = "的了和与是在从到给把被让我你他它这那之其及或也都就还又很不没为以于而因所将对向着过吗呢吧啊么怎什哪请谁第次条个处项些种位件"
COUNTING = "一二三四五六七八九十百零两"  # a giant numeral reads as a value, so it comes last


class GlyphError(ValueError):
    """The characters cannot be drawn like this; the message says what to change."""


# ---------------------------------------------------------------- outlines


def _font_path() -> Path:
    import fonts  # noqa: PLC0415

    path = fonts.default_fonts_dir() / FONT
    if not path.is_file():
        raise GlyphError(f"找不到字体 {FONT}：字形要从字体文件里取，请先运行 python3 scripts/fetch_fonts.py")
    return path


@lru_cache(maxsize=2)
def _font(path: str):
    from fontTools.ttLib import TTFont  # noqa: PLC0415

    font = TTFont(path, lazy=True)
    return font.getGlyphSet(), font.getBestCmap(), float(font["head"].unitsPerEm)


def _signed(ring: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, (*ring[1:], ring[0]))) / 2


def _within(ring: Sequence[Point], x: float, y: float) -> bool:
    odd = False
    for (x1, y1), (x2, y2) in zip(ring, (*ring[1:], ring[0])):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) / (y2 - y1) * (x2 - x1):
            odd = not odd
    return odd


@lru_cache(maxsize=512)
def _outline(path: str, char: str, steps: int) -> tuple[Stroke, ...]:
    from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: PLC0415
    from fontTools.pens.basePen import decomposeQuadraticSegment  # noqa: PLC0415

    glyphs, names, em = _font(path)
    if ord(char) not in names:
        raise GlyphError(f"字体 {FONT} 里没有“{char}”这个字，换一个字")
    pen = DecomposingRecordingPen(glyphs)
    glyphs[names[ord(char)]].draw(pen)
    rings: list[Ring] = []
    ring: list[Point] = []

    def close() -> None:
        points = [p for i, p in enumerate(ring) if not i or p != ring[i - 1]]
        if len(points) > 1 and points[0] == points[-1]:
            points.pop()
        if len(points) > 2:
            rings.append(tuple((x / em, -y / em) for x, y in points))

    for verb, args in pen.value:
        if verb == "moveTo":
            ring = [args[0]]
        elif verb == "lineTo":
            ring.append(args[0])
        elif verb == "qCurveTo":
            if args[-1] is None:  # a ring without any point on the curve
                on = ((args[-2][0] + args[0][0]) / 2, (args[-2][1] + args[0][1]) / 2)
                ring, args = [on], (*args[:-1], on)
            for c, end in decomposeQuadraticSegment(args):
                sx, sy = ring[-1]
                for i in range(1, steps + 1):
                    t = i / steps
                    ring.append(((1 - t) ** 2 * sx + 2 * t * (1 - t) * c[0] + t * t * end[0], (1 - t) ** 2 * sy + 2 * t * (1 - t) * c[1] + t * t * end[1]))
        elif verb == "curveTo":
            (ax, ay), (bx, by), (cx, cy) = args
            sx, sy = ring[-1]
            for i in range(1, steps + 1):
                t = i / steps
                k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
                ring.append((k[0] * sx + k[1] * ax + k[2] * bx + k[3] * cx, k[0] * sy + k[1] * ay + k[2] * by + k[3] * cy))
        else:
            close()
            ring = []
    if not rings:
        raise GlyphError(f"“{char}”没有笔画，换一个看得见的字")
    turn = math.copysign(1.0, _signed(max(rings, key=lambda r: abs(_signed(r)))))
    solid = [r for r in rings if _signed(r) * turn > 0]
    holes: dict[int, list[Ring]] = {}
    for hole in (r for r in rings if _signed(r) * turn < 0):
        inside = [sum(_within(r, x, y) for x, y in hole) for r in solid]  # a crossing stroke holds only a few of its points
        if max(inside) * 2 > len(hole):
            home = max(range(len(solid)), key=lambda i: (inside[i], -abs(_signed(solid[i]))))
            holes.setdefault(home, []).append(hole)
    return tuple((r, *holes.get(i, ())) for i, r in enumerate(solid))


def strokes(char: str, steps: int = 10) -> tuple[Stroke, ...]:
    """The strokes of one character in em units, in the order of the font."""
    if not isinstance(char, str) or len(char) != 1 or char.isspace():
        raise GlyphError("char 要正好是一个字")
    return _outline(str(_font_path()), char, steps)


def extent(shape: Iterable[Stroke]) -> Box:
    points = [p for stroke in shape for p in stroke[0]]
    left, top = min(p[0] for p in points), min(p[1] for p in points)
    return left, top, max(p[0] for p in points) - left, max(p[1] for p in points) - top


def place(shape: Sequence[Stroke], x: float, y: float, height: float, width: float | None = None) -> list[Stroke]:
    """Put the ink box at (x, y) with that height; ``width`` squeezes or stretches it."""
    left, top, w, h = extent(shape)
    sy = height / h
    sx = sy if width is None else width / w
    return [tuple(tuple((x + (px - left) * sx, y + (py - top) * sy) for px, py in ring) for ring in stroke) for stroke in shape]


def crop(shape: Iterable[Stroke], window: Box) -> list[Stroke]:
    """What is left inside the window. Strokes that are wholly outside disappear."""
    x, y, w, h = window
    sides = ((0, x, 1), (0, x + w, -1), (1, y, 1), (1, y + h, -1))

    def ring(points: Sequence[Point]) -> Ring:
        out = list(points)
        for axis, edge, sign in sides:
            source, out = out, []
            for a, b in zip(source, source[1:] + source[:1]):
                u, v = (a[axis] - edge) * sign, (b[axis] - edge) * sign
                if u >= 0:
                    out.append(a)
                if u * v < 0:
                    k = u / (u - v)
                    out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
            if len(out) < 3:
                return ()
        return tuple(out)

    kept = []
    for stroke in shape:
        outer = ring(stroke[0])
        if outer and abs(_signed(outer)) > 0.5:
            kept.append((outer, *(r for r in map(ring, stroke[1:]) if r)))
    return kept


# ---------------------------------------------------------------- paths


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".") if round(value, 1) % 1 else f"{value:.0f}"


def _d(stroke: Stroke) -> str:
    return "".join("M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in ring) + "Z" for ring in stroke)


def _meet(a: Box, b: Box) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def paths(shape: Iterable[Stroke]) -> list[str]:
    """As few paths as possible, and never two strokes that touch in the same one."""
    layers: list[tuple[list[Box], list[str]]] = []
    for stroke in shape:
        box = extent([stroke])
        for boxes, parts in layers:
            if not any(_meet(box, b) for b in boxes):
                break
        else:
            boxes, parts = [], []
            layers.append((boxes, parts))
        boxes.append(box)
        parts.append(_d(stroke))
    return ["".join(parts) for _boxes, parts in layers]


def crowd(char: str, spots: Sequence[Point], height: float) -> list[str]:
    """One small character centred on every spot; the same stroke of every character shares a path."""
    if not spots:
        return []
    shape = place(strokes(char, 1 if height < 18 else 2 if height < 40 else 4), 0, 0, height)
    _x, _y, w, h = extent(shape)
    groups: list[list[Point]] = []  # neighbours that run into each other go into different paths
    for spot in spots:
        for group in groups:
            if not any(abs(spot[0] - q[0]) < w and abs(spot[1] - q[1]) < h for q in group):
                group.append(spot)
                break
        else:
            groups.append([spot])
    layers: list[list[Stroke]] = []
    for stroke in shape:
        for layer in layers:
            if not any(_meet(extent([stroke]), extent([other])) for other in layer):
                layer.append(stroke)
                break
        else:
            layers.append([stroke])
    return ["".join(_d(tuple(tuple((px + cx - w / 2, py + cy - h / 2) for px, py in ring) for ring in stroke)) for cx, cy in group for stroke in layer)
            for group in groups for layer in layers]


# ---------------------------------------------------------------- empty room


def _spans(shape: Iterable[Stroke], y: float) -> list[tuple[float, float]]:
    """Where a horizontal line runs through ink."""
    found = []
    for stroke in shape:
        cuts = []
        for ring in stroke:
            for (x1, y1), (x2, y2) in zip(ring, (*ring[1:], ring[0])):
                if (y1 > y) != (y2 > y):
                    cuts.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
        cuts.sort()
        found += zip(cuts[::2], cuts[1::2])
    merged: list[tuple[float, float]] = []
    for a, b in sorted(found):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


class Room:
    """Which part of a window a character leaves free (or, with ``ink``, fills), so that words can live there."""

    def __init__(self, shape: Sequence[Stroke], window: Box, ink: bool = False) -> None:
        self.window = window
        x0, y0, w, h = window
        self.cols, self.rows = int(w // STEP), int(h // STEP)
        self.sum = [[0] * (self.cols + 1) for _ in range(self.rows + 1)]
        for r in range(self.rows):
            blocked = [False] * self.cols
            for k in range(4):
                spans = _spans(shape, y0 + r * STEP + (k + 0.5) * STEP / 4)
                if ink:
                    edges = [x0, *(v for span in spans for v in span), x0 + w]
                    spans = list(zip(edges[::2], edges[1::2]))
                for a, b in spans:
                    if b > a:
                        for c in range(max(0, int((a - x0) // STEP)), min(self.cols, math.ceil((b - x0) / STEP))):
                            blocked[c] = True
            run = 0
            for c in range(self.cols):
                run += blocked[c]
                self.sum[r + 1][c + 1] = self.sum[r][c + 1] + run

    def _free(self, c: int, r: int, w: int, h: int) -> bool:
        s = self.sum
        return s[r + h][c + w] - s[r][c + w] - s[r + h][c] + s[r][c] == 0

    def seat(self, width: float, height: float, near: Point | None = None) -> Point | None:
        """Top left corner for something of that size: as far from the ink as possible, then near a point."""
        x0, y0, w, h = self.window
        near = near or (x0 + w / 2, y0 + h / 2)
        best, grow = None, 0
        while True:
            cw, ch = math.ceil(width / STEP) + 2 * grow, math.ceil(height / STEP) + 2 * grow
            spots = [(c, r) for r in range(self.rows - ch + 1) for c in range(self.cols - cw + 1) if self._free(c, r, cw, ch)]
            if not spots or grow > 12:
                break
            best = min(spots, key=lambda s: math.dist(near, (x0 + (s[0] + cw / 2) * STEP, y0 + (s[1] + ch / 2) * STEP)))
            corner = x0 + (best[0] + cw / 2) * STEP - width / 2, y0 + (best[1] + ch / 2) * STEP - height / 2
            grow += 1
        return corner if best else None

    def largest(self) -> tuple[float, float]:
        """Width and height of the biggest free rectangle."""
        best, heights = (0, 0), [0] * self.cols
        for r in range(self.rows):
            for c in range(self.cols):
                heights[c] = heights[c] + 1 if self._free(c, r, 1, 1) else 0
            stack: list[tuple[int, int]] = []
            for c, tall in enumerate([*heights, 0]):
                start = c
                while stack and stack[-1][1] >= tall:
                    start, high = stack.pop()
                    if high * (c - start) > best[0] * best[1]:
                        best = (c - start, high)
                stack.append((start, tall))
        return float(best[0] * STEP), float(best[1] * STEP)


# ---------------------------------------------------------------- which character


def choose(title: str) -> str:
    """The character of a title that can carry a page: a strong one first, then the plainest one. "" if there is none."""
    chars = [c for c in dict.fromkeys(title) if "\u3400" <= c <= "\u9fff" and c not in EMPTY]
    if not chars:
        first = next((c for c in title if c.isalnum() and not "\u3400" <= c <= "\u9fff"), "")
        return first.upper() if first and first.isascii() else ""

    def weight(char: str) -> tuple[int, int]:
        try:
            return (2 if char in COUNTING else char not in STRONG, sum(len(s) for s in strokes(char, 1)))
        except GlyphError:
            return (3, 0)

    best = min(chars, key=weight)
    return "" if weight(best)[0] == 3 else best


# ---------------------------------------------------------------- crowds: always exactly as many spots as asked


def _arc(cx: float, cy: float, rx: float, ry: float, start: float, end: float, sides: int = 48) -> list[Point]:
    return [(cx + rx * math.cos(math.radians(start + (end - start) * i / sides)), cy + ry * math.sin(math.radians(start + (end - start) * i / sides))) for i in range(sides + 1)]


DIGIT = 0.64  # width of a digit whose height is 1
_LINES: dict[str, list[tuple[list[Point], bool]]] = {  # one brush line per entry; True closes it
    "0": [(_arc(0.32, 0.5, 0.32, 0.5, -90, 270), True)],
    "1": [([(0.12, 0.2), (0.38, 0.0), (0.38, 1.0)], False)],
    "2": [([*_arc(0.32, 0.29, 0.3, 0.29, -170, 20), (0.02, 1.0), (0.64, 1.0)], False)],
    "3": [([*_arc(0.3, 0.25, 0.29, 0.25, -160, 75), *_arc(0.3, 0.73, 0.33, 0.27, -75, 155)], False)],
    "4": [([(0.42, 0.0), (0.0, 0.68), (0.64, 0.68)], False), ([(0.47, 0.3), (0.47, 0.57)], False), ([(0.47, 0.79), (0.47, 1.02)], False)],
    "5": [([(0.58, 0.0), (0.1, 0.0), (0.06, 0.42), *_arc(0.3, 0.68, 0.33, 0.32, -115, 150)], False)],
    "6": [(_arc(0.42, 0.5, 0.4, 0.5, -62, -175), False), (_arc(0.32, 0.68, 0.31, 0.32, 180, 540), True)],
    "7": [([(0.02, 0.0), (0.62, 0.0), (0.24, 1.0)], False)],
    "8": [(_arc(0.32, 0.24, 0.25, 0.24, 90, 450), True), (_arc(0.32, 0.76, 0.32, 0.24, -90, 270)[2:-2], False)],
    "9": [(_arc(0.32, 0.32, 0.31, 0.32, 0, 360), True), ([*_arc(0.22, 0.5, 0.4, 0.5, 5, 118)], False)],
}


def _spread(points: list[Point], count: int, closed: bool) -> list[Point]:
    """That many spots at equal distances along a line."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    total, out = sum(lengths), []
    for i in range(count):
        left = total * (i / count if closed else i / (count - 1) if count > 1 else 0.5)
        j = 0
        while j < len(lengths) - 1 and left > lengths[j]:
            left -= lengths[j]
            j += 1
        t = min(1.0, left / lengths[j]) if lengths[j] else 0.0
        out.append((points[j][0] + (points[j + 1][0] - points[j][0]) * t, points[j][1] + (points[j + 1][1] - points[j][1]) * t))
    return out


def ratio(char: str) -> float:
    _x, _y, w, h = extent(strokes(char, 3))
    return w / h


TOUCH = 0.78  # neighbours may share a fifth of their ink boxes: the corners of most characters are empty


def _apart(spots: Sequence[Point], wide: float, size: float) -> list[Point]:
    """Nudge characters that run into each other where two lines meet; the others stay on their line."""
    out = [list(p) for p in spots]
    for _ in range(80):
        moved = False
        for i, a in enumerate(out):
            for b in out[i + 1:]:
                dx, dy = b[0] - a[0], b[1] - a[1]
                over_x, over_y = size * wide * TOUCH - abs(dx), size * TOUCH - abs(dy)
                if over_x > 0.1 and over_y > 0.1:
                    axis = 0 if over_x / wide < over_y else 1
                    push = (over_x if axis == 0 else over_y) / 2 * (1 if (dx, dy)[axis] >= 0 else -1)
                    a[axis] -= push
                    b[axis] += push
                    moved = True
        if not moved:
            break
    return [(p[0], p[1]) for p in out]


def _roomiest(spots: Sequence[Point], wide: float, most: float) -> float:
    """The largest height at which no two characters run into each other."""
    size = most
    for i, a in enumerate(spots):
        for b in spots[i + 1:]:
            size = min(size, max(abs(a[0] - b[0]) / wide, abs(a[1] - b[1])) / TOUCH)
    return size


def written(text: str, count: int, char: str, box: Box) -> tuple[list[Point], float]:
    """Digits written with exactly ``count`` characters set along their strokes."""
    if not text or any(c not in _LINES for c in text):
        raise GlyphError("沿着笔画排只能排数字 0–9")
    x, y, w, h = box
    wide, gap = ratio(char), 0.2
    units = len(text) * DIGIT + (len(text) - 1) * gap
    pad = 0.12 * h
    for _ in range(12):  # the characters stick out of their line by half their size, so the line shrinks to make room
        high = min(h - pad, (w - pad * wide) / units)
        if high <= 0:
            break
        left, top = x + (w - units * high) / 2, y + (h - high) / 2
        lines = [([(left + (i * (DIGIT + gap) + px) * high, top + py * high) for px, py in points], closed) for i, c in enumerate(text) for points, closed in _LINES[c]]
        lengths = [sum(math.dist(a, b) for a, b in zip(p, p[1:])) for p, _ in lines]
        need = len(lines) * 2
        if count < need:
            raise GlyphError(f"用 {count} 个字排不出“{text}”，至少要 {need} 个")
        pitch = sum(lengths) / count
        for _ in range(60):  # rounding every line changes the total: nudge the pitch until the total is right
            share = [max(2, round(n / pitch) + (0 if closed else 1)) for n, (_p, closed) in zip(lengths, lines)]
            if sum(share) == count:
                break
            pitch *= 1 + (sum(share) - count) / count * 0.4
        while sum(share) != count:
            step = 1 if sum(share) < count else -1
            i = max(range(len(share)), key=lambda k: step * lengths[k] / share[k] if share[k] + step >= 2 else -math.inf)
            share[i] += step
        spots = [p for (points, closed), k in zip(lines, share) for p in _spread(points, k, closed)]
        size = min(1.04 * min(n / max(1, k - (not closed)) for (_p, closed), n, k in zip(lines, lengths, share)), 0.3 * high)
        spots = _apart(spots, wide, size)
        size = _roomiest(spots, wide, size)
        if abs(size - pad) < 1:
            break
        pad = size
    left, top = min(p[0] for p in spots) - size * wide / 2, min(p[1] for p in spots) - size / 2
    right, bottom = max(p[0] for p in spots) + size * wide / 2, max(p[1] for p in spots) + size / 2
    k = min(1.0, w / (right - left), h / (bottom - top))
    return [(x + w / 2 + (px - (left + right) / 2) * k, y + h / 2 + (py - (top + bottom) / 2) * k) for px, py in spots], size * k


def filled(text: str, count: int, char: str, box: Box) -> tuple[list[Point], float]:
    """The shape of a word packed with exactly ``count`` characters, read left to right and top to bottom per letter."""
    x, y, w, h = box
    letters: list[list[Stroke]] = []
    at = 0.0
    for c in text:
        shape = [tuple(tuple((px + at, py) for px, py in ring) for ring in stroke) for stroke in strokes(c, 6)]
        left, _t, wide, _h = extent(shape)
        letters.append([tuple(tuple((px - left + at, py) for px, py in ring) for ring in stroke) for stroke in shape])
        at += wide + 0.07
    left, top, wide, high = extent([s for shape in letters for s in shape])
    k = min(w / wide, h / high)
    ox, oy = x + (w - wide * k) / 2 - left * k, y + (h - high * k) / 2 - top * k
    letters = [[tuple(tuple((ox + px * k, oy + py * k) for px, py in ring) for ring in stroke) for stroke in shape] for shape in letters]
    aspect = ratio(char)

    def pack(size: float, phase: float) -> list[tuple[Point, float]]:
        out = []
        dx, dy = size * aspect * 1.05, size * 1.06
        for shape in letters:
            sx, sy, sw, sh = extent(shape)
            rows = max(1, int(sh // dy))
            for r in range(rows):
                cy = sy + (sh - rows * dy) / 2 + (r + 0.5) * dy
                spans = [_spans(shape, cy + q * size) for q in (-0.36, 0, 0.36)]
                c = phase
                while c * dx < sw:
                    cx = sx + c * dx
                    slack = min(max((min(cx - a, b - cx) for a, b in line), default=-math.inf) for line in spans)
                    if slack >= size * aspect * 0.42:
                        out.append(((cx, cy), slack))
                    c += 1
        return out

    ink = sum(abs(_signed(s[0])) - sum(abs(_signed(r)) for r in s[1:]) for shape in letters for s in shape)
    size, close = math.sqrt(ink / count / aspect), None
    while size > 3:
        for phase in (0.5, 0.65, 0.8, 0.95, 0.35):
            found = pack(size, phase)
            if len(found) == count:
                return [p for p, _ in found], size
            if len(found) > count and (close is None or len(found) < len(close[0])):
                close = (found, size)
        if close and size < close[1] * 0.96:
            break
        size *= 0.994
    if close is None:
        raise GlyphError(f"“{text}”里排不下 {count} 个字：让一个字代表 10 个或 100 个（写 each），或把画面放大")
    found, size = close
    extra = sorted(range(len(found)), key=lambda i: found[i][1])[: len(found) - count]  # the ones nearest to the edge go
    return [p for i, (p, _) in enumerate(found) if i not in set(extra)], size


def pile_rows(count: int) -> list[int]:
    """Rows from the ground up, each one shorter by one, as in 众; the top row takes what is left."""
    base = next(n for n in range(1, count + 1) if n * (n + 1) // 2 >= count)
    rows, left = [], count
    while left > 0:
        rows.append(min(base, left))
        left -= base
        base -= 1
    return rows


def block_rows(count: int, columns: int) -> list[int]:
    return [columns] * (count // columns) + ([count % columns] if count % columns else [])


def stacked(rows: Sequence[int], x: float, base: float, dx: float, dy: float, centred: bool = True) -> list[Point]:
    """Spots of a stack that stands on ``base`` with its left edge at x, from the top down."""
    wide = max(rows)
    return [(x + ((wide - n) / 2 * centred + c + 0.5) * dx, base - (r + 0.5) * dy) for r, n in reversed(list(enumerate(rows))) for c in range(n)]
