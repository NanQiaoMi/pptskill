#!/usr/bin/env python3
"""One broad river that gets narrower (M19): its width is the value, and what is lost turns away and flows off.

    stream_shapes.py measure page.svg X0 Y0 X1 Y1       # how wide every colour is along that line

A river is a few lanes side by side. A lane keeps its width for its whole life, in bends too, because both banks
turn around the same point: outer radius = inner radius + width. So a gate never gains or loses anything.

``pose`` is (x, y, heading): a point on the left bank and where the water goes; 0 is right, 90 is down.
``moves`` are ("go", length), ("left", inner radius, degrees), ("right", inner radius, degrees) and, as the last one,
("edge", "x" or "y", value), which ends both banks on that edge of the page.
Pure functions, no drawing library; ``texture_kit`` (``stream``, ``confluence``) puts the paths on the page.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

Pose = tuple[float, float, float]
Point = tuple[float, float]
THINNEST = 2.0  # px; anything thinner is drawn this wide and the page has to say so


class StreamError(ValueError):
    pass


@dataclass(frozen=True)
class Part:
    """One drawn stretch. ``room`` is the free rectangle in the water where words may go."""

    d: str
    kind: str  # river or gone
    item: int = -1
    room: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


def _n(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(value) < 5e-4 else f"{value:.3f}".rstrip("0").rstrip(".")


def _ahead(heading: float) -> Point:
    a = math.radians(heading)
    return math.cos(a), math.sin(a)


def beside(pose: Pose, offset: float) -> Pose:
    """The same direction, ``offset`` px further to the right-hand bank."""
    dx, dy = _ahead(pose[2])
    return pose[0] - dy * offset, pose[1] + dx * offset, pose[2]


def back(pose: Pose, length: float) -> Pose:
    dx, dy = _ahead(pose[2])
    return pose[0] - dx * length, pose[1] - dy * length, pose[2]


def split(pose: Pose, widths: Sequence[float]) -> list[Pose]:
    """Where each lane starts at a gate, from the left bank to the right bank."""
    out, offset = [], 0.0
    for width in widths:
        out.append(beside(pose, offset))
        offset += width
    return out


def flow(pose: Pose, width: float, moves: Sequence[tuple], over: float = 0.0) -> tuple[str, Pose]:
    """The outline of one lane and the pose at its end. ``over`` lets it reach a little under the next stretch."""
    if not math.isfinite(width) or width <= 0:
        raise StreamError("水道的宽度要大于 0")
    here = pose
    left, right = [f"M{_n(pose[0])} {_n(pose[1])}"], []
    foot = beside(pose, width)[:2]
    for move in moves:
        kind = move[0]
        if kind == "go":
            here = back(here, -float(move[1]))
            tip = beside(here, width)[:2]
            left.append(f"L{_n(here[0])} {_n(here[1])}")
            right.append(("L", foot))
        elif kind in ("left", "right"):
            inner, angle = float(move[1]), float(move[2])
            if inner < 0 or not 0 < angle < 360:
                raise StreamError("拐弯要写内圈半径（不小于 0）和角度（0–360）")
            sign = 1 if kind == "right" else -1
            near, far = (inner + width, inner) if sign > 0 else (inner, inner + width)  # radius of the left and of the right bank
            cx, cy, _ = beside(here, sign * near)
            turned = here[2] + sign * angle
            here = beside((cx, cy, turned), -sign * near)
            tip = beside(here, width)[:2]
            big = int(angle > 180)
            left.append(f"A{_n(near)},{_n(near)},0,{big},{int(sign > 0)},{_n(here[0])} {_n(here[1])}")
            right.append((f"A{_n(far)},{_n(far)},0,{big},{int(sign < 0)},", foot))
        elif kind == "edge":
            axis, value = move[1], float(move[2])
            i, step = (0 if axis == "x" else 1), _ahead(here[2])
            if abs(step[i]) < 1e-6 or any((value - p[i]) / step[i] < -1e-6 for p in (here[:2], foot)):
                raise StreamError("水流不到那条页边；检查方向")
            here, tip = (  # type: ignore[assignment]
                (p[0] + step[0] * (value - p[i]) / step[i], p[1] + step[1] * (value - p[i]) / step[i], *rest) for p, rest in ((here[:2], (here[2],)), (foot, ())))
            left.append(f"L{_n(here[0])} {_n(here[1])}")
            right.append(("L", foot))
        else:
            raise StreamError("走法只有 go、left、right、edge")
        foot = tip  # type: ignore[assignment]
    end = here
    if over:
        here = back(here, -over)
        left.append(f"L{_n(here[0])} {_n(here[1])}")
        right.append(("L", foot))
        foot = beside(here, width)[:2]
    lines = [f"L{_n(foot[0])} {_n(foot[1])}"] + [f"{c}{_n(p[0])} {_n(p[1])}" for c, p in reversed(right)]
    return "".join(left + lines) + "Z", end


# ---------------------------------------------------------------- numbers


def check(total: float, leave: Sequence[float], rest: float) -> None:
    """In = out + lost. A river that does not add up is not drawn."""
    for v in (total, rest, *leave):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise StreamError("数值要是不小于 0 的数字")
    if total <= 0 or any(v == 0 for v in leave):
        raise StreamError("总数和流走的每一股都要大于 0")
    gap = total - sum(leave) - rest
    if abs(gap) > total * 1e-6:
        raise StreamError(f"进出对不上：{total:g} − 流走 {sum(leave):g} − 剩下 {rest:g} = {gap:g}。材料里没有的数不要补，换一种画法")


def left_after(total: float, leave: Sequence[float]) -> list[float]:
    out = [float(total)]
    for v in leave:
        out.append(out[-1] - v)
    return out


# ---------------------------------------------------------------- three courses


def snake(total: float, leave: Sequence[float], box: Sequence[float], bend: float = 24.0, strip: float = 0.0) -> tuple[float, list[Part], Pose]:
    """The river winds up and down; at every bend the outer lane does not make it round and shoots straight out of the box.

    Gives px per unit, the parts and where the rest leaves the box (on its right side). ``strip`` keeps that much room
    free of bends at the top and the bottom, for words on the shore.
    """
    x, y, w, h = box
    if not 1 <= len(leave) <= 5:
        raise StreamError("一条河上 1–5 道关；再多就成了普通流程图")
    runs = left_after(total, leave)
    if runs[-1] <= 0:
        raise StreamError("要有剩下的，河才能流出去")
    n, turn = len(leave), 2 * bend
    unit = min((w * 0.8 - turn * n) / sum(runs[:n]), (h * 0.62 - strip - bend) / runs[1], *((h - 2 * strip - 2 * bend - 24) / (a + b) for a, b in zip(runs[1:], runs[2:])))
    if unit <= 0:
        raise StreamError("地方太小，画不下这几道弯；放大 box")
    parts: list[Part] = []
    left = x
    pose: Pose = (x + runs[0] * unit, y, 90.0)  # flowing down: the left bank is the one on the right
    for i, lost in enumerate(leave):
        lane, keep, down = lost * unit, runs[i + 1] * unit, i % 2 == 0
        last = i == n - 1
        far = (y + h - strip - bend - keep) if down else (y + strip + bend + keep)
        go = far - pose[1] if down else pose[1] - far
        if go < 0:
            raise StreamError("弯太大，直道放不下；放大 box")
        d, gate = flow(pose, runs[i] * unit, [("go", go)], over=0.8)
        parts.append(Part(d, "river", i, (left, min(pose[1], far), runs[i] * unit, go)))
        # the outer lane is always on the left of the picture
        starts = split(gate, (keep, lane) if down else (lane, keep))
        out, on = (starts[1], starts[0]) if down else (starts[0], starts[1])
        wall = y + h if down else y
        parts.append(Part(flow(out, lane, [("edge", "y", wall)])[0], "gone", i, (left, min(far, wall), lane, abs(wall - far))))
        side = "left" if down else "right"
        around, pose = flow(back(on, 0.8), keep, [("go", 0.8), (side, bend, 90 if last else 180)])
        parts.append(Part(around, "river", n))
        left += runs[i] * unit + turn
    d, end = flow(pose, runs[-1] * unit, [("edge", "x", x + w)])
    parts.append(Part(d, "river", n))
    return unit, parts, end


def join(values: Sequence[float], box: Sequence[float], bend: float = 24.0, gaps: Sequence[float] | None = None) -> tuple[float, list[Part]]:
    """Streams from the left turn down one after another and lie side by side: together they are as wide as the total."""
    x, y, w, h = box
    if not 2 <= len(values) <= 6 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in values):
        raise StreamError("要 2–6 股大于 0 的水汇在一起")
    space = list(gaps) if gaps is not None else [2 * bend] * (len(values) - 1)
    unit = min((h - sum(space) - bend - h * 0.12) / sum(values), w * 0.55 / sum(values))
    if unit <= 0:
        raise StreamError("地方太小，几股水挤不下；放大 box")
    parts, top, right = [], y, x + w
    for i, value in enumerate(values):
        width = value * unit
        reach = right - width - bend - x
        # the earlier streams are to the right of this one, so a hair of overlap hides the seam
        d, _ = flow((x, top, 0.0), width, [("go", reach), ("right", bend, 90), ("edge", "y", y + h)])
        parts.append(Part(d, "river", i, (x, top, reach, width)))
        right -= width
        top += width + (space[i] if i < len(space) else 0)
    return unit, parts


def pair(rivers: Sequence[tuple[float, float]], box: Sequence[float], bend: float = 40.0) -> tuple[float, list[Part]]:
    """Two rivers at one scale, (in, rest) each: the lost part turns to the outside, the rest falls on along the middle."""
    x, y, w, h = box
    if len(rivers) != 2:
        raise StreamError("对照只画两条河")
    for total, rest in rivers:
        check(total, [total - rest], rest)
        if rest <= 0:
            raise StreamError("两条河都要有剩下的")
    most = max(t for t, _ in rivers)
    unit = min((w * 0.72 - 2 * bend) / sum(t for t, _ in rivers), (h * 0.7 - bend) / max(t - r for t, r in rivers))
    head = h * 0.24
    parts = []
    for i, (total, rest) in enumerate(rivers):
        wide, keep = total * unit, rest * unit
        start = x + bend + (most * unit - wide) if i == 0 else x + w - bend - most * unit
        river, gate = flow((start + wide, y, 90.0), wide, [("go", head)], over=0.8)
        parts.append(Part(river, "river", i, (start, y, wide, head)))
        lanes = split(gate, (keep, wide - keep) if i == 0 else (wide - keep, keep))
        on, out = lanes if i == 0 else lanes[::-1]
        parts.append(Part(flow(back(on, 0.8), keep, [("edge", "y", y + h)])[0], "river", i, (start + (wide - keep if i == 0 else 0), y + head, keep, h - head)))
        d, _ = flow(out, wide - keep, [("right" if i == 0 else "left", bend, 90), ("edge", "x", x if i == 0 else x + w)])
        parts.append(Part(d, "gone", i, (x if i == 0 else start + keep, y + head, start + wide - keep - x if i == 0 else x + w - start - keep, wide - keep)))
    return unit, parts


# ---------------------------------------------------------------- measuring a finished page

_TOKEN = re.compile(r"([MLHVAZhvlm])|(-?\d*\.?\d+)")
_COUNT = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "h": 1, "v": 1, "l": 2, "m": 2, "Z": 0}


def outline(d: str, step: float = 1.0) -> list[list[Point]]:
    """The corners of a path, with arcs (circles only) cut every ``step`` degrees."""
    tokens = [a or b for a, b in _TOKEN.findall(d)]
    shapes: list[list[Point]] = []
    here: Point = (0.0, 0.0)
    i, command = 0, ""
    while i < len(tokens):
        if tokens[i] in _COUNT:
            command, i = tokens[i], i + 1
            if command == "Z":
                here = shapes[-1][0]
                continue
        v = [float(t) for t in tokens[i:i + _COUNT[command]]]
        i += _COUNT[command]
        if command in "Mm":
            here = (v[0], v[1]) if command == "M" else (here[0] + v[0], here[1] + v[1])
            shapes.append([here])
            command = "L" if command == "M" else "l"
            continue
        start = here
        here = {"L": lambda: (v[0], v[1]), "l": lambda: (here[0] + v[0], here[1] + v[1]), "H": lambda: (v[0], here[1]), "V": lambda: (here[0], v[0]),
                "h": lambda: (here[0] + v[0], here[1]), "v": lambda: (here[0], here[1] + v[0]), "A": lambda: (v[5], v[6])}[command]()
        if command == "A":
            r, big, sweep = v[0], v[3], v[4]
            chord = math.dist(start, here)
            off = math.sqrt(max(0.0, r * r - chord * chord / 4)) * (1 if big == sweep else -1)
            mx, my = (start[0] + here[0]) / 2, (start[1] + here[1]) / 2
            cx, cy = mx + off * (here[1] - start[1]) / chord, my - off * (here[0] - start[0]) / chord
            a, b = math.atan2(start[1] - cy, start[0] - cx), math.atan2(here[1] - cy, here[0] - cx)
            turn = (b - a) % (2 * math.pi) if sweep else -((a - b) % (2 * math.pi))
            pieces = max(1, round(abs(math.degrees(turn)) / step))
            shapes[-1] += [(cx + r * math.cos(a + turn * k / pieces), cy + r * math.sin(a + turn * k / pieces)) for k in range(1, pieces)]
        shapes[-1].append(here)
    return shapes


def crossings(d: str, a: Point, b: Point) -> list[tuple[float, float]]:
    """The stretches of the line from ``a`` to ``b`` that lie in the shape, as shares of the line."""
    spans = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    for shape in outline(d):
        cuts = []
        for p, q in zip(shape, shape[1:] + shape[:1]):
            sp, sq = ((c[0] - a[0]) * dy - (c[1] - a[1]) * dx for c in (p, q))
            if (sp > 0) != (sq > 0):
                k = sp / (sp - sq)
                hx, hy = p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k
                cuts.append(((hx - a[0]) * dx + (hy - a[1]) * dy) / (dx * dx + dy * dy))
        cuts.sort()
        spans += [(max(0.0, s), min(1.0, e)) for s, e in zip(cuts[::2], cuts[1::2]) if e > 0 and s < 1]
    return sorted(spans)


def measure(svg: str, a: Point, b: Point) -> dict[str, float]:
    """Visible width of every colour along a line; what is drawn later covers what is under it."""
    layers = [(e.get("fill") or "", crossings(e.get("d") or "", a, b)) for e in ET.fromstring(svg).iter() if e.tag.endswith("path")]
    marks = sorted({0.0, 1.0, *(v for _, spans in layers for span in spans for v in span)})
    out: dict[str, float] = {}
    for s, e in zip(marks, marks[1:]):
        middle = (s + e) / 2
        top = next((fill for fill, spans in reversed(layers) if any(p <= middle <= q for p, q in spans)), None)
        if top:
            out[top] = out.get(top, 0.0) + (e - s) * math.dist(a, b)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="量一页里的河在某条线上有多宽")
    parser.add_argument("command", choices=["measure"])
    parser.add_argument("page", type=Path)
    parser.add_argument("line", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    args = parser.parse_args(argv)
    x0, y0, x1, y1 = args.line
    if not args.page.is_file() or (x0, y0) == (x1, y1):
        print("没有这一页，或者两点重合", file=sys.stderr)
        return 2
    for fill, width in measure(args.page.read_text(encoding="utf-8"), (x0, y0), (x1, y1)).items():
        print(f"{fill} {width:.2f}px")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
