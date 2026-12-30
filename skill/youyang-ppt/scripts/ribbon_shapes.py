#!/usr/bin/env python3
"""One folded paper ribbon: the plain geometry behind the ``ribbon_*`` materials of texture_kit.

A ribbon is a centre line and a width. At every corner the paper is folded along the sum of the two directions,
so the centre line keeps its length: a stretch between two corners is exactly as long as the value it stands for.
Every fold turns the paper over; later stretches lie on top of earlier ones.

    python ribbon_shapes.py seams work/my-deck     # does the ribbon run on from page to page?
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
PAGE = (0.0, 0.0, 1280.0, 720.0)


class RibbonError(ValueError):
    """The ribbon cannot be folded like this."""


# ---------------------------------------------------------------- folding


def length(points: Sequence[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def fold(points: Sequence[Point], width: float, closed: bool = False) -> list[list[Point]]:
    """One polygon for each stretch between two corners, in the order they are laid down."""
    path = [*points, points[0]] if closed else list(points)
    if len(path) < 2 or any(math.dist(a, b) < 1e-6 for a, b in zip(path, path[1:])):
        raise RibbonError("带子至少要有两个不同的点")
    way = [((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)) for a, b in zip(path, path[1:])]
    half = width / 2

    def ends(p: Point, u: Point, crease: Point) -> list[Point]:
        slant = crease[1] * u[0] - crease[0] * u[1]
        if abs(slant) < 0.2 * math.hypot(*crease):
            raise RibbonError("转弯太小，折线会拉得很长；两段之间至少转 25 度")
        return [(p[0] + crease[0] * side * half / slant, p[1] + crease[1] * side * half / slant) for side in (1, -1)]

    def crease(i: int, j: int) -> Point:
        both = (way[i][0] + way[j][0], way[i][1] + way[j][1])
        return both if math.hypot(*both) > 1e-6 else (-way[i][1], way[i][0])  # straight back: folded square across

    out = []
    for i, u in enumerate(way):
        square = (-u[1], u[0])
        start = crease(i - 1, i) if i or closed else square
        stop = crease(i, (i + 1) % len(way)) if i < len(way) - 1 or closed else square
        a, b = ends(path[i], u, start), ends(path[i + 1], u, stop)
        run = math.dist(path[i], path[i + 1])
        for p, q in zip(a, b):
            if (q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1] < -1e-6:
                raise RibbonError(f"第 {i + 1} 段只有 {run:.0f}px，比带子的宽度 {width:.0f}px 还短，折不过来")
        out.append([a[0], b[0], b[1], a[1]])
    return out


def clip(shape: Sequence[Point], box: tuple[float, float, float, float] = PAGE) -> list[Point]:
    """The part of a convex shape inside x0, y0, x1, y1."""
    out = list(shape)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        kept: list[Point] = []
        for a, b in zip(out, out[1:] + out[:1]):
            da, db = (a[axis] - limit) * sign, (b[axis] - limit) * sign
            if da >= 0:
                kept.append(a)
            if (da > 0 > db) or (da < 0 < db):
                k = da / (da - db)
                kept.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
        out = kept
    return out


def area(shape: Sequence[Point]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, [*shape[1:], *shape[:1]]))) / 2


def _apart(a: Sequence[Point], b: Sequence[Point]) -> bool:
    """Two convex shapes do not cover each other."""
    for shape in (a, b):
        for p, q in zip(shape, [*shape[1:], *shape[:1]]):
            n = (p[1] - q[1], q[0] - p[0])
            if math.hypot(*n) < 1e-9:
                continue
            u, v = ([n[0] * x + n[1] * y for x, y in s] for s in (a, b))
            if max(u) <= min(v) + 0.5 * math.hypot(*n) or max(v) <= min(u) + 0.5 * math.hypot(*n):
                return True
    return False


# ---------------------------------------------------------------- digits


# Centre lines in a cell whose left, right, top, middle and bottom are named; the first path is the ribbon, more paths are second strips.
DIGITS: dict[str, tuple[tuple[str, ...], ...]] = {
    "0": (("LT", "RT", "RB", "LB", "*"),),
    "1": (("FT", "CT", "CB"), ("LB", "RB")),
    "2": (("lT", "RT", "RM", "LM", "LB", "rB"),),
    "3": (("lT", "RT", "RB", "lB"), ("iM", "RM")),
    "4": (("LT", "LM", "rM"), ("KT", "KB")),
    "5": (("rT", "LT", "LM", "RM", "RB", "lB"),),
    "6": (("rT", "LT", "LB", "RB", "RM", "LM"),),
    "7": (("lT", "RT", "HB"),),
    "8": (("LT", "RT", "RB", "LB", "*"), ("LM", "RM")),
    "9": (("RM", "LM", "LT", "RT", "RB", "lB"),),
}


@dataclass(frozen=True)
class Piece:
    shape: list[Point]
    side: str  # front, back, or second for a strip of its own


def digit(char: str, box: tuple[float, float, float, float], thick: float) -> list[Piece]:
    """One digit folded out of a ribbon, filling x, y, width, height."""
    if char not in DIGITS:
        raise RibbonError(f"带子只会折 0–9，折不出「{char}」")
    x, y, w, h = box
    half = thick / 2
    if w < thick * 2.3 or h < thick * 4.2:
        raise RibbonError(f"带子宽 {thick:.0f}px 时，一个数字至少要 {thick * 2.3:.0f}×{thick * 4.2:.0f}px，不然中间的洞会堵上")
    across = {"L": x + half, "R": x + w - half, "l": x, "r": x + w, "C": x + w * 0.54, "F": x + w * 0.54 - thick * 1.45, "K": x + w - thick * 0.95, "i": x + w * 0.24, "H": x + w * 0.3}
    down = {"T": y + half, "M": y + h / 2, "B": y + h - half}
    if char == "1":
        across["L"], across["R"] = x + w * 0.54 - thick * 1.3, x + w * 0.54 + thick * 1.3
    if char == "4":
        down["M"] = y + h * 0.62
    pieces: list[Piece] = []
    for number, names in enumerate(DIGITS[char]):
        closed = names[-1] == "*"
        path = [(across[n[0]], down[n[1]]) for n in names if n != "*"]
        if number and char == "4":
            path = [(path[0][0], y + h * 0.16), (path[1][0], y + h)]
        elif char == "4":  # free ends reach the edge of the cell
            path[0] = (path[0][0], y)
        elif char == "1" and not number:
            path[-1] = (path[-1][0], y + h)
        elif char == "6":  # the last turn stops at the inside of the stem
            path[-1] = (path[-1][0] + half, path[-1][1])
        elif char == "7":  # runs past the foot of the cell and is cut off level
            (ax, ay), (bx, by) = path[-2:]
            path[-1] = (ax + (bx - ax) * 1.4, ay + (by - ay) * 1.4)
        for i, shape in enumerate(fold(path, thick, closed)):
            pieces.append(Piece(clip(shape, (x, y, x + w, y + h)), "second" if number else "back" if i % 2 else "front"))
    if char in "38":  # the bar goes behind the ribbon
        pieces = [pieces[-1], *pieces[:-1]]
    return pieces


# ---------------------------------------------------------------- a ribbon measured off in stretches


@dataclass(frozen=True)
class Label:
    text: str
    x: float
    y: float  # baseline
    anchor: str
    inside: bool


@dataclass(frozen=True)
class Stretch:
    item: int
    points: list[Point]  # centre line of this value, corners included
    shapes: list[Piece]
    label: Label | None


def _measure(values: Sequence[float], unit: float, thick: float, gap: float, steps: bool) -> list[list[Point]] | None:
    """Centre line of every value: across, and down wherever a new value starts. The way down belongs to the new value."""
    at, way, came, out = (0.0, 0.0), 1, "", []
    drop = thick + gap
    for value in values:
        long = value * unit
        path = [at]
        if came == "across":
            if long >= drop + 1.6 * thick:
                path.append((at[0], at[1] + drop))
                long, came = long - drop, "down"
            elif long >= drop:
                path.append((at[0], at[1] + long))
                long, came = 0.0, "down"
            else:
                return None
        if long:
            if came == "down" and not steps:
                way = -way
            if len(values) > 1 and long < thick * 1.05:
                return None
            path.append((path[-1][0] + way * long, path[-1][1]))
            came = "across"
        out.append(path)
        at = path[-1]
    return out


def lay(values: Sequence[float], texts: Sequence[str], box: tuple[float, float, float, float], size: float, text_width, thick: float | None = None, steps: bool = False, unit: float | None = None) -> tuple[float, float, list[Stretch]]:
    """Pixels per unit, width of the ribbon and its stretches: the largest drawing that fits, never covering itself or a word."""
    x, y, w, h = box
    best: tuple[float, float, float, list[Stretch]] | None = None
    for broad in ([thick] if thick else [150.0, 132.0, 116.0, 102.0, 90.0, 80.0, 70.0, 60.0, 52.0]):
        if broad < size * 1.5:
            continue
        top = w * 1.5 / max(values)
        for step in range(1 if unit else 90):
            scale = unit or top * 0.965 ** step
            if best and broad * scale <= best[0]:
                break
            found = _try(values, texts, box, size, text_width, broad, steps, scale)
            if found:
                best = (broad * scale, scale, broad, found)
                break
    if not best:
        raise RibbonError("这条带子放不下：最短的一段折不过来，或者字没有地方放。把太短的几段合并、写短一点，或加大 box")
    return best[1], best[2], best[3]


def _try(values, texts, box, size, text_width, thick, steps, unit) -> list[Stretch] | None:
    paths = _measure(values, unit, thick, max(8.0, thick * 0.1), steps)
    if paths is None:
        return None
    line = [paths[0][0]]
    for path in paths:
        line += path[1:]
    try:
        shapes = fold(line, thick)
    except RibbonError:
        return None
    if any(not _apart(shapes[i], shapes[j]) for i in range(len(shapes)) for j in range(i + 2, len(shapes))):
        return None
    labels: list[Label | None] = []
    boxes: list[tuple[float, float, float, float]] = []
    half = thick / 2
    for i, (path, text) in enumerate(zip(paths, texts)):
        if not text:
            labels.append(None)
            continue
        wide = text_width(text, size)
        a, b = path[-2], path[-1]
        across = a[1] == b[1]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        first, last = i == 0 and len(path) == 2, i == len(paths) - 1
        spots: list[tuple[float, float, str, bool]] = []
        if across:
            trim = [0.0 if first else half, 0.0 if last else half]
            if abs(b[0] - a[0]) - sum(trim) >= wide + 36:
                way = 1 if b[0] > a[0] else -1
                spots.append((mid[0] + way * (trim[0] - trim[1]) / 2, mid[1], "middle", True))
            ahead = b[0] > a[0]  # outside only past a free end: beside a fold the words would belong to the next stretch
            if last:
                spots.append((b[0] + (16 if ahead else -16), mid[1], "start" if ahead else "end", False))
            if first:
                spots.append((a[0] - (16 if ahead else -16), mid[1], "end" if ahead else "start", False))
        else:
            before = paths[i - 1][-2][0] < a[0]
            rise = mid[1] - (thick / 4 if steps else 0)
            spots += [(a[0] + half + 16, rise, "start", False), (a[0] - half - 16, rise, "end", False)][:: 1 if before else -1]
        for sx, sy, anchor, inside in spots:
            left = sx - {"start": 0.0, "middle": wide / 2, "end": wide}[anchor]
            area_ = (left, sy - size * 0.62, left + wide, sy + size * 0.62)
            rect = [(area_[0], area_[1]), (area_[2], area_[1]), (area_[2], area_[3]), (area_[0], area_[3])]
            if inside or (all(_apart(rect, s) for s in shapes) and all(area_[2] < o[0] or o[2] < area_[0] or area_[3] < o[1] or o[3] < area_[1] for o in boxes)):
                labels.append(Label(text, sx, sy + size * 0.36, anchor, inside))
                boxes.append(area_)
                break
        else:
            return None
    xs = [p[0] for s in shapes for p in s] + [v for b in boxes for v in (b[0], b[2])]
    ys = [p[1] for s in shapes for p in s] + [v for b in boxes for v in (b[1], b[3])]
    x, y, w, h = box
    if max(xs) - min(xs) > w + 1e-6 or max(ys) - min(ys) > h + 1e-6:
        return None
    dx, dy = x + (w - max(xs) - min(xs)) / 2, y + (h - max(ys) - min(ys)) / 2
    out, at = [], 0
    for i, (path, label) in enumerate(zip(paths, labels)):
        mine = []
        for a, b in zip(path, path[1:]):
            mine.append(Piece([(p[0] + dx, p[1] + dy) for p in shapes[at]], "back" if a[0] == b[0] else "front"))
            at += 1
        out.append(Stretch(i, [(p[0] + dx, p[1] + dy) for p in path], mine, label and Label(label.text, label.x + dx, label.y + dy, label.anchor, label.inside)))
    return out


# ---------------------------------------------------------------- from one page to the next


@dataclass(frozen=True)
class Edge:
    """Where the ribbon crosses an edge of the page: its colour, and from where to where."""
    color: str
    start: float
    stop: float


def _polygons(root: ET.Element) -> Iterable[tuple[str, list[Point]]]:
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "path" or not str(element.get("fill") or "").startswith("#"):
            continue
        for part in re.findall(r"M[^M]+", element.get("d") or ""):
            if not re.search(r"[A-KN-Ya-y]", part.replace("L", "")):
                yield str(element.get("fill")).upper(), [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+)[ ,](-?[\d.]+)", part)]


def edges(svg: str, side: str) -> list[Edge]:
    """What touches the left, right, top or bottom edge. Later shapes hide earlier ones, so the last colour counts."""
    axis, at = {"left": (0, 0.0), "right": (0, 1280.0), "top": (1, 0.0), "bottom": (1, 720.0)}[side]
    runs: list[Edge] = []
    for color, shape in _polygons(ET.fromstring(svg)):
        on = [p[1 - axis] for p in shape if abs(p[axis] - at) < 0.6]
        if len(on) < 2 or max(on) - min(on) < 8:
            continue
        new = Edge(color, min(on), max(on))
        kept = []
        for old in runs:
            if old.start < new.start - 0.6:
                kept.append(Edge(old.color, old.start, min(old.stop, new.start)))
            if old.stop > new.stop + 0.6:
                kept.append(Edge(old.color, max(old.start, new.stop), old.stop))
        runs = [*kept, new]
    return sorted(runs, key=lambda e: e.start)


def _same(a: list[Edge], b: list[Edge]) -> bool:
    return len(a) == len(b) and all(p.color == q.color and abs(p.start - q.start) <= 1 and abs(p.stop - q.stop) <= 1 for p, q in zip(a, b))


def seam(before: str, after: str) -> str:
    """How two neighbouring pages meet: ``joined``, ``cut`` (no ribbon at the seam), or a sentence that says what is wrong."""
    out, into = edges(before, "right"), edges(after, "left")
    if not out and not into:
        down, up = edges(before, "bottom"), edges(after, "top")  # hanging down into the next page, maybe beside others
        return "joined" if any(_same([a], [b]) for a in down for b in up) else "cut"
    if _same(out, into):
        return "joined"
    say = lambda found: "、".join(f"{e.color} y={e.start:.0f}–{e.stop:.0f}" for e in found) or "没有带子"  # noqa: E731
    return f"上一页右边是 {say(out)}，下一页左边是 {say(into)}；要么同色同高接上，要么两边都不碰页边"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seams", help="Check that the ribbon runs on from page to page").add_argument("deck", type=Path)
    args = parser.parse_args(argv)
    pages = sorted((args.deck / "svg_output").glob("*.svg"))
    if len(pages) < 2:
        print("error: svg_output 里至少要有两页", file=sys.stderr)
        return 2
    wrong = 0
    for a, b in zip(pages, pages[1:]):
        found = seam(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))
        wrong += found not in ("joined", "cut")
        print(f"{a.stem} → {b.stem}: {({'joined': '接上', 'cut': '断开'}).get(found, found)}")
    return 1 if wrong else 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
