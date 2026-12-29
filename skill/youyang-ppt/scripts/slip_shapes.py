"""Things cut straight across and pushed apart; how far a strip is pushed is the number.

Pure geometry. An object is a list of ``(role, points)``: ``body`` is the thing itself, ``light`` its bright details,
``gap`` a place where the page shows through. ``cut`` slices all of them at the same heights and pushes every strip
sideways by ``value * unit``; a strip that is pushed by nothing stays exactly where it was.

    pieces = cut(move(OBJECTS["clock"](), x, y, scale), [0, 260, 400, 640], [0, 11 * 24, 0])

Check a finished page: ``slip_shapes.py measure page.svg Y [Y …]`` prints where each colour starts at that height.
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from typing import Callable, Iterable, Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
Shape = tuple[str, list[Point]]
Piece = tuple[int, str, list[Point]]
GAP = 6.0  # the width of a cut


class SlipError(ValueError):
    """The strips cannot be drawn as asked; the message says why."""


# ---------------------------------------------------------------- outlines, all clockwise


def oval(cx: float, cy: float, rx: float, ry: float | None = None, steps: int = 96) -> list[Point]:
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(2 * math.pi * i / steps), cy + ry * math.sin(2 * math.pi * i / steps)) for i in range(steps)]


def rounded(x: float, y: float, w: float, h: float, r: float = 0) -> list[Point]:
    r = min(r, w / 2, h / 2)
    if r <= 0:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180))
    return [(cx + r * math.cos(math.radians(a + 90 * i / 24)), cy + r * math.sin(math.radians(a + 90 * i / 24))) for cx, cy, a in corners for i in range(25)]


def stroke(a: Point, b: Point, width: float) -> list[Point]:
    length = math.dist(a, b)
    u, v = -(b[1] - a[1]) / length * width / 2, (b[0] - a[0]) / length * width / 2
    return [(a[0] - u, a[1] - v), (b[0] - u, b[1] - v), (b[0] + u, b[1] + v), (a[0] + u, a[1] + v)]


def move(shapes: Iterable[Shape], x: float, y: float, scale: float = 1.0) -> list[Shape]:
    return [(role, [(x + px * scale, y + py * scale) for px, py in points]) for role, points in shapes]


def bounds(shapes: Iterable[Shape] | Iterable[Piece]) -> tuple[float, float, float, float]:
    points = [p for item in shapes for p in item[-1]]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


# ---------------------------------------------------------------- the cut


def _keep(points: list[Point], axis: int, limit: float, below: bool) -> list[Point]:
    """The part of an outline on one side of a straight line."""
    inside = lambda p: p[axis] <= limit if below else p[axis] >= limit  # noqa: E731
    out: list[Point] = []
    for a, b in zip(points, points[1:] + points[:1]):
        if inside(a):
            out.append(a)
        if inside(a) != inside(b):
            t = (limit - a[axis]) / (b[axis] - a[axis])
            hit = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
            hit[axis] = limit
            out.append((hit[0], hit[1]))
    return out if len(out) > 2 else []


def cut(shapes: Sequence[Shape], cuts: Sequence[float], push: Sequence[float], gap: float = GAP, page: tuple[float, float] = (1280, 720)) -> list[Piece]:
    """Slice at ``cuts`` (first and last are the ends) and push strip *i* sideways by ``push[i]`` pixels."""
    if len(push) != len(cuts) - 1:
        raise SlipError(f"{len(cuts) - 1} 条，却给了 {len(push)} 个数")
    if any(b - a <= gap for a, b in zip(cuts, cuts[1:])):
        raise SlipError("切口要从上到下排，每条都要比切口高")
    pieces: list[Piece] = []
    last = len(push) - 1
    for i, (top, bottom, dx) in enumerate(zip(cuts, cuts[1:], push)):
        top, bottom = top + (gap / 2 if i else 0), bottom - (gap / 2 if i < last else 0)
        for role, points in shapes:
            part = _keep(_keep(points, 1, top, False), 1, bottom, True)
            part = [(x + dx, y) for x, y in part]
            for axis, end in enumerate(page):
                part = _keep(_keep(part, axis, 0, False), axis, end, True)
            if part:
                pieces.append((i, role, part))
    return pieces


def unit(values: Sequence[float], room: float, most: float = 60) -> float:
    """Pixels per one, so that the furthest strip still lands inside ``room``; a whole number when it can be."""
    furthest = max((abs(v) for v in values), default=0)
    if not furthest:
        return most
    step = min(most, room / furthest)
    if furthest * step < 12:
        raise SlipError("推得最远的一条也看不出来；放大画面")
    return float(math.floor(step)) if step >= 4 else step


def outline(pieces: Iterable[Piece], role: str, strips: Iterable[int] | None = None) -> str:
    """One path for all pieces of a role, optionally only of some strips."""
    wanted = None if strips is None else set(strips)
    number = lambda v: f"{v:.2f}".rstrip("0").rstrip(".")  # noqa: E731
    return "".join("M" + "L".join(f"{number(x)} {number(y)}" for x, y in points) + "Z" for i, r, points in pieces if r == role and (wanted is None or i in wanted))


# ---------------------------------------------------------------- things people know at a glance


def clock() -> list[Shape]:
    """600 × 600."""
    r, shapes = 300.0, [("body", oval(300, 300, 300, steps=160))]
    for hour in range(12):
        a, big = math.radians(hour * 30), hour % 3 == 0
        at = lambda k, a=a: (r + k * r * math.sin(a), r - k * r * math.cos(a))  # noqa: E731
        shapes.append(("light", stroke(at(0.80 if big else 0.84), at(0.93), (0.055 if big else 0.032) * r)))
    for hour, length, width in ((8.0, 0.46, 0.085), (12.0 * 20 / 60, 0.66, 0.06)):
        a = math.radians(hour * 30)
        shapes.append(("light", stroke((r, r), (r + length * r * math.sin(a), r - length * r * math.cos(a)), width * r)))
    return [*shapes, ("light", oval(300, 300, 0.075 * r))]


def parcel() -> list[Shape]:
    """640 × 520: a box with tape down the middle and a label."""
    label = [("body", rounded(452, 392 + 26 * i, w, 10)) for i, w in enumerate((112, 80, 96))]
    return [("body", rounded(0, 0, 640, 520, 14)), ("light", rounded(284, 0, 72, 520)), ("light", rounded(428, 368, 160, 108)), *label]


def person(smile: bool = True) -> list[Shape]:
    """444 × 720: a bun, round glasses, shoulders that run out of the page."""
    c = 222.0
    shapes = [("body", oval(c, 72, 62)), ("body", rounded(c - 158, 84, 316, 250, 150)), ("body", rounded(c - 140, 118, 280, 372, 138))]
    shapes += [("body", oval(c + s * 146, 306, 26, 38)) for s in (-1, 1)]
    shapes += [("body", rounded(c - 58, 440, 116, 120)), ("body", rounded(0, 536, 444, 400, 120))]
    shapes += [("light", _hairline(c)), ("light", rounded(c - 20, 288, 40, 13))]
    for s in (-1, 1):
        shapes += [("light", oval(c + s * 72, 298, 57)), ("body", oval(c + s * 72, 298, 44)), ("light", oval(c + s * 72, 298, 15))]
    mouth = _keep(oval(c, 392, 66, 56), 1, 392, False) if smile else rounded(c - 44, 418, 88, 14, 7)
    return [*shapes, ("light", mouth)]


def _hairline(c: float) -> list[Point]:
    arc = lambda r, top: [(c + r * math.cos(math.radians(a)), top + 104 + 104 * math.sin(math.radians(a))) for a in range(180, 361, 5)]  # noqa: E731
    return [*arc(128, 150), *reversed(arc(116, 164))]


def truck() -> list[Shape]:
    """760 × 572, facing right; the box is the first 520. Cut in five, every strip of the cab keeps one whole thing: roof, window, door handle, lamp."""
    wheels = ((122.0, 500.0), (640.0, 500.0))
    cab = [(534, 138), (672, 138), (694, 146), (706, 164), (736, 304), (752, 314), (760, 330), (760, 516), (534, 516)]
    shapes = [("body", rounded(0, 0, 520, 516)), ("body", rounded(500, 456, 60, 60)), ("body", cab)]
    shapes += [("light", [(562, 212), (684, 212), (701, 290), (562, 290)]), ("light", rounded(562, 334, 44, 12)), ("light", rounded(724, 420, 36, 34))]
    for x, y in wheels:
        shapes += [("gap", oval(x, y, 84)), ("body", oval(x, y, 72)), ("light", oval(x, y, 28))]
    return shapes


def shirt() -> list[Shape]:
    """760 × 640: a polo shirt, buttons and a pocket show how far a strip has moved."""
    body = [(252, 0), (508, 0), (596, 34), (760, 208), (650, 316), (590, 258), (590, 640), (170, 640), (170, 258), (110, 316), (0, 208), (164, 34)]
    collar = [[(252, 0), (300, 0), (372, 78), (322, 130)], [(508, 0), (460, 0), (388, 78), (438, 130)]]
    shapes = [("body", body), ("gap", [(306, 0), (454, 0), (380, 72)]), *(("light", c) for c in collar), ("light", rounded(376, 84, 8, 556))]
    shapes += [("light", oval(406, y, 10, steps=32)) for y in (176, 276, 376, 476, 576)]
    return [*shapes, ("light", rounded(456, 216, 92, 12)), ("light", rounded(456, 236, 92, 84))]


def paper() -> list[Shape]:
    """560 × 720: a signed page with a turned corner."""
    shapes = [("body", [(0, 0), (440, 0), (560, 120), (560, 720), (0, 720)]), ("light", [(440, 0), (560, 120), (440, 120)])]
    return [*shapes, *(("light", rounded(56, y, w, 14)) for y, w in ((180, 448), (224, 400), (430, 448), (474, 340))), ("light", rounded(300, 640, 204, 8))]


def chair() -> list[Shape]:
    """480 × 720, seen from the front."""
    shapes = [("body", rounded(40, 0, 400, 440, 48)), *(("gap", rounded(92 + 106 * i, 84, 84, 236, 10)) for i in range(3))]
    shapes += [("body", rounded(0, 372, 480, 92, 20)), ("body", [(20, 440), (76, 440), (66, 720), (20, 720)]), ("body", [(404, 440), (460, 440), (460, 720), (414, 720)])]
    return [*shapes, ("body", rounded(40, 556, 400, 28))]


def warehouse() -> list[Shape]:
    """1100 × 560 with six gates."""
    shapes = [("body", [(550, 0), (1100, 180), (1100, 560), (0, 560), (0, 180)])]
    for i in range(6):
        x = 52 + 170 * i
        shapes.append(("light", rounded(x, 330, 146, 230)))
        shapes += [("body", rounded(x, 368 + 38 * k, 146, 8)) for k in range(5)]
    return shapes


OBJECTS: dict[str, Callable[[], list[Shape]]] = {
    "clock": clock, "parcel": parcel, "person": person, "truck": truck, "shirt": shirt, "paper": paper, "chair": chair, "warehouse": warehouse,
}


# ---------------------------------------------------------------- measuring a page


def starts(svg: str, y: float) -> dict[str, float]:
    """Leftmost x of every fill colour on the height ``y``; straight-edged paths and rectangles only."""
    found: dict[str, float] = {}
    for element in ET.fromstring(svg).iter():
        tag, fill = element.tag.rsplit("}", 1)[-1], element.get("fill")
        if element.get("id") == "bg" or not fill or fill == "none":
            continue
        rings: list[list[Point]] = []
        if tag == "rect":
            rings = [rounded(*(float(element.get(k) or 0) for k in ("x", "y", "width", "height")))]
        elif tag == "path" and not re.search(r"[^MLZ\d.\s-]", element.get("d") or ""):
            rings = [[(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", part)] for part in (element.get("d") or "").split("M")[1:]]
        for ring in rings:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                if (a[1] <= y) != (b[1] <= y):
                    x = a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                    found[fill] = min(found.get(fill, x), x)
    return found


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 3 or args[0] != "measure":
        print("用法：slip_shapes.py measure <页面.svg> Y [Y …]", file=sys.stderr)
        return 2
    svg = Path(args[1]).read_text("utf-8")
    for y in args[2:]:
        print(f"y={y}  " + "  ".join(f"{color} 从 {x:.2f}px 起" for color, x in starts(svg, float(y)).items()))
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
