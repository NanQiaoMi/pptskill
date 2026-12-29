"""Can the page be read by everyone in the room? Pure helpers for deck_lint.py.

* line breaks: Chinese punctuation, split numbers and one-character last lines;
* colour keys: a sentence such as "红的是退回的" needs a second cue when a colour-blind
  viewer cannot tell that colour from its neighbours;
* type size by venue: a meeting room and a hall need larger type than a laptop.

Sources and measurements: docs/m19-design-rules.md.
"""

from __future__ import annotations

import colorsys
import math
import re
from collections.abc import Iterable, Sequence
from xml.etree import ElementTree as ET

# W3C CLREQ (after GB/T 15834): never first on a line / never last on a line.
NOT_FIRST = frozenset("，。、；：？！」』》】）〉”’·%‰℃,.;:?!)")
NOT_LAST = frozenset("（「『《【〈“‘¥$(")
_HAN = re.compile(r"[\u3400-\u9fff]")
_SPLIT_BEFORE = re.compile(r"\d[.,]?$")
_SPLIT_AFTER = re.compile(r"^[\d%‰℃]")


def text_rows(element: ET.Element, size: float) -> list[str]:
    """The lines of one ``<text>``; a ``tspan`` that moves down by most of a line starts a new one."""

    def number(value: str | None) -> float | None:
        match = re.match(r"\s*(-?\d*\.?\d+)", value or "")
        return float(match.group(1)) if match else None

    rows, y = [element.text or ""], number(element.get("y")) or 0.0
    for child in element:
        if child.tag.rsplit("}", 1)[-1] == "tspan":
            own_y, step = number(child.get("y")), number(child.get("dy")) or 0.0
            step = step or (own_y - y if own_y is not None else 0.0)
            if step > 0.6 * size:
                y += step
                rows.append("")
        rows[-1] += "".join(child.itertext()) + (child.tail or "")
    return [re.sub(r"\s+", " ", row) for row in rows]


def line_break_issues(lines: Sequence[str]) -> list[tuple[str, str]]:
    """Return ``(kind, sample)`` for the lines of one text element."""

    rows = [line for line in lines if line.strip()]
    if len(rows) < 2 or max(len(row.strip()) for row in rows) == 1:
        return []  # one line, or a vertical title with one character per line
    issues: list[tuple[str, str]] = []
    for before, after in zip(rows, rows[1:]):
        head, tail = after.strip(), before.strip()
        sample = f"{tail[-8:]} | {head[:8]}"
        if _SPLIT_BEFORE.search(before) and _SPLIT_AFTER.match(after):
            issues.append(("split_number", sample))
        elif head[0] in NOT_FIRST:
            issues.append(("punctuation_first", sample))
        elif tail[-1] in NOT_LAST:
            issues.append(("punctuation_last", sample))
    last = re.sub(r"[^\w]", "", rows[-1])
    if len(last) == 1 and _HAN.match(last) and len(rows[-2].strip()) > 2:
        issues.append(("lonely_character", f"{rows[-2].strip()[-8:]} | {rows[-1].strip()}"))
    return issues


# --- colour keys ---------------------------------------------------------------------------

# "红果是…" and "枯叶是…" name a thing with its own shape, so 果 and 叶 are not listed.
_KEY = re.compile(
    r"([红橙黄绿青蓝紫粉灰])(?:色|的|圈|砖|线|格|块|点|条|片|票)?(?:那[一几]?[格块片条个])?"
    r"(?:是|表示|代表|为(?!了|什)|就是|还没|没)"
)
# A key that also names a pattern, a shape or a place does not rest on colour alone.
_SECOND_CUE = re.compile(
    r"斜纹|条纹|虚线|粗线|细线|描边|带点|网点|裂纹|缺口|缺角|打叉|打勾|圆的|方的|尖的|三角|标了"
    r"|左边|右边|上面|下面|角上|中间|竖着|横着|斜着|最[高低长短大小]"
)
_ALSO_CALLED = {"绿": {"青"}, "青": {"绿", "蓝"}, "蓝": {"青"}, "红": {"粉"}, "橙": {"黄"}, "黄": {"橙"}}
# Machado et al. 2009, full severity.
_DEFICIENCY = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
}


def named_colours(text: str) -> tuple[set[str], set[str]]:
    """Colour names used as a key, and those among them that also carry a second cue.

    ``红色是发错的`` rests on colour alone; ``灰的有裂纹，还没换`` does not.
    """

    named, cued = set(), set()
    for clause in re.split(r"[；;。：:]|，(?=[^，；。]{0,6}[红橙黄绿青蓝紫粉灰])", text):
        found = set(_KEY.findall(clause))
        second = _SECOND_CUE.search(clause)
        named |= found if not second else set()
        cued |= set(re.findall(r"[红橙黄绿青蓝紫粉灰]", clause)) if second else set()
    return named, cued


def colour_name(hex_color: str) -> str | None:
    """The everyday name a reader would give this colour (None: white, black, cream)."""

    r, g, b = _rgb(hex_color)
    hue, light, saturation = colorsys.rgb_to_hls(r, g, b)
    if max(r, g, b) - min(r, g, b) < 0.12:
        return "灰" if 0.25 < light < 0.85 else None
    degrees = hue * 360
    if light > 0.9 or light < 0.12:
        return None
    if degrees >= 320 or degrees < 12:
        return "粉" if light > 0.7 else "红"
    if degrees < 42 and light < 0.5 and saturation < 0.75:
        return "棕"
    for limit, name in ((18, "红"), (42, "橙"), (66, "黄"), (160, "绿"), (195, "青"), (255, "蓝"), (300, "紫"), (320, "粉")):
        if degrees < limit:
            return name
    return "红"


def confusable(first: str, second: str, *, limit: float = 12.0) -> str | None:
    """The kind of colour blindness that merges two clearly different colours, if any."""

    if delta_e(_lab(first), _lab(second)) < 20 or _contrast(first, second) >= 3:
        return None  # alike for everybody, or told apart by brightness
    worst = min((delta_e(_lab(first, kind), _lab(second, kind)), kind) for kind in _DEFICIENCY)
    return worst[1] if worst[0] < limit else None


def colour_key_issues(texts: Iterable[str], areas: dict[str, float]) -> list[tuple[str, str, str, str]]:
    """``(name, colour, neighbour, deficiency)`` for every named colour that disappears.

    ``areas`` maps each colour of the picture to how much of the page it covers. Only the
    largest shade of each colour counts, so highlights and small props stay out of it.
    """

    named, cued = named_colours("；".join(texts))
    main: dict[str, str] = {}
    for colour in sorted(areas, key=lambda c: (-areas[c], c)):
        name = colour_name(colour)
        if name:
            main.setdefault(name, colour)
    issues = []
    for name in sorted(named - cued):
        own = next((n for n in (name, *sorted(_ALSO_CALLED.get(name, ()))) if n in main), None)
        if own is None:
            continue
        for other, neighbour in main.items():
            if other == own or other in cued:
                continue
            kind = confusable(main[own], neighbour)
            if kind:
                issues.append((name, main[own], neighbour, kind))
    return issues


def _rgb(hex_color: str) -> tuple[float, float, float]:
    return tuple(int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def _linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _contrast(first: str, second: str) -> float:
    a, b = (sum(w * _linear(v) for w, v in zip((0.2126, 0.7152, 0.0722), _rgb(c))) for c in (first, second))
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _lab(hex_color: str, deficiency: str | None = None) -> tuple[float, float, float]:
    rgb = [_linear(v) for v in _rgb(hex_color)]
    if deficiency:
        rgb = [min(1.0, max(0.0, sum(m * v for m, v in zip(row, rgb)))) for row in _DEFICIENCY[deficiency]]
    rows = (
        (0.4124 / 0.95047, 0.3576 / 0.95047, 0.1805 / 0.95047),
        (0.2126, 0.7152, 0.0722),
        (0.0193 / 1.08883, 0.1192 / 1.08883, 0.9505 / 1.08883),
    )
    x, y, z = (sum(m * v for m, v in zip(row, rgb)) for row in rows)
    fx, fy, fz = (v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in (x, y, z))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(first: tuple[float, float, float], second: tuple[float, float, float]) -> float:
    """CIEDE2000 distance between two Lab colours."""

    l1, a1, b1 = first
    l2, a2, b2 = second
    mean7 = ((math.hypot(a1, b1) + math.hypot(a2, b2)) / 2) ** 7
    stretch = 1 + 0.5 * (1 - math.sqrt(mean7 / (mean7 + 25**7)))
    a1, a2 = a1 * stretch, a2 * stretch
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1 = math.degrees(math.atan2(b1, a1)) % 360 if c1 else 0.0
    h2 = math.degrees(math.atan2(b2, a2)) % 360 if c2 else 0.0
    turn = h2 - h1 if c1 * c2 else 0.0
    turn += 360 if turn < -180 else -360 if turn > 180 else 0
    if not c1 * c2:
        hue = h1 + h2
    elif abs(h1 - h2) <= 180:
        hue = (h1 + h2) / 2
    else:
        hue = (h1 + h2 + (360 if h1 + h2 < 360 else -360)) / 2
    light, chroma = (l1 + l2) / 2, (c1 + c2) / 2

    def cos(degrees: float) -> float:
        return math.cos(math.radians(degrees))

    t = 1 - 0.17 * cos(hue - 30) + 0.24 * cos(2 * hue) + 0.32 * cos(3 * hue + 6) - 0.2 * cos(4 * hue - 63)
    dl = (l2 - l1) / (1 + 0.015 * (light - 50) ** 2 / math.sqrt(20 + (light - 50) ** 2))
    dc = (c2 - c1) / (1 + 0.045 * chroma)
    dh = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(turn / 2)) / (1 + 0.015 * chroma * t)
    twist = -math.sin(math.radians(60 * math.exp(-(((hue - 275) / 25) ** 2))))
    twist *= 2 * math.sqrt(chroma**7 / (chroma**7 + 25**7))
    return math.sqrt(max(0.0, dl * dl + dc * dc + dh * dh + twist * dc * dh))


# --- type size by venue --------------------------------------------------------------------

# Body text, and labels or sentences the picture cannot be read without. 24 px = 18 pt on a
# 13.33 in slide. "screen" keeps the ordinary floors.
VENUE_FLOORS_PX = {"room": (24.0, 22.0), "hall": (32.0, 28.0)}
_PICTURE_KEY = re.compile(
    r"一[格块片层条笔点根针座个段圈][^；，。]{0,8}(?:是|=|＝|代表)|按[^；，。]{0,8}[画剪切拼]"
    r"|色[^；，。]{0,6}是|[红绿橙黄蓝灰粉紫][的圈砖线格果块点][^；，。]{0,3}是|就是(?:数值|人数|份额|时间)|面积是|长度是|高度是"
)


def explains_picture(text: str) -> bool:
    """``一格是一单`` is the key to the picture, not a source line."""

    return bool(_PICTURE_KEY.search(text))
