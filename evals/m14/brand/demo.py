"""Brand acceptance: an old deck of an invented brand, put on two flagship styles, four pages each.

    .venv/bin/python evals/m14/brand/demo.py work/m14m   ->  work/m14m/{clear-manual,cn-launch-stage}

Every colour on the pages comes from style.json; `--plain` draws the same pages without the brand.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "skill/deck-designer/scripts"), str(Path(__file__).parent)]
import brand_apply  # noqa: E402
import chart_kit  # noqa: E402
import diagram_kit  # noqa: E402
import iso_kit  # noqa: E402
import old_deck  # noqa: E402
import style_registry  # noqa: E402
import texture_kit  # noqa: E402

BRIEF = {
    "title": "山禾春耕：让每块地自己说渴不渴", "purpose": "proposal", "audience": "合作社负责人", "duration_min": 5,
    "slide_count": {"min": 4, "max": 4}, "tone": "踏实、清楚", "must_keep": ["滴灌每亩 140 方", "今春先改三块地"],
    "brand": {"colors": [], "fonts": [], "logo": None}, "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
    "language": "zh-CN", "notes": "虚构品牌与数据，仅用于验收品牌套用。",
}
CHART = {
    "id": "water-chart", "type": "bar", "unit": "方", "categories": ["大水漫灌", "喷灌", "滴灌"],
    "series": [{"name": "每亩用水", "values": [320, 210, 140]}], "focus": "滴灌",
}
STEPS = {
    "id": "steps-diagram", "type": "process", "focus": "只浇缺水的地", "nodes": [
        {"name": "测土", "note": "每天清早读一次墒情"}, {"name": "比对", "note": "和作物需要的水量比"},
        {"name": "只浇缺水的地", "note": "阀门按地块单独开"}, {"name": "复查", "note": "傍晚再读一次，不够再补"}],
}


def text(x: float, y: float, size: int, words: str, fill: str, weight: int = 400, anchor: str = "start") -> str:
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{words}</text>'


def group(name: str, box: str, *parts: str, role: str = "") -> str:
    extra = f' data-pptx-role="{role}"' if role else ""
    return f'<g id="{name}"{extra} data-pptx-bounds="{box}">' + "\n".join(parts) + "</g>\n"


class Book:
    def __init__(self, deck: Path) -> None:
        self.deck, self.style = deck, json.loads((deck / "style.json").read_text("utf-8"))
        self.p = self.style["palette"]
        self.family = ", ".join(f"'{name.strip()}'" for name in self.style["type"]["roles"]["body"]["family"].split(",")) + ", sans-serif"
        self.words = self.p.get("accent_text") or self.p["accent"]

    def chart(self, box: list[int]) -> str:
        """The data stays beside the page, so `export --native-charts` can make it editable."""
        (self.deck / "charts").mkdir(exist_ok=True)
        (self.deck / "charts/02_water.json").write_text(json.dumps(CHART | {"box": box}, ensure_ascii=False, indent=2), "utf-8")
        return chart_kit.render(CHART | {"box": box}, self.style).svg

    def page(self, name: str, role: str, *groups: str) -> None:
        (self.deck / "svg_output" / f"{name}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" lang="zh-CN" '
            f'data-pptx-page-role="{role}" font-family="{self.family}">\n'
            f'<rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="{self.p["bg"]}"/>\n' + "".join(groups) + "</svg>\n", "utf-8")


# ---------------------------------------------------------------- clear manual: three plots of land


def plots(b: Book, box: tuple[float, float, float, float], lit: set[int]) -> str:
    """Three plots with ridges and sprouts; the lit ones are watered."""
    mix, accent, ink = chart_kit._mix, b.p["accent"], b.p["text"]
    blocks, hot = {}, set()
    for plot in range(3):
        x0 = plot * 50
        blocks[f"{plot}-base"] = (x0, 0, 0, 42, 60, 7)
        for row in range(5):
            blocks[f"{plot}-row{row}"] = (x0 + 3 + row * 7.6, 4, 7, 5, 52, 4)
        if plot in lit:
            hot |= {name for name in blocks if name.startswith(f"{plot}-row")}
    edges = [iso_kit.outline(block) for block in blocks.values()]
    left, top, right, low = (pick(e[i] for e in edges) for i, pick in enumerate((min, min, max, max)))
    x, y, w, h = box
    scale = min(w / (right - left), h / (low - top))
    origin = (x + (w - (right - left) * scale) / 2 - left * scale, y + (h - (low - top) * scale) / 2 - top * scale)
    cool = ("#FFFFFF", b.p["border"], b.p["surface"])
    warm = (mix(accent, "#FFFFFF", 0.35), mix(accent, ink, 0.4), accent)
    line = f'stroke="{ink}" stroke-width="1.5" stroke-linejoin="round"'
    return "\n".join(
        f'<path d="{"".join(texture_kit.polygon(shape) for shape in shapes)}" fill="{color}" {line}/>'
        for color, shapes in iso_kit.merge(iso_kit.picture(blocks, cool, hot, warm, scale, origin))
    )


def manual(b: Book) -> None:
    ink = b.p["text"]
    b.page("01_cover", "cover",
           group("headline", "64 88 480 260", text(64, 164, 72, "哪块地渴了，", ink, 700), text(64, 260, 72, "就浇哪块", ink, 700)),
           group("support", "64 372 460 48", text(64, 404, 24, "山禾春耕计划 · 按需灌溉", ink)),
           group("land-diagram", "560 150 656 460", plots(b, (560, 150, 656, 460), {1})))
    b.page("02_water", "content",
           group("headline", "64 56 1000 96", text(64, 122, 56, "同一亩地，滴灌省下一半多的水", ink, 700)),
           b.chart([64, 212, 1152, 360]) + "\n",
           group("footer", "64 660 800 32", text(64, 682, 20, "每亩一季用水量，单位：方。虚构数据，仅供演示", b.p["muted"]), role="footer"))
    b.page("03_steps", "content",
           group("headline", "64 56 1000 96", text(64, 122, 56, "每天四步，只浇缺水的地", ink, 700)),
           diagram_kit.render(STEPS | {"box": [64, 220, 1152, 340]}, b.style).svg + "\n")
    b.page("04_close", "ending",
           group("headline", "64 88 480 260", text(64, 164, 72, "今春，", ink, 700), text(64, 260, 72, "先改三块地", ink, 700)),
           group("support", "64 372 460 100", text(64, 404, 24, "三月装好阀门，四月开始按需浇", ink), text(64, 446, 24, "一季以后，用水表说话", b.words, 700)),
           group("land-diagram", "560 150 656 460", plots(b, (560, 150, 656, 460), {0, 1, 2})))


# ---------------------------------------------------------------- launch stage: furrows running to the horizon


def furrows(b: Book, lit: set[int], horizon: float = 452) -> str:
    """Ridges in perspective; the lit ones carry water. Rows of drops shrink towards the horizon."""
    parts, cx = [], 640.0
    for i in range(-7, 8):
        a, c = (i - 0.28) * 190, (i + 0.28) * 190
        near = [(cx + a, 720.0), (cx + c, 720.0), (cx + c * 0.05, horizon), (cx + a * 0.05, horizon)]
        fill = b.p["accent"] if i in lit else b.p["surface"]
        parts.append(f'<path d="{texture_kit.polygon(clip(near))}" fill="{fill}"/>')
    parts.append(f'<rect x="0" y="{horizon - 1}" width="1280" height="2" fill="{b.p["accent"]}"/>')
    return "\n".join(parts)


def clip(shape: list[tuple[float, float]]) -> list[tuple[float, float]]:
    for sign, edge in ((1, 0.0), (-1, 1280.0)):
        out = []
        for one, two in zip(shape, shape[1:] + shape[:1]):
            a, c = sign * (one[0] - edge), sign * (two[0] - edge)
            if a >= 0:
                out.append(one)
            if a * c < 0:
                t = a / (a - c)
                out.append((edge, one[1] + (two[1] - one[1]) * t))
        shape = out
    return shape or [(0, 720), (0, 720), (0, 720)]


def stage(b: Book) -> None:
    ink, muted = b.p["text"], b.p["muted"]
    b.page("01_cover", "cover",
           group("back-field", "0 451 1280 269", furrows(b, {0}), role="decoration"),
           group("headline", "120 144 1040 144", text(640, 250, 96, "哪块地渴了，就浇哪块", ink, 900, "middle")),
           group("support", "320 320 640 48", text(640, 352, 28, "山禾春耕计划 · 按需灌溉", muted, 500, "middle")))
    b.page("02_water", "content",
           group("headline", "80 72 1000 88", text(80, 134, 48, "同一亩地，滴灌省下一半多的水", ink, 700)),
           b.chart([80, 212, 1120, 360]) + "\n",
           group("footer", "80 640 800 32", text(80, 662, 20, "每亩一季用水量，单位：方。虚构数据，仅供演示", muted), role="footer"))
    b.page("03_steps", "content",
           group("headline", "80 72 1000 88", text(80, 134, 48, "每天四步，只浇缺水的地", ink, 700)),
           diagram_kit.render(STEPS | {"box": [80, 220, 1120, 340]}, b.style).svg + "\n")
    b.page("04_close", "ending",
           group("back-field", "0 451 1280 269", furrows(b, {-1, 0, 1}), role="decoration"),
           group("headline", "120 144 1040 144", text(640, 250, 96, "今春，先改三块地", ink, 900, "middle")),
           group("support", "240 320 800 48", text(640, 352, 28, "三月装好阀门，四月开始按需浇", muted, 500, "middle")))


# ---------------------------------------------------------------- run


PAGES = [
    ("01_cover", "cover", "cover-hero", "anchor", "哪块地渴了，就浇哪块", ["山禾春耕计划 · 按需灌溉"], "几块地里只有一块在浇水"),
    ("02_water", "content", "data-spotlight", "breathing", "同一亩地，滴灌省下一半多的水", ["大水漫灌 320 方", "喷灌 210 方", "滴灌 140 方"], "三根条比较每亩用水"),
    ("03_steps", "content", "process-flow", "breathing", "每天四步，只浇缺水的地", ["测土", "比对", "只浇缺水的地", "复查"], "四步流程，第三步是重点"),
    ("04_close", "ending", "closing-cta", "anchor", "今春，先改三块地", ["三月装好阀门，四月开始按需浇"], "三块地都开始浇水"),
]


def plan(deck: Path, motion: str) -> None:
    import re  # noqa: PLC0415

    slides, outline = [], f"# {BRIEF['title']}\n"
    for name, role, archetype, density, head, support, job in PAGES:
        svg = (deck / f"svg_output/{name}.svg").read_text("utf-8")
        big = next(line for line in (head, *head.split("，")[::-1]) if f">{line}<" in svg)  # a cover may break the sentence over two lines
        ids = [m[1] for m in re.finditer(r'^\s*<g id="([^"]+)"(?![^>]*data-pptx-role)', svg, re.M) if not re.search(r"-(?:chart|diagram)-", m[1])]  # the tools' own pieces follow their parent
        content = {"headline": head, "support": support} | ({"cta": support[0]} if archetype == "closing-cta" else {})
        slides.append({
            "id": name, "role": role, "archetype": archetype, "message": head, "fit_reason": job, "content": content, "hierarchy": ids, "density": density, "images": [],
            "motion": {"units": [{"id": i, "role": ("hero", "secondary")[n] if n < 2 else "supporting"} for n, i in enumerate(ids)], "transition": "default"},
            "copy": {"headline": head, "hero": big, "support": support, "emphasis": []}, "notes": job,
            "design_intent": {"focal": head, "feeling": "冷静", "reading_path": "hero→media→support", "whitespace": "balanced"},
            "visual": {"carrier": "chart" if archetype == "data-spotlight" else "diagram", "job": job},
        })
        outline += f"\n## {name[:2]} {head}\n\n- 版式原型：{archetype}\n- 屏幕文字：{' ／ '.join(support)}\n"
    board = {"deck": deck.name, "canvas": "ppt169", "language": "zh-CN", "motion_language": motion, "slides": slides}
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", "utf-8")
    (deck / "outline.md").write_text(outline, "utf-8")


def main() -> int:
    out, plain = Path(sys.argv[1]), "--plain" in sys.argv
    for preset, draw in (("clear-manual", manual), ("cn-launch-stage", stage)):
        deck = out / preset
        (deck / "svg_output").mkdir(parents=True, exist_ok=True)
        (deck / "brief.json").write_text(json.dumps(BRIEF, ensure_ascii=False, indent=2), "utf-8")
        style = style_registry.read_preset(preset)
        (deck / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=2), "utf-8")
        if not plain:
            data = brand_apply.extract(old_deck.build(deck / "旧模板.pptx"), deck / "brand")
            assert data["theme_colors"] == old_deck.THEME and data["theme_fonts"]["major_ea"] == old_deck.FONTS["ea"]
            (deck / "brand/logo-reverse.png").write_bytes(old_deck.logo(light=True))
            brand_apply.apply(deck, colors=[data["candidates"][0]["hex"]], fonts=["方正兰亭黑"], logo=Path(data["logos"][0]["file"]), logo_reverse=Path("brand/logo-reverse.png"))
        draw(Book(deck))
        if not plain:
            print(preset, [(d["slide"], d["file"], d["corner"]) for d in brand_apply.place_logo(deck)], brand_apply.findings(deck))
        plan(deck, style["motion_language"])
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
