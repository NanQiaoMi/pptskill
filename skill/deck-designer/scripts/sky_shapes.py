"""Star-chart geometry: stars, constellations, a graduated dial, a galaxy that counts, moons that measure, star trails.

Pure geometry, no pictures. A star is a filled shape, a dial or a set of links is one path to stroke.

    burst(922, 150, 34)                                   # one star, engraved: four long rays, four short ones
    joined([(716, 318), (922, 150)], [(0, 1)], [12, 34])  # the lines between them, stopping short of every star
    galaxy([1, 1, 2, 3, 5, 8], (92, 180, 1124, 400))      # one place for one thing, month after month
    moon(640, 360, 200, 0.71)                             # the lit part covers exactly 71% of the disc

Check a finished page: ``sky_shapes.py count page.svg`` counts the stars of every ``…-diagram`` group.
"""

from __future__ import annotations

import math
import random
import re
import sys
from pathlib import Path
from typing import Callable, Sequence
from xml.etree import ElementTree as ET

from engrave_shapes import curve, ring, swell

Point = tuple[float, float]
Box = tuple[float, float, float, float]  # x, y, width, height
MAX_STARS = 400


class SkyError(ValueError):
    """The sky cannot be drawn as asked; the message says why."""


# ---------------------------------------------------------------- stars


def star(x: float, y: float, r: float, rays: int = 4, waist: float = 0.2, turn: float = 0.0) -> str:
    """Rays with hollow sides, as cut on old charts."""
    return ring([(x + (r if i % 2 == 0 else r * waist) * math.sin(turn + math.pi * i / rays),
                  y - (r if i % 2 == 0 else r * waist) * math.cos(turn + math.pi * i / rays)) for i in range(2 * rays)])


def burst(x: float, y: float, r: float) -> str:
    """The star that counts: always two parts, so a page can be counted again."""
    return star(x, y, r) + star(x, y, r * 0.62, turn=math.pi / 4)


def circle(cx: float, cy: float, r: float, pieces: int = 16) -> str:
    return curve(lambda t: (cx + r * math.cos(t), cy + r * math.sin(t)), 0, 2 * math.pi, pieces) + "Z"


def dust(count: int, seed: int = 11, box: Box = (0, 0, 1280, 720), clear: Callable[[float, float], bool] | None = None) -> tuple[str, str]:
    """Tiny points that only make it night: (the dim ones, the bright ones). They carry no number."""
    q, dim, bright = random.Random(seed), "", ""
    for _ in range(count):
        x, y = q.uniform(box[0] + 6, box[0] + box[2] - 6), q.uniform(box[1] + 6, box[1] + box[3] - 6)
        r, shines = q.choice((0.8, 1, 1.3, 1.8)), q.random() < 0.35
        if clear and clear(x, y):
            continue
        if shines:
            bright += circle(x, y, r, 4)
        else:
            dim += circle(x, y, r, 4)
    return dim, bright


def joined(points: Sequence[Point], links: Sequence[tuple[int, int]], gaps: Sequence[float]) -> str:
    """The lines of a constellation; each stops ``gaps`` short of its star so the star stays whole."""
    out = ""
    for a, b in links:
        p, q = points[a], points[b]
        far = math.dist(p, q)
        if far < gaps[a] + gaps[b] + 8:
            raise SkyError(f"第 {a + 1} 颗和第 {b + 1} 颗星太近，中间放不下连线")
        ux, uy = (q[0] - p[0]) / far, (q[1] - p[1]) / far
        out += f"M{p[0] + ux * gaps[a]:.1f} {p[1] + uy * gaps[a]:.1f}L{q[0] - ux * gaps[b]:.1f} {q[1] - uy * gaps[b]:.1f}"
    return out


# ---------------------------------------------------------------- the chart behind


def on_dial(cx: float, cy: float, r: float, degrees: float) -> Point:
    """Clockwise from twelve."""
    a = math.radians(degrees)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def dial(cx: float, cy: float, r: float, steps: int = 360, middle: int = 5, long: int = 30, size: float = 20) -> str:
    """Graduation marks standing outwards on a circle."""
    out = ""
    for i in range(steps):
        reach = size if i % long == 0 else size * 0.65 if i % middle == 0 else size * 0.35
        (x, y), (u, v) = on_dial(cx, cy, r, 360 * i / steps), on_dial(cx, cy, r + reach, 360 * i / steps)
        out += f"M{x:.1f} {y:.1f}L{u:.1f} {v:.1f}"
    return out


def wheel(cx: float, cy: float, radii: Sequence[float], spokes: int = 12) -> str:
    """The faint grid of the chart: circles, and spokes from the first circle to the last."""
    out = "".join(circle(cx, cy, r) for r in radii)
    for i in range(spokes):
        (x, y), (u, v) = on_dial(cx, cy, radii[0], 360 * i / spokes), on_dial(cx, cy, radii[-1], 360 * i / spokes)
        out += f"M{x:.1f} {y:.1f}L{u:.1f} {v:.1f}"
    return out


# ---------------------------------------------------------------- one star is one


def _middle(u: float, box: Box, rise: float) -> float:
    return box[1] + box[3] * (0.5 + rise / 2) - box[3] * rise * u ** 1.2 + box[3] * 0.075 * math.sin(u * 6.2)


def galaxy(counts: Sequence[int], box: Box, seed: int = 4, room: float = 30, rise: float = 0.42) -> list[Point]:
    """One place for one thing. Every period owns an equal strip; the band climbs and spreads to the right."""
    if not 2 <= len(counts) <= 24 or any(isinstance(c, bool) or not isinstance(c, int) or c < 0 for c in counts):
        raise SkyError("星河要 2–24 段，每段是不小于 0 的整数")
    if not 1 <= sum(counts) <= MAX_STARS:
        raise SkyError(f"一共 {sum(counts)} 颗，星河最多 {MAX_STARS} 颗；换成一颗代表几个")
    q, wide, points = random.Random(seed), box[2] / len(counts), []
    for i, count in enumerate(counts):
        got, tries = 0, 0
        while got < count:
            tries += 1
            if tries > 60000:
                raise SkyError(f"第 {i + 1} 段的 {count} 颗星放不下；放大 box，或换成一颗代表几个")
            x = box[0] + wide * (i + q.uniform(0.1, 0.9))
            u = (x - box[0]) / box[2]
            spread, middle = box[3] * (0.05 + 0.26 * u) * (1 + tries / 20000), _middle(u, box, rise)
            y = middle + q.gauss(0, 1) * spread * 0.62
            space = room * max(0.55, 1 - tries / 12000)
            if abs(y - middle) > spread * 1.35 or not box[1] + 12 <= y <= box[1] + box[3] - 12 or any(math.dist((x, y), p) < space for p in points):
                continue
            points.append((x, y))
            got += 1
    return points


def haze(box: Box, count: int = 900, seed: int = 9, rise: float = 0.42) -> tuple[str, str]:
    """The fine dust the galaxy lies in: (dim, bright). It carries no number."""
    q, dim, bright = random.Random(seed), "", ""
    for _ in range(count):
        u = q.random() ** 0.6
        x, y = box[0] + box[2] * u, _middle(u, box, rise) + q.gauss(0, 1) * box[3] * (0.035 + 0.23 * u)
        if box[1] + 2 < y < box[1] + box[3] - 2:
            if q.random() < 0.3:
                bright += circle(x, y, q.choice((0.8, 1.1)), 4)
            else:
                dim += circle(x, y, q.choice((0.8, 1.1, 1.5)), 4)
    return dim, bright


# ---------------------------------------------------------------- moons


def moon(cx: float, cy: float, r: float, share: float) -> str:
    """The lit part of a waxing moon. Its area is exactly ``share`` of the disc: half a disc, plus or minus half an ellipse."""
    if not 0 < share <= 1:
        raise SkyError("月亮亮着的部分要大于 0、不超过 1")
    if share == 1:
        return circle(cx, cy, r)
    bulge = r * (2 * share - 1)
    limb = curve(lambda t: (cx + r * math.sin(t), cy - r * math.cos(t)), 0, math.pi, 8)
    inner = curve(lambda t: (cx - bulge * math.sin(t), cy + r * math.cos(t)), 0, math.pi, 8)
    return limb + inner[inner.index("C"):] + "Z"


def moon_marks(cx: float, cy: float, r: float, share: float, seed: int = 3) -> str:
    """Engraved shade along the edge of the night, in the colour of the night; keep it off small moons."""
    q, bulge, out, y = random.Random(seed), r * (2 * share - 1), "", -r * 0.93
    if share >= 1:
        return out
    while y < r * 0.93:
        half = math.sqrt(1 - (y / r) ** 2)
        start, limb = cx - bulge * half, cx + r * half
        reach = min((limb - start) * 0.62, r * (0.2 + 0.26 * abs(math.sin(y / r * 5 + 1)) + q.uniform(0, 0.1)))
        if reach > 6:
            out += swell([(start - 1 + reach * k / 5, cy + y + 1.4 * math.sin(k)) for k in range(6)], [1.9, 1.7, 1.3, 0.9, 0.5, 0.15])
        y += max(4.6, r / 40)
    return out


# ---------------------------------------------------------------- the sky moving


def trails(px: float, py: float, seed: int = 21, reach: float = 1050, clear: Box | None = None, tones: int = 6) -> list[str]:
    """Stars left to turn round one point, like a long exposure; ``clear`` keeps the words' room empty. Fill them."""
    q, out, r = random.Random(seed), [""] * tones, 16.0
    while r < reach:
        for _ in range(1 + int(r / 150)):
            a, sweep, bold = q.uniform(0, 2 * math.pi), q.uniform(0.5, 0.62), q.choice((0.5, 0.7, 0.9, 1.3))
            n = max(5, int(r * sweep / 22))
            points = [(px + r * math.cos(a + sweep * i / n), py + r * math.sin(a + sweep * i / n)) for i in range(n + 1)]
            if r * sweep < 26 or all(not (-20 < x < 1300 and -20 < y < 740) for x, y in points):
                continue
            if clear and any(clear[0] < x < clear[0] + clear[2] and clear[1] < y < clear[1] + clear[3] for x, y in points):
                continue
            out[q.randrange(tones)] += swell(points, [0.2 + bold * (i / n) ** 0.8 for i in range(n)] + [0.2])
        r += q.choice((3, 4, 5, 6))
    return out


def meteors(count: int, box: Box, angle: float = 62, seed: int = 5, length: tuple[float, float] = (70, 190), room: float = 26) -> list[str]:
    """One streak for one, falling down to the left; the head is the thick end. Fill them."""
    q, a, lanes, out, tries = random.Random(seed), math.radians(angle), [], [], 0
    dx, dy = -math.cos(a), math.sin(a)
    while len(out) < count:
        tries += 1
        if tries > 60000:
            raise SkyError(f"{count} 道流星放不下；放大 box 或缩短 length")
        long, x, y = q.uniform(*length), q.uniform(box[0], box[0] + box[2]), q.uniform(box[1], box[1] + box[3])
        u, v = x + dx * long, y + dy * long
        if u < box[0] or v > box[1] + box[3]:
            continue
        across, along = x * dy - y * dx, x * dx + y * dy
        if any(abs(across - c) < room and along < e + 14 and s < along + long + 14 for c, s, e in lanes):
            continue
        lanes.append((across, along, along + long))
        out.append(swell([(x + dx * long * k / 6, y + dy * long * k / 6) for k in range(7)], [0.15, 0.4, 0.7, 1.0, 1.3, 1.6, 0.8]))
    return out


# ---------------------------------------------------------------- measuring a page


def _parts(d: str) -> list[list[Point]]:
    found = []
    for part in d.split("M")[1:]:
        numbers = [float(q) for q in re.findall(r"-?\d+\.?\d*", part)]
        found.append(list(zip(numbers[::2], numbers[1::2])))
    return found


def _is_star(points: Sequence[Point]) -> bool:
    return len(points) == 8 and max(math.dist(points[0], points[4]), math.dist(points[2], points[6])) > 3 * math.dist(points[1], points[5])


def count(svg: str) -> dict[str, int]:
    """How many stars (bursts) every diagram group holds."""
    found = {}
    for group in ET.fromstring(svg).iter():
        name = group.get("id") or ""
        if name.endswith("-diagram"):
            stars = sum(_is_star(p) for path in group.iter() if path.tag.endswith("path") for p in _parts(path.get("d") or "") if "C" not in (path.get("d") or ""))
            if stars:
                found[name] = stars // 2
    return found


def area(d: str) -> float:
    """The area of one closed shape made of cubic pieces."""
    numbers = [float(q) for q in re.findall(r"-?\d+\.?\d*", d)]
    points = list(zip(numbers[::2], numbers[1::2]))
    flat, here = [points[0]], points[0]
    for i in range(1, len(points) - 2, 3):
        b, c, e = points[i:i + 3]
        for k in range(1, 13):
            t = k / 12
            flat.append(tuple((1 - t) ** 3 * here[j] + 3 * (1 - t) ** 2 * t * b[j] + 3 * (1 - t) * t * t * c[j] + t ** 3 * e[j] for j in (0, 1)))
        here = e
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(flat, flat[1:] + flat[:1]))) / 2


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] != "count":
        print("用法：sky_shapes.py count <页面.svg>", file=sys.stderr)
        return 2
    found = count(Path(args[1]).read_text("utf-8"))
    for name, stars in found.items():
        print(f"{name}：{stars} 颗星")
    if not found:
        print("这一页没有要数的星")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
