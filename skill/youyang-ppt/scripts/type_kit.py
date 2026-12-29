#!/usr/bin/env python3
"""Type-art recipes (M13 PR J): make the words themselves the picture, as editable text.

For quote, claim and chapter pages, when there is nothing to chart or draw.

    type_kit.py render data.json --style style.json --into svg_output/05_x.svg
    type_kit.py specimens --out DIR                    # 7 sample pages per flagship style

Data JSON (``id`` is ``type-art`` or ends in ``-type``)::

    {"recipe": "crop",     "word": "慢",       "text": "好的服务，敢让人慢下来", "note": "…"}
    {"recipe": "contrast", "word": "少即是快",  "focus": "快", "text": "砍掉一半功能后，…"}
    {"recipe": "vertical", "word": "山中一夜雨，树杪百重泉", "text": "…", "note": "…"}
    {"recipe": "glyph",    "word": "“",        "text": "引语原文", "note": "出处"}
    {"recipe": "glyph",    "word": "72%",      "text": "这个数字说明什么"}

``word`` is the picture, ``text`` the sentence it serves, ``note`` a small line. See
references/type-art.md.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import chart_kit  # noqa: E402
import diagram_kit as dk  # noqa: E402
import page_visuals  # noqa: E402
import style_registry  # noqa: E402
from chart_kit import FLAGSHIPS, _n  # noqa: E402
from diagram_kit import DiagramError as TypeArtError  # noqa: E402

W, H = 1280.0, 720.0
CROP = 0.18  # share of the big word the ground hides: still readable
# The engine sizes a text box by line height, not ink, and refuses to export one that leaves the page.
ASCENT, DESCENT = 0.85, 0.35
TOP, BOTTOM = 40.0, 680.0  # where a big mark's text box may stand; `render --into` stops above a footer
# Ink of the marks a page can be built on, in em: left, bottom, right, top (Inter Bold / Source Serif Semibold).
_INK = {
    False: {"“": (0.081, 0.425, 0.500, 0.728), "?": (0.039, -0.009, 0.512, 0.737), "!": (0.083, -0.009, 0.256, 0.728),
            "&": (0.040, -0.011, 0.667, 0.736)},
    True: {"“": (0.032, 0.453, 0.407, 0.737), "?": (0.068, -0.014, 0.369, 0.681), "!": (0.080, -0.014, 0.236, 0.677),
           "&": (0.025, -0.014, 0.685, 0.678)},
}
_CJK_INK = (0.04, -0.08, 0.96, 0.86)
_CJK = re.compile(r"[\u3400-\u9fff]")


@dataclass
class Page:
    sheet: dk.Sheet
    raw: dict[str, Any]
    margin: float
    font: str  # display font
    weight: int
    serif: bool
    centered: bool
    bottom: float = BOTTOM
    frames: list[dk.Box] = field(default_factory=list)  # text boxes as the engine will size them

    @property
    def word(self) -> str:
        return str(self.raw.get("word") or "").strip()

    def big_width(self, text: str, size: float) -> float:
        return page_visuals.text_width(text, size, serif=self.serif, bold=True)

    def engine_width(self, text: str, size: float) -> float:
        """How wide the engine takes this text to be: wider than its glyphs, serifs and marks most of all."""
        return max(self.big_width(text, size) * (1.12 if self.serif else 1.08), 0.7 * size)

    def big(self, x: float, baseline: float, text: str, size: float, fill: str, *, decoration: bool, ink: dk.Box) -> None:
        """The one oversized word, in a root group of its own. `ink` is where it is visible on the page."""
        focus = str(self.raw.get("focus") or "")
        body = chart_kit.escape(text)
        if focus:
            if focus not in text:
                raise TypeArtError(f"focus「{focus}」不在 word 里")
            body = body.replace(focus, f'<tspan fill="{self.sheet.theme.accent}">{focus}</tspan>', 1)
        part = (f'<text x="{_n(x)}" y="{_n(baseline)}" font-family={chart_kit.quoteattr(self.font)} font-size="{_n(size)}" '
                f'font-weight="{self.weight}" fill="{fill}">{body}</text>')
        self.sheet.solid(ink, text)
        self.frames.append((x, baseline - ASCENT * size, x + self.engine_width(text, size), baseline + DESCENT * size))
        if decoration:
            part = f'<g id="{self.sheet.id}-glyph" data-pptx-role="decoration">{part}</g>'
        self.sheet.parts.append(part)

    def fit_mark(self, wanted: float, high: float, low: float) -> tuple[float, float]:
        """(size, baseline) of a mark whose ink is centred as well as its text box allows."""
        size = float(int(min(wanted, (self.bottom - TOP) / (ASCENT + DESCENT))))
        baseline = (TOP + self.bottom) / 2 + size * (high + low) / 2
        return size, min(max(baseline, TOP + ASCENT * size), self.bottom - DESCENT * size)

    def fit(self, text: str, width: float, sizes: tuple[int, ...], max_lines: int) -> tuple[int, list[str]]:
        """Two lines in a smaller size read better than three broken ones."""
        error: TypeArtError | None = None
        for limit in sorted({min(2, max_lines), max_lines}):
            for size in sizes:
                try:
                    return size, self.sheet.wrap(text, size, width, limit, bold=True)
                except TypeArtError as exc:
                    error = exc
        assert error is not None
        raise error

    def statement(self, left: float, right: float, *, sizes: tuple[int, ...] = (56, 50, 44, 40), max_lines: int = 3,
                  top: float | None = None, middle: float | None = None, bottom: float | None = None,
                  centre_with: float | None = None, anchor: str = "start", note: bool = True) -> float:
        """The sentence and its note, placed by its top, middle or bottom; returns its bottom."""
        s, text = self.sheet, str(self.raw.get("text") or "").strip()
        if not text:
            raise TypeArtError("缺少 `text`：大字要配一句完整的话")
        size, lines = self.fit(text, right - left, sizes, max_lines)
        small = s.wrap(str(self.raw.get("note") or "").strip(), dk.NOTE, right - left, 3) if note else []
        height = len(lines) * size * dk.LEADING + (24 + len(small) * dk.NOTE * dk.LEADING if small else 0)
        if centre_with is not None:  # centre this block together with a mark of that height above it
            top = (TOP + self.bottom - centre_with - height) / 2 + centre_with
        if top is None:
            top = middle - height / 2 if middle is not None else (bottom or 0) - height
        x = (left + right) / 2 if anchor == "middle" else left
        weight = self.weight if size >= 40 else 400
        end = s.text(x, top, lines, size, weight=weight, font=self.font if size >= 40 else "", anchor=anchor)
        return s.text(x, end + 24, small, dk.NOTE, fill=s.theme.muted, anchor=anchor) if small else end


# ---------------------------------------------------------------- recipes


def crop(p: Page) -> None:
    """One to four characters that stand behind a solid ground, which cuts off their feet."""
    word, count = p.word, len(p.word)
    if not 1 <= count <= 4 or not all(_CJK.match(c) for c in word):
        raise TypeArtError("crop 的 word 要 1–4 个汉字；数字用 glyph，长一点的词用 contrast")
    t, m, s = p.sheet.theme, p.margin, p.sheet
    _left, low, _right, high = _CJK_INK
    beside = count <= 2  # the sentence goes beside a short word, above a long one
    size = float(int(min((W - m - 8) / p.engine_width(word, 1.0), 470.0 if beside else 330.0)))
    baseline = H - DESCENT * size - 4
    ground = baseline - (low + CROP) * size
    x = W - max(m, 0.12 * size * count) - size * count if beside else (W - size * count) / 2 if p.centered else m - 0.04 * size
    p.big(x, baseline, word, size, t.accent, decoration=False,
          ink=(x + 0.04 * size, baseline - high * size, x + (count - 0.04) * size, ground))
    dark = chart_kit._luminance(t.bg) < 0.2
    fill = chart_kit._mix(t.bg, t.context, 0.5) if dark else t.text
    if dark and chart_kit.contrast(t.text, fill) < 4.5:  # a coloured ground with a light context: the note would sink into it
        dark, fill = False, t.text
    s.parts.append(f'<rect x="0" y="{_n(ground)}" width="{_n(W)}" height="{_n(H - ground)}" fill="{fill}"/>')
    p.frames.append((0.0, ground, W, H))
    note = str(p.raw.get("note") or "").strip()
    if note:
        ink = t.text if dark else t.bg
        lines = s.wrap(note, 26, W - 2 * m, 2)
        top = (ground + H - len(lines) * 26 * dk.LEADING) / 2
        s.text(W / 2 if p.centered and not beside else m, top, lines, 26, fill=ink,
               anchor="middle" if p.centered and not beside else "start")
    if beside:
        p.statement(m, x - 40, middle=(baseline - high * size + ground) / 2, note=False)
    else:
        p.statement(m, W - m, middle=(48 + baseline - high * size) / 2, max_lines=2, note=False,
                    anchor="middle" if p.centered else "start")


def contrast(p: Page) -> None:
    """A keyword at least five times the size of its explanation."""
    word, t, m = p.word, p.sheet.theme, p.margin
    if not word:
        raise TypeArtError("缺少 `word`")
    width = W - 2 * m
    size = min(260.0, width / p.big_width(word, 1.0) / (1.06 if p.serif else 1.0))
    if size < 130:
        raise TypeArtError(f"「{word}」太长，拉不开字号差距；contrast 的 word 最多约 {int(width / 130)} 个汉字")
    size = float(int(size))
    cjk = bool(_CJK.search(word))
    high, low = (0.86, -0.08) if cjk else (0.74, -0.01)
    text_lines = p.sheet.wrap(str(p.raw.get("text") or ""), 26, 640, 3)
    if not text_lines:
        raise TypeArtError("缺少 `text`：大字要配一句完整的话")
    ink_h, below = (high - low) * size, 40 + len(text_lines) * 26 * dk.LEADING + (54 if p.raw.get("note") else 0)
    top = (TOP + p.bottom - ink_h - below) / 2
    baseline = top + high * size
    w = p.big_width(word, size)
    x = (W - w) / 2 if p.centered else m - (0.04 * size if cjk else 0)
    p.big(x, baseline, word, size, t.text, decoration=False, ink=(max(m, x), top, min(W - m, x + w), top + ink_h))
    if not p.centered:
        p.sheet.parts.append(f'<rect x="{_n(m)}" y="{_n(top + ink_h + 34)}" width="64" height="4" fill="{t.accent}"/>')
    left, right = ((W - 720) / 2, (W + 720) / 2) if p.centered else (m, m + 680)
    p.statement(left, right, sizes=(26,), top=top + ink_h + (40 if p.centered else 58), anchor="middle" if p.centered else "start")


def vertical(p: Page) -> None:
    """A title set in columns, read top to bottom and right to left."""
    s, t, m = p.sheet, p.sheet.theme, p.margin
    columns = [c for c in re.split(r"[\s，。、；：！？,.;:!?]+", p.word) if c]
    if not columns or any(not _CJK.fullmatch(c) for column in columns for c in column):
        raise TypeArtError("竖排的 word 只能是汉字；停顿处用逗号或换行分列，数字和英文请放进 text")
    if len(columns) > 3 or max(map(len, columns)) > 8:
        raise TypeArtError("竖排最多 3 列、每列 8 个字；请在停顿处分列或改短")
    longest = max(map(len, columns))
    pitch = 1.14
    size = float(int(min(104.0, (p.bottom - TOP - 80) / (longest * pitch))))
    gap, height = 1.5 * size, longest * size * pitch
    top = (TOP + p.bottom - height) / 2
    right = W - m - 40
    for index, column in enumerate(columns):
        x = right - size / 2 - index * gap
        body = column[0] + "".join(f'<tspan x="{_n(x)}" dy="{_n(size * pitch)}">{c}</tspan>' for c in column[1:])
        s.parts.append(
            f'<text x="{_n(x)}" y="{_n(top + 0.88 * size)}" text-anchor="middle" font-family={chart_kit.quoteattr(p.font)} '
            f'font-size="{_n(size)}" font-weight="{p.weight}" fill="{t.text}">{body}</text>')
    left = right - size - (len(columns) - 1) * gap
    box = (left, top, right, top + height)
    s.solid(box, p.word)
    p.frames.append((left - 0.1 * size, top, right + 0.1 * size, top + height + 0.2 * size))
    rule = left - 56
    s.parts.append(f'<rect x="{_n(rule)}" y="{_n(top)}" width="2" height="{_n(height)}" fill="{t.accent}"/>')
    p.statement(m, min(rule - 56, m + 560), sizes=(30, 26), max_lines=5, bottom=top + height)


def glyph(p: Page) -> None:
    """A punctuation mark or a number as the main picture."""
    t, m = p.sheet.theme, p.margin
    word = {"？": "?", "！": "!", "＆": "&", '"': "“", "”": "“"}.get(p.word, p.word)
    ink = _INK[p.serif].get(word)
    if word == "“":  # above the quotation
        assert ink is not None
        size = 460.0
        left, low, right, high = (v * size for v in ink)
        x = (W - (right - left)) / 2 - left if p.centered else m - left
        area = (m + 60, W - m - 60) if p.centered else (m, m + 940)
        p.statement(*area, centre_with=high - low + 36, anchor="middle" if p.centered else "start")
        top = min(box[1] for box, _ in p.sheet.texts) - 36 - (high - low)
        p.big(x, top + high, word, size, t.accent, decoration=True, ink=(x + left, top, x + right, top + high - low))
        return
    if ink:  # a question or a turn: the mark stands on the right
        size, baseline = p.fit_mark(560.0, ink[3], ink[1])
        left, low, right, high = (v * size for v in ink)
        x = min(W - m - 48 - right, W - 8 - p.engine_width(word, size))
        p.big(x, baseline, word, size, t.accent, decoration=True, ink=(x + left, baseline - high, x + right, baseline - low))
        p.statement(m, x + left - 64, middle=baseline - (high + low) / 2, max_lines=4)
        return
    if not re.fullmatch(r"[-+−]?[\d.,]+\s?(?:%|×|x|倍|万|亿|天|年|月|小时|分钟|家|人|次|元|个|℃)?", word):
        raise TypeArtError("glyph 的 word 要是 “ ？ ！ & 之一，或一个数字（可带一个短单位）")
    width = 0.56 * (W - 2 * m)
    size = float(int(min(440.0, width / p.big_width(word, 1.0))))
    high = 0.74 * size
    if size < 150:
        raise TypeArtError(f"「{word}」太长，做不成主画面")
    w = p.big_width(word, size)
    baseline = (TOP + p.bottom) / 2 + high / 2
    x = m - 0.04 * size
    p.big(x, baseline, word, size, t.accent, decoration=False, ink=(m, baseline - high, x + w, baseline + 0.02 * size))
    p.statement(x + w + 68, W - m, bottom=baseline + 10, sizes=(44, 40, 36, 32), max_lines=4)


RECIPES: dict[str, Callable[[Page], None]] = {"crop": crop, "contrast": contrast, "vertical": vertical, "glyph": glyph}


# ---------------------------------------------------------------- render


@dataclass(frozen=True)
class TypeArt:
    svg: str
    warnings: list[str]
    page: Page


def render(raw: dict[str, Any], style: dict[str, Any], *, bottom: float = BOTTOM) -> TypeArt:
    """`bottom`: where the page's footer starts, if it has one."""
    recipe = str(raw.get("recipe") or "")
    if recipe not in RECIPES:
        raise TypeArtError(f"unknown recipe {recipe!r}; use one of {', '.join(RECIPES)}")
    art_id = str(raw.get("id") or "type-art")
    if not re.fullmatch(r"type-art|[a-z][a-z0-9-]*-type", art_id):
        raise TypeArtError(f"id {art_id!r} must be `type-art` or end in `-type`")
    kit, theme = style_registry.kit(style), chart_kit.build_theme(style)
    font = dk.heading_font(style, "display")
    look = dk.look_of(style)
    sheet = dk.Sheet(art_id, (0.0, 0.0, W, H), theme, look, 1.0, [], "", raw)
    role = (style.get("type", {}).get("roles") or {}).get("display") or {}
    page = Page(
        sheet, raw, float(style.get("grid", {}).get("margin_x", 80)), font, int(role.get("weight", 700)),
        font.lstrip("'\"").casefold().startswith(("source serif", "georgia", "noto serif")), kit.stage_titles, min(bottom, BOTTOM),
    )
    RECIPES[recipe](page)
    sheet.check()
    warnings = []
    if recipe == "vertical" and not kit.vertical_titles:
        warnings.append(f"{style['preset']} 全程左对齐，竖排标题和它的网格冲突；建议换 contrast 或 glyph")
    # The engine estimates lines up to 7% wider than we do.
    boxes = page.frames + [(l - 0.07 * (r - l), t - 8, r + 0.1 * (r - l), b + 0.3 * (b - t)) for (l, t, r, b), _ in sheet.texts]
    x, y = max(0.0, min(b[0] for b in boxes)), max(0.0, min(b[1] for b in boxes))
    right, low = min(W, max(b[2] for b in boxes)), min(H, max(b[3] for b in boxes))
    bounds = " ".join(_n(v) for v in (x, y, right - x, low - y))
    svg = f'<g id="{art_id}" data-pptx-bounds="{bounds}">\n    ' + "\n    ".join(sheet.parts) + "\n  </g>"
    return TypeArt(chart_kit.legible(svg, style), warnings, page)


# ---------------------------------------------------------------- specimens

SPECIMENS: dict[str, dict[str, Any]] = {
    "crop-one": {"recipe": "crop", "word": "慢", "text": "好的服务，敢让客人慢下来", "note": "翻台率不是这家店追求的数字"},
    "crop-wide": {"recipe": "crop", "word": "再出发", "text": "从一家店到一座城", "note": "第二章"},
    "contrast": {"recipe": "contrast", "word": "少即是快", "focus": "快", "text": "砍掉一半功能以后，新人第一天就能独立上手"},
    "vertical": {"recipe": "vertical", "word": "一张竹纸，七十二道手", "text": "老槽坊的规矩：每一道工序，都要等上一道自己干透。", "note": "青溪手工艺档案（虚构）"},
    "glyph-quote": {"recipe": "glyph", "word": "“", "text": "把一张竹纸做慢，不是为了怀旧，而是让双手重拾分寸感。", "note": "周明远 · 竹纸第四代守艺人（虚构人物）"},
    "glyph-question": {"recipe": "glyph", "word": "？", "text": "如果明天停掉这个功能，谁会第一个打电话来？", "note": "答不上来，就先别做"},
    "glyph-number": {"recipe": "glyph", "word": "72%", "text": "退款不再等人工，系统当场办结", "note": "虚构数据，仅用于展示样式"},
}


def specimen_page(name: str, style: dict[str, Any]) -> str:
    art, theme = render({**SPECIMENS[name], "id": "type-art"}, style), chart_kit.build_theme(style)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" lang="zh-CN" '
        f'data-pptx-page-role="content" font-family={chart_kit.quoteattr(theme.body_font)}>\n'
        f'  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="{theme.bg}"/>\n'
        f"  {art.svg}\n</svg>\n"
    )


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
    ren = commands.add_parser("render", help="Render one recipe as SVG groups")
    ren.add_argument("data", type=Path)
    ren.add_argument("--style", type=Path, required=True)
    ren.add_argument("--into", type=Path, help="Slide SVG: replace the group with the same id, or add it before the footer")
    spe = commands.add_parser("specimens", help="Write sample pages for each flagship style")
    spe.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            page = args.into.read_text(encoding="utf-8") if args.into else ""
            footer = re.search(r'<g\b[^>]*data-pptx-role="footer"[^>]*data-pptx-bounds="\S+ (\S+)', page)
            art = render(json.loads(args.data.read_text(encoding="utf-8")), json.loads(args.style.read_text(encoding="utf-8")),
                         bottom=float(footer.group(1)) - 4 if footer else BOTTOM)
            for warning in art.warnings:
                print(f"warning: {warning}", file=sys.stderr)
            if args.into:
                args.into.write_text(chart_kit.insert_group(page, art.svg, art.page.sheet.id), encoding="utf-8")
                print(f"Type art written into {args.into}")
            else:
                print(art.svg)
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
