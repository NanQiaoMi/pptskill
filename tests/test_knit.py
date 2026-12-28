"""M33: the knit style: a stitch that slipped off leaves a ladder, and every row can be counted."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import knit_shapes as kn
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from cyanotype_shapes import Print
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/knit"
CASE = ROOT / "evals/m14/knit/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/knit.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _shapes(paper: Print, *colors: str) -> list:
    return [q for color, shapes in paper.layers if not colors or color in colors for q in shapes]


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


# ---------------------------------------------------------------- shapes


def _halves(paper: Print, wool: str) -> int:
    """Two leaves for every stitch; the loops on the needle have more points than a leaf."""
    return len([s for s in _shapes(paper, kn.WOOL[wool]) if len(s) < 12])


@pytest.mark.parametrize("drops", [{}, {2: 3}, {0: 1, 4: 5}])
def test_a_column_runs_down_as_many_rows_as_it_says(drops: dict[int, int]) -> None:
    paper = Print()
    count = kn.cloth(paper, 100, 100, kn.plain(8, 6), 40, 34, drops=drops, on_needle=False, shadow=None)
    assert count == 48 - sum(drops.values()) and _halves(paper, "C") == 2 * count
    gaps = _shapes(paper, kn.GAP)
    assert sorted(max(y for _, y in s) - 100 for s in gaps) == pytest.approx(sorted(n * 34 + 34 * 0.3 for n in drops.values()))


@pytest.mark.parametrize("values, cell", [((18, 12, 8, 5), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_a_scarf_hangs_down_as_far_as_its_number(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = kn.scarves(paper, values, (40, 100, 1200, 520), focus=1, cell=cell)
    backs = sorted(_shapes(paper, kn.BACK), key=lambda s: min(x for x, _ in s))
    longs = [max(y for _, y in s) - min(y for _, y in s) for s in backs]
    assert [v / longs[0] for v in longs] == pytest.approx([v / values[0] for v in values])
    assert [max(y for _, y in s) for s in backs] == pytest.approx([low for _, low in spots])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621


@pytest.mark.parametrize("count, lit", [(46, 10), (1, 0), (100, 100), (9, 4), (60, 24)])
def test_one_stitch_is_one(count: int, lit: int) -> None:
    paper = Print()
    kn.swatch(paper, count, lit, (100, 50, 640, 620))
    assert _halves(paper, "R") == 2 * lit and _halves(paper, "C") == 2 * (count - lit)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_say_what_they_show() -> None:
    gap = lambda page: sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == kn.GAP)  # noqa: E731
    assert gap(PAGES / "cover-hero.svg") == gap(PAGES / "big-kpi.svg") == 1 and gap(PAGES / "two-column-compare.svg") == 2
    assert gap(CASE / "01_cover.svg") == 4 and gap(CASE / "07_close.svg") == gap(PAGES / "closing-cta.svg") == 0


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_is_longer(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = kn.growing(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    longs = sorted(max(y for _, y in s) - min(y for _, y in s) for s in _shapes(paper, kn.BACK))
    assert longs == pytest.approx([longs[0] * (i + 1) for i in range(focus or steps)])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521


@pytest.mark.parametrize("draw", [
    lambda p: kn.scarves(p, (1,), (0, 0, 800, 600)), lambda p: kn.scarves(p, (0, 2), (0, 0, 800, 600)), lambda p: kn.scarves(p, (1, 2), (0, 0, 100, 600)), lambda p: kn.scarves(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: kn.growing(p, 1, (0, 0, 800, 300)), lambda p: kn.growing(p, 7, (0, 0, 800, 300)), lambda p: kn.growing(p, 3, (0, 0, 800, 40)), lambda p: kn.growing(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: kn.swatch(p, 0, 0, (0, 0, 800, 600)), lambda p: kn.swatch(p, 101, 5, (0, 0, 800, 600)), lambda p: kn.swatch(p, 5, 6, (0, 0, 800, 600)), lambda p: kn.swatch(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(kn.KnitError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="scarfrow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "stitchcount"}, {"material": "stitchcount", "count": 0}, {"material": "stitchcount", "count": 101}, {"material": "stitchcount", "count": True}, {"material": "stitchcount", "count": 5, "lit": 6}, {"material": "stitchcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "scarfrow"}, {"material": "scarfrow", "items": _items(3)}, {"material": "scarfrow", "items": _items(2, 3), "focus": 3}, {"material": "scarfrow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "knitsteps"}, {"material": "knitsteps", "items": ["甲"]}, {"material": "knitsteps", "items": ["甲", ""]}, {"material": "knitsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "knitsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "knitsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_the_accent_stays_rare(page: Path) -> None:
    area = 0.0
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") in {"#9A100C"}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.03 * 1280 * 720


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in ET.parse(PAGES / f"{name}.svg").getroot().findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "knit", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_knit_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, wall) >= 4.5 for c in (kn.NAVY, kn.WINE) for wall in (kn.YELLOW, kn.CREAM))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["上线返工复盘：漏了一个字段", "这个季度的返工率", "质量复盘与查漏补缺", "Rework before launch, stitch by stitch"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "knit"


def test_does_not_push_others_aside() -> None:
    assert "knit" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "knit" not in _rank(**facts)[:5]
