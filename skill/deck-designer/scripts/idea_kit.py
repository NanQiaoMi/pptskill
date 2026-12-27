#!/usr/bin/env python3
"""Pictures that say what a page means, not only what it counts (M13 PR U).

    idea_kit.py render data.json --style style.json --into svg_output/06_x.svg
    idea_kit.py specimens --out DIR                    # sample pages per flagship style

Data JSON (``id`` is ``idea-diagram`` or ends in ``-diagram``; ``box`` is [x, y, width, height])::

    {"recipe": "field", "box": [...], "pulls": [{"x": 0.6, "value": -31, "focus": true}]}
    {"recipe": "crowd", "box": [...], "count": 1200, "origin": true}
    {"recipe": "crowd", "box": [...], "count": 412, "marked": 38}
    {"recipe": "edge",  "box": [...], "gap": [0.3, 0.6]}
    {"recipe": "unfinished", "box": [...], "char": "心", "missing": "right"}
    {"recipe": "linework", "box": [...], "image": "images/hand.jpg", "rows": 60}

field       parallel lines pulled down (or lifted) at one to five places, to one shared scale
crowd       one mark per person or thing, always the exact number
edge        lines that run flat, stop for a moment, then drop
unfinished  a character with one stroke missing (vector outline: not editable as text)
linework    a photograph redrawn as lines that swell where it is dark

See references/visual-ideas.md for which meaning each one can carry.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import chart_kit  # noqa: E402
import style_registry  # noqa: E402
from chart_kit import FLAGSHIPS, _n  # noqa: E402

W, H = 1280.0, 720.0
MAX_MARKS = 3000


class IdeaError(ValueError):
    """The picture cannot be drawn truthfully or legibly; the message says what to change."""


@dataclass
class Canvas:
    raw: dict[str, Any]
    box: tuple[float, float, float, float]  # x, y, width, height
    theme: chart_kit.Theme
    root: Path  # where relative image paths start
    parts: list[str] = field(default_factory=list)
    # (name, box, parts) of root groups besides the first: text can stand between them, and they enter one by one
    pieces: list[tuple[str, tuple[float, float, float, float], list[str]]] = field(default_factory=list)
    frame: tuple[float, float, float, float] | None = None  # the first group's own box, when smaller than `box`

    def line(self, d: str, stroke: str, width: float) -> None:
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{_n(width)}" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def area(self, d: str, fill: str) -> None:
        self.parts.append(f'<path d="{d}" fill="{fill}"/>')


def _number(raw: dict[str, Any], key: str, default: float | None = None) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise IdeaError(f"`{key}` 要是一个数字")
    return float(value)


def _smooth(points: list[tuple[float, float]]) -> str:
    """Catmull-Rom through the points, as cubic Beziers."""
    d = f"M {_n(points[0][0])} {_n(points[0][1])}"
    for i in range(len(points) - 1):
        a, b, c, e = points[max(0, i - 1)], points[i], points[i + 1], points[min(len(points) - 1, i + 2)]
        d += (
            f" C {_n(b[0] + (c[0] - a[0]) / 6)} {_n(b[1] + (c[1] - a[1]) / 6)}"
            f" {_n(c[0] - (e[0] - b[0]) / 6)} {_n(c[1] - (e[1] - b[1]) / 6)} {_n(c[0])} {_n(c[1])}"
        )
    return d


# ---------------------------------------------------------------- recipes


def draw_field(c: Canvas) -> None:
    pulls = c.raw.get("pulls") or []
    if not 1 <= len(pulls) <= 5:
        raise IdeaError("field 要 1–5 个 pulls")
    values = [_number(p, "value") for p in pulls]
    spots = [_number(p, "x") for p in pulls]
    if not all(0.05 <= s <= 0.95 for s in spots):
        raise IdeaError("pulls 的 x 要在 0.05–0.95 之间")
    if any(b - a < 0.15 for a, b in zip(sorted(spots), sorted(spots)[1:])):
        raise IdeaError("两个 pulls 的 x 至少相隔 0.15，否则起伏会混在一起")
    largest = max(map(abs, values))
    if not largest:
        raise IdeaError("所有 value 都是 0，没有起伏可画")
    x, y, w, h = c.box
    near = min((b - a for a, b in zip(sorted(spots), sorted(spots)[1:])), default=0.3)
    spread_x = min(0.42 * near, 0.14) * w
    lines = int(c.raw.get("lines") or max(14, round(h / 17)))
    if not 8 <= lines <= 60:
        raise IdeaError("lines 要在 8–60 之间")
    columns = [i / 96 for i in range(97)]

    def drop(u: float, row: float) -> float:
        """Row (0-1) after the pulls. A reach of 1.3 spreads keeps neighbouring lines from ever crossing."""
        lift = sum(v / largest * math.exp(-(((u - s) * w / spread_x) ** 2)) for v, s in zip(values, spots))
        return row - 0.52 * lift * math.exp(-(((row - 0.5) / 0.4) ** 2) / 2)

    rows = [[drop(u, i / (lines - 1)) for u in columns] for i in range(lines)]
    top, low = min(map(min, rows)), max(map(max, rows))  # one vertical scale for every line
    drawn = [_smooth([(x + u * w, y + h * (v - top) / (low - top)) for u, v in zip(columns, row)]) for row in rows]
    middle = lines // 2 if any(p.get("focus") for p in pulls) else -1
    c.line(" ".join(d for i, d in enumerate(drawn) if i != middle), c.theme.context_line, 1.5)
    if middle >= 0:
        c.line(drawn[middle], c.theme.accent, 4)


def draw_crowd(c: Canvas) -> None:
    count, marked = c.raw.get("count"), c.raw.get("marked") or 0
    if not isinstance(count, int) or isinstance(count, bool) or not 20 <= count <= MAX_MARKS:
        raise IdeaError(f"crowd 的 count 要是 20–{MAX_MARKS} 的整数；一个点就是一个，不能用比例代替")
    if not isinstance(marked, int) or not 0 <= marked < count:
        raise IdeaError("marked 要是比 count 小的整数")
    x, y, w, h = c.box
    origin = bool(c.raw.get("origin"))
    if origin:
        x, w = x + 0.2 * w, 0.8 * w
    columns = max(1, math.ceil(math.sqrt(count * w / h)))
    while True:  # the widest pitch that fits
        rows = math.ceil(count / columns)
        pitch = min(w / columns, h / rows)
        if rows * pitch <= h + 0.01 and columns * pitch <= w + 0.01:
            break
        columns += 1
    r = 0.33 * pitch
    if r < 1.8:
        raise IdeaError(f"{count} 个点在这个 box 里太小，看不清；请加大 box")
    y += (h - rows * pitch) / 2

    def dots(first: int, last: int) -> str:
        out = []
        for i in range(first, last):
            cx, cy = x + (i % columns + 0.5) * pitch, y + (i // columns + 0.5) * pitch
            out.append(f"M {_n(cx - r)} {_n(cy)} a {_n(r)} {_n(r)} 0 1 0 {_n(2 * r)} 0 a {_n(r)} {_n(r)} 0 1 0 {_n(-2 * r)} 0 Z")
        return " ".join(out)

    c.area(dots(0, count - marked), c.theme.context if marked else c.theme.context_line if origin else c.theme.text)
    if marked:
        c.area(dots(count - marked, count), c.theme.accent)
    if origin:
        ox, oy, big = c.box[0] + 0.05 * c.box[2], c.box[1] + c.box[3] / 2, max(9.0, 1.6 * r)
        ends = [y + rows * pitch * (k + 0.5) / 15 for k in range(15)]
        bend = (x - ox) * 0.55
        c.line(" ".join(f"M {_n(ox + big)} {_n(oy)} C {_n(ox + bend)} {_n(oy)} {_n(x - bend)} {_n(e)} {_n(x - 10)} {_n(e)}" for e in ends),
               c.theme.accent, 1.5)
        c.parts.append(f'<circle cx="{_n(ox)}" cy="{_n(oy)}" r="{_n(big)}" fill="{c.theme.accent}"/>')


def draw_edge(c: Canvas) -> None:
    gap = c.raw.get("gap") or [0.3, 0.6]
    if not isinstance(gap, list) or len(gap) != 2 or not 0.1 <= gap[0] < gap[1] <= 0.75 or gap[1] - gap[0] < 0.1:
        raise IdeaError("gap 要是 [开始, 结束]，在 0.1–0.75 之间，至少宽 0.1")
    x, y, w, h = c.box
    lines = int(c.raw.get("lines") or 16)
    band = _number(c.raw, "band", 0.45) * h
    pitch = band / (lines - 1)
    stop, go = x + gap[0] * w, x + gap[1] * w
    inner = min(0.1 * w, h - band)  # radius of the lowest line
    if go + 24 + inner + band > x + w:
        raise IdeaError("停顿之后没有地方落下；请把 gap 提前或加宽 box")
    before, after = [], []
    for i in range(lines):
        row, radius = y + i * pitch, inner + (lines - 1 - i) * pitch
        k = 0.4477 * radius
        turn = x + w - (lines - 1) * pitch - inner
        before.append(f"M {_n(x)} {_n(row)} L {_n(stop)} {_n(row)}")
        after.append(
            f"M {_n(go)} {_n(row)} L {_n(turn)} {_n(row)} C {_n(turn + radius - k)} {_n(row)} {_n(turn + radius)} "
            f"{_n(row + k)} {_n(turn + radius)} {_n(row + radius)} L {_n(turn + radius)} {_n(y + h)}"
        )
    c.line(" ".join(before), c.theme.text, 2)
    c.frame = (x, y - 2, stop - x + 2, band + 4)
    first, c.parts = c.parts, []
    c.line(" ".join(after), c.theme.context_line, 2)
    c.pieces.append(("p1", (go - 2, y - 2, x + w - go + 4, h + 4), c.parts))
    c.parts = first


_CORNERS = {"top-left": (0, 1), "top-right": (1, 1), "bottom-left": (0, 0), "bottom-right": (1, 0),
            "top": (0.5, 1), "bottom": (0.5, 0), "left": (0, 0.5), "right": (1, 0.5)}


def _font_file(serif: bool) -> Path:
    import fonts  # noqa: PLC0415 - heavy

    wanted = ("NotoSerifSC", "SourceHanSerifSC") if serif else ("NotoSansSC", "SourceHanSansSC")
    folder = fonts.default_fonts_dir()
    for weight in ("Bold", "SemiBold"):
        for name in wanted:
            found = sorted(folder.rglob(f"{name}-{weight}.ttf"))
            if found:
                return found[0]
    raise IdeaError("缺少开源字体，先运行 scripts/fetch_fonts.py")


def _flatten(ops: list[Any]) -> list[tuple[float, float]]:
    from fontTools.pens.basePen import decomposeQuadraticSegment  # noqa: PLC0415

    points: list[tuple[float, float]] = []
    for name, args in ops:
        if name in ("moveTo", "lineTo"):
            points.append(args[0])
        elif name == "qCurveTo" and args[-1] is not None:
            for control, end in decomposeQuadraticSegment(args):
                x, y = points[-1]
                points += [((1 - t) ** 2 * x + 2 * t * (1 - t) * control[0] + t * t * end[0],
                            (1 - t) ** 2 * y + 2 * t * (1 - t) * control[1] + t * t * end[1]) for t in (0.25, 0.5, 0.75, 1)]
        elif name == "curveTo":
            points += args
    return points


def _mask(outline: list[tuple[float, float]]) -> Any:
    from PIL import Image, ImageDraw  # noqa: PLC0415

    mask = Image.new("1", (320, 320))
    ImageDraw.Draw(mask).polygon([(px / 5 + 40, py / 5 + 80) for px, py in outline], fill=1)
    return mask.convert("L")


def glyph_pieces(font_path: Path, char: str) -> tuple[list[tuple[str, tuple[float, float, float, float]]], int]:
    """The separate inked parts of a character: (SVG path in font units with y up, bounds)."""
    from fontTools.pens.boundsPen import BoundsPen  # noqa: PLC0415
    from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: PLC0415
    from fontTools.pens.svgPathPen import SVGPathPen  # noqa: PLC0415
    from fontTools.ttLib import TTFont  # noqa: PLC0415
    from PIL import ImageChops  # noqa: PLC0415

    font = TTFont(str(font_path))
    name = font.getBestCmap().get(ord(char))
    if not name:
        raise IdeaError(f"字体里没有「{char}」")
    glyphs = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(pen)
    contours: list[list[Any]] = [[]]
    for op in pen.value:
        contours[-1].append(op)
        if op[0] in ("closePath", "endPath"):
            contours.append([])
    outers, holes = [], []
    for ops in filter(None, contours):
        path, bounds = SVGPathPen(glyphs), BoundsPen(glyphs)
        for name_, args in ops:
            getattr(path, name_)(*args)
            getattr(bounds, name_)(*args)
        outline = _flatten(ops)
        turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        # TrueType outlines run clockwise, their holes the other way.
        (outers if turn < 0 else holes).append((path.getCommands(), bounds.bounds, outline))
    # Overlapping strokes are one part; so are a stroke and the holes in it.
    masks = [_mask(outline) for _d, _b, outline in outers]
    groups: list[list[int]] = []
    for i, mask in enumerate(masks):
        touching = [g for g in groups if any(ImageChops.multiply(mask, masks[j]).getbbox() for j in g)]
        groups = [g for g in groups if g not in touching] + [[i, *(j for g in touching for j in g)]]
    pieces = []
    for g in groups:
        boxes = [outers[j][1] for j in g]
        inside = [d for d, _b, outline in holes if any(ImageChops.multiply(_mask(outline), masks[j]).getbbox() for j in g)]
        pieces.append((" ".join([outers[j][0] for j in sorted(g)] + inside),
                       (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))))
    return pieces, int(font["head"].unitsPerEm)


def draw_unfinished(c: Canvas) -> None:
    char, where = str(c.raw.get("char") or ""), str(c.raw.get("missing") or "")
    if len(char) != 1:
        raise IdeaError("unfinished 的 char 要是一个字")
    if where not in _CORNERS:
        raise IdeaError("missing 要是缺的那一笔的方位：" + "、".join(_CORNERS))
    pieces, em = glyph_pieces(_font_file(c.theme.number_serif), char)
    if len(pieces) < 2:
        raise IdeaError(f"「{char}」的笔画连在一起，拿不掉一笔；换一个有独立点画的字，例如 心、永、寸、快")
    left, low = min(b[0] for _, b in pieces), min(b[1] for _, b in pieces)
    right, high = max(b[2] for _, b in pieces), max(b[3] for _, b in pieces)
    fx, fy = _CORNERS[where]
    target = (left + fx * (right - left), low + fy * (high - low))
    gone = min(pieces, key=lambda p: math.dist(target, ((p[1][0] + p[1][2]) / 2, (p[1][1] + p[1][3]) / 2)))
    area = lambda b: (b[2] - b[0]) * (b[3] - b[1])  # noqa: E731
    if area(gone[1]) > 0.35 * (right - left) * (high - low):
        raise IdeaError(f"「{char}」{where} 的那一部分太大，拿掉就认不出了")
    x, y, w, h = c.box
    scale = min(w / (right - left), h / (high - low))
    ox, oy = x + (w - scale * (right - left)) / 2 - scale * left, y + (h + scale * (high - low)) / 2 + scale * low
    for piece in pieces:
        if piece is not gone:
            c.area(_place(piece[0], scale, ox, oy), c.theme.text)
    b = gone[1]
    cx, top, bottom = ox + scale * (b[0] + b[2]) / 2, oy - scale * b[3], oy - scale * b[1]
    c.parts.append(f'<rect x="{_n(cx - 0.008 * em * scale)}" y="{_n(top)}" width="{_n(0.016 * em * scale)}" '
                   f'height="{_n(bottom - top)}" fill="{c.theme.accent}"/>')


def _place(d: str, scale: float, ox: float, oy: float) -> str:
    """Font units (y up) to page units, keeping every command absolute."""
    out, x, y = [], 0.0, 0.0
    for op, rest in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        nums = [float(v) for v in re.findall(r"-?\d*\.?\d+", rest)]
        if op == "Z":
            out.append("Z")
            continue
        if op == "H":
            nums, op = [nums[-1], y], "L"
        elif op == "V":
            nums, op = [x, nums[-1]], "L"
        x, y = nums[-2:]
        out.append(op + " " + " ".join(_n(ox + v * scale if i % 2 == 0 else oy - v * scale) for i, v in enumerate(nums)))
    return " ".join(out)


def draw_linework(c: Canvas) -> None:
    from PIL import Image, ImageFilter, ImageOps  # noqa: PLC0415

    name = str(c.raw.get("image") or "")
    path = (c.root / name).resolve()
    if not name or not path.is_file():
        raise IdeaError(f"找不到图片 {name!r}")
    x, y, w, h = c.box
    rows = int(c.raw.get("rows") or 56)
    if not 24 <= rows <= 110:
        raise IdeaError("rows 要在 24–110 之间")
    columns = min(220, round(w / 5))
    with Image.open(path) as source:
        rgba = ImageOps.exif_transpose(source).convert("RGBA")
    flat = Image.new("RGBA", rgba.size, "white")
    flat.alpha_composite(rgba)
    grey = ImageOps.fit(flat.convert("L"), (round(w), round(h)), Image.Resampling.LANCZOS)  # crop, never stretch
    grey = grey.resize((columns, rows), Image.Resampling.LANCZOS)
    grey = ImageOps.autocontrast(grey.filter(ImageFilter.GaussianBlur(0.4)), cutoff=2)
    pixels, dark = grey.load(), chart_kit._luminance(c.theme.bg) < 0.2
    pitch, d = h / rows, []
    for row in range(rows):
        middle, run = y + (row + 0.5) * pitch, []
        for column in range(columns + 1):
            tone = pixels[column, row] / 255 if column < columns else -1.0
            ink = tone if dark else 1 - tone
            if column < columns and ink > 0.1:
                run.append((x + (column + 0.5) * w / columns, (0.05 + 0.4 * ink) * pitch))
                continue
            if len(run) > 2:
                edge = [(px, middle - half) for px, half in run] + [(px, middle + half) for px, half in reversed(run)]
                d.append("M " + " L ".join(f"{_n(px)} {_n(py)}" for px, py in edge) + " Z")
            run = []
    if not d:
        raise IdeaError("这张图几乎是一片空白，画不出线")
    c.area(" ".join(d), c.theme.accent if c.raw.get("accent") else c.theme.text)


RECIPES: dict[str, Callable[[Canvas], None]] = {
    "field": draw_field, "crowd": draw_crowd, "edge": draw_edge, "unfinished": draw_unfinished, "linework": draw_linework,
}


# ---------------------------------------------------------------- render


def render(raw: dict[str, Any], style: dict[str, Any], *, root: Path | None = None) -> str:
    recipe = str(raw.get("recipe") or "")
    if recipe not in RECIPES:
        raise IdeaError(f"unknown recipe {recipe!r}; use one of {', '.join(RECIPES)}")
    idea_id = str(raw.get("id") or "idea-diagram")
    if not re.fullmatch(r"[a-z][a-z0-9-]*-diagram", idea_id):
        raise IdeaError(f"id {idea_id!r} must end in `-diagram`")
    box = raw.get("box")
    if not isinstance(box, list) or len(box) != 4:
        raise IdeaError("box 要是 [x, y, 宽, 高]")
    x, y, w, h = (_number({"box": v}, "box") for v in box)
    if x < 0 or y < 0 or x + w > W or y + h > H or w < 160 or h < 120:
        raise IdeaError("box 要在 1280×720 的页面内，至少 160×120")
    canvas = Canvas(raw, (x, y, w, h), chart_kit.build_theme(style), root or Path.cwd())
    RECIPES[recipe](canvas)
    groups = [(idea_id, canvas.frame or canvas.box, canvas.parts)]
    groups += [(f"{idea_id}-{name}", piece_box, parts) for name, piece_box, parts in canvas.pieces]
    svg = "\n  ".join(
        f'<g id="{name}" data-pptx-bounds="{" ".join(_n(v) for v in frame)}">\n    ' + "\n    ".join(parts) + "\n  </g>"
        for name, frame, parts in groups
    )
    return chart_kit.legible(svg, style)


# ---------------------------------------------------------------- specimens

SPECIMENS: dict[str, tuple[str, dict[str, Any]]] = {
    "field": ("一处塌下去，整张网都跟着变形", {"pulls": [{"x": 0.62, "value": -1, "focus": True}]}),
    "crowd": ("按下发送，1,200 个人会收到", {"count": 1200, "origin": True}),
    "crowd-marked": ("412 家店里，要改的是这 38 家", {"count": 412, "marked": 38}),
    "edge": ("回不了头之前，先停一下", {"gap": [0.28, 0.5]}),
    "unfinished": ("还差最后一笔", {"char": "心", "missing": "right"}),
}


def specimen_page(name: str, style: dict[str, Any]) -> str:
    headline, data = SPECIMENS[name]
    margin = float(style["grid"]["margin_x"])
    box = [margin, 184, 1280 - 2 * margin, 408]
    group = render({"box": box, "recipe": name.split("-")[0], **data}, style)
    return chart_kit.sample_page(headline, group, style, "虚构内容，仅用于展示画法")


def write_specimens(out: Path) -> list[Path]:
    written = []
    for preset in FLAGSHIPS:
        style = style_registry.read_preset(preset)
        folder = out / preset
        (folder / "svg_output").mkdir(parents=True, exist_ok=True)
        (folder / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for number, name in enumerate(SPECIMENS, 1):
            path = folder / "svg_output" / f"{number:02d}_{name.replace('-', '_')}.svg"
            path.write_text(specimen_page(name, style), encoding="utf-8")
            written.append(path)
    return written


# ---------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    ren = commands.add_parser("render", help="Render one picture as an SVG group")
    ren.add_argument("data", type=Path)
    ren.add_argument("--style", type=Path, required=True)
    ren.add_argument("--into", type=Path, help="Slide SVG: replace the group with the same id, or add it before the footer")
    spe = commands.add_parser("specimens", help="Write sample pages for each flagship style")
    spe.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            raw = json.loads(args.data.read_text(encoding="utf-8"))
            group = render(raw, json.loads(args.style.read_text(encoding="utf-8")), root=args.style.resolve().parent)
            if args.into:
                page = args.into.read_text(encoding="utf-8")
                args.into.write_text(chart_kit.insert_group(page, group, str(raw.get("id") or "idea-diagram")), encoding="utf-8")
                print(f"Picture written into {args.into}")
            else:
                print(group)
        else:
            print(f"{len(write_specimens(args.out))} specimen pages written to {args.out}")
    except (ValueError, OSError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
