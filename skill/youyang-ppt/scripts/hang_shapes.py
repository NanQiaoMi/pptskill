"""Things hung from a beam: how heavy they are and where the beam is held decides whether it lies level.

Pure geometry. A circle's **area** is its weight. A beam has three states and no others:

* level: held at the centre of mass, ``weight × distance`` is the same on both sides;
* tilted: held elsewhere, the angle follows the difference of the two moments;
* cut: a rope has gone, the beam tilts for what is left.

Check a finished page: ``hang_shapes.py moments page.svg X`` adds up the circles left and right of the pivot at x = X.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Iterable, Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
LIMIT = 16.0  # degrees, when everything hangs on one side


class HangError(ValueError):
    """The things cannot be hung as asked; the message says why."""


# ---------------------------------------------------------------- physics


def radius(weight: float, scale: float) -> float:
    """The area is the weight: twice as heavy is 1.41 times as wide."""
    if weight <= 0:
        raise HangError("重量要大于 0；没有重量的东西挂不住")
    return scale * math.sqrt(weight)


def pivot(loads: Iterable[tuple[float, float]]) -> float:
    """Where a beam with these ``(x, weight)`` has to be held to lie level."""
    pairs = list(loads)
    total = sum(w for _, w in pairs)
    if not pairs or total <= 0:
        raise HangError("杆上至少要挂一样有重量的东西")
    return sum(x * w for x, w in pairs) / total


def tilt(loads: Iterable[tuple[float, float]], at: float) -> float:
    """Degrees, positive when the right side goes down; 0 when both moments are the same."""
    pairs = list(loads)
    left = sum(w * (at - x) for x, w in pairs if x < at)
    right = sum(w * (x - at) for x, w in pairs if x > at)
    if left + right == 0:
        return 0.0
    angle = LIMIT * (right - left) / (right + left)
    return 0.0 if abs(angle) < 1e-9 else angle


def along(at: Point, distance: float, degrees: float) -> Point:
    """The point of a tilted beam ``distance`` to the right of where it is held."""
    a = math.radians(degrees)
    return at[0] + distance * math.cos(a), at[1] + distance * math.sin(a)


def row(weights: Sequence[float], width: float, scale: float, gap: float) -> list[float]:
    """Centres of circles side by side from 0 to ``width``, with equal air between them."""
    radii = [radius(w, scale) for w in weights]
    air = (width - 2 * sum(radii)) / (len(radii) - 1) if len(radii) > 1 else 0
    if air < gap:
        raise HangError("这几样东西并排放不下；放宽 box，或少挂一样")
    out, x = [], 0.0
    for r in radii:
        out.append(x + r)
        x += 2 * r + air
    return out


# ---------------------------------------------------------------- shapes, all filled


def _n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def ring(points: Iterable[Point]) -> str:
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z"


def curve(points: Sequence[Point], width: float) -> str:
    """A line of one width through the points, with round ends: a beam, a rope, a bent rod."""
    if len(points) < 2:
        raise HangError("一条线至少要两个点")
    left, right = [], []
    for i, (x, y) in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        u, v = -math.sin(angle) * width / 2, math.cos(angle) * width / 2
        left.append((x - u, y - v))
        right.append((x + u, y + v))
        if i in (0, len(points) - 1):
            turn = angle + (math.pi if i == 0 else 0)
            cap = [(x + width / 2 * math.cos(turn - math.pi / 2 + math.pi * k / 8), y + width / 2 * math.sin(turn - math.pi / 2 + math.pi * k / 8)) for k in range(1, 8)]
            if i == 0:
                start = cap
            else:
                stop = cap
    return ring([*left, *stop, *reversed(right), *start])


def rope(x: float, top: float, bottom: float, width: float = 6) -> str:
    return curve([(x, top), (x, bottom)], width)


def frayed(x: float, y: float, down: bool = True, width: float = 6, size: float = 1.0) -> str:
    """The end of a cut rope: three strands."""
    d = 1 if down else -1
    return "".join(curve([(x, y), (x + dx * size, y + dy * d * size)], width * 0.8) for dx, dy in ((-11, 20), (1, 26), (12, 17)))


def tail(x: float, y: float, height: float = 92, lean: float = 22, width: float = 6) -> str:
    """The loose piece of a cut rope still tied to the thing at ``(x, y)``: it bends once and ends in strands."""
    points = []
    for i in range(13):
        t = i / 12
        points.append((x + lean * (3 * t * t - 2 * t**3) - lean * 0.3 * math.sin(math.pi * t), y - height * t))
    return curve(points, width) + frayed(*points[-1], down=False, width=width)


def sag(x0: float, x1: float, y: float, load: float, depth: float, steps: int = 48) -> list[Point]:
    """A rod held at both ends and pressed down at ``load``; the lowest point is right there."""
    if not x0 < load < x1:
        raise HangError("压弯的位置要在杆的两头之间")
    out = []
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        t = (load - x) / (load - x0) if x <= load else (x - load) / (x1 - load)
        out.append((x, y + depth * (1 - t * t)))
    return out


# ---------------------------------------------------------------- measuring a page


def moments(svg: str, x: float, least: float = 30) -> tuple[float, float]:
    """Area × distance of every circle left and right of ``x``; circles smaller than ``least`` are rivets and stars."""
    left = right = 0.0
    for element in ET.fromstring(svg).iter():
        if element.tag.rsplit("}", 1)[-1] == "circle" and float(element.get("r") or 0) >= least:
            r, cx = float(element.get("r") or 0), float(element.get("cx") or 0)
            if cx < x:
                left += math.pi * r * r * (x - cx)
            else:
                right += math.pi * r * r * (cx - x)
    return left, right


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3 or args[0] != "moments":
        print("用法：hang_shapes.py moments <页面.svg> 支点X", file=sys.stderr)
        return 2
    left, right = moments(Path(args[1]).read_text("utf-8"), float(args[2]))
    share = abs(left - right) / max(left + right, 1)
    print(f"左 {left:,.0f}  右 {right:,.0f}  差 {share:.1%}  " + ("杆应该是平的" if share < 0.005 else "杆应该往" + ("左" if left > right else "右") + "倒"))
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
