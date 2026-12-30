"""Sheets of paper laid over each other with openings cut in them; light sits behind the last one.

Pure geometry. Every sheet is one path, so it stays one editable shape with one native shadow in PowerPoint.

    doors = nested([240, 150, 96, 42], (560, 64, 640, 600))     # openings whose areas are the values
    sheet(page(), arch(*doors[0]))                              # a page of paper with the first opening cut out

Put ``shadow_defs()`` in the page's ``<defs>`` and use ``filter="url(#paper)"`` on sheets, ``url(#paper-small)`` on
trees and small things: one light from the upper left for the whole deck.

Check a finished page: ``paper_shapes.py areas page.svg`` prints how large every opening is compared with the largest.
"""

from __future__ import annotations

import math
import random
import re
import sys
from pathlib import Path
from typing import Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
Door = tuple[float, float, float, float]  # centre x, ground y, width, height
LAYERS = ("#FBEFE0", "#F9DCC0", "#F5BE98", "#EC9670", "#D96A52", "#B14447", "#7A2B40", "#4A1D36")  # nearest to deepest
LIGHT, GLOW = "#FFC46A", "#FFE9A6"


class PaperError(ValueError):
    """The sheets cannot be cut as asked; the message says why."""


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def shadow_defs() -> str:
    """The two shadows of the style; each becomes one native outer shadow on export."""
    one = '<filter id="{}" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="{}" dy="{}" stdDeviation="{}" flood-color="#3A1020" flood-opacity="{}"/></filter>'
    return one.format("paper", 5, 10, 10, 0.42) + one.format("paper-small", 2, 4, 4, 0.35)


def ring(points: Sequence[Point]) -> str:
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z"


def _controls(points: Sequence[Point], closed: bool) -> list[tuple[Point, Point, Point, Point]]:
    count = len(points)
    at = lambda i: points[i % count] if closed else points[max(0, min(count - 1, i))]  # noqa: E731
    out = []
    for i in range(count if closed else count - 1):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        out.append((b, (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6), (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6), c))
    return out


def smooth(points: Sequence[Point]) -> str:
    """A closed soft outline through the points, for openings."""
    curves = _controls(points, True)
    return f"M{_n(points[0][0])} {_n(points[0][1])}" + "".join("C" + " ".join(f"{_n(x)} {_n(y)}" for x, y in c[1:]) for c in curves) + "Z"


def slope(points: Sequence[Point], bottom: float = 720) -> str:
    """A hill down to ``bottom``. Drawn in 9px steps, so the checks know which sheet a word lies on."""
    if len(points) < 2 or any(b[0] <= a[0] for a, b in zip(points, points[1:])):
        raise PaperError("坡线的点要从左到右排，至少两个")
    line = [points[0]]
    for a, b, c, d in _controls(points, False):
        steps = max(6, int((d[0] - a[0]) / 9))
        for i in range(1, steps + 1):
            t, u = i / steps, 1 - i / steps
            line.append(tuple(u**3 * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t**3 * d[k] for k in (0, 1)))  # type: ignore[arg-type]
    return ring([*line, (points[-1][0], bottom), (points[0][0], bottom)])


def page(width: float = 1280, height: float = 720) -> str:
    return ring([(0, 0), (width, 0), (width, height), (0, height)])


def sheet(outline: str, *openings: str) -> str:
    """Outline and openings as one path; use it with ``fill-rule="evenodd"``."""
    return outline + "".join(openings)


# ---------------------------------------------------------------- openings


def arch(cx: float, ground: float, width: float, height: float) -> str:
    r = width / 2
    if height < r:
        raise PaperError("门洞太矮：高度至少是宽度的一半")
    left, right, spring, top, k = _n(cx - r), _n(cx + r), ground - height + r, _n(ground - height), 0.5523 * r
    quarters = f"C{left} {_n(spring - k)} {_n(cx - k)} {top} {_n(cx)} {top}C{_n(cx + k)} {top} {right} {_n(spring - k)} {right} {_n(spring)}"
    return f"M{left} {_n(ground)}L{left} {_n(spring)}{quarters}L{right} {_n(ground)}Z"


def nested(values: Sequence[float], box: tuple[float, float, float, float]) -> list[Door]:
    """One opening inside the other on one ground line; equal shapes, so their areas are the values."""
    if not 2 <= len(values) <= 5:
        raise PaperError("门洞要 2–5 道")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 for v in values):
        raise PaperError("每一道的数都要大于 0")
    if any(b >= a for a, b in zip(values, values[1:])):
        raise PaperError("从外到里要一道比一道少；没有减少的数据不要画成门洞")
    x, y, w, h = box
    return [(x + w / 2, y + h, w * k, h * k) for k in (math.sqrt(v / values[0]) for v in values)]


def windows(total: int, columns: int, box: tuple[float, float, float, float], fill: float = 0.62) -> list[tuple[float, float, float, float]]:
    """``total`` equal windows, row by row; the last row may be shorter."""
    if not 2 <= total <= 120 or not 1 <= columns <= total:
        raise PaperError("窗户要 2–120 扇，每排至少 1 扇")
    x, y, w, h = box
    rows = math.ceil(total / columns)
    cw, ch = w / columns, h / rows
    if min(cw, ch) * fill < 10:
        raise PaperError("窗户太小，看不清亮没亮；放大画面，或一扇窗代表更多")
    return [(x + cw * (i % columns + (1 - fill) / 2), y + ch * (i // columns + (1 - fill) / 2), cw * fill, ch * fill) for i in range(total)]


def cavern(cx: float, cy: float, a: float, b: float, layers: int, seed: int = 11) -> list[list[Point]]:
    """Soft openings one behind the other, widest first; no two have the same edge. Give each to ``smooth``."""
    if not 2 <= layers <= 6:
        raise PaperError("层数要 2–6 层")
    rnd, out = random.Random(seed), []
    for k in range(layers):
        shrink, ph = 1 - 0.62 * k / (layers - 1), [rnd.uniform(0, 6) for _ in range(3)]
        points = []
        for i in range(28):
            t = 2 * math.pi * i / 28
            r = shrink * (1 + 0.045 * math.sin(2 * t + ph[0]) + 0.035 * math.sin(3 * t + ph[1]) + 0.02 * math.sin(5 * t + ph[2]))
            points.append((cx + a * r * math.cos(t), cy + b * 0.1 * (1 - shrink) + b * r * math.sin(t)))
        out.append(points)
    return out


# ---------------------------------------------------------------- things cut out of paper


def pine(x: float, y: float, height: float) -> str:
    """A pine of four tiers standing at (x, y); the trunk goes on below so that the next sheet hides its foot."""
    wide = height * 0.23
    left: list[Point] = []
    right: list[Point] = []
    for tier in range(4):
        top, half = y - height + height * 0.2 * tier, wide * (0.42 + 0.2 * tier)
        inner = half * 0.38 if tier else 0
        left += [(x - inner, top), (x - half, top + height * 0.3)]
        right += [(x + inner, top), (x + half, top + height * 0.3)]
    foot = [(x - wide * 0.12, y - height * 0.1), (x - wide * 0.12, y + height * 0.25), (x + wide * 0.12, y + height * 0.25), (x + wide * 0.12, y - height * 0.1)]
    return ring([*left, *foot, *reversed(right)])


def house(x: float, y: float, k: float = 1) -> dict[str, str]:
    """A small house standing at (x, y): chimney, wall, roof, light (window and door) and bars, painted in this order."""
    box = lambda a, b, c, d: ring([(x + u * k, y + v * k) for u, v in ((a, b), (c, b), (c, d), (a, d))])  # noqa: E731
    return {
        "chimney": box(24, -104, 36, -70), "wall": box(-44, -62, 44, 4),
        "roof": ring([(x - 60 * k, y - 58 * k), (x, y - 108 * k), (x + 60 * k, y - 58 * k)]),
        "light": box(-30, -46, -4, -22) + box(10, -44, 32, 4), "bars": box(-18, -46, -16, -22) + box(-30, -35, -4, -33),
    }


def cloud(x: float, y: float, width: float, height: float) -> str:
    """A flat-bottomed cloud whose left end is x and bottom is y: overlapping rounds joined into one soft edge."""
    rounds = ((0.10, 0.26, 0.10), (0.27, 0.62, 0.15), (0.48, 1.0, 0.21), (0.69, 0.66, 0.16), (0.88, 0.30, 0.12))  # centre, top, reach
    line: list[Point] = []
    for i in range(61):
        u = i / 60
        tall = max((top * math.sqrt(max(0.0, 1 - ((u - at) / reach) ** 2)) for at, top, reach in rounds), default=0.0)
        line.append((x + width * u, y - height * max(tall, 0.16 if 0 < i < 60 else 0.0)))
    return ring(line)


def lantern(x: float, y: float, height: float = 44) -> str:
    """A paper lantern hanging from (x, y): cap, round body, foot and tassel in one outline."""
    h, half = height, height * 0.42
    side = [(half * math.sin(math.pi * (0.16 + 0.68 * i / 14)), h * (0.42 - 0.30 * math.cos(math.pi * (0.16 + 0.68 * i / 14)) / math.cos(math.pi * 0.16))) for i in range(15)]
    right = [(1.2, 0), (1.2, h * 0.06), (half * 0.42, h * 0.06), (half * 0.42, h * 0.12), *side, (half * 0.42, h * 0.72), (half * 0.42, h * 0.78), (1.2, h * 0.78), (1.2, h)]
    return ring([(x + a, y + b) for a, b in right] + [(x - a, y + b) for a, b in reversed(right)])


# ---------------------------------------------------------------- measuring a page


def _flat(d: str) -> list[list[Point]]:
    """Every closed outline of a path as points; arcs in this module are always upper half circles."""
    rings: list[list[Point]] = []
    for part in d.split("M")[1:]:
        points: list[Point] = []
        for command, numbers in re.findall(r"([MLCA]?)([^MLCAZ]+)", "M" + part):
            v = [float(q) for q in re.findall(r"-?\d+\.?\d*", numbers)]
            if command in ("M", "L", ""):
                points += list(zip(v[::2], v[1::2]))
            elif command == "C":
                a, (b, c, e) = points[-1], list(zip(v[::2], v[1::2]))
                points += [tuple((1 - t) ** 3 * a[k] + 3 * (1 - t) ** 2 * t * b[k] + 3 * (1 - t) * t * t * c[k] + t**3 * e[k] for k in (0, 1)) for t in (i / 12 for i in range(1, 13))]  # type: ignore[misc]
            else:
                (r, x1, y1), x0 = (v[0], v[5], v[6]), points[-1][0]
                points += [((x0 + x1) / 2 - r * math.cos(math.pi * i / 90), y1 - r * math.sin(math.pi * i / 90)) for i in range(1, 91)]
        rings.append(points)
    return rings


def area(points: Sequence[Point]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))) / 2


def openings(svg: str) -> list[float]:
    """Areas of the openings cut in the sheets of a page, largest first; an opening is any outline after the first."""
    found = [area(r) for e in ET.fromstring(svg).iter() if e.tag.endswith("path") and e.get("fill-rule") == "evenodd" for r in _flat(e.get("d") or "")[1:]]
    return sorted(found, reverse=True)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] != "areas":
        print("用法：paper_shapes.py areas <页面.svg>", file=sys.stderr)
        return 2
    found = openings(Path(args[1]).read_text("utf-8"))
    for value in found:
        print(f"{value:10.0f} px²  是最大那个的 {value / found[0]:.1%}")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
