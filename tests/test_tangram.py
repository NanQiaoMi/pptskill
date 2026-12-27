"""M29: the tangram style: every figure is the same seven pieces, and a part of the square is exactly its share."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import tangram_shapes as tg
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
from texture_kit import overlap

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/tangram"
CASE = ROOT / "evals/m14/tangram/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/tangram.json").read_text("utf-8"))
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


def _sides(shape) -> list[float]:
    return sorted(math.dist(a, b) for a, b in zip(shape, [*shape[1:], shape[0]]))


@pytest.mark.parametrize("name", list(tg.FIGURES))
def test_every_figure_is_the_same_seven_pieces(name: str) -> None:
    laid, whole = tg.FIGURES[name], tg.FIGURES["square"]
    assert set(laid) == set(whole) and len(laid) == 7
    for part, shape in laid.items():
        assert _sides(shape) == pytest.approx(_sides(whole[part])), part
        assert abs(tg.area(shape)) == pytest.approx(abs(tg.area(whole[part]))), part


@pytest.mark.parametrize("name", list(tg.FIGURES))
def test_no_piece_lies_on_another(name: str) -> None:
    shapes = [s if tg.area(s) > 0 else s[::-1] for s in tg.FIGURES[name].values()]
    for i, a in enumerate(shapes):
        for b in shapes[:i]:
            common = overlap(a, b)
            assert len(common) < 3 or abs(tg.area(common)) < 1e-6
        points = {p for j, s in enumerate(shapes) if j != i for p in s}
        edges = [(p, q) for j, s in enumerate(shapes) if j != i for p, q in zip(s, [*s[1:], s[0]])]
        near = lambda p, a_, b_: abs(math.dist(p, a_) + math.dist(p, b_) - math.dist(a_, b_)) < 1e-9  # noqa: E731
        assert any(near(p, *e) for p in a for e in edges) or any(near(p, u, v) for p in points for u, v in zip(a, [*a[1:], a[0]])), "每一块都要挨着别的块"


@pytest.mark.parametrize("values", [(40, 25, 15, 12, 8), (70, 30), (1, 1, 1, 1), (30, 22, 18, 12, 9, 6, 3), (8, 40, 12, 25, 15)])
def test_a_part_is_exactly_its_share(values: tuple[float, ...]) -> None:
    parts = tg.shares(values, 70, 150, 500)
    assert [abs(tg.area(p)) / 250_000 for p in parts] == pytest.approx([v / sum(values) for v in values], abs=1e-6)
    assert all(69.99 <= x <= 570.01 and 149.99 <= y <= 650.01 for p in parts for x, y in p)


@pytest.mark.parametrize("values", [(9, 14, 22, 31), (11000, 5400), (3, 5, 2, 4, 3, 6, 7)])
def test_a_column_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    spots = tg.columns(Print(), values, (60, 100, 1100, 420))
    up = [520 - y for _, y in spots]
    assert [u / max(up) for u in up] == pytest.approx([v / max(values) for v in values])


@pytest.mark.parametrize("number", [1, 2, 7, 40, 46, 97, 100])
def test_one_square_is_one_and_none_touch(number: int) -> None:
    paper = Print()
    spots = tg.count(paper, number, number // 2, (500, 40, 740, 640))
    assert len(spots) == number and len(_shapes(paper)) == 2 * number
    assert all(500 <= x and x + a <= 1240 and 40 <= y and y + b <= 680 for x, y, a, b in spots)
    assert all(abs(p[0] - q[0]) > p[2] or abs(p[1] - q[1]) > p[3] for i, p in enumerate(spots) for q in spots[:i])


def test_thrown_pieces_can_be_counted() -> None:
    paper = Print()
    spots = tg.tossed(paper, 36, (44, 170, 626, 500), 56, across=6)
    assert len(spots) == len(_shapes(paper)) == 36
    assert all(math.dist(a, b) > 56 for i, a in enumerate(spots) for b in spots[:i])


@pytest.mark.parametrize("draw", [
    lambda p: tg.columns(p, (1,), (0, 0, 800, 600)), lambda p: tg.columns(p, (1, 900), (0, 0, 800, 600)), lambda p: tg.columns(p, (1, 2), (0, 0, 100, 600)),
    lambda p: tg.count(p, 0, 0, (0, 0, 800, 600)), lambda p: tg.count(p, 101, 0, (0, 0, 800, 600)), lambda p: tg.count(p, 5, 6, (0, 0, 800, 600)), lambda p: tg.count(p, 100, 1, (0, 0, 160, 160)),
    lambda p: tg.shares((1,), 0, 0, 100), lambda p: tg.shares((99, 1), 0, 0, 100), lambda p: tg.shares((1, 0), 0, 0, 100),
    lambda p: tg.figure(p, "swan", 0, 0, 10), lambda p: tg.figure(p, "cat", 0, 0, 10, show=8), lambda p: tg.scatter(p, [(0, 0, 0)], 10), lambda p: tg.tossed(p, 36, (0, 0, 200, 200), 56),
])
def test_impossible_sets_are_explained(draw) -> None:
    with pytest.raises(tg.TangramError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_shares_name_every_part_and_add_up() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="tangramshare", items=_items(60, 25, 15))).iter("text")}
    assert set(words) == {"第1个", "第2个", "第3个", "60%", "25%", "15%"} and words["60%"] != words["25%"]


@pytest.mark.parametrize("raw", [
    {"material": "tangramcount"}, {"material": "tangramcount", "count": 0}, {"material": "tangramcount", "count": 101}, {"material": "tangramcount", "count": True}, {"material": "tangramcount", "count": 5, "lit": 6}, {"material": "tangramcount", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "tangrambars"}, {"material": "tangrambars", "items": _items(3)}, {"material": "tangrambars", "items": _items(1, 200)}, {"material": "tangrambars", "items": _items(2, 3), "focus": 3}, {"material": "tangrambars", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "tangramshare"}, {"material": "tangramshare", "items": _items(3)}, {"material": "tangramshare", "items": _items(99, 1)}, {"material": "tangramshare", "items": _items(2, 3), "focus": 0}, {"material": "tangramshare", "items": _items(2, 3), "box": [0, 0, 300, 200]}, {"material": "tangramshare", "items": _items(2, 3, 4, 5, 6, 7), "box": [0, 0, 1000, 180]},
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
        if e.get("fill") in {tg.ACCENT}:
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
    board = {"deck": "tangram", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_tangram_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(tg.IVORY, tg.BLUE) >= 7 and contrast(tg.YELLOW, tg.BLUE) >= 4.5
    assert contrast(tg.INK, tg.CORAL) >= 4.5
    assert contrast(tg.INK, tg.YELLOW) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["七个小组的人手分配", "明年的业务组合怎么调", "一次组织调整之后", "用七巧板教面积", "Resource allocation for a small studio"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "tangram"


def test_does_not_push_others_aside() -> None:
    assert "tangram" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "tangram" not in _rank(**facts)[:5]
