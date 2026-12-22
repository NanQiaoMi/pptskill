#!/usr/bin/env python3
"""PR R: put transparent assets on a finished page at computed positions.

Usage (after the page SVG is drawn, without the assets):
    asset_kit.py place <deck> [--slides 02,05] [--recipe <slide>=<recipe>] [--json]

The script measures the page's text, pictures and charts, tests the asset's real outline
(not its rectangle) against them, and writes one decoration group per asset. Running it
again replaces its own groups, so it is safe after every text change.

Recipes:
  hero-object    the page's main object, as large as the free space allows
  corner-bleed   a quarter runs off the canvas corner farthest from the text
  title-backing  large and faint behind the title
  beside-number  next to the biggest number, matched to its height
  overlap        sits on the corner of a photo or panel, to add depth
  carry          an asset of an earlier page returns, small, at the edge
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import asset_plan  # noqa: E402
import deck_lint as dl  # noqa: E402
import page_visuals as pv  # noqa: E402
from slide_selector import resolve_slide_ids  # noqa: E402

RECIPES = ("hero-object", "corner-bleed", "title-backing", "beside-number", "overlap", "carry")
DEFAULT_RECIPE = "corner-bleed"
VISIBLE_ALPHA = 32
MASK_CELLS = 96
STEP = 12
MARGIN = 48.0
CONTENT_X, CONTENT_Y = 80.0, 64.0  # the flagship styles' content margins
TEXT_GAP, SHAPE_GAP = 24.0, 16.0
BLEED = 0.25
BACKING_OPACITY = {"dark": 0.30, "light": 0.22}
# Only this flagship style allows one soft light behind its main object (style DNA §3).
GLOW_STYLES = frozenset({"cn-launch-stage"})

# Lint thresholds, for a 1280px wide canvas.
MIN_VISIBLE_EDGE = 90.0
MIN_CONTRAST = 1.35

Box = tuple[float, float, float, float]  # left, top, right, bottom


class PlacementError(ValueError):
    """The recipe does not fit this page; the message says what to change."""


# ------------------------------------------------------------------ the asset


class Asset:
    """A cutout PNG with a coarse map of where it is really visible."""

    def __init__(self, path: Path) -> None:
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
        self.path = path
        self.width, self.height = rgba.size
        alpha = np.asarray(rgba)[..., 3] >= VISIBLE_ALPHA
        if not alpha.any():
            raise PlacementError(f"{path.name} 没有可见内容")
        ys, xs = np.nonzero(alpha)
        # Visible part as fractions of the PNG.
        self.visible: Box = (
            xs.min() / self.width, ys.min() / self.height,
            (xs.max() + 1) / self.width, (ys.max() + 1) / self.height,
        )
        cells = np.zeros((MASK_CELLS, MASK_CELLS), dtype=np.int64)
        np.add.at(cells, (ys * MASK_CELLS // self.height, xs * MASK_CELLS // self.width), 1)
        # Summed-area table: "is anything visible in this rectangle" in constant time.
        self._sums = np.pad((cells > 0).cumsum(0).cumsum(1), ((1, 0), (1, 0)))

    @property
    def visible_ratio(self) -> float:
        left, top, right, bottom = self.visible
        return (right - left) * self.width / ((bottom - top) * self.height)

    def frame(self, x: float, y: float, height: float) -> Box:
        """PNG frame whose *visible* part starts at (x, y) and is `height` tall."""
        left, top, _, bottom = self.visible
        full_h = height / (bottom - top)
        full_w = full_h * self.width / self.height
        return (x - left * full_w, y - top * full_h, x + (1 - left) * full_w, y + (1 - top) * full_h)

    def visible_box(self, frame: Box) -> Box:
        w, h = frame[2] - frame[0], frame[3] - frame[1]
        left, top, right, bottom = self.visible
        return (frame[0] + left * w, frame[1] + top * h, frame[0] + right * w, frame[1] + bottom * h)

    def touches(self, frame: Box, box: Box, gap: float = 0.0) -> bool:
        """Does any visible part of the asset come within `gap` of the box?"""
        w, h = frame[2] - frame[0], frame[3] - frame[1]
        x1 = max(0, int(np.floor((box[0] - gap - frame[0]) / w * MASK_CELLS)))
        y1 = max(0, int(np.floor((box[1] - gap - frame[1]) / h * MASK_CELLS)))
        x2 = min(MASK_CELLS, int(np.ceil((box[2] + gap - frame[0]) / w * MASK_CELLS)))
        y2 = min(MASK_CELLS, int(np.ceil((box[3] + gap - frame[1]) / h * MASK_CELLS)))
        if x1 >= x2 or y1 >= y2:
            return False
        s = self._sums
        return bool(s[y2, x2] - s[y1, x2] - s[y2, x1] + s[y1, x1])


def contrast_with(path: Path, background: str) -> float:
    """How far the asset's clearest tenth stands out from a flat background (WCAG ratio)."""
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        rgba.thumbnail((160, 160))
    pixels = np.asarray(rgba, dtype=float).reshape(-1, 4) / 255
    pixels = pixels[pixels[:, 3] >= VISIBLE_ALPHA / 255]
    if not len(pixels):
        return 1.0
    back = np.array([int(background.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]) / 255

    def luminance(rgb: np.ndarray) -> np.ndarray:
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        return linear @ np.array([0.2126, 0.7152, 0.0722])

    mixed = luminance(pixels[:, :3] * pixels[:, 3:] + back * (1 - pixels[:, 3:]))
    base = luminance(back[None, :])[0]
    ratio = (np.maximum(mixed, base) + 0.05) / (np.minimum(mixed, base) + 0.05)
    return float(np.percentile(ratio, 90))


# ------------------------------------------------------------------ the page


@dataclass
class Page:
    width: float
    height: float
    lines: list[pv.TextLine]
    texts: list[Box]
    shapes: list[Box]
    panels: list[tuple[Box, str]]  # pictures and filled panels an asset may overlap, with their root group id
    has_glow: bool
    header_bottom: float = 0.0
    footer_top: float | None = None

    @property
    def obstacles(self) -> list[tuple[Box, float]]:
        return [(b, TEXT_GAP) for b in self.texts] + [(b, SHAPE_GAP) for b in self.shapes]

    def text_center(self) -> tuple[float, float]:
        if not self.texts:
            return self.width / 2, self.height / 2
        weights = [max(1.0, (b[2] - b[0]) * (b[3] - b[1])) for b in self.texts]
        total = sum(weights)
        return (
            sum((b[0] + b[2]) / 2 * w for b, w in zip(self.texts, weights)) / total,
            sum((b[1] + b[3]) / 2 * w for b, w in zip(self.texts, weights)) / total,
        )


def read_page(svg: str) -> Page:
    root = ET.fromstring(svg)
    width, height = dl._canvas_size(root)
    lines = pv.text_lines(root)
    measured = {line.block for line in lines}
    texts = [(l.left, l.top, l.right, l.bottom) for l in lines]
    for box in dl._walk(root):  # footers and labels that text_lines leaves out still must stay readable
        if dl._local_name(box.element.tag) == "text" and not box.hidden and id(box.element) not in measured:
            if dl._element_text(box.element) and dl._effective_fill_opacity(box) >= 0.15:
                texts.append(dl._estimate_text_bbox(box))
    shapes, panels = [], []
    for child in root:
        wrapper = ET.Element("svg", root.attrib)
        wrapper.append(child)
        for shape in pv.shapes(wrapper):
            box = (shape.left, shape.top, shape.right, shape.bottom)
            if shape.width >= 0.85 * width and shape.height >= 0.85 * height:
                continue  # a full-canvas photo is a background here
            if shape.decorative and shape.kind != "image":
                continue
            shapes.append(box)
            large = shape.width * shape.height >= 0.08 * width * height
            if large and shape.kind in ("image", "rect") and shape.filled and not shape.in_chart and child.get("id"):
                panels.append((box, str(child.get("id"))))
    glow = any(dl._local_name(e.tag) == "radialGradient" for e in root.iter())
    header_bottom, footer_top = 0.0, height
    for child in root:
        role, bounds = child.get("data-pptx-role"), (child.get("data-pptx-bounds") or "").split()
        if role in ("header", "footer") and len(bounds) == 4:
            top, bottom = float(bounds[1]), float(bounds[1]) + float(bounds[3])
            if role == "header" and bottom < height / 2:
                header_bottom = max(header_bottom, bottom)
            elif role == "footer" and top > height / 2:
                footer_top = min(footer_top, top)
    return Page(width, height, lines, texts, shapes, panels, glow, header_bottom, footer_top)


# ------------------------------------------------------------------ recipes


@dataclass
class Placement:
    recipe: str
    frame: Box
    opacity: float = 1.0
    after: str | None = None  # root group id the asset must sit in front of
    glow: bool = False
    notes: list[str] = field(default_factory=list)


def _free(asset: Asset, frame: Box, page: Page, skip: Box | None = None) -> bool:
    return not any(box != skip and asset.touches(frame, box, gap) for box, gap in page.obstacles)


def _distance(a: Box, b: Box) -> float:
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return (dx * dx + dy * dy) ** 0.5


def _spots(asset: Asset, page: Page, height: float, margin: float) -> Iterator[Box]:
    """Frames of a given visible height that stay inside the margin and touch nothing."""
    width = height * asset.visible_ratio
    for y in np.arange(margin, page.height - margin - height + 0.1, STEP):
        for x in np.arange(margin, page.width - margin - width + 0.1, STEP):
            frame = asset.frame(float(x), float(y), height)
            if _free(asset, frame, page):
                yield frame


def hero_object(asset: Asset, page: Page) -> Placement:
    unit = page.height / 720
    top_height = min(580 * unit, page.width * 0.48 / asset.visible_ratio)
    numbers = [line.bottom - line.top for line in page.lines if re.search(r"\d", line.text) and line.size >= 110 * unit]
    if numbers:  # a giant number stays the protagonist
        top_height = max(260 * unit, min(top_height, 3.2 * max(numbers)))
    for height in np.arange(top_height, 219 * unit, -20 * unit):
        if next(_spots(asset, page, float(height), MARGIN), None) is None:
            continue
        # Slightly smaller than the largest fit, so it does not look wedged in.
        height = max(220 * unit, float(height) * 0.94)
        text_y = page.text_center()[1]

        def quality(frame: Box) -> float:
            seen = asset.visible_box(frame)
            edges = min(seen[0], seen[1], page.width - seen[2], page.height - seen[3])
            near = min([_distance(seen, box) for box, _ in page.obstacles] or [edges])
            # Centre it in the empty space between the text and the canvas edge.
            left = [b[2] for b, _ in page.obstacles if b[2] <= seen[0] and b[1] < seen[3] and b[3] > seen[1]]
            right = [b[0] for b, _ in page.obstacles if b[0] >= seen[2] and b[1] < seen[3] and b[3] > seen[1]]
            uneven = abs((seen[0] - max(left, default=0.0)) - (min(right, default=page.width) - seen[2]))
            return min(edges, near) - 0.3 * uneven - 0.2 * abs((seen[1] + seen[3]) / 2 - text_y)

        best = max(_spots(asset, page, height, MARGIN), key=quality)
        return Placement("hero-object", best)
    raise PlacementError("页面没有放得下主角物件的空位：给文字对侧留出至少三分之一画布")


def corner_bleed(asset: Asset, page: Page) -> Placement:
    unit, ratio = page.height / 720, asset.visible_ratio
    tx, ty = page.text_center()
    corners = sorted(
        ((x, y) for x in (0.0, page.width) for y in (0.0, page.height)),
        key=lambda c: -((c[0] - tx) ** 2 + (c[1] - ty) ** 2),
    )
    for short in np.arange(300 * unit, 159 * unit, -20 * unit):
        height = float(short if ratio >= 1 else short / ratio)
        width = height * ratio
        for cx, cy in corners:
            x = -BLEED * width if cx == 0 else page.width - (1 - BLEED) * width
            y = -BLEED * height if cy == 0 else page.height - (1 - BLEED) * height
            frame = asset.frame(x, y, height)
            if _free(asset, frame, page):
                return Placement("corner-bleed", frame)
    raise PlacementError("四个角都被文字或图形占用，放不下角落点缀")


def title_backing(asset: Asset, page: Page, *, dark: bool) -> Placement:
    if not page.lines:
        raise PlacementError("页面没有标题文字可以衬底")
    title = max(page.lines, key=lambda line: (line.size, -line.top))
    unit = page.width / 1280
    width = min(760 * unit, max(520 * unit, (title.right - title.left) * 1.15))
    height = min(width / asset.visible_ratio, page.height * 0.8)
    width = height * asset.visible_ratio
    cx, cy = (title.left + title.right) / 2, (title.top + title.bottom) / 2
    x = min(max(cx - width / 2, 0.0), page.width - width)
    y = min(max(cy - height / 2, 0.0), page.height - height)
    frame = asset.frame(x, y, height)
    if any(asset.touches(frame, box) for box in page.shapes):
        raise PlacementError("标题附近有图片或图表，衬底会和它们叠在一起")
    return Placement("title-backing", frame, opacity=BACKING_OPACITY["dark" if dark else "light"])


def beside_number(asset: Asset, page: Page) -> Placement:
    numbers = [line for line in page.lines if re.search(r"\d", line.text) and line.size >= 72 * page.height / 720]
    if not numbers:
        raise PlacementError("页面没有 72px 以上的大数字可以陪衬")
    number = max(numbers, key=lambda line: line.size)
    ink = number.bottom - number.top
    gap = max(TEXT_GAP + 8, 0.25 * number.size)
    for scale in (1.5, 1.25, 1.0, 0.85):
        height = max(ink * scale, 100.0 * page.height / 720)
        width = height * asset.visible_ratio
        y = (number.top + number.bottom - height) / 2
        for x in (number.right + gap, number.left - gap - width):
            seen = (x, y, x + width, y + height)
            inside = seen[0] >= MARGIN and seen[2] <= page.width - MARGIN and seen[1] >= 24 and seen[3] <= page.height - 24
            frame = asset.frame(x, y, height)
            if inside and _free(asset, frame, page):
                return Placement("beside-number", frame)
    raise PlacementError("大数字两侧没有空位")


def overlap(asset: Asset, page: Page) -> Placement:
    if not page.panels:
        raise PlacementError("页面没有可以叠压的照片或色块")
    panel, owner = max(page.panels, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))
    ratio, unit = asset.visible_ratio, page.height / 720
    tx, ty = page.text_center()
    corners = sorted(
        ((x, y) for x in (panel[0], panel[2]) for y in (panel[1], panel[3])),
        key=lambda c: -((c[0] - tx) ** 2 + (c[1] - ty) ** 2),
    )
    for height in np.arange(0.55 * (panel[3] - panel[1]), 139 * unit, -16 * unit):
        height = float(height)
        width = height * ratio
        for cx, cy in corners:
            # 60% inside the panel in each direction: clearly on it, clearly beyond it.
            x = cx - (0.4 if cx == panel[0] else 0.6) * width
            y = cy - (0.4 if cy == panel[1] else 0.6) * height
            if min(x, y) < 16 or x + width > page.width - 16 or y + height > page.height - 16:
                continue
            frame = asset.frame(x, y, height)
            if _free(asset, frame, page, skip=panel):
                return Placement("overlap", frame, after=owner)
    raise PlacementError("照片或色块的四角都靠近画布边缘或文字，叠不下素材")


def carry(asset: Asset, page: Page, *, earlier_height: float) -> Placement:
    unit = page.height / 720
    largest = min(240 * unit, max(120 * unit, 0.42 * earlier_height))
    # Top right first: it stays out of the reading path.
    homes = [(page.width, 0.0), (page.width, page.height), (0.0, page.height), (0.0, 0.0)]
    for height in np.arange(largest, 95 * unit, -12 * unit):
        for hx, hy in homes:
            width = float(height) * asset.visible_ratio
            x = CONTENT_X if hx == 0 else page.width - CONTENT_X - width
            # A running header or footer takes the outermost strip: sit just inside it.
            top = max(CONTENT_Y, page.header_bottom + TEXT_GAP)
            low = page.height if page.footer_top is None else page.footer_top
            bottom = min(page.height - CONTENT_Y, low - TEXT_GAP)
            y = top if hy == 0 else bottom - float(height)
            frame = asset.frame(x, y, float(height))
            if _free(asset, frame, page):
                return Placement("carry", frame)
    raise PlacementError("四角都被占用，延续的素材没有位置")


# ------------------------------------------------------------------ writing the SVG


def _root_groups(svg: str) -> list[tuple[int, int, str]]:
    """(start, end, opening tag) of the direct root <g> elements."""
    out, depth, start, opening = [], 0, 0, ""
    for tag in re.finditer(r"<!--.*?-->|<g\b[^>]*?(/?)>|</g\s*>", svg, re.S):
        text = tag.group(0)
        if text.startswith("<!--"):
            continue
        if text.startswith("</"):
            depth -= 1
            if depth == 0:
                out.append((start, tag.end(), opening))
        elif tag.group(1):
            if depth == 0:
                out.append((tag.start(), tag.end(), text))
        else:
            if depth == 0:
                start, opening = tag.start(), text
            depth += 1
    return out


def _attr(tag: str, name: str) -> str:
    found = re.search(rf'\s{re.escape(name)}\s*=\s*(["\'])(.*?)\1', tag)
    return found.group(2) if found else ""


def remove_group(svg: str, group_id: str) -> str:
    if not group_id.endswith("-glow"):
        svg = remove_group(svg, f"{group_id}-glow")
    for start, end, opening in _root_groups(svg):
        if _attr(opening, "id") == group_id:
            head = svg[:start].rstrip(" \t")
            svg = head + svg[end:].removeprefix("\n")
            break
    glow = rf'[ \t]*<radialGradient id="{re.escape(group_id)}(?:-glow|-light)".*?</radialGradient>\n?'
    svg = re.sub(glow, "", svg, flags=re.S)
    return re.sub(r"[ \t]*<defs>\s*</defs>\n?", "", svg)


def _n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def write_group(svg: str, group_id: str, href: str, placement: Placement, *, accent: str, canvas: tuple[float, float]) -> str:
    """Insert the decoration group: behind the content, or right in front of the panel it overlaps."""
    x1, y1, x2, y2 = placement.frame
    def group(name: str, content: str, box: Box) -> str:
        left, top = max(0.0, box[0]), max(0.0, box[1])
        right, bottom = min(canvas[0], box[2]), min(canvas[1], box[3])
        return (
            f'<g id="{name}" data-pptx-role="decoration" data-pptx-bounds="'
            f'{_n(left)} {_n(top)} {_n(right - left)} {_n(bottom - top)}">\n    {content}\n  </g>'
        )

    glow = ""
    if placement.glow:
        cx, cy, r = (x1 + x2) / 2, (y1 + y2) / 2, 0.62 * max(x2 - x1, y2 - y1)
        gradient = (
            f'<radialGradient id="{group_id}-light" cx="50%" cy="50%" r="50%">'
            f'<stop offset="0%" stop-color="{accent}" stop-opacity="0.18"/>'
            f'<stop offset="100%" stop-color="{accent}" stop-opacity="0"/></radialGradient>'
        )
        if re.search(r"<defs\s*>", svg):
            svg = re.sub(r"(<defs\s*>)", lambda m: f"{m.group(1)}\n    {gradient}", svg, count=1)
        else:
            svg = re.sub(r"(<svg\b[^>]*>)", lambda m: f"{m.group(1)}\n  <defs>\n    {gradient}\n  </defs>", svg, count=1)
        # Its own group: the light stays still while the object enters or morphs.
        circle = f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(r)}" fill="url(#{group_id}-light)"/>'
        glow = group(f"{group_id}-glow", circle, (cx - r, cy - r, cx + r, cy + r)) + "\n  "
    opacity = f' opacity="{_n(placement.opacity)}"' if placement.opacity < 1 else ""
    image = (
        f'<image href="{href}" x="{_n(x1)}" y="{_n(y1)}" width="{_n(x2 - x1)}" height="{_n(y2 - y1)}" '
        f'preserveAspectRatio="xMidYMid meet"{opacity}/>'
    )
    block = glow + group(group_id, image, placement.frame)
    groups = _root_groups(svg)
    if placement.after:
        for _, end, opening in groups:
            if _attr(opening, "id") == placement.after:
                return f"{svg[:end]}\n  {block}{svg[end:]}"
    for start, _, opening in groups:
        if _attr(opening, "data-pptx-role") not in ("background", "decoration"):
            return f"{svg[:start]}{block}\n  {svg[start:]}"
    closing = svg.rindex("</svg")
    return f"{svg[:closing]}  {block}\n{svg[closing:]}"


# ------------------------------------------------------------------ whole deck


def group_id_for(image: dict[str, Any]) -> str:
    """A reused asset keeps the id of its first appearance, so the two can be paired later."""
    return f"asset-{image.get('reuse_of') or image.get('id')}"


def placed_frame(svg: str, filename: str) -> Box | None:
    for box in dl._walk(ET.fromstring(svg)):
        element = box.element
        href = element.get("href") or element.get(dl._XLINK_HREF) or ""
        if dl._local_name(element.tag) != "image" or Path(href).name != filename:
            continue
        x, y, w, h = (dl._number(element.get(k), 0.0) or 0.0 for k in ("x", "y", "width", "height"))
        return (box.tx + box.sx * x, box.ty + box.sy * y, box.tx + box.sx * (x + w), box.ty + box.sy * (y + h))
    return None


def place_on_page(
    svg: str, image: dict[str, Any], path: Path, recipe: str, style: dict[str, Any], *, earlier: Box | None = None
) -> tuple[str, Placement]:
    """Return the page with the asset placed by the recipe."""
    group_id = group_id_for(image)
    svg = remove_group(svg, group_id)
    asset, page = Asset(path), read_page(svg)
    palette = style.get("palette") or {}
    background = str(palette.get("bg") or "#FFFFFF")
    dark = dl.wcag_contrast_ratio("#FFFFFF", background) > 4.5
    if recipe == "hero-object":
        placement = hero_object(asset, page)
    elif recipe == "corner-bleed":
        placement = corner_bleed(asset, page)
    elif recipe == "title-backing":
        placement = title_backing(asset, page, dark=dark)
    elif recipe == "beside-number":
        placement = beside_number(asset, page)
    elif recipe == "overlap":
        placement = overlap(asset, page)
    elif recipe == "carry":
        if earlier is None:
            raise PlacementError("carry 要先在前面的页放好同一件素材（images[].reuse_of）")
        seen = asset.visible_box(earlier)
        placement = carry(asset, page, earlier_height=seen[3] - seen[1])
    else:
        raise PlacementError(f"不认识的配方 {recipe!r}，可用：{', '.join(RECIPES)}")
    placement.glow = recipe == "hero-object" and str(style.get("preset")) in GLOW_STYLES and not page.has_glow
    svg = write_group(
        svg, group_id, f"../images/{path.name}", placement,
        accent=str(palette.get("accent") or "#FFFFFF"), canvas=(page.width, page.height),
    )
    return svg, placement


def recipe_for(slide: dict[str, Any], image: dict[str, Any]) -> str:
    if image.get("placement"):
        return str(image["placement"])
    if image.get("reuse_of"):
        return "carry"
    return asset_plan.CUTOUT_PLACEMENT.get(str(slide.get("archetype")), ("", "", DEFAULT_RECIPE))[2]


def place_deck(deck_dir: Path | str, *, slides: str | None = None, recipes: dict[str, str] | None = None) -> dict[str, Any]:
    """Place every cutout slot of the storyboard that has a file and a drawn page."""
    deck = Path(deck_dir).resolve()
    board, style = asset_plan._load(deck / "storyboard.json"), asset_plan._load(deck / "style.json")
    all_slides = [s for s in board.get("slides") or [] if isinstance(s, dict)]
    if not all_slides:
        raise ValueError(f"No readable storyboard.json with slides in {deck}")
    ids = [str(s["id"]) for s in all_slides]
    wanted = set(resolve_slide_ids(ids, slides)) if slides else set(ids)
    overrides = {resolve_slide_ids(ids, key)[0]: value for key, value in (recipes or {}).items()}
    placed: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    first_frames: dict[str, Box] = {}
    for slide in all_slides:
        slide_id = str(slide["id"])
        page_path = deck / "svg_output" / f"{slide_id}.svg"
        for image in slide.get("images") or []:
            if image.get("kind") != "cutout":
                continue
            path, name = asset_plan.image_file(deck, image), str(image.get("reuse_of") or image["id"])
            if slide_id in wanted:
                recipe = overrides.get(slide_id) or recipe_for(slide, image)
                try:
                    if not path.is_file():
                        raise PlacementError("图片还没生成或选定")
                    if not page_path.is_file():
                        raise PlacementError("这一页的 SVG 还没画")
                    svg = page_path.read_text(encoding="utf-8")
                    notes: list[str] = []
                    try:
                        svg, spot = place_on_page(svg, image, path, recipe, style, earlier=first_frames.get(name))
                    except PlacementError as exc:
                        if recipe not in ("hero-object", "beside-number"):
                            raise
                        notes.append(f"{recipe} 放不下（{exc}），改用 corner-bleed")
                        svg, spot = place_on_page(svg, image, path, "corner-bleed", style)
                    page_path.write_text(svg, encoding="utf-8")
                    x1, y1, x2, y2 = spot.frame
                    placed.append({
                        "slide_id": slide_id, "image_id": image["id"], "group_id": group_id_for(image),
                        "recipe": spot.recipe, "opacity": spot.opacity, "notes": notes,
                        "x": round(float(x1), 1), "y": round(float(y1), 1),
                        "width": round(float(x2 - x1), 1), "height": round(float(y2 - y1), 1),
                    })
                except PlacementError as exc:
                    errors.append({"slide_id": slide_id, "image_id": str(image["id"]), "problem": str(exc)})
            if name not in first_frames and page_path.is_file():
                frame = placed_frame(page_path.read_text(encoding="utf-8"), path.name)
                if frame:
                    first_frames[name] = frame
    return {"ok": not errors, "placed": placed, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    place = sub.add_parser("place", help="Place the storyboard's transparent assets on the drawn pages")
    place.add_argument("deck_dir")
    place.add_argument("--slides", default=None, help="Only these slides, e.g. 02,05")
    place.add_argument("--recipe", action="append", default=[], metavar="SLIDE=RECIPE", help="Try another recipe once")
    place.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        recipes = {}
        for item in args.recipe:
            slide, eq, name = item.partition("=")
            if not eq or name not in RECIPES:
                raise ValueError(f"--recipe expects SLIDE=RECIPE with one of {', '.join(RECIPES)}; got {item!r}")
            recipes[slide] = name
        result = place_deck(args.deck_dir, slides=args.slides, recipes=recipes)
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for item in result["placed"]:
            print(f"{item['slide_id']} | {item['image_id']} | {item['recipe']} | "
                  f"{item['width']:g}x{item['height']:g} @ {item['x']:g},{item['y']:g}")
            for note in item["notes"]:
                print(f"  注意：{note}")
        for item in result["errors"]:
            print(f"ERROR {item['slide_id']} | {item['image_id']}: {item['problem']}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
