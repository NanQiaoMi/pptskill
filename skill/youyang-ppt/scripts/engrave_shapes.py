"""Fine engraved lines: rosettes, woven bands and things shaded only by how thick a line is.

Pure geometry, no pictures. A rosette or a band is one path to stroke; an engraved thing is an outline to fill with
paper and one path of tapering lines to fill with ink, so everything stays an editable shape in PowerPoint.

    rosette(934, 360, 262, 60, lobes=12, strands=18)       # stroke it, about 0.9 wide
    weave([3, 5, 8, 12], (96, 290, 1120, 260), focus=3)    # one thread per unit: (all the others, the first ones)
    outline, lines = lathe(400, 600, profile([(0, 70), (60, 120), (150, 60)]))

Check a finished weave: ``engrave_shapes.py threads page.svg X`` counts the threads that cross that x.
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from typing import Callable, Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
Box = tuple[float, float, float, float]  # x, y, width, height
Drawing = tuple[str, str]  # outline to fill with paper, lines to fill with ink
_LAMP = (-0.52, 0.62, 0.59)  # one light for the whole deck: upper left, in front
MAX_THREADS = 80


class EngraveError(ValueError):
    """The lines cannot be cut as asked; the message says why."""


def _n(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def ring(points: Sequence[Point]) -> str:
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z"


def curve(at: Callable[[float], Point], start: float, end: float, pieces: int) -> str:
    """A curve given by a function, as few cubic pieces: small in the file and smooth at any size."""
    step, e = (end - start) / pieces, 1e-4
    slope = lambda t: tuple((p - q) / (2 * e) for p, q in zip(at(t + e), at(t - e)))  # noqa: E731
    first = at(start)
    out = [f"M{_n(first[0])} {_n(first[1])}"]
    for i in range(pieces):
        t, u = start + i * step, start + (i + 1) * step
        p, q, dp, dq = at(t), at(u), slope(t), slope(u)
        points = ((p[0] + dp[0] * step / 3, p[1] + dp[1] * step / 3), (q[0] - dq[0] * step / 3, q[1] - dq[1] * step / 3), q)
        out.append("C" + " ".join(f"{_n(x)} {_n(y)}" for x, y in points))
    return "".join(out)


# ---------------------------------------------------------------- patterns to stroke


def rosette(cx: float, cy: float, radius: float, swing: float, lobes: int = 12, strands: int = 18, sharp: float = 0.0) -> str:
    """Threads that go round once while swinging in and out; shifted against each other they weave a lace."""
    if not 3 <= lobes <= 40 or not 1 <= strands <= 24:
        raise EngraveError("团花的起伏 3–40 次，线 1–24 根")
    if swing * (1 + abs(sharp)) >= radius:
        raise EngraveError("团花的起伏要小于半径，不然线会穿过圆心")

    def thread(phase: float) -> Callable[[float], Point]:
        def at(t: float) -> Point:
            r = radius + swing * (math.cos(lobes * t + phase) + sharp * math.cos(2 * (lobes * t + phase)))
            return cx + r * math.cos(t), cy + r * math.sin(t)
        return at

    return "".join(curve(thread(2 * math.pi * k / strands), 0, 2 * math.pi, lobes * 6) + "Z" for k in range(strands))


def band(x0: float, x1: float, y: float, height: float = 9, strands: int = 7, wave: float = 69) -> str:
    """A narrow woven band, for a rule, a table edge or a shelf."""
    if x1 <= x0:
        raise EngraveError("花边要从左到右")
    pieces = max(2, round((x1 - x0) / wave * 4))
    return "".join(curve(lambda x, k=k: (x, y + height * math.sin((x - x0) * 2 * math.pi / wave + k * 2 * math.pi / strands)), x0, x1, pieces) for k in range(strands))


def upright(x: float, y0: float, y1: float, height: float = 9, strands: int = 7, wave: float = 69) -> str:
    """The same band standing up."""
    pieces = max(2, round((y1 - y0) / wave * 4))
    return "".join(curve(lambda y, k=k: (x + height * math.sin((y - y0) * 2 * math.pi / wave + k * 2 * math.pi / strands), y), y0, y1, pieces) for k in range(strands))


def underprint(lines: int = 30, gap: float = 8, middle: float = 360, swing: float = 210, width: float = 1280) -> str:
    """The pale waves behind a page. Stroke them with a gradient of light colours."""
    return "".join(curve(lambda x, k=k: (x, middle + swing * math.sin(x / 250 + k * 0.055) * math.cos(k * 0.09) + (k - lines / 2) * gap), -10, width + 10, 22) for k in range(lines))


def _half(values: Sequence[float], box: Box, x: float) -> float:
    step = box[2] / (len(values) - 1)
    i = max(0, min(len(values) - 2, int((x - box[0]) / step)))
    t = max(0.0, min(1.0, (x - box[0]) / step - i))
    return (values[i] + (values[i + 1] - values[i]) * t * t * (3 - 2 * t)) * box[3] / values[-1] / 2


def weave(values: Sequence[int], box: Box, focus: int = 0) -> tuple[str, str]:
    """A band that threads keep joining: one thread per unit, and its width is the number too.

    Returns (the threads that joined later, the first ``focus`` threads). The last value fills the height of the box."""
    if not 3 <= len(values) <= 24 or any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in values):
        raise EngraveError("织带要 3–24 个整数，每个至少是 1")
    if any(b < a for a, b in zip(values, values[1:])):
        raise EngraveError("织带只画越来越多的数；会减少的改用折线图")
    if values[-1] > MAX_THREADS:
        raise EngraveError(f"最多 {MAX_THREADS} 根线，改成一根线代表几个")
    if not 0 <= focus <= values[0]:
        raise EngraveError("focus 是一开始就有的线，不能多过第一个数")
    x0, width, step, middle = box[0], box[2], box[2] / (len(values) - 1), box[1] + box[3] / 2
    out = ["", ""]
    for k in range(1, values[-1] + 1):
        i = next(j for j, v in enumerate(values) if v >= k)
        start = x0 if i == 0 else x0 + step * (i - 1 + (k - values[i - 1]) / (values[i] - values[i - 1]))
        start = min(start, x0 + width - step * 0.08)
        out[k <= focus] += curve(lambda x, k=k: (x, middle + _half(values, box, x) * math.sin((x - x0) / 58 + k * 2 * math.pi * 0.381966)), start, x0 + width, max(1, round((x0 + width - start) / 26)))
    return out[0], out[1]


def weave_edge(values: Sequence[int], box: Box, index: int) -> tuple[float, float, float]:
    """Where value ``index`` stands: x, top and bottom of the band, for its tick and label."""
    x = box[0] + box[2] * index / (len(values) - 1)
    half = _half(values, box, x)
    return x, box[1] + box[3] / 2 - half, box[1] + box[3] / 2 + half


# ---------------------------------------------------------------- things shaded by lines


def swell(points: Sequence[Point], widths: Sequence[float]) -> str:
    """A line that swells and tapers, as one thin outline; widths are half widths."""
    up, down = [], []
    for i, ((x, y), w) in enumerate(zip(points, widths)):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        up.append((x - dy / length * w, y + dx / length * w))
        down.append((x + dy / length * w, y - dx / length * w))
    return ring(up + down[::-1])


def _ink(nx: float, ny: float, nz: float, bold: float) -> float:
    light = max(0.0, nx * _LAMP[0] + ny * _LAMP[1] + nz * _LAMP[2])
    dark = min(1.0, max(0.0, 1.04 - light * 1.12) + 0.105 * max(0.0, 1 - nz * 1.6))
    return 0.0 if dark < 0.06 else 0.22 + (bold - 0.22) * dark**1.35


def _cut(points: Sequence[Point], widths: Sequence[float]) -> str:
    """The dark stretches of a line, each with pointed ends."""
    out, run = "", []
    for p, w in [*zip(points, widths), ((0.0, 0.0), 0.0)]:
        if w > 0:
            run.append((p, w))
            continue
        if len(run) > 2:
            out += swell([q for q, _ in run], [v * min(1, (j + 0.3) / 2, (len(run) - j - 0.7) / 2) for j, (_, v) in enumerate(run)])
        run = []
    return out


def profile(points: Sequence[Point], steps: int = 14) -> list[Point]:
    """Smooth side of a turned thing through (height, radius) points, from the foot up."""
    out: list[Point] = []
    for i in range(len(points) - 1):
        a, b, c, d = points[max(0, i - 1)], points[i], points[i + 1], points[min(len(points) - 1, i + 2)]
        for j in range(steps):
            t = j / steps
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3) for k in (0, 1)))  # type: ignore[arg-type]
    out.append(points[-1])
    clean = [out[0]]
    for z, r in out[1:]:
        if z > clean[-1][0] + 0.05:
            clean.append((z, max(0.5, r)))
    return clean


def lathe(cx: float, ground: float, side: Sequence[Point], step: float = 4.2, tilt: float = 0.2, bold: float = 2.1) -> Drawing:
    """A turned thing (pot, jar, cup, bell, lamp) seen a little from above; ``side`` is (height, radius) from the foot up."""
    if len(side) < 2 or any(b[0] <= a[0] for a, b in zip(side, side[1:])) or any(r <= 0 for _, r in side):
        raise EngraveError("轮廓要从底往上排，高度一个比一个大，半径大于 0")
    if step < 2 * bold * 0.8:
        raise EngraveError("刻线太密会糊成一片：step 至少是 bold 的 1.6 倍")
    cos, sin, lines, z = math.cos(tilt), math.sin(tilt), "", side[0][0] + step / 2
    while z < side[-1][0]:
        (a, ra), (b, rb) = next(p for p in zip(side, side[1:]) if p[0][0] <= z <= p[1][0])
        r, lean = ra + (rb - ra) * (z - a) / (b - a), (rb - ra) / (b - a)
        count, k = max(10, int(r / 4)), math.hypot(1, lean)
        points, widths = [], []
        for i in range(count + 1):
            t = -math.pi / 2 + math.pi * i / count
            points.append((cx + r * math.sin(t), ground - z * cos + r * math.cos(t) * sin))
            nx, ny, nz = math.sin(t) / k, -lean / k, math.cos(t) / k
            widths.append(_ink(nx, ny * cos + nz * sin, nz * cos - ny * sin, bold) * min(1, 0.35 + 1.3 * math.cos(t)))
        lines += _cut(points, widths)
        z += step
    foot, base = side[0][1], ground - side[0][0] * cos
    bottom = [(cx + foot * math.cos(math.pi * i / 16), base + foot * math.sin(math.pi * i / 16) * sin) for i in range(17)]
    left, right = [(cx - r, ground - z * cos) for z, r in side], [(cx + r, ground - z * cos) for z, r in side]
    return ring(left[::-1] + bottom[::-1] + right), lines


def mouth(cx: float, ground: float, height: float, radius: float, tilt: float = 0.2) -> list[Point]:
    """The open rim of a turned thing, as an ellipse of points."""
    y = ground - height * math.cos(tilt)
    return [(cx + radius * math.cos(math.pi * i / 24), y + radius * math.sin(tilt) * math.sin(math.pi * i / 24)) for i in range(48)]


def tube(path: Sequence[Point], radius: Callable[[float], float], rings: int, bold: float = 1.9) -> Drawing:
    """A bent round thing (spout, handle, cable, pipe) along a cubic curve of four points."""
    if len(path) != 4:
        raise EngraveError("弯管的中心线要 4 个控制点")
    at = lambda t: tuple((1 - t) ** 3 * path[0][k] + 3 * (1 - t) ** 2 * t * path[1][k] + 3 * (1 - t) * t * t * path[2][k] + t**3 * path[3][k] for k in (0, 1))  # noqa: E731
    lines, left, right = "", [], []
    for i in range(rings + 1):
        t = i / rings
        (x, y), a, b = at(t), at(max(0, t - 1e-3)), at(min(1, t + 1e-3))
        length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        tx, ty, r = (b[0] - a[0]) / length, (b[1] - a[1]) / length, radius(t)
        left.append((x - ty * r, y + tx * r))
        right.append((x + ty * r, y - tx * r))
        points, widths = [], []
        for j in range(13):
            u = -1 + j / 6
            front = math.sqrt(max(0.0, 1 - u * u))
            points.append((x - ty * r * u + tx * front * r * 0.22, y + tx * r * u + ty * front * r * 0.22))
            widths.append(max(0.05, _ink(-ty * u, -tx * u, front, bold)) * min(1, 0.3 + 1.4 * front))
        lines += swell(points, widths)
    return ring(left + right[::-1]), lines


def hatch(face: Sequence[Point], count: int, thin: float, thick: float) -> str:
    """Lines across a flat face a-b-c-d, parallel to a-b, getting heavier towards c-d; widths are half widths."""
    if len(face) != 4 or count < 2:
        raise EngraveError("平面要 4 个角，至少 2 根线")
    a, b, c, d = face
    mix = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)  # noqa: E731
    out = ""
    for i in range(count):
        t = (i + 0.5) / count
        p, q, w = mix(a, d, t), mix(b, c, t), thin + (thick - thin) * t
        out += swell([mix(p, q, s) for s in (0.012, 0.3, 0.7, 0.988)], [w * 0.5, w, w, w * 0.5])
    return out


def block(x: float, y: float, width: float, depth: float, height: float, pitch: float = 5.0) -> tuple[str, str]:
    """A box seen from its corner; (x, y) is the front bottom corner. Light top, middle left, dark right."""
    if min(width, depth, height) < pitch * 3:
        raise EngraveError("箱子太小，放不下刻线")
    k, s = math.cos(math.radians(30)), 0.5
    front, left, right = (x, y), (x - width * k, y - width * s), (x + depth * k, y - depth * s)
    up = lambda p: (p[0], p[1] - height)  # noqa: E731
    back = (left[0] + right[0] - x, left[1] + right[1] - y - height)
    rows = round(height / pitch)
    lines = hatch((up(left), up(front), front, left), rows, 0.45, 0.8) + hatch((up(front), up(right), right, front), rows, 1.35, 1.75)
    lines += hatch((back, up(right), up(front), up(left)), max(2, round(width / pitch / 2.4)), 0.25, 0.3)
    edges = "".join(swell([p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), q], [0.8, 0.8, 0.8]) for p, q in (
        (left, front), (front, right), (up(left), up(front)), (up(front), up(right)), (up(left), back), (back, up(right)), (left, up(left)), (front, up(front)), (right, up(right))))
    return ring([left, front, right, up(right), back, up(left)]), lines + edges


def _wave(x: float, u: float) -> tuple[float, float]:
    """Height and phase of the water at depth ``u`` (0 far, 1 near): peaked crests that drift slowly from row to row."""
    phase = x / (30 + 52 * u) + 2.6 * math.sin(u * 5.2) + 0.8 * math.sin(x / 260 + 4 * u)
    crest = 1 - abs(math.sin(phase / 2)) ** 1.25  # sharp on top, round below
    return (2 + 20 * u) * (0.65 + 0.35 * math.sin(x / 170 + 9 * u)) * (0.4 - crest), phase


def waterline(y: float, depth: float, width: float = 1280) -> list[Point]:
    """The top edge of the water at that depth: cover what stands behind it down from here."""
    return [(x, y + _wave(x, depth)[0]) for x in (-10 + (width + 20) * i / 160 for i in range(161))]


def sea(top: float, bottom: float, rows: int = 22, near: tuple[float, float] = (0.0, 1.0), width: float = 1280, bold: float = 2.4) -> str:
    """Water: rows of swelling lines, wider apart and rougher towards the viewer. ``near`` is the depth of the first and last row."""
    if rows < 3 or bottom - top < rows * 4:
        raise EngraveError("水面太窄，放不下这么多排线")
    out = ""
    for r in range(rows):
        t = r / (rows - 1)
        u = near[0] + (near[1] - near[0]) * t
        y, line = top + (bottom - top) * t**1.25, waterline(0, u, width)
        widths = [(0.35 + bold * u**0.7) * (0.14 + 0.86 * (0.5 + 0.5 * math.sin(_wave(x, u)[1] + 0.9)) ** 1.4) for x, _ in line]
        out += swell([(x, y + h) for x, h in line], widths)
    return out


# ---------------------------------------------------------------- measuring a page


def threads(svg: str, x: float) -> int:
    """How many stroked threads of the weave cross ``x``."""
    total = 0
    for group in ET.fromstring(svg).iter():
        if group.get("id") != "weave-diagram":
            continue
        for path in group.iter():
            if not path.tag.endswith("path") or path.get("fill") != "none":
                continue
            for part in (path.get("d") or "").split("M")[1:]:
                numbers = [float(q) for q in re.findall(r"-?\d+\.?\d*", part)]
                total += len(numbers) > 4 and numbers[0] <= x <= numbers[-2]
    return total


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 3 or args[0] != "threads":
        print("用法：engrave_shapes.py threads <页面.svg> X [X …]", file=sys.stderr)
        return 2
    svg = Path(args[1]).read_text("utf-8")
    for x in args[2:]:
        print(f"x={x}：{threads(svg, float(x))} 根线")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
