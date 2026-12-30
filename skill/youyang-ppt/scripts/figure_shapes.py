"""One line, two pictures: outlines whose dark side and light side both mean something.

Pure geometry for the ``split`` and ``tide`` materials of ``texture_kit.py`` and for pages drawn by hand.
A shape is a list of points. Shares are always measured on the finished polygons, never estimated from a width.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

Point = tuple[float, float]
Shape = list[Point]
Box = tuple[float, float, float, float]
EDGES = ("cup", "fingers", "sun", "swell", "roofs", "plain")
LIMITS = {"cup": (0.5, 0.78), "fingers": (0.2, 0.8), "sun": (0.25, 0.75), "swell": (0.08, 0.92), "roofs": (0.12, 0.88), "plain": (0.03, 0.97)}


class FigureError(ValueError):
    """The picture cannot be drawn with these numbers."""


def extent(shape: Shape) -> float:
    """The area of a polygon."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1]))) / 2


def turned(shape: Shape, about: Point = (640, 360)) -> Shape:
    """Half a turn: the light hand is the dark hand turned round."""
    return [(2 * about[0] - x, 2 * about[1] - y) for x, y in shape]


def arc(cx: float, cy: float, rx: float, ry: float, start: float, end: float, steps: int = 24) -> Shape:
    """Points on an ellipse; degrees, 0 is to the right and 90 is down."""
    return [(cx + rx * math.cos(math.radians(start + (end - start) * i / steps)), cy + ry * math.sin(math.radians(start + (end - start) * i / steps))) for i in range(steps + 1)]


def curve(a: Point, b: Point, c: Point, d: Point, steps: int = 20) -> Shape:
    """A cubic curve as points, without its first point."""
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
        out.append((sum(w * p[0] for w, p in zip(k, (a, b, c, d))), sum(w * p[1] for w, p in zip(k, (a, b, c, d)))))
    return out


# ---------------------------------------------------------------- two hands, one line


TIPS = (806.0, 846.0, 824.0, 764.0)  # index, middle, ring, little finger of the dark hand
FINGER = 66.0


def hands(shift: float = 0.0) -> Shape:
    """The dark hand on a 1280×720 page. What is left over is the other hand, the same one turned round.

    With ``shift`` 0 the page looks the same after half a turn and both hands cover exactly half of it.
    A positive ``shift`` moves the line to the right and leaves a wider dark palm for a long title.
    """
    if not 0 <= shift <= 320:
        raise FigureError("两只手最多往右让 320px，再多右边那只手就认不出了")
    r, top = FINGER / 2, 96.0
    half: Shape = [(0.0, 134.0)]
    half += curve(half[-1], (96, 134), (166, 122), (230, 80)) + curve((230, 80), (290, 40), (350, 24), (420, 22))
    half += arc(612, 52, 36, 36, -90, 82, 20)
    for row, (light, dark) in enumerate(zip(TIPS[::-1], TIPS)):
        y = top + 2 * row * FINGER
        if y < 360:
            half += arc(1280 - light + r, y + r, r, r, -90, -270)
            half += arc(dark - r, y + FINGER + r, r, r, -90, 90)
    line = [(x + shift, y) for x, y in half + turned(half)[::-1]]
    whole = [(0.0, 134.0), *line, (1280.0 + shift, 720.0), (0.0, 720.0)]
    return within(whole, 1280.0) if shift else [*half, *turned(half)[::-1], (1280.0, 720.0), (0.0, 720.0)]


def within(shape: Shape, right: float) -> Shape:
    """Cut off what runs past the right edge of the page."""
    out: Shape = []
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if a[0] <= right:
            out.append(a)
        if (a[0] - right) * (b[0] - right) < 0:
            out.append((right, a[1] + (b[1] - a[1]) * (right - a[0]) / (b[0] - a[0])))
    return out


def nails(shift: float = 0.0, side: str = "dark") -> list[Shape]:
    """Five nails of one hand. They carry the colour of the other side, and make fingers of what could be bars."""
    out = []
    for row, tip in enumerate(TIPS):
        out.append(_nail(tip, 96 + FINGER * (2 * row + 1) + 15))
    c, s = math.cos(math.radians(-3)), math.sin(math.radians(-3))
    out.append([(628 + (x - 628) * c - (y - 52) * s, 52 + (x - 628) * s + (y - 52) * c) for x, y in _nail(646, 34)])
    if side == "light":
        out = [turned(shape) for shape in out]
    return [[(x + shift, y) for x, y in shape] for shape in out]


def _nail(tip: float, y: float) -> Shape:
    return arc(tip - 30, y + 18, 18, 18, -90, 90, 14) + arc(tip - 58, y + 18, 10, 18, 90, 270, 12)


# ---------------------------------------------------------------- one area, two sides


@dataclass
class Cut:
    """``dark`` minus ``light`` is the dark part of the box; the rooms are free for words."""

    dark: Shape
    light: list[Shape] = field(default_factory=list)
    dark_room: Box = (0, 0, 0, 0)
    light_room: Box = (0, 0, 0, 0)

    def share(self, box: Box) -> float:
        return (extent(self.dark) - sum(map(extent, self.light))) / (box[2] * box[3])


def cut_at(edge: str, box: Box, at: float) -> Cut:
    """The line at one place: ``at`` runs from 0 to 1 along the way it moves."""
    x, y, w, h = box
    right, foot, k = x + w, y + h, h / 720
    if edge == "cup":  # a cup by day; its handle is the moon
        wall, deep = x + at * w, min(250 * k, 0.8 * (1 - at) * w)
        body = [(right, y + 92 * k), (wall, y + 92 * k), (wall, y + 452 * k)] + curve((wall, y + 452 * k), (wall, y + 566 * k), (wall + 0.4 * deep, y + 622 * k), (wall + deep, y + 622 * k)) + [(right, y + 622 * k)]
        outer, inner, cy = 150 * k, 147 * k, y + 300 * k
        up, down = math.degrees(math.asin(20 / 150)), math.degrees(math.asin(45 / 147))
        moon = arc(wall - 20 * k, cy, outer, outer, -90 + up, -270 - up, 60) + arc(wall + 45 * k, cy, inner, inner, 90 + down, 270 - down, 60)
        dish = [(wall - 60 * k, y + 652 * k)] + curve((wall - 60 * k, y + 652 * k), (wall - 50 * k, y + 668 * k), (wall - 20 * k, y + 680 * k), (wall + 20 * k, y + 680 * k)) + [(right, y + 680 * k), (right, y + 652 * k)]
        whole = [(x, y), (right, y), (right, foot), (x, foot)]
        return Cut(whole, [body, moon, dish], (x, y, wall - 170 * k - x, h), (wall, y + 92 * k, right - wall, 530 * k))
    if edge in ("fingers", "sun", "plain"):
        mid = x + at * w
        if edge == "plain":
            return Cut([(x, y), (mid, y), (mid, foot), (x, foot)], [], (x, y, mid - x, h), (mid, y, right - mid, h))
        if edge == "sun":  # above, the light half swells into a sun; below, the dark half into a moon
            r = h / 4
            line = arc(mid, y + r, r, r, 270, 90, 48) + arc(mid, y + 3 * r, r, r, -90, 90, 48)
            return Cut([(x, y), *line, (x, foot)], [], (x, y, mid - r - x, h), (mid + r, y, right - mid - r, h))
        pairs = max(2, min(4, round(h / 150)))
        r = h / pairs / 4
        reach, line = min(1.9 * r + 0.1 * w, 0.17 * w), []
        for i in range(pairs):
            top = y + 4 * r * i
            line += arc(mid + reach - r, top + r, r, r, -90, 90) + arc(mid - reach + r, top + 3 * r, r, r, -90, -270)
        return Cut([(x, y), *line, (x, foot)], [], (x, y, mid - reach - x, h), (mid + reach, y, right - mid - reach, h))
    level = foot - at * h
    if edge == "swell":
        a = min(0.05 * h, 28)
        line = [(x + w * i / 120, level + a * math.sin(6 * math.pi * i / 120)) for i in range(121)]
        return Cut([*line, (right, foot), (x, foot)], [], (x, level + a, w, foot - level - a), (x, y, w, level - a - y))
    if edge == "roofs":
        a, count, line = min(0.1 * h, 60), 6, []
        for i in range(count):
            line += [(x + w * i / count, level + a), (x + w * (i + 1) / count, level - a)]
        return Cut([*line, (right, foot), (x, foot)], [], (x, level + a, w, foot - level - a), (x, y, w, level - a - y))
    raise FigureError(f"edge 要是 {'、'.join(EDGES)} 之一")


def divide(edge: str, box: Box, share: float) -> Cut:
    """Move the line until the dark side covers exactly ``share`` of the box."""
    if edge not in EDGES:
        raise FigureError(f"edge 要是 {'、'.join(EDGES)} 之一")
    low, high = LIMITS[edge]
    if not low <= share <= high:
        raise FigureError(f"交界线用 {edge} 时，深色占比要在 {low:.0%}–{high:.0%} 之间：换一条交界线，或把深浅两边对调")
    a, b = 0.0, 1.0
    if edge in ("roofs", "swell"):
        a, b = 0.02, 0.98
    for _ in range(60):
        at = (a + b) / 2
        a, b = (at, b) if cut_at(edge, box, at).share(box) < share else (a, at)
    cut = cut_at(edge, box, (a + b) / 2)
    points = [p for shape in (cut.dark, *cut.light) for p in shape]
    if not all(box[0] - 0.01 <= x <= box[0] + box[2] + 0.01 and box[1] - 0.01 <= y <= box[1] + box[3] + 0.01 for x, y in points):
        raise FigureError(f"box 放不下 {edge} 这条交界线：把 box 放宽，或改用 plain")
    return cut


def tide(values: list[float], total: float, box: Box) -> list[Shape]:
    """One row for each period, dark from the left. A row ends round like a fingertip and still covers exactly its share."""
    x, y, w, h = box
    tall = h / len(values)
    out = []
    for i, value in enumerate(values):
        r = min(tall / 2, 60.0)
        size = value / total * w * tall
        spare = (4 - math.pi) * r * r / 2  # what the two round corners take away
        long = (size + spare) / tall
        if long < r or long > w + 1e-6:
            raise FigureError(f"第 {i + 1} 期是 {value:g}，按这个 box 画不出来：太短或顶到了头，改用条形图")
        top = y + i * tall
        out.append([(x, top), *arc(x + long - r, top + r, r, r, -90, 0, 18), *arc(x + long - r, top + tall - r, r, r, 0, 90, 18), (x, top + tall)])
    return out
