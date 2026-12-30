#!/usr/bin/env python3
"""Ground seen from the side: layers and wells whose depth is the value.

Every layer has two straight parallel edges. They may tilt (``slope``), the thickness is always measured straight down,
so a tilted layer is exactly as thick as a level one. Shapes that carry a value also carry ``data-value`` and
``data-scale``; ``depth`` compares both with what is really drawn.

    layer_shapes.py depth <deck>
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from xml.etree import ElementTree as ET

Point = tuple[float, float]
SLOPE = 0.025  # one tilt for a whole deck, otherwise neighbouring pages do not join
PAGE = (0.0, 0.0, 1280.0, 720.0)


class LayerError(ValueError):
    """Layers that cannot be drawn as asked."""


def _n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def level(y: float, x: float, slope: float = SLOPE) -> float:
    """The height of an edge at ``x``; ``y`` is its height at the left side of the page."""
    return y + slope * x


def clip(points: Sequence[Point], box: tuple[float, float, float, float] = PAGE) -> list[Point]:
    """A convex shape cut to the page (Sutherland–Hodgman)."""
    shape = list(points)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        out: list[Point] = []
        for a, b in zip(shape, [*shape[1:], *shape[:1]]):
            inside_a, inside_b = sign * (a[axis] - limit) >= 0, sign * (b[axis] - limit) >= 0
            if inside_a:
                out.append(a)
            if inside_a != inside_b:
                t = (limit - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        shape = out
    return shape


def band(top: float, thick: float, x0: float = 0, x1: float = 1280, slope: float = SLOPE) -> list[Point]:
    """One layer from ``x0`` to ``x1``, cut to the page. Empty when nothing of it is on the page."""
    if thick <= 0 or x1 <= x0:
        raise LayerError("一层的厚度和宽度都要大于 0")
    return clip([(x0, level(top, x0, slope)), (x1, level(top, x1, slope)), (x1, level(top + thick, x1, slope)), (x0, level(top + thick, x0, slope))])


def path(points: Sequence[Point]) -> str:
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z" if points else ""


def stack(values: Sequence[float], scale: float, top: float = 0) -> list[tuple[float, float]]:
    """(top, thickness) of layers lying on each other, the first one uppermost."""
    if not values or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in values):
        raise LayerError("每一层的数值都要大于 0")
    out = []
    for value in values:
        out.append((top, value * scale))
        top += value * scale
    return out


def rungs(x: float, top: float, step: float, count: int, wide: float = 34, over: float = 0, rail: float = 5, bar: float = 4) -> str:
    """A ladder with one rung for one unit; every rung sits in the middle of its unit."""
    if count < 1 or step <= bar * 1.5:
        raise LayerError("梯子至少一级，级与级之间要看得出空隙")
    end = top + count * step
    rails = "".join(path([(a, top - over), (a + rail, top - over), (a + rail, end), (a, end)]) for a in (x, x + wide - rail))
    return rails + "".join(path([(x, y - bar / 2), (x + wide, y - bar / 2), (x + wide, y + bar / 2), (x, y + bar / 2)]) for y in (top + (k + 0.5) * step for k in range(count)))


def measured(d: str) -> tuple[float, float]:
    """The height of a drawn shape along its left and its right side."""
    points = [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]
    sides = []
    for x in (min(p[0] for p in points), max(p[0] for p in points)):
        ys = [p[1] for p in points if abs(p[0] - x) < 0.02]
        sides.append(max(ys) - min(ys))
    return sides[0], sides[1]


def depth(svg: str) -> tuple[int, str]:
    """How many shapes carry a value, and the first one whose drawing does not match it. All of them share one scale on a page."""
    count, scales = 0, set()
    for element in ET.fromstring(svg).iter():
        if element.get("data-value") is None:
            continue
        count += 1
        value, scale = float(element.get("data-value") or 0), float(element.get("data-scale") or 0)
        scales.add(scale)
        for side in measured(element.get("d") or ""):
            if abs(side - value * scale) > 0.6:
                return count, f"标的是 {value:g} × {scale:g} = {value * scale:.0f}px，画出来 {side:.0f}px"
    if len(scales) > 1:
        return count, f"同一页用了几种比例：{'、'.join(f'{s:g}' for s in sorted(scales))}"
    return count, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("depth", help="Check that every marked layer and well is as deep as its value").add_argument("deck", type=Path)
    args = parser.parse_args(argv)
    pages = sorted((args.deck / "svg_output").glob("*.svg"))
    if not pages:
        print("error: svg_output 里没有页面", file=sys.stderr)
        return 2
    wrong = 0
    for page in pages:
        count, problem = depth(page.read_text(encoding="utf-8"))
        wrong += bool(problem)
        print(f"{page.stem}: {problem or (f'{count} 处深度和数值一致' if count else '没有按数值画的层，注脚要写明是示意')}")
    return 1 if wrong else 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
